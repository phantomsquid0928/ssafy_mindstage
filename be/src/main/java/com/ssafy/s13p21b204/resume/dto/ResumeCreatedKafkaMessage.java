package com.ssafy.s13p21b204.resume.dto;

import java.time.Instant;
import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.Getter;
import lombok.NoArgsConstructor;


@Getter
@Builder
@NoArgsConstructor
@AllArgsConstructor
public class ResumeCreatedKafkaMessage {
  private String messageId;
  private String type; // "RESUME_CREATED"
  private Long resumeId;
  private Long userId;
  private Long jobPostingId;
  private Instant requestAt;
}