from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, JSONResponse, HTMLResponse
from pydantic import BaseModel
from typing import List, Dict, Any, Optional, Union
import whisper
import tempfile
import os
from gtts import gTTS
import uuid
from datetime import datetime
import json
from pathlib import Path
import logging
import time
import pytesseract
from PIL import Image
import io
import requests
import shutil

# Load environment variables
import os
from dotenv import load_dotenv

# Load .env file
load_dotenv()

# If requested, redirect OpenAI-style calls to a local LLM server (token-free)
if os.getenv("USE_LOCAL_LLM", "false").lower() == "true":
    local_base = os.getenv("LOCAL_LLM_API_BASE")
    if local_base:
        os.environ["OPENAI_API_BASE"] = local_base
    # Ensure an API key exists (some clients require a non-empty key)
    if not os.getenv("OPENAI_API_KEY"):
        os.environ["OPENAI_API_KEY"] = os.getenv("OPENAI_API_KEY", "local")

# Import question generation model
import sys
sys.path.append(str(Path(__file__).parent))
from models.question_model import generate_questions_from_context
from models.report_model import generate_interview_report as generate_report

# Request/Response Models
class OCRInput(BaseModel):
    pre_signed_url: str

class TextResponse(BaseModel):
    status: str
    text: str

class ResumeQAItem(BaseModel):
    num: Optional[str] = None
    # New/preferred shape: explicit question/answer fields
    question: str
    answer: str
    # Backwards-compatible: single 'content' field (treated as an answer)
    content: Optional[str] = None

class InterviewInput(BaseModel):
    jd_presigned_url: Optional[str] = None  # Pre-signed URL for JD PDF/image (only used in s1)
    resume: List[ResumeQAItem]
    qna_history: List[Dict[str, str]] = []  # list of {question: str, answer: str}
    latest_wav_file_url: Optional[str] = None  # Pre-signed URL for downloading user's WAV
    saved_tts_file_url: List[str] = []  # Pre-signed URLs for uploading TTS results (one-per-question)

class EndInterviewInput(BaseModel):
    jd_presigned_url: str  # Pre-signed URL for JD PDF/image
    resume: List[ResumeQAItem]
    qna_history: List[Dict[str, str]]
    preflight_urls: List[str]  # List of pre-signed URLs for downloading WAV files

class InterviewResponse(BaseModel):
    status: str
    converted_text_with_stt: Optional[str] = None
    # Back-compat for tests expecting this key
    converted_text: Optional[str] = None
    text_from_tts: List[str]
    talker: List[int]

class EndInterviewResponse(BaseModel):
    status: str
    result: Dict[str, Any]  # Flexible structure for report results

from pathlib import Path

# TTS test mode: when true, generate a small silent WAV instead of calling external service
TTS_TEST_MODE = os.getenv("TTS_TEST_MODE", "true").lower() == "true"
# When enabled, keep only the latest request's generated TTS files in a debug folder
TTS_DEBUG_KEEP_LATEST = os.getenv("TTS_DEBUG_KEEP_LATEST", "false").lower() == "true"
TTS_DEBUG_DIR = Path(os.getenv("TTS_DEBUG_DIR", "/tmp/tts_latest"))

# configure basic logging
logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO"),
    format="%(asctime)s %(levelname)s [%(name)s] %(message)s"
)
logger = logging.getLogger(__name__)

def _clear_tts_debug_dir():
    """Clear the TTS debug directory contents."""
    try:
        if TTS_DEBUG_DIR.exists():
            logger.info(f"TTS debug: clearing existing directory {TTS_DEBUG_DIR}")
            for p in TTS_DEBUG_DIR.glob("*"):
                try:
                    p.unlink()
                    logger.info(f"TTS debug: removed old file {p.name}")
                except Exception as e:
                    logger.warning(f"Failed to remove debug TTS file {p}: {e}")
        else:
            logger.info(f"TTS debug: creating directory {TTS_DEBUG_DIR}")
            TTS_DEBUG_DIR.mkdir(parents=True, exist_ok=True)
            logger.info(f"TTS debug: directory created successfully")
    except Exception as e:
        logger.error(f"Failed to prepare TTS debug dir {TTS_DEBUG_DIR}: {e}", exc_info=True)

