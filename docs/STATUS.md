# Status

**English** · [Русский](STATUS.ru.md)

## CYBER 3.0 · 2026-12-27

For Wear OS 7 / One UI 9 Watch (API 37). WFF 5, circular 438×438 display.
One package includes seven featured designs, 20 presets, 19 settings, 24 palettes and eight slots.

### Desktop checks

- The generator matches the XML. Checks cover the WFF 5 schema, translations, resources, option order and slot IDs.
- The offline suite covers wake reactions, rain, low charge, missing data, tap targets, seconds and always-on display transitions.
- Previews use sample data. See the [power budget](BATTERY.md) for the brightness and draw estimates.

### Checks on a watch

After [installation](INSTALL.md), pick **CYBER Classic**. Check startup, preset changes and wake from AOD. Verify permissions and providers for heart rate, steps and weather. Compare the default mode and Saver at the same brightness.

Version 3.0 has not been tested on hardware. Frame pacing, battery life and provider compatibility still need device tests.
