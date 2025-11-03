package com.ssafy.s13p21b204.jobPosting.service.impl;

import com.ssafy.s13p21b204.company.entity.Company;
import com.ssafy.s13p21b204.company.repository.CompanyRepository;
import com.ssafy.s13p21b204.global.entity.Status;
import com.ssafy.s13p21b204.global.exception.ApiException;
import com.ssafy.s13p21b204.global.exception.ErrorMessage;
import com.ssafy.s13p21b204.jobPosting.dto.JobPostingRequestDto;
import com.ssafy.s13p21b204.jobPosting.dto.JobPostingResponseDto;
import com.ssafy.s13p21b204.jobPosting.entity.JobPosting;
import com.ssafy.s13p21b204.jobPosting.repository.JobPostingRepository;
import com.ssafy.s13p21b204.jobPosting.service.JobPostingService;
import java.time.LocalDateTime;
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

  @Override
  @Transactional
  public void createJobPosting(JobPostingRequestDto jobPostingRequestDto) {
    log.info("[JobPostingService] 채용 공고 등록 시도");
    Company company = companyRepository.findById(jobPostingRequestDto.companyId()).orElseThrow(()->{
      log.warn("[JobPostingService] 채용 공고 등록 실패 - 지원하지 않는 기업");
      return ApiException.of(HttpStatus.NOT_FOUND, ErrorMessage.COMPANY_NOT_FOUND);
    });
    List<JobPosting> jobPostings = jobPostingRepository.findByCompanyCompanyId(jobPostingRequestDto.companyId());

    for(JobPosting jP : jobPostings) {
      if(jP.getStatus().equals(Status.ACTIVE)) {
       log.warn("[JobPostingService] 채용 공고 등록 실패 - 채용 진행 중");
       throw  ApiException.of(HttpStatus.CONFLICT,ErrorMessage.JOB_POSTING_ALREADY_EXISTS);
      }
    }

    JobPosting jobPosting = JobPosting.builder()
        .createdAt(jobPostingRequestDto.createdAt())
        .status(Status.ACTIVE)
        .company(company)
        .expiredAt(jobPostingRequestDto.expiredAt())
        .part(jobPostingRequestDto.part())
        .build();
    log.info("[JobPostingService] 채용 공고 등록 완료");
    jobPostingRepository.save(jobPosting);
  }

}
