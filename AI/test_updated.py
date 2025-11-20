#test_updated.py
"""TODO: 필요 시 gtts를 GMS 호출로 교체"""

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, JSONResponse, HTMLResponse
from pydantic import BaseModel
from typing import List, Dict, Any, Optional, Union
import tempfile
import os
import requests
import uuid
from datetime import datetime
import json
from pathlib import Path
import logging
from logging.handlers import RotatingFileHandler
import asyncio
from functools import partial
from contextlib import asynccontextmanager
import time
import pytesseract
from PIL import Image
import io
import requests
import shutil

# 환경 변수 로드
import os
from dotenv import load_dotenv
import logging

# .env 파일 적용
load_dotenv()

# 초기 단계에서 로깅 포맷 설정
# 1. 로그 디렉토리 확인 (없으면 생성)
if not os.path.exists("logs"):
    os.makedirs("logs")

# 2. 기본 로깅 설정 (콘솔 출력)
logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO"),
    format="%(asctime)s %(levelname)s [%(name)s] %(message)s"
)

# 3. 파일 로깅 핸들러 추가
# RotatingFileHandler: 파일 크기가 10MB 넘으면 새로운 파일 생성 (최대 5개 보관)
file_formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
file_handler = RotatingFileHandler("logs/fastapi.log", maxBytes=10*1024*1024, backupCount=5)
file_handler.setFormatter(file_formatter)

# Root logger에 핸들러 추가
logging.getLogger().addHandler(file_handler)

logger = logging.getLogger(__name__)

# 환경 변수로 프리사인드 URL 오류 처리 정책 제어
# - true: 잘못된 URL 발생 시 예외를 일으켜 강제 중단
# - false: 경고만 남기고 계속 진행
STRICT_PRESIGNED_URL_ERRORS = os.getenv("STRICT_PRESIGNED_URL_ERRORS", "false").lower() == "true"

# OpenAI 호환 엔드포인트용 GMS API 기본 URL 구성
# 인증을 위해 GMS_KEY(=OPENAI_API_KEY)가 필수
GMS_BASE_URL = os.getenv("GMS_BASE_URL", "https://gms.ssafy.io/gmsapi/api.openai.com/v1")
os.environ["OPENAI_API_BASE"] = GMS_BASE_URL

# 자격 증명 정규화: GMS_KEY가 있다면 OPENAI_API_KEY도 동일하게 설정
if os.getenv("GMS_KEY") and not os.getenv("OPENAI_API_KEY"):
    os.environ["OPENAI_API_KEY"] = os.environ["GMS_KEY"]

# GMS_KEY / OPENAI_API_KEY 존재 여부 확인
if not os.getenv("OPENAI_API_KEY"):
    logger.warning("OPENAI_API_KEY (GMS_KEY) not set. API calls may fail.")

# 로컬 테스트 시 GMS 대신 로컬 LLM 서버로 우회
if os.getenv("USE_LOCAL_LLM", "false").lower() == "true":
    local_base = os.getenv("LOCAL_LLM_API_BASE")
    if local_base:
        os.environ["OPENAI_API_BASE"] = local_base
        logger.info(f"Using local LLM at {local_base}")
    # 특정 클라이언트는 빈 키를 허용하지 않으므로 값 보장
    if not os.getenv("OPENAI_API_KEY"):
        os.environ["OPENAI_API_KEY"] = "local"

# 질문 생성 모델 로드
import sys
sys.path.append(str(Path(__file__).parent))
from models.question_model import generate_questions_from_context
from models.analysis_service import compute_intent_scores_and_emotion_labels, generate_final_report
from models.prompt_version import get_prompt_version
from models.cache_service import store_resume_summary
from consumers.interview_start_consumer import consume_start_events

# 요청/응답 모델 정의
class OCRInput(BaseModel):
    pre_signed_url: str

class TextResponse(BaseModel):
    status: str
    text: str

class ResumeQAItem(BaseModel):
    num: Optional[str] = None
    # 권장 구조: question/answer 필드를 명시적으로 사용
    question: str
    answer: str
    # 이전 버전 호환: content 단일 필드(답변으로 간주)
    content: Optional[str] = None

class InterviewInput(BaseModel):
    interview_id: Optional[str] = None
    jd_presigned_url: Optional[str] = None  # JD PDF/이미지 프리사인드 URL (s1에서만 사용)
    resume: List[ResumeQAItem]
    qna_history: List[Dict[str, str]] = []  # {question, answer} 형태의 이력
    latest_wav_file_url: Optional[str] = None  # 사용자 WAV 다운로드용 프리사인드 URL
    saved_tts_file_url: List[str] = []  # TTS 업로드용 프리사인드 URL 목록(질문당 1개)

class EndInterviewInput(BaseModel):
    jd_presigned_url: str  # JD PDF/이미지 프리사인드 URL
    resume: List[ResumeQAItem]
    qna_history: List[Dict[str, str]]
    preflight_urls: List[str]  # WAV 파일 다운로드용 프리사인드 URL 목록

class InterviewResponse(BaseModel):
    status: str
    converted_text_with_stt: Optional[str] = None
    # 테스트에서 해당 키를 기대하는 경우를 위한 하위 호환 필드
    converted_text: Optional[str] = None
    text_from_tts: List[str]
    talker: List[int]

class EndInterviewResponse(BaseModel):
    status: str
    scores: Dict[str, int]
    labels: List[int]
    report: str

from pathlib import Path

# TTS 테스트 모드: true면 외부 서비스 대신 무음 WAV를 생성
TTS_TEST_MODE = os.getenv("TTS_TEST_MODE", "true").lower() == "true"
# 활성화 시 가장 최근 요청의 TTS 파일만 디버그 폴더에 보관
TTS_DEBUG_KEEP_LATEST = os.getenv("TTS_DEBUG_KEEP_LATEST", "false").lower() == "true"
TTS_DEBUG_DIR = Path(os.getenv("TTS_DEBUG_DIR", "/tmp/tts_latest"))

# 참고용: 기본 로깅 설정(파일 상단으로 이동)
# logging.basicConfig(
#     level=os.getenv("LOG_LEVEL", "INFO"),
#     format="%(asctime)s %(levelname)s [%(name)s] %(message)s"
# )
# logger = logging.getLogger(__name__)

def _clear_tts_debug_dir():
    """TTS 디버그 디렉터리 내부 파일을 정리한다."""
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
    """들어온 이력서 항목을 question/answer 딕셔너리 형태로 정규화한다.

    지원되는 형태:
      - {'question':..., 'answer':...} (권장 형태)
      - {'num':..., 'content':...} (하위 호환)
      - 일부 필드만 있는 경우: 라벨을 붙여 보정
    content 형태를 사용하면 경고 로그를 남긴다.
    """
    normalized = []
    for qa in resume_list:
        # question/answer가 명시되었으면 그대로 사용
        if getattr(qa, 'question', None) and getattr(qa, 'answer', None):
            normalized.append({"question": qa.question, "answer": qa.answer})
            continue

        # 하위 호환: content가 있으면 답변으로 취급
        if getattr(qa, 'content', None):
            q_label = f"Resume item {qa.num}" if getattr(qa, 'num', None) else "Resume detail"
            logger.warning("Deprecated resume shape used: 'content' field detected for %s; treat as answer.", q_label)
            normalized.append({"question": q_label, "answer": qa.content})
            continue

        # 최후 수단: num을 질문 라벨로 사용하고 답변은 비움
        q_label = f"Resume item {qa.num}" if getattr(qa, 'num', None) else "Resume item"
        normalized.append({"question": q_label, "answer": ""})

    return normalized

async def _extract_jd_text_from_presigned_url(presigned_url: str) -> str:
    """
    프리사인드 URL에서 JD를 다운로드해 Tesseract OCR로 텍스트를 추출한다.
    PDF와 이미지 포맷을 모두 지원하며, 추출된 텍스트를 반환한다.
    """
    local_path = None
    try:
        # 프리사인드 URL에서 파일 다운로드
        t0 = time.perf_counter()
        response = requests.get(presigned_url, timeout=(5, 30))
        response.raise_for_status()
        logger.info(f"JD OCR: downloaded file in {time.perf_counter() - t0:.3f}s ({len(response.content)} bytes)")
        
        # 응답 헤더나 URL 기반으로 파일 유형 판별
        content_type = response.headers.get('Content-Type', '').lower()
        is_pdf = 'pdf' in content_type or presigned_url.lower().endswith('.pdf')
        
        if is_pdf:
            # PDF 처리: 이미지를 뽑아 페이지별로 OCR 실행
            try:
                from pdf2image import convert_from_bytes
                local_path = f"/tmp/jd_{uuid.uuid4()}.pdf"
                with open(local_path, 'wb') as f:
                    f.write(response.content)
                
                start_ocr = time.perf_counter()
                # PDF를 이미지로 변환
                images = convert_from_bytes(response.content, dpi=200)
                logger.info(f"JD OCR: converted PDF to {len(images)} page(s)")
                
                # 각 페이지에 대해 OCR 수행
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
            # 이미지 파일 처리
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
        # 다운로드한 파일 정리
        if local_path and os.path.exists(local_path):
            try:
                os.remove(local_path)
            except Exception as e:
                logger.warning(f"Failed to cleanup JD file {local_path}: {e}")

