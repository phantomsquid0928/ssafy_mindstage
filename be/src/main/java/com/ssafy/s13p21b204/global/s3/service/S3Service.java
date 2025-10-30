package com.ssafy.s13p21b204.global.s3.service;

import com.ssafy.s13p21b204.global.s3.dto.PresignedUrlRequestDto;
import com.ssafy.s13p21b204.global.s3.dto.PresignedUrlResponseDto;

public interface S3Service {

  /**
   * Presigned URL 발급
   * @param requestDto Presigned URL 요청 정보
   * @return Presigned URL 응답
   */
  PresignedUrlResponseDto generatePresignedUrl(PresignedUrlRequestDto requestDto);

  /**
   * S3 Key로 다운로드용 Presigned URL 발급
   * @param s3Key S3 객체의 key
   * @return Presigned URL 응답
   */
  PresignedUrlResponseDto generatePresignedUrlByKey(String s3Key);
}

