# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
# Required Notice: Copyright (c) 2026 Rudy Wolf (https://github.com/therudywolf)
"""Запись «только если изменилось»: дата правки файла меняется вместе с содержимым.

versionCode циферблата — время самой свежей правки его ресурсов
(pusher/face/build.gradle.kts). Если генератор перезаписывает файл теми же байтами,
версия растёт без причины, и часы получают «обновление», в котором ничего нет.
"""
from __future__ import annotations

import io
import os
import shutil
import sys
from pathlib import Path


def utf8_stdio() -> None:
    """Вывод в UTF-8 независимо от локали консоли.

    Инструменты печатают кириллицу и знаки вроде «×» и «→». На Windows при перенаправлении
    вывода (в файл, в конвейер, в задачу редактора) Python берёт кодировку локали и падает
    с UnicodeEncodeError. Вызывать первой строкой main().
    """
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass


def adb_path() -> str:
    """Путь к adb: из PATH, из ANDROID_HOME / ANDROID_SDK_ROOT, из стандартного места SDK в Windows.

    Если ничего не нашлось, возвращает просто «adb»: запуск упадёт с понятной ошибкой
    «файл не найден», а не с путём, собранным из пустой переменной окружения.
    """
    found = shutil.which("adb")
    if found:
        return found
    name = "adb.exe" if os.name == "nt" else "adb"
    roots = [os.environ.get("ANDROID_HOME"), os.environ.get("ANDROID_SDK_ROOT")]
    if os.environ.get("LOCALAPPDATA"):
        roots.append(str(Path(os.environ["LOCALAPPDATA"]) / "Android" / "Sdk"))
    roots.append(str(Path.home() / "Android" / "Sdk"))
    roots.append(str(Path.home() / "Library" / "Android" / "sdk"))
    for root in roots:
        if root and (Path(root) / "platform-tools" / name).is_file():
            return str(Path(root) / "platform-tools" / name)
    return "adb"


def write_if_changed(path: Path, data: bytes) -> bool:
    """Пишет файл, только если его нет или содержимое другое. True — записал."""
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.is_file() and path.read_bytes() == data:
        return False
    path.write_bytes(data)
    return True


def png_bytes(im, **kw) -> bytes:
    buf = io.BytesIO()
    im.save(buf, format="PNG", **kw)
    return buf.getvalue()