async def text_to_speech(text: str, lang: str = 'en', talker: int = 0) -> str:
    """
    텍스트를 음성으로 변환한다. 테스트 모드에서는 무음 WAV 스텁을 생성한다.
    
    Args:
        text: 음성으로 변환할 텍스트
        lang: 언어 코드(GMS TTS에서는 사용하지 않음)
        talker: 면접관 타입(0: 엄격/남성, 1: 친근/여성)
    
    Returns: 임시 wav 파일 경로
    """
    try:
        # 고유한 파일명을 생성
        temp_file = f"/tmp/tts_{uuid.uuid4()}.mp3"
        if TTS_TEST_MODE:
            # 16000Hz, 16비트 모노 기준 0.5초짜리 무음 생성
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
        # GMS TTS API 호출
        GMS_KEY = os.getenv("GMS_KEY") or os.getenv("OPENAI_API_KEY")
        TTS_API_URL = "https://gms.ssafy.io/gmsapi/api.openai.com/v1/audio/speech"
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {GMS_KEY}"
        }
        # talker 타입에 따라 음성을 선택
        # 0: 엄격한 면접관 -> echo(남성 음성)
        # 1: 친근한 면접관 -> nova(여성 음성)
        voice = "echo" if talker == 0 else "nova"
        payload = {
            "model": "gpt-4o-mini-tts",
            "input": text,
            "voice": voice,
            "response_format": "mp3"
        }
        start_tts = time.perf_counter()
        response = requests.post(TTS_API_URL, headers=headers, json=payload)
        response.raise_for_status()
        with open(temp_file, "wb") as f:
            f.write(response.content)
        logger.info(f"GMS TTS generated with voice '{voice}' in {time.perf_counter() - start_tts:.3f}s -> {temp_file}")
        return temp_file
    except Exception as e:
        logger.exception(f"TTS generation failed: {e}")
        raise HTTPException(status_code=500, detail="Failed to generate speech")


# async def generate_questions(context: Dict[str, Any]) -> List[str]:
#     """
#     언어 모델을 사용해 컨텍스트 기반 면접 질문을 생성한다.
#     질문 리스트를 반환한다.
#     """
#     try:
#         # 실제 모델 호출로 교체 예정
#         # 실제 모델 호출 예시: questions = your_language_model.generate_questions(context)
#         dummy_questions = [
#             "파이썬 개발 경험에 대해 설명해주세요.",
#             "팀 갈등 상황을 어떻게 해결했는지 알려주세요.",
#             "이 포지션에 관심을 갖게 된 이유는 무엇인가요?"
#         ]
#         return dummy_questions
#     except Exception as e:
#         print(f"질문 생성 중 오류 발생: {e}")
#         raise HTTPException(status_code=500, detail="질문 생성에 실패했습니다.")

# async def generate_next_question(context: Dict[str, Any]) -> str:
#     """
#     현재 대화 컨텍스트를 바탕으로 다음 질문을 생성한다.
#     """
#     try:
#         # 실제 모델 호출로 교체 예정
#         # 실제 모델 호출 예시: question = your_language_model.generate_next_question(context)
#         dummy_question = "지난 프로젝트에서 다르게 했을 만한 점은 무엇인가요?"
#         return dummy_question
#     except Exception as e:
#         print(f"다음 질문 생성 중 오류 발생: {e}")
#         raise HTTPException(status_code=500, detail="다음 질문 생성에 실패했습니다.")



