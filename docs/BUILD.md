# Build and develop

**English** · [Русский](BUILD.ru.md)

NOCTURNE // CYBER 3.0.0 targets the round 438 × 438 display on Galaxy Watch8 Classic, Wear OS 7 / One UI 9 Watch (API 37), Watch Face Format 5. The repository ships source and resources for one module, `:watchface`. Display, interaction and battery life on this device are unverified.

## Build the watch face

Use JDK 17, Android SDK Platform 37.0 and Build Tools 36.0.0. Set `ANDROID_HOME` to the SDK directory. Run the wrapper from the repository root. The first run downloads Gradle and dependencies.

| Platform | Command |
|---|---|
| Windows (PowerShell) | `.\gradlew.bat --no-daemon :watchface:assembleRelease` |
| Linux / macOS | `./gradlew --no-daemon :watchface:assembleRelease` |

The XML, images and fonts are included. A clean checkout needs no Python step to build. Look in `watchface/build/outputs/apk/release/` for the local output. Keep binaries, signing material and local configuration out of Git.

## Checks

Use Python 3.12 in a virtual environment. Run these commands from the repository root. On systems where the interpreter is named `python3`, substitute it for `python`.

```powershell
python -m pip install -r requirements.txt
python -m compileall -q tools
python -m ruff check tools
python -X utf8 tools/gen_watchface.py --check
python -X utf8 tools/check_refs.py
python -X utf8 -B tools/test_companion_v3.py
python -X utf8 -B tools/cyber_check.py
python -X utf8 tools/measure.py --check
python -X utf8 tools/prepublish.py --check
```

- `gen_watchface.py --check` compares the generated scene and both string files byte for byte without rewriting them. `check_refs.py` checks resources, nesting, translations and compatibility with `tools/released.json`.
- Version 3.0.0 has 8 complication slots, 19 settings, 24 themes and 20 presets. The `refs:` summary also counts resources (153 images, 5 fonts and 138 strings).
- `test_companion_v3.py` checks the adaptive wolf, including its bounds and reactions. `cyber_check.py` exercises the scene, tap targets, presets, missing weather data and power modes.
- `measure.py --check` enforces the [battery and memory budget](BATTERY.md), including the transition from Live to Saver. It estimates display load. Only a device test can establish battery life.
- `prepublish.py --check` checks required files, local paths, private addresses, image metadata and forbidden binaries. Review the diff and attachments separately for personal information.

## Regenerate resources

Change the generator and include the corresponding generated output. For layout or text changes, start at `gen_watchface.py`. Run `make_assets.py` first only when changing artwork, font subsets or `tools/assets.json`. Keep the dependency versions in `requirements.txt` so raster and font output stays reproducible.

```powershell
python -X utf8 tools/make_assets.py
python -X utf8 tools/gen_watchface.py
python -X utf8 tools/preview.py --flavor-icons
python -X utf8 tools/preview.py -o watchface/src/main/res/drawable/preview.png
```

The last two commands refresh preset icons and the picker preview. Run the checks again after regeneration. `tools/fsio.py` preserves unchanged files.

## Preview without a watch

```powershell
python -X utf8 tools/preview.py                                   # default settings -> tools/out/preview.png
python -X utf8 tools/preview.py --ambient --set aod=dim -o tools/out/aod.png
python -X utf8 tools/preview.py --theme ice --eyes neon --set secs=chase --set digits=roller
python -X utf8 tools/preview.py --state low --weather 6 --night   # battery 12 %, rain, night
python -X utf8 tools/preview.py --taps --lang ru                   # tap zones, Russian system data
python -X utf8 tools/preview.py --src DAY=13 --src WEATHER.HOURS.2.CONDITION=7 --no-event
```

Options:

