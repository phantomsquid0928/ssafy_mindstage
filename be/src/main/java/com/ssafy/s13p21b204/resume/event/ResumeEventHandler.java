package com.ssafy.s13p21b204.resume.event;

import com.ssafy.s13p21b204.answer.service.AnswerService;
import com.ssafy.s13p21b204.global.entity.ProgressStatus;
import com.ssafy.s13p21b204.global.fastapi.AiClient;
import com.ssafy.s13p21b204.global.fastapi.dto.AiInterviewInput;
import com.ssafy.s13p21b204.global.fastapi.dto.AiInterviewResponse;
import com.ssafy.s13p21b204.global.fastapi.dto.AiResumeQAItem;
import com.ssafy.s13p21b204.global.util.S3Util;
import com.ssafy.s13p21b204.interview.entity.Interview;
import com.ssafy.s13p21b204.interview.repository.InterviewRepository;
import com.ssafy.s13p21b204.interview.entity.InterviewQuestion;
import com.ssafy.s13p21b204.interview.repository.InterviewQuestionRepository;
import com.ssafy.s13p21b204.jobPosting.entity.JobPosting;
import com.ssafy.s13p21b204.resume.entity.Resume;
import com.ssafy.s13p21b204.resume.repository.ResumeRepository;
import com.ssafy.s13p21b204.answer.entity.Answer;
import com.ssafy.s13p21b204.answer.repository.AnswerRepository;
import com.ssafy.s13p21b204.global.exception.ApiException;
import com.ssafy.s13p21b204.global.exception.ErrorMessage;
import java.util.ArrayList;
import java.util.List;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.http.HttpStatus;
import org.springframework.scheduling.annotation.Async;
import org.springframework.stereotype.Component;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

/**
 * Resume 생성 이벤트 처리
 * Resume - Answer 등록 - Interview 생성 - FastAPI 호출 - InterviewQuestion 생성 - Interview상태 변경
 */
@Component
@RequiredArgsConstructor
@Slf4j
public class ResumeEventHandler {

    private final ResumeRepository resumeRepository;
    private final InterviewRepository interviewRepository;
    private final AnswerRepository answerRepository;
    private final AnswerService answerService;
    private final InterviewQuestionRepository interviewQuestionRepository;
    private final S3Util s3Util;
    private final AiClient aiClient;

    /**
     * Resume 생성 이벤트 처리
     * - Resume 트랜잭션 커밋 후 실행
     * - 비동기로 실행되어 API 응답 속도에 영향 없음
     * - 내부는 순차적으로 진행
     */
    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    @Async("interviewWorkflowExecutor")
    public void handleResumeCreated(ResumeCreatedEvent event) {
        log.info("[ResumeEventHandler] Resume 생성 이벤트 처리 시작 - resumeId={}", event.resumeId());

        Long interviewId = null;
        try {
            // Step 1: Answer 등록
            registerAnswers(event);

            // Step 2: Interview 생성
            interviewId = createInterview(event);

            // Step 3: FastAPI 호출 - InterviewQuestion 생성 (WebClient가 3회 재시도 후 실패 시 예외 발생)
            createInterviewQuestions(interviewId, event);

            // Step 4: Interview 상태 변경 (CREATING - NOT_STARTED)
            updateInterviewStatus(interviewId);

            log.info("[ResumeEventHandler] Resume 생성 이벤트 처리 완료 - resumeId={}", event.resumeId());

        } catch (ApiException e) {
            // 비즈니스 로직 에러 (데이터 조회 실패 등)
            log.warn("[ResumeEventHandler] Resume 생성 이벤트 처리 실패 (비즈니스 로직 에러) - resumeId={}, interviewId={}, message={}", 
                event.resumeId(), interviewId, e.getMessage());
            
            // Interview 상태를 FAILED로 변경
            if (interviewId != null) {
                markInterviewAsFailed(interviewId);
            } else {
                // Interview 생성 전 실패 시, ResumeId로 Interview 조회 시도
                try {
                    Interview interview = interviewRepository.findByResumeResumeId(event.resumeId())
                        .orElse(null);
                    if (interview != null) {
                        markInterviewAsFailed(interview.getInterviewId());
                    }
                } catch (Exception ex) {
                    log.warn("[ResumeEventHandler] Interview 실패 상태 변경 실패 (비즈니스 로직 에러) - resumeId={}", 
                        event.resumeId(), ex);
                }
            }
        } catch (Exception e) {
            // 엔드투엔드 통신 실패 또는 예상치 못한 에러
            log.error("[ResumeEventHandler] Resume 생성 이벤트 처리 실패 - resumeId={}, interviewId={}", 
                event.resumeId(), interviewId, e);
            
            // Interview 상태를 FAILED로 변경
            if (interviewId != null) {
                markInterviewAsFailed(interviewId);
            } else {
                // Interview 생성 전 실패 시, ResumeId로 Interview 조회 시도
                try {
                    Interview interview = interviewRepository.findByResumeResumeId(event.resumeId())
                        .orElse(null);
                    if (interview != null) {
                        markInterviewAsFailed(interview.getInterviewId());
                    }
                } catch (Exception ex) {
                    log.error("[ResumeEventHandler] Interview 실패 상태 변경 실패 - resumeId={}", 
                        event.resumeId(), ex);
                }
            }
        }
    }

