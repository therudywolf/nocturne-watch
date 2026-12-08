# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
# Required Notice: Copyright (c) 2026 Rudy Wolf (https://github.com/therudywolf)
"""Ресурсы NOCTURNE // PUSH: иконка и шрифт — из того же, из чего циферблат.

* Иконка — Ноктюрн с циферблата, не перерисованный: капюшон, кромка,
  свечение и глаза из готовых слоёв (watchface/src/main/res/drawable, их строит
  tools/make_assets.py), сложенные так же, как в watchface.xml, в теме
  «Киберпанк» с глазами «Кровь».
* Шрифт — статический срез Tektur (OFL, tools/fonts/Tektur-VF.ttf) только
  с латиницей, кириллицей и знаками: экран приложения — в стиле циферблата.

    python -X utf8 pusher/make_res.py

Положение и размеры слоёв считаются из tools/assets.json по формулам tools/gen_watchface.py
(C, WX, EX, EY, glow_pad, eyes_tap_pad). Отличия от циферблата два: волк стоит на 3 px выше
(WY без сдвига под край экрана, иначе низ морды срежет вырезка) и свечение кромки чуть ярче. Файлы пишутся через fsio.write_if_changed,
поэтому неизменившиеся не получают новую дату.
"""
import io
import json
import sys
from pathlib import Path

from fontTools import subset
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer
from PIL import Image, ImageChops, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import fsio  # noqa: E402
DRAWABLE = ROOT / "watchface/src/main/res/drawable"
RES = Path(__file__).resolve().parent / "src/main/res"

CHROME = (0xFF, 0x3D, 0x5E)   # theme.0 «Киберпанк»
PANEL = (0x30, 0x10, 0x1E)    # theme.4
EYES = (0xFF, 0x2A, 0x3A)     # eyes «Кровь»

# раскладка — из tools/assets.json, формулы те же, что в tools/gen_watchface.py
A = json.loads((ROOT / "tools" / "assets.json").read_text(encoding="utf-8"))
SIZE = A["size"]                       # холст циферблата, 438
C = SIZE // 2
WOLF, EYE = A["wolf"], A["eyes"]
WX, WY = C - WOLF["w"] // 2, SIZE - WOLF["h"]
EX, EY = WX + EYE["x"], WY + EYE["y"]
GP, EGP, TP = WOLF["glow_pad"], EYE["glow_pad"], A["eyes_tap_pad"]

# слои как в watchface.xml: имя, x, y, ширина, высота, оттенок, alpha (холст SIZE×SIZE).
# Размер — из раскладки: файлы свечений могут быть меньше (их растягивает рантайм).
LAYERS = [
    ("wolf_rim_glow", WX - GP, WY - GP, WOLF["w"] + 2 * GP, WOLF["h"] + 2 * GP, CHROME, 140),
    ("wolf_hood", WX, WY, WOLF["w"], WOLF["h"], None, 255),
    ("wolf_rim", WX, WY, WOLF["w"], WOLF["h"], CHROME, 235),
    ("eyes_open_glow", EX - EGP, EY - EGP, EYE["w"] + 2 * EGP, EYE["h"] + 2 * EGP, EYES, 210),
    ("eyes_tap_open", EX - TP, EY - TP, EYE["w"] + 2 * TP, EYE["h"] + 2 * TP, EYES, 255),
]
S = 192                                # сторона вырезки и иконки xxxhdpi
CROP = (WX - (S - WOLF["w"]) // 2, SIZE - S, WX - (S - WOLF["w"]) // 2 + S, SIZE)   # S×S вокруг морды, пиксель в пиксель


def layer(name, size, tint, alpha):
    im = Image.open(DRAWABLE / f"{name}.png").convert("RGBA")
    if im.size != size:  # пиксель-арт — без сглаживания, свечения — мягко
        im = im.resize(size, Image.LANCZOS if "glow" in name else Image.NEAREST)
    if tint is not None:  # белое с яркостью в альфе — tintColor даёт ровно цвет
        a = im.getchannel("A")
        im = Image.new("RGBA", im.size, tint + (255,))
        im.putalpha(a)
    if alpha < 255:
        im.putalpha(im.getchannel("A").point(lambda v: v * alpha // 255))
    return im


def icon(size):
    canvas = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    for name, x, y, w, h, tint, alpha in LAYERS:
        canvas.alpha_composite(layer(name, (w, h), tint, alpha), (x, y))
    wolf = canvas.crop(CROP)

    s = S
    im = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    ImageDraw.Draw(im).ellipse((0, 0, s - 1, s - 1), fill=PANEL + (255,))
    im.alpha_composite(wolf, (0, 8))
    ImageDraw.Draw(im).ellipse((3, 3, s - 4, s - 4), outline=CHROME + (255,), width=4)
    mask = Image.new("L", (s, s), 0)
    ImageDraw.Draw(mask).ellipse((0, 0, s - 1, s - 1), fill=255)
    im.putalpha(ImageChops.multiply(im.getchannel("A"), mask))
    if size != s:
        im = im.resize((size, size), Image.NEAREST if s % size == 0 else Image.LANCZOS)
    return im


def font():
    vf = TTFont(ROOT / "tools/fonts/Tektur-VF.ttf")
    inst = instancer.instantiateVariableFont(vf, {"wght": 700, "wdth": 87.5}, updateFontNames=False)
    opts = subset.Options()
    opts.layout_features = ["*"]
    opts.name_IDs = ["*"]
    sub = subset.Subsetter(opts)
    text = "".join(map(chr, range(0x20, 0x7F))) + "".join(map(chr, range(0x400, 0x460))) + "«»—–…·→№"
    sub.populate(text=text)
    sub.subset(inst)
    out = RES / "font" / "tektur.ttf"
    inst.recalcTimestamp = False  # без даты сборки в head: тот же шрифт — тот же файл
    buf = io.BytesIO()
    inst.save(buf)
    fsio.write_if_changed(out, buf.getvalue())
    return out


def main():
    fsio.utf8_stdio()
    for density, size in (("xxxhdpi", 192), ("xxhdpi", 144), ("xhdpi", 96), ("hdpi", 72), ("mdpi", 48)):
        out = RES / f"mipmap-{density}" / "ic_launcher.png"
        changed = fsio.write_if_changed(out, fsio.png_bytes(icon(size), optimize=True))
        print(out.relative_to(ROOT), "записан" if changed else "без изменений")
    print(font().relative_to(ROOT))   # write_if_changed внутри font()


if __name__ == "__main__":
    main()
