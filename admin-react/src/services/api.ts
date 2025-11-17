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

// accessToken을 메모리에 안전하게 저장 (XSS 공격 방지)
let accessTokenMemory: string | null = null;

// accessToken 관리 함수들
export const tokenManager = {
  getToken: (): string | null => {
    // 메모리에 토큰이 있으면 메모리에서 반환
    if (accessTokenMemory) {
      return accessTokenMemory;
    }
    // 없으면 localStorage에서 가져와서 메모리에 캐싱 (페이지 새로고침 대응)
    const token = localStorage.getItem('accessToken');
    if (token) {
      accessTokenMemory = token;
    }
    return token;
  },
  
  setToken: (token: string): void => {
    accessTokenMemory = token;
    // 페이지 새로고침 시에도 로그인 유지를 위해 localStorage에도 저장
    // 보안이 더 중요한 경우 localStorage 저장을 제거하고 메모리만 사용 가능
    localStorage.setItem('accessToken', token);
  },
  
  removeToken: (): void => {
    accessTokenMemory = null;
    localStorage.removeItem('accessToken');
  },
  
  hasToken: (): boolean => {
    return accessTokenMemory !== null || localStorage.getItem('accessToken') !== null;
  },
};

// 토큰 재발급 중복 방지를 위한 변수
let isRefreshing = false;
let failedQueue: Array<{
  resolve: (value: any) => void;
  reject: (reason?: any) => void;
}> = [];

// 대기 중인 요청 처리
const processQueue = (error: Error | null, token: string | null = null) => {
  failedQueue.forEach((prom) => {
    if (error) {
      prom.reject(error);
    } else {
      prom.resolve(token);
    }
  });

  failedQueue = [];
};

// 토큰 재발급 API
async function refreshAccessToken(): Promise<string> {
  try {
    const response = await fetch(API_BASE_URL + '/auth/refresh', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      credentials: 'include', // refreshToken이 쿠키에 담겨있으므로 필수
    });

    const data = await response.json();

    if (!response.ok || !data.success) {
      throw new Error(data.message || '토큰 재발급 실패');
    }

    if (!data.data || !data.data.accessToken) {
      throw new Error('새로운 액세스 토큰을 받지 못했습니다.');
    }

    const newAccessToken = data.data.accessToken;
    tokenManager.setToken(newAccessToken);
    
    return newAccessToken;
  } catch (error) {
    // 재발급 실패 시 토큰 제거
    tokenManager.removeToken();
    throw error;
  }
}

// API 요청 헬퍼 함수
async function apiRequest<T>(
  url: string,
  options: RequestInit = {},
  isRetry: boolean = false
): Promise<ApiResponse<T>> {
  const accessToken = tokenManager.getToken();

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

    // 401 에러 처리 (인증 실패)
    if (response.status === 401 && !isRetry) {
      // 로그인/로그아웃 요청은 재시도하지 않음
      if (url.includes('/auth/login') || url.includes('/auth/logout')) {
        const data = await response.json();
        throw new Error(data.message || '인증 실패');
      }

      // 이미 토큰 재발급 중이면 대기
      if (isRefreshing) {
        return new Promise((resolve, reject) => {
          failedQueue.push({ resolve, reject });
        })
          .then((token) => {
            // 새 토큰으로 원래 요청 재시도
            return apiRequest<T>(url, options, true);
          })
          .catch((err) => {
            throw err;
          });
      }

      // 토큰 재발급 시작
      isRefreshing = true;

      try {
        const newAccessToken = await refreshAccessToken();
        processQueue(null, newAccessToken);
        
        // 새 토큰으로 원래 요청 재시도
        return await apiRequest<T>(url, options, true);
      } catch (refreshError) {
        processQueue(refreshError instanceof Error ? refreshError : new Error('토큰 재발급 실패'), null);
        
        // 재발급 실패 시 토큰 제거 및 이벤트 발생 (SPA 방식으로 처리)
        tokenManager.removeToken();
        window.dispatchEvent(new CustomEvent('auth:tokenExpired'));
        
        throw new Error('인증이 만료되었습니다. 다시 로그인해주세요.');
      } finally {
        isRefreshing = false;
      }
    }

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
  const result = await apiRequest('/auth/logout', {
    method: 'POST',
  });
  
  // 로그아웃 성공 시 토큰 제거
  tokenManager.removeToken();
  
  return result;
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

