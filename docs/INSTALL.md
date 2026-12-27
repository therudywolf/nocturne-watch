# Install NOCTURNE // CYBER 3.0.0

[Overview](../README.md) · **English** · [Русский](INSTALL.ru.md) · [Features](FEATURES.md)

This is a source-only project. Build the standalone `:watchface` APK locally, install it with Android Debug Bridge (ADB), then choose the face in the watch face picker. The package is `com.therudywolf.nocturne.watchface`.

The target is a **Galaxy Watch8 Classic** with a round **438 × 438** screen, **Wear OS 7 / One UI 9 Watch** and **Watch Face Format 5**. The [module](../watchface/build.gradle.kts) requires **API 37** or later. Wear OS 6 cannot install this version. The steps below have not been verified on a physical watch with 3.0.0.

## 1. Build the face

Use JDK 17, Android SDK Platform 37 and Android SDK Platform-Tools. Set `ANDROID_HOME` to the SDK directory and add its `platform-tools` directory to `PATH`. The first Gradle run may need to download the distribution and dependencies. The face resources are included.

Run the commands from the repository root in one PowerShell session.

```powershell
.\gradlew.bat :watchface:assembleRelease
if ($LASTEXITCODE -ne 0) { throw 'Build failed' }
$apk = Get-Item -LiteralPath '.\watchface\build\outputs\apk\release\watchface-release.apk' -ErrorAction Stop
```

On macOS or Linux, the equivalent build command is `./gradlew :watchface:assembleRelease`. The remaining examples use PowerShell.

Check that the build succeeded and produced the signed APK. By default the project uses the local debug key for a personal build. Keep the same signing key for updates. An unsigned APK cannot be installed directly.

## 2. Pair and connect

1. Put the watch and computer on the same trusted Wi-Fi network. Keep the watch awake.
2. On the watch, open **Settings → About watch → Software information**. Tap **Software version** five times if Developer options are hidden. Menu names can vary by firmware.
3. In **Developer options**, enable **ADB debugging** and **Wireless debugging**. Open **Pair new device**. Enter the pairing address with its port when PowerShell asks, then enter the code at the ADB prompt.

```powershell
adb pair (Read-Host 'Pairing IP:port')
```

After pairing, return to **Wireless debugging**. Use the **connection** address shown there. Its port usually differs from the pairing port. If this computer is already paired, start here.

```powershell
$watch = Read-Host 'Connection IP:port'
adb connect $watch
adb devices -l
```

Find the watch in the list and check that its state is `device`. Use the exact identifier from its first column below, even if several devices are connected.

```powershell
$serial = Read-Host 'Watch serial from adb devices'
adb -s $serial shell getprop ro.product.model
adb -s $serial shell getprop ro.build.version.sdk
```

**Stop if the model is wrong, the API is below 37 or either check fails.** Reconnect to the correct watch before continuing.

## 3. Install and select

```powershell
adb -s $serial install -r $apk.FullName
```

Look for `Success`, then confirm the installed package and version.

```powershell
adb -s $serial shell dumpsys package com.therudywolf.nocturne.watchface | Select-String 'versionName=|versionCode='
```

For this source version, expect `versionName=3.0.0`. Long-press the current watch face, open **Add watch face** if needed, and select **NOCTURNE // CYBER**. A standalone face appears in the face picker. It has no launcher activity.

Open **Customise**. If you previously used **Nocturne**, choose **CYBER Classic**. Check the time, the positions of the complications and the always-on view. Select providers for empty fields. [See which poses hide slots](FEATURES.md#slots).

When finished, run `adb disconnect $watch` and turn off wireless and ADB debugging on the watch.

## Updating or removing the face

For an update, build the new source with the **same package and signing key** and an equal or higher version code. Reconnect, verify the target and repeat `install -r`. Recheck the selected preset and providers. The watch may retain previous choices.

To remove this standalone package, first select another face. After reconnecting and verifying the device, run `adb -s $serial uninstall com.therudywolf.nocturne.watchface`. **Uninstalling deletes the face’s local settings.**

## Troubleshooting

| Symptom | What to check |
|---|---|
| PowerShell cannot find `adb` | Check Platform-Tools and `PATH`, then reopen PowerShell. |
| Paired but disconnected, `offline` or `unauthorized` | Wake the watch, check the authorisation prompt and reconnect using the current connection port. Repeat pairing only if needed. |
| More than one device | Match the serial and model with the watch. Keep `-s $serial` on all device-specific commands. |
| `INSTALL_FAILED_OLDER_SDK` | Check the device API. Version 3.0.0 requires at least 37. |
| `INSTALL_FAILED_UPDATE_INCOMPATIBLE` | Check the signing key of the installed package. Rebuild with the original key to keep settings. |
| `INSTALL_FAILED_VERSION_DOWNGRADE` | Compare the installed version code with the build. Use a build with an equal or higher code. |
| Installed but missing from the picker | Verify the package on the selected watch, check WFF 5 support and reopen the face picker. |
| Empty fields or `--°` | Check the pose, complication providers and weather availability on the watch. |
