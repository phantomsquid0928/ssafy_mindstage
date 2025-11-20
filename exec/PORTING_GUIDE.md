# 포팅 가이드 (Porting Guide)

## 프로젝트 개요

본 프로젝트는 AI 기반 VR 면접 서비스로, 다음과 같은 구조로 구성되어 있습니다:

- **Frontend**: React 18, TypeScript, Vite
- **Backend**: Spring Boot 3.5.7 (Java 17, JPA, MySQL)
- **AI Service**: Python, Fast API, ChatGPT API
- **Database**: MySQL 8.0, Redis, MongoDB
- **CI/CD**: Jenkins + Docker Compose

---

## 1. 시스템 요구사항

### 필수 소프트웨어

- **Docker**: 최신 버전
- **Docker Compose**: v3.8 이상
- **Java**: OpenJDK 17 (백엔드 로컬 빌드용)
- **Node.js**: 18.x 이상 (프론트엔드 로컬 개발용)
- **Python**: (AI 서비스 로컬 개발용)

### 서버 스펙 권장사항

- **CPU**: 4코어 이상
- **RAM**: 8GB 이상
- **Storage**: 20GB 이상 여유 공간

---

## 2. 환경 설정

### 2.1 환경 변수 파일 생성

프로젝트 루트에 `.env.dev` 파일을 생성하고 다음 항목들을 설정하세요:

```bash
MySQL 데이터베이스 설정
- `DB_HOST=mysql` (컨테이너 이름)
- `DB_PORT=3306`
- `DB_NAME=mindDB`
- `DB_USER=hdh`
- `DB_PASSWORD=`

MongoDB 설정
- `MONGODB_HOST=mongodb` (컨테이너 이름)
- `MONGODB_PORT=27017`
- `MONGODB_DATABASE=mindDB`
- `MONGODB_USERNAME=admin`
- `MONGODB_PASSWORD=""` (따옴표 포함)

Redis 설정
- `REDIS_HOST=redis` (컨테이너 이름)
- `REDIS_PORT=6379`
- `REDIS_PASSWORD=`

로그 설정
- `SPRING_LOG_PATH=/app/logs/spring.log`

AWS 설정
- `AWS_ACCESS_KEY_ID=`
- `AWS_SECRET_ACCESS_KEY=`
- `AWS_REGION=ap-northeast-2`
- `S3_BUCKET_NAME=mindstage-bucket`

AI 서비스 설정
- `AI_FASTAPI_BASE_URL=` (공백 주의)

Google FCM 설정
- `GOOGLE_APPLICATION_CREDENTIALS=/srv/mindstagefcm.json`

Docker Compose 환경 변수

Spring 서비스 환경 변수
- `SPRING_PROFILES_ACTIVE=dev` (Docker Compose에서 직접 설정)
- `TZ=Asia/Seoul` (Docker Compose에서 직접 설정)
- `env_file`: `.env` (환경 변수 파일 참조)

애플리케이션 설정 파일 내 환경 변수

JWT 설정 (application.yml)
- `JWT_SECRET`: JWT 토큰 암호화 키 (기본값: `SET_YOUR_JWT_SECRET`)
- **설정 파일**: `be/src/main/resources/application.yml`

로컬 환경 (application-local.yml)
- `MYSQL_DATABASE`: MySQL 데이터베이스 이름
- `MYSQL_USER`: MySQL 사용자 이름
- `MYSQL_PASSWORD`: MySQL 비밀번호
- `REDIS_HOST`: Redis 호스트 (기본값: `localhost`)
- `REDIS_PORT`: Redis 포트 (기본값: `6379`)
- `REDIS_PASSWORD`: Redis 비밀번호 (기본값: 빈 문자열)
- `MONGODB_HOST`: MongoDB 호스트 (기본값: `localhost`)
- `MONGODB_PORT`: MongoDB 포트 (기본값: `27017`)
- `MONGODB_DATABASE`: MongoDB 데이터베이스 이름
- `AI_FASTAPI_BASE_URL`: AI 서비스 URL (기본값: `http://localhost:8000`)

