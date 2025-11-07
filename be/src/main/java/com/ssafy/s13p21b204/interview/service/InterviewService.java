package com.ssafy.s13p21b204.interview.service;

import com.ssafy.s13p21b204.global.util.S3Util.S3UploadInfo;
import com.ssafy.s13p21b204.interview.dto.InterviewQuestionResponseDto;
import com.ssafy.s13p21b204.interview.dto.InterviewReplyRequestDto;
import com.ssafy.s13p21b204.interview.dto.InterviewRequestDto;
import com.ssafy.s13p21b204.interview.dto.InterviewResponseDto;
import com.ssafy.s13p21b204.interview.dto.RelatedQuestionResponseDto;
import com.ssafy.s13p21b204.resume.entity.Resume;
import java.util.List;

public interface InterviewService {

    /**
     * 면접 시작
     * @deprecated getpresignurl 로직으로 대체되어있습니다.
     */
    @Deprecated(since = "1.0", forRemoval = true)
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

    /**
     * VR 면접 질문 Presigned URL 조회
     * 면접 상태를 NOT_STARTED에서 IN_PROGRESS로 변경합니다.
     * 
     * @param interviewId 면접 ID
     * @param userId 사용자 ID (권한 검증용)
     * @return 질문 Presigned URL 리스트
     */
    List<InterviewQuestionResponseDto> getQuestionPresignedUrls(Long interviewId, Long userId);

    /**
     * 질문에 대한 유저의 답변을 등록 (꼬리질문 없음)
     */
    void registerReply(Long userId, InterviewReplyRequestDto interviewReplyRequestDto);

    /**
     * 질문에 대한 유저의 답변을 등록하고 꼬리질문 생성 및 반환
     */
    RelatedQuestionResponseDto registerReplyWithRelatedQuestion(Long userId, InterviewReplyRequestDto interviewReplyRequestDto);

    /**
     * 상태 초기화
     */
    void resetInterview(Long interviewId);

    /**
     * 인터뷰 오디오 파일(.wav) 업로드용 Presigned URL 발급
     *
     * @param fileName 원본 파일명 (.wav 확장자 포함)
     * @return S3 업로드 정보 (presignedUrl, s3Key, expirationSeconds)
     */
    S3UploadInfo generateInterviewAudioUploadUrl(String fileName);
}
