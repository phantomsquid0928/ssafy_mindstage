package com.ssafy.s13p21b204.global.s3.dto;

import io.swagger.v3.oas.annotations.media.Schema;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Pattern;

@Schema(description = "Presigned URL 발급 요청")
public record PresignedUrlRequestDto(

    @Schema(description = "파일명 (확장자 포함)", example = "profile.jpg")
    @NotBlank(message = "파일명은 필수입니다.")
    String fileName,

    @Schema(description = "파일 타입 (upload: 업로드용, download: 다운로드용)", example = "upload", allowableValues = {"upload", "download"})
    @NotBlank(message = "파일 타입은 필수입니다.")
    @Pattern(regexp = "^(upload|download)$", message = "파일 타입은 upload 또는 download만 가능합니다.")
    String fileType,

    @Schema(description = "S3 버킷 내 디렉토리 경로 (선택사항)", example = "profiles", nullable = true)
    String directory
) {
}

