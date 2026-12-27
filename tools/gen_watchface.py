# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
# Required Notice: Copyright (c) 2026 Rudy Wolf (https://github.com/therudywolf)
"""Генератор watchface.xml + strings.xml для NOCTURNE // CYBER.

    python tools/gen_watchface.py [--check]

--check ничего не пишет: код выхода 1, если файлы в watchface/src/main/res отличаются
от того, что выдал бы генератор (так CI и pre-commit ловят правку руками).

Холст Galaxy Watch8 Classic 46 мм — 438×438. Время кеглем 132 px, при включении
боковых шкал строка сужается по горизонтали. Три исходных слота (событие, пульс,
шаги) и пять дополнительных. По умолчанию Ноктюрн сидит анфас, деления физического
безеля на экране не повторяются. Волк в капюшоне доступен через настройку shadow.

Батарея — прежде всего. Три правила, которые проверяет tools/measure.py --check:
  * экономный режим (по умолчанию) не содержит ни одного источника «каждый кадр» и ни
    одного источника «каждую секунду» вне выбранного стиля секунд. Всё, что движется
    «для красоты», лежит ВНУТРИ варианта TRUE настройки «Живые эффекты» — отдельной
    веткой дерева, которой в экономном режиме просто нет. Стили секунд «Без секунд» и
    «Погоня» поэтому не требуют перерисовки чаще раза в минуту;
  * циферблат сам не читает датчики: ни пульс ([HEART_RATE] держит пульсометр
    включённым, пока горит экран), ни наклон (Gyro будит перерисовку на каждое
    движение руки). Пульс приходит из Samsung Health через усложнение;
  * в AOD светится мало: цифры через строку, глаза и дата — тускло.

Настройки не вкладываются друг в друга: ListConfiguration/BooleanConfiguration внутри
варианта другой настройки роняет редактор Samsung при смене внешней (проверено на
часах: ConcurrentModificationException в рантайме), check_refs.py это ловит. Там, где
две настройки должны влиять на одно место, одна из них — элемент, вторая — условие в
выражении ([CONFIGURATION.x] == "TRUE").

Идентификаторы настроек и их вариантов — навсегда: по ним часы помнят выбор хозяина.
Новое добавляется в конец списка, старое не переименовывается и не удаляется
(tools/check_refs.py сверяет со списком выпущенных).

Лёгкость (см. tools/make_assets.py): риски у безеля и точечная сетка — штриховые линии
WFF, звёзды — спрайты по 1–3 px, поэтому на экранных слоях нет картинок 438×438.
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

from fsio import utf8_stdio, write_if_changed
from wffxml import CData, E

ROOT = Path(__file__).resolve().parent.parent
RES = ROOT / "watchface" / "src" / "main" / "res"
# манифест ассетов пишет make_assets.py; он в git, поэтому генератор работает на чистой копии
A = json.loads((ROOT / "tools" / "assets.json").read_text(encoding="utf-8"))

SIZE = A["size"]
C = SIZE // 2
HALF = SIZE // 2
IS = A["icon_s"]            # масштаб пиксельных иконок (батарея, молния, лапа)

TIME_FONT = "tektur_narrow_black"
BOLD = "tektur_bold"
SEMI = "tektur_semibold"

CHROME, INFO, TEXT, DIM, PANEL = (f"[CONFIGURATION.theme.{i}]" for i in range(5))
EYE = "[CONFIGURATION.eyes.0]"

# ── палитры: акцент, данные, текст, приглушённый, панель ─────────────────
# В варианте цвета WFF не больше пяти цветов (схема: userStyleColorOptionType).
# Цифры AOD красятся акцентом, поэтому акцент не бывает почти белым: белый пиксель
# OLED тратит втрое больше чистого красного. measure.py --check считает AOD каждой темы.
THEMES = [
    ("cyber", "#FF3D5E #28FFFF #FFFFFF #AA96AF #30101E"),   # самурайский красный на винном
    ("blood", "#E3173B #FF6A4D #FFE6E1 #9A5A5C #2E070B"),   # тёмный кармин и коралл
    ("synth", "#FF2BD6 #00E6FF #F5EBFF #A587D7 #301246"),
    ("vapor", "#FF7BC8 #7FFFE0 #FFF4FB #A79BC8 #2A1740"),   # пастельный розовый и мята
    ("ice", "#5AD2FF #82EBFF #F0FAFF #82AFCD #0E223A"),
    ("matrix", "#00FF5A #00F096 #BEFFBE #5AAA64 #062810"),
    ("amber", "#FFB000 #FFD36B #FFF0C8 #A8782A #281A02"),   # янтарный терминал
    ("candle", "#F2601F #E8892F #FFD7B0 #A56A48 #2A0E06"),  # без синего: на ночь
    ("mono", "#BFC5D0 #96CDFF #FFFFFF #7C8794 #2C3038"),    # сталь и белый
    # ── добавлены в 2.0 ──
    ("edge", "#F2E61A #FF2A6D #FFFDE0 #A5A260 #2A2808"),    # жёлтый и горячий розовый
    ("toxic", "#C6FF1A #FF2E93 #F4FFD6 #8FA05A #1C2606"),   # кислотный лайм
    ("moon", "#9FB4F0 #FFD27A #F6F8FF #7F8BB0 #121A33"),    # лунный свет и золото
    ("violet", "#9D6BFF #C9A8FF #F6F0FF #9A86C8 #1E1038"),
    ("teal", "#19F5C6 #5AD7FF #E6FFF9 #6FB5AA #072A26"),
    ("sakura", "#FF8FB8 #FFC2D9 #FFF2F7 #C497A8 #331222"),
    ("sunset", "#FF6A3D #FFC15E #FFF1E0 #C08A6A #2E1208"),
    ("okabe", "#E69F00 #56B4E9 #FFFFFF #A0A8B0 #1A1F2A"),   # пара Окабе — Ито: различима при дальтонизме
    ("hicon", "#FFE600 #00FFFF #FFFFFF #C8C8C8 #202020"),   # высокий контраст
    ("glacier", "#6BB5FF #BFF7FF #F3FAFF #829CB3 #142438"),
    ("infra", "#F73A35 #FF8066 #FFDFCE #A97771 #230909"),
    ("aurora", "#18DCAD #A7B4FF #EAFFFF #7DACC0 #102427"),
    ("cobalt", "#5897FF #FF653E #EFF6FF #89A9D2 #111F36"),
    ("plum", "#CA82FF #FF97BD #FBF1FF #BA96C5 #25132C"),
    ("copper", "#FF8047 #91C9CE #FFF5E1 #BF9B84 #251812"),
]
EYE_COLORS = [
    ("blood", "#FF2A3A"), ("ember", "#FF7A1A"), ("neon", "#28FFFF"),
    ("violet", "#B967FF"), ("toxic", "#6CFF3A"), ("ghost", "#F2F4FF"),
    ("gold", "#FFC933"), ("pink", "#FF4FD8"), ("ice", "#8FD8FF"),
]

# новый вариант — в конец списка: id прежних не меняются, сохранённый выбор не съезжает
BG_STYLES = ("grid", "scan", "clean")
SEC_STYLES = ("comet", "scanner", "ticks", "pulse", "off", "smooth", "chase")
DIGIT_STYLES = ("neon", "roller", "plain", "crt", "solid", "duo", "horizon")
RING_STYLES = ("ticks", "hours", "none")
DATE_FORMATS = ("dm", "md", "short")
GAUGES = ("steps", "rain", "off", "count", "uv", "left", "alerts")
STRIPS = ("now", "hours", "range", "classic", "compact", "hidden", "calm", "auto")
AOD_STYLES = ("scan", "dim", "time", "eco")
# В 2.0 shadow был переключателем. Первые два ID оставлены для старых пресетов.
POSES = ("TRUE", "FALSE", "stand", "walk", "rest", "auto", "off")
# Яркость цифр в AOD (alpha из 255). С запасом под бюджет measure.py (ток AOD ≤ 3 % у любой
# темы): длинные подписи даты и погоды добавляют горящих пикселей.
AOD_TIME = 200

# Строки: английский — язык по умолчанию (values/), русский — values-ru/.
STRINGS_EN = {
    "watch_face_name": "NOCTURNE // CYBER",
    "theme_label": "Theme",
    "theme_cyber": "Cyberpunk", "theme_blood": "Blood", "theme_synth": "Synthwave",
    "theme_vapor": "Vaporwave", "theme_ice": "Ice · Hati", "theme_matrix": "Matrix",
    "theme_amber": "Amber", "theme_candle": "Candle (night)", "theme_mono": "Mono",
    "theme_edge": "Edgerunner", "theme_toxic": "Toxic", "theme_moon": "Moonlight",
    "theme_violet": "Ultraviolet", "theme_teal": "Teal", "theme_sakura": "Sakura",
    "theme_sunset": "Sunset", "theme_okabe": "Colour-blind safe", "theme_hicon": "High contrast",
    "eyes_label": "Nocturne's eyes",
    "eyes_blood": "Blood", "eyes_ember": "Ember", "eyes_neon": "Neon",
    "eyes_violet": "Violet", "eyes_toxic": "Toxic", "eyes_ghost": "Ghost",
    "eyes_gold": "Gold", "eyes_pink": "Hot pink", "eyes_ice": "Ice",
    "bg_label": "Background", "bg_grid": "Dot grid", "bg_scan": "Scanlines", "bg_clean": "Clean",
    "glitch_label": "Glitch effect",
    "moods_label": "Wolf moods",
    "live_label": "Live effects (use battery)",
    "night_label": "Night mode (by the sun)",
    "wxbg_label": "Weather backdrop",
    "secs_label": "Seconds", "secs_comet": "Comet", "secs_scanner": "Radar", "secs_ticks": "Ticks",
    "secs_pulse": "Pulse", "secs_off": "No seconds (most frugal)", "secs_smooth": "Smooth comet (uses battery)",
    "secs_chase": "Chase: Hati & Moon (frugal)",
    "digits_label": "Digits", "digits_neon": "Neon", "digits_roller": "Roller", "digits_plain": "Classic",
    "digits_crt": "CRT (frugal)", "digits_solid": "Theme colour",
    "ring_label": "Bezel ticks", "ring_ticks": "All sixty", "ring_hours": "Hours only", "ring_none": "None",
    "datefmt_label": "Date format", "datefmt_dm": "Day.month — 16.11", "datefmt_md": "Month/day — 11/16",
    "aod_label": "Always-on display", "aod_scan": "Time, date and eyes",
    "aod_dim": "Dimmer (saves battery)", "aod_time": "Time only",
    "flavor_nocturne": "Nocturne", "flavor_hati": "Hati", "flavor_synth": "Synthwave",
    "flavor_matrix": "Matrix", "flavor_candle": "Candle", "flavor_minimal": "Minimal",
    "flavor_edge": "Edgerunner", "flavor_eclipse": "Eclipse", "flavor_fenrir": "Fenrir",
    "flavor_saver": "Saver",
    "slot_top": "Top arc", "slot_left": "Left", "slot_right": "Right",
}
STRINGS_RU = {
    "watch_face_name": "NOCTURNE // CYBER",
    "theme_label": "Тема",
    "theme_cyber": "Киберпанк", "theme_blood": "Кровь", "theme_synth": "Синтвейв",
    "theme_vapor": "Вейпорвейв", "theme_ice": "Лёд · Хати", "theme_matrix": "Матрица",
    "theme_amber": "Янтарь", "theme_candle": "Свеча (ночь)", "theme_mono": "Моно",
    "theme_edge": "Эджраннер", "theme_toxic": "Токсик", "theme_moon": "Лунный свет",
    "theme_violet": "Ультрафиолет", "theme_teal": "Бирюза", "theme_sakura": "Сакура",
    "theme_sunset": "Закат", "theme_okabe": "Для дальтоников", "theme_hicon": "Высокий контраст",
    "eyes_label": "Глаза Ноктюрна",
    "eyes_blood": "Кровь", "eyes_ember": "Угли", "eyes_neon": "Неон",
    "eyes_violet": "Фиолет", "eyes_toxic": "Токсик", "eyes_ghost": "Призрак",
    "eyes_gold": "Золото", "eyes_pink": "Розовый неон", "eyes_ice": "Лёд",
    "bg_label": "Фон", "bg_grid": "Точечная сетка", "bg_scan": "Сканлайны", "bg_clean": "Чистый",
    "glitch_label": "Глитч-эффект",
    "moods_label": "Настроение волка",
    "live_label": "Живые эффекты (тратят батарею)",
    "night_label": "Ночной режим (по солнцу)",
    "wxbg_label": "Погода на фоне",
    "secs_label": "Секунды", "secs_comet": "Комета", "secs_scanner": "Радар", "secs_ticks": "Риски",
    "secs_pulse": "Пульс", "secs_off": "Без секунд (экономнее всего)",
    "secs_smooth": "Плавная комета (тратит батарею)",
    "secs_chase": "Погоня: Хати и Луна (экономно)",
    "digits_label": "Цифры", "digits_neon": "Неон", "digits_roller": "Роллер", "digits_plain": "Классика",
    "digits_crt": "ЭЛТ (экономные)", "digits_solid": "Цвет темы",
    "ring_label": "Риски у безеля", "ring_ticks": "Все шестьдесят", "ring_hours": "Только часовые",
    "ring_none": "Без рисок",
    "datefmt_label": "Формат даты", "datefmt_dm": "День.месяц — 16.11", "datefmt_md": "Месяц/день — 11/16",
    "aod_label": "Всегда включённый экран", "aod_scan": "Время, дата и глаза",
    "aod_dim": "Тусклее (бережёт батарею)", "aod_time": "Только время",
    "flavor_nocturne": "Ноктюрн", "flavor_hati": "Хати", "flavor_synth": "Синтвейв",
    "flavor_matrix": "Матрица", "flavor_candle": "Свеча", "flavor_minimal": "Минимал",
    "flavor_edge": "Эджраннер", "flavor_eclipse": "Затмение", "flavor_fenrir": "Фенрир",
    "flavor_saver": "Эконом",
    "slot_top": "Дуга сверху", "slot_left": "Слева", "slot_right": "Справа",
}

STRINGS_EN.update({
    "panel_label": "Side instruments",
    "gauge_label": "Right gauge", "gauge_steps": "Step goal", "gauge_rain": "Chance of precipitation",
    "gauge_off": "Battery only", "strip_label": "Status row", "strip_now": "Conditions and chance of rain",
    "strip_hours": "Next two hours", "strip_range": "Daily low and high", "strip_classic": "Battery, moon and weather",
    "fallback_label": "Forecast when calendar is empty",
    "datefmt_short": "Day and short month", "flavor_classic": "Original 2.0",
    "slot_badge_left": "Left of date", "slot_badge_right": "Right of date",
    "slot_footer": "Under Shadowcoat", "slot_arc_left": "Lower left arc", "slot_arc_right": "Lower right arc",
})
STRINGS_RU.update({
    "panel_label": "Боковые индикаторы",
    "gauge_label": "Правая шкала", "gauge_steps": "Цель по шагам", "gauge_rain": "Вероятность осадков",
    "gauge_off": "Только заряд", "strip_label": "Строка состояния", "strip_now": "Погода и вероятность осадков",
    "strip_hours": "На два часа вперёд", "strip_range": "Минимум и максимум за день", "strip_classic": "Заряд, Луна и погода",
    "fallback_label": "Прогноз при пустом календаре",
    "datefmt_short": "Число и название месяца", "flavor_classic": "Оригинал 2.0",
    "slot_badge_left": "Слева от даты", "slot_badge_right": "Справа от даты",
    "slot_footer": "Под Ноктюрном", "slot_arc_left": "Нижняя дуга слева", "slot_arc_right": "Нижняя дуга справа",
})

STRINGS_EN.update({
    "shadow_label": "Nocturne · pose", "shadow_true": "Seated", "shadow_false": "Hood",
    "shadow_stand": "Standing", "shadow_walk": "Short walk", "shadow_rest": "Resting",
    "shadow_auto": "Adaptive", "shadow_off": "No wolf", "reactions_label": "Wolf reactions and howl",
    "gauge_count": "Steps today", "gauge_uv": "UV index", "strip_compact": "Current weather only",
    "strip_hidden": "Hide status row", "aod_eco": "Dim time only",
    "theme_glacier": "Glacier", "theme_infra": "Infrared", "theme_aurora": "Aurora",
    "flavor_trail": "Trail", "flavor_north": "North", "flavor_den": "Den", "flavor_focus": "Focus",
    "theme_cobalt": "Cobalt", "theme_plum": "Plum", "theme_copper": "Copper",
    "digits_duo": "Two-tone", "digits_horizon": "Horizon",
    "gauge_left": "Steps remaining", "gauge_alerts": "Unread notifications",
    "strip_calm": "Quiet · hide weather, badges and event", "strip_auto": "Adaptive weather",
    "flavor_coast": "Coast", "flavor_dusk": "Dusk", "flavor_forge": "Copper",
    "flavor_silence": "Silence", "flavor_route": "Route",
})
STRINGS_RU.update({
    "shadow_label": "Ноктюрн · поза", "shadow_true": "Сидит", "shadow_false": "В капюшоне",
    "shadow_stand": "Стоит боком", "shadow_walk": "Короткий шаг", "shadow_rest": "Лежит",
    "shadow_auto": "По ситуации", "shadow_off": "Без волка", "reactions_label": "Реакции волка и вой",
    "gauge_count": "Шаги за день", "gauge_uv": "УФ-индекс", "strip_compact": "Только текущая погода",
    "strip_hidden": "Без строки", "aod_eco": "Только время, тускло",
    "theme_glacier": "Ледник", "theme_infra": "Инфракрасный", "theme_aurora": "Сияние",
    "flavor_trail": "Тропа", "flavor_north": "Север", "flavor_den": "Логово", "flavor_focus": "Фокус",
    "theme_cobalt": "Кобальт", "theme_plum": "Слива", "theme_copper": "Медь",
    "digits_duo": "Два тона", "digits_horizon": "Горизонт",
    "gauge_left": "Шагов до цели", "gauge_alerts": "Непрочитанные уведомления",
    "strip_calm": "Тишина · без погоды, значков и события", "strip_auto": "Погода по ситуации",
    "flavor_coast": "Берег", "flavor_dusk": "Сумерки", "flavor_forge": "Медь",
    "flavor_silence": "Тишина", "flavor_route": "Маршрут",
})

# ── раскладка ────────────────────────────────────────────────────────────
WOLF = A["wolf"]
# волк опущен на 3 px за нижний край: вершина капюшона не касается Луны в строке статуса
WX, WY = C - WOLF["w"] // 2, SIZE - WOLF["h"] + 3
EYES = A["eyes"]
EX, EY = WX + EYES["x"], WY + EYES["y"]
GRIN = A["grin"]

L = {
    # Дуга ограничена значками по бокам даты и внешним кольцом секунд (с r=203).
    "arc_r": 186, "arc_span": 32, "arc_size": 18,
    # дата: y, высота, кегль, x разделителя. Разделитель левее центра — «ПН | 16.11»
    # тогда стоит по центру целиком (±63 px) и не задевает концы дуги события
    "date": (64, 34, 28, C - 14),
    "time_y": 88, "time_w": 360,              # единая базовая линия с панелью и без неё
    # батарея · Луна · погода: y, высота, кегль. Цифры времени кончаются на y≈210,
    # строка статуса стоит сразу под ними — и на 6 px выше вершины капюшона
    "info": (211, 33, 26),
    # Под кругами оставлено место под две дополнительные нижние дуги.
    "comps": {1: (100, 302, 98), 2: (SIZE - 100, 302, 98)},
}


# ── помощники ────────────────────────────────────────────────────────────

def ambient(alpha, duration=0.6, offset=0.0, interp="EASE_IN_OUT") -> E:
    """Переход в AOD/из AOD (WFF v4): плавно, с задержкой — HUD гаснет, волк уходит в тень."""
    return E("Variant", mode="AMBIENT", target="alpha", value=alpha, duration=duration,
             startOffset=offset if offset else None, interpolation=interp)


def anim(target, value, duration, interp="EASE_IN_OUT", **kw) -> E:
    """Transform с плавной анимацией: значение меняется — движение к нему плавное."""
    return E("Transform", target=target, value=value)[
        E("Animation", duration=duration, interpolation=interp, **kw)]


def tf(target, value) -> E:
    return E("Transform", target=target, value=value)


# Ниже 30 % заряда живой режим замирает сам (на зарядке работает): красота не должна
# добивать батарею.
BATTERY_OK = "([BATTERY_PERCENT] > 30 || [BATTERY_CHARGING_STATUS])"
LIVE = f'[CONFIGURATION.live] == "TRUE" && {BATTERY_OK}'
# кадров в секунду у пульсаций живого режима: медленному дыханию и тлению хватает 8
# (у Animation по умолчанию 15) — перерисовок почти вдвое меньше
LIVE_FPS = 8
# Последние 15 % заряда (не на зарядке): Ноктюрн гасит украшения — сетку, свечения,
# глитч-копии цифр. Всё, что читают, остаётся; светящихся пикселей меньше.
LOWBAT = "([BATTERY_PERCENT] <= 15 && ![BATTERY_CHARGING_STATUS])"
# Настройки-переключатели в выражениях. Так включается то, что лежит внутри варианта
# другой настройки: вложенный элемент настройки там ронял бы редактор Samsung.
GLITCH_ON = '[CONFIGURATION.glitch] == "TRUE"'
MOODS_ON = '[CONFIGURATION.moods] == "TRUE"'
NIGHT_ON = '[CONFIGURATION.night] == "TRUE"'
WXBG_ON = '[CONFIGURATION.wxbg] == "TRUE"'
REACT = '[CONFIGURATION.reactions] == "TRUE"'
PANEL_ON = '[CONFIGURATION.panel] == "TRUE"'
# календарь волка: пятница 13-е (DAY_OF_WEEK: 1 — воскресенье), Хеллоуин, Новый год
FRIDAY_13 = "([DAY] == 13 && [DAY_OF_WEEK] == 6)"
HALLOWEEN = "([MONTH] == 10 && [DAY] == 31)"
NEW_YEAR = "(([MONTH] == 12 && [DAY] == 31) || ([MONTH] == 1 && [DAY] == 1))"


def wet(src: str) -> str:
    """Осадки по коду погоды WFF: 4–7 и 9–12 — дождь, снег, гроза, мокрый снег."""
    return f"(([{src}] >= 4 && [{src}] <= 7) || ([{src}] >= 9 && [{src}] <= 12))"


SNOWING = ("([WEATHER.IS_AVAILABLE] && ([WEATHER.CONDITION] == 5 || [WEATHER.CONDITION] == 7 || "
           "[WEATHER.CONDITION] == 10 || [WEATHER.CONDITION] == 11))")
# «волк чует непогоду»: сейчас сухо, а в один из трёх ближайших часов — осадки
DRY_NOW = f"([WEATHER.IS_AVAILABLE] && !{wet('WEATHER.CONDITION')})"
WET_IN = {h: f"([WEATHER.HOURS.{h}.IS_AVAILABLE] && {wet(f'WEATHER.HOURS.{h}.CONDITION')})" for h in (1, 2, 3)}
WET_SOON = f"({DRY_NOW} && ({' || '.join(WET_IN.values())}))"


def glitch_gate(alpha=255, also="") -> E:
    return tf("alpha", f"({GLITCH_ON} && !{LOWBAT}{also}) ? {alpha} : 0")


# кадров в секунду у «Плавной кометы»
RING_FPS = 30


# ── живой режим ──────────────────────────────────────────────────────────
# Пульсации по [SECOND] включаются через live_only или условие motion. В экономном
# режиме этой ветки в дереве нет: выражений с [SECOND] вне кольца секунд не остаётся, и
# рантайму незачем просыпаться каждую секунду. Раньше пульсация была тернарным оператором
# «live ? пульс : константа» — выражение ссылалось на [SECOND] и при выключенном режиме.

_option_groups = [0]


def option_child(cfg_id, option, child):
    """Содержимое варианта настройки. Condition прямо под вариантом на часах ещё не стоял:
    кладём его в группу на весь экран — группа под вариантом работает с первой версии.
    Детали (PartImage, PartDraw, PartText) под вариантом стояли и раньше, их не трогаем."""
    if isinstance(child, E) and child.tag == "Condition":
        _option_groups[0] += 1
        return E("Group", name=f"opt_{cfg_id}_{str(option).lower()}_{_option_groups[0]}",
                 x=0, y=0, width=SIZE, height=SIZE)[child]
    return child


def live_only(child) -> E:
    """При низком заряде исключаем всё поддерево, в том числе источники времени."""
    enabled = condition([("charged", BATTERY_OK, child)])
    return E("BooleanConfiguration", id="live")[E("BooleanOption", id="TRUE")[option_child("live", "TRUE", enabled)]]


def pulse(target, on_expr, off_value, duration, interp="EASE_IN_OUT", low=None, **kw) -> E:
    """Пульсация «для красоты» — только для варианта TRUE настройки «live». Ниже 30 % заряда
    значение — константа off_value: Animation не запускается. low — значение на последних
    15 % заряда (украшения гаснут): меняется раз, при переходе."""
    kw.setdefault("fps", LIVE_FPS)
    off = off_value if low is None else f"{LOWBAT} ? {low} : ({off_value})"
    return anim(target, f"{BATTERY_OK} ? ({on_expr}) : ({off})", duration, interp, **kw)


def still(target, value, low=None):
    """То же место в экономном режиме: постоянное значение (оно же стоит в атрибуте детали).
    Transform нужен, только если украшение гаснет на последних 15 % заряда."""
    return tf(target, f"{LOWBAT} ? {low} : {value}") if low is not None else None


def glow(live, on_expr, off_value, duration, low=None):
    """alpha свечения: в живом режиме пульсирует, в экономном стоит."""
    return pulse("alpha", on_expr, off_value, duration, low=low) if live else still("alpha", off_value, low)


def img(name, res, x, y, w, h, tint=None, alpha=None, extra=()) -> E:
    return E("PartImage", name=name, x=x, y=y, width=w, height=h, tintColor=tint, alpha=alpha)[
        extra, E("Image", resource=res)]


def text(name, x, y, w, h, family, size, color, template=None, params=(), align="CENTER",
         alpha=None, upper=False, ellipsis=True, extra=(), literal=None, autosize=False, min_size=13) -> E:
    """autosize — WFF v3+: длинный текст (значения Samsung вроде «Стресс», «Энергия»)
    уменьшается до размера рамки (не меньше 12 px), а не обрезается многоточием."""
    if literal is not None:
        content = literal
    else:
        tpl = E("Template")[template, [E("Parameter", expression=p) for p in params]]
        content = E("Upper")[tpl] if upper else tpl
    font = E("Font", family=family, size=size, minSize=min_size if autosize else None, color=color)[content]
    return E("PartText", name=name, x=x, y=y, width=w, height=h, alpha=alpha)[
        extra, E("Text", align=align, ellipsis=ellipsis, isAutoSize=True if autosize else None)[font]]


def condition(cases, default=None) -> E:
    exprs = E("Expressions")[[E("Expression", name=n)[CData(x)] for n, x, _ in cases]]
    comps = [E("Compare", expression=n)[ch] for n, _, ch in cases]
    return E("Condition")[exprs, comps, E("Default")[default] if default is not None else None]


def line(x0, y0, x1, y1, color, th, cap="BUTT", dash=None, transforms=()) -> E:
    return E("Line", startX=x0, startY=y0, endX=x1, endY=y1)[
        E("Stroke", color=color, thickness=th, cap=cap, dashIntervals=dash), transforms]


def group(name, x, y, w, h, *children, alpha=None, tint=None) -> E:
    return E("Group", name=name, x=x, y=y, width=w, height=h, alpha=alpha, tintColor=tint)[children]


def nothing(name) -> E:
    """Пустой вариант настройки: у варианта должен быть хоть один ребёнок."""
    return group(name, 0, 0, 1, 1)


def bool_cfg(cfg_id, child, option="TRUE") -> E:
    return E("BooleanConfiguration", id=cfg_id)[E("BooleanOption", id=option)[option_child(cfg_id, option, child)]]


def list_cfg(cfg_id, options: dict) -> E:
    return E("ListConfiguration", id=cfg_id)[
        [E("ListOption", id=k)[option_child(cfg_id, k, v)] for k, v in options.items()]]


def vgradient(name, x, y, w, h, colors, positions, alpha=None, tint=None, extra=()) -> E:
    """Прямоугольник с вертикальным градиентом (белый с альфой — красится tintColor)."""
    return E("PartDraw", name=name, x=x, y=y, width=w, height=h, alpha=alpha, tintColor=tint)[
        extra,
        E("Rectangle", x=0, y=0, width=w, height=h)[
            E("Fill", color="#FFFFFFFF")[
                E("LinearGradient", startX=0, startY=0, endX=0, endY=h, colors=colors, positions=positions)]]]


def black(name, x, y, w, h, alpha=None, extra=()) -> E:
    """Чёрный прямоугольник: вуаль ночи и заслонки AOD. Чёрное на OLED не светится."""
    return E("PartDraw", name=name, x=x, y=y, width=w, height=h, alpha=alpha)[
        extra, E("Rectangle", x=0, y=0, width=w, height=h)[E("Fill", color="#FF000000")]]


# ── пользовательские настройки ───────────────────────────────────────────

def user_configurations() -> E:
    def option(cfg_id, value):
        extra = {}
        if cfg_id == "shadow":
            if value != "FALSE":
                extra["complicationSlotIds"] = "6 7 8"
            if value in ("TRUE", "FALSE", "walk", "auto"):
                extra["childSettingIds"] = "reactions"
        elif cfg_id == "digits" and value != "crt":
            extra["childSettingIds"] = "glitch"
        elif cfg_id == "strip" and value != "calm":
            extra["complicationSlotIds"] = "3 4 5"
            extra["childSettingIds"] = "fallback"
        return E("ListOption", id=value, displayName=f"{cfg_id}_{value.lower()}", **extra)

    def choice(cfg_id, ids, default):
        return E("ListConfiguration", id=cfg_id, displayName=f"{cfg_id}_label", defaultValue=default)[
            [option(cfg_id, i) for i in ids]]

    def switch(cfg_id, default):
        return E("BooleanConfiguration", id=cfg_id, displayName=f"{cfg_id}_label", defaultValue=default)

    theme = E("ColorConfiguration", id="theme", displayName="theme_label", defaultValue="cyber")[
        [E("ColorOption", id=i, displayName=f"theme_{i}", colors=c) for i, c in THEMES]]
    eyes = E("ColorConfiguration", id="eyes", displayName="eyes_label", defaultValue="blood")[
        [E("ColorOption", id=i, displayName=f"eyes_{i}", colors=c) for i, c in EYE_COLORS]]
    return E("UserConfigurations")[
        theme, eyes,
        choice("bg", BG_STYLES, "grid"),
        choice("secs", SEC_STYLES, "off"),
        choice("digits", DIGIT_STYLES, "neon"),
        choice("ring", RING_STYLES, "none"),
        choice("datefmt", DATE_FORMATS, "short"),
        choice("aod", AOD_STYLES, "scan"),
        # id «live», а не прежний «fx»: сохранённое у стоящего циферблата fx=TRUE на
        # новый переключатель не переедет — эффекты выключатся, включить можно руками
        switch("live", "FALSE"),
        switch("wxbg", "TRUE"),
        switch("glitch", "TRUE"),
        switch("moods", "TRUE"),
        switch("night", "TRUE"),
        choice("shadow", POSES, "TRUE"),
        switch("panel", "TRUE"),
        choice("gauge", GAUGES, "steps"),
        choice("strip", STRIPS, "now"),
        switch("reactions", "TRUE"),
        switch("fallback", "TRUE"),
        flavors(),
    ]


# AOD остаётся личным выбором. Только «Эконом» выключает живые эффекты.
def _flavor(theme, eyes, bg, secs, digits, ring="ticks", wxbg="TRUE", glitch="TRUE", moods="TRUE"):
    return dict(theme=theme, eyes=eyes, bg=bg, secs=secs, digits=digits, ring=ring, wxbg=wxbg,
                glitch=glitch, moods=moods, night="TRUE", panel="TRUE", gauge="steps", strip="now",
                shadow="TRUE", reactions="TRUE")


FLAVORS = [
    ("nocturne", _flavor("cyber", "blood", "grid", "off", "neon", ring="none")
     | dict(shadow="TRUE", panel="TRUE", gauge="steps", strip="now", datefmt="short", reactions="TRUE")),
    # Хати — волк, что гонит Луну: у его пресета кольцо «Погоня»
    ("hati", _flavor("ice", "neon", "scan", "chase", "roller", ring="none")
     | dict(shadow="walk", gauge="left", strip="compact")),
    ("synth", _flavor("synth", "violet", "grid", "comet", "neon", ring="none")),
    ("matrix", _flavor("matrix", "toxic", "scan", "pulse", "crt", ring="none")
     | dict(shadow="stand", gauge="alerts", strip="range")),
    ("candle", _flavor("candle", "ember", "clean", "off", "neon", ring="none", wxbg="FALSE", glitch="FALSE")
     | dict(shadow="rest", strip="compact")),
    ("minimal", _flavor("mono", "ghost", "clean", "off", "plain", ring="none", wxbg="FALSE", glitch="FALSE",
                        moods="FALSE") | dict(panel="FALSE", strip="compact", shadow="off")),
    # ── добавлены в 2.0 ──
    ("edge", _flavor("edge", "pink", "scan", "scanner", "solid", ring="none")),
    ("eclipse", _flavor("blood", "ember", "clean", "chase", "solid", ring="none", glitch="FALSE")),
    ("fenrir", _flavor("moon", "ice", "grid", "chase", "neon", ring="none") | dict(shadow="auto")),
    # secs=off убирает кольцо, но не пульсацию волка и свечения при сохранённом live=TRUE.
    ("saver", _flavor("cyber", "blood", "clean", "off", "crt", ring="none", wxbg="FALSE", glitch="FALSE")
              | {"live": "FALSE", "reactions": "FALSE"}),
    ("classic", _flavor("cyber", "blood", "grid", "comet", "neon")
     | dict(shadow="FALSE", panel="FALSE", datefmt="dm", strip="classic")),
    ("trail", _flavor("aurora", "neon", "clean", "off", "solid", ring="none")
     | dict(shadow="walk", panel="TRUE", gauge="count", strip="hours", reactions="TRUE")),
    ("north", _flavor("glacier", "ice", "grid", "chase", "neon", ring="none")
     | dict(shadow="auto", panel="TRUE", gauge="rain", strip="range", reactions="TRUE")),
    ("den", _flavor("infra", "ember", "clean", "off", "crt", ring="none", glitch="FALSE", wxbg="FALSE")
     | dict(shadow="rest", panel="TRUE", gauge="off", strip="compact")),
    ("focus", _flavor("mono", "ghost", "clean", "off", "plain", ring="none", glitch="FALSE", wxbg="FALSE")
     | dict(shadow="off", panel="FALSE", strip="hidden")),
    ("coast", _flavor("cobalt", "ice", "clean", "off", "duo", ring="none", glitch="FALSE")
     | dict(strip="auto", gauge="alerts")),
    ("dusk", _flavor("plum", "violet", "scan", "off", "horizon", ring="none", glitch="FALSE")
     | dict(strip="classic", panel="FALSE", shadow="auto")),
    ("forge", _flavor("copper", "ember", "clean", "off", "horizon", ring="none", glitch="FALSE")
     | dict(strip="range", gauge="uv", shadow="stand")),
    ("silence", _flavor("moon", "ice", "clean", "off", "crt", ring="none", wxbg="FALSE", glitch="FALSE")
     | dict(strip="calm", panel="FALSE", shadow="rest", reactions="FALSE")),
    ("route", _flavor("teal", "neon", "clean", "off", "duo", ring="none", glitch="FALSE")
     | dict(strip="hours", gauge="left", shadow="walk")),
]


def flavors() -> E:
    return E("Flavors", defaultValue="nocturne")[
        [E("Flavor", id=fid, displayName=f"flavor_{fid}", icon=f"flavor_{fid}")[
            [E("Configuration", id=k, optionId=v) for k, v in cfg.items()]] for fid, cfg in FLAVORS]]


def bitmap_fonts() -> E:
    m = A["moon"]["size"]
    moon = E("BitmapFont", name="moon")[
        [E("Character", name=str(t), resource=f"moon_{t}", width=m, height=m) for t in range(8)]]
    fonts = [moon]
    s = A["weather"]["size"]
    for kind in ("day", "night"):
        chars = []
        for i, icon in enumerate(A["weather"][kind]):
            tag = "Character" if i < 10 else "Word"
            chars.append(E(tag, name=str(i), resource=f"wx_{icon}", width=s, height=s))
        fonts.append(E("BitmapFont", name=f"wx_{kind}")[chars])
    return E("BitmapFonts")[fonts]


# ── фон, живая погода, кольцо, секунды ───────────────────────────────────

WHITE = "#FFFFFFFF"     # белое с альфой в картинке/фигуре красится tintColor ровно в цвет темы
TICK_R = 216            # внешний край рисок; внутренний — 203 у часовых и 209 у минутных


def tick_lines(hours_only=False, cardinal=None, color=WHITE) -> list:
    """Риски у безеля — штриховые линии через центр экрана: штрих горит только на концах,
    поэтому одна линия — это две риски напротив друг друга. 30 линий вместо 60, и ни
    одной картинки на весь экран. cardinal: True — только 12/3/6/9, False — без них."""
    out = []
    for i in range(30):
        hour = i % 5 == 0
        if hours_only and not hour:
            continue
        if cardinal is not None and (i % 15 == 0) != cardinal:
            continue
        ln, w = (13, 3.0) if hour else (7, 2.0)
        a = math.radians(i * 6 - 90)
        dx, dy = math.cos(a) * TICK_R, math.sin(a) * TICK_R
        out.append(line(round(C + dx, 2), round(C + dy, 2), round(C - dx, 2), round(C - dy, 2), color, w,
                        dash=f"{ln} {2 * TICK_R - 2 * ln}"))
    return out


def ticks_draw(name, tint, alpha=None, extra=(), **kw) -> E:
    return E("PartDraw", name=name, x=0, y=0, width=SIZE, height=SIZE, alpha=alpha, tintColor=tint)[
        extra, tick_lines(**kw)]


def grid_draw(name, tint, alpha, extra=()) -> E:
    """Точечная сетка 12×12 в круге экрана. Строка точек — одна штриховая линия
    (2 px горят, 10 нет)."""
    rows = []
    for y in range(3, SIZE, 12):
        xs = [x for x in range(3, SIZE, 12) if (x - C) ** 2 + (y - C) ** 2 < (C - 2) ** 2]
        if not xs:
            continue
        ln = 12 * (len(xs) - 1) + 2                   # от начала первой точки до конца последней
        rows.append(line(xs[0], y + 0.5, xs[0] + ln, y + 0.5, WHITE, 1, dash="2 10"))
    return E("PartDraw", name=name, x=0, y=0, width=SIZE, height=SIZE, alpha=alpha, tintColor=tint)[extra, rows]


def background() -> list:
    bg = list_cfg("bg", {
        "grid": grid_draw("bg_grid", DIM, 46, extra=[tf("alpha", f"{LOWBAT} ? 0 : 46"), ambient(0, 0.4)]),
        "scan": img("bg_scan", "bg_scan", 0, 0, SIZE, SIZE, tint=DIM, alpha=22, extra=[
            tf("alpha", f"{LOWBAT} ? 0 : 22"), ambient(0, 0.4)]),
        "clean": nothing("bg_clean"),
    })
    # подсвет за волком еле виден (0,02 % тока экрана) и нужен только как пульс живого режима
    g = A["glow_radial"]
    backlight = live_only(img("wolf_backlight", "glow_radial", C - g["w"] // 2, SIZE - g["h"] + 34, g["w"], g["h"],
                              tint=CHROME, alpha=44,
                              extra=[ambient(0, 0.8),
                                     pulse("alpha", "([SECOND] % 4 >= 2) ? 30 : 56", 44, 1.8, low=0)]))

    def track(name, hours_only):
        # 12, 3, 6 и 9 часов — цветом темы: ориентиры для кольца секунд и «Погони». Цвет
        # стоит прямо у линий (без тона и прозрачности детали): двум линиям не нужен слой
        return group(name, 0, 0, SIZE, SIZE,
                     ticks_draw(f"{name}_dim", DIM, alpha=110, extra=ambient(0, 0.3), hours_only=hours_only,
                                cardinal=False),
                     ticks_draw(f"{name}_card", None, extra=ambient(0, 0.3), cardinal=True, color=CHROME))

    ring = list_cfg("ring", {"ticks": track("ring_track", False), "hours": track("ring_hours", True),
                             "none": nothing("ring_none")})
    return [bg, backlight, ring]


def _scroll_v(name, res, k, tint, alpha):
    """Бесшовная прокрутка вниз: плитка 438×219 трижды, группа едет на одну
    плитку. Скорость кратна минуте (k плиток за 60 с) — на смене минуты нет скачка."""
    speed = HALF * k / 60.0
    return group(name, 0, 0, SIZE, 3 * HALF,
                 tf("y", f"([SECOND_MILLISECOND] * {speed:.4f}) % {HALF} - {HALF}"),
                 [img(f"{name}_{i}", res, 0, i * HALF, SIZE, HALF, tint=tint) for i in range(3)],
                 alpha=alpha)


def _scroll_h(name, res, k, y, tint, alpha):
    speed = SIZE * k / 60.0
    return group(name, 0, y, 2 * SIZE, HALF,
                 tf("x", f"([SECOND_MILLISECOND] * {speed:.4f}) % {SIZE} - {SIZE}"),
                 [img(f"{name}_{i}", res, i * SIZE, 0, SIZE, HALF, tint=tint) for i in range(2)],
                 alpha=alpha)


def _still_v(name, res, tint, alpha):
    """Стоп-кадр плитки дождя или снега: две плитки закрывают экран, ничего не движется."""
    return group(name, 0, 0, SIZE, SIZE,
                 [img(f"{name}_{i}", res, 0, i * HALF, SIZE, HALF, tint=tint) for i in range(2)], alpha=alpha)


def weather_layer() -> list:
    """Фон живёт погодой с часов (Samsung Weather → [WEATHER.*]).

    Экономный режим — стоп-кадр: те же плитки дождя, снега, тумана и звёзды, но без
    движения. Ни одного покадрового источника, перерисовок не прибавляется. Живой режим —
    всё движется (прокрутка идёт по [SECOND_MILLISECOND], то есть каждый кадр), а ниже
    30 % заряда тоже замирает в стоп-кадр. В Новый год идёт снег, если сама погода на фоне
    ничего не рисует (ясно, облачно, данных нет): настоящие дождь, туман и ветер важнее.

    Стоп-кадр лежит в настройке «Погода на фоне» и показывается, пока живой режим не
    работает («не включён» или «заряд ниже 30 %») — так он один на оба случая. Движение
    лежит в настройке «Живые эффекты» и спрашивает «Погоду на фоне» выражением: вложить
    одну настройку в другую нельзя."""

    def branches(moving: bool, guard: str) -> list:
        k = 1.0 if moving else 0.6                    # стоп-кадр тише: он за текстом всё время
        pre = "fx" if moving else "st"
        g = f"{guard} && "

        def rain(speed, alpha, name):
            a = round(alpha * k)
            if moving:
                return _scroll_v(f"fx_{name}", "fx_rain", speed, INFO, a)
            return _still_v(f"st_{name}", "fx_rain", INFO, a)

        def snow(speed, alpha, name):
            a = round(alpha * k)
            if not moving:
                return _still_v(f"st_{name}", "fx_snow", TEXT, a)
            layer = _scroll_v(f"fx_{name}", "fx_snow", speed, TEXT, a)
            # снег покачивается: треугольная волна ±6 px за 8 с (без тригонометрии)
            layer.children.insert(0, tf("x", "(abs(([SECOND_MILLISECOND] % 8) - 4) - 2) * 3"))
            return layer

        def band(name, res, speed, y, alpha):
            a = round(alpha * k)
            if moving:
                return _scroll_h(f"fx_{name}", res, speed, y, DIM, a)
            return img(f"st_{name}", res, 0, y, SIZE, HALF, tint=DIM, alpha=a)

        def stars(name, pts, alpha, expr):
            """Слой звёзд: у каждой — спрайт-точка (1 px) или крестик (3 px) со своей яркостью;
            в живом режиме слой мерцает целиком (alpha группы)."""
            sprites = [E("PartImage", x=x - 1, y=y - 1, width=3, height=3, alpha=v, tintColor=TEXT)[
                           E("Image", resource="star_cross")] if cross else
                       E("PartImage", x=x, y=y, width=1, height=1, alpha=v, tintColor=TEXT)[
                           E("Image", resource="star_dot")]
                       for x, y, v, cross in pts]
            twinkle = anim("alpha", expr, 1.0, fps=LIVE_FPS) if moving else None
            return group(name, 0, 0, SIZE, SIZE, twinkle, sprites, alpha=alpha)

        storm = [rain(60, 170, "storm")]
        if moving:
            storm.append(E("PartDraw", name="fx_lightning", x=0, y=0, width=SIZE, height=SIZE, alpha=0,
                           tintColor=TEXT)[
                tf("alpha", "([SECOND] % 9 == 0 && [MILLISECOND] < 90) ? 90 : "
                            "(([SECOND] % 9 == 0 && [MILLISECOND] >= 170 && [MILLISECOND] < 230) ? 55 : 0)"),
                E("Rectangle", x=0, y=0, width=SIZE, height=SIZE)[E("Fill", color="#FFFFFFFF")]])

        W = f"{g}[WEATHER.IS_AVAILABLE] && "
        sky = condition([
            ("thunder", W + "[WEATHER.CONDITION] == 9", group(f"{pre}_thunder", 0, 0, SIZE, SIZE, storm)),
            ("heavy_rain", W + "[WEATHER.CONDITION] == 4", rain(60, 170, "heavy")),
            ("rain", W + "[WEATHER.CONDITION] == 6", rain(40, 130, "rain")),
            ("light_rain", W + "[WEATHER.CONDITION] == 12", rain(30, 95, "light")),
            ("sleet", W + "[WEATHER.CONDITION] == 10",
             group(f"{pre}_sleet", 0, 0, SIZE, SIZE, rain(30, 90, "sleet_r"), snow(10, 150, "sleet_s"))),
            ("heavy_snow", W + "[WEATHER.CONDITION] == 5", snow(16, 210, "hsnow")),
            ("snow", W + "[WEATHER.CONDITION] == 7", snow(10, 180, "snow")),
            ("light_snow", W + "[WEATHER.CONDITION] == 11", snow(7, 140, "lsnow")),
            ("fog", W + "([WEATHER.CONDITION] == 3 || [WEATHER.CONDITION] == 13)", band("fog", "fx_fog", 2, 140, 90)),
            ("wind", W + "[WEATHER.CONDITION] == 15", band("wind", "fx_wind", 10, 110, 120)),
            ("new_year", g + NEW_YEAR, snow(10, 180, "ny")),
        ])
        # звёзды — двумя отдельными условиями: слой «a» общий для ясной ночи и переменной
        # облачности, и в документе он записан один раз, а не в каждой ветке
        night = W + "![WEATHER.IS_DAY] && "
        clear = "([WEATHER.CONDITION] == 1 || [WEATHER.CONDITION] == 8)"
        stars_a = condition([("stars", night + f"({clear} || [WEATHER.CONDITION] == 14)",
                              stars(f"{pre}_stars_a", A["stars"]["a"], 200, "([SECOND] % 2 == 0) ? 220 : 60"))])
        stars_b = condition([("stars", night + clear,
                              stars(f"{pre}_stars_b", A["stars"]["b"], 60 if moving else 120,
                                    "([SECOND] % 2 == 0) ? 60 : 220"))])
        return [sky, stars_a, stars_b]

    still_fx = bool_cfg("wxbg", group("fx_still", 0, 0, SIZE, SIZE, ambient(0, 0.3),
                                      branches(False, f"!({LIVE})")))
    live_fx = live_only(group("fx", 0, 0, SIZE, SIZE, ambient(0, 0.3),
                              branches(True, f"{WXBG_ON} && {BATTERY_OK}")))
    return [still_fx, live_fx]


def _rot(smooth=False):
    """Поворот вслед за секундами. Шагом — значение меняется раз в секунду, и кадр
    рисуется раз в секунду. Плавно («Плавная комета») — каждую секунду Animation длиной
    в секунду при 30 кадрах/с, то есть перерисовка без остановки, пока горит экран."""
    if smooth:
        return anim("angle", "[SECOND] * 6", 1, "LINEAR", fps=RING_FPS, angleDirection="CLOCKWISE")
    return tf("angle", "[SECOND] * 6")


def _sweep_arc(r, a0, thickness, colors, cap="BUTT") -> E:
    """Дуга от a0 до 0° с угловым градиентом (белый с альфой — красится tintColor)."""
    return E("Arc", centerX=C, centerY=C, width=2 * r, height=2 * r, startAngle=a0, endAngle=0)[
        E("Stroke", color="#FFFFFFFF", thickness=thickness, cap=cap)[
            E("SweepGradient", centerX=C, centerY=C, startAngle=a0, endAngle=0, colors=colors,
              positions="0 1")]]


HEAD_Y = 4      # голова секунд и метки «Погони» начинаются в 4 px от края: круглый торец не режется


def seconds_ring() -> E:
    """Стили кольца — выбор в настройках «Секунды». Секунды шагают раз в секунду, кроме
    «Плавной кометы»; «Погоня» вместо секунд показывает часы и минуты и меняется раз в
    минуту, «Без секунд» — пусто. Кольцо не вкладывается в «Живые эффекты»: настройка
    внутри варианта другой настройки роняет редактор Samsung (см. check_refs.py).

    Это единственное место экономного режима, где есть [SECOND]: выбрал стиль без секунд —
    и в сцене не остаётся ничего, что менялось бы чаще раза в минуту."""
    r = 213

    def comet(name, smooth):
        return E("PartDraw", name=name, x=0, y=0, width=SIZE, height=SIZE, tintColor=INFO)[
            _rot(smooth), ambient(0, 0.3),
            _sweep_arc(r, -64, 5, "#00FFFFFF #FFFFFFFF", cap="ROUND"),
            line(C, HEAD_Y, C, 27, WHITE, 3, cap="ROUND")]
    # служебные дети (Transform, Variant, Launch) — раньше содержимого:
    # так документ валиден и по строгой XSD 1.1, и по её копии для XSD 1.0
    scanner = E("PartDraw", name="sec_radar", x=0, y=0, width=SIZE, height=SIZE, tintColor=INFO)[
        _rot(), ambient(0, 0.3),
        _sweep_arc(110, -42, 200, "#00FFFFFF #3AFFFFFF"),
        line(C, HEAD_Y, C, C, "#70FFFFFF", 1.5),
        line(C, HEAD_Y, C, 27, WHITE, 3, cap="ROUND")]

    sweep_end = "[SECOND] * 6 + 3"
    mask = E("PartDraw", name="sec_mask", x=0, y=0, width=SIZE, height=SIZE, renderMode="MASK")[
        E("Arc", centerX=C, centerY=C, width=2 * r, height=2 * r, startAngle=-3, endAngle=3)[
            E("Stroke", color="#FFFFFFFF", thickness=20),
            tf("endAngle", sweep_end)]]
    lit = ticks_draw("sec_lit", CHROME)
    ticks = group("sec_ticks", 0, 0, SIZE, SIZE,
                  group("seconds_lit", 0, 0, SIZE, SIZE, ambient(0, 0.3), mask, lit),
                  E("PartDraw", name="sec_head", x=0, y=0, width=SIZE, height=SIZE)[
                      _rot(), ambient(0, 0.3), line(C, HEAD_Y, C, 24, INFO, 3, cap="ROUND")])

    def blip(k, alpha, tint):
        return E("PartDraw", name=f"sec_p{k}", x=0, y=0, width=SIZE, height=SIZE, alpha=alpha, tintColor=tint)[
            tf("angle", f"([SECOND] - {k}) * 6"), ambient(0, 0.3),
            line(C, HEAD_Y, C, 23, WHITE, 4 if k == 0 else 3, cap="ROUND")]

    pulse_style = group("sec_pulse", 0, 0, SIZE, SIZE, blip(4, 28, CHROME), blip(3, 55, CHROME),
                        blip(2, 95, CHROME), blip(1, 160, CHROME), blip(0, 255, INFO))

    # плавная комета ниже 30 % заряда шагает, как обычная: 30 кадров/с не добивают батарею
    smooth = group("sec_smooth_any", 0, 0, SIZE, SIZE,
                   condition([("charged", BATTERY_OK, comet("sec_smooth", True))],
                             default=comet("sec_smooth_low", False)))

    # «Погоня»: Луна идёт по кольцу как часовая стрелка, Хати гонится за ней как минутная —
    # миф о волке, что гонит Луну по небу. Догнал (стрелки сошлись, 11 раз за 12 часов) —
    # затмение: на минуту-две Луна краснеет, а Хати не видно. Кольцо меняется раз в минуту.
    hour_angle = "(([HOUR_0_23] % 12) * 30 + [MINUTE] * 0.5)"
    caught = "abs((5.5 * [MINUTE] - 30 * ([HOUR_0_23] % 12) + 360) % 360 - 180) > 176"

    def moon_mark(name, fill, ring):
        return E("PartDraw", name=name, x=0, y=0, width=SIZE, height=SIZE)[
            tf("angle", hour_angle), ambient(0, 0.3),
            E("Ellipse", x=C - 11, y=HEAD_Y - 1, width=22, height=22)[E("Stroke", color=ring, thickness=2)],
            E("Ellipse", x=C - 7, y=HEAD_Y + 3, width=14, height=14)[E("Fill", color=fill)]]

    # Хати — клин по ходу часовой стрелки и след за ним. Волчья голова из примитивов на
    # 20 px читалась кляксой (пробовали в превью) — клин честнее
    hati = E("PartDraw", name="sec_hati", x=0, y=0, width=SIZE, height=SIZE, tintColor=CHROME)[
        tf("angle", "[MINUTE] * 6"), ambient(0, 0.3),
        _sweep_arc(207, -34, 4, "#00FFFFFF #E0FFFFFF"),
        line(C - 8, HEAD_Y, C + 8, HEAD_Y + 8, WHITE, 4.5, cap="ROUND"),
        line(C - 8, HEAD_Y + 16, C + 8, HEAD_Y + 8, WHITE, 4.5, cap="ROUND")]
    chase = group("sec_chase", 0, 0, SIZE, SIZE,
                  condition([("caught", caught, moon_mark("sec_eclipse", CHROME, TEXT))],
                            default=group("sec_run", 0, 0, SIZE, SIZE, hati, moon_mark("sec_moon", TEXT, DIM))))

    opts = {"comet": comet("sec_comet", False), "scanner": scanner, "ticks": ticks, "pulse": pulse_style,
            "off": nothing("sec_off"), "smooth": smooth, "chase": chase}
    return list_cfg("secs", {i: opts[i] if opts[i].tag == "Group" else group(f"secs_{i}", 0, 0, SIZE, SIZE, opts[i])
                             for i in SEC_STYLES})


# ── дуга события сверху (LONG_TEXT) ──────────────────────────────────────

def arc_text(name, color, template=None, params=(), literal=None, alpha=None, segment=None, align="CENTER") -> E:
    r, span = L["arc_r"], L["arc_span"]
    start, end = segment or (-span, span)
    if literal is not None:
        content = literal
    else:
        content = E("Template")[template, [E("Parameter", expression=p) for p in params]]
    return E("PartText", name=name, x=0, y=0, width=SIZE, height=SIZE, alpha=alpha)[
        E("TextCircular", centerX=C, centerY=C, width=2 * r, height=2 * r,
          startAngle=start, endAngle=end, align=align, ellipsis=True, isAutoSize=True)[
            E("Font", family=SEMI, size=L["arc_size"], minSize=14, color=color)[content]]]


FORECAST_OK = ("[WEATHER.IS_AVAILABLE] && [WEATHER.HOURS.1.IS_AVAILABLE] && [WEATHER.HOURS.2.IS_AVAILABLE] && "
               "[WEATHER.HOURS.3.IS_AVAILABLE]")


def forecast_arc() -> E:
    """Событий нет — на дуге прогноз с часов (Samsung Weather). Сейчас сухо, а в ближайшие
    три часа осадки — волк чует непогоду: дуга говорит, через сколько и что будет. Иначе
    температура на три часа вперёд (что сейчас — видно в строке статуса).

    Часы подписаны латинской «h»: кириллическая «ч» у Tektur на этом кегле читается как
    четвёрка («+1ч 6°» выглядело как «+14 6°»). Надписи на дуге не зависят от языка часов:
    в XML циферблата нельзя сослаться на строковый ресурс."""
    soon = [(f"soon{h}", f"{DRY_NOW} && {WET_IN[h]}",
             arc_text(f"arc_soon{h}", TEXT, f"+{h}h  %s°  ·  %s",
                      [f"[WEATHER.HOURS.{h}.TEMPERATURE]", f"[WEATHER.HOURS.{h}.CONDITION_NAME]"]))
            for h in (1, 2, 3)]
    return condition(
        [("new_year", NEW_YEAR, arc_text("arc_ny", CHROME, literal="HAPPY NEW YEAR  //  WOLF OS"))]
        + soon
        + [("fc", FORECAST_OK,
            arc_text("arc_fc", INFO, "+1h %s°  ·  +2h %s°  ·  +3h %s°",
                     ["[WEATHER.HOURS.1.TEMPERATURE]", "[WEATHER.HOURS.2.TEMPERATURE]",
                      "[WEATHER.HOURS.3.TEMPERATURE]"], alpha=230))],
        default=arc_text("arc_empty", DIM, literal="NOCTURNE  //  WOLF OS", alpha=150))


def top_arc_slot() -> E:
    r, span = L["arc_r"], L["arc_span"]

    def idle():
        return condition([("fallback", '[CONFIGURATION.fallback] == "TRUE"', forecast_arc())])

    def body():
        return condition(
            [("tt", "[COMPLICATION.TITLE] != null && [COMPLICATION.TEXT] != null",
              [arc_text("arc_title", INFO, "%s", ["[COMPLICATION.TITLE]"], segment=(-span, -2), align="END"),
               arc_text("arc_text", TEXT, "%s", ["[COMPLICATION.TEXT]"], segment=(2, span), align="START")]),
             ("t", "[COMPLICATION.TEXT] != null", arc_text("arc_t", TEXT, "%s", ["[COMPLICATION.TEXT]"])),
             ("title", "[COMPLICATION.TITLE] != null", arc_text("arc_only", TEXT, "%s", ["[COMPLICATION.TITLE]"]))],
            default=idle())

    return E("ComplicationSlot", slotId="5", displayName="slot_top", x=0, y=0, width=SIZE, height=SIZE,
             supportedTypes="LONG_TEXT SHORT_TEXT EMPTY")[
        E("DefaultProviderPolicy", defaultSystemProvider="NEXT_EVENT", defaultSystemProviderType="LONG_TEXT"),
        # Рантайм Samsung обрезает содержимое слота по BoundingArc, а width у неё —
        # ВНЕШНИЙ диаметр (толщина откладывается внутрь).
        E("BoundingArc", centerX=C, centerY=C, width=2 * (r + 14), height=2 * (r + 14), thickness=26,
          startAngle=-span - 1, endAngle=span + 1),
        E("Complication", type="LONG_TEXT")[body()],
        E("Complication", type="SHORT_TEXT")[body()],
        E("Complication", type="EMPTY")[idle()],
        ambient(0, 0.3),
    ]


# ── большие круглые усложнения ───────────────────────────────────────────

COMP_TYPES = "SHORT_TEXT RANGED_VALUE GOAL_PROGRESS WEIGHTED_ELEMENTS MONOCHROMATIC_IMAGE SMALL_IMAGE EMPTY"
RANGED = ("clamp(([COMPLICATION.RANGED_VALUE_VALUE] - [COMPLICATION.RANGED_VALUE_MIN]) / "
          "([COMPLICATION.RANGED_VALUE_MAX] - [COMPLICATION.RANGED_VALUE_MIN]), 0, 1)")
GOAL = "clamp([COMPLICATION.GOAL_PROGRESS_VALUE] / [COMPLICATION.GOAL_PROGRESS_TARGET_VALUE], 0, 1)"


def comp_base(D, kind="plain") -> list:
    """Круг «линии на пустоте»: подложка цветом панели (светлее сверху) и тонкое кольцо.
    kind: plain — значение без шкалы: по кольцу две скобки цветом темы, как прицел (так
    круг весит столько же, сколько сосед со шкалой прогресса); scale — под шкалу;
    empty — пустой слот, кольцо пунктиром."""
    c, r = D / 2, D / 2 - 3
    fill = E("PartDraw", name="comp_fill", x=0, y=0, width=D, height=D, tintColor=PANEL)[
        E("Ellipse", x=3, y=3, width=D - 6, height=D - 6)[
            E("Fill", color=WHITE)[E("LinearGradient", startX=0, startY=3, endX=0, endY=D - 3,
                                     colors="#60FFFFFF #00FFFFFF", positions="0 1")]]]
    ring = E("PartDraw", name="comp_ring", x=0, y=0, width=D, height=D, alpha=110 if kind == "empty" else 160)[
        E("Ellipse", x=3, y=3, width=D - 6, height=D - 6)[
            E("Stroke", color=DIM, thickness=2, dashIntervals="4 4" if kind == "empty" else None)]]
    out = [fill, ring]
    if kind == "plain":
        def bracket(a0, a1):
            return E("Arc", centerX=c, centerY=c, width=2 * r, height=2 * r, startAngle=a0, endAngle=a1)[
                E("Stroke", color=CHROME, thickness=4, cap="ROUND")]
        out.append(E("PartDraw", name="comp_accent", x=0, y=0, width=D, height=D)[
            bracket(-72, -18), bracket(108, 162)])
    return out


def comp_progress(D, frac) -> E:
    """Прогресс — дуга по кольцу от 12 часов; доезжает плавно, когда приходит новое значение."""
    c, r = D / 2, D / 2 - 3
    return E("PartDraw", name="comp_progress", x=0, y=0, width=D, height=D)[
        E("Arc", centerX=c, centerY=c, width=2 * r, height=2 * r, startAngle=0, endAngle=0)[
            E("Stroke", color=CHROME, thickness=5, cap="ROUND"),
            anim("endAngle", f"clamp(360 * {frac}, 1, 360)", 0.8, "EASE_OUT")]]


def comp_weighted(D) -> E:
    c, r = D / 2, D / 2 - 3
    return E("PartDraw", name="comp_weights", x=0, y=0, width=D, height=D)[
        E("Arc", centerX=c, centerY=c, width=2 * r, height=2 * r, startAngle=0, endAngle=360)[
            E("WeightedStroke", colors="[COMPLICATION.WEIGHTED_ELEMENTS_COLORS]",
              weights="[COMPLICATION.WEIGHTED_ELEMENTS_WEIGHTS]", thickness=5, discreteGap=4)]]


def comp_texts(D) -> E:
    """Значение — 28–32 px, подпись — 16–17 px, значок — 24–28 px (для круга 92 px).
    Подпись — цветом текста на 80 %: приглушённый цвет темы под ночной вуалью не читался.
    Значок — цветом темы (сердце пульса — красное на «Киберпанке»)."""
    s = D / 92.0

    def R(v):
        return round(v * s)

    def val(y, h, size, pad=11):
        return text("val", R(pad), R(y), D - 2 * R(pad), R(h), BOLD, R(size), TEXT, "%s",
                    ["[COMPLICATION.TEXT]"], autosize=True)

    def ttl(y, h, size, pad=17):
        return text("ttl", R(pad), R(y), D - 2 * R(pad), R(h), SEMI, R(size), TEXT, "%s",
                    ["[COMPLICATION.TITLE]"], autosize=True, alpha=205)

    def ico(y, sz):
        return img("ico", "[COMPLICATION.MONOCHROMATIC_IMAGE]", (D - R(sz)) // 2, R(y), R(sz), R(sz), tint=CHROME)

    return condition(
        [("it", "[COMPLICATION.MONOCHROMATIC_IMAGE] != null && [COMPLICATION.TITLE] != null",
          [ico(11, 24), val(35, 30, 28), ttl(63, 19, 16)]),
         ("i", "[COMPLICATION.MONOCHROMATIC_IMAGE] != null",
          [ico(13, 28), val(44, 32, 30)]),
         ("t", "[COMPLICATION.TITLE] != null",
          [val(22, 36, 32), ttl(57, 21, 17)])],
        default=val(28, 36, 32))


def policy(system, system_type, primary=None, primary_type=None) -> E:
    """Источник по умолчанию: сначала приложение Samsung (имя компонента снято с часов
    Galaxy Watch8 Classic, One UI 8), если система его не примет — системный."""
    return E("DefaultProviderPolicy", defaultSystemProvider=system, defaultSystemProviderType=system_type,
             primaryProvider=primary, primaryProviderType=primary_type if primary else None)


SHEALTH = "com.samsung.android.wear.shealth/com.samsung.android.wear.shealth.complications."
SWEATHER = "com.samsung.android.watch.weather/com.samsung.android.watch.weather."
# компоненты усложнений Samsung, снятые с часов (типы — что они отдают); по умолчанию
# стоят пульс и шаги, остальные выбираются в настройках слота
PROVIDERS = {
    "heart": SHEALTH + "heartrate.HeartrateComplicationProviderService",      # ICON,SMALL_IMAGE,SHORT_TEXT
    "steps": SHEALTH + "steps.StepsComplicationProviderService",              # GOAL_PROGRESS,RANGED,SHORT/LONG
    "stress": SHEALTH + "stress.StressComplicationProviderService",           # ICON,SMALL_IMAGE,SHORT_TEXT
    "sleep": SHEALTH + "sleep.SleepComplicationProviderService",              # ICON,SHORT_TEXT,LONG_TEXT
    "sun": SWEATHER + "complication.SunriseSunsetComplicationService",        # SHORT_TEXT,ICON
}
WEATHER_APP = SWEATHER + "ui.WeatherActivity"


def comp_slot(slot_id, cx, cy, D, label, policy_el, offset=0.0) -> E:
    x, y = cx - D // 2, cy - D // 2
    big = round(D * 0.46)
    pw, ph = 11 * IS, 10 * IS                  # лапа
    blocks = [
        E("Complication", type="SHORT_TEXT")[comp_base(D), comp_texts(D)],
        E("Complication", type="RANGED_VALUE")[comp_base(D, "scale"), comp_progress(D, RANGED), comp_texts(D)],
        E("Complication", type="GOAL_PROGRESS")[comp_base(D, "scale"), comp_progress(D, GOAL), comp_texts(D)],
        E("Complication", type="WEIGHTED_ELEMENTS")[comp_base(D, "scale"), comp_weighted(D), comp_texts(D)],
        E("Complication", type="MONOCHROMATIC_IMAGE")[
            comp_base(D), img("ico", "[COMPLICATION.MONOCHROMATIC_IMAGE]", (D - big) // 2, (D - big) // 2,
                              big, big, tint=CHROME)],
        E("Complication", type="SMALL_IMAGE")[
            comp_base(D), img("pic", "[COMPLICATION.SMALL_IMAGE]", (D - big - 8) // 2, (D - big - 8) // 2,
                              big + 8, big + 8)],
        E("Complication", type="EMPTY")[
            comp_base(D, "empty"),
            img("paw", "ic_paw", (D - pw) // 2, (D - ph) // 2, pw, ph, tint=DIM, alpha=110)],
    ]
    return E("ComplicationSlot", slotId=str(slot_id), displayName=label, x=x, y=y, width=D, height=D,
             supportedTypes=COMP_TYPES)[
        policy_el,
        E("BoundingOval", x=0, y=0, width=D, height=D),
        blocks, ambient(0, 0.35, offset)]


# ── центр: дата, время, строка статуса ───────────────────────────────────

def date_block() -> E:
    y, h, size, sep = L["date"]
    x0, x1 = C - 84, C + 86
    y, h = y + 6, h - 6  # по углам над датой начинается дуга события

    def day(name, template, params):
        return text(name, sep + 9 - x0, 0, x1 - sep - 9, h, BOLD, size, TEXT, template, params, align="START")

    return group("date", x0, y, x1 - x0, h,
                 E("Launch", target="CALENDAR"),
                 text("dow", 0, 0, sep - 9 - x0, h, BOLD, size, CHROME, "%s", ["[DAY_OF_WEEK_S]"],
                      align="END", upper=True, autosize=True),
                 E("PartDraw", name="date_sep", x=sep - 2 - x0, y=0, width=4, height=h, alpha=200)[
                     line(2, 8, 2, h - 8, DIM, 2)],
                 # порядок дня и месяца — настройкой: «16.11» или «11/16»
                 list_cfg("datefmt", {"dm": day("date_dm", "%s.%s", ["[DAY_Z]", "[MONTH_Z]"]),
                                      "md": day("date_md", "%s/%s", ["[MONTH_Z]", "[DAY_Z]"]),
                                      "short": text("date_short", sep + 9 - x0, 0, x1 - sep - 9, h,
                                                    BOLD, 25, TEXT, "%s %s", ["[DAY_Z]", "[MONTH_S]"],
                                                    align="START", upper=True, autosize=True)}),
                 # в AOD дата чуть ярче прежнего (175 против 150): день недели цветом темы
                 # на чёрном при 150 терялся
                 ambient(175))


def time_block() -> E:
    size, h = A["time"]["size"], A["time"]["box_h"]
    w = L["time_w"]
    x, y = C - w // 2, L["time_y"]

    def tt(dx, color, alpha=None, amb=None):
        return E("TimeText", format="hh:mm", hourFormat="SYNC_TO_DEVICE", align="CENTER",
                 x=dx, y=0, width=w, height=h, alpha=alpha)[
            ambient(amb, 0.5) if amb is not None else None,
            E("Font", family=TIME_FONT, size=size, color=color)]

    def clock(*texts, mask=False):
        return E("DigitalClock", x=0, y=0, width=w, height=h, renderMode="MASK" if mask else None)[texts]

    def fill(name, color, alpha=None, extra=()):
        return E("PartDraw", name=name, x=0, y=0, width=w, height=h, alpha=alpha)[
            extra, E("Rectangle", x=0, y=0, width=w, height=h)[E("Fill", color=color)]]

    # мягкое свечение за цифрами — только в живом режиме: в покое его почти не видно,
    # а растянутая картинка 400×160 рисовалась бы каждый кадр
    gw, gh = A["glow_wide"]["w"], A["glow_wide"]["h"]
    glow_img = live_only(img("time_glow", "glow_wide", (w - gw) // 2, (h - gh) // 2, gw, gh, tint=CHROME, alpha=54,
                             extra=[ambient(0, 0.5),
                                    pulse("alpha", "([SECOND] % 4 >= 2) ? 38 : 70", 54, 1.8, low=0)]))

    def ghosts():
        # глитч-сдвиг: голубая и красная копии времени по бокам (у роллера — свои, по его лентам);
        # в пятницу 13-го копии расходятся втрое шире — день такой. Широкие копии стоят под
        # условием по календарю: в остальные дни их в дереве нет
        return [group("glitch_ghosts", 0, 0, w, h, glitch_gate(),
                      clock(tt(-3, INFO, 150, 0), tt(3, CHROME, 170, 0))),
                condition([("f13", FRIDAY_13,
                            group("glitch_f13", 0, 0, w, h, glitch_gate(),
                                  clock(tt(-9, INFO, 90, 0), tt(9, CHROME, 100, 0))))])]

    def aod_only():
        # AOD: цифры цветом темы через две строки (маска по цифрам × полосы 2 из 4):
        # светится вдвое меньше пикселей, а на вид — ЭЛТ. Полосы — колонка в 1 px.
        return group("time_aod", 0, 0, w, h,
                     ambient(AOD_TIME, 0.5),
                     clock(tt(0, WHITE), mask=True),
                     img("aod_rows", "aod_scan", 0, 0, w, h, tint=CHROME),
                     alpha=0)

    # неон: маска по цифрам → цвет темы, сверху блик цветом текста (верхняя пятая часть,
    # сходит к 60 % высоты), сканлайны. Блик короче прежнего (был до 42 % и сходил к 90 %):
    # цифры насыщеннее, а ток панели на них — на четверть меньше, белый пиксель самый дорогой
    neon = group("time_neon", 0, 0, w, h,
                 ambient(0, 0.5),
                 clock(tt(0, WHITE), mask=True),
                 fill("neon_base", CHROME),
                 vgradient("neon_white", 0, 0, w, h, "#FFFFFFFF #FFFFFFFF #00FFFFFF", "0 0.2 0.6", tint=TEXT),
                 img("neon_scan", "time_scan", 0, 0, w, h, alpha=110))
    # ЭЛТ: те же цифры через строку, что в AOD, только в полную яркость — одна группа на оба
    # режима. Между строками — едва заметная подложка, чтобы цифра читалась цельной
    crt = group("time_crt", 0, 0, w, h,
                ambient(AOD_TIME, 0.5),
                clock(tt(0, WHITE), mask=True),
                fill("crt_base", CHROME, alpha=46, extra=ambient(0, 0.5)),
                img("crt_rows", "aod_scan", 0, 0, w, h, tint=CHROME))
    def bands(name, blocks):
        # Единая маска TimeText сохраняет разрядность и системный формат времени.
        paint = E("PartDraw", name=f"{name}_bands", x=0, y=0, width=w, height=h)[
            [E("Rectangle", x=x0, y=y0, width=bw, height=bh)[E("Fill", color=color)]
             for x0, y0, bw, bh, color in blocks]]
        return group(f"digits_{name}", 0, 0, w, h, ghosts(), group(
            f"time_{name}", 0, 0, w, h, ambient(0), clock(tt(0, WHITE), mask=True), paint), aod_only())

    def duo():
        # У «11» и «08» разная ширина. Цвет привязывается к полю времени, а не к пикселям.
        def part(fmt, pos, align, color):
            return E("TimeText", format=fmt, hourFormat="SYNC_TO_DEVICE", align=align,
                     x=pos, y=0, width=w // 2 - 19, height=h)[
                E("Font", family=TIME_FONT, size=size, color=color)]

        def halves(name, dx=0, tint=None, alpha=None):
            return group(name, dx, 0, w, h,
                         clock(part("hh", 0, "END", tint or TEXT),
                               part("mm", w // 2 + 19, "START", tint or CHROME)),
                         text(name + "_colon", w // 2 - 20, 0, 40, h, TIME_FONT, size, tint or INFO,
                              literal=":"), alpha=alpha)

        trails = group("duo_glitch", 0, 0, w, h, glitch_gate(),
                       halves("duo_cold", -3, INFO, 150), halves("duo_hot", 3, CHROME, 170))
        return group("digits_duo", 0, 0, w, h, group("duo_active", 0, 0, w, h,
                     ambient(0), trails, halves("duo_clock")), aod_only())

    digits = {
        "neon": group("digits_neon", 0, 0, w, h, ghosts(), neon, aod_only()),
        "roller": group("digits_roller", 0, 0, w, h, roller(w, h), aod_only()),
        "plain": group("digits_plain", 0, 0, w, h, ghosts(), clock(tt(0, TEXT, 255, 0)), aod_only()),
        "crt": group("digits_crt", 0, 0, w, h, crt),
        "solid": group("digits_solid", 0, 0, w, h, ghosts(), clock(tt(0, CHROME, 255, 0)), aod_only()),
        "duo": duo(),
        "horizon": bands("horizon", [(0, 0, w, 62, CHROME), (0, 65, w, 45, TEXT),
                                     (0, 103, w, 4, INFO)]),
    }
    gb = A["glitch"]       # кадры обрезаны по общей рамке: x, y — её смещение в исходном кадре
    # глитч-всплеск — разово, когда поднимаешь запястье (не каждую минуту)
    burst = E("PartAnimatedImage", name="glitch_burst",
                                 x=(w - gb["full_w"]) // 2 + gb["x"], y=(h - gb["full_h"]) // 2 + gb["y"],
                                 width=gb["w"], height=gb["h"], tintColor=INFO, alpha=170)[
        ambient(0),
        E("AnimationController", play="ON_VISIBLE", beforePlaying="HIDE",
          afterPlaying="HIDE", repeat=False, loopCount=1),
        E("SequenceImages", loopCount=1, frameRate=20)[
            [E("Image", resource=f"glitch_{i}") for i in range(A["glitch"]["frames"])]]]
    for style, layer in digits.items():
        if style != "crt":
            layer.add(condition([("burst", f"({GLITCH_ON}) && {BATTERY_OK}", burst)]))
    # Невидимые поля рамки цифр заходят на соседние действия. Тап ограничен видимой строкой.
    return group("time", x, y, w, h,
                 tf("scaleX", f"({PANEL_ON}) ? 0.86 : 1"),
                 glow_img, list_cfg("digits", digits))


HOUR = "([IS_24_HOUR_MODE] ? [HOUR_0_23] : [HOUR_1_12])"
DIGITS = [f"floor({HOUR} / 10)", f"{HOUR} % 10", "floor([MINUTE] / 10)", "[MINUTE] % 10"]


def roller(w, h) -> E:
    """Роллер: каждая цифра — лента 0–9, которая доезжает до новой цифры с отскоком
    (Animation OVERSHOOT) — как механический счётчик. Едет раз в минуту, на полсекунды.

    Ленты лежат под маской-окном во всю строку: за окно они выходят только по вертикали,
    поэтому четырём цифрам хватает одного прямоугольника. Окон два — у цифр и у их
    глитч-копий (раньше своё окно было у каждой ленты: двенадцать масок и столько же слоёв)."""
    R = A["roller"]
    cw, ch, kw = R["cell_w"], R["cell_h"], R["colon_w"]
    x0 = (w - (4 * cw + kw)) // 2
    y0 = (h - ch) // 2
    xs = [x0, x0 + cw, x0 + 2 * cw + kw, x0 + 3 * cw + kw]
    pad = 4                                     # поля окна под глитч-копии: они сдвинуты на ±3 px

    def ribbon(name, res, i, expr, tint, dx=0, alpha=None):
        return img(name, res, xs[i] + dx, 0, cw, ch * 10, tint=tint, alpha=alpha,
                   extra=anim("y", f"-({expr}) * {ch}", 0.55, "OVERSHOOT"))

    def window(name):
        return E("PartDraw", name=name, x=0, y=0, width=w, height=ch, renderMode="MASK")[
            E("Rectangle", x=x0 - pad, y=0, width=4 * cw + kw + 2 * pad, height=ch)[E("Fill", color=WHITE)]]

    ghosts = group("roll_ghosts", 0, 0, w, ch, glitch_gate(), window("ghost_window"),
                   [ribbon(f"ghost_a{i}", "roll_core", i, e, INFO, -3, 150) for i, e in enumerate(DIGITS)],
                   [ribbon(f"ghost_b{i}", "roll_core", i, e, CHROME, 3, 170) for i, e in enumerate(DIGITS)])
    digits = group("roll_digits", 0, 0, w, ch, window("roll_window"),
                   [ribbon(f"core{i}", "roll_core", i, e, CHROME) for i, e in enumerate(DIGITS)],
                   [ribbon(f"hi{i}", "roll_hi", i, e, TEXT) for i, e in enumerate(DIGITS)])
    colon = [img("colon_core", "roll_colon", x0 + 2 * cw, 0, kw, ch, tint=CHROME),
             img("colon_hi", "roll_colon_hi", x0 + 2 * cw, 0, kw, ch, tint=TEXT)]
    return group("roller", 0, y0, w, ch, ambient(0, 0.5), ghosts, digits, colon)


def info_block() -> list:
    """Строка статуса под временем: «76 ▭  ☾  ☁ 7°» — числа снаружи, значки у Луны.
    Батарея, Луна и погода — в одной пиксельной сетке (точка рисунка = 3 px экрана).
    Знака «%» нет: рядом значок батареи, а без знака строка симметрична относительно Луны."""
    y, h, size = L["info"]
    s = A["moon"]["size"]                      # Луна по центру строки
    mw, gap, gw = 52, 12, 148                  # зона тапа Луны, зазор до значков, ширина групп
    bw, bh = 12 * IS, 7 * IS                   # батарея 36×21
    biy = (h - bh) // 2
    bx = gw + mw // 2 - s // 2 - gap - bw      # значок батареи: правый край в gap от Луны
    fw, fh = 8 * IS - 4, 4 * IS - 4

    def level(color):
        # уровень наезжает плавно, когда меняется процент (раз в несколько минут)
        return E("PartDraw", name="batt_fill", x=bx + IS + 2, y=biy + IS + 2, width=fw, height=fh)[
            E("Rectangle", x=0, y=0, width=fw, height=fh)[
                E("Fill", color=color),
                anim("width", f"clamp({fw} * [BATTERY_PERCENT] / 100, 2, {fw})", 0.8, "EASE_OUT")]]

    def state(name, color, *icon):
        # число — того же цвета, что значок: низкий заряд — цвет темы, зарядка — цвет данных
        return group(name, 0, 0, gw, h, icon,
                     text("pct", 0, 0, bx - 8, h, BOLD, size, color, "%s", ["[BATTERY_PERCENT]"], align="END"))

    batt_state = condition(
        [("chg", "[BATTERY_CHARGING_STATUS]",
          state("batt_chg", INFO,
                img("bolt", "ic_bolt", bx + (bw - 7 * IS) // 2, (h - 9 * IS) // 2, 7 * IS, 9 * IS, tint=INFO))),
         ("low", "[BATTERY_IS_LOW] || [BATTERY_PERCENT] <= 15",
          state("batt_low", CHROME, img("batt", "ic_battery", bx, biy, bw, bh, tint=CHROME), level(CHROME)))],
        default=state("batt_ok", TEXT, img("batt", "ic_battery", bx, biy, bw, bh, tint=DIM), level(TEXT)))
    batt = group("battery", C - mw // 2 - gw, y, gw, h,
                 E("Launch", target="BATTERY_STATUS"),
                 ambient(0, 0.35, 0.05),
                 batt_state)

    # Луна — между батареей и погодой; тап включает музыку (ноктюрн — ночная пьеса)
    halo_w, halo_h = s + 30, s + 18

    def halo(live):
        # мягкое гало. В живом режиме Луна «светит» всегда и пульсирует, в экономном гало
        # есть только в полнолуние: в остальные фазы его почти не видно
        def halo_img(alpha, extra):
            return img("moon_halo", "glow_radial", (mw - halo_w) // 2, (h - halo_h) // 2 + 3, halo_w, halo_h,
                       tint=TEXT, alpha=alpha, extra=extra)
        if live:
            return halo_img(40, pulse("alpha", "([MOON_PHASE_TYPE] == 4) ? (([SECOND] % 4 >= 2) ? 70 : 120) : "
                                               "(([SECOND] % 4 >= 2) ? 22 : 44)",
                                      "([MOON_PHASE_TYPE] == 4) ? 95 : 33", 1.8, low=0))
        return condition([("full", "[MOON_PHASE_TYPE] == 4", halo_img(95, still("alpha", 95, low=0)))])

    moon = group("moon", C - mw // 2, y, mw, h,
                 E("Launch", target="MUSIC_PLAYER"),
                 ambient(0, 0.35, 0.1),
                 motion(halo),
                 E("PartText", name="moon_phase", x=(mw - s) // 2, y=(h - s) // 2, width=s, height=s,
                   tintColor=TEXT, alpha=235)[
                     E("Text")[E("BitmapFont", family="moon", size=s)[
                         E("Template")["%s", E("Parameter", expression="[MOON_PHASE_TYPE]")]]]])

    ws = A["weather"]["size"]
    wix = s // 2 + gap - mw // 2               # зеркально батарее: левый край значка в gap от Луны

    def wx_icon(kind):
        return E("PartText", name=f"wx_{kind}", x=wix, y=(h - ws) // 2, width=ws, height=ws, tintColor=INFO)[
            E("Text")[E("BitmapFont", family=f"wx_{kind}", size=ws)[
                E("Template")["%s", E("Parameter",
                                      expression="([WEATHER.CONDITION] <= 15) ? [WEATHER.CONDITION] : 0")]]]]

    tx = wix + ws + 6
    # «волк чует непогоду»: сейчас сухо, а в ближайшие три часа осадки — капля на значке
    dr = A["drop"]
    soon = condition([("soon", WET_SOON,
                       group("wx_soon", wix + ws - dr["w"] + 5, (h - ws) // 2 - 5, dr["w"], dr["h"],
                             img("drop_bg", "ic_drop_bg", 0, 0, dr["w"], dr["h"]),
                             img("drop", "ic_drop", 0, 0, dr["w"], dr["h"], tint=CHROME)))])
    wx = group("weather", C + mw // 2, y, gw, h,
               E("Launch", target=WEATHER_APP),
               ambient(0, 0.35, 0.15),
               condition(
                   [("ok", "[WEATHER.IS_AVAILABLE]",
                     group("wx_ok", 0, 0, gw, h,
                           condition([("day", "[WEATHER.IS_DAY]", wx_icon("day"))], default=wx_icon("night")),
                           soon,
                           text("temp", tx, 0, gw - tx, h, BOLD, size, TEXT, "%s°",
                                ["[WEATHER.TEMPERATURE]"], align="START")))],
                   default=group("wx_na", 0, 0, gw, h,
                                 img("wx_na_icon", "wx_unknown", wix, (h - ws) // 2, ws, ws, tint=DIM),
                                 text("temp_na", tx, 0, gw - tx, h, BOLD, size, DIM,
                                      literal="--°", align="START"))))
    return [batt, moon, wx]


# ── CYBER: дуги не дублируют деления физического безеля ───────────────

def instruments() -> E:
    def gauge(name, a0, a1, source, color):
        def arc(col, width, *transforms):
            return E("Arc", centerX=C, centerY=C, width=394, height=394, startAngle=a0, endAngle=a1)[
                E("Stroke", color=col, thickness=width, cap="ROUND"), transforms]

        return E("PartDraw", name=name, x=0, y=0, width=SIZE, height=SIZE)[
            arc("#FF24212D", 4),
            arc(color, 5, tf("endAngle", f"{a0} + {a1 - a0} * clamp({source}, 0, 100) / 100"))]

    def value(name, x, source):
        return text(name, x, 181, 56, 23, BOLD, 18, TEXT, "%s%%", [source], autosize=True)

    def battery():
        return group("side_power", 26, 155, 55, 51, E("Launch", target="BATTERY_STATUS"),
                     condition([("charging", "[BATTERY_CHARGING_STATUS]",
                                 img("plug", "ic_bolt", 20, 2, 15, 20, tint=INFO))],
                               default=img("power", "ic_battery", 15, 7, 26, 15, tint=TEXT)),
                     text("power_pct", 0, 26, 55, 23, BOLD, 18, TEXT, "%s%%",
                          ["[BATTERY_PERCENT]"], autosize=True))

    def pair(name, right):
        return group(name, 0, 0, SIZE, SIZE, gauge("left_arc", -85, -45, "[BATTERY_PERCENT]", INFO),
                     battery(), right)

    steps = pair("steps_panel", [
        gauge("steps_arc", 45, 85, "[STEP_PERCENT]", CHROME),
        img("goal_icon", "ic_paw", 374, 159, 22, 20, tint=CHROME),
        value("goal_pct", 357, "[STEP_PERCENT]")])
    count = pair("step_count_panel", [
        gauge("count_arc", 45, 85, "[STEP_PERCENT]", CHROME),
        img("count_icon", "ic_paw", 374, 159, 22, 20, tint=CHROME),
        text("today", 356, 181, 56, 23, BOLD, 18, TEXT, "%s", ["[STEP_COUNT]"], autosize=True)])
    left = pair("remaining", [
        gauge("remaining_arc", 45, 85, "100 - [STEP_PERCENT]", CHROME),
        img("remaining_icon", "ic_paw", 374, 159, 22, 20, tint=CHROME),
        text("remaining_steps", 357, 181, 56, 23, BOLD, 18, TEXT, "%s",
             ["[STEP_COUNT] >= [STEP_GOAL] ? 0 : [STEP_GOAL] - [STEP_COUNT]"], autosize=True)])
    alerts = pair("notifications", [
        E("PartDraw", name="envelope", x=373, y=161, width=23, height=17)[
            E("Rectangle", x=1, y=1, width=21, height=15)[E("Stroke", color=CHROME, thickness=2)],
            line(1, 2, 11, 10, CHROME, 2), line(11, 10, 22, 2, CHROME, 2)],
        text("unread", 357, 181, 56, 23, BOLD, 18, TEXT, "%s", ["[UNREAD_NOTIFICATION_COUNT]"],
             autosize=True)])
    uv = pair("uv_panel", condition([("ready", "[WEATHER.IS_AVAILABLE]", [
        gauge("uv_arc", 45, 85, "[WEATHER.UV_INDEX] * 100 / 11", CHROME),
        text("uv_title", 357, 156, 56, 23, BOLD, 16, CHROME, literal="UV"),
        text("uv_index", 357, 181, 56, 23, BOLD, 18, TEXT, "%s", ["[WEATHER.UV_INDEX]"])])]))
    rain = pair("rain_panel", condition([("ready", "[WEATHER.IS_AVAILABLE]", [
        gauge("rain_arc", 45, 85, "[WEATHER.CHANCE_OF_PRECIPITATION]", CHROME),
        img("chance_drop", "ic_drop", 377, 157, 16, 22, tint=CHROME),
        value("chance_pct", 357, "[WEATHER.CHANCE_OF_PRECIPITATION]")])]))
    return group("instruments", 0, 0, SIZE, SIZE, ambient(0, 0.3),
                 list_cfg("gauge", {"steps": steps, "rain": rain, "off": pair("battery_only", []),
                                    "count": count, "uv": uv, "left": left, "alerts": alerts}))


def weather_strip() -> E:
    # Не подменяем влажность вероятностью осадков. Прогноз осадков обозначает капля с облаком.
    def current():
        def symbol(kind):
            return E("PartText", name=f"now_{kind}", x=6, y=2, width=34, height=34, tintColor=INFO)[
                E("Text")[E("BitmapFont", family=f"wx_{kind}", size=31)[
                    E("Template")["%s", E("Parameter",
                                          expression="([WEATHER.CONDITION] <= 15) ? [WEATHER.CONDITION] : 0")]]]]
        return [condition([("day", "[WEATHER.IS_DAY]", symbol("day"))], default=symbol("night")),
                text("now_temp", 42, 0, 74, 38, BOLD, 24, TEXT, "%s°", ["[WEATHER.TEMPERATURE]"],
                     align="START", autosize=True)]

    def detail():
        return [current(),
                text("condition_name", 115, 0, 151, 38, SEMI, 18, TEXT, "%s",
                     ["[WEATHER.CONDITION_NAME]"], autosize=True),
                img("chance", "wx_rain", 270, 7, 24, 24, tint=INFO),
                text("rain_chance", 297, 0, 61, 38, BOLD, 18, TEXT, "%s%%",
                     ["[WEATHER.CHANCE_OF_PRECIPITATION]"], autosize=True)]

    hours = [current()]
    for h in (1, 2):
        x = 119 * h
        key = f"WEATHER.HOURS.{h}"
        hours += [text(f"hour_{h}", x, 0, 45, 38, SEMI, 18, INFO, literal=f"+{h}h"),
                  text(f"forecast_{h}", x + 47, 0, 70, 38, BOLD, 22, TEXT, "%s°",
                       [f"[{key}.TEMPERATURE]"], autosize=True)]
    span = [current(), text("day_range", 110, 0, 246, 38, SEMI, 22, TEXT, "%s°  /  %s°",
                            ["[WEATHER.DAY_TEMPERATURE_LOW]", "[WEATHER.DAY_TEMPERATURE_HIGH]"], autosize=True)]

    def row(name, parts):
        return group(name, 39, 206, 360, 38, E("Launch", target=WEATHER_APP), ambient(0, 0.3), parts)

    unavailable = row("missing", [
        img("unknown", "wx_unknown", 114, 3, 32, 32, tint=DIM),
        text("missing_temp", 147, 0, 100, 38, BOLD, 23, DIM, literal="--°")])

    def available(name, content):
        return condition([("wx", "[WEATHER.IS_AVAILABLE]", row(name, content))], default=unavailable)

    # Когда скоро начнутся осадки, сохраняем событие календаря и показываем час в строке погоды.
    upcoming = []
    for h in (1, 2, 3):
        src = f"WEATHER.HOURS.{h}"
        upcoming.append((f"wet_{h}", f"{DRY_NOW} && {WET_IN[h]}", [
            current(), text("starts", 114, 0, 54, 38, BOLD, 19, INFO, literal=f"+{h}h"),
            text("incoming", 170, 0, 127, 38, SEMI, 18, TEXT, "%s",
                 [f"[{src}.CONDITION_NAME]"], autosize=True),
            text("incoming_temp", 300, 0, 58, 38, BOLD, 20, TEXT, "%s°",
                 [f"[{src}.TEMPERATURE]"], autosize=True)]))
    return list_cfg("strip", {
        "now": available("now", detail()),
        "hours": available("hours", condition([
            ("two", "[WEATHER.HOURS.1.IS_AVAILABLE] && [WEATHER.HOURS.2.IS_AVAILABLE]", hours)],
            default=detail())),
        "range": available("range", span),
        "classic": group("moon_row", 0, 0, SIZE, SIZE, info_block()),
        "compact": available("compact", group("centered_temp", 124, 0, 112, 38, current())),
        "hidden": nothing("strip_off"),
        "calm": nothing("strip_calm"),
        "auto": available("adaptive_weather", condition(upcoming, default=detail())),
    })


def extra_slots() -> list:
    # Номера 1, 2, 5 уже используются на часах. У новых полей нет вымышленных источников.
    def slot(sid, label, x, y, w, h, bounds, modes):
        return E("ComplicationSlot", slotId=str(sid), displayName=label, x=x, y=y, width=w, height=h,
                 supportedTypes=" ".join(modes) + " EMPTY")[
            policy("EMPTY", "EMPTY"), bounds,
            [E("Complication", type=k)[v] for k, v in modes.items()],
            E("Complication", type="EMPTY")[nothing(f"empty_{sid}")], ambient(0, 0.3)]

    def badge(sid, cx, side):
        return slot(sid, f"slot_badge_{side}", cx - 18, 65, 36, 36,
                    E("BoundingOval", x=0, y=0, width=36, height=36), {
                        "MONOCHROMATIC_IMAGE": img("badge", "[COMPLICATION.MONOCHROMATIC_IMAGE]",
                                                   5, 5, 26, 26, tint=TEXT),
                        "SMALL_IMAGE": img("badge_color", "[COMPLICATION.SMALL_IMAGE]", 4, 4, 28, 28),
                        "SHORT_TEXT": text("badge_value", 0, 4, 36, 28, SEMI, 16, TEXT, "%s",
                                           ["[COMPLICATION.TEXT]"], autosize=True, min_size=12),
                    })

    def bottom(sid, side, mid):
        # Рисуем от левого края строки к правому вдоль нижней полуокружности.
        a, b = mid + 13, mid - 13

        def caption():
            return E("PartText", name=f"lower_{side}", x=0, y=0, width=SIZE, height=SIZE)[
                E("TextCircular", centerX=C, centerY=C, width=382, height=382,
                  direction="COUNTER_CLOCKWISE", startAngle=a, endAngle=b,
                  align="CENTER", ellipsis=True, isAutoSize=True)[
                    E("Font", family=SEMI, size=16, minSize=13, color=TEXT)[
                        E("Template")["%s", E("Parameter", expression="[COMPLICATION.TEXT]")]]]]

        return slot(sid, f"slot_arc_{side}", 0, 0, SIZE, SIZE,
                    E("BoundingArc", centerX=C, centerY=C, width=406, height=406, thickness=24,
                      direction="COUNTER_CLOCKWISE", startAngle=a, endAngle=b),
                    {"SHORT_TEXT": caption(), "LONG_TEXT": caption()})

    footer = text("footer_value", 0, 0, 84, 24, SEMI, 16, TEXT, "%s", ["[COMPLICATION.TEXT]"], autosize=True)
    return [badge(3, 102, "left"), badge(4, 336, "right"),
            slot(6, "slot_footer", 177, 391, 84, 24, E("BoundingBox", x=0, y=0, width=84, height=24),
                 {"SHORT_TEXT": footer}),
            bottom(7, "left", 207), bottom(8, "right", 153)]


def seated(live: bool) -> E:
    # Слой глаз один и тот же для всех тем, цвет выбирается независимо от шерсти.
    eye_rect = A["shadowcoat"]["eyes"]

    def sprite(name, tint=None, extra=()):
        box = (0, 0, 84, 144) if name == "body" else eye_rect
        return img(f"seat_{name}", f"shadowcoat_{name}", *box, tint=tint, extra=extra)

    def sequence(name, play, frames, box, tint=None, hide=False):
        rest = "HIDE" if hide else "FIRST_FRAME"
        x, y, w, h = box
        return E("PartAnimatedImage", name=name, x=x, y=y, width=w, height=h, tintColor=tint)[
            E("AnimationController", play=play, beforePlaying=rest, afterPlaying=rest,
              repeat=False, loopCount=1),
            E("SequenceImages", loopCount=1, frameRate=14)[
                [E("Image", resource=f"shadowcoat_{frame}") for frame in frames]]]

    reactions = f"({REACT}) && {BATTERY_OK}"
    blink = sequence("seat_blink", "ON_VISIBLE TAP", ["eyes", "blink", "sleep", "blink"], eye_rect, EYE)
    howl = sequence("seat_howl", "ON_NEXT_HOUR", ["howl"] * 7, A["shadowcoat"]["mouth"], hide=True)
    ears = E("PartAnimatedImage", name="seat_ears", x=16, y=0, width=52, height=20)[
        E("AnimationController", play="ON_VISIBLE TAP", beforePlaying="HIDE", afterPlaying="HIDE",
          repeat=False, loopCount=1),
        E("SequenceImages", loopCount=1, frameRate=9)[
            [E("Image", resource=f"shadowcoat_ears{i}") for i in (1, 2, 2, 1)]]]
    sleepy = f"({MOODS_ON}) && {LOWBAT}"
    eyes_open = condition([("sleep", sleepy, sprite("sleep", EYE)),
                           ("react", reactions, blink)], default=sprite("eyes", EYE))
    return group("shadowcoat", C - 42, 247, 84, 144,
                 pulse("y", "([SECOND] % 4 >= 2) ? 244 : 247", 247, 1.8, fps=4) if live else None,
                 sprite("body", extra=ambient(0)),
                 group("seat_awake", 0, 0, 84, 144, ambient(0), eyes_open,
                       condition([("awake", reactions, [ears, howl])])),
                 img("seat_aod", "shadowcoat_eyes", *eye_rect, tint=EYE, alpha=0, extra=ambient(150)))


# ── Ноктюрн ─────────────────────────────────────────────────────────────

def eyes(state, live, glow_alpha=210, animated=False) -> E:
    gp = EYES["glow_pad"]
    # свечение глаз тлеет, как угли: в живом режиме мягко пульсирует раз в три секунды
    halo = img("eye_glow", f"eyes_{state}_glow", EX - gp, EY - gp, EYES["w"] + 2 * gp, EYES["h"] + 2 * gp,
               tint=EYE, alpha=glow_alpha,
               extra=[ambient(70, 0.8),
                      glow(live, f"([SECOND] % 3 == 0) ? {max(60, glow_alpha - 110)} : {glow_alpha}",
                           glow_alpha, 1.2)])
    if animated:
        tp = A["eyes_tap_pad"]
        # моргает от тапа по морде и когда поднимаешь запястье — разово
        core = E("PartAnimatedImage", name="eyes_blink", x=EX - tp, y=EY - tp, width=EYES["w"] + 2 * tp,
                 height=EYES["h"] + 2 * tp, tintColor=EYE)[
            E("AnimationController", play="TAP ON_VISIBLE", beforePlaying="FIRST_FRAME",
              afterPlaying="FIRST_FRAME", repeat=False, loopCount=1),
            # последний кадр «open» не нужен: afterPlaying=FIRST_FRAME и так вернёт открытые глаза
            E("SequenceImages", loopCount=1, frameRate=15)[
                [E("Image", resource=f"eyes_tap_{f}") for f in ("open", "blink", "closed", "closed", "blink")]]]
    else:
        core = img("eye", f"eyes_{state}", EX, EY, EYES["w"], EYES["h"], tint=EYE)
    return group(f"eyes_{state}", 0, 0, SIZE, SIZE, halo, core)


def wolf(live: bool) -> E:
    """Ноктюрн целиком — в двух вариантах (см. motion): живой дышит и тлеет, экономный
    стоит. «Настроение волка» включается прозрачностью, а не вложенной настройкой."""
    gp = WOLF["glow_pad"]
    rim_glow = img("wolf_rim_glow", "wolf_rim_glow", WX - gp, WY - gp, WOLF["w"] + 2 * gp, WOLF["h"] + 2 * gp,
                   tint=CHROME, alpha=130,
                   extra=[ambient(0, 0.8), glow(live, "([SECOND] % 4 >= 2) ? 95 : 165", 130, 1.8, low=0)])
    body = img("wolf_hood", "wolf_hood", WX, WY, WOLF["w"], WOLF["h"], extra=ambient(0, 1.0))
    rim = img("wolf_rim", "wolf_rim", WX, WY, WOLF["w"], WOLF["h"], tint=CHROME, alpha=235,
              extra=ambient(50, 0.9))

    def grin():
        return img("wolf_grin", "wolf_grin", WX + GRIN["x"], WY + GRIN["y"], GRIN["w"], GRIN["h"], extra=ambient(0))

    def open_eyes():
        tp = A["eyes_tap_pad"]
        return condition([("react", f"({REACT}) && {BATTERY_OK}", eyes("open", live, animated=True))],
                         default=img("quiet_eyes", "eyes_tap_open", EX - tp, EY - tp,
                                     EYES["w"] + 2 * tp, EYES["h"] + 2 * tp, tint=EYE))

    def shown(name, on: bool, *parts):
        # настройка в выражении Transform — конструкция, проверенная на часах (так же
        # включается глитч); элемент настройки сюда не поставить: волк уже лежит в «live»
        return group(name, 0, 0, SIZE, SIZE, tf("alpha", f"({MOODS_ON}) ? {255 if on else 0} : {0 if on else 255}"),
                     parts)

    def mood(name, *parts):
        """Настроение и обычные глаза под ним: «Настроение волка» выключено — видны обычные."""
        return [shown(f"mood_{name}", True, *parts), shown(f"mood_{name}_off", False, open_eyes())]

    moods = condition(
        [("charging", "[BATTERY_CHARGING_STATUS]", mood("charging", eyes("wide", live, 240))),
         ("sleepy", "[BATTERY_PERCENT] <= 15", mood("sleepy", eyes("closed", live, 120))),
         ("happy", "[STEP_PERCENT] >= 100", mood("happy", grin(), eyes("happy", live, 230))),
         # Хеллоуин: оскал весь день; глаза обычные, настройка гасит только оскал
         ("spooky", HALLOWEEN, [shown("mood_spooky", True, grin()), open_eyes()])],
        default=open_eyes())
    # вой: пасть в капюшоне раскрывается «О» — в начале часа, от тапа по пасти,
    # а в полнолуние — при каждом подъёме запястья (кольца воя — в howl_block)
    hm = A["howl_mouth"]

    def mouth(name, play):
        return E("PartAnimatedImage", name=name, x=WX + hm["x"], y=WY + hm["y"], width=hm["w"], height=hm["h"])[
            ambient(0),
            E("AnimationController", play=play, beforePlaying="HIDE", afterPlaying="HIDE",
              repeat=False, loopCount=1),
            # кадр пасти повторяется в последовательности ссылкой на ту же картинку
            E("SequenceImages", loopCount=1, frameRate=10)[
                [E("Image", resource=f"howlm_{i}") for i in hm["seq"]]]]

    howl = [mouth("howl_mouth", "ON_NEXT_HOUR TAP"),
            condition([("full_moon", "[MOON_PHASE_TYPE] == 4", mouth("howl_mouth_moon", "ON_VISIBLE"))])]
    # идёт снег (или Новый год) — на капюшоне лежит снежная шапка: поверх кромки, без движения
    sn = A["snow"]
    snow_cap = condition([("snow", f"{SNOWING} || {NEW_YEAR}",
                           img("wolf_snow", "wolf_snow", WX + sn["x"], WY + sn["y"], sn["w"], sn["h"],
                               extra=ambient(0, 0.8)))])
    hood = group("hood", 0, 0, SIZE, SIZE, rim_glow, body, rim, snow_cap,
                 condition([("howl", f"({REACT}) && {BATTERY_OK}", howl)]))
    # дыхание (живой режим): волк приподнимается на пиксели раз в 4 секунды
    breath = pulse("y", "([SECOND] % 4 >= 2) ? -4 : 0", 0, 1.8) if live else None
    return group("wolf", 0, 0, SIZE, SIZE, breath, hood, moods)


def profile(pose: str) -> E:
    """Шаг одноразовый. Покой и кадры шага используют одну область, без постоянного таймера."""
    def still_pose(key):
        return img(f"pose_{key}", f"shadowcoat_{key}", 0, 0, 108, 120)

    if pose == "walk":
        walk = E("PartAnimatedImage", name="stride", x=0, y=0, width=108, height=120)[
            E("AnimationController", play="ON_VISIBLE TAP", beforePlaying="FIRST_FRAME",
              afterPlaying="FIRST_FRAME", repeat=False, loopCount=1),
            E("SequenceImages", loopCount=1, frameRate=8)[
                [E("Image", resource=f"shadowcoat_{key}") for key in
                 ("stand", "walk0", "walk1", "walk2", "walk3", "walk0", "walk1", "walk2", "walk3", "stand")]]]
        content = condition([("stride", f"({REACT}) && {BATTERY_OK}", walk)], default=still_pose("stand"))
    else:
        content = still_pose(pose)
    return group(f"profile_{pose}", C - 54, 267 if pose != "rest" else 249, 108, 120, ambient(0), content)


def motion(make) -> E:
    # Внутри ListOption нельзя вкладывать ещё один переключатель. Ветка с [SECOND]
    # исключается целиком, когда Live выключен или сработало ограничение заряда.
    return condition([("motion", LIVE, make(True))], default=make(False))


def wolf_block() -> E:
    adaptive = condition([
        ("rest", f"({NIGHT}) || [BATTERY_CHARGING_STATUS] || {LOWBAT}", profile("rest")),
        ("goal", f"({MOODS_ON}) && [STEP_PERCENT] >= 100", profile("walk")),
    ], default=motion(seated))
    return list_cfg("shadow", {
        "TRUE": motion(seated),
        "FALSE": group("original", 0, 0, SIZE, SIZE, motion(wolf),
                       condition([("rings", f"({REACT}) && {BATTERY_OK}", howl_block())])),
        "stand": profile("stand"), "walk": profile("walk"), "rest": profile("rest"),
        "auto": adaptive, "off": nothing("no_wolf"),
    })


def howl_block() -> list:
    """Вой: звуковые дуги поднимаются от капюшона — в начале каждого часа,
    а в полнолуние — каждый раз, когда поднимаешь запястье."""
    hw = A["howl"]      # кадры обрезаны по общей рамке дуг: x, y — её смещение в исходном кадре
    x, y = C - hw["full_w"] // 2 + hw["x"], WY + 18 - hw["full_h"] + hw["y"]

    def rings(name, play):
        return E("PartAnimatedImage", name=name, x=x, y=y, width=hw["w"], height=hw["h"],
                 tintColor=CHROME, alpha=220)[
            ambient(0),
            E("AnimationController", play=play, beforePlaying="HIDE", afterPlaying="HIDE",
              repeat=False, loopCount=1),
            E("SequenceImages", loopCount=1, frameRate=12)[
                [E("Image", resource=f"howl_{i}") for i in range(hw["frames"])]]]

    return [rings("howl_hourly", "ON_NEXT_HOUR"),
            condition([("full_moon", "[MOON_PHASE_TYPE] == 4", rings("howl_full_moon", "ON_VISIBLE"))])]


# ── ночной режим по солнцу ───────────────────────────────────────────────
# Датчика освещённости в WFF нет; «по освещению» — по солнцу над тобой:
# WEATHER.IS_DAY считает рассвет/закат по месту; нет погоды — 22:00–07:00.
NIGHT = ("([WEATHER.IS_AVAILABLE] && ![WEATHER.IS_DAY]) || "
         "(![WEATHER.IS_AVAILABLE] && ([HOUR_0_23] >= 22 || [HOUR_0_23] < 7))")


def night_mode() -> list:
    """После заката экран гаснет вуалью на ~40 % (поверх всего, кроме касаний) — темнее и
    экономнее, а глаза Ноктюрна горят сквозь неё ярче. Вуаль и глаза стоят под условием
    «сейчас ночь»: днём их в дереве нет (раньше это были детали с alpha 0, которые рантайм
    всё равно обходил каждый кадр)."""
    veil = bool_cfg("night", condition([("night", NIGHT,
                                         black("night_veil", 0, 0, SIZE, SIZE, alpha=105, extra=ambient(0, 0.3)))]))
    gp = EYES["glow_pad"]

    def boost(live):
        # настройка «Ночной режим» здесь — в выражении прозрачности: глаза дышат вместе с
        # волком, а значит лежат в «Живых эффектах», куда элемент настройки не вложить
        return condition([("night", NIGHT,
                           group("night_eyes", 0, 0, SIZE, SIZE,
                                 pulse("y", "([SECOND] % 4 >= 2) ? -4 : 0", 0, 1.8) if live else None,
                                 img("night_glow", "eyes_open_glow", EX - gp, EY - gp, EYES["w"] + 2 * gp,
                                     EYES["h"] + 2 * gp, tint=EYE, alpha=175,
                                     extra=[tf("alpha", f"({NIGHT_ON}) ? 175 : 0"), ambient(0, 0.3)])))])

    return [veil, list_cfg("shadow", {p: motion(boost) if p == "FALSE" else nothing(f"no_boost_{p.lower()}")
                                      for p in POSES})]


# ── вид AOD ──────────────────────────────────────────────────────────────

def aod_mode() -> E:
    """«Всегда включённый экран»: как есть, тусклее или только время. Сам AOD собран из
    деталей по всей сцене, и вложить в него настройку нельзя, поэтому варианты — чёрные
    заслонки поверх всего: в обычном режиме прозрачные, в AOD проявляются. «Тусклее» —
    вуаль на весь экран (яркость 62 %, ток панели — втрое меньше); «Только время» — закрыты
    дата и волк. Чёрное на OLED не светится."""
    def cover(name, x, y, w, h, alpha):
        return black(name, x, y, w, h, alpha=0, extra=ambient(alpha, 0.5))

    dy, dh = L["date"][0], L["date"][1]
    def time_only():
        return [cover("aod_no_date", C - 100, dy - 2, 200, dh + 4, 255),
                cover("aod_no_wolf", 0, WY - 12, SIZE, SIZE - WY + 12, 255)]

    return list_cfg("aod", {
        "scan": nothing("aod_scan"),
        "dim": cover("aod_dim", 0, 0, SIZE, SIZE, 96),
        "time": group("aod_time", 0, 0, SIZE, SIZE, time_only()),
        "eco": group("aod_eco", 0, 0, SIZE, SIZE, time_only(), cover("aod_veil", 0, 0, SIZE, SIZE, 120)),
    })


# ── сборка ───────────────────────────────────────────────────────────────

def scene() -> E:
    cp = L["comps"]
    P = PROVIDERS
    comps = [
        comp_slot(1, *cp[1], "slot_left", policy("HEART_RATE", "SHORT_TEXT", P["heart"], "SHORT_TEXT"), 0.05),
        comp_slot(2, *cp[2], "slot_right", policy("STEP_COUNT", "SHORT_TEXT", P["steps"], "GOAL_PROGRESS"),
                  0.1),
    ]
    # усложнения — в конце сцены (так советует документация WFF); после них только то,
    # что должно лежать поверх всего: ночная вуаль и заслонки AOD
    return E("Scene", backgroundColor="#FF000000")[
        background(),
        weather_layer(),
        wolf_block(),
        seconds_ring(),
        date_block(),
        time_block(),
        condition([("side", PANEL_ON, group("alarm_area", 82, 102, 274, 103, E("Launch", target="ALARM")))],
                  default=group("alarm_wide", 44, 102, 350, 103, E("Launch", target="ALARM"))),
        condition([("panel", PANEL_ON, instruments())]),
        weather_strip(),
        top_arc_slot(),
        comps,
        extra_slots(),
        night_mode(),
        aod_mode(),
    ]


def watchface() -> E:
    _option_groups[0] = 0
    return E("WatchFace", width=SIZE, height=SIZE, clipShape="CIRCLE")[
        E("Metadata", key="CLOCK_TYPE", value="DIGITAL"),
        E("Metadata", key="PREVIEW_TIME", value="10:08:32"),
        user_configurations(),
        bitmap_fonts(),
        scene(),
    ]


def strings_xml(d: dict) -> str:
    from xml.sax.saxutils import escape

    def android(v: str) -> str:   # aapt: апострофы и кавычки — только с обратной косой
        return escape(v).replace("'", "\\'").replace('"', '\\"')

    rows = "\n".join(f'    <string name="{k}">{android(v)}</string>' for k, v in d.items())
    return f'<?xml version="1.0" encoding="utf-8"?>\n<resources>\n{rows}\n</resources>\n'


def outputs() -> dict[Path, bytes]:
    """Все файлы, которые пишет генератор. Переводы строк — всегда LF (репозиторий хранит LF)."""
    if set(STRINGS_EN) != set(STRINGS_RU):
        sys.exit(f"строки не совпадают по ключам: {sorted(set(STRINGS_EN) ^ set(STRINGS_RU))}")
    xml = '<?xml version="1.0" encoding="utf-8"?>\n' \
          '<!-- Сгенерировано tools/gen_watchface.py — правьте генератор, не этот файл. -->\n' \
          + watchface().render() + "\n"
    return {
        RES / "raw" / "watchface.xml": xml.encode("utf-8"),
        RES / "values" / "strings.xml": strings_xml(STRINGS_EN).encode("utf-8"),
        RES / "values-ru" / "strings.xml": strings_xml(STRINGS_RU).encode("utf-8"),
    }


def main() -> int:
    utf8_stdio()
    args = sys.argv[1:]
    if args not in ([], ["--check"]):
        print(__doc__.strip().split("\n\n")[0])
        print("\n    python tools/gen_watchface.py [--check]")
        return 0 if args in (["-h"], ["--help"]) else 2
    files = outputs()
    if args == ["--check"]:
        stale = [p for p, data in files.items() if not p.is_file() or p.read_bytes() != data]
        for p in stale:
            print("устарел:", p.relative_to(ROOT).as_posix())
        print("генератор и файлы сходятся" if not stale else "запусти python tools/gen_watchface.py")
        return 1 if stale else 0
    # пишем байтами и только если изменилось: дата правки файла — это версия циферблата
    for p, data in files.items():
        write_if_changed(p, data)
    # прежняя раскладка языков (русский по умолчанию + values-en) больше не нужна
    old = RES / "values-en" / "strings.xml"
    if old.is_file():
        old.unlink()
        if not any(old.parent.iterdir()):
            old.parent.rmdir()
    print("watchface.xml:", len(files[RES / "raw" / "watchface.xml"].splitlines()), "lines")
    return 0


if __name__ == "__main__":
    sys.exit(main())
