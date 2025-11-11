package com.ssafy.s13p21b204.report.entity;

import com.ssafy.s13p21b204.global.entity.ProgressStatus;
import com.ssafy.s13p21b204.global.entity.Status;
import java.time.LocalDateTime;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import lombok.AccessLevel;
import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.Getter;
import lombok.NoArgsConstructor;
import org.springframework.data.annotation.CreatedDate;
import org.springframework.data.annotation.Id;
import org.springframework.data.mongodb.core.index.CompoundIndex;
import org.springframework.data.mongodb.core.index.Indexed;
import org.springframework.data.mongodb.core.mapping.Document;

@Document(collection = "reports")
@Getter
@Builder
@AllArgsConstructor(access = AccessLevel.PROTECTED)
@NoArgsConstructor
@CompoundIndex(name = "interview_unique", def = "{'interviewId': 1}", unique = true)
public class Report {

  @Id
  private String reportId;

  @Indexed
  private Long interviewId;

  @Builder.Default
  private ProgressStatus progressStatus = ProgressStatus.CREATING;

  @Builder.Default
  private Map<String, Integer> scores = new HashMap<>();

  @Builder.Default
  private List<List<Integer>> labels = new ArrayList<>();

  private String report;

  // 면접 Q&A 리스트 (질문과 답변 텍스트 원문 저장)
  // MongoDB는 도큐먼트이므로 Map 리스트로 저장
  @Builder.Default
  private List<Map<String, String>> qnaList = new ArrayList<>();

  @Builder.Default
  private Status status = Status.ACTIVE;

  @CreatedDate
  private LocalDateTime createdAt;

  private LocalDateTime deletedAt;

}
