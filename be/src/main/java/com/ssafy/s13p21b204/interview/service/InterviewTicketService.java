package com.ssafy.s13p21b204.interview.service;

import com.ssafy.s13p21b204.global.exception.ApiException;
import com.ssafy.s13p21b204.global.exception.ErrorMessage;
import java.time.Duration;
import java.time.LocalDate;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.dao.DataAccessException;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;

@Slf4j
@Service
@RequiredArgsConstructor
public class InterviewTicketService {

    private final StringRedisTemplate redisTemplate;
    
    private static final String KEY_PREFIX = "ticket:main-question:"; // key 예: ticket:main-question:3:2025-11-14
    private static final int DAILY_LIMIT = 10;

    /**
     * 메인 질문 요청 전에 호출되는 "Gatekeeper".
     * - userId별, 날짜별로 카운트를 1 증가시키고
     * - 한도가 넘으면 예외를 던진다.
     */
    public void validateMainQuestionTicket(Long userId) {
        String today = LocalDate.now().toString(); // 2025-11-14
        String key = KEY_PREFIX + userId + ":" + today;

        try {
            Long count = redisTemplate.opsForValue().increment(key);

            if (count != null && count == 1L) {
                // 오늘 처음 쓰는 키라면 TTL 1일 설정
                redisTemplate.expire(key, Duration.ofDays(1));
            }

            if (count != null && count > DAILY_LIMIT) {
                log.warn("[InterviewTicketService] 메인 질문 요청 횟수 초과 - userId={}, count={}, limit={}", 
                        userId, count, DAILY_LIMIT);
                throw ApiException.of(HttpStatus.TOO_MANY_REQUESTS, ErrorMessage.MAIN_QUESTION_TICKET_EXCEEDED);
            }

            log.info("[InterviewTicketService] 메인 질문 티켓 검증 통과 - userId={}, count={}/{}", 
                    userId, count, DAILY_LIMIT);

        } catch (ApiException e) {
            // ApiException은 그대로 던짐 (429 응답 처리)
            throw e;
        } catch (DataAccessException e) {
            // Redis 장애 시 "막을 수 없으니" 일단 통과시키는 전략 (MVP)
            // 운영에서 정책 바꾸고 싶으면 여기 손보면 됨.
            log.error("[InterviewTicketService] Redis 장애 발생, 티켓 검증 우회 - userId={}", userId, e);
        }
    }
}

