plugins {
    id("com.android.application")
    id("com.chaquo.python")
}

android {
    namespace = "io.github.mattlalumiere.waveod"
    compileSdk = 36

    defaultConfig {
        applicationId = "io.github.mattlalumiere.waveod"
        minSdk = 24
        targetSdk = 36
        versionCode = 1
        versionName = "0.0.1-trial"
        ndk {
            // arm64 for phones, x86_64 for emulators on Intel computers
            abiFilters += listOf("arm64-v8a", "x86_64")
        }
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
}

chaquopy {
    defaultConfig {
        version = "3.15"
    }
    sourceSets {
        getByName("main") {
            // Studio's core straight from the repository: there is no copy to fall out of step.
            // include and exclude apply to every source folder here, src/main/python among them.
            srcDir("../../studio")
            include("waveod_studio/**", "trial.py")
            exclude("**/__pycache__/**", "waveod_studio/web/**")
        }
    }
}
