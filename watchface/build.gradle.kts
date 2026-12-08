// SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
// Required Notice: Copyright (c) 2026 Rudy Wolf (https://github.com/therudywolf)
// NOCTURNE // CYBER — циферблат Watch Face Format для Galaxy Watch8 Classic.
// Пакет без кода (hasCode=false): только watchface.xml, картинки и шрифты.
// Ресурсы генерируются: python tools/make_assets.py && python tools/gen_watchface.py
plugins {
    id("com.android.application")
}

android {
    enableKotlin = false
    namespace = "com.therudywolf.nocturne.watchface"
    compileSdk = 36

    defaultConfig {
        applicationId = "com.therudywolf.nocturne.watchface"
        // WFF v4 = Wear OS 6 (One UI 8 Watch). Wear OS 7 / One UI 9 запускает его так же.
        minSdk = 36
        targetSdk = 36
        versionCode = 2
        versionName = "2.0.0"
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
