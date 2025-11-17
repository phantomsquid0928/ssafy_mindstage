import type {
  ApiResponse,
  LoginRequest,
  Company,
  CompanyRegisterRequest,
  JobPosting,
  JobPostingRegisterRequest,
  PresignedUrlResponse,
} from '../types';

// 환경 변수에서 API 베이스 URL 가져오기
const API_BASE_URL = import.meta.env.VITE_API_BASE_URL;

// 환경 변수가 설정되지 않은 경우 에러 발생
if (!API_BASE_URL) {
  throw new Error('VITE_API_BASE_URL 환경 변수가 설정되지 않았습니다.');
}

// API 요청 헬퍼 함수
async function apiRequest<T>(
  url: string,
  options: RequestInit = {}
): Promise<ApiResponse<T>> {
  const accessToken = localStorage.getItem('accessToken');

  const headers: HeadersInit = {
    'Content-Type': 'application/json',
    ...options.headers,
  };

  if (accessToken) {
    headers['Authorization'] = `Bearer ${accessToken}`;
  }

  try {
    const response = await fetch(API_BASE_URL + url, {
      ...options,
      headers,
      credentials: 'include',
    });

    const data = await response.json();

    if (!response.ok) {
      throw new Error(data.message || '요청 실패');
    }

    return data;
  } catch (error) {
    throw error;
  }
}

// 로그인 API
export async function login(credentials: LoginRequest): Promise<ApiResponse<{ accessToken: string }>> {
  return apiRequest('/auth/login', {
    method: 'POST',
    body: JSON.stringify(credentials),
  });
}

// 로그아웃 API
export async function logout(): Promise<ApiResponse<void>> {
  return apiRequest('/auth/logout', {
    method: 'POST',
  });
}

// 기업 목록 조회 API
export async function getCompanyList(): Promise<ApiResponse<Company[]>> {
  return apiRequest<Company[]>('/admin/company/list');
}

// 기업 등록 API
export async function registerCompany(data: CompanyRegisterRequest): Promise<ApiResponse<void>> {
  return apiRequest('/admin/company/register', {
    method: 'POST',
    body: JSON.stringify(data),
  });
}

// 기업 삭제 API
export async function deleteCompany(companyId: number): Promise<ApiResponse<void>> {
  return apiRequest(`/admin/company/delete/${companyId}`, {
    method: 'DELETE',
  });
}

// Presigned URL 발급 API
export async function getPresignedUrl(fileName: string): Promise<ApiResponse<PresignedUrlResponse>> {
  return apiRequest<PresignedUrlResponse>(
    `/admin/JobPosting/presigned-url?fileName=${encodeURIComponent(fileName)}`,
    {
      method: 'POST',
    }
  );
}

// S3에 파일 업로드
export async function uploadToS3(presignedUrl: string, file: File): Promise<Response> {
  return fetch(presignedUrl, {
    method: 'PUT',
    body: file,
    headers: {
      'Content-Type': 'application/pdf',
    },
  });
}

// 채용 공고 등록 API
export async function registerJobPosting(data: JobPostingRegisterRequest): Promise<ApiResponse<void>> {
  return apiRequest('/admin/JobPosting/register', {
    method: 'POST',
    body: JSON.stringify(data),
  });
}

// 채용 공고 목록 조회 API
export async function getJobPostingList(): Promise<ApiResponse<JobPosting[]>> {
  return apiRequest<JobPosting[]>('/JobPosting/list');
}

