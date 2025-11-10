package com.ssafy.s13p21b204.heartBeat.service;

import com.ssafy.s13p21b204.heartBeat.dto.HeartbeatBatchRequestDto;
import com.ssafy.s13p21b204.heartBeat.dto.HeartbeatResponseDto;

import java.util.List;

public interface HeartbeatService {

  /**
   * 면접 종료 후 전체 심박수 데이터 배치 저장 (15-20분치)
   */
  void saveHeartbeatBatch(HeartbeatBatchRequestDto request, Long userId);

  /**
   * 특정 면접의 모든 심박수 데이터 조회
   */
  List<HeartbeatResponseDto> getInterviewHeartbeats(Long interviewId, Long userId);
}
