package com.ssafy.s13p21b204.interview.service;

import com.ssafy.s13p21b204.answer.entity.Answer;
import com.ssafy.s13p21b204.answer.repository.AnswerRepository;
import com.ssafy.s13p21b204.global.exception.ApiException;
import com.ssafy.s13p21b204.global.exception.ErrorMessage;
import com.ssafy.s13p21b204.global.fastapi.dto.AiResumeQAItem;
import com.ssafy.s13p21b204.global.util.S3Util;
import com.ssafy.s13p21b204.interview.entity.Interview;
import com.ssafy.s13p21b204.interview.kafka.InterviewQuestionKafkaProducer;
import com.ssafy.s13p21b204.interview.kafka.dto.MainQuestionRequestMessage;
import com.ssafy.s13p21b204.interview.repository.InterviewRepository;
import com.ssafy.s13p21b204.jobPosting.entity.JobPosting;
import com.ssafy.s13p21b204.resume.entity.Resume;
import java.util.ArrayList;
import java.util.List;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/**
 * 메인 질문 생성 요청을 전담하는 서비스
 */
@Slf4j
@Service
@RequiredArgsConstructor
public class InterviewMainQuestionService {

    private final InterviewRepository interviewRepository;
    private final InterviewTicketService ticketService;
    private final InterviewQuestionKafkaProducer kafkaProducer;
    private final S3Util s3Util;
    private final AnswerRepository answerRepository;

    /**
     * 메인 질문 생성을 Kafka를 통해 비동기로 요청
     * 
     * @param userId 요청한 사용자 ID
     * @param interviewId 면접 ID
     */
    @Transactional(readOnly = true)
    public void requestMainQuestion(Long userId, Long interviewId) {
        log.info("[InterviewMainQuestionService] 메인 질문 요청 시작 - userId={}, interviewId={}", 
                userId, interviewId);

        // 1. 면접 존재 확인
        Interview interview = interviewRepository.findById(interviewId)
                .orElseThrow(() -> {
                    log.warn("[InterviewMainQuestionService] 면접 없음 - interviewId={}", interviewId);
                    return ApiException.of(HttpStatus.NOT_FOUND, ErrorMessage.INTERVIEW_NOT_FOUND);
                });

        // 2. 권한 확인: 본인의 면접인지 검증
        Resume resume = interview.getResume();
        if (resume == null || !resume.getUserId().equals(userId)) {
            log.warn("[InterviewMainQuestionService] 접근 권한 없음 - userId={}, resumeUserId={}", 
                    userId, resume != null ? resume.getUserId() : null);
            throw ApiException.of(HttpStatus.FORBIDDEN, ErrorMessage.ACCESS_DENIED);
        }

        // 3. Gatekeeper: Redis 티켓 검증 (일일 10회 제한)
        ticketService.validateMainQuestionTicket(userId);
        log.info("[InterviewMainQuestionService] 티켓 검증 통과 - userId={}", userId);

        // 4. JD Presigned URL 생성
        JobPosting jobPosting = resume.getJobPosting();
        String jdPresignedUrl = null;
        if (jobPosting != null && jobPosting.getS3PreferenceFileKey() != null 
                && !jobPosting.getS3PreferenceFileKey().isBlank()) {
            jdPresignedUrl = s3Util.generateDownloadPresignedUrl(jobPosting.getS3PreferenceFileKey());
            log.info("[InterviewMainQuestionService] JD Presigned URL 생성 완료");
        } else {
            log.warn("[InterviewMainQuestionService] JD 파일 없음 - jobPostingId={}", 
                    jobPosting != null ? jobPosting.getJobPostingId() : null);
        }

        // 5. Resume Q&A 리스트 구성 (AiInterviewInput 형식)
        List<Answer> answers = answerRepository.findByResumeId(resume.getResumeId());
        List<AiResumeQAItem> resumeQA = new ArrayList<>();
        for (int i = 0; i < answers.size(); i++) {
            Answer answer = answers.get(i);
            String num = String.valueOf(i + 1);
            String question = answer.getQuestion().getContent();
            String answerContent = answer.getContent() != null ? answer.getContent() : "";
            resumeQA.add(new AiResumeQAItem(num, question, answerContent, answerContent));
        }
        log.info("[InterviewMainQuestionService] Resume Q&A 구성 완료 - {}개 항목", resumeQA.size());

        // 6. TTS 파일 업로드용 Presigned URL 생성 (5개)
        List<String> savedTtsFileUrl = new ArrayList<>();
        for (int i = 1; i <= 5; i++) {
            String fileName = String.format("interview_%d_question_%d.wav", interviewId, i);
            S3Util.S3UploadInfo uploadInfo = s3Util.generateUploadPresignedUrl("interviews/questions", fileName);
            savedTtsFileUrl.add(uploadInfo.presignedUrl());
            log.info("[InterviewMainQuestionService] TTS Presigned URL {} 발급 완료 - key={}", i, uploadInfo.s3Key());
        }

        // 7. Payload 생성 (AiInterviewInput 형식)
        MainQuestionRequestMessage message = MainQuestionRequestMessage.of(
                interviewId,
                userId,
                resume.getResumeId(),
                jdPresignedUrl,
                resumeQA,
                savedTtsFileUrl
        );

        // 8. Kafka 발행
        kafkaProducer.sendMainQuestionRequest(message);
        log.info("[InterviewMainQuestionService] 메인 질문 요청 완료 - eventId={}", message.getEventId());
    }
}

