using System.Collections;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.UI;
using TMPro;
using App.Infra;

/// <summary>타이틀 화면 제어. 로그인 팝업 표시/검증 후 메인으로 전환(로그인 필수 게이트).</summary>

public class TitleController : MonoBehaviour
{
    [Header("Main")]
    public Button loginButton;
    public GameObject loginPopup;

    [Header("Popup refs")]
    public TMP_InputField idInput;
    public TMP_InputField pwInput;
    public Button btnLogin;
    public Button btnRegister;
    public Button btnCancel;
    public TMP_Text errorText;

    void Start()
    {
        loginButton.onClick.AddListener(OpenLogin);
        btnCancel.onClick.AddListener(CloseLogin);
        btnLogin.onClick.AddListener(OnLogin);
        btnRegister.onClick.AddListener(OnRegister);
        loginPopup.SetActive(false);
    }

    void OpenLogin()
    { 
        errorText.text = ""; 
        loginPopup.SetActive(true); 
        idInput.ActivateInputField(); 
    }

    void CloseLogin()
    { 
        loginPopup.SetActive(false); 
    }

    async void OnRegister()
    {
        var id = idInput.text.Trim();
        var pw = pwInput.text;
        var res = await Services.Auth.RegisterAsync(id, pw);
        errorText.text = res.message;
    }

    async void OnLogin()
    {
        var id = idInput.text.Trim();
        var pw = pwInput.text;
        var res = await Services.Auth.LoginAsync(id, pw);

        if (!res.ok)
        { 
            errorText.text = res.message;
            return;
        }

        await App.Infra.SceneLoader.LoadSingleAsync(App.Infra.SceneIds.MainMenu);
    }
}
