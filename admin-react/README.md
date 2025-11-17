# MindStage 관리자 페이지 (React + TypeScript)

기존 HTML 파일의 모든 기능을 React + TypeScript + Vite 환경으로 전환한 관리자 페이지입니다.

## 주요 기능

- 🔐 관리자 로그인/로그아웃
- 🏢 기업 등록/조회/삭제
- 📋 채용 공고 등록/조회
- 📄 PDF 파일 업로드 (S3)
- ✨ 반응형 UI 및 에러 처리

## 기술 스택

- **React 18** - UI 라이브러리
- **TypeScript** - 타입 안정성
- **Vite** - 빌드 도구
- **React DOM** - DOM 렌더링

## 프로젝트 구조

```
admin-react/
├── src/
│   ├── components/          # React 컴포넌트
│   │   ├── Login.tsx        # 로그인 컴포넌트
│   │   ├── Message.tsx      # 메시지 알림 컴포넌트
│   │   ├── CompanyManagement.tsx      # 기업 관리
│   │   └── JobPostingManagement.tsx   # 채용 공고 관리
│   ├── services/            # API 서비스
│   │   └── api.ts          # API 요청 함수들
│   ├── types/              # TypeScript 타입 정의
│   │   └── index.ts        # 전역 타입
│   ├── utils/              # 유틸리티 함수
│   │   └── helpers.ts      # 헬퍼 함수들
│   ├── App.tsx             # 메인 App 컴포넌트
│   ├── App.css             # 전역 스타일
│   └── main.tsx            # 엔트리 포인트
├── index.html              # HTML 템플릿
├── vite.config.ts          # Vite 설정
├── tsconfig.json           # TypeScript 설정
└── package.json            # 의존성 관리
```

## 시작하기

### 1. 의존성 설치

```bash
npm install
```

### 2. 개발 서버 실행

```bash
npm run dev
```

브라우저에서 http://localhost:5173 으로 접속

### 3. 프로덕션 빌드

```bash
npm run build
```

빌드된 파일은 `dist/` 폴더에 생성됩니다.

### 4. 프로덕션 미리보기

```bash
npm run preview
```

## 기능 설명

### 로그인
- 이메일과 비밀번호로 로그인
- JWT 토큰을 localStorage에 저장
- 자동 로그인 상태 유지

### 기업 관리
- 기업명과 규모(대기업/중견기업/중소기업/스타트업) 등록
- 등록된 기업 목록 조회
- 기업 삭제 (확인 대화상자 포함)

### 채용 공고 관리
- 기업 선택 및 직무 선택
- 면접 질문 추가/삭제 (동적)
- 답변 글자 수 제한 설정
- 생성/마감 일시 설정
- PDF 파일 업로드 (S3 Presigned URL 사용)
- 등록된 채용 공고 목록 조회

## API 엔드포인트

- **POST** `/api/auth/login` - 로그인
- **POST** `/api/auth/logout` - 로그아웃
- **GET** `/api/admin/company/list` - 기업 목록 조회
- **POST** `/api/admin/company/register` - 기업 등록
- **DELETE** `/api/admin/company/delete/:id` - 기업 삭제
- **POST** `/api/admin/JobPosting/presigned-url` - Presigned URL 발급
- **POST** `/api/admin/JobPosting/register` - 채용 공고 등록
- **GET** `/api/JobPosting/list` - 채용 공고 목록 조회

## 환경 변수

API 베이스 URL은 `src/services/api.ts`에서 설정됩니다:

```typescript
const API_BASE_URL = 'https://mindstage.duckdns.org/api';
```

## 원본 HTML 파일과의 차이점

### 개선사항
✅ TypeScript로 타입 안정성 확보
✅ 컴포넌트 기반 구조로 재사용성 향상
✅ React Hooks를 활용한 상태 관리
✅ 더 나은 에러 처리 및 사용자 피드백
✅ 코드 분리 및 모듈화
✅ 개발 환경 개선 (HMR, 빠른 빌드)

### 동일한 기능
✅ 모든 UI 스타일 유지
✅ 모든 API 통신 로직 동일
✅ 사용자 플로우 동일
✅ 폼 유효성 검사 동일

## 개발 시 주의사항

- 모든 에러는 try-catch로 처리되어 사용자에게 메시지로 표시됩니다
- 파일 업로드는 PDF만 가능하며, S3 Presigned URL을 통해 업로드됩니다
- 질문은 최소 1개 이상 필요하며, 답변 글자 수는 최소 10자 이상이어야 합니다
- localStorage에 저장된 accessToken으로 자동 로그인이 처리됩니다

## 라이선스

MIT

