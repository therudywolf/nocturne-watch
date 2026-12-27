# Status

**English** · [Русский](STATUS.ru.md)

## CYBER 2.1 · 2026-12-27

This version targets WFF 5 on Wear OS 7 / One UI 9 Watch (API 37). It includes 20 presets, 24 palettes and 8 slots. Data providers depend on installed apps. Settings migration, editing and battery life still need device tests. See [features](FEATURES.md).

## Historical 2.0 checks

Updated 2026-12-09, version 2.0.0.

## What is here

| Part | State |
|---|---|
| Watch face generator (`tools/gen_watchface.py`): 13 settings, 18 themes, 10 presets | builds, checked offline |
| Preview renderer and documentation pictures (`tools/preview.py`, `tools/docs_images.py`) | work without a watch |
| CI (`.github/workflows/check.yml`) | jobs `secrets` and `check` run on every pull request and on a push to `main`; job `apk` is manual and has not run yet |

## Checked on a watch

One watch: Galaxy Watch8 Classic 46 mm (SM-L505F), One UI 8 Watch (Wear OS 6). Version 1.x:

- tap zones, the three complication slots with Samsung Health, weather and calendar sources;
- the always-on display, the moving weather backdrop of live mode, the wolf's blink and howl, the
  presets;
- frame rate, CPU and memory, measured with ADB on 2026-11-16: economy mode about
  1 frame per second, about 5 % of one core, 32 MB; live mode 23 frames per second, 87 % of one core,
  57 MB.

Version 2.0 was visually checked on one watch on 2026-12-09. Individual features were not tested separately.

A crash on changing settings was found on the watch: a setting nested inside another setting's option
brings down the Samsung watch face runtime. The generator no longer nests settings, and
`tools/check_refs.py` fails if one appears.

## Not checked

- **Version 2.0, item by item.** Offline it passed the generator, reference, WFF v4 schema and battery
  budget checks and the preview renders; on the watch it was only looked at. Not gone through one by
  one: the settings "Bezel ticks", "Date format", "Always-on display" and "Weather backdrop", the
  digit styles "CRT" and "Theme colour", nine themes, three eye colours, four presets, the rebuilt
  roller digits.
- **How often the watch really redraws.** With seconds off, the "Chase" ring or the "Saver" preset the
  face has no per-second data source. Whether the Samsung runtime then redraws once a minute was not
  measured. The 2.0 figures in [BATTERY.md](BATTERY.md) are offline estimates.
- **Two constructs that have not been confirmed on the Samsung runtime.** The first is a setting read
  inside a `Condition` expression: the weather backdrop uses it to choose between the still frame and
  the moving layer. The moving backdrop seen on the watch came from earlier 1.x builds, which did not
  use this construct. The still frame shipped in the last 1.x build, and nobody has confirmed by eye
  that it is drawn. If the runtime does not evaluate the construct, the backdrop is missing or does
  not move.
  The second is dash intervals on an ellipse (the ring of an empty complication): if it fails, the ring
  is solid.
- **Other watches.** The layout is made for a round 438x438 screen. Nothing else was tried.

## Known limits

- There is no prebuilt APK. A build signed with the local debug key is for your own watch only.
- The wolf sprites are drawn by a generator that is not in this repository. Its output is committed, so
  the face builds without it; changing the wolf needs that generator.

## What would help

- A report of 2.0 on a Galaxy Watch8 or another Wear OS 6 watch: what you see, with a synthetic or
  cropped screenshot that shows no calendar entries or health values.
