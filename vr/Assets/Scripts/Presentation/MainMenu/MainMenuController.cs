using App.Infra;
using System;
using System.Collections;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.UI;

/// <summary>MainMenu: 카드 버튼으로 각 화면으로 이동하는 허브.</summary>

public class MainMenuController : MonoBehaviour
{
    [Header("Buttons")]
    public Button btnInterview;
    public Button btnResumes;
    public Button btnReports;
    public Button btnSettings;

    bool _navigating;

    private void Awake()
    {
        btnResumes.onClick.AddListener(OnClickResumes);
        btnInterview.onClick.AddListener(OnClickInterview);
        btnSettings.onClick.AddListener(OnClickSettings);
    }

    void Start()
    {
        btnReports.onClick.AddListener(() => Debug.Log("TODO: 리포트 목록 씬으로"));
    }

    private async void OnClickResumes()
    {
        if (_navigating) return;
        _navigating = true;

        var btn = btnResumes;
        if (btn) btn.interactable = false;

        bool navigated = false;
        try
        {
            await App.Infra.SceneLoader.LoadSingleAsync(SceneIds.ResumeList);
            navigated = true; // 성공적으로 다른 씬으로 이동
        }
        catch (Exception ex)
        {
            Debug.LogException(ex);
        }
        finally
        {
            // 씬 이동에 실패했거나(=navigated==false) 이 오브젝트/버튼이 아직 살아 있을 때만 되돌림
            if (!navigated && this && btn) btn.interactable = true;
            _navigating = false;
        }
    }

    private async void OnClickInterview()
    {
        if (_navigating) return;
        _navigating = true;

        var btn = btnInterview;
        if (btn) btn.interactable = false;

        bool navigated = false;
        try
        {
            await App.Infra.SceneLoader.LoadSingleAsync(SceneIds.InterviewPrepare);
            navigated = true; // 성공적으로 다른 씬으로 이동
        }
        catch (Exception ex)
        {
            Debug.LogException(ex);
        }
        finally
        {
            // 씬 이동에 실패했거나(=navigated==false) 이 오브젝트/버튼이 아직 살아 있을 때만 되돌림
            if (!navigated && this && btn) btn.interactable = true;
            _navigating = false;
        }
    }

    private async void OnClickSettings()
    {
        if (_navigating) return;
        _navigating = true;

        var btn = btnSettings;
        if (btn) btn.interactable = false;

        bool navigated = false;
        try
        {
            await App.Infra.SceneLoader.LoadSingleAsync(SceneIds.Settings);
            navigated = true; // 성공적으로 다른 씬으로 이동
        }
        catch (Exception ex)
        {
            Debug.LogException(ex);
        }
        finally
        {
            // 씬 이동에 실패했거나(=navigated==false) 이 오브젝트/버튼이 아직 살아 있을 때만 되돌림
            if (!navigated && this && btn) btn.interactable = true;
            _navigating = false;
        }
    }
}
