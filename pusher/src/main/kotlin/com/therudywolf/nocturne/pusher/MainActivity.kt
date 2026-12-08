// SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
// Required Notice: Copyright (c) 2026 Rudy Wolf (https://github.com/therudywolf)
package com.therudywolf.nocturne.pusher

import android.app.Activity
import android.content.pm.PackageManager
import android.graphics.Color
import android.os.Bundle
import android.os.ParcelFileDescriptor
import android.util.Log
import android.view.View
import android.view.WindowManager
import android.widget.Button
import android.widget.ProgressBar
import android.widget.ScrollView
import android.widget.TextView
import androidx.wear.watchfacepush.WatchFacePushManager
import androidx.wear.watchfacepush.WatchFacePushManager.AddWatchFaceException
import androidx.wear.watchfacepush.WatchFacePushManager.SetWatchFaceAsActiveException
import androidx.wear.watchfacepush.WatchFacePushManager.UpdateWatchFaceException
import androidx.wear.watchfacepush.WatchFacePushManagerFactory
import java.io.File
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.MainScope
import kotlinx.coroutines.cancel
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

/**
 * Единственный экран: статус циферблата и кнопки «Установить/Обновить»,
 * «Обновить с ПК», «Сделать активным». Всё — только пока экран открыт.
 */
class MainActivity : Activity() {
    private val scope = MainScope()
    private var job: Job? = null

    private var manager: WatchFacePushManager? = null
    private var bundled: FaceApk? = null
    private var slot: WatchFacePushManager.WatchFaceDetails? = null
    private var active = false
    private var loaded = false

    /** После updateWatchFace isWatchFaceActive врёт, пока смена не уляжется (см. документацию). */
    private var keepActive = false
    private var activateAfterInstall = false

    @Volatile
    private var cancelWait = false
    private var waitingForPc = false

    private val prefs by lazy { getSharedPreferences("push", MODE_PRIVATE) }
    private val pc by lazy { PcLink(this) }

    private lateinit var scroll: ScrollView
    private lateinit var status: TextView
    private lateinit var state: TextView
    private lateinit var detail: TextView
    private lateinit var message: TextView
    private lateinit var progress: ProgressBar
    private lateinit var primary: Button
    private lateinit var fromPc: Button
    private lateinit var fromServer: Button
    private lateinit var makeActive: Button

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(R.layout.activity_main)
        scroll = findViewById(R.id.scroll)
        status = findViewById(R.id.status)
        state = findViewById(R.id.state)
        detail = findViewById(R.id.detail)
        message = findViewById(R.id.message)
        progress = findViewById(R.id.progress)
        primary = findViewById(R.id.primary)
        fromPc = findViewById(R.id.from_pc)
        fromServer = findViewById(R.id.from_server)
        makeActive = findViewById(R.id.make_active)

        val dp = resources.displayMetrics.density
        val chrome = getColor(R.color.chrome)
        val info = getColor(R.color.info)
        val panel = getColor(R.color.panel)
        findViewById<View>(R.id.rule).background = Dashes(chrome, dp)
        primary.background = CutCorner(chrome, Color.argb(0x50, 0xFF, 0x3D, 0x5E), dp)
        fromPc.background = CutCorner(info, panel, dp)
        fromServer.background = CutCorner(info, panel, dp)
        makeActive.background = CutCorner(chrome, panel, dp)

        primary.setOnClickListener { installBundled() }
        fromPc.setOnClickListener { updateFromPc() }
        fromServer.setOnClickListener { updateFromServer() }
        makeActive.setOnClickListener { activate() }

