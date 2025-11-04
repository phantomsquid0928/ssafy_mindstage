package com.ssafy.s13p21b204.global.fastapi.dto;

import com.fasterxml.jackson.annotation.JsonInclude;
import com.fasterxml.jackson.annotation.JsonProperty;
import java.util.List;
import java.util.Map;
import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.Data;
import lombok.NoArgsConstructor;

@Data
@Builder
@NoArgsConstructor
@AllArgsConstructor
@JsonInclude(JsonInclude.Include.NON_NULL)
public class AiInterviewInput {

    private String jd;
    private List<AiResumeQAItem> resume;

    @JsonProperty("qna_history")
    private List<Map<String, String>> qnaHistory;

    @JsonProperty("latest_wav_file_url")
    private String latestWavFileUrl;

    @JsonProperty("saved_tts_file_url")
    private List<String> savedTtsFileUrl;
}


