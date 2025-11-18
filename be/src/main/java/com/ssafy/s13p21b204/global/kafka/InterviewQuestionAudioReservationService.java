package com.ssafy.s13p21b204.global.kafka;

import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.ssafy.s13p21b204.global.util.S3Util.S3UploadInfo;
import java.time.Duration;
import java.util.Collections;
import java.util.List;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.data.redis.core.RedisTemplate;
import org.springframework.stereotype.Service;

/**
 * FastAPI 호출 전에 발급한 질문 음성 파일 S3 키를 Redis에 임시 보관/회수하는 서비스.
 */
@Service
@RequiredArgsConstructor
@Slf4j
public class InterviewQuestionAudioReservationService {

  private static final String KEY_PATTERN = "interview:question:s3:%d";
  private static final Duration TTL = Duration.ofMinutes(30);

  private final RedisTemplate<String, String> redisTemplate;
  private final ObjectMapper objectMapper;

  public void save(Long interviewId, List<S3UploadInfo> uploadInfos) {
    if (interviewId == null || uploadInfos == null || uploadInfos.isEmpty()) {
      return;
    }

    try {
      String key = buildKey(interviewId);
      List<String> s3Keys = uploadInfos.stream()
          .map(S3UploadInfo::s3Key)
          .toList();
      String payload = objectMapper.writeValueAsString(s3Keys);
      // 인터뷰별로 발급된 질문 음성 파일 S3 키를 TTL과 함께 저장
      redisTemplate.opsForValue().set(key, payload, TTL);
      log.info("[InterviewQuestionAudioReservationService] S3 키 예약 완료 - interviewId={}, count={}",
          interviewId, s3Keys.size());
    } catch (Exception e) {
      log.error("[InterviewQuestionAudioReservationService] S3 키 예약 실패 - interviewId={}",
          interviewId, e);
    }
  }

  public List<String> find(Long interviewId) {
    if (interviewId == null) {
      return Collections.emptyList();
    }
    try {
      String raw = redisTemplate.opsForValue().get(buildKey(interviewId));
      if (raw == null) {
        return Collections.emptyList();
      }
      // JSON 배열 형태로 저장한 S3 키 목록을 역직렬화
      return objectMapper.readValue(raw, new TypeReference<List<String>>() {});
    } catch (Exception e) {
      log.error("[InterviewQuestionAudioReservationService] S3 키 조회 실패 - interviewId={}",
          interviewId, e);
      return Collections.emptyList();
    }
  }

  public void evict(Long interviewId) {
    if (interviewId == null) {
      return;
    }
    // 처리 완료 또는 실패 시에는 예약 정보를 즉시 삭제해 재사용을 방지
    redisTemplate.delete(buildKey(interviewId));
  }

  private String buildKey(Long interviewId) {
    return KEY_PATTERN.formatted(interviewId);
  }
}

