// SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
// Required Notice: Copyright (c) 2026 Rudy Wolf (https://github.com/therudywolf)
package com.therudywolf.nocturne.pusher

import android.content.Context
import java.io.File
import java.net.URL
import java.security.MessageDigest
import javax.net.ssl.HttpsURLConnection
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import org.json.JSONObject

/**
 * Обновление с сервера обновлений: по кнопке, только HTTPS — работает и
 * вне дома, через любую сеть часов. Адрес — секретный путь из local.properties
 * (nocturne.pushUrl), туда push.ps1 -Server кладёт nocturne.json и nocturne.apk.
 *
 * Целостность: TLS с проверкой сертификата системой, затем размер и SHA-256 из
 * nocturne.json, затем пакет и подпись APK (их сверяет MainActivity.checkOwn),
 * токен проверяет сама служба Watch Face Push.
 */
class ServerLink(private val context: Context, base: String) {
    private val base = URL(base)

    suspend fun offer(): Offer = withContext(Dispatchers.IO) {
        val bytes = open(URL(base, "nocturne.json")).use { c ->
            c.inputStream.use { input ->
                // манифест — крошечный JSON: больше 16 КБ не читаем и не принимаем
                val data = input.readNBytes(MAX_MANIFEST + 1)
                if (data.size > MAX_MANIFEST) throw UserError(context.getString(R.string.err_corrupt))
                data
            }
        }
        Offer(JSONObject(String(bytes, Charsets.UTF_8)))
    }

    /** Качает APK в файл и сверяет размер и SHA-256 с nocturne.json. */
    suspend fun download(offer: Offer, to: File) = withContext(Dispatchers.IO) {
        // размер из манифеста — слова сервера: до запроса проверяем, что он разумный
        if (offer.size !in 1..MAX_APK) throw UserError(context.getString(R.string.err_corrupt))
        try {
            val digest = MessageDigest.getInstance("SHA-256")
            open(URL(base, offer.apk)).use { c ->
                c.inputStream.use { input ->
                    to.outputStream().use { output ->
                        val buffer = ByteArray(64 * 1024)
                        var total = 0L
                        while (true) {
                            val n = input.read(buffer)
                            if (n < 0) break
                            total += n
                            if (total > offer.size) throw UserError(context.getString(R.string.err_corrupt))
                            digest.update(buffer, 0, n)
                            output.write(buffer, 0, n)
                        }
                    }
                }
            }
            val hex = digest.digest().joinToString("") { "%02x".format(it) }
            if (to.length() != offer.size || !hex.equals(offer.sha256, ignoreCase = true)) {
                throw UserError(context.getString(R.string.err_corrupt))
            }
        } catch (e: Throwable) {
            to.delete() // недокачанный файл не оставляем
            throw e
        }
    }

    private class Connection(val https: HttpsURLConnection) : AutoCloseable {
        val inputStream get() = https.inputStream
        override fun close() = https.disconnect()
    }

    private fun open(url: URL): Connection {
        val https = url.openConnection() as? HttpsURLConnection
            ?: throw UserError(context.getString(R.string.err_server, context.getString(R.string.err_https_only)))
        https.connectTimeout = 10_000
        https.readTimeout = 20_000
        https.useCaches = false
        https.instanceFollowRedirects = false // редирект на другой хост не нужен: ответ 30x станет ошибкой
        val code = try {
            https.responseCode
        } catch (e: Exception) {
            https.disconnect()
            throw UserError(context.getString(R.string.err_server, e.javaClass.simpleName))
        }
        if (code != 200) {
            https.disconnect()
            throw UserError(context.getString(R.string.err_server, "HTTP $code"))
        }
        return Connection(https)
    }
}

private const val MAX_MANIFEST = 16 * 1024
