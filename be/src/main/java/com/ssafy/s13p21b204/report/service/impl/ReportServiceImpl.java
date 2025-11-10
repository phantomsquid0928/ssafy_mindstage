package com.ssafy.s13p21b204.report.service.impl;

import com.ssafy.s13p21b204.global.entity.ProgressStatus;
import com.ssafy.s13p21b204.global.exception.ApiException;
import com.ssafy.s13p21b204.global.exception.ErrorMessage;
import com.ssafy.s13p21b204.global.fastapi.dto.AiEndInterviewResponse;
import com.ssafy.s13p21b204.heartBeat.entity.Heartbeat;
import com.ssafy.s13p21b204.heartBeat.repository.HeartbeatRepository;
import com.ssafy.s13p21b204.interview.entity.Interview;
import com.ssafy.s13p21b204.interview.repository.InterviewRepository;
import com.ssafy.s13p21b204.report.dto.ReportResponseDetailDto;
import com.ssafy.s13p21b204.report.dto.ReportResponseSummaryDto;
import com.ssafy.s13p21b204.report.entity.Report;
import com.ssafy.s13p21b204.report.repository.ReportRepository;
import com.ssafy.s13p21b204.report.service.ReportService;
import com.ssafy.s13p21b204.resume.entity.Resume;
import java.time.LocalDateTime;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
@RequiredArgsConstructor
@Slf4j
public class ReportServiceImpl implements ReportService {

  private final ReportRepository reportRepository;
  private final InterviewRepository interviewRepository;
  private final HeartbeatRepository heartbeatRepository;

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
    
    // Report 엔티티 생성 및 저장 (progressStatus는 REPORTED로 설정)
    Report report = Report.builder()
        .interviewId(interviewId)
        .progressStatus(ProgressStatus.REPORTED)
        .scores(scores != null ? new HashMap<>(scores) : new HashMap<>())
        .labels(labelsList)
        .report(reportText)
        .build();
    
