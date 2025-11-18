using System.Collections;
using System.Collections.Generic;
using TMPro;
using UnityEngine;
using UnityEngine.UI;

public class LoginPopupView : MonoBehaviour
{
    [Header("Fields")]
    public TMP_InputField idInput;
    public TMP_InputField pwInput;
    public TMP_Text errorText;

    [Header("Buttons")]
    public Button btnLogin;
    public Button btnRegister;
    public Button btnCancel;

    // 처음 열릴 때 ID 입력란 포커스
    public void FocusIdNextFrame() => StartCoroutine(_Focus());
    IEnumerator _Focus() { yield return null; idInput?.ActivateInputField(); }

    public string Id => idInput ? idInput.text.Trim() : "";
    public string Pw => pwInput ? pwInput.text : "";
    public void SetError(string msg) { if (errorText) errorText.text = msg ?? ""; }
}
