package com.ssafy.s13p21b204.global.entity;

import java.time.Instant;
import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.Getter;
import lombok.NoArgsConstructor;

@Getter
@Builder
@NoArgsConstructor
@AllArgsConstructor
public class KafkaEnvelope<T> {

  private String messageId; // UUID
  private String type; // INTERVIEW_START 같은 용도
  private Long interviewId;
  private Instant requestAt;
  private T payload; // AiInterviewInput, AiEndInterviewInput

}