# 참고: S3 직접 접근 헬퍼는 제거되었으며, 업로드/다운로드는 프리사인드 URL(HTTP GET/PUT)을 사용한다.


@asynccontextmanager
async def lifespan(app: FastAPI):
    """FastAPI 서버 수명 주기에 맞춰 Kafka 컨슈머를 함께 관리한다."""
    logger.info("Kafka 인터뷰 컨슈머를 시작합니다.")
    stop_event = asyncio.Event()
    consumer_task = asyncio.create_task(consume_start_events(stop_event))
    try:
        yield
    finally:
        logger.info("Kafka 인터뷰 컨슈머를 종료합니다.")
        stop_event.set()
        try:
            await consumer_task
        except asyncio.CancelledError:
            logger.info("Kafka 인터뷰 컨슈머 태스크가 취소되었습니다.")
        except Exception as exc:
            logger.warning(f"Kafka 인터뷰 컨슈머 종료 중 오류 발생: {exc}")


app = FastAPI(lifespan=lifespan)
# STT 테스트 모드: true면 GMS Whisper 대신 결정적인 스텁을 사용
STT_TEST_MODE = os.getenv("STT_TEST_MODE", "true").lower() == "true"

def _stt_stub(wav_path: str) -> str:
    """테스트용 결정적 STT 스텁."""
    # 파일명을 활용해 출력 문구를 바꿀 수 있음
    base = Path(wav_path).name
    return f"[STT stub] transcribed from {base}"

async def _transcribe_with_gms_whisper(audio_file_path: str) -> str:
    """
    GMS Whisper API를 사용해 오디오를 텍스트로 변환한다.
    
    Args:
        audio_file_path: 로컬 오디오 파일 경로
        
    Returns:
        변환된 텍스트
    """
    gms_key = os.getenv("OPENAI_API_KEY")
    if not gms_key:
        raise HTTPException(status_code=500, detail="GMS_KEY (OPENAI_API_KEY) not configured")
    
    # GMS Whisper 엔드포인트
    whisper_url = f"{GMS_BASE_URL}/audio/transcriptions"
    
    try:
        start_time = time.perf_counter()
        with open(audio_file_path, 'rb') as audio_file:
            files = {
                'file': (Path(audio_file_path).name, audio_file, 'audio/wav')
            }
            data = {
                'model': 'whisper-1'
            }
            headers = {
                'Authorization': f'Bearer {gms_key}'
            }
            
            response = requests.post(
                whisper_url,
                headers=headers,
                files=files,
                data=data,
                timeout=(5, 30)
            )
            response.raise_for_status()
            result = response.json()
            text = result.get('text', '')
            
            logger.info(f"GMS Whisper: transcribed in {time.perf_counter() - start_time:.3f}s")
            return text
            
    except Exception as e:
        logger.exception(f"GMS Whisper transcription failed: {e}")
        raise HTTPException(status_code=500, detail=f"Whisper API error: {str(e)}")

class OCRRequest(BaseModel):
    s3_key: str
    ocr_type: str = "tesseract"  # "tesseract" 또는 "custom"

# --- s1/s2 공통 로직 헬퍼 ---
def _maybe_prepare_tts_debug_dir():
    """디버그 모드가 켜져 있으면 TTS 디버그 디렉터리를 비운다."""
    if TTS_DEBUG_KEEP_LATEST:
        logger.info(
            f"TTS debug mode enabled: TTS_DEBUG_KEEP_LATEST={TTS_DEBUG_KEEP_LATEST}, TTS_DEBUG_DIR={TTS_DEBUG_DIR}"
        )
        _clear_tts_debug_dir()

