#fastapi test code with mysql integration ? will be fastapi endpoint.


from fastapi import FastAPI, UploadFile, File, HTTPException
import whisper
import tempfile
import os
import shutil
import mysql.connector
from mysql.connector import Error
from typing import Optional, Dict, Any, List
import json
from pathlib import Path

# Language model imports (modify based on your actual models)
import sys
sys.path.append(str(Path(__file__).parent))
from models import *  # Import your custom models

# Database configuration
DB_CONFIG = {
    "host": "localhost",  # Replace with actual host
    "user": "your_username",  # Replace with actual username
    "password": "your_password",  # Replace with actual password
    "database": "interview_db",  # Replace with actual database name
}

# Dummy table names (replace with actual ones once decided)
TABLES = {
    "resumes": "resumes",
    "interviews": "interviews",
    "resume_questions": "questions",
    "resume_answers": "answers",
    "jd_texts": "job_postings",
    "companys": "companys",
    "interview_questions": "dummy_interview_questions",
    "interview_answers": "dummy_interview_answers"
}

def get_db_connection():
    """Create and return a database connection"""
    try:
        connection = mysql.connector.connect(**DB_CONFIG)
        return connection
    except Error as e:
        print(f"Error connecting to MySQL: {e}")
        raise HTTPException(status_code=500, detail="Database connection error")

async def store_resume_text(resume_id: int, text: str) -> bool:
    """Store resume OCR text in database"""
    connection = get_db_connection()
    try:
        cursor = connection.cursor()
        query = f"""
        INSERT INTO {TABLES['resumes']} (resume_id, ocr_text, created_at)
        VALUES (%s, %s, NOW())
        ON DUPLICATE KEY UPDATE ocr_text = %s, updated_at = NOW()
        """
        cursor.execute(query, (resume_id, text, text))
        connection.commit()
        return True
    except Error as e:
        print(f"Error storing resume text: {e}")
        return False
    finally:
        if connection.is_connected():
            cursor.close()
            connection.close()

async def get_interview_state(interview_id: int) -> Optional[Dict[str, Any]]:
    """Get interview state from database"""
    connection = get_db_connection()
    try:
        cursor = connection.cursor(dictionary=True)
        query = f"""
        SELECT i.*, q.current_question, q.question_number
        FROM {TABLES['interviews']} i
        LEFT JOIN {TABLES['interview_questions']} q ON i.interview_id = q.interview_id
        WHERE i.interview_id = %s
        """
        cursor.execute(query, (interview_id,))
        return cursor.fetchone()
    except Error as e:
        print(f"Error getting interview state: {e}")
        return None
    finally:
        if connection.is_connected():
            cursor.close()
            connection.close()

async def store_interview_answer(interview_id: int, answer_text: str, question_number: int) -> bool:
    """Store interview answer in database"""
    connection = get_db_connection()
    try:
        cursor = connection.cursor()
        query = f"""
        INSERT INTO {TABLES['interview_answers']} 
        (interview_id, question_number, answer_text, created_at)
        VALUES (%s, %s, %s, NOW())
        """
        cursor.execute(query, (interview_id, question_number, answer_text))
        connection.commit()
        return True
    except Error as e:
        print(f"Error storing interview answer: {e}")
        return False
    finally:
        if connection.is_connected():
            cursor.close()
            connection.close()

# Dummy S3 configuration
S3_SERVER = "https://dummy-s3-server.com"
S3_BUCKET = "interview-recordings"

