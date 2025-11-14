package com.ssafy.s13p21b204.interview.kafka;

import com.ssafy.s13p21b204.interview.kafka.dto.MainQuestionRequestMessage;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.stereotype.Component;

@Slf4j
@Component
@RequiredArgsConstructor
public class InterviewQuestionKafkaProducer {

    private static final String MAIN_QUESTION_REQUEST_TOPIC = "interview.main-question.request";

    // application.yml의 spring.kafka.producer 설정을 사용해서 만들어진 기본 KafkaTemplate
    private final KafkaTemplate<String, Object> kafkaTemplate;

    /**
     * 메인 질문 요청 메시지를 Kafka로 발행하는 메서드.
     *
     * @param message 인터뷰/유저/자소서 정보가 담긴 DTO
     */
    public void sendMainQuestionRequest(MainQuestionRequestMessage message) {
        String key = String.valueOf(message.getInterviewId()); // 순서 보장을 위한 메시지 키

        log.info("[KafkaProducer] 메인 질문 요청 메시지 발행 시작 - topic={}, key={}, eventId={}",
                MAIN_QUESTION_REQUEST_TOPIC, key, message.getEventId());

        kafkaTemplate
                .send(MAIN_QUESTION_REQUEST_TOPIC, key, message)
                .whenComplete((result, ex) -> {
                    if (ex != null) {
                        log.error("[KafkaProducer] 메인 질문 요청 메시지 발행 실패 - eventId={}", 
                                message.getEventId(), ex);
                    } else {
                        log.info("[KafkaProducer] 메인 질문 요청 메시지 발행 성공 - topic={}, partition={}, offset={}, eventId={}",
                                result.getRecordMetadata().topic(),
                                result.getRecordMetadata().partition(),
                                result.getRecordMetadata().offset(),
                                message.getEventId());
                    }
                });
    }
}

