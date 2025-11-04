using App.Core;
using App.Infra;
using App.Services;
using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Threading.Tasks;
using TMPro;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.InputSystem.UI;
using UnityEngine.UI;
using UnityEngine.XR;
using UnityEngine.XR.Interaction.Toolkit.UI;
using ServiceHub = App.Infra.Services;


namespace App.Presentation.Interview
{
    /// <summary>질문→준비→녹음→분석 루프를 오케스트레이션하는 면접 메인 컨트롤러.</summary>

    public class InterviewController : MonoBehaviour
    {
        [Header("Refs")]
        public MicRecorder mic;
        public AudioSource voiceSource;
        public Slider progressBar;      // 답변 진행바
        public TMP_Text hudText;        // 질문/상태 안내
        public TMP_Text bannerText;     // 배너(마이크 미설정/HMD 안내 등)
        public GameObject vrCanvas;     // World Space
        public GameObject desktopCanvas;// Screen Space

        [Header("Config")]
        [Min(0f)] public float askHoldSeconds = 2f;
        public float prepSeconds = 3f;
        public float answerSeconds = 60f;

        InterviewState _state;
        InterviewSession _session;
        InterviewSet _set;
        ITtsProvider _tts;
        ISttService _stt;
        //IS3Service _s3;
        readonly List<string> _uploadedFileKeys = new();
        readonly List<(string fileKey, string fileName)> _uploaded = new();


        public enum UIMode { Auto, Desktop, VR }

        [Header("UI Mode")]
        [SerializeField] UIMode startMode = UIMode.Desktop;   // ← 기본값을 Desktop으로
        [SerializeField] EventSystem eventSystem;             // EventSystem 오브젝트
        [SerializeField] InputSystemUIInputModule desktopUIModule; // 데스크톱용
        [SerializeField] XRUIInputModule xrUIModule;               // VR용

        [Header("Recording")]
        [SerializeField] bool saveLocalRecordings = true;
        [SerializeField] string recordingsFolder = "InterviewRecordings";
        [SerializeField, Range(0f, 5f)] float recordingTailSeconds = 3f;


        void Start()
        {
            _tts = ServiceHub.Resolve<ITtsProvider>();
            _stt = ServiceHub.Resolve<ISttService>();
            //_s3 = ServiceHub.Resolve<IS3Service>();

            _session = new InterviewSession { sessionId = System.Guid.NewGuid().ToString(), prepSeconds = prepSeconds, answerSeconds = answerSeconds };
            _set = DummySet(); // 실제론 Resume 매핑 확인 후 자동 선택/스킵

            SetupUIMode();

            Run().Forget();    // fire-and-forget Task
        }

        async Task Run()
        {
            _state = InterviewState.Init;
            // 1) 장치/네트워크 체크(지금은 마이크만)
            _state = InterviewState.DeviceCheck;
            if (string.IsNullOrEmpty(mic.selectedDevice))
            {
                ShowBanner("마이크가 감지되지 않았습니다. [설정 > 마이크 테스트]에서 확인하세요.");
                return;
            }
            HideBanner();

            // 2) 세트 선택(매핑 있다 가정 → 스킵)
            _state = InterviewState.SelectSetOrSkip;
            _session.setId = _set.id;

            for (_session.index = 0; _session.index < _set.items.Length; _session.index++)
            {
                var q = _set.items[_session.index];

                // 3) 질문(TTS 자리) - 지금은 비프 + 자막
                _state = InterviewState.Asking;
                hudText.text = $"질문 {_session.index + 1}/{_set.items.Length}\n\n{q.text}";
                var clip = _tts.Synthesize(q.text);
                voiceSource.PlayOneShot(clip);
                await Task.Delay(Mathf.CeilToInt(askHoldSeconds * 1000f));

                // 4) 준비 타이머
                _state = InterviewState.PrepCountdown;
                await Countdown(_session.prepSeconds, "곧 답변을 시작합니다... {0}s");

                hudText.text = "답변해주세요";

                // 5) 답변 녹음
                _state = InterviewState.Recording;
                progressBar.value = 0f;
                mic.StartRecord();
                float t = 0f;
                while (t < _session.answerSeconds)
                {
                    await Task.Yield();
                    t += Time.deltaTime;
                    progressBar.value = t / _session.answerSeconds;
                    // (선택) A/B 버튼/키보드로 조기 종료 가능하도록 후처리
                    if (Input.GetKeyDown(KeyCode.Space)) break;
                }

                var ac = mic.StopRecord(recordingTailSeconds);
                if (ac == null)
                {
                    ShowBanner("녹음에 실패했습니다. 마이크 설정을 확인해주세요.");
                    await Task.Delay(1200);
                    HideBanner();
                    continue; // 다음 질문으로
                }

                // 6) 업로드(더미 STT) + 로깅
                _state = InterviewState.Uploading;
                hudText.text = "분석 중...";
                var wav = mic.ToWavBytes(ac);
                if (saveLocalRecordings)
                {
                    string baseName = $"{_session.sessionId}_q{_session.index + 1}";
                    SaveWav(wav, baseName);
                }

                // S3 업로드 호출(질문 인덱스는 1부터 표기)
                //int qIndex = _session.index + 1;

                // 업로드와 STT를 병렬로 수행(둘 다 실패 없이 끝나야 다음 단계)
                //var uploadTask = UploadAnswerWav(wav, qIndex);
                var sttTask = _stt.UploadAndTranscribe(wav, mic.sampleRate);

                //await System.Threading.Tasks.Task.WhenAll(uploadTask, sttTask);

                // 필요하면 반환된 fileKey 사용 가능
                //var fileKey = uploadTask.Result;
                var text = sttTask.Result;

                Debug.Log($"[Interview] Q:{_set.items[_session.index].id} STT: {text}");

                // (옵션) 7) 꼬리 질문 - 더미에서는 스킵
                // _state = InterviewState.FollowUpOptional;

                // 8) 다음/종료
                _state = InterviewState.NextOrEnd;
                hudText.text = "다음 질문으로 이동합니다...";
                await Task.Delay(400);
            }

            //await DownloadAllUploadedAsync();

            // 세션 종료 → 결과 목록(또는 메인)로
            await SceneLoader.LoadSingleAsync(SceneIds.ResumeList); // 임시 복귀
        }

