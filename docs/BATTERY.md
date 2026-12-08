# Battery

**English** · [Русский](BATTERY.ru.md)

The default face has no per-frame data source and no animation that runs by itself. This page says how that is built, what it costs, and which numbers were measured on a watch and which are offline estimates. The two kinds are kept apart on purpose.

## Short version

- Measured on a watch: version 1.x only, one session, 2026-11-16.
- Version 2.0 has not been measured on a watch.
- The 2.0 numbers below come from `tools/measure.py`. That tool is a model built on the preview renderer. It reads the XML, not a battery.
- Longest battery life: the "Saver" preset (or seconds set to "No seconds (most frugal)"), and always-on set to "Dimmer (saves battery)". Keep "Live effects" off.

## Design

The face is built so that the default (economy) tree cannot keep the screen redrawing. In economy mode the face does not have:

- any per-frame data source (0 outside live mode);
- any per-second data source outside the chosen seconds style and live mode (0);
- any per-second source at all when seconds are off (0);
- any animation that runs by itself on a clock (0 in economy mode);
- any sensor: no heart-rate or accelerometer sources, no gyro (0 places). Heart rate arrives through the Samsung Health complication.

Motion for looks (pulsing glows, moving weather) sits in a separate branch of the tree that exists only when "Live effects" is on. The full design is in [BUILD.md](BUILD.md), section "Economy and live".

What the budget forbids is spelled out in `BUDGET` in `tools/measure.py`. `python tools/measure.py --check` exits with 1 when any limit is exceeded. CI runs it on pushes to `main` and on pull requests.

| Budget item | Limit |
|---|---|
| `frame_sources_outside_live`: per-frame sources outside live mode | 0 |
| `second_sources_outside_seconds`: per-second sources outside live mode and outside the seconds styles | 0 |
| `second_sources_without_seconds`: per-second references left in the tree for the cases without seconds ("No seconds", "Chase", the "Saver" preset) | 0 |
| `timed_animations_in_economy`: animations that run by themselves in economy mode | 0 |
| `sensors`: heart-rate and accelerometer sources, gyro | 0 |
| `screen_oled_pct`: estimated OLED current of the normal screen, default settings, share of a white screen | 10.5 |
| `aod_lit_pct`: lit pixels in the always-on display, worst theme, digit style or always-on style, percent | 15.0 |
| `aod_oled_pct`: estimated OLED current in the always-on display, worst theme, digit style or always-on style, share of a white screen | 3.0 |
| `draws_per_frame`: shapes, images and texts drawn per frame, default settings | 120 |
| `scene_images_mb`: scene images in memory, width x height x 4 bytes, MB | 3.2 |

The current 2.0 values, from the measurement run: 0, 0, 0, 0, 0; 9.34; 11.3; 2.61 (theme "High contrast"); 101; 2851 KB.

## Economy and live

| | Economy (default) | Live ("Live effects" on) |
|---|---|---|
| Pulsing glows, moving weather | no, still frame | yes |
| Per-frame sources | none | yes |
| Animations running by themselves | none (0) | 16 animations in the live branch |
| Weather backdrop | still frame of the same tiles | moving layers |

In 2.0 the pulses of live mode run at 8 frames per second (`LIVE_FPS`). Another 22 animations start when data arrives, not by a clock. One style, "Smooth comet (uses battery)", runs at 30 frames per second and redraws without a stop while the screen is on. It is a choice you make by hand; it is off by default.

Live mode is off by default.

## Charge thresholds

- At 30 % and below, not charging: live mode freezes. "Smooth comet" steps like an ordinary seconds ring.
- At 15 % and below, not charging: the decorations go out (grid, glows, glitch copies of the digits). Everything you read stays. Fewer pixels are lit.
- While charging, neither rule applies.

## Always-on display

The digits in the always-on display are drawn on every other row, like a CRT. Three styles, set in the face editor:

- "Time, date and eyes" (default);
- "Dimmer (saves battery)": a black veil over the whole screen;
- "Time only".

Estimated OLED current in the always-on display, share of a white screen. This is the offline model, not a measurement:

| Theme | % | Theme | % | Theme | % |
|---|---|---|---|---|---|
| Cyberpunk | 1.76 | Blood | 1.28 | Synthwave | 2.48 |
| Vaporwave | 2.60 | Ice · Hati | 2.56 | Matrix | 1.63 |
| Amber | 2.11 | Candle (night) | 1.52 | Mono | 2.54 |
| Edgerunner | 2.46 | Toxic | 2.30 | Moonlight | 2.47 |
| Ultraviolet | 2.20 | Teal | 2.19 | Sakura | 2.56 |
| Sunset | 1.78 | Colour-blind safe | 1.75 | High contrast | 2.61 |

By style: "Time, date and eyes" 1.76, "Time only" 1.47, "Dimmer" 0.62. The digit style does not change the always-on figure (1.76 for each of the five). At most 11.3 % of the circle is lit (default theme). The Google limit for the always-on images is 10 MB; the face has 12 images in the always-on display, 401 KB.

The presets do not change the always-on style. Set it yourself.

## Before and after

Version 1.x against 2.0, same tool, same method (`tools/measure.py`, offline estimate; not a measurement on a watch). Default settings unless noted.

