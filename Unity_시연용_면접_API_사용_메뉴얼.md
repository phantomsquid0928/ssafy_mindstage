# Unity 시연용 면접 API 사용 메뉴얼

## 📋 목차

1. [개요](#개요)
2. [전체 플로우](#전체-플로우)
3. [API 엔드포인트 상세](#api-엔드포인트-상세)
4. [C# 예제 코드](#c-예제-코드)
5. [에러 처리](#에러-처리)
6. [주의사항](#주의사항)

---

## 개요

### 시연용 면접이란?
- **1분 자기소개** 시연용 면접
- 고정된 질문 1개: "1분 자기소개 해주세요"
- 자소서(Resume) 없이 바로 시작 가능
- 기업 ID(companyId)만 제공하면 됨

### 특징
- ✅ 동기 처리 (즉시 응답, 대기 불필요)
- ✅ 질문 1개 (단순 플로우)
- ✅ 꼬리질문 지원
- ✅ 리포트 생성 지원

---

## 전체 플로우

```
1. 시연용 면접 생성
   POST /api/Interview/demo/create?companyId=1
   ↓
2. 면접 시작 (질문 가져오기)
   GET /api/Interview/{interviewId}/questions/presigned-urls
   ↓
3. 답변 등록 및 꼬리질문 생성
   POST /api/Interview/related
   ↓
4. 면접 종료 및 리포트 생성
   POST /api/Interview/end
```

---

## API 엔드포인트 상세

### 1. 시연용 면접 생성

#### 엔드포인트
```
POST /api/Interview/demo/create?companyId={companyId}
```

#### 요청
- **Method:** POST
- **URL:** `/api/Interview/demo/create`
- **Query Parameter:**
  - `companyId` (필수): 기업 ID (예: 1)
- **Headers:**
  - `Authorization: Bearer {token}` (인증 토큰)
  - `Content-Type: application/json`

#### 응답
```json
{
  "success": true,
  "data": {
    "interviewId": 123,
    "questionId": 456,
    "questionPresignedUrl": "https://s3.amazonaws.com/bucket/interviews/demo/intro_question.wav?X-Amz-Algorithm=..."
  }
}
```

---

### 2. 면접 시작 (질문 가져오기)

#### 엔드포인트
```
GET /api/Interview/{interviewId}/questions/presigned-urls
```

#### 요청
- **Method:** GET
- **URL:** `/api/Interview/{interviewId}/questions/presigned-urls`
- **Path Parameter:**
  - `interviewId`: Step 1에서 받은 interviewId
- **Headers:**
  - `Authorization: Bearer {token}`

#### 응답
```json
{
  "success": true,
  "data": [
    {
      "interviewQuestionId": 456,
      "preSignedUrl": "https://s3.amazonaws.com/bucket/interviews/demo/intro_question.wav?X-Amz-Algorithm=...",
      "difficult": "LAX"
    }
  ]
}
```

---

### 3-1. Presigned URL 발급 (답변 오디오 업로드용)

#### 엔드포인트
```
POST /api/Interview/presigned-url?fileName={fileName}
```

#### 요청
- **Method:** POST
- **URL:** `/api/Interview/presigned-url`
- **Query Parameter:**
  - `fileName`: 파일명 (예: "answer.wav")
- **Headers:**
  - `Authorization: Bearer {token}`

#### 응답
```json
{
  "success": true,
  "data": {
    "presignedUrl": "https://s3.amazonaws.com/bucket/interviews/audio/answer.wav?X-Amz-Algorithm=...",
    "s3Key": "interviews/audio/uuid_answer.wav",
    "expirationSeconds": 900
  }
}
```

#### S3에 파일 업로드
- **Method:** PUT
- **URL:** `{presignedUrl}` (응답에서 받은 값)
- **Headers:**
  - `Content-Type: audio/wav`
- **Body:** 오디오 파일 바이너리

---

### 3-2. 답변 등록 및 꼬리질문 생성

#### 엔드포인트
```
POST /api/Interview/related
```

#### 요청
- **Method:** POST
- **URL:** `/api/Interview/related`
- **Headers:**
  - `Authorization: Bearer {token}`
  - `Content-Type: application/json`
- **Body:**
```json
{
  "questionId": 456,
  "s3Key": "interviews/audio/uuid_answer.wav"
}
```

#### 응답
```json
{
  "success": true,
  "data": {
    "questionId": 789,
    "preSignedUrl": "https://s3.amazonaws.com/bucket/interviews/questions/related_question.wav?X-Amz-Algorithm=...",
    "content": "그 경험을 통해 무엇을 배우셨나요?",
    "difficult": "LAX"
  }
}
```

---

### 4-1. Presigned URL 발급 (전체 녹화 파일 업로드용)

#### 엔드포인트
```
POST /api/Interview/presigned-url?fileName={fileName}
```

**Step 3-1과 동일한 엔드포인트 사용**

---

### 4-2. 면접 종료 및 리포트 생성

#### 엔드포인트
```
POST /api/Interview/end
```

#### 요청
- **Method:** POST
- **URL:** `/api/Interview/end`
- **Headers:**
  - `Authorization: Bearer {token}`
  - `Content-Type: application/json`
- **Body:**
```json
{
  "interviewId": 123,
  "s3Key": "interviews/audio/uuid_final.wav",
  "companyId": 1
}
```

**⚠️ 중요: `companyId`는 필수입니다!**

#### 응답
```json
{
  "success": true
}
```

---

## C# 예제 코드

### 공통 유틸리티 클래스

```csharp
using System;
using System.Collections;
using System.Text;
using UnityEngine;
using UnityEngine.Networking;

public class InterviewApiService
{
    private string baseUrl = "https://your-api-server.com"; // 실제 서버 URL로 변경
    private string authToken; // 인증 토큰

    public InterviewApiService(string token)
    {
        authToken = token;
    }

    // 공통 HTTP 요청 메서드
    private IEnumerator SendRequest<T>(string method, string url, object body, System.Action<T> onSuccess, System.Action<string> onError)
    {
        using (UnityWebRequest request = new UnityWebRequest(url, method))
        {
            // 헤더 설정
            request.SetRequestHeader("Authorization", $"Bearer {authToken}");
            request.SetRequestHeader("Content-Type", "application/json");

            // Body 설정
            if (body != null)
            {
                string jsonBody = JsonUtility.ToJson(body);
                byte[] bodyRaw = Encoding.UTF8.GetBytes(jsonBody);
                request.uploadHandler = new UploadHandlerRaw(bodyRaw);
            }

            request.downloadHandler = new DownloadHandlerBuffer();

            yield return request.SendWebRequest();

            if (request.result == UnityWebRequest.Result.Success)
            {
                try
                {
                    ApiResponse<T> response = JsonUtility.FromJson<ApiResponse<T>>(request.downloadHandler.text);
                    if (response.success)
                    {
                        onSuccess?.Invoke(response.data);
                    }
                    else
                    {
                        onError?.Invoke(response.message ?? "Unknown error");
                    }
                }
                catch (Exception e)
                {
                    onError?.Invoke($"JSON parsing error: {e.Message}");
                }
            }
            else
            {
                onError?.Invoke($"HTTP Error: {request.error} (Status: {request.responseCode})");
            }
        }
    }

    // S3 파일 업로드
    private IEnumerator UploadToS3(string presignedUrl, byte[] audioData, System.Action onSuccess, System.Action<string> onError)
    {
        using (UnityWebRequest request = UnityWebRequest.Put(presignedUrl, audioData))
        {
            request.SetRequestHeader("Content-Type", "audio/wav");
            yield return request.SendWebRequest();

            if (request.result == UnityWebRequest.Result.Success)
            {
                onSuccess?.Invoke();
            }
            else
            {
                onError?.Invoke($"S3 Upload Error: {request.error} (Status: {request.responseCode})");
            }
        }
    }
}
```

### 응답 DTO 클래스

```csharp
[Serializable]
public class ApiResponse<T>
{
    public bool success;
    public T data;
    public string message;
}

[Serializable]
public class DemoInterviewResponse
{
    public long interviewId;
    public long questionId;
    public string questionPresignedUrl;
}

[Serializable]
public class InterviewQuestionResponse
{
    public long interviewQuestionId;
    public string preSignedUrl;
    public string difficult;
}

[Serializable]
public class PresignedUrlResponse
{
    public string presignedUrl;
    public string s3Key;
    public int expirationSeconds;
}

[Serializable]
public class RelatedQuestionResponse
{
    public long questionId;
    public string preSignedUrl;
    public string content;
    public string difficult;
}

[Serializable]
public class InterviewReplyRequest
{
    public long questionId;
    public string s3Key;
}

[Serializable]
public class InterviewEndRequest
{
    public long interviewId;
    public string s3Key;
    public long companyId; // ⚠️ 필수
}
```

### 1. 시연용 면접 생성

```csharp
public IEnumerator CreateDemoInterview(long companyId, System.Action<DemoInterviewResponse> onSuccess, System.Action<string> onError)
{
    string url = $"{baseUrl}/api/Interview/demo/create?companyId={companyId}";
    yield return SendRequest<DemoInterviewResponse>("POST", url, null, onSuccess, onError);
}

// 사용 예시
void StartDemoInterview()
{
    StartCoroutine(apiService.CreateDemoInterview(
        companyId: 1,
        onSuccess: (response) =>
        {
            Debug.Log($"면접 생성 성공! InterviewId: {response.interviewId}, QuestionId: {response.questionId}");
            // 다음 단계로 진행
            StartCoroutine(GetQuestions(response.interviewId));
        },
        onError: (error) =>
        {
            Debug.LogError($"면접 생성 실패: {error}");
        }
    ));
}
```

### 2. 면접 시작 (질문 가져오기)

```csharp
public IEnumerator GetQuestions(long interviewId, System.Action<InterviewQuestionResponse[]> onSuccess, System.Action<string> onError)
{
    string url = $"{baseUrl}/api/Interview/{interviewId}/questions/presigned-urls";
    yield return SendRequest<InterviewQuestionResponse[]>("GET", url, null, onSuccess, onError);
}

// 사용 예시
IEnumerator GetQuestions(long interviewId)
{
    yield return apiService.GetQuestions(
        interviewId,
        onSuccess: (questions) =>
        {
            if (questions.Length > 0)
            {
                var question = questions[0];
                Debug.Log($"질문 받기 성공! QuestionId: {question.interviewQuestionId}");
                // 오디오 다운로드 및 재생
                StartCoroutine(DownloadAndPlayAudio(question.preSignedUrl));
            }
        },
        onError: (error) =>
        {
            Debug.LogError($"질문 받기 실패: {error}");
        }
    );
}
```

### 3-1. Presigned URL 발급 및 S3 업로드

```csharp
public IEnumerator GetPresignedUrl(string fileName, System.Action<PresignedUrlResponse> onSuccess, System.Action<string> onError)
{
    string url = $"{baseUrl}/api/Interview/presigned-url?fileName={fileName}";
    yield return SendRequest<PresignedUrlResponse>("POST", url, null, onSuccess, onError);
}

// 사용 예시
IEnumerator UploadAnswerAudio(byte[] audioData, long questionId)
{
    // 1. Presigned URL 발급
    string fileName = $"answer_{DateTime.Now.Ticks}.wav";
    PresignedUrlResponse uploadInfo = null;
    
    yield return apiService.GetPresignedUrl(
        fileName,
        onSuccess: (response) =>
        {
            uploadInfo = response;
        },
        onError: (error) =>
        {
            Debug.LogError($"Presigned URL 발급 실패: {error}");
        }
    );

    if (uploadInfo == null) yield break;

    // 2. S3에 업로드
    bool uploadSuccess = false;
    yield return apiService.UploadToS3(
        uploadInfo.presignedUrl,
        audioData,
        onSuccess: () =>
        {
            uploadSuccess = true;
        },
        onError: (error) =>
        {
            Debug.LogError($"S3 업로드 실패: {error}");
        }
    );

    if (!uploadSuccess) yield break;

    // 3. 답변 등록
    yield return SubmitAnswer(questionId, uploadInfo.s3Key);
}
```

### 3-2. 답변 등록 및 꼬리질문 생성

```csharp
public IEnumerator SubmitAnswer(long questionId, string s3Key, System.Action<RelatedQuestionResponse> onSuccess, System.Action<string> onError)
{
    string url = $"{baseUrl}/api/Interview/related";
    InterviewReplyRequest request = new InterviewReplyRequest
    {
        questionId = questionId,
        s3Key = s3Key
    };
    yield return SendRequest<RelatedQuestionResponse>("POST", url, request, onSuccess, onError);
}

// 사용 예시
IEnumerator SubmitAnswer(long questionId, string s3Key)
{
    yield return apiService.SubmitAnswer(
        questionId,
        s3Key,
        onSuccess: (relatedQuestion) =>
        {
            Debug.Log($"꼬리질문 받기 성공! QuestionId: {relatedQuestion.questionId}, Content: {relatedQuestion.content}");
            // 꼬리질문 오디오 다운로드 및 재생
            StartCoroutine(DownloadAndPlayAudio(relatedQuestion.preSignedUrl));
        },
        onError: (error) =>
        {
            Debug.LogError($"답변 등록 실패: {error}");
        }
    );
}
```

### 4. 면접 종료

```csharp
public IEnumerator EndInterview(long interviewId, string s3Key, long companyId, System.Action onSuccess, System.Action<string> onError)
{
    string url = $"{baseUrl}/api/Interview/end";
    InterviewEndRequest request = new InterviewEndRequest
    {
        interviewId = interviewId,
        s3Key = s3Key,
        companyId = companyId // ⚠️ 필수
    };
    yield return SendRequest<object>("POST", url, request, (data) => onSuccess?.Invoke(), onError);
}

// 사용 예시
IEnumerator EndInterview(long interviewId, byte[] finalAudioData, long companyId)
{
    // 1. Presigned URL 발급
    string fileName = $"final_{DateTime.Now.Ticks}.wav";
    PresignedUrlResponse uploadInfo = null;
    
    yield return apiService.GetPresignedUrl(
        fileName,
        onSuccess: (response) => { uploadInfo = response; },
        onError: (error) => { Debug.LogError($"Presigned URL 발급 실패: {error}"); }
    );

    if (uploadInfo == null) yield break;

    // 2. S3에 업로드
    bool uploadSuccess = false;
    yield return apiService.UploadToS3(
        uploadInfo.presignedUrl,
        finalAudioData,
        onSuccess: () => { uploadSuccess = true; },
        onError: (error) => { Debug.LogError($"S3 업로드 실패: {error}"); }
    );

    if (!uploadSuccess) yield break;

    // 3. 면접 종료
    yield return apiService.EndInterview(
        interviewId,
        uploadInfo.s3Key,
        companyId, // ⚠️ 필수
        onSuccess: () =>
        {
            Debug.Log("면접 종료 성공! 리포트 생성 완료.");
        },
        onError: (error) =>
        {
            Debug.LogError($"면접 종료 실패: {error}");
        }
    );
}
```

### 전체 플로우 예시

```csharp
public class DemoInterviewController : MonoBehaviour
{
    private InterviewApiService apiService;
    private long interviewId;
    private long questionId;
    private long companyId = 1; // 시연용 회사 ID

    void Start()
    {
        // 인증 토큰 설정 (실제로는 로그인 후 받은 토큰 사용)
        string token = "your-auth-token";
        apiService = new InterviewApiService(token);

        // 시연용 면접 시작
        StartCoroutine(StartDemoInterview());
    }

    IEnumerator StartDemoInterview()
    {
        // Step 1: 시연용 면접 생성
        yield return apiService.CreateDemoInterview(
            companyId,
            onSuccess: (response) =>
            {
                interviewId = response.interviewId;
                questionId = response.questionId;
                Debug.Log($"면접 생성 완료! InterviewId: {interviewId}");
                StartCoroutine(GetQuestion());
            },
            onError: (error) => Debug.LogError($"면접 생성 실패: {error}")
        );
    }

    IEnumerator GetQuestion()
    {
        // Step 2: 질문 가져오기
        yield return apiService.GetQuestions(
            interviewId,
            onSuccess: (questions) =>
            {
                if (questions.Length > 0)
                {
                    var question = questions[0];
                    Debug.Log($"질문: {question.preSignedUrl}");
                    // 오디오 재생 로직
                    StartCoroutine(PlayQuestion(question.preSignedUrl));
                }
            },
            onError: (error) => Debug.LogError($"질문 받기 실패: {error}")
        );
    }

    IEnumerator PlayQuestion(string audioUrl)
    {
        // 질문 오디오 재생
        // ... 오디오 재생 로직 ...
        
        // 사용자 답변 녹음 시작
        yield return new WaitForSeconds(60f); // 1분 대기
        
        // 답변 오디오 녹음 완료 후 업로드
        byte[] answerAudio = GetRecordedAudio(); // 녹음된 오디오 가져오기
        yield return UploadAndSubmitAnswer(answerAudio, questionId);
    }

    IEnumerator UploadAndSubmitAnswer(byte[] audioData, long qId)
    {
        // Step 3-1: Presigned URL 발급
        string fileName = $"answer_{DateTime.Now.Ticks}.wav";
        PresignedUrlResponse uploadInfo = null;
        
        yield return apiService.GetPresignedUrl(
            fileName,
            onSuccess: (response) => { uploadInfo = response; },
            onError: (error) => Debug.LogError($"Presigned URL 발급 실패: {error}")
        );

        if (uploadInfo == null) yield break;

        // Step 3-2: S3 업로드
        bool uploadSuccess = false;
        yield return apiService.UploadToS3(
            uploadInfo.presignedUrl,
            audioData,
            onSuccess: () => { uploadSuccess = true; },
            onError: (error) => Debug.LogError($"S3 업로드 실패: {error}")
        );

        if (!uploadSuccess) yield break;

        // Step 3-3: 답변 등록 및 꼬리질문 받기
        yield return apiService.SubmitAnswer(
            qId,
            uploadInfo.s3Key,
            onSuccess: (relatedQuestion) =>
            {
                Debug.Log($"꼬리질문: {relatedQuestion.content}");
                // 꼬리질문 재생 및 답변
                StartCoroutine(PlayRelatedQuestion(relatedQuestion));
            },
            onError: (error) => Debug.LogError($"답변 등록 실패: {error}")
        );
    }

    IEnumerator PlayRelatedQuestion(RelatedQuestionResponse question)
    {
        // 꼬리질문 오디오 재생
        // ... 오디오 재생 로직 ...
        
        // 답변 녹음
        yield return new WaitForSeconds(60f);
        
        // 면접 종료
        byte[] finalAudio = GetFinalRecordedAudio();
        yield return EndDemoInterview(finalAudio);
    }

    IEnumerator EndDemoInterview(byte[] finalAudio)
    {
        // Step 4-1: Presigned URL 발급
        string fileName = $"final_{DateTime.Now.Ticks}.wav";
        PresignedUrlResponse uploadInfo = null;
        
        yield return apiService.GetPresignedUrl(
            fileName,
            onSuccess: (response) => { uploadInfo = response; },
            onError: (error) => Debug.LogError($"Presigned URL 발급 실패: {error}")
        );

        if (uploadInfo == null) yield break;

        // Step 4-2: S3 업로드
        bool uploadSuccess = false;
        yield return apiService.UploadToS3(
            uploadInfo.presignedUrl,
            finalAudio,
            onSuccess: () => { uploadSuccess = true; },
            onError: (error) => Debug.LogError($"S3 업로드 실패: {error}")
        );

        if (!uploadSuccess) yield break;

        // Step 4-3: 면접 종료
        yield return apiService.EndInterview(
            interviewId,
            uploadInfo.s3Key,
            companyId, // ⚠️ 필수
            onSuccess: () =>
            {
                Debug.Log("면접 종료 완료! 리포트 생성되었습니다.");
            },
            onError: (error) => Debug.LogError($"면접 종료 실패: {error}")
        );
    }

    // 헬퍼 메서드들
    private byte[] GetRecordedAudio() { /* 녹음된 오디오 반환 */ return null; }
    private byte[] GetFinalRecordedAudio() { /* 전체 녹화 오디오 반환 */ return null; }
}
```

---

## 에러 처리

### HTTP 상태 코드

| 상태 코드 | 의미 | 처리 방법 |
|----------|------|----------|
| 200 | 성공 | 정상 처리 |
| 400 | 잘못된 요청 | 요청 파라미터 확인 |
| 401 | 인증 실패 | 토큰 갱신 필요 |
| 403 | 권한 없음 | 권한 확인 |
| 404 | 리소스 없음 | ID 확인 |
| 409 | 충돌 | 상태 확인 |
| 500 | 서버 오류 | 재시도 또는 문의 |

### 에러 응답 형식

```json
{
  "success": false,
  "message": "에러 메시지"
}
```

### 에러 처리 예시

```csharp
yield return apiService.CreateDemoInterview(
    companyId,
    onSuccess: (response) => { /* 성공 처리 */ },
    onError: (error) =>
    {
        if (error.Contains("401"))
        {
            // 인증 토큰 갱신
            RefreshToken();
        }
        else if (error.Contains("404"))
        {
            // 리소스 없음 - ID 확인
            Debug.LogError("면접 또는 질문을 찾을 수 없습니다.");
        }
        else
        {
            // 기타 에러
            Debug.LogError($"에러 발생: {error}");
        }
    }
);
```

---

## 주의사항

### 1. companyId 전달
- ✅ **시연용 면접 생성 시**: Query Parameter로 전달
- ✅ **면접 종료 시**: Request Body로 전달 (필수)

### 2. S3 파일 업로드
- ✅ Presigned URL 발급 후 **PUT 요청**으로 업로드
- ✅ `Content-Type: audio/wav` 헤더 필수
- ✅ 업로드 후 `s3Key`를 다음 단계에서 사용

### 3. 오디오 파일 형식
- ✅ 모든 오디오 파일은 `.wav` 형식
- ✅ 파일명에 타임스탬프 포함 권장 (중복 방지)

### 4. 인증 토큰
- ✅ 모든 요청에 `Authorization: Bearer {token}` 헤더 필요
- ✅ 토큰 만료 시 갱신 필요

### 5. 질문 개수
- ✅ 시연용 면접: **1개** (고정 질문)
- ✅ 일반 면접: 5개

### 6. 면접 상태
- ✅ 생성 시: `NOT_STARTED`
- ✅ 시작 시: `IN_PROGRESS`
- ✅ 종료 시: `COMPLETED`

---

## 테스트 체크리스트

- [ ] 시연용 면접 생성 성공
- [ ] 질문 가져오기 성공
- [ ] 질문 오디오 재생 성공
- [ ] 답변 오디오 녹음 성공
- [ ] S3 업로드 성공
- [ ] 답변 등록 및 꼬리질문 받기 성공
- [ ] 꼬리질문 오디오 재생 성공
- [ ] 전체 녹화 파일 업로드 성공
- [ ] 면접 종료 성공 (companyId 포함)
- [ ] 리포트 생성 확인

---

## 문의사항

API 사용 중 문제가 발생하면 백엔드 팀에 문의하세요.

**주요 확인 사항:**
- 인증 토큰 유효성
- companyId 유효성
- S3 파일 업로드 성공 여부
- 네트워크 연결 상태

