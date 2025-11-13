package com.ssafy.s13p21b204.notification.controller;

import com.ssafy.s13p21b204.global.util.ApiResult;
import com.ssafy.s13p21b204.notification.dto.RequestHealthDataDto;
import com.ssafy.s13p21b204.notification.dto.TokenCommitByUuidRequestDto;
import com.ssafy.s13p21b204.notification.dto.TokenRequestDto;
import com.ssafy.s13p21b204.notification.service.FirebasePushService;
import com.ssafy.s13p21b204.security.UserPrincipal;
import io.swagger.v3.oas.annotations.Operation;
import io.swagger.v3.oas.annotations.tags.Tag;
import jakarta.validation.Valid;
import lombok.RequiredArgsConstructor;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.validation.annotation.Validated;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@Tag(name = "푸시 알림", description = "Firebase 푸시 토큰 등록 및 요청 API")
@RestController
@RequiredArgsConstructor
@Validated
@RequestMapping("/api/firebase")
public class FirebaseController {

  private final FirebasePushService firebasePushService;

  @Operation(summary = "FCM 토큰 저장", description = "현재 로그인한 사용자의 디바이스 FCM 토큰을 저장합니다.")
  @PostMapping("/token")
  public ResponseEntity<ApiResult<Void>> saveToken(
      @AuthenticationPrincipal UserPrincipal userPrincipal,
      @Valid @RequestBody TokenRequestDto request
  ) {
    firebasePushService.saveToken(userPrincipal.getUserId(), request.token());
    return ResponseEntity.ok(ApiResult.success(null));
  }

  @Operation(summary = "FCM 토큰 저장(UUID 비인증)", description = "워치가 UUID와 함께 FCM 토큰을 제출하여 사용자에 매핑합니다.")
  @PostMapping("/token/commit")
  public ResponseEntity<ApiResult<Void>> commitTokenByUuid(
      @Valid @RequestBody TokenCommitByUuidRequestDto request
  ) {
    firebasePushService.saveTokenByUuid(request.uuid(), request.token());
    return ResponseEntity.ok(ApiResult.success(null));
  }

  @Operation(summary = "건강데이터 요청 푸시 전송", description = "현재 로그인한 사용자 디바이스로 건강데이터 전송 요청 메시지를 보냅니다.")
  @PostMapping("/request-health")
  public ResponseEntity<ApiResult<Void>> requestHealth(
      @AuthenticationPrincipal UserPrincipal userPrincipal,
      @Valid @RequestBody RequestHealthDataDto request
  ) {
    firebasePushService.sendHealthRequest(userPrincipal.getUserId(), request.interviewId(), request.durationSec());
    return ResponseEntity.ok(ApiResult.success(null));
  }
}


