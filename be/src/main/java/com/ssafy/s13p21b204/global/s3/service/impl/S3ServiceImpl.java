 package com.ssafy.s13p21b204.global.s3.service.impl;

import com.ssafy.s13p21b204.global.exception.ApiException;
import com.ssafy.s13p21b204.global.exception.ErrorMessage;
import com.ssafy.s13p21b204.global.s3.dto.PresignedUrlRequestDto;
import com.ssafy.s13p21b204.global.s3.dto.PresignedUrlResponseDto;
import com.ssafy.s13p21b204.global.s3.service.S3Service;
import java.time.Duration;
import java.util.UUID;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import software.amazon.awssdk.services.s3.model.GetObjectRequest;
import software.amazon.awssdk.services.s3.model.PutObjectRequest;
import software.amazon.awssdk.services.s3.presigner.S3Presigner;
import software.amazon.awssdk.services.s3.presigner.model.GetObjectPresignRequest;
import software.amazon.awssdk.services.s3.presigner.model.PresignedGetObjectRequest;
import software.amazon.awssdk.services.s3.presigner.model.PresignedPutObjectRequest;
import software.amazon.awssdk.services.s3.presigner.model.PutObjectPresignRequest;

@Service
@RequiredArgsConstructor
@Slf4j
public class S3ServiceImpl implements S3Service {

  private final S3Presigner s3Presigner;

  @Value("${cloud.aws.s3.bucket}")
  private String bucketName;

  // 업로드용 Presigned URL 만료 시간 (1시간)
  private static final long UPLOAD_PRESIGNED_URL_EXPIRATION_SECONDS = 3600;
  
  // 다운로드용 Presigned URL 만료 시간 (1시간)
  private static final long DOWNLOAD_PRESIGNED_URL_EXPIRATION_SECONDS = 3600;

  @Override
  public PresignedUrlResponseDto generatePresignedUrl(PresignedUrlRequestDto requestDto) {
    try {
      // 고유한 파일명 생성 (UUID + 원본 파일명)
      String uniqueFileName = generateUniqueFileName(requestDto.fileName());

      // 디렉토리가 있으면 경로에 포함
      String fileKey = requestDto.directory() != null && !requestDto.directory().isBlank()
          ? requestDto.directory() + "/" + uniqueFileName
          : uniqueFileName;

      String presignedUrl;

      // 파일 타입에 따라 Upload용 또는 Download용 Presigned URL 생성
      long expirationSeconds;
      if ("upload".equalsIgnoreCase(requestDto.fileType())) {
        presignedUrl = generateUploadPresignedUrl(fileKey);
        expirationSeconds = UPLOAD_PRESIGNED_URL_EXPIRATION_SECONDS;
        log.info("[S3Service] Upload Presigned URL 생성 성공: fileKey={}", fileKey);
      } else if ("download".equalsIgnoreCase(requestDto.fileType())) {
        presignedUrl = generateDownloadPresignedUrl(fileKey);
        expirationSeconds = DOWNLOAD_PRESIGNED_URL_EXPIRATION_SECONDS;
        log.info("[S3Service] Download Presigned URL 생성 성공: fileKey={}", fileKey);
      } else {
        throw ApiException.of(HttpStatus.BAD_REQUEST, "파일 타입은 upload 또는 download만 가능합니다.");
      }

      return new PresignedUrlResponseDto(
          presignedUrl,
          fileKey,
          expirationSeconds
      );

    } catch (Exception e) {
      log.error("[S3Service] Presigned URL 생성 실패: {}", e.getMessage(), e);
      throw ApiException.of(HttpStatus.INTERNAL_SERVER_ERROR, ErrorMessage.INTERNAL_SERVER_ERROR);
    }
  }

  @Override
  public PresignedUrlResponseDto generatePresignedUrlByKey(String s3Key) {
    try {
      // S3 key로 다운로드용 Presigned URL 생성
      String presignedUrl = generateDownloadPresignedUrl(s3Key);
      
      log.info("[S3Service] S3 Key로 Presigned URL 생성 성공: s3Key={}", s3Key);
      
      return new PresignedUrlResponseDto(
          presignedUrl,
          s3Key,
          DOWNLOAD_PRESIGNED_URL_EXPIRATION_SECONDS
      );
      
    } catch (Exception e) {
      log.error("[S3Service] S3 Key로 Presigned URL 생성 실패: {}", e.getMessage(), e);
      throw ApiException.of(HttpStatus.INTERNAL_SERVER_ERROR, ErrorMessage.INTERNAL_SERVER_ERROR);
    }
  }

  /**
   * 업로드용 Presigned URL 생성 (PUT)
   */
  private String generateUploadPresignedUrl(String fileKey) {
    PutObjectRequest putObjectRequest = PutObjectRequest.builder()
        .bucket(bucketName)
        .key(fileKey)
        .build();

    PutObjectPresignRequest presignRequest = PutObjectPresignRequest.builder()
        .signatureDuration(Duration.ofSeconds(UPLOAD_PRESIGNED_URL_EXPIRATION_SECONDS))
        .putObjectRequest(putObjectRequest)
        .build();

    PresignedPutObjectRequest presignedRequest = s3Presigner.presignPutObject(presignRequest);

    return presignedRequest.url().toString();
  }

  /**
   * 다운로드용 Presigned URL 생성 (GET)
   */
  private String generateDownloadPresignedUrl(String fileKey) {
    GetObjectRequest getObjectRequest = GetObjectRequest.builder()
        .bucket(bucketName)
        .key(fileKey)
        .build();

    GetObjectPresignRequest presignRequest = GetObjectPresignRequest.builder()
        .signatureDuration(Duration.ofSeconds(DOWNLOAD_PRESIGNED_URL_EXPIRATION_SECONDS))
        .getObjectRequest(getObjectRequest)
        .build();

    PresignedGetObjectRequest presignedRequest = s3Presigner.presignGetObject(presignRequest);

    return presignedRequest.url().toString();
  }

  /**
   * UUID를 활용한 고유 파일명 생성
   */
  private String generateUniqueFileName(String originalFileName) {
    String uuid = UUID.randomUUID().toString();
    return uuid + "_" + originalFileName;
  }
}

