"""Source spans shared by decimal amount and dimension parsing, before Unicode normalization."""

import re
import unicodedata
from collections.abc import Iterator

from ..catalog.text import normalize

DECIMAL_TOKEN = re.compile(r"(?:[+\-−]\s*)?(?:\d{1,3}(?: \d{3})+|\d+)(?:[.,]\d+)?")


def _operator(char: str) -> bool:
    return unicodedata.category(char) == "Sm" or char in "%‰@^⁄∕/"


def unsafe_numeric_spans(source: str, *, separate_axes: bool = False) -> Iterator[tuple[int, int]]:
    """Read whole numeric runs on original code points. Superscripts are not decimal digits."""
    index = 0
    while index < len(source):
        if not source[index].isnumeric() or (
            index
            and source[index - 1].isalpha()
            and not (separate_axes and source[index - 1].casefold() in {"x", "х"})
        ):
            if source[index].isnumeric():
                # Digits inside an alphanumeric SKU cannot start another amount on its next digit.
                while index < len(source) and (source[index].isalnum() or source[index] in "-_"):
                    index += 1
            else:
                index += 1
            continue
        start = index
        while index < len(source) and source[index].isnumeric():
            index += 1
        end = index
        while end < len(source):
            cursor = end
            while cursor < len(source) and (not source[cursor].isalnum() or source[cursor] in "хx×eE"):
                cursor += 1
            if separate_axes and re.search(r"[хx×*]", source[end:cursor], re.I):
                break
            if cursor == end or cursor == len(source) or not source[cursor].isnumeric():
                break
            separator = source[end:cursor]
            # A completed dimension and the quantity after its punctuation are different fields.
            if re.search(r"[×xх*]", source[start:end], re.I) and re.fullmatch(r"[.,;]?\s+", separator):
                break
            if separate_axes and (separator.isspace() or re.fullmatch(r"[,.:]\s+", separator)):
                following = re.match(r"\d+", source[cursor:])
                if not (separator.isspace() and following and len(following[0]) == 3):
                    break
            if ";" in separator or "\n" in separator:
                break
            end = cursor + 1
            while end < len(source) and source[end].isnumeric():
                end += 1
        cursor = end
        while cursor < len(source) and source[cursor].isspace():
            cursor += 1
        if (
            cursor < len(source)
            and _operator(source[cursor])
            and source[cursor] != "="
            and not (separate_axes and source[cursor] in "×*")
        ):
            end = cursor + 1
        index = end
        # An unsupported unary operator must not disappear when a later matcher begins at a digit.
        prefix = source[:start].rstrip()
        if prefix and _operator(prefix[-1]) and prefix[-1] not in "+-=×":
            start = len(prefix) - 1
        raw = source[start:end]
        if any(c.isnumeric() and not c.isdecimal() for c in raw) or not DECIMAL_TOKEN.fullmatch(
            normalize(raw)
        ):
            yield start, end
