package com.ssafy.s13p21b204.interview.controller;

import com.ssafy.s13p21b204.global.util.ApiResult;
import com.ssafy.s13p21b204.global.util.S3Util.S3UploadInfo;
import com.ssafy.s13p21b204.global.fastapi.AiClient;
import com.ssafy.s13p21b204.global.fastapi.dto.AiEndInterviewInput;
import com.ssafy.s13p21b204.global.fastapi.dto.AiEndInterviewResponse;
import com.ssafy.s13p21b204.global.fastapi.dto.AiInterviewInput;
import com.ssafy.s13p21b204.global.fastapi.dto.AiInterviewResponse;
import com.ssafy.s13p21b204.interview.dto.InterviewQuestionResponseDto;
import com.ssafy.s13p21b204.interview.dto.InterviewReplyRequestDto;
import com.ssafy.s13p21b204.interview.dto.InterviewRequestDto;
import com.ssafy.s13p21b204.interview.dto.InterviewResponseDto;
import com.ssafy.s13p21b204.interview.dto.RelatedQuestionResponseDto;
import com.ssafy.s13p21b204.interview.service.InterviewService;
import com.ssafy.s13p21b204.security.UserPrincipal;
import io.swagger.v3.oas.annotations.Hidden;
import io.swagger.v3.oas.annotations.Operation;
import io.swagger.v3.oas.annotations.Parameter;
import io.swagger.v3.oas.annotations.media.Content;
import io.swagger.v3.oas.annotations.media.ExampleObject;
import io.swagger.v3.oas.annotations.responses.ApiResponse;
import io.swagger.v3.oas.annotations.responses.ApiResponses;
import io.swagger.v3.oas.annotations.tags.Tag;
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import java.util.List;
import lombok.RequiredArgsConstructor;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PatchMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@Tag(name = "인터뷰", description = "인터뷰 진행 API")
@RestController
@RequiredArgsConstructor
@RequestMapping("/api/Interview")
public class InterviewController {

  private final InterviewService interviewService;
  private final AiClient aiClient;

  /**
   * @deprecated 현재 사용하지 않는 엔드포인트입니다.
   */
  @Deprecated(since = "1.0", forRemoval = true)
  @Hidden
  @Operation(
      summary = "면접 시작",
      description = "자소서 기반으로 면접을 시작합니다."
  )
  @ApiResponses({
      @ApiResponse(responseCode = "200", description = "면접 시작 성공"),
      @ApiResponse(
          responseCode = "404",
          description = """
              • 자소서가 없습니다.
              """,
          content = @Content(
              examples = @ExampleObject(
                  value = "{\"success\": false, \"message\": \"자소서가 없습니다.\"}"
              )
          )
      )
  })
  @PostMapping("/start")
  public ResponseEntity<ApiResult<InterviewResponseDto>> start(
      @Valid @RequestBody InterviewRequestDto requestDto) {
    return ResponseEntity.ok(ApiResult.success(interviewService.start(requestDto)));
  }

  /**
   * @deprecated 현재 사용하지 않는 엔드포인트입니다.
   */
  @Deprecated(since = "1.0", forRemoval = true)
  @Hidden
  @Operation(
      summary = "면접 종료",
      description = "진행 중인 면접을 종료합니다."
  )
  @ApiResponses({
      @ApiResponse(responseCode = "200", description = "면접 종료 성공"),
      @ApiResponse(
          responseCode = "404",
          description = """
              • 면접이 없습니다.
              """,
          content = @Content(
              examples = @ExampleObject(
                  value = "{\"success\": false, \"message\": \"면접이 없습니다.\"}"
              )
          )
      )
  })
  @PostMapping("/end/{interviewId}")
  public ResponseEntity<ApiResult<InterviewResponseDto>> end(
      @PathVariable Long interviewId) {
    return ResponseEntity.ok(ApiResult.success(interviewService.end(interviewId)));
  }


