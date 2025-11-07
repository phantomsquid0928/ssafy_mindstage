package com.ssafy.s13p21b204.interview.service.impl;

import com.ssafy.s13p21b204.global.exception.ApiException;
import com.ssafy.s13p21b204.global.exception.ErrorMessage;
import com.ssafy.s13p21b204.global.util.S3Util;
import com.ssafy.s13p21b204.interview.dto.InterviewQuestionResponseDto;
import com.ssafy.s13p21b204.interview.dto.InterviewReplyRequestDto;
import com.ssafy.s13p21b204.interview.dto.InterviewRequestDto;
import com.ssafy.s13p21b204.interview.dto.InterviewResponseDto;
import com.ssafy.s13p21b204.interview.dto.RelatedQuestionResponseDto;
import com.ssafy.s13p21b204.interview.entity.Interview;
import com.ssafy.s13p21b204.interview.entity.Interview.ProgressStatus;
import com.ssafy.s13p21b204.interview.repository.InterviewRepository;
import com.ssafy.s13p21b204.interview.service.InterviewService;
import com.ssafy.s13p21b204.interviewQuestion.entity.InterviewQuestion;
import com.ssafy.s13p21b204.interviewQuestion.repository.InterviewQuestionRepository;
import com.ssafy.s13p21b204.resume.entity.Resume;
import com.ssafy.s13p21b204.resume.repository.ResumeRepository;
import java.util.List;
import java.util.stream.Collectors;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
@Slf4j
@RequiredArgsConstructor
public class InterviewServiceImpl implements InterviewService {

  private final InterviewRepository interviewRepository;
  private final ResumeRepository resumeRepository;
  private final InterviewQuestionRepository interviewQuestionRepository;
  private final S3Util s3Util;

  @Override
  @Transactional
  public InterviewResponseDto start(InterviewRequestDto requestDto) {
    log.info("[InterviewService] 면접 시작 시도 - resumeId={}, relatedQuestion={}",
        requestDto.resumeId(), requestDto.relatedQuestion());

    Resume resume = resumeRepository.findById(requestDto.resumeId()).orElseThrow(() -> {
      log.warn("[InterviewService] 면접 시작 실패 - 자소서 없음 (resumeId: {})", requestDto.resumeId());
      return ApiException.of(HttpStatus.NOT_FOUND, ErrorMessage.RESUME_NOT_FOUND);
    });

    Interview interview = interviewRepository.findByResumeResumeId(resume.getResumeId())
        .orElseThrow(() -> {
          log.warn("[InterviewService] 면접 시작 실패 - 인터뷰 없음 (resumeId: {})",
              resume.getResumeId());
          return ApiException.of(HttpStatus.NOT_FOUND, ErrorMessage.INTERVIEW_NOT_FOUND);
        });

    // 상태 가드: NOT_STARTED에서만 시작 가능
    if (interview.getProgressStatus() != Interview.ProgressStatus.NOT_STARTED) {
      log.warn("[InterviewService] 면접 시작 실패 - 시작 불가 상태: {}", interview.getProgressStatus());
      throw ApiException.of(HttpStatus.BAD_REQUEST, ErrorMessage.INTERVIEW_NOT_READY);
    }

    interview.setRelatedQuestion(requestDto.relatedQuestion());
    interview.start();

    Interview saved = interviewRepository.save(interview);
    log.info("[InterviewService] 면접 시작 완료 - interviewId={}", saved.getInterviewId());
    return InterviewResponseDto.of(saved);
  }

  @Override
  @Transactional
  public InterviewResponseDto end(Long interviewId) {
    log.info("[InterviewService] 면접 종료 시도 - interviewId={}", interviewId);
    Interview interview = interviewRepository.findById(interviewId).orElseThrow(() -> {
      log.warn("[InterviewService] 면접 종료 실패 - 면접 없음 (id: {})", interviewId);
      return ApiException.of(HttpStatus.NOT_FOUND, ErrorMessage.INTERVIEW_NOT_FOUND);
    });

    interview.complete();
    Interview saved = interviewRepository.save(interview);
    log.info("[InterviewService] 면접 종료 완료 - interviewId={}", saved.getInterviewId());
    return InterviewResponseDto.of(saved);
  }

