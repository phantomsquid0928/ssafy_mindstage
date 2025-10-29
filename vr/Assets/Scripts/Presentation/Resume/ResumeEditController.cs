using App.Core;
using App.Infra;
using App.Services;
using System;
using System.Collections;
using System.Collections.Generic;
using System.Linq;
using System.Threading.Tasks;
using TMPro;
using UnityEngine;
using UnityEngine.UI;

//// <summary>자기소개서 생성·수정 화면. 편집 모드에선 회사/직무를 고정한다.</summary>

public class ResumeEditController : MonoBehaviour
{
    [Header("Selectors")]
    public TMP_Dropdown ddCompany;
    public TMP_Dropdown ddJob;

    [Tooltip("드롭다운을 감싼 행(레이블+드롭다운)")]
    public GameObject companyRow;
    public GameObject jobRow;

    [Header("Questions")]
    public Transform answersContent;  // ScrollView Content
    public GameObject answerRowPrefab;

    [Header("Actions")]
    public Button btnSave;
    public Button btnCancel;

    ILookupService _lookup;
    IResumeService _resume;

    Company[] _companies;
    JobRole[] _jobs;
    Question[] _questions;

    ResumeDetail _model = new();
    string _editingId;                    // null이면 신규 작성
    bool _navigating;
    bool _suppress;                       // 드롭다운 값 세팅 중 이벤트 억제
    List<AnswerItem> _prefillAnswers;     // 편집 모드: 기존 답변 스냅샷

    void Awake()
    {
        // 인스펙터 미지정 시 드롭다운 부모를 행으로 사용
        if (companyRow == null && ddCompany) companyRow = ddCompany.gameObject;
        if (jobRow == null && ddJob) jobRow = ddJob.gameObject;
    }

    async void Start()
    {
        _lookup = Services.Resolve<ILookupService>();
        _resume = Services.Resolve<IResumeService>();

        btnSave.onClick.AddListener(() => _ = OnSave());
        btnCancel.onClick.AddListener(() => _ = OnClickCancel());

        ddCompany.onValueChanged.AddListener(async _ => { if (!_suppress) await OnCompanyChanged(); });
        ddJob.onValueChanged.AddListener(async _ => { if (!_suppress) await OnJobChanged(); });

        _editingId = PlayerPrefs.GetString("resume.edit.id", null);
        if (!string.IsNullOrEmpty(_editingId)) PlayerPrefs.DeleteKey("resume.edit.id");

        await LoadCompanies();

        if (!string.IsNullOrEmpty(_editingId))
        {
            // ===== 편집 모드 =====
            _model = await _resume.GetAsync(_editingId);
            _prefillAnswers = _model.answers?.ToList() ?? new List<AnswerItem>();

            // 핵심: 회사/직무를 원본 id로 정확히 세팅하고 한 번만 로드
            await SetupEditSelectionAsync(_model.companyId, _model.jobId);

            // 드롭다운 값 강제 세팅(이벤트 억제)
            _suppress = true;
            SelectDropdown(ddCompany, _model.companyId, _companies.Select(c => c.id).ToArray());
            await OnCompanyChanged(); // _jobs 로드
            SelectDropdown(ddJob, _model.jobId, _jobs.Select(j => j.id).ToArray());
            await OnJobChanged();     // _questions 로드 및 행 구성
            _suppress = false;

            foreach (Transform ch in answersContent)
            {
                var qId = ch.name;
                var a = _model.answers.FirstOrDefault(x => x.questionId == qId);
                if (a != null) ch.Find("Input_Answer").GetComponent<TMP_InputField>().text = a.answer; // :contentReference[oaicite:6]{index=6}
            }

            // 드롭다운 행 숨김(요구사항: 오브젝트 비활성화)
            if (companyRow) companyRow.SetActive(false);
            if (jobRow) jobRow.SetActive(false);
        }
        else
        {
            // ===== 신규 작성 모드 =====
            if (companyRow) companyRow.SetActive(true);
            if (jobRow) jobRow.SetActive(true);
        }
    }

    async Task LoadCompanies()
    {
        _companies = await _lookup.GetCompaniesAsync();
        ddCompany.options = _companies.Select(c => new TMP_Dropdown.OptionData(c.name)).ToList();
        if (_companies.Length > 0) ddCompany.value = 0;
        await OnCompanyChanged();
    }

    async Task OnCompanyChanged()
    {
        var cid = _companies.ElementAtOrDefault(ddCompany.value)?.id;
        _model.companyId = cid;

        ddJob.options.Clear();
        _jobs = Array.Empty<JobRole>();
        if (string.IsNullOrEmpty(cid)) { BuildAnswerRows(Array.Empty<Question>()); return; }

        _jobs = await _lookup.GetJobsAsync(cid);
        ddJob.options = _jobs.Select(j => new TMP_Dropdown.OptionData(j.name)).ToList();
        if (_jobs.Length > 0) ddJob.value = 0;

        await OnJobChanged();
    }

