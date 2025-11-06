using System.Collections;
using System.Collections.Generic;
using System.Threading.Tasks;
using App.Core;
using App.Infra;
using UnityEngine;

/// <summary>자기소개서 CRUD API 구현(경로/스키마는 BE 협의 후 보정).</summary>

public class ResumeApiService : IResumeService
{
    public Task<ResumeListItem[]> GetListAsync(string companyId = null, string jobId = null)
    {
        var q = "";
        if (!string.IsNullOrEmpty(companyId)) q += (q == "" ? "?" : "&") + "companyId=" + companyId;
        if (!string.IsNullOrEmpty(jobId)) q += (q == "" ? "?" : "&") + "jobId=" + jobId;
        return HttpClientBase.GetJson<ResumeListItem[]>("/resumes" + q);
    }
    public Task<ResumeDetail> GetAsync(string id) => HttpClientBase.GetJson<ResumeDetail>($"/resumes/{id}");
    public Task<ResumeDetail> CreateAsync(ResumeDetail p) => HttpClientBase.PostJson<ResumeDetail>("/resumes", p);
    public Task<ResumeDetail> UpdateAsync(string id, ResumeDetail p) => HttpClientBase.PutJson<ResumeDetail>($"/resumes/{id}", p);
    public Task<bool> DeleteAsync(string id) => HttpClientBase.Delete($"/resumes/{id}");
}