개발 환경 (application-dev.yml)
- 환경 변수 기반으로 설정됨 (`.env` 파일의 값 사용)
- `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`
- `REDIS_HOST`, `REDIS_PORT`, `REDIS_PASSWORD`
- `MONGODB_HOST`, `MONGODB_PORT`, `MONGODB_DATABASE`, `MONGODB_USERNAME`, `MONGODB_PASSWORD`
- `AI_FASTAPI_BASE_URL`: AI 서비스 URL
- `SPRING_LOG_PATH`: 로그 파일 경로

# Core web framework & API
fastapi==0.120.0
pydantic==2.6.1
uvicorn==0.27.1
python-multipart==0.0.9
typing-extensions>=4.12.0
python-dotenv==1.2.1
requests>=2.32.2
httpx==0.28.1

# AI/ML - LangChain & LLM
langchain==0.2.17
langchain-community==0.2.19
langchain-core>=0.2.43
langchain-text-splitters>=0.2.4
openai>=2.0.0

# AI/ML - PyTorch & NLP
# Pin PyTorch to 2.3.x for compatibility with quantized models and CUDA 12.1
torch>=2.3.0,<2.5.0
transformers>=4.40.0,<4.60.0
tokenizers>=0.19.0
safetensors>=0.4.0
# KoBERT for Korean language model
kobert_transformers>=0.6.0

# AI/ML - Audio Processing
gTTS==2.5.1
librosa>=0.10.0
soundfile>=0.12.0

# OCR & Document Processing
pytesseract==0.3.10
Pillow==10.2.0
pdf2image==1.16.3
fpdf2==2.7.8

# Data & Visualization
numpy>=1.26.0,<2.0.0

# Web Automation (for testing/scraping)
selenium>=4.0.0

# System dependencies (install via OS package manager):
# - tesseract-ocr (Ubuntu: sudo apt-get install tesseract-ocr tesseract-ocr-kor tesseract-ocr-eng)
# - poppler-utils (Ubuntu: sudo apt-get install poppler-utils)
```

---

## 3. 데이터베이스 접속 정보

### 3.1 MySQL

**Docker Compose 설정**

- **이미지**: `mysql:8.0`
- **컨테이너 이름**: `mysql`
- **외부 호스트**: `localhost` (컨테이너 내부: `mysql`)
- **포트**: `3306:3306` (호스트:컨테이너)
- **데이터베이스**: `mindDB`
- **루트 사용자**: `root`
- **루트 비밀번호**: (설정 필요)
- **일반 사용자**: `hdh`
- **일반 사용자 비밀번호**: (설정 필요)
- **볼륨 경로**: `/srv/data/mysql:/var/lib/mysql`
- **네트워크**: `backend-net`
- **타임존**: `Asia/Seoul`
- **재시작 정책**: `unless-stopped`

**로컬 환경 연결 정보 (application-local.yml)**

- **URL**: `jdbc:mysql://localhost:3306/${MYSQL_DATABASE:}?serverTimezone=Asia/Seoul&characterEncoding=UTF-8&useSSL=false&allowPublicKeyRetrieval=true`
- **드라이버**: `com.mysql.cj.jdbc.Driver`
- **사용자**: `${MYSQL_USER}` (환경 변수)
- **비밀번호**: `${MYSQL_PASSWORD}` (환경 변수)

**개발 환경 연결 정보 (application-dev.yml, .env 파일 사용)**

- **URL**: `jdbc:mysql://${DB_HOST}:${DB_PORT}/${DB_NAME}?useSSL=false&allowPublicKeyRetrieval=true&characterEncoding=UTF-8&serverTimezone=Asia/Seoul`
- **드라이버**: `com.mysql.cj.jdbc.Driver`
- **사용자**: `${DB_USER}` (`.env` 파일에서 설정)
- **비밀번호**: `${DB_PASSWORD}` (`.env` 파일에서 설정)
- **호스트**: `${DB_HOST}` (`.env` 파일에서 설정)
- **포트**: `${DB_PORT}` (`.env` 파일에서 설정)
- **데이터베이스**: `${DB_NAME}` (`.env` 파일에서 설정)

### 3.2 Redis

**Docker Compose 설정**