  /**
   * @deprecated FastAPI가 동기로 즉시 응답하므로 콜백이 불필요합니다. 워크플로우에서 자동으로 상태를 업데이트합니다.
   */
  @Deprecated(since = "1.0", forRemoval = true)
  @Override
  @Transactional
  public InterviewResponseDto markReadyByResumeId(Long resumeId) {
    log.info("[InterviewService] AI 완료 콜백 수신 - resumeId={}", resumeId);
    Interview interview = interviewRepository.findByResumeResumeId(resumeId).orElseThrow(() -> {
      log.warn("[InterviewService] 대기 전환 실패 - 면접 없음 (resumeId: {})", resumeId);
      return ApiException.of(HttpStatus.NOT_FOUND, ErrorMessage.INTERVIEW_NOT_FOUND);
    });

    interview.markReady();
    Interview saved = interviewRepository.save(interview);
    log.info("[InterviewService] 면접 대기 상태 전환 완료 - interviewId={}", saved.getInterviewId());
    return InterviewResponseDto.of(saved);
  }

  @Override
  @Transactional
  public void createInterview(Resume resume) {
    log.info("[InterviewService] 인터뷰 생성 시도 - resumeId={}", resume.getResumeId());
    
    Interview savedInterview = Interview.builder()
        .resume(resume)
        .progressStatus(ProgressStatus.CREATING)
        .relatedQuestion(false)
        .build();
    
    interviewRepository.save(savedInterview);
    log.info("[InterviewService] 인터뷰 생성 완료 - interviewId={}", savedInterview.getInterviewId());

  }

  @Override
  @Transactional
  public List<InterviewQuestionResponseDto> getQuestionPresignedUrls(Long interviewId, Long userId) {
    log.info("[InterviewService] 질문 Presigned URL 조회 시도 - interviewId={}, userId={}", interviewId, userId);

    // 면접 존재 확인
    Interview interview = interviewRepository.findById(interviewId)
        .orElseThrow(() -> {
          log.warn("[InterviewService] 질문 조회 실패 - 면접 없음 ");
          return ApiException.of(HttpStatus.NOT_FOUND, ErrorMessage.INTERVIEW_NOT_FOUND);
        });

    // 권한 확인: 본인의 면접인지 검증
    Resume resume = interview.getResume();
    if (resume == null || !resume.getUserId().equals(userId)) {
      log.warn("[InterviewService] 질문 조회 실패 - 접근 권한 없음 ");
      throw ApiException.of(HttpStatus.FORBIDDEN, ErrorMessage.ACCESS_DENIED);
    }

    // 상태 확인: NOT_STARTED 상태일 때만 동작
    if (interview.getProgressStatus() != ProgressStatus.NOT_STARTED) {
      log.warn("[InterviewService] 질문 조회 실패 - 시작 불가 상태: {} (interviewId: {})", 
          interview.getProgressStatus(), interviewId);
      throw ApiException.of(HttpStatus.BAD_REQUEST, ErrorMessage.INTERVIEW_NOT_READY);
    }

    // InterviewQuestion 조회
    List<InterviewQuestion> questions = interviewQuestionRepository.findByInterviewId(interviewId);

    if (questions.isEmpty()) {
      log.warn("[InterviewService] 질문 조회 실패 - 질문 없음 (interviewId: {})", interviewId);
      throw ApiException.of(HttpStatus.NOT_FOUND, ErrorMessage.INTERVIEW_QUESTIONS_NOT_FOUND);
    }

    // Presigned URL 생성 및 DTO 변환
    List<InterviewQuestionResponseDto> responseDtoList = questions.stream()
        .map(question -> {
          String presignedUrl = s3Util.generateDownloadPresignedUrl(question.getS3Key());
          return new InterviewQuestionResponseDto(
              question.getInterviewQuestionId(),
              presignedUrl
          );
        })
        .collect(Collectors.toList());

    // 면접 상태를 IN_PROGRESS로 변경
    interview.start();
    interviewRepository.save(interview);

    log.info("[InterviewService] 질문 Presigned URL 조회 완료 및 면접 상태 변경 - interviewId={}, 질문 수={}", 
        interviewId, responseDtoList.size());

    return responseDtoList;
  }

  @Override
  public void registerReply(Long userId, Long questionId,
      InterviewReplyRequestDto interviewReplyRequestDto) {

  }

  @Override
  public RelatedQuestionResponseDto registerReplyWithRelatedQuestion(Long userId,
      InterviewReplyRequestDto interviewReplyRequestDto) {
    return null;
  }

  @Override
  public void resetInterview(Long interviewId) {
    Interview interview=interviewRepository.findById(interviewId).orElseThrow(()->{
      return ApiException.of(HttpStatus.NOT_FOUND, ErrorMessage.INTERVIEW_NOT_FOUND);
    });
    interview.markReady();
  }
}


