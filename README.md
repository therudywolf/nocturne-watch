# Nocturne Watch

**English** · [Русский](README.ru.md)

<p align="center">
  <img src="docs/readme/cover.en.webp" width="720" alt="Nocturne Watch · NOCTURNE // CYBER on a round display">
</p>

[![License: PolyForm Noncommercial 1.0.0](https://img.shields.io/badge/license-PolyForm%20Noncommercial%201.0.0-orange)](LICENSE)
[![check](https://github.com/therudywolf/nocturne-watch/actions/workflows/check.yml/badge.svg)](https://github.com/therudywolf/nocturne-watch/actions/workflows/check.yml)

NOCTURNE // CYBER 2.1 is an animated digital watch face for round Wear OS 7 watches (API 37, WFF 5).

![four renders of the face on a round 438x438 screen: default, live rain, two-tone digits, always-on display](docs/img/hero.png)

## What it does

- **Nocturne.** Seven choices include a short walk, rest and adaptive poses. Ear flicks, blinks and howls depend on reactions and charge.
- **Tap zones.** Tap the date for the calendar, the time for alarms and the weather row for forecasts. The moon row adds battery and music shortcuts.
- **Up to eight slots.** Two circles, three arcs, two badges and a footer. Availability depends on layout and data providers.
- **Chase seconds ring.** The Moon is the hour hand and the wolf Hati is the minute hand. When they meet, an eclipse. The ring has no per-second source, so the face does not need to redraw more than once a minute.
- **Weather.** Rain, snow, fog, wind, storms and stars use watch data. Adaptive weather shows the next precipitation within three hours beside the current temperature.
- **Battery first.** 74 draw operations per frame with default settings (171 in 1.x), no sensors, no animation that runs by itself in economy mode. At 30 % charge and below (not charging) live mode freezes. Numbers and their source are in [Battery](#battery).
- **Customisation.** 19 settings, 24 palettes and 20 presets with English and Russian labels.

![twelve states of the face: themes, weather, wolf moods, always-on](docs/img/gallery.png)

## Settings

| Setting | Options |
|---|---|
| Theme | 24 palettes |
| Nocturne's eyes | 9 colours |
| Background | 3: dot grid, scanlines, clean |
| Seconds | 7 styles, including Chase and "No seconds" |
| Digits | 7 styles including Two-tone and Horizon |
| Bezel ticks | 3: all sixty, hours only, none |
| Date format | Two numeric formats or short month name |
| Always-on display | Time with date and eyes, dimmed, time only, dim time only |
| Nocturne | Seated, hood, standing, walking, resting, adaptive, hidden |
| Side instruments | Panel or full-width time |
| Right gauge | Step goal, count, remaining steps, precipitation, UV, unread, off |
| Status row | 8 options including adaptive weather and Quiet |
| Wolf reactions | Wake, tap and howl depending on pose |
| Empty calendar | Optional forecast |
| Live effects | switch, off by default |
| Weather backdrop | switch, on |
| Glitch effect | switch, on |
| Wolf moods | switch, on |
| Night mode (by the sun) | switch, on |

All 20 presets and [CYBER 2.1 settings](docs/FEATURES.md).

![the 24 themes](docs/img/themes.png)

![the 20 presets](docs/img/flavors.png)

## What is not here

- **No code on the watch for the face.** It is Watch Face Format v5: one XML file and resources, no sensors, no background service, no network access from the face. The wolf, the weather and the ring are all declarative.
- **No prebuilt APK.** Build it and sign it yourself. By default the build signs with the local debug key: fine for your own watch, not for passing the file on.
- **Device tests.** The previous 2.0 version was tested on One UI 8. This release needs testing on Wear OS 7.
- **Version 2.0 was looked at on one watch, by eye.** Offline it passed the generator, reference, schema and budget checks and the preview renders. Not checked one by one on the watch: the new settings in the editor, frame rate and battery drain. Version 1.x was used daily; its tap zones, complications, always-on display, weather and presets were seen working. Two constructs have not been confirmed on the Samsung runtime: a setting read inside a `Condition` (the weather backdrop uses it to choose between the still frame and the moving one) and the dashed ring of an empty complication. If the first fails, the backdrop is missing or does not move; if the second fails, the ring is solid. Nothing else depends on them.
- **Sprites.** The Shadowcoat generator is included. The hood uses pre-rendered artwork when the separate source is absent.
- Keep `local.properties` and signing keys out of Git.

## Install

[Install the standalone watch face](docs/INSTALL.md)

## How it works

Tools in `tools/` generate the XML, strings, images and fonts. Gradle packages them in the standalone `:watchface` module.

## Battery

In the 2.1 offline model the default uses 74 draws and 9.01% of a white screen. Saver uses 34 and 6.80%. The following measurements refer to 1.x and 2.0.

`tools/measure.py` estimates the cost from the XML. It is a model built on the preview renderer, not a measurement on the watch.

- Draw operations per frame, default settings: 171 in 1.x, 101 in 2.0.
- Self-running animations in economy mode: 21 in 1.x, 0 in 2.0.
- Lit screen area: 61.2 % to 47.2 %. Estimated OLED current: 12.84 % to 9.34 % of a white screen.
- Always-on display, default theme: 1.93 % to 1.76 %. The worst theme went from 4.20 % (Mono) to 2.61 % (High contrast).
- The Saver preset: 29 draw operations, 6.53 % estimated current.
- Measured on the watch, 1.x only (2026-11-16): economy mode about 1 frame per second, about 5 % of one core, 32 MB; live mode 23 frames per second, 87 % of one core, 57 MB.
- Version 2.0 has not been measured on a watch. With seconds off, the Chase ring or the Saver preset the XML has no per-second source; how often the Samsung runtime really redraws was not measured.

Method and the full tables: [docs/BATTERY.md](docs/BATTERY.md).

## Checks

All checks run offline, except the schema download.

```powershell
python tools/gen_watchface.py --check   # generated files match the generator
python tools/check_refs.py              # 111 PNG, 3 TTF, 130 strings, 8 slots, 19 settings, 20 presets
python tools/measure.py --check         # 10 budget limits, 0 sensors
ruff check tools                 # lint
python tools/prepublish.py --check      # no LAN addresses, profile paths or image metadata
gitleaks git --config .gitleaks.toml --redact   # secrets in the commits; also a pre-commit hook
```

The Watch Face Format v5 schema check (`Xerces` and `tools/ValidateWff.java`) is described in [docs/BUILD.md](docs/BUILD.md). CI runs these checks on every push to `main` and on pull requests (`.github/workflows/check.yml`, jobs `secrets` and `check`). The job that builds the APK runs only when started by hand.

## Repository layout

```text
watchface/            the face module: generated resources, Gradle build
tools/                generators, preview renderer, checks, budget, released.json
docs/                 FEATURES, BATTERY, INSTALL, BUILD, STATUS; img/ holds the pictures
.github/workflows/    check.yml
```

The pictures in `docs/img/` are renders of `tools/preview.py` with invented data.

| Document | Topic |
|---|---|
| [docs/FEATURES.md](docs/FEATURES.md) | layout, wolf, settings, presets |
| [docs/BATTERY.md](docs/BATTERY.md) | budget, measurements, estimates |
| [docs/INSTALL.md](docs/INSTALL.md) | first install and updates |
| [docs/BUILD.md](docs/BUILD.md) | build, generators, rules for edits |
| [docs/STATUS.md](docs/STATUS.md) | what is verified and what is not |

Each document has a Russian twin with the `.ru.md` suffix.

## Fan art

The wolf, Nocturne, is fan art inspired by Death from DreamWorks Animation's *Puss in Boots: The Last Wish* (2022). This project is not affiliated with or endorsed by DreamWorks Animation. No frames, models, textures or sound from the film are used: the sprites are pixel art drawn by code.

## Changelog

[CHANGELOG.md](CHANGELOG.md).

## Licence

[PolyForm Noncommercial 1.0.0](LICENSE): source-available, not open source in the OSI sense. You may use, change and share it for any non-commercial purpose, forks included, as long as the [NOTICE](NOTICE) line comes along. Selling it or using it commercially is not allowed. The Tektur font is under the SIL Open Font License 1.1 (see NOTICE). Contributions: [CONTRIBUTING.md](CONTRIBUTING.md).

## Security

See [SECURITY.md](SECURITY.md).
