package com.ssafy.s13p21b204.resume.service.impl;

import com.ssafy.s13p21b204.answer.service.AnswerService;
import com.ssafy.s13p21b204.global.entity.Status;
import com.ssafy.s13p21b204.global.exception.ApiException;
import com.ssafy.s13p21b204.global.exception.ErrorMessage;
import com.ssafy.s13p21b204.jobPosting.entity.JobPosting;
import com.ssafy.s13p21b204.interview.entity.Interview;
import com.ssafy.s13p21b204.interview.entity.Interview.ProgressStatus;
import com.ssafy.s13p21b204.interview.repository.InterviewRepository;
import com.ssafy.s13p21b204.jobPosting.repository.JobPostingRepository;
import com.ssafy.s13p21b204.resume.dto.ResumeRequestDto;
import com.ssafy.s13p21b204.resume.dto.ResumeResponseDto;
import com.ssafy.s13p21b204.resume.entity.Resume;
import com.ssafy.s13p21b204.resume.repository.ResumeRepository;
import com.ssafy.s13p21b204.resume.service.ResumeService;
import java.util.List;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
@RequiredArgsConstructor
@Slf4j
public class ResumeServiceImpl implements ResumeService {

    private final ResumeRepository resumeRepository;
    private final AnswerService answerService;
    private final JobPostingRepository jobPostingRepository;
    private final InterviewRepository interviewRepository;

    @Override
    @Transactional
    public void registerResume(Long userId, ResumeRequestDto resumeRequestDto) {
        log.info("[ResumeService] 자소서 등록 시도");

        // 채용공고 존재 여부 및 상태 확인
        JobPosting jobPosting = jobPostingRepository.findById(resumeRequestDto.jobPostingId())
            .orElseThrow(() -> {
                log.warn("[ResumeService] 자소서 등록 실패 - 채용공고 없음");
                return ApiException.of(HttpStatus.NOT_FOUND, ErrorMessage.JOB_POSTING_NOT_FOUND);
            });

        if (!jobPosting.getStatus().equals(Status.ACTIVE)) {
            log.warn("[ResumeService] 자소서 등록 실패 - 만료된 채용공고");
            throw ApiException.of(HttpStatus.BAD_REQUEST, ErrorMessage.JOB_POSTING_EXPIRED);
        }

        // 자소서 생성 및 저장
        Resume savedResume = resumeRepository.save(
            Resume.builder()
                .userId(userId)
                .jobPosting(jobPosting)
                .build()
        );

        // 인터뷰 초기 생성 (CREATING)
        interviewRepository.save(
            Interview.builder()
                .resume(savedResume)
                .progressStatus(ProgressStatus.CREATING)
                .build()
        );

        // 답변 등록
        log.info("[ResumeService] 답변 등록 호출");
        answerService.registerAll(savedResume.getResumeId(), resumeRequestDto.answerRequestDtos());
        log.info("[ResumeService] 자소서 등록 완료");
    }

    @Override
    @Transactional(readOnly = true)
    public List<ResumeResponseDto> getResumes(Long userId) {
        log.info("[ResumeService] 유저 전체 자소서 목록 호출 시도");
        List<Resume> resumes = resumeRepository.findByUserId(userId);
        log.info("[ResumeService] 유저 전체 자소서 목록 호출 총: {}개", resumes.size());
        return resumes.stream()
            .map(ResumeResponseDto::from)
            .toList();
    }
}
