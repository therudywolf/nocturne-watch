# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
# Required Notice: Copyright (c) 2026 Rudy Wolf (https://github.com/therudywolf)
# Required Notice: Original project: https://github.com/therudywolf/nocturne-watch
"""CYBER - дополнительные позы Shadowcoat. python -B tools/shadowcoat_poses.py

rest, stand и walk0..3 - полные кадры 54×60, выводить в 108×120 без tintColor.
ears1, ears2 - альтернативные накладки 26×10 на сидящего волка, выводить
в (16, 0) размером 52×20 относительно body 84×144. В покое скрывать обе.
Запуск как скрипт создаёт только локальный просмотр в tools/out/v5-art.
"""
from __future__ import annotations

from io import BytesIO
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

import shadowcoat as seat
from fsio import png_bytes, write_if_changed

SIZE = (54, 60)
EAR_SIZE = (26, 10)
EAR_XY = (16, 0)
COAT = seat.COAT
RGB = {key: tuple(bytes.fromhex(value)) for key, value in COAT.items()}

# Голова в профиль. Два уха в разных плоскостях, тёмная маска до переносицы.
HEAD = """
..................R
.........R.......Rls
.........Rs.....Rsgg
.........Rmg...Rgmdg
.........RdmggRgmzzg
.........Rmgsssgzkrm
........Rslsgmmzkrrm
.......Rsggmdmgdzzgm
.......Rgmmdkgssggsmg
......Rgdkkzggmmdmgsls
......RkkRRRkkzdmggmgs
.....RsgkRRkkdmgsllgmgm
..Rssllgmkkzmsggmmmdsgmg
.Rkgssglsgmmgmmdkkdmlsgmm
Rkkkzmgsssgmdkkzmgslgmddmg
.kkkzdmgggmmgsssggmdmmdzmg
.dzzkkkzzkkkdmgmdkkdglsgdmg
..Rsggggggmkkkzdmgsllgmgzdm
...Rmmmdzzkkdglsssgmdkkmgmdm
......zzkkkmgslgmmdkkzmslsgdm
...........Rsgmdkkzmgslsmmdgm
..........Rmgkkzdgslsgmdkkdgm
..........Rskzmgslsgmkzzmgsmg
.........Rgmzmgsgmdkkdmglsgdm
.........rmzmgmdkkzdmglsgmdm
..........Rmgmkzdmglssgmdzm
..........Rgmzzmgslsgmdkzm
..........rmdmglsgmdkkzdm
...........Rmslgmdkkzdm
...........Rggmdkzzdm
............rmdkkdm
.............mdkm
"""

BACK = """
...Rgggmm
..Rsgmggssggggggg
.Rsgmdmmggsssssslssgg
.ggmdkkdmgmgggggssslsgg
ggmkzdmglsgmdmmggmmggssg
mmzmgsgmggsgmddmmmdmgmsgm
gmdmmddkzdmggggmmmddmmgsg
sgmkkzdggmdkzdmggmdkkdmmgm
msgmdmglsgmdkkdmmmdkzdmgsg
dmggssgmmmdzzkkzzzzdmgslsg
kkdmggmdkkzdmmdzzkdmglgsmg
dmkkzdmmdmgsgggmmdmggmdkdm
sgmdkkdmggmmmmmmdmggmdkkzm
mggmdkkkzzzzzzzzdmgmdkkzdm
dmgggmdkkkzzkkkzdmmdkkzdm
.kdmgsgmmdkkkzzdmmdkkkzm
..kzdmmggggmmddmmdkkkzm
....kkkzzzzzzzkkk
"""

BRUSH = """
...gggmm
...dmgssgg
....zdmglsg
....kzdmglsg
.....kzdmglsg
......kzdmglgm
......kkzdmggm
......kkzmgmsgm
.......kzdmggsm
.......kzdmgglgm
.......kzmgmmggm
......kzdmggmmsg
......kzdmgmslsg
......kzmgmgsggm
.......kdmglmgsm
......kzdmgslggm
......kzdmglsggm
.......kzmgslgm
.......kzmgslgm
......kzdmgslgm
......kzmgssgm
......kzmgsgm
.....kzmgslg
.....kslgm
.....sg
"""

HAUNCH = """
.....mmggm
...dmgssggm
..dmgslsgmd
.zdmgsgmmdk
.dmggmdkkzd
kdmgmdkkzdm
zmgmdzzdmg
mgmdzdmgm
gmddmgm
mdmgm
"""

# У лежащего волка хвост завёрнут к передним лапам.
FLANK = """
.......Rgggggg
....Rgggsllllssgg
..Rsggmmmmgggssllsg
.Rsgmdzzdmggmmggsslsg
.sgmdkzdmglsgmdmmggssg
ggmdkzdmglsgmmdzzdmggsg
gmdkkzmggmmddkkzdmggmsg
mdkkzdmmddkkzdmgggmdmggm
dkzzdmmdkkzdmgslsgmdkdmgg
kkdmggggmdmggmmmdkkkzdmgm
kdmgslsgmmdmmdkkkdmmggmsm
dmggmmdzkzzzkzzdmgsllsggm
gggmdkkkzdmgggmgssggmmggm
mdkkkzdmglssllsgmmdkkdmsm
kkkzdmgggmggmmddkkzdmgsgm
kzdmggmdzzzzkkzdmggsssgm
zdmmmdkkzdmggssllssggmm
kkzzkkzdmgssgggggmmmdm
kkkzdmggggmmmdzzzzdm
zzdmggmdzzzzkkkzdm
dmmmmdzzzzzzddm
"""

CURL = """
.....................glg
....................glsgm
..................gslsgmg
................gsllggsgm
.............ggsllggssgm
.........ggssllggssggmdm
.....ggssllssggggmmdddm
..gssllssgggmmmdzzzdmm
gllssggmmddzzzzddmmm
.ggmmdddzzddmmmm
....dmmmmmm
"""

PAW = """
....gmdkkdms
...sgmdkzdmg
...gmdkkzmgm
..sgmdkzdgm
..gmkzzdmgm
.sgmdmgggm
.gmgssllsg
sgslggsgmg
gmgmkgmkdm
mdkdkdkkz
.kkkkkkk
"""

# Меняется внешний контур без чёрной подложки на месте прежнего уха.
TWITCH = """
....R
....Rsg
....Rmmg
....Rgzmg
....Rmdkdg
....Rmdkzmg
....Rmdkkmg
....Rgdkkgm
....sgdkkss
"""
FLICK = """
..Rs
..Rgmgg
...Rgmdmg
...Rgmzzdg
....Rgmkkmg
....Rmdkkgm
....Rgdkkss
"""


def _paint(im, art, x, y, *, flip=False):
    rows = art.split()
    if flip:
        width = max(map(len, rows))
        rows = [row.ljust(width, ".")[::-1] for row in rows]
    seat.stamp(im, rows, x, y, COAT)


def _rest() -> Image.Image:
    im = Image.new("RGBA", SIZE)
    _paint(im, FLANK, 26, 31)
    _paint(im, CURL, 27, 45)
    _paint(im, PAW, 5, 45)
    _paint(im, PAW, 18, 45, flip=True)
    # Сохраняем рисунок маски и форму глаз сидящего волка в родной сетке.
    face = Image.new("RGBA", seat.GRID)
    seat.stamp(face, seat.HALF[:30], 0, 0, COAT, mirror=True)
    seat.stamp(face, ("kzdmggss", ".kzdmggs", ".kkzdmgg", "..kkkzzd"),
               13, 30, COAT, mirror=True)
    seat.stamp(face, seat.LIDS["eyes"], 13, 13,
               {"#": COAT["R"], "+": COAT["r"]}, mirror=True)
    im.alpha_composite(face, (-4, 20))
    return im


def _ears(left: str, right: str) -> Image.Image:
    im = Image.new("RGBA", EAR_SIZE)
    for art, flip in ((left, False), (right, True)):
        width = max(map(len, art.split()))
        _paint(im, art, EAR_SIZE[0] - width if flip else 0, 9 - len(art.split()), flip=flip)
    return im


# Координаты лап в порядке ближняя передняя, дальняя передняя, ближняя
# задняя, дальняя задняя. Контакт и перенос веса чередуются по диагонали.
STAND = ((14, 54), (22, 54), (39, 54), (31, 54))
STRIDE = (
    ((9, 54), (21, 54), (43, 54), (30, 54)),
    ((17, 54), (12, 49), (31, 50), (38, 54)),
    ((21, 54), (9, 54), (30, 54), (43, 54)),
    ((12, 49), (17, 54), (38, 54), (31, 50)),
)


