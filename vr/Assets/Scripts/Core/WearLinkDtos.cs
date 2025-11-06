namespace App.Core
{
    public enum WearLinkState { Disconnected, Pending, Linked }

    [System.Serializable]
    public class WearLinkStatus
    {
        public WearLinkState state;
        public string installationId;   // 워치 앱 고유번호(선택 표시)
        public string serial;           // 시리얼(선택 표시)
        public int ttlSeconds;          // 대기 상태 남은 TTL(초) - 더미에선 0 또는 600 등
    }

    [System.Serializable]
    public class WearLinkRegisterRequest
    {
        public string serial;
        public string installationId;
    }
}