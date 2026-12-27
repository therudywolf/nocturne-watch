# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
# Required Notice: Copyright (c) 2026 Rudy Wolf (https://github.com/therudywolf)
# Required Notice: Original project: https://github.com/therudywolf/nocturne-watch
"""Превью watchface.xml без часов: мини-рендерер того подмножества WFF,
которым пользуется этот циферблат.

    python tools/preview.py [--ambient] [--set id=вариант] [--src ИМЯ=значение] [--lang en|ru]
                            [--taps] [--state default|charging|low|goal] [-o out.png]

--set — любая настройка циферблата (theme=ice, secs=chase, digits=crt, live=TRUE…),
--src — любой источник данных (DAY=13, WEATHER.CONDITION=6…), --lang — язык подставных
данных: день недели, событие и подписи приходят из системы часов, а не из циферблата.

Это не эмулятор Wear OS: шрифты, кегли и тонировка близки к рантайму, но
вертикальная посадка текста и дуговой текст — приближение. Окончательная
проверка — на часах (README: установка по ADB).
"""
from __future__ import annotations

import argparse
import math
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFont

from fsio import png_bytes, utf8_stdio, write_if_changed

ROOT = Path(__file__).resolve().parent.parent
RES = ROOT / "watchface" / "src" / "main" / "res"
K = 3   # суперсэмплинг

# ── тестовые данные ──────────────────────────────────────────────────────
BASE_SOURCES = {
    "HOUR_0_23": 10, "HOUR_1_12": 10, "MINUTE": 8, "SECOND": 32, "IS_24_HOUR_MODE": True,
    "DAY": 4, "DAY_Z": "04", "MONTH": 11, "MONTH_Z": "11", "MONTH_S": "Nov", "YEAR": 2026,
    "DAY_OF_WEEK": 4, "DAY_OF_WEEK_S": "Wed", "DAY_OF_WEEK_F": "Wednesday",
    "SECOND_MILLISECOND": 35.95, "MILLISECOND": 950,  # погода живого режима: один кадр
    "BATTERY_PERCENT": 76, "BATTERY_CHARGING_STATUS": False, "BATTERY_IS_LOW": False,
    "STEP_COUNT": 6214, "STEP_GOAL": 8000, "STEP_PERCENT": 77, "HEART_RATE": 72, "HEART_RATE_Z": "72",
    "MOON_PHASE_TYPE": 3, "UNREAD_NOTIFICATION_COUNT": 3,
    "ACCELEROMETER_ANGLE_X": 0.0, "ACCELEROMETER_ANGLE_Y": 0.0,
    "WEATHER.IS_AVAILABLE": True, "WEATHER.IS_DAY": True, "WEATHER.CONDITION": 14,
    "WEATHER.TEMPERATURE": 7, "WEATHER.CONDITION_NAME": "Partly cloudy",
    "WEATHER.DAY_TEMPERATURE_LOW": -1, "WEATHER.DAY_TEMPERATURE_HIGH": 10,
    "WEATHER.CHANCE_OF_PRECIPITATION": 35, "WEATHER.UV_INDEX": 4,
    "WEATHER.HOURS.1.IS_AVAILABLE": True, "WEATHER.HOURS.3.IS_AVAILABLE": True,
    "WEATHER.HOURS.1.TEMPERATURE": 6, "WEATHER.HOURS.2.TEMPERATURE": 5, "WEATHER.HOURS.3.TEMPERATURE": 4,
    "WEATHER.HOURS.2.IS_AVAILABLE": True,
    "WEATHER.HOURS.1.CONDITION": 2, "WEATHER.HOURS.2.CONDITION": 2, "WEATHER.HOURS.3.CONDITION": 2,
    "WEATHER.HOURS.1.CONDITION_NAME": "Cloudy", "WEATHER.HOURS.2.CONDITION_NAME": "Cloudy",
    "WEATHER.HOURS.3.CONDITION_NAME": "Cloudy",
}
STATES = {
    "default": {},
    "charging": {"BATTERY_CHARGING_STATUS": True, "BATTERY_PERCENT": 41},
    "low": {"BATTERY_PERCENT": 12, "BATTERY_IS_LOW": True},
    "goal": {"STEP_COUNT": 10412, "STEP_PERCENT": 100},
}
COMPLICATIONS = {
    # как отдают Samsung Health на часах: пульс — значок и число, шаги — прогресс к цели
    "1": {"type": "SHORT_TEXT", "TEXT": "72", "MONOCHROMATIC_IMAGE": "ic_heart"},
    "2": {"type": "GOAL_PROGRESS", "TEXT": "6214", "TITLE": "steps",
          "GOAL_PROGRESS_VALUE": 6214, "GOAL_PROGRESS_TARGET_VALUE": 8000},
    "5": {"type": "LONG_TEXT", "TEXT": "Team sync", "TITLE": "14:00"},
}
# Тексты, которые на часах приходят из системы на её языке (--lang): день недели, название
# погоды, событие календаря, подписи усложнений. Надписи самого циферблата от языка не зависят.
LANGS = {
    "en": {"sources": {}, "slots": {}},
    "ru": {"sources": {"DAY_OF_WEEK_S": "ср", "DAY_OF_WEEK_F": "среда", "MONTH_S": "ноя",
                       "WEATHER.CONDITION_NAME": "Переменная облачность",
                       "WEATHER.HOURS.1.CONDITION_NAME": "Облачно", "WEATHER.HOURS.2.CONDITION_NAME": "Облачно",
                       "WEATHER.HOURS.3.CONDITION_NAME": "Облачно"},
           "slots": {"2": {"TITLE": "шаги"}, "5": {"TEXT": "Созвон с командой"}}},
}


