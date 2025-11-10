package com.ssafy.s13p21b204.interview.dto;

import io.swagger.v3.oas.annotations.media.Schema;
import jakarta.validation.constraints.NotEmpty;
import java.util.List;

@Schema(description = "면접 종료 요청 DTO")
public record InterviewEndRequestDto(
    @Schema(description = "인터뷰 ID", example = "1")
    @NotEmpty(message = "인터뷰 아이디는 필수입니다.")
    Long interviewId,
    @Schema(description = "면접 전체 녹화 음성 파일 presigned URL 리스트", example = "[\"https://s3.amazonaws.com/bucket/audio1.wav?X-Amz-Algorithm=...\", \"https://s3.amazonaws.com/bucket/audio2.wav?X-Amz-Algorithm=...\"]", required = true)
    @NotEmpty(message = "면접 음성 파일 presigned URL은 필수입니다.")
    List<String> preflightUrls
) {
}

