package com.ssafy.s13p21b204.interview.dto;

import com.fasterxml.jackson.annotation.JsonIgnoreProperties;
import com.fasterxml.jackson.annotation.JsonProperty;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;

/**
 * 면접 시작/답변 결과 Kafka 응답 본문을 역직렬화하기 위한 DTO.
 */
@JsonIgnoreProperties(ignoreUnknown = true)
public record InterviewStartResultKafkaMessage(
    String messageId,
    String type,
    Long interviewId,
    Instant requestAt,
    String status,
    InterviewStartResultPayload result
) {

  @JsonIgnoreProperties(ignoreUnknown = true)
  public static record InterviewStartResultPayload(
      String status,
      @JsonProperty("converted_text_with_stt")
      String convertedTextWithStt,
      @JsonProperty("converted_text")
      String convertedText,
      @JsonProperty("text_from_tts")
      List<String> textFromTts,
      List<Integer> talker
  ) {
    public List<String> safeTextFromTts() {
      // FastAPI가 null을 반환하더라도 비어있는 리스트로 만들어 NPE를 방지
      return textFromTts != null ? new ArrayList<>(textFromTts) : new ArrayList<>();
    }

    public List<Integer> safeTalker() {
      // talker 정보가 없을 때도 기본값으로 처리할 수 있도록 빈 리스트를 반환
      return talker != null ? new ArrayList<>(talker) : new ArrayList<>();
    }
  }
}

