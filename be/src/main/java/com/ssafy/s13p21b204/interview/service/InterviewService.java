package com.ssafy.s13p21b204.interview.service;

import com.ssafy.s13p21b204.interview.dto.InterviewRequestDto;
import com.ssafy.s13p21b204.interview.dto.InterviewResponseDto;
import com.ssafy.s13p21b204.resume.entity.Resume;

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
     * @deprecated FastAPI가 동기로 즉시 응답하므로 콜백이 불필요합니다. 워크플로우에서 자동으로 상태를 업데이트합니다.
     */
    @Deprecated(since = "1.0", forRemoval = true)
    InterviewResponseDto markReadyByResumeId(Long resumeId);

    /**
     * 인터뷰 생성 로직
     */
    void createInterview(Resume resume);
}
