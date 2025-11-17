# MindStage 관리자 페이지 (React + TypeScript)

기존 HTML 파일의 모든 기능을 React + TypeScript + Vite 환경으로 전환한 관리자 페이지입니다.

## 주요 기능

- 🔐 관리자 로그인/로그아웃
- 🏢 기업 등록/조회/삭제
- 📋 채용 공고 등록/조회
- 📄 PDF 파일 업로드 (S3)
- ✨ 반응형 UI 및 에러 처리
- 🌐 환경 변수를 통한 유연한 설정 관리
- 📦 Context API를 활용한 전역 상태 관리

## 기술 스택

- **React 18** - UI 라이브러리
- **TypeScript** - 타입 안정성
- **Vite** - 빌드 도구
- **React Router v6** - 클라이언트 사이드 라우팅
- **React DOM** - DOM 렌더링
- **Context API** - 전역 상태 관리

## 프로젝트 구조

```
admin-react/
├── src/
│   ├── components/                    # React 컴포넌트
│   │   ├── Login.tsx                  # 로그인 컴포넌트
│   │   ├── Message.tsx                # 메시지 알림 컴포넌트
│   │   ├── ProtectedRoute.tsx         # 인증이 필요한 라우트 보호
│   │   ├── CompanyManagement.tsx      # 기업 관리
│   │   └── JobPostingManagement.tsx   # 채용 공고 관리
│   ├── pages/                         # 페이지 컴포넌트
│   │   ├── LoginPage.tsx              # 로그인 페이지
│   │   └── DashboardPage.tsx          # 대시보드 페이지
│   ├── contexts/                      # React Context
│   │   └── CompanyContext.tsx         # 기업 데이터 전역 관리
│   ├── services/                      # API 서비스
│   │   └── api.ts                     # API 요청 및 토큰 재발급 로직
│   ├── types/                         # TypeScript 타입 정의
│   │   └── index.ts                   # 전역 타입
│   ├── utils/                         # 유틸리티 함수
│   │   └── helpers.ts                 # 헬퍼 함수들
│   ├── App.tsx                        # 메인 App (라우터 설정)
│   ├── App.css                        # 전역 스타일
│   ├── main.tsx                       # 엔트리 포인트
│   └── vite-env.d.ts                  # 환경 변수 타입 정의
├── public/
│   └── _redirects                     # Netlify SPA 라우팅 설정
├── .env.development                   # 개발 환경 변수
├── .env.production                    # 운영 환경 변수
├── .env.example                       # 환경 변수 예시
├── index.html                         # HTML 템플릿
├── vite.config.ts                     # Vite 설정 (SPA 폴백)
├── vercel.json                        # Vercel SPA 라우팅 설정
├── nginx.conf.example                 # Nginx 서버 설정 예시
├── DEPLOYMENT.md                      # 배포 가이드
├── tsconfig.json                      # TypeScript 설정
└── package.json                       # 의존성 관리
```

## 시작하기

### 1. 환경 변수 설정

프로젝트 루트에 `.env.development` 파일을 생성하세요:

```bash
# .env.development
VITE_API_BASE_URL=https://mindstage.duckdns.org/api
```

또는 `.env.example` 파일을 복사하여 사용:

```bash
# Windows (PowerShell)
Copy-Item .env.example .env.development

# macOS/Linux
cp .env.example .env.development
```

**중요:** `.env` 파일들은 `.gitignore`에 포함되어 있어 Git에 커밋되지 않습니다.

### 2. 의존성 설치

```bash
npm install
```

### 3. 개발 서버 실행

```bash
npm run dev
```

브라우저에서 다음 URL로 접속:
- http://localhost:5173/ - 대시보드 (로그인 필요)
- http://localhost:5173/login - 로그인 페이지

### 4. 프로덕션 빌드

```bash
npm run build
```

빌드된 파일은 `dist/` 폴더에 생성됩니다.

### 5. 프로덕션 미리보기

```bash
npm run preview
```

### 6. 배포

자세한 배포 방법은 [DEPLOYMENT.md](./DEPLOYMENT.md)를 참조하세요.

**주요 배포 플랫폼:**
- Vercel (권장) - `vercel.json` 포함
- Netlify - `public/_redirects` 포함
- Nginx - `nginx.conf.example` 참고
- Docker - Dockerfile 예시 포함

## 라우팅 구조

### 공개 라우트
- `/login` - 로그인 페이지

### 보호된 라우트 (인증 필요)
- `/` - 대시보드 (기업 관리 + 채용 공고 관리)

### 라우트 보호
`ProtectedRoute` 컴포넌트를 통해 인증이 필요한 페이지를 보호합니다:
- accessToken이 없으면 `/login`으로 자동 리다이렉트
- 토큰이 있으면 요청한 페이지 표시

## 기능 설명

### 인증 & 토큰 관리
- 이메일과 비밀번호로 로그인
- **보안 강화된 토큰 관리**: tokenManager 패턴 사용
  - accessToken을 메모리에 우선 저장 (XSS 공격 방어)
  - localStorage는 페이지 새로고침 대응용으로만 사용
  - 클로저를 활용한 안전한 토큰 관리
