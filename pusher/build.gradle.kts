// SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
// Required Notice: Copyright (c) 2026 Rudy Wolf (https://github.com/therudywolf)
// NOCTURNE // PUSH — приложение для часов: ставит и обновляет циферблат
// NOCTURNE // CYBER через Watch Face Push (Wear OS 6), без ADB и режима
// разработчика. Работает, только пока открыто: ни служб, ни фоновых задач.
//
// Сборка (./gradlew :pusher:assembleRelease):
//   :pusher:face          — циферблат с пакетом …pusher.watchfacepush.cyber
//   validateWatchFace     — валидатор Watch Face Push из Google Maven → токен
//   wfpAssets/wfpRes      — APK и токен в ассеты и ресурсы приложения
//                           (assets/default_watchface.apk — циферблат по умолчанию)
// Комплект build/wfp/ уходит на часы по Wi-Fi (pusher/send.py) или на сервер
// (push.ps1 -Server), откуда его берёт кнопка «С сервера».
import groovy.json.JsonOutput
import groovy.json.JsonSlurper
import java.io.ByteArrayOutputStream
import java.security.MessageDigest
import java.util.Properties

plugins {
    id("com.android.application")
}

// Валидатор должен быть свежим (требование Watch Face Push).
// Версии: https://maven.google.com/web/index.html#com.google.android.wearable.watchface.validator:validator-push-cli
val validatorVersion = "1.1.0-alpha01"
val appPackage = "com.therudywolf.nocturne.pusher"

// Сервер обновлений — секретный путь, поэтому только в local.properties (не в git):
//   nocturne.pushUrl=https://updates.example.org/<секрет>/
// Пусто — кнопки «С сервера» в приложении нет.
val localProps = Properties().apply {
    rootProject.file("local.properties").takeIf { it.isFile }?.reader(Charsets.UTF_8)?.use { load(it) }
}
val serverUrl = localProps.getProperty("nocturne.pushUrl", "").trim()
if (serverUrl.isNotEmpty()) {
    // сам адрес не печатаем: это и есть секрет
    logger.warn(
        "NOCTURNE: the app APK embeds a private update URL (nocturne.pushUrl). " +
            "Never publish it or attach it to a release.",
    )
}
require(serverUrl.isEmpty() || Regex("""https://[^\s"'<>\\]+/""").matches(serverUrl)) {
    "nocturne.pushUrl в local.properties: только https://…/ (со слешем в конце)"
}

android {
    namespace = appPackage
    compileSdk = 36

    defaultConfig {
        applicationId = appPackage
        // Watch Face Push — Wear OS 6 (API 36) и новее
        minSdk = 36
        targetSdk = 36
        versionCode = 2
        versionName = "2.0.0"
        resValue("string", "server_url", serverUrl)
    }

    buildFeatures {
        resValues = true
    }

    buildTypes {
        release {
            isMinifyEnabled = true
            isShrinkResources = true
            proguardFiles(getDefaultProguardFile("proguard-android-optimize.txt"))
            // подпись — в корневом build.gradle.kts: отладочный ключ или свой (nocturne.keystore)
        }
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }

    packaging {
        resources {
            // отладка корутин и метаданные kotlin-reflect на часах не нужны
            excludes += listOf("DebugProbesKt.bin", "kotlin/**", "META-INF/*.version")
        }
    }
}

val wfpValidator by configurations.creating {
    isCanBeConsumed = false
    isCanBeResolved = true
    // CLI — самодостаточный jar: без JitPack и чужих скриптов
    isTransitive = false
}
val wfpFace by configurations.creating {
    isCanBeConsumed = false
    isCanBeResolved = true
}

dependencies {
    implementation("androidx.wear.watchfacepush:watchfacepush:1.0.0")
    implementation("org.jetbrains.kotlinx:kotlinx-coroutines-android:1.11.0")

    wfpValidator("com.google.android.wearable.watchface.validator:validator-push-cli:$validatorVersion")
    wfpFace(project(path = ":pusher:face", configuration = "pushApk"))
}

/**
 * Прогоняет APK циферблата через валидатор Watch Face Push и выдаёт комплект
 * для установки: nocturne.apk, nocturne.token (токен привязан к APK и к пакету
 * приложения) и nocturne.json (версия, SHA-256, токен — его читают часы при
 * обновлении по сети). Падает, если хоть одна проверка не пройдена.
 */
abstract class ValidateWatchFace : DefaultTask() {
    /** Каталог от :pusher:face — nocturne.apk и output-metadata.json. */
    @get:InputFiles
    @get:PathSensitive(PathSensitivity.RELATIVE)
    abstract val face: ConfigurableFileCollection

    @get:Classpath
    abstract val validator: ConfigurableFileCollection

    @get:Input
    abstract val pusherPackage: Property<String>

    @get:OutputDirectory
    abstract val outputDir: DirectoryProperty

    @get:Inject
    abstract val exec: ExecOperations

