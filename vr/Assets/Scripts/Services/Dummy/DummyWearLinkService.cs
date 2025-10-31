using System.Threading.Tasks;
using UnityEngine;
using App.Core;

namespace App.Services
{
    public class DummyWearLinkService : IWearLinkService
    {
        const string KeyState = "wear.state";
        const string KeySerial = "wear.serial";
        const string KeyInst = "wear.installationId";

        WearLinkStatus Read()
        {
            var s = new WearLinkStatus();
            s.state = (WearLinkState)PlayerPrefs.GetInt(KeyState, (int)WearLinkState.Disconnected);
            s.serial = PlayerPrefs.GetString(KeySerial, "");
            s.installationId = PlayerPrefs.GetString(KeyInst, "");
            s.ttlSeconds = s.state == WearLinkState.Pending ? 600 : 0; // 더미: 10분 대기
            return s;
        }

        void Write(WearLinkStatus st)
        {
            PlayerPrefs.SetInt(KeyState, (int)st.state);
            PlayerPrefs.SetString(KeySerial, st.serial ?? "");
            PlayerPrefs.SetString(KeyInst, st.installationId ?? "");
            PlayerPrefs.Save();
        }

        public Task<WearLinkStatus> GetStatusAsync() => Task.FromResult(Read());

        public Task<WearLinkStatus> RegisterAsync(WearLinkRegisterRequest req)
        {
            // 더미 정책: 필드가 둘 다 비어있지 않으면 Pending → 바로 Linked 전환
            var st = Read();
            if (!string.IsNullOrEmpty(req.installationId) || !string.IsNullOrEmpty(req.serial))
            {
                st.serial = req.serial;
                st.installationId = req.installationId;
                st.state = WearLinkState.Linked; // 실제 BE에선 Pending 후 워치 확인 시 Linked
                Write(st);
            }
            return Task.FromResult(Read());
        }

        public Task UnlinkAsync()
        {
            var st = new WearLinkStatus { state = WearLinkState.Disconnected };
            Write(st);
            return Task.CompletedTask;
        }
    }
}