async def _handle_stt_if_provided(latest_wav_file_url: Optional[str]) -> str:
    """URL이 제공되면 WAV를 다운로드해 변환한다(STT_TEST_MODE 준수). 변환 텍스트 또는 빈 문자열을 반환."""
    if not latest_wav_file_url:
        return ""
    if STT_TEST_MODE:
        start_stub = time.perf_counter()
        text = _stt_stub(latest_wav_file_url)
        logger.info(f"STT stub executed in {time.perf_counter() - start_stub:.3f}s")
        return text
    local_wav = None
    try:
        t0 = time.perf_counter()
        response = requests.get(latest_wav_file_url, timeout=(5, 15))
        response.raise_for_status()
        logger.info(
            f"STT: downloaded WAV in {time.perf_counter() - t0:.3f}s ({len(response.content)} bytes)"
        )
        local_wav = f"/tmp/input_{uuid.uuid4()}.wav"
        with open(local_wav, 'wb') as f:
            f.write(response.content)
        # GMS Whisper API로 변환
        return await _transcribe_with_gms_whisper(local_wav)
    except Exception as e:
        msg = f"STT: failed to process presigned URL {latest_wav_file_url}: {e}"
        if STRICT_PRESIGNED_URL_ERRORS:
            logger.error(msg)
            raise
        logger.warning(msg + "; omitting STT for this request")
        return ""
    finally:
        if local_wav and os.path.exists(local_wav):
            os.remove(local_wav)

def _merge_stt_into_qna(qna_history_input: List[Dict[str, str]] | None, converted_text: str, stage_label: str) -> List[Dict[str, str]]:
    """converted_text가 있고 마지막 QnA에 답변이 없으면 병합한다. 새로운 리스트를 반환."""
    qna_history = [dict(item) for item in (qna_history_input or [])]
    if not converted_text:
        return qna_history
    try:
        stt_text = converted_text.strip()
        if stt_text and qna_history:
            last = qna_history[-1]
            if not last.get("answer"):
                last["answer"] = stt_text
                logger.info(f"{stage_label}: merged STT answer into last QnA item")
        elif stt_text and not qna_history:
            logger.info(f"{stage_label}: received STT but no pending question in history; skipping merge")
    except Exception as e:
        logger.warning(f"{stage_label}: failed to merge STT into QnA history: {e}")
    return qna_history

def _build_context(
    jd_text: str,
    resume_list: List[ResumeQAItem],
    qna_history: List[Dict[str, str]],
    *,
    prompt_version: Optional[str] = None,
) -> Dict[str, Any]:
    """이력서를 정규화해 컨텍스트 딕셔너리를 만든다."""
    normalized_resume = _normalize_resume_list(resume_list)
    context = {
        "jd": jd_text,
        "resume": normalized_resume,
        "qna": qna_history,
    }
    if prompt_version:
        context["prompt_version"] = prompt_version
    return context

async def _generate_and_upload_tts_for_questions(questions: List[str], upload_urls: List[str], talker_types: List[int]):
    """질문에 대한 TTS를 생성해 제공된 프리사인드 URL 순서대로 업로드한다.
    
    Args:
        questions: TTS를 생성할 질문 목록
        upload_urls: 업로드 대상 프리사인드 URL 목록
        talker_types: 각 질문에 대응하는 면접관 타입(0: 엄격/남성, 1: 친근/여성)
    """
    provided_urls = upload_urls or []
    for idx, question in enumerate(questions):
        if idx >= len(provided_urls):
            logger.info(f"No upload URL provided for question {idx+1}; skipping TTS upload")
            continue
        upload_url = provided_urls[idx]
        # 각 질문의 talker 타입을 가져오며, 없으면 0으로 기본 처리
        talker = talker_types[idx] if idx < len(talker_types) else 0
        logger.info(f"Uploading TTS for Q{idx+1} (talker={talker}) to: {upload_url}")
        tts_file = None
        try:
            # 한국어 질문에 맞춰 한국어 TTS 생성
            tts_file = await text_to_speech(question, lang='ko', talker=talker)
            logger.info(
                f"TTS: generated file at {tts_file}, exists={os.path.exists(tts_file) if tts_file else False}"
            )
            # 디버그 모드라면 생성된 파일을 디버그 폴더에 복사
            if TTS_DEBUG_KEEP_LATEST and tts_file and os.path.exists(tts_file):
                try:
                    dest = TTS_DEBUG_DIR / f"q{idx+1}.wav"
                    logger.info(f"TTS debug: attempting to copy {tts_file} -> {dest}")
                    shutil.copy(tts_file, dest)
                    logger.info(
                        f"TTS debug: saved latest TTS to {dest}, size={dest.stat().st_size} bytes"
                    )
                except Exception as e:
                    logger.error(f"TTS debug: failed to save copy: {e}", exc_info=True)
            with open(tts_file, 'rb') as f:
                headers = {"Content-Type": "audio/wav"}
                up0 = time.perf_counter()
                resp = requests.put(upload_url, data=f, headers=headers, timeout=(5, 30))
                resp.raise_for_status()
            logger.info(f"Uploaded TTS for question {idx+1} in {time.perf_counter() - up0:.3f}s")
        except Exception as e:
            # 엄격 모드 여부에 따라 예외 발생 또는 경고
            if STRICT_PRESIGNED_URL_ERRORS:
                logger.error(f"TTS upload failed for Q{idx+1}: {e}")
                raise
            logger.warning(f"TTS upload skipped for Q{idx+1} due to error: {e}", exc_info=True)
        finally:
            # 디버그 모드가 아닐 때만 임시 파일 삭제
            if not TTS_DEBUG_KEEP_LATEST and tts_file and os.path.exists(tts_file):
                os.remove(tts_file)


