using System;
using System.Linq;
using System.Threading.Tasks;
using TMPro;
using UnityEngine;
using UnityEngine.UI;
using App.Core;

namespace App.Presentation.Interview
{
    /// <summary>질문 세트 선택 팝업.</summary>
    public class PopupQuestionSelect : MonoBehaviour
    {
        [Header("UI")]
        public Button btnClose;
        public Transform listRoot;     // Vertical Layout Group
        public GameObject rowPrefab;   // TableRow_Resume 프리팹

        public Action<ResumeListItem, string> OnSelected;

        IResumeService ResumeSvc;

        void Awake()
        {
            ResumeSvc = App.Infra.Services.Resolve<IResumeService>();
            if (btnClose) btnClose.onClick.AddListener(() => gameObject.SetActive(false));
        }

        public async void Open()
        {
            gameObject.SetActive(true);
            foreach (Transform c in listRoot) Destroy(c.gameObject);
            await BuildListAsync();
        }

        async Task BuildListAsync()
        {
            var list = await ResumeSvc.GetListAsync(); // /api/resume/me
            if (list == null || list.Length == 0) return;

            foreach (var it in list.OrderByDescending(x => x.modifiedAt))
            {
                var go = Instantiate(rowPrefab, listRoot);

                // 자식 텍스트 바인딩 (TableRow_Resume 구조에 맞춰서)
                var tCompany = go.transform.Find("Company")?.GetComponent<TMP_Text>();
                var tJob = go.transform.Find("Job")?.GetComponent<TMP_Text>();
                var tModified = go.transform.Find("Modified")?.GetComponent<TMP_Text>();
                var btnSelect = go.transform.Find("BtnOpen")?.GetComponent<Button>();
                var btnText = go.transform.Find("BtnOpen/Text (TMP)")?.GetComponent<TMP_Text>();

                if (tCompany) tCompany.text = it.companyName;
                if (tJob) tJob.text = it.jobName;
                if (tModified) tModified.text = TryPrettyDate(it.modifiedAt);

                // interviewId가 NULL이면 선택 불가
                bool selectable = string.Equals(it.progressStatus, "NOT_STARTED", StringComparison.OrdinalIgnoreCase);
                if (btnSelect) btnSelect.interactable = selectable;
                if (btnText) btnText.text = selectable ? "선택" : "선택 불가";

                if (btnSelect)
                {
                    btnSelect.onClick.AddListener(() =>
                    {
                        if (!selectable) return;
                        var summary =
$@"{it.companyName} | {it.jobName}
{TryPrettyDate(it.modifiedAt)}
InterviewID: {it.interviewId}";
                        OnSelected?.Invoke(it, summary);
                        gameObject.SetActive(false);
                    });
                }

                Debug.Log($"[ResumeRow] id={it.id}, interviewId={it.interviewId}, enable={(!string.IsNullOrEmpty(it.interviewId))}");
            }
        }

        static string TryPrettyDate(string iso)
        {
            if (DateTime.TryParse(iso, out var dt))
                return dt.ToString("yy-MM-dd\nHH:mm");
            return iso ?? "";
        }
    }
}
