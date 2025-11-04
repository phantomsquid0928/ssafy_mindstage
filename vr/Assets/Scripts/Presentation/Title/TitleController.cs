using App.Infra;
using System.Collections;
using System.Collections.Generic;
using System.Threading.Tasks;
using UnityEngine;

/// <summary>타이틀 화면 제어. 로그인 팝업 표시/검증 후 메인으로 전환(로그인 필수 게이트).</summary>

public class TitleController : MonoBehaviour
{
    [SerializeField] private TitlePanelRefs view;
    [SerializeField] private UiModeSwitcher switcher;

    private bool _bound;

    enum Panel { Title, Login, Register }

    void Awake()
    {
        if (!view)
            view = FindAnyObjectByType<TitlePanelRefs>(FindObjectsInactive.Include);
        if (!switcher)
            switcher = FindAnyObjectByType<UiModeSwitcher>(FindObjectsInactive.Include);

        if (!view) Debug.LogError("[Title] TitlePanelRefs가 없습니다.");
    }

    void OnEnable() => Bind();
    void OnDisable() => Unbind();

    void Bind()
    {
        if (_bound || !view) return;

        // 타이틀 버튼
        if (view.btnStart) view.btnStart.onClick.AddListener(() => Show(Panel.Login));
        if (view.btnQuit) view.btnQuit.onClick.AddListener(
            () =>
            {
                Application.Quit();
#if UNITY_EDITOR
                UnityEditor.EditorApplication.isPlaying = false;
#endif
            }
        ); 

        // 로그인 패널
        if (view.loginView)
        {
            view.loginView.SetError("");
            if (view.loginView.btnLogin) view.loginView.btnLogin.onClick.AddListener(() => _ = DoLoginAsync());
            if (view.loginView.btnRegister) view.loginView.btnRegister.onClick.AddListener(() => Show(Panel.Register)); // “회원가입”으로 이동
            if (view.loginView.btnCancel) view.loginView.btnCancel.onClick.AddListener(() => Show(Panel.Title));     // ← 타이틀로
        }

        // 회원가입 패널
        if (view.registerView)
        {
            view.registerView.SetError("");
            if (view.registerView.btnSubmit) view.registerView.btnSubmit.onClick.AddListener(() => _ = DoRegisterAsync());
            if (view.registerView.btnBack) view.registerView.btnBack.onClick.AddListener(() => Show(Panel.Login));
            if (view.registerView.btnToLogin) view.registerView.btnToLogin.onClick.AddListener(() => Show(Panel.Login));
            if (view.registerView.btnReset) view.registerView.btnReset.onClick.AddListener(() => view.registerView.ResetFields());
            // 중복확인은 서비스 준비되면 연결하세요.
        }

        // UI 전환 버튼
        if (view.btnToggleUi) view.btnToggleUi.onClick.AddListener(OnClickToggleUi);
        if (switcher) switcher.ModeChanged += OnUiModeChanged;

        // 초기 패널은 타이틀
        Show(Panel.Title);

        // 시작 시에도 올바른 아이콘이 보이도록 즉시 갱신
        UpdateToggleUiIcon();

        _bound = true;
    }

    void Unbind()
    {
        if (!_bound || !view) return;

        if (view.btnStart) view.btnStart.onClick.RemoveAllListeners();
        if (view.btnQuit) view.btnQuit.onClick.RemoveAllListeners();

        if (view.loginView)
        {
            if (view.loginView.btnLogin) view.loginView.btnLogin.onClick.RemoveAllListeners();
            if (view.loginView.btnRegister) view.loginView.btnRegister.onClick.RemoveAllListeners();
            if (view.loginView.btnCancel) view.loginView.btnCancel.onClick.RemoveAllListeners();
        }

        if (view.registerView)
        {
            if (view.registerView.btnSubmit) view.registerView.btnSubmit.onClick.RemoveAllListeners();
            if (view.registerView.btnBack) view.registerView.btnBack.onClick.RemoveAllListeners();
            if (view.registerView.btnToLogin) view.registerView.btnToLogin.onClick.RemoveAllListeners();
            if (view.registerView.btnReset) view.registerView.btnReset.onClick.RemoveAllListeners();
        }

        if (view.btnToggleUi) view.btnToggleUi.onClick.RemoveAllListeners();
        if (switcher) switcher.ModeChanged -= OnUiModeChanged;

        _bound = false;
    }

    // 패널 전환
    void Show(Panel p)
    {
        if (!view) return;

        if (view.panelTitle) view.panelTitle.SetActive(p == Panel.Title);
        if (view.panelLogin) view.panelLogin.SetActive(p == Panel.Login);
        if (view.panelRegister) view.panelRegister.SetActive(p == Panel.Register);

        // 포커스/메시지 초기화
        if (p == Panel.Login && view.loginView)
        {
            view.loginView.SetError("");
            view.loginView.FocusIdNextFrame();
        }
        else if (p == Panel.Register && view.registerView)
        {
            view.registerView.SetError("");
            view.registerView.FocusEmailNextFrame();
        }
    }

    // 인증
    async Task DoLoginAsync()
    {
        if (view?.loginView == null) return;

        var id = view.loginView.Id;
        var pw = view.loginView.Pw;

        var res = await Services.Auth.LoginAsync(id, pw);
        if (!res.ok) { view.loginView.SetError(res.message); return; }

        await SceneLoader.LoadSingleAsync(SceneIds.MainMenu);
    }

    async Task DoRegisterAsync()
    {
        if (view?.registerView == null) return;

        // 간단한 클라이언트 검증
        if (view.registerView.Password != view.registerView.PasswordConfirm)
        {
            view.registerView.SetError("비밀번호 확인이 일치하지 않습니다.");
            return;
        }
        if (string.IsNullOrWhiteSpace(view.registerView.Email))
        {
            view.registerView.SetError("이메일을 입력하세요.");
            return;
        }

        var res = await Services.Auth.RegisterAsync(view.registerView.Email, view.registerView.Password);
        if (!res.ok) { view.registerView.SetError(res.message); return; }

        // 가입 성공 → 로그인 화면으로
        Show(Panel.Login);
        if (view.loginView) { view.loginView.SetError(""); view.loginView.idInput.text = view.registerView.Email; }
    }

    // =============== UI 모드 전환 버튼/아이콘 ===============
    void OnClickToggleUi()
    {
        if (!switcher)
            switcher = FindAnyObjectByType<UiModeSwitcher>(FindObjectsInactive.Include);

        if (!switcher) { Debug.LogWarning("[Title] UiModeSwitcher not found"); return; }

        switcher.ToggleMode();   // 내부에서 ApplyMode + 상태 고정
        UpdateToggleUiIcon();
    }

    void OnUiModeChanged(bool _) => UpdateToggleUiIcon();

    void UpdateToggleUiIcon()
    {
        if (!view || !view.btnToggleUi) return;
        var icon = view.btnToggleUi.image;
        if (!icon) return;

        bool isVr = switcher && switcher.IsVrMode;
        // 현재 모드가 VR이면 “PC로 전환” 아이콘을 보여주고, 반대면 “VR로 전환”
        icon.sprite = isVr ? view.spritePcIcon : view.spriteVrIcon;
    }
}
