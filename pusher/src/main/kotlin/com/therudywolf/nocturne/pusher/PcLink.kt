// SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
// Required Notice: Copyright (c) 2026 Rudy Wolf (https://github.com/therudywolf)
package com.therudywolf.nocturne.pusher

import android.content.Context
import android.net.ConnectivityManager
import android.net.Network
import android.net.NetworkCapabilities
import android.net.NetworkRequest
import android.net.wifi.WifiManager
import android.os.SystemClock
import android.util.Log
import java.io.BufferedInputStream
import java.io.ByteArrayOutputStream
import java.io.Closeable
import java.io.EOFException
import java.io.File
import java.io.IOException
import java.io.InputStream
import java.net.DatagramPacket
import java.net.DatagramSocket
import java.net.Inet4Address
import java.net.InetSocketAddress
import java.net.ServerSocket
import java.net.Socket
import java.net.SocketAddress
import java.net.SocketTimeoutException
import java.security.MessageDigest
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.async
import kotlinx.coroutines.coroutineScope
import kotlinx.coroutines.ensureActive
import kotlinx.coroutines.isActive
import kotlinx.coroutines.withContext
import org.json.JSONObject

/** Предел размера APK: общий для приёма с ПК и загрузки с сервера. */
const val MAX_APK = 64L * 1024 * 1024

/** Ошибка с готовым текстом для экрана. */
class UserError(message: String) : Exception(message)

/** nocturne.json (сервер) или заголовок от push.ps1 (pusher/send.py): что за APK. */
class Offer(json: JSONObject) {
    val packageName: String = json.getString("package")
    val versionCode: Long = json.getLong("versionCode")
    val size: Long = json.getLong("size")
    val sha256: String = json.getString("sha256")
    val token: String = json.getString("token")
    /** Имя файла рядом с nocturne.json — только для сервера. */
    val apk: String = json.optString("apk", "nocturne.apk").also {
        require(Regex("""[\w.-]+\.apk""").matches(it)) { "bad apk name" }
    }
}

/** Принятый с ПК APK и соединение, по которому ПК ждёт итога. */
class Delivery(private val socket: Socket, val offer: Offer, val file: File) : Closeable {
    /**
     * Итог для push.ps1: «OK текст» или «ERR» (с текстом — только готовый текст
     * UserError; сообщения исключений ПК не уходят). Сеть — не из главного потока.
     */
    suspend fun reply(ok: Boolean, text: String?) = withContext(Dispatchers.IO) {
        runCatching {
            val line = (if (ok) "OK" else "ERR") + (text?.let { " " + it.replace('\n', ' ') } ?: "") + "\n"
            socket.getOutputStream().apply {
                write(line.toByteArray(Charsets.UTF_8))
                flush()
            }
        }.onFailure { Log.w("NocturnePush", "reply to the PC failed", it) }
        Unit
    }

    override fun close() = socket.close()
}

/**
 * Связь с ПК по Wi-Fi — только по нажатию «Обновить с ПК» и не дольше двух минут.
 *
 * Ведёт ПК: pusher/send.py шлёт широковещательный «NOCTURNE?» на UDP 47613,
 * часы отвечают «NOCTURNE <порт>», ПК подключается и присылает строку-заголовок
 * (JSON) и APK. Так на ПК не нужно ничего слушать и открывать в брандмауэре:
 * всё, что делает ПК, — исходящие соединения.
 */
class PcLink(private val context: Context) {
    private val cm = context.getSystemService(ConnectivityManager::class.java)
    private val wifi = context.getSystemService(WifiManager::class.java)

