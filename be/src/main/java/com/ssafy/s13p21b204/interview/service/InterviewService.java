package com.ssafy.s13p21b204.interview.service;

import com.ssafy.s13p21b204.interview.dto.InterviewRequestDto;
import com.ssafy.s13p21b204.interview.dto.InterviewResponseDto;

public interface InterviewService {

    /**
     * 면접 시작
     */
    InterviewResponseDto start(InterviewRequestDto requestDto);

    /**
     * 면접 종료
     */
    InterviewResponseDto end(Long interviewId);

    /**
     * AI 완료 콜백 수신 후 면접 대기 상태로 전환
     */
    InterviewResponseDto markReadyByResumeId(Long resumeId);
}