    reportRepository.save(report);
    log.info("[ReportService] 보고서 생성 완료 - reportId={}, interviewId={}, progressStatus=REPORTED", 
        report.getReportId(), interviewId);
  }

  @Override
  @Transactional(readOnly = true)
  public ReportResponseDetailDto getReport(Long userId, String reportId) {
    log.info("[ReportService] 보고서 조회 시도 - reportId={}, userId={}", reportId, userId);
    
    // Step 1: Report 조회
    Report report = reportRepository.findById(reportId).orElseThrow(() -> {
      log.warn("[ReportService] 보고서 조회 실패 - 보고서 없음 (reportId: {})", reportId);
      return ApiException.of(HttpStatus.NOT_FOUND, ErrorMessage.REPORT_NOT_FOUND);
    });

    // Step 2: Interview 조회 및 권한 확인
    Interview interview = interviewRepository.findByIdWithResume(report.getInterviewId())
        .orElseThrow(() -> {
          log.warn("[ReportService] 인터뷰 조회 실패 - interviewId={}", report.getInterviewId());
          return ApiException.of(HttpStatus.NOT_FOUND, ErrorMessage.INTERVIEW_NOT_FOUND);
        });

    Resume resume = interview.getResume();
    if (resume == null || !resume.getUserId().equals(userId)) {
      log.warn("[ReportService] 보고서 조회 실패 - 접근 권한 없음 ");
      throw ApiException.of(HttpStatus.FORBIDDEN, ErrorMessage.ACCESS_DENIED);
    }

    // Step 3: Report 상태 확인 (REPORTED 상태일 때만 조회 가능)
    if (!report.getProgressStatus().equals(ProgressStatus.REPORTED)) {
      log.warn("[ReportService] 보고서 조회 실패 - 아직 생성 중 ");
      throw ApiException.of(HttpStatus.CONFLICT, ErrorMessage.REPORT_NOT_READY);
    }

    // Step 4: Heartbeat 데이터 변환 (Heartbeat 리스트에서 bpm 추출)
    // 심박수 측정을 하지 않은 경우 빈 리스트로 반환 (정상 동작)
    List<Heartbeat> heartbeatList = heartbeatRepository
        .findByInterviewIdOrderByMeasuredAtAsc(report.getInterviewId());
    List<Integer> heartbeats = heartbeatList.stream()
        .map(Heartbeat::getBpm)
        .filter(bpm -> bpm != null)
        .collect(Collectors.toList());
    
    if (heartbeats.isEmpty()) {
      log.info("[ReportService] 심박수 데이터 없음 - 측정하지 않았거나 데이터가 없습니다. (interviewId: {})", 
          report.getInterviewId());
    } else {
      log.info("[ReportService] 심박수 데이터 조회 완료 - 개수: {}", heartbeats.size());
    }

    // Step 5: Labels 변환 (List<List<Integer>>에서 첫 번째 요소만 추출하여 List<Integer>로 변환)
    List<Integer> labels = report.getLabels().stream()
        .filter(labelList -> !labelList.isEmpty())
        .map(labelList -> labelList.get(0))
        .collect(Collectors.toList());

    // Step 6: Average Scores 계산 (같은 jobPostingId를 가진 모든 인터뷰의 REPORTED 상태인 리포트들의 scores 평균)
    HashMap<String, Integer> averageScores = new HashMap<>();
    if (resume.getJobPosting() != null) {
      Long jobPostingId = resume.getJobPosting().getJobPostingId();
      
      // 같은 jobPostingId를 가진 모든 인터뷰 조회 (쿼리 최적화)
      List<Interview> sameJobPostingInterviews = interviewRepository.findByJobPostingId(jobPostingId);
      log.info("[ReportService] 같은 채용공고 인터뷰 조회 완료 - jobPostingId: {}, 인터뷰 수: {}", 
          jobPostingId, sameJobPostingInterviews.size());
      
      if (!sameJobPostingInterviews.isEmpty()) {
        // 모든 인터뷰 ID를 리스트로 추출
        List<Long> interviewIds = sameJobPostingInterviews.stream()
            .map(Interview::getInterviewId)
            .collect(Collectors.toList());
        
        // 한 번의 쿼리로 모든 리포트 조회 (N+1 쿼리 문제 해결)
        List<Report> allReports = reportRepository.findByInterviewIdIn(interviewIds);
        log.info("[ReportService] 리포트 일괄 조회 완료 - 인터뷰 수: {}, 리포트 수: {}", 
            interviewIds.size(), allReports.size());
        
        // REPORTED 상태인 리포트만 필터링
        List<Report> reports = allReports.stream()
            .filter(r -> r.getProgressStatus().equals(ProgressStatus.REPORTED))
            .collect(Collectors.toList());
        
        // scores 평균 계산
        if (!reports.isEmpty()) {
          Map<String, List<Integer>> scoresByCategory = new HashMap<>();
          
          // 각 리포트의 scores를 카테고리별로 수집
          for (Report r : reports) {
            for (Map.Entry<String, Integer> entry : r.getScores().entrySet()) {
              scoresByCategory.computeIfAbsent(entry.getKey(), k -> new ArrayList<>())
                  .add(entry.getValue());
            }
          }
          
          // 각 카테고리의 평균 계산
          for (Map.Entry<String, List<Integer>> entry : scoresByCategory.entrySet()) {
            List<Integer> scores = entry.getValue();
            int sum = scores.stream().mapToInt(Integer::intValue).sum();
            int average = sum / scores.size();
            averageScores.put(entry.getKey(), average);
          }
        }
        
        log.info("[ReportService] 평균 점수 계산 완료 - 리포트 개수: {}, 평균 점수 항목 수: {}", 
            reports.size(), averageScores.size());
      }
    }

    log.info("[ReportService] 보고서 조회 완료 - reportId={}", reportId);
    return new ReportResponseDetailDto(
        report.getReport(),
        heartbeats,
        report.getScores(),
        averageScores,
        labels
    );
  }

  @Override
  @Transactional(readOnly = true)
  public List<ReportResponseSummaryDto> getReports(Long userId) {
    log.info("[ReportService] 보고서 목록 조회 시도 - userId={}", userId);
    
    // Step 1: userId로 해당 사용자의 모든 Interview 조회 (Resume, JobPosting, Company 함께 조회)
    List<Interview> interviews = interviewRepository.findByUserId(userId);
    log.info("[ReportService] 사용자 인터뷰 조회 완료 - userId: {}, 인터뷰 수: {}", userId, interviews.size());
    
    if (interviews.isEmpty()) {
      log.info("[ReportService] 보고서 목록 조회 완료 - 인터뷰가 없어 빈 리스트 반환");
      return new ArrayList<>();
    }
    
    // Step 2: 모든 인터뷰 ID를 리스트로 추출
    List<Long> interviewIds = interviews.stream()
        .map(Interview::getInterviewId)
        .collect(Collectors.toList());
    
    // Step 3: 한 번의 쿼리로 모든 리포트 조회 (N+1 쿼리 문제 해결)
    List<Report> allReports = reportRepository.findByInterviewIdIn(interviewIds);
    log.info("[ReportService] 리포트 일괄 조회 완료 - 인터뷰 수: {}, 리포트 수: {}", 
        interviewIds.size(), allReports.size());
    
    // Step 4: REPORTED 상태인 리포트만 필터링하고, interviewId를 키로 하는 Map 생성
    Map<Long, Report> reportMap = allReports.stream()
        .filter(report -> report.getProgressStatus().equals(ProgressStatus.REPORTED))
        .collect(Collectors.toMap(Report::getInterviewId, report -> report));
    
    // Step 5: Interview와 Report를 매핑하여 DTO 변환
    List<ReportResponseSummaryDto> reportSummaries = new ArrayList<>();
    for (Interview interview : interviews) {
      Report report = reportMap.get(interview.getInterviewId());
      if (report == null) {
        // REPORTED 상태인 리포트가 없으면 건너뜀
        continue;
      }
      
      // Resume, JobPosting, Company 정보 추출
      Resume resume = interview.getResume();
      if (resume == null || resume.getJobPosting() == null) {
        log.warn("[ReportService] 보고서 목록 조회 실패 - Resume 또는 JobPosting이 null (interviewId: {})", 
            interview.getInterviewId());
        continue;
      }
      
      com.ssafy.s13p21b204.jobPosting.entity.JobPosting jobPosting = resume.getJobPosting();
      if (jobPosting.getCompany() == null) {
        log.warn("[ReportService] 보고서 목록 조회 실패 - Company가 null (interviewId: {})", 
            interview.getInterviewId());
        continue;
      }
      
      // ReportResponseSummaryDto 생성
      ReportResponseSummaryDto summaryDto = new ReportResponseSummaryDto(
          report.getReportId(),
          jobPosting.getCompany().getName(),
          jobPosting.getPart(),
          report.getCreatedAt() != null ? report.getCreatedAt() : interview.getCreatedAt()
      );
      
      reportSummaries.add(summaryDto);
    }
    
    // Step 6: 최신순 정렬 (createdAt 기준 내림차순)
    reportSummaries.sort((a, b) -> {
      LocalDateTime aCreatedAt = a.createdAt();
      LocalDateTime bCreatedAt = b.createdAt();
      
      if (aCreatedAt == null && bCreatedAt == null) {
        return 0;
      }
      if (aCreatedAt == null) {
        return 1; // null은 뒤로
      }
      if (bCreatedAt == null) {
        return -1; // null은 뒤로
      }
      return bCreatedAt.compareTo(aCreatedAt); // 내림차순
    });
    
    log.info("[ReportService] 보고서 목록 조회 완료 - userId: {}, 리포트 수: {}", userId, reportSummaries.size());
    return reportSummaries;
  }
}