| Option | Meaning |
|---|---|
| `--ambient` | always-on display |
| `--theme`, `--eyes`, `--bg` | the same as `--set theme=...` and so on |
| `--set id=value` | any setting, repeatable (`secs=pulse`, `digits=roller`, `live=TRUE`) |
| `--state` | `default`, `charging`, `low` or `goal` |
| `--weather N` | `WEATHER.CONDITION`: 6 rain, 7 snow, 9 thunderstorm, 3 fog, 1 clear |
| `--night` | night (stars when the sky is clear) |
| `--src NAME=value` | override any data source: date, time, forecast |
| `--taps` | draw the tap zones |
| `--no-event` | empty calendar, so the forecast shows on the arc |
| `--lang en\|ru` | language of the invented system data |
| `--flavor-icons` | draw the preset icons into `drawable` |
| `-o` | output file (default `tools/out/preview.png`) |

The renderer uses synthetic data. It approximates arc text and displays one frame of an animation. Use the same settings, data and scale for before and after comparisons.

## How the face is put together

`tools/gen_watchface.py` builds the WFF tree with `tools/wffxml.py`. In `scene()`, the backdrop and weather sit behind the wolf, seconds, date and time. The alarm target, instruments, weather strip and complications follow. The night overlay and always-on display (AOD) masks come last. `wolf_block()` delegates the automatic pose to `tools/companion_v3.py`.

### Economy and Live

Live defaults to off. `motion(make)` selects the animated branch only when Live is enabled and either the charge is above 30% or the watch is charging. At 15% or less off the charger, `LOWBAT` reduces decoration. Keep per-frame sources and continuously running animations out of economy mode.

Saver and all seven CYBER designs set `live=FALSE`. Saver also disables seconds and reactions. Start with Live and smooth seconds enabled, select Saver and check both the normal display and AOD.

The seven designs reuse existing preset IDs within the 20 available slots. All seven select the short date format. CYBER Classic uses `nocturne`. The ID `classic` still selects Original 2.0.

| CYBER design | Preset ID | AOD |
|---|---|---|
| Classic | `nocturne` | `scan` |
| Ultra | `north` | `scan` |
| Terminal | `matrix` | `scan` |
| Shadow | `dusk` | `scan` |
| Midnight | `den` | `dim` |
| Sport | `trail` | `scan` |
| Essential | `silence` | `eco` |

### Settings and translations

- `user_configurations()` defines the lists, switches and colours. The 19 settings plus `Flavors` occupy all 20 entries. The preset list is also full. Extend existing choices and preserve released IDs, types, option order, preset order and slots.
- In the scene use `list_cfg` or `bool_cfg`. Nesting a configuration inside another option can crash the Samsung editor. Use a Boolean expression for a second condition. `check_refs.py` rejects unverified list comparisons.
- Keep the keys in `STRINGS_EN` and `STRINGS_RU` identical. Use `<id>_label`, `<id>_<option>` and `flavor_<id>`. The generator writes `values/strings.xml` and `values-ru/strings.xml`.
- To add a theme, append its ID and five colours to `THEMES` (accent, data, text, muted, panel) and add both `theme_<id>` labels. Preview normal and ambient modes. The worst AOD theme must stay within 3% of full-white current and 15% lit pixels.

## CI and schema validation

[check.yml](../.github/workflows/check.yml) runs on changes to `main`, pull requests and manual dispatch. The `secrets` job runs Gitleaks on the event's commits, falling back to the full history on manual runs or when the previous commit is unavailable. The `check` job runs the source checks and validates the XML against Google's WFF 5 schema with Xerces (XSD 1.1). The workflow pins the schema revision and verifies the validator JAR by SHA-256. Only manual runs include the `apk` job. It builds locally on the runner and uploads no package.

For a local schema check, use the same JAR and schema tree as CI. Set `WFF_VALIDATOR` to the JAR path and `WFF_SCHEMA` to the path of `documents/5/watchface.xsd`. In PowerShell run

```powershell
java -cp "$env:WFF_VALIDATOR" tools/ValidateWff.java "$env:WFF_SCHEMA" watchface/src/main/res/raw/watchface.xml
```

See [Contributing](../CONTRIBUTING.md) and [Security](../SECURITY.md). The SIL Open Font License is included for [Tektur](../tools/fonts/Tektur-OFL.txt), [Rajdhani](../tools/fonts/rajdhani/OFL.txt) and [Share Tech Mono](../tools/fonts/sharetechmono/OFL.txt).
