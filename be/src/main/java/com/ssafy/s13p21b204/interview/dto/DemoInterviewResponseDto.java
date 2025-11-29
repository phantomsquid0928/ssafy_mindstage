package com.ssafy.s13p21b204.interview.dto;

import io.swagger.v3.oas.annotations.media.Schema;

@Schema(description = "시연용 면접 생성 응답 DTO")
public record DemoInterviewResponseDto(
    @Schema(description = "인터뷰 ID", example = "123")
    Long interviewId,
    
    @Schema(description = "질문 ID", example = "456")
    Long questionId,
    
    @Schema(description = "질문 오디오 파일 다운로드용 Presigned URL", example = "https://s3.amazonaws.com/bucket/intro_question.wav?X-Amz-Algorithm=...")
    String questionPresignedUrl
) {

}


