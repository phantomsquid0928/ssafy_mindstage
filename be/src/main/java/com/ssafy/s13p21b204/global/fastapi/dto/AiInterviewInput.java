package com.ssafy.s13p21b204.global.fastapi.dto;

import com.fasterxml.jackson.annotation.JsonInclude;
import com.fasterxml.jackson.annotation.JsonProperty;
import java.util.List;
import java.util.Map;

@JsonInclude(JsonInclude.Include.NON_NULL)
public record AiInterviewInput(
    String jd,
    List<AiResumeQAItem> resume,

    @JsonProperty("qna_history")
    List<Map<String, String>> qnaHistory,

    @JsonProperty("latest_wav_file_url")
    String latestWavFileUrl,

    @JsonProperty("saved_tts_file_url")
    List<String> savedTtsFileUrl,

    @JsonProperty("tts_upload_presigned_urls")
    List<String> ttsUploadPresignedUrls
) {}
