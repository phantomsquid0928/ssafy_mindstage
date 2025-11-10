package com.ssafy.s13p21b204.heartBeat.service.impl;

import com.ssafy.s13p21b204.heartBeat.dto.HeartbeatBatchRequestDto;
import com.ssafy.s13p21b204.heartBeat.dto.HeartbeatResponseDto;
import com.ssafy.s13p21b204.heartBeat.entity.Heartbeat;
import com.ssafy.s13p21b204.heartBeat.repository.HeartbeatRepository;
import com.ssafy.s13p21b204.heartBeat.service.HeartbeatService;
import com.ssafy.s13p21b204.interview.entity.Interview;
import com.ssafy.s13p21b204.interview.repository.InterviewRepository;
import com.ssafy.s13p21b204.global.exception.ApiException;
import com.ssafy.s13p21b204.global.exception.ErrorMessage;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.util.List;
import java.util.stream.Collectors;

@Service
@RequiredArgsConstructor
@Slf4j
public class HeartbeatServiceimpl implements HeartbeatService {

  private final HeartbeatRepository heartbeatRepository;
  private final InterviewRepository interviewRepository;

  /**
   * 면접 종료 후 전체 심박수 데이터 배치 저장 (15-20분치)
   */
  @Override
  public void saveHeartbeatBatch(HeartbeatBatchRequestDto request, Long userId) {
    log.info("[HeartbeatService] 심박수 데이터 배치 저장 시도");
    
    // 면접 세션 검증
    Interview interview = interviewRepository.findByIdWithResume(request.interviewId())
        .orElseThrow(() -> {
          log.warn("[HeartbeatService] 심박수 데이터 배치 저장 실패 - 존재하지 않는 면접");
          return ApiException.of(HttpStatus.NOT_FOUND, ErrorMessage.INTERVIEW_NOT_FOUND);
        });

    // 본인 면접인지 확인 (Interview에서 Resume을 통해 userId 확인)
    if (!interview.getResume().getUserId().equals(userId)) {
      log.warn("[HeartbeatService] 심박수 데이터 배치 저장 실패 - 권한 없음");
      throw ApiException.of(HttpStatus.FORBIDDEN, ErrorMessage.ACCESS_DENIED);
    }

    // 배치 데이터를 MongoDB Document로 변환
    List<Heartbeat> heartbeats = request.dataPoints().stream()
        .map(dataPoint -> {
          String status = analyzeHeartbeatStatus(dataPoint.bpm());
          return Heartbeat.builder()
              .interviewId(request.interviewId())
              .userId(userId)
              .bpm(dataPoint.bpm())
              .measuredAt(dataPoint.measuredAt())
              .deviceUuid(request.deviceUuid())
              .status(status)
              .build();
        })
        .collect(Collectors.toList());

    // MongoDB 배치 저장
    heartbeatRepository.saveAll(heartbeats);

    log.info("[HeartbeatService] 심박수 데이터 배치 저장 완료");
  }

  /**
   * 특정 면접의 모든 심박수 데이터 조회
   */
  @Override
  @Transactional(readOnly = true)
  public List<HeartbeatResponseDto> getInterviewHeartbeats(Long interviewId, Long userId) {
    log.info("[HeartbeatService] 심박수 데이터 조회 시도");
    
    // 면접 세션 검증
    Interview interview = interviewRepository.findById(interviewId)
        .orElseThrow(() -> {
          log.warn("[HeartbeatService] 심박수 데이터 조회 실패 - 존재하지 않는 면접");
          return ApiException.of(HttpStatus.NOT_FOUND, ErrorMessage.INTERVIEW_NOT_FOUND);
        });

    // 본인 면접인지 확인
    if (!interview.getResume().getUserId().equals(userId)) {
      log.warn("[HeartbeatService] 심박수 데이터 조회 실패 - 권한 없음");
      throw ApiException.of(HttpStatus.FORBIDDEN, ErrorMessage.ACCESS_DENIED);
    }

    List<Heartbeat> heartbeats = heartbeatRepository
        .findByInterviewIdOrderByMeasuredAtAsc(interviewId);

    log.info("[HeartbeatService] 심박수 데이터 조회 완료");

    return heartbeats.stream()
        .map(HeartbeatResponseDto::from)
        .collect(Collectors.toList());
  }

  /**
   * 심박수 상태 분석
   */
  private String analyzeHeartbeatStatus(Integer bpm) {
    if (bpm == null) return "UNKNOWN";
    if (bpm < 60) return "LOW";      // 서맥 (Bradycardia)
    if (bpm > 100) return "HIGH";    // 빈맥 (Tachycardia)
    return "NORMAL";
  }
}
