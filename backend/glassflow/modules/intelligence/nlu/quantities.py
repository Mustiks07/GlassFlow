"""Count expressions shared by request parsing, customer dialogs and catalogue-name matching."""

from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation

from ..catalog.text import normalize, stem, stems_match, words

# Inflected forms of cardinal components. Composition happens in the grammar, never by suffix match.
_FORMS = {
    0: "ноль нуль нуля", 1: "один одна одно одну одного одной", 2: "два две двух двум",
    3: "три трех трем", 4: "четыре четырех четырем", 5: "пять пяти", 6: "шесть шести",
    7: "семь семи", 8: "восемь восьми", 9: "девять девяти", 10: "десять десяти",
    11: "одиннадцать одиннадцати", 12: "двенадцать двенадцати", 13: "тринадцать тринадцати",
    14: "четырнадцать четырнадцати", 15: "пятнадцать пятнадцати", 16: "шестнадцать шестнадцати",
    17: "семнадцать семнадцати", 18: "восемнадцать восемнадцати", 19: "девятнадцать девятнадцати",
    20: "двадцать двадцати", 30: "тридцать тридцати", 40: "сорок сорока", 50: "пятьдесят пятидесяти",
    60: "шестьдесят шестидесяти", 70: "семьдесят семидесяти", 80: "восемьдесят восьмидесяти",
    90: "девяносто девяноста", 100: "сто ста", 200: "двести двухсот", 300: "триста трехсот",
    400: "четыреста четырехсот", 500: "пятьсот пятисот", 600: "шестьсот шестисот", 700: "семьсот семисот",
    800: "восемьсот восьмисот", 900: "девятьсот девятисот",
}
_VALUES = {word: value for value, forms in _FORMS.items() for word in forms.split()}
_SCALE = {"тысяча", "тысячи", "тысяч", "тысячу"}
_GROUP = {word: size for size, forms in ((2, "пара пару пары пар"), (12, "дюжина дюжину дюжины дюжин"))
          for word in forms.split()}
_BOTH = {"оба", "обе", "обоих", "обеих"}
_INEXACT = "полтора полторы десятка десятков десяток половина половину треть четверть четверти несколько приблизительно примерно около минимум максимум".split()
_PART = "|".join(sorted(_VALUES.keys() | _SCALE | _GROUP.keys() | _BOTH | set(_INEXACT), key=len, reverse=True))
_WORD = rf"(?:{_PART})(?![а-я])"
_WORDS = rf"{_WORD}(?:\s+{_WORD})*"
_DIGITS = r"(?:\(\s*)?(?:[+\-−]\s*)?\d[\d.,/e+\-− ()]*"
_GROUP_WORD = "|".join(sorted(_GROUP, key=len, reverse=True))
_ATOM = rf"(?:{_WORDS}|{_DIGITS}\s+(?:{_GROUP_WORD})\b|{_DIGITS})"
_EXPR = rf"(?:(?:от|до|по|не менее|не более|не|минус|около|примерно|ориентировочно|возможно|то ли|либо|или)\s+)?{_ATOM}(?:\s*,?\s*(?:до|или|либо|то ли|с половиной|с четвертью|[-–])\s*(?:{_ATOM})?)?"
_NOUN = r"(?:(?:(?:точно|совершенно|абсолютно)\s+)?таки[ех] же|шт\b\.?|штук\w*|штуч\w*|детал\w*|лист(?:а|ов)?\b|издели[йяе]|зеркал(?:а|о)?\b|стек(?:ол|ла|ло)\b|полок)"
_ADJ = r"(?:одинаков\w*|идентичн\w*|аналогичн\w*|прямоугольн\w*|квадратн\w*|обычн\w*|прозрачн\w*|сер\w*|бронзов\w*|кален\w*|закален\w*|рифлен\w*|зеркальн\w*|черн\w*|бел\w*|матов\w*|тонированн\w*)"
_START = r"(?:(?<![\w.,/+\-−])|(?<=[a-zа-я][.,]))"
_COUNT = re.compile(rf"{_START}(?P<amount>{_EXPR})\s*(?:{_ADJ}\s+){{0,4}}{_NOUN}")
_FIELD = r"(?:количеств\w*|кол-?во)"
_EXPLICIT = re.compile(rf"\b(?:в количестве|{_FIELD})\s*[:=]?\s*(?:на\s+)?(?P<amount>{_EXPR}|[^\s,;.?!]+)")
_CHANGE = re.compile(rf"\b(?P<verb>увелич\w*|уменьш\w*|сократ\w*|сниз\w*|повысь\w*|измен\w*|поменя\w*|"
                     rf"меня\w*|установ\w*|замен\w*|исправ\w*)\s+(?:(?:только|общее|заказанное|новое)\s+)*{_FIELD}(?:\s+(?P<on>на))?\s*$")
