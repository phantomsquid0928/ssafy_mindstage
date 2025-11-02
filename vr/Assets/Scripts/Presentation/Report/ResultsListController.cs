using System.Collections;
using System.Collections.Generic;
using System;
using System.Linq;
using System.Threading.Tasks;
using App.Core;
using App.Infra;
using TMPro;
using UnityEngine;
using UnityEngine.UI;

public class ResultsListController : MonoBehaviour
{
    [Header("Filter")]
    public TMP_Dropdown ddCompany;
    public TMP_Dropdown ddJob;
    public Button btnSearch;
    public Button btnBack;

    [Header("Table")]
    public Transform tableContent;
    public GameObject rowPrefab;
    public GameObject emptyView; // "아직 결과가 없습니다"

    ILookupService _lookup;
    IReportService _reports;
    Company[] _companies;
    JobRole[] _jobs;
    ReportListItem[] _items;

    bool _busyNav;

    async void Start()
    {
        _lookup = Services.Resolve<ILookupService>();
        _reports = Services.Resolve<IReportService>();

        btnSearch.onClick.AddListener(() => _ = Reload());
        btnBack.onClick.AddListener(() => _ = App.Infra.SceneLoader.LoadSingleAsync(SceneIds.MainMenu));

        await LoadCompanies();
        await Reload();
    }

    async Task LoadCompanies()
    {
        _companies = await _lookup.GetCompaniesAsync();
        ddCompany.options = _companies.Select(c => new TMP_Dropdown.OptionData(c.name)).ToList();
        ddCompany.value = _companies.Length > 0 ? 0 : -1;
        ddCompany.RefreshShownValue();

        ddCompany.onValueChanged.AddListener(async _ => {
            var sel = _companies.ElementAtOrDefault(ddCompany.value)?.id;
            await LoadJobs(sel);
        });

        await LoadJobs(_companies.ElementAtOrDefault(0)?.id);
    }

    async Task LoadJobs(string companyId)
    {
        ddJob.options.Clear();
        if (string.IsNullOrEmpty(companyId)) return;
        _jobs = await _lookup.GetJobsAsync(companyId);
        ddJob.options = _jobs.Select(j => new TMP_Dropdown.OptionData(j.name)).ToList();
        ddJob.value = _jobs.Length > 0 ? 0 : -1;
        ddJob.RefreshShownValue();
    }

    async Task Reload()
    {
        var companyId = _companies?.ElementAtOrDefault(ddCompany.value)?.id;
        var jobId = _jobs?.ElementAtOrDefault(ddJob.value)?.id;
        _items = await _reports.GetListAsync(companyId, jobId) ?? Array.Empty<ReportListItem>();
        BuildTable(_items);
    }

    void BuildTable(ReportListItem[] items)
    {
        for (int i = tableContent.childCount - 1; i >= 0; i--) Destroy(tableContent.GetChild(i).gameObject);
        emptyView?.SetActive(items.Length == 0);

        foreach (var it in items)
        {
            var row = Instantiate(rowPrefab, tableContent).transform;
            row.Find("Company")?.GetComponent<TMP_Text>()?.SetText(it.companyName ?? "");
            row.Find("Job")?.GetComponent<TMP_Text>()?.SetText(it.jobName ?? "");
            row.Find("Date")?.GetComponent<TMP_Text>()?.SetText(it.interviewedAt ?? "");

            var tBadge = row.Find("Badge")?.GetComponent<TMP_Text>();
            if (tBadge)
            {
                tBadge.text = it.isGenerated ? "생성됨" : "생성중";
                tBadge.color = it.isGenerated ? new Color(0.1f, 0.6f, 0.2f) : new Color(0.6f, 0.4f, 0.1f);
            }

            row.Find("BtnDetail")?.GetComponent<Button>()?.onClick.AddListener(() => OnDetail(it.id));
            row.Find("BtnDelete")?.GetComponent<Button>()?.onClick.AddListener(() => _ = OnDelete(it.id));
        }
    }

    async void OnDetail(string id)
    {
        if (_busyNav) return; _busyNav = true;
        try
        {
            PlayerPrefs.SetString("report.detail.id", id);
            PlayerPrefs.Save();
            await SceneLoader.LoadSingleAsync(SceneIds.ReportDetail);
        }
        catch (Exception e) { Debug.LogException(e); }
        finally { _busyNav = false; }
    }

    async Task OnDelete(string id)
    {
        try
        {
            await _reports.DeleteAsync(id);
            await Reload();
        }
        catch (Exception e) { Debug.LogException(e); }
    }
}
