import api from './instance';

export const reportApi = {
  // 내 레포트 목록 조회
  getMyReports: () => api.get('/report/me'),
  
  // 레포트 상세 조회
  getReportDetail: (reportId) => api.get(`/report/${reportId}`),
  
  // 레포트 삭제
  deleteReport: (reportId) => api.delete(`/report/${reportId}`),
  
  // 질문별 심박수 평균 조회
  getHeartbeatAvg: (reportId) => api.get(`/report/${reportId}/heartbeat/questions-avg`),
};

