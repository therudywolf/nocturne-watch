# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
# Required Notice: Copyright (c) 2026 Rudy Wolf (https://github.com/therudywolf)
# Required Notice: Original project: https://github.com/therudywolf/nocturne-watch
"""Проверки CYBER без устройства. --out сохраняет примеры с вымышленными данными."""
from __future__ import annotations

import argparse
import itertools
from pathlib import Path
import unittest

from PIL import Image, ImageChops, ImageDraw

import gen_watchface as gen
import measure
import preview
import shadowcoat

XML = gen.RES / "raw" / "watchface.xml"


def view(*settings, ambient=False, weather=True, full=False, state="default"):
    args = argparse.Namespace(state=state, ambient=ambient, night=False, taps=False,
                              set=settings, src=[], lang="ru", weather=None)
    r = preview.Renderer(XML, args)
    r.sources["WEATHER.IS_AVAILABLE"] = weather
    if full:
        # Реальное наполнение зависит от выбранных поставщиков, в частности Samsung Health.
        r.sources.update({"HOUR_0_23": 23, "MINUTE": 9, "DAY_OF_WEEK_S": "сб", "DAY_Z": "26",
                          "MONTH_S": "дек", "MONTH_Z": "12", "DAY": 26, "MONTH": 12,
                          "WEATHER.CONDITION": 3, "WEATHER.CONDITION_NAME": "Лёгкий туман",
                          "WEATHER.TEMPERATURE": -7, "WEATHER.CHANCE_OF_PRECIPITATION": 25})
        r.complications = {
            "1": {"type": "SHORT_TEXT", "TEXT": "74", "TITLE": "уд/мин", "MONOCHROMATIC_IMAGE": "ic_heart"},
            "2": {"type": "RANGED_VALUE", "TEXT": "68", "TITLE": "Энергия",
                  "RANGED_VALUE_MIN": 0, "RANGED_VALUE_MAX": 100, "RANGED_VALUE_VALUE": 68,
                  "MONOCHROMATIC_IMAGE": "ic_bolt"},
            "3": {"type": "MONOCHROMATIC_IMAGE", "MONOCHROMATIC_IMAGE": "ic_drop"},
            "4": {"type": "SHORT_TEXT", "TEXT": "89%"},
            "5": {"type": "LONG_TEXT", "TEXT": "Сегодня нет событий"},
            "6": {"type": "SHORT_TEXT", "TEXT": "0% Ниже"},
            "7": {"type": "LONG_TEXT", "TEXT": "Состав тела"},
            "8": {"type": "SHORT_TEXT", "TEXT": "6 214"},
        }
    return r


def touch_masks(r):
    # Пиксель принадлежит зоне по центру. Общая граница смежных прямоугольников не пересечение.
    for x, y, w, h, label, kind in r.taps:
        mask = Image.new("1", (438, 438))
        draw = ImageDraw.Draw(mask)
        box = (x, y, x + w - 1, y + h - 1)
        if kind == "arc":
            a, b, t = r.tap_arcs[label]
            draw.arc(box, a - 90, b - 90, fill=1, width=int(t))
        elif kind == "oval":
            draw.ellipse(box, fill=1)
        else:
            draw.rectangle(box, fill=1)
        yield label, mask


class Cyber(unittest.TestCase):
    def test_art(self):
        for name, im in shadowcoat.layers().items():
            path = f"drawable/shadowcoat_{name}.png"
            self.assertIn(path, gen.A["files"])
            self.assertTrue(shadowcoat.same_pixels(gen.RES / path, im), path)

    def test_taps(self):
        for panel, strip, weather in itertools.product(("TRUE", "FALSE"), ("now", "classic"), (True, False)):
            with self.subTest(panel=panel, strip=strip, weather=weather):
                r = view("panel=" + panel, "strip=" + strip, weather=weather, full=True)
                r.render()
                zones = list(touch_masks(r))
                self.assertEqual(sum(name.startswith("slot") for name, _ in zones), 8)
                self.assertIn("ALARM", dict(zones))
                self.assertIn("CALENDAR", dict(zones))
                # Область TAP анимации глаз в обоих крайних положениях дыхания.
                eyes = Image.new("1", (r.size, r.size))
                ImageDraw.Draw(eyes).rectangle((177, 244, 260, 390), fill=1)
                zones.append(("blink", eyes))
                for (a, m), (b, n) in itertools.combinations(zones, 2):
                    self.assertIsNone(ImageChops.logical_and(m, n).getbbox(), (a, b))

    def test_eight_sources(self):
        r = view(full=True)
        im = r.render().convert("RGB")
        for sid in ("3", "4", "6", "7", "8"):
            with self.subTest(slot=sid):
                other = view(full=True)
                del other.complications[sid]
                diff = ImageChops.difference(im, other.render().convert("RGB"))
                self.assertIsNotNone(diff.getbbox())
                mask = dict(touch_masks(r))["slot" + sid].convert("L")
                self.assertIsNone(ImageChops.subtract(diff.convert("L"), mask).point(
                    lambda v: 255 if v > 30 else 0).getbbox())

    def test_weather(self):
        no_wx = view(weather=False).render()
        for strip in gen.STRIPS:
            self.assertEqual(no_wx.tobytes(), view("strip=" + strip, weather=False).render().tobytes())
        hourly = view("strip=hours")
        hourly.sources["WEATHER.HOURS.2.IS_AVAILABLE"] = False
        self.assertEqual(hourly.render().tobytes(), view("strip=now").render().tobytes())

    def test_saver(self):
        for shadow, panel, ambient in itertools.product(("TRUE", "FALSE"), ("TRUE", "FALSE"), (True, False)):
            settings = ["shadow=" + shadow, "panel=" + panel, "live=TRUE", "secs=smooth"]
            settings += measure.flavor_sets(view().root, "saver")
            _, probe = measure.render(ambient, sets=settings, weather=9)
            self.assertEqual(probe.summary()["second_refs"], 0)
            self.assertEqual(probe.cfg_choice["live"], "FALSE")

    def test_ambient(self):
        for state in ("low", "charging", "goal", "default"):
            for shadow in ("TRUE", "FALSE"):
                r = view("shadow=" + shadow, "aod=time", ambient=True, full=True, state=state)
                frame = r.render().convert("RGB")
                self.assertIsNone(frame.crop((0, 0, 438, 100)).getbbox())
                self.assertIsNone(frame.crop((0, 218, 438, 438)).getbbox())
                self.assertIsNotNone(frame.getbbox())

    def test_regeneration(self):
        a = gen.outputs()
        self.assertEqual(a, gen.outputs())
        self.assertEqual(a[XML], XML.read_bytes())


def export(folder):
    folder.mkdir(parents=True, exist_ok=True)
    saver = measure.flavor_sets(view().root, "saver")
    for name, r in (
        ("standard", view()), ("full", view(full=True)), ("saver", view(*saver, full=True)),
        ("aod", view(full=True, ambient=True)), ("hours", view("strip=hours")),
        ("classic", view(*measure.flavor_sets(view().root, "classic"))),
        ("empty", view(weather=False)), ("night", view("live=TRUE", full=True)),
    ):
        if name == "empty":
            r.complications.clear()
        if name == "night":
            r.sources["WEATHER.IS_DAY"] = False
        r.render().save(folder / (name + ".png"))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--out", type=Path)
    opt = cli.parse_args()
    if opt.out:
        export(opt.out)
    unittest.main(argv=["cyber_check"])