        async Task Countdown(float seconds, string fmt)
        {
            float t = seconds;
            while (t > 0f)
            {
                hudText.text = string.Format(fmt, Mathf.CeilToInt(t));
                await Task.Yield();
                t -= Time.deltaTime;
            }
        }

        InterviewSet DummySet() => new InterviewSet
        {
            id = "dummy",
            title = "기본 세트",
            items = new[]{
                new InterviewQuestion{ id="q1", text="자기소개를 해주세요."},
                new InterviewQuestion{ id="q2", text="가장 도전적인 프로젝트와 역할은 무엇이었나요?"},
                new InterviewQuestion{ id="q3", text="최근 협업에서 갈등을 어떻게 해결했나요?"}
            }
        };

        void ShowBanner(string msg)
        {
            if (bannerText == null) return;
            bannerText.text = msg;
            bannerText.gameObject.SetActive(true);
        }

        void HideBanner()
        {
            if (bannerText == null) return;
            bannerText.gameObject.SetActive(false);
        }

        void SetupUIMode()
        {
            var mode = ResolveMode(startMode);
            bool useDesktop = (mode == UIMode.Desktop);

            // 캔버스 토글
            if (desktopCanvas) desktopCanvas.SetActive(useDesktop);
            if (vrCanvas) vrCanvas.SetActive(!useDesktop);

            // 이벤트 모듈 토글(둘 다 켜두면 충돌)
            if (desktopUIModule) desktopUIModule.enabled = useDesktop;
            if (xrUIModule) xrUIModule.enabled = !useDesktop;
        }

        UIMode ResolveMode(UIMode mode)
        {
            if (mode != UIMode.Auto) return mode;
            // 간단한 휴리스틱: HMD 활성 시 VR, 아니면 Desktop
            return XRSettings.isDeviceActive ? UIMode.VR : UIMode.Desktop;
        }

        string SaveWav(byte[] wavBytes, string fileBaseName)
        {
            // Editor/빌드 공통 안전 경로
            string dir = Path.Combine(Application.persistentDataPath, recordingsFolder);
            Directory.CreateDirectory(dir);
            string path = Path.Combine(dir, fileBaseName + ".wav");
            File.WriteAllBytes(path, wavBytes);
            Debug.Log($"[Interview] Saved WAV: {path}");
            return path;
        }

        /*
        async Task<string> UploadAnswerWav(byte[] wavBytes, int qIndex)
        {
            string clientKeyGuess = $"interview/{_session.sessionId}/q{qIndex:D2}.wav";
            var pre = await _s3.GetPresignedUrlAsync("PUT", clientKeyGuess, "audio/wav");
            await _s3.UploadWithPresignedUrlAsync(wavBytes, pre);

            var serverFileKey = string.IsNullOrEmpty(pre.fileKey) ? clientKeyGuess : pre.fileKey;
            var serverFileName = System.IO.Path.GetFileName(serverFileKey);

            _uploaded.Add((serverFileKey, serverFileName));      // ★ fileName 같이 저장
            Debug.Log($"[Interview] Uploaded: fileKey={serverFileKey}, fileName={serverFileName}");
            return serverFileKey;
        }

        async Task DownloadAllUploadedAsync()
        {
            string dir = System.IO.Path.Combine(Application.persistentDataPath, recordingsFolder, "S3Downloads");
            System.IO.Directory.CreateDirectory(dir);

            foreach (var up in _uploaded)
            {
                try
                {
                    Debug.Log($"[Interview][DN-REQ] fileKey={up.fileKey}, fileName={up.fileName}");
                    var pre = await _s3.GetPresignedUrlByFileKeyAsync(up.fileKey, up.fileName); // ★ fileName 포함
                    Debug.Log($"[Interview][DN-RES] url={pre.url}");
                    var data = await _s3.DownloadWithPresignedUrlAsync(pre);

                    var name = !string.IsNullOrEmpty(pre.fileName) ? pre.fileName : up.fileName ?? System.IO.Path.GetFileName(up.fileKey);
                    string path = System.IO.Path.Combine(dir, name);
                    System.IO.File.WriteAllBytes(path, data);
                    Debug.Log($"[Interview] Presign-GET by fileKey={up.fileKey}, fileName={up.fileName}");
                }
                catch (Exception e)
                {
                    Debug.LogException(e);
                }
            }
        }
        */


    }

    static class TaskExt { public static async void Forget(this Task t) { try { await t; } catch (System.Exception e) { UnityEngine.Debug.LogException(e); } } }
}
