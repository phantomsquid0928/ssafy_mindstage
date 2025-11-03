package com.ssafy.s13p21b204.jobPosting.dto;

import com.ssafy.s13p21b204.jobPosting.entity.JobPosting.Part;
import java.time.LocalDateTime;

public record JobPostingRequestDto(
    Long companyId,
    Part part,
    LocalDateTime createdAt,
    LocalDateTime expiredAt
) {

}