    /**
     * Step 1: Answer 등록
     */
    @Transactional
    protected void registerAnswers(ResumeCreatedEvent event) {
        log.info("[ResumeEventHandler] Step 1: Answer 등록 시작 - resumeId={}", event.resumeId());
        
        answerService.registerAll(event.resumeId(), event.answers());
        
        log.info("[ResumeEventHandler] Step 1: Answer 등록 완료");
    }

    /**
     * Step 2: Interview 생성
     */
    @Transactional
    protected Long createInterview(ResumeCreatedEvent event) {
        log.info("[ResumeEventHandler] Step 2: Interview 생성 시작 - resumeId={}", event.resumeId());

        Resume resume = resumeRepository.findById(event.resumeId())
            .orElseThrow(() -> {
                log.warn("[ResumeEventHandler] Step 2: Resume 조회 실패 - resumeId={}", event.resumeId());
                return ApiException.of(HttpStatus.NOT_FOUND, ErrorMessage.RESUME_NOT_FOUND);
            });

        Interview interview = Interview.builder()
            .resume(resume)
            .progressStatus(ProgressStatus.CREATING)
            .relatedQuestion(false)
            .build();

        Interview saved = interviewRepository.save(interview);
        log.info("[ResumeEventHandler] Step 2: Interview 생성 완료 - interviewId={}", saved.getInterviewId());

        return saved.getInterviewId();
    }