# ── выражения WFF ────────────────────────────────────────────────────────
TOK = re.compile(r"\s*(?:(\d+\.\d*|\.\d+|\d+)|(\[[^\]]+\])|(\"[^\"]*\"|'[^']*')|"
                 r"(==|!=|<=|>=|&&|\|\||[-+*/%!?:(),<>])|([A-Za-z_][A-Za-z0-9_]*))")


class Expr:
    def __init__(self, src: str, env):
        self.toks, pos = [], 0
        src = src.strip()
        while pos < len(src):
            m = TOK.match(src, pos)
            if not m or m.end() == pos:
                raise ValueError(f"bad expression near: {src[pos:]!r} in {src!r}")
            pos = m.end()
            num, ref, s, op, ident = m.groups()
            if num is not None:
                self.toks.append(("n", float(num) if "." in num else int(num)))
            elif ref is not None:
                self.toks.append(("r", ref[1:-1]))
            elif s is not None:
                self.toks.append(("s", s[1:-1]))
            elif op is not None:
                self.toks.append(("o", op))
            elif ident is not None:
                self.toks.append(("i", ident))
        self.i = 0
        self.env = env

    def peek(self):
        return self.toks[self.i] if self.i < len(self.toks) else (None, None)

    def take(self, op=None):
        t = self.peek()
        if op is not None and t != ("o", op):
            raise ValueError(f"expected {op}, got {t}")
        self.i += 1
        return t

    def eval(self):
        v = self.ternary()
        return v

    def ternary(self):
        c = self.orx()
        if self.peek() == ("o", "?"):
            self.take("?")
            a = self.ternary()
            self.take(":")
            b = self.ternary()
            return a if truthy(c) else b
        return c

    def orx(self):
        v = self.andx()
        while self.peek() == ("o", "||"):
            self.take()
            r = self.andx()
            v = truthy(v) or truthy(r)
        return v

    def andx(self):
        v = self.eq()
        while self.peek() == ("o", "&&"):
            self.take()
            r = self.eq()
            v = truthy(v) and truthy(r)
        return v

    def eq(self):
        v = self.rel()
        while self.peek() in (("o", "=="), ("o", "!=")):
            op = self.take()[1]
            r = self.rel()
            v = (v == r) if op == "==" else (v != r)
        return v

    def rel(self):
        v = self.add()
        while self.peek() in (("o", "<"), ("o", "<="), ("o", ">"), ("o", ">=")):
            op = self.take()[1]
            r = self.add()
            if v is None or r is None:
                v = False
                continue
            v = {"<": v < r, "<=": v <= r, ">": v > r, ">=": v >= r}[op]
        return v

    def add(self):
        v = self.mul()
        while self.peek() in (("o", "+"), ("o", "-")):
            op = self.take()[1]
            r = self.mul()
            v = num(v) + num(r) if op == "+" else num(v) - num(r)
        return v

    def mul(self):
        v = self.unary()
        while self.peek() in (("o", "*"), ("o", "/"), ("o", "%")):
            op = self.take()[1]
            r = self.unary()
            a, b = num(v), num(r)
            if op == "*":
                v = a * b
            elif op == "/":
                v = a / b if b else 0.0
            else:
                v = a % b if b else 0
        return v

    def unary(self):
        t = self.peek()
        if t == ("o", "!"):
            self.take()
            return not truthy(self.unary())
        if t == ("o", "-"):
            self.take()
            return -num(self.unary())
        return self.primary()

    def primary(self):
        kind, val = self.take()
        if kind == "n" or kind == "s":
            return val
        if kind == "r":
            return self.env(val)
        if kind == "o" and val == "(":
            v = self.ternary()
            self.take(")")
            return v
        if kind == "i":
            if val == "null":
                return None
            if val in ("true", "TRUE"):
                return True
            if val in ("false", "FALSE"):
                return False
            self.take("(")
            args = []
            if self.peek() != ("o", ")"):
                args.append(self.ternary())
                while self.peek() == ("o", ","):
                    self.take()
                    args.append(self.ternary())
            self.take(")")
            return call(val, [num(a) if not isinstance(a, str) else a for a in args])
        raise ValueError(f"unexpected token {kind} {val}")


def source_value(v: str):
    """Значение источника из командной строки: число, true/false или строка."""
    if v.lower() in ("true", "false"):
        return v.lower() == "true"
    try:
        return int(v)
    except ValueError:
        try:
            return float(v)
        except ValueError:
            return v


def truthy(v):
    if v is None:
        return False
    if isinstance(v, str):
        return v not in ("", "false", "FALSE", "0")
    return bool(v)


def num(v):
    if v is None:
        return 0
    if isinstance(v, bool):
        return int(v)
    if isinstance(v, str):
        try:
            return float(v) if "." in v else int(v)
        except ValueError:
            return 0
    return v


def call(fn, a):
    f = {"clamp": lambda x, lo, hi: max(lo, min(hi, x)), "round": round, "floor": math.floor,
         "ceil": math.ceil, "abs": abs, "sin": math.sin, "cos": math.cos,
         "rad": math.radians, "deg": math.degrees, "sqrt": math.sqrt, "pow": pow,
         "fract": lambda x: x - math.floor(x)}
    return f[fn](*a)


# ── рендер ───────────────────────────────────────────────────────────────

def parse_color(s: str, cfg) -> tuple:
    s = s.strip()
    if s.startswith("["):
        s = cfg(s[1:-1])
    s = s.lstrip("#")
    if len(s) == 6:
        return (int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16), 255)
    return (int(s[2:4], 16), int(s[4:6], 16), int(s[6:8], 16), int(s[0:2], 16))


