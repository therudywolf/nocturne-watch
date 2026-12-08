# Install on the watch

**English** · [Русский](INSTALL.ru.md)

How to get NOCTURNE // CYBER onto a Galaxy Watch. There are no prebuilt APKs: you build the app and sign it yourself. The face is installed by the Nocturne Push app through Watch Face Push, so ADB is needed once, for the first install.

How it works and what the app checks: [watch-face-push.md](watch-face-push.md).

## Requirements

- A watch with Wear OS 6 (Watch Face Push needs API 36). The only tested device is the Galaxy Watch8 Classic 46 mm (SM-L505F, One UI 8 Watch).
- A Windows PC with PowerShell. Python 3.12 with `pip install -r requirements.txt`, JDK 17, Android SDK 36 (platform-tools for `adb`). The first Gradle run downloads dependencies, so it needs a network.
- The watch and the PC on the same Wi-Fi network for the first install and for updates from the PC.
- `scp` and `ssh` on the PC, only if you use your own update server.

`push.ps1` finds `adb` in `PATH`, then in `ANDROID_HOME` and `ANDROID_SDK_ROOT`, then in the default Android SDK folder under `%LOCALAPPDATA%`. How the face itself is built: [BUILD.md](BUILD.md).

## Turn on wireless debugging

1. On the watch: Settings, About watch, Software. Tap "Software version" five times. Developer options appear.
2. Developer options: turn on ADB debugging, then Wireless debugging (the watch and the PC must be on the same network).
3. Open "Pair new device". The watch shows an `IP:port` and a pairing code.
4. In your own terminal, run `adb pair <PAIRING_IP>:<PAIRING_PORT>`. `adb` asks for the code: type it there. Do not paste it anywhere else.
5. Go back to the Wireless debugging screen. It shows a different `IP:port` for the connection (for example `192.0.2.10:<PORT>`). You need this one for the next step.

The watch drops Wi-Fi when it sleeps, and the connection port can change. If `adb` loses the watch, switch Wireless debugging off and on and use the new port. Pairing is done once.

## First install

```powershell
.\push.ps1 -Install -Connect <WATCH_IP>:<PORT>
```

The script builds `:pusher:assembleRelease`, runs `adb connect`, then `adb install -r` for `pusher\build\outputs\apk\release\pusher-release.apk`. The face comes with the app: Watch Face Push installs the bundled face when the app is installed.

`-Install` and `-Server` cannot be combined. The script also stops before the build when an option would have no effect: `-NoSend` with `-Server` or `-Install`, `-Connect` without `-Install`, `-Watch` with `-Server`, `-Install` or `-NoSend`.

After the install you can turn developer options off. Updates do not need ADB.

## Choose the face

Open Nocturne Push on the watch. Press "Make active". The app asks for a permission first. Watch Face Push allows this once per app lifetime. If you refuse the permission or it does not work, long-press the current watch face and pick NOCTURNE // CYBER. The app says the same: "Pick it manually: long-press the watch face".

## Update from the PC

```powershell
.\push.ps1
```

On the watch: Nocturne Push, "Update from PC". The order does not matter. The watch listens for at most 2 minutes after the button; the PC script searches for 180 seconds by default (`--wait`). While waiting, the button turns into "Cancel" and the screen stays on.

- The watch and the PC must be on the same Wi-Fi.
- The settings of the face are kept on update. Sending the same build again answers "This build is already installed"; an older build is refused.
- `.\push.ps1 -Build` regenerates the resources (`tools/*.py`) and runs the checks first.
- `.\push.ps1 -NoSend` only builds.
- `.\push.ps1 -Offline` runs Gradle with `--offline`. It needs a dependency cache that is already filled.

### Networks where discovery does not work

The PC looks for the watch with a UDP broadcast. Two cases need help:

- The network drops broadcast packets (guest networks, some routers). Give the watch address: `.\push.ps1 -Watch 192.0.2.10`. The script then sends only to that address and accepts the reply only from it.
- The network mask is not /24. The script derives the broadcast address as `a.b.c.255` from each PC address, which is right only for /24. Pass the real broadcast address to the sender directly:

```powershell
python -X utf8 pusher/send.py --broadcast 192.0.2.255
```

`--broadcast` can be repeated. `send.py` reads the bundle from `pusher/build/wfp`, so build once first (`.\push.ps1 -NoSend`). Other options: `--watch`, `--wait`, `--dir`.

## Update from your own HTTPS server

This works from any network the watch is on, also away from home. You need a web server that serves static files over HTTPS, and a directory the PC can reach with `scp` and `ssh`.

Create `local.properties` in the repository root (it is not in git):

```properties
nocturne.pushUrl=https://updates.example.org/<secret-path>/
nocturne.pushUpload=user@host:/srv/www/nocturne-push
```

- `nocturne.pushUrl` must start with `https://` and end with `/`. The build fails otherwise. With it set, the app shows the "From server" button; without it, there is no such button.
- `nocturne.pushUpload` is `<host>:<directory>` for `scp` and `ssh`.

Then:

```powershell
.\push.ps1 -Server
```

The script builds, copies `nocturne.apk` and `nocturne.json` to the directory under temporary names, then renames them, so the watch never sees half a file. On the watch: Nocturne Push, "From server".

The server must return `200` for `<pushUrl>nocturne.json` and `<pushUrl>nocturne.apk`. Redirects are not followed. Turn off directory listing.