_BEFORE_NAME = re.compile(rf"{_START}(?P<amount>{_EXPR})\s+(?P<name>[а-яa-z-]+)")
_INTEGER = re.compile(r"(?:[+\-−]\s*)?(?:\d{1,3}(?: \d{3})+|\d+)(?:[.,]\d+)?")
# An explicit lower bound can describe a conditional tariff, without choosing an order quantity.
_THRESHOLD = re.compile(r"от\s+\d+$")


def _under_thousand(tokens: list[str]) -> int | None:
    if not tokens or any(word not in _VALUES for word in tokens):
        return None
    parts = [_VALUES[word] for word in tokens]
    total = parts.pop(0) if parts[0] >= 100 else 0
    if parts and parts[0] >= 100:
        return None
    if parts and parts[0] >= 20:
        total += parts.pop(0)
        if parts and not 1 <= parts[0] <= 9:
            return None
    if parts:
        total += parts.pop(0)
    return None if parts else total


def quantity_value(raw: str) -> Decimal:
    token = raw.strip().rstrip(".,").strip()
    if token.startswith("(") and token.endswith(")"):
        token = token[1:-1].strip()
    if _INTEGER.fullmatch(token):
        try:
            return Decimal(token.replace(" ", "").replace(",", ".").replace("−", "-"))
        except InvalidOperation:
            return Decimal(0)
    tokens = token.split()
    if token in _BOTH:
        return Decimal(2)
    if tokens and tokens[-1] in _GROUP:
        groups = quantity_value(" ".join(tokens[:-1])) if len(tokens) > 1 else 1
        return Decimal(groups) * _GROUP[tokens[-1]]
    scales = [index for index, word in enumerate(tokens) if word in _SCALE]
    if not scales:
        return Decimal(_under_thousand(tokens) or 0)
    if len(scales) == 1:
        idx = scales[0]
        high = _under_thousand(tokens[:idx]) if idx else 1
        low = _under_thousand(tokens[idx + 1:]) if idx + 1 < len(tokens) else 0
        if high and low is not None:
            return Decimal(1000 * high + low)
    return Decimal(0)


def contextual_count(text: str, *, pending: bool) -> tuple[int | None, str | None, str | None]:
    """Interpret an elliptical order amendment only when the complete utterance has a quantity scope."""
    value = normalize(text).strip(" .!?")
    prefix = re.match(r"^(?:(?:нет|поправка|точнее|исправление|вернее|на самом деле|"
                      r"(?:я )?имел[аи]? в виду|все-таки|нужно|нужны|беру|возьмем|пусть будет|точно)\b[\s,:;-]*)+", value)
    body = value[prefix.end():] if prefix else value
    matched = re.fullmatch(rf"(?P<amount>{_EXPR})(?:\s*[-,;:]\s*(?P<uncertain>"
                           r"(?:пока |еще )?не (?:свер\w*|реш\w*|зна\w*|увер\w*|определ\w*|выбр\w*)|"
                           r"(?:уточню|скажу|сверю|решу)(?: позже| потом)?))?", body)
    if not matched:
        return None, None, None
    amount = matched["amount"].strip()
    uncertain = bool(matched["uncertain"] or re.search(r"\b(?:или|либо|то ли|от|до|примерно|около)\b|\w\s*-\s*\w", amount))
    if not (prefix or pending or uncertain):
        return None, None, None
    count = quantity_value(amount)
    if uncertain or count != count.to_integral() or not 0 < count <= 2_147_483_647:
        return None, value, value
    return int(count), value, None