class Renderer:
    def __init__(self, xml_path: Path, args):
        self.root = ET.parse(xml_path).getroot()
        self.args = args
        self.size = int(self.root.get("width"))
        self.ambient = args.ambient
        self.taps = []
        self.tap_arcs = {}
        self.font_cache = {}
        self.img_cache = {}
        self.lang = LANGS[getattr(args, "lang", None) or "en"]
        self.complications = {
            sid: {**data, **self.lang["slots"].get(sid, {})} if data["type"] != "EMPTY" else data.copy()
            for sid, data in COMPLICATIONS.items()
        }
        self.sources = dict(BASE_SOURCES)
        self.sources.update(self.lang["sources"])
        self.sources.update(STATES[args.state])
        if args.weather is not None:
            self.sources["WEATHER.CONDITION"] = args.weather
        if args.night:
            self.sources["WEATHER.IS_DAY"] = False
        for kv in getattr(args, "src", None) or []:      # --src DAY=13, --src WEATHER.HOURS.2.CONDITION=7 …
            k, v = kv.split("=", 1)
            self.sources[k] = source_value(v)
        self.slot = None
        self.cfg_colors = {}
        self.cfg_choice = {}
        uc = self.root.find("UserConfigurations")
        declared = {c.get("id"): c for c in uc if c.tag.endswith("Configuration")}
        wanted = {cid: c.get("defaultValue") for cid, c in declared.items()}
        for cid in ("theme", "eyes", "bg"):              # --theme ice, --eyes neon, --bg scan
            if cid in declared and getattr(args, cid, None):
                wanted[cid] = getattr(args, cid)
        for kv in getattr(args, "set", None) or []:      # --set secs=pulse, --set theme=ice …
            k, sep, v = kv.partition("=")
            if not sep or k not in declared:
                raise ValueError(f"настройка {kv!r}: нужно id=значение, id — одно из: {', '.join(declared)}")
            wanted[k] = v
        for cid, value in wanted.items():
            cfg = declared[cid]
            valid = ["TRUE", "FALSE"] if cfg.tag == "BooleanConfiguration" else [o.get("id") for o in cfg]
            if value not in valid:
                raise ValueError(f"у настройки {cid} нет варианта {value!r}; есть: {', '.join(valid)}")
            if cfg.tag == "ColorConfiguration":
                self.cfg_colors[cid] = next(o for o in cfg if o.get("id") == value).get("colors").split()
            else:
                self.cfg_choice[cid] = value
        # WFF 5: слоты вне списков видны всегда. Из привязанных видны только выбранные.
        linked, active = set(), set()
        children, editable = set(), set()
        for config in uc.findall("ListConfiguration"):
            for option in config.findall("ListOption"):
                slots = option.get("complicationSlotIds", "").split()
                linked.update(slots)
                ids = option.get("childSettingIds", "").split()
                children.update(ids)
                if option.get("id") == self.cfg_choice[config.get("id")]:
                    active.update(slots)
                    editable.update(ids)
        self.disabled_slots = linked - active
        self.hidden_settings = children - editable
        self.frame_indices = {}
        self.animations = {}
        self.bitmap_fonts = {}
        bf = self.root.find("BitmapFonts")
        if bf is not None:
            for f in bf.findall("BitmapFont"):
                self.bitmap_fonts[f.get("name")] = {c.get("name"): c for c in f}

    # источники данных
    def src(self, name: str):
        if name.startswith("CONFIGURATION."):
            parts = name.split(".")
            if len(parts) == 2:                       # булева/списочная настройка: "TRUE", "FALSE" или id опции
                return self.cfg_choice[parts[1]]
            _, cid, idx = parts
            return "#" + self.cfg_colors[cid][int(idx)].lstrip("#")
        if name.startswith("COMPLICATION."):
            return (self.slot or {}).get(name.split(".", 1)[1])
        return self.sources.get(name)

    def ev(self, s):
        if s is None:
            return None
        return Expr(s, self.src).eval()

    def color(self, s):
        return parse_color(s, self.src)

    # ресурсы
    def image(self, name):
        if name.startswith("["):
            name = self.src(name[1:-1])
            if not name:
                return None
        if name not in self.img_cache:
            p = RES / "drawable" / f"{name}.png"
            if not p.exists():          # подставные значки усложнений — только для превью
                p = ROOT / "tools" / "fixtures" / f"{name}.png"
            self.img_cache[name] = Image.open(p).convert("RGBA") if p.exists() else None
        return self.img_cache[name]

    def font(self, family, size):
        key = (family, size)
        if key not in self.font_cache:
            p = RES / "font" / f"{family}.ttf"
            if not p.exists() and family in {"rajdhani", "sharetechmono"}:
                p = ROOT / "tools/fonts" / family / (
                    "Rajdhani-Bold.ttf" if family == "rajdhani" else "ShareTechMono-Regular.ttf")
            if not p.exists():
                p = RES / "font" / "tektur_semibold.ttf"   # SYNC_TO_DEVICE ≈ системный
            self.font_cache[key] = ImageFont.truetype(str(p), int(round(size * K)))
        return self.font_cache[key]

    # обход
    def render(self) -> Image.Image:
        self.taps.clear()
        self.tap_arcs.clear()
        self.animations.clear()
        S = self.size * K
        canvas = Image.new("RGBA", (S, S), (0, 0, 0, 0))
        scene = self.root.find("Scene")
        bgc = self.color(scene.get("backgroundColor", "#FF000000"))
        canvas.paste(Image.new("RGBA", (S, S), bgc))
        self.children(scene, canvas, 0, 0, 1.0)
        # BOX — для замеров (measure.py): полосы AOD по пикселям не размываются в соседние строки
        out = canvas.resize((self.size, self.size), getattr(self.args, "resample", None) or Image.LANCZOS)
        # круглый экран
        m = Image.new("L", (self.size * 4, self.size * 4), 0)
        ImageDraw.Draw(m).ellipse((0, 0, self.size * 4 - 1, self.size * 4 - 1), fill=255)
        m = m.resize((self.size, self.size), Image.LANCZOS)
        final = Image.new("RGBA", out.size, (0, 0, 0, 255))
        final.paste(out, (0, 0), m)
        if self.args.taps:
            d = ImageDraw.Draw(final)
            for (x, y, w, h, label, shape) in self.taps:
                col = (0, 255, 160, 255) if label.startswith("slot") else (255, 220, 0, 255)
                if shape == "arc":
                    start, end, thickness = self.tap_arcs[label]
                    for inset in (0, thickness):
                        d.arc((x + inset, y + inset, x + w - inset, y + h - inset),
                              start - 90, end - 90, fill=col, width=1)
                    for angle in (start, end):
                        dx, dy = math.sin(math.radians(angle)), -math.cos(math.radians(angle))
                        d.line([(x + w / 2 + dx * r, y + h / 2 + dy * r)
                                for r in (w / 2, w / 2 - thickness)], fill=col)
                    a = math.radians((start + end) / 2)
                    r = w / 2 - thickness - 9
                    d.text((x + w / 2 + r * math.sin(a), y + h / 2 - r * math.cos(a)), label,
                           fill=col, anchor="mm")
                    continue
                if shape == "oval":
                    d.ellipse((x, y, x + w, y + h), outline=col, width=1)
                else:
                    d.rectangle((x, y, x + w, y + h), outline=col, width=1)
                d.text((x + 2, y + 1), label, fill=col)
        return final

    def alpha_of(self, el):
        a = 255
        if el.get("alpha") is not None:
            a = float(el.get("alpha"))
        for t in el.findall("Transform"):
            if t.get("target") == "alpha":
                a = num(self.ev(t.get("value")))
        if self.ambient:
            for v in el.findall("Variant"):
                if v.get("mode") == "AMBIENT" and v.get("target") == "alpha":
                    a = num(self.ev(v.get("value")))
        return max(0.0, min(1.0, a / 255.0))

    def children(self, parent, canvas, ox, oy, alpha):
        mask = None
        for el in parent:
            tag = el.tag
            if tag in ("Variant", "Transform", "Gyro", "Launch", "ScreenReader", "Localization", "Reference",
                       "Expressions"):
                continue
            mode = el.get("renderMode", "SOURCE")
            if mode == "MASK":
                layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
                self.element(el, layer, ox, oy, 1.0)
                mask = layer.getchannel("A")
                continue
            if mask is not None:
                layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
                self.element(el, layer, ox, oy, alpha)
                a = ImageChops.multiply(layer.getchannel("A"), mask)
                layer.putalpha(a)
                canvas.alpha_composite(layer)
            else:
                self.element(el, canvas, ox, oy, alpha)

    def element(self, el, canvas, ox, oy, alpha):
        tag = el.tag
        if tag == "Group":
            a = alpha * self.alpha_of(el)
            if a <= 0:
                return
            gx, gy = float(el.get("x", 0)), float(el.get("y", 0))
            sx = float(el.get("scaleX", 1))
            sy = float(el.get("scaleY", 1))
            for t in el.findall("Transform"):          # сдвиг группы (дыхание, прокрутка погоды)
                if t.get("target") == "x":
                    gx = num(self.ev(t.get("value")))
                elif t.get("target") == "y":
                    gy = num(self.ev(t.get("value")))
                elif t.get("target") == "scaleX":
                    sx = num(self.ev(t.get("value")))
            x, y = ox + int(round(gx)), oy + int(round(gy))
            pivot = x + int(el.get("width")) * float(el.get("pivotX", 0.5))
            if el.find("Launch") is not None:
                self.taps.append((round(pivot + (x - pivot) * sx), y, round(int(el.get("width")) * sx),
                                  int(el.get("height")),
                                  el.find("Launch").get("target"), "rect"))
            if sx == 1 and sy == 1:
                self.children(el, canvas, x, y, a)
            else:
                layer = Image.new("RGBA", canvas.size)
                tap_start = len(self.taps)
                self.children(el, layer, x, y, a)
                py = y + int(el.get("height")) * float(el.get("pivotY", 0.5))
                for i in range(tap_start, len(self.taps)):
                    tx, ty, tw, th, *meta = self.taps[i]
                    self.taps[i] = (round(pivot+(tx-pivot)*sx), round(py+(ty-py)*sy),
                                    round(tw*sx), round(th*sy), *meta)
                layer = layer.resize((round(layer.width * sx), round(layer.height * sy)), Image.Resampling.BILINEAR)
                canvas.alpha_composite(layer, (round(pivot * K * (1 - sx)), round(py * K * (1 - sy))))
        elif tag == "Condition":
            for cmp_ in el.findall("Compare"):
                name = cmp_.get("expression")
                ex = next(e for e in el.find("Expressions") if e.get("name") == name)
                if truthy(self.ev(ex.text)):
                    self.children(cmp_, canvas, ox, oy, alpha)
                    return
            d = el.find("Default")
            if d is not None:
                self.children(d, canvas, ox, oy, alpha)
        elif tag == "ListConfiguration":
            want = self.cfg_choice[el.get("id")]
            for o in el.findall("ListOption"):
                if o.get("id") == want:
                    self.children(o, canvas, ox, oy, alpha)
        elif tag == "BooleanConfiguration":
            want = self.cfg_choice[el.get("id")]
            for o in el.findall("BooleanOption"):
                if o.get("id") == want:
                    self.children(o, canvas, ox, oy, alpha)
        elif tag == "PartImage":
            self.part_image(el, canvas, ox, oy, alpha)
        elif tag == "PartAnimatedImage":
            ctl = el.find("AnimationController")
            if alpha * self.alpha_of(el) <= 0:
                return
            self.animations[el.get("name")] = el
            if ctl is not None and "TAP" in ctl.get("play", "").split():
                self.taps.append((*self.part_box(el, ox, oy), el.get("name"), "rect"))
            index = self.frame_indices.get(el.get("name"))
            if index is None and ctl is not None and ctl.get("beforePlaying") == "HIDE":
                return
            seq = el.find("SequenceImages")
            frames = [] if seq is None else seq.findall("Image")
            first = frames[(index or 0) % len(frames)] if frames else None
            if first is not None:
                self.part_image(el, canvas, ox, oy, alpha, first.get("resource"))
        elif tag == "PartText":
            self.part_text(el, canvas, ox, oy, alpha)
        elif tag == "PartDraw":
            self.part_draw(el, canvas, ox, oy, alpha)
        elif tag == "AnalogClock":
            a = alpha * self.alpha_of(el)
            if a > 0:
                for hand in el.findall("SecondHand"):
                    self.sweep(hand, canvas, ox + int(el.get("x")), oy + int(el.get("y")), a)
        elif tag == "DigitalClock":
            x, y = ox + int(el.get("x")), oy + int(el.get("y"))
            a = alpha * self.alpha_of(el)
            for tt in el.findall("TimeText"):
                self.time_text(tt, canvas, x, y, a)
        elif tag == "ComplicationSlot":
            self.complication(el, canvas, ox, oy, alpha)

    def sweep(self, hand, canvas, ox, oy, alpha):
        x, y, w, h = self.part_box(hand, ox, oy)
        pivot = ((x + w * float(hand.get("pivotX"))) * K, (y + h * float(hand.get("pivotY"))) * K)
        hz = int(hand.find("Sweep").get("frequency"))
        seconds = self.src("SECOND") + self.src("MILLISECOND") / 1000
        angle = math.floor(seconds * hz) * 6 / hz
        layer = Image.new("RGBA", canvas.size)
        self.part_image(hand, layer, ox, oy, alpha, hand.get("resource"))
        canvas.alpha_composite(layer.rotate(-angle, resample=Image.BICUBIC, center=pivot))

    def part_box(self, el, ox, oy):
        px, py = float(el.get("x")), float(el.get("y"))
        for t in el.findall("Transform"):              # сдвиг части (CRT-полоса)
            if t.get("target") == "x":
                px = num(self.ev(t.get("value")))
            elif t.get("target") == "y":
                py = num(self.ev(t.get("value")))
        return (ox + int(round(px)), oy + int(round(py)), int(el.get("width")), int(el.get("height")))

    def blit(self, canvas, im, x, y, alpha, angle=0.0, pivot=None):
        if im is None or alpha <= 0:
            return
        if alpha < 1:
            a = im.getchannel("A").point(lambda v: int(v * alpha))
            im = im.copy()
            im.putalpha(a)
        if angle:
            im = im.rotate(-angle, resample=Image.BICUBIC, center=pivot, expand=False)
        canvas.alpha_composite(im, (int(round(x * K)), int(round(y * K))))

    def tinted(self, im, tint):
        if tint is None:
            return im
        c = self.color(tint)
        out = Image.new("RGBA", im.size, c[:3] + (0,))
        out.putalpha(ImageChops.multiply(im.getchannel("A"), Image.new("L", im.size, c[3])))
        return out

    def part_image(self, el, canvas, ox, oy, alpha, res=None):
        a = alpha * self.alpha_of(el)
        if a <= 0:
            return
        x, y, w, h = self.part_box(el, ox, oy)
        if res is None:
            img_el = el.find("Image")
            res = img_el.get("resource")
        im = self.image(res)
        if im is None:
            return
        exact = im.width == 1 or im.height == 1 or (im.width, im.height) == (w, h)   # 1:1 и колонки — без сглаживания
        pixel_art = res.startswith("shadowcoat_")
        im = im.resize((w * K, h * K), Image.NEAREST if exact or pixel_art else Image.BILINEAR)
        im = self.tinted(im, el.get("tintColor"))
        self.blit(canvas, im, x, y, a)

    def text_value(self, font_el) -> str:
        out = font_el.text or ""
        for ch in font_el:
            if ch.tag == "Template":
                out += self.template(ch)
            elif ch.tag == "Upper":
                out += "".join(self.template(t) for t in ch.findall("Template")).upper()
            elif ch.tag == "Lower":
                out += "".join(self.template(t) for t in ch.findall("Template")).lower()
            out += ch.tail or ""
        return out

    def template(self, t) -> str:
        fmt = t.text or ""
        for ch in t:
            fmt += ch.tail or ""
        vals = []
        for p in t.findall("Parameter"):
            v = self.ev(p.get("expression"))
            if isinstance(v, float) and v.is_integer():
                v = int(v)
            vals.append("" if v is None else v)
        try:
            return fmt % tuple(vals)
        except (TypeError, ValueError):
            return fmt

    def part_text(self, el, canvas, ox, oy, alpha):
        a = alpha * self.alpha_of(el)
        if a <= 0:
            return
        x, y, w, h = self.part_box(el, ox, oy)
        tx = el.find("Text")
        tc = el.find("TextCircular")
        layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
        if tx is not None:
            bfont = tx.find("BitmapFont")
            if bfont is not None:
                self.bitmap_text(bfont, tx.get("align", "CENTER"), layer, x, y, w, h)
            else:
                f = tx.find("Font")
                self.flat_text(f, tx.get("align", "CENTER"), layer, x, y, w, h,
                               autosize=(tx.get("isAutoSize") or "").upper() == "TRUE")
        elif tc is not None:
            self.circular_text(tc, layer, ox + int(el.get("x")), oy + int(el.get("y")))
        layer = self.tinted(layer, el.get("tintColor")) if el.get("tintColor") else layer
        if a < 1:
            layer.putalpha(layer.getchannel("A").point(lambda v: int(v * a)))
        canvas.alpha_composite(layer)

    def flat_text(self, f, align, layer, x, y, w, h, autosize=False):
        s = self.text_value(f)
        if not s:
            return
        size = float(f.get("size"))
        font = self.font(f.get("family"), size)
        while autosize and size > int(f.get("minSize", 12)) and font.getlength(s) > w * K:
            size -= 1
            font = self.font(f.get("family"), size)
        col = self.color(f.get("color", "#FFFFFF"))
        asc, desc = font.getmetrics()
        while font.getlength(s) > w * K and len(s) > 1:
            s = s[:-2] + "…"
        anchor = {"START": "ls", "CENTER": "ms", "END": "rs"}[align]
        bx = {"START": x * K, "CENTER": (x + w / 2) * K, "END": (x + w) * K}[align]
        by = y * K + (h * K - (asc + desc)) / 2 + asc
        ImageDraw.Draw(layer).text((bx, by), s, font=font, fill=col, anchor=anchor)

    def bitmap_text(self, bf, align, layer, x, y, w, h):
        s = self.text_value(bf)
        glyphs = self.bitmap_fonts[bf.get("family")]
        size = float(bf.get("size"))
        parts = [glyphs[s]] if s in glyphs else [glyphs[c] for c in s if c in glyphs]
        imgs = []
        for g in parts:
            gw, gh = int(g.get("width")), int(g.get("height"))
            sc = size / gh
            im = self.image(g.get("resource")).resize((int(gw * sc * K), int(gh * sc * K)), Image.NEAREST)
            imgs.append(im)
        total = sum(i.width for i in imgs)
        cx = {"START": x * K, "CENTER": (x + w / 2) * K - total / 2, "END": (x + w) * K - total}[align]
        for im in imgs:
            layer.alpha_composite(im, (int(cx), int(y * K + (h * K - im.height) / 2)))
            cx += im.width

    def circular_text(self, tc, layer, ox, oy):
        f = tc.find("Font")
        s = self.text_value(f)
        if not s:
            return
        font = self.font(f.get("family"), float(f.get("size")))
        col = self.color(f.get("color", "#FFFFFF"))
        cx, cy = (ox + float(tc.get("centerX"))) * K, (oy + float(tc.get("centerY"))) * K
        r = float(tc.get("width")) / 2 * K
        a0, a1 = float(tc.get("startAngle")), float(tc.get("endAngle"))
        sign = -1 if tc.get("direction") == "COUNTER_CLOCKWISE" else 1
        span = math.radians((sign * (a1 - a0)) % 360 or 360) * r
        size = float(f.get("size"))
        if tc.get("isAutoSize", "FALSE").upper() == "TRUE":
            while size > int(f.get("minSize", 12)) and font.getlength(s) > span:
                size -= 1
                font = self.font(f.get("family"), size)
        while font.getlength(s) > span and len(s) > 1:
            s = s[:-2] + "…"
        total = font.getlength(s)
        fraction = {"START": 0.0, "CENTER": 0.5, "END": 1.0}[tc.get("align", "CENTER")]
        start = math.radians(a0) + sign * fraction * (span - total) / r
        asc, desc = font.getmetrics()
        pos = 0.0
        for ch in s:
            cw = font.getlength(ch)
            ang = start + sign * (pos + cw / 2) / r
            pos += cw
            if ch == " ":
                continue
            g = Image.new("RGBA", (int(cw) + 8 * K, asc + desc + 8 * K), (0, 0, 0, 0))
            ImageDraw.Draw(g).text((g.width / 2, 4 * K + asc), ch, font=font, fill=col, anchor="ms")
            g = g.rotate(-math.degrees(ang) + (180 if sign < 0 else 0), resample=Image.BICUBIC, expand=True)
            rr = r - sign * (asc - desc) * 0.15
            px, py = cx + math.sin(ang) * rr, cy - math.cos(ang) * rr
            layer.alpha_composite(g, (int(px - g.width / 2), int(py - g.height / 2)))

    def time_text(self, tt, canvas, ox, oy, alpha):
        a = alpha * self.alpha_of(tt)
        if a <= 0:
            return
        f = tt.find("Font")
        h24 = self.sources["IS_24_HOUR_MODE"]
        hh = self.sources["HOUR_0_23"] if h24 else self.sources["HOUR_1_12"]
        mm = self.sources["MINUTE"]
        s = {"hh": f"{hh:02d}", "mm": f"{mm:02d}", "hh:mm": f"{hh:02d}:{mm:02d}"}[tt.get("format")]
        x, y, w, h = ox + int(tt.get("x")), oy + int(tt.get("y")), int(tt.get("width")), int(tt.get("height"))
        layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
        fake = ET.Element("Font", f.attrib)
        fake.text = s
        self.flat_text(fake, tt.get("align", "CENTER"), layer, x, y, w, h)
        if a < 1:
            layer.putalpha(layer.getchannel("A").point(lambda v: int(v * a)))
        canvas.alpha_composite(layer)

    def part_draw(self, el, canvas, ox, oy, alpha):
        a = alpha * self.alpha_of(el)
        if a <= 0:
            return
        x, y, w, h = self.part_box(el, ox, oy)
        layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        for sh in el:
            if sh.tag in ("Transform", "Variant", "Gyro", "Launch"):
                continue
            attrs = dict(sh.attrib)
            for t in sh.findall("Transform"):
                attrs[t.get("target")] = num(self.ev(t.get("value")))
            st = sh.find("Stroke")
            fl = sh.find("Fill")
            P = lambda vx, vy: ((x + float(vx)) * K, (y + float(vy)) * K)  # noqa: E731
            if sh.tag == "Line":
                p0, p1 = P(attrs["startX"], attrs["startY"]), P(attrs["endX"], attrs["endY"])
                self.stroke_line(d, p0, p1, st)
            elif sh.tag == "Arc":
                cx, cy = P(attrs["centerX"], attrs["centerY"])
                rx, ry = float(attrs["width"]) / 2 * K, float(attrs["height"]) / 2 * K
                s0, s1 = float(attrs["startAngle"]), float(attrs["endAngle"])
                if st is not None and s1 > s0:
                    th = float(st.get("thickness")) * K
                    box = (cx - rx - th / 2, cy - ry - th / 2, cx + rx + th / 2, cy + ry + th / 2)
                    sg = st.find("SweepGradient")
                    if sg is not None:            # угловой градиент — сегментами по 2°
                        cols = [self.color(c) for c in sg.get("colors").split()]
                        ang = s0
                        while ang < s1:
                            t = (ang - s0) / (s1 - s0)
                            c = tuple(int(cols[0][n] + (cols[-1][n] - cols[0][n]) * t) for n in range(4))
                            d.arc(box, ang - 90, min(s1, ang + 2.2) - 90, fill=c, width=int(th))
                            ang += 2
                        ends = [(s0, cols[0]), (s1, cols[-1])]
                    else:
                        d.arc(box, s0 - 90, s1 - 90, fill=self.color(st.get("color")), width=int(th))
                        ends = [(s0, self.color(st.get("color"))), (s1, self.color(st.get("color")))]
                    if st.get("cap") == "ROUND":      # круглые торцы: 0° — на 12 часов, по часовой
                        for ang, c in ends:
                            ex = cx + rx * math.sin(math.radians(ang))
                            ey = cy - ry * math.cos(math.radians(ang))
                            d.ellipse((ex - th / 2, ey - th / 2, ex + th / 2, ey + th / 2), fill=c)
            elif sh.tag in ("Ellipse", "Rectangle", "RoundRectangle"):
                x0, y0 = P(attrs["x"], attrs["y"])
                x1, y1 = x0 + float(attrs["width"]) * K, y0 + float(attrs["height"]) * K
                fill = self.color(fl.get("color")) if fl is not None else None
                if sh.tag == "RoundRectangle":
                    d.rounded_rectangle((x0, y0, x1, y1), radius=float(attrs["cornerRadiusX"]) * K,
                                        fill=fill, outline=self.color(st.get("color")) if st is not None else None,
                                        width=int(float(st.get("thickness")) * K) if st is not None else 1)
                elif sh.tag == "Ellipse":
                    lg = fl.find("LinearGradient") if fl is not None else None
                    if lg is not None:            # вертикальный градиент внутри эллипса
                        cols = [self.color(c) for c in lg.get("colors").split()]
                        grad = Image.new("RGBA", layer.size, (0, 0, 0, 0))
                        gd = ImageDraw.Draw(grad)
                        hh = max(1, int(y1 - y0))
                        for j in range(hh):
                            t = j / hh
                            c = tuple(int(cols[0][n] + (cols[-1][n] - cols[0][n]) * t) for n in range(4))
                            gd.line([(x0, y0 + j), (x1, y0 + j)], fill=c)
                        m = Image.new("L", layer.size, 0)
                        ImageDraw.Draw(m).ellipse((x0, y0, x1, y1), fill=255)
                        grad.putalpha(ImageChops.multiply(grad.getchannel("A"), m))
                        layer.alpha_composite(grad)
                        fill = None
                    if fill:
                        d.ellipse((x0, y0, x1, y1), fill=fill)
                    if st is not None:
                        th = float(st.get("thickness")) * K
                        if st.get("dashIntervals"):
                            self.dashed_ellipse(d, (x0, y0, x1, y1), st, th)
                        else:
                            d.ellipse((x0, y0, x1, y1), outline=self.color(st.get("color")), width=int(th))
                else:
                    lg = fl.find("LinearGradient") if fl is not None else None
                    if lg is not None:            # вертикальный градиент (как у неона и CRT)
                        cols = [self.color(c) for c in lg.get("colors").split()]
                        pos = [float(p) for p in lg.get("positions").split()]
                        hh = max(1, int(y1 - y0))
                        for j in range(hh):
                            t = j / hh
                            k = max(i for i in range(len(pos)) if pos[i] <= t) if t >= pos[0] else 0
                            k2 = min(k + 1, len(pos) - 1)
                            span = (pos[k2] - pos[k]) or 1
                            u = min(1.0, max(0.0, (t - pos[k]) / span))
                            c = tuple(int(cols[k][n] + (cols[k2][n] - cols[k][n]) * u) for n in range(4))
                            d.line([(x0, y0 + j), (x1, y0 + j)], fill=c)
                        fill = None
                    if fill:
                        d.rectangle((x0, y0, x1, y1), fill=fill)
                    if st is not None:
                        d.rectangle((x0, y0, x1, y1), outline=self.color(st.get("color")),
                                    width=int(float(st.get("thickness")) * K))
        angle = 0.0
        for t in el.findall("Transform"):
            if t.get("target") == "angle":
                angle = num(self.ev(t.get("value")))
        if angle:
            px, py = (x + w / 2) * K, (y + h / 2) * K
            layer = layer.rotate(-angle, resample=Image.BICUBIC, center=(px, py))
        if el.get("tintColor"):
            layer = self.tinted(layer, el.get("tintColor"))
        if a < 1:
            layer.putalpha(layer.getchannel("A").point(lambda v: int(v * a)))
        canvas.alpha_composite(layer)

    def stroke_line(self, d, p0, p1, st):
        if st is None:
            return
        col = self.color(st.get("color"))
        th = max(1, int(float(st.get("thickness")) * K))
        dash = st.get("dashIntervals")
        if not dash:
            d.line([p0, p1], fill=col, width=th)
            if st.get("cap") == "ROUND":
                for px, py in (p0, p1):
                    d.ellipse((px - th / 2, py - th / 2, px + th / 2, py + th / 2), fill=col)
            return
        on, off = [float(v) * K for v in dash.split()[:2]]
        L_ = math.dist(p0, p1)
        if L_ <= 0:
            return
        ux, uy = (p1[0] - p0[0]) / L_, (p1[1] - p0[1]) / L_
        t = 0.0
        while t < L_:
            e = min(L_, t + on)
            d.line([(p0[0] + ux * t, p0[1] + uy * t), (p0[0] + ux * e, p0[1] + uy * e)], fill=col, width=th)
            t += on + off

    def dashed_ellipse(self, d, box, st, th):
        col = self.color(st.get("color"))
        on, off = [float(v) for v in st.get("dashIntervals").split()[:2]]
        rx = (box[2] - box[0]) / 2
        circ = 2 * math.pi * rx / K
        n = max(1, int(circ / (on + off)))
        for i in range(n):
            a0 = i * 360 / n
            d.arc(box, a0, a0 + 360 / n * on / (on + off), fill=col, width=int(th))

    def complication(self, el, canvas, ox, oy, alpha):
        a = alpha * self.alpha_of(el)
        sid = el.get("slotId")
        if sid in self.disabled_slots:
            return
        x, y, w, h = self.part_box(el, ox, oy)
        bshape = next((b for b in el if b.tag.startswith("Bounding")), None)
        if bshape is not None and bshape.tag != "BoundingArc":
            self.taps.append((x + int(bshape.get("x", 0)), y + int(bshape.get("y", 0)),
                              int(bshape.get("width")), int(bshape.get("height")), f"slot{sid}",
                              "oval" if bshape.tag == "BoundingOval" else "rect"))
        elif bshape is not None:
            r = float(bshape.get("width")) / 2
            start, end = float(bshape.get("startAngle")), float(bshape.get("endAngle"))
            if bshape.get("direction") == "COUNTER_CLOCKWISE":
                start, end = end, start
            self.tap_arcs[f"slot{sid}"] = start, end, float(bshape.get("thickness"))
            self.taps.append((x + float(bshape.get("centerX")) - r, y + float(bshape.get("centerY")) - r,
                              2 * r, 2 * r, f"slot{sid}", "arc"))
        if a <= 0:
            return
        data = self.complications.get(sid, {"type": "EMPTY"})
        block = next((c for c in el.findall("Complication") if c.get("type") == data["type"]), None)
        if block is None:
            block = next((c for c in el.findall("Complication") if c.get("type") == "EMPTY"), None)
        if block is None:
            return
        prev, self.slot = self.slot, data
        if bshape is not None and bshape.tag == "BoundingArc":
            # Samsung ограничивает подпись видимым сектором, в том числе при длинном тексте.
            layer = Image.new("RGBA", canvas.size)
            self.children(block, layer, x, y, a)
            clip = Image.new("L", canvas.size)
            cx = (x + float(bshape.get("centerX"))) * K
            cy = (y + float(bshape.get("centerY"))) * K
            radius = r * K
            ImageDraw.Draw(clip).arc((cx - radius, cy - radius, cx + radius, cy + radius),
                                     start - 90, end - 90, fill=255, width=round(float(bshape.get("thickness")) * K))
            layer.putalpha(ImageChops.multiply(layer.getchannel("A"), clip))
            canvas.alpha_composite(layer)
        else:
            self.children(block, canvas, x, y, a)
        self.slot = prev


