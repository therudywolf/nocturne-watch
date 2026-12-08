# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
# Required Notice: Copyright (c) 2026 Rudy Wolf (https://github.com/therudywolf)
"""Автотест настроек: проходит редактор циферблата на часах и переключает каждую настройку.

    python -X utf8 tools/editor_check.py [--serial IP:ПОРТ] [--pages digits,live] [--keep-shots]

Зачем. Рантайм Samsung падал целиком (ConcurrentModificationException), когда в
редакторе менялась настройка, внутри вариантов которой лежала другая. Статически это
ловит check_refs.py, а этот тест проверяет на живых часах, что смена КАЖДОЙ настройки
не роняет рантайм, и возвращает всё как было.

Как. Долгое нажатие на циферблат → «Настроить». Страницы редактора идут в порядке
UserConfigurations из watchface.xml. На каждой: шаг безелем к соседнему варианту
(input rotaryencoder), проверка — процесс рантайма тот же, редактор на экране, буфер
crash пуст, — и шаг обратно. В конце «Назад»: редактор сохраняет то же, что было.

Распознавания текста нет, страница и выбранный вариант узнаются по картинке: полоса
заголовков, столбик точек или образцов справа, подпись «Вкл./Выкл.» снизу. Число точек
сверяется с числом вариантов в XML — так тест замечает, что страницы сбились.
Всплывшее уведомление закрывает заголовок: тест ждёт, пока оно уйдёт.

Экран 438×438 (Galaxy Watch8 Classic 46 мм), координаты — под него. Сопряжение —
только руками (adb pair). Отчёт — tools/out/editor_check.md; в скриншотах (--keep-shots)
могут быть личные уведомления, поэтому tools/out в .gitignore.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import re
import subprocess
import sys
import time
import xml.etree.ElementTree as ET
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fsio  # noqa: E402
from device_check import ADB, OUT, RUNTIME, XML, adb, find_serial, focus  # noqa: E402

STRINGS = XML.parent.parent / "values" / "strings.xml"
EDITOR = "editor.EditorActivity"
CENTER = (219, 219)
CUSTOMIZE = (219, 372)                    # кнопка «Настроить» под циферблатом в карусели
TITLE_BAND = (60, 22, 380, 60)            # полоса с названиями страниц
# выбранный вариант: столбик точек/образцов правее превью и подпись под ним — в эти
# полосы не попадает само превью (в живом режиме оно может двигаться)
VALUE_BANDS = ((384, 110, 438, 330), (120, 384, 320, 424))
DOTS_COLUMN = (412, 432, 130, 310)        # x0, x1, y0, y1: точки-индикаторы вариантов
POPUP_PROBES = ((100, 64), (338, 64))     # у редактора здесь чёрный фон, у уведомления — плашка
# листание страниц капризно: один и тот же жест срабатывает не всегда — пробуем разные
SWIPES = ((400, 230, 60, 230, 500), (420, 219, 20, 219, 120), (410, 250, 40, 250, 300))
SETTLE = 2.5                              # после шага безелем: редактор перерисовывает превью


def key(serial, code: str) -> None:
    adb(serial, "shell", "input", "keyevent", code)


def shot(serial) -> Image.Image:
    data = subprocess.run([str(ADB), "-s", serial, "exec-out", "screencap", "-p"],
                          capture_output=True, timeout=40).stdout
    return Image.open(io.BytesIO(data)).convert("RGB")


def popup(im: Image.Image) -> bool:
    return all(sum(im.getpixel(p)) > 90 for p in POPUP_PROBES)


def clean_shot(serial) -> Image.Image:
    """Скриншот редактора без всплывшего уведомления (ждёт до ~30 с, пока оно уйдёт)."""
    im = None
    for _ in range(16):
        key(serial, "KEYCODE_WAKEUP")
        time.sleep(0.4)
        im = shot(serial)
        if not popup(im):
            break
        time.sleep(1.5)
    return im


def sig(im: Image.Image, boxes) -> str:
    h = hashlib.blake2s(digest_size=8)
    for box in boxes:
        h.update(im.crop(box).point(lambda v: v >> 4).tobytes())
    return h.hexdigest()[:10]


def dots(im: Image.Image) -> int:
    """Сколько точек в столбике вариантов (у списков и переключателей — по числу вариантов)."""
    x0, x1, y0, y1 = DOTS_COLUMN
    gray = im.convert("L")
    lit = [max(gray.getpixel((x, y)) for x in range(x0, x1)) > 90 for y in range(y0, y1)]
    return sum(1 for i in range(1, len(lit)) if lit[i] and not lit[i - 1])


def runtime_pid(serial) -> str:
    return adb(serial, "shell", "pidof", RUNTIME).strip()


def fatal(serial) -> str:
    """Первая строка падения из буфера crash (пусто — падений нет)."""
    lines = adb(serial, "logcat", "-b", "crash", "-d", "-v", "brief").splitlines()
    for i, ln in enumerate(lines):
        if "FATAL EXCEPTION" in ln:
            cause = next((x for x in lines[i + 1:i + 5] if "Exception" in x or "Error" in x), ln)
            return re.sub(r"^\S+\s*\(\s*\d+\):\s*", "", cause).strip()[:160]
    return ""


def alive(serial, pid0: str) -> str:
    """Пусто — рантайм жив и редактор на экране; иначе — что случилось."""
    crash = fatal(serial)
    if crash:
        return f"рантайм упал: {crash}"
    pid = runtime_pid(serial)
    if pid != pid0:
        return f"процесс рантайма сменился ({pid0} → {pid or 'нет'})"
    f = focus(serial)
    if EDITOR not in f:
        return f"редактор закрылся, на экране {f}"
    return ""


def open_editor(serial) -> bool:
    """Карусель циферблатов закрывается сама через несколько секунд — жмём «Настроить» сразу."""
    for _ in range(4):
        key(serial, "KEYCODE_WAKEUP")
        key(serial, "KEYCODE_HOME")
        time.sleep(2.0)
        adb(serial, "shell", "input", "swipe", *map(str, CENTER + CENTER), "1200")   # долгое нажатие
        time.sleep(1.2)
        adb(serial, "shell", "input", "tap", *map(str, CUSTOMIZE))
        time.sleep(3.5)
        if EDITOR in focus(serial):
            return True
    return False


def next_page(serial, title: str, seen: set[str]):
    """Листает до страницы с новым заголовком. None — не листается."""
    for i in range(9):
        adb(serial, "shell", "input", "swipe", *map(str, SWIPES[i % len(SWIPES)]))
        time.sleep(2.2)
        im = clean_shot(serial)
        t = sig(im, (TITLE_BAND,))
        if t != title and t not in seen:
            return t, im
    return None


def turn(serial, step: int) -> None:
    adb(serial, "shell", "input", "rotaryencoder", "scroll", "--axis", f"SCROLL,{step}")
    time.sleep(SETTLE)


def configurations() -> list[dict]:
    """Страницы редактора: настройки из watchface.xml по порядку, с названиями и числом вариантов."""
    names = dict(re.findall(r'<string name="([^"]+)">([^<]*)</string>', STRINGS.read_text(encoding="utf-8")))
    out = []
    for c in ET.parse(XML).getroot().find("UserConfigurations"):
        if c.tag == "Flavors":
            continue
        options = {"BooleanConfiguration": 2, "ListConfiguration": len(c.findall("ListOption"))}.get(c.tag)
        out.append({"id": c.get("id"), "name": names.get(c.get("displayName"), c.get("id")), "options": options})
    return out


def check_page(serial, cfg: dict, im: Image.Image, pid0: str) -> dict:
    """Шаг к соседнему варианту и обратно. Результат: изменилось ли, вернулось ли, что сломалось."""
    res = {"changed": False, "restored": True, "problem": ""}
    v0 = sig(im, VALUE_BANDS)
    for step in (-1, 1):                      # с крайнего варианта шаг в одну из сторон ничего не меняет
        turn(serial, step)
        res["problem"] = alive(serial, pid0)
        if res["problem"]:
            res["restored"] = False
            return res
        if sig(clean_shot(serial), VALUE_BANDS) != v0:
            res["changed"] = True
            turn(serial, -step)
            res["problem"] = alive(serial, pid0)
            res["restored"] = not res["problem"] and sig(clean_shot(serial), VALUE_BANDS) == v0
            return res
    return res


def main() -> int:
    fsio.utf8_stdio()
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--serial")
    ap.add_argument("--pages", help="через запятую id настроек, которые переключать (по умолчанию все)")
    ap.add_argument("--keep-shots", action="store_true", help="сохранять скриншоты страниц в tools/out")
    a = ap.parse_args()
    cfgs = configurations()
    wanted = set(a.pages.split(",")) if a.pages else {c["id"] for c in cfgs}
    unknown = wanted - {c["id"] for c in cfgs}
    if unknown:
        sys.exit(f"нет таких настроек: {', '.join(sorted(unknown))}")
    serial = find_serial(a.serial)
    OUT.mkdir(parents=True, exist_ok=True)

    adb(serial, "logcat", "-b", "crash", "-c")
    pid0 = runtime_pid(serial)
    if not pid0:
        sys.exit(f"процесс {RUNTIME} не найден — циферблат WFF не активен?")
    if not open_editor(serial):
        sys.exit("редактор не открылся: на часах должен быть активен NOCTURNE // CYBER, экран — разблокирован")

    rep = [f"# Настройки в редакторе — {time.strftime('%Y-%m-%d %H:%M')}", "",
           "| настройка | точек (ждём) | переключилась | вернулась | итог |", "|---|---|---|---|---|"]
    failed, broken_at, lost_at = 0, None, None
    im = clean_shot(serial)
    title, seen = sig(im, (TITLE_BAND,)), set()
    cfg = cfgs[0]
    try:
        for n, cfg in enumerate(cfgs):
            if n:
                moved = next_page(serial, title, seen)
                if moved is None:
                    rep.append(f"| {cfg['name']} | — | — | — | СТРАНИЦА НЕ ЛИСТАЕТСЯ |")
                    failed += 1
                    break
                seen.add(title)
                title, im = moved
            if a.keep_shots:
                im.save(OUT / f"editor_{n + 1}_{cfg['id']}.png")
            count = dots(im)
            expect = cfg["options"]
            if expect and count != expect:
                # не та страница — переключать вслепую нельзя: можно изменить чужую настройку
                rep.append(f"| {cfg['name']} | {count} ({expect}) | — | — | СТРАНИЦЫ СБИЛИСЬ |")
                failed += 1
                break
            if cfg["id"] not in wanted:
                rep.append(f"| {cfg['name']} | {count} ({expect or '—'}) | — | — | пропущена |")
                continue
            r = check_page(serial, cfg, im, pid0)
            verdict = "OK"
            if r["problem"]:
                verdict, broken_at = r["problem"], cfg
            elif not r["changed"]:
                verdict = "не переключилась"
            elif not r["restored"]:
                verdict = "НЕ ВЕРНУЛАСЬ — проверь её на часах"
            if verdict != "OK":
                failed += 1
            rep.append(f"| {cfg['name']} | {count} ({expect or '—'}) | {'да' if r['changed'] else 'нет'} | "
                       f"{'да' if r['restored'] else 'НЕТ'} | {verdict} |")
            print(f"{cfg['id']:8s} {verdict}")
            if r["problem"]:
                break
    except (subprocess.TimeoutExpired, OSError) as e:
        # часы ушли из сети посреди страницы: отчёт всё равно нужен — настройка могла остаться изменённой
        lost_at, failed = cfg, failed + 1
        rep.append(f"| {cfg['name']} | — | — | — | СВЯЗЬ С ЧАСАМИ ПРОПАЛА ({type(e).__name__}) |")

    end = ""
    if lost_at is None:
        try:
            if broken_at is None:
                key(serial, "KEYCODE_BACK")            # выход из редактора; значения те же, что были
                time.sleep(2.0)
            key(serial, "KEYCODE_HOME")
            time.sleep(2.0)
            end = fatal(serial)
            rep += ["", f"Рантайм: процесс {pid0} → {runtime_pid(serial) or 'нет'}; "
                        f"падения в буфере crash: {end or 'нет'}"]
        except (subprocess.TimeoutExpired, OSError) as e:
            lost_at, failed = cfg, failed + 1
            rep += ["", f"Связь с часами пропала при выходе из редактора ({type(e).__name__})."]
    if broken_at:
        rep.append(f"Тест остановлен на «{broken_at['name']}»: она могла остаться изменённой — проверь на часах.")
    if lost_at:
        rep += ["", f"Связь пропала на «{lost_at['name']}»: редактор мог остаться открытым, а настройка — "
                    "изменённой. Проверь на часах и закрой редактор кнопкой «Назад»."]
    (OUT / "editor_check.md").write_text("\n".join(rep) + "\n", encoding="utf-8")
    print("\n".join(rep[2:]))
    print(f"отчёт -> {OUT / 'editor_check.md'}; проблем: {failed}")
    return 1 if failed or end else 0


if __name__ == "__main__":
    sys.exit(main())
