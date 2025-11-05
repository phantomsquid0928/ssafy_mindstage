package com.ssafy.s13p21b204.interview.service;

import com.ssafy.s13p21b204.interview.entity.Interview;
import com.ssafy.s13p21b204.resume.entity.Resume;

/**
 * Interview 워크플로우 서비스
 * Airflow 스타일로 자소서 생성 후 비동기로 면접 준비 작업을 수행합니다.
 */
public interface InterviewWorkflowService {
  void startInterviewCreationWorkflow(Interview interview, Resume resume);
}