    @TaskAction
    fun validate() {
        val faceDir = face.singleFile
        val apkFile = faceDir.resolve("nocturne.apk")
        val meta = JsonSlurper().parse(faceDir.resolve("output-metadata.json")) as Map<*, *>
        val element = (meta["elements"] as List<*>).single() as Map<*, *>
        val facePackage = meta["applicationId"] as String
        val versionCode = (element["versionCode"] as Number).toLong()
        val versionName = element["versionName"] as String

        val log = ByteArrayOutputStream()
        exec.javaexec {
            classpath = validator
            mainClass.set("com.google.android.wearable.watchface.validator.cli.DwfValidation")
            args("--apk_path=${apkFile.absolutePath}", "--package_name=${pusherPackage.get()}")
            standardOutput = log
            errorOutput = log
            isIgnoreExitValue = true
        }
        val report = log.toString(Charsets.UTF_8)
        val token = Regex("""generated token:\s*(\S+)""").find(report)?.groupValues?.get(1)
        if (!report.contains("Validation is successful") || token == null) {
            throw GradleException("Watch Face Push: циферблат не прошёл валидацию\n$report")
        }
        // строки отчёта с токеном в журнал не пишем
        logger.lifecycle("Watch Face Push: валидация пройдена")

        val bytes = apkFile.readBytes()
        val sha256 = MessageDigest.getInstance("SHA-256").digest(bytes)
            .joinToString("") { "%02x".format(it) }
        val dir = outputDir.get().asFile
        dir.deleteRecursively()
        dir.mkdirs()
        apkFile.copyTo(dir.resolve("nocturne.apk"))
        dir.resolve("nocturne.token").writeText(token)
        dir.resolve("nocturne.json").writeText(
            JsonOutput.prettyPrint(
                JsonOutput.toJson(
                    linkedMapOf(
                        "package" to facePackage,
                        "versionCode" to versionCode,
                        "versionName" to versionName,
                        "apk" to "nocturne.apk",
                        "size" to bytes.size,
                        "sha256" to sha256,
                        "token" to token,
                    ),
                ),
            ) + "\n",
        )
        logger.lifecycle("Watch Face Push: $facePackage v$versionCode -> $dir")
    }
}

/** Кладёт APK и токен в ассеты: assets/default_watchface.apk — имя из спецификации. */
abstract class WfpAssets : DefaultTask() {
    @get:InputDirectory
    @get:PathSensitive(PathSensitivity.RELATIVE)
    abstract val bundle: DirectoryProperty

    @get:OutputDirectory
    abstract val outputDir: DirectoryProperty

    @TaskAction
    fun copy() {
        val src = bundle.get().asFile
        val dst = outputDir.get().asFile
        dst.deleteRecursively()
        dst.mkdirs()
        src.resolve("nocturne.apk").copyTo(dst.resolve("default_watchface.apk"))
        src.resolve("nocturne.token").copyTo(dst.resolve("default_watchface_token.txt"))
    }
}

/** Токен — строковым ресурсом для meta-data DEFAULT_WATCHFACE_VALIDATION_TOKEN. */
abstract class WfpRes : DefaultTask() {
    @get:InputDirectory
    @get:PathSensitive(PathSensitivity.RELATIVE)
    abstract val bundle: DirectoryProperty

    @get:OutputDirectory
    abstract val outputDir: DirectoryProperty

    @TaskAction
    fun write() {
        val token = bundle.get().asFile.resolve("nocturne.token").readText().trim()
        val escaped = token.replace("&", "&amp;").replace("<", "&lt;")
            .replace("\\", "\\\\").replace("'", "\\'").replace("\"", "\\\"")
        val values = outputDir.get().asFile.resolve("values")
        values.mkdirs()
        values.resolve("wfp_token.xml").writeText(
            """
            |<?xml version="1.0" encoding="utf-8"?>
            |<!-- сгенерировано задачей validateWatchFace, не править -->
            |<resources>
            |    <string name="default_wf_token" translatable="false">$escaped</string>
            |</resources>
            |""".trimMargin(),
        )
    }
}

val validateWatchFace = tasks.register<ValidateWatchFace>("validateWatchFace") {
    group = "watch face push"
    description = "Проверяет циферблат валидатором Watch Face Push и выдаёт токен (build/wfp)"
    face.from(wfpFace)
    validator.from(wfpValidator)
    pusherPackage.set(appPackage)
    outputDir.set(layout.buildDirectory.dir("wfp"))
}

androidComponents {
    onVariants { variant ->
        val name = variant.name.replaceFirstChar(Char::titlecase)
        val assets = tasks.register<WfpAssets>("wfpAssets$name") {
            bundle.set(validateWatchFace.flatMap { it.outputDir })
        }
        val res = tasks.register<WfpRes>("wfpRes$name") {
            bundle.set(validateWatchFace.flatMap { it.outputDir })
        }
        variant.sources.assets?.addGeneratedSourceDirectory(assets, WfpAssets::outputDir)
        variant.sources.res?.addGeneratedSourceDirectory(res, WfpRes::outputDir)
    }
}
