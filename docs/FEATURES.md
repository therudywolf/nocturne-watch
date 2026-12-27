# Features

**English** · [Русский](FEATURES.ru.md)

## CYBER with Shadowcoat #52 · 2.1

Version 2.1 for Wear OS 7 (One UI 9 Watch, API 37) has 19 settings, 20 presets, 24 palettes and 8 complication slots. Choose Nocturne
for the seated wolf or Original 2.0 for the hood and wider digits. Previous choices can
survive an update. Select data providers in the watch face editor.

- Switch off the side instruments for wider digits without losing the selected status row. The left gauge shows battery. The right side supports step progress, total or remaining steps, precipitation chance, UV index, unread notifications or no gauge.
- Two-tone colours hours and minutes independently. Horizon splits the digits horizontally. Both follow the watch's time format.
- Adaptive weather shows the first precipitation expected in the next three hours without replacing the calendar. The temperature has its own field. Other options include a two-hour forecast, daily range, moon, compact row and hidden row. A rain cloud indicates precipitation probability. Missing weather shows a dash.
- Quiet hides the event and both badges beside the date (slots 3, 4, 5). Other layouts can show a forecast when the calendar is empty.
- Coast pairs cobalt minutes with notifications and adaptive weather. Dusk combines wide digits, the Moon and adaptive poses. Copper shows UV and the daily range. Route shows steps remaining and a forecast. Silence pairs large digits with the resting wolf.
- Nocturne · pose offers seated, hood, standing, short walk, resting, adaptive and no wolf.
- Adaptive rests at night, while charging or at 15% battery and below. Otherwise, reaching the step goal with moods enabled selects a short walk. The default is seated. There is no gait sensor.
- Reactions include ear flicks, blinking and howling. In Short walk, waking the screen or tapping the wolf triggers ten frames over 1.25 seconds. Breathing requires Live. At or below 30% off the charger, decorative reactions and Live stop. The seconds setting is independent.
- WFF 5 hides reactions for static poses and glitch for CRT. The former shadow TRUE and FALSE values correspond to seated and hood. The setting changed from a switch to a list. Verify the selection after updating.
- Trail, North, Den and Focus demonstrate new combinations. Options include a UV gauge, step count, compact or hidden weather and dim time-only AOD. Saver disables seconds, Live and reactions while preserving the chosen AOD style.

| Slot | Position | Supported use |
|---|---|---|
| 1, 2 | Large left and right circles | Heart rate and steps by default. Energy needs a compatible provider |
| 3, 4 | Either side of the date | Icon, image or short value such as phone battery from an app |
| 5 | Top arc | Next event by default |
| 6 | Below Shadowcoat | Short text |
| 7, 8 | Lower arcs | Text such as body composition or activity when available |

New slots 3, 4 and 6–8 start empty. The hood hides 6–8. Samsung Health providers and taps
still need device testing. Run `python -B tools/cyber_check.py --out tools/out/cyber` for
offline checks and renders. The full example shows simulated data in all eight slots.

## Released version 2.0.0

What the watch face "NOCTURNE // CYBER" shows, what it does when you tap it, and what you can change. Version 2.0.0, Watch Face Format v4, round 438x438 screen. All pictures are renders of `tools/preview.py` with invented data.

![Default, live rain, chase, always-on](img/hero.png)

