package com.example.mindstagewatch

import android.Manifest
import android.content.*
import android.content.pm.PackageManager
import android.os.Build
import android.os.Bundle
import android.os.IBinder
import android.provider.Settings
import android.util.Log
import android.widget.Button
import android.widget.EditText
import android.widget.TextView
import android.widget.Toast
import androidx.activity.ComponentActivity
import androidx.core.app.ActivityCompat
import androidx.core.content.ContextCompat
import com.example.mindstagewatch.net.Api
import com.example.mindstagewatch.net.TokenCommitRequest
import com.example.mindstagewatch.hr.HrCaptureService
import com.google.firebase.messaging.FirebaseMessaging
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch

// 1. 서비스의 콜백 인터페이스를 구현
class MainActivity : ComponentActivity(), HrCaptureService.ServiceCallback {

    private lateinit var etInterviewId: EditText
    private lateinit var btnSave: Button
    private lateinit var btnStart: Button
    private lateinit var btnStop: Button
    private lateinit var tvStatus: TextView
    private lateinit var tvBpm: TextView

    private var hrService: HrCaptureService? = null
    private var isBound = false

    // 2. 서비스 연결 상태를 관리하는 ServiceConnection 객체 정의
    private val connection = object : ServiceConnection {
        override fun onServiceConnected(className: ComponentName, service: IBinder) {
            val binder = service as HrCaptureService.LocalBinder
            hrService = binder.getService()
            hrService?.callback = this@MainActivity // 서비스에 현재 액티비티를 콜백으로 등록
            isBound = true
        }

        override fun onServiceDisconnected(arg0: ComponentName) {
            isBound = false
            hrService?.callback = null
            hrService = null
        }
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(R.layout.activity_main)

        etInterviewId = findViewById(R.id.etInterviewId)
        btnSave = findViewById(R.id.btnSave)
        btnStart = findViewById(R.id.btnStart)
        btnStop = findViewById(R.id.btnStop)
        tvStatus = findViewById(R.id.tvStatus)
        tvBpm = findViewById(R.id.tvBpm)

        // --- UUID 확인용 코드 추가 ---
        val uuid = deviceUuid()
        Log.d("MainActivity", "Device UUID: $uuid")
        toast("UUID: $uuid")
        // --------------------------

        // HMAC용 uuid/secret provider 등록
        Api.setUuidProvider { deviceUuid() }
        Api.setDeviceSecretProvider { prefs.getString("device_secret", null) }

        // 앱 시작 시 최신 FCM 토큰 커밋(토큰 변경/만료 대비)
        FirebaseMessaging.getInstance().token.addOnCompleteListener { task ->
            if (task.isSuccessful) {
                val t = task.result ?: return@addOnCompleteListener
                CoroutineScope(Dispatchers.IO).launch {
                    try {
                        Api.galaxy.commitFcmToken(TokenCommitRequest(uuid, t))
                    } catch (_: Exception) {
                    }
                }
            }
        }

        updateUi(isMeasuring = false)
        etInterviewId.setText(prefs.getString(KEY_INTERVIEW_ID, "") ?: "")

        btnSave.setOnClickListener {
            val idText = etInterviewId.text.toString().trim()
            if (idText.isEmpty()) {
                toast("Interview ID를 입력하세요.")
                return@setOnClickListener
            }
            prefs.edit().putString(KEY_INTERVIEW_ID, idText).apply()
            toast("Interview ID 저장됨: $idText")
        }

        btnStart.setOnClickListener {
            if (!ensureSensorsPermission()) return@setOnClickListener
            val idText = prefs.getString(KEY_INTERVIEW_ID, "") ?: ""
            if (idText.isBlank()) {
                toast("먼저 Interview ID를 저장하세요.")
                return@setOnClickListener
            }
            val interviewId = idText.toLongOrNull()
            if (interviewId == null) {
                toast("Interview ID는 숫자여야 합니다.")
                return@setOnClickListener
            }

            val i = Intent(this, HrCaptureService::class.java).apply {
                action = HrCaptureService.ACTION_START
                putExtra("interviewId", interviewId)
                putExtra("deviceUuid", deviceUuid())
            }
            ContextCompat.startForegroundService(this, i)
            // 서비스에 바인딩(연결)
            bindService(i, connection, Context.BIND_AUTO_CREATE)

            updateUi(isMeasuring = true)
            tvStatus.text = "[측정 시작 요청…]"
        }

        btnStop.setOnClickListener {
            // 서비스에 바인딩 해제
            if (isBound) {
                unbindService(connection)
                isBound = false
                hrService?.callback = null
            }
            val i = Intent(this, HrCaptureService::class.java).apply {
                action = HrCaptureService.ACTION_STOP_AND_POST
            }
            startService(i)
            updateUi(isMeasuring = false)
            tvStatus.text = "[측정 종료 요청…]"
        }
    }

