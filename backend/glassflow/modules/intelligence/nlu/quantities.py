"""Count expressions shared by request parsing, customer dialogs and catalogue-name matching."""

from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation

from ..catalog.text import normalize, stem, stems_match, words
from .numeric_tokens import DECIMAL_TOKEN, unsafe_numeric_spans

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
_GROUP = {word: size for size, forms in ((2, "пара пару пары пар"), (12, "дюжина дюжину дюжины дюжин дюжине"),
                                         (100, "сотня сотню сотни сотен сотне"))
          for word in forms.split()}
_VALUES.update({"единица": 1, "единицу": 1, "полсотни": 50, "полусотни": 50, "полдюжины": 6})
_BOTH = {"оба", "обе", "обоих", "обеих"}
_INEXACT = "полтора полторы десятка десятков десяток половина половину треть четверть четверти несколько приблизительно примерно около минимум максимум".split()
_PART = "|".join(sorted(_VALUES.keys() | _SCALE | _GROUP.keys() | _BOTH | set(_INEXACT), key=len, reverse=True))
_WORD = rf"(?:{_PART})(?![а-я])"
_WORDS = rf"{_WORD}(?:\s+{_WORD})*"
_DIGITS = r"(?:\(\s*)?(?:[+\-−]\s*)?\d[\d.,/e+\-− ()]*"
_GROUP_WORD = "|".join(sorted(_GROUP, key=len, reverse=True))
_ATOM = rf"(?:{_WORDS}|{_DIGITS}\s+(?:{_GROUP_WORD})\b|{_DIGITS})"
_EXPR = rf"(?:(?:от|до|по|(?:не )?(?:меньше|больше|менее|более)(?: чем)?|не|минус|около|примерно|ориентировочно|возможно|то ли|либо|или)\s+)?{_ATOM}(?:\s*,?\s*(?:до|или|либо|то ли|с (?:половиной|четвертью|третью)|[-–])\s*(?:{_ATOM})?)?"
# These nouns describe individual cut pieces. Containers stay outside this grammar:
# a count of boxes does not reveal the count of pieces inside them.
_REMNANT_NOUN = (r"(?:(?:кус|обрез|остат)(?:ок|к(?:а|и|ов|у|ом|е|ами|ам|ах))|"
                 r"кусоч(?:ек|к(?:а|и|ов|у|ом|е|ами|ам|ах)))")
_CUT_PIECE = (rf"(?:{_REMNANT_NOUN}|элемент(?:а|ы|ов|у|ом|е|ами|ам|ах)?|"
              r"заготов(?:к(?:а|и|у|е|ой|ами|ам|ах)|ок)|панел(?:ь|и|ей|ям|ями|ях|ью)|"
              r"пластин(?:а|ы|у|е|ой|ами|ам|ах)?|полот(?:но|на|ен|ном|ну|нами|нам|нах)|"
              r"прямоугольник(?:а|ов|и|у|ом|е|ами|ам|ах)?|пол(?:к|очк)(?:а|и|у|е|ой|ами|ам|ах)|полочек)\b")
_NOUN = rf"(?:(?:(?:точно|совершенно|абсолютно)\s+)?таки[ех] же|шт\b\.?|штук\w*|штуч\w*|единиц\w*|ед\b\.?|экземпляр\w*|детал\w*|лист(?:а|ов)?\b|издели[йяе]|зеркал(?:а|о)?\b|стек(?:ол|ла|ло)\b|полок|{_CUT_PIECE})"
_ADJ = r"(?:[а-я]+(?:ая|яя|ую|юю|ое|ее|ые|ие|ый|ий|ой|ых|их|ого|его|ыми|ими))"
_START = r"(?:(?<![\w.,/+\-−])|(?<=[a-zа-я][.,]))"
_COUNT = re.compile(rf"{_START}(?P<amount>{_EXPR})\s*(?:{_ADJ}\s+){{0,4}}{_NOUN}")
_FIELD = rf"(?:количеств\w*|кол-?во|число\s+{_NOUN})"
_INTERVAL_BOUND = rf"(?:\d+|{_WORDS}|(?:двумя|тремя|четырьмя|пятью|шестью|семью|восемью|восьмью|девятью|десятью))"
_BETWEEN_COUNTS = re.compile(rf"\bмежду\s+{_INTERVAL_BOUND}\s+и\s+{_INTERVAL_BOUND}\s+(?:{_ADJ}\s+){{0,4}}{_NOUN}")
_EXPLICIT = re.compile(rf"\b(?:в количестве|{_FIELD})\s*[:=]?\s*(?:на\s+)?(?P<amount>{_EXPR}|[^\s,;.?!]+)")
_CHANGE = re.compile(rf"\b(?P<verb>увелич\w*|уменьш\w*|сократ\w*|сниз\w*|повысь\w*|измен\w*|поменя\w*|"
                     rf"меня\w*|установ\w*|замен\w*|исправ\w*)\s+(?:(?:только|общее|заказанное|новое)\s+)*{_FIELD}(?:\s+(?P<on>на))?\s*$")
_BEFORE_NAME = re.compile(rf"{_START}(?P<amount>{_EXPR})\s+(?P<name>[а-яa-z-]+)")
_ORDER_UNIT = re.compile(rf"(?:{_ADJ}\s+){{0,4}}(?P<noun>[а-яa-z-]+)")
_CUT_SIZE_NEXT = re.compile(r"\s*[,:(]?\s*(?:(?:размером|размерами)\s+)?\d+(?:[.,]\d+)?\s*(?:мм|см|м)?\s*(?:x|на)\s*\d")
_MATERIAL_NEXT = re.compile(rf"\s+из\s+(?:{_ADJ}\s+){{0,4}}(?:материал|стекл|зеркал)")
_ORDER_PREFIX = re.compile(r"\b(?:за|заказать|заказываю|нужны|берем)\s+$")
# An explicit lower bound can describe a conditional tariff, without choosing an order quantity.
_THRESHOLD = re.compile(r"от\s+\d+$")
_TARIFF_BOUND = re.compile(r"не (?:меньше|менее)(?: чем)?\s+(?:\d+|" + _WORDS + r")$")
_TARIFF_CONTEXT = re.compile(r"\bпри (?:покупке|заказе|закупке)\s*$")
_FIELD_END = re.compile(rf"\b(?:в количестве|{_FIELD})\s*[:=]?\s*(?:(?:на|до)\s+)?\(?\s*$")
_NOUN_START = re.compile(rf"^\s*\)?\s*(?:{_ADJ}\s+){{0,4}}{_NOUN}")
_PACKAGING = re.compile(r"\b(?:короб\w*|пач\w*|упаков\w*|набор\w*|комплект\w*|парт\w*|ящик\w*|стоп\w*)\b")
_MIXED_OPERATORS = re.compile(rf"{_START}(?P<a>{_WORDS}|\d+)\s*(?P<op>[^\w\s,;.!?()]+)\s*(?P<b>{_WORDS}|\d+)(?!\w)")
_OPAQUE_PHRASE = re.compile(rf"{_START}(?P<count>{_WORDS}|\d+)(?:\s+|(?<=\d))(?P<opaque>(?:[а-яa-z-]+\s+){{1,3}}?)(?P<noun>{_NOUN})")
_OTHER_ROLE = re.compile(r"^(?:мм|см|м|шт|тг|тенге|(?:милли|санти)?метр(?:а|у|ов|ом|е|ы|ами|ах)?|дн\w*|час\w*|минут\w*|сторон\w*|руб\w*|"
                         r"за|по|не|из|на|в|для|от|до|с|и|или|либо|к|без|толщин\w*|цен\w*|ставк\w*|"
                         r"длин\w*|ширин\w*|при|плюс|еще|размер\w*)$")
_AMEND_PREFIX = re.compile(r"^(?:(?:нет|поправка|точнее|исправление|вернее|на самом деле|"
                           r"(?:я )?имел[аи]? в виду|все-таки|нужно|нужны|беру|возьмем|пусть будет|точно)\b[\s,:;-]*)+")
_SAME_PIECES = re.compile(
    r"(?:(?:исправление|поправка)(?:\s+к\s+(?:этому|предыдущему)\s+(?:расчету|заказу))?\s*[:,.]\s*)?"
    r"(?:таких(?: же)?(?: одинаковых)?|одинаковых)\s+(?:нужно|надо|беру|возьму|потребуется)\s+"
    r"(?P<amount>.+?)(?:[,;.]?\s+(?:обработка|материал|размеры|кромка)\s+(?:прежн\w*|без изменений))?"
)


