package com.ssafy.s13p21b204.interview.dto;

public record InterviewReplyRequestDto(
    Long questionId,
    String s3Key
) {

}