- **이미지**: `redis:7-alpine`
- **컨테이너 이름**: `redis`
- **외부 호스트**: `localhost` (컨테이너 내부: `redis`)
- **포트**: `6379:6379` (호스트:컨테이너)
- **비밀번호**: (설정 필요)
- **볼륨 경로**: `/srv/cache/redis:/data`
- **명령어**: `redis-server --requirepass <비밀번호>`
- **네트워크**: `backend-net`
- **재시작 정책**: `unless-stopped`

**로컬 환경 연결 정보 (application-local.yml)**

- **호스트**: `${REDIS_HOST:localhost}` (기본값: `localhost`)
- **포트**: `${REDIS_PORT:6379}` (기본값: `6379`)
- **비밀번호**: `${REDIS_PASSWORD:}` (기본값: 빈 문자열)

**개발 환경 연결 정보 (application-dev.yml, .env 파일 사용)**

- **호스트**: `${REDIS_HOST}` (`.env` 파일에서 설정)
- **포트**: `${REDIS_PORT}` (`.env` 파일에서 설정)
- **비밀번호**: `${REDIS_PASSWORD}` (`.env` 파일에서 설정)

### 3.3 MongoDB

**Docker Compose 설정**

- **이미지**: `mongo:7.0`
- **컨테이너 이름**: `mongodb`
- **외부 호스트**: `localhost` (컨테이너 내부: `mongodb`)
- **포트**: `27017:27017` (호스트:컨테이너)
- **루트 사용자**: `admin`
- **루트 비밀번호**: (설정 필요)
- **데이터베이스**: `mindDB` (초기화 데이터베이스)
- **볼륨 경로**: `/srv/data/mongodb:/data/db`
- **네트워크**: `backend-net`
- **재시작 정책**: `always`

**로컬 환경 연결 정보 (application-local.yml)**

- **호스트**: `${MONGODB_HOST:localhost}` (기본값: `localhost`)
- **포트**: `${MONGODB_PORT:27017}` (기본값: `27017`)
- **데이터베이스**: `${MONGODB_DATABASE:}` (환경 변수)
- **인증 데이터베이스**: `admin`
- **사용자**: 주석 처리됨 (선택 사항)
- **비밀번호**: 주석 처리됨 (선택 사항)

**개발 환경 연결 정보 (application-dev.yml, .env 파일 사용)**

- **호스트**: `${MONGODB_HOST}` (`.env` 파일에서 설정)
- **포트**: `${MONGODB_PORT}` (`.env` 파일에서 설정)
- **데이터베이스**: `${MONGODB_DATABASE}` (`.env` 파일에서 설정)
- **인증 데이터베이스**: `admin`
- **사용자**: `${MONGODB_USERNAME}` (`.env` 파일에서 설정)
- **비밀번호**: `${MONGODB_PASSWORD}` (`.env` 파일에서 설정, 따옴표 포함)

## 4. 프로퍼티 파일 목록

### 4.1 백엔드 프로퍼티 파일

#### 메인 설정 파일

- **파일 경로**: `be/src/main/resources/application.yml`
- **설명**: Spring Boot 메인 설정 파일
- **주요 내용**:
  - 애플리케이션 이름
  - 서버 포트 및 컨텍스트 경로
  - JWT 설정
  - AWS 설정
  - SpringDoc (Swagger) 설정

#### 프로파일별 설정 파일

- **파일 경로**: `be/src/main/resources/application-local.yml`
- **설명**: 로컬 개발 환경 설정
- **주요 내용**:

  - MySQL 데이터소스 설정
  - JPA/Hibernate 설정
  - Redis 연결 설정
  - MongoDB 연결 설정
  - AI 서비스 URL 설정

- **파일 경로**: `be/src/main/resources/application-dev.yml`
- **설명**: 개발 서버 환경 설정
- **주요 내용**:
  - MySQL 데이터소스 설정 (환경 변수 기반)
  - JPA/Hibernate 설정
  - Redis 연결 설정 (환경 변수 기반)
  - MongoDB 연결 설정 (환경 변수 기반)
  - 로깅 설정
  - Spring Actuator 및 Prometheus 설정
  - AI 서비스 URL 설정

#### 빌드 설정 파일

- **파일 경로**: `be/build.gradle`
- **설명**: Gradle 빌드 설정 및 의존성 관리
- **주요 내용**:

  - Java 버전 (17)
  - Spring Boot 버전 (3.5.7)
  - 프로젝트 의존성 목록