        manager = if (WatchFacePushManagerFactory.isSupported()) {
            runCatching { WatchFacePushManagerFactory.createWatchFacePushManager(this) }
                .onFailure { Log.w(TAG, "Watch Face Push unavailable", it) }
                .getOrNull()
        } else {
            null
        }
        render()
    }

    override fun onResume() {
        super.onResume()
        scroll.requestFocus() // безель крутит список
        if (job?.isActive != true) {
            job = scope.launch {
                load()
                render()
                // сразу после переустановки система ещё переключает циферблат —
                // перепроверить один раз, пока экран открыт
                if (slot != null && !active) {
                    delay(2_000)
                    load()
                    render()
                }
            }
        }
    }

    override fun onDestroy() {
        scope.cancel()
        super.onDestroy()
    }

    // ── действия ────────────────────────────────────────────────────────────

    /** Ставит или обновляет циферблат из комплекта приложения. */
    private fun installBundled() = work(R.string.busy_installing) {
        val apk = bundled ?: withContext(Dispatchers.IO) { FaceApk.bundled(this@MainActivity) }
        push(apk)
    }

    /**
     * Ждёт до двух минут, пока push.ps1 на ПК найдёт часы и пришлёт свежий APK
     * с токеном, и ставит его. Повторное нажатие — отмена.
     */
    private fun updateFromPc() {
        if (waitingForPc) {
            cancelWait = true
            return
        }
        cancelWait = false
        work(R.string.busy_wifi) {
            pc.withWifi { network ->
                waitForPc(true)
                val delivery = try {
                    pc.await(network, File(cacheDir, PC_APK), { cancelWait }) { left ->
                        withContext(Dispatchers.Main) {
                            step(getString(R.string.busy_wait_pc, left / 60, left % 60))
                        }
                    }
                } finally {
                    waitForPc(false)
                }
                val received = delivery
                    ?: throw UserError(getString(if (cancelWait) R.string.cancelled else R.string.err_no_pc))
                received.use { d ->
                    try {
                        installOffer(d).also { d.reply(true, it) }
                    } catch (e: Exception) {
                        // ПК получает только готовый текст UserError, иначе просто «ERR»
                        d.reply(false, (e as? UserError)?.message)
                        throw e
                    }
                }
            }
        }
    }

    /**
     * Берёт свежий APK с токеном с сервера обновлений по HTTPS и ставит его —
     * работает и вне дома, через любую сеть часов. Только по кнопке.
     */
    private fun updateFromServer() = work(R.string.busy_server) {
        val link = ServerLink(this@MainActivity, getString(R.string.server_url))
        val offer = link.offer()
        verdict(offer)?.let { return@work it } // дешёвая предпроверка по заголовку, до загрузки
        step(getString(R.string.busy_download, buildLabel(offer.versionCode)))
        val file = File(cacheDir, SERVER_APK)
        link.download(offer, file)
        installVerified(file, offer)
    }

    /**
     * Та же сборка — текст «уже стоит», старее — ошибка, новее или не стоит — null.
     * По заголовку (offer) это лишь предпроверка: заголовку отправителя верить нельзя.
     */
    private fun verdict(offer: Offer): String? = verdict(offer.packageName, offer.versionCode)

    private fun verdict(packageName: String, versionCode: Long): String? {
        val installed = slot?.takeIf { it.packageName == packageName } ?: return null
        if (versionCode == installed.versionCode) {
            return getString(R.string.up_to_date, buildLabel(installed.versionCode))
        }
        if (versionCode < installed.versionCode) {
            throw UserError(getString(R.string.err_older, buildLabel(versionCode)))
        }
        return null
    }

    /** APK с ПК: та же или старее — не ставим; чужой пакет или подпись — тоже. */
    private suspend fun installOffer(d: Delivery): String {
        verdict(d.offer)?.let { return it }
        return installVerified(d.file, d.offer)
    }

    /**
     * Читает присланный APK и сверяет его с заголовком, затем с установленным
     * слотом уже по настоящей версии из самого APK (а не по словам отправителя).
     */
    private suspend fun installVerified(file: File, offer: Offer): String {
        val read = withContext(Dispatchers.IO) { FaceApk.read(this@MainActivity, file, offer.token) }
        if (read != null && (read.versionCode != offer.versionCode || read.packageName != offer.packageName)) {
            throw UserError(getString(R.string.err_corrupt))
        }
        val apk = checkOwn(read)
        verdict(apk.packageName, apk.versionCode)?.let { return it }
        return push(apk)
    }

    /** Пока ждём ПК: экран не гаснет, кнопка «Обновить с ПК» становится «Отмена». */
    private fun waitForPc(waiting: Boolean) {
        waitingForPc = waiting
        if (waiting) {
            window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
            fromPc.setText(R.string.cancel)
            fromPc.isEnabled = true
            fromPc.alpha = 1f
            detail.setText(R.string.wait_hint)
        } else {
            window.clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
            fromPc.setText(R.string.from_pc)
        }
    }

    /** Пакет и подпись скачанного APK должны совпасть с циферблатом из комплекта. */
    private suspend fun checkOwn(apk: FaceApk?): FaceApk {
        val own = bundled ?: withContext(Dispatchers.IO) { FaceApk.bundled(this@MainActivity) }
        if (apk == null || apk.packageName != FaceApk.PACKAGE || apk.signers.isEmpty() || apk.signers != own.signers) {
            throw UserError(getString(R.string.err_foreign))
        }
        return apk
    }

    /** addWatchFace в свободный слот или updateWatchFace поверх — настройки циферблата сохраняются. */
    private suspend fun push(apk: FaceApk): String {
        val m = manager ?: throw UserError(getString(R.string.unsupported))
        val current = m.listWatchFaces().installedWatchFaceDetails.firstOrNull()
        val wasActive = current != null && runCatching { m.isWatchFaceActive(current.packageName) }.getOrDefault(false)
        step(getString(if (current == null) R.string.busy_installing else R.string.busy_updating))
        val fd = withContext(Dispatchers.IO) { ParcelFileDescriptor.open(apk.file, ParcelFileDescriptor.MODE_READ_ONLY) }
        val details = fd.use {
            if (current == null) m.addWatchFace(it, apk.token) else m.updateWatchFace(current.slotId, it, apk.token)
        }
        Log.i(TAG, "pushed ${details.packageName} v${details.versionCode} into slot ${details.slotId}")
        keepActive = wasActive
        return if (current == null) {
            activateAfterInstall = true
            getString(R.string.done_installed)
        } else {
            getString(R.string.done_updated)
        }
    }

    /** setWatchFaceAsActive: нужно runtime-разрешение, и сработает это один раз. */
    private fun activate() {
        if (prefs.getBoolean(KEY_ACTIVATED, false)) {
            say(getString(R.string.pick_manually), error = false)
            return
        }
        if (checkSelfPermission(PERMISSION_SET_ACTIVE) != PackageManager.PERMISSION_GRANTED) {
            requestPermissions(arrayOf(PERMISSION_SET_ACTIVE), REQUEST_SET_ACTIVE)
            return
        }
        work(R.string.busy_activating) {
            val m = manager ?: throw UserError(getString(R.string.unsupported))
            val current = m.listWatchFaces().installedWatchFaceDetails.firstOrNull()
                ?: throw UserError(getString(R.string.not_installed))
            try {
                m.setWatchFaceAsActive(current.slotId)
            } catch (e: SetWatchFaceAsActiveException) {
                if (e.errorCode == SetWatchFaceAsActiveException.ERROR_MAXIMUM_ATTEMPTS_REACHED) {
                    prefs.edit().putBoolean(KEY_ACTIVATED, true).apply()
                }
                throw e
            }
            prefs.edit().putBoolean(KEY_ACTIVATED, true).apply()
            keepActive = true
            getString(R.string.done_active)
        }
    }

    override fun onRequestPermissionsResult(requestCode: Int, permissions: Array<out String>, grantResults: IntArray) {
        super.onRequestPermissionsResult(requestCode, permissions, grantResults)
        if (requestCode != REQUEST_SET_ACTIVE) return
        if (grantResults.firstOrNull() == PackageManager.PERMISSION_GRANTED) {
            activate()
        } else {
            say(getString(R.string.err_permission) + "\n" + getString(R.string.pick_manually), error = true)
        }
    }

    // ── состояние и экран ───────────────────────────────────────────────────

    private suspend fun load() {
        val m = manager ?: return
        if (bundled == null) {
            bundled = withContext(Dispatchers.IO) {
                runCatching { FaceApk.bundled(this@MainActivity) }
                    .onFailure { Log.w(TAG, "bundled APK", it) }
                    .getOrNull()
            }
        }
        try {
            val list = m.listWatchFaces()
            slot = list.installedWatchFaceDetails.firstOrNull()
            active = slot?.let { keepActive || m.isWatchFaceActive(it.packageName) } ?: false
            loaded = true
            Log.i(TAG, "slot=${slot?.packageName} v${slot?.versionCode} active=$active free=${list.remainingSlotCount}")
        } catch (e: CancellationException) {
            throw e
        } catch (e: Exception) {
            Log.w(TAG, "listWatchFaces", e)
            say(describe(e), error = true)
        } finally {
            keepActive = false
        }
    }

    private fun work(busyText: Int, block: suspend () -> String) {
        if (job?.isActive == true) return
        job = scope.launch {
            message.visibility = View.GONE
            setBusy(true)
            step(getString(busyText))
            var text: String
            var failed = false
            try {
                text = block()
            } catch (e: CancellationException) {
                throw e
            } catch (e: Exception) {
                Log.w(TAG, "operation failed", e)
                text = describe(e)
                failed = true
            } finally {
                // принятые и скачанные APK больше не нужны (bundled.apk остаётся)
                runCatching {
                    File(cacheDir, PC_APK).delete()
                    File(cacheDir, SERVER_APK).delete()
                }
            }
            load()
            setBusy(false)
            render()
            say(text, failed)
            if (activateAfterInstall) {
                activateAfterInstall = false
                // после первой установки — сразу сделать активным (когда job завершится)
                scroll.post { if (!active) activate() }
            }
        }
    }

    private fun step(text: String) {
        status.text = text
    }

    private fun setBusy(busy: Boolean) {
        progress.visibility = if (busy) View.VISIBLE else View.GONE
        if (busy) state.visibility = View.GONE
        for (b in listOf(primary, fromPc, fromServer, makeActive)) {
            b.isEnabled = !busy
            b.alpha = if (busy) 0.5f else 1f
        }
    }

    private fun say(text: String, error: Boolean) {
        message.text = text
        message.setTextColor(getColor(if (error) R.color.chrome else R.color.info))
        message.visibility = View.VISIBLE
    }

    private fun render() {
        if (manager == null) {
            status.setText(R.string.unsupported)
            detail.text = ""
            for (b in listOf(primary, fromPc, fromServer, makeActive)) b.visibility = View.GONE
            return
        }
        if (!loaded) {
            status.setText(R.string.checking)
            return
        }
        val s = slot
        val b = bundled
        val lines = mutableListOf<String>()
        if (s == null) {
            status.setText(R.string.not_installed)
            state.visibility = View.GONE
            b?.let { lines += getString(R.string.build, buildLabel(it.versionCode)) }
            primary.setText(R.string.install)
            primary.visibility = if (b != null) View.VISIBLE else View.GONE
            makeActive.visibility = View.GONE
        } else {
            status.setText(R.string.installed)
            state.setText(if (active) R.string.state_active else R.string.state_inactive)
            state.setTextColor(getColor(if (active) R.color.info else R.color.chrome))
            state.visibility = View.VISIBLE
            lines += getString(R.string.build, buildLabel(s.versionCode))
            val newer = b != null && (s.packageName != b.packageName || b.versionCode > s.versionCode)
            when {
                s.packageName != FaceApk.PACKAGE -> lines += getString(R.string.slot_busy, s.packageName)
                newer -> lines += getString(R.string.bundled_newer, buildLabel(b!!.versionCode))
                b != null && b.versionCode == s.versionCode -> lines += getString(R.string.bundled_same)
            }
            primary.setText(R.string.update)
            primary.visibility = if (newer) View.VISIBLE else View.GONE
            makeActive.visibility = if (!active && !prefs.getBoolean(KEY_ACTIVATED, false)) View.VISIBLE else View.GONE
            if (!active && prefs.getBoolean(KEY_ACTIVATED, false)) lines += getString(R.string.pick_manually)
        }
        fromPc.visibility = View.VISIBLE
        fromServer.visibility = if (getString(R.string.server_url).isNotEmpty()) View.VISIBLE else View.GONE
        detail.text = lines.joinToString("\n")
    }

    private fun describe(e: Throwable): String = when (e) {
        is UserError -> e.message.orEmpty()
        is AddWatchFaceException -> when (e.errorCode) {
            AddWatchFaceException.ERROR_SLOT_LIMIT_REACHED -> getString(R.string.err_slot_full)
            AddWatchFaceException.ERROR_INVALID_VALIDATION_TOKEN -> getString(R.string.err_token)
            AddWatchFaceException.ERROR_INVALID_PACKAGE_NAME -> getString(R.string.err_package)
            AddWatchFaceException.ERROR_UNEXPECTED_CONTENT -> getString(R.string.err_content)
            AddWatchFaceException.ERROR_MALFORMED_WATCHFACE_APK -> getString(R.string.err_apk)
            else -> getString(R.string.err_unknown, "add ${e.errorCode}")
        }
        is UpdateWatchFaceException -> when (e.errorCode) {
            UpdateWatchFaceException.ERROR_INVALID_SLOT_ID -> getString(R.string.err_slot)
            UpdateWatchFaceException.ERROR_INVALID_VALIDATION_TOKEN -> getString(R.string.err_token)
            UpdateWatchFaceException.ERROR_INVALID_PACKAGE_NAME -> getString(R.string.err_package)
            UpdateWatchFaceException.ERROR_UNEXPECTED_CONTENT -> getString(R.string.err_content)
            UpdateWatchFaceException.ERROR_MALFORMED_WATCHFACE_APK -> getString(R.string.err_apk)
            else -> getString(R.string.err_unknown, "update ${e.errorCode}")
        }
        is SetWatchFaceAsActiveException -> when (e.errorCode) {
            SetWatchFaceAsActiveException.ERROR_MISSING_PERMISSION ->
                getString(R.string.err_permission) + "\n" + getString(R.string.pick_manually)
            SetWatchFaceAsActiveException.ERROR_MAXIMUM_ATTEMPTS_REACHED ->
                getString(R.string.err_once) + "\n" + getString(R.string.pick_manually)
            SetWatchFaceAsActiveException.ERROR_INVALID_SLOT_ID -> getString(R.string.err_slot)
            else -> getString(R.string.err_unknown, "active ${e.errorCode}")
        }
        else -> getString(R.string.err_unknown, e.javaClass.simpleName + (e.message?.let { ": $it" } ?: ""))
    }

    companion object {
        private const val TAG = "NocturnePush"
        private const val PERMISSION_SET_ACTIVE = "com.google.wear.permission.SET_PUSHED_WATCH_FACE_AS_ACTIVE"
        private const val REQUEST_SET_ACTIVE = 1
        private const val KEY_ACTIVATED = "activated"
        private const val PC_APK = "pc.apk"
        private const val SERVER_APK = "server.apk"
    }
}
