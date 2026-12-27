# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
# Required Notice: Copyright (c) 2026 Rudy Wolf (https://github.com/therudywolf)
# Required Notice: Original project: https://github.com/therudywolf/nocturne-watch
"""Растровые ассеты и шрифты циферблата NOCTURNE // CYBER.

    python tools/make_assets.py

Спрайты исходного волка и размеры лежат в репозитории. Для их явной
регенерации можно задать папку исходников через NOCTURNE_DESK.

Всё, что красится темой, рисуется БЕЛЫМ с яркостью в альфе: тогда tintColor
в WFF даёт ровно цвет темы, как бы рантайм ни понимал тонировку (умножение
или замена цвета). Свой цвет у волка (шерсть, пончо, клыки) не тонируется.

Пишет в watchface/src/main/res/{drawable,font} и tools/assets.json — размеры и
смещения, которые читает генератор watchface.xml. Манифест лежит в git: с ним
watchface.xml собирается на чистой копии репозитория, без кода волка.

Лёгкость: в памяти часов картинка занимает w·h·4 байт, а не размер PNG, поэтому
разреженное рисуется не растром, а примитивами WFF (риски, точечная сетка — линии
и штрих-пунктир, звёзды — крошечные спрайты), повторяющееся (сканлайны) —
одной колонкой в 1 px, мягкое и редкое (свечения, туман, снег, ветер, кадры воя и
глитча) — уменьшенным растром (рантайм растягивает его сам), пустые поля кадров
анимации — обрезаются, шрифты — только нужные глифы.
Всё, на что не ссылается watchface.xml, не пишется (tools/check_refs.py следит).

Список записанных файлов лежит в манифесте («files»). Файл, который был в прошлом
списке и которого нет в новом, удаляется; чужие файлы в папках ресурсов скрипт не трогает.
"""
from __future__ import annotations

import io
import json
import math
import os
import sys
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

from fsio import png_bytes, utf8_stdio, write_if_changed
from shadowcoat import RECTS, packed_layers as shadowcoat_layers
from shadowcoat_poses import layers as pose_layers

ROOT = Path(__file__).resolve().parent.parent
RES = ROOT / "watchface" / "src" / "main" / "res"
DRAW = RES / "drawable"
FONT = RES / "font"
MANIFEST_FILE = ROOT / "tools" / "assets.json"
FIXTURES = ROOT / "tools" / "fixtures"   # картинки только для превью, в пакет не входят


NOCTURNE = Path(os.environ["NOCTURNE_DESK"]) if os.environ.get("NOCTURNE_DESK") else None

SIZE = 438            # холст = физическое разрешение Watch8 Classic 46 мм: пиксель в пиксель
C = SIZE / 2
WOLF_S = 4            # масштаб пиксель-арта волка (целый — края остаются пиксельными)
ICON_S = 3            # масштаб пиксельных иконок: крупно, чтобы читалось на 1,34"
# время: кегль и высота рамки — общие для TimeText (gen_watchface.py) и лент роллера
TIME_SIZE, TIME_BOX_H = 132, 128
TAP_PAD = 3           # между большими слотами, выше отдельной зоны воя

MANIFEST: dict = {"size": SIZE, "shadowcoat": RECTS, "wolf_scale": WOLF_S}


WRITTEN: set[Path] = set()      # что записал этот запуск (в манифесте — список «files»)

# то, что делает make_wolf(): ключи манифеста и картинки. Без кода волка они берутся из git
WOLF_KEYS = ("wolf", "snow", "eyes", "eyes_tap_pad", "grin", "howl_mouth")
WOLF_PREFIXES = ("wolf_", "eyes_", "howlm_")


def save(im: Image.Image, name: str) -> None:
    path = DRAW / f"{name}.png"
    write_if_changed(path, png_bytes(im, optimize=True))
    WRITTEN.add(path)


