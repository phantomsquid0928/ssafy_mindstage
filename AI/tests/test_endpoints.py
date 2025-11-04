import os
import threading
import time
import http.server
import socketserver
from pathlib import Path
import requests
import pytest
from fastapi.testclient import TestClient

# Ensure tests import the app
import sys
sys.path.append(str(Path(__file__).resolve().parents[1]))
from test_updated import app

MOCK_DIR = Path("/tmp/mock_presigned")
PORT = 9000

class MockHandler(http.server.SimpleHTTPRequestHandler):
    def do_PUT(self):
        dest = MOCK_DIR / self.path.lstrip('/')
        dest.parent.mkdir(parents=True, exist_ok=True)
        length = int(self.headers.get('Content-Length', 0))
        data = self.rfile.read(length) if length else self.rfile.read()
        with open(dest, 'wb') as f:
            f.write(data)
        self.send_response(200)
        self.end_headers()

    def do_GET(self):
        file_path = MOCK_DIR / self.path.lstrip('/')
        if file_path.exists():
            self.send_response(200)
            self.send_header('Content-Type', 'application/octet-stream')
            self.end_headers()
            with open(file_path, 'rb') as f:
                self.wfile.write(f.read())
        else:
            self.send_response(404)
            self.end_headers()


def run_mock_server():
    MOCK_DIR.mkdir(parents=True, exist_ok=True)
    with socketserver.TCPServer(("127.0.0.1", PORT), MockHandler) as httpd:
        httpd.serve_forever()


@pytest.fixture(scope="module")
def client():
    # Start mock server
    server_thread = threading.Thread(target=run_mock_server, daemon=True)
    server_thread.start()
    time.sleep(0.5)  # wait for server to start
    with TestClient(app) as c:
        yield c


def test_interview_start_initial_uploads(client):
    # Ensure mock directory empty
    if MOCK_DIR.exists():
        for p in MOCK_DIR.rglob('*'):
            if p.is_file():
                p.unlink()
    # Call endpoint with three upload URLs
    payload = {
        "jd": "Test JD",
        "resume": [{"num": "1", "question": "Experience summary", "answer": "Test resume"}],
        "qna_history": [],
        "saved_tts_file_url": [
            f"http://127.0.0.1:{PORT}/upload/questions/q1.wav",
            f"http://127.0.0.1:{PORT}/upload/questions/q2.wav",
            f"http://127.0.0.1:{PORT}/upload/questions/q3.wav"
        ]
    }
    r = client.post("/api/v1/interview/start", json=payload)
    assert r.status_code == 200
    data = r.json()
    assert data["status"] == "success"
    # Check that uploads happened
    for i in range(1,4):
        path = MOCK_DIR / f"upload/questions/q{i}.wav"
        assert path.exists(), f"Expected uploaded file at {path}"


def test_interview_answer_stt_and_tts_upload(client):
    # Prepare a WAV file to be served by mock server
    src_path = MOCK_DIR / "files/questions/response1.wav"
    src_path.parent.mkdir(parents=True, exist_ok=True)
    src_path.write_bytes(b"RIFF....dummywav")

    payload = {
        "jd": "Test JD",
        "resume": [{"num": "1", "question": "Experience summary", "answer": "Test resume"}],
        "qna_history": [{"question": "Q1", "answer": "A1"}],
        "latest_wav_file_url": f"http://127.0.0.1:{PORT}/files/questions/response1.wav",
        "saved_tts_file_url": [f"http://127.0.0.1:{PORT}/upload/questions/next_q.wav"]
    }
    r = client.post("/api/v1/interview/answer", json=payload)
    assert r.status_code == 200
    data = r.json()
    assert data["status"] == "success"
    # STT stub should produce a predictable string
    assert "[STT stub]" in data["converted_text"]
    # Check TTS uploaded
    uploaded = MOCK_DIR / "upload/questions/next_q.wav"
    assert uploaded.exists()
