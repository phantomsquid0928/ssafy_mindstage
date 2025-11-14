package com.ssafy.s13p21b204.interview.kafka.dto;

import java.time.Instant;
import java.util.UUID;
import lombok.AllArgsConstructor;
import lombok.Getter;
import lombok.NoArgsConstructor;

/**
 * interview.main-question.request 토픽으로 나가는 메시지 DTO.
 */
@Getter
@NoArgsConstructor
@AllArgsConstructor
public class MainQuestionRequestMessage {

    private String eventId;          // 상관관계 ID (요청-응답 매칭용)
    private Long interviewId;        // Interview PK
    private Long userId;             // 요청한 유저 ID
    private Long resumeId;           // 자소서 ID
    private String jdPresignedUrl;   // JD PDF presigned URL
    private String resumePresignedUrl; // 자소서 PDF presigned URL (있다면)
    private Instant requestedAt;     // 요청 시각

    /**
     * 필수 필드를 편하게 채우기 위한 팩토리 메서드.
     * eventId와 requestedAt은 여기서 자동 생성.
     */
    public static MainQuestionRequestMessage of(Long interviewId,
                                                Long userId,
                                                Long resumeId,
                                                String jdPresignedUrl,
                                                String resumePresignedUrl) {
        return new MainQuestionRequestMessage(
                UUID.randomUUID().toString(),   // eventId
                interviewId,
                userId,
                resumeId,
                jdPresignedUrl,
                resumePresignedUrl,
                Instant.now()
        );
    }
}