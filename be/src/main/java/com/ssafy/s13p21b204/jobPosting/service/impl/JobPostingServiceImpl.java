package com.ssafy.s13p21b204.jobPosting.service.impl;

import com.ssafy.s13p21b204.company.entity.Company;
import com.ssafy.s13p21b204.company.repository.CompanyRepository;
import com.ssafy.s13p21b204.global.entity.Status;
import com.ssafy.s13p21b204.global.exception.ApiException;
import com.ssafy.s13p21b204.global.exception.ErrorMessage;
import com.ssafy.s13p21b204.global.util.S3Util;
import com.ssafy.s13p21b204.jobPosting.dto.JobPostingRequestDto;
import com.ssafy.s13p21b204.jobPosting.entity.JobPosting;
import com.ssafy.s13p21b204.jobPosting.repository.JobPostingRepository;
import com.ssafy.s13p21b204.jobPosting.service.JobPostingService;
import com.ssafy.s13p21b204.question.dto.QuestionRequestDto;
import com.ssafy.s13p21b204.question.enttiy.Question;
import com.ssafy.s13p21b204.question.repository.QuestionRepository;
import java.util.ArrayList;
import java.util.List;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
@Slf4j
@RequiredArgsConstructor
public class JobPostingServiceImpl implements JobPostingService {

  private final JobPostingRepository jobPostingRepository;
  private final CompanyRepository companyRepository;
  private final QuestionRepository questionRepository;
  private final S3Util s3Util;

  @Override
  @Transactional
  public void createJobPosting(JobPostingRequestDto jobPostingRequestDto) {
    log.info("[JobPostingService] 채용 공고 등록 시도");

    // S3 업로드 티켓 검증 (PDF 파일이 있는 경우에만)
    if (jobPostingRequestDto.s3PreferenceFileKey() != null && !jobPostingRequestDto.s3PreferenceFileKey().isBlank()) {
      s3Util.validateAndConsumeS3Ticket(jobPostingRequestDto.s3PreferenceFileKey());
      log.info("[JobPostingService] S3 업로드 티켓 검증 완료 - s3Key: {}", jobPostingRequestDto.s3PreferenceFileKey());
    }

    Company company = companyRepository.findById(jobPostingRequestDto.companyId())
        .orElseThrow(() -> {
          log.warn("[JobPostingService] 채용 공고 등록 실패 - 지원하지 않는 기업");
          return ApiException.of(HttpStatus.NOT_FOUND, ErrorMessage.COMPANY_NOT_FOUND);
        });

    List<JobPosting> jobPostings = jobPostingRepository.findByCompanyCompanyId(
        jobPostingRequestDto.companyId());
    for (JobPosting jP : jobPostings) {
      if (jP.getStatus().equals(Status.ACTIVE)) {
        log.warn("[JobPostingService] 채용 공고 등록 실패 - 채용 진행 중");
        throw ApiException.of(HttpStatus.CONFLICT, ErrorMessage.JOB_POSTING_ALREADY_EXISTS);
      }
    }

    if (jobPostingRequestDto.questions() == null || jobPostingRequestDto.questions().isEmpty()) {
      log.warn("[JobPostingService] 채용 공고 등록 실패 - 질문이 없음");
      throw ApiException.of(HttpStatus.BAD_REQUEST, ErrorMessage.QUESTION_LIST_EMPTY);
    }

    JobPosting jobPosting = JobPosting.builder()
        .createdAt(jobPostingRequestDto.createdAt())
        .status(Status.ACTIVE)
        .company(company)
        .expiredAt(jobPostingRequestDto.expiredAt())
        .part(jobPostingRequestDto.part())
        .s3PreferenceFileKey(jobPostingRequestDto.s3PreferenceFileKey())
        .build();

    JobPosting savedJobPosting = jobPostingRepository.save(jobPosting);
    log.info("[JobPostingService] 채용 공고 등록 완료 ");

    List<Question> questions = new ArrayList<>();

    for (QuestionRequestDto questionDto : jobPostingRequestDto.questions()) {
      Question question = Question.builder()
          .jobPosting(savedJobPosting)
          .content(questionDto.question())
          .build();
      questions.add(question);
    }
    questionRepository.saveAll(questions);
    log.info("[JobPostingService] 질문 등록 완료 - 총 {}개", questions.size());
  }

  @Override
  public S3Util.S3UploadInfo generatePreferenceFileUploadUrl(String fileName) {
    log.info("[JobPostingService] 직무 우대사항 파일 업로드 URL 발급 시도 - fileName: {}", fileName);

    // S3Util을 사용하여 Presigned URL 발급 (Redis 티켓 자동 생성)
    S3Util.S3UploadInfo uploadInfo = s3Util.generateUploadPresignedUrl(
        "job-postings/preferences",  // S3 디렉토리 경로
        fileName
    );

    log.info("[JobPostingService] 업로드 URL 발급 완료 - s3Key: {}", uploadInfo.s3Key());
    return uploadInfo;
  }
}
