package com.ssafy.s13p21b204.report.repository;

import com.ssafy.s13p21b204.report.entity.Report;
import java.util.Optional;
import org.springframework.data.mongodb.repository.MongoRepository;

public interface ReportRepository extends MongoRepository<Report, String> {

  Optional<Report> findByInterviewId(Long interviewId);

}
