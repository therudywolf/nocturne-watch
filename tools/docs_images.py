# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
# Required Notice: Copyright (c) 2026 Rudy Wolf (https://github.com/therudywolf)
# Required Notice: Original project: https://github.com/therudywolf/nocturne-watch
"""Картинки для README и docs (docs/img/*.png) — тем же мини-рендерером, что preview.py.

    python -X utf8 tools/docs_images.py

preview, aod, tap-zones — 438×438; gallery — темы, погода и состояния волка; themes —
все палитры; modes — виды цифр, кольцо «Погоня», затмение, прогноз осадков, ночь, AOD;
flavors — пресеты. Данные — подставные (preview.BASE_SOURCES и COMPLICATIONS), личного
ничего. Подписи — по-английски: картинки общие для README на обоих языках.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

import preview
from fsio import png_bytes, utf8_stdio, write_if_changed

ROOT = Path(__file__).resolve().parent.parent
RES = ROOT / "watchface" / "src" / "main" / "res"
XML = RES / "raw" / "watchface.xml"
DOCS = ROOT / "docs" / "img"
WIDTH = 1280        # ширина листов: как у остальных картинок в документации
MAX_KB = 350        # потолок размера одного файла
LABEL_FONT = RES / "font" / "tektur_semibold.ttf"
BG = (14, 13, 18)


def render(*sets, ambient=False, state="default", weather=None, night=False, taps=False,
           no_event=False, src=()) -> Image.Image:
    args = argparse.Namespace(ambient=ambient, state=state, weather=weather, night=night, taps=taps,
                              theme=None, eyes=None, bg=None, set=list(sets), src=list(src), lang="en")
    saved = dict(preview.COMPLICATIONS)
    if no_event:
        preview.COMPLICATIONS["5"] = {"type": "EMPTY"}
    try:
        return preview.Renderer(XML, args).render()
    finally:
        preview.COMPLICATIONS.clear()
        preview.COMPLICATIONS.update(saved)


def sheet(cells: list[tuple[str, Image.Image]], cols: int, label_h: int = 26, width: int = WIDTH) -> Image.Image:
    cell = width // cols
    x0 = (width - cols * cell) // 2
    rows = (len(cells) + cols - 1) // cols
    out = Image.new("RGB", (width, rows * (cell + label_h)), BG)
    font = ImageFont.truetype(str(LABEL_FONT), 17 if cell >= 240 else 15)
    d = ImageDraw.Draw(out)
    for i, (label, im) in enumerate(cells):
        x, y = x0 + (i % cols) * cell, (i // cols) * (cell + label_h)
        d.text((x + 8, y + label_h // 2), label, font=font, fill=(235, 232, 240), anchor="lm")
        out.paste(im.convert("RGB").resize((cell, cell), Image.LANCZOS), (x, y + label_h))
    return out


def save(im: Image.Image, name: str) -> None:
    """Пишет PNG не больше MAX_KB: полноцветный, а если он тяжелее — с палитрой и дизерингом."""
    rgb = im.convert("RGB")
    data = png_bytes(rgb, optimize=True)
    note = ""
    for colors in (256, 128, 64):
        if len(data) <= MAX_KB * 1024:
            break
        pal = rgb.quantize(colors=colors, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.FLOYDSTEINBERG)
        data = png_bytes(pal, optimize=True)
        note = f", палитра {colors}"
    if len(data) > MAX_KB * 1024:
        raise SystemExit(f"{name}: {len(data) // 1024} КБ даже с палитрой 64 — раздели лист")
    # только если изменилось: картинки лежат в git, лишняя перезапись — лишний дифф
    changed = write_if_changed(DOCS / name, data)
    print(f"{name}: {rgb.width}x{rgb.height}, {len(data) // 1024} КБ{note}" + ("" if changed else " (без изменений)"))


def english(root) -> dict[str, str]:
    """Английские названия из values/strings.xml: подписи совпадают с тем, что в настройках."""
    import re
    return dict(re.findall(r'<string name="([^"]+)">([^<]*)</string>',
                           (RES / "values" / "strings.xml").read_text("utf-8")))


def main() -> int:
    utf8_stdio()
    DOCS.mkdir(parents=True, exist_ok=True)
    root = preview.ET.parse(XML).getroot()
    uc = root.find("UserConfigurations")
    name = english(root)

    hero = [
        ("Nocturne · Shadowcoat", render()),
        ("live mode: neon rain", render("live=TRUE", weather=6)),
        ("Coast · two-tone", render("theme=cobalt", "digits=duo", "glitch=FALSE", "gauge=alerts", "bg=clean")),
        ("always-on", render(ambient=True)),
    ]
    save(sheet(hero, 4), "hero.png")
    save(render(), "preview.png")
    save(render(ambient=True), "aod.png")
    save(render(taps=True), "tap-zones.png")

    gallery = [
        ("Cyberpunk", render()),
        ("Synthwave", render("theme=synth", "eyes=violet")),
        ("Ice · Hati", render("theme=ice", "eyes=neon", "pose=walk", "secs=chase")),
        ("Edgerunner", render("theme=edge", "eyes=pink")),
        ("snow: a still frame and a snow cap", render("pose=hood", weather=7)),
        ("live effects: neon rain", render("live=TRUE", weather=6)),
        ("clear night: resting", render("theme=moon", "pose=auto", weather=1, night=True)),
        ("Plum · Horizon", render("theme=plum", "digits=horizon", "strip=classic", "panel=FALSE")),
        ("charging", render("pose=auto", state="charging")),
        ("battery 12 %: decorations go dark", render(state="low")),
        ("step goal reached", render("pose=auto", state="goal")),
        ("always-on: every other row lit", render(ambient=True)),
    ]
    save(sheet(gallery, 4), "gallery.png")

    themes = [(name.get(f"theme_{o.get('id')}", o.get("id")), render(f"theme={o.get('id')}"))
              for o in uc.find("ColorConfiguration[@id='theme']")]
    save(sheet(themes, 6, label_h=24), "themes.png")

    modes = [
        ("digits: roller", render("digits=roller")),
        ("digits: CRT (frugal)", render("digits=crt")),
        ("digits: theme colour", render("digits=solid", "theme=teal", "eyes=neon")),
        ("digits: classic", render("digits=plain", "theme=mono", "eyes=ghost", "bg=clean")),
        ("chase: Hati hunts the Moon", render("secs=chase", "theme=ice", "eyes=neon", "bg=scan")),
        ("eclipse: Hati caught the Moon", render("secs=chase", src=("HOUR_0_23=1", "HOUR_1_12=1", "MINUTE=5"))),
        ("smells rain: snow in 2 h", render(no_event=True, src=("WEATHER.HOURS.2.CONDITION=7",
                                                                 "WEATHER.HOURS.2.CONDITION_NAME=Snow"))),
        ("night: veil, brighter eyes", render(night=True)),
        ("seconds: ticks", render("secs=ticks", "theme=amber", "eyes=ember")),
        ("seconds: radar", render("secs=scanner", "theme=matrix", "eyes=toxic")),
        ("always-on: dimmer", render("aod=dim", ambient=True)),
        ("always-on: time only", render("aod=time", ambient=True)),
    ]
    save(sheet(modes, 4), "modes.png")

    flv = []
    for f in uc.find("Flavors"):
        sets = [f"{c.get('id')}={c.get('optionId')}" for c in f.findall("Configuration")]
        flv.append((name.get(f"flavor_{f.get('id')}", f.get("id")), render(*sets)))
    save(sheet(flv, 5, label_h=24), "flavors.png")
    print("docs ->", DOCS)
    return 0


if __name__ == "__main__":
    sys.exit(main())
