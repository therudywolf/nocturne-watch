# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
# Required Notice: Copyright (c) 2026 Rudy Wolf (https://github.com/therudywolf)
# Required Notice: Original project: https://github.com/therudywolf/nocturne-watch
"""Замеры «веса» циферблата без часов: перерисовка, свет экрана, работа на кадр, память, APK.

    python -X utf8 tools/measure.py [--json out.json] [--aod-png aod.png] [--check]

--check — бюджет: код выхода 1, если в экономном режиме появился источник перерисовки
или датчик, экран или AOD светят больше нормы, картинки распухли (BUDGET).

Что считает:
  * перерисовка — какие источники времени стоят в сцене и под какой настройкой:
    [SECOND_MILLISECOND] / [MILLISECOND] будят рантайм каждый кадр, [SECOND*] — каждую
    секунду, Animation идёт со своим fps. В экономном режиме покадровых источников нет
    совсем, а посекундные — только внутри выбранного стиля секунд: со стилями «Без секунд»
    и «Погоня» экран меняется раз в минуту;
  * свет — доля светящихся пикселей и оценка тока панели (у OLED каждый субпиксель
    светит ~ значение^2.2; белый втрое дороже чистого красного) для обычного экрана и
    для AOD — AOD по каждой теме и каждому виду цифр, в бюджет идёт худший;
  * работа на кадр — сколько фигур, картинок и надписей рисуется, сколько из них через
    маску или промежуточный слой, сколько выражений в живой ветке дерева;
  * картинки — сумма w·h·4 по drawable/*.png (так Android держит ARGB_8888 в памяти),
    отдельно — «с обрезкой пустых полей» (так считает оценщик памяти Google для WFF);
  * датчики — [HEART_RATE*] (держит пульсометр) и Gyro/[ACCELEROMETER*];
  * APK — размер release-пакета, если он собран.

Это оценки по XML и по мини-рендереру preview.py, а не замер на часах: они ловят
регрессии и годятся для сравнения «до/после». Сколько ядра и батареи уходит на самом
деле, покажет только измерение на устройстве.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw

import preview  # мини-рендерер WFF
from fsio import utf8_stdio

ROOT = Path(__file__).resolve().parent.parent
RES = ROOT / "watchface" / "src" / "main" / "res"
APK = ROOT / "watchface" / "build" / "outputs" / "apk" / "release" / "watchface-release.apk"

# Бюджет циферблата (--check). Жалоба, с которой всё началось: часы садились, потому что
# экран перерисовывался без остановки, а циферблат сам держал датчики. Эти числа не дают
# вернуться туда незаметно.
BUDGET = {
    "frame_sources_outside_live": 0,     # покадровые источники вне живого режима
    "second_sources_outside_seconds": 0,  # [SECOND*] вне живого режима и вне стилей секунд
    "second_sources_without_seconds": 0,  # то же по живой ветке дерева: секунды выключены — их нет
    "timed_animations_in_economy": 0,    # Animation, которые идут сами по часам
    "sensors": 0,                        # [HEART_RATE*], [ACCELEROMETER*], Gyro
    "screen_oled_pct": 10.5,             # ток панели обычного экрана, % от белого (было 13,1)
    "aod_lit_pct": 15.0,                 # доля светящихся пикселей AOD (норма Wear OS) — худшая тема
    "aod_oled_pct": 3.0,                 # ток панели в AOD, % от белого экрана — худшая тема
    "draws_per_frame": 120,              # фигур, картинок и надписей на кадр (было 171)
    "scene_images_mb": 3.2,              # картинки сцены в памяти, w·h·4 (было 4,1)
}
SENSORS = ("[HEART_RATE", "[ACCELEROMETER")
LIVE = "live"                      # переключатель живого режима
SECONDS = "secs"                   # стиль секунд: единственное место, где секундам можно быть
NO_SECONDS = ("off", "chase")      # стили без секунд: под ними посекундных источников быть не должно
SKIP_FILES = {"preview"}           # картинка для выбора циферблата — в памяти циферблата её нет
SOURCE = re.compile(r"\[([A-Z_0-9.]+)\]")
SHAPES = {"Line", "Arc", "Ellipse", "Rectangle", "RoundRectangle"}


def rate(source: str) -> str:
    """Как часто источник меняется: frame, second или реже ('')."""
    if "MILLISECOND" in source or source == "UTC_TIMESTAMP":
        return "frame"
    return "second" if source.startswith("SECOND") else ""


def text_of(el) -> str:
    extra = ""
    if el.tag == "TimeText" and "s" in (el.get("format") or ""):
        extra = " [SECOND]"                                # время с секундами идёт каждую секунду
    elif el.tag == "Sweep":
        extra = " [SECOND]"  # у системного Sweep частота задаётся явно, без Transform
    return " ".join(list(el.attrib.values()) + [el.text or ""]) + extra


# ── картинки ─────────────────────────────────────────────────────────────

def image_table() -> dict[str, dict]:
    rows = {}
    for p in sorted((RES / "drawable").glob("*.png")):
        if p.stem in SKIP_FILES:
            continue
        im = Image.open(p).convert("RGBA")
        bbox = im.getchannel("A").getbbox()           # рамка непрозрачной части
        cw, ch = (bbox[2] - bbox[0], bbox[3] - bbox[1]) if bbox else (0, 0)
        rows[p.stem] = {"w": im.width, "h": im.height, "bytes": im.width * im.height * 4,
                        "cropped": cw * ch * 4, "file": p.stat().st_size}
    return rows


def referenced(root) -> tuple[set[str], set[str]]:
    """Картинки сцены и отдельно иконки пресетов (их открывает редактор, а не циферблат)."""
    scene = {el.get("resource") for el in root.iter() if el.get("resource")}
    icons = {el.get("icon") for el in root.iter("Flavor") if el.get("icon")}
    return {n for n in scene if n and not n.startswith("[")}, {n for n in icons if n}


# ── рендер с подсчётом ───────────────────────────────────────────────────

class Probe(preview.Renderer):
    """Рендерер, который считает, что рисуется и что для этого вычисляется."""

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self.used: set[str] = set()
        self.n = {"shapes": 0, "images": 0, "image_px": 0, "texts": 0, "arc_texts": 0,
                  "layers": 0, "masks": 0, "hidden_parts": 0}
        self.sources_used: dict[str, int] = {}
        self.sweep_hz = 0
        self._noted: set[int] = set()

    def note(self, s) -> None:
        """Выражение живой ветки: каждое считается один раз, сколько бы раз его ни вычисляли."""
        if s is None or id(s) in self._noted:
            return
        self._noted.add(id(s))
        for m in SOURCE.findall(s):
            self.sources_used[m] = self.sources_used.get(m, 0) + 1

    def ev(self, s):
        self.note(s)
        return super().ev(s)

    def image(self, name):
        real = self.src(name[1:-1]) if name and name.startswith("[") else name
        im = super().image(name)
        if im is not None and real:
            self.used.add(real)
        return im

    def children(self, parent, canvas, ox, oy, alpha):
        if any(el.get("renderMode") == "MASK" for el in parent):
            self.n["masks"] += 1
            self.n["layers"] += 2                      # маска + слой содержимого
        super().children(parent, canvas, ox, oy, alpha)

    def element(self, el, canvas, ox, oy, alpha):
        tag = el.tag
        if tag == "Condition":
            # рантайм следит за всеми выражениями условия, а не только за сработавшим
            for ex in el.find("Expressions"):
                self.note(ex.text)
        if tag == "PartAnimatedImage" and alpha * self.alpha_of(el) > 0:
            # рантайм держит в памяти ВСЕ кадры анимации, а не только первый
            self.used.update(i.get("resource") for i in el.iter("Image") if i.get("resource"))
        if tag in ("Group", "PartDraw", "PartImage", "PartText", "PartAnimatedImage", "ComplicationSlot"):
            own = self.alpha_of(el)
            if own <= 0 or alpha <= 0:
                self.n["hidden_parts"] += 1            # в дереве есть, на экране нет
            elif tag in ("Group", "ComplicationSlot"):
                kids = [c for c in el.iter() if c.tag in SHAPES or c.tag in ("Image", "Font", "BitmapFont")]
                if (own < 1 or el.get("tintColor")) and len(kids) > 1:
                    self.n["layers"] += 1              # альфа/тон группы из нескольких рисунков — слой
        if tag == "TimeText" and "s" in (el.get("format") or ""):
            self.sources_used["SECOND"] = self.sources_used.get("SECOND", 0) + 1
        super().element(el, canvas, ox, oy, alpha)

    def sweep(self, hand, canvas, ox, oy, alpha):
        self.sweep_hz = int(hand.find("Sweep").get("frequency"))
        self.sources_used["SECOND"] = self.sources_used.get("SECOND", 0) + 1
        super().sweep(hand, canvas, ox, oy, alpha)

    def part_image(self, el, canvas, ox, oy, alpha, res=None):
        if alpha * self.alpha_of(el) > 0:
            self.n["images"] += 1
            self.n["image_px"] += int(el.get("width")) * int(el.get("height"))
        super().part_image(el, canvas, ox, oy, alpha, res)

    def part_text(self, el, canvas, ox, oy, alpha):
        if alpha * self.alpha_of(el) > 0:
            self.n["arc_texts" if el.find("TextCircular") is not None else "texts"] += 1
        super().part_text(el, canvas, ox, oy, alpha)

    def time_text(self, tt, canvas, ox, oy, alpha):
        if alpha * self.alpha_of(tt) > 0:
            self.n["texts"] += 1
        super().time_text(tt, canvas, ox, oy, alpha)

    def part_draw(self, el, canvas, ox, oy, alpha):
        if alpha * self.alpha_of(el) > 0:
            shapes = [s for s in el if s.tag in SHAPES]
            self.n["shapes"] += len(shapes)
            if (self.alpha_of(el) < 1 or el.get("tintColor")) and len(shapes) > 1:
                self.n["layers"] += 1
        super().part_draw(el, canvas, ox, oy, alpha)

    def summary(self) -> dict:
        d = dict(self.n)
        d["draws"] = d["shapes"] + d["images"] + d["texts"] + d["arc_texts"]
        d["exprs"] = len(self._noted)
        rates = {rate(s) for s in self.sources_used}
        d["redraw"] = "кадр" if "frame" in rates else "секунда" if "second" in rates else "минута"
        d["sweep_hz"] = self.sweep_hz
        if self.sweep_hz and "frame" not in rates:
            d["redraw"] = f"Sweep {self.sweep_hz} Гц"
        d["second_refs"] = sum(n for s, n in self.sources_used.items() if rate(s))
        return d


def render(ambient: bool = False, state: str = "default", sets=(), weather=None):
    # BOX: суперсэмплинг усредняется блоками, как пиксели экрана, — полосы AOD (строка
    # горит, строка нет) не размываются в соседние строки, как у LANCZOS в превью
    ns = argparse.Namespace(ambient=ambient, state=state, weather=weather, night=False, taps=False,
                            theme=None, eyes=None, bg=None, resample=Image.BOX, set=list(sets), src=[])
    r = Probe(RES / "raw" / "watchface.xml", ns)
    return r.render(), r


def lit_stats(im: Image.Image) -> dict:
    size = im.width
    rgb = im.convert("RGB")
    r, g, b = rgb.split()
    lum = ImageChops.lighter(ImageChops.lighter(r, g), b)          # яркость пикселя = максимум канала
    mask = Image.new("L", im.size, 0)
    ImageDraw.Draw(mask).ellipse((0, 0, size - 1, size - 1), fill=255)
    hist = lum.histogram(mask)
    total = sum(hist)
    lit = lambda t: sum(hist[t:])                                   # noqa: E731
    apl = sum(i * n for i, n in enumerate(hist)) / (255 * total)    # средний уровень картинки
    # оценка тока OLED: каждый субпиксель светит ~ линейной яркости (значение^2.2),
    # белый стоит втрое дороже чистого красного — APL по максимуму канала этого не видит
    lin = [((i / 255) ** 2.2) for i in range(256)]
    oled = sum(sum(lin[i] * n for i, n in enumerate(ch.histogram(mask))) for ch in (r, g, b)) / (3 * total)
    return {"circle_px": total, "lit_any": lit(1), "lit_any_pct": 100 * lit(1) / total,
            "lit_dim8_pct": 100 * lit(8) / total, "lit_bright64_pct": 100 * lit(64) / total,
            "apl_pct": 100 * apl, "oled_pct": 100 * oled}


# ── перерисовка: что стоит в сцене и под какой настройкой ────────────────

def walk(el, stack=()):
    yield el, stack
    for ch in el:
        yield from walk(ch, stack + (el,))


def where(stack, defaults: dict) -> str:
    """Под чем лежит элемент: 'live' (вариант TRUE «Живых эффектов»), 'secs=comet'
    (вариант стиля секунд), 'digits=roller' (не выбранный по умолчанию вариант другой
    настройки) или '' — в сцене всегда."""
    path = list(stack)
    found = ""
    for outer, inner in zip(path, path[1:]):
        if outer.tag == "Condition" and inner.tag == "Compare" and inner.get("expression") == "motion":
            # Только точная проверка Live и заряда разрешает секундный источник внутри позы.
            gate = outer.findtext("Expressions/Expression[@name='motion']")
            if gate == '[CONFIGURATION.live] == "TRUE" && ([BATTERY_PERCENT] > 30 || [BATTERY_CHARGING_STATUS])':
                return "live"
        if outer.tag == "BooleanConfiguration" and outer.get("id") == LIVE and inner.get("id") == "TRUE":
            return "live"
        if outer.tag == "ListConfiguration" and inner.tag == "ListOption":
            if outer.get("id") == SECONDS or inner.get("id") != defaults.get(outer.get("id")):
                found = found or f"{outer.get('id')}={inner.get('id')}"
    return found


def seconds_style(place: str) -> bool:
    """Место лежит под стилем секунд, которому секунды положены («Без секунд» и «Погоня» — нет)."""
    return place.startswith(f"{SECONDS}=") and place.split("=", 1)[1] not in NO_SECONDS


def looping(value: str | None) -> bool:
    """Атрибут repeat у Animation или AnimationController включает повтор без конца."""
    return (value or "").upper() not in ("", "0", "FALSE")


def redraw_sources(root) -> dict:
    scene = root.find("Scene")
    defaults = {c.get("id"): c.get("defaultValue") for c in root.find("UserConfigurations")}
    sources, anims, sensors = [], [], []
    for el, stack in walk(scene):
        text = text_of(el)
        place = where(stack + (el,), defaults)
        for src in sorted(set(SOURCE.findall(text))):
            if rate(src):
                owner = next((a for a in reversed(stack + (el,)) if a.get("name")), el)
                sources.append({"source": src, "rate": rate(src), "tag": el.tag,
                                "name": owner.get("name") or el.get("target") or "", "where": place})
        if el.tag == "Animation":
            tr = stack[-1]
            val = tr.get("value") or ""
            anims.append({"target": tr.get("target"), "value": val[:60],
                          "duration": float(el.get("duration")), "fps": int(el.get("fps", 15)),
                          "where": place,
                          # крутится само: по часам или по собственному повтору
                          # (иначе — только когда пришли новые данные)
                          "timed": any(rate(s) for s in SOURCE.findall(val)) or looping(el.get("repeat")),
                          "repeat": el.get("repeat")})
        if el.tag == "AnimationController" and looping(el.get("repeat")):
            owner = next((a for a in reversed(stack) if a.get("name")), el)
            anims.append({"target": "кадры", "value": owner.get("name") or "", "duration": 0.0,
                          "fps": 0, "where": place, "timed": True, "repeat": el.get("repeat")})
        if el.tag == "Gyro" or any(t in text for t in SENSORS):
            sensors.append({"tag": el.tag, "name": el.get("name") or el.get("expression") or ""})
    return {"sources": sources, "animations": anims, "sensors": sensors}


# ── APK ──────────────────────────────────────────────────────────────────

def apk_stats() -> dict | None:
    if not APK.exists():
        return None
    out = {"apk": APK.stat().st_size, "png": 0, "font": 0, "xml": 0, "arsc": 0, "other": 0}
    with zipfile.ZipFile(APK) as z:
        for i in z.infolist():
            n = i.filename
            key = ("png" if n.endswith(".png") else "font" if n.endswith(".ttf")
                   else "xml" if n.endswith(".xml") else "arsc" if n.endswith(".arsc") else "other")
            out[key] += i.compress_size
    return out


# ── отчёт ────────────────────────────────────────────────────────────────

def kb(n: float) -> str:
    return f"{n / 1024:,.0f} КБ".replace(",", " ")


def flavor_sets(root, flavor_id: str) -> list[str]:
    f = next((f for f in root.iter("Flavor") if f.get("id") == flavor_id), None)
    return [f"{c.get('id')}={c.get('optionId')}" for c in f.findall("Configuration")] if f is not None else []


def main() -> int:
    utf8_stdio()
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", help="сохранить сырые цифры")
    ap.add_argument("--aod-png", help="сохранить AOD-рендер")
    ap.add_argument("--theme", help="тема для AOD-рендера (по умолчанию cyber)")
    ap.add_argument("--check", action="store_true", help="сверить с бюджетом (BUDGET), код выхода 1 при превышении")
    args = ap.parse_args()

    root = ET.parse(RES / "raw" / "watchface.xml").getroot()
    uc = root.find("UserConfigurations")
    options = {c.get("id"): ["TRUE", "FALSE"] if c.tag == "BooleanConfiguration" else [o.get("id") for o in c]
               for c in uc if c.tag != "Flavors"}
    imgs = image_table()
    scene_refs, icon_refs = referenced(root)
    unused = sorted(set(imgs) - scene_refs - icon_refs)
    missing = sorted((scene_refs | icon_refs) - set(imgs))

    # ── AOD: память — по состояниям, свет — по каждой теме и каждому виду цифр ──
    aod_used: set[str] = set()
    for st in sorted(preview.STATES):
        _, probe = render(True, st)
        aod_used |= probe.used
    aod_used &= set(imgs)
    aod_rows = {}
    for theme in options.get("theme", []):
        aod_rows[f"theme={theme}"] = lit_stats(render(True, sets=[f"theme={theme}"])[0])
    for digits in options.get("digits", []):
        aod_rows[f"digits={digits}"] = lit_stats(render(True, sets=[f"digits={digits}"])[0])
    for aod in options.get("aod", []):
        aod_rows[f"aod={aod}"] = lit_stats(render(True, sets=[f"aod={aod}"])[0])
    default_theme = uc.find("ColorConfiguration[@id='theme']").get("defaultValue")
    aod_default = aod_rows[f"theme={default_theme}"]
    worst_lit = max(aod_rows, key=lambda k: aod_rows[k]["lit_any_pct"])
    worst_oled = max(aod_rows, key=lambda k: aod_rows[k]["oled_pct"])
    if args.aod_png:
        render(True, sets=[f"theme={args.theme}"] if args.theme else [])[0].save(args.aod_png)

    # ── обычный экран: работа на кадр и свет по вариантам ──
    cases = [("по умолчанию", [], None), ("секунды: риски", ["secs=ticks"], None),
             ("плавная комета", ["secs=smooth"], None),
             ("без секунд", ["secs=off"], None), ("погоня", ["secs=chase"], None),
             ("цифры: роллер", ["digits=roller"], None), ("цифры: классика", ["digits=plain"], None),
             ("цифры: ЭЛТ", ["digits=crt"], None), ("фон: чистый", ["bg=clean"], None),
             ("пресет «Эконом»", flavor_sets(root, "saver"), None),
             ("дождь", [], 6), ("живые эффекты", ["live=TRUE"], None),
             ("живые эффекты, дождь", ["live=TRUE"], 6)]
    frame_rows = {}
    for name, sets, weather in cases:
        if not sets and name != "по умолчанию" and weather is None:
            continue                                         # такого пресета в этом документе нет
        if any(s.split("=")[1] not in options.get(s.split("=")[0], []) for s in sets):
            continue                                         # такого варианта в этом документе нет
        im, probe = render(False, sets=sets, weather=weather)
        row = probe.summary()
        st = lit_stats(im)
        row["oled_pct"], row["lit_pct"] = round(st["oled_pct"], 2), round(st["lit_any_pct"], 1)
        frame_rows[name] = row
    base = frame_rows["по умолчанию"]
    no_seconds = [n for n in ("без секунд", "погоня", "пресет «Эконом»") if n in frame_rows]

    scene_bytes = sum(r["bytes"] for n, r in imgs.items() if n in scene_refs)
    icon_bytes = sum(r["bytes"] for n, r in imgs.items() if n in icon_refs)
    cropped = sum(r["cropped"] for n, r in imgs.items() if n in scene_refs)
    aod_total = sum(imgs[n]["bytes"] for n in aod_used)
    big = sorted(((n, r) for n, r in imgs.items() if n in scene_refs), key=lambda kv: -kv[1]["bytes"])[:12]
    red = redraw_sources(root)
    apk = apk_stats()

    res = {
        "images": {"count": len(imgs), "scene_bytes": scene_bytes, "flavor_icon_bytes": icon_bytes,
                   "cropped_bytes": cropped, "files_bytes": sum(r["file"] for r in imgs.values()),
                   "unused": unused, "missing": missing,
                   "aod_count": len(aod_used), "aod_bytes": aod_total,
                   "top": [(n, r["w"], r["h"], r["bytes"]) for n, r in big]},
        "aod": aod_default, "aod_by_option": aod_rows, "frame": frame_rows, "redraw": red, "apk": apk,
        "xml_bytes": (RES / "raw" / "watchface.xml").stat().st_size,
    }

    # ── перерисовка ──
    src = red["sources"]
    frame_always = [s for s in src if s["rate"] == "frame" and s["where"] != "live"]
    second_always = [s for s in src if s["rate"] == "second" and s["where"] != "live"
                     and not seconds_style(s["where"])]
    by_place: dict[str, int] = {}
    for s in src:
        key = ("всегда" if not s["where"] else "живой режим" if s["where"] == "live"
               else "стиль секунд" if seconds_style(s["where"]) else s["where"])
        by_place[f"{'кадр' if s['rate'] == 'frame' else 'секунда'} · {key}"] = \
            by_place.get(f"{'кадр' if s['rate'] == 'frame' else 'секунда'} · {key}", 0) + 1
    print("ПЕРЕРИСОВКА  источники времени в сцене: "
          + ("; ".join(f"{k} — {v}" for k, v in sorted(by_place.items())) or "нет"))
    for s in frame_always + second_always:
        print(f"    [{s['source']}] {s['tag']} {s['name']} — "
              + (f"под {s['where']}, где секунд быть не должно" if s["where"] else "ВСЕГДА в сцене"))
    an = red["animations"]
    # сами по себе в экономном режиме: в сцене всегда или под стилем без секунд
    quiet = tuple(f"{SECONDS}={style}" for style in NO_SECONDS)
    idle = [x for x in an if x["timed"] and (not x["where"] or x["where"] in quiet)]
    chosen = [x for x in an if x["timed"] and x["where"] not in ("", "live") and x["where"] not in quiet]
    by_fps: dict[int, int] = {}
    for x in an:
        by_fps[x["fps"]] = by_fps.get(x["fps"], 0) + 1
    print(f"  Animation: {len(an)} шт., по fps: {dict(sorted(by_fps.items()))}; "
          f"в живом режиме — {sum(1 for x in an if x['where'] == 'live')}, "
          f"по приходу данных — {sum(1 for x in an if not x['timed'])}, "
          f"идут сами по часам в экономном режиме — {len(idle)}, "
          f"только в выбранном вручную варианте — {len(chosen)}")
    for x in idle:
        print(f"      {x['target']:<8}{x['value']}")
    for x in chosen:
        print(f"      {x['where']:<14}{x['target']:<8}{x['fps']} кадров/с")
    print("  экран меняется раз в: " + ", ".join(f"{n} — {r['redraw']}" for n, r in frame_rows.items()))

    # ── работа на кадр ──
    cols = [("draws", "рисунков"), ("shapes", "фигур"), ("images", "картинок"), ("texts", "надписей"),
            ("layers", "слоёв"), ("masks", "масок"), ("exprs", "выражений"), ("hidden_parts", "скрытых"),
            ("oled_pct", "ток, %"), ("lit_pct", "горит, %")]
    print("РАБОТА НА КАДР И СВЕТ ЭКРАНА (оценка по превью)")
    print(f"  {'':<24}" + "".join(f"{title:>11}" for _, title in cols))
    for name, row in frame_rows.items():
        print(f"  {name:<24}" + "".join(f"{str(row[k]):>11}" for k, _ in cols))

    # ── AOD ──
    a = aod_default
    print(f"AOD  светится {a['lit_any_pct']:.1f}% круга (любой не чёрный), "
          f"{a['lit_dim8_pct']:.1f}% (яркость ≥8), {a['lit_bright64_pct']:.1f}% (≥64); "
          f"ток OLED ~{a['oled_pct']:.2f}% от белого экрана")
    print("  по темам: " + ", ".join(f"{k.split('=')[1]} {v['oled_pct']:.2f}" for k, v in aod_rows.items()
                                     if k.startswith("theme=")))
    print("  по настройкам: " + ", ".join(f"{k} {v['oled_pct']:.2f}" for k, v in aod_rows.items()
                                          if not k.startswith("theme=")))
    print(f"  худшее: горит {aod_rows[worst_lit]['lit_any_pct']:.1f}% ({worst_lit}), "
          f"ток {aod_rows[worst_oled]['oled_pct']:.2f}% ({worst_oled})")

    # ── картинки ──
    print(f"КАРТИНКИ  сцена: {len(scene_refs & set(imgs))} файлов, {kb(scene_bytes)} в памяти (w·h·4), "
          f"{kb(cropped)} с обрезкой пустых полей; иконки пресетов: {len(icon_refs & set(imgs))} файлов, "
          f"{kb(icon_bytes)} (их открывает редактор, не циферблат); на диске PNG {kb(res['images']['files_bytes'])}")
    print(f"  видно в AOD: {len(aod_used)} шт., {kb(aod_total)}  (лимит Google для AOD — 10 МБ)")
    print(f"  не используются: {len(unused)} {unused if unused else ''}")
    if missing:
        print(f"  НЕТ ФАЙЛОВ: {missing}")
    print("  крупнейшие:")
    for n, r in big:
        print(f"    {n:<18}{r['w']:>4}×{r['h']:<4}{kb(r['bytes']):>9}")

    sens = red["sensors"]
    print(f"ДАТЧИКИ  {len(sens)} мест" + (": " + ", ".join(f"{x['tag']} {x['name']}" for x in sens[:8])
                                          if sens else ""))
    print(f"РАЗМЕР  watchface.xml {res['xml_bytes'] / 1024:.0f} КБ", end="")
    if apk:
        print(f"; APK {apk['apk'] / 1024:.0f} КБ (PNG {apk['png'] / 1024:.0f}, шрифты {apk['font'] / 1024:.0f}, "
              f"XML {apk['xml'] / 1024:.0f}, resources.arsc {apk['arsc'] / 1024:.0f} КБ в сжатом виде)")
    else:
        print("; APK не собран")
    if args.json:
        Path(args.json).parent.mkdir(parents=True, exist_ok=True)
        Path(args.json).write_text(json.dumps(res, indent=2, ensure_ascii=False), encoding="utf-8")
    if args.check:
        got = {
            "frame_sources_outside_live": len(frame_always),
            "second_sources_outside_seconds": len(second_always),
            "second_sources_without_seconds": sum(frame_rows[n]["second_refs"] for n in no_seconds),
            "timed_animations_in_economy": len(idle),
            "sensors": len(sens),
            "screen_oled_pct": base["oled_pct"],
            "aod_lit_pct": round(aod_rows[worst_lit]["lit_any_pct"], 1),
            "aod_oled_pct": round(aod_rows[worst_oled]["oled_pct"], 2),
            "draws_per_frame": base["draws"],
            "scene_images_mb": round(scene_bytes / 1024 / 1024, 2),
        }
        over = [k for k, limit in BUDGET.items() if got[k] > limit]
        # Начинать с заводских настроек недостаточно: там live уже выключен.
        inherited = ["live=TRUE", "secs=smooth", *flavor_sets(root, "saver")]
        for ambient in (False, True):
            _, probe = render(ambient, sets=inherited, weather=9)
            if probe.cfg_choice.get(LIVE) != "FALSE" or probe.summary()["second_refs"]:
                over.append("«Эконом» после живого режима" + (" (AOD)" if ambient else ""))
        print("БЮДЖЕТ  " + "; ".join(f"{k} {got[k]} (≤ {BUDGET[k]})" for k in BUDGET))
        if unused or missing:
            over.append("лишние или недостающие картинки")
        if over:
            print("ПРЕВЫШЕНО: " + ", ".join(over))
            return 1
        print("в бюджете")
    return 0


if __name__ == "__main__":
    sys.exit(main())
