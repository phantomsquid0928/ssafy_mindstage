package com.ssafy.s13p21b204.global.kafka;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.ssafy.s13p21b204.global.entity.KafkaEnvelope;
import com.ssafy.s13p21b204.global.fastapi.dto.AiInterviewInput;
import com.ssafy.s13p21b204.resume.dto.ResumeCreatedKafkaMessage;
import java.time.Instant;
import java.util.UUID;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.stereotype.Service;

@Service
@RequiredArgsConstructor
@Slf4j
public class InterviewStartKafkaProducer {

  private final KafkaTemplate<String, String> kafkaTemplate;
  private final ObjectMapper objectMapper;

  public void sendStartInterview(Long interviewId, AiInterviewInput aiInterviewInput) {
    KafkaEnvelope<AiInterviewInput> kafkaEnvelope = KafkaEnvelope.<AiInterviewInput>builder()
        .interviewId(interviewId)
        .requestAt(Instant.now())
        .messageId(UUID.randomUUID().toString())
        .payload(aiInterviewInput)
        .type("INTERVIEW_START")
        .build();

    try {
      String json = objectMapper.writeValueAsString(kafkaEnvelope);
      kafkaTemplate.send("ai.interview.start.request",
          interviewId != null ? interviewId.toString() : null, json);
    } catch (JsonProcessingException e) {
      throw new RuntimeException("[InterviewStartProducer] Kafka 직렬화 실패",e);
    }

  }

  public void sendResumeCreated(Long resumeId, Long userId, Long jobPostingId) {
    ResumeCreatedKafkaMessage message = ResumeCreatedKafkaMessage.builder()
        .resumeId(resumeId)
        .userId(userId)
        .jobPostingId(jobPostingId)
        .requestAt(Instant.now())
        .messageId(UUID.randomUUID().toString())
        .type("RESUME_CREATED")
        .build();

    try {
      String json = objectMapper.writeValueAsString(message);
      kafkaTemplate.send("resume.created", resumeId.toString(), json);
      log.info("[InterviewStartKafkaProducer] Resume 생성 메시지 발행 - resumeId={}", resumeId);
    } catch (JsonProcessingException e) {
      log.error("[InterviewStartKafkaProducer] 메시지 직렬화 실패 - resumeId={}", resumeId, e);
      throw new RuntimeException("Kafka 메시지 발행 실패", e);
    }
  }

}