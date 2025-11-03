package com.ssafy.s13p21b204.jobPosting.controller;

import com.ssafy.s13p21b204.global.util.ApiResult;
import com.ssafy.s13p21b204.jobPosting.dto.JobPostingRequestDto;
import com.ssafy.s13p21b204.jobPosting.service.JobPostingService;
import io.swagger.v3.oas.annotations.Operation;
import io.swagger.v3.oas.annotations.tags.Tag;
import lombok.RequiredArgsConstructor;
import org.springframework.http.ResponseEntity;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@Tag(name = "(관리자) 채용 공고",description = "채용 공고 관리 API")
@RestController
@RequestMapping("/api/admin/JobPosting")
@RequiredArgsConstructor
@PreAuthorize("hasRole('ADMIN')")
public class JobPostingAdminController {

  private final JobPostingService jobPostingService;

  @Operation(summary = "채용 공고 등록", description = "서비스 중인 회사에 채용공고를 등록합니다.")
  @PostMapping("/register")
  public ResponseEntity<ApiResult<Void>> register(
      @RequestBody JobPostingRequestDto jobPostingRequestDto) {
    jobPostingService.createJobPosting(jobPostingRequestDto);
    return ResponseEntity.ok(ApiResult.create(null));
  }
}
