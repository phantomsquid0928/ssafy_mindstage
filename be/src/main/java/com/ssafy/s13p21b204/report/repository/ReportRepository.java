package com.ssafy.s13p21b204.report.repository;

import com.ssafy.s13p21b204.report.entity.Report;
import java.util.List;
import java.util.Optional;
import org.springframework.data.mongodb.repository.MongoRepository;

public interface ReportRepository extends MongoRepository<Report, String> {

  Optional<Report> findByInterviewId(Long interviewId);

  /**
   * 여러 인터뷰 ID에 해당하는 리포트를 한 번에 조회 (N+1 쿼리 문제 해결)
   * @param interviewIds 인터뷰 ID 리스트
   * @return 해당 인터뷰 ID들에 대한 리포트 리스트
   */
  List<Report> findByInterviewIdIn(List<Long> interviewIds);

}
