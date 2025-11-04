package com.ssafy.s13p21b204.resume.repository;

import com.ssafy.s13p21b204.resume.entity.Resume;
import java.util.List;
import org.springframework.data.jpa.repository.EntityGraph;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.stereotype.Repository;

@Repository
public interface ResumeRepository extends JpaRepository<Resume, Long> {

  /**
   *  본인의 자소서 목록을 조회하는 쿼리
   */
  @EntityGraph(attributePaths = {"jobPosting","jobPosting.company"})
  List<Resume> findByUserId(Long userId);

}
