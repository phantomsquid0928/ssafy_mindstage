package com.ssafy.s13p21b204.report.service;

import com.ssafy.s13p21b204.global.fastapi.dto.AiEndInterviewResponse;

public interface ReportService {

  void saveReport(Long interviewId, AiEndInterviewResponse aiEndInterviewResponse);
}
