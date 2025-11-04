using System.Collections;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.UI;
using TMPro;

public class TitlePanelRefs : MonoBehaviour
{
    [Header("Buttons")]
    public Button btnLogin;
    public Button btnQuit;
    public Button btnToggleUi;

    public Sprite spritePcIcon;         
    public Sprite spriteVrIcon;

    [Header("Popup")]
    public RectTransform popupRoot;          // 팝업이 붙을 자리(프리팹 안 빈 오브젝트)
    public GameObject loginPopupPrefab;      // 로그인 팝업 프리팹 (UI용)

    [Header("Texts (예)")]
    public TMP_Text noticeText;
}
