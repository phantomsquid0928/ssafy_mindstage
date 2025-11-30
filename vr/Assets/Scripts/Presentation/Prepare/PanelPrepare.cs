using App.Core;                 // ResumeListItem
using App.Infra;
using App.Presentation.Settings;// PanelAudioAndMic / PanelWatch에서 쓴 네임스페이스 사용중이라면 맞춰줘
using App.Services;
using System;
using System.Threading.Tasks;
using TMPro;
using UnityEngine;
using UnityEngine.UI;

namespace App.Presentation.Interview
{
    public enum InterviewMode
    {
        QuestionSet,      // 기존 질문 세트 기반 AI 면접
        SelfIntro1Min     // 1분 자기소개
    }

    /// <summary>VR 면접 준비 메인 패널.</summary>
    public class PanelPrepare : MonoBehaviour
    {
        [Header("Buttons")]
        public Button btnQuestion;
        public Button btnAudioMic;
        public Button btnWatch;
        public Button btnDone;
        public Button btnBack;

        [Header("Labels")]
        public TMP_Text questionSummary; // 버튼 아래 설명 텍스트
        public TMP_Text doneHint;        // "설정을 진행해주세요" / "설정이 완료되었습니다"

        [Header("Question Button Label")]
        public TMP_Text questionButtonLabel;

        [Header("Popups")]
        public PopupQuestionSelect popupQuestion; // 새로 추가(아래 2번 코드)
        public PanelAudioAndMic popupAudio;       // 기존 PanelAudioAndMic 프리팹
        public PanelWatch popupWatch;             // 기존 PanelWatch 프리팹
        public PanelQuestionSelect popupTail;
        public PopupInterviewMode popupMode;

        // 내부 상태
        bool _questionSelected = false;
        bool _watchReady = false;
        string _selectedResumeId;

        IResumeService _resume;
        IWearLinkService _wear;

        bool _bootstrapped;        // 초기화 1회 가드
        string _selectedSummary;   // UI 요약 텍스트

        void Awake()
        {
            _wear = App.Infra.Services.Resolve<IWearLinkService>();
            _resume = App.Infra.Services.Resolve<IResumeService>();

            if (popupQuestion) popupQuestion.gameObject.SetActive(false);
            if (popupAudio) popupAudio.gameObject.SetActive(false);
            if (popupWatch) popupWatch.gameObject.SetActive(false);
            if (popupTail) popupTail.gameObject.SetActive(false);
            if (popupMode) popupMode.gameObject.SetActive(false);

            // 질문 목록 로더 주입 (모드별로 분리 가능하게)
            if (popupQuestion != null && _resume != null)
            {
                popupQuestion.ConfigureLoaders(
                    // 기본 AI 면접 모드용
                    interviewLoader: () => _resume.GetListAsync(),

                    // 1분 자기소개 모드용 (지금은 임시로 같은 API 사용,
                    // 나중에 자기소개 전용 API 구현되면 여기만 바꿔주면 됨)
                    selfIntroLoader: () => _resume.GetListAsync()
                );
            }

            btnQuestion.onClick.AddListener(OnClickQuestion);
            btnAudioMic.onClick.AddListener(() => popupAudio.gameObject.SetActive(true));
            btnWatch.onClick.AddListener(OnClickWatch);
            btnDone.onClick.AddListener(OnClickDone);
            btnBack.onClick.AddListener(async () =>
            {
                await SceneLoader.LoadSingleAsync(SceneIds.MainMenu);
            });
        }

        void OnEnable()
        {
            // 모드 팝업 콜백 연결
            if (popupMode != null)
                popupMode.OnSelected = OnModeSelected;

            // 질문 팝업 선택 결과 구독
            if (popupQuestion)
                popupQuestion.OnSelected = OnQuestionSelected;

            // 처음만 기본 문구로 초기화. 이후에는 유지
            if (!_bootstrapped)
            {
                // 기본 모드는 질문 세트 기반 AI 면접
                InterviewStartContext.Clear();
                InterviewStartContext.SetMode(InterviewMode.QuestionSet);

                _questionSelected = false;
                _selectedResumeId = null;
                _selectedSummary = null;
                _bootstrapped = true;

                ApplyModeToUi();  // 모드에 따라 라벨/안내문 설정

                // 첫 진입 시 모드 선택 팝업 오픈
                if (popupMode != null)
                    popupMode.Open(InterviewStartContext.Mode);
            }
            else
            {
                // 씬 재활성화 시 기존 모드/선택 유지
                ApplyModeToUi();

                // 이전 선택 상태를 UI에 재적용
                if (!string.IsNullOrEmpty(_selectedSummary))
                    questionSummary.text = _selectedSummary;
            }

            // 워치 상태는 최신으로 갱신하되, 질문 선택은 건드리지 않음
            _ = RefreshWatchState();
            UpdateReadyUi();
        }

