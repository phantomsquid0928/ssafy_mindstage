import api from './instance';

export const jobPostingApi = {
  // 채용 공고 목록 조회
  getAllJobPostings: () => api.get('/JobPosting/list'),
};

export const resumeApi = {
  // 내 자소서 목록 조회
  getMyResumes: () => api.get('/resume/me'),
  
  // 자소서 등록
  registerResume: (data) => api.post('/resume/register', data),
  
  // 자소서 상세 조회
  getResumeDetail: (resumeId) => api.get(`/resume/${resumeId}`),
  
  // 자소서 삭제
  deleteResume: (resumeId) => api.delete(`/resume/${resumeId}`),
};

