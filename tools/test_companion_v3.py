# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
# Required Notice: Copyright (c) 2026 Rudy Wolf (https://github.com/therudywolf)
# Required Notice: Original project: https://github.com/therudywolf/nocturne-watch
"""Локальная проверка auto без записи XML/PNG. python -B tools/test_companion_v3.py"""
from __future__ import annotations

import argparse
import hashlib
import unittest
from io import BytesIO

from PIL import Image

import companion_v3
import gen_watchface as g
import preview
import shadowcoat
import shadowcoat_poses as poses


class Companion(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.frames = poses.layers()
        cls.resources = {f"shadowcoat_{k}": v for k, v in
                         (dict(shadowcoat.packed_layers()) | cls.frames).items()}
        auto = companion_v3.adaptive(g, lambda: g.motion(g.seated), g.profile)
        cls.xml = g.E("WatchFace", width=438, height=438)[
            g.user_configurations(), g.E("Scene")[auto]].render().encode()

    def view(self, *, charge=False, level=76, day=True, weather=1, moon=3, goal=77,
             moods=True, react=True, ambient=False, hour=10, live=False):
        args = argparse.Namespace(state="default", weather=None, night=False, ambient=ambient,
                                  taps=False, resample=Image.Resampling.BOX)
        r = preview.Renderer(BytesIO(self.xml), args)
        r.img_cache.update(self.resources)
        r.cfg_choice.update(moods=str(moods).upper(), reactions=str(react).upper(), live=str(live).upper())
        r.sources.update({"WEATHER.IS_AVAILABLE": weather is not None, "WEATHER.IS_DAY": day,
                          "WEATHER.CONDITION": 6 if weather is None else weather, "HOUR_0_23": hour,
                          "MOON_PHASE_TYPE": moon, "BATTERY_PERCENT": level, "BATTERY_CHARGING_STATUS": charge,
                          "STEP_PERCENT": goal})
        return r

    def check_frame(self, r):
        im = r.render().convert("RGB")
        x, y, right, bottom = im.getbbox()
        self.assertTrue(165 <= x < right <= 273 and 264 <= y < bottom <= 384, im.getbbox())
        for x, y, w, h, *_ in r.taps:
            self.assertTrue(165 <= x < x + w <= 273 and 264 <= y < y + h <= 384, r.taps)
        return im.crop((165, 264, 273, 384)).tobytes()

    def test_art(self):
        old = ["rest", "stand", *(f"walk{i}" for i in range(8)), "ears1", "ears2"]
        digest = hashlib.sha256(b"".join(self.frames[key].tobytes() for key in old))
        self.assertEqual(digest.hexdigest(), "95276707e8f2e6978e7c424c170e0aa1c8a62d437b56e290817f6d5f6960e149")
        poses._check_stride(self.frames)
        new = {k: v for k, v in self.frames.items() if k not in old}
        self.assertLessEqual(sum(len(im.tobytes()) for im in new.values()), 110 * 1024)
        self.assertEqual(len({im.tobytes() for im in new.values()}), len(new))
        for name, im in new.items():
            self.assertEqual(im.mode, "RGBA")
            self.assertEqual(im.size, (26, 13) if name.startswith("look") else (54, 60))
            self.assertIsNotNone(im.getbbox())
            self.assertIn(f'shadowcoat_{name}"'.encode(), self.xml)

    def test_contract(self):
        original = g.motion(g.seated)
        before = original.render()
        part = companion_v3.adaptive(g, lambda: original, g.profile).render()
        self.assertEqual(before, original.render())
        self.assertNotRegex(part, r"<(?:List|Boolean|Color)Configuration")
        # Вычитаем уже существующее дыхание Live сидящего волка.
        self.assertEqual(part.count("[SECOND]"), before.count("[SECOND]"))
        self.assertNotRegex(part, r"MILLISECOND|HEART_RATE|ACCELEROMETER|Gyro")
        scene = self.view().root.find("Scene")
        for el in scene.iter("Image"):
            self.assertIn(el.get("resource"), self.resources)
        for el in scene.iter("PartAnimatedImage"):
            ctl, seq = el.find("AnimationController"), el.find("SequenceImages")
            self.assertEqual((ctl.get("repeat"), ctl.get("loopCount"), seq.get("loopCount")), ("FALSE", "1", "1"))
            if el.get("name").startswith("auto_"):
                self.assertEqual(set(ctl.get("play").split()), {"ON_VISIBLE", "TAP"})
                self.assertEqual(ctl.get("beforePlaying"), ctl.get("afterPlaying"))
                self.assertLessEqual(len(seq) / int(seq.get("frameRate")), 2)

    def test_events(self):
        for args, name, minimum in [
                ({}, "auto_glance", 5), ({"live": True}, "auto_ears", 2),
                ({"day": False}, "auto_sleep", 2), ({"day": False, "moon": 4}, "auto_howl", 5),
                ({"weather": 6, "goal": 100}, "auto_shake", 3), ({"goal": 100}, "auto_stretch", 11)]:
            with self.subTest(name=name):
                r = self.view(**args)
                idle = self.check_frame(r)
                seq = r.animations[name].find("SequenceImages")
                frames = set()
                for i in range(len(seq)):
                    r.frame_indices[name] = i
                    frames.add(self.check_frame(r))
                self.assertGreaterEqual(len(frames), minimum)
                r.frame_indices.clear()
                self.assertEqual(self.check_frame(r), idle)
                if name == "auto_stretch":
                    walk = [x.get("resource") for x in seq if x.get("resource").startswith("shadowcoat_walk")]
                    self.assertEqual(walk, [f"shadowcoat_walk{i}" for i in range(8)] * 2)

    def test_priority_and_gates(self):
        for args, pose in [
                ({"level": 15, "moon": 4, "day": False}, "rest"),
                ({"charge": True, "level": 9, "day": False, "moon": 4}, "curl"),
                ({"charge": True, "moods": False}, "rest"),
                ({"level": 30, "day": False}, "asleep"),
                ({"day": False, "moods": False}, "rest"),
                ({"goal": 100, "level": 30}, "stand"),
                ({"goal": 100, "react": False, "weather": 6}, "stand")]:
            with self.subTest(args=args):
                r = self.view(**args)
                expected = self.frames[pose].resize((108, 120), Image.Resampling.NEAREST).convert("RGB")
                self.assertEqual(self.check_frame(r), expected.tobytes())
                self.assertFalse(r.animations)
        for args in ({"level": 30}, {"react": False}, {"level": 15, "weather": 4}):
            r = self.view(**args)
            self.check_frame(r)
            self.assertFalse(r.animations)
        for args in ({"moods": False, "goal": 100}, {"moods": False, "weather": 6}):
            r = self.view(**args)
            self.check_frame(r)
            self.assertEqual(set(r.animations), {"seat_blink", "seat_ears", "seat_howl"})

    def test_weather_fallback_and_ambient(self):
        for args, event in [
                ({"hour": 22, "weather": None}, "auto_sleep"), ({"hour": 6, "weather": None}, "auto_sleep"),
                ({"hour": 7, "weather": None}, "auto_glance"), ({"hour": 22, "moon": 4}, "auto_glance"),
                ({"day": False, "goal": 100, "weather": 6}, "auto_sleep"),
                ({"weather": 4, "level": 31}, "auto_shake"), ({"weather": 12}, "auto_shake"),
                ({"weather": 7, "goal": 99}, "auto_glance")]:
            with self.subTest(args=args):
                r = self.view(**args)
                self.check_frame(r)
                self.assertIn(event, r.animations)
        for args in ({}, {"charge": True}, {"day": False, "moon": 4}, {"goal": 100}, {"weather": 6}):
            r = self.view(ambient=True, live=True, **args)
            self.assertIsNone(r.render().convert("RGB").getbbox())
            self.assertFalse(r.animations or r.taps)


if __name__ == "__main__":
    unittest.main()