The path in the URL is the only access control. Treat it as a secret. The URL is embedded in the app APK: never publish an APK built with it, never attach it to a release, and do not post the URL. Gradle prints a warning when the URL is set. The files on the server are not secret; the watch trusts them only after the checks in [watch-face-push.md](watch-face-push.md).

## Signing

By default the release build is signed with the debug key of the PC, `%USERPROFILE%\.android\debug.keystore`. That is fine for your own watch and not for distribution. Gradle prints a warning when no own keystore is set.

The watch accepts an update only if it is signed with the same key as the installed app. If you lose the debug key, you cannot update: you have to uninstall the app, and the settings of the face reset. Keep a copy of the key file.

To use your own key, create it:

```powershell
keytool -genkeypair -keystore C:\keys\nocturne.jks -alias nocturne -keyalg RSA -keysize 4096 -validity 10000
```

and add to `local.properties`:

```properties
nocturne.keystore=C:/keys/nocturne.jks
nocturne.keyAlias=nocturne
nocturne.keystorePassword=<password>
nocturne.keyPassword=<password>
```

`nocturne.keyPassword` is optional: without it the keystore password is used. A relative `nocturne.keystore` path is read from the repository root. The same values can be passed as Gradle properties (`-Pnocturne.keystore=...`) or as environment variables `NOCTURNE_KEYSTORE`, `NOCTURNE_KEY_ALIAS`, `NOCTURNE_KEYSTORE_PASSWORD`, `NOCTURNE_KEY_PASSWORD`. If the keystore is set but the file, the alias or the password is missing, the build fails instead of falling back to the debug key.

The app and both face variants are signed with the same key. Changing the key means a reinstall:

1. `adb uninstall com.therudywolf.nocturne.pusher` (turn wireless debugging on again first).
2. `.\push.ps1 -Install -Connect <WATCH_IP>:<PORT>`.
3. Choose the face again and set its settings and complications again.

## Remove

`adb uninstall com.therudywolf.nocturne.pusher` removes the app. The face installed through the app goes with it, and its settings are lost.

## Troubleshooting

The messages are the strings of the app (`pusher/src/main/res/values/strings.xml`; the Russian text is in `values-ru`).

| Message or symptom | Cause | What to do |
|---|---|---|
| This watch has no Watch Face Push. Wear OS 6 required | The watch is older than Wear OS 6 or the service is missing | Use a Wear OS 6 watch |
| Wi-Fi did not come up. The watch must know the PC's network | The watch cannot join Wi-Fi for the transfer (it falls back to the phone link) | Connect the watch to the same Wi-Fi once from its settings, then retry |
| No PC within 2 minutes. Run .\push.ps1 on the PC, same network as the watch | The 2-minute window ended without a delivery | Press the button again and run `.\push.ps1`. If it keeps failing, use `-Watch <IP>` or `--broadcast` (see above) |
| The APK arrived corrupted, try again | Size or SHA-256 differs from the header or `nocturne.json`, or the manifest is over 16 KiB, or the size is outside 1 byte to 64 MiB | Retry. On the server: upload both files again, check they are not cached or cut by a proxy |
| Foreign APK: package or signature mismatch, refusing | The APK is not `com.therudywolf.nocturne.pusher.watchfacepush.cyber`, or it is signed with another key than the installed app | Build with the same key as the app. After a key change, reinstall the app |
| That build is older (...), nothing to install | The offered version is lower than the installed one | Build again; the version grows with the time of the last change to the face sources |
| This build is already installed (...) | Same version | Nothing to do |
| Server: HTTP 404 (or another code) | The URL or the file is wrong; any code other than 200 is an error, redirects too | Check `nocturne.pushUrl`, the uploaded file names and the web server rules |
| Server: HTTPS only | The URL is not HTTPS | Use an `https://` URL |
| Server: `<exception name>` | TLS, DNS or timeout problem (10 s connect, 20 s read) | Check the certificate and that the watch has internet |
| Token does not match the APK, rebuild: .\push.ps1 | The token and the APK are from different builds | Run `.\push.ps1` again |
| Watch face package name breaks the Watch Face Push rule | The package is not `<app package>.watchfacepush.<name>` | Do not change the package ids |
| Unexpected APK content: WFF resources only, no code | The face APK contains code or files that are not allowed | Build with the project Gradle files; do not add code to the face module |
| The APK is malformed | Watch Face Push rejected the file | Rebuild |
| The slot is taken. Remove the face from the watch first | The app allows one face (the slot is full) | Remove the other pushed face from the watch, then retry |
| The slot is gone, reopen and retry | The slot id changed while the app worked | Reopen the app and retry |
| No permission, pick the face manually | The permission for "Make active" was refused | Long-press the watch face and pick NOCTURNE // CYBER |
| Watch Face Push can make a face active only once | The one allowed attempt is used | Pick the face manually the same way |
| Watch Face Push service unavailable (...) | The service returned an error code the app does not know | Reopen the app, reboot the watch, retry |
| `adb` loses the watch | The watch turned Wi-Fi off | Switch Wireless debugging off and on, then use `adb connect` with the new port |
| `push.ps1` cannot find `adb` | `adb` is not in `PATH` and no SDK folder was found | Add platform-tools to `PATH` or set `ANDROID_HOME` |
