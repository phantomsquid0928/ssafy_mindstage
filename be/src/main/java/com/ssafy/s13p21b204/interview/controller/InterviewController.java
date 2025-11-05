package com.ssafy.s13p21b204.interview.controller;

import com.ssafy.s13p21b204.global.util.ApiResult;
import com.ssafy.s13p21b204.global.fastapi.AiClient;
import com.ssafy.s13p21b204.global.fastapi.dto.AiEndInterviewInput;
import com.ssafy.s13p21b204.global.fastapi.dto.AiEndInterviewResponse;
import com.ssafy.s13p21b204.global.fastapi.dto.AiInterviewInput;
import com.ssafy.s13p21b204.global.fastapi.dto.AiInterviewResponse;
import com.ssafy.s13p21b204.interview.dto.InterviewRequestDto;
import com.ssafy.s13p21b204.interview.dto.InterviewResponseDto;
import com.ssafy.s13p21b204.interview.service.InterviewService;
import io.swagger.v3.oas.annotations.Operation;
import io.swagger.v3.oas.annotations.media.Content;
import io.swagger.v3.oas.annotations.media.ExampleObject;
import io.swagger.v3.oas.annotations.responses.ApiResponse;
import io.swagger.v3.oas.annotations.responses.ApiResponses;
import io.swagger.v3.oas.annotations.tags.Tag;
import jakarta.validation.Valid;
import lombok.RequiredArgsConstructor;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@Tag(name = "인터뷰", description = "인터뷰 진행 API")
@RestController
@RequiredArgsConstructor
@RequestMapping("/api/Interview")
public class InterviewController {

    private final InterviewService interviewService;
    private final AiClient aiClient;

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
    @io.swagger.v3.oas.annotations.Hidden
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
}
