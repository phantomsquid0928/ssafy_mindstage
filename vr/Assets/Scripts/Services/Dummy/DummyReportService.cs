using App.Core;
using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Threading.Tasks;
using UnityEngine;

public class DummyReportService : IReportService
{
    const string FILE = "reports.json";
    string PathFile => Path.Combine(Application.persistentDataPath, FILE);

    [Serializable]
    class Store
    {
        public List<ReportListItem> list = new();
        public List<ReportDetailDto> details = new();
    }

    async Task<Store> Load()
    {
        // 메인 스레드에서 경로 캐싱
        var path = PathFile;

        if (!File.Exists(PathFile)) return SeedAndSave();

        // Task 안에선 Unity API 접근 금지 (문자열 path만 사용)
        var json = await System.Threading.Tasks.Task.Run(() => File.ReadAllText(path));
        var db = JsonUtility.FromJson<Store>(json) ?? new Store();

        // 잘못된 ID를 사용 중이면 재시드
        bool wrong = db.list.Any(x => x.companyId == "Acme" || x.companyId == "Globex");
        if (wrong) return SeedAndSave();

        return db;

        Store SeedAndSave()
        {
            var seed = Seed();
            File.WriteAllText(PathFile, JsonUtility.ToJson(seed));
            return seed;
        }
    }

    async Task Save(Store s)
    {
        var path = PathFile; // 메인 스레드에서 캐싱
        var json = JsonUtility.ToJson(s);
        await System.Threading.Tasks.Task.Run(() => File.WriteAllText(path, json));
    }

    public async Task<ReportListItem[]> GetListAsync(string companyId, string jobId)
    {
        var db = await Load();
        var q = db.list.AsEnumerable();
        if (!string.IsNullOrEmpty(companyId)) q = q.Where(x => x.companyId == companyId);
        if (!string.IsNullOrEmpty(jobId)) q = q.Where(x => x.jobId == jobId);
        // 최신 인터뷰일 순
        return q.OrderByDescending(x => x.interviewedAt).ToArray();
    }

    public async Task<ReportDetailDto> GetDetailAsync(string id)
    {
        var db = await Load();
        return db.details.FirstOrDefault(d => d.id == id);
    }

    public async Task DeleteAsync(string id)
    {
        var db = await Load();
        db.list.RemoveAll(x => x.id == id);
        db.details.RemoveAll(d => d.id == id);
        await Save(db);
    }

    // 최초 시드(더미)
    Store Seed()
    {
        var s = new Store();
        for (int i = 0; i < 6; i++)
        {
            var id = System.Guid.NewGuid().ToString();

            // 회사 ID/이름
            bool isC1 = (i % 2 == 0);
            string companyId = isC1 ? "c1" : "c2";
            string companyName = isC1 ? "슈퍼센트" : "넥슨";

            // 직무 ID/이름 (회사에 맞게)
            string jobId, jobName;
            if (isC1)
            {
                bool useJ1 = (i % 2 == 0);
                jobId = useJ1 ? "j1" : "j2";
                jobName = useJ1 ? "클라이언트" : "서버";
            }
            else
            {
                jobId = "j3";
                jobName = "게임클라";
            }

            var item = new ReportListItem
            {
                id = id,
                companyId = companyId,      // ★ ID
                companyName = companyName,  // 표시용 이름
                jobId = jobId,              // ★ ID
                jobName = jobName,          // 표시용 이름
                sessionGuid = System.Guid.NewGuid().ToString("N"),
                interviewedAt = System.DateTime.Now.AddDays(-i).ToString("yyyy-MM-dd HH:mm"),
                isGenerated = true
            };
            s.list.Add(item);

            s.details.Add(new ReportDetailDto
            {
                id = id,
                companyName = companyName,
                jobName = jobName,
                interviewedAt = item.interviewedAt,
                sessionGuid = item.sessionGuid,
                summaryText = $"{companyName} {jobName} 포지션 면접 요약 더미입니다. 강점 2~3개, 보완점 1~2개 형식으로 노출."
            });
        }
        return s;
    }
}
