package com.example.mindstagewatch.fcm

import android.content.Context
import android.content.Intent
import android.provider.Settings
import android.util.Log
import androidx.core.content.ContextCompat
import com.example.mindstagewatch.hr.HrCaptureService
import com.example.mindstagewatch.net.Api
import com.example.mindstagewatch.net.TokenCommitRequest
import com.google.firebase.messaging.FirebaseMessagingService
import com.google.firebase.messaging.RemoteMessage
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch

class MyFirebaseMessagingService : FirebaseMessagingService() {

    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.IO)

    override fun onNewToken(token: String) {
        Log.d(TAG, "FCM new token: $token")
        // 토큰 로컬 저장
        getPrefs().edit().putString(KEY_FCM_TOKEN, token).apply()

        // 서버 전송: UUID와 함께 커밋
        scope.launch {
            try {
                val req = TokenCommitRequest(uuid = deviceUuid(), token = token)
                // HMAC 부트스트랩: uuidProvider를 등록 (초기 호출에도 헤더에 uuid 전달 가능)
                Api.setUuidProvider { deviceUuid() }
                Api.setDeviceSecretProvider { getPrefs().getString(KEY_DEVICE_SECRET, null) }

                val res = Api.galaxy.commitFcmToken(req)
                if (res.success) {
                    val secret = res.data?.deviceSecret
                    if (!secret.isNullOrBlank()) {
                        getPrefs().edit().putString(KEY_DEVICE_SECRET, secret).apply()
                        // 이후 요청부터 인터셉터가 자동으로 HMAC 헤더 부착
                        Api.setDeviceSecretProvider { secret }
                        Log.d(TAG, "Device secret stored for HMAC")
                    }
                    Log.d(TAG, "FCM token committed to server")
                } else {
                    Log.w(TAG, "FCM token commit failed: ${res.message}")
                }
            } catch (e: Exception) {
                Log.e(TAG, "Failed to commit FCM token to server", e)
            }
        }
    }

    override fun onMessageReceived(remoteMessage: RemoteMessage) {
        Log.d(TAG, "FCM message received: data=${remoteMessage.data}")
        val action = remoteMessage.data["action"] ?: return

        when (action) {
            ACTION_REQUEST_HEALTH_DATA -> {
                val interviewId = remoteMessage.data["interviewId"]?.toLongOrNull()
                val durationSec = remoteMessage.data["durationSec"]?.toLongOrNull() ?: DEFAULT_DURATION_SEC

                if (interviewId == null) {
                    Log.w(TAG, "Missing or invalid interviewId in push payload")
                    return
                }

                // 측정 시작
                val startIntent = Intent(this, HrCaptureService::class.java).apply {
                    this.action = HrCaptureService.ACTION_START
                    putExtra("interviewId", interviewId)
                    putExtra("deviceUuid", deviceUuid())
                }
                ContextCompat.startForegroundService(this, startIntent)
                Log.d(TAG, "Started HR capture via push. interviewId=$interviewId, duration=$durationSec s")

                // duration 후 자동 종료/전송
                scope.launch {
                    delay(durationSec * 1000L)
                    val stopIntent = Intent(this@MyFirebaseMessagingService, HrCaptureService::class.java).apply {
                        this.action = HrCaptureService.ACTION_STOP_AND_POST
                    }
                    startService(stopIntent)
                    Log.d(TAG, "Requested HR capture stop via push after $durationSec s")
                }
            }
            else -> {
                Log.d(TAG, "Unknown action: $action")
            }
        }
    }

    private fun getPrefs() =
        getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)

    private fun deviceUuid(): String =
        Settings.Secure.getString(contentResolver, Settings.Secure.ANDROID_ID) ?: "unknown"

    companion object {
        private const val TAG = "MyFcmService"
        private const val PREFS_NAME = "mindstage_watch"
        private const val KEY_FCM_TOKEN = "fcm_token"
        private const val KEY_DEVICE_SECRET = "device_secret"

        const val ACTION_REQUEST_HEALTH_DATA = "request_health_data"
        private const val DEFAULT_DURATION_SEC = 20 * 60L // 20분
    }
}