| | 1.x | 2.0 |
|---|---|---|
| Draw operations per frame | 171 | 101 |
| Self-running animations in economy mode | 21 | 0 |
| Per-second sources outside the seconds ring and live mode | 21 | 0 |
| Lit area of the screen | 61.2 % | 47.2 % |
| Estimated OLED current, share of a white screen | 12.84 % | 9.34 % |
| Roller digits: draw operations | 195 | 115 |
| Roller digits: masks | 12 | 2 |
| Always-on display, default theme | 1.93 % | 1.76 % |
| Always-on display, worst theme | 4.20 % (Mono) | 2.61 % (High contrast) |
| Scene images in memory | 4194 KB | 2851 KB |

The "Saver" preset (new in 2.0): 29 draw operations per frame, 6.53 % estimated current.

### Cost of the options

Estimates for 2.0, default settings with one change each. "Redraw" is how often the screen changes according to the XML.

| Case | Draw operations | Lit area | Current | Redraw |
|---|---|---|---|---|
| Default | 101 | 47.2 % | 9.34 % | second |
| Seconds: ticks | 131 | 46.9 % | 9.27 % | second |
| No seconds | 99 | 46.9 % | 9.16 % | minute |
| Chase | 104 | 47.6 % | 9.34 % | minute |
| Digits: roller | 115 | 47.9 % | 11.05 % | second |
| Digits: classic | 98 | 47.2 % | 17.81 % | second |
| Digits: CRT | 98 | 45.1 % | 6.78 % | second |
| Background: clean | 64 | 46.1 % | 9.32 % | second |
| Preset "Saver" | 29 | 42.8 % | 6.53 % | minute |
| Rain | 103 | 48.3 % | 9.34 % | second |
| Live effects | 104 | 61.9 % | 9.41 % | second |
| Live effects, rain | 107 | 63.0 % | 9.43 % | per frame |

Two readings. First, "Classic" digits are the most expensive on the normal screen in this model (17.81 % against 9.34 %), and "CRT" digits the cheapest (6.78 %). Second, with seconds off, with the "Chase" ring or with the "Saver" preset, the active tree has no per-second source, so the face has no reason to redraw more than once a minute. That is a property of the XML. How often the Samsung runtime really redraws was not measured.

## Measured on a watch

Tool: `tools/watch_perf.py` over ADB. Version 1.x, 2026-11-16.

| Mode | Frames per second | CPU, one core | Runtime memory |
|---|---|---|---|
| Economy | about 1 | about 5 % | 32 MB |
| Live | 23 | 87 % | 57 MB |

That is all. These numbers describe 1.x. Version 2.0 changed the tree: pulses at 8 frames per second, a still weather frame in economy mode, new seconds styles. **2.0 was not measured on a watch.** Any claim of a gain on the watch itself, in hours of battery life or in percent, would be a guess.

## What is measured and what is estimated

| Number | Where it comes from | Status |
|---|---|---|
| Frames per second, CPU, memory of 1.x | `watch_perf.py`, real watch, 2026-11-16 | measured |
| Everything about 2.0 in the tables above | `measure.py`, model on the preview renderer | offline estimate |
| Draw operations, masks, scene images, sensors | counted from the XML and the files | exact for the XML, not for the watch |
| "Estimated OLED current", "lit area" | preview render, subpixel brightness raised to a power of 2.2 | estimate; white costs about three times pure red |
| Redraw once a minute with seconds off | reading of the XML | property of the XML, not observed |
| Battery life in hours | nowhere | not measured |

## Measure it yourself

Offline, no watch:

```powershell
python -X utf8 tools/measure.py                       # full table
python -X utf8 tools/measure.py --check               # compare to the budget, exit 1 on a breach
python -X utf8 tools/measure.py --json tools/out/measure.json --aod-png tools/out/aod.png --theme ice
```

`--json` saves the raw numbers. `--aod-png` saves a render of the always-on display; `--theme` picks the theme for that render (default Cyberpunk).

On a watch, over ADB:

```powershell
python -X utf8 tools/watch_perf.py --serial <WATCH_IP>:<PORT> --secs 24 --label economy
```

Rules for a fair run:

- The face must be active and on the screen, not covered by an app.
- The script only reads (`dumpsys`, `/proc`) and presses a wake key every 4 seconds.
- Compare variants one after another. Weather and calendar events change the load; in live mode rain adds a layer that moves every frame.
- Change one setting at a time and give each variant a `--label`.

It prints frames per second, CPU as a share of one core, frame time at the 50th and 90th percentile, GPU caches (images and scratch layers) and process memory. It does not measure battery drain. For that, compare the charge over several hours with two settings on the same day, and treat the result as your own measurement.

## For the longest battery life

1. Apply the "Saver" preset: clean background, no seconds, CRT digits, no bezel ticks, no weather backdrop, no glitch. Or at least set seconds to "No seconds (most frugal)" or "Chase: Hati & Moon (frugal)".
2. Set always-on to "Dimmer (saves battery)". The presets do not do this.
3. Keep "Live effects" off, and do not use "Smooth comet".
4. A theme with a dim accent costs less in the always-on display: in the table, "Blood" and "Candle" are lowest.