- [Screen layout](#screen-layout)
- [Tap zones](#tap-zones)
- [Complication slots](#complication-slots)
- [The wolf](#the-wolf)
- [Weather on the background](#weather-on-the-background)
- [Seconds styles](#seconds-styles)
- [Digit styles](#digit-styles)
- [Other settings](#other-settings)
- [Themes and eye colours](#themes-and-eye-colours)
- [Presets](#presets)
- [Economy and live mode](#economy-and-live-mode)
- [What is new in 2.0](#what-is-new-in-20)

## Screen layout

The layout is sized for 438x438. The canvas is pixel for pixel the screen of the Galaxy Watch8 Classic 46 mm. The type is large: time 132 px, date 28 px, status line 26 px, complication values 28 to 32 px.

![Preview](img/preview.png)

| Where | What |
|---|---|
| Bezel ring | Sixty ticks (or hours only, or none). The seconds style runs on it. |
| Top arc | Next calendar event. With no event: the forecast for the next three hours, or the rain-soon hint. With no weather: the text `NOCTURNE  //  WOLF OS`. |
| Date | Day of the week in the watch language, then the date. |
| Time | Large digits, `hh:mm`, 12 or 24 hour as set on the watch. |
| Status line | Battery percent and icon, the Moon in its current phase, weather icon and temperature. |
| Left and right circles | Two large complication slots. Defaults: heart rate and steps. |
| Bottom | Nocturne, the wolf in a hood. |

The Moon is drawn by a bitmap font of eight phases, driven by `MOON_PHASE_TYPE`. Without weather data the status line shows `--°`.

## Tap zones

![Tap zones](img/tap-zones.png)

| Zone | Opens |
|---|---|
| Date | Calendar |
| Time | Alarm |
| Battery (left of the Moon) | Battery status |
| Moon | Music player |
| Weather (right of the Moon) | Samsung Weather |
| Top arc, left circle, right circle | The app behind the complication you chose |
| Wolf's face | The wolf blinks |
| Wolf's mouth | The wolf howls |

Zone sizes and positions are in the generated `watchface.xml`.

## Complication slots

Three slots. Ids and defaults come from `tools/gen_watchface.py`.

| Slot id | Name in settings | Place | Types | Default |
|---|---|---|---|---|
| 5 | Top arc | Arc along the top edge | long text, short text, empty | `NEXT_EVENT` (long text) |
| 1 | Left | Large circle, 92 px | short text, ranged value, goal progress, weighted elements, monochrome image, small image, empty | Samsung Health heart rate, falls back to the system `HEART_RATE` |
| 2 | Right | Large circle, 92 px | same as slot 1 | Samsung Health steps as goal progress, falls back to the system `STEP_COUNT` |

Each circle draws every type it supports: text, icon, progress (plain, to a goal, weighted) and pictures. An empty slot shows a dashed ring and a paw. A circle with a plain value gets two accent brackets on its ring.

The face reads no sensor itself: heart rate comes through the complication, and the budget check counts zero sensor places.

## The wolf

Nocturne sits at the bottom edge, partly behind the bezel.

**Blink.** The wolf blinks when you raise your wrist and when you tap its face.

**Howl.** The mouth opens at the start of every hour and when you tap it. At the start of every hour sound arcs also rise from the hood. On a full moon the mouth and the arcs play every time you raise your wrist.

**Snow cap.** A cap of snow lies on the hood while the weather reports snow (heavy snow, snow, light snow or sleet), and on 31 December and 1 January.

**Moods.** Controlled by the switch "Wolf moods". The first matching row wins.

| Condition | What changes |
|---|---|
| Watch is charging | Eyes wide open, a lightning bolt replaces the battery icon |
| Battery at 15 % or below | Closed, ember-like eyes. The battery uses the theme accent colour. Decorations switch off. |
| Step goal reached (100 %) | Grin to the ears, arc-shaped happy eyes |

With the switch off, the wolf keeps its ordinary eyes.

**Special days.** No setting, a few days a year.

| Day | What changes |
|---|---|
| Friday the 13th | Two more glitch copies of the digits appear 9 px to each side, besides the ones at 3 px. Needs "Glitch effect" on. |
| 31 October | The grin stays all day. Needs "Wolf moods" on. |
| 31 December and 1 January | Snow on the hood in any weather. Snow on the background when the weather itself draws nothing there (clear, cloudy, no data); it needs "Weather backdrop" on. On an empty top arc: `HAPPY NEW YEAR  //  WOLF OS`. |

**Night eyes.** With "Night mode (by the sun)" on, a black veil of about 41 % lies over the screen after sunset, and the wolf's eyes burn brighter through it. "Night" means the sun is down at your location according to the watch weather. Without weather data it means 22:00 to 07:00. In live mode the eyes smoulder and the wolf breathes: it rises 4 px for two seconds out of every four.

## Weather on the background

The background follows the weather from the watch (Samsung Weather). Conditions covered:

- thunderstorm (rain and lightning flashes in live mode)
- heavy rain, rain, light rain
- sleet (rain and snow together)
- heavy snow, snow, light snow
- fog
- wind
- stars on a clear night (a sparser star field under one more condition code, 14)
- snow on 31 December and 1 January, in any weather

**Economy mode (default): a still frame.** The same layers, no motion. No self-running animation, no extra redraws. The still frame is drawn about 40 % fainter than the moving one, because it sits behind the text all the time.

**Live mode: animated.** Rain and snow fall, fog and wind drift, stars twinkle, lightning flashes in a storm. Snow sways side to side. At 30 % charge and below (not charging) the face falls back to the still frame by itself.

The switch "Weather backdrop" (default on) turns the layer off in both modes.

![Themes, weather and states](img/gallery.png)

### Rain-soon hint

The hint appears when it is dry now and rain, snow, thunder or sleet is expected in any of the next three hours. Two things change:

- a drop appears on the weather icon in the status line;
- on the top arc, when no event is shown, a line such as `+2h  Snow  ·  -3°`. The hour is the first one with precipitation. The condition name comes from the watch, so it follows the watch language. The hours are written with a Latin `h` on purpose: the Cyrillic letter reads like a 4 in this font at this size.

With no event and no coming rain, the arc shows `+1h 5°  ·  +2h 6°  ·  +3h 6°` (example values).

## Seconds styles

Setting "Seconds", 7 styles. Default: Comet.

| Name | What it does |
|---|---|
| Comet | A bright head with a glowing tail goes round the bezel, one step per second. |
| Radar | A translucent beam sweeps the dial, one step per second. |
| Ticks | The ticks fill clockwise, with a head mark. |
| Pulse | A mark jumps each second and leaves a fading trail of four. |
| No seconds (most frugal) | Nothing on the ring. |
| Smooth comet (uses battery) | Comet at 30 frames per second. At 30 % charge and below it steps like the normal Comet. |
| Chase: Hati & Moon (frugal) | Hours and minutes on the ring, no seconds. |

**Chase.** Two marks run round the bezel. The Moon, a ring with a dot, is the hour hand. Hati, a wedge with a tail, is the minute hand. In the myth, the wolf Hati chases the Moon across the sky. The ring changes once a minute.

**The eclipse.** When Hati catches the Moon, the two hands come within 4 degrees of each other. That happens 11 times in 12 hours. For about a minute and a half the Moon fills with the accent colour and Hati disappears. Then the chase goes on.

"No seconds" and "Chase" leave nothing in the XML that changes more often than once a minute. How often the Samsung runtime really redraws was not measured.

![Digits, chase, eclipse, rain hint, night, always-on variants](img/modes.png)

## Digit styles

Setting "Digits", 5 styles. Default: Neon. The glitch effect (see below) applies to every style except CRT.

| Name | What it looks like |
|---|---|
| Neon | Digits filled with the theme accent, a white highlight on the upper part, scanlines. |
| Roller | Each digit is a ribbon from 0 to 9. It rolls to the new digit with a bounce, like a mechanical counter. Moves once a minute, for half a second. |
| Classic | Plain text-colour digits. |
| CRT (frugal) | Every other row of the digits is lit. About half the lit pixels, a look of an old tube. The same shape is used in always-on mode. |
| Theme colour | Solid digits in the theme accent. |

## Other settings

Open them with a long press on the face, then Customize, or in Galaxy Wearable. Names are exactly as in the face.

| Setting | Options | Default |
|---|---|---|
| Theme | 18 palettes, see below | Cyberpunk |
| Nocturne's eyes | 9 colours, see below | Blood |
| Background | Dot grid, Scanlines, Clean | Dot grid |
| Seconds | 7 styles | Comet |
| Digits | 5 styles | Neon |
| Bezel ticks | All sixty, Hours only, None | All sixty |
| Date format | Day.month — 16.11, Month/day — 11/16 | Day.month — 16.11 |
| Always-on display | Time, date and eyes; Dimmer (saves battery); Time only | Time, date and eyes |
| Live effects (use battery) | switch | off |
| Weather backdrop | switch | on |
| Glitch effect | switch | on |
| Wolf moods | switch | on |
| Night mode (by the sun) | switch | on |

13 settings in all: 8 lists and colours, 5 switches. Besides these, the editor has the three complication slots and the presets.

**Bezel ticks.** At 12, 3, 6 and 9 o'clock the ticks always use the theme accent colour. They are the landmarks for the seconds ring and for Chase.

**Glitch effect.** A cyan and a red copy of the time sit 3 px to each side of the digits, and one short burst plays when you raise your wrist. The copies switch off at 15 % charge and below.

**Always-on display.** "Time, date and eyes" shows the digits on every other row, the date, and the wolf's eyes. "Dimmer" lays a black veil over all of it (about 62 % of the brightness). "Time only" hides the date and the wolf. Black pixels do not light on an OLED.

## Themes and eye colours

18 themes. Each has five colours: accent, data, text, muted, panel.

![All 18 themes](img/themes.png)

| Id | Name |
|---|---|
| cyber | Cyberpunk |
| blood | Blood |
| synth | Synthwave |
| vapor | Vaporwave |
| ice | Ice · Hati |
| matrix | Matrix |
| amber | Amber |
| candle | Candle (night) |
| mono | Mono |
| edge | Edgerunner |
| toxic | Toxic |
| moon | Moonlight |
| violet | Ultraviolet |
| teal | Teal |
| sakura | Sakura |
| sunset | Sunset |
| okabe | Colour-blind safe |
| hicon | High contrast |

Candle has no blue in its accent and data colours, for the night. Colour-blind safe uses the Okabe-Ito pair of colours. No theme uses white as its accent: a white pixel costs about three times the current of a pure red one on an OLED.

9 eye colours: Blood, Ember, Neon, Violet, Toxic, Ghost, Gold, Hot pink, Ice.

## Presets

10 presets set the look in one tap, in the face settings or in Galaxy Wearable. Default: Nocturne. A preset sets theme, eyes, background, seconds, digits, bezel ticks, weather backdrop, glitch, wolf moods and night mode. Date format and the always-on style stay unchanged. Saver also turns off Live effects. To restore them, turn them back on manually.

![The 10 presets](img/flavors.png)

| Preset | Theme | Eyes | Background | Seconds | Digits | Bezel ticks | Backdrop | Glitch | Moods |
|---|---|---|---|---|---|---|---|---|---|
| Nocturne | Cyberpunk | Blood | Dot grid | Comet | Neon | All sixty | on | on | on |
| Hati | Ice · Hati | Neon | Scanlines | Chase | Roller | All sixty | on | on | on |
| Synthwave | Synthwave | Violet | Dot grid | Comet | Neon | All sixty | on | on | on |
| Matrix | Matrix | Toxic | Scanlines | Pulse | CRT | All sixty | on | on | on |
| Candle | Candle (night) | Ember | Clean | Ticks | Neon | Hours only | off | off | on |
| Minimal | Mono | Ghost | Clean | No seconds | Classic | None | off | off | off |
| Edgerunner | Edgerunner | Hot pink | Scanlines | Radar | Theme colour | All sixty | on | on | on |
| Eclipse | Blood | Ember | Clean | Chase | Theme colour | Hours only | on | off | on |
| Fenrir | Moonlight | Ice | Dot grid | Chase | Neon | All sixty | on | on | on |
| Saver | Cyberpunk | Blood | Clean | No seconds | CRT | None | off | off | on |

Night mode is on in every preset. Saver is the frugal one: no seconds, CRT digits, clean background, weather backdrop and glitch off.

## Economy and live mode

**Economy mode** is the default. The face has no per-frame sources and no per-second sources outside the chosen seconds style. Everything that moves for beauty sits in a branch of the tree that exists only in live mode.

**Live mode** is the switch "Live effects (use battery)". It adds:

- moving weather on the background;
- the wolf breathes, the eyes and the hood rim smoulder;
- a soft glow behind the time, a pulsing halo on the Moon, a pulse behind the wolf;
- lightning in a thunderstorm.

Charge thresholds:

| Charge | What happens |
|---|---|
| 30 % and below, not charging | Live mode freezes by itself. The weather turns into the still frame. Smooth comet steps like Comet. |
| 15 % and below, not charging | The wolf is sleepy. The dot grid and scanline background, glows and glitch copies switch off. What you read stays. |
| Charging | Live mode works at any charge. |

Measurements and estimates, and what is and is not measured on a watch, are in [BATTERY.md](BATTERY.md).

## What is new in 2.0

- New settings: bezel ticks, date format, always-on style, weather backdrop.
- New digit styles: CRT and Theme colour.
- Nine new themes: Edgerunner, Toxic, Moonlight, Ultraviolet, Teal, Sakura, Sunset, Colour-blind safe, High contrast.
- Three new eye colours: Gold, Hot pink, Ice.
- Four new presets: Edgerunner, Eclipse, Fenrir, Saver.
- Chase: Hati & Moon, with the eclipse.
- The setting "Weather backdrop", which switches the weather layer (still frame and animation) on and off.
- The rain-soon hint: a drop on the weather icon and a line on the top arc.
- English by default, with a Russian translation.
- Battery budget checks in `tools/measure.py --check`.

See [Status](STATUS.md) for the version 2.0 checks.
