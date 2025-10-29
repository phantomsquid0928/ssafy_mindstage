from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import List, Dict, Any, Optional, Union
import whisper
import tempfile
import os
from pathlib import Path
import boto3
from gtts import gTTS
import uuid
from datetime import datetime
import json
from pathlib import Path
import pytesseract
from PIL import Image
import io

# Import question generation model
import sys
sys.path.append(str(Path(__file__).parent))
from models.question_model import generate_questions_from_context

# Request/Response Models
class S3Input(BaseModel):
    s3_key: str

class TextResponse(BaseModel):
    status: str
    text: str

class S3ListResponse(BaseModel):
    status: str
    s3_keys: List[str]

class ResumeQA(BaseModel):
    question: str
    answer: str

class InterviewInput(BaseModel):
    jd: str
    resume: List[ResumeQA]
    qna_history: List[Dict[str, str]] = []  # list of {question: str, answer: str}, empty for initial stage

class EndInterviewInput(BaseModel):
    jd: str
    resume: List[ResumeQA]
    qna_history: List[Dict[str, str]]
    s3_keys: List[str]

# AWS S3 Configuration
AWS_ACCESS_KEY = os.getenv("AWS_ACCESS_KEY", "your_access_key")
AWS_SECRET_KEY = os.getenv("AWS_SECRET_KEY", "your_secret_key")
AWS_REGION = os.getenv("AWS_REGION", "ap-northeast-2")  # Seoul region
S3_BUCKET = os.getenv("S3_BUCKET", "interview-recordings")

# Initialize AWS clients
try:
    s3_client = boto3.client(
        's3',
        aws_access_key_id=AWS_ACCESS_KEY,
        aws_secret_access_key=AWS_SECRET_KEY,
        region_name=AWS_REGION
    )
except Exception as e:
    print(f"Warning: Failed to initialize S3 client: {e}")
    s3_client = None

async def text_to_speech(text: str, lang: str = 'en') -> str:
    """
    Convert text to speech using gTTS and save to temporary file
    Returns: path to temporary wav file
    """
    try:
        # Create unique filename
        temp_file = f"/tmp/tts_{uuid.uuid4()}.wav"
        
        # Generate TTS
        tts = gTTS(text=text, lang=lang)
        tts.save(temp_file)
        
        return temp_file
    except Exception as e:
        print(f"TTS generation failed: {e}")
        raise HTTPException(status_code=500, detail="Failed to generate speech")

async def upload_to_s3(file_path: str, folder: str = "questions") -> str:
    """
    Upload file to S3 and return the S3 key
    """
    if not s3_client:
        raise HTTPException(status_code=500, detail="S3 client not initialized")
    
    try:
        # Generate S3 key with timestamp and uuid for uniqueness
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = Path(file_path).name
        s3_key = f"{folder}/{timestamp}_{filename}"
        
        # Upload file
        s3_client.upload_file(file_path, S3_BUCKET, s3_key)
        
        return s3_key
    except Exception as e:
        print(f"S3 upload failed: {e}")
        raise HTTPException(status_code=500, detail="Failed to upload to S3")
    finally:
        # Cleanup temporary file
        try:
            os.remove(file_path)
        except:
            pass

async def generate_and_upload_tts(text: str, folder: str = "questions") -> str:
    """
    Generate TTS for text and upload to S3
    Returns: S3 key of uploaded file
    """
    # Generate TTS file
    wav_path = await text_to_speech(text)
    
    # Upload to S3 and get key
    s3_key = await upload_to_s3(wav_path, folder)
    
    return s3_key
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

async def generate_interview_report(context: Dict[str, Any]) -> str:
    """
    Generate interview report based on full context
    Returns path to generated PDF report
    """
    try:
        # TODO: Replace with actual report generation
        # report = your_report_model.generate_report(context)
        dummy_report_path = f"/tmp/interview_report_{context.get('interview_id')}.pdf"
        # In reality, would generate actual PDF here
        with open(dummy_report_path, 'w') as f:
            f.write("Dummy interview report content")
        return dummy_report_path
    except Exception as e:
        print(f"Error generating report: {e}")
        raise HTTPException(status_code=500, detail="Failed to generate interview report")

def get_wav_from_s3(s3key: str) -> str:
    """
    Download a WAV file from S3
    Returns: Path to the downloaded WAV file
    """
    if not s3_client:
        raise HTTPException(status_code=500, detail="S3 client not initialized")
    
    try:
        # Create local path for downloaded file
        local_path = f"/tmp/download_{uuid.uuid4()}_{Path(s3key).name}"
        
        # Download file from S3
        s3_client.download_file(S3_BUCKET, s3key, local_path)
        
        return local_path
    except Exception as e:
        print(f"Failed to download from S3: {e}")
        raise HTTPException(status_code=500, detail="Failed to download audio file")


