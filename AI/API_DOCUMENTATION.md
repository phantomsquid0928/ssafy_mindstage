# Interview API Documentation

This documentation provides examples of request/response patterns for all endpoints in various situations.

## Table of Contents
- [Interview Start Endpoint](#interview-start-endpoint)
- [Interview Answer Endpoint](#interview-answer-endpoint)
- [Interview End Endpoint](#interview-end-endpoint)
- [Error Cases](#error-cases)
- [Test Mode Examples](#test-mode-examples)

## Interview Start Endpoint

### Endpoint: POST `/api/v1/interview/start`

#### Example 1: Initial Interview Start (No Previous Recording)

This example shows starting a new interview without any previous question/answer history.

##### Request
```json
{
    "jd": "We are seeking a Senior Python Developer with experience in ML and AWS. The candidate should have strong team leadership skills and experience with containerization.",
    "resume": [
        {
            "question": "Technical Skills",
            "answer": "Python, TensorFlow, AWS, Docker"
        },
        {
            "question": "Experience",
            "answer": "Led a team of 5 developers in building ML pipelines"
        }
    ],
    "qna_history": [],
    "latest_wav_file_url": null,
    "saved_tts_file_url": [
        "https://example.com/upload/tts1",
        "https://example.com/upload/tts2"
    ]
}
```

##### Response
```json
{
    "status": "success",
    "converted_text_with_stt": null,
    "text_from_tts": [
        "Tell me about your experience implementing ML pipelines in Python.",
        "How do you approach team leadership challenges?"
    ],
    "talker": [0, 1]
}
```
> Note: talker `0` indicates strict interviewer, `1` indicates friendly interviewer

#### Example 2: First Answer Submission

This example shows submitting the first answer and getting the next question.

##### Request
```json
{
    "jd": "Same JD as above...",
    "resume": [
        {
            "question": "Technical Skills",
            "answer": "Python, TensorFlow, AWS, Docker"
        },
        {
            "question": "Experience",
            "answer": "Led a team of 5 developers in building ML pipelines"
        }
    ],
    "qna_history": [
        {
            "question": "Tell me about your experience implementing ML pipelines in Python.",
            "answer": "I developed a scalable ML pipeline using Python and TensorFlow that processed over 1M records daily..."
        }
    ],
    "latest_wav_file_url": "https://example.com/answers/wav1",
    "saved_tts_file_url": ["https://example.com/upload/tts3"]
}
```

##### Response
```json
{
    "status": "success",
    "converted_text_with_stt": "I developed a scalable ML pipeline using Python and TensorFlow that processed over 1M records daily...",
    "text_from_tts": ["Can you describe how you ensured the reliability of your ML pipeline in production?"],
    "talker": [0]
}
```

## Interview Answer Endpoint

### Endpoint: POST `/api/v1/interview/answer`

#### Example 1: Mid-Interview Response (Confident Technical Answer)

##### Request
```json
{
    "jd": "Same JD as above...",
    "resume": [
        {
            "question": "Technical Skills",
            "answer": "Python, TensorFlow, AWS, Docker"
        }
    ],
    "qna_history": [
        {
            "question": "Tell me about your ML pipeline experience...",
            "answer": "Technical response about ML pipeline..."
        },
        {
            "question": "How did you ensure reliability?",
            "answer": "We implemented extensive monitoring using CloudWatch and set up automated failover..."
        }
    ],
    "latest_wav_file_url": "https://example.com/answers/wav2",
    "saved_tts_file_url": ["https://example.com/upload/tts4"]
}
```

##### Response
```json
{
    "status": "success",
    "converted_text_with_stt": "We implemented extensive monitoring using CloudWatch and set up automated failover...",
    "text_from_tts": ["What were some specific challenges you faced during implementation?"],
    "talker": [1]
}
```

#### Example 2: Mid-Interview Response (Showing Signs of Nervousness)

##### Request
```json
{
    "jd": "Same JD as above...",
    "resume": [Same resume as above...],
    "qna_history": [Previous QnA...],
    "latest_wav_file_url": "https://example.com/answers/wav3",
    "saved_tts_file_url": ["https://example.com/upload/tts5"]
}
```

##### Response
```json
{
    "status": "success",
    "converted_text_with_stt": "Um, well, we had some issues with the deployment...",
    "text_from_tts": ["Could you share what you learned from those deployment challenges?"],
    "talker": [1]
}
```

## Interview End Endpoint

### Endpoint: POST `/api/v1/interview/end`

#### Example: Final Interview Assessment

##### Request
```json
{
    "jd": "Same JD as above...",
    "resume": [Same resume as above...],
    "qna_history": [
        {
            "question": "Tell me about your ML pipeline experience...",
            "answer": "Technical response..."
        },
        {
            "question": "How did you ensure reliability?",
            "answer": "Response about monitoring..."
        },
        {
            "question": "What were the challenges?",
            "answer": "Response about challenges..."
        }
    ],
    "preflight_urls": [
        "https://example.com/answers/wav1",
        "https://example.com/answers/wav2",
        "https://example.com/answers/wav3"
    ]
}
```

##### Response
```json
{
    "status": "success",
    "result": {
        "report_content": "Detailed assessment of candidate's responses...",
        "summary": "Interview analysis complete",
        "recommendations": "Ready for next stage"
    }
}
```

## Error Cases

### STT Model Not Available
```json
{
    "status": "error",
    "detail": "STT model not available"
}
```

### Failed to Generate Questions
```json
{
    "status": "error",
    "detail": "Failed to generate questions"
}
```

### Failed to Upload TTS
```json
{
    "status": "error",
    "detail": "Failed to upload TTS for question 1: Connection error"
}
```

## Test Mode Examples

When `STT_TEST_MODE` is enabled:

```json
{
    "status": "success",
    "converted_text_with_stt": "[STT stub] transcribed from input_123.wav",
    "text_from_tts": ["Test question 1"],
    "talker": [1]
}
```

## Response Field Descriptions

### InterviewResponse
- `status`: Success or error status of the request
- `converted_text_with_stt`: Transcribed text from the audio file (null if no audio provided)
- `text_from_tts`: List of generated questions for text-to-speech
- `talker`: List of interviewer types (0 for strict, 1 for friendly) for each question

### EndInterviewResponse
- `status`: Success or error status of the request
- `result`: Object containing:
  - `report_content`: Detailed interview assessment
  - `summary`: Brief summary of the interview
  - `recommendations`: Next steps recommendation

## Notes

1. Interviewer Types:
   - `0`: Strict/formal interviewer for technical questions
   - `1`: Friendly/encouraging interviewer for behavioral questions

2. The interviewer type is determined by:
   - Question content (technical vs behavioral)
   - Candidate's previous responses
   - Signs of confidence or nervousness
   - Overall interview context

3. Audio Files:
   - `latest_wav_file_url`: URL for downloading candidate's answer recording
   - `saved_tts_file_url`: URLs for uploading generated TTS files
   - `preflight_urls`: URLs for downloading all interview recordings in end endpoint