using System;
using System.Collections.Generic;

namespace App.Core
{
    [Serializable]
    public class ReportListItem
    {
        public string id;
        public string companyId;
        public string companyName;
        public string jobId;
        public string jobName;
        public string sessionGuid;        // 인터뷰 세션 GUID
        public string interviewedAt;      // "yyyy-MM-dd HH:mm"
        public bool isGenerated;        // 리포트 생성 완료 여부
    }

    [Serializable]
    public class ReportDetailDto
    {
        public string id;
        public string companyName;
        public string jobName;
        public string interviewedAt;
        public string sessionGuid;
        public string summaryText;        // 종합 분석 요약(더미)
                                          // 아래는 향후용(그래프 데이터)
        public float[] overall5Scores;    // [의사소통, 진실성, 적응성, 대인관계, 팀워크] 0~100
        public List<(float tSec, int bpm)> hrTimeline;
    }
}