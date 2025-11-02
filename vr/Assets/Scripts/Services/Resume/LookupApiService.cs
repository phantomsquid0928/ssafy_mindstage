using System.Collections;
using System.Collections.Generic;
using System.Threading.Tasks;
using App.Core;
using App.Infra;
using UnityEngine;

/// <summary>회사/직무/문항 조회 API 구현(엔드포인트명은 BE 협의 후 수정).</summary>

public class LookupApiService : ILookupService
{
    public Task<Company[]> GetCompaniesAsync() => HttpClientBase.GetJson<Company[]>("/companies");
    public Task<JobRole[]> GetJobsAsync(string companyId) => HttpClientBase.GetJson<JobRole[]>($"/companies/{companyId}/jobs");
    public Task<Question[]> GetQuestionsByJobAsync(string jobId) => HttpClientBase.GetJson<Question[]>($"/jobs/{jobId}/questions");
}