        void OnModeSelected(InterviewMode mode)
        {
            // 모드 변경 시 기존 질문 선택은 리셋
            InterviewStartContext.SetMode(mode);

            _questionSelected = false;
            _selectedSummary = null;
            _selectedResumeId = null;

            ApplyModeToUi();
            UpdateReadyUi();
        }

        void ApplyModeToUi()
        {
            // 버튼 라벨 변경
            if (questionButtonLabel != null)
            {
                questionButtonLabel.text = InterviewStartContext.Mode == InterviewMode.SelfIntro1Min
                    ? "자기소개 회사 선택"
                    : "질문 세트 선택";
            }

            // 아직 아무 것도 선택 안 된 상태라면 안내 문구도 모드에 맞게
            if (!_questionSelected && questionSummary != null)
            {
                questionSummary.text = InterviewStartContext.Mode == InterviewMode.SelfIntro1Min
                    ? "<color=#FF6B6B>회사/직무를 선택해주세요</color>"
                    : "<color=#FF6B6B>질문을 선택해주세요</color>";
            }

            // 질문 선택 팝업에도 모드 전달
            if (popupQuestion != null)
                popupQuestion.SetMode(InterviewStartContext.Mode);
        }

        void OnClickQuestion()
        {
            if (!popupQuestion) return;

            popupQuestion.SetMode(InterviewStartContext.Mode);
            popupQuestion.gameObject.SetActive(true);
            popupQuestion.Open(); // 내부에서 /api/resume/me 호출
        }

        async void OnClickWatch()
        {
            if (!popupWatch) return;
            popupWatch.gameObject.SetActive(true);
            // PanelWatch 안에서 등록/해제 후 닫히면, 여기서 상태 갱신
            popupWatch.onClosed = async () =>
            {
                await RefreshWatchState();
                UpdateReadyUi();
            };
        }

        async Task RefreshWatchState()
        {
            // /api/GalaxyWatch/me 조회로 현재 등록 여부 판단
            var me = await _wear.GetStatusAsync();
            _watchReady = me != null; // data=null이면 미등록
        }

        // 질문 팝업에서 콜백 받는 곳
        void OnQuestionSelected(ResumeListItem item, string prettySummary)
        {
            //_selectedResumeId = item.id;
            _selectedSummary = prettySummary;
            _questionSelected = true;
            questionSummary.text = prettySummary;

            // interviewId 전달: 서버가 int였던 값을 문자열로 들고 있을 수 있음 → 안전 파싱
            int parsed = 0;
            if (!string.IsNullOrEmpty(item.interviewId))
                int.TryParse(item.interviewId, out parsed);
            InterviewStartContext.Set(parsed);          // ← 추가

            UpdateReadyUi();
        }

        void UpdateReadyUi()
        {
            var ready = _questionSelected && _watchReady;

            btnDone.interactable = ready;
            doneHint.text = ready
                ? "<color=#2ECC71>설정이 완료되었습니다</color>"
                : "<color=#FF6B6B>설정을 진행해주세요.</color>";
        }

        private async void OnClickDone()
        {
            if (btnDone == null || !btnDone.interactable) return;

            // 중복 클릭 방지
            btnDone.interactable = false;
            if (doneHint) doneHint.text = "로딩 중...";

            // 꼬리질문 사용 여부 묻기
            if (popupTail != null)
            {
                popupTail.Open(async useTail =>
                {
                    InterviewStartContext.SetFollowups(useTail);   // ← 선택값 저장
                    try
                    {
                        await SceneLoader.LoadSingleAsync(SceneIds.Interview);
                    }
                    finally
                    {
                        // 씬 전환 실패 시 재시도 가능하도록 복구
                        //btnDone.interactable = true;
                    }
                });
                return; // 팝업 콜백에서 씬 이동
            }

            // 팝업이 없으면 기본 false
            InterviewStartContext.SetFollowups(false);
            try { await SceneLoader.LoadSingleAsync(SceneIds.Interview); }
            finally { btnDone.interactable = true; }
        }
    }

    public static class InterviewStartContext
    {
        public static int InterviewId { get; private set; }
        public static bool Followups { get; private set; }
        public static InterviewMode Mode { get; private set; } = InterviewMode.QuestionSet;

        public static void Set(int id) => InterviewId = id;
        public static void SetFollowups(bool on) => Followups = on;
        public static void SetMode(InterviewMode m) => Mode = m;

        public static void Clear()
        {
            InterviewId = 0;
            Followups = false;
            Mode = InterviewMode.QuestionSet;
        }
    }
}
