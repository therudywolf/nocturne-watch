# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
# Required Notice: Copyright (c) 2026 Rudy Wolf (https://github.com/therudywolf)
# Required Notice: Original project: https://github.com/therudywolf/nocturne-watch
"""Копия XSD-схемы WFF, понятная валидатору XSD 1.0 из JDK.

    python -X utf8 tools/xsd_relax.py <documents/4> tools/out/wff-xsd-4

Официальная схема пользуется xs:all из XSD 1.1 (в расширениях типов и с
maxOccurs > 1). Здесь каждый xs:all становится xs:choice 0..unbounded:
проверка имён элементов, атрибутов, типов и перечислений остаётся, теряются
только ограничения «сколько раз» и «обязательно».
"""
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fsio  # noqa: E402

# <xs:all> и <xs:all minOccurs="0" ...>: атрибуты тоже бывают
ALL_OPEN = re.compile(r"<xs:all(?:\s[^>]*?)?(?<!/)>")


def main() -> None:
    fsio.utf8_stdio()
    if len(sys.argv) != 3:
        sys.exit("usage: python -X utf8 tools/xsd_relax.py <documents/4> <папка назначения>")
    src, dst = Path(sys.argv[1]), Path(sys.argv[2])
    if dst.exists():
        shutil.rmtree(dst)
    shutil.copytree(src, dst)
    n = 0
    for p in dst.rglob("*.xsd"):
        t = p.read_text(encoding="utf-8")
        t, k = ALL_OPEN.subn('<xs:choice minOccurs="0" maxOccurs="unbounded">', t)
        if k:
            t = t.replace("</xs:all>", "</xs:choice>")
            p.write_text(t, encoding="utf-8")
            n += k
    if n == 0:
        sys.exit(f"xsd_relax: в {src} не найдено ни одного <xs:all> — это не папка со схемой WFF "
                 "или схема уже изменилась; копия не годится для валидатора.")
    print(f"relaxed {n} xs:all ->", dst)


if __name__ == "__main__":
    main()
