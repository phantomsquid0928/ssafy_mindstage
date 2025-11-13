package com.example.mindstagewatch.net

import com.example.mindstagewatch.BuildConfig
import com.squareup.moshi.Moshi
import com.squareup.moshi.kotlin.reflect.KotlinJsonAdapterFactory
import okhttp3.Interceptor
import okhttp3.OkHttpClient
import okhttp3.logging.HttpLoggingInterceptor
import retrofit2.Retrofit
import retrofit2.converter.moshi.MoshiConverterFactory
import java.util.concurrent.TimeUnit

// --- DTOs ---
data class RegisterRequest(
    val uuid: String,
    val modelName: String
)

data class GalaxyData(
    val galaxyWatchId: Long?,
    val modelName: String?
)

data class RegisterResponse(
    val success: Boolean,
    val message: String?,
    val code: Int?,
    val data: GalaxyData?
)

data class HeartbeatPoint(
    val bpm: Int,
    val measuredAt: String
)

data class HeartbeatBatchRequest(
    val interviewId: Long,
    val deviceUuid: String,
    val dataPoints: List<HeartbeatPoint>
)

data class ApiResult(
    val success: Boolean,
    val message: String?,
    val code: Int?,
    val data: Any?
)

data class TokenCommitRequest(
    val uuid: String,
    val token: String
)

object Api {
    private const val DEFAULT_BASE_URL = "https://mindstage.duckdns.org/"

    @Volatile private var baseUrl: String = DEFAULT_BASE_URL
    fun setBaseUrl(url: String) {
        baseUrl = if (url.endsWith("/")) url else "$url/"
    }

    @Volatile private var tokenProvider: () -> String? = { null }
    fun setTokenProvider(p: () -> String?) { tokenProvider = p }
    fun setStaticToken(token: String) { tokenProvider = { token } }

    private val authInterceptor = Interceptor { chain ->
        val rb = chain.request().newBuilder()
        val t = tokenProvider()
        if (!t.isNullOrBlank()) rb.addHeader("Authorization", "Bearer $t")
        chain.proceed(rb.build())
    }

    private val logging = HttpLoggingInterceptor().apply {
        level = if (BuildConfig.DEBUG)
            HttpLoggingInterceptor.Level.BODY
        else
            HttpLoggingInterceptor.Level.NONE
    }

    private val client: OkHttpClient by lazy {
        OkHttpClient.Builder()
            .addInterceptor(authInterceptor)
            .addInterceptor(logging)
            .connectTimeout(15, TimeUnit.SECONDS)
            .readTimeout(30, TimeUnit.SECONDS)
            .build()
    }

    // Moshi가 코틀린을 인식하도록 KotlinJsonAdapterFactory 추가
    private val moshi: Moshi by lazy {
        Moshi.Builder()
            .add(KotlinJsonAdapterFactory())
            .build()
    }

    private val retrofit: Retrofit by lazy {
        Retrofit.Builder()
            .baseUrl(baseUrl)
            .client(client)
            .addConverterFactory(MoshiConverterFactory.create(moshi)) // 수정된 Moshi 객체 사용
            .build()
    }

    val galaxy: GalaxyWatchApi by lazy { retrofit.create(GalaxyWatchApi::class.java) }
}