def main() -> int:
    utf8_stdio()
    ap = argparse.ArgumentParser()
    ap.add_argument("--ambient", action="store_true")
    ap.add_argument("--theme", help="то же, что --set theme=…")
    ap.add_argument("--eyes", help="то же, что --set eyes=…")
    ap.add_argument("--bg", help="то же, что --set bg=…")
    ap.add_argument("--taps", action="store_true")
    ap.add_argument("--state", default="default", choices=sorted(STATES))
    ap.add_argument("--weather", type=int, help="WEATHER.CONDITION: 6 дождь, 7 снег, 9 гроза, 3 туман, 1 ясно")
    ap.add_argument("--night", action="store_true", help="ночь (звёзды при ясной погоде)")
    ap.add_argument("--set", action="append", default=[], help="настройка id=значение (secs=pulse, digits=roller…)")
    ap.add_argument("--src", action="append", default=[],
                    help="источник данных ИМЯ=значение (DAY=13, HOUR_0_23=1, WEATHER.HOURS.2.CONDITION=7…)")
    ap.add_argument("--flavor-icons", action="store_true",
                    help="нарисовать иконки пресетов в drawable/flavor_<id>.png")
    ap.add_argument("-o", "--out", default=str(ROOT / "tools" / "out" / "preview.png"))
    ap.add_argument("--no-event", action="store_true", help="в календаре пусто — на дуге прогноз")
    ap.add_argument("--lang", default="en", choices=sorted(LANGS), help="язык подставных данных системы")
    args = ap.parse_args()
    if args.no_event:
        COMPLICATIONS["5"] = {"type": "EMPTY"}
    xml = RES / "raw" / "watchface.xml"
    if args.flavor_icons:
        root = ET.parse(xml).getroot()
        flv = root.find("UserConfigurations/Flavors")
        for f in (flv if flv is not None else []):
            args.set = [f"{c.get('id')}={c.get('optionId')}" for c in f.findall("Configuration")]
            im = Renderer(xml, args).render().resize((160, 160), Image.LANCZOS)
            out = RES / "drawable" / f"{f.get('icon')}.png"
            write_if_changed(out, png_bytes(im, optimize=True))
            print("flavor ->", out.name)
        return 0
    try:
        r = Renderer(xml, args)
    except ValueError as e:
        print(e, file=sys.stderr)
        return 2
    im = r.render()
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    if RES in out.resolve().parents:
        # Картинка для пакета (drawable/preview.png — карточка циферблата в выборе): палитра на
        # 256 цветов вместо 8000 — 35 КБ вместо 87 КБ в APK, средняя разница с оригиналом < 0.5/255
        write_if_changed(out, png_bytes(im.convert("RGB").quantize(
            colors=256, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.FLOYDSTEINBERG), optimize=True))
    else:
        im.save(out)
    print("preview ->", out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