- **파일 경로**: `be/gradle/wrapper/gradle-wrapper.properties`
- **설명**: Gradle Wrapper 버전 설정
- **주요 내용**:
  - Gradle 버전 (8.14.3)

#### 배포 설정 파일

- **파일 경로**: `be/Dockerfile`
- **설명**: Docker 이미지 빌드 설정
- **주요 내용**:

  - 베이스 이미지 (eclipse-temurin:17-jre)
  - 환경 변수 설정 (`SPRING_PROFILES_ACTIVE=prod`, `TZ=Asia/Seoul`)
  - 포트 설정 (8080)

- **파일 경로**: `docker-compose.yml`
- **설명**: Docker Compose 서비스 설정
- **주요 내용**:
  - **MySQL 서비스**
    - 이미지: `mysql:8.0`
    - 볼륨: `/srv/data/mysql:/var/lib/mysql`
    - 포트: `3306:3306`
  - **Redis 서비스**
    - 이미지: `redis:7-alpine`
    - 볼륨: `/srv/cache/redis:/data`
    - 포트: `6379:6379`
    - 비밀번호: (설정 필요)
  - **MongoDB 서비스**
    - 이미지: `mongo:7.0`
    - 볼륨: `/srv/data/mongodb:/data/db`
    - 포트: `27017:27017`
  - **Spring Boot 서비스**
    - 포트: `8080:8080`
    - 환경 변수 파일: `.env`
    - 프로파일: `dev`
    - 의존성: `mysql`, `redis`, `mongodb`
  - **Jenkins 서비스**
    - 이미지: `jenkins/jenkins:lts-jdk17`
    - 포트: `8081:8080`, `50000:50000`
    - 프리픽스: `/jenkins`
  - **Grafana 서비스**
    - 이미지: `grafana/grafana-oss`
    - 포트: `127.0.0.1:3000:3000` (로컬호스트만 접근)
  - **Prometheus 서비스**
    - 이미지: `prom/prometheus`
    - 포트: `127.0.0.1:9090:9090` (로컬호스트만 접근)
  - **Loki 서비스**
    - 이미지: `grafana/loki:latest`
    - 포트: `127.0.0.1:3100:3100` (로컬호스트만 접근)
  - **Promtail 서비스**
    - 이미지: `grafana/promtail:latest`
    - 의존성: `loki`, `spring`
  - **Adminer 서비스** (데이터베이스 관리 도구)
    - 이미지: `adminer:latest`
    - 포트: `8082:8080`
    - 의존성: `mysql`
  - **네트워크**: `backend-net` (bridge 드라이버)

## 5. 추가 설정 파일

### 5.1 백엔드 추가 설정

- **파일 경로**: `be/settings.gradle`
- **설명**: Gradle 프로젝트 설정

- **파일 경로**: `be/Jenkinsfile`
- **설명**: Jenkins CI/CD 파이프라인 설정
- **주요 내용**:
  - 환경 변수: `TZ=Asia/Seoul`
  - 단계:
    1. `be/` 디렉토리 변경 감지
    2. Gradle 빌드 (`bootJar`)
    3. Docker 이미지 빌드
    4. 컨테이너 배포
  - 빌드 명령: `./gradlew clean bootJar --no-daemon`
  - 배포 명령: `docker compose up -d spring`

## 6. 주요 계정 정보 요약

### 6.1 데이터베이스 계정

**MySQL**

- 루트 계정: `root` / (설정 필요)
- 일반 계정: `hdh` / (설정 필요)
- 데이터베이스: `mindDB`

**MongoDB**

- 루트 계정: `admin` / (설정 필요)
- 데이터베이스: `mindDB`

**Redis**

- 비밀번호: (설정 필요)

### 6.2 AWS 계정

- **액세스 키 ID**: `.env` 파일의 `AWS_ACCESS_KEY_ID`
- **시크릿 액세스 키**: `.env` 파일의 `AWS_SECRET_ACCESS_KEY`
- **리전**: `ap-northeast-2` (서울)
- **S3 버킷**: `mindstage-bucket` (`.env` 파일의 `S3_BUCKET_NAME`)

**⚠️ 보안 경고**: 실제 운영 환경에서는 AWS 자격 증명을 환경 변수나 시크릿 관리 시스템에 안전하게 저장해야 합니다.

