# 환경 변수 설정 가이드

프로젝트를 실행하기 전에 반드시 환경 변수 파일을 생성해야 합니다.

## 자동 설정 (권장)

### Windows (PowerShell)

```powershell
# admin-react 폴더에서 실행
@"
# 개발 환경 설정
VITE_API_BASE_URL=https://mindstage.duckdns.org/api
"@ | Out-File -FilePath .env.development -Encoding UTF8

@"
# 운영 환경 설정
VITE_API_BASE_URL=https://mindstage.duckdns.org/api
"@ | Out-File -FilePath .env.production -Encoding UTF8

@"
# 환경 변수 예시 파일
# 이 파일을 복사하여 .env.development 또는 .env.production 파일을 생성하세요

# API 베이스 URL
VITE_API_BASE_URL=https://mindstage.duckdns.org/api
"@ | Out-File -FilePath .env.example -Encoding UTF8
```

### macOS/Linux (Bash)

```bash
# admin-react 폴더에서 실행

# .env.development 생성
cat > .env.development << 'EOF'
# 개발 환경 설정
VITE_API_BASE_URL=https://mindstage.duckdns.org/api
EOF

# .env.production 생성
cat > .env.production << 'EOF'
# 운영 환경 설정
VITE_API_BASE_URL=https://mindstage.duckdns.org/api
EOF

# .env.example 생성
cat > .env.example << 'EOF'
# 환경 변수 예시 파일
# 이 파일을 복사하여 .env.development 또는 .env.production 파일을 생성하세요

# API 베이스 URL
VITE_API_BASE_URL=https://mindstage.duckdns.org/api
EOF
```

## 수동 설정

`admin-react` 폴더에 다음 3개의 파일을 생성하세요:

### 1. `.env.development` 파일

```
# 개발 환경 설정
VITE_API_BASE_URL=https://mindstage.duckdns.org/api
```

### 2. `.env.production` 파일

```
# 운영 환경 설정
VITE_API_BASE_URL=https://mindstage.duckdns.org/api
```

### 3. `.env.example` 파일

```
# 환경 변수 예시 파일
# 이 파일을 복사하여 .env.development 또는 .env.production 파일을 생성하세요

# API 베이스 URL
VITE_API_BASE_URL=https://mindstage.duckdns.org/api
```

## 확인 방법

파일이 제대로 생성되었는지 확인:

### Windows (PowerShell)
```powershell
Get-ChildItem -Filter .env*
```

### macOS/Linux
```bash
ls -la .env*
```

다음 파일들이 보여야 합니다:
- `.env.development`
- `.env.production`
- `.env.example`

## 중요 사항

⚠️ `.env.development`와 `.env.production` 파일은 `.gitignore`에 포함되어 있어 Git에 커밋되지 않습니다.

⚠️ 환경 변수를 변경한 후에는 개발 서버를 재시작해야 합니다.

## 환경별 API URL 변경

필요에 따라 각 환경의 API URL을 변경할 수 있습니다:

```
# 개발 환경 - 로컬 서버
VITE_API_BASE_URL=http://localhost:8080/api

# 스테이징 환경
VITE_API_BASE_URL=https://staging.mindstage.duckdns.org/api

# 운영 환경
VITE_API_BASE_URL=https://mindstage.duckdns.org/api
```

