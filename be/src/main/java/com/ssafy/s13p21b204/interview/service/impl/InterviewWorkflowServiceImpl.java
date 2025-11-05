package com.ssafy.s13p21b204.interview.service.impl;

import com.ssafy.s13p21b204.global.fastapi.AiClient;
import com.ssafy.s13p21b204.global.fastapi.dto.AiInterviewInput;
import com.ssafy.s13p21b204.global.fastapi.dto.AiInterviewResponse;
import com.ssafy.s13p21b204.global.util.S3Util;
import com.ssafy.s13p21b204.interview.entity.Interview;
import com.ssafy.s13p21b204.interview.repository.InterviewRepository;
import com.ssafy.s13p21b204.interview.service.InterviewWorkflowService;
import com.ssafy.s13p21b204.resume.entity.Resume;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.scheduling.annotation.Async;
import org.springframework.stereotype.Service;

/**
 * Airflow 스타일의 Interview 워크플로우 처리 서비스 각 단계를 순차적으로 실행하며, 실패 시 try-catch로 처리
 */
@Service
@Slf4j
@RequiredArgsConstructor
public class InterviewWorkflowServiceImpl implements InterviewWorkflowService {

  private final S3Util s3Util;
  private final AiClient aiClient;
  private final InterviewRepository interviewRepository;

  /**
   * Interview 생성 후 비동기 워크플로우 시작
   *
   * @param interview 생성된 Interview 객체
   * @param resume    자소서 객체
   */
  @Async("interviewWorkflowExecutor")
  @Override
  public void startInterviewCreationWorkflow(Interview interview, Resume resume) {
    log.info("[InterviewWorkflow] 워크플로우 시작 - interviewId: {}, resumeId: {}",
        interview.getInterviewId(), resume.getResumeId());

    try {
      // Step 1: S3 티켓 발급
      String s3Key = issueS3Ticket(interview.getInterviewId());

      // Step 2: FastAPI 호출 (질문 생성)
      callFastApiForQuestionGeneration(interview, resume, s3Key);

      // Step 3: 상태 업데이트는 FastAPI 콜백에서 처리
      log.info("[InterviewWorkflow] 워크플로우 완료 - interviewId: {}",
          interview.getInterviewId());

    } catch (Exception e) {
      // 워크플로우 실패 시 에러 로깅 및 상태 업데이트
      handleWorkflowFailure(interview.getInterviewId(), e);
    }
  }

  /**
   * Step 1: S3 업로드 티켓 발급
   */
  private String issueS3Ticket(Long interviewId) {
    try {
      log.info("[InterviewWorkflow] Step 1: S3 티켓 발급 시작 - interviewId: {}", interviewId);

      String fileName = "interview_" + interviewId + "_questions.json";
      S3Util.S3UploadInfo uploadInfo = s3Util.generateUploadPresignedUrl(
          "interviews", fileName);

      log.info("[InterviewWorkflow] Step 1: S3 티켓 발급 완료 - s3Key: {}", uploadInfo.s3Key());
      return uploadInfo.s3Key();

    } catch (Exception e) {
      log.error("[InterviewWorkflow] Step 1 실패: S3 티켓 발급 에러 - interviewId: {}",
          interviewId, e);
      throw new RuntimeException("S3 티켓 발급 실패", e);
    }
  }

  /**
   * Step 2: FastAPI 호출 (질문 생성 요청)
   */
  private void callFastApiForQuestionGeneration(Interview interview, Resume resume, String s3Key) {
    try {
      log.info("[InterviewWorkflow] Step 2: FastAPI 호출 시작 - interviewId: {}, s3Key: {}",
          interview.getInterviewId(), s3Key);

      // AI 입력 데이터 구성 (실제 데이터 구조에 맞게 수정 필요)
      AiInterviewInput aiInput = buildAiInterviewInput(resume, s3Key);

      // FastAPI 비동기 호출
      AiInterviewResponse response = aiClient.startInterview(aiInput);

      log.info("[InterviewWorkflow] Step 2: FastAPI 호출 완료 - status: {}",
          response.status());

    } catch (Exception e) {
      log.error("[InterviewWorkflow] Step 2 실패: FastAPI 호출 에러 - interviewId: {}",
          interview.getInterviewId(), e);
      throw new RuntimeException("FastAPI 호출 실패", e);
    }
  }

  /**
   * AI 입력 데이터 구성 (실제 구조에 맞게 수정 필요)
   */
  private AiInterviewInput buildAiInterviewInput(Resume resume, String s3Key) {
    // TODO: 실제 Resume 데이터에서 필요한 정보 추출
    return AiInterviewInput.builder()
        .jd("직무 설명")  // 실제 데이터로 교체
        .resume(null)     // 실제 데이터로 교체
        .build();
  }

  /**
   * 워크플로우 실패 처리
   */
  private void handleWorkflowFailure(Long interviewId, Exception e) {
    try {
      log.error("[InterviewWorkflow] 워크플로우 실패 - interviewId: {}, error: {}",
          interviewId, e.getMessage(), e);

      // 면접 상태를 ERROR나 FAILED로 업데이트 (필요시 상태 추가)
      Interview interview = interviewRepository.findById(interviewId).orElse(null);
      if (interview != null) {
        // TODO: 실패 상태 처리 로직 추가
        // interview.markAsFailed();
        // interviewRepository.save(interview);
      }

    } catch (Exception ex) {
      log.error("[InterviewWorkflow] 실패 처리 중 에러 발생 - interviewId: {}",
          interviewId, ex);
    }
  }
}