## 7. 참고 사항

1. **보안**: 실제 운영 환경에서는 모든 비밀번호와 키를 환경 변수로 관리하고, 하드코딩된 값은 사용하지 않아야 합니다.

2. **환경 변수**:

   - 프로덕션 환경에서는 반드시 필요한 환경 변수를 모두 설정해야 합니다.
   - 환경 변수 파일은 `/srv/.env`에 위치합니다.
   - `.env` 파일의 `AI_FASTAPI_BASE_URL`에 공백이 포함되지 않도록 주의해야 합니다.

3. **데이터베이스 및 스토리지**:

   - Docker Compose를 사용하는 경우, 다음 디렉토리들이 서버에 존재해야 합니다:
     - `/srv/data/mysql` (MySQL 데이터)
     - `/srv/data/mongodb` (MongoDB 데이터)
     - `/srv/data/grafana` (Grafana 데이터)
     - `/srv/data/prometheus` (Prometheus 설정 및 데이터)
     - `/srv/data/prometheus-data` (Prometheus 저장소)
     - `/srv/data/loki` (Loki 설정)
     - `/srv/data/loki-data` (Loki 저장소)
     - `/srv/data/promtail` (Promtail 설정)
     - `/srv/cache/redis` (Redis 캐시)
     - `/srv/logs/spring` (Spring 로그)
     - `/srv/jenkins` (Jenkins 홈)
   - FCM 인증 파일: `/srv/mindstagefcm.json`이 존재해야 합니다.

4. **포트 충돌**: 다음 포트들이 사용 중이면 변경이 필요합니다:

   - 백엔드: 8080
   - MySQL: 3306
   - Redis: 6379
   - MongoDB: 27017
   - Jenkins: 8081, 50000
   - Adminer: 8082
   - Grafana: 3000 (로컬호스트만)
   - Prometheus: 9090 (로컬호스트만)
   - Loki: 3100 (로컬호스트만)

5. **타임존**: 모든 서비스는 `Asia/Seoul` 타임존을 사용합니다.

## 7. 배포 프로세스

1. 소스 코드 체크아웃
2. 환경 변수 파일 주입
3. MySQL 컨테이너 시작 및 대기
4. 데이터베이스 스키마 적용
5. Spring Boot 애플리케이션 빌드
6. Docker Compose로 전체 서비스 배포
7. AI 서비스 데이터 시드 및 인덱스 생성

---

## 8. 트러블슈팅

### 8.1 자주 발생하는 문제들

#### Docker 빌드 실패

```bash
# Docker 캐시 클리어
docker system prune -a

# 특정 이미지 재빌드
docker-compose build --no-cache [service_name]
```

#### MySQL 연결 실패

```bash
# MySQL 컨테이너 상태 확인
docker logs mysql

# 헬스체크 확인
docker inspect mysql | grep -A 10 Health
```

#### AI 서비스 메모리 부족

```bash
# FAISS 인덱스 권한 문제 해결
docker exec -u 0 aimon-ai sh -lc "mkdir -p /app/server/normalized_faiss_index && chown -R appuser:appuser /app/server/normalized_faiss_index"
```

#### 포트 충돌

```bash
# 사용 중인 포트 확인
netstat -tulpn | grep :3000
netstat -tulpn | grep :8081

# 컨테이너 중지
docker-compose down
```

### 8.2 로그 확인

```bash
# 전체 서비스 로그
docker-compose logs -f

# 특정 서비스 로그
docker-compose logs -f [service_name]

# 실시간 로그 모니터링
docker logs -f [container_name]
```

---

## 9. 개발환경 설정

### 9.1 로컬 개발 환경

각 서비스를 개별적으로 실행하여 개발할 수 있습니다:

1. **MySQL만 Docker로 실행**:

   ```bash
   docker-compose up -d mysql
   ```

2. **각 서비스 로컬 실행**:
   - Frontend: `cd apps/frontend && npm run dev`
   - Backend: `cd apps/backend && ./gradlew bootRun`
   - AI: `cd apps/ai/server && python manage.py runserver`

### 9.2 코드 포맷팅

```bash
# Frontend
cd apps/frontend
npm run format

# Frontend 포맷 검사
npm run format:check
```
