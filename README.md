# MindStage

![버전](https://img.shields.io/badge/version-1.0.0-blue?style=flat-square)
![라이선스](https://img.shields.io/badge/license-MIT-green?style=flat-square)

MindStage는 VR 면접과 AI 평가를 결합한 몰입형 인터뷰 훈련 서비스입니다. 실제 채용 환경을 재현한 VR 씬과 실시간 AI 코치가 질문 생성, 음성 분석, 피드백 리포트를 담당합니다.

## 📚 빠른 링크
- 서비스 소개: https://j12b108.p.ssafy.io/landing/
- 백엔드 Swagger: http://localhost:8080/swagger-ui.html
- AI API 문서: `AI/API_DOCUMENTATION.md`

## ✨ 핵심 가치
- **실감형 훈련**: VR 공간에서 실제 면접관과 마주하는 듯한 경험 제공
- **맞춤형 질문**: JD·자소서·대화 이력을 조합해 GPT-4o-mini가 후속 질문 생성
- **간편 검증**: 모든 파일 입출력을 presigned URL로 처리해 개발·운영 부담 최소화

## 🔧 주요 기능
- 면접 관리: 면접 생성, 꼬리 질문, 종료 후 리포트 요청까지 한 번에 처리
- 자소서·채용공고 관리: VR 면접과 연동되는 직무/이력 컨텍스트 저장
- AI 질문/리포트: GPT-4o-mini 기반 질문 생성, STT/TTS, 최종 보고서 작성
- 감정·의도 분석: KoBERT INT8 모델로 역량 점수 산출 및 대화 톤 파악
- 생체 정보: 심박수·워치 데이터를 수집해 긴장도 추세 확인

## 🕶️ VR 경험
- **VR 씬 구성**: 면접실, 프레젠테이션 룸 등 상황별 씬을 제공하며 사용자 위치·시선을 기반으로 HUD를 제어합니다.
- **컨트롤 인터페이스**: 질문 재생, 답변 녹음, 심박수 확인을 VR 컨트롤러 제스처로 통합했습니다.
- **실시간 피드백**: AI가 감지한 감정/의도를 VR 패널에 시각화하여 즉각적인 코칭을 제공합니다.
- **녹화/리뷰**: 면접 세션을 영상·오디오로 저장해 차후 리플레이 기능과 연계할 수 있습니다.

## 🧱 시스템 개요
- **Spring Boot 백엔드**
  - 인증/인가, 면접·리포트 도메인 로직, 자소서/채용공고/워치 모듈
  - MySQL, Redis, MongoDB, AWS S3 연동
  - FastAPI 연동 전용 WebClient로 AI 모듈 호출
- **FastAPI AI 서버**
  - STT(GMS Whisper), LangChain+GPT-4o-mini 질문 생성, KoBERT 감정/의도, TTS, OCR 모듈화
  - 비동기 구조와 글로벌 캐시로 API 지연을 관리하고 테스트 모드를 제공합니다.

## 🤖 AI 파이프라인
1. **STT**: presigned URL에서 음성을 다운로드해 GMS Whisper로 텍스트 변환 (테스트 스텁 지원)
2. **대화 컨텍스트 구성**: JD OCR, 이력서, 과거 QnA를 Merge하여 LangChain 프롬프트 생성
3. **질문 생성**: GPT-4o-mini가 면접관 타입(엄격/친화)을 분류하고 맞춤 질문을 반환
4. **감정·의도 분석**: KoBERT INT8 모델이 문장별 감정, 답변별 역량 레이블을 산출
5. **TTS**: 질문 텍스트를 GMS TTS로 음성화해 S3에 업로드, VR 씬에서 즉시 재생
6. **리포트 작성**: 모든 점수·감정·QnA 기록을 기반으로 450-500자 피드백 생성

## 🔌 API 개요
| Endpoint | 설명 |
| --- | --- |
| `POST /api/v1/interview/start` | JD 기반 초기 질문 생성, TTS URL 반환 |
| `POST /api/v1/interview/answer` | 음성/텍스트 답변 처리 후 후속 질문 제공 |
| `POST /api/v1/interview/end` | 전체 세션을 요약해 리포트 반환 |
자세한 요청/응답 및 에러 케이스는 `AI/API_DOCUMENTATION.md`를 참고하세요.

## 🚀 실행 방법
필수 요구 사항: Java 17, Python 3.10+, MySQL·Redis·MongoDB 실행, AWS S3 자격정보.

```bash
# 백엔드
cd be
cp example.env .env  # 누락 시 실행 에러 예방
./gradlew bootRun --args='--spring.profiles.active=local'
```

```bash
# AI 서버
cd AI
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn main:app --reload
```

양쪽 서버가 모두 기동되어야 VR 클라이언트와 API가 정상 동작합니다.

## 🔐 필수 환경 변수
- `JWT_SECRET`
- `MYSQL_DATABASE`, `MYSQL_USER`, `MYSQL_PASSWORD`
- `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`
- `REDIS_HOST`, `REDIS_PORT`
- `MONGODB_HOST`, `MONGODB_PORT`, `MONGODB_DATABASE`
- `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_S3_BUCKET`
- `AI_FASTAPI_BASE_URL`

누락 시 인증 실패 또는 외부 API 호출 오류가 발생할 수 있으므로 실행 전에 반드시 검증하세요.

## 👥 팀
- **Backend**: 면접/리포트/자소서 도메인, 인증·보안, 데이터 관리
- **AI**: STT/TTS, 질문 생성, 감정·의도 분석, 리포트 파이프라인
- **VR & UX**: 씬 구성, 컨트롤 UX, 심박·음성 시각화, 사용자 리플레이 기능