def without_quantity_field(text: str) -> str:
    """A field assignment is not a product name (e.g. «количество на один» vs «одинарный»)."""
    return _EXPLICIT.sub(" ", normalize(text))


def count_in_text(value: str, product_name: str = "", *, previous_quantity: int | None = None) -> tuple[int | None, str | None, str | None]:
    """Return exact count, source text and unresolved expression. Overlapping markers describe one count."""
    value = normalize(re.sub(r"(?<=\s)[—–](?=\s)", " ", value))
    matches = list(_EXPLICIT.finditer(value)) + list(_COUNT.finditer(value))
    if product_name:
        names = {stem(w) for w in words(product_name) if len(w) > 3 and not w.isdigit()}
        matches.extend(m for m in _BEFORE_NAME.finditer(value)
                       if m["name"] not in {"мм", "см", "м", "шт", "м2", "тг", "тенге", "вт"}
                       and any(stems_match(stem(m["name"]), candidate) for candidate in names))
    spans = {}
    for m in matches:
        raw = m["amount"].strip()
        if raw.startswith("(") and not raw.endswith(")") and value[m.end():].lstrip().startswith(")"):
            raw = raw[1:].strip()
        if _THRESHOLD.fullmatch(raw) and not re.search(r"\bдо\b", m.group()):
            continue
        start = m.start("amount")
        count = quantity_value(raw)
        change = _CHANGE.search(value[:start])
        if change and re.search(r"\bне\s+$", value[:change.start()]):
            continue
        if change and raw.startswith("до "):
            # «Увеличьте до N» specifies a target. «Количество до N» alone remains a bound.
            count = quantity_value(raw[3:])
        elif change and change["on"] and change["verb"].startswith(("увелич", "повысь", "уменьш", "сниз", "сократ")):
            # «На N» names a delta for directional verbs, but names a target for «измените на N».
            if previous_quantity is None or count <= 0 or count != count.to_integral():
                count = Decimal(0)
            elif change["verb"].startswith(("увелич", "повысь")):
                count = previous_quantity + count
            else:
                count = previous_quantity - count
        if raw.startswith("от ") and re.search(r"\bдо\b", value[m.end():m.end() + 12]):
            count = Decimal(0)
        spans[start] = (m.end(), str(m.group()).strip(), count)
    if not spans:
        return None, None, None
    # Unrepeated count nouns in an addition / contrast still bind the whole phrase.
    first = min(spans)
    prior = re.search(rf"{_START}(?P<raw>{_EXPR})\s*(?P<op>,?\s*(?:и (?:еще|плюс)|плюс|или|либо))\s*$", value[:first])
    if prior and prior.start("raw") not in spans:
        spans[prior.start("raw")] = (prior.end("raw"), prior["raw"], quantity_value(prior["raw"]))
    ordered = sorted(spans.items())
    source = " / ".join(item[1] for _, item in ordered)
    if len(spans) == 1:
        count = next(iter(spans.values()))[2]
        if 0 < count <= 2_147_483_647 and count == count.to_integral():
            return int(count), source, None
    else:
        connectors = [value[previous[1][0]:following[0]].strip(" ,") for previous, following in zip(ordered, ordered[1:])]
        counts = [item[2] for _, item in ordered]
        if all(re.fullmatch(r"(?:и\s+)?(?:еще|плюс|добав(?:ьте|ь|им|ить)|прибав(?:ьте|ь|им|ить))(?:\s+еще)?", c)
               for c in connectors):
            if all(n > 0 and n == n.to_integral() for n in counts) and sum(counts) <= 2_147_483_647:
                return int(sum(counts)), source, None
        if len(ordered) == 2 and ordered[0][1][1].startswith("не ") and connectors[0] in {"а", ""}:
            if counts[-1] > 0 and counts[-1] == counts[-1].to_integral():
                return int(counts[-1]), source, None
    return None, source, source
