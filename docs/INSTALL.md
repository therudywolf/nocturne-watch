# Install on the watch

**English** · [Русский](INSTALL.ru.md)

Use Android SDK 37, JDK 17 and ADB to install the standalone face. See [Build](BUILD.md).

## Turn on wireless debugging

1. On the watch: Settings, About watch, Software. Tap "Software version" five times. Developer options appear.
2. Developer options: turn on ADB debugging, then Wireless debugging (the watch and the PC must be on the same network).
3. Open "Pair new device". The watch shows an `IP:port` and a pairing code.
4. In your own terminal, run `adb pair <PAIRING_IP>:<PAIRING_PORT>`. `adb` asks for the code: type it there. Do not paste it anywhere else.
5. Go back to the Wireless debugging screen. It shows a different `IP:port` for the connection (for example `192.0.2.10:<PORT>`). You need this one for the next step.

The watch drops Wi-Fi when it sleeps, and the connection port can change. If `adb` loses the watch, switch Wireless debugging off and on and use the new port. Pairing is done once.

## Install the face

```powershell
.\gradlew.bat :watchface:assembleRelease
adb connect <WATCH_IP>:<PORT>
adb install -r watchface/build/outputs/apk/release/watchface-release.apk
```

Select the face on the watch. Use the same signing key for updates.
