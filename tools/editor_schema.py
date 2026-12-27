# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
# See NOTICE for the required attribution.
"""Страницы редактора циферблата по локальным XML-ресурсам."""
from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from pathlib import Path

RES = Path(__file__).resolve().parent.parent / "watchface" / "src" / "main" / "res"
XML = RES / "raw" / "watchface.xml"
STRINGS = RES / "values" / "strings.xml"


def configurations(selected=None) -> list[dict]:
    """Страницы редактора: настройки из watchface.xml по порядку, с названиями и числом вариантов."""
    names = dict(re.findall(r'<string name="([^"]+)">([^<]*)</string>', STRINGS.read_text(encoding="utf-8")))
    out = []
    uc = ET.parse(XML).getroot().find("UserConfigurations")
    selected = selected or {}
    choices = {c.get("id"): {o.get("id") for o in c.findall("ListOption")}
               for c in uc.findall("ListConfiguration")}
    for key, value in selected.items():
        if value not in choices.get(key, set()):
            raise ValueError(f"Недопустимый вариант списка {key}={value}")
    children, active = set(), set()
    for parent in uc.findall("ListConfiguration"):
        value = selected.get(parent.get("id"), parent.get("defaultValue"))
        for option in parent.findall("ListOption"):
            ids = option.get("childSettingIds", "").split()
            children.update(ids)
            if value == option.get("id"):
                active.update(ids)
    for c in uc:
        if c.tag == "Flavors" or c.get("id") in children - active:
            continue
        options = {"BooleanConfiguration": 2, "ListConfiguration": len(c.findall("ListOption"))}.get(c.tag)
        out.append({"id": c.get("id"), "name": names.get(c.get("displayName"), c.get("id")), "options": options})
    return out
