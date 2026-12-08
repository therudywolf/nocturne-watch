// SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
// Required Notice: Copyright (c) 2026 Rudy Wolf (https://github.com/therudywolf)
package com.therudywolf.nocturne.pusher

import android.content.Context
import android.content.pm.PackageManager
import java.io.File
import java.security.MessageDigest
import java.time.Instant
import java.time.ZoneId
import java.time.format.DateTimeFormatter

/** APK циферблата на диске и его токен валидации Watch Face Push. */
class FaceApk(
    val file: File,
    val token: String,
    val packageName: String,
    val versionCode: Long,
    /** SHA-256 сертификатов подписи. */
    val signers: Set<String>,
) {
    companion object {
        /** Пакет циферблата: <пакет приложения>.watchfacepush.<имя> — правило Watch Face Push. */
        const val PACKAGE = "com.therudywolf.nocturne.pusher.watchfacepush.cyber"

        /** Пакет, версия и подписи из файла APK; null — это не APK. */
        fun read(context: Context, file: File, token: String): FaceApk? {
            val flags = PackageManager.PackageInfoFlags.of(PackageManager.GET_SIGNING_CERTIFICATES.toLong())
            val info = context.packageManager.getPackageArchiveInfo(file.path, flags) ?: return null
            val signers = info.signingInfo?.apkContentsSigners.orEmpty()
                .map { sha256(it.toByteArray()) }
                .toSet()
            return FaceApk(file, token, info.packageName, info.longVersionCode, signers)
        }

        /**
         * Циферблат из комплекта: assets/default_watchface.apk и его токен — их
         * кладёт туда сборка (:pusher:validateWatchFace). Копия в кэше нужна,
         * чтобы отдать службе дескриптор файла и прочитать версию.
         */
        fun bundled(context: Context): FaceApk {
            val file = File(context.cacheDir, "bundled.apk")
            context.assets.open("default_watchface.apk").use { input ->
                file.outputStream().use { input.copyTo(it) }
            }
            val token = context.assets.open("default_watchface_token.txt")
                .bufferedReader().use { it.readText().trim() }
            return read(context, file, token) ?: error("bundled watch face APK is unreadable")
        }
    }
}

fun sha256(bytes: ByteArray): String =
    MessageDigest.getInstance("SHA-256").digest(bytes).joinToString("") { "%02x".format(it) }

private val labelFormat = DateTimeFormatter.ofPattern("dd.MM.yy HH:mm").withZone(ZoneId.systemDefault())

/**
 * versionCode циферблата — минуты с 01.01.2026 до последней правки его
 * исходников (pusher/face/build.gradle.kts), поэтому показываем дату сборки.
 */
fun buildLabel(versionCode: Long): String =
    if (versionCode in 1..60_000_000) {
        labelFormat.format(Instant.ofEpochSecond(1_767_225_600L + versionCode * 60))
    } else {
        "v$versionCode"
    }
