using App.Auth;

namespace App.Infra
{
    /// <summary>MVP 단계용 서비스 로케이터. 전역에서 Auth 등 공용 서비스를 접근하게 해주는 허브.</summary>

    public static class Services
    {
        public static IAuthService Auth { get; set; }
    }
}
