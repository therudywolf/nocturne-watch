# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
# Required Notice: Copyright (c) 2026 Rudy Wolf (https://github.com/therudywolf)
# Required Notice: Original project: https://github.com/therudywolf/nocturne-watch
"""Проверки CYBER без устройства. --out сохраняет примеры с вымышленными данными."""
from __future__ import annotations

import argparse
import copy
import itertools
import json
import math
from pathlib import Path
import unittest
import xml.etree.ElementTree as ET

from PIL import Image, ImageChops, ImageDraw

import gen_watchface as gen
from check_refs import check_style_compatibility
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
    def test_upgrade_contract(self):
        baseline = json.loads(Path(__file__).with_name("released.json").read_text("utf-8"))
        schema = view().root.find("UserConfigurations")
        self.assertEqual(check_style_compatibility(schema, baseline), [])
        self.assertEqual(len(baseline["types"]), 18)
        self.assertIsNone(schema.find("*[@id='shadow']"))
        self.assertIsNone(schema.find(".//ListOption[@childSettingIds]"))
        self.assertEqual(schema.find("ListConfiguration[@id='pose']").get("defaultValue"), "seated")
        old = copy.deepcopy(schema)
        old.find("ListConfiguration[@id='pose']").set("id", "shadow")
        self.assertTrue(check_style_compatibility(old, baseline))
        bad = copy.deepcopy(schema)
        bad.find("ListConfiguration[@id='strip']/ListOption").set("complicationSlotIds", "3 4 5")
        self.assertTrue(check_style_compatibility(bad, baseline))
        bad = copy.deepcopy(schema)
        bad.find("BooleanConfiguration[@id='live']").tag = "ListConfiguration"
        self.assertTrue(check_style_compatibility(bad, baseline))

    def test_time_visible_after_upgrade(self):
        for preset, cfg in gen.FLAVORS:
            for ambient in (False, True):
                with self.subTest(preset=preset, ambient=ambient):
                    r = view(*(f"{k}={v}" for k, v in cfg.items()), ambient=ambient, weather=False)
                    r.complications.clear()
                    first = r.render().convert("RGB").crop((85, 104, 353, 201))
                    r.sources["MINUTE"] = 19
                    second = r.render().convert("RGB").crop((85, 104, 353, 201))
                    self.assertIsNotNone(first.getbbox())
                    self.assertIsNotNone(ImageChops.difference(first, second).getbbox())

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
                r = view("pose=" + pose, "live=TRUE", full=True)
                r.render()
                if pose != "auto":
                    self.assertFalse(any(name.startswith("auto_") for name in r.animations), pose)
                self.assertEqual(r.disabled_slots, {"6", "7", "8"} if pose == "hood" else ({"3", "4", "5"} if pose == "quiet" else set()))
                self.assertFalse(r.hidden_settings)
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
            entries = configurations({"pose": pose, "digits": digits})
            r = view("pose=" + pose, "digits=" + digits)
            self.assertEqual({e["id"] for e in entries}, (set(r.cfg_choice) | set(r.cfg_colors)) - r.hidden_settings)
        with self.assertRaises(ValueError):
            configurations({"pose": "bad_pose"})

    def test_adaptive(self):
        # У ручных поз своя посадка. Сравниваем весь экран с независимым
        # неподвижным кадром в области auto, включая цвет глаз и ночную вуаль.
        awake = {"auto_glance", "auto_ears", "seat_howl"}
        cases = (
            # состояние, день, погода, Луна, первый кадр, активные контроллеры
            ("default", True, 1, 3, "body", awake),
            ("low", True, 1, 3, "rest", set()),
            ("default", False, 1, 3, "asleep", {"auto_sleep"}),
            ("charging", True, 1, 3, "curl", set()),
            ("goal", True, 1, 3, "stand", {"auto_stretch"}),
            ("goal", False, 1, 3, "asleep", {"auto_sleep"}),
            ("goal", True, 6, 3, "rest", {"auto_shake"}),
            ("default", False, 6, 4, "asleep", {"auto_howl"}),
            ("charging", False, 6, 4, "curl", set()),
            ("low", False, 6, 4, "rest", set()),
        )
        for state, day, weather, moon, frame, events in cases:
            with self.subTest(state=state, day=day, weather=weather, moon=moon):
                settings = ["pose=auto", "live=FALSE", "secs=off", "moods=TRUE", "reactions=TRUE"]
                args = argparse.Namespace(state=state, ambient=False, night=False, taps=False,
                                          set=settings, src=[], lang="ru", weather=weather)
                r = measure.Probe(XML, args)
                r.sources.update({"WEATHER.IS_DAY": day, "WEATHER.CONDITION": weather, "MOON_PHASE_TYPE": moon})
                actual = r.render()
                self.assertEqual(r.summary()["second_refs"], 0)
                self.assertEqual(r.summary()["sweep_hz"], 0)
                self.assertIsNotNone(r.image("shadowcoat_" + frame), frame)
                self.assertEqual(set(r.animations), events)
                for name in events - {"seat_howl"}:
                    ctl = r.animations[name].find("AnimationController")
                    self.assertEqual(set(ctl.get("play").split()), {"ON_VISIBLE", "TAP"})
                    self.assertEqual((ctl.get("repeat"), ctl.get("loopCount")), ("FALSE", "1"))
                for (a, m), (b, n) in itertools.combinations(touch_masks(r), 2):
                    self.assertIsNone(ImageChops.logical_and(m, n).getbbox(), (a, b))

                option = r.root.find("Scene//ListOption[@id='auto']/Group[@name='companion_auto']/..")
                self.assertIsNotNone(option)
                if frame == "body":
                    still = [gen.img("body", "shadowcoat_body", 184, 264, 70, 120),
                             gen.img("eyes", "shadowcoat_eyes", 197, 281, 44, 21, tint=gen.EYE)]
                else:
                    still = [gen.img(frame, "shadowcoat_" + frame, 165, 264, 108, 120)]
                option[:] = [ET.fromstring(el.render()) for el in still]
                diff = ImageChops.difference(actual.convert("RGB"), r.render().convert("RGB"))
                self.assertIsNone(diff.getbbox(), frame)

    def test_no_hidden_effects(self):
        for pose in ("seated", "hood", "walk", "auto"):
            for level in (15, 30, 31):
                r = view("pose=" + pose, "glitch=TRUE", "digits=crt", "live=TRUE")
                r.sources["BATTERY_PERCENT"] = level
                r.render()
                self.assertFalse(r.hidden_settings)
                self.assertNotIn("glitch_burst", r.animations)
                if level <= 30:
                    self.assertFalse(r.animations, (pose, level, r.animations))
                else:
                    self.assertTrue(r.animations)
            settings = measure.flavor_sets(view().root, "saver")
            # «Эконом» задаёт свою позу. Проверяем и последующий ручной выбор.
            r = view("live=TRUE", *settings, "pose=" + pose)
            r.render()
            self.assertEqual(r.cfg_choice["pose"], pose)
            self.assertEqual(r.cfg_choice["live"], "FALSE")
            self.assertFalse(r.animations, (pose, r.animations))

    def test_animation_frames(self):
        for pose, name, minimum in (("walk", "stride", 9), ("seated", "seat_ears", 2),
                                    ("seated", "seat_blink", 3)):
            r = view("pose=" + pose)
            r.render()
            frames = r.animations[name].find("SequenceImages")
            pictures = set()
            for i in range(len(frames)):
                r.frame_indices[name] = i
                pictures.add(r.render().crop((160, 244, 278, 391)).tobytes())
            self.assertGreaterEqual(len(pictures), minimum, name)

    def test_nocturne_wake(self):
        opts = ["live=TRUE", "secs=smooth", *measure.flavor_sets(view().root, "nocturne")]
        _, r = measure.render(sets=opts, weather=6)
        wake = [name for name, a in r.animations.items()
                if "ON_VISIBLE" in a.find("AnimationController").get("play").split()]
        self.assertEqual(wake, ["auto_shake"])
        _, clear = measure.render(sets=opts, weather=1)
        self.assertIn("auto_glance", clear.animations)
        self.assertIn("auto_ears", clear.animations)
        self.assertEqual(r.summary()["second_refs"], 0)
        self.assertEqual(r.cfg_choice["live"], "FALSE")
        manual = view("pose=seated")
        manual.render()
        self.assertEqual(manual.animations["seat_ears"].find("AnimationController").get("play"), "TAP")
        self.assertLessEqual(max(float(v.get("duration")) + float(v.get("startOffset", "0"))
                                 for v in r.root.iter("Variant") if v.get("target") == "alpha"), 0.25)
        explicit = view("digits=signal")
        explicit.render()
        self.assertIn("glitch_burst", explicit.animations)

    def test_breath_keeps_feet_planted(self):
        r = view("live=TRUE", "secs=off", "wxbg=FALSE", "pose=seated")
        r.sources["SECOND"] = 0
        rest = r.render().convert("RGB")
        r.sources["SECOND"] = 3
        inhale = r.render().convert("RGB")
        changed = ImageChops.difference(rest, inhale).getbbox()
        self.assertIsNotNone(changed)
        x0, y0, x1, y1 = changed
        self.assertTrue(190 <= x0 < x1 <= 248 and 300 <= y0 < y1 <= 356, changed)
        r.sources["BATTERY_PERCENT"] = 30
        still = r.render()
        r.sources["SECOND"] = 0
        self.assertEqual(still.tobytes(), r.render().tobytes())

    def test_weather_seams(self):
        r = view("live=TRUE", "secs=off", "pose=off", "wxbg=TRUE")
        def frame(t):
            r.sources.update(SECOND_MILLISECOND=t, SECOND=int(t), MILLISECOND=round(t * 1000) % 1000)
            return r.render().convert("RGB")

        for condition in (3, 4, 5, 6, 7, 10, 11, 12, 13, 15):
            with self.subTest(condition=condition):
                r.sources["WEATHER.CONDITION"] = condition
                a, b = frame(59.999), frame(0.0)
                self.assertIsNone(ImageChops.difference(a, b).getbbox())
                self.assertIsNotNone(ImageChops.difference(b, frame(0.35)).getbbox())
        r.sources["WEATHER.CONDITION"] = 7
        sway = r.root.find(".//Group[@name='fx_snow']/Transform[@target='x']")
        positions = []
        for i in range(3601):
            r.sources["SECOND_MILLISECOND"] = (i % 3600) / 60
            positions.append(r.ev(sway.get("value")))
        self.assertLess(max(abs(a - b) for a, b in zip(positions, positions[1:])), .05)
        self.assertAlmostEqual(min(positions), -8)
        self.assertAlmostEqual(max(positions), 0)

    def test_sweep(self):
        _, p = measure.render(sets=["secs=smooth"])
        self.assertEqual(p.summary()["sweep_hz"], 15)
        hand = p.root.find(".//SecondHand")
        for axis, side in (("x", "width"), ("y", "height")):
            pivot = int(hand.get(axis)) + int(hand.get(side)) * float(hand.get("pivot" + axis.upper()))
            self.assertAlmostEqual(pivot, gen.C)
        for low, ambient in ((True, False), (False, True)):
            _, probe = measure.render(sets=["secs=smooth"], ambient=ambient, state="low" if low else "default")
            self.assertEqual(probe.summary()["sweep_hz"], 0)
        r = view("secs=smooth", "bg=clean", "wxbg=FALSE")
        for second, ms in [(0, 0), (15, 0), (30, 0), (45, 0), (59, 999)]:
            r.sources.update(SECOND=second, MILLISECOND=ms)
            frame = r.render()
            angle = math.radians((second + ms / 1000) * 6)
            x, y = round(gen.C + 205 * math.sin(angle)), round(gen.C - 205 * math.cos(angle))
            self.assertGreater(frame.crop((x-3, y-3, x+4, y+4)).getchannel("G").getextrema()[1], 120)

    def test_walk_cadence(self):
        r = view("pose=walk")
        r.render()
        seq = r.animations["stride"].find("SequenceImages")
        self.assertEqual(int(seq.get("frameRate")), 16)
        keys = [x.get("resource") for x in seq]
        self.assertEqual(keys[0], keys[-1])
        self.assertEqual(keys[1:9], keys[9:-1])
        self.assertEqual(len(set(keys[1:9])), 8)
        poses = [shadowcoat_poses.STAND, *shadowcoat_poses.STRIDE, *shadowcoat_poses.STRIDE, shadowcoat_poses.STAND]
        for left, right in zip(poses, poses[1:]):
            self.assertLessEqual(max(math.dist(a, b) for a, b in zip(left, right)), 3.2)
            self.assertGreaterEqual(sum(y == 54 for x, y in right), 2)

    def test_low_power_cutoff(self):
        for pose in gen.POSES:
            for strip in ("classic", "now"):
                with self.subTest(pose=pose, strip=strip):
                    _, p = measure.render(state="low", weather=9, sets=[
                        "live=TRUE", "secs=off", "strip=" + strip, "pose=" + pose])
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
        r = view("strip=hidden", "pose=quiet", "panel=FALSE", full=True)
        r.render()
        self.assertFalse(r.hidden_settings)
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

    def test_native_designs(self):
        names = {node.get("id"): node for node in view().root.iter("Flavor")}
        self.assertEqual(len(names), 20)
        self.assertEqual(len(gen.DESIGN_IDS), 7)
        frames = set()
        for fid, title in gen.DESIGN_IDS.items():
            with self.subTest(design=title):
                preset = names[fid]
                self.assertEqual(gen.STRINGS_RU[preset.get("displayName")], "CYBER " + title)
                selected = measure.flavor_sets(view().root, fid)
                keys = [x.split("=")[0] for x in selected]
                self.assertEqual(len(set(keys)), len(keys))
                self.assertNotIn("fallback", keys)
                if title not in ("Midnight", "Essential"):
                    self.assertNotIn("aod", keys)
                    self.assertEqual(view("aod=eco", *selected).cfg_choice["aod"], "eco")
                normal = view("live=TRUE", "secs=smooth", *selected)
                frame = normal.render().convert("RGB")
                frames.add(frame.tobytes())
                self.assertEqual(normal.cfg_choice["live"], "FALSE")
                self.assertEqual(normal.cfg_choice["secs"], "off")
                self.assertLessEqual(measure.lit_stats(frame)["oled_pct"], 10.5)
                for (a, m), (b, n) in itertools.combinations(touch_masks(normal), 2):
                    self.assertIsNone(ImageChops.logical_and(m, n).getbbox(), (a, b))
        self.assertEqual(len(frames), len(gen.DESIGN_IDS))

    def test_preset_matrix(self):
        for name, cfg in gen.FLAVORS:
            with self.subTest(preset=name):
                r = view(*(f"{k}={v}" for k, v in cfg.items()))
                self.assertFalse(r.hidden_settings)
                self.assertIsNotNone(r.render().convert("RGB").getbbox())

    def test_weather(self):
        no_wx = view(weather=False).render()
        for strip in ("now", "hours", "range", "compact"):
            self.assertEqual(no_wx.tobytes(), view("strip=" + strip, weather=False).render().tobytes())
        hourly = view("strip=hours")
        hourly.sources["WEATHER.HOURS.2.IS_AVAILABLE"] = False
        self.assertEqual(hourly.render().tobytes(), view("strip=now").render().tobytes())

    def test_saver(self):
        for shadow, panel, ambient in itertools.product(("seated", "hood"), ("TRUE", "FALSE"), (True, False)):
            settings = ["pose=" + shadow, "panel=" + panel, "live=TRUE", "secs=smooth"]
            settings += measure.flavor_sets(view().root, "saver")
            _, probe = measure.render(ambient, sets=settings, weather=9)
            self.assertEqual(probe.summary()["second_refs"], 0)
            self.assertEqual(probe.cfg_choice["live"], "FALSE")
            self.assertFalse(probe.animations)

    def test_ambient(self):
        for state in ("low", "charging", "goal", "default"):
            for shadow in ("seated", "hood"):
                r = view("pose=" + shadow, "aod=time", ambient=True, full=True, state=state)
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
            fps = int(seq.get("frameRate"))
            times = [10 * (round((i + 1) * 100 / fps) - round(i * 100 / fps)) for i in range(len(seq))]
            frames[0].save(folder / "stride.gif", save_all=True, append_images=frames[1:],
                           duration=times, optimize=False)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--out", type=Path)
    opt = cli.parse_args()
    if opt.out:
        export(opt.out)
    unittest.main(argv=["cyber_check"])
