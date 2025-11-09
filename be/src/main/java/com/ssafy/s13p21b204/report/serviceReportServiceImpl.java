package com.ssafy.s13p21b204.report;

import com.ssafy.s13p21b204.interview.dto.InterviewEndResponseDto;
import org.springframework.stereotype.Service;

@Service
public class serviceReportServiceImpl implements ReportService {

  @Override
  public void saveReport(InterviewEndResponseDto interviewEndResponseDto) {
    // aiclient로 /api/v1/interview/end를 통해 받아온 값을 저장

  }
}
