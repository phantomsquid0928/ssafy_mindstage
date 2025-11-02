using App.Core;
using App.Infra;
using System;
using System.Collections;
using System.Collections.Generic;
using System.Linq;
using System.Threading.Tasks;
using TMPro;
using UnityEngine;
using UnityEngine.UI;
using static UnityEngine.Rendering.DebugUI.Table;

/// <summary>자기소개서 목록/필터/신규/편집/삭제 제어.</summary>

public class ResumeListController : MonoBehaviour
{
    [Header("Filter")]
    public TMP_Dropdown ddCompany;
    public TMP_Dropdown ddJob;
    public Button btnSearch;
    public Button btnCreate;
    public Button btnBack;

    [Header("Table")]
    public Transform tableContent;      // ScrollView Content
    public GameObject rowPrefab;        // TableRow_Resume.prefab



    ILookupService _lookup;
    IResumeService _resume;

    Company[] _companies;
    JobRole[] _jobs;
    ResumeListItem[] _items;

    bool _navigating;
    bool _navBusy;

    async void Start()
    {
        _lookup = Services.Resolve<ILookupService>();
        _resume = Services.Resolve<IResumeService>();

        btnSearch.onClick.AddListener(() => _ = Reload());
        btnCreate.onClick.AddListener(() => _ = OnCreate());
        btnBack.onClick.AddListener(() => _ = App.Infra.SceneLoader.LoadSingleAsync(SceneIds.MainMenu));

        await LoadCompanies();
        await Reload();
    }

    async Task LoadCompanies()
    {
        _companies = await _lookup.GetCompaniesAsync();
        ddCompany.options = _companies.Select(c => new TMP_Dropdown.OptionData(c.name)).ToList();
        ddCompany.onValueChanged.AddListener(async _ => {
            var sel = _companies.ElementAtOrDefault(ddCompany.value)?.id;
            await LoadJobs(sel);
        });
        // 최초 1회
        var firstCompanyId = _companies.ElementAtOrDefault(0)?.id;
        await LoadJobs(firstCompanyId);
    }

    async Task LoadJobs(string companyId)
    {
        ddJob.options.Clear();
        if (string.IsNullOrEmpty(companyId)) return;
        _jobs = await _lookup.GetJobsAsync(companyId);
        ddJob.options = _jobs.Select(j => new TMP_Dropdown.OptionData(j.name)).ToList();
    }

    async Task Reload()
    {
        var companyId = _companies?.ElementAtOrDefault(ddCompany.value)?.id;
        var jobId = _jobs?.ElementAtOrDefault(ddJob.value)?.id;
        _items = await _resume.GetListAsync(companyId, jobId) ?? Array.Empty<ResumeListItem>();
        BuildTable(_items);
    }

    void BuildTable(ResumeListItem[] items)
    {
        // 안전하게 기존 행 제거(역순)
        for (int i = tableContent.childCount - 1; i >= 0; i--)
            Destroy(tableContent.GetChild(i).gameObject);

        foreach (var it in items)
        {
            var row = Instantiate(rowPrefab, tableContent).transform;

            var tTitle = row.Find("Title")?.GetComponent<TMPro.TMP_Text>();
            var tCompany = row.Find("Company")?.GetComponent<TMPro.TMP_Text>();
            var tJob = row.Find("Job")?.GetComponent<TMPro.TMP_Text>();
            var tMod = row.Find("Modified")?.GetComponent<TMPro.TMP_Text>();
            var tBadge = row.Find("Badge")?.GetComponent<TMPro.TMP_Text>();

            if (tTitle) tTitle.text = it.title ?? "(제목 없음)";
            if (tCompany) tCompany.text = it.companyName ?? "";
            if (tJob) tJob.text = it.jobName ?? "";
            if (tMod) tMod.text = it.modifiedAt ?? "";

            if (tBadge)
            {
                tBadge.text = it.hasQuestionSet ? "생성됨" : "없음";
                tBadge.color = it.hasQuestionSet ? new Color(0.1f, 0.6f, 0.2f) : new Color(0.6f, 0.1f, 0.1f);
            }

            var btnEdit = row.Find("BtnEdit")?.GetComponent<UnityEngine.UI.Button>();
            var btnDelete = row.Find("BtnDelete")?.GetComponent<UnityEngine.UI.Button>();
            if (btnEdit) btnEdit.onClick.AddListener(() => OnEdit(it.id));
            if (btnDelete) btnDelete.onClick.AddListener(() => _ = OnDelete(it.id));
        }
    }

    private async void OnClickCreate()
    {
        if (_navigating) return;
        _navigating = true;

        btnCreate.interactable = false;

        bool navigated = false;
        try
        {
            PlayerPrefs.DeleteKey("resume.edit.id");
            await SceneLoader.LoadSingleAsync(SceneIds.ResumeEdit);
            navigated = true; // 성공적으로 다른 씬으로 이동
        }
        catch (Exception ex)
        {
            Debug.LogException(ex);
        }
        finally
        {
            if (!navigated && this && btnCreate) btnCreate.interactable = true;
            _navigating = false;
        }
    }

    private async void OnEdit(string id)
    {
        if (_navBusy) return;
        _navBusy = true;
        try
        {
            PlayerPrefs.SetString("resume.edit.id", id);
            PlayerPrefs.Save(); // 즉시 flush
            await App.Infra.SceneLoader.LoadSingleAsync(SceneIds.ResumeEdit);
        }
        catch (System.Exception ex) { Debug.LogException(ex); }
        finally { _navBusy = false; }
    }

    private async System.Threading.Tasks.Task OnCreate()
    {
        if (_navBusy) return;
        _navBusy = true;
        try
        {
            PlayerPrefs.DeleteKey("resume.edit.id");
            await App.Infra.SceneLoader.LoadSingleAsync(SceneIds.ResumeEdit);
        }
        catch (System.Exception ex) { Debug.LogException(ex); }
        finally { _navBusy = false; }
    }

    async Task OnDelete(string id)
    {
        try
        {
            await _resume.DeleteAsync(id);
            await Reload();
        }
        catch (System.Exception e)
        {
            Debug.LogError(e);
        }
    }
}