  /**
   * @deprecated 현재 사용하지 않는 엔드포인트입니다.
   */
  @Deprecated(since = "1.0", forRemoval = true)
  @Hidden
  @Operation(
      summary = "AI 면접 시작(중계)",
      description = "AI 서버에 면접 시작을 전달하고 응답을 중계합니다."
  )
  @ApiResponses({
      @ApiResponse(responseCode = "200", description = "중계 성공")
  })
  @PostMapping("/ai/start")
  public ResponseEntity<ApiResult<AiInterviewResponse>> aiStart(
      @Valid @RequestBody AiInterviewInput input
  ) {
    return ResponseEntity.ok(ApiResult.success(aiClient.startInterview(input)));
  }

  /**
   * @deprecated 현재 사용하지 않는 엔드포인트입니다.
   */
  @Deprecated(since = "1.0", forRemoval = true)
  @Hidden
  @Operation(
      summary = "AI 면접 진행 턴(중계)",
      description = "사용자 오디오/히스토리를 AI 서버로 전달하고 응답을 중계합니다."
  )
  @ApiResponses({
      @ApiResponse(responseCode = "200", description = "중계 성공")
  })
  @PostMapping("/ai/turn")
  public ResponseEntity<ApiResult<AiInterviewResponse>> aiTurn(
      @Valid @RequestBody AiInterviewInput input
  ) {
    return ResponseEntity.ok(ApiResult.success(aiClient.answerInterview(input)));
  }

  /**
   * @deprecated 현재 사용하지 않는 엔드포인트입니다.
   */
  @Deprecated(since = "1.0", forRemoval = true)
  @Hidden
  @Operation(
      summary = "AI 면접 종료(중계)",
      description = "면접 종료 정보를 AI 서버로 전달하고 결과를 중계합니다."
  )
  @ApiResponses({
      @ApiResponse(responseCode = "200", description = "중계 성공")
  })
  @PostMapping("/ai/end")
  public ResponseEntity<ApiResult<AiEndInterviewResponse>> aiEnd(
      @Valid @RequestBody AiEndInterviewInput input
  ) {
    return ResponseEntity.ok(ApiResult.success(aiClient.endInterview(input)));
  }

  /**
   * @deprecated FastAPI가 동기로 즉시 응답하므로 콜백이 불필요합니다. 워크플로우에서 자동으로 상태를 업데이트합니다.
   */
  @Deprecated(since = "1.0", forRemoval = true)
  @Hidden
  @Operation(
      summary = "AI 완료 콜백(질문 생성 완료) - DEPRECATED",
      description = " 더 이상 사용되지 않습니다. FastAPI가 동기로 즉시 응답하므로 워크플로우에서 자동으로 상태를 업데이트합니다."
  )
  @ApiResponses({
      @ApiResponse(responseCode = "200", description = "상태 전환 성공"),
      @ApiResponse(
          responseCode = "404",
          description = """
              • 면접이 없습니다.
              """
      )
  })
  @PostMapping("/ai/ready/{resumeId}")
  public ResponseEntity<ApiResult<InterviewResponseDto>> aiReady(
      @PathVariable Long resumeId
  ) {
    return ResponseEntity.ok(ApiResult.success(interviewService.markReadyByResumeId(resumeId)));
  }

  @Operation(
      summary = "VR 면접 질문 Presigned URL 조회",
      description = "VR 면접 시작 시 대질문 5개의 다운로드용 Presigned URL을 조회합니다. 면접 상태가 NOT_STARTED일 때만 동작하며, 조회 시 상태가 IN_PROGRESS로 변경됩니다."
  )
  @ApiResponses({
      @ApiResponse(responseCode = "200", description = "조회 성공"),
      @ApiResponse(
          responseCode = "403",
          description = """
              • 접근 권한이 없습니다.
              """,
          content = @Content(
              examples = @ExampleObject(
                  value = "{\"success\": false, \"message\": \"접근 권한이 없습니다.\"}"
              )
          )
      ),
      @ApiResponse(
          responseCode = "404",
          description = """
              • 면접이 없습니다.
              • 면접 질문이 없습니다.
              """,
          content = @Content(
              examples = @ExampleObject(
                  value = "{\"success\": false, \"message\": \"면접이 없습니다.\"}"
              )
          )
      ),
      @ApiResponse(
          responseCode = "400",
          description = """
              • 면접을 시작할 수 없는 상태입니다.
              """,
          content = @Content(
              examples = @ExampleObject(
                  value = "{\"success\": false, \"message\": \"면접을 시작할 수 없는 상태입니다.\"}"
              )
          )
      )
  })
  @GetMapping("/{interviewId}/questions/presigned-urls")
  public ResponseEntity<ApiResult<List<InterviewQuestionResponseDto>>> getQuestionPresignedUrls(
      @AuthenticationPrincipal UserPrincipal userPrincipal,
      @PathVariable Long interviewId
  ) {
    return ResponseEntity.ok(
        ApiResult.success(
            interviewService.getQuestionPresignedUrls(interviewId, userPrincipal.getUserId()))
    );
  }

