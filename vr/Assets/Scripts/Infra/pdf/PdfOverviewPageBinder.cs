using App.Services;
using System.Collections;
using System.Collections.Generic;
using TMPro;
using UnityEngine;

public class PdfOverviewPageBinder : MonoBehaviour
{
    [Header("Meta")]
    public TMP_Text tTitle;
    public TMP_Text tCompany;
    public TMP_Text tJob;
    public TMP_Text tTotal;

    [Header("Summary")]
    public TMP_Text tSummary;

    [Header("Charts")]
    public RadarChartGraphic radar;
    public HeartRateChartGraphic heart;

    // ReportDetailDto 그대로 사용
    public void Bind(
        ReportDetailDto data,
        string companyText,
        string jobText,
        string totalText)
    {
        if (tTitle) tTitle.SetText("면접 결과 분석");

        if (tCompany) tCompany.SetText(companyText ?? "");
        if (tJob) tJob.SetText(jobText ?? "");

        // tDate / 총 진행 시간: 값이 "-" 이거나 비어 있으면 비활성화
        if (tTotal)
        {
            if (string.IsNullOrWhiteSpace(totalText) || totalText.Contains("-"))
            {
                tTotal.gameObject.SetActive(false);
            }
            else
            {
                tTotal.gameObject.SetActive(true);
                tTotal.SetText(totalText);
            }
        }

        // 요약(comment) – 기존 MdToTmp 재사용 (아래에서 public 으로 바꿔서 호출)
        if (tSummary)
        {
            tSummary.richText = true;
            var c = (data != null ? data.comment : null);
            tSummary.text = string.IsNullOrEmpty(c)
                ? "(요약 없음)"
                : ReportDetailController.MdToTmp(c);
        }

        // 레이더 차트
        if (data != null && radar != null)
        {
            radar.SetAxisLabels(new[] { "의사소통", "적응성", "팀워크", "직무 능력", "진실성" });

            var my = ToRadarArray(data.myScores);
            var avg = ToRadarArray(data.averageScores);
            radar.SetScores(my, avg);
        }

        // 심박수 차트 (전체 heartBeats)
        if (data != null && heart != null && data.heartBeats != null)
        {
            heart.SetValues(data.heartBeats);
        }
    }

    static float[] ToRadarArray(ScoresDto s)
    {
        if (s == null) return null;

        float S(float v) => Mathf.Clamp(v, 0f, 5f) * 20f;

        return new float[]
        {
            S(s.Communication),
            S(s.Adaptability),
            S(s.Teamwork_Leadership),
            S(s.Job_Competency),
            S(s.Integrity)
        };
    }
}