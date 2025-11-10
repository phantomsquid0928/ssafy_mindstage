package com.ssafy.s13p21b204.report.service;

import com.ssafy.s13p21b204.global.fastapi.dto.AiEndInterviewResponse;
import com.ssafy.s13p21b204.report.dto.ReportResponseDetailDto;
import com.ssafy.s13p21b204.report.dto.ReportResponseSummaryDto;
import java.util.List;

public interface ReportService {

  void saveReport(Long interviewId, AiEndInterviewResponse aiEndInterviewResponse);

  ReportResponseDetailDto getReport(Long userId,String reportId);

  List<ReportResponseSummaryDto> getReports(Long userId);
}
