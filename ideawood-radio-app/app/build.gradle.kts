plugins {
    id("com.android.application")
}

android {
    namespace = "com.ideawood.radio"
    compileSdk = 34

    defaultConfig {
        applicationId = "com.ideawood.radio"
        minSdk = 26
        targetSdk = 34
        versionCode = (System.getenv("GITHUB_RUN_NUMBER") ?: "1").toInt()
        versionName = "1.0"
    }

    // Stable signing key (from CI secrets) so every build installs as an update over the last one.
    // Without the secrets (local builds) it falls back to the default debug key.
    val ks = System.getenv("RADIO_KEYSTORE_PATH")
    signingConfigs {
        if (ks != null && file(ks).exists()) {
            create("radio") {
                storeFile = file(ks)
                storePassword = System.getenv("RADIO_KEYSTORE_PASSWORD")
                keyAlias = System.getenv("RADIO_KEY_ALIAS")
                keyPassword = System.getenv("RADIO_KEY_PASSWORD")
            }
        }
    }
    buildTypes {
        getByName("debug") {
            signingConfigs.findByName("radio")?.let { signingConfig = it }
        }
        getByName("release") {
            signingConfigs.findByName("radio")?.let { signingConfig = it }
            isMinifyEnabled = false
        }
    }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    lint {
        checkReleaseBuilds = false
        abortOnError = false
    }
}
