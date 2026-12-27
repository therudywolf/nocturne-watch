# NOCTURNE // CYBER 3.0.0 · Features

[Overview](../README.md) · **English** · [Русский](FEATURES.ru.md) · [Installation](INSTALL.md)

Long-press the active face, open **Customise** and pick a preset before fine-tuning individual settings. Presets can change several controls at once, including the always-on style. Select complication providers separately.

## Choose a preset

**Nocturne is now CYBER Classic.** It keeps the preset ID `nocturne`. If an update leaves the old layout on screen, select CYBER Classic again. **Original 2.0** is a separate choice with the hooded wolf.

Seven of the **20 presets** are CYBER designs. Each starts with seconds and Live effects off. The last column helps you find a familiar preset after an update.

| In the editor | Time and data | Wolf | Earlier name |
|---|---|---|---|
| CYBER Classic | Neon digits, dot grid, battery and step goal | Adaptive | Nocturne |
| CYBER Ultra | Wide glacier-blue layout, cards and adaptive weather | Adaptive | North |
| CYBER Terminal | Monospaced digits, scanlines, step count and two-hour forecast | Standing | Matrix |
| CYBER Shadow | Plum palette, open fields and compact weather | Standing | Dusk |
| CYBER Midnight | Warm accents, Moon row and dimmed always-on display | Resting | Den |
| CYBER Sport | Accented hours, steps remaining and daily temperature range | Short walk | Trail |
| CYBER Essential | Monochrome time, hidden status row and dim time-only display when idle | Resting without top slots | Silence |

The other 13 presets offer different starting points.

| Try | What changes |
|---|---|
| Hati · Eclipse · Fenrir | Chase ring with roller, solid or neon digits respectively. |
| Synthwave · Edgerunner | A comet against the grid or a radar beam over scanlines. |
| Candle · Minimal · Focus | A resting wolf in warm colours, a compact weather row without the wolf, or a clear space below the time. |
| Coast · Copper · Route | Unread notifications with adaptive weather, UV with daily temperatures, or steps remaining with a two-hour forecast. |
| Original 2.0 · Saver | Hood, wide digits and a comet, or CRT digits with seconds, Live effects and reactions switched off. |

## The 19 settings

The editor has English and Russian labels. Time follows the watch’s 12/24-hour preference.

| Control | Choices and behaviour |
|---|---|
| Theme | 24 palettes including High contrast. Changing the palette keeps the layout. |
| Nocturne’s eyes | Nine colours independent of the theme. |
| Background | Dot grid, scanlines or clean. Weather has a separate switch. |
| Seconds | Comet, Radar, Ticks, Pulse, No seconds, Smooth comet or Chase. |
| Digits | Neon, Roller, Classic, CRT, Theme colour, Two-tone, Horizon, Signal, Ultra, Terminal, Shadow, Midnight, Sport or Essential. |
| Bezel ticks | All 60, hours only or none. |
| Date format | Day.month, month/day or day with a short month name. |
| Always-on display | Time, date and eyes where available, a dimmer view, time only or dim time only. Enable always-on display in the watch settings. |
| Live effects | Adds motion to elements such as the weather and the seated wolf’s breathing. Off by default. |
| Weather backdrop | Shows conditions such as rain, snow, fog, wind and storms when data is available. |
| Glitch effect | Coloured outlines on supported digits. Select Signal for a burst on wake. CRT skips this effect. |
| Wolf moods | Lets conditions such as charging, night and step progress influence the wolf. |
| Night mode | Dims the active face after sunset. Without weather data it uses 22:00 to 07:00 local time. |
| Nocturne · pose | Seated, Hood, Standing, Short walk, Resting, Adaptive, No wolf or Rest · no top slots. |
| Side instruments | Battery on the left and a configurable gauge on the right. Turn off for wider time without changing the status row. |
| Right gauge | Step goal, steps today, steps remaining, precipitation chance, UV, unread notifications or battery only. |
| Status row | Current conditions with precipitation chance, two-hour forecast, daily range, battery with Moon and weather, current weather only, hidden, approaching precipitation only or adaptive weather. |
| Wolf reactions and howl | Enables short visual reactions on wake, tap or the turn of the hour, depending on pose. |
| Forecast when calendar is empty | Allows the top arc to show a forecast when the event field has no text. |

**For wider time with a forecast**, start with Ultra. To keep the styling but change the information, edit **Status row**. Selecting Ultra under **Digits** changes the digits and field styling alone. Selecting the **CYBER Ultra** preset also sets the palette, pose and weather row.

<a name="slots"></a>

## Eight complication slots

A complication is a field filled by an app or a system data source. The built-in side gauges are separate from these slots.

| ID | Position | Content |
|---|---|---|
| 1, 2 | Left and right of the wolf | Heart rate and steps by default. Support short text, images, progress, ranges and weighted values. |
| 3, 4 | Beside the date | Icon, small image or short value. Initially empty. |
| 5 | Top arc | Next event by default. Accepts short or long text. |
| 6 | Below the wolf | Short text. Initially empty. |
| 7, 8 | Lower left and right arcs | Short or long text. Initially empty. Long labels may be shortened. |

**Missing a field?** Hood hides slots 6-8. Rest · no top slots hides 3-5, including the calendar in Essential. Switch to Seated to make all eight available, then choose a provider for each empty field. Ultra, Terminal and Sport give the two main fields a card background. Shadow and Essential leave them open. The slot IDs stay the same.

**Tap targets.** The date opens the calendar and the time opens alarms. Tap the battery for battery status or the weather for the forecast. On the battery, Moon and weather row, the Moon opens the music player. Complication actions depend on their providers and installed apps.

## Weather and the wolf

When it is dry now, **Adaptive weather** looks for the first wet hour in the next three forecasts. For example, `+2h` means precipitation is forecast two hours ahead. The current temperature stays visible and the top arc remains free for the calendar. The alert-only row stays blank without a warning. The two-hour row falls back to current conditions if either hour is missing. A temperature of `--°` means current data is unavailable.

With **Adaptive**, moods and reactions enabled, Nocturne can curl up while charging, sleep at night, howl under a full moon or shake off rain. On a dry day, reaching the step goal can trigger a stretch and a short walk. This uses the daily goal, so it can happen while you are sitting still. For a predictable reaction, select **Seated** and tap the ears or eyes. The howl is a silent animation.

## Seconds, motion and battery

- **Chase** uses the Moon as the hour hand and Hati as the minute hand. The marks meet in an eclipse. The ring changes by the minute.
- **Live effects**, **Seconds** and **Wolf reactions and howl** are independent. Switching off Live alone leaves the seconds hand and short reactions available.
- At **30% or below** off the charger, Live effects and decorative reactions pause. Smooth comet falls back from a requested 15 Hz sweep to one step per second. At **15% or below**, the adaptive wolf rests and the face reduces decorative layers.
- **Saver** switches off seconds, Live effects, reactions, the weather backdrop and glitch. It keeps the selected always-on style. Choose **Dim time only** separately if desired.

These behaviours are defined in the [Watch Face Format XML](../watchface/src/main/res/raw/watchface.xml). Availability of providers, editor behaviour, tap accuracy, frame rate and battery life on Galaxy Watch8 Classic with One UI 9 Watch have yet to be verified for 3.0.0.

<details>
<summary>Earlier versions · layout, tap map and display modes</summary>

These older renders illustrate the design history. Positions, styles and tap areas have changed.

![Earlier layout](img/preview.png)
![Earlier tap targets](img/tap-zones.png)
![Earlier digits, eclipse and night modes](img/modes.png)
![Earlier always-on display](img/aod.png)

</details>
