# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
# Required Notice: Copyright (c) 2026 Rudy Wolf (https://github.com/therudywolf)
"""Автотест на живых часах: скриншоты, тапы по всем зонам, ошибки рантайма.

    python -X utf8 tools/device_check.py [--serial IP:ПОРТ] [--no-taps] [--shots 3]

Проверяет циферблат, который стоит на часах (ставит его push.ps1 -Install).

Тап-зоны берутся из сгенерированного watchface.xml — группы с Launch и слоты
усложнений, — поэтому тест не отстаёт от раскладки. После каждого тапа
смотрим, какое окно открылось, и возвращаемся на циферблат кнопкой «Домой».
Часы ищутся сами (adb devices, затем mDNS _adb-tls-connect). Сопряжение —
только руками (adb pair), скрипт кодов не вводит.

Отчёт — tools/out/device_check.md, скриншоты — tools/out/check_*.png. В них
личные данные (события календаря), поэтому tools/out в .gitignore.
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
import time
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fsio  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
ADB = fsio.adb_path()
XML = ROOT / "watchface" / "src" / "main" / "res" / "raw" / "watchface.xml"
OUT = ROOT / "tools" / "out"
PUSHED = "com.therudywolf.nocturne.pusher.watchfacepush.cyber"  # ставится Watch Face Push
RUNTIME = "com.samsung.wear.watchface.runtime"
HOME_HINTS = ("wearable.sysui", "watchface", "clockwork.home", "wearable.app")
# шум рантайма Samsung, не связанный с циферблатом (утечка приёмника при
# переустановке пакета, декодер HWUI, пустые иконки ещё не выбранных слотов)
NOISE = ("HWUI", "Path is empty", "FrameTimer", "\tat ", ": \tat ", "IntentReceiverLeaked",
         "has leaked IntentReceiver",
         # редактор настроек Samsung не отвязывает свою службу — к циферблату это не относится
         "ServiceConnectionLeaked", "has leaked ServiceConnection")


def adb(serial, *args, timeout=60) -> str:
    cmd = [str(ADB)] + (["-s", serial] if serial else []) + list(args)
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
    return (r.stdout or "") + (r.stderr or "")


def connect(address: str) -> bool:
    """adb connect; False — часы не ответили (спят, отладка выключена, сменился порт)."""
    try:
        adb(None, "connect", address, timeout=12)
        return adb(address, "get-state", timeout=12).strip() == "device"
    except subprocess.TimeoutExpired:
        return False


def find_serial(given: str | None) -> str:
    if given:
        if connect(given):
            return given
        sys.exit(f"Часы {given} не отвечают: включи «Отладку по Wi-Fi» и проверь порт (он меняется при "
                 "каждом включении); если сопряжение слетело — adb pair.")
    for ln in adb(None, "devices").splitlines()[1:]:
        if ln.strip().endswith("device") and ":" in ln:
            return ln.split()[0]
    m = re.search(r"_adb-tls-connect\._tcp\s+(\S+)", adb(None, "mdns", "services"))
    if m and connect(m.group(1)):
        return m.group(1)
    sys.exit("Часов нет в сети: включи на часах «Отладку по Wi-Fi» (Параметры разработчика).")


def tap_targets() -> list[tuple[str, int, int]]:
    """Центры зон касания из watchface.xml (координаты холста = пиксели экрана)."""
    scene = ET.parse(XML).getroot().find("Scene")
    out: list[tuple[str, int, int]] = []

    def walk(el, ox, oy):
        for ch in el:
            if ch.tag == "Group":
                x, y = ox + int(ch.get("x", 0)), oy + int(ch.get("y", 0))
                launch = ch.find("Launch")
                if launch is not None:
                    out.append((launch.get("target").split("/")[-1].split(".")[-1],
                                x + int(ch.get("width")) // 2, y + int(ch.get("height")) // 2))
                walk(ch, x, y)
            elif ch.tag in ("ListConfiguration", "BooleanConfiguration", "ListOption", "BooleanOption",
                            "Condition", "Compare", "Default"):
                walk(ch, ox, oy)
            elif ch.tag == "ComplicationSlot":
                b = next((e for e in ch if e.tag.startswith("Bounding")), None)
                sx, sy = ox + int(ch.get("x")), oy + int(ch.get("y"))
                if b is not None and b.tag == "BoundingArc":
                    r = float(b.get("width")) / 2 - float(b.get("thickness")) / 2
                    out.append((f"slot{ch.get('slotId')}", int(sx + float(b.get("centerX"))),
                                int(sy + float(b.get("centerY")) - r)))
                else:
                    out.append((f"slot{ch.get('slotId')}", sx + int(ch.get("width")) // 2,
                                sy + int(ch.get("height")) // 2))

    walk(scene, 0, 0)
    seen, uniq = set(), []
    for name, x, y in out:
        if (name, x, y) not in seen:
            seen.add((name, x, y))
            uniq.append((name, x, y))
    return uniq


def focus(serial) -> str:
    m = re.search(r"mCurrentFocus=Window\{\S+ \S+ ([^}\s]+)", adb(serial, "shell", "dumpsys", "window"))
    return m.group(1) if m else "?"


def main() -> int:
    fsio.utf8_stdio()
    ap = argparse.ArgumentParser()
    ap.add_argument("--serial")
    ap.add_argument("--package", default=PUSHED, help="пакет циферблата на часах")
    ap.add_argument("--no-taps", action="store_true")
    ap.add_argument("--shots", type=int, default=3)
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    s = find_serial(a.serial)
    rep = [f"# Проверка на часах — {time.strftime('%Y-%m-%d %H:%M')}", ""]
    props = adb(s, "shell", "getprop ro.product.model; getprop ro.build.version.sdk; getprop ro.build.version.oneui")
    model, sdk, oneui = (props.split() + ["?", "?", "?"])[:3]
    rep.append(f"Часы: {model}, SDK {sdk}, One UI {oneui}, adb {s}")
    ver = re.search(r"versionName=(\S+)", adb(s, "shell", "dumpsys", "package", a.package))
    rep.append(f"Циферблат: {a.package} {ver.group(1) if ver else '(не установлен)'}")
    # после установки рантайм несколько секунд перезагружает циферблат — ждём
    active = False
    for _ in range(8):
        active = f"Resource only package name {a.package}" in adb(s, "shell", "dumpsys", "activity", "service",
                                                                   RUNTIME)
        if active:
            break
        time.sleep(2)
    rep.append(f"Циферблат активен: {'да' if active else 'НЕТ — выбери NOCTURNE // CYBER на часах'}")
    rep.append("")

    adb(s, "shell", "input", "keyevent", "KEYCODE_WAKEUP")
    time.sleep(2)
    for i in range(a.shots):
        data = subprocess.run([str(ADB), "-s", s, "exec-out", "screencap", "-p"], capture_output=True).stdout
        (OUT / f"check_{i + 1}.png").write_bytes(data)
        time.sleep(0.8)
    rep.append(f"Скриншоты: tools/out/check_1..{a.shots}.png")
    rep.append("")

    failed = warned = 0
    if not a.no_taps and active:
        rep += ["| зона | x,y | открылось |", "|---|---|---|"]
        for name, x, y in tap_targets():
            adb(s, "shell", "input", "keyevent", "KEYCODE_WAKEUP")
            time.sleep(1.2)
            adb(s, "shell", "input", "tap", str(x), str(y))
            # медленные приложения (Samsung Weather) открываются дольше 2 с: ждём до 6 с,
            # иначе окно всплывёт уже после «Домой» и припишется следующей зоне
            f, t0 = "?", time.time()
            while time.time() - t0 < 6:
                time.sleep(0.8)
                f = focus(s)
                if f != "?" and not any(h in f for h in HOME_HINTS):
                    break
            opened = f != "?" and not any(h in f for h in HOME_HINTS)
            if not opened:
                if name.startswith("slot"):
                    warned += 1          # слот без выбранного усложнения ничего не открывает
                else:
                    failed += 1
            rep.append(f"| {name} | {x},{y} | {f if opened else '— (осталось на циферблате)'} |")
            print(f"{name:28s} ({x:3d},{y:3d}) -> {f}")
            adb(s, "shell", "input", "keyevent", "KEYCODE_HOME")
            time.sleep(1.5)
        rep.append("")

    log = adb(s, "shell", f"pid=$(pidof {RUNTIME}); logcat -d -v brief --pid=$pid")
    errs = [ln for ln in log.splitlines() if ln.startswith("E/") and not any(n in ln for n in NOISE)]
    rep.append(f"Ошибки рантайма (без известного шума): {len(errs)}")
    rep += [f"    {ln[:160]}" for ln in errs[-12:]]
    (OUT / "device_check.md").write_text("\n".join(rep) + "\n", encoding="utf-8")
    print("\n".join(rep[:6]))
    print(f"отчёт -> {OUT / 'device_check.md'}; не открылось: {failed}; слоты без окна (не ошибка): {warned}; "
          f"ошибок рантайма: {len(errs)}")
    if not active:
        print("ОШИБКА: циферблат не активен на часах")
    return 1 if failed or not active or errs else 0


if __name__ == "__main__":
    sys.exit(main())
