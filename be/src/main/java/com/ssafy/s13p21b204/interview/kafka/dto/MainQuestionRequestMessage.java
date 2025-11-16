package com.ssafy.s13p21b204.interview.kafka.dto;

import com.ssafy.s13p21b204.global.fastapi.dto.AiResumeQAItem;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import lombok.AllArgsConstructor;
import lombok.Getter;
import lombok.NoArgsConstructor;

/**
 * interview.main-question.request 토픽으로 나가는 메시지 DTO.
 * AiInterviewInput 형식으로 데이터를 전송합니다.
 */
@Getter
@NoArgsConstructor
@AllArgsConstructor
public class MainQuestionRequestMessage {

    private String eventId;          // 상관관계 ID (요청-응답 매칭용)
    private Long interviewId;        // Interview PK
    private Long userId;             // 요청한 유저 ID
    private Long resumeId;           // 자소서 ID
    private Instant requestedAt;     // 요청 시각
    
    // AiInterviewInput 형식의 데이터
    private String jdPresignedUrl;   // JD PDF presigned URL
    private List<AiResumeQAItem> resume;  // 자소서 Q&A 리스트
    private List<Map<String, String>> qnaHistory;  // Q&A 히스토리 (빈 리스트)
    private String latestWavFileUrl;  // 최신 오디오 파일 URL (빈 문자열)
    private List<String> savedTtsFileUrl;  // TTS 파일 업로드용 presigned URL 리스트

    /**
     * 필수 필드를 편하게 채우기 위한 팩토리 메서드.
     * eventId와 requestedAt은 여기서 자동 생성.
     */
    public static MainQuestionRequestMessage of(Long interviewId,
                                                Long userId,
                                                Long resumeId,
                                                String jdPresignedUrl,
                                                List<AiResumeQAItem> resume,
                                                List<String> savedTtsFileUrl) {
        return new MainQuestionRequestMessage(
                UUID.randomUUID().toString(),   // eventId
                interviewId,
                userId,
                resumeId,
                Instant.now(),
                jdPresignedUrl != null ? jdPresignedUrl : "",
                resume != null ? resume : new ArrayList<>(),
                new ArrayList<>(),  // qnaHistory는 빈 리스트
                "",  // latestWavFileUrl은 빈 문자열
                savedTtsFileUrl != null ? savedTtsFileUrl : new ArrayList<>()
        );
    }
}