package com.ssafy.s13p21b204.jobPosting.controller;

import com.ssafy.s13p21b204.jobPosting.service.JobPostingService;
import io.swagger.v3.oas.annotations.tags.Tag;
import lombok.RequiredArgsConstructor;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@Tag(name = "채용 공고",description = "채용 공고 관리 API")
@RestController
@RequestMapping("/api/JobPosting")
@RequiredArgsConstructor
public class JobPostingController {

  private final JobPostingService jobPostingService;


}