- refreshToken은 httpOnly 쿠키로 관리 (서버)
- **자동 토큰 재발급**: 401 에러 발생 시 자동으로 토큰 재발급 시도
- **SPA 방식 라우팅**: 재발급 실패 시 페이지 새로고침 없이 자연스럽게 로그인 페이지로 이동
- 동시 다발적 요청도 처리 (중복 재발급 방지)

### 기업 관리
- 기업명과 규모(대기업/중견기업/중소기업/스타트업) 등록
- 등록된 기업 목록 조회
- 기업 삭제 (확인 대화상자 포함)
- Context API로 전역 데이터 공유

### 채용 공고 관리
- 기업 선택 및 직무 선택
- 면접 질문 추가/삭제 (동적)
- 답변 글자 수 제한 설정
- 생성/마감 일시 설정
- PDF 파일 업로드 (S3 Presigned URL 사용)
- 등록된 채용 공고 목록 조회

## API 엔드포인트

### 인증
- **POST** `/api/auth/login` - 로그인
- **POST** `/api/auth/logout` - 로그아웃
- **POST** `/api/auth/refresh` - 액세스 토큰 재발급 (쿠키의 refreshToken 사용)

### 기업 관리
- **GET** `/api/admin/company/list` - 기업 목록 조회
- **POST** `/api/admin/company/register` - 기업 등록
- **DELETE** `/api/admin/company/delete/:id` - 기업 삭제

### 채용 공고 관리
- **POST** `/api/admin/JobPosting/presigned-url` - Presigned URL 발급
- **POST** `/api/admin/JobPosting/register` - 채용 공고 등록
- **GET** `/api/JobPosting/list` - 채용 공고 목록 조회

## 환경 변수

### 설정 방법

환경에 따라 다른 API 엔드포인트를 사용할 수 있도록 환경 변수를 지원합니다.

**개발 환경** (`.env.development`):
```env
VITE_API_BASE_URL=https://mindstage.duckdns.org/api
```

**운영 환경** (`.env.production`):
```env
VITE_API_BASE_URL=https://mindstage.duckdns.org/api
```

### 환경 변수 사용

`src/services/api.ts`에서 환경 변수를 사용합니다:

```typescript
// 환경 변수에서 API 베이스 URL 가져오기
const API_BASE_URL = import.meta.env.VITE_API_BASE_URL;

// 환경 변수가 설정되지 않은 경우 에러 발생
if (!API_BASE_URL) {
  throw new Error('VITE_API_BASE_URL 환경 변수가 설정되지 않았습니다.');
}
```

### 타입 안정성

`src/vite-env.d.ts`에서 환경 변수의 타입을 정의합니다:

```typescript
interface ImportMetaEnv {
  readonly VITE_API_BASE_URL: string;
}
```

## 디자인 시스템

### 색상 팔레트

MindStage 메인 앱과 통일된 디자인 시스템을 사용합니다.

#### Primary Colors (청록색 계열)
```css
--primary-cyan: #00d4ff        /* 메인 액센트 색상 */
--primary-cyan-dark: #00a8cc   /* 어두운 버전 */
--primary-cyan-light: #5ce1ff  /* 밝은 버전 */
```

#### Background Colors
```css
--bg-dark: #0a0a0a             /* 진한 검정 배경 */
--bg-gradient-start: #1a1a2e   /* 그라데이션 시작 */
--bg-gradient-end: #0f3460     /* 그라데이션 끝 */
```

#### Neutral Colors
```css
--text-primary: #ffffff        /* 주요 텍스트 (흰색) */
--text-secondary: #b8b8b8      /* 보조 텍스트 (회색) */
--text-dark: #2d3748           /* 어두운 텍스트 */
```

#### Card Colors
```css
--card-bg: #1e1e2e             /* 카드 배경 */
--card-border: rgba(0, 212, 255, 0.2)  /* 카드 테두리 */
```

#### Status Colors
```css
--success: #00ff9d             /* 성공 메시지 */
--success-bg: rgba(0, 255, 157, 0.1)
--error: #ff4757               /* 에러 메시지 */
--error-bg: rgba(255, 71, 87, 0.1)
```

#### Interactive
```css
--hover-overlay: rgba(0, 212, 255, 0.1)  /* 호버 효과 */
--shadow-cyan: rgba(0, 212, 255, 0.3)    /* 청록색 그림자 */
```

### 사용 예시

```css
/* 버튼 */
button {
  background: linear-gradient(135deg, var(--primary-cyan) 0%, var(--primary-cyan-dark) 100%);
  box-shadow: 0 4px 15px var(--shadow-cyan);
}

/* 카드 */
.card {
  background: var(--card-bg);
  border: 1px solid var(--card-border);
  box-shadow: 0 10px 40px rgba(0, 0, 0, 0.5);
}

/* 입력 필드 포커스 */
input:focus {
  border-color: var(--primary-cyan);
  box-shadow: 0 0 20px var(--shadow-cyan);
}
```

### 디자인 원칙

✨ **일관성**: 모든 UI 요소에 동일한 색상 변수 사용  
🎨 **청록색 액센트**: 메인 앱과 동일한 브랜드 색상  
🌙 **어두운 테마**: 시각적 피로도 감소  
💎 **유리 모피즘**: 반투명 카드와 블러 효과  
🔆 **발광 효과**: 청록색 그림자와 네온 효과

## 주요 개선사항

### 아키텍처 개선

✅ **환경 변수 관리**
- 하드코딩된 API URL을 환경 변수로 분리
- 개발/운영 환경별 설정 관리
- 타입 안정성이 보장되는 환경 변수

✅ **전역 상태 관리**
- Context API를 활용한 기업 데이터 공유
- 중복 API 호출 방지 (CompanyManagement와 JobPostingManagement)
- 효율적인 데이터 페칭 및 캐싱
- clearError() 함수로 Context 에러 초기화 지원

✅ **일관성 있는 에러 처리**
- 모든 API 호출에 대한 통일된 에러 처리
- 사용자에게 명확한 피드백 제공
- console.error만 사용하던 부분을 Message 컴포넌트로 개선
- 로컬 에러와 Context 에러 모두 처리하는 통합 핸들러

✅ **견고한 로그인 로직**
- accessToken이 없는 경우에 대한 명시적 에러 처리
- 로그인 성공 시 토큰 유효성 검증
- 예외 상황에 대한 안전한 처리

✅ **TypeScript 타입 안정성**
- 모든 Message 타입에 `as const` 적용
- 정확한 리터럴 타입 추론
- IDE 자동완성 및 타입 체크 개선

✅ **React Router 도입**
- 클라이언트 사이드 라우팅
- ProtectedRoute로 인증 보호
- 배포 환경에 최적화된 설정
- SPA 라우팅 지원 (새로고침 시에도 정상 작동)

✅ **자동 토큰 재발급**
- 401 에러 발생 시 자동으로 토큰 재발급
- 동시 다발적 요청 처리 (중복 재발급 방지)
- 사용자에게 투명하게 처리 (UX 저하 없음)
- 이벤트 기반 처리로 SPA 라우팅 유지 (페이지 새로고침 없음)

✅ **보안 강화된 토큰 관리**
- tokenManager 패턴으로 중앙 집중식 토큰 관리
- 메모리 우선 저장으로 XSS 공격 위험 감소
- 클로저 활용으로 직접 접근 차단
- 일관된 인터페이스로 유지보수성 향상

✅ **통일된 디자인 시스템**
- CSS 변수를 활용한 일관된 색상 관리
- 메인 MindStage 앱과 동일한 청록색 브랜드 컬러
- 어두운 테마로 시각적 편안함 제공
- 유리 모피즘(Glassmorphism) 디자인 적용
- 청록색 네온 효과로 미래적인 UI 구현

### 기술적 개선

✅ TypeScript로 타입 안정성 확보
✅ 컴포넌트 기반 구조로 재사용성 향상
✅ React Hooks를 활용한 상태 관리
✅ 코드 분리 및 모듈화
✅ 개발 환경 개선 (HMR, 빠른 빌드)

### 동일하게 유지된 기능

✅ 모든 API 통신 로직 동일
✅ 사용자 플로우 동일
✅ 폼 유효성 검사 동일
✅ 페이지 레이아웃 구조 동일

## 개발 시 주의사항

- 모든 에러는 try-catch로 처리되어 사용자에게 메시지로 표시됩니다
- 파일 업로드는 PDF만 가능하며, S3 Presigned URL을 통해 업로드됩니다
- 질문은 최소 1개 이상 필요하며, 답변 글자 수는 최소 10자 이상이어야 합니다
- **tokenManager**를 통해서만 토큰에 접근하세요 (직접 localStorage 접근 금지)
- Message 타입 설정 시 `as const`를 사용하여 타입 안정성을 보장합니다
- Context 에러는 `clearError()`를 통해 명시적으로 초기화해야 합니다

## 보안

### XSS 방어
- accessToken은 메모리에 우선 저장 (클로저 활용)
- localStorage는 페이지 새로고침 대응용으로만 사용
- refreshToken은 httpOnly 쿠키로 관리 (JavaScript 접근 불가)

### 토큰 관리
```typescript
import { tokenManager } from './services/api';

// ✅ 올바른 사용
const token = tokenManager.getToken();
tokenManager.setToken(newToken);
tokenManager.removeToken();

// ❌ 잘못된 사용
localStorage.getItem('accessToken');  // tokenManager 사용하세요
```

## 코드 리뷰 이력

프로젝트 개선 과정에서 적용된 주요 리뷰 피드백:
- 📄 [SECURITY_IMPROVEMENTS.md](./SECURITY_IMPROVEMENTS.md) - SPA 라우팅 및 토큰 보안 강화

## 라이선스

MIT

