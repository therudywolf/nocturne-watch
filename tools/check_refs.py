# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
# Required Notice: Copyright (c) 2026 Rudy Wolf (https://github.com/therudywolf)
# Required Notice: Original project: https://github.com/therudywolf/nocturne-watch
"""Проверка того, чего не видит XSD: ссылки, настройки и ограничения рантайма.

    python tools/check_refs.py

XSD проверяет форму документа, но не то, что ресурс с таким именем есть в пакете:
опечатка в имени картинки на часах — просто пустое место. Обратное — файл, на который
никто не ссылается, — тоже ошибка: картинка занимает память часов (w·h·4 байт), даже
если её не видно.

Здесь же — правила, за которые на часах платят падением или тихой поломкой:
  * настройка внутри варианта другой настройки роняет редактор Samsung;
  * [CONFIGURATION.x] == "значение" с опечаткой в значении всегда ложно и молчит;
  * сравнение списочной настройки в выражении на часах не проверялось — пока его нет
    в списке PROVEN_LIST_COMPARES, оно считается ошибкой;
  * идентификаторы выпущенных настроек и вариантов нельзя менять: по ним часы помнят
    выбор хозяина (tools/released.json).
"""
from __future__ import annotations

import json
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

from fsio import utf8_stdio

ROOT = Path(__file__).resolve().parent.parent
MODULE = ROOT / "watchface" / "src" / "main"
RES = MODULE / "res"

CONFIG_TAGS = ("ListConfiguration", "BooleanConfiguration", "ColorConfiguration")
# Пределы WFF v5. Flavors тоже занимает одну позицию.
MAX_CONFIGS, MAX_OPTIONS, MAX_FLAVORS, MAX_COLORS, MAX_SLOTS = 20, 100, 20, 5, 8
# Сравнения списочных настроек в выражениях, проверенные на часах: (id настройки, значение).
# Логические ([CONFIGURATION.glitch] == "TRUE") проверены и разрешены всегда.
PROVEN_LIST_COMPARES: set[tuple[str, str]] = set()

COMPARE = re.compile(r'\[CONFIGURATION\.(\w+)\]\s*(?:==|!=)\s*"([^"]*)"')
COLOR_INDEX = re.compile(r"\[CONFIGURATION\.(\w+)\.(\d+)\]")
ANY_CONFIG = re.compile(r"\[CONFIGURATION\.(\w+)")


def string_names(path: Path) -> list[str]:
    return re.findall(r'<string name="([^"]+)"', path.read_text("utf-8")) if path.is_file() else []


def expressions(root: ET.Element):
    """Все места, где бывают выражения: атрибуты и текст <Expression>."""
    for el in root.iter():
        for key, value in el.attrib.items():
            if "[" in value:
                yield el, key, value
        if el.tag == "Expression" and el.text:
            yield el, "text", el.text


def check_style_compatibility(uc, released):
    """Проверка межверсионных ограничений, которых нет в XSD."""
    problems = []
    owners = [c.get("id") for c in uc.findall("ListConfiguration")
              if c.find("ListOption[@complicationSlotIds]") is not None]
    if len(owners) > 1:
        problems.append(f"Несколько независимых настроек слотов: {owners}")
    kinds = {c.get("id"): c.tag for c in uc if c.tag in CONFIG_TAGS}
    for cid, spec in released.get("retired", {}).items():
        if cid in kinds:
            problems.append(f"Нельзя повторно использовать {cid}: в выпущенных версиях менялся тип")
        if kinds.get(spec["replacement"]) != "ListConfiguration":
            problems.append(f"Нет списка замены для {cid}")
    for cid, released_type in released.get("types", {}).items():
        if kinds.get(cid) != released_type:
            problems.append(f"Изменён тип {cid}: ожидался {released_type}, получен {kinds.get(cid)}")
    return problems


