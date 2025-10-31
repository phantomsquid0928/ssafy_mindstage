using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using UnityEngine;

namespace App.Presentation.Interview
{
    /// <summary>마이크로부터 PCM을 녹음하고 RMS 레벨·WAV 바이트를 제공.</summary>

    public class MicRecorder : MonoBehaviour
    {
        [Range(8000, 48000)] public int sampleRate = 48000;
        public string selectedDevice;
        public bool IsRecording => _clip != null && Microphone.IsRecording(selectedDevice);
        public float levelRms { get; private set; }

        AudioClip _clip;
        const int MAX_SECONDS = 180;
        float[] _readBuf = new float[1024];

        // 마지막 녹음 길이(초) – 참고용
        public float lastRecordDurationSec { get; private set; }

        AudioClip _meterClip;
        Coroutine _meterCo;

        void Awake()
        {
            if (Microphone.devices.Length > 0) selectedDevice = Microphone.devices[0];
        }

        public void StartRecord()
        {
            if (IsRecording) return;
            _clip = Microphone.Start(selectedDevice, false, MAX_SECONDS, sampleRate);
        }

        public AudioClip StopRecord(float tailSeconds = 3f)
        {
            if (!IsRecording) return null;

            // 현재까지 녹음된 샘플 위치를 먼저 확보
            int micPos = Microphone.GetPosition(selectedDevice);
            if (micPos < 0) micPos = 0;

            Microphone.End(selectedDevice);

            var src = _clip;
            _clip = null;
            if (src == null) return null;

            int freq = src.frequency;
            int channels = src.channels;

            // 여유 0~5초 권장
            int tail = Mathf.RoundToInt(Mathf.Clamp(tailSeconds, 0f, 5f) * freq);

            // 실제로 저장할 샘플 수(녹음된 길이 + 여유, 최대 원본 샘플 수)
            int desiredSamples = Mathf.Min(src.samples, micPos + tail);
            if (desiredSamples <= 0) desiredSamples = Mathf.Min(src.samples, freq / 10); // 0.1s 최소

            // desiredSamples 길이로 새 클립을 만들어 앞부분만 복사
            var outClip = AudioClip.Create("mic_trimmed", desiredSamples, channels, freq, false);
            var data = new float[desiredSamples * channels];
            src.GetData(data, 0);               // 앞부분만 읽기
            outClip.SetData(data, 0);

            lastRecordDurationSec = desiredSamples / (float)freq;
            return outClip;
        }

        void Update()
        {
            if (!IsRecording) { levelRms = 0; return; }
            int micPos = Microphone.GetPosition(selectedDevice);
            if (micPos >= _readBuf.Length)
            {
                _clip.GetData(_readBuf, micPos - _readBuf.Length);
                // RMS
                double sum = 0; for (int i = 0; i < _readBuf.Length; i++) sum += _readBuf[i] * _readBuf[i];
                levelRms = Mathf.Sqrt((float)(sum / _readBuf.Length));
            }
        }

        // WAV 인메모리 인코딩
        public byte[] ToWavBytes(AudioClip clip)
        {
            var samples = new float[clip.samples * clip.channels];
            clip.GetData(samples, 0);
            // 16bit PCM
            var pcm = new byte[samples.Length * 2];
            int p = 0; foreach (var f in samples) { short s = (short)Mathf.Clamp(f * 32767f, -32768, 32767); pcm[p++] = (byte)(s & 0xff); pcm[p++] = (byte)((s >> 8) & 0xff); }

            using var ms = new MemoryStream();
            using var bw = new BinaryWriter(ms);
            int byteRate = clip.frequency * clip.channels * 2;
            int subchunk2 = pcm.Length;

            bw.Write(System.Text.Encoding.ASCII.GetBytes("RIFF"));
            bw.Write(36 + subchunk2);
            bw.Write(System.Text.Encoding.ASCII.GetBytes("WAVEfmt "));
            bw.Write(16); bw.Write((short)1); // PCM
            bw.Write((short)clip.channels);
            bw.Write(clip.frequency);
            bw.Write(byteRate);
            bw.Write((short)(clip.channels * 2));
            bw.Write((short)16);
            bw.Write(System.Text.Encoding.ASCII.GetBytes("data"));
            bw.Write(subchunk2);
            bw.Write(pcm, 0, pcm.Length);
            return ms.ToArray();
        }

        /// <summary>저장 없이 레벨만 측정(미리듣기/미터용)</summary>
        public void StartMetering()
        {
            if (_meterCo != null) return;

            // 장치 없으면 기본 선택
            if (string.IsNullOrEmpty(selectedDevice))
                selectedDevice = Microphone.devices.FirstOrDefault();

            if (string.IsNullOrEmpty(selectedDevice)) return;

            // 1초 루프 캡처 시작 (무음 재생)
            _meterClip = Microphone.Start(selectedDevice, loop: true, lengthSec: 1, frequency: sampleRate);

            var src = GetComponent<AudioSource>();
            if (src != null)
            {
                src.clip = _meterClip;
                src.loop = true;
                src.mute = true;   // 소리 출력 X
                src.Play();
            }

            _meterCo = StartCoroutine(MeterLoop());
        }

        public void StopMetering()
        {
            if (_meterCo != null) { StopCoroutine(_meterCo); _meterCo = null; }
            if (!string.IsNullOrEmpty(selectedDevice)) Microphone.End(selectedDevice);
            _meterClip = null;
        }

        IEnumerator MeterLoop()
        {
            // 짧은 버퍼로 RMS 계산
            const int N = 1024;
            var buf = new float[N];

            while (_meterClip != null && Microphone.IsRecording(selectedDevice))
            {
                int pos = Microphone.GetPosition(selectedDevice);
                if (pos >= N)           // 안전한 구간만 읽기
                {
                    int start = pos - N;
                    if (start < 0) start = 0;
                    _meterClip.GetData(buf, start);

                    float sum = 0f;
                    for (int i = 0; i < N; i++) { float s = buf[i]; sum += s * s; }
                    levelRms = Mathf.Sqrt(sum / N);   // 0..~ 값
                }

                yield return new WaitForSeconds(0.05f);
            }
        }

        private void OnDestroy()
        {
            StopMetering();
        }
    }
}
