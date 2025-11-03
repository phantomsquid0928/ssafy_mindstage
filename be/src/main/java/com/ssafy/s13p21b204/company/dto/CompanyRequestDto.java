package com.ssafy.s13p21b204.company.dto;

import com.ssafy.s13p21b204.company.entity.Company.Size;

public record CompanyRequestDto(
    String companyName,
    Size size
) {

}