    /**
     * Step 3: FastAPI 호출 - InterviewQuestion 생성
     * - FastAPI는 WebClient로 비동기 통신 (향후 Kafka/RabbitMQ 대체 가능)
     * - Presigned URL을 미리 발급하여 FastAPI 요청에 포함
     * - FastAPI가 해당 URL에 TTS 음성 파일 업로드
     */
    @Transactional
    protected void createInterviewQuestions(Long interviewId, ResumeCreatedEvent event) {
        log.info("[ResumeEventHandler] Step 3: FastAPI 호출 시작 - interviewId={}", interviewId);

        try {
            // Resume 및 관련 데이터 조회 (JobPosting, Company까지 함께 로딩)
            Resume resume = resumeRepository.findByIdWithJobPostingAndCompany(event.resumeId())
                .orElseThrow(() -> {
                    log.warn("[ResumeEventHandler] Step 3: Resume 조회 실패 - resumeId={}", event.resumeId());
                    return ApiException.of(HttpStatus.NOT_FOUND, ErrorMessage.RESUME_NOT_FOUND);
                });

            JobPosting jobPosting = resume.getJobPosting();

            // Answer 조회 (자소서 내용)
            List<Answer> answers = answerRepository.findByResumeId(event.resumeId());

            // Step 1: 예상 질문 개수(5개)만큼 Presigned URL 미리 발급
            int expectedQuestionCount = 5;
            List<S3Util.S3UploadInfo> uploadInfos = new ArrayList<>();
            List<String> presignedUrls = new ArrayList<>();
            
            for (int i = 1; i <= expectedQuestionCount; i++) {
                // FastAPI에서 요구하는 오디오 포맷(.wav)에 맞춰 파일 확장자 지정
                String fileName = String.format("interview_%d_question_%d.wav", interviewId, i);
                S3Util.S3UploadInfo uploadInfo = s3Util.generateUploadPresignedUrl(
                    "interviews/questions", 
                    fileName
                );
                uploadInfos.add(uploadInfo);
                presignedUrls.add(uploadInfo.presignedUrl());
                
                log.info("[ResumeEventHandler] Presigned URL 발급 [{}/{}] - s3Key: {}", 
                    i, expectedQuestionCount, uploadInfo.s3Key());
            }

            // Step 2: FastAPI 입력 데이터 구성 (Presigned URL 포함)
            AiInterviewInput aiInput = buildAiInterviewInput(jobPosting, answers, presignedUrls);

            // Step 3: FastAPI 호출 (Presigned URL 포함)
            AiInterviewResponse response = aiClient.startInterview(aiInput);

            int actualQuestionCount = response.textFromTts() != null 
                ? response.textFromTts().size() 
                : 0;
            
            log.info("[ResumeEventHandler] FastAPI 응답 수신 - 질문 {}개", actualQuestionCount);

            // Step 3-1: 질문 개수 검증 (5개가 아니면 실패)
            if (actualQuestionCount != expectedQuestionCount) {
                log.error("[ResumeEventHandler] Step 3: 질문 개수 불일치 - interviewId={}, 기대: {}개, 실제: {}개", 
                    interviewId, expectedQuestionCount, actualQuestionCount);
                throw ApiException.of(HttpStatus.UNPROCESSABLE_ENTITY, 
                    ErrorMessage.INTERVIEW_QUESTION_COUNT_MISMATCH);
            }

            // Step 4: InterviewQuestion 생성 (미리 발급한 s3Key 사용)
            List<InterviewQuestion> questions = new ArrayList<>();
            
            if (response.textFromTts() != null && !response.textFromTts().isEmpty()) {
                
                for (int i = 0; i < actualQuestionCount; i++) {
                    String questionText = response.textFromTts().get(i);
                    
                    // 미리 발급한 s3Key 사용 (인덱스 매칭)
                    String s3Key = i < uploadInfos.size() 
                        ? uploadInfos.get(i).s3Key() 
                        : null;
                    
                    if (s3Key == null) {
                        log.warn("[ResumeEventHandler] Presigned URL 부족 - 질문 {}번째는 s3Key 없음", i + 1);
                        continue;
                    }

                    // 면접관 타입 (talker) 매핑: 0 - STRICT, 1 - LAX
                    InterviewQuestion.Difficult difficult = InterviewQuestion.Difficult.LAX;
                    if (response.talker() != null && i < response.talker().size()) {
                        int talkerType = response.talker().get(i);
                        difficult = talkerType == 0 
                            ? InterviewQuestion.Difficult.STRICT 
                            : InterviewQuestion.Difficult.LAX;
                    }

                    // InterviewQuestion 엔티티 생성
                    InterviewQuestion question = InterviewQuestion.builder()
                        .interviewId(interviewId)
                        .content(questionText)
                        .s3Key(s3Key)  // 미리 발급한 s3Key 사용
                        .difficult(difficult)
                        .build();

                    questions.add(question);

                    log.info("[ResumeEventHandler] 질문 생성 [{}/{}] - s3Key: {}, difficult: {}", 
                        i + 1, actualQuestionCount, s3Key, difficult);
                }
            }

            // 배치 저장 (N+1 문제 방지)
            if (!questions.isEmpty()) {
                interviewQuestionRepository.saveAll(questions);
                log.info("[ResumeEventHandler] Step 3: InterviewQuestion 생성 완료 - 총 {}개", 
                    questions.size());
                
                // Step 5: S3 파일 검증 (저장 직후 검증)
                validateS3Files(interviewId, questions);
            } else {
                log.warn("[ResumeEventHandler] Step 3: FastAPI 응답에 질문이 없음 - interviewId={}", 
                    interviewId);
                throw ApiException.of(HttpStatus.CONFLICT, ErrorMessage.INTERVIEW_QUESTIONS_NOT_GENERATED);
            }

        } catch (ApiException e) {
            // ApiException은 그대로 재전파
            log.error("[ResumeEventHandler] Step 3: FastAPI 호출 실패 - interviewId={} (WebClient 3회 재시도 완료)", 
                interviewId, e);
            throw e;
        } catch (Exception e) {
            // 엔드투엔드 통신 실패 (FastAPI 호출 실패)
            log.error("[ResumeEventHandler] Step 3: FastAPI 호출 실패 - interviewId={} (WebClient 3회 재시도 완료)", 
                interviewId, e);
            // 예외를 상위로 전파하여 메인 핸들러에서 FAILED 처리
            throw ApiException.of(HttpStatus.BAD_GATEWAY, ErrorMessage.AI_SERVICE_CALL_FAILED);
        }
    }

