package com.ssafy.s13p21b204.global.fastapi;

import com.ssafy.s13p21b204.global.exception.ApiException;
import com.ssafy.s13p21b204.global.fastapi.dto.AiEndInterviewInput;
import com.ssafy.s13p21b204.global.fastapi.dto.AiEndInterviewResponse;
import com.ssafy.s13p21b204.global.fastapi.dto.AiInterviewInput;
import com.ssafy.s13p21b204.global.fastapi.dto.AiInterviewResponse;
import com.ssafy.s13p21b204.global.fastapi.dto.AiOCRInput;
import com.ssafy.s13p21b204.global.fastapi.dto.AiTextResponse;
import lombok.extern.slf4j.Slf4j;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.web.client.RestTemplateBuilder;
import org.springframework.http.HttpEntity;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpMethod;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.stereotype.Component;
import org.springframework.web.client.HttpStatusCodeException;
import org.springframework.web.client.RestTemplate;
import org.springframework.web.client.ResourceAccessException;
import org.springframework.http.HttpStatus;
import org.springframework.http.converter.HttpMessageConversionException;
import java.net.ConnectException;
import java.net.SocketTimeoutException;
import java.net.UnknownHostException;

@Component
@Slf4j
public class AiClient {

    private final RestTemplate restTemplate;

    @Value("${ai.fastapi.base-url:http://localhost:8000}")
    private String baseUrl;

    public AiClient(RestTemplateBuilder restTemplateBuilder,
                    @Value("${ai.fastapi.base-url:http://localhost:8000}") String baseUrl) {
        this.baseUrl = baseUrl;
        this.restTemplate = restTemplateBuilder
            .connectTimeout(java.time.Duration.ofSeconds(5))
            .readTimeout(java.time.Duration.ofSeconds(60))
            .build();
    }

    public AiTextResponse performOcr(String preSignedUrl) {
        try {
            String url = baseUrl + "/api/v1/ocr";
            HttpHeaders headers = new HttpHeaders();
            headers.setContentType(MediaType.APPLICATION_JSON);
            headers.setAccept(java.util.List.of(MediaType.APPLICATION_JSON));
            AiOCRInput body = AiOCRInput.builder().preSignedUrl(preSignedUrl).build();
            HttpEntity<AiOCRInput> entity = new HttpEntity<>(body, headers);
            log.info("[AiClient] 외부 API POST 요청: {}", url);
            ResponseEntity<AiTextResponse> resp = restTemplate.exchange(
                url, HttpMethod.POST, entity, AiTextResponse.class);
            AiTextResponse responseBody = resp.getBody();
            if (responseBody == null) {
                log.error("[AiClient] OCR API 응답 바디 없음: status={}", resp.getStatusCode());
                throw ApiException.of(HttpStatus.BAD_GATEWAY, "OCR API에서 빈 응답이 반환되었습니다.");
            }
            log.info("[AiClient] OCR 요청 성공: status={}", responseBody.getStatus());
            return responseBody;
        } catch (HttpStatusCodeException e) {
            log.warn("[AiClient] OCR API 오류: status={}, body={}", e.getStatusCode().value(),
                safeMessage(e));
            throw ApiException.of(HttpStatus.valueOf(e.getStatusCode().value()), safeMessage(e));
        } catch (Exception e) {
            log.error("[AiClient] OCR 호출 실패: {}", e.getMessage(), e);
            throw mapToApiException("/api/v1/ocr", e);
        }
    }

    public AiInterviewResponse startInterview(AiInterviewInput input) {
        return postJson("/api/v1/interview/start", input, AiInterviewResponse.class);
    }

    public AiInterviewResponse answerInterview(AiInterviewInput input) {
        // FastAPI에서 /answer는 /start의 alias
        return postJson("/api/v1/interview/answer", input, AiInterviewResponse.class);
    }

    public AiEndInterviewResponse endInterview(AiEndInterviewInput input) {
        return postJson("/api/v1/interview/end", input, AiEndInterviewResponse.class);
    }

    private <T> T postJson(String path, Object body, Class<T> responseType) {
        try {
            String url = baseUrl + path;
            HttpHeaders headers = new HttpHeaders();
            headers.setContentType(MediaType.APPLICATION_JSON);
            headers.setAccept(java.util.List.of(MediaType.APPLICATION_JSON));
            HttpEntity<Object> entity = new HttpEntity<>(body, headers);
            log.info("[AiClient] 외부 API POST 요청: {}", url);
            ResponseEntity<T> resp = restTemplate.exchange(url, HttpMethod.POST, entity,
                responseType);
            T responseBody = resp.getBody();
            if (responseBody == null) {
                log.error("[AiClient] {} 응답 바디 없음: status={}", path, resp.getStatusCode());
                throw ApiException.of(HttpStatus.BAD_GATEWAY, "AI API에서 빈 응답이 반환되었습니다.");
            }
            log.info("[AiClient] {} 요청 성공", path);
            return responseBody;
        } catch (HttpStatusCodeException e) {
            log.warn("[AiClient] {} API 오류: status={}, body={}", path, e.getStatusCode().value(),
                safeMessage(e));
            throw ApiException.of(HttpStatus.valueOf(e.getStatusCode().value()), safeMessage(e));
        } catch (Exception e) {
            log.error("[AiClient] {} 호출 실패: {}", path, e.getMessage(), e);
            throw mapToApiException(path, e);
        }
    }

    private String safeMessage(HttpStatusCodeException e) {
        try {
            String body = e.getResponseBodyAsString();
            return body != null && !body.isBlank() ? body : e.getMessage();
        } catch (Exception ex) {
            return e.getMessage();
        }
    }

    private ApiException mapToApiException(String path, Exception e) {
        if (e instanceof ResourceAccessException rae) {
            Throwable cause = rae.getCause();
            if (cause instanceof SocketTimeoutException) {
                return ApiException.of(HttpStatus.GATEWAY_TIMEOUT, String.format("AI API 타임아웃: %s", path));
            }
            if (cause instanceof UnknownHostException || cause instanceof ConnectException) {
                return ApiException.of(HttpStatus.SERVICE_UNAVAILABLE, String.format("AI 서비스 연결 불가: %s", path));
            }
            return ApiException.of(HttpStatus.SERVICE_UNAVAILABLE, String.format("AI 서비스 접근 실패: %s", path));
        }

        if (e instanceof HttpMessageConversionException) {
            return ApiException.of(HttpStatus.BAD_GATEWAY, String.format("AI 응답 파싱 실패: %s", path));
        }

        return ApiException.of(HttpStatus.INTERNAL_SERVER_ERROR, "내부 오류가 발생했습니다.");
    }
}
