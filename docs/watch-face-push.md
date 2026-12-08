# Watch Face Push: how the face gets onto the watch

**English** · [Русский](watch-face-push.ru.md)

How NOCTURNE // CYBER is installed and updated without Play Store and without ADB, what the Nocturne Push app checks, and who is trusted. Step-by-step instructions are in [INSTALL.md](INSTALL.md).

## What it is

Watch Face Push is an API of Wear OS 6 (`androidx.wear.watchfacepush:watchfacepush:1.0.0`). An app on the watch can add, update and remove Watch Face Format faces. Nocturne Push (module `pusher/`, package `com.therudywolf.nocturne.pusher`) is that app. It has no phone companion and does not use the Data Layer: there is one face, and it is built on the PC.

ADB is needed once, to install the app itself.

## Requirements and limits

| Item | Rule | Here |
|---|---|---|
| Platform | Wear OS 6 (API 36). The app checks `WatchFacePushManagerFactory.isSupported()` | `minSdk = 36` for the app and for the face. Tested only on the Galaxy Watch8 Classic 46 mm (One UI 8 Watch) |
| App permissions | `com.google.wear.permission.PUSH_WATCH_FACES`; for "make active" the runtime permission `com.google.wear.permission.SET_PUSHED_WATCH_FACE_AS_ACTIVE` | both are in `pusher/src/main/AndroidManifest.xml` |
| Face package name | `<app package>.watchfacepush.<name>`, otherwise the service refuses the face | `com.therudywolf.nocturne.pusher.watchfacepush.cyber` (`FaceApk.PACKAGE`) |
| Slots | one face per app on Wear OS 6 | one slot, NOCTURNE // CYBER. An update goes to the same slot with `updateWatchFace`, and the settings of the face are kept |
| APK content | resources of the Watch Face Format only, no code | the face module has no code (`hasCode=false`); the service refuses other content |
| Validation token | every APK passes the official validator; the token is tied to the APK and to the package of the app that installs it | made at build time by `:pusher:validateWatchFace` (see below) |
| "Make active" | `setWatchFaceAsActive` works once per app lifetime; the permission can be refused | the app remembers the attempt and then tells the user to pick the face by long-press |
| Default face | `assets/default_watchface.apk` plus the meta-data `DEFAULT_WATCHFACE_VALIDATION_TOKEN`: installed together with the app | used; the Watch Face Push documentation says it is not refreshed when the app updates, so the app has an "Update" button |

## What the build produces

`.\gradlew.bat :pusher:assembleRelease` (what `push.ps1` runs):

1. `:pusher:face` builds the face with the package `…pusher.watchfacepush.cyber`. It uses the same resources as `watchface/src/main/res` and a different application id.
2. `:pusher:validateWatchFace` runs the Google validator (`validator-push-cli` `1.1.0-alpha01`, from Google Maven, a single jar). The validator checks the APK and prints a token for the package `com.therudywolf.nocturne.pusher`. The build fails with the validator report if the face does not pass. The token itself is not written to the Gradle log.
3. The task writes the bundle `pusher/build/wfp/`:
   - `nocturne.apk`,
   - `nocturne.token`,
   - `nocturne.json`: `package`, `versionCode`, `versionName`, `apk`, `size`, `sha256`, `token`.
4. The APK and the token go into the app as `assets/default_watchface.apk`, `assets/default_watchface_token.txt` and the string `default_wf_token`.

The face `versionCode` is the number of minutes from 2026-01-01 UTC to the latest change in the face sources. A rebuild without changes keeps the version. The app shows it as a date, `dd.MM.yy HH:mm`.

## Three ways to deliver

1. Bundled. The face is installed together with the app. The "Install" button puts it into the free slot; "Update" appears when the bundled build is newer than the installed one.
2. PC on the same Wi-Fi. `push.ps1` calls `pusher/send.py`. The PC leads, the watch only answers (next section).
3. HTTPS server. `push.ps1 -Server` uploads `nocturne.json` and `nocturne.apk`; the "From server" button downloads them.