    override fun onStart() {
        super.onStart()
        // 액티비티가 시작될 때 서비스에 연결
        bindService(Intent(this, HrCaptureService::class.java), connection, Context.BIND_AUTO_CREATE)
    }

    override fun onStop() {
        super.onStop()
        // 액티비티가 중지될 때 연결 해제
        if (isBound) {
            unbindService(connection)
            isBound = false
            hrService?.callback = null
        }
    }

    // --- 3. 서비스가 호출할 콜백 함수들 구현 ---
    override fun onBpmChanged(bpm: Int) {
        runOnUiThread {
            if (bpm >= 0) tvBpm.text = "$bpm bpm"
        }
    }

    override fun onStatusChanged(msg: String) {
        runOnUiThread {
            tvStatus.text = msg
            if (msg.contains("시작")) {
                updateUi(isMeasuring = true)
            } else if (msg.contains("오류") || msg.contains("종료")) {
                updateUi(isMeasuring = false)
            }
        }
    }

    override fun onPostDone(ok: Boolean, msg: String) {
        runOnUiThread {
            tvStatus.text = if (ok) "[전송완료] $msg" else "[전송실패] $msg"
            updateUi(isMeasuring = false)
        }
    }

    private fun updateUi(isMeasuring: Boolean) {
        btnStart.isEnabled = !isMeasuring
        btnStop.isEnabled = isMeasuring
        etInterviewId.isEnabled = !isMeasuring
        btnSave.isEnabled = !isMeasuring

        if (isMeasuring) {
            tvStatus.text = "[측정 중]"
        } else {
            tvStatus.text = "[대기]"
            tvBpm.text = "- bpm"
        }
    }

    private fun ensureSensorsPermission(): Boolean {
        val perms = mutableListOf(Manifest.permission.BODY_SENSORS)
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.P) {
            perms += Manifest.permission.FOREGROUND_SERVICE
        }
        val notGranted = perms.filter {
            ContextCompat.checkSelfPermission(this, it) != PackageManager.PERMISSION_GRANTED
        }
        if (notGranted.isNotEmpty()) {
            ActivityCompat.requestPermissions(this, notGranted.toTypedArray(), 10)
            return false
        }
        return true
    }

    private fun deviceUuid(): String {
        return Settings.Secure.getString(contentResolver, Settings.Secure.ANDROID_ID) ?: "unknown"
    }

    private fun toast(msg: String) = Toast.makeText(this, msg, Toast.LENGTH_SHORT).show()

    private val prefs by lazy {
        getSharedPreferences("mindstage_watch", Context.MODE_PRIVATE)
    }

    companion object {
        private const val KEY_INTERVIEW_ID = "interview_id"
        // Action 상수는 서비스 시작/중지용으로만 사용됨
        const val ACTION_START = "com.example.mindstagewatch.START"
        const val ACTION_STOP_AND_POST = "com.example.mindstagewatch.STOP_AND_POST"
    }
}
