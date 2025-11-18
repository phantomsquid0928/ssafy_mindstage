package com.ssafy.s13p21b204.global.kafka;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.ssafy.s13p21b204.interview.dto.InterviewStartResultKafkaMessage;
import com.ssafy.s13p21b204.interview.dto.InterviewStartResultKafkaMessage.InterviewStartResultPayload;
import com.ssafy.s13p21b204.interview.entity.InterviewQuestion;
import com.ssafy.s13p21b204.interview.entity.InterviewQuestion.Difficult;
import com.ssafy.s13p21b204.interview.repository.InterviewQuestionRepository;
import com.ssafy.s13p21b204.resume.event.InterviewStatusService;
import java.util.ArrayList;
import java.util.List;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.kafka.annotation.KafkaListener;
import org.springframework.stereotype.Component;
import org.springframework.transaction.annotation.Transactional;

@Component
@RequiredArgsConstructor
@Slf4j
public class InterviewStartKafkaConsumer {

  // Kafka 메시지 역직렬화 및 질문 저장에 필요한 의존성
  private final ObjectMapper objectMapper;
  private final InterviewQuestionRepository interviewQuestionRepository;
  private final InterviewStatusService interviewStatusService;
  private final InterviewQuestionAudioReservationService questionAudioReservationService;

  @KafkaListener(
      topics = "ai.interview.start.result",
      groupId = "interview-start-result-consumer"
  )
  @Transactional
  public void handleInterviewQuestionCreated(String message) {
    log.info("[InterviewStartKafkaConsumer] 메시지 수신");

    // FastAPI에서 발행한 Kafka 메시지를 역직렬화
    InterviewStartResultKafkaMessage kafkaMessage;
    try {
      kafkaMessage = objectMapper.readValue(message, InterviewStartResultKafkaMessage.class);
    } catch (Exception e) {
      log.error("[InterviewStartKafkaConsumer] 메시지 역직렬화 실패", e);
      return;
    }

    Long interviewId = kafkaMessage.interviewId();
    if (interviewId == null) {
      log.warn("[InterviewStartKafkaConsumer] interviewId 누락");
      return;
    }

    try {
      InterviewStartResultPayload payload = kafkaMessage.result();
      // 상태값이 success가 아니거나 결과 본문이 비어있으면 실패 처리
      if (!"success".equalsIgnoreCase(kafkaMessage.status())
          || payload == null
          || !"success".equalsIgnoreCase(payload.status())) {
        log.warn("[InterviewStartKafkaConsumer] 면접 질문 생성 실패 상태 - interviewId={}", interviewId);
        failInterview(interviewId);
        return;
      }
      processSuccess(interviewId, payload);
    } catch (Exception e) {
      log.error("[InterviewStartKafkaConsumer] 면접 질문 처리 실패 - interviewId={}", interviewId, e);
      failInterview(interviewId);
    }
  }

  private void processSuccess(Long interviewId, InterviewStartResultPayload payload) {
    List<String> questions = payload.safeTextFromTts();
    List<Integer> talkers = payload.safeTalker();
    // 미리 Redis에 저장해 둔 질문 음성 파일 S3 키 목록 조회
    // (FastAPI가 생성한 질문 순서와 동일하게 저장되어야 함)
    List<String> reservedS3Keys = questionAudioReservationService.find(interviewId);

    if (questions.isEmpty()) {
      log.warn("[InterviewStartKafkaConsumer] 질문이 비어 있음 - interviewId={}", interviewId);
      failInterview(interviewId);
      return;
    }

    if (reservedS3Keys.size() < questions.size()) {
      log.error(
          "[InterviewStartKafkaConsumer] 예약된 S3 키 부족 - interviewId={}, reserved={}, required={}",
          interviewId, reservedS3Keys.size(), questions.size());
      failInterview(interviewId);
      return;
    }

    List<InterviewQuestion> newQuestions = new ArrayList<>();
    for (int i = 0; i < questions.size(); i++) {
      // 질문 텍스트, S3 키, 면접관 스타일을 매핑하여 InterviewQuestion 엔티티 생성
      newQuestions.add(
          InterviewQuestion.builder()
              .interviewId(interviewId)
              .content(questions.get(i))
              .s3Key(reservedS3Keys.get(i))
              .difficult(resolveDifficult(talkers, i))
              .build()
      );
    }

    interviewQuestionRepository.saveAll(newQuestions);
    questionAudioReservationService.evict(interviewId);
    // 질문 생성이 완료되면 면접 상태를 READY로 전환
    interviewStatusService.markReady(interviewId);
    log.info("[InterviewStartKafkaConsumer] 면접 질문 저장 완료 - interviewId={}, count={}",
        interviewId, newQuestions.size());
  }

  private Difficult resolveDifficult(List<Integer> talkers, int index) {
    if (talkers == null || talkers.size() <= index) {
      return Difficult.LAX;
    }
    return talkers.get(index) == 0 ? Difficult.STRICT : Difficult.LAX;
  }

  private void failInterview(Long interviewId) {
    try {
      // 실패 시에도 예약된 S3 키는 즉시 삭제하고 상태를 FAILED로 전환
      questionAudioReservationService.evict(interviewId);
      interviewStatusService.markFailed(interviewId);
    } catch (Exception e) {
      log.error("[InterviewStartKafkaConsumer] 실패 처리 중 예외 - interviewId={}", interviewId, e);
    }
  }
}
