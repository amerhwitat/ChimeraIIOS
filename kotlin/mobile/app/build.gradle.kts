plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
}

android {
    namespace = "com.amerhwitat.chimera.mobile"
    compileSdk = 36
    defaultConfig {
        applicationId = "com.amerhwitat.chimera.mobile"
        minSdk = 26
        targetSdk = 36
        versionCode = 4
        versionName = "0.4.0"
    }
    buildTypes {
        release {
            isMinifyEnabled = false
        }
    }
}

kotlin {
    jvmToolchain(17)
}

// No third-party runtime dependencies. VoiceConnect uses the WebView's own WebRTC stack and the
// network console uses java.net, so the old androidx/webrtc-sdk dependencies were removed.
dependencies {
}
