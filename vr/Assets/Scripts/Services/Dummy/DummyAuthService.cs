using System.Collections;
using System.Collections.Generic;
using System.Threading.Tasks;
using UnityEngine;

namespace App.Auth
{
    /// <summary>MVP용 인메모리 더미 인증 구현. 실제 백엔드 연동 전까지 임시 사용.</summary>

    public class DummyAuthService : IAuthService
    {
        const string KEY_TOKEN = "auth.accessToken";
        readonly Dictionary<string, string> _users = new(); // id->pw

        public Task<LoginResult> RegisterAsync(string id, string pw)
        {
            if (string.IsNullOrWhiteSpace(id) || string.IsNullOrWhiteSpace(pw))
                return Task.FromResult(new LoginResult { ok = false, message = "ID/비밀번호를 입력하세요" });
            if (_users.ContainsKey(id))
                return Task.FromResult(new LoginResult { ok = false, message = "이미 존재하는 ID" });

            _users[id] = pw;
            return Task.FromResult(new LoginResult { ok = true, message = "가입 완료" });
        }

        public Task<LoginResult> LoginAsync(string id, string pw)
        {
            if (!_users.TryGetValue(id, out var saved) || saved != pw)
                return Task.FromResult(new LoginResult { ok = false, message = "ID 또는 비밀번호가 올바르지 않습니다" });

            var token = "dummy_access_token"; // 추후 Spring 연동 시 교체
            PlayerPrefs.SetString(KEY_TOKEN, token);
            return Task.FromResult(new LoginResult { ok = true, accessToken = token, message = "로그인 성공" });
        }

        public bool HasAccessToken() => PlayerPrefs.HasKey(KEY_TOKEN);
        public void ClearToken() => PlayerPrefs.DeleteKey(KEY_TOKEN);
    }
}