def shrink(im: Image.Image, sx: int = 1, sy: int = 1) -> Image.Image:
    """В sx раз уже и в sy раз ниже: PartImage с прежними width/height растянет обратно."""
    w, h = im.size
    return im.resize((-(-w // sx), -(-h // sy)), Image.LANCZOS)


def white_alpha(alpha: Image.Image) -> Image.Image:
    """Белая картинка с данной маской яркости в альфе (для тонировки)."""
    im = Image.new("RGBA", alpha.size, (255, 255, 255, 0))
    im.putalpha(alpha)
    return im


def glow_of(im: Image.Image, radius: float, gain: float = 2.0, pad: int = 0) -> Image.Image:
    """Неоновое свечение: размытая альфа исходника, усиленная."""
    a = im.getchannel("A")
    if pad:
        big = Image.new("L", (a.width + 2 * pad, a.height + 2 * pad), 0)
        big.paste(a, (pad, pad))
        a = big
    a = a.filter(ImageFilter.GaussianBlur(radius))
    a = a.point(lambda v: min(255, int(v * gain)))
    return white_alpha(a)


def half(im: Image.Image) -> Image.Image:
    """Вдвое меньше по обеим осям — для мягких размытых свечений: в память идёт
    четверть пикселей, а PartImage с прежними width/height растягивает картинку обратно."""
    w, h = im.size
    return im.resize(((w + 1) // 2, (h + 1) // 2), Image.LANCZOS)


def trim_frames(frames: list[Image.Image]) -> tuple[list[Image.Image], tuple[int, int, int, int]]:
    """Общая рамка непрозрачных пикселей всех кадров: все кадры режутся по ней
    одинаково (кадры анимации должны быть одного размера), пустые поля уходят."""
    box = None
    for f in frames:
        b = f.getchannel("A").getbbox()
        if b:
            box = b if box is None else (min(box[0], b[0]), min(box[1], b[1]),
                                          max(box[2], b[2]), max(box[3], b[3]))
    box = box or (0, 0, 1, 1)
    return [f.crop(box) for f in frames], box


# ── шрифты ──────────────────────────────────────────────────────────────

# Глифы, которые реально бывают на циферблате. Время — только цифры и двоеточие;
# подписи и значения (дата, усложнения Samsung) — латиница, кириллица, пунктуация и
# символы; остальное рантайм дорисует системным шрифтом.
# К цифрам — буквы-образцы, по которым автохинтер FreeType считает выравнивающие зоны
# шрифта (верх/низ заглавных и строчных): без них цифры хинтуются иначе, чем в полном
# шрифте, и ложатся на пиксельную сетку с другим сдвигом. +2 КБ ради неизменного вида.
DIGIT_UNICODES = [ord(c) for c in "0123456789:THEZOCQSLUfijkdbhxzroescpqgjy"]
TEXT_UNICODES = (list(range(0x20, 0x7F)) + list(range(0xA0, 0x250)) + list(range(0x400, 0x500))
                 + list(range(0x2000, 0x2070)) + [0x20AC, 0x2103, 0x2109, 0x2116, 0x2122, 0x2212]
                 + list(range(0x2190, 0x2194)))


def make_fonts() -> None:
    """Статические срезы вариативного Tektur (OFL): рантайм WFF надёжно
    выбирает начертание только у статических файлов. Шрифт лежит в памяти
    целиком (оценщик памяти Google считает его размер файла), поэтому
    оставлены только нужные символы."""
    from fontTools import subset
    from fontTools.ttLib import TTFont
    from fontTools.varLib import instancer

    src = ROOT / "tools" / "fonts" / "Tektur-VF.ttf"
    FONT.mkdir(parents=True, exist_ok=True)
    specs = {
        "tektur_narrow_black": ({"wght": 900, "wdth": 75}, DIGIT_UNICODES),    # время
        "tektur_bold": ({"wght": 700, "wdth": 100}, TEXT_UNICODES),            # дата, значения
        "tektur_semibold": ({"wght": 600, "wdth": 87.5}, TEXT_UNICODES),       # подписи, слоты
    }
    for name, (loc, unicodes) in specs.items():
        vf = TTFont(src, recalcTimestamp=False)     # без отметки времени: пересборка даёт тот же файл
        inst = instancer.instantiateVariableFont(vf, loc, updateFontNames=False)
        opts = subset.Options()
        opts.layout_features = ["*"]          # кернинг и прочая типографика остаются
        opts.name_IDs = ["*"]
        opts.notdef_outline = True
        opts.drop_tables += ["STAT"]          # описание осей вариативного шрифта — статическому не нужно
        sub = subset.Subsetter(opts)
        sub.populate(unicodes=unicodes)
        sub.subset(inst)
        buf = io.BytesIO()
        inst.save(buf)
        write_if_changed(FONT / f"{name}.ttf", buf.getvalue())
        WRITTEN.add(FONT / f"{name}.ttf")
    # Оригинальные статические начертания без изменений. Лицензии кладём в APK.
    include_style_fonts()


def include_style_fonts():
    for family, source in (("sharetechmono", "ShareTechMono-Regular.ttf"), ("rajdhani", "Rajdhani-Bold.ttf")):
        folder = ROOT / "tools" / "fonts" / family
        dest = FONT / f"{family}.ttf"
        write_if_changed(dest, (folder / source).read_bytes())
        WRITTEN.add(dest)
        write_if_changed(RES / "raw" / f"license_{family}.txt", (folder / "OFL.txt").read_bytes())


# ── Ноктюрн ─────────────────────────────────────────────────────────────

def keep_wolf(old: dict) -> None:
    """Кода волка нет: картинки волка и их размеры остаются теми, что лежат в git."""
    files = {p for p in DRAW.glob("*.png") if p.stem.startswith(WOLF_PREFIXES)}
    listed = {RES / f for f in old.get("files", []) if Path(f).stem.startswith(WOLF_PREFIXES)}
    missing = [k for k in WOLF_KEYS if k not in old] + sorted(p.name for p in listed - files)
    if missing or not files:
        sys.exit("Отсутствуют исходные спрайты или описание их размеров. Проверьте ресурсы репозитория.")
    WRITTEN.update(listed or files)
    print("Сохранены готовые спрайты волка")


def make_wolf() -> None:
    sys.path.insert(0, str(NOCTURNE))
    from art import wolf  # noqa: E402

    # «Пустые» глаза — база без глаз: глаза лежат отдельным слоем со свечением
    wolf.HOOD_EYES["none"] = (".................", ".................")

    def render(**kw) -> Image.Image:
        return wolf.draw_front(wolf.Front(hood="up", **kw)).image(1)

    base = render(eyes="none")
    glow_rgba = tuple(wolf.GLOW)

    # Капюшон целиком + немного пончо: кадр 46×46 логических пикселей
    box = (25, 4, 71, 50)
    bw, bh = box[2] - box[0], box[3] - box[1]

    # Внешняя полупрозрачная обводка спрайта уходит в отдельный тонируемый
    # слой «кромки» — неоновая подсветка силуэта цветом темы.
    body = base.crop(box)
    rim_a = Image.new("L", body.size, 0)
    px = body.load()
    for y in range(bh):
        for x in range(bw):
            if px[x, y] == glow_rgba:
                rim_a.putpixel((x, y), 255)
                px[x, y] = (0, 0, 0, 0)

    # Низ кадра растворяется в темноте: пончо уходит за край экрана
    fade_from, fade_to = bh - 9, bh
    def fade(im: Image.Image) -> Image.Image:
        a = im.getchannel("A")
        ap = a.load()
        for y in range(fade_from, bh):
            k = max(0.0, 1.0 - (y - fade_from + 1) / (fade_to - fade_from + 1))
            for x in range(bw):
                ap[x, y] = int(ap[x, y] * k)
        im.putalpha(a)
        return im

    body = fade(body)
    rim = fade(white_alpha(rim_a))
    S = WOLF_S
    body_big = body.resize((bw * S, bh * S), Image.NEAREST)
    rim_big = rim.resize((bw * S, bh * S), Image.NEAREST)
    save(body_big, "wolf_hood")
    save(rim_big, "wolf_rim")
    pad = 6 * S
    save(half(glow_of(rim_big, radius=2.2 * S, gain=1.6, pad=pad)), "wolf_rim_glow")
    MANIFEST["wolf"] = {"w": bw * S, "h": bh * S, "glow_pad": pad}

    # Снег на капюшоне (идёт снег или Новый год): шапка по верхнему контуру силуэта.
    # Крыша капюшона пологая только у вершины — там снег лежит в два пикселя рисунка,
    # ниже редеет до одного и комками, а на крутых боках не держится. Свой цвет, не тонируется.
    sil = ImageChops.lighter(body.getchannel("A"), rim_a).load()
    top = [next((y for y in range(bh) if sil[x, y] > 0), None) for x in range(bw)]
    peak = min(t for t in top if t is not None)
    snow = Image.new("RGBA", (bw, bh), (0, 0, 0, 0))
    for x, t in enumerate(top):
        if t is None:
            continue
        depth = t - peak
        if depth <= 4:
            thick = 2
        elif depth <= 12 and (x // 2 + depth // 4) % 3 != 0:    # ниже — комками по 3–4 пикселя
            thick = 1
        else:
            continue
        for d in range(thick):
            if t - 1 + d >= 0:
                snow.putpixel((x, t - 1 + d), (246, 251, 255, 255) if d == 0 else (178, 200, 224, 255))
    sbox = snow.getbbox()
    sw, sh = sbox[2] - sbox[0], sbox[3] - sbox[1]
    save(snow.crop(sbox).resize((sw * S, sh * S), Image.NEAREST), "wolf_snow")
    MANIFEST["snow"] = {"x": sbox[0] * S, "y": sbox[1] * S, "w": sw * S, "h": sh * S}

    # Глаза: разница с безглазой базой; яркость = максимум канала
    band = (34, 24, 63, 33)            # полоса глаз (с запасом на взгляд в стороны)
    ew, eh = band[2] - band[0], band[3] - band[1]
    base_band = base.crop(band)
    # что из этого нужно циферблату (gen_watchface.eyes): остальное не пишется.
    # open — глаза по умолчанию: рисуются кадрами моргания (eyes_tap_*), своего
    # плоского кадра у них нет; blink — только кадр моргания, свечение у него общее.
    states = ["open", "blink", "closed", "wide", "happy"]
    plain_eyes = {"closed", "wide", "happy"}
    glow_eyes = {"open", "closed", "wide", "happy"}
    epad = 5 * S
    for st in states:
        im = render(eyes=st).crop(band)
        a = Image.new("L", im.size, 0)
        p1, p0 = im.load(), base_band.load()
        for y in range(eh):
            for x in range(ew):
                if p1[x, y] != p0[x, y]:
                    r, g, b, al = p1[x, y]
                    a.putpixel((x, y), max(r, g, b) * al // 255)
        eye = white_alpha(a).resize((ew * S, eh * S), Image.NEAREST)
        if st in plain_eyes:
            save(eye, f"eyes_{st}")
        if st in glow_eyes:
            save(half(glow_of(eye, radius=2.6 * S, gain=2.2, pad=epad)), f"eyes_{st}_glow")
        if st in ("open", "blink", "closed"):
            # кадры моргания с прозрачными полями: по ним же ловится тап «ткнуть волка»
            tap = Image.new("RGBA", (eye.width + 2 * TAP_PAD, eye.height + 2 * TAP_PAD), (255, 255, 255, 0))
            tap.paste(eye, (TAP_PAD, TAP_PAD))
            save(tap, f"eyes_tap_{st}")
    MANIFEST["eyes"] = {"x": (band[0] - box[0]) * S, "y": (band[1] - box[1]) * S,
                        "w": ew * S, "h": eh * S, "glow_pad": epad}
    MANIFEST["eyes_tap_pad"] = TAP_PAD

    # Оскал в капюшоне (цель по шагам выполнена): пиксели пасти поверх базы
    mband = (38, 34, 59, 42)
    mw, mh = mband[2] - mband[0], mband[3] - mband[1]
    grin = render(eyes="none", mouth="grin").crop(mband)
    b0 = base.crop(mband)
    out = Image.new("RGBA", grin.size, (0, 0, 0, 0))
    g1, g0 = grin.load(), b0.load()
    for y in range(mh):
        for x in range(mw):
            if g1[x, y] != g0[x, y]:
                out.putpixel((x, y), g1[x, y])
    save(out.resize((mw * S, mh * S), Image.NEAREST), "wolf_grin")
    MANIFEST["grin"] = {"x": (mband[0] - box[0]) * S, "y": (mband[1] - box[1]) * S,
                        "w": mw * S, "h": mh * S}

    # Вой: пасть в капюшоне раскрывается «О» — строки лица в словаре HOOD_FACE
    # (17 столбцов, k нос/губа, m пасть, t/T клыки, g язык), кадры поверх базы.
    def rows17(*rows):
        return [r.center(17, ".") for r in rows]

    howl_mouths = {
        "s1": rows17("kkkkk", "mmtmmmtmm", "mTmmmmmTm", "mmmmmmm", "mmmmm"),
        "s2": rows17("kkkkkkk", "kmtmmmmmtmk", "mTmmmgmmmTm", "mmmgggmmm", "mtmmmtm", "mmmmm"),
        "s3": rows17("kkkkkkkkk", "kmtmmmmmmmtmk", "mTmmmmmmmmmTm", "mmmmmgggmmmmm", "mmmgggggmmm",
                     "mtmmmmmtm", "mmmmmmm"),
    }
    hband = (38, 34, 60, 46)
    hw_, hh_ = hband[2] - hband[0], hband[3] - hband[1]
    hbase = base.crop(hband)
    orig_face, orig_leg = list(wolf.HOOD_FACE), dict(wolf.FACE_LEG)
    wolf.FACE_LEG["g"] = wolf.TONGUE
    frames = {}
    try:
        for key, mrows in howl_mouths.items():
            face = list(orig_face)
            for i, r in enumerate(mrows):
                face[10 + i] = r
            wolf.HOOD_FACE[:] = face
            im = render(eyes="none").crop(hband)
            o = Image.new("RGBA", im.size, (0, 0, 0, 0))
            p1, p0 = im.load(), hbase.load()
            for yy in range(hh_):
                for xx in range(hw_):
                    if p1[xx, yy] != p0[xx, yy]:
                        o.putpixel((xx, yy), p1[xx, yy])
            frames[key] = o.resize((hw_ * S, hh_ * S), Image.NEAREST)
    finally:
        wolf.HOOD_FACE[:] = orig_face
        wolf.FACE_LEG.clear()
        wolf.FACE_LEG.update(orig_leg)
    # три разных кадра; последовательность (раскрылась — держит — закрылась) собирает
    # генератор ссылками на них. До и после анимации пасть скрыта самим рантаймом
    for i, key in enumerate(("s1", "s2", "s3")):
        save(frames[key], f"howlm_{i}")
    MANIFEST["howl_mouth"] = {"x": (hband[0] - box[0]) * S, "y": (hband[1] - box[1]) * S,
                              "w": hw_ * S, "h": hh_ * S, "frames": 3, "seq": [0, 1, 2, 2, 2, 2, 1, 0]}


# ── пиксельные иконки (белые, яркость в альфе) ──────────────────────────

class Pix:
    def __init__(self, w: int, h: int):
        self.w, self.h = w, h
        self.a = [[0] * w for _ in range(h)]

    def set(self, x: float, y: float, v: int = 255) -> None:
        xi, yi = int(math.floor(x)), int(math.floor(y))
        if 0 <= xi < self.w and 0 <= yi < self.h:
            self.a[yi][xi] = max(self.a[yi][xi], v)

    def clear(self, x: int, y: int) -> None:
        if 0 <= x < self.w and 0 <= y < self.h:
            self.a[y][x] = 0

    def disc(self, cx: float, cy: float, r: float, v: int = 255) -> None:
        for y in range(self.h):
            for x in range(self.w):
                if (x + 0.5 - cx) ** 2 + (y + 0.5 - cy) ** 2 <= r * r:
                    self.set(x, y, v)

    def ellipse(self, cx: float, cy: float, rx: float, ry: float, v: int = 255) -> None:
        for y in range(self.h):
            for x in range(self.w):
                if ((x + 0.5 - cx) / rx) ** 2 + ((y + 0.5 - cy) / ry) ** 2 <= 1:
                    self.set(x, y, v)

    def rows(self, rows, x0=0, y0=0, legend=None) -> None:
        legend = legend or {"#": 255, "+": 150, "-": 80}
        for j, row in enumerate(rows):
            for i, ch in enumerate(row):
                if ch in legend:
                    self.set(x0 + i, y0 + j, legend[ch])

    def image(self, scale: int) -> Image.Image:
        a = Image.new("L", (self.w, self.h), 0)
        for y in range(self.h):
            for x in range(self.w):
                a.putpixel((x, y), self.a[y][x])
        return white_alpha(a).resize((self.w * scale, self.h * scale), Image.NEAREST)


def cloud(p: Pix, ox: float = 0, oy: float = 0, v: int = 255) -> None:
    p.ellipse(6.5 + ox, 7.6 + oy, 5.0, 2.6, v)
    p.disc(4.6 + ox, 6.2 + oy, 2.3, v)
    p.disc(7.8 + ox, 5.2 + oy, 2.9, v)


def sun(p: Pix, cx=6.5, cy=6.5, r=2.4, ray=(4.2, 5.6), v=255) -> None:
    p.disc(cx, cy, r, v)
    for k in range(8):
        a = math.radians(k * 45)
        for d in ray:
            p.set(cx + math.cos(a) * d - 0.0, cy + math.sin(a) * d - 0.0, v)


def crescent(p: Pix, cx=6.5, cy=6.5, r=4.6, v=255) -> None:
    p.disc(cx, cy, r, v)
    for y in range(p.h):
        for x in range(p.w):
            if (x + 0.5 - (cx + 2.4)) ** 2 + (y + 0.5 - (cy - 1.6)) ** 2 <= (r - 0.4) ** 2:
                p.clear(x, y)


def drops(p: Pix, xs, y0: int, length: int, v=255) -> None:
    for x in xs:
        for k in range(length):
            p.set(x - k * 0.5, y0 + k, v)


def flakes(p: Pix, pts_, v=255) -> None:
    for x, y in pts_:
        p.set(x, y, v)
        p.set(x - 1, y, 120)
        p.set(x + 1, y, 120)
        p.set(x, y - 1, 120)
        p.set(x, y + 1, 120)


def make_weather() -> None:
    def icon(draw_fn) -> Image.Image:
        p = Pix(13, 13)
        draw_fn(p)
        return p.image(ICON_S)

    def cloud_top(p):
        cloud(p, 0, -2.2)

    defs = {
        "unknown": lambda p: p.rows([".....###.....", "....#...#....", "........#....", ".......#.....",
                                     "......#......", "......#......", ".............", "......#......"], 0, 2),
        "clear_day": lambda p: sun(p),
        "clear_night": lambda p: crescent(p),
        "cloudy": lambda p: (cloud(p, 0, 0.6, 255)),
        "partly_day": lambda p: (sun(p, 4.2, 4.2, 1.9, (3.4, 4.4), 170), cloud(p, 1.2, 1.6)),
        "partly_night": lambda p: (crescent(p, 4.6, 4.4, 3.4), cloud(p, 1.2, 1.8)),
        "fog": lambda p: p.rows(["#####.######.", ".............", ".############",
                                 ".............", "######.#####.", ".............", "..#########.."], 0, 3),
        "mist": lambda p: p.rows(["+++++.++++++.", ".............", ".++++++.+++++",
                                  ".............", "..+++++++++.."], 0, 4),
        "light_rain": lambda p: (cloud_top(p), drops(p, (5, 9), 9, 2)),
        "rain": lambda p: (cloud_top(p), drops(p, (4, 7, 10), 9, 3)),
        "heavy_rain": lambda p: (cloud_top(p), drops(p, (3, 5.5, 8, 10.5), 8, 5)),
        "light_snow": lambda p: (cloud_top(p), flakes(p, [(4, 10), (9, 11)])),
        "snow": lambda p: (cloud_top(p), flakes(p, [(3, 10), (6.5, 11.5), (10, 10)])),
        "heavy_snow": lambda p: (cloud_top(p), flakes(p, [(2.5, 9.5), (6.5, 9), (10.5, 9.5), (4.5, 12), (8.5, 12)])),
        "sleet": lambda p: (cloud_top(p), drops(p, (4,), 9, 3), flakes(p, [(9, 10.5)])),
        "thunder": lambda p: (cloud_top(p), p.rows(["..##.", ".##..", "####.", "..##.", ".##..", ".#..."], 5, 7)),
        "windy": lambda p: p.rows(["..........##.", "#########...#", "...........#.",
                                   ".#######.....", "........#....", "#######..#...", "........#...."], 0, 3),
    }
    for k, fn in defs.items():
        save(icon(fn), f"wx_{k}")
    # WEATHER.CONDITION → иконка: индекс в битмап-шрифте (день / ночь)
    day = ["unknown", "clear_day", "cloudy", "fog", "heavy_rain", "heavy_snow", "rain", "snow",
           "clear_day", "thunder", "sleet", "light_snow", "light_rain", "mist", "partly_day", "windy"]
    night = list(day)
    night[1] = night[8] = "clear_night"
    night[14] = "partly_night"
    MANIFEST["weather"] = {"day": day, "night": night, "size": 13 * ICON_S}


def make_moon() -> None:
    """Восемь фаз Луны — по MOON_PHASE_TYPE. Хати гонится за Луной.
    Сетка 13×13, как у значков погоды: в строке статуса все три значка — одного
    размера (39 px) и с одной точкой рисунка (3 px экрана)."""
    n, r = 13, 5.7
    c = n / 2
    craters = [(4.5, 4.3, 1.0), (8.1, 7.5, 1.1), (5.2, 8.3, 0.7), (7.8, 4.0, 0.6)]
    # освещённая доля по типам: x-граница терминатора в долях радиуса
    for t in range(8):
        p = Pix(n, n)
        for y in range(n):
            for x in range(n):
                dx, dy = x + 0.5 - c, y + 0.5 - c
                if dx * dx + dy * dy > r * r:
                    continue
                # полукруг по горизонтали: нормированная координата u в [-1,1]
                half = math.sqrt(max(r * r - dy * dy, 1e-6))
                u = dx / half
                # k: положение терминатора; растущая — свет справа
                k = [1.0, 0.5, 0.0, -0.5, -1.0, -0.5, 0.0, 0.5][t]
                waxing = t in (1, 2, 3)
                if t == 0:
                    lit = False
                elif t == 4:
                    lit = True
                elif waxing:
                    lit = u > k
                else:
                    lit = u < -k
                if lit:
                    v = 255
                    for (cx_, cy_, cr) in craters:
                        if (x + 0.5 - cx_) ** 2 + (y + 0.5 - cy_) ** 2 <= cr * cr:
                            v = 170
                    p.set(x, y, v)
                else:
                    p.set(x, y, 34)          # тёмная сторона едва видна
        save(p.image(ICON_S), f"moon_{t}")
    MANIFEST["moon"] = {"size": n * ICON_S}


def make_icons() -> None:
    battery = Pix(12, 7)
    battery.rows(["##########..", "#........#..", "#........###", "#........###",
                  "#........#..", "##########..", "............"])
    save(battery.image(ICON_S), "ic_battery")
    bolt = Pix(7, 9)
    bolt.rows(["...###.", "..###..", ".###...", "######.", "..###..", ".###...", ".##....", "##.....", "#......"])
    save(bolt.image(ICON_S), "ic_bolt")
    paw = Pix(11, 10)
    paw.rows(["..##...##..", ".####.####.", ".####.####.", "..##...##..", "##.......##",
              "##..###..##", "...#####...", "..#######..", "..#######..", "...##.##..."])
    save(paw.image(ICON_S), "ic_paw")
    # «скоро осадки»: капля у значка погоды. Цветная капля тонируется темой, тёмная
    # подложка на пиксель шире отделяет её от значка (чёрная, не тонируется).
    drop_rows = ["..#..", "..#..", ".###.", ".###.", "#####", "#####", ".###."]
    drop = Pix(7, 9)
    drop.rows(drop_rows, 1, 1)
    save(drop.image(ICON_S), "ic_drop")
    shade = Pix(7, 9)
    for dx in (0, 1, 2):
        for dy in (0, 1, 2):
            shade.rows(drop_rows, dx, dy)
    back = Image.new("RGBA", (7, 9), (0, 0, 0, 0))
    back.putalpha(shade.image(1).getchannel("A"))
    save(back.resize((7 * ICON_S, 9 * ICON_S), Image.NEAREST), "ic_drop_bg")
    MANIFEST["icon_s"] = ICON_S
    MANIFEST["drop"] = {"w": 7 * ICON_S, "h": 9 * ICON_S}


def make_fixtures() -> None:
    """Картинки, которые нужны только превью (tools/preview.py): подставные значки
    усложнений. В пакет часов они не попадают — лежат в tools/fixtures (в git, чтобы
    картинки README собирались на чистой копии)."""
    FIXTURES.mkdir(parents=True, exist_ok=True)
    heart = Pix(9, 8)                         # значок пульса Samsung Health — для превью
    heart.rows([".##...##.", "####.####", "#########", "#########", ".#######.", "..#####..", "...###...",
                "....#...."])
    write_if_changed(FIXTURES / "ic_heart.png", png_bytes(heart.image(3), optimize=True))


# ── кольца и фон ────────────────────────────────────────────────────────

def motion_assets() -> dict[str, Image.Image]:
    """Заранее рассчитанные маски для точечной сетки и секундной кометы."""
    # 13 интервалов в плитке. Швы совпадают с шагом сетки в 12 пикселей.
    grid = Image.new("L", (156, 156))
    for y in range(3, 156, 12):
        for x in range(3, 156, 12):
            grid.paste(255, (x, y, x + 2, y + 1))

    # Прозрачная область под хвостом приходится на центр поворота SecondHand.
    # Прямоугольник 100×219 вместо полного холста 438×438.
    k = 4
    sprite = Image.new("L", (100 * k, 219 * k))
    brush = ImageDraw.Draw(sprite)
    for j in range(361):
        a = math.radians(-25 * (1 - j / 360))
        x, y = (96 + 213 * math.sin(a)) * k, (219 - 213 * math.cos(a)) * k
        radius = (0.6 + j / 190) * k
        brush.ellipse((x - radius, y - radius, x + radius, y + radius), fill=round(255 * (j / 360) ** 1.6))
    brush.rounded_rectangle((94.5 * k, 4 * k, 97.5 * k, 23 * k), radius=k * 1.5, fill=255)
    return {"bg_dots": white_alpha(grid),
            "sec_sweep": white_alpha(sprite.resize((100, 219), Image.Resampling.LANCZOS))}


def make_rings() -> None:
    """Маленькие текстуры для сетки, секунд и подсветки. Риски рисует WFF."""
    for name, im in motion_assets().items():
        save(im, name)
    # Сканлайны (тонируются, по умолчанию очень тихо): каждая третья строка. Все
    # столбцы одинаковы, поэтому хватает колонки в 1 px — PartImage растянет её на ширину.
    scan = Image.new("L", (1, SIZE), 0)
    for y in range(0, SIZE, 3):
        scan.putpixel((0, y), 255)
    save(white_alpha(scan), "bg_scan")

    # Мягкий радиальный подсвет за волком (размытый — хранится вдвое меньше)
    w, h = 360, 230
    gl = Image.new("L", (w, h), 0)
    gp = gl.load()
    for y in range(h):
        for x in range(w):
            dx, dy = (x - w / 2) / (w / 2), (y - h * 0.62) / (h * 0.62)
            r = math.sqrt(dx * dx + dy * dy)
            gp[x, y] = int(255 * max(0.0, 1 - r) ** 2.2)
    # Мягкий ореол теперь используется только вокруг маленькой Луны.
    save(shrink(white_alpha(gl), 4, 4), "glow_radial")
    MANIFEST["glow_radial"] = {"w": w, "h": h}


def make_glitch() -> None:
    """Глитч-всплеск при подъёме запястья: полосы-сдвиги поверх времени.
    Концы полос — по сетке в 4 px, кадр хранится вчетверо уже и растягивается
    обратно: на вид тот же рваный край, а памяти вчетверо меньше."""
    import random
    rnd = random.Random(1337)
    w, h, frames, q = 340, 130, 6, 4
    imgs = []
    for f in range(frames):
        a = Image.new("L", (w, h), 0)
        d = ImageDraw.Draw(a)
        n = [7, 11, 6, 9, 4, 2][f]
        for _ in range(n):
            y = rnd.randrange(0, h - 4)
            bh = rnd.choice([2, 2, 3, 4, 6])
            x0 = rnd.randrange(0, w // 2) // q * q
            x1 = min(w, x0 + rnd.randrange(40, w)) // q * q + q - 1
            d.rectangle([x0, y, x1, y + bh], fill=rnd.choice([90, 140, 200, 255]))
        imgs.append(white_alpha(a.resize((w // q, h), Image.NEAREST)))
    imgs, box = trim_frames(imgs)
    for f, im in enumerate(imgs):
        save(im, f"glitch_{f}")
    # x/y/w/h — где лежит обрезанный кадр внутри исходного w×h (в пикселях экрана)
    MANIFEST["glitch"] = {"full_w": w, "full_h": h, "frames": frames,
                          "x": box[0] * q, "y": box[1], "w": (box[2] - box[0]) * q, "h": box[3] - box[1]}


def _wrapped(d: ImageDraw.ImageDraw, k: int, w: int, h: int, fn) -> None:
    """Рисует фигуру девять раз со сдвигом на размер плитки: текстура
    бесшовно повторяется и по вертикали, и по горизонтали."""
    for ox in (-w, 0, w):
        for oy in (-h, 0, h):
            fn(d, ox * k, oy * k)


def star_tiles(points):
    """Группируем близкие звёзды с минимальной площадью пустого фона."""
    def bounds(block):
        return (min(x - c for x, y, v, c in block), min(y - c for x, y, v, c in block),
                max(x + c for x, y, v, c in block) + 1, max(y + c for x, y, v, c in block) + 1)

    def area(block):
        x, y, right, bottom = bounds(block)
        return (right - x) * (bottom - y)

    blocks = [[p] for p in points]
    while len(blocks) > 15:
        costs = [area(b) for b in blocks]
        _, i, j = min((area(a + b) - costs[i] - costs[j], i, j)
                      for i, a in enumerate(blocks) for j, b in enumerate(blocks) if i < j)
        blocks[i].extend(blocks.pop(j))
    for block in blocks:
        x0, y0, x1, y1 = bounds(block)
        mask = Image.new("L", (x1 - x0, y1 - y0))
        for x, y, v, cross in block:
            x, y = x - x0, y - y0
            mask.putpixel((x, y), v)
            if cross:
                for dx, dy in ((0, 1), (0, -1), (1, 0), (-1, 0)):
                    mask.putpixel((x + dx, y + dy), v // 3)
        yield x0, y0, white_alpha(mask)


def make_fx() -> None:
    """Живая погода и эффекты: бесшовные плитки, которые прокручивает рантайм."""
    import random
    rnd = random.Random(2077)
    k = 3
    W, H = SIZE, SIZE // 2                       # плитка 438×219: дождь, снег, туман, ветер

    def tile(draw_fn, n, blur=0.0, name="", sx=1, sy=1):
        a = Image.new("L", (W * k, H * k), 0)
        d = ImageDraw.Draw(a)
        for _ in range(n):
            draw_fn(d)
        a = a.resize((W, H), Image.LANCZOS)
        if blur:
            a = a.filter(ImageFilter.GaussianBlur(blur))
        # мягкое и вытянутое хранится меньше, PartImage растянет его сам: туман и хлопья
        # снега — вдвое по обеим осям, горизонтальные штрихи ветра — вчетверо по ширине.
        # Дождь — тонкие косые штрихи в 1 px — остаётся пиксель в пиксель
        save(shrink(white_alpha(a), sx, sy), name)

    def rain(d):
        x, y, ln = rnd.uniform(0, W), rnd.uniform(0, H), rnd.uniform(12, 26)
        v = rnd.choice([80, 120, 170, 230])
        _wrapped(d, k, W, H, lambda dd, ox, oy: dd.line(
            [(x * k + ox, y * k + oy), ((x - ln * 0.12) * k + ox, (y + ln) * k + oy)], fill=v, width=k))

    def snow(d):
        x, y, r = rnd.uniform(0, W), rnd.uniform(0, H), rnd.choice([1.0, 1.3, 1.6, 2.2])
        v = rnd.choice([120, 170, 220, 255])
        _wrapped(d, k, W, H, lambda dd, ox, oy: dd.ellipse(
            ((x - r) * k + ox, (y - r) * k + oy, (x + r) * k + ox, (y + r) * k + oy), fill=v))

    def fog(d):
        x, y = rnd.uniform(0, W), rnd.uniform(30, H - 30)
        w_, h_ = rnd.uniform(90, 220), rnd.uniform(10, 26)
        v = rnd.choice([60, 90, 120])
        _wrapped(d, k, W, H, lambda dd, ox, oy: dd.ellipse(
            ((x - w_ / 2) * k + ox, (y - h_ / 2) * k + oy, (x + w_ / 2) * k + ox, (y + h_ / 2) * k + oy),
            fill=v))

    def wind(d):
        x, y, ln = rnd.uniform(0, W), rnd.uniform(10, H - 10), rnd.uniform(30, 100)
        v = rnd.choice([70, 110, 160])
        _wrapped(d, k, W, H, lambda dd, ox, oy: dd.line(
            [(x * k + ox, y * k + oy), ((x + ln) * k + ox, y * k + oy)], fill=v, width=k))

    tile(rain, 44, name="fx_rain")
    tile(snow, 58, name="fx_snow", sx=2, sy=2)
    tile(fog, 16, blur=7, name="fx_fog", sx=2, sy=2)
    tile(wind, 20, name="fx_wind", sx=4)

    # Две группы мерцают по очереди. Сохраняем исходные координаты и яркости.
    stars: dict[str, list] = {}
    for name in ("a", "b"):
        pts = []
        for _ in range(42):
            while True:
                x, y = rnd.randrange(8, SIZE - 8), rnd.randrange(8, SIZE - 8)
                if (x - C) ** 2 + (y - C) ** 2 < (C - 14) ** 2:
                    break
            v = rnd.choice([110, 160, 220, 255])
            pts.append([x, y, v, 1 if v >= 220 else 0])           # яркие (≥220) — крестиком
        stars[name] = []
        for i, (x, y, im) in enumerate(star_tiles(pts)):
            if im.size in ((1, 1), (3, 3)):
                resource = "star_dot" if im.width == 1 else "star_cross"
                alpha = im.getchannel("A").getextrema()[1]
            else:
                resource = f"sky_{name}_{i:02d}"
                save(im, resource)
                alpha = 255
            stars[name].append([x, y, im.width, im.height, resource, alpha])
    dot = Pix(1, 1)
    dot.set(0, 0, 255)
    save(dot.image(1), "star_dot")
    cross = Pix(3, 3)
    cross.rows([".+.", "+#+", ".+."], legend={"#": 255, "+": 85})
    save(cross.image(1), "star_cross")
    MANIFEST["stars"] = stars

    # неоновое свечение за цифрами (размытое — хранится вдвое меньше)
    w, h = 400, 160
    gl = Image.new("L", (w, h), 0)
    gp = gl.load()
    for y in range(h):
        for x in range(w):
            dx, dy = (x - w / 2) / (w / 2), (y - h / 2) / (h / 2)
            gp[x, y] = int(255 * max(0.0, 1 - math.sqrt(dx * dx + dy * dy)) ** 1.8)
    save(shrink(white_alpha(gl), 4, 4), "glow_wide")
    MANIFEST["glow_wide"] = {"w": w, "h": h}

    # сканлайны внутри цифр: чёрные полосы по 2 строки через 4 (не тонируются).
    # Столбцы одинаковы — колонка в 1 px, PartImage растянет её на ширину.
    th = TIME_BOX_H
    sc = Image.new("RGBA", (1, th), (0, 0, 0, 0))
    for y in range(0, th, 4):
        for yy in (y, y + 1):
            sc.putpixel((0, yy), (0, 0, 0, 255))
    save(sc, "time_scan")
    # AOD: обратные полосы — белые 2 строки из 4 (красятся темой). Цифры AOD рисуются
    # маской по ним: светится вдвое меньше пикселей, на вид — те же сканлайны ЭЛТ
    aod = Image.new("RGBA", (1, th), (0, 0, 0, 0))
    for y in range(0, th, 4):
        for yy in (y + 2, y + 3):
            if yy < th:
                aod.putpixel((0, yy), (255, 255, 255, 255))
    save(aod, "aod_scan")

    # вой: звуковые дуги поднимаются от капюшона. Кадры режутся по общей рамке дуг:
    # снаружи от неё всё прозрачно. Дуги мягкие и живут две трети секунды — кадры
    # хранятся вдвое меньше по обеим осям
    fw, fh, frames = 220, 124, 8
    imgs = []
    for f in range(frames):
        a = Image.new("L", (fw * k, fh * k), 0)
        d = ImageDraw.Draw(a)
        for j in range(3):
            r = 18 + f * 13 - j * 24
            if r <= 6:
                continue
            v = int(255 * max(0.0, 1 - f / frames) * (1 - j * 0.25))
            cx, cy = fw / 2, fh - 2
            d.arc(((cx - r) * k, (cy - r) * k, (cx + r) * k, (cy + r) * k), 220, 320, fill=v, width=3 * k)
        imgs.append(white_alpha(a.resize((fw, fh), Image.LANCZOS)))
    _, box = trim_frames(imgs)
    box = (box[0] // 2 * 2, box[1] // 2 * 2, box[2] + box[2] % 2, box[3] + box[3] % 2)   # чётная рамка
    for f, im in enumerate(imgs):
        save(half(im.crop(box)), f"howl_{f}")
    MANIFEST["howl"] = {"full_w": fw, "full_h": fh, "frames": frames,
                        "x": box[0], "y": box[1], "w": box[2] - box[0], "h": box[3] - box[1]}


def make_roller() -> None:
    """Ленты цифр 0–9 для «роллера»: каждая цифра — окно, лента едет к новой
    цифре. Посадка как у TimeText в рамке 100 px (строка Tektur 1.3em по центру),
    сканлайны — как у неона. core красится темой, hi — белый верх (без тонировки)."""
    size, cell_h, k = TIME_SIZE, TIME_BOX_H, 3
    font = ImageFont.truetype(str(FONT / "tektur_narrow_black.ttf"), size * k)
    adv = max(font.getlength(str(d)) for d in range(10)) / k
    cell_w = int(math.ceil(adv)) + 4
    colon_w = int(math.ceil(font.getlength(":") / k)) + 2
    base = (cell_h - 1.3 * size) / 2 + size          # базовая линия, как у рантайма

    def strip(chars, w):
        a = Image.new("L", (w * k, cell_h * len(chars) * k), 0)
        d = ImageDraw.Draw(a)
        for i, ch in enumerate(chars):
            d.text((w * k / 2, (i * cell_h + base) * k), ch, font=font, fill=255, anchor="ms")
        return a.resize((w, cell_h * len(chars)), Image.LANCZOS)

    def styled(alpha_img, hi):
        a = alpha_img.load()
        w, h = alpha_img.size
        for y in range(h):
            yc = y % cell_h
            scan = 0.76 if (y % 4) in (0, 1) else 1.0
            g = 1.0
            if hi:                                     # блик, как у неона: верхняя пятая часть, сходит к 60 % высоты
                t = yc / cell_h
                g = 1.0 if t <= 0.2 else max(0.0, 1 - (t - 0.2) / 0.4)
            for x in range(w):
                a[x, y] = int(a[x, y] * scan * g)
        return white_alpha(alpha_img)

    digits = [str(d) for d in range(10)]
    save(styled(strip(digits, cell_w), False), "roll_core")
    # У блика оставляем все строки ЭЛТ. Контур задаёт полноразмерный roll_core.
    save(shrink(styled(strip(digits, cell_w), True), 2), "roll_hi")
    save(styled(strip([":"], colon_w), False), "roll_colon")
    save(styled(strip([":"], colon_w), True), "roll_colon_hi")
    MANIFEST["roller"] = {"cell_w": cell_w, "cell_h": cell_h, "colon_w": colon_w}
    MANIFEST["time"] = {"size": TIME_SIZE, "box_h": TIME_BOX_H}


def main() -> int:
    utf8_stdio()
    old = json.loads(MANIFEST_FILE.read_text(encoding="utf-8")) if MANIFEST_FILE.is_file() else {}
    have_wolf = NOCTURNE is not None and (NOCTURNE / "art" / "wolf.py").is_file()
    if not have_wolf:
        keep_wolf(old)              # до первой записи: нечего оставлять — выходим, ничего не тронув
    make_fonts()
    make_roller()
    if have_wolf:
        make_wolf()
    else:
        MANIFEST.update({k: old[k] for k in WOLF_KEYS})     # на том же месте, что и при генерации
    make_weather()
    make_moon()
    make_icons()
    for name, layer in (dict(shadowcoat_layers()) | pose_layers()).items():
        save(layer, f"shadowcoat_{name}")
    make_fixtures()
    make_rings()
    make_glitch()
    make_fx()
    MANIFEST["files"] = sorted(p.relative_to(RES).as_posix() for p in WRITTEN)
    # LF и перевод строки в конце: файл одинаков на Windows и в CI
    write_if_changed(MANIFEST_FILE, (json.dumps(MANIFEST, indent=2, ensure_ascii=False) + "\n").encode("utf-8"))
    # чистая регенерация: ассеты, которые генератор больше не пишет, не должны оставаться
    # в пакете. Файлы пишутся, только если изменились (см. fsio.py), поэтому лишнее
    # убирается здесь, а не стиранием всего перед началом. Удаляется только то, что
    # записал прошлый запуск (список «files»): preview.png, иконки пресетов
    # (tools/preview.py) и чужие файлы остаются.
    for rel in old.get("files", []):
        p = RES / rel
        if p not in WRITTEN and p.parent in (DRAW, FONT) and p.is_file():
            p.unlink()
            print("лишний файл удалён:", rel)
    print("assets ->", DRAW)
    return 0


if __name__ == "__main__":
    sys.exit(main())
