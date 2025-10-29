package com.ssafy.s13p21b204.user.service;

import com.ssafy.s13p21b204.user.dto.UserResponseDto;

public interface UserService {
  // OAuth2 관련 메서드는 추후 사용을 위해 주석 처리
  // User createOAuth2User(OAuth2UserInfo oAuth2UserInfo, Provider provider);

  UserResponseDto findMe(Long userId);
}
