package com.ssafy.s13p21b204.report.service.impl;

import com.ssafy.s13p21b204.global.fastapi.dto.AiEndInterviewResponse;
import com.ssafy.s13p21b204.report.entity.Report;
import com.ssafy.s13p21b204.report.repository.ReportRepository;
import com.ssafy.s13p21b204.report.service.ReportService;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.stereotype.Service;

@Service
@RequiredArgsConstructor
@Slf4j
public class ReportServiceImpl implements ReportService {

  private final ReportRepository reportRepository;

  @Override
  public void saveReport(Long interviewId, AiEndInterviewResponse aiEndInterviewResponse) {
    log.info("[ReportService] 보고서 생성 시도 - interviewId={}", interviewId);
    
    // AiEndInterviewResponse에서 데이터 추출
    Map<String, Object> result = aiEndInterviewResponse.getResult();
    if (result == null) {
      log.warn("[ReportService] FastAPI 응답 result가 null입니다.");
      throw new IllegalArgumentException("AI 서버 응답이 올바르지 않습니다.");
    }
    
    // scores 추출
    @SuppressWarnings("unchecked")
    Map<String, Integer> scores = (Map<String, Integer>) result.get("scores");
    if (scores == null) {
      log.warn("[ReportService] FastAPI 응답 scores가 null입니다.");
      scores = new HashMap<>();
    }
    
    // labels 추출 (Report 엔티티는 List<List<Integer>>이므로 변환 필요)
    @SuppressWarnings("unchecked")
    List<Integer> labels = (List<Integer>) result.get("labels");
    List<List<Integer>> labelsList = new ArrayList<>();
    if (labels != null && !labels.isEmpty()) {
      // List<Integer>를 List<List<Integer>>로 변환 (각 요소를 리스트로 감싸기)
      for (Integer label : labels) {
        labelsList.add(List.of(label));
      }
    }
    
    // report 추출
    String reportText = (String) result.get("report");
    if (reportText == null) {
      log.warn("[ReportService] FastAPI 응답 report가 null입니다.");
      reportText = "";
    }
    
    // Report 엔티티 생성 및 저장
    Report report = Report.builder()
        .interviewId(interviewId)
        .scores(scores != null ? new HashMap<>(scores) : new HashMap<>())
        .labels(labelsList)
        .report(reportText)
        .build();
    
    reportRepository.save(report);
    log.info("[ReportService] 보고서 생성 완료 - reportId={}, interviewId={}", 
        report.getReportId(), interviewId);
  }
}
