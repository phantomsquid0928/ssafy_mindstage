package com.ssafy.s13p21b204.interview.dto;

import io.swagger.v3.oas.annotations.media.Schema;
import jakarta.validation.constraints.NotEmpty;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Positive;
import java.util.List;

@Schema(description = "면접 종료 요청 DTO")
public record InterviewEndRequestDto(
    @Schema(description = "인터뷰 ID", example = "1", requiredMode = Schema.RequiredMode.REQUIRED)
    @NotNull(message = "인터뷰 ID는 필수입니다.")
    @Positive(message = "인터뷰 ID는 양수여야 합니다.")
    Long interviewId,
    
    @Schema(
        description = "면접 전체 녹화 음성 파일 presigned URL 리스트", 
        example = "[\"https://s3.amazonaws.com/bucket/audio1.wav?X-Amz-Algorithm=...\", \"https://s3.amazonaws.com/bucket/audio2.wav?X-Amz-Algorithm=...\"]", 
        requiredMode = Schema.RequiredMode.REQUIRED
    )
    @NotEmpty(message = "면접 음성 파일 presigned URL은 최소 1개 이상 필요합니다.")
    List<String> preflightUrls
) {
}