# TODO : implement actual logic <- especially query parts
async def get_interview_context(interview_id: int) -> Dict[str, Any]:
    """Get complete interview context including JD, resume, and QnA history"""
    connection = get_db_connection()
    try:
        cursor = connection.cursor(dictionary=True)
        # Get resume and JD text
        query = f"""
        SELECT r.resume_text, j.jd_text, i.interview_id
        FROM {TABLES['interviews']} i
        JOIN {TABLES['resumes']} r ON i.resume_id = r.resume_id
        LEFT JOIN job_descriptions j ON i.job_id = j.job_id
        WHERE i.interview_id = %s
        """
        cursor.execute(query, (interview_id,))
        base_context = cursor.fetchone()

        # Get QnA history #FINISHED 
        query = f"""
        SELECT q.content as question, a.content as answer
        FROM {TABLES['interview_answers']} a
        JOIN {TABLES['interview_questions']} q USING (interview_question_id)
        WHERE interview_id = %s
        ORDER BY interview_question_id
        """
        cursor.execute(query, (interview_id,))
        qna_history = cursor.fetchall() #null or some list -> null : initial, some list : after first answer

        return {
            "resume_text": base_context["resume_text"],
            "jd_text": base_context["jd_text"],
            "qna_history": qna_history
        }
    except Error as e:
        print(f"Error getting interview context: {e}")
        raise HTTPException(status_code=500, detail="Failed to get interview context")
    finally:
        if connection.is_connected():
            cursor.close()
            connection.close()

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
    Dummy function to simulate getting a WAV file from S3
    Returns: Path to the downloaded WAV file (dummy path for now)
    """
    # In reality, this would use boto3 to access S3
    # For now, just return a dummy path
    dummy_path = f"/tmp/{s3key}.wav"
    print(f"Accessing WAV file from S3: {S3_SERVER}/{S3_BUCKET}/{s3key}")
    return dummy_path


app = FastAPI()
model = whisper.load_model("small")

states = {} #store interview states per user

#get : resume_id, pdf file        : out 을 텍스트로만 해도 되나? (spring에 맡기기)
#out : success / fail, if suc, then store result text to db
@app.post("/api/v1/ocr/{resume_id}")
async def s(resume_id: int, file: UploadFile = File(...)):
    """
    Process OCR on uploaded PDF and store result in database
    """
    print(f"Received file: {file.filename}")
    with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as tmp:
        tmp.write(await file.read())
        tmp_path = tmp.name

    try:
        # result = model.transcribe(tmp_path)
        # text = result["text"]
        dummy_text = "Dummy OCR text for testing"  # Replace with actual OCR result
        
        success = await store_resume_text(resume_id, dummy_text)
        if not success:
            raise HTTPException(status_code=500, detail="Failed to store resume text")
        
        return {"status": "success", "resume_id": resume_id}
    finally:
        os.remove(tmp_path)

#initially create interview questions for user
@app.post("/api/v1/interview/start/{interview_id}/{s3key}")
async def s1(interview_id: int, s3key: str):
    """
    Initialize interview session and generate initial questions
    Returns s3_keys for generated TTS wav files (dummy for now)
    """
    # Get complete context including JD and resume
    context = await get_interview_context(interview_id)
    
    # Generate initial questions using language model
    questions = await generate_questions(context)
    
    # TODO: In next patch - Generate TTS for questions and upload to S3
    # For now, return dummy s3 keys
    question_wavs = [f"question_{i}_{interview_id}.wav" for i in range(len(questions))]
    
    # Store questions in database
    connection = get_db_connection()
    try:
        cursor = connection.cursor()
        for i, (question, wav_key) in enumerate(zip(questions, question_wavs)):
            query = f"""
            INSERT INTO {TABLES['interview_questions']}
            (interview_id, question_number, question, wav_s3_key)
            VALUES (%s, %s, %s, %s)
            """
            cursor.execute(query, (interview_id, i+1, question, wav_key))
        connection.commit()
    finally:
        if connection.is_connected():
            cursor.close()
            connection.close()
    
    return {
        "status": "started",
        "questions": questions,
        "s3_keys": question_wavs
    }

#with current db context, generate next question
@app.post("/api/v1/interview/answer/{interview_id}/{s3key}")
async def s2(interview_id: int, s3key: str):
    """
    Process answer and generate next question based on context
    """
    # Get complete context including previous QnA
    context = await get_interview_context(interview_id)
    
    # Generate next question using language model
    next_question = await generate_next_question(context)
    
    # TODO: In next patch - Generate TTS for question and upload to S3
    # For now, return dummy s3 key
    question_wav = f"question_next_{interview_id}.wav"
    
    # Store new question
    connection = get_db_connection()
    try:
        cursor = connection.cursor()
        query = f"""
        INSERT INTO {TABLES['interview_questions']}
        (interview_id, question_number, question, wav_s3_key)
        VALUES (%s, %s, %s, %s)
        """
        next_question_num = len(context['qna_history']) + 1
        cursor.execute(query, (interview_id, next_question_num, next_question, question_wav))
        connection.commit()
    finally:
        if connection.is_connected():
            cursor.close()
            connection.close()
    
    return {
        "status": "processed",
        "next_question": next_question,
        "s3_key": question_wav
    }

#end interview session
@app.get("/api/v1/interview/end/{interview_id}/{s3key}")
async def s3(interview_id: int, s3key: str):
    """
    End interview and generate final report
    """
    # Get complete interview context
    context = await get_interview_context(interview_id)
    context['interview_id'] = interview_id  # Add interview_id for report generation
    
    # Generate interview report
    report_path = await generate_interview_report(context)
    
    # TODO: In production, would upload report to S3 or appropriate storage
    
    return {
        "status": "completed",
        "report_path": report_path,
        "context_summary": {
            "total_questions": len(context['qna_history']),
            "interview_duration": "30 minutes",  # Dummy value
            "overall_score": "Good"  # Dummy value
        }
    }