async def _cache_resume_summary(
    *,
    interview_id: Optional[str],
    summary_payload: Optional[Dict[str, Any]],
    questions: List[str],
) -> None:
    """P1 요약 정보를 Redis에 저장한다."""
    if not summary_payload:
        return
    if not interview_id:
        logger.warning("resumeSummaryInfo 생성 완료, 그러나 interview_id가 없어 캐시에 저장하지 않습니다.")
        return

    ttl = 1200  # 20 minutes
    envelope = {
        "resumeSummaryInfo": summary_payload,
        "initialQuestions": questions,
    }
    try:
        await store_resume_summary(interview_id, envelope, ttl_seconds=ttl)
    except Exception as exc:
        logger.warning("Redis 저장 실패(key=interview:%s:p1_summary): %s", interview_id, exc)

def _generate_talker_types(n: int) -> List[int]:
    import random
    return [random.randint(0, 1) for _ in range(n)]

# --- 질문 생성 중 블로킹을 피하기 위한 비동기 헬퍼 ---
async def generate_questions_async(context: Dict[str, Any], n_questions: int):
    """동기 함수 generate_questions_from_context를 스레드에서 실행해 이벤트 루프 블로킹을 막는다.

    내부 구현은 네트워크 I/O(LLM API)나 무거운 로컬 추론을 수행할 수 있으므로
    오프로딩해 동시 처리 시 루프 기아 상태를 방지한다.
    """
    loop = asyncio.get_running_loop()
    return await loop.run_in_executor(None, partial(generate_questions_from_context, context, n_questions=n_questions))

