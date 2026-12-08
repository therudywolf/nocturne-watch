// SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
// Required Notice: Copyright (c) 2026 Rudy Wolf (https://github.com/therudywolf)
// NOCTURNE // CYBER для Watch Face Push.
//
// Это тот же циферблат, что и :watchface, — те же манифест и ресурсы
// (watchface/src/main), отличается только пакет: Watch Face Push принимает
// циферблаты с пакетом <пакет приложения>.watchfacepush.<имя>.
// Отсюда APK забирает :pusher — проверяет валидатором и кладёт в ассеты.
import com.android.build.api.artifact.SingleArtifact

plugins {
    id("com.android.application")
}

// Пакет приложения-установщика (:pusher). Токен валидации привязан к нему.
val pusherPackage = "com.therudywolf.nocturne.pusher"
val facePackage = "$pusherPackage.watchfacepush.cyber"

// versionCode растёт сам: минуты с 01.01.2026 до самой свежей правки
// исходников циферблата. Пересобрал ресурсы — на часах это обновление,
// ничего не изменилось — версия та же, и APK не пересобирается.
// Явное значение: -Pnocturne.versionCode=<число> (не меньше 1). Из поиска правок
// исключены служебные файлы (.DS_Store, Thumbs.db, desktop.ini, любые «.файлы»),
// время в будущем (сбой часов) заменяется текущим, результат не ниже 1.
// Версия должна быть не ниже той, что уже стоит на часах, иначе это «откат».
val faceSources = rootProject.file("watchface/src/main")
val ignoredNames = setOf("thumbs.db", "desktop.ini")
val newestEdit = faceSources.walkTopDown()
    .filter { it.isFile && !it.name.startsWith(".") && it.name.lowercase() !in ignoredNames }
    .maxOfOrNull { it.lastModified() } ?: 0L
val faceVersion: Int = (findProperty("nocturne.versionCode") as String?)?.trim()?.let {
    requireNotNull(it.toIntOrNull()?.takeIf { v -> v >= 1 }) { "nocturne.versionCode: нужно целое число от 1" }
} ?: ((minOf(newestEdit, System.currentTimeMillis()) - 1_767_225_600_000L) / 60_000L) // 2026-01-01T00:00Z
    .coerceIn(1L, Int.MAX_VALUE.toLong()).toInt()

android {
    enableKotlin = false
    namespace = facePackage
    compileSdk = 36

    defaultConfig {
        applicationId = facePackage
        minSdk = 36
        targetSdk = 36
        versionCode = faceVersion
        versionName = "push-$faceVersion"
    }

    sourceSets.getByName("main") {
        manifest.srcFile(rootProject.file("watchface/src/main/AndroidManifest.xml"))
        res.directories.clear()
        res.directories.add(rootProject.file("watchface/src/main/res").path)
    }

    buildTypes {
        release {
            // R8 выбрасывает сгенерированный R-класс: в пакете не остаётся dex
            isMinifyEnabled = true
            // ресурсы нужны только из watchface.xml — шринкер счёл бы их мусором
            isShrinkResources = false
            // подпись — в корневом build.gradle.kts: отладочный ключ или свой (nocturne.keystore)
            // без хеша git-коммита в META-INF: те же ресурсы — тот же APK и токен
            vcsInfo.include = false
        }
    }
}

// Готовый release-APK (+ output-metadata.json с versionCode) — наружу,
// для :pusher (configuration "pushApk").
val pushApk by configurations.creating {
    isCanBeConsumed = true
    isCanBeResolved = false
}

androidComponents {
    // для Push нужен только release (без dex); debug-вариант не собираем
    beforeVariants(selector().withBuildType("debug")) { it.enable = false }
    onVariants(selector().withBuildType("release")) { variant ->
        val export = tasks.register<Sync>("exportPushApk") {
            from(variant.artifacts.get(SingleArtifact.APK)) {
                include("*.apk", "output-metadata.json")
                rename(".*\\.apk", "nocturne.apk")
            }
            into(layout.buildDirectory.dir("pushApk"))
        }
        artifacts.add(pushApk.name, layout.buildDirectory.dir("pushApk")) {
            builtBy(export)
        }
    }
}