app = FastAPI()
whisper_model = whisper.load_model("small")

class OCRRequest(BaseModel):
    s3_key: str
    ocr_type: str = "tesseract"  # "tesseract" or "custom"

@app.post("/api/v1/ocr", response_model=TextResponse)
async def perform_ocr(input_data: OCRRequest):
    """
    Process OCR on image from S3 and return extracted text
    Supports both Tesseract OCR and custom model (dummy for now)
    """
    try:
        # Download image from S3
        local_path = None
        try:
            local_path = get_wav_from_s3(input_data.s3_key)  # Reusing the download function
            
            if input_data.ocr_type == "tesseract":
                # Use Tesseract OCR
                try:
                    image = Image.open(local_path)
                    text = pytesseract.image_to_string(image)
                except Exception as e:
                    print(f"Tesseract OCR failed: {e}")
                    text = "Error: Tesseract OCR processing failed"
            else:
                # Custom model (dummy implementation)
                text = (
                    f"[Custom Model OCR Result]\n"
                    f"Processed file: {input_data.s3_key}\n"
                    f"Mock detected text: This is a simulation of custom OCR model output.\n"
                    f"Confidence: 0.95"
                )
        finally:
            # Cleanup downloaded file
            if local_path and os.path.exists(local_path):
                os.remove(local_path)
        
        return TextResponse(
            status="success",
            text=text
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/v1/interview/start", response_model=S3ListResponse)
async def s1(input_data: InterviewInput):
    """
    Generate interview questions based on JD and resume
    Returns list of S3 keys for the generated TTS audio files:
    - If qna_history is empty (initial stage): returns multiple questions
    - If qna_history has items (middle stage): returns single question
    """
    try:
        # Format context for question generation
        context = {
            "jd": input_data.jd,
            "resume": [{"question": qa.question, "answer": qa.answer} 
                      for qa in input_data.resume],
            "qna": input_data.qna_history
        }
        
        # Determine if this is initial stage
        is_initial = len(input_data.qna_history) == 0
        n_questions = 5 if is_initial else 1  # Generate bundle of 5 questions for initial stage
        
        # Generate questions
        questions = generate_questions_from_context(context, n_questions=n_questions)
        if not questions:
            raise HTTPException(status_code=500, detail="Failed to generate questions")
        
        # Generate TTS for each question and upload to S3
        s3_keys = []
        for i, question in enumerate(questions):
            try:
                s3_key = await generate_and_upload_tts(
                    question,
                    folder="questions/initial" if is_initial else "questions/followup"
                )
                s3_keys.append(s3_key)
            except Exception as e:
                print(f"Failed to process question {i+1}: {e}")
                # Continue with other questions if some fail
                continue
        
        if not s3_keys:
            raise HTTPException(status_code=500, detail="Failed to generate any audio files")
        
        return S3ListResponse(
            status="success",
            s3_keys=s3_keys
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/v1/interview/answer", response_model=S3ListResponse)
async def s2(input_data: InterviewInput):
    """
    Generate next question based on conversation history.
    This is an alias for /interview/start that always returns a single question.
    """
    # Reuse s1 logic - it will automatically return single question
    # since qna_history is not empty
    return await s1(input_data)

@app.post("/api/v1/interview/end", response_model=S3ListResponse)
async def s3(input_data: EndInterviewInput):
    """
    Generate final interview report
    Returns S3 key for the generated PDF report
    """
    try:
        # Format full context
        context = {
            "jd": input_data.jd,
            "resume": [{"question": qa.question, "answer": qa.answer} 
                      for qa in input_data.resume],
            "qna": input_data.qna_history,
            "audio_files": input_data.s3_keys
        }
        
        # TODO: Generate actual PDF report here
        # For now, create a simple text report
        report_text = (
            f"Interview Report\n\n"
            f"Job Description:\n{context['jd']}\n\n"
            f"Resume:\n" + "\n".join(f"Q: {qa['question']}\nA: {qa['answer']}" for qa in context['resume']) + "\n\n"
            f"Interview QnA:\n" + "\n".join(f"Q: {qa['question']}\nA: {qa['answer']}" for qa in context['qna'])
        )
        
        # Save report to temporary file
        report_path = f"/tmp/report_{uuid.uuid4()}.txt"  # Change to .pdf when implementing PDF generation
        with open(report_path, 'w') as f:
            f.write(report_text)
        
        # Upload report to S3
        try:
            report_s3_key = await upload_to_s3(report_path, folder="reports")
        finally:
            # Cleanup temporary file
            try:
                os.remove(report_path)
            except:
                pass
        
        return S3ListResponse(
            status="success",
            s3_keys=[report_s3_key]  # Return as list for consistency with other endpoints
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

