package com.ssafy.s13p21b204.interview.kafka;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.ssafy.s13p21b204.global.entity.KafkaEnvelope;
import com.ssafy.s13p21b204.global.fastapi.dto.AiInterviewInput;
import java.time.Instant;
import java.util.UUID;
import lombok.RequiredArgsConstructor;
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.stereotype.Service;

@Service
@RequiredArgsConstructor
public class InterviewStartKafkaProducer {

  private final KafkaTemplate<String, String> kafkaTemplate;
  private final ObjectMapper objectMapper;

  public void sendStartInterview(Long interviewId, AiInterviewInput aiInterviewInput) {
    KafkaEnvelope<AiInterviewInput> kafkaEnvelope = KafkaEnvelope.<AiInterviewInput>builder()
        .messageId(UUID.randomUUID().toString())
        .type("INTERVIEW_START")
        .interviewId(interviewId)
        .requestAt(Instant.now())
        .payload(aiInterviewInput)
        .build();

    try {
      String json = objectMapper.writeValueAsString(kafkaEnvelope);
      kafkaTemplate.send("ai.interview.start.request",
          interviewId != null ? interviewId.toString() : null, json);
    } catch (Exception e) {
      throw new RuntimeException("대질문 생성 프로듀서 - Kafka 직렬화 실패", e);
    }
  }

}