    /** Поднимает Wi-Fi (иначе часы ходят в сеть через телефон по Bluetooth) и отпускает после. */
    suspend fun <T> withWifi(block: suspend (Network) -> T): T {
        val ready = CompletableDeferred<Network?>()
        val callback = object : ConnectivityManager.NetworkCallback() {
            override fun onAvailable(network: Network) {
                ready.complete(network)
            }

            override fun onUnavailable() {
                ready.complete(null)
            }
        }
        val request = NetworkRequest.Builder()
            .addTransportType(NetworkCapabilities.TRANSPORT_WIFI)
            .build()
        cm.requestNetwork(request, callback, WIFI_TIMEOUT_MS)
        // без этого Wi-Fi часов может отбрасывать широковещательные пакеты
        val lock = wifi.createMulticastLock("nocturne-push").apply {
            setReferenceCounted(false)
            acquire()
        }
        try {
            val network = ready.await() ?: throw UserError(context.getString(R.string.err_no_wifi))
            return block(network)
        } finally {
            lock.release()
            cm.unregisterNetworkCallback(callback)
        }
    }

    /**
     * Ждёт, пока ПК найдёт часы и пришлёт APK: отвечает на поиск, принимает
     * соединение, сверяет размер и SHA-256. null — не дождались или отменили.
     */
    suspend fun await(
        network: Network,
        file: File,
        cancelled: () -> Boolean,
        onTick: suspend (secondsLeft: Int) -> Unit,
    ): Delivery? = withContext(Dispatchers.IO) {
        val address = cm.getLinkProperties(network)?.linkAddresses
            ?.map { it.address }?.firstOrNull { it is Inet4Address }
            ?: throw UserError(context.getString(R.string.err_no_wifi))
        ServerSocket().use { server ->
            server.reuseAddress = true
            server.bind(InetSocketAddress(address, 0))
            server.soTimeout = 200
            DatagramSocket(null as SocketAddress?).use { udp ->
                udp.reuseAddress = true
                udp.broadcast = true
                udp.bind(InetSocketAddress(DISCOVERY_PORT)) // 0.0.0.0 — иначе широковещательное не придёт
                network.bindSocket(udp)
                udp.soTimeout = 200
                Log.i(TAG, "waiting for the PC on ${address.hostAddress}:${server.localPort}")
                val start = SystemClock.elapsedRealtime()
                var lastTick = -1
                val buffer = ByteArray(64)
                var delivery: Delivery? = null
                while (delivery == null) {
                    ensureActive()
                    val elapsed = SystemClock.elapsedRealtime() - start
                    if (cancelled() || elapsed > WAIT_MS) break
                    val left = ((WAIT_MS - elapsed) / 1000).toInt()
                    if (left != lastTick) {
                        lastTick = left
                        onTick(left)
                    }
                    try {
                        val packet = DatagramPacket(buffer, buffer.size)
                        udp.receive(packet)
                        if (String(packet.data, 0, packet.length, Charsets.US_ASCII).trim() == QUERY) {
                            val reply = "NOCTURNE ${server.localPort}".toByteArray(Charsets.US_ASCII)
                            udp.send(DatagramPacket(reply, reply.size, packet.socketAddress))
                            Log.i(TAG, "answered ${packet.address.hostAddress}")
                        }
                    } catch (_: SocketTimeoutException) {
                    }
                    val socket = try {
                        server.accept()
                    } catch (_: SocketTimeoutException) {
                        null
                    } ?: continue
                    // чужая или битая отправка не прерывает ожидание: ответили, закрыли, ждём дальше
                    // (до конца окна или отмены). Локальные ошибки (нет Wi-Fi) — выше, до цикла
                    try {
                        val now = SystemClock.elapsedRealtime()
                        delivery = receiveGuarded(socket, file, now + TRANSFER_MS, start + WAIT_MS, now + HEADER_MS, cancelled)
                    } catch (e: CancellationException) {
                        socket.close()
                        throw e
                    } catch (e: Exception) {
                        Log.w(TAG, "bad delivery from ${socket.inetAddress.hostAddress}", e)
                        runCatching {
                            val text = if (e is UserError) " " + e.message.orEmpty().replace('\n', ' ') else ""
                            socket.getOutputStream().apply {
                                write("ERR$text\n".toByteArray(Charsets.UTF_8))
                                flush()
                            }
                        }
                        runCatching { socket.close() }
                    }
                }
                delivery
            }
        }
    }