def _unparsed_bound_span(source: str, product_name: str) -> str | None:
    product_words = {stem(word) for word in words(product_name) if len(word) > 3}
    def anchored(before, after):
        after = normalize(after).lstrip()
        next_word = re.match(r"[а-яa-z]+", after)
        return (_FIELD_END.search(normalize(before)) or _NOUN_START.match(after)
                or (next_word and any(stems_match(stem(next_word[0]), part) for part in product_words)))
    for start, end in unsafe_numeric_spans(source):
        # Unlabelled format before a catalogue material (e.g. «450×370 стекло») is geometry.
        raw = source[start:end]
        next_text = normalize(source[end:])
        if (re.fullmatch(r"\d+(?:[.,]\d+)?(?:\s*[xх×*]\s*\d+(?:[.,]\d+)?){1,2}", raw, re.I)
                and (re.match(r"(?:стекл|зеркал)\w*", next_text)
                     or (words(next_text) and stem(words(next_text)[0]) in product_words))
                and not _FIELD_END.search(normalize(source[:start]))):
            continue
        if anchored(source[:start], source[end:]):
            return source[start:end]
    value = normalize(source)
    between = _BETWEEN_COUNTS.search(value)
    if between:
        return between.group()
    for expr in _MIXED_OPERATORS.finditer(value):
        if any(c.isalpha() for c in expr["a"] + expr["b"]) and anchored(value[:expr.start()], value[expr.end():]):
            return expr[0]
    for expr in _OPAQUE_PHRASE.finditer(value):
        qualifiers = expr["opaque"].split()
        if any(_OTHER_ROLE.fullmatch(w) or _NOUN_START.fullmatch(w) for w in qualifiers):
            continue
        if (re.search(r"\b(?:в|для|по)\s+$", value[:expr.start()])
                and re.fullmatch(r"(?:комнат|помещени|кабинет|офис)\w*", qualifiers[0])):
            continue
        if not _COUNT.match(value, expr.start()) and not _FIELD_END.search(value[:expr.start()]):
            return expr[0]
    for field in _EXPLICIT.finditer(value):
        end = field.end()
        while end > field.start("amount") and value[end - 1].isspace():
            end -= 1
        tail = value[end:]
        if end and value[end - 1] in ".," and re.match(r"\s*[а-яa-z]", tail):
            if re.match(rf"\s*{_WORD}", tail):
                return value[field.start():end] + re.match(r"\s*\S+", tail)[0]
            continue
        # Glued letters, percentages and unfinished operators extend the field value.
        # Punctuation that opens the next sentence and an actual piece unit are legal boundaries.
        remainder = tail.lstrip()
        glued = tail and not tail[0].isspace() and not _NOUN_START.match(tail)
        if ((glued and (tail[0].isalnum() or tail[0] not in ".,;:!?)]}"))
                or (remainder and remainder[0] in "%‰~±≈÷⁄∕/∼≤≥@=^")
                or _PACKAGING.match(remainder) or
                (re.match(r"^\s+[а-я]+", tail) and not _NOUN_START.match(tail)
                 and not re.match(r"\s*(?:для|без|в|и|по|из|с|на|при|размер\w*|материал\w*|стоимост\w*|пересчита\w*|пожалуйста|итого)\b", tail))):
            return value[field.start():end] + re.match(r"\s*\S+", tail)[0]
    return None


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
    if DECIMAL_TOKEN.fullmatch(token):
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
    # Preserve original digits before normalization; the subordinate utterance
    # is a count only because the caller already bound the preceding product.
    same = _SAME_PIECES.fullmatch(text.casefold().replace("ё", "е").strip(" .!?"))
    if same:
        text, pending = same["amount"], True
    value = normalize(text).strip(" .!?")
    prefix = _AMEND_PREFIX.match(value)
    for start, end in unsafe_numeric_spans(text):
        head = normalize(text[:start])
        if (not head or _AMEND_PREFIX.fullmatch(head)) and not text[end:].strip(" .!?"):
            return None, text.strip(), text.strip()
    body = value[prefix.end():] if prefix else value
    if _MIXED_OPERATORS.fullmatch(body):
        return None, value, value
    matched = re.fullmatch(rf"(?P<amount>{_EXPR})(?:\s*[-,;:]\s*(?P<uncertain>"
                           r"(?:пока |еще )?не (?:свер\w*|реш\w*|зна\w*|увер\w*|определ\w*|выбр\w*)|"
                           r"(?:уточню|скажу|сверю|решу)(?: позже| потом)?))?", body)
    if not matched:
        return (None, text, text) if same else (None, None, None)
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
    unparsed = _unparsed_bound_span(value, product_name)
    if unparsed:
        return None, unparsed, unparsed
    value = normalize(re.sub(r"(?<=\s)[—–](?=\s)", " ", value))
    matches = list(_EXPLICIT.finditer(value)) + list(_COUNT.finditer(value))
    if product_name:
        names = {stem(w) for w in words(product_name) if len(w) > 3 and not w.isdigit()}
        matches.extend(m for m in _BEFORE_NAME.finditer(value)
                       if m["name"] not in {"мм", "см", "м", "шт", "м2", "тг", "тенге", "вт"}
                       and any(stems_match(stem(m["name"]), candidate) for candidate in names))
    spans = {}
    edge_scope = {}
    for m in matches:
        raw = m["amount"].strip()
        if (re.search(r"\b(?:из|среди|между)\s+$", value[:m.start()])
                and re.search(rf"\b{_REMNANT_NOUN}\b", m.group())):
            continue  # Stock pieces supplying a cut are independent of the ordered piece count.
        if raw.startswith("(") and not raw.endswith(")") and value[m.end():].lstrip().startswith(")"):
            raw = raw[1:].strip()
        if _THRESHOLD.fullmatch(raw) and not re.search(r"\bдо\b", m.group()):
            continue
        if (_TARIFF_BOUND.fullmatch(raw) and _TARIFF_CONTEXT.search(value[:m.start()])
                and re.search(r"розни[цч]|тариф|оптов", value)):
            continue
        start = m.start("amount")
        count = quantity_value(raw)
        if (raw in _BOTH and re.search(r"\b(?:периметр[ау]|сторонам)\s+(?:у\s+)?$", value[:start])
                and re.search(r"\bдетал\w*", m.group())):
            edge_scope[start] = (m.end(), m.group().strip(), count)
            continue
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
    # A count attached to an unknown cut unit cannot be priced as one piece or
    # silently absorbed into a different, recognized count in the same order.
    for candidate in _BEFORE_NAME.finditer(value):
        start = candidate.start()
        if start in spans or _COUNT.match(value, start):
            continue
        unit = _ORDER_UNIT.match(value, candidate.start("name"))
        noun, after = unit["noun"], value[unit.end():]
        if _OTHER_ROLE.fullmatch(noun) or _NOUN_START.fullmatch(noun):
            continue
        # «Обе группы» can identify two following, separately counted groups.
        # Their own connector must still express addition before an order is priced.
        if candidate["amount"].strip() in _BOTH and re.fullmatch(r"групп(?:ы|ам|ами|ах)?", noun):
            if len(spans) == 2:
                continue
            unresolved = value[start:unit.end()]
            return None, unresolved, unresolved
        ordered = _ORDER_PREFIX.search(value[:start])
        if _CUT_SIZE_NEXT.match(after) or (ordered and (_MATERIAL_NEXT.match(after) or _PACKAGING.fullmatch(noun))):
            unresolved = value[start:unit.end()]
            return None, unresolved, unresolved
    if edge_scope and not (len(spans) == 1 and next(iter(spans.values()))[2] == 2):
        spans.update(edge_scope)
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
        if all(re.fullmatch(r"(?:и\s+)?(?:(?:в|во|на|для)\s+(?:перв|втор|трет|друг)\w+(?:\s+(?:комнат|помещени|кабинет|офис|шкаф)\w*)?\s+)?"
                            r"(?:еще|плюс|добав(?:ьте|ь|им|ить)|прибав(?:ьте|ь|им|ить))(?:\s+еще)?", c)
               for c in connectors):
            if all(n > 0 and n == n.to_integral() for n in counts) and sum(counts) <= 2_147_483_647:
                return int(sum(counts)), source, None
        if len(ordered) == 2 and ordered[0][1][1].startswith("не ") and connectors[0] in {"а", ""}:
            if counts[-1] > 0 and counts[-1] == counts[-1].to_integral():
                return int(counts[-1]), source, None
    return None, source, source
