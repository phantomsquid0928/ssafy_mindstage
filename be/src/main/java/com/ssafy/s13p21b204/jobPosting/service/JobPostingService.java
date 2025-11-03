package com.ssafy.s13p21b204.jobPosting.service;

import com.ssafy.s13p21b204.jobPosting.dto.JobPostingRequestDto;
import com.ssafy.s13p21b204.jobPosting.dto.JobPostingResponseDto;
import java.util.List;

public interface JobPostingService {

  /**
   * 채용공고 등록
   */
  void createJobPosting(JobPostingRequestDto jobPostingRequestDto);