@app.post("/api/v1/interview/start", response_model=InterviewResponse)
async def s1(input_data: InterviewInput):
    """
    JD와 이력서를 기반으로 초기 면접 질문을 생성한다.
    JD는 프리사인드 URL로 전달되며 OCR을 수행한다.
    WAV 파일이 있으면 음성을 텍스트로 변환한다.
    생성된 TTS를 제공된 프리사인드 URL에 업로드한다.
    """
    try:
        converted_text = ""

        # TTS 디버그 폴더 준비: 최근 요청의 파일만 유지
        _maybe_prepare_tts_debug_dir()
        
        # 프리사인드 URL에서 JD 텍스트 추출(OCR)
        jd_text = ""
        if input_data.jd_presigned_url:
            logger.info("S1: Extracting JD text from pre-signed URL")
            try:
                jd_text = await _extract_jd_text_from_presigned_url(input_data.jd_presigned_url)
                logger.info(f"S1: Extracted JD text ({len(jd_text)} chars)")
            except Exception as e:
                if STRICT_PRESIGNED_URL_ERRORS:
                    logger.error(f"S1: JD OCR failed: {e}")
                    raise
                jd_text = ""
                logger.warning(f"S1: JD OCR failed (url may be invalid); proceeding without JD. Error: {e}")
        else:
            logger.warning("S1: No JD pre-signed URL provided, proceeding without JD context")
        
        # WAV가 있으면 STT 처리(초기 요청 제외)
        converted_text = await _handle_stt_if_provided(input_data.latest_wav_file_url)
        if converted_text:
            preview = converted_text[:160].replace('\n', ' ')
            logger.info(f"S1: STT converted_text len={len(converted_text)} preview={preview!r}{' ...' if len(converted_text)>160 else ''}")
        else:
            logger.info("S1: No STT converted_text received (empty or not provided)")
        
        # 마지막 QnA에 답변이 없으면 STT 결과를 병합
        qna_history = _merge_stt_into_qna(input_data.qna_history, converted_text, "S1")

        if not jd_text or not jd_text.strip():
            jd_text = "[JD not provided]"

        prompt_version = get_prompt_version()

        # 질문 생성을 위한 컨텍스트 구성
        context = _build_context(
            jd_text,
            input_data.resume,
            qna_history,
            prompt_version=prompt_version,
        )
        
        # 제공된 URL 수에 따라 질문 개수 결정
        provided_urls = input_data.saved_tts_file_url or []
        n_questions = len(provided_urls) if provided_urls else 1
        
        # 다음 질문 생성
        start_llm = time.perf_counter()
        questions = await generate_questions_async(context, n_questions=n_questions)
        if not questions:
            raise HTTPException(status_code=500, detail="Failed to generate questions")

        # Q1은 고정된 인사 질문으로 단순화
        questions[0] = "자기소개 부탁드립니다."

        await _cache_resume_summary(
            interview_id=input_data.interview_id,
            summary_payload=context.get("t1_summary"),
            questions=questions,
        )

        logger.info(f"LLM: generated {len(questions)} question(s) in {time.perf_counter() - start_llm:.3f}s")
        for q in questions:
            logger.info(f"Generated question: {q}")
        
        # 모든 질문에 대해 한 번에 면접관 타입 계산
        try:
            from .models.question_model import determine_interviewer_types
            talker_types = determine_interviewer_types(questions, jd_text, qna_history)
            # 길이 불일치 시 보정
            if len(talker_types) != len(questions):
                logger.warning("S1: interviewer_types length mismatch; falling back to random for remaining")
                import random
                while len(talker_types) < len(questions):
                    talker_types.append(random.randint(0, 1))
            logger.info("S1: Determined interviewer types per question: %s", talker_types)
        except Exception as e:
            # 배치 계산에 실패하면 질문별로 랜덤 타입을 사용
            import random
            talker_types = [random.randint(0, 1) for _ in questions]
            logger.warning(f"S1: interviewer_type batch determination unavailable; using random types: {talker_types}. Error: {e}")
        
        # TTS 파일 생성 후 업로드. 여러 질문이면 URL 순서대로 업로드
        await _generate_and_upload_tts_for_questions(questions, provided_urls, talker_types)
        
        # 생성된 질문 보관
        generated_questions = questions
            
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
    이력서와 QnA 이력만을 기반으로 다음 질문을 생성한다.
    s1에서 이미 JD를 처리했으므로 추가 오버헤드를 피하기 위해 JD를 사용하지 않는다.
    WAV가 있으면 음성을 텍스트로 변환한다.
    생성된 TTS를 프리사인드 URL에 업로드한다.
    """
    try:
        converted_text = ""

        # TTS 디버그 폴더 준비
        _maybe_prepare_tts_debug_dir()
        
        # WAV가 있으면 STT 처리
        converted_text = await _handle_stt_if_provided(input_data.latest_wav_file_url)
        if converted_text:
            preview = converted_text[:160].replace('\n', ' ')
            logger.info(f"S2: STT converted_text len={len(converted_text)} preview={preview!r}{' ...' if len(converted_text)>160 else ''}")
        else:
            logger.info("S2: No STT converted_text received (empty or not provided)")
        
        # 마지막 QnA에 답변이 없으면 STT 결과 병합
        qna_history = _merge_stt_into_qna(input_data.qna_history, converted_text, "S2")

        # 오버헤드를 줄이기 위해 JD 없이 컨텍스트 구성
        context = _build_context("", input_data.resume, qna_history)
        
        # 제공된 URL 기준으로 질문 개수 결정
        provided_urls = input_data.saved_tts_file_url or []
        n_questions = len(provided_urls) if provided_urls else 1
        
        # 다음 질문 생성
        start_llm = time.perf_counter()
        questions = await generate_questions_async(context, n_questions=n_questions)
        logger.info(f"LLM: generated {len(questions)} question(s) in {time.perf_counter() - start_llm:.3f}s")
        for q in questions:
            logger.info(f"Generated question: {q}")
        if not questions:
            raise HTTPException(status_code=500, detail="Failed to generate questions")
        
        # TTS 생성 전 talker 타입(0: 엄격, 1: 친근) 생성
        talker_types = _generate_talker_types(len(questions))
        
        # TTS를 생성해 업로드
        await _generate_and_upload_tts_for_questions(questions, provided_urls, talker_types)
        
        # 생성된 질문 보관
        generated_questions = questions
            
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
    오디오 분석을 포함한 최종 면접 리포트를 생성한다.
    JD는 프리사인드 URL로 전달되며 OCR을 수행한다.
    결과로 종합 평가를 반환한다.
    """
    try:
        # 프리사인드 URL에서 JD 텍스트 추출(OCR)
        logger.info("S3: Extracting JD text from pre-signed URL")
        try:
            jd_text = await _extract_jd_text_from_presigned_url(input_data.jd_presigned_url)
            logger.info(f"S3: Extracted JD text ({len(jd_text)} chars)")
        except Exception as e:
            if STRICT_PRESIGNED_URL_ERRORS:
                logger.error(f"S3: JD OCR failed: {e}")
                raise
            jd_text = ""
            logger.warning(f"S3: JD OCR failed (url may be invalid); proceeding without JD. Error: {e}")
        
        # 전체 Q&A 답변을 기반으로 의도 점수와 감정 라벨 계산
        logger.info("S3: Computing intent scores and emotion labels")
        scores, labels = await compute_intent_scores_and_emotion_labels(input_data.qna_history)
        logger.info(f"S3: Intent scores computed: {scores}")
        logger.info(f"S3: Emotion labels count: {len(labels)}")
        
        # 점수/라벨/LLM 분석을 조합해 최종 리포트 생성
        logger.info("S3: Generating final report")
        report_text = generate_final_report(
            scores=scores,
            emotion_labels=labels,
            qna_history=input_data.qna_history,
            jd_text=jd_text
        )
        logger.info(f"S3: Final report generated ({len(report_text)} chars)")
        
        # 구조화된 응답 반환
        return EndInterviewResponse(
            status="success",
            scores=scores,
            labels=labels,
            report=report_text
        )
                    
    except Exception as e:
        logger.exception(f"Error generating report: {str(e)}")
        raise HTTPException(
            status_code=500, 
            detail=f"Failed to generate interview report: {str(e)}"
        )