  @Operation(summary = "인터뷰 답변 등록(꼬리 질문 on)", description = "질문에 대한 유저의 답변(음성파일)을 등록하고, 꼬리질문을 반환합니다.")
  @PostMapping("/related")
  public ResponseEntity<ApiResult<RelatedQuestionResponseDto>> replyQuestion(
      @AuthenticationPrincipal UserPrincipal userPrincipal,
      @RequestBody InterviewReplyRequestDto interviewReplyRequestDto
  ) {

    return ResponseEntity.ok(ApiResult.success(
        interviewService.registerReplyWithRelatedQuestion(userPrincipal.getUserId(),
            interviewReplyRequestDto)));
  }

  @Operation(summary = "인터뷰 답변 등록(꼬리 질문 off)", description = "질문에 대한 유저의 답변(음성파일)을 등록합니다.")
  @PostMapping("/{questionId}")
  public ResponseEntity<ApiResult<Void>> replyRegister(
      @AuthenticationPrincipal UserPrincipal userPrincipal,
      @RequestBody InterviewReplyRequestDto interviewReplyRequestDto) {
    interviewService.registerReply(userPrincipal.getUserId(), interviewReplyRequestDto);
    return ResponseEntity.ok(ApiResult.success(null));
  }

  @Operation(summary = "(임시) 인터뷰 초기화 엔드 포인트")
  @PatchMapping("/{interviewId}")
  public ResponseEntity<ApiResult<Void>> reset(@PathVariable Long interviewId) {
    interviewService.resetInterview(interviewId);
    return ResponseEntity.ok(ApiResult.success(null));
  }

  @Operation(
      summary = "인터뷰 오디오 파일 업로드용 Presigned URL 발급",
      description = "인터뷰 오디오 파일(.wav)을 S3에 업로드하기 위한 Presigned URL을 발급합니다. "
          + "발급받은 URL로 클라이언트가 직접 S3에 PUT 요청을 보내 파일을 업로드할 수 있습니다. "
          + "URL은 15분간 유효하며, Redis 티켓으로 관리됩니다."
  )
  @ApiResponses({
      @ApiResponse(
          responseCode = "200",
          description = "Presigned URL 발급 성공"
      ),
      @ApiResponse(
          responseCode = "400",
          description = """
              • 파일명은 필수입니다.
              """,
          content = @Content(
              examples = @ExampleObject(
                  value = "{\"success\": false, \"message\": \"파일명은 필수입니다.\"}"
              )
          )
      ),
      @ApiResponse(
          responseCode = "500",
          description = """
              • 알 수 없는 서버 오류가 발생했습니다.
              """,
          content = @Content(
              examples = @ExampleObject(
                  value = "{\"success\": false, \"message\": \"알 수 없는 서버 오류가 발생했습니다.\"}"
              )
          )
      )
  })
  @PostMapping("/presigned-url")
  public ResponseEntity<ApiResult<S3UploadInfo>> generatePresignedUrl(
      @Parameter(description = "업로드할 파일명 (확장자 포함)", example = "interview-audio.wav")
      @RequestParam
      @NotBlank(message = "파일명은 필수입니다.")
      String fileName) {

    S3UploadInfo uploadInfo = interviewService.generateInterviewAudioUploadUrl(fileName);
    return ResponseEntity.ok(ApiResult.success(uploadInfo));
  }

}
