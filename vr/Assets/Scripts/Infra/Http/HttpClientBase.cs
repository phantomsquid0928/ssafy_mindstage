using System.Collections;
using System.Collections.Generic;
using System.Text;
using System.Threading.Tasks;
using UnityEngine;
using UnityEngine.Networking;

/// <summary>UnityWebRequest 래퍼: JSON GET/POST/PUT/DELETE + PDF 업로드 + Bearer 주입.</summary>

namespace App.Infra
{
    public static class HttpClientBase
    {
        public static string BaseUrl = "http://localhost:8080"; // TODO: 설정연동
        static string GetToken()
        {
            // MVP: PlayerPrefs 기반(추후 안전 저장소 or Services.Auth에서 직접 제공)
            return PlayerPrefs.GetString("auth.accessToken", null);
        }

        public static async Task<T> GetJson<T>(string path)
        {
            using var req = UnityWebRequest.Get(BaseUrl + path);
            var at = GetToken();

            if (!string.IsNullOrEmpty(at)) req.SetRequestHeader("Authorization", $"Bearer {at}");

            req.downloadHandler = new DownloadHandlerBuffer();
            var op = req.SendWebRequest(); while (!op.isDone) await Task.Yield();

            if (req.result != UnityWebRequest.Result.Success) throw new System.Exception(req.error);

            return JsonUtility.FromJson<Wrapper<T>>(Wrap(req.downloadHandler.text)).data;
        }

        public static async Task<T> PostJson<T>(string path, object body)
        {
            var json = JsonUtility.ToJson(body);
            using var req = new UnityWebRequest(BaseUrl + path, "POST");
            var at = GetToken();

            if (!string.IsNullOrEmpty(at)) req.SetRequestHeader("Authorization", $"Bearer {at}");

            req.SetRequestHeader("Content-Type", "application/json");
            req.uploadHandler = new UploadHandlerRaw(Encoding.UTF8.GetBytes(json));
            req.downloadHandler = new DownloadHandlerBuffer();
            var op = req.SendWebRequest(); while (!op.isDone) await Task.Yield();

            if (req.result != UnityWebRequest.Result.Success) throw new System.Exception(
    $"HTTP {(long)req.responseCode} {req.error}\n{req.downloadHandler?.text}"
);

            return JsonUtility.FromJson<Wrapper<T>>(Wrap(req.downloadHandler.text)).data;
        }

        public static async Task<T> PutJson<T>(string path, object body)
        {
            var json = JsonUtility.ToJson(body);
            using var req = new UnityWebRequest(BaseUrl + path, "PUT");
            var at = GetToken();

            if (!string.IsNullOrEmpty(at)) req.SetRequestHeader("Authorization", $"Bearer {at}");

            req.SetRequestHeader("Content-Type", "application/json");
            req.uploadHandler = new UploadHandlerRaw(Encoding.UTF8.GetBytes(json));
            req.downloadHandler = new DownloadHandlerBuffer();
            var op = req.SendWebRequest(); while (!op.isDone) await Task.Yield();

            if (req.result != UnityWebRequest.Result.Success) throw new System.Exception(req.error);

            return JsonUtility.FromJson<Wrapper<T>>(Wrap(req.downloadHandler.text)).data;
        }

        public static async Task<bool> Delete(string path)
        {
            using var req = UnityWebRequest.Delete(BaseUrl + path);
            var at = GetToken();

            if (!string.IsNullOrEmpty(at)) req.SetRequestHeader("Authorization", $"Bearer {at}");
            var op = req.SendWebRequest();

            while (!op.isDone) await Task.Yield();

            if (req.result != UnityWebRequest.Result.Success) throw new System.Exception(req.error);

            return true;
        }

        public static async Task<T> UploadPdf<T>(string path, byte[] bytes, string fileName = "jd.pdf")
        {
            var form = new WWWForm();
            form.AddBinaryData("file", bytes, fileName, "application/pdf");
            using var req = UnityWebRequest.Post(BaseUrl + path, form);
            var at = GetToken();

            if (!string.IsNullOrEmpty(at)) req.SetRequestHeader("Authorization", $"Bearer {at}");
            req.downloadHandler = new DownloadHandlerBuffer();
            var op = req.SendWebRequest();

            while (!op.isDone) await Task.Yield();

            if (req.result != UnityWebRequest.Result.Success) throw new System.Exception(req.error);

            return JsonUtility.FromJson<Wrapper<T>>(Wrap(req.downloadHandler.text)).data;
        }

        // JsonUtility 한계 보완용 래퍼 (루트 배열 대응)
        [System.Serializable] class Wrapper<T> { public T data; }
        static string Wrap(string raw)
        {
            if (raw.TrimStart().StartsWith("{")) return raw; // 이미 객체
            return "{\"data\":" + raw + "}";
        }
    }
}

