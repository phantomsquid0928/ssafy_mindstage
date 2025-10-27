using System.Collections;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.InputSystem.UI;
using UnityEngine.XR;
using UnityEngine.XR.Interaction.Toolkit.UI;

public class UiModeSwitcher : MonoBehaviour
{
    public Canvas desktopCanvas;                 // Screen Space
    public Canvas vrCanvas;                      // World Space
    public InputSystemUIInputModule desktopUI;   // EventSystem에 붙어있음
    public XRUIInputModule xrUI;                 // EventSystem에 붙어있음

    void Start()
    {
        // 시작 모드 자동 결정 (XR 런타임 실행 여부)
        SetDesktop(!IsXRRunning());
    }

    public void SetDesktop(bool on)
    {
        if (desktopCanvas) desktopCanvas.gameObject.SetActive(on);
        if (vrCanvas) vrCanvas.gameObject.SetActive(!on);
        if (desktopUI) desktopUI.enabled = on;
        if (xrUI) xrUI.enabled = !on;
    }

    bool IsXRRunning()
    {
        var displays = new List<XRDisplaySubsystem>();
        SubsystemManager.GetInstances(displays);
        foreach (var d in displays) if (d.running) return true;
        return false;
    }
}
