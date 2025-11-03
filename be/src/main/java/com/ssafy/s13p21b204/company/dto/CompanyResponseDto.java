package com.ssafy.s13p21b204.company.dto;

import com.ssafy.s13p21b204.company.entity.Company;
import com.ssafy.s13p21b204.company.entity.Company.Size;

public record CompanyResponseDto(
    Long companyId,
    String companyName,
    Size size
) {
  public static CompanyResponseDto of(Company company) {
    return new CompanyResponseDto(
        company.getCompanyId(),
        company.getName(),
        company.getSize()
    );
  }

}
