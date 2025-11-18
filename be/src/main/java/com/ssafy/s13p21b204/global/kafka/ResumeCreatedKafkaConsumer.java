package com.ssafy.s13p21b204.global.kafka;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.ssafy.s13p21b204.answer.entity.Answer;
import com.ssafy.s13p21b204.answer.repository.AnswerRepository;
import com.ssafy.s13p21b204.global.exception.ApiException;
import com.ssafy.s13p21b204.global.fastapi.dto.AiInterviewInput;
import com.ssafy.s13p21b204.global.fastapi.dto.AiResumeQAItem;
import com.ssafy.s13p21b204.global.util.S3Util;
import com.ssafy.s13p21b204.global.util.S3Util.S3UploadInfo;
import com.ssafy.s13p21b204.jobPosting.entity.JobPosting;
import com.ssafy.s13p21b204.resume.dto.ResumeCreatedKafkaMessage;
import com.ssafy.s13p21b204.resume.entity.Resume;
import com.ssafy.s13p21b204.resume.event.InterviewCreationService;
import com.ssafy.s13p21b204.resume.event.InterviewStatusService;
import com.ssafy.s13p21b204.resume.repository.ResumeRepository;
import java.util.ArrayList;
import java.util.List;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.http.HttpStatus;
import org.springframework.kafka.annotation.KafkaListener;
import org.springframework.stereotype.Component;

@Component
@RequiredArgsConstructor
@Slf4j
public class ResumeCreatedKafkaConsumer {

  private final InterviewCreationService interviewCreationService;
  private final InterviewStatusService interviewStatusService;
  private final InterviewStartKafkaProducer interviewStartKafkaProducer;
  private final InterviewQuestionAudioReservationService questionAudioReservationService;
  private final ResumeRepository resumeRepository;
  private final AnswerRepository answerRepository;
  private final S3Util s3Util;
  private final ObjectMapper objectMapper;

  @KafkaListener(
      topics = "resume.created",
      groupId = "resume-workflow-group"
  )
  public void handleResumeCreated(String message) {
    log.info("[ResumeCreatedKafkaConsumer] 메시지 수신");

    try {
      ResumeCreatedKafkaMessage kafkaMessage = objectMapper.readValue(
          message,
          ResumeCreatedKafkaMessage.class
      );

      Long interviewId = null;
      try {
        // 1. Interview 생성
        interviewId = interviewCreationService.createInterview(
            kafkaMessage.getResumeId()
        );

        // 2. Resume, Answer, JobPosting 조회
        Resume resume = resumeRepository.findByIdWithJobPostingAndCompany(
            kafkaMessage.getResumeId()
        ).orElseThrow(() -> {
          log.error("[ResumeCreatedKafkaConsumer] Resume 조회 실패");
          return ApiException.of(HttpStatus.NOT_FOUND, kafkaMessage.toString());
        });

        List<Answer> answers = answerRepository.findByResumeId(
            kafkaMessage.getResumeId()
        );

        // 3. S3 Presigned URL 생성 (질문용)
        List<S3UploadInfo> uploadInfos = new ArrayList<>();
        List<String> presignedUrls = new ArrayList<>();
        for (int i = 1; i <= 5; i++) {
          String fileName = String.format("interview_%d_question_%d.wav", interviewId, i);
          S3UploadInfo uploadInfo = s3Util.generateUploadPresignedUrl(
              "interviews/questions", fileName
          );
          uploadInfos.add(uploadInfo);
          presignedUrls.add(uploadInfo.presignedUrl());
        }
        // FastAPI 응답을 처리할 Consumer가 동일한 순서의 S3 키를 활용할 수 있도록 Redis에 저장
        questionAudioReservationService.save(interviewId, uploadInfos);

        // 4. AiInterviewInput 생성
        AiInterviewInput aiInput = buildAiInterviewInput(
            resume.getJobPosting(),
            answers,
            presignedUrls
        );

        // 5. InterviewStartKafkaProducer로 메시지 발행
        // (다른 Consumer가 이 메시지를 받아서 FastAPI 호출 및 InterviewQuestion 생성)
        interviewStartKafkaProducer.sendStartInterview(interviewId, aiInput);

        log.info("[ResumeCreatedKafkaConsumer] Kafka 메시지 발행 완료 - interviewId={}",
            interviewId);

        // InterviewQuestion 생성은 InterviewStartKafkaConsumer에서 처리
        // 여기서는 상태 변경도 하지 않음 (InterviewStartKafkaConsumer에서 처리)

      } catch (Exception e) {
        log.error("[ResumeCreatedKafkaConsumer] 워크플로우 실패 - resumeId={}",
            kafkaMessage.getResumeId(), e);
        handleFailure(kafkaMessage.getResumeId(), interviewId);
      }

    } catch (Exception e) {
      log.error("[ResumeCreatedKafkaConsumer] 메시지 처리 실패", e);
    }
  }

  private AiInterviewInput buildAiInterviewInput(
      JobPosting jobPosting,
      List<Answer> answers,
      List<String> presignedUrls
  ) {
    String jd = s3Util.generateDownloadPresignedUrl(
        jobPosting.getS3PreferenceFileKey()
    );

    List<AiResumeQAItem> resumeQA = new ArrayList<>();
    for (int i = 0; i < answers.size(); i++) {
      Answer answer = answers.get(i);
      String num = String.valueOf(i + 1);
      String question = answer.getQuestion().getContent();
      String answerContent = answer.getContent() != null ? answer.getContent() : "";
      resumeQA.add(new AiResumeQAItem(num, question, answerContent, answerContent));
    }

    return new AiInterviewInput(
        jd != null ? jd : "",
        resumeQA,
        new ArrayList<>(),
        "",
        presignedUrls
    );
  }

  private void handleFailure(Long resumeId, Long interviewId) {
    if (interviewId != null) {
      interviewStatusService.markFailed(interviewId);
    } else {
      interviewStatusService.markFailedByResumeId(resumeId);
    }
  }
}