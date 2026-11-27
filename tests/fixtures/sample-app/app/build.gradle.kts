plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
}
android {
    namespace = "com.example.plately"
    compileSdk = 36
    defaultConfig {
        applicationId = "com.example.plately"
        minSdk = 26
        targetSdk = 36
        versionCode = 3
        versionName = "1.2.0"
    }
}
dependencies {
    implementation("androidx.compose.material3:material3:1.3.0")
    implementation("androidx.room:room-runtime:2.6.1")
    implementation("com.android.billingclient:billing-ktx:7.0.0")
    implementation("com.google.firebase:firebase-analytics:22.1.0")
}