    /**
     * Step 5: S3 파일 검증 및 실패한 질문 처리
     * 모든 질문(5개)의 S3 파일이 존재해야 성공, 하나라도 실패하면 전체 실패 처리
     */
    @Transactional
    protected void validateS3Files(Long interviewId, List<InterviewQuestion> questions) {
        log.info("[ResumeEventHandler] Step 5: S3 파일 검증 시작 - interviewId={}, 질문 수: {}", 
            interviewId, questions.size());
        
        int expectedCount = 5; // 모든 질문이 있어야 함
        List<InterviewQuestion> validQuestions = new ArrayList<>();
        List<Long> failedQuestionIds = new ArrayList<>();
        
        for (InterviewQuestion question : questions) {
            boolean exists = s3Util.doesObjectExist(question.getS3Key());
            
            if (exists) {
                validQuestions.add(question);
            } else {
                failedQuestionIds.add(question.getInterviewQuestionId());
                log.warn("[ResumeEventHandler] S3 파일 누락 - interviewId={}, questionId={}, s3Key={}", 
                    interviewId, question.getInterviewQuestionId(), question.getS3Key());
            }
        }
        
        int totalCount = questions.size();
        int validCount = validQuestions.size();
        int failedCount = failedQuestionIds.size();
        
        log.info("[ResumeEventHandler] Step 5: S3 파일 검증 완료 - interviewId={}, 전체: {}개, 유효: {}개, 실패: {}개", 
            interviewId, totalCount, validCount, failedCount);
        
        // 부분 실패도 전체 실패 처리: 하나라도 실패하면 전체 실패
        if (failedCount > 0 || validCount < expectedCount) {
            log.error("[ResumeEventHandler] Step 5: S3 파일 검증 실패 - interviewId={}, 유효: {}개, 실패: {}개 (필요: {}개)", 
                interviewId, validCount, failedCount, expectedCount);
            
            // 실패한 질문 제거
            if (!failedQuestionIds.isEmpty()) {
                interviewQuestionRepository.deleteAllById(failedQuestionIds);
                log.info("[ResumeEventHandler] Step 5: 실패한 질문 제거 완료 - interviewId={}, 제거 개수: {}", 
                    interviewId, failedQuestionIds.size());
            }
            
            // Interview 상태를 FAILED로 변경
            markInterviewAsFailed(interviewId);
            throw ApiException.of(HttpStatus.UNPROCESSABLE_ENTITY, ErrorMessage.S3_FILE_VALIDATION_FAILED);
        }
        
        log.info("[ResumeEventHandler] Step 5: S3 파일 검증 성공 - 모든 질문 파일이 존재함 - interviewId={}", interviewId);
    }

