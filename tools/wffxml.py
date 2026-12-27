# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
# Required Notice: Copyright (c) 2026 Rudy Wolf (https://github.com/therudywolf)
# Required Notice: Original project: https://github.com/therudywolf/nocturne-watch
"""Крошечный построитель XML для Watch Face Format.

E("PartImage", x=0, y=0, width=10, height=10)[ E("Image", resource="a") ]

Смешанное содержимое (Template: текст + Parameter) печатается в одну строку:
в WFF пробелы внутри текстовых узлов становятся частью надписи.
"""
from __future__ import annotations

from typing import Iterable, List, Union
from xml.sax.saxutils import escape, quoteattr


class CData(str):
    """Текст, который пишется как <![CDATA[...]]>."""


# Элементы со смешанным содержимым: любой перенос строки внутри них рантайм
# может принять за часть надписи, поэтому они всегда печатаются в одну строку.
INLINE_TAGS = {"Text", "TextCircular", "Font", "BitmapFont", "Template", "Upper", "Lower",
               "OutGlow", "Shadow", "Outline", "Underline", "StrikeThrough", "Expression"}


class E:
    def __init__(self, tag: str, **attrs):
        self.tag = tag
        self.attrs = {k.rstrip("_"): v for k, v in attrs.items() if v is not None}
        self.children: List[Union["E", str]] = []

    def __getitem__(self, items) -> "E":
        if not isinstance(items, (list, tuple)):
            items = (items,)
        for it in _flatten(items):
            if it is None or it == "":
                continue
            self.children.append(it)
        return self

    def add(self, *items) -> "E":
        return self[items]

    def _open(self) -> str:
        a = "".join(f" {k}={quoteattr(_fmt(v))}" for k, v in self.attrs.items())
        return f"<{self.tag}{a}"

    def render(self, ind: int = 0, step: str = "  ") -> str:
        pad = step * ind
        if not self.children:
            return f"{pad}{self._open()}/>"
        mixed = any(isinstance(c, str) for c in self.children)
        if mixed or self.tag in INLINE_TAGS:
            return pad + self.inline()
        inner = "\n".join(c.render(ind + 1, step) for c in self.children)  # type: ignore[union-attr]
        return f"{pad}{self._open()}>\n{inner}\n{pad}</{self.tag}>"

    def inline(self) -> str:
        if not self.children:
            return f"{self._open()}/>"
        parts = []
        for c in self.children:
            if isinstance(c, CData):
                parts.append(f"<![CDATA[{c}]]>")
            elif isinstance(c, str):
                parts.append(escape(c))
            else:
                parts.append(c.inline())
        return f"{self._open()}>{''.join(parts)}</{self.tag}>"


def _fmt(v) -> str:
    if isinstance(v, bool):
        return "TRUE" if v else "FALSE"
    if isinstance(v, float):
        s = f"{v:.2f}".rstrip("0").rstrip(".")
        return s if s not in ("-0", "") else "0"
    return str(v)


def _flatten(items: Iterable):
    for it in items:
        if isinstance(it, (list, tuple)):
            yield from _flatten(it)
        else:
            yield it
