// SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
// Required Notice: Copyright (c) 2026 Rudy Wolf (https://github.com/therudywolf)
// Required Notice: Original project: https://github.com/therudywolf/nocturne-watch
// NOCTURNE // CYBER — циферблат Watch Face Format для Galaxy Watch8 Classic.
// Пакет без кода (hasCode=false): только watchface.xml, картинки и шрифты.
// Ресурсы генерируются: python tools/make_assets.py && python tools/gen_watchface.py
plugins {
    id("com.android.application")
}

android {
    enableKotlin = false
    namespace = "com.therudywolf.nocturne.watchface"
    compileSdk = 37

    defaultConfig {
        applicationId = "com.therudywolf.nocturne.watchface"
        // WFF v5 для Wear OS 7.
        minSdk = 37
        targetSdk = 37
        versionCode = 4
        versionName = "3.0.0"
    }

    buildTypes {
        debug {
            // R8 выбрасывает сгенерированный R-класс: в пакете не остаётся dex
            isMinifyEnabled = true
        }
        release {
            isMinifyEnabled = true
            // ресурсы нужны только из watchface.xml — шринкер счёл бы их мусором
            isShrinkResources = false
            // подпись — в корневом build.gradle.kts: отладочный ключ или свой (nocturne.keystore)
        }
    }
}
