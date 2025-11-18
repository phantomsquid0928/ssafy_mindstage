package com.ssafy.s13p21b204.resume.event;

import com.ssafy.s13p21b204.global.exception.ApiException;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.scheduling.annotation.Async;
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

/**
 * Resume 생성 이벤트 처리 (Kafka 비동기 버전)
 * Resume - Answer 등록 - Interview 생성 - Kafka 메시지 발송
 */
@Component
@RequiredArgsConstructor
@Slf4j
public class ResumeEventHandlerV2 {

  private final AnswerRegistrationService answerRegistrationService;
  private final InterviewCreationService interviewCreationService;
  private final InterviewQuestionCreationServiceV2 interviewQuestionCreationServiceV2;
  private final InterviewStatusService interviewStatusService;

  /**
   * Resume 생성 이후 면접 워크플로우를 오케스트레이션한다 (Kafka 버전)
   */
  @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
  @Async("interviewWorkflowExecutor")
  public void handleResumeCreated(ResumeCreatedEvent event) {
    log.info("[ResumeEventHandlerV2] Resume 생성 이벤트 수신 (Kafka 버전)");

    Long interviewId = null;
    try {
      answerRegistrationService.registerAnswers(event.resumeId(), event.answers());
      interviewId = interviewCreationService.createInterview(event.resumeId());
      interviewQuestionCreationServiceV2.sendKafkaMessage(interviewId, event);
      log.info("[ResumeEventHandlerV2] Resume 기반 면접 워크플로우 완료 (Kafka 메시지 발송) - interviewId={}", interviewId);
    } catch (ApiException apiException) {
      log.warn("[ResumeEventHandlerV2] 워크플로우 실패(ApiException) - {}", apiException.getMessage());
      handleFailure(event, interviewId);
    } catch (Exception exception) {
      log.error("[ResumeEventHandlerV2] 워크플로우 실패(Unexpected) - {}", exception.getMessage(), exception);
      handleFailure(event, interviewId);
    }
  }

  private void handleFailure(ResumeCreatedEvent event, Long interviewId) {
    if (interviewId != null) {
      interviewStatusService.markFailed(interviewId);
    } else {
      interviewStatusService.markFailedByResumeId(event.resumeId());
    }
  }
}