def _normalize_resume_list(resume_list: List[ResumeQAItem]) -> List[Dict[str, str]]:
    """Normalize incoming resume items into explicit question/answer dicts.

    Supports three shapes:
      - {'question':..., 'answer':...} (preferred)
      - {'num':..., 'content':...} (back-compat)
      - partial items: will be coerced to labelled entries
    Emits a warning when the old 'content' shape is used.
    """
    normalized = []
    for qa in resume_list:
        # Prefer explicit question/answer if provided
        if getattr(qa, 'question', None) and getattr(qa, 'answer', None):
            normalized.append({"question": qa.question, "answer": qa.answer})
            continue

        # Backwards-compatible: if 'content' exists, treat it as an answer
        if getattr(qa, 'content', None):
            q_label = f"Resume item {qa.num}" if getattr(qa, 'num', None) else "Resume detail"
            logger.warning("Deprecated resume shape used: 'content' field detected for %s; treat as answer.", q_label)
            normalized.append({"question": q_label, "answer": qa.content})
            continue

        # Last-resort: use num as question label with empty answer
        q_label = f"Resume item {qa.num}" if getattr(qa, 'num', None) else "Resume item"
        normalized.append({"question": q_label, "answer": ""})

    return normalized

async def _extract_jd_text_from_presigned_url(presigned_url: str) -> str:
    """
    Download JD from pre-signed URL and extract text using Tesseract OCR.
    Supports PDF and image formats.
    Returns extracted text.
    """
    local_path = None
    try:
        # Download file from pre-signed URL
        t0 = time.perf_counter()
        response = requests.get(presigned_url, timeout=(5, 30))
        response.raise_for_status()
        logger.info(f"JD OCR: downloaded file in {time.perf_counter() - t0:.3f}s ({len(response.content)} bytes)")
        
        # Detect file type from content or URL
        content_type = response.headers.get('Content-Type', '').lower()
        is_pdf = 'pdf' in content_type or presigned_url.lower().endswith('.pdf')
        
        if is_pdf:
            # Handle PDF: convert to images and OCR each page
            try:
                from pdf2image import convert_from_bytes
                local_path = f"/tmp/jd_{uuid.uuid4()}.pdf"
                with open(local_path, 'wb') as f:
                    f.write(response.content)
                
                start_ocr = time.perf_counter()
                # Convert PDF to images
                images = convert_from_bytes(response.content, dpi=200)
                logger.info(f"JD OCR: converted PDF to {len(images)} page(s)")
                
                # OCR each page
                text_parts = []
                for idx, img in enumerate(images):
                    page_text = pytesseract.image_to_string(img, lang='kor+eng')
                    text_parts.append(f"[Page {idx+1}]\n{page_text}")
                    logger.info(f"JD OCR: processed page {idx+1}/{len(images)}")
                
                full_text = "\n\n".join(text_parts)
                logger.info(f"JD OCR: tesseract processed PDF in {time.perf_counter() - start_ocr:.3f}s")
                return full_text
            except ImportError:
                logger.warning("pdf2image not installed, falling back to image-only OCR")
                raise HTTPException(
                    status_code=500,
                    detail="PDF processing requires pdf2image library. Install with: pip install pdf2image"
                )
        else:
            # Handle image file
            local_path = f"/tmp/jd_{uuid.uuid4()}.png"
            with open(local_path, 'wb') as f:
                f.write(response.content)
            
            start_ocr = time.perf_counter()
            image = Image.open(local_path)
            text = pytesseract.image_to_string(image, lang='kor+eng')
            logger.info(f"JD OCR: tesseract processed image in {time.perf_counter() - start_ocr:.3f}s")
            return text
            
    except Exception as e:
        logger.exception(f"JD OCR extraction failed: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to extract JD text: {str(e)}")
    finally:
        # Cleanup downloaded file
        if local_path and os.path.exists(local_path):
            try:
                os.remove(local_path)
            except Exception as e:
                logger.warning(f"Failed to cleanup JD file {local_path}: {e}")

async def text_to_speech(text: str, lang: str = 'en') -> str:
    """
    Convert text to speech. In test mode, generate a silent WAV stub.
    Returns: path to temporary wav file
    """
    try:
        # Create unique filename
        temp_file = f"/tmp/tts_{uuid.uuid4()}.wav"
        
        if TTS_TEST_MODE:
            # generate 0.5s of silence at 16000 Hz, 16-bit mono
            import wave
            import struct
            framerate = 16000
            duration_s = 0.5
            nframes = int(framerate * duration_s)
            with wave.open(temp_file, 'w') as wf:
                wf.setnchannels(1)
                wf.setsampwidth(2)
                wf.setframerate(framerate)
                for _ in range(nframes):
                    wf.writeframes(struct.pack('<h', 0))
            return temp_file
        
        # Generate real TTS (gTTS)
        if isinstance(text, list):
            text = " ".join(text)  # Join list items if text is a list
        start_tts = time.perf_counter()
        tts = gTTS(text=text, lang=lang)
        tts.save(temp_file)
        logger.info(f"TTS generated in {time.perf_counter() - start_tts:.3f}s -> {temp_file}")
        
        return temp_file
    except Exception as e:
        logger.exception(f"TTS generation failed: {e}")
        raise HTTPException(status_code=500, detail="Failed to generate speech")
# async def get_interview_context(interview_id: int) -> Dict[str, Any]:
#     """Get complete interview context including JD, resume, and QnA history"""
#     connection = get_db_connection()
#     try:
#         cursor = connection.cursor(dictionary=True)
#         # Get resume and JD text
#         query = f"""
#         SELECT r.resume_text, j.jd_text, i.interview_id
#         FROM {TABLES['interviews']} i
#         JOIN {TABLES['resumes']} r ON i.resume_id = r.resume_id
#         LEFT JOIN job_descriptions j ON i.job_id = j.job_id
#         WHERE i.interview_id = %s
#         """
#         cursor.execute(query, (interview_id,))
#         base_context = cursor.fetchone()

#         # Get QnA history #FINISHED 
#         query = f"""
#         SELECT q.content as question, a.content as answer
#         FROM {TABLES['interview_answers']} a
#         JOIN {TABLES['interview_questions']} q USING (interview_question_id)
#         WHERE interview_id = %s
#         ORDER BY interview_question_id
#         """
#         cursor.execute(query, (interview_id,))
#         qna_history = cursor.fetchall() #null or some list -> null : initial, some list : after first answer

#         return {
#             "resume_text": base_context["resume_text"],
#             "jd_text": base_context["jd_text"],
#             "qna_history": qna_history
#         }
#     except Error as e:
#         print(f"Error getting interview context: {e}")
#         raise HTTPException(status_code=500, detail="Failed to get interview context")
#     finally:
#         if connection.is_connected():
#             cursor.close()
#             connection.close()

async def generate_questions(context: Dict[str, Any]) -> List[str]:
    """
    Generate interview questions based on context using language model
    Returns list of questions
    """
    try:
        # TODO: Replace with actual model call
        # questions = your_language_model.generate_questions(context)
        dummy_questions = [
            "Tell me about your experience with Python development.",
            "How do you handle challenging team dynamics?",
            "What interests you about this position?"
        ]
        return dummy_questions
    except Exception as e:
        print(f"Error generating questions: {e}")
        raise HTTPException(status_code=500, detail="Failed to generate questions")

async def generate_next_question(context: Dict[str, Any]) -> str:
    """
    Generate next question based on conversation context
    """
    try:
        # TODO: Replace with actual model call
        # question = your_language_model.generate_next_question(context)
        dummy_question = "What would you do differently in your last project?"
        return dummy_question
    except Exception as e:
        print(f"Error generating next question: {e}")
        raise HTTPException(status_code=500, detail="Failed to generate next question")



# Note: S3 direct helpers removed. This app uses pre-signed URLs (HTTP GET/PUT) for uploads and downloads.


app = FastAPI()
# STT test mode: when true, do not load heavy Whisper model and use a deterministic stub
STT_TEST_MODE = os.getenv("STT_TEST_MODE", "true").lower() == "true"
whisper_model = None
if not STT_TEST_MODE:
    try:
        whisper_model = whisper.load_model("small")
    except Exception as e:
        print(f"Warning: Failed to load Whisper model: {e}")
        whisper_model = None

def _stt_stub(wav_path: str) -> str:
    """Simple deterministic STT stub for tests."""
    # Optionally use filename to vary output
    base = Path(wav_path).name
    return f"[STT stub] transcribed from {base}"

class OCRRequest(BaseModel):
    s3_key: str
    ocr_type: str = "tesseract"  # "tesseract" or "custom"

