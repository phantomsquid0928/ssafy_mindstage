package com.ssafy.s13p21b204.user.service.impl;

import com.ssafy.s13p21b204.global.exception.ApiException;
import com.ssafy.s13p21b204.global.exception.ErrorMessage;
import com.ssafy.s13p21b204.user.dto.UserResponseDto;
import com.ssafy.s13p21b204.user.entity.User;
import com.ssafy.s13p21b204.user.repository.UserRepository;
import com.ssafy.s13p21b204.user.service.UserService;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;

@Service
@RequiredArgsConstructor
@Slf4j
public class UserServiceImpl implements UserService {

  private final UserRepository userRepository;

  // OAuth2 관련 메서드는 추후 사용을 위해 주석 처리
  // OAuth2UserInfo 인터페이스가 구현되면 주석을 해제하여 사용 가능
  /*
  @Transactional
  @Override
  public User createOAuth2User(OAuth2UserInfo oAuth2UserInfo, Provider provider) {
    log.info("[UserService] OAuth2 가입 시도 provider:{}", provider);
    String email = oAuth2UserInfo.getEmail();
    if (email == null || email.isEmpty()) {
      log.warn("[UserService] OAuth2 가입 실패 - 이메일 미제공");
      throw ApiException.of(HttpStatus.BAD_REQUEST, ErrorMessage.OAUTH2_NOT_SUPPORT);
    }

    if (userRepository.existsByEmail(email)) {
      log.warn("[UserService] OAuth2 가입 실패 - 이미 가입한 유저");
      throw ApiException.of(HttpStatus.CONFLICT, ErrorMessage.EMAIL_ALREADY_EXISTS);
    }

    User u = User.builder()
        .email(email)
        .name(oAuth2UserInfo.getName() != null ? oAuth2UserInfo.getName() : "임시 닉네임")
        .role(Role.VISITOR) // 최초 등록 시 VISITOR로 설정
        .provider(provider)
        .build();

    User save = userRepository.save(u);
    log.info("[UserService] OAuth2 가입 성공");

    return save;
  }
  */

  @Override
  public UserResponseDto findMe(Long userId) {
    log.info("[UserService] 유저 조회 시도");
    User u = userRepository.findById(userId)
        .orElseThrow(() -> {
          log.warn("[UserService] 유저 조회 실패");
         return ApiException.of(HttpStatus.NOT_FOUND, ErrorMessage.USER_NOT_FOUND);
        });
    return UserResponseDto.from(u);
  }
}
