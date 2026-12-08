// SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
// Required Notice: Copyright (c) 2026 Rudy Wolf (https://github.com/therudywolf)
import com.android.build.api.dsl.ApplicationExtension
import java.util.Properties

plugins {
    id("com.android.application") version "9.0.1" apply false
}

// Подпись release-пакетов: приложение Nocturne Push и оба варианта циферблата.
//
// По умолчанию — отладочный ключ этого ПК (~/.android/debug.keystore): личная сборка,
// обновления ставятся поверх. Подпись — якорь доверия: приложение на часах принимает
// обновление циферблата, только если оно подписано тем же ключом, что и оно само
// (MainActivity.checkOwn). Потерял ключ — обновить нельзя, только переустановить
// приложение, а с ним сбросятся настройки циферблата. Держи копию ключа.
//
// Свой ключ задаётся в local.properties (не в git), свойствах Gradle (-P…) или
// переменных окружения NOCTURNE_KEYSTORE, NOCTURNE_KEY_ALIAS,
// NOCTURNE_KEYSTORE_PASSWORD, NOCTURNE_KEY_PASSWORD:
//   nocturne.keystore=C:/keys/nocturne.jks     (или путь от корня проекта)
//   nocturne.keyAlias=nocturne
//   nocturne.keystorePassword=…
//   nocturne.keyPassword=…                     (нет — тот же, что у хранилища)
// Смена ключа — это переустановка приложения на часах: см. docs/watch-face-push.md.
val signingProps = Properties().apply {
    rootProject.file("local.properties").takeIf { it.isFile }?.reader(Charsets.UTF_8)?.use { load(it) }
}

fun signingSetting(name: String, env: String): String =
    ((findProperty(name) as String?) ?: System.getenv(env) ?: signingProps.getProperty(name) ?: "").trim()

val ownKeystore = signingSetting("nocturne.keystore", "NOCTURNE_KEYSTORE")

// Личная сборка без своего ключа: предупреждаем один раз, если собирается release-пакет.
if (ownKeystore.isEmpty() && gradle.startParameter.taskNames.any {
        it.contains("release", ignoreCase = true) || it.contains("assemble", ignoreCase = true) ||
            it.contains("bundle", ignoreCase = true)
    }
) {
    logger.warn(
        "NOCTURNE: nocturne.keystore is not set - this build is signed with the local debug key. " +
            "It is for personal use only and must not be published.",
    )
}

subprojects {
    plugins.withId("com.android.application") {
        extensions.configure<ApplicationExtension> {
            if (ownKeystore.isNotEmpty()) {
                val store = rootProject.file(ownKeystore)
                val storePass = signingSetting("nocturne.keystorePassword", "NOCTURNE_KEYSTORE_PASSWORD")
                val alias = signingSetting("nocturne.keyAlias", "NOCTURNE_KEY_ALIAS")
                // молча подписать отладочным ключом нельзя: часы такой пакет не примут
                require(store.isFile) { "nocturne.keystore: нет файла $store" }
                require(storePass.isNotEmpty() && alias.isNotEmpty()) {
                    "Для nocturne.keystore нужны nocturne.keyAlias и nocturne.keystorePassword"
                }
                signingConfigs.create("own") {
                    storeFile = store
                    storePassword = storePass
                    keyAlias = alias
                    keyPassword = signingSetting("nocturne.keyPassword", "NOCTURNE_KEY_PASSWORD").ifEmpty { storePass }
                }
            }
            buildTypes.named("release") {
                signingConfig = signingConfigs.getByName(if (ownKeystore.isNotEmpty()) "own" else "debug")
            }
        }
    }
}
