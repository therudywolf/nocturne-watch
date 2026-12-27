# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
# Required Notice: Copyright (c) 2026 Rudy Wolf (https://github.com/therudywolf)
# Required Notice: Original project: https://github.com/therudywolf/nocturne-watch
"""CYBER - дополнительные позы Shadowcoat. python -B tools/shadowcoat_poses.py

rest, stand и walk0..7 - полные кадры 54×60, выводить в 108×120 без tintColor.
SequenceImages при 16 FPS: stand, два цикла walk0..7, stand.
ears1, ears2 - альтернативные накладки 26×10 на сидящего волка, выводить
в (16, 0) размером 52×20 относительно body 84×144. В покое скрывать обе.
Для auto добавлены кадры 54×60 и маски взгляда в той же рамке, что глаза.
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


# Ближняя передняя, дальняя передняя, ближняя задняя, дальняя задняя.
STAND = ((14, 54), (22, 54), (39, 54), (31, 54))
# Волк идёт влево. В опоре лапа движется вместе с землёй на 2 px за кадр.
# После отрыва она описывает дугу и замедляется перед касанием.
TRACK = ((0, 0), (2, 0), (4, 0), (6, 0), (8, 0), (7, 2), (4, 3), (1, 2))


def _foot(origin, phase):
    dx, lift = TRACK[phase % len(TRACK)]
    return origin + dx, 54 - lift


# Задняя лапа ставится на кадр позже передней по диагонали. Разрез цикла
# между walk7 и walk0 ближе всего к stand (до 2 px по каждой оси).
STRIDE = tuple(
    (_foot(14, i + 1), _foot(14, i + 5), _foot(31, i + 4), _foot(31, i))
    for i in range(len(TRACK))
)


def _leg(im, paw, *, rear, far):
    x, y = paw
    lift = 54 - y
    # Ограничиваем сгиб, чтобы сустав шёл без рывка на вершине дуги.
    bend = min(lift, 2)
    if rear:
        hip = (37, 31)
        knee = (33 + (x - 36) // 3, 39)
        hock = (x + 2 + bend, y - 6)
    else:
        hip = (17, 33)
        knee = (18 + (x - 15) // 3 - bend, 41)
        hock = (x - bend, y - 4)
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


def _torso(feet) -> Image.Image:
    im = Image.new("RGBA", SIZE)
    _paint(im, BRUSH, 37, 26)
    for far in (True, False):
        if not far:
            _paint(im, BACK, 17, 21)
        for rear in (True, False):
            _leg(im, feet[2 * rear + far], rear=rear, far=far)
    _paint(im, HAUNCH, 31, 29)
    return im


def _profile(feet) -> Image.Image:
    im = _torso(feet)
    _paint(im, HEAD, 1, 8)
    return im


def _face(lids, angle=0):
    head = Image.new("RGBA", (42, 32))
    seat.stamp(head, seat.HALF[:30], 0, 0, COAT, mirror=True)
    seat.stamp(head, seat.LIDS[lids], 13, 13, {"#": COAT["R"], "+": COAT["r"]}, mirror=True)
    return head.rotate(angle, Image.Resampling.NEAREST, center=(21, 17))


def _sleep(curl=False):
    im = Image.new("RGBA", SIZE)
    if curl:
        # Спина дугой, нос спрятан под широким кончиком хвоста.
        _paint(im, FLANK, 6, 27, flip=True)
        _paint(im, BACK, 15, 23)
        _paint(im, FLANK, 24, 28)
        _paint(im, HAUNCH, 37, 35)
        im.alpha_composite(_face("sleep", 18).crop((0, 0, 42, 26)), (1, 27))
        _paint(im, CURL, 23, 41)
        _paint(im, "....gls ...glssggslsgg .gsllssgggsslllsssgg "
               "gsgggmmgggssgggggggssgg .mdmmddmmggggmmddmgggssggg "
               "...zzddmmmdddmgggggggggggggg .......zzdddmmmmmmdddmddmm "
               "...........zzzzddddddzz", 9, 48)
    else:
        _paint(im, FLANK, 26, 31)
        _paint(im, CURL, 27, 45)
        _paint(im, PAW, 5, 45)
        _paint(im, PAW, 18, 45, flip=True)
        im.alpha_composite(_face("sleep"), (-4, 25))
    return im


def _shake(side):
    im = Image.new("RGBA", SIZE)
    _paint(im, FLANK, 26, 31 + side)
    _paint(im, CURL, 27, 45)
    _paint(im, PAW, 5, 45)
    _paint(im, PAW, 18, 45, flip=True)
    im.alpha_composite(_face("blink", -side * 16), (-3 + side * 2, 19))
    for x, y in ((5, 16), (12, 12), (31, 15), (38, 21), (44, 26)):
        _paint(im, "w ls .g" if x < 20 else ".w sl g", x + side * 3, y + side)
    return im


def _stretch(deep):
    im = Image.new("RGBA", SIZE)
    _paint(im, BRUSH, 37, 22)
    for far in (True, False):
        _leg(im, STAND[2 + far], rear=True, far=far)
    # Опускаются плечи, задние лапы остаются в опоре.
    for i, row in enumerate(BACK.split()):
        for j, key in enumerate(row):
            if key != ".":
                drop = round(max(0, 20 - j) * (0.75 if deep else 0.4))
                im.putpixel((17 + j, 19 + i + drop), RGB[key])
    _paint(im, HAUNCH, 31, 27)
    for far in (True, False):
        x = (5 if deep else 9) + 8 * far
        top = 41 if deep else 36
        for y in range(top, 55):
            cx = x + round((54 - y) * (17 + 6 * far - x) / (54 - top))
            _paint(im, "kzdmmdk" if far else "rdmggsk", cx - 3, y)
        _paint(im, "....mmdd ...dmmmd ..mdmdzz .dzdzzkk .kkkkkk" if far else
               "....sgmd ...gslgm ..slsgsm .gmgkgkd .mdkdkzk", x - 5, 51)
    _paint(im, HEAD, 0, 21 if deep else 15)
    return im


# Взгляд вверх, приоткрытая пасть. Гребень шерсти соединяется с плечом.
MUZZLE = """
...Rkkk
..Rkkkzg
..Rkkzmgs
...kzdgssg
....kdmgmsg
..mk.kdmggsg.........R
.Rgm..kggmdgg......Rsg
..Rgm..kgmdkkgg..Rsggm
...Rgm..kdkkkggsggmzdg
....Rgm..kkRRkkmgmzkdg
.....RgmrrkRRkkdmzzkmg
......Rssmdkkkdmggmmsg
.......Rggmddmgslsgmdg
........Rmgssslggmmggsg
........Rmdggmmddmglsgmg
........Rgmddkzzmgsgmgdmg
........Rggsgmdmglsgmddmg
.......Rsgmgssllggmdzzmgsg
.......Rgmmdmggmdkkzdmglsgm
.......Rmdkkzdmgslsgmdkkdmg
......Rmgzdmglsgmdkkdmglsgmg
......Rmdkzdmggmdkkzdmgsgmdm
......Rggmdkkzdmglsgmdkkzdm
.......Rmslgmdkkzdmglsgmdm
........Rggmdkzzdmgsgmdm
.........rmdkkdmggmdm
..........mdkmzzdm
"""


def _sing(high):
    im = _torso(STAND)
    _paint(im, "Rmslgmdkkzdm Rggmdkzzdm .rmdkkdm ..mdkm", 11, 32)
    _paint(im, MUZZLE, 3, 5 if high else 8)
    if high:
        _paint(im, "ssllgg ....slls ......gls ........g", 14, 1)
    _paint(im, "gllgg ...sls .....g", 13, 5 if high else 8)
    return im


def _glance(dx):
    mask = Image.new("RGBA", seat.GRID)
    seat.stamp(mask, seat.LIDS["eyes"], 13, 13, seat.WHITE, mirror=True)
    return mask.crop((8 - dx, 10, 34 - dx, 23))


def layers() -> dict[str, Image.Image]:
    result = {"rest": _rest(), "stand": _profile(STAND)}
    for i, feet in enumerate(STRIDE):
        result[f"walk{i}"] = _profile(feet)
    result["ears1"] = _ears(TWITCH, FLICK)
    result["ears2"] = _ears(FLICK, TWITCH)
    result.update(asleep=_sleep(), curl=_sleep(True), shake1=_shake(-1), shake2=_shake(1),
                  stretch1=_stretch(False), stretch2=_stretch(True), sing1=_sing(False), sing2=_sing(True),
                  look1=_glance(-1), look2=_glance(1))
    return result


def _scale(im, factor):
    return im.resize((im.width * factor, im.height * factor), Image.Resampling.NEAREST)


def _preview(frames):
    sprites = {k: _scale(v, 2) for k, v in frames.items() if v.size == SIZE}
    seated = seat.layers()
    body = seated["body"]
    for k in ("look1", "look2"):
        sprites[k] = body.copy()
        mask = _scale(frames[k], 2).getchannel("A")
        sprites[k].paste(RGB["R"], (16, 20, 68, 46), mask)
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
    sheet = Image.new("RGB", (2008, 1900))
    draw = ImageDraw.Draw(sheet)
    draw.text((24, 16), "CYBER   /   SHADOWCOAT", RGB["w"], font=title)
    caption = f"{len(sprites) - 1} RGBA   /   {byte_count:,} B   /   NEAREST"
    draw.text((sheet.width - 24, 22), caption, RGB["l"], font=small, anchor="ra")
    top = ("rest", "stand", "body", "ears1", "ears2")
    walk = tuple(f"walk{i}" for i in range(len(STRIDE)))
    auto = ("asleep", "curl", "look1", "shake1", "shake2", "stretch1", "stretch2", "look2", "sing1", "sing2")
    for i, key in enumerate(top + walk + auto):
        if i < len(top):
            x, y = 24 + i * 396, 72
        elif i >= len(top) + len(walk):
            row, col = divmod(i - len(top) - len(walk), 5)
            x, y = 24 + col * 396, 1164 + row * 364
        else:
            row, col = divmod(i - len(top), 4)
            x, y = 222 + col * 396, 436 + row * 364
        draw.line((x, y, x + 374, y), RGB["m"])
        draw.line((x, y, x + 24, y), RGB["R"], 3)
        draw.text((x, y + 10), key, RGB["w"], font=title)
        size = ("body 84x144" if key == "body" else
                "+ 26x13 > 52x26" if key.startswith("look") else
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
        for key, x in ((f"walk{i}", 8), (ear, 144)):
            im = sprites[key]
            page.paste(im, (x, 150 - im.height), im)
        sequence.append(_scale(page, 2))
    buf = BytesIO()
    # GIF хранит сотые доли секунды. Чередование даёт ровно 8 кадров за секунду.
    sequence[0].save(buf, "GIF", save_all=True, append_images=sequence[1:],
                     duration=[120, 130] * 4, loop=0)
    return buf.getvalue()


def _check_stride(frames):
    if len(STRIDE) != 8 or len({frames[f"walk{i}"].tobytes() for i in range(8)}) != 8:
        raise ValueError("Expected eight distinct walking frames")
    for i, feet in enumerate(STRIDE):
        im = frames[f"walk{i}"]
        contacts = [y == 54 and im.getpixel((x, 55))[3] for x, y in feet]
        if not any(contacts[:2]) or not any(contacts[2:]):
            raise ValueError(f"walk{i}: missing front or rear ground contact")
        # Индекс -1 проверяет стык цикла. Для крайних кадров проверяем и stand.
        neighbours = [STRIDE[i - 1]]
        if i in (0, 7):
            neighbours.append(STAND)
        for other in neighbours:
            if any((x - u) ** 2 + (y - v) ** 2 > 10 for (x, y), (u, v) in zip(feet, other)):
                raise ValueError(f"walk{i}: discontinuous paw motion")


def main() -> None:
    frames = layers()
    for key, im in frames.items():
        expected = EAR_SIZE if key.startswith("ears") else (26, 13) if key.startswith("look") else SIZE
        if im.mode != "RGBA" or im.size != expected or not im.getbbox():
            raise ValueError(f"{key}: expected non-empty RGBA {expected}")
    _check_stride(frames)
    sprites = _preview(frames)
    byte_count = sum(im.width * im.height * 4 for im in frames.values())
    out = Path(__file__).resolve().parent / "out" / "v5-art"
    write_if_changed(out / "shadowcoat.png", png_bytes(_report(sprites, byte_count)))
    write_if_changed(out / "motion.gif", _loop(sprites))
    print(f"{len(frames)} layers, {byte_count} B RGBA / {out}")


if __name__ == "__main__":
    main()
