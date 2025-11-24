import api from './instance';

export const authApi = {
  // 로그인
  login: (data) => api.post('/auth/login', data),
  
  // 로그아웃
  logout: () => api.post('/auth/logout'),
  
  // 회원가입
  signUp: (data) => api.post('/auth/signUp', data),
  
  // 이메일 중복 확인
  checkEmail: (email) => api.get('/auth/check-email', { params: { email } }),
  
  // 내 정보 조회
  getMe: () => api.get('/user/me'),
};

