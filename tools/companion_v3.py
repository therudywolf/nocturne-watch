# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
# Required Notice: Copyright (c) 2026 Rudy Wolf (https://github.com/therudywolf)
# Required Notice: Original project: https://github.com/therudywolf/nocturne-watch
"""№52, вариант auto. Генератор и готовые позы передаёт владелец настройки pose."""
from __future__ import annotations

from copy import deepcopy

from wffxml import E


BOX = (165, 264, 108, 120)
RAIN = ("[WEATHER.IS_AVAILABLE] && ([WEATHER.CONDITION] == 4 || "
        "[WEATHER.CONDITION] == 6 || [WEATHER.CONDITION] == 12)")


def _event(name, keys, fps, *, box=(0, 0, 108, 120), tint=None, overlay=False):
    x, y, w, h = box
    idle = "HIDE" if overlay else "FIRST_FRAME"
    return E("PartAnimatedImage", name=name, x=x, y=y, width=w, height=h, tintColor=tint)[
        E("AnimationController", play="ON_VISIBLE TAP", beforePlaying=idle, afterPlaying=idle,
          repeat=False, loopCount=1),
        E("SequenceImages", loopCount=1, frameRate=fps)[
            [E("Image", resource=f"shadowcoat_{key}") for key in keys]]]


def _local(g, pose, enabled):
    """Переносим готовую позу из координат экрана в BOX только в копии auto.

    У seated две ветви Live. Масштабируем границы соседних масок одинаково,
    чтобы уши и глаза не получили общую строку касания после округления.
    """
    def fit(node, scale=None):
        if not isinstance(node, E):
            return node
        a = node.attrs
        if node.tag in ("Group", "PartImage", "PartAnimatedImage"):
            if scale is None:
                scale = min(1, BOX[2] / a["width"], BOX[3] / a["height"])
                a.update(x=(BOX[2] - round(a["width"] * scale)) // 2, y=0)
                for dim in ("width", "height"):
                    a[dim] = round(a[dim] * scale)
            else:
                for pos, dim in (("x", "width"), ("y", "height")):
                    end = round((a[pos] + a[dim]) * scale)
                    a[pos] = round(a[pos] * scale)
                    a[dim] = end - a[pos]
        if node.tag == "PartAnimatedImage" and a.get("name") in ("seat_blink", "seat_ears"):
            rect = tuple(a[k] for k in ("x", "y", "width", "height"))
            if a["name"] == "seat_blink":
                reaction = _event("auto_glance", ["eyes", "look1", "look1", "eyes", "blink", "sleep",
                                                  "blink", "look2", "look2", "eyes"], 14,
                                  box=rect, tint=a.get("tintColor"))
            else:
                reaction = _event("auto_ears", ["ears1", "ears2", "ears2", "ears1"], 16,
                                  box=rect, overlay=True)
            return g.condition([("attentive", enabled, reaction)], default=node)
        node.children = [fit(child, scale) for child in node.children]
        return node

    return fit(deepcopy(pose))


def adaptive(g, seated, profile) -> E:
    """Готовая группа для auto. seated() и profile(key) возвращают полные позы."""
    enabled = f"({g.REACT}) && {g.BATTERY_OK} && ({g.MOODS_ON})"
    rest = _local(g, profile("rest"), enabled)
    asleep = g.img("auto_asleep", "shadowcoat_asleep", 0, 0, 108, 120)
    curl = g.img("auto_curl", "shadowcoat_curl", 0, 0, 108, 120)
    # Ночью при пробуждении ненадолго поднимает голову, затем вновь засыпает.
    sleep = _event("auto_sleep", ["asleep", "rest", "rest", "rest", "asleep"], 8)
    howl = _event("auto_howl", ["asleep", "rest", "stand", "sing1", "sing2", "sing2",
                                "sing1", "sing2", "sing2", "sing1", "stand", "rest", "asleep"], 10)
    shake = _event("auto_shake", ["rest", "shake1", "shake2", "shake1", "shake2", "shake1", "rest"], 12)
    # Цель за день, без предположений о текущем движении. После потягивания
    # сохраняем два цикла по восемь фаз из ручной позы walk.
    stride = [f"walk{i}" for i in range(8)] * 2
    stretch = _event("auto_stretch", ["stand", "stretch1", "stretch1", *(["stretch2"] * 5),
                                      "stretch1", "stretch1", "stand", *stride, "stand"], 16)
    night = g.condition([
        ("moon", f"({enabled}) && [MOON_PHASE_TYPE] == 4", howl),
        ("sleep", enabled, sleep),
        ("still", g.MOODS_ON, asleep),
    ], default=rest)
    return g.group("companion_auto", *BOX, g.ambient(0), g.condition([
        ("low", g.LOWBAT, rest),
        ("charging", "[BATTERY_CHARGING_STATUS]", g.condition([("curl", g.MOODS_ON, curl)], default=rest)),
        ("night", g.NIGHT, night),
        ("rain", f"({enabled}) && ({RAIN})", shake),
        ("goal", f"({g.MOODS_ON}) && [STEP_PERCENT] >= 100",
         g.condition([("stretch", enabled, stretch)], default=_local(g, profile("stand"), enabled))),
    ], default=_local(g, seated(), enabled)))
