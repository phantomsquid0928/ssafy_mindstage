import os
import threading
import time
import requests
import json
from pathlib import Path
import pytest
from fastapi.testclient import TestClient

# Ensure tests import the app
import sys
sys.path.append(str(Path(__file__).resolve().parents[1]))
from test_updated import app

# Load environment variables
from dotenv import load_dotenv
load_dotenv()

# Get endpoint from environment or use default
PRESIGNED_URL_ENDPOINT = os.getenv('SPRING_ENDPOINT', "https://mindstage.duckdns.org/api/s3/presigned-url")

def get_presigned_url(filename, directory):
    """Get a pre-signed URL from the Spring endpoint"""
    payload = {
        "fileName": filename,
        "fileType": "upload",
        "directory": directory
    }
    response = requests.post(PRESIGNED_URL_ENDPOINT, json=payload)
    if response.status_code != 200:
        pytest.skip(f"Failed to get presigned URL: {response.text}")
    data = response.json()
    if not data.get("success"):
        pytest.skip(f"Spring endpoint error: {data.get('message')}")
    return data["data"]["presignedUrl"]

@pytest.fixture(scope="module")
def presigned_urls():
    """Fixture to get all needed presigned URLs before running tests"""
    urls = []
    # Get URLs for TTS files
    for i in range(3):
        url = get_presigned_url(f"tts_{i}.wav", "questions")
        urls.append(url)
    return urls

@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c

def test_interview_start_with_real_urls(client, presigned_urls):
    """Test /interview/start with real pre-signed URLs"""
    payload = {
        "jd": "Test JD for S3 integration",
        "resume": [{"num": "1", "question": "Experience summary", "answer": "Test resume for S3 integration"}],
        "qna_history": [],
        "saved_tts_file_url": presigned_urls[:3]
    }
    
    r = client.post("/api/v1/interview/start", json=payload)
    assert r.status_code == 200
    data = r.json()
    assert data["status"] == "success"

@pytest.fixture(autouse=True)
def setup_test_mode():
    """Setup test mode for all tests"""
    # Store original values
    original_stt = os.getenv("STT_TEST_MODE")
    original_tts = os.getenv("TTS_TEST_MODE")
    
    # Set test mode
    os.environ["STT_TEST_MODE"] = "true"
    os.environ["TTS_TEST_MODE"] = "true"
    
    yield
    
    # Restore original values if they existed
    if original_stt is not None:
        os.environ["STT_TEST_MODE"] = original_stt
    else:
        os.environ.pop("STT_TEST_MODE", None)
        
    if original_tts is not None:
        os.environ["TTS_TEST_MODE"] = original_tts
    else:
        os.environ.pop("TTS_TEST_MODE", None)

def test_interview_answer_with_real_urls(client, presigned_urls):
    """Test /interview/answer with real pre-signed URLs"""
    # Create a more complete test WAV file
    # WAV header for a silent 1-second 44.1kHz mono file
    test_wav_data = (
        b'RIFF'    # ChunkID
        b'\x24\x00\x00\x00'  # ChunkSize (36 + SubChunk2Size)
        b'WAVE'    # Format
        b'fmt '    # Subchunk1ID
        b'\x10\x00\x00\x00'  # Subchunk1Size (16 for PCM)
        b'\x01\x00'  # AudioFormat (1 for PCM)
        b'\x01\x00'  # NumChannels (1 for mono)
        b'\x44\xAC\x00\x00'  # SampleRate (44100)
        b'\x88\x58\x01\x00'  # ByteRate
        b'\x02\x00'  # BlockAlign
        b'\x10\x00'  # BitsPerSample (16)
        b'data'    # Subchunk2ID
        b'\x00\x00\x00\x00'  # Subchunk2Size (0 for empty)
    )
    
    # Get a new URL for the response audio
    response_url = get_presigned_url("response.wav", "questions")
    
    # Upload test audio to the first URL
    upload_response = requests.put(presigned_urls[0], data=test_wav_data)
    assert upload_response.status_code == 200, "Failed to upload test audio"

    try:
        payload = {
            "jd": "Test JD for S3 integration: Looking for a Python developer with experience in web APIs",
            "resume": [{"num": "1", "question": "Skills summary", "answer": "Python, FastAPI, AWS"}],
            "qna_history": [{"question": "Tell me about your experience", "answer": "I've worked on several Python projects"}],
            "latest_wav_file_url": presigned_urls[0],
            "saved_tts_file_url": [response_url]
        }    
        print("Sending payload:", json.dumps(payload, indent=2))
        r = client.post("/api/v1/interview/answer", json=payload)
        print("Response status:", r.status_code)
        print("Response body:", r.text)
        assert r.status_code == 200
        data = r.json()
        assert data["status"] == "success"
        assert "[STT stub]" in data["converted_text"]  # Verify STT stub is working
    except Exception as e:
        print(f"Test failed with error: {str(e)}")
        raise
    data = r.json()
    assert data["status"] == "success"
    assert "[STT stub]" in data["converted_text"]  # Verify STT stub is working

def test_presigned_url_functionality():
    """Test the pre-signed URL functionality directly"""
    # Get a test URL
    test_url = get_presigned_url("test.txt", "test")
    
    # Try uploading a small file
    test_data = b"Hello, S3!"
    response = requests.put(test_url, data=test_data)
    assert response.status_code == 200, "Failed to upload to pre-signed URL"