    /**
     * Step 4: Interview 상태 변경 (CREATING - NOT_STARTED)
     */
    @Transactional
    protected void updateInterviewStatus(Long interviewId) {
        log.info("[ResumeEventHandler] Step 4: Interview 상태 변경 시작 - interviewId={}", interviewId);

        Interview interview = interviewRepository.findById(interviewId)
            .orElseThrow(() -> {
                log.warn("[ResumeEventHandler] Step 4: Interview 조회 실패 - interviewId={}", interviewId);
                return ApiException.of(HttpStatus.NOT_FOUND, ErrorMessage.INTERVIEW_NOT_FOUND);
            });

        interview.markReady();
        interviewRepository.save(interview);

        log.info("[ResumeEventHandler] Step 4: Interview 상태 변경 완료 - NOT_STARTED");
    }

    /**
     * Interview 상태를 FAILED로 변경
     * 워크플로우 실패 시 호출됨
     */
    @Transactional
    protected void markInterviewAsFailed(Long interviewId) {
        try {
            log.info("[ResumeEventHandler] Interview 실패 상태 변경 시작 - interviewId={}", interviewId);

            Interview interview = interviewRepository.findById(interviewId)
                .orElseThrow(() -> {
                    log.warn("[ResumeEventHandler] Interview 실패 상태 변경: Interview 조회 실패 - interviewId={}", 
                        interviewId);
                    return ApiException.of(HttpStatus.NOT_FOUND, ErrorMessage.INTERVIEW_NOT_FOUND);
                });

            interview.markAsFailed();
            interviewRepository.save(interview);

            log.info("[ResumeEventHandler] Interview 실패 상태 변경 완료 - interviewId={}, status=FAILED", 
                interviewId);

        } catch (ApiException e) {
            log.warn("[ResumeEventHandler] Interview 실패 상태 변경 실패 (비즈니스 로직 에러) - interviewId={}", 
                interviewId, e);
            // 실패 상태 변경 자체가 실패해도 예외를 전파하지 않음 (로그만 남김)
        } catch (Exception e) {
            log.error("[ResumeEventHandler] Interview 실패 상태 변경 중 예상치 못한 에러 - interviewId={}", 
                interviewId, e);
            // 실패 상태 변경 자체가 실패해도 예외를 전파하지 않음 (로그만 남김)
        }
    }

    /**
     * AI 입력 데이터 구성
     * - jd: 직무 설명 (JobPosting에서 추출)
     * - resume: 자소서 Q&A 리스트
     * - ttsUploadPresignedUrls: TTS 음성 파일 업로드용 Presigned URL 리스트
     */
    private AiInterviewInput buildAiInterviewInput(
        JobPosting jobPosting, 
        List<Answer> answers,
        List<String> presignedUrls
    ) {
        // JD (직무 설명) - FastAPI 요구사항: JD 파일의 프리사인드 다운로드 URL 전달
        String jd = s3Util.generateDownloadPresignedUrl(
            jobPosting.getS3PreferenceFileKey()
        );

        // Resume Q&A (명세에 맞춰 num, question, answer, content 필드 포함)
        List<AiResumeQAItem> resumeQA = new ArrayList<>();
        for (int i = 0; i < answers.size(); i++) {
            Answer answer = answers.get(i);
            String num = String.valueOf(i + 1);  // 1부터 시작하는 번호
            String question = answer.getQuestion().getContent();
            String answerContent = answer.getContent() != null ? answer.getContent() : "";
            
            resumeQA.add(new AiResumeQAItem(
                num,
                question,
                answerContent,
                answerContent  // content는 answer와 동일
            ));
        }

        // null 값들을 빈 문자열/빈 배열로 변환하여 모든 필드 포함
        return new AiInterviewInput(
            jd != null ? jd : "",  // jd_presigned_url
            resumeQA != null ? resumeQA : new ArrayList<>(),  // resume 배열
            new ArrayList<>(),  // qna_history (빈 배열)
            "",  // latest_wav_file_url (빈 문자열)
            presignedUrls != null ? presignedUrls : new ArrayList<>()  // saved_tts_file_url 배열
        );
    }
}

