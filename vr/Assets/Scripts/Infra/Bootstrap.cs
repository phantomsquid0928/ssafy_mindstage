using System.Collections;
using System.Collections.Generic;
using UnityEngine;
using System.Threading.Tasks;
using App.Infra;
using App.Auth;

/// <summary>앱 기동 시 1회 실행되는 엔트리 포인트. 프레임/서비스 초기화 후 Title 씬으로 진입.</summary>

public class Bootstrap : MonoBehaviour
{
    async void Awake()
    {
        Application.targetFrameRate = 90; QualitySettings.vSyncCount = 0;

        // 서비스 바인딩 (추후 SpringAuthService로 교체)
        Services.Auth = new DummyAuthService();

        // 첫 화면 이동
        await SceneLoader.LoadSingleAsync(App.Infra.SceneIds.Title);
    }
}