    async Task OnJobChanged()
    {
        var jid = _jobs.ElementAtOrDefault(ddJob.value)?.id;
        _model.jobId = jid;

        if (string.IsNullOrEmpty(jid)) { BuildAnswerRows(Array.Empty<Question>()); return; }

        _questions = await _lookup.GetQuestionsByJobAsync(jid);
        BuildAnswerRows(_questions);
    }

    void BuildAnswerRows(Question[] qs)
    {
        foreach (Transform ch in answersContent) Destroy(ch.gameObject);
        //_model.answers.Clear();

        if (qs == null) return;

        foreach (var q in qs)
        {
            var go = Instantiate(answerRowPrefab, answersContent);
            go.name = q.id; // 편집 시 매칭 용이

            go.transform.Find("Number").GetComponent<TMP_Text>().text = q.number;
            go.transform.Find("Question").GetComponent<TMP_Text>().text = q.text;

            var input = go.transform.Find("Input_Answer").GetComponent<TMP_InputField>();

            // 편집 모드라면 기존 답변 주입 + 모델에도 유지
            var prev = _prefillAnswers?.FirstOrDefault(a => a.questionId == q.id);
            if (prev != null)
            {
                input.text = prev.answer ?? "";
                _model.answers.Add(new AnswerItem { questionId = q.id, answer = prev.answer ?? "" });
            }

            // 입력 변경 → 모델 반영(신규/수정 공통)
            input.onValueChanged.AddListener(val =>
            {
                var exist = _model.answers.FirstOrDefault(a => a.questionId == q.id);
                if (exist == null)
                    _model.answers.Add(new AnswerItem { questionId = q.id, answer = val });
                else
                    exist.answer = val;
            });
        }

        // 한 번 사용한 스냅샷은 비움
        _prefillAnswers = null;
    }

    void SelectDropdown(TMP_Dropdown dd, string targetId, string[] ids)
    {
        var idx = System.Array.IndexOf(ids, targetId);
        if (idx >= 0) dd.value = idx;
    }

    async Task OnSave()
    {
        // 화면에서 최종 텍스트 수집(빈 칸도 모델에 보존)
        foreach (Transform ch in answersContent)
        {
            var qId = ch.name;
            var text = ch.Find("Input_Answer").GetComponent<TMP_InputField>().text ?? "";
            var exist = _model.answers.FirstOrDefault(a => a.questionId == qId);
            if (exist == null) _model.answers.Add(new AnswerItem { questionId = qId, answer = text });
            else exist.answer = text;
        }

        try
        {
            // _model.id가 없으면 신규, 있으면 수정
            if (string.IsNullOrEmpty(_model.id)) await _resume.CreateAsync(_model);
            else await _resume.UpdateAsync(_model.id, _model);

            await SceneLoader.LoadSingleAsync(SceneIds.ResumeList);
        }
        catch (Exception e)
        {
            Debug.LogException(e);
        }
    }

    async Task OnClickCancel()
    {
        if (_navigating) return;
        _navigating = true;
        btnCancel.interactable = false;
        try { await SceneLoader.LoadSingleAsync(SceneIds.ResumeList); }
        finally { btnCancel.interactable = true; _navigating = false; }
    }

    async Task SetupEditSelectionAsync(string companyId, string jobId)
    {
        _suppress = true;

        // 회사 드롭다운을 원본 companyId로 맞춤
        SelectDropdown(ddCompany, companyId, _companies.Select(c => c.id).ToArray());
        _model.companyId = companyId;

        // 직무 목록만 로드(0번 선택/OnJobChanged 호출하지 않음)
        await LoadJobsForCompanyOnly(companyId);

        // 직무 드롭다운을 원본 jobId로 맞춤
        SelectDropdown(ddJob, jobId, _jobs.Select(j => j.id).ToArray());
        _model.jobId = jobId;

        _suppress = false;

        // 이제 정확한 직무로 한 번만 질문/답변 UI를 구성(여기서 _prefillAnswers 주입됨)
        await OnJobChanged();
    }

    async Task LoadJobsForCompanyOnly(string companyId)
    {
        ddJob.options.Clear();
        _jobs = Array.Empty<JobRole>();
        if (string.IsNullOrEmpty(companyId)) return;

        _jobs = await _lookup.GetJobsAsync(companyId);
        ddJob.options = _jobs.Select(j => new TMP_Dropdown.OptionData(j.name)).ToList();
    }
}
