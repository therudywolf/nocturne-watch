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
import shadowcoat_poses

XML = gen.RES / "raw" / "watchface.xml"


def view(*settings, ambient=False, weather=True, full=False, state="default"):
    args = argparse.Namespace(state=state, ambient=ambient, night=False, taps=False,
                              set=settings, src=[], lang="ru", weather=None)
    r = preview.Renderer(XML, args)
    r.sources["WEATHER.IS_AVAILABLE"] = weather
    if full:
        # Реальное наполнение зависит от выбранных поставщиков, в частности Samsung Health.
        r.sources.update({"HOUR_0_23": 23, "HOUR_1_12": 11, "MINUTE": 9, "DAY_OF_WEEK_S": "сб", "DAY_Z": "26",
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
        for name, im in (dict(shadowcoat.packed_layers()) | shadowcoat_poses.layers()).items():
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
                self.assertIn("seat_blink", dict(zones))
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

    def test_pose_slots_and_triggers(self):
        for pose in gen.POSES:
            with self.subTest(pose=pose):
                r = view("shadow=" + pose, "live=TRUE", full=True)
                r.render()
                self.assertEqual(r.disabled_slots, {"6", "7", "8"} if pose == "FALSE" else set())
                self.assertEqual("reactions" in r.hidden_settings, pose in ("stand", "rest", "off"))
                for (a, m), (b, n) in itertools.combinations(touch_masks(r), 2):
                    self.assertIsNone(ImageChops.logical_and(m, n).getbbox(), (pose, a, b))
                for el in r.animations.values():
                    ctl = el.find("AnimationController")
                    self.assertEqual(ctl.get("repeat"), "FALSE")
                    self.assertEqual(ctl.get("loopCount"), "1")

    def test_editor_visibility(self):
        # Только чтение XML, без запуска редактора и подключения к часам.
        from editor_schema import configurations
        for pose, digits in itertools.product(gen.POSES, gen.DIGIT_STYLES):
            entries = configurations({"shadow": pose, "digits": digits})
            r = view("shadow=" + pose, "digits=" + digits)
            self.assertEqual({e["id"] for e in entries}, (set(r.cfg_choice) | set(r.cfg_colors)) - r.hidden_settings)
        with self.assertRaises(ValueError):
            configurations({"shadow": "bad_pose"})

    def test_adaptive(self):
        for state, day, pose in (("default", True, "TRUE"), ("low", True, "rest"),
                                 ("default", False, "rest"), ("charging", True, "rest"),
                                 ("goal", True, "walk"), ("goal", False, "rest")):
            def sample(p):
                r = view("shadow=" + p, state=state)
                r.sources["WEATHER.IS_DAY"] = day
                return r.render().tobytes()
            self.assertEqual(sample("auto"), sample(pose), (state, day))

    def test_no_hidden_effects(self):
        for pose in ("TRUE", "FALSE", "walk", "auto"):
            for level in (15, 30, 31):
                r = view("shadow=" + pose, "glitch=TRUE", "digits=crt", "live=TRUE")
                r.sources["BATTERY_PERCENT"] = level
                r.render()
                self.assertIn("glitch", r.hidden_settings)
                self.assertNotIn("glitch_burst", r.animations)
                if level <= 30:
                    self.assertFalse(r.animations, (pose, level, r.animations))
                else:
                    self.assertTrue(r.animations)
            settings = measure.flavor_sets(view().root, "saver")
            r = view("shadow=" + pose, "live=TRUE", *settings)
            r.render()
            self.assertFalse(r.animations, (pose, r.animations))

    def test_animation_frames(self):
        for pose, name, minimum in (("walk", "stride", 5), ("TRUE", "seat_ears", 2),
                                    ("TRUE", "seat_blink", 3)):
            r = view("shadow=" + pose)
            r.render()
            frames = r.animations[name].find("SequenceImages")
            pictures = set()
            for i in range(len(frames)):
                r.frame_indices[name] = i
                pictures.add(r.render().crop((160, 244, 278, 391)).tobytes())
            self.assertGreaterEqual(len(pictures), minimum, name)

    def test_low_power_cutoff(self):
        for pose in gen.POSES:
            for strip in ("classic", "now"):
                with self.subTest(pose=pose, strip=strip):
                    _, p = measure.render(state="low", weather=9, sets=[
                        "live=TRUE", "secs=off", "strip=" + strip, "shadow=" + pose])
                    self.assertEqual(p.summary()["second_refs"], 0)

    def test_small_aod(self):
        frames = [view("aod=" + style, ambient=True).render() for style in ("time", "eco")]
        self.assertLess(measure.lit_stats(frames[1])["oled_pct"], measure.lit_stats(frames[0])["oled_pct"])
        self.assertIsNotNone(frames[1].convert("RGB").getbbox())

    def test_long_fields_keep_values(self):
        def display(temp, time, badge):
            r = view("strip=auto", full=True)
            r.sources.update({"WEATHER.HOURS.1.CONDITION": 10,
                              "WEATHER.HOURS.1.CONDITION_NAME": "Небольшой дождь со снегом",
                              "WEATHER.HOURS.1.TEMPERATURE": temp})
            r.complications["5"].update(TITLE="Созвон с командой и партнёрами", TEXT=time)
            r.complications["4"]["TEXT"] = badge
            return r.render().convert("RGB")

        base = display(-12, "19:30", "12345")
        for change, area in ((display(-18, "19:30", "12345"), (339, 206, 399, 244)),
                             (display(-12, "15:00", "12345"), (219, 18, 320, 70)),
                             (display(-12, "19:30", "12349"), (318, 65, 354, 101))):
            self.assertIsNotNone(ImageChops.difference(base, change).crop(area).getbbox())

    def test_clock_width_and_format(self):
        for panel in ("TRUE", "FALSE"):
            for h24, h12, minute in ((0, 12, 0), (8, 8, 8), (11, 11, 8), (23, 11, 59)):
                r = view("digits=duo", "panel=" + panel, "glitch=FALSE", "bg=clean")
                r.sources.update(HOUR_0_23=h24, HOUR_1_12=h12, MINUTE=minute)
                day = r.render().convert("RGB")
                r.sources["IS_24_HOUR_MODE"] = False
                half = r.render().convert("RGB")
                rect = (44, 102, 394, 205) if panel == "FALSE" else (82, 102, 356, 205)
                self.assertEqual(day.crop(rect).tobytes() == half.crop(rect).tobytes(), h24 == h12)
                self.assertIsNone(ImageChops.difference(day, half).crop((219, 102, 355, 205)).getbbox())
                self.assertEqual(dict(touch_masks(r))["ALARM"].getbbox(), rect)

    def test_quiet_layout(self):
        r = view("strip=calm", "panel=FALSE", full=True)
        r.render()
        self.assertIn("fallback", r.hidden_settings)
        self.assertEqual(r.disabled_slots, {"3", "4", "5"})
        self.assertFalse({"slot3", "slot4", "slot5", gen.WEATHER_APP} & set(dict(touch_masks(r))))

    def test_gauge_boundaries(self):
        for selected in ("left", "alerts", "rain", "uv"):
            r = view("gauge=" + selected, weather=False)
            r.sources.update(STEP_COUNT=17600, STEP_GOAL=8200, STEP_PERCENT=100, UNREAD_NOTIFICATION_COUNT=125)
            r.render()
            if selected == "left":
                expr = r.root.find(".//PartText[@name='remaining_steps']//Parameter").get("expression")
                self.assertEqual(r.ev(expr), 0)
                r.sources["STEP_COUNT"] = 0
                self.assertEqual(r.ev(expr), 8200)

    def test_preset_matrix(self):
        for name, cfg in gen.FLAVORS:
            with self.subTest(preset=name):
                r = view(*(f"{k}={v}" for k, v in cfg.items()))
                self.assertEqual("glitch" in r.hidden_settings, r.cfg_choice["digits"] == "crt")
                self.assertIsNotNone(r.render().convert("RGB").getbbox())

    def test_weather(self):
        no_wx = view(weather=False).render()
        for strip in ("now", "hours", "range", "compact"):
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
    root = view().root
    saver = measure.flavor_sets(root, "saver")
    for name, r in (
        ("standard", view()), ("full", view(full=True)), ("saver", view(*saver, full=True)),
        ("aod", view(full=True, ambient=True)), ("hours", view("strip=hours")),
        ("classic", view(*measure.flavor_sets(root, "classic"))),
        ("eco", view("aod=eco", full=True, ambient=True)),
        ("empty", view(weather=False)), ("night", view("live=TRUE", full=True)),
    ):
        if name == "empty":
            r.complications.clear()
        if name == "night":
            r.sources["WEATHER.IS_DAY"] = False
        r.render().save(folder / (name + ".png"))
    for preset in ("trail", "north", "den", "focus", "coast", "dusk", "forge", "silence", "route"):
        r = view(*measure.flavor_sets(root, preset), full=True)
        r.render().save(folder / (preset + ".png"))
        if preset == "trail":
            # Ровно одна последовательность из WFF. На часах её запускает касание или пробуждение.
            seq = r.animations["stride"].find("SequenceImages")
            frames = []
            for i in range(len(seq)):
                r.frame_indices["stride"] = i
                frames.append(r.render().convert("RGB"))
            frames[0].save(folder / "stride.gif", save_all=True, append_images=frames[1:],
                           duration=round(1000 / int(seq.get("frameRate"))), optimize=False)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--out", type=Path)
    opt = cli.parse_args()
    if opt.out:
        export(opt.out)
    unittest.main(argv=["cyber_check"])
