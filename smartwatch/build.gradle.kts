// Top-level build file where you can add configuration options common to all sub-projects/modules.
plugins {
    alias(libs.plugins.android.application) apply false
    alias(libs.plugins.kotlin.android) apply false
    id("com.google.gms.google-services") version "4.4.2" apply false
}

dependencies {
    classpath("com.android.tools.build:gradle:7.4.0")  // 최신 Gradle 버전 사용
    classpath ("com.google.gms:google-services:4.4.2")
}
}