# 기본 요청 시간 로깅 미들웨어
@app.middleware("http")
async def log_request_time(request, call_next):
    start = time.perf_counter()
    response = await call_next(request)
    duration = time.perf_counter() - start
    logger.info(f"HTTP {request.method} {request.url.path} -> {response.status_code} in {duration:.3f}s")
    return response

# --- STT 전용 엔드포인트 ---
class STTOnlyRequest(BaseModel):
    stt_url: str

class STTOnlyResponse(BaseModel):
    status: str
    converted_text: str

@app.post("/api/v1/stt", response_model=STTOnlyResponse)
async def transcribe_audio(req: STTOnlyRequest):
    """
    독립형 STT 엔드포인트: 프리사인드 URL에서 오디오를 내려받아 변환된 텍스트를 반환한다.
    
    요청 예시:
      {
        "stt_url": "https://..."
      }
    
    응답 예시:
      {
        "status": "success",
        "converted_text": "transcribed text"
      }
    """
    try:
        logger.info(f"STT-only request: stt_url={req.stt_url}")
        converted_text = await _handle_stt_if_provided(req.stt_url)
        return STTOnlyResponse(status="success", converted_text=converted_text)
    except Exception as e:
        if STRICT_PRESIGNED_URL_ERRORS:
            logger.error(f"STT-only: failed to process URL {req.stt_url}: {e}")
            raise HTTPException(status_code=500, detail=f"STT failed: {str(e)}")
        logger.warning(f"STT-only: failed to process URL {req.stt_url}: {e}; returning empty transcription")
        return STTOnlyResponse(status="success", converted_text="")

# --- 최신 TTS 파일을 확인하는 디버그 엔드포인트 ---
@app.get("/debug/tts")
async def list_latest_tts():
    if not TTS_DEBUG_KEEP_LATEST:
        return JSONResponse(status_code=404, content={"detail": "TTS debug is disabled"})
    try:
        files = sorted([p.name for p in TTS_DEBUG_DIR.glob("*.wav")]) if TTS_DEBUG_DIR.exists() else []
        
        # 브라우저에서 확인할 수 있도록 HTML 플레이어 페이지 반환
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

