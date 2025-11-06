package com.ssafy.s13p21b204.interview.dto;

import com.ssafy.s13p21b204.interview.entity.Interview;
import com.ssafy.s13p21b204.interview.entity.Interview.ProgressStatus;
import java.time.LocalDateTime;

public record InterviewResponseDto(
    Long interviewId,
    Long resumeId,
    Boolean relatedQuestion,
    ProgressStatus status,
    LocalDateTime createdAt
) {

    public static InterviewResponseDto of(Interview interview) {
        return new InterviewResponseDto(
            interview.getInterviewId(),
            interview.getResume() != null ? interview.getResume().getResumeId() : null,
            interview.getRelatedQuestion(),
            interview.getProgressStatus(),
            interview.getCreatedAt()
        );
    }
}
