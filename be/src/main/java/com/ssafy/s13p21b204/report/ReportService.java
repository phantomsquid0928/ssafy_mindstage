package com.ssafy.s13p21b204.report;

import com.ssafy.s13p21b204.interview.dto.InterviewEndResponseDto;
import com.ssafy.s13p21b204.report.entity.Report;

public interface ReportService {

  void saveReport(InterviewEndResponseDto interviewEndResponseDto);
}
