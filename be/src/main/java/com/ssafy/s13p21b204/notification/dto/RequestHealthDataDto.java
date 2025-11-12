package com.ssafy.s13p21b204.notification.dto;

import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotNull;

public record RequestHealthDataDto(
    @NotNull(message = "interviewId는 필수입니다.")
    Long interviewId,

    @Min(value = 1, message = "durationSec는 1 이상이어야 합니다.")
    Integer durationSec
) {}


