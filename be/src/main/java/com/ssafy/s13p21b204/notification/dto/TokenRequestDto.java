package com.ssafy.s13p21b204.notification.dto;

import jakarta.validation.constraints.NotBlank;

public record TokenRequestDto(
    @NotBlank(message = "토큰은 필수입니다.")
    String token
) {}