The app has no service, no background job and no broadcast receiver. It works only while its screen is open.

## PC link

The watch listens only after the "Update from PC" button and for at most 120 seconds. The PC makes outgoing connections only, so nothing has to be opened in the PC firewall.

1. The watch asks for a Wi-Fi network (`requestNetwork`, timeout 20 s) and takes a multicast lock for the time of the wait. It binds a TCP server socket to its IPv4 address on a free port and a UDP socket to `0.0.0.0:47613`.
2. The PC (`pusher/send.py`) sends the datagram `NOCTURNE?` to the UDP port 47613. Destinations: `255.255.255.255`, every `--broadcast` address, and `a.b.c.255` for each IPv4 address of the PC (not 127.x and not 169.254.x). With `--watch <ip>` only that address. It repeats the query in a loop with a 1 s receive timeout, for `--wait` seconds (default 180).
3. The watch answers the sender with the datagram `NOCTURNE <port>`, where `<port>` is its TCP port.
4. The PC accepts the answer only if it matches `NOCTURNE <digits>`, the port is in 1024..65535 and, with `--watch`, the sender address is the watch. It connects over TCP (timeout 10 s).
5. The PC sends one line of JSON ending with `\n`, then the APK bytes. The line has five fields: `package`, `versionCode`, `size`, `sha256`, `token`.
6. The watch reads the header, receives exactly `size` bytes, checks SHA-256, runs the checks of the next section and installs the face.
7. The watch answers with one line: `OK <text>` or `ERR <text>`. The text is ready-made, user-facing text from the app; exception messages are not sent. The PC waits up to 120 s for it and exits with code 0 on `OK`, 1 otherwise.

Before sending, `send.py` also checks that `nocturne.apk` matches `nocturne.json` (size and SHA-256).

A bad delivery (broken header, wrong size, wrong hash, failed checks before the install) gets an `ERR` line and the connection is closed. The watch keeps waiting until the end of the 2-minute window or until the user presses "Cancel". One connection is handled at a time.

## Server link

The URL is `nocturne.pushUrl` from `local.properties`, written into the app as a string resource at build time. Without it the "From server" button is hidden.

1. `GET <pushUrl>nocturne.json`. The answer must be `200`. Redirects are not followed, so any `30x` is an error. Only `https://` URLs are used, and cleartext traffic is off in the manifest. Timeouts: 10 s to connect, 20 s to read. The manifest is read up to 16 KiB; a larger one is refused.
2. The JSON fields are the same as in the PC header, plus `apk`: the file name next to `nocturne.json`. The name must match `[\w.-]+\.apk`, so it cannot point outside the directory. The default is `nocturne.apk`.
3. The app checks that `size` is in 1..64 MiB and compares the version from the JSON with the installed one. Same build: "already installed". Older build: error. This pre-check uses the words of the server and saves a download only.
4. `GET <pushUrl><apk>`. The download stops with an error as soon as more than `size` bytes arrive. At the end the size must equal `size` and the SHA-256 must equal `sha256`. A partial file is deleted.
5. The checks of the next section follow, then the install.

## What the app checks, in order

Both ways end in the same function (`MainActivity.installVerified`).

PC link, before the file is handed on:

1. The header line is complete within 10 s and at most 16 KiB.
2. The header has `package`, `versionCode`, `size`, `sha256`, `token`, and `size` is in 1..64 MiB.
3. The body has exactly `size` bytes and arrives within 60 s. All limits are also cut off at the end of the 2-minute window.
4. SHA-256 of the body equals `sha256`.

Server link: size (as above), SHA-256, TLS check by the system.

Then, for both:

5. Pre-check by the header or manifest: same build means "already installed", older means an error.
6. The app reads the real package name, version code and signing certificates from the APK file itself (`FaceApk.read`). If its package or version differs from the header, it is refused as corrupted. If the file is not an APK, it is refused as "Foreign APK".
7. `checkOwn`: the package must be `com.therudywolf.nocturne.pusher.watchfacepush.cyber`, the APK must have at least one signer, and the set of SHA-256 digests of its signing certificates must equal the set of the face bundled in the app. Otherwise: "Foreign APK".
8. The same same-or-older check again, now with the real version from the APK.
9. `addWatchFace` (slot free) or `updateWatchFace` (slot taken), with the token. The Watch Face Push service checks the token, the package name and the content, and refuses on any mismatch. After a first install through the app, it asks to make the face active.

## Limits and timeouts

All values are from `PcLink.kt`, `ServerLink.kt`, `send.py`.

| Value | Where |
|---|---|
| Discovery port UDP 47613, query `NOCTURNE?`, reply `NOCTURNE <port>` | `PcLink.kt`, `send.py` |
| Largest APK: 64 MiB | `MAX_APK` |
| Header line: at most 16 KiB, must arrive within 10 s | `PcLink.kt` |
| Whole transfer: 60 s | `TRANSFER_MS` |
| Wait for the PC: 120 s | `WAIT_MS` |
| Wi-Fi request: 20 s | `WIFI_TIMEOUT_MS` |
| Socket read tick: 2.5 s (the deadline is checked between reads) | `READ_TIMEOUT_MS` |
| Server: 10 s connect, 20 s read, manifest at most 16 KiB | `ServerLink.kt` |
| Sender side: TCP connect 10 s, wait for the watch answer 120 s, search `--wait` 180 s | `send.py` |

## Security model

The full text is in [SECURITY.md](../SECURITY.md). In short:

- The PC link is a raw socket on the LAN and the sender is not authenticated. SHA-256 and the validation token protect against corruption; they do not prove who sent the file, because the sender chooses both.
- What protects the watch is the signing key. The face is accepted only if it has the expected package name and the same signing certificates as the face bundled in the installed app, and the Watch Face Push service accepts its token. A sender without the key cannot get a face installed through the app.
- The user starts the exchange: the watch answers and accepts a connection only after the button, for at most 2 minutes, and only while the app is open.
- A stranger on the same Wi-Fi cannot install a face, but can disturb the exchange. The watch answers any `NOCTURNE?` datagram during the window, so a host on the LAN learns that the watch is waiting. It can also open a connection and hold the receiver until the header deadline (10 s) or the transfer deadline (60 s), because connections are handled one at a time. A bad delivery does not end the wait. Use the PC update only on a network you trust.
- The server link adds TLS with the certificate check of the system, no redirects, and the same checks of size, hash, package and signature. The URL path is the only access control of the server and is embedded in the app APK. Never publish an APK built with it.
- Whoever installs a build trusts the key that signed it, for all later updates. There are no prebuilt APKs. Build from source and sign with your own key if you want to depend on nobody else's key. A key change means a reinstall of the app: see "Signing" in [INSTALL.md](INSTALL.md).
- `allowBackup` is off and cleartext traffic is off in the manifest.

## Battery

The app has no service, no WorkManager job and no broadcast receiver, not even for `MY_PACKAGE_REPLACED`. Wi-Fi is requested for the wait for the PC and released at the end. "From server" makes at most two HTTPS requests per button press (the manifest, then the APK if it is newer) over whatever network the watch has. Battery numbers of the face are in [BATTERY.md](BATTERY.md).

## What was seen on a watch

On the Galaxy Watch8 Classic, One UI 8, version 1.x of the project (2026-11):

- The service installed the bundled face on `adb install` of the app. The free slot count was 0 after that: one slot.
- "Make active" showed the system permission prompt, then the Samsung runtime drew the pushed face.
- Reinstalling the app by ADB put the bundled face in again, although the documentation says it is not updated. Right after that, `isWatchFaceActive` returned `false` for a second or two, so the app checks the state once more after 2 seconds.
- "Update from PC" worked when the watch was started first and when the PC was started first. The update kept the face active; sending the same build again answered "already installed".

Version 2.0 of the face was installed this way from an HTTPS server, by the 1.x app, and looked at by eye. The 2.0 changes of the app itself have not been run on a watch.
