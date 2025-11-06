package com.ssafy.s13p21b204.global.fastapi;

import com.ssafy.s13p21b204.global.exception.ApiException;
import com.ssafy.s13p21b204.global.fastapi.dto.AiEndInterviewInput;
import com.ssafy.s13p21b204.global.fastapi.dto.AiEndInterviewResponse;
import com.ssafy.s13p21b204.global.fastapi.dto.AiInterviewInput;
import com.ssafy.s13p21b204.global.fastapi.dto.AiInterviewResponse;
import com.ssafy.s13p21b204.global.fastapi.dto.AiOCRInput;
import com.ssafy.s13p21b204.global.fastapi.dto.AiTextResponse;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.http.HttpStatus;
import org.springframework.http.HttpStatusCode;
import org.springframework.http.MediaType;
import org.springframework.stereotype.Component;
import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.web.reactive.function.client.WebClientResponseException;
import reactor.core.publisher.Mono;
import reactor.util.retry.Retry;

import java.time.Duration;
import java.util.Collections;

@Component
@RequiredArgsConstructor
@Slf4j
public class AiClient {

    private final WebClient fastApiWebClient;

    /**
     * OCR API 호출 (우대사항 파일 텍스트 추출)
     */
    public AiTextResponse performOcr(String preSignedUrl) {
        AiOCRInput body = AiOCRInput.builder()
            .preSignedUrl(preSignedUrl)
            .build();

        return postJson("/api/v1/ocr", body, AiTextResponse.class)
            .block();  // 동기 처리
    }

    /**
     * 면접 시작 API 호출
     */
    public AiInterviewResponse startInterview(AiInterviewInput input) {
        return postJson("/api/v1/interview/start", input, AiInterviewResponse.class)
            .block();  // 동기 처리
    }

    /**
     * 면접 답변 API 호출
     */
    public AiInterviewResponse answerInterview(AiInterviewInput input) {
        return postJson("/api/v1/interview/answer", input, AiInterviewResponse.class)
            .block();  // 동기 처리
    }

    /**
     * 면접 종료 API 호출
     */
    public AiEndInterviewResponse endInterview(AiEndInterviewInput input) {
        return postJson("/api/v1/interview/end", input, AiEndInterviewResponse.class)
            .block();  // 동기 처리
    }

    /**
     * WebClient 기반 POST 요청 (비동기 - 동기 변환)
     * - 재시도 정책: 최대 3번, 500 에러 및 타임아웃 시
     * - 폴백 정책: 재시도 실패 시 에러 처리 또는 기본값 반환
     */
    private <T> Mono<T> postJson(String path, Object body, Class<T> responseType) {
        return fastApiWebClient.post()
            .uri(path)
            .contentType(MediaType.APPLICATION_JSON)
            .accept(MediaType.APPLICATION_JSON)
            .bodyValue(body)
            .retrieve()
            .onStatus(
                HttpStatusCode::is4xxClientError,
                clientResponse -> clientResponse.bodyToMono(String.class)
                    .flatMap(errorBody -> {
                        log.warn("[AiClient] {} 4xx 에러: status={}, body={}", 
                            path, clientResponse.statusCode(), errorBody);
                        return Mono.error(ApiException.of(
                            HttpStatus.valueOf(clientResponse.statusCode().value()),
                            errorBody.isBlank() ? "클라이언트 요청 오류" : errorBody
                        ));
                    })
            )
            .onStatus(
                HttpStatusCode::is5xxServerError,
                clientResponse -> clientResponse.bodyToMono(String.class)
                    .flatMap(errorBody -> {
                        log.warn("[AiClient] {} 5xx 에러: status={}, body={}", 
                            path, clientResponse.statusCode(), errorBody);
                        return Mono.error(new WebClientResponseException(
                            clientResponse.statusCode().value(),
                            "AI 서버 에러",
                            clientResponse.headers().asHttpHeaders(),
                            errorBody.getBytes(),
                            null
                        ));
                    })
            )
            .bodyToMono(responseType)
            // 재시도 정책: 최대 3번 재시도, 지수 백오프
            .retryWhen(Retry.backoff(3, Duration.ofSeconds(1))
                .filter(throwable -> {
                    // 5xx 에러 또는 타임아웃 시 재시도
                    if (throwable instanceof WebClientResponseException wcre) {
                        int statusCode = wcre.getStatusCode().value();
                        boolean shouldRetry = statusCode >= 500 && statusCode < 600;
                        if (shouldRetry) {
                            log.warn("[AiClient] {} 재시도 예정 - status={}", path, statusCode);
                        }
                        return shouldRetry;
                    }
                    // 타임아웃, 커넥션 에러 시 재시도
                    boolean isNetworkError = throwable instanceof java.net.ConnectException
                        || throwable instanceof java.util.concurrent.TimeoutException
                        || throwable.getCause() instanceof java.net.SocketTimeoutException;
                    
                    if (isNetworkError) {
                        log.warn("[AiClient] {} 네트워크 에러 - 재시도 예정: {}", path, throwable.getMessage());
                    }
                    return isNetworkError;
                })
                .doBeforeRetry(retrySignal -> 
                    log.info("[AiClient] {} 재시도 {}/3", path, retrySignal.totalRetries() + 1)
                )
            )
            // 폴백 정책: 재시도 실패 시 처리
            .onErrorResume(WebClientResponseException.class, e -> {
                log.error("[AiClient] {} 최종 실패 (WebClient 에러): status={}, body={}", 
                    path, e.getStatusCode(), e.getResponseBodyAsString());
                
                // 폴백: 특정 API는 기본값 반환 가능
                if (path.contains("/interview/start") && responseType == AiInterviewResponse.class) {
                    log.warn("[AiClient] {} 폴백: 기본 응답 반환", path);
                    return Mono.just(createDefaultInterviewResponse())
                        .cast(responseType);
                }
                
                return Mono.error(ApiException.of(
                    HttpStatus.valueOf(e.getStatusCode().value()),
                    e.getResponseBodyAsString()
                ));
            })
            .onErrorResume(ApiException.class, Mono::error)  // ApiException은 그대로 전파
            .onErrorResume(throwable -> {
                log.error("[AiClient] {} 최종 실패 (기타 에러): {}", path, throwable.getMessage(), throwable);
                
                // 타임아웃 에러
                if (throwable instanceof java.util.concurrent.TimeoutException
                    || throwable.getCause() instanceof java.net.SocketTimeoutException) {
                    return Mono.error(ApiException.of(
                        HttpStatus.GATEWAY_TIMEOUT,
                        String.format("AI API 타임아웃: %s", path)
                    ));
                }
                
                // 연결 에러
                if (throwable instanceof java.net.ConnectException
                    || throwable.getCause() instanceof java.net.UnknownHostException) {
                    return Mono.error(ApiException.of(
                        HttpStatus.SERVICE_UNAVAILABLE,
                        String.format("AI 서비스 연결 불가: %s", path)
                    ));
                }
                
                // 기타 에러
                return Mono.error(ApiException.of(
                    HttpStatus.INTERNAL_SERVER_ERROR,
                    "내부 오류가 발생했습니다."
                ));
            })
            .doOnSuccess(response -> 
                log.info("[AiClient] {} 요청 성공", path)
            );
    }


    private AiInterviewResponse createDefaultInterviewResponse() {
        return new AiInterviewResponse(
            "fallback",
            null,
            Collections.singletonList("면접 시스템이 일시적으로 사용 불가합니다. 잠시 후 다시 시도해주세요."),
            Collections.singletonList(0)
        );
    }
}
