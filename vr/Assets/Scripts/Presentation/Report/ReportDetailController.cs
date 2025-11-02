using App.Core;
using App.Infra;
using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Threading.Tasks;
using TMPro;
using UnityEngine;
using UnityEngine.UI;

public class ReportDetailController : MonoBehaviour
{
    [Header("Texts")]
    public TMP_Text tCompany;
    public TMP_Text tJob;
    public TMP_Text tDate;
    public TMP_Text tSession;
    public TMP_Text tSummary;

    [Header("Buttons")]
    public Button btnSavePdf;
    public Button btnBack;

    [Header("CaptureRoot")]
    public RectTransform captureRoot; // UI 패널 전체(요약+헤더 포함)

    [Header("Footer")]
    public GameObject footer;

    IReportService _reports;
    ReportDetailDto _data;

    async void Start()
    {
        _reports = Services.Resolve<IReportService>();

        btnBack.onClick.AddListener(() => _ = App.Infra.SceneLoader.LoadSingleAsync(SceneIds.ResultsList));
        btnSavePdf.onClick.AddListener(() => StartCoroutine(SavePdfCoroutine()));

        var id = PlayerPrefs.GetString("report.detail.id", null);
        if (string.IsNullOrEmpty(id)) Debug.LogWarning("report.detail.id PlayerPrefs 없음");

        _data = await _reports.GetDetailAsync(id);

        if (_data != null)
        {
            tCompany?.SetText(_data.companyName);
            tJob?.SetText(_data.jobName);
            tDate?.SetText(_data.interviewedAt);
            tSession?.SetText(_data.sessionGuid);
            tSummary?.SetText(_data.summaryText ?? "(요약 없음)");
        }
    }

    IEnumerator SavePdfCoroutine()
    {
        // 파일명 규칙
        var user = "user"; // 필요하면 LocalSettings에서 가져오자
        var fileName = $"Report_{DateTime.Now:yyyyMMdd_HHmm}_{user}_{_data?.sessionGuid}.pdf";
        var path = Path.Combine(UnityEngine.Application.persistentDataPath, fileName);

        if (footer) footer.SetActive(false);
        Canvas.ForceUpdateCanvases();
        yield return null;

        bool done = false;
        Exception error = null;

        yield return PdfExporterOneImage.SaveUiToPdfCoroutine(
            captureRoot, path, 150,
            onDone: _ => { done = true; },
            onError: ex => { error = ex; }
        );

        if (footer) footer.SetActive(true);
        Canvas.ForceUpdateCanvases();

        if (error != null)
        {
            Debug.LogException(error);
            Debug.Log("PDF 저장 실패");
        }
        else if (done)
        {
            Debug.Log($"PDF 저장 완료: {path}");
        }
    }
}