def _leg(im, paw, *, rear, far, bob):
    x, y = paw
    up = y < 54
    if rear:
        hip = (37, 31 + bob)
        knee = (33 + (x - 36) // 3, 39 + bob)
        hock = (x + (5 if up else 2), y - 6)
    else:
        hip = (17, 33 + bob)
        knee = (14 if up else 18 + (x - 15) // 3, 41 + bob)
        hock = (x - (3 if up else 0), y - 4)
    # От плеча/бедра к запястью/скакательному суставу ширина уменьшается.
    tones = "kzdm" if far else "kdmgg"
    for a, b, wide, narrow in ((hip, knee, 5 if rear else 4, 3),
                               (knee, hock, 3, 2), (hock, paw, 2, 2)):
        for i in range(b[1] - a[1] + 1):
            t = i / (b[1] - a[1])
            cx = round(a[0] + (b[0] - a[0]) * t)
            radius = round(wide + (narrow - wide) * t)
            for dx in range(-radius, radius + 1):
                shade = min(radius - dx, dx + radius + 2, len(tones) - 1)
                color = tones[shade]
                if not far and not rear and dx == -radius and 39 <= a[1] + i <= 45:
                    color = "r" if i % 3 else "R"
                im.putpixel((cx + dx, a[1] + i), RGB[color])
    pad = "....mmdd ...dmmmd ..mdmdzz .dzdzzkk .kkkkkk" if far else (
        "....sgmd ...gslgm ..slsgsm .gmgkgkd .mdkdkzk")
    _paint(im, pad, x - 5, y - 3)


def _profile(feet, bob=0, sweep=0) -> Image.Image:
    im = Image.new("RGBA", SIZE)
    _paint(im, BRUSH, 37, 26 + sweep)
    for far in (True, False):
        if not far:
            _paint(im, BACK, 17, 21 + bob)
        for rear in (True, False):
            _leg(im, feet[2 * rear + far], rear=rear, far=far, bob=bob)
    _paint(im, HAUNCH, 31, 29 + bob)
    _paint(im, HEAD, 1, 8 + bob)
    return im


def layers() -> dict[str, Image.Image]:
    result = {"rest": _rest(), "stand": _profile(STAND)}
    for i, feet in enumerate(STRIDE):
        result[f"walk{i}"] = _profile(feet, i % 2, (0, 1, 0, -1)[i])
    result["ears1"] = _ears(TWITCH, FLICK)
    result["ears2"] = _ears(FLICK, TWITCH)
    return result


def _scale(im, factor):
    return im.resize((im.width * factor, im.height * factor), Image.Resampling.NEAREST)


def _preview(frames):
    sprites = {k: _scale(v, 2) for k, v in frames.items() if not k.startswith("ears")}
    seated = seat.layers()
    body = seated["body"]
    body.paste(RGB["R"], (0, 0, *body.size), seated["eyes"].getchannel("A"))
    sprites["body"] = body
    for k in ("ears1", "ears2"):
        sprites[k] = body.copy()
        sprites[k].alpha_composite(_scale(frames[k], 2), EAR_XY)
    return sprites


def _report(sprites, byte_count):
    font = Path(__file__).with_name("fonts") / "Tektur-VF.ttf"
    title = ImageFont.truetype(font, 26)
    small = ImageFont.truetype(font, 16)
    sheet = Image.new("RGB", (1216, 1172))
    draw = ImageDraw.Draw(sheet)
    draw.text((24, 16), "CYBER   /   SHADOWCOAT", RGB["w"], font=title)
    draw.text((1192, 22), f"8 RGBA   /   {byte_count:,} B   /   NEAREST", RGB["l"],
              font=small, anchor="ra")
    order = ("rest", "stand", "body", "walk0", "walk1", "ears1", "walk2", "walk3", "ears2")
    for i, key in enumerate(order):
        x, y = 24 + i % 3 * 396, 72 + i // 3 * 364
        draw.line((x, y, x + 374, y), RGB["m"])
        draw.line((x, y, x + 24, y), RGB["R"], 3)
        draw.text((x, y + 10), key, RGB["w"], font=title)
        size = ("body 84x144" if key == "body" else
                "+ 26x10 > 52x20" if key.startswith("ears") else "54x60 > 108x120")
        draw.text((x + 374, y + 16), size, RGB["l"], font=small, anchor="ra")
        for zoom, center in ((1, x + 64), (2, x + 254)):
            im = _scale(sprites[key], zoom)
            sheet.paste(im, (center - im.width // 2, y + 336 - im.height), im)
            draw.text((center, y + 346), "1:1" if zoom == 1 else "2x", RGB["s"],
                      font=small, anchor="mm")
    return sheet


def _loop(sprites):
    sequence = []
    for i, ear in enumerate(("body", "body", "ears1", "ears2", "ears1", "body", "body", "body")):
        page = Image.new("RGB", (240, 156))
        for key, x in ((f"walk{i % 4}", 8), (ear, 144)):
            im = sprites[key]
            page.paste(im, (x, 150 - im.height), im)
        sequence.append(_scale(page, 2))
    buf = BytesIO()
    sequence[0].save(buf, "GIF", save_all=True, append_images=sequence[1:], duration=160, loop=0)
    return buf.getvalue()


def main() -> None:
    frames = layers()
    for key, im in frames.items():
        expected = EAR_SIZE if key.startswith("ears") else SIZE
        if im.mode != "RGBA" or im.size != expected or not im.getbbox():
            raise ValueError(f"{key}: expected non-empty RGBA {expected}")
    sprites = _preview(frames)
    byte_count = sum(im.width * im.height * 4 for im in frames.values())
    out = Path(__file__).resolve().parent / "out" / "v5-art"
    write_if_changed(out / "shadowcoat.png", png_bytes(_report(sprites, byte_count)))
    write_if_changed(out / "motion.gif", _loop(sprites))
    print(f"{len(frames)} layers, {byte_count} B RGBA / {out}")


if __name__ == "__main__":
    main()
