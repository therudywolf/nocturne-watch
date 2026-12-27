# Changelog

## [3.0.0] - 2026-12-27

### Added

- Choose Classic, Ultra, Terminal, Shadow, Midnight, Sport or Essential from the
  20 presets. They share the same watch face and complication slots. Six new digit
  options add different typefaces and metric frames. The original 2.0 preset remains.
- Nocturne reacts to charging, night, rain, a full moon and the daily step goal.
  Reactions use short sequences. The watch face does not detect walking or inactivity.

### Changed

- Reduced redraws, limited wake effects and kept seconds and continuous motion off in
  the seven featured presets. Updated the generator, resources and previews.
- Preserved existing setting IDs, option order and slot IDs. Seven presets have new
  names and values. Select CYBER Classic to apply its defaults after updating.
- The public build produces the standalone watch face. Install it following
  [the installation guide](docs/INSTALL.md). Hardware checks remain outstanding.

## [2.1.0] - 2026-12-27

### Added

- CYBER 2.1 targets WFF 5 and Wear OS 7 (API 37). It adds adaptive poses, ear and walking
  animations, dynamic complication slots, contextual settings, 24 palettes, 20 presets
  and a dim time-only AOD. The previous Wear OS 6 build uses WFF 4.
- Two-tone and Horizon digits, independent weather and side gauges, adaptive rain forecasts,
  remaining steps and unread notifications. Quiet hides the top complications.
- CYBER has a seated Shadowcoat sprite, side gauges, weather rows, five extra complication
  slots, and an Original 2.0 preset. Offline tests and format validation passed.
  Installation and battery life still need checking on a watch.

### Fixed

- Reduced memory used by animation masks and separated the hood's eye and mouth touch targets.
  At low charge, Live decorations and one-shot reactions stop while off the charger.
- Saver now turns off Live effects even when they were on before switching presets. Other presets
  do not turn them back on. Checked offline, not on a watch.

## [2.0.0] - 2026-12-09

The first public version. Built and checked offline (generator, references, WFF v4 schema, battery
budget, preview renders). A visual check was performed on one watch.
Remaining checks are listed in [docs/STATUS.md](docs/STATUS.md).

### Added

- Settings: **Bezel ticks** (all sixty, hours only, none), **Date format** (day.month or month/day),
  **Always-on display** (time, date and eyes; dimmer; time only), **Weather backdrop** (switch).
- Digit styles **CRT** (every other row lit, the cheapest on an OLED screen) and **Theme colour**.
- Nine themes: Edgerunner, Toxic, Moonlight, Ultraviolet, Teal, Sakura, Sunset, Colour-blind safe,
  High contrast. Eighteen in total.
- Three eye colours: Gold, Hot pink, Ice. Nine in total.
- Four presets: Edgerunner, Eclipse, Fenrir, Saver. Ten in total.
- English is the default language of the face. Russian is a translation.
- `tools/measure.py --check`: a budget of ten limits (per-frame and per-second data sources outside
  live mode and the seconds ring, self-running animations in economy mode, sensors, lit area and
  estimated OLED current of the screen and of the always-on display, draw operations per frame, image
  memory). CI fails when one is exceeded.
- `tools/gen_watchface.py --check` (the committed resources match the generator), `tools/released.json`
  (ids of released settings and options are frozen, new ones are appended), `tools/prepublish.py`
  (no home-network addresses, profile paths or image metadata in the tree).
- LICENSE (PolyForm Noncommercial 1.0.0), NOTICE, CONTRIBUTING, issue and pull request templates.

### Changed

- The watch face generator is rewritten. In economy mode (the default) nothing outside the seconds ring
  ticks every second, and no animation runs by itself: 21 such animations and 21 such data sources in
  1.x, none now.
- With seconds "No seconds", the "Chase" ring or the "Saver" preset the active part of the face has no
  per-second data source at all.
- Offline estimates of `tools/measure.py`, 1.x against 2.0 with default settings: draw operations per
  frame 171 to 101, lit area of the screen 61.2 % to 47.2 %, estimated OLED current 12.84 % to 9.34 %
  of a white screen, image memory of the scene 4194 KB to 2851 KB.
- Always-on display: estimated OLED current of the most expensive theme 4.20 % to 2.61 %.
- Roller digits use 2 masks instead of 12 and 115 draw operations instead of 195.
- The battery number has no percent sign; it changes colour while charging and at low charge.
- "Wolf moods" and "Night mode" are switched by opacity expressions, not by settings nested inside the
  live-mode setting: nested settings crash the Samsung watch face runtime.
- Animated weather, glitch and howl frames are stored at reduced resolution and stretched.
- Documentation is in English and Russian; pictures moved to `docs/img/`.

### Removed

- The percent icon and seven unused howl frames.

## [1.0.0] - 2026-12-05

The last private version, used daily on a Galaxy Watch8 Classic 46 mm (One UI 8 Watch, Wear OS 6).

- Watch Face Format v4 face for round 438x438 screens, generated by Python tools; the generated
  resources are committed.
- Layout: seconds ring at the bezel, an arc for the next event or a three-hour forecast, date, time, a
  status line (battery, Moon phase, weather) and two circles (heart rate, steps with a goal arc). Tap
  zones open the calendar, alarm, battery, music and weather. The circles and the arc accept any
  complication source.
- The wolf blinks on wrist raise and on tap, howls at the start of every hour, has moods that depend on
  charge and the step goal, brighter eyes at night and a snow cap while it snows.
- Weather on the background: a still frame in economy mode, animation in live mode; live mode freezes
  below 30 % charge.
- Seven seconds styles including "Chase" (the Moon as the hour hand, the wolf Hati as the minute hand,
  an eclipse when they meet), three digit styles, nine themes, six eye colours, three backgrounds, six
  presets, a rain-soon hint.
