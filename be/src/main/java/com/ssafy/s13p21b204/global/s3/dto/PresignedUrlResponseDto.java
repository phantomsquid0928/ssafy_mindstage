package com.ssafy.s13p21b204.global.s3.dto;

import io.swagger.v3.oas.annotations.media.Schema;

@Schema(description = "Presigned URL 발급 응답")
public record PresignedUrlResponseDto(

    @Schema(description = "발급된 Presigned URL", example = "https://mindstage-bucket.s3.ap-northeast-2.amazonaws.com/...")
    String presignedUrl,

    @Schema(description = "S3에 저장될 파일의 전체 경로 (Key)", example = "profiles/uuid-filename.jpg")
    String fileKey,

    @Schema(description = "URL 만료 시간 (초)", example = "3600")
    long expirationSeconds
) {
}

