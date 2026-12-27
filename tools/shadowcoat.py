# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
# Required Notice: Copyright (c) 2026 Rudy Wolf (https://github.com/therudywolf)
# Required Notice: Original project: https://github.com/therudywolf/nocturne-watch
"""CYBER - сидящий волк. python tools/shadowcoat.py [--check]

layers() возвращает совмещённые слои. Для часов packed_layers() обрезает
прозрачные поля масок глаз и пасти. Координаты хранятся в assets.json.
"""
from __future__ import annotations

import argparse
from pathlib import Path

from PIL import Image, ImageChops

from fsio import png_bytes, write_if_changed

DRAWABLE = Path(__file__).resolve().parents[1] / "watchface/src/main/res/drawable"
SIZE = (84, 144)
RECTS = {"eyes": [16, 20, 52, 26], "mouth": [34, 44, 16, 18]}
GRID = (42, 72)
COAT = {
    "k": "090a12", "z": "171825", "d": "272938", "m": "3c4056",
    "g": "545d78", "s": "737f9c", "l": "99acc9", "w": "c1d5e9",
    "r": "a61932", "R": "ff303f",
}

# Левая половина до оси симметрии. Точка оставляет пиксель как есть.
HALF = """
.....................
.....................
..............R......
.............Rsg.....
.............Rmmg....
............Rgmzdg...
............Rgmkkmg..
............Rmdkkgmzg
............sgdkksslg
...........Rgmgglgggm
..........RRsggsgmmdm
..........gsgmmmmdkdm
.........Rgmmdzzksmdm
........Rrmdkkkzkkkdm
........Rmgskkkkkkkgm
.......Rggllgkkkkkkgm
.......Rsssgmmdkkdgsg
......Rggmdkkmmmgdgls
......rm.zmgkzsgkkgss
........Rkmdmzkzzgslg
.......Rrggddgmkdglls
.......Rmmggmkkzksgkk
......Rzgslmgzkzmglkk
......Rsggmzkdmzzmgsl
.......mkzmskkgmkkzmg
......sgmgsgdkmgdkkzk
.....lsmglmkdmslgkzkz
.....gmzsmkzmslsgkzmd
.....m.mgkzdglsgkzdgm
......lgkzmsglmkzdmsg
......smkmgsgkzzmgsgl
......gzdgmgkzdmggssl
......m.mmkkkzmgsslll
.......sgkdmkzzmgsgll
.......gmzgsmdkzmsgll
.......m.zmgsgdkzmgsl
........Rkzmslgmkzmsg
........Rdkdmsgsmkzdm
.......Rrdkzmgllgmkkk
.......Rmdzzkmsgslmgm
......Rrmzzdmkmgllssl
......Rmdzdmggkzmgllw
.....Rrmdzmglgmkkzmsl
.....Rmdzzdmsgsgdkzmg
....Rrmdmmmdmgsgmdkkz
....Rmdgsslgkmgsgmdkk
....Rzgsllssgkmgsgmdk
...Rrmsggmslgkzmgsgmk
...Rzgsmmdmggmkdmsgmk
....sgmzzzzmgdkdmgsgk
....sgdzkkkzmdkzmgsgk
....mgmzkkkzzkkzmgsgk
.....ggmzzkkkzkzmgsgk
.....dmsgmdkkkzdmgsgk
......dmgmdkkkzdmgsgk
......kzmgdkkkzdmgsgk
......kzmdzkkkzdmgsgk
......kzdzzkkkkdmmgmk
......kkzzkkkkkssllsk
.......kkkkkkklgslgsk
........kkkkkkskgkgsk
.........kkkkkkkkkkkk
...........kkkkkkkkkk
""".split()

# Хвост огибает лапы спереди. Пряди идут от правого бедра к левому.
TAIL = """
.....sl............................gs.....
....glsg..........................gllg....
...gllsgm........................mslssg...
...slgmmsg......................gssgmms...
..glsmgllsg....................gsllsgmgg..
..ssmgssmgsll................llsggsgmdmg..
..gsmgmmmgssllssgg.......ggssslssgmmddmg..
..gmmddmgmmgggssllllllllllssgggmddmgmzmg..
...mmdzdmgssggmmgggggggssggmmddmmggmdzm...
....mdzzdmmgsssgggggggggmmdmggssgmmdzd....
.....mddzdmmmggsssllsssggsssgggmmddzm.....
.......mdzzdmmmmmgggggggggmmmmdzzzm.......
.........mddzzzzddmmmmmmddzzzzdd..........
.............dzzzzddddddzz..zz............
""".split()

# Левый глаз, начало в (13, 13). Белый цвет, полутон только в альфе.
LIDS = {
    "eyes":  (".##...", "..###.", "...+#."),
    "blink": ("......", ".##+..", "...##."),
    "sleep": ("......", "+...+.", ".###.."),
}
WHITE = {"#": "ffffffff", "+": "ffffff9c"}

HOWL = (
    "lgkkgl",
    "skkkks",
    "gkkkkg",
    "gkkkkg",
    "gkrrkg",
    "msRRsm",
    ".mssm.",
)


def stamp(canvas: Image.Image, rows, x: int, y: int, palette, *, mirror=False) -> None:
    colors = {key: tuple(bytes.fromhex(value)) for key, value in palette.items()}
    for j, row in enumerate(rows, y):
        for i, key in enumerate(row, x):
            if key == ".":
                continue
            color = colors[key]
            canvas.putpixel((i, j), color)
            if mirror:
                canvas.putpixel((GRID[0] - 1 - i, j), color)


def layers() -> dict[str, Image.Image]:
    if any(len(row) != 21 for row in HALF) or any(len(row) != 42 for row in TAIL):
        raise ValueError("Invalid shadowcoat row width")
    body = Image.new("RGBA", GRID)
    stamp(body, HALF, 0, 0, COAT, mirror=True)
    stamp(body, TAIL, 0, 56, COAT)
    result = {"body": body}
    for name, rows in LIDS.items():
        mask = Image.new("RGBA", GRID)
        stamp(mask, rows, 13, 13, WHITE, mirror=True)
        result[name] = mask
    mouth = Image.new("RGBA", GRID)
    stamp(mouth, HOWL, 18, 23, COAT)
    result["howl"] = mouth
    if body.getbbox() != (2, 2, 40, 70):
        raise ValueError("Expected 4 px of padding on all sides")
    silhouette = body.getchannel("A")
    for name, layer in result.items():
        if ImageChops.subtract(layer.getchannel("A"), silhouette).getbbox():
            raise ValueError(f"{name} outside the silhouette")
    return {name: im.resize(SIZE, Image.Resampling.NEAREST) for name, im in result.items()}


def chest_frame(body):
    """Верхняя точка вдоха. Смещаем пряди на один шаг сетки, без растяжения спрайта."""
    square = body.crop((20, 60, 64, 104))
    overlay = Image.new("RGBA", square.size)
    for y in range(2, 42, 2):
        half = min(18, 8 + y // 2, 28 - y // 2)
        for x in range(22 - half, 22 + half, 2):
            edge = min(x - 22 + half + 2, 22 + half - x, y, 44 - y)
            shade = square.getpixel((x, y + 2))
            if not shade[3] or shade == square.getpixel((x, y)):
                continue
            rgb = tuple(min(255, int(c * 1.08)) for c in shade[:3])
            overlay.paste(rgb + (min(255, edge * 32),), (x, y, x + 2, y + 2))
    return overlay


def packed_layers():
    for name, image in layers().items():
        if name == "body":
            yield "chest", chest_frame(image)
        if name != "body":
            x, y, w, h = RECTS["mouth" if name == "howl" else "eyes"]
            box = (x, y, x + w, y + h)
            left, top, right, bottom = image.getbbox()
            if not (x <= left < right <= x + w and y <= top < bottom <= y + h):
                raise ValueError(f"{name} outside {box}")
            image = image.crop(box)
        yield name, image


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Compare PNGs without writing")
    args = parser.parse_args()
    stale = False
    for name, image in packed_layers():
        path = DRAWABLE / f"shadowcoat_{name}.png"
        if path.is_file() and same_pixels(path, image):
            print("OK", path.name)
        elif args.check:
            print("DIFF" if path.exists() else "MISSING", path.name)
            stale = True
        else:
            write_if_changed(path, png_bytes(image, optimize=True))
            print("WROTE", path.name)
    return int(stale)


def same_pixels(path: Path, expected: Image.Image) -> bool:
    # Версии zlib могут упаковать одинаковый спрайт по-разному.
    with Image.open(path) as actual:
        return actual.size == expected.size and actual.convert("RGBA").tobytes() == expected.tobytes()


if __name__ == "__main__":
    raise SystemExit(main())
