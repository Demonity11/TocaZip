import org.jetbrains.kotlin.gradle.dsl.JvmTarget

plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
    id("org.jetbrains.kotlin.plugin.compose")
}

// Version comes from the release tag (TOCAZIP_VERSION=1.2.3) or defaults to the one below.
val versaoApp: String = System.getenv("TOCAZIP_VERSION")?.removePrefix("v")?.takeIf { it.isNotBlank() } ?: "1.0.0"
val codigoVersao: Int = versaoApp.split(".", "-").take(3).mapNotNull { it.toIntOrNull() }
    .let { p -> (p.getOrElse(0) { 0 } * 10000) + (p.getOrElse(1) { 0 } * 100) + p.getOrElse(2) { 0 } }
    .coerceAtLeast(1)

// Release signing key: provided by CI secrets (see README > Building). Without it,
// builds are signed with the local debug key (fine for testing, not for releases).
val chave: String? = System.getenv("TOCAZIP_KEYSTORE")?.takeIf { file(it).exists() }

android {
    namespace = "com.tocazip.app"
    compileSdk = 35

    defaultConfig {
        applicationId = "com.tocazip.app"
        minSdk = 24
        targetSdk = 35
        versionCode = codigoVersao
        versionName = versaoApp
    }

    // The same key must sign every release, so new versions install over old ones.
    signingConfigs {
        if (chave != null) {
            create("release") {
                storeFile = file(chave)
                storePassword = System.getenv("TOCAZIP_KEYSTORE_PASSWORD")
                keyAlias = System.getenv("TOCAZIP_KEY_ALIAS")
                keyPassword = System.getenv("TOCAZIP_KEY_PASSWORD")
            }
        }
    }

    buildTypes {
        release {
            isMinifyEnabled = false // the yt-dlp library uses reflection: do not shrink
            signingConfig = if (chave != null) signingConfigs.getByName("release") else signingConfigs.getByName("debug")
        }
    }

    // Um .apk por tipo de processador (menores) + um universal (serve em qualquer um)
    splits {
        abi {
            isEnable = true
            reset()
            include("arm64-v8a", "armeabi-v7a", "x86_64")
            isUniversalApk = true
        }
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }

    buildFeatures {
        compose = true
    }

    // Exigido pela youtubedl-android: as bibliotecas nativas (Python, ffmpeg,
    // QuickJS) precisam ser extraídas para poderem ser executadas.
    packaging {
        jniLibs {
            useLegacyPackaging = true
        }
        resources {
            excludes += setOf(
                "META-INF/DEPENDENCIES", "META-INF/LICENSE", "META-INF/LICENSE.txt", "META-INF/LICENSE.md",
                "META-INF/NOTICE", "META-INF/NOTICE.txt", "META-INF/NOTICE.md", "/META-INF/{AL2.0,LGPL2.1}",
            )
        }
    }

    // Avisos do lint não devem impedir a geração do .apk
    lint {
        abortOnError = false
        checkReleaseBuilds = false
    }
}

kotlin {
    compilerOptions {
        jvmTarget.set(JvmTarget.JVM_17)
    }
}

dependencies {
    // yt-dlp + Python + QuickJS e ffmpeg empacotados para Android
    val youtubedl = "0.18.1"
    implementation("io.github.junkfood02.youtubedl-android:library:$youtubedl")
    implementation("io.github.junkfood02.youtubedl-android:ffmpeg:$youtubedl")

    implementation(platform("androidx.compose:compose-bom:2024.12.01"))
    implementation("androidx.compose.ui:ui")
    implementation("androidx.compose.foundation:foundation")
    implementation("androidx.compose.material3:material3")
    implementation("androidx.compose.material:material-icons-core")

    implementation("androidx.core:core-ktx:1.15.0")
    implementation("androidx.activity:activity-compose:1.9.3")
    implementation("androidx.lifecycle:lifecycle-viewmodel-compose:2.8.7")
    implementation("androidx.lifecycle:lifecycle-runtime-compose:2.8.7")
    implementation("androidx.documentfile:documentfile:1.0.1")
    implementation("org.jetbrains.kotlinx:kotlinx-coroutines-android:1.9.0")

    testImplementation("junit:junit:4.13.2")
}
