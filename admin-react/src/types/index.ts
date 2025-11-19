// 기업 규모 타입
export type CompanySize = 'ENTERPRISE' | 'MID_SIZED' | 'SME' | 'STARTUP';

// 채용 직무 타입
export type JobPart = 'MARKETING' | 'SOFTWARE' | 'QUALITY';

// 기업 정보 타입
export interface Company {
  companyId: number;
  companyName: string;
  size: CompanySize;
}

// 면접 질문 타입
export interface Question {
  question: string;
  limit: number;
}

// 질문 응답 DTO
export interface QuestionResponseDto {
  questionId: number;
  question: string;
  limit: number;
}

// 채용 공고 타입
export interface JobPosting {
  jobPostingId: number;
  companyName?: string;
  part: JobPart;
  questionResponseDtos?: QuestionResponseDto[];
  createdAt?: string;
  expiredAt?: string;
  s3PreferenceFileKey?: string;
}

// 로그인 요청 타입
export interface LoginRequest {
  email: string;
  password: string;
}

// API 응답 타입
export interface ApiResponse<T> {
  success: boolean;
  data: T;
  message?: string;
}

// 기업 등록 요청 타입
export interface CompanyRegisterRequest {
  companyName: string;
  size: CompanySize;
}

// 채용 공고 등록 요청 타입
export interface JobPostingRegisterRequest {
  companyId: number;
  part: JobPart;
  questions: Question[];
  createdAt: string;
  expiredAt: string;
  s3PreferenceFileKey?: string;
}

// Presigned URL 응답 타입
export interface PresignedUrlResponse {
  presignedUrl: string;
  s3Key: string;
}

// 메시지 타입
export interface Message {
  text: string;
  type: 'success' | 'error';
}

