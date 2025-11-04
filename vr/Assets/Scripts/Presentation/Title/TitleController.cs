using App.Infra;
using System.Collections;
using System.Collections.Generic;
using System.Linq;
using System.Threading.Tasks;
using TMPro;
using UnityEngine;
using UnityEngine.UI;

/// <summary>타이틀 화면 제어. 로그인 팝업 표시/검증 후 메인으로 전환(로그인 필수 게이트).</summary>

public class TitleController : MonoBehaviour
{
    [SerializeField] private TitlePanelRefs view;
    [SerializeField] private UiModeSwitcher switcher;
    private LoginPopupView _popup;                  
    private bool _bound;

    void Awake()
    {
        if (!view)
            view = FindAnyObjectByType<TitlePanelRefs>(FindObjectsInactive.Include);
        if (!switcher)
            switcher = FindAnyObjectByType<UiModeSwitcher>(FindObjectsInactive.Include);
        if (!view) Debug.LogError("[Title] TitlePanelRefs를 찾지 못했습니다.");
    }


    void OnEnable() => Bind();
    void OnDisable() => Unbind();

    void Bind()
    {
        if (_bound || !view) return;
        view.btnLogin.onClick.AddListener(OnClickLogin);
        view.btnQuit.onClick.AddListener(() => Application.Quit());

        if (view.btnToggleUi) view.btnToggleUi.onClick.AddListener(OnClickToggleUi);

        if (switcher) switcher.ModeChanged += OnUiModeChanged;

        UpdateToggleUiIcon();
        _bound = true;
        Debug.Log($"[Title] Bind OK -> {view.gameObject.name} / btnLogin:{view.btnLogin}");
    }

    void Unbind()
    {
        if (!_bound || !view) return;
        view.btnLogin.onClick.RemoveListener(OnClickLogin);
        view.btnQuit.onClick.RemoveAllListeners();

        if (view.btnToggleUi) view.btnToggleUi.onClick.RemoveAllListeners();

        if (switcher) switcher.ModeChanged -= OnUiModeChanged;

        _bound = false;
    }

    void OnUiModeChanged(bool vrOn) => UpdateToggleUiIcon();


    void OnClickLogin()
    {
        if (!view || !view.loginPopupPrefab) { Debug.LogError("[Title] loginPopupPrefab null"); return; }
        if (_popup) return;

        // 안정적으로 Parent 선택
        var parent = ResolvePopupParent();
        if (!parent) { Debug.LogError("[Title] Popup parent not found"); return; }

        // Parent가 꺼져있으면 켜주기 + 최상단으로
        if (!parent.gameObject.activeSelf) parent.gameObject.SetActive(true);

        var go = Instantiate(view.loginPopupPrefab);
        var rt = go.transform as RectTransform;
        rt.SetParent(parent, worldPositionStays: false);
        rt.anchorMin = Vector2.zero; rt.anchorMax = Vector2.one;
        rt.offsetMin = Vector2.zero; rt.offsetMax = Vector2.zero;
        rt.SetAsLastSibling();

        _popup = go.GetComponent<LoginPopupView>();
        if (!_popup) { Debug.LogError("[Title] LoginPopupView missing"); return; }

        var cg = go.GetComponentInParent<CanvasGroup>();
        if (cg) { cg.alpha = 1; cg.interactable = true; cg.blocksRaycasts = true; }

        _popup.SetError("");
        _popup.FocusIdNextFrame();
        _popup.btnCancel.onClick.AddListener(ClosePopup);
        _popup.btnLogin.onClick.AddListener(() => _ = DoLoginAsync());
        _popup.btnRegister.onClick.AddListener(() => _ = DoRegisterAsync());

        Debug.Log($"[Title] Popup shown → parent={PathOf(parent)}");
    }

    async Task DoRegisterAsync()
    {
        if (_popup == null) return;
        var res = await Services.Auth.RegisterAsync(_popup.Id, _popup.Pw);
        _popup.SetError(res.message);
    }

    async Task DoLoginAsync()
    {
        if (_popup == null) return;
        var res = await Services.Auth.LoginAsync(_popup.Id, _popup.Pw);
        if (!res.ok) { _popup.SetError(res.message); return; }

        ClosePopup();
        await SceneLoader.LoadSingleAsync(SceneIds.MainMenu);
    }

    void ClosePopup()
    {
        if (_popup)
        {
            // 리스너 해제(메모리/중복 클릭 방지)
            _popup.btnCancel.onClick.RemoveAllListeners();
            _popup.btnLogin.onClick.RemoveAllListeners();
            _popup.btnRegister.onClick.RemoveAllListeners();

            Destroy(_popup.gameObject);
            _popup = null;
        }
    }

    static string PathOf(Transform t)
    {
        if (!t) return "(null)";
        var p = t.name;
        for (var cur = t.parent; cur; cur = cur.parent) p = cur.name + "/" + p;
        return p;
    }

    RectTransform ResolvePopupParent()
    {
        // 1) 우선 명시된 popupRoot 사용 (활성일 때)
        if (view && view.popupRoot && view.popupRoot.gameObject.activeInHierarchy)
            return view.popupRoot;

        // 2) 같은 Canvas 아래에서 "LoginRoot" 찾아봄(이름 기준)
        var canvas = view ? view.GetComponentInParent<Canvas>(true) : null;
        if (canvas)
        {
            var found = canvas.GetComponentsInChildren<RectTransform>(true)
                              .FirstOrDefault(x => x.name == "LoginRoot");
            if (found && found.gameObject.activeInHierarchy) return found;
        }

        // 3) 최후: 씬 전체에서 이름 검색
        var g = GameObject.Find("LoginRoot");
        if (g && g.activeInHierarchy) return g.transform as RectTransform;

        // 4) 정말 없으면 패널 자신
        return view ? (RectTransform)view.transform : null;
    }

    void OnClickToggleUi()
    {
        if (!switcher)
        {
            switcher = FindAnyObjectByType<UiModeSwitcher>(FindObjectsInactive.Include);
            if (!switcher) { Debug.LogWarning("[Title] UiModeSwitcher not found"); return; }
        }
        switcher.ToggleMode();
        UpdateToggleUiIcon();
    }

    void UpdateToggleUiIcon()
    {
        if (!view) return;

        // 아이콘 이미지를 가져오되, 지정이 없으면 버튼의 기본 Image 사용
        Image icon = view.btnToggleUi.image;

        if (!icon) return;

        // 현재 모드가 VR이면 “PC로 전환” 아이콘을 보여주고, 반대면 “VR로 전환” 아이콘
        bool isVr = switcher && switcher.IsVrMode;
        Sprite target = isVr ? view.spritePcIcon : view.spriteVrIcon;

        if (target != null)
            icon.sprite = target;
        else
            Debug.LogWarning("[Title] Toggle UI icon sprite가 비어있습니다.");
    }

}
