package com.ssafy.s13p21b204.global.s3.controller;

import com.ssafy.s13p21b204.global.s3.dto.PresignedUrlRequestDto;
import com.ssafy.s13p21b204.global.s3.dto.PresignedUrlResponseDto;
import com.ssafy.s13p21b204.global.s3.service.S3Service;
import com.ssafy.s13p21b204.global.util.ApiResult;
import io.swagger.v3.oas.annotations.Hidden;
import io.swagger.v3.oas.annotations.Operation;
import io.swagger.v3.oas.annotations.media.Content;
import io.swagger.v3.oas.annotations.media.Schema;
import io.swagger.v3.oas.annotations.responses.ApiResponse;
import io.swagger.v3.oas.annotations.responses.ApiResponses;
import io.swagger.v3.oas.annotations.tags.Tag;
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import lombok.RequiredArgsConstructor;
import org.springframework.http.ResponseEntity;
import org.springframework.validation.annotation.Validated;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@Hidden
@Tag(name = "S3", description = "S3 Presigned URL 관련 API(임시)")
@RestController
@RequestMapping("/api/s3")
@RequiredArgsConstructor
@Validated
public class S3Controller {

  private final S3Service s3Service;

  @Operation(
      summary = "Presigned URL 발급",
      description = "S3에 파일을 업로드하거나 다운로드하기 위한 Presigned URL을 발급합니다. "
          + "업로드의 경우 발급받은 URL로 PUT 요청을, 다운로드의 경우 GET 요청을 보내면 됩니다."
  )
  @ApiResponses(value = {
      @ApiResponse(
          responseCode = "200",
          description = "Presigned URL 발급 성공",
          content = @Content(schema = @Schema(implementation = PresignedUrlResponseDto.class))
      ),
      @ApiResponse(
          responseCode = "400",
          description = "요청 파라미터가 올바르지 않습니다. (필수 값 누락, 파일 타입 오류 등)",
          content = @Content(schema = @Schema(implementation = ApiResult.class))
      ),
      @ApiResponse(
          responseCode = "500",
          description = "알 수 없는 서버 오류가 발생했습니다.",
          content = @Content(schema = @Schema(implementation = ApiResult.class))
      )
  })
  @PostMapping("/presigned-url")
  public ResponseEntity<ApiResult<PresignedUrlResponseDto>> generatePresignedUrl(
      @Valid @RequestBody PresignedUrlRequestDto requestDto) {

    PresignedUrlResponseDto response = s3Service.generatePresignedUrl(requestDto);

    return ResponseEntity.ok(ApiResult.success(response));
  }

  @Operation(
      summary = "S3 Key로 다운로드용 Presigned URL 발급",
      description = "이미 S3에 저장된 파일의 Key를 이용하여 다운로드용 Presigned URL을 발급합니다. "
          + "발급받은 URL로 GET 요청을 보내면 파일을 다운로드할 수 있습니다."
  )
  @ApiResponses(value = {
      @ApiResponse(
          responseCode = "200",
          description = "Presigned URL 발급 성공",
          content = @Content(schema = @Schema(implementation = PresignedUrlResponseDto.class))
      ),
      @ApiResponse(
          responseCode = "400",
          description = "S3 Key는 필수입니다.",
          content = @Content(schema = @Schema(implementation = ApiResult.class))
      ),
      @ApiResponse(
          responseCode = "500",
          description = "알 수 없는 서버 오류가 발생했습니다.",
          content = @Content(schema = @Schema(implementation = ApiResult.class))
      )
  })
  @GetMapping("/presigned-url")
  public ResponseEntity<ApiResult<PresignedUrlResponseDto>> generatePresignedUrlByKey(
      @RequestParam
      @NotBlank(message = "S3 Key는 필수입니다.")
      String s3Key) {

    PresignedUrlResponseDto response = s3Service.generatePresignedUrlByKey(s3Key);

    return ResponseEntity.ok(ApiResult.success(response));
  }
}