    /**
     * receive() в дочерней корутине: при отмене (выход из приложения) await()
     * срывается сразу, сокет закрывается, и блокирующее чтение само выходит.
     */
    private suspend fun receiveGuarded(
        socket: Socket,
        file: File,
        transferEnd: Long,
        waitEnd: Long,
        headerEnd: Long,
        cancelled: () -> Boolean,
    ): Delivery = coroutineScope {
        val rx = async(Dispatchers.IO) {
            runCatching {
                val stop = { cancelled() || !isActive }
                receive(socket, file, Guard(minOf(headerEnd, waitEnd), stop), Guard(minOf(transferEnd, waitEnd), stop))
            }
        }
        try {
            rx.await().getOrThrow()
        } catch (e: CancellationException) {
            runCatching { socket.close() }
            throw e
        }
    }

    /** Общий срок и отмена: проверяются перед каждым чтением из сокета. */
    private class Guard(private val deadline: Long, private val stop: () -> Boolean) {
        fun check() {
            if (stop() || SystemClock.elapsedRealtime() > deadline) throw IOException("transfer stopped")
        }

        /** Чтение с короткими тайм-аутами сокета: между ними — проверка срока и отмены. */
        inline fun <T> read(op: () -> T): T {
            while (true) {
                check()
                try {
                    return op()
                } catch (_: SocketTimeoutException) {
                }
            }
        }
    }

    private fun receive(socket: Socket, file: File, header: Guard, body: Guard): Delivery {
        try {
            socket.soTimeout = READ_TIMEOUT_MS
            val input = BufferedInputStream(socket.getInputStream())
            val offer = Offer(JSONObject(readLine(input, header)))
            if (offer.size !in 1..MAX_APK) throw UserError(context.getString(R.string.err_corrupt))
            val digest = MessageDigest.getInstance("SHA-256")
            file.outputStream().use { output ->
                val buffer = ByteArray(64 * 1024)
                var left = offer.size
                while (left > 0) {
                    val n = body.read { input.read(buffer, 0, minOf(buffer.size.toLong(), left).toInt()) }
                    if (n < 0) throw EOFException("APK cut short")
                    digest.update(buffer, 0, n)
                    output.write(buffer, 0, n)
                    left -= n
                }
            }
            val hex = digest.digest().joinToString("") { "%02x".format(it) }
            if (!hex.equals(offer.sha256, ignoreCase = true)) throw UserError(context.getString(R.string.err_corrupt))
            Log.i(TAG, "received ${offer.packageName} v${offer.versionCode} from ${socket.inetAddress.hostAddress}")
            return Delivery(socket, offer, file)
        } catch (e: Throwable) {
            file.delete()
            throw e
        }
    }

    private fun readLine(input: InputStream, guard: Guard): String {
        val line = ByteArrayOutputStream()
        while (true) {
            val b = guard.read { input.read() }
            if (b < 0) throw EOFException("no header")
            if (b == '\n'.code) break
            if (line.size() > 16 * 1024) throw UserError(context.getString(R.string.err_corrupt))
            line.write(b)
        }
        return line.toString(Charsets.UTF_8.name())
    }

    companion object {
        private const val TAG = "NocturnePush"
        private const val WIFI_TIMEOUT_MS = 20_000
        private const val WAIT_MS = 120_000L
        private const val DISCOVERY_PORT = 47613
        private const val QUERY = "NOCTURNE?"
        private const val READ_TIMEOUT_MS = 2_500

        /** Заголовок должен прийти за 10 с, весь приём (≈1,5 МБ) — не дольше минуты. */
        private const val HEADER_MS = 10_000L
        private const val TRANSFER_MS = 60_000L
    }
}
