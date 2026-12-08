# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
# Required Notice: Copyright (c) 2026 Rudy Wolf (https://github.com/therudywolf)
"""Замер рантайма циферблата на живых часах по ADB: кадры/с, CPU, память GPU и процесса.

    python -X utf8 tools/watch_perf.py [--serial <WATCH_IP>:<ПОРТ>] [--secs 24] [--label новый]

Чтобы цифры были честными, нужный циферблат должен быть активным и на экране (не
приложение поверх него). Скрипт только читает (dumpsys, /proc) и раз в 4 секунды «будит»
экран клавишей WAKEUP. Варианты сравнивайте подряд: погода и события календаря меняют
картинку и нагрузку (дождь — это ещё слой, который крутится каждый кадр).

Рантайм Samsung (com.samsung.wear.watchface.runtime) рисует через Skia/Vulkan, поэтому
`dumpsys gfxinfo` считает его кадры, а в «GPU Caches» видно, сколько держат картинки
(Image) и слои под прозрачность, маски и тонировку (Scratch).
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fsio  # noqa: E402

ADB = fsio.adb_path()
PKG = "com.samsung.wear.watchface.runtime"


def sh(serial: str, cmd: str) -> str:
    r = subprocess.run([ADB, "-s", serial, "shell", cmd], capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=90)
    return r.stdout.replace("\r", "")


def frames(serial: str) -> int:
    m = re.search(r"Total frames rendered:\s*(\d+)", sh(serial, f"dumpsys gfxinfo {PKG}"))
    return int(m.group(1)) if m else 0


def cpu_ticks(serial: str, pid: str) -> int:
    raw = sh(serial, f"cat /proc/{pid}/stat")
    # имя процесса (comm) в скобках может содержать пробелы: поля считаем после последней «)»
    f = raw[raw.rindex(")") + 1:].split()
    return int(f[11]) + int(f[12])            # utime + stime (поля 14 и 15 файла), тики по 10 мс


def only_device() -> str:
    """Единственное устройство из «adb devices»; иначе — остановка с понятным сообщением."""
    r = subprocess.run([ADB, "devices"], capture_output=True, text=True, encoding="utf-8",
                       errors="replace", timeout=30)
    devs = [ln.split()[0] for ln in r.stdout.splitlines()[1:] if ln.strip().endswith("device")]
    if len(devs) == 1:
        return devs[0]
    raise SystemExit("В «adb devices» " + ("нет устройств: подключи часы (adb connect <WATCH_IP>:<ПОРТ>)"
                                           if not devs else f"несколько устройств ({', '.join(devs)})")
                     + " — укажи --serial.")


def main() -> None:
    fsio.utf8_stdio()
    ap = argparse.ArgumentParser()
    ap.add_argument("--serial", help="адрес часов (adb devices); если не указан — единственное устройство")
    ap.add_argument("--secs", type=int, default=24, help="длина окна замера")
    ap.add_argument("--label", default="замер")
    a = ap.parse_args()
    if not a.serial:
        a.serial = only_device()

    pids = sh(a.serial, f"pidof {PKG}").split()
    pid = pids[0] if pids else ""             # pidof может вернуть несколько pid — берём первый
    if not pid:
        raise SystemExit(f"процесс {PKG} не найден — циферблат не запущен?")
    wake = lambda: sh(a.serial, "input keyevent KEYCODE_WAKEUP")      # noqa: E731
    wake()
    time.sleep(4)
    wake()
    sh(a.serial, f"dumpsys gfxinfo {PKG} reset")
    f0, c0, t0 = frames(a.serial), cpu_ticks(a.serial, pid), time.time()
    for _ in range(max(1, a.secs // 4)):
        time.sleep(4)
        wake()
    f1, c1, t1 = frames(a.serial), cpu_ticks(a.serial, pid), time.time()
    dt = t1 - t0
    print(f"[{a.label}] окно {dt:.1f} с: кадров {f1 - f0} → {(f1 - f0) / dt:.1f} кадр/с; "
          f"CPU {(c1 - c0) / 100:.1f} с → {(c1 - c0) / 100 / dt * 100:.0f}% одного ядра")

    gfx = sh(a.serial, f"dumpsys gfxinfo {PKG}")
    for key in ("50th percentile", "90th percentile"):
        m = re.search(key + r":\s*(\S+)", gfx)
        print(f"  время кадра, {key}: {m.group(1) if m else '?'}")
    parts = []
    for title, section in (("картинки", "Image"), ("слои под прозрачность/маски", "Scratch")):
        m = re.search(section + r":\s*\n\s*Surface:\s*([\d.]+ \w+) \((\d+) entr", gfx)
        if m:
            parts.append(f"{title} {m.group(1)} ({m.group(2)} шт.)")
    if parts:
        print("  GPU: " + ", ".join(parts))
    mem = sh(a.serial, f"dumpsys meminfo {PKG}")
    m = re.search(r"TOTAL PSS:\s*(\d+)\s+TOTAL RSS:\s*(\d+)", mem)
    if m:
        print(f"  память процесса: PSS {int(m.group(1)) / 1024:.1f} МБ, RSS {int(m.group(2)) / 1024:.1f} МБ")


if __name__ == "__main__":
    main()
