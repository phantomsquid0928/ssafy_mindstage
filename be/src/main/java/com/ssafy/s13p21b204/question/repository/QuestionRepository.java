package com.ssafy.s13p21b204.question.repository;

import com.ssafy.s13p21b204.question.enttiy.Question;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.stereotype.Repository;

@Repository
public interface QuestionRepository extends JpaRepository<Question, Long> {

}
