"""Keep independent order lines separate from their dimensions, tariffs and service modifiers."""

import re

from ..catalog.kb import KnowledgeBase
from ..catalog.matching import match_products
from ..catalog.text import normalize
from .extract import extract

_SEPARATOR = re.compile(r"(?:[;\n]+|(?<=[.!?])[^\S\n]+|\s+(?:а также|плюс|и(?: ещё| еще)?)\s+)", re.I)
_CONTINUATION = re.compile(r"^(?:сколько|како[йв]|итог|общая|за все|цена|прошу|подскажите|посчитайте|нужен расчет|"
                           r"размер|длина|ширина|количеств|без |с |по |"
                           r"\d+\s*(?:[xх×]|\s*(?:шт|детал)))")


def _independent_product(kb, text):
    terms = extract(text)
    return bool(terms.dimensions or terms.quantity) and match_products(kb, text).status == "exact"


def order_lines(kb: KnowledgeBase, text: str) -> list[str]:
    pieces = list(_SEPARATOR.finditer(text))
    if not pieces:
        return [text.strip()] if text.strip() else []
    start = 0
    lines = []
    for i, split in enumerate(pieces):
        left = text[start:split.start()].strip()
        right = text[split.end():pieces[i + 1].start() if i + 1 < len(pieces) else None].strip()
        if not left or not right:
            continue
        normalized = normalize(right)
        hard_break = ";" in split.group() or "\n" in split.group()
        if split.group().isspace() and not hard_break:
            # A sentence boundary alone does not separate the material from its dimensions
            # or quantity. Both sides must independently describe an identifiable order line.
            if not all(_independent_product(kb, part) for part in (left, right)):
                continue
        if _CONTINUATION.match(normalized) and not re.search(r"\b(?:стекл|зеркал|полкодержател)", normalized):
            continue
        if hard_break:
            # A bare service clause after a newline belongs to the preceding line.
            if extract(normalized).unknown_services:
                if match_products(kb, right).status == "not_found":
                    continue
        else:
            if re.match(r"^(?:при |за |по |в |на |еще |стоит|включ|скольк|не |его |ее |всех |все )", normalized):
                continue
            if not (match_products(kb, left).candidates and match_products(kb, right).candidates):
                continue
            if not (extract(left).dimensions or extract(left).quantity or extract(right).dimensions or extract(right).quantity):
                continue
        lines.append(left)
        start = split.end()
    last = text[start:].strip()
    if last:
        lines.append(last)
    return lines
