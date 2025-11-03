package com.ssafy.s13p21b204.jobPosting.repository;

import com.ssafy.s13p21b204.jobPosting.entity.JobPosting;
import java.util.List;
import java.util.Optional;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.stereotype.Repository;

@Repository
public interface JobPostingRepository extends JpaRepository<JobPosting, Long> {
  List<JobPosting> findByCompanyCompanyId(Long companyId);

}
