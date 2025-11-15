using System.Collections;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.SceneManagement;

public static class RenderBootstrap
{
    [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)]
    static void Init()
    {
        ApplyGlobalEnv();     // Skybox/환경광/반사 끄기
        ApplyToAllCameras();  // 현재 씬 카메라들 적용
        SceneManager.sceneLoaded += (_, __) => ApplyToAllCameras(); // 이후 로드되는 씬에도 자동
    }

    // 씬 안의 모든 카메라 배경을 Solid Color(검정)으로
    static void ApplyToAllCameras()
    {
        foreach (var cam in Object.FindObjectsOfType<Camera>(true))
        {
            cam.clearFlags = CameraClearFlags.SolidColor;
            cam.backgroundColor = Color.black;
        }
    }

    // Skybox/환경광/반사 적용
    static void ApplyGlobalEnv()
    {
        // 하늘상자 제거
        RenderSettings.skybox = null;

        // 환경광을 단색(검정)으로
        RenderSettings.ambientMode = UnityEngine.Rendering.AmbientMode.Flat;
        RenderSettings.ambientLight = Color.black;

        // 반사/스페큘러 영향 최소화
        RenderSettings.defaultReflectionMode = UnityEngine.Rendering.DefaultReflectionMode.Custom;
        RenderSettings.reflectionIntensity = 0f;

        // 포그 끄기
        RenderSettings.fog = false;
    }
}