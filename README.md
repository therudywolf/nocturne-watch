# Nocturne Watch

**English** · [Русский](README.ru.md) · [Features](docs/FEATURES.md) · [Install and update](docs/INSTALL.md) · [Licence](#credits)

<p align="center">
  <img src="docs/readme/cover.en.webp" width="720" alt="Nocturne Watch · NOCTURNE // CYBER on a round display">
</p>

**NOCTURNE // CYBER 3.0.0** puts the time at the centre of a round **438 × 438** display. A pixel wolf sits below the digits. Keep the side gauges for a glance at your battery and step goal, or turn them off to give the time more room. The weather row stays where it is.

![Seven CYBER designs side by side](docs/img/cyber3.png)

*CYBER Classic, Ultra, Terminal, Shadow, Midnight, Sport and Essential. These seven designs are part of the 20 presets. The image is a render with sample data.*

| Design target | Face format | Customisation |
|---|---|---|
| Galaxy Watch8 Classic · One UI 9 Watch | Wear OS 7 · API 37 · Watch Face Format 5 | 19 settings · 24 themes · up to 8 complication slots |

## Start with the time

- **Coming from Nocturne?** Choose **CYBER Classic** in the preset menu. An update can keep your old choices. Apply the preset first, then adjust the digits and check your complication providers.
- **For larger digits**, turn off **Side instruments**. Try **Two-tone** to distinguish hours from minutes by colour. **Horizon** splits the colour across each digit instead.
- **For a quieter screen**, choose **No seconds**, turn off **Live effects** and set the always-on display to **Dim time only**. To keep a moving bezel without a seconds hand, select **Chase**. The Moon marks the hour and Hati tracks the minutes.

## Around the dial

| Where | What to look for |
|---|---|
| Above the time | A calendar event on the arc, two small fields beside the date and an optional forecast when the calendar is empty. |
| Below the time | Adaptive weather pairs the current temperature with the first precipitation expected in the next three hours. The event stays visible. |
| Beside the wolf | Two complications for values such as heart rate and steps. The footer and lower arcs take text from compatible apps. |
| On the wolf | Try a tap on the seated wolf’s ears. With **Adaptive** selected, Nocturne can shake off rain or stretch after you reach your step goal. |

[Explore the settings, tap targets and hidden slots](docs/FEATURES.md)

## Build and install

This repository contains source for the standalone `:watchface` module. Build your own APK with JDK 17 and Android SDK Platform 37. The XML, artwork and fonts are included.

```powershell
.\gradlew.bat :watchface:assembleRelease
```

[Install with ADB, select the face and update it later](docs/INSTALL.md). Keep the same signing key for future updates.

Wear OS renders the [face XML](watchface/src/main/res/raw/watchface.xml) and resources. The face has no executable code or network permissions. Weather, calendar entries and health data depend on the watch and its providers. **Version 3.0.0 has no confirmed on-watch results** for the editor, tap targets, rendering or battery life.

## Earlier designs

These illustrations show earlier versions. Use the seven-design render above for 3.0.0.

![Earlier face in four states including rain and always-on display](docs/img/hero.png)

<details>
<summary>Earlier gallery, palettes and preset examples</summary>

![Earlier weather scenes and wolf expressions](docs/img/gallery.png)

![Earlier colour palettes](docs/img/themes.png)

![Earlier preset examples](docs/img/flavors.png)

</details>

## Fan art

The wolf, Nocturne, is fan art inspired by Death from DreamWorks Animation's *Puss in Boots: The Last Wish* (2022). This project is not affiliated with or endorsed by DreamWorks Animation. No frames, models, textures or sound from the film are used: the sprites are pixel art drawn by code.

<a name="credits"></a>

## Licence

[Rudy Wolf](https://github.com/therudywolf) provides the original work in this version under [PolyForm Noncommercial 1.0.0](LICENSE). You may study, run, modify and share the code for noncommercial purposes. Commercial use requires separate permission from the rights holder.

**When sharing any part of the software**, including a modified version, give each recipient the licence text or [its URL](https://polyformproject.org/licenses/noncommercial/1.0.0) and keep both lines from [NOTICE](NOTICE) intact.

```text
Required Notice: Copyright (c) 2026 Rudy Wolf (https://github.com/therudywolf)
Required Notice: Original project: https://github.com/therudywolf/nocturne-watch
```

If you use this code in your project, please credit [Rudy Wolf](https://github.com/therudywolf) and link to [the original repository](https://github.com/therudywolf/nocturne-watch) in your README.

The face uses Tektur (The Tektur Project Authors), Rajdhani (Indian Type Foundry) and Share Tech Mono (Carrois Type Design, Ralph du Carrois) under the SIL Open Font License 1.1. See [NOTICE](NOTICE) for third-party credits and terms.
