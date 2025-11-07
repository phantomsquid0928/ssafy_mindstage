using App.Infra;
using System;
using System.Collections;
using System.Collections.Generic;
using TMPro;
using UnityEngine;
using UnityEngine.UI;

namespace App.Presentation.Settings
{
    public class PanelAudioAndMic : MonoBehaviour
    {
        [Header("Mic")]
        public App.Presentation.Interview.MicRecorder mic;
        public TMP_Dropdown micDropdown;
        public Image rmsBar;
        public TMP_Text sampleRateText;

        [Header("Speaker")]
        public TMP_Text speakerDeviceText;
        public Slider volumeSlider;
        public TMP_Text volumeValueText;
        public Button btnTestTone;
        public AudioSource audioOut;

        [Header("Nav")]
        public Button btnBack;
        public Button btnHome;
        public Button btnSave;

        List<string> _micNames = new();

        public Action onClosed;

        void Awake()
        {
            if (!audioOut)
            {
                var go = new GameObject("SpeakerOut");
                go.transform.SetParent(transform, false);
                audioOut = go.AddComponent<AudioSource>();
                audioOut.playOnAwake = false;
                audioOut.loop = false;
                audioOut.spatialBlend = 0f;
            }

            btnBack.onClick.AddListener(() =>
                GetComponentInParent<PanelRouter>(true).Show(SettingsPanel.Main));
            btnHome?.onClick.AddListener(async () =>
                await SceneLoader.LoadSingleAsync(SceneIds.MainMenu));
            btnSave.onClick.AddListener(SaveAll);

            btnTestTone.onClick.AddListener(PlayTestTone);
            volumeSlider.onValueChanged.AddListener(SetVolumeAndSave);
        }

        void OnEnable()
        {
            InitMicUI();
            mic?.RestartMetering();

            if (speakerDeviceText) speakerDeviceText.text = GetSystemDefaultSpeakerLabel();
            float v = PlayerPrefs.GetFloat("pref.audio.masterVolume", 0.8f);
            volumeSlider.SetValueWithoutNotify(Mathf.Clamp01(v));
            ApplyVolume(v);
        }

        void OnDisable()
        {
            mic?.StopMetering();
            onClosed?.Invoke();   // 추가: 팝업이 닫힐 때 상위에 알림
        }

        void Update()
        {
            if (mic && rmsBar)
            {
                float target = Mathf.Clamp01(mic.LevelRms * 1.8f);
                rmsBar.fillAmount = target;
            }
        }

        void InitMicUI()
        {
            micDropdown.ClearOptions();
            _micNames.Clear();
            _micNames.AddRange(Microphone.devices);
            if (_micNames.Count == 0) _micNames.Add("(장치 없음)");
            micDropdown.AddOptions(_micNames);

            // 저장된 장치 복원
            var saved = PlayerPrefs.GetString("pref.mic.device", "");
            if (!string.IsNullOrEmpty(saved) && _micNames.Contains(saved))
                mic.selectedDevice = saved;

            var idx = Mathf.Max(0, _micNames.IndexOf(mic.selectedDevice));
            micDropdown.value = idx;
            micDropdown.onValueChanged.AddListener(i =>
            {
                var dev = _micNames[Mathf.Clamp(i, 0, _micNames.Count - 1)];
                if (dev != "(장치 없음)")
                {
                    mic.selectedDevice = dev;
                    mic.RestartMetering();
                    PlayerPrefs.SetString("pref.mic.device", dev);
                    PlayerPrefs.Save();
                }
            });

            if (sampleRateText) sampleRateText.text = $"샘플레이트: {mic.sampleRate} Hz";
        }

        void PlayTestTone()
        {
            if (!audioOut) return;
            int sr = AudioSettings.outputSampleRate;
            int len = sr; float freq = 440f;
            var data = new float[len];
            for (int i = 0; i < len; i++) data[i] = Mathf.Sin(2 * Mathf.PI * freq * i / sr);
            var clip = AudioClip.Create("TestTone_A4_1s", len, 1, sr, false);
            clip.SetData(data, 0);
            audioOut.PlayOneShot(clip);
        }

        string GetSystemDefaultSpeakerLabel()
        {
#if UNITY_STANDALONE_WIN
            return "시스템 기본 스피커 (Windows 사운드 설정)";
#elif UNITY_STANDALONE_OSX
            return "시스템 기본 스피커 (macOS 사운드 설정)";
#else
            return "시스템 기본 스피커";
#endif
        }

        void SetVolumeAndSave(float v)
        {
            v = Mathf.Clamp01(v);
            ApplyVolume(v);
            PlayerPrefs.SetFloat("pref.audio.masterVolume", v);
            PlayerPrefs.Save();
        }

        void ApplyVolume(float v)
        {
            AudioListener.volume = Mathf.Clamp01(v);
            if (volumeValueText) volumeValueText.text = $"{Mathf.RoundToInt(AudioListener.volume * 100f)}%";
            if (audioOut) audioOut.volume = 1f; // 톤은 1.0 고정, 전역 볼륨으로 제어
        }

        void SaveAll()
        {
            // 현재는 PlayerPrefs에 이미 저장됨. 추가로 필요하면 확장
#if UNITY_EDITOR
            Debug.Log("[Audio/Mic] Saved.");
#endif
        }

    }
}