def main() -> int:
    utf8_stdio()
    root = ET.parse(RES / "raw" / "watchface.xml").getroot()
    scene = root.find("Scene")
    drawables = {p.stem for p in (RES / "drawable").glob("*.png")}
    fonts = {p.stem for p in (RES / "font").glob("*.ttf")}
    bitmap_fonts = {f.get("name") for f in root.iter("BitmapFont") if f.get("name")}
    errors: list[str] = []
    err = errors.append
    android = "{http://schemas.android.com/apk/res/android}"
    manifest = ET.parse(MODULE / "AndroidManifest.xml")
    prop = manifest.find(f"application/property[@{android}name='com.google.wear.watchface.format.version']")
    if prop is None or prop.get(android + "value") != "5":
        err("CYBER требует Watch Face Format 5")

    # ── строки: английский по умолчанию (values/), русский — values-ru/ ──
    strings = string_names(RES / "values" / "strings.xml")
    strings_ru = string_names(RES / "values-ru" / "strings.xml")
    for name in sorted(set(strings) ^ set(strings_ru)):
        err(f"строка {name} есть не во всех языках (values/ и values-ru/)")
    for name in sorted({n for n in strings if strings.count(n) > 1}):
        err(f"строка {name} объявлена дважды")
    used_strings = {el.get("displayName") for el in root.iter() if el.get("displayName")}
    for extra in [MODULE / "AndroidManifest.xml", *sorted((RES / "xml").glob("*.xml"))]:
        used_strings |= set(re.findall(r"@string/(\w+)", extra.read_text("utf-8")))
    for name in sorted(used_strings - set(strings)):
        err(f"нет строки {name}")
    for name in sorted(set(strings) - used_strings):
        err(f"лишняя строка {name}: на неё никто не ссылается")

    # ── картинки и шрифты ──
    for el in root.iter():
        res = el.get("resource")
        if res and not res.startswith("[") and res not in drawables:
            err(f"{el.tag}: нет картинки {res}")
        if el.tag == "Font":
            fam = el.get("family")
            if fam != "SYNC_TO_DEVICE" and fam not in fonts:
                err(f"Font: нет шрифта {fam}")
        if el.tag == "BitmapFont" and el.get("family") and el.get("family") not in bitmap_fonts:
            err(f"BitmapFont: нет битмап-шрифта {el.get('family')}")
        if el.tag == "Flavor" and el.get("icon") and el.get("icon") not in drawables:
            err(f"Flavor: нет иконки {el.get('icon')}")
        # превью и замеры понимают только Variant по alpha; остальное на часах не проверялось
        if el.tag == "Variant" and (el.get("mode"), el.get("target")) != ("AMBIENT", "alpha"):
            err(f"Variant {el.get('mode')}/{el.get('target')}: проверен только AMBIENT/alpha")
    # лишнее: картинка или шрифт без ссылок лежит в памяти часов зря (preview.png — для выбора циферблата)
    refd = {el.get("resource") for el in root.iter() if el.get("resource")}
    refd |= {el.get("icon") for el in root.iter("Flavor") if el.get("icon")}   # иконки пресетов
    for name in sorted(drawables - refd - {"preview"}):
        err(f"лишняя картинка {name}.png: на неё никто не ссылается")
    fam_used = {el.get("family") for el in root.iter("Font")}
    for name in sorted(fonts - fam_used):
        err(f"лишний шрифт {name}.ttf: на него никто не ссылается")
    if "preview" not in drawables:
        err("нет drawable/preview.png")

    # ── слоты ──
    slots = [s.get("slotId") for s in root.iter("ComplicationSlot")]
    if len(slots) > MAX_SLOTS:
        err(f"слотов {len(slots)} > {MAX_SLOTS}")
    if len(set(slots)) != len(slots):
        err(f"повтор slotId: {slots}")

    # ── настройки: объявления ──
    uc = root.find("UserConfigurations")
    configs = [c for c in uc if c.tag in CONFIG_TAGS]
    kinds = {c.get("id"): c.tag for c in configs}
    options: dict[str, list[str]] = {}
    for c in configs:
        cid = c.get("id")
        if cid in options:
            err(f"настройка {cid} объявлена дважды")
        options[cid] = ["TRUE", "FALSE"] if c.tag == "BooleanConfiguration" else [o.get("id") for o in c]
        ids = options[cid]
        if len(set(ids)) != len(ids):
            err(f"{cid}: повтор id вариантов")
        if len(ids) > MAX_OPTIONS:
            err(f"{cid}: вариантов {len(ids)} > {MAX_OPTIONS}")
        if c.get("defaultValue") not in ids:
            err(f"{cid}: значения по умолчанию {c.get('defaultValue')!r} нет среди вариантов")
    if len(uc) > MAX_CONFIGS:
        err(f"настроек (вместе с пресетами) {len(uc)} > {MAX_CONFIGS}")
    parents: dict[str, str] = {}
    for cfg in uc.findall("ListConfiguration"):
        parent = cfg.get("id")
        for opt in cfg.findall("ListOption"):
            for key, valid in (("childSettingIds", kinds), ("complicationSlotIds", slots)):
                refs = opt.get(key, "").split()
                if len(refs) != len(set(refs)) or any(s not in valid for s in refs):
                    err(f"{parent}.{opt.get('id')}: неверные ссылки {key} {refs}")
            for child in opt.get("childSettingIds", "").split():
                if parents.setdefault(child, parent) != parent:
                    err(f"{child}: несколько родительских настроек")
    for cid in parents:
        ancestor = parents[cid]
        if ancestor in parents and parents[ancestor] in parents:
            err(f"{cid}: цикл или более двух уровней вложенности WFF 5")
    colors = {c.get("id"): [len(o.get("colors", "").split()) for o in c]
              for c in configs if c.tag == "ColorConfiguration"}
    for cid, counts in colors.items():
        if len(set(counts)) != 1:
            err(f"{cid}: у вариантов разное число цветов {sorted(set(counts))}")
        if max(counts) > MAX_COLORS:
            err(f"{cid}: в варианте {max(counts)} цветов, схема допускает не больше {MAX_COLORS}")
        for o in c_options(uc, cid):
            for col in o.get("colors", "").split():
                if not re.fullmatch(r"#[0-9A-Fa-f]{6}([0-9A-Fa-f]{2})?", col):
                    err(f"{cid}.{o.get('id')}: цвет {col!r} — не #RRGGBB")

    # ── пресеты ──
    flavors_el = uc.find("Flavors")
    flavor_ids = [f.get("id") for f in flavors_el] if flavors_el is not None else []
    if len(flavor_ids) > MAX_FLAVORS:
        err(f"пресетов {len(flavor_ids)} > {MAX_FLAVORS}")
    if len(set(flavor_ids)) != len(flavor_ids):
        err("повтор id пресетов")
    if flavors_el is not None and flavors_el.get("defaultValue") not in flavor_ids:
        err(f"пресета по умолчанию {flavors_el.get('defaultValue')!r} нет")
    for f in uc.iter("Flavor"):
        for cf in f.findall("Configuration"):
            if cf.get("id") not in options:
                err(f"Flavor {f.get('id')}: нет настройки {cf.get('id')}")
            elif cf.get("optionId") not in options[cf.get("id")]:
                err(f"Flavor {f.get('id')}: у {cf.get('id')} нет варианта {cf.get('optionId')}")

    # ── настройки в сцене ──
    for el in scene.iter():
        if el.tag not in ("ListConfiguration", "BooleanConfiguration"):
            continue
        cid = el.get("id")
        if cid not in options:
            err(f"{el.tag}: настройка {cid} не объявлена")
            continue
        if kinds[cid] != el.tag:
            err(f"{cid}: в сцене {el.tag}, объявлена как {kinds[cid]}")
        here = [o.get("id") for o in el]
        for oid in here:
            if oid not in options[cid]:
                err(f"{cid}: в сцене вариант {oid}, которого нет в объявлении")
        if len(set(here)) != len(here):
            err(f"{cid}: вариант в сцене повторяется")
        # у списка в сцене описаны все варианты (пустой — группой 1×1): пропущенный
        # вариант — это место, где после выбора ничего нет. Переключателю хватает одной ветки
        if el.tag == "ListConfiguration" and set(here) != set(options[cid]):
            err(f"{cid}: в сцене нет вариантов {sorted(set(options[cid]) - set(here))}")
        for o in el:
            if len(o) == 0:
                err(f"{cid}.{o.get('id')}: пустой вариант (нужен хотя бы один ребёнок)")

    # Настройка внутри варианта другой настройки роняет редактор Samsung при смене внешней
    # (рантайм com.samsung.wear.watchface.runtime, One UI 8: ConcurrentModificationException —
    # проверено на часах 2026-11-16: «Цифры» с глитчем внутри, «Живые эффекты» с секундами внутри)
    def nested(el, outer):
        for ch in el:
            if ch.tag in ("ListConfiguration", "BooleanConfiguration") and outer:
                err(f"{ch.tag} {ch.get('id')} вложена в вариант настройки {outer}: "
                    "смена внешней роняет редактор Samsung")
            nested(ch, ch.get("id") if ch.tag in ("ListConfiguration", "BooleanConfiguration") else outer)
    nested(scene, None)

    # ── настройки в выражениях ──
    for el, key, value in expressions(root):
        for cid in ANY_CONFIG.findall(value):
            if cid not in options:
                err(f"[CONFIGURATION.{cid}] не объявлена ({el.tag} {key})")
        for cid, literal in COMPARE.findall(value):
            if cid not in options:
                continue
            if literal not in options[cid]:
                err(f'[CONFIGURATION.{cid}] == "{literal}": такого варианта нет — условие всегда ложно')
            elif kinds[cid] == "ListConfiguration" and (cid, literal) not in PROVEN_LIST_COMPARES:
                err(f'[CONFIGURATION.{cid}] == "{literal}": сравнение списочной настройки в выражении '
                    "на часах не проверено (PROVEN_LIST_COMPARES)")
            elif kinds[cid] == "ColorConfiguration":
                err(f"[CONFIGURATION.{cid}]: цветовую настройку сравнивать нельзя, только брать цвет по номеру")
        for cid, index in COLOR_INDEX.findall(value):
            if cid in colors and int(index) >= min(colors[cid]):
                err(f"[CONFIGURATION.{cid}.{index}]: в палитре {min(colors[cid])} цветов")
            elif cid in options and cid not in colors:
                err(f"[CONFIGURATION.{cid}.{index}]: {cid} — не цветовая настройка")

    # ── выпущенные идентификаторы ──
    released = json.loads((ROOT / "tools" / "released.json").read_text("utf-8"))
    errors.extend(check_style_compatibility(uc, released))
    for cid, old in released["configurations"].items():
        if cid in released.get("retired", {}):
            continue
        if cid not in options:
            err(f"выпущенная настройка {cid} удалена: часы забудут выбор хозяина")
        elif options[cid][:len(old)] != old:
            err(f"{cid}: выпущенные варианты {old} должны идти первыми и в том же порядке, сейчас {options[cid]}")
    if flavor_ids[:len(released["flavors"])] != released["flavors"]:
        err(f"пресеты: выпущенные {released['flavors']} должны идти первыми и в том же порядке")
    for slot in released["slots"]:
        if slot not in slots:
            err(f"выпущенный слот {slot} удалён: часы забудут, что в нём стояло")

    for e in errors:
        print("ERROR", e)
    print(f"refs: {len(drawables)} картинок, {len(fonts)} шрифтов, {len(strings)} строк, {len(slots)} слотов, "
          f"{len(configs)} настроек, {len(flavor_ids)} пресетов — "
          + ("OK" if not errors else f"{len(errors)} ошибок"))
    return 1 if errors else 0


def c_options(uc: ET.Element, cid: str) -> list[ET.Element]:
    return [o for c in uc if c.get("id") == cid for o in c]


if __name__ == "__main__":
    sys.exit(main())
