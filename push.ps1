# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
# Required Notice: Copyright (c) 2026 Rudy Wolf (https://github.com/therudywolf)
# NOCTURNE // CYBER через Watch Face Push — без ADB и режима разработчика.
#
#   .\push.ps1                     # собрать циферблат с токеном и отправить на часы по Wi-Fi
#                                  # (на часах: Nocturne Push → «Обновить с ПК», в любом порядке)
#   .\push.ps1 -Build              # сначала перегенерировать ресурсы (tools/*.py)
#   .\push.ps1 -Watch 192.0.2.10   # адрес часов, если широковещательные пакеты в сети не ходят
#   .\push.ps1 -Server             # выложить на свой сервер: часы возьмут кнопкой «С сервера» —
#                                  # из любой сети, и вне дома
#   .\push.ps1 -NoSend             # только собрать
#   .\push.ps1 -Offline            # Gradle без сети (нужен уже заполненный кэш зависимостей)
#   .\push.ps1 -Install -Connect 192.0.2.10:<порт>
#                                  # один раз: поставить само приложение по ADB —
#                                  # циферблат встанет вместе с ним (с -Server не сочетается)
#
# Сервер — в local.properties (не в git):
#   nocturne.pushUrl=https://updates.example.org/<секретный путь>/   — его знает приложение
#   nocturne.pushUpload=user@host:/srv/www/nocturne-push             — куда класть (ssh/scp)
#
# Любая внешняя команда (python, gradle, adb, scp, ssh), завершившаяся с ненулевым кодом,
# останавливает скрипт: устаревшие ресурсы не соберутся и не уйдут на часы.
# adb берётся из PATH, затем из ANDROID_HOME / ANDROID_SDK_ROOT, затем из стандартной
# папки Android SDK в Windows.
param(
    [switch]$Build,
    [string]$Watch = "",
    [switch]$Server,
    [switch]$NoSend,
    [switch]$Install,
    [string]$Connect = "",
    [switch]$Offline
)
$ErrorActionPreference = "Stop"
$env:PYTHONUTF8 = '1'    # вывод Python в UTF-8 (кириллица, «×», «→») при любом перенаправлении

if ($Install -and $Server) {
    throw "-Install и -Server вместе не работают: -Install ставит приложение по ADB, -Server выкладывает файлы на сервер. Запусти по отдельности."
}
# Ключ, который при таком сочетании молча не сработал бы, — ошибка, а не сюрприз после сборки.
if ($NoSend -and ($Server -or $Install)) {
    throw "-NoSend только собирает и никуда не отправляет: с -Server и -Install не сочетается."
}
if ($Connect -and -not $Install) {
    throw "-Connect — адрес часов для adb, он нужен только вместе с -Install."
}
if ($Watch -and ($Server -or $Install -or $NoSend)) {
    throw "-Watch — адрес часов для отправки по Wi-Fi: с -Server, -Install и -NoSend он не используется."
}

# Запускает внешнюю команду и бросает исключение, если код возврата не 0.
# В Windows PowerShell 5.1 $ErrorActionPreference = "Stop" на это не реагирует.
function Invoke-Native {
    $exe, $rest = $args
    & $exe @rest
    if ($LASTEXITCODE -ne 0) {
        throw "Команда завершилась с кодом ${LASTEXITCODE}: $exe $rest"
    }
}

function Find-Adb {
    $cmd = Get-Command adb -ErrorAction SilentlyContinue
    if ($cmd) { return $cmd.Source }
    $roots = @($env:ANDROID_HOME, $env:ANDROID_SDK_ROOT)
    if ($env:LOCALAPPDATA) { $roots += (Join-Path $env:LOCALAPPDATA "Android\Sdk") }
    foreach ($root in ($roots | Where-Object { $_ })) {
        $candidate = Join-Path $root "platform-tools\adb.exe"
        if (Test-Path $candidate) { return $candidate }
    }
    throw "adb не найден: добавь platform-tools в PATH или задай ANDROID_HOME."
}

Push-Location $PSScriptRoot
try {
    if ($Build) {
        # те же шаги, что в README («Сборка»)
        Invoke-Native python -X utf8 tools/make_assets.py
        Invoke-Native python -X utf8 tools/gen_watchface.py
        Invoke-Native python -X utf8 tools/preview.py --flavor-icons
        Invoke-Native python -X utf8 tools/preview.py -o watchface/src/main/res/drawable/preview.png
        Invoke-Native python -X utf8 tools/check_refs.py
        # бюджет батареи и памяти: непрерывная перерисовка, датчики, яркость AOD
        Invoke-Native python -X utf8 tools/measure.py --check
    }
    # :pusher:face → валидатор Watch Face Push → токен → APK приложения и pusher/build/wfp
    $gradleArgs = @()
    if ($Offline) { $gradleArgs += "--offline" }
    $gradleArgs += ":pusher:assembleRelease"
    Invoke-Native .\gradlew.bat @gradleArgs

    if ($Install) {
        $adb = Find-Adb
        if ($Connect) { Invoke-Native $adb connect $Connect }
        Invoke-Native $adb install -r pusher\build\outputs\apk\release\pusher-release.apk
        Write-Host "Готово: Nocturne Push на часах, циферблат встанет вместе с ним (служба Watch Face Push)."
        Write-Host "Выбрать: Nocturne Push → «Сделать активным» или долгое нажатие на циферблат."
        Write-Host "Режим разработчика больше не нужен — дальше обновления по .\push.ps1."
    }
    elseif ($Server) {
        $line = Get-Content local.properties -Encoding UTF8 | Where-Object { $_ -match '^nocturne\.pushUpload=' } | Select-Object -First 1
        $target = if ($line) { ($line -replace '^nocturne\.pushUpload=', '').Trim() } else { "" }
        if ($target -notmatch '^[^:\s]+:[^\s]+$') { throw "В local.properties нет nocturne.pushUpload=<host>:<папка>" }
        $sshHost, $dir = $target.Split(':', 2)
        $wfp = "pusher\build\wfp"
        # сначала под временными именами, потом переименовать: часы не увидят половину
        Invoke-Native scp -q "$wfp\nocturne.apk" "${target}/.nocturne.apk.part"
        Invoke-Native scp -q "$wfp\nocturne.json" "${target}/.nocturne.json.part"
        Invoke-Native ssh $sshHost "cd '$dir' && chmod 644 .nocturne.apk.part .nocturne.json.part && mv .nocturne.apk.part nocturne.apk && mv .nocturne.json.part nocturne.json"
        $info = Get-Content "$wfp\nocturne.json" -Raw -Encoding UTF8 | ConvertFrom-Json
        Write-Host "На сервере: $($info.package) v$($info.versionCode). На часах: Nocturne Push → «С сервера»."
    }
    elseif (-not $NoSend) {
        $sendArgs = @("-X", "utf8", "pusher/send.py")
        if ($Watch) { $sendArgs += @("--watch", $Watch) }
        Invoke-Native python @sendArgs
    }
}
finally {
    Pop-Location
}