@app.post("/api/v1/interview/start", response_model=InterviewResponse)
async def s1(input_data: InterviewInput):
    """
    Generate initial interview questions based on JD and resume.
    JD is provided as a pre-signed URL and will be OCR'd.
    Process speech-to-text if wav file provided.
    Upload TTS result to provided pre-signed URL.
    """
    try:
        converted_text = ""

        # Prepare TTS debug folder: keep only the latest request's files
        if TTS_DEBUG_KEEP_LATEST:
            logger.info(f"TTS debug mode enabled: TTS_DEBUG_KEEP_LATEST={TTS_DEBUG_KEEP_LATEST}, TTS_DEBUG_DIR={TTS_DEBUG_DIR}")
            _clear_tts_debug_dir()
        
        # Extract JD text from pre-signed URL (OCR)
        jd_text = ""
        if input_data.jd_presigned_url:
            logger.info("S1: Extracting JD text from pre-signed URL")
            jd_text = await _extract_jd_text_from_presigned_url(input_data.jd_presigned_url)
            logger.info(f"S1: Extracted JD text ({len(jd_text)} chars)")
        else:
            logger.warning("S1: No JD pre-signed URL provided, proceeding without JD context")
        
        # Handle STT if wav file provided (non-initial stage)
        if input_data.latest_wav_file_url:
            if STT_TEST_MODE:
                # In test mode, we don't need to download the file
                start_stub = time.perf_counter()
                converted_text = _stt_stub(input_data.latest_wav_file_url)
                logger.info(f"STT stub executed in {time.perf_counter() - start_stub:.3f}s")
            else:
                # Download WAV file from pre-signed URL
                local_wav = None
                try:
                    t0 = time.perf_counter()
                    response = requests.get(input_data.latest_wav_file_url, timeout=(5, 15))
                    response.raise_for_status()
                    logger.info(f"STT: downloaded WAV in {time.perf_counter() - t0:.3f}s ({len(response.content)} bytes)")
                    
                    local_wav = f"/tmp/input_{uuid.uuid4()}.wav"
                    with open(local_wav, 'wb') as f:
                        f.write(response.content)
                    
                    # Process with Whisper
                    if not whisper_model:
                        raise HTTPException(status_code=500, detail="STT model not available")
                    start_whisper = time.perf_counter()
                    result = whisper_model.transcribe(local_wav)
                    logger.info(f"STT: whisper transcribed in {time.perf_counter() - start_whisper:.3f}s")
                    converted_text = result.get("text", "")
                finally:
                    if local_wav and os.path.exists(local_wav):
                        os.remove(local_wav)
        
        # Format context for question generation
        # Normalize resume items to explicit question/answer pairs.
        normalized_resume = _normalize_resume_list(input_data.resume)

        context = {
            "jd": jd_text,
            "resume": normalized_resume,
            "qna": input_data.qna_history
        }
        
        # Determine number of questions based on provided URLs
        provided_urls = input_data.saved_tts_file_url or []
        n_questions = len(provided_urls) if provided_urls else 1
        
        # Generate next question(s)
        start_llm = time.perf_counter()
        questions = generate_questions_from_context(context, n_questions=n_questions)
        logger.info(f"LLM: generated {len(questions)} question(s) in {time.perf_counter() - start_llm:.3f}s")
        for q in questions:
            logger.info(f"Generated question: {q}")
        if not questions:
            raise HTTPException(status_code=500, detail="Failed to generate questions")
        
        # Generate and upload TTS files. If multiple questions are generated,
        # we'll upload up to the number of provided URLs (in order).
        # For each question, if there's a corresponding upload URL, generate TTS and PUT it.
        for idx, question in enumerate(questions):
            if idx >= len(provided_urls):
                # no upload URL provided for this question — skip uploading but continue
                print(f"No upload URL provided for question {idx+1}; skipping TTS upload")
                continue

            upload_url = provided_urls[idx]
            logger.info(f"Uploading TTS for Q{idx+1} to: {upload_url}")
            tts_file = None
            try:
                # Generate Korean TTS to match Korean questions
                tts_file = await text_to_speech(question, lang='ko')
                logger.info(f"TTS: generated file at {tts_file}, exists={os.path.exists(tts_file) if tts_file else False}")
                
                # If debug mode, copy generated file to the debug folder (persist across requests until next one)
                if TTS_DEBUG_KEEP_LATEST and tts_file and os.path.exists(tts_file):
                    try:
                        dest = TTS_DEBUG_DIR / f"q{idx+1}.wav"
                        logger.info(f"TTS debug: attempting to copy {tts_file} -> {dest}")
                        shutil.copy(tts_file, dest)
                        logger.info(f"TTS debug: saved latest TTS to {dest}, size={dest.stat().st_size} bytes")
                    except Exception as e:
                        logger.error(f"TTS debug: failed to save copy: {e}", exc_info=True)
                with open(tts_file, 'rb') as f:
                    headers = {"Content-Type": "audio/wav"}
                    # Stream file handle to avoid loading entire file into memory
                    up0 = time.perf_counter()
                    resp = requests.put(upload_url, data=f, headers=headers, timeout=(5, 30))
                    resp.raise_for_status()
                logger.info(f"Uploaded TTS for question {idx+1} in {time.perf_counter() - up0:.3f}s")
            except Exception as e:
                logger.exception(f"Failed to upload TTS for question {idx+1}: {e}")
                # continue to attempt remaining questions
            finally:
                # Only remove temp file if not in debug mode (debug mode keeps files in TTS_DEBUG_DIR)
                if not TTS_DEBUG_KEEP_LATEST and tts_file and os.path.exists(tts_file):
                    os.remove(tts_file)
        
        # Store generated questions
        generated_questions = questions
        # Generate talker types (0: strict, 1: friendly)
        talker_types = []
        for _ in generated_questions:
            # You can implement more sophisticated logic here using LangChain
            # For now using random selection
            import random
            talker_types.append(random.randint(0, 1))
            
        return InterviewResponse(
            status="success",
            converted_text_with_stt=converted_text if input_data.latest_wav_file_url else None,
            converted_text=converted_text if input_data.latest_wav_file_url else None,
            text_from_tts=generated_questions,
            talker=talker_types
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/v1/interview/answer", response_model=InterviewResponse)
async def s2(input_data: InterviewInput):
    """
    Generate next interview question based on resume and QnA history only.
    Does NOT use JD to avoid overhead (JD was already processed in s1).
    Process speech-to-text if wav file provided.
    Upload TTS result to provided pre-signed URL.
    """
    try:
        converted_text = ""

        # Prepare TTS debug folder: keep only the latest request's files
        if TTS_DEBUG_KEEP_LATEST:
            logger.info(f"TTS debug mode enabled: TTS_DEBUG_KEEP_LATEST={TTS_DEBUG_KEEP_LATEST}, TTS_DEBUG_DIR={TTS_DEBUG_DIR}")
            _clear_tts_debug_dir()
        
        # Handle STT if wav file provided
        if input_data.latest_wav_file_url:
            if STT_TEST_MODE:
                start_stub = time.perf_counter()
                converted_text = _stt_stub(input_data.latest_wav_file_url)
                logger.info(f"STT stub executed in {time.perf_counter() - start_stub:.3f}s")
            else:
                local_wav = None
                try:
                    t0 = time.perf_counter()
                    response = requests.get(input_data.latest_wav_file_url, timeout=(5, 15))
                    response.raise_for_status()
                    logger.info(f"STT: downloaded WAV in {time.perf_counter() - t0:.3f}s ({len(response.content)} bytes)")
                    
                    local_wav = f"/tmp/input_{uuid.uuid4()}.wav"
                    with open(local_wav, 'wb') as f:
                        f.write(response.content)
                    
                    if not whisper_model:
                        raise HTTPException(status_code=500, detail="STT model not available")
                    start_whisper = time.perf_counter()
                    result = whisper_model.transcribe(local_wav)
                    logger.info(f"STT: whisper transcribed in {time.perf_counter() - start_whisper:.3f}s")
                    converted_text = result.get("text", "")
                finally:
                    if local_wav and os.path.exists(local_wav):
                        os.remove(local_wav)
        
        # Format context WITHOUT JD (to avoid overhead)
        normalized_resume = _normalize_resume_list(input_data.resume)

        context = {
            "jd": "",  # Empty JD for s2 to reduce latency
            "resume": normalized_resume,
            "qna": input_data.qna_history
        }
        
        # Determine number of questions based on provided URLs
        provided_urls = input_data.saved_tts_file_url or []
        n_questions = len(provided_urls) if provided_urls else 1
        
        # Generate next question(s)
        start_llm = time.perf_counter()
        questions = generate_questions_from_context(context, n_questions=n_questions)
        logger.info(f"LLM: generated {len(questions)} question(s) in {time.perf_counter() - start_llm:.3f}s")
        for q in questions:
            logger.info(f"Generated question: {q}")
        if not questions:
            raise HTTPException(status_code=500, detail="Failed to generate questions")
        
        # Generate and upload TTS files
        for idx, question in enumerate(questions):
            if idx >= len(provided_urls):
                print(f"No upload URL provided for question {idx+1}; skipping TTS upload")
                continue

            upload_url = provided_urls[idx]
            logger.info(f"Uploading TTS for Q{idx+1} to: {upload_url}")
            tts_file = None
            try:
                tts_file = await text_to_speech(question, lang='ko')
                logger.info(f"TTS: generated file at {tts_file}, exists={os.path.exists(tts_file) if tts_file else False}")
                
                if TTS_DEBUG_KEEP_LATEST and tts_file and os.path.exists(tts_file):
                    try:
                        dest = TTS_DEBUG_DIR / f"q{idx+1}.wav"
                        logger.info(f"TTS debug: attempting to copy {tts_file} -> {dest}")
                        shutil.copy(tts_file, dest)
                        logger.info(f"TTS debug: saved latest TTS to {dest}, size={dest.stat().st_size} bytes")
                    except Exception as e:
                        logger.error(f"TTS debug: failed to save copy: {e}", exc_info=True)
                with open(tts_file, 'rb') as f:
                    headers = {"Content-Type": "audio/wav"}
                    up0 = time.perf_counter()
                    resp = requests.put(upload_url, data=f, headers=headers, timeout=(5, 30))
                    resp.raise_for_status()
                logger.info(f"Uploaded TTS for question {idx+1} in {time.perf_counter() - up0:.3f}s")
            except Exception as e:
                logger.exception(f"Failed to upload TTS for question {idx+1}: {e}")
            finally:
                if not TTS_DEBUG_KEEP_LATEST and tts_file and os.path.exists(tts_file):
                    os.remove(tts_file)
        
        # Store generated questions
        generated_questions = questions
        # Generate talker types (0: strict, 1: friendly)
        talker_types = []
        for _ in generated_questions:
            import random
            talker_types.append(random.randint(0, 1))
            
        return InterviewResponse(
            status="success",
            converted_text_with_stt=converted_text if input_data.latest_wav_file_url else None,
            converted_text=converted_text if input_data.latest_wav_file_url else None,
            text_from_tts=generated_questions,
            talker=talker_types
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/v1/interview/end", response_model=EndInterviewResponse)
async def s3(input_data: EndInterviewInput):
    """
    Generate final interview report including audio analysis.
    JD is provided as a pre-signed URL and will be OCR'd.
    Returns comprehensive interview assessment.
    """
    try:
        # Extract JD text from pre-signed URL (OCR)
        logger.info("S3: Extracting JD text from pre-signed URL")
        jd_text = await _extract_jd_text_from_presigned_url(input_data.jd_presigned_url)
        logger.info(f"S3: Extracted JD text ({len(jd_text)} chars)")
        
        # Download all WAV files for analysis
        local_wav_files = []
        try:
            for url in input_data.preflight_urls:
                d0 = time.perf_counter()
                response = requests.get(url, timeout=(5, 30))
                response.raise_for_status()
                logger.info(f"Report: downloaded WAV from presigned URL in {time.perf_counter() - d0:.3f}s ({len(response.content)} bytes)")
                
                local_path = f"/tmp/analysis_{uuid.uuid4()}.wav"
                with open(local_path, 'wb') as f:
                    f.write(response.content)
                local_wav_files.append(local_path)
            
            # Format context for report generation
            context = {
                "jd": jd_text,
                "resume": _normalize_resume_list(input_data.resume),
                "qna": input_data.qna_history,
            }
            
            # Generate report using report_model (JSON output, no PDF)
            start_report = time.perf_counter()
            report_json = generate_report(
                context=context,
                audio_files=local_wav_files,
                output_path=None
            )
            logger.info(f"Report: generated in {time.perf_counter() - start_report:.3f}s")

            # Return analysis results directly
            return EndInterviewResponse(
                status="success",
                result={
                    "report": report_json,
                    "summary": "Interview analysis complete",
                    "recommendations": "Ready for next stage"
                }
            )
            
        finally:
            # Cleanup all temporary files
            for path in local_wav_files:
                try:
                    if os.path.exists(path):
                        os.remove(path)
                except Exception as e:
                    logger.warning(f"Warning: Failed to cleanup WAV file {path}: {e}")
                    
    except Exception as e:
        logger.exception(f"Error generating report: {str(e)}")
        raise HTTPException(
            status_code=500, 
            detail=f"Failed to generate interview report: {str(e)}"
        )

# Basic request timing middleware
@app.middleware("http")
async def log_request_time(request, call_next):
    start = time.perf_counter()
    response = await call_next(request)
    duration = time.perf_counter() - start
    logger.info(f"HTTP {request.method} {request.url.path} -> {response.status_code} in {duration:.3f}s")
    return response

# --- Debug endpoints to inspect latest generated TTS files ---
@app.get("/debug/tts")
async def list_latest_tts():
    if not TTS_DEBUG_KEEP_LATEST:
        return JSONResponse(status_code=404, content={"detail": "TTS debug is disabled"})
    try:
        files = sorted([p.name for p in TTS_DEBUG_DIR.glob("*.wav")]) if TTS_DEBUG_DIR.exists() else []
        
        # Return HTML player page for browser viewing
        html = """
        <!DOCTYPE html>
        <html>
        <head>
            <title>TTS Debug Player</title>
            <style>
                body { font-family: Arial, sans-serif; padding: 20px; background: #f5f5f5; }
                .container { max-width: 800px; margin: 0 auto; background: white; padding: 20px; border-radius: 8px; box-shadow: 0 2px 4px rgba(0,0,0,0.1); }
                h1 { color: #333; border-bottom: 2px solid #4CAF50; padding-bottom: 10px; }
                .file-item { margin: 15px 0; padding: 15px; background: #f9f9f9; border-radius: 4px; border-left: 4px solid #4CAF50; }
                .file-name { font-weight: bold; color: #333; margin-bottom: 8px; }
                audio { width: 100%; margin-top: 8px; }
                .info { color: #666; font-size: 0.9em; margin-top: 10px; padding: 10px; background: #e3f2fd; border-radius: 4px; }
                .download-btn { display: inline-block; margin-top: 8px; padding: 6px 12px; background: #2196F3; color: white; text-decoration: none; border-radius: 4px; font-size: 0.9em; }
                .download-btn:hover { background: #1976D2; }
            </style>
        </head>
        <body>
            <div class="container">
                <h1>🎵 Latest Generated TTS Files</h1>
                <div class="info">
                    📁 Directory: """ + str(TTS_DEBUG_DIR) + """<br>
                    📊 Files found: """ + str(len(files)) + """
                </div>
        """
        
        if files:
            for fname in files:
                html += f"""
                <div class="file-item">
                    <div class="file-name">🔊 {fname}</div>
                    <audio controls preload="metadata">
                        <source src="/debug/tts/{fname}" type="audio/wav">
                        Your browser does not support the audio element.
                    </audio>
                    <a href="/debug/tts/{fname}" class="download-btn" download>⬇️ Download</a>
                </div>
                """
        else:
            html += """
                <div class="file-item">
                    <div class="file-name">No TTS files found</div>
                    <p>Make a request to /api/v1/interview/start with TTS_DEBUG_KEEP_LATEST=true to generate files.</p>
                </div>
            """
        
        html += """
            </div>
        </body>
        </html>
        """
        
        return HTMLResponse(content=html)
        
    except Exception as e:
        logger.exception(f"Failed to list debug TTS files: {e}")
        raise HTTPException(status_code=500, detail="Failed to list debug TTS files")

@app.get("/debug/tts/{filename}")
async def get_latest_tts_file(filename: str):
    if not TTS_DEBUG_KEEP_LATEST:
        return JSONResponse(status_code=404, content={"detail": "TTS debug is disabled"})
    path = TTS_DEBUG_DIR / filename
    if not path.exists() or not path.is_file():
        raise HTTPException(status_code=404, detail="File not found")
    return FileResponse(str(path), media_type="audio/wav")

