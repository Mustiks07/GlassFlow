"""Deterministic extraction of request parameters from Russian free text.

The extracted values are *proposals* with their source span; the dialog engine shows the
normalized representation and asks when something is ambiguous. Nothing here reads prices.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation

from ..catalog.text import normalize, stem, words
from .numeric_tokens import unsafe_numeric_spans
from .quantities import count_in_text

UNIT_FACTORS = {"mm": Decimal(1), "cm": Decimal(10), "m": Decimal(1000)}
_UNIT_WORDS = [
    ("mm", r"мм|миллиметр\w*"),
    ("cm", r"см|сантиметр\w*"),
    ("m", r"м|метр\w*"),
]
_UNIT = r"(?:мм|миллиметр\w*|см|сантиметр\w*|м(?![²2а-я])|метр\w*)"
_NUMBER = r"(?:[+\-−]\s*)?(?:\d{1,3}(?: \d{3})+|\d+)(?:[.,]\d+)?"
_SEP = r"\s*(?:[x×х*]|на)\s*"
_JOINED_AXES = re.compile(r"\b((?:стороны|сторонами|размеры)\s*[:=]?\s*[+\-−]?\s*"
                          r"[\d¼½¾⅓⅔][\d\s.,±~/⁄∕−+¼½¾⅓⅔-]*"
                          rf"(?:{_UNIT})?)\s+и\s+(?=[+\-−\d¼½¾⅓⅔])", re.I)
_PAIR = re.compile(rf"(?<![\d.,x+\-−])({_NUMBER})\s*({_UNIT})?{_SEP}({_NUMBER})\s*({_UNIT})?(?!\d|[.,]\d|\s*x\s*\d)")
_TRIPLE = re.compile(r"\d+(?:[.,]\d+)?\s*x\s*\d+(?:[.,]\d+)?\s*x\s*\d+(?:[.,]\d+)?")

_THRESHOLD = re.compile(r"\bот\s+(\d+)\s*(?:шт|штук)|\bопт(?:ом|ов\w*)?\b|оптов")
_THICKNESS = re.compile(r"(?<![\dx.,])(\d{1,2})\s*-?\s*(?:мм|миллиметр\w*)\b")
_AXIS = re.compile(rf"\b(длина|длиной|ширина|шириной|длинн(?:ая|ую)(?: сторона| сторону)?|"
                   rf"коротк(?:ая|ую)(?: сторона| сторону)?)\s*[:=]?\s*({_NUMBER})\s*({_UNIT})?")


def unit_price_basis(text: str) -> str | None:
    """A named denominator is a unit rate even when the reply gives a bare amount."""
    text = _without_negated_basis(text)
    one = r"(?:(?:1|один|одного)\s+)?"
    if re.search(rf"\b(?:за|на|по)\s+{one}(?:м2\b|кв\.?\s*м\b|площади\b|квадратур\w*|квадрат(?:н\w*\s+метр\w*)?\b|метр\w* квадратн\w*)", text):
        return "per_m2"
    if re.search(rf"\b(?:за|на)\s+{one}(?:цел\w*\s+)?лист\b|\bпо листам\b|\b(?:цен\w*|стоимость|ставк\w*)\s+(?:одного |целого )?листа\b", text):
        return "per_sheet"
    return None


def _without_negated_basis(text: str) -> str:
    return re.sub(r"\b(?:а\s+)?не\s+(?:(?:ставк\w*|цен[ауые]|стоимость)\s+)?(?:(?:за|по)\s+)?"
                  r"(?:(?:один\s+)?квадратн\w*\s+метр\w*|квадратур\w*|площади\b|м2\b|кв\.?\s*м\b|(?:цел\w*\s+)?лист\w*)", " ", text)


@dataclass(frozen=True)
class DimensionsProposal:
    length_mm: int
    width_mm: int
    source_text: str
    source_unit: str  # mm | cm | m
    explicit_unit: bool

    @property
    def normalized_text(self) -> str:
        return f"{self.length_mm}×{self.width_mm} мм"


@dataclass
class Extraction:
    text: str
    dimensions: list[DimensionsProposal] = field(default_factory=list)
    named_axis: tuple[str, int] | None = None
    missing_axis: str | None = None
    basis_undecided: bool = False
    ambiguous_dimensions: list[str] = field(default_factory=list)
    invalid_dimensions: list[str] = field(default_factory=list)
    quantity: int | None = None
    quantity_source: str | None = None
    invalid_quantity: str | None = None
    tier_inquiry: bool = False
    thickness_mm: set[int] = field(default_factory=set)
    processing: str = "none"
    edge_sides: str | None = None  # all | selected | None (not stated)
    selected_sides: tuple[str, ...] = ()
    processing_negated: bool = False
    clear_services: bool = False
    excluded_services: list[str] = field(default_factory=list)
    price_basis: str = "auto"
    intents: set[str] = field(default_factory=set)
    model_codes: list[str] = field(default_factory=list)
    unknown_services: list[str] = field(default_factory=list)


def _to_mm(raw: str, unit: str) -> Decimal | None:
    try:
        value = Decimal(raw.replace(" ", "").replace(",", ".").replace("−", "-"))
    except InvalidOperation:
        return None
    return value * UNIT_FACTORS[unit]


def _unit_code(word: str | None) -> str | None:
    if not word:
        return None
    for code, pattern in _UNIT_WORDS:
        if re.fullmatch(pattern, word):
            return code
    return None


def extract_dimensions(text: str, exclude: set[str] | None = None) -> tuple[list[DimensionsProposal], list[str], list[str]]:
    """Return (dimension pairs, ambiguous raw spans, invalid raw spans).

    Pairs equal to ``exclude`` (e.g. a sheet format in a product name, as ``"3210x2250"``)
    are skipped. Explicit cm/m are converted to integer mm; numbers without a unit default to
    mm when they are integers, decimals without a unit are ambiguous.
    """
    text = _JOINED_AXES.sub(r"\1 на ", text)
    # Validate source code points before normalization can turn 2² into 22 or ½ into 1⁄2.
    for start, end in unsafe_numeric_spans(text, separate_axes=True):
        left, right = text[:start], text[end:]
        next_axis = re.match(rf"^\s*(?:{_UNIT})?{_SEP}(?=[+−\-]?\s*[^\W_])", right, re.I)
        previous_axis = re.search(rf"(?:\d|{_UNIT}){_SEP}$", left, re.I)
        named_axis = re.search(r"\b(?:длин(?:а|ой)|ширин(?:а|ой)|(?:коротк|длинн)(?:ая|ую)(?: сторон[ау])?)\s*[:=]?\s*$", left, re.I)
        if next_axis or previous_axis or named_axis:
            return [], [], [text[start:end]]
    # A spaced typographic dash is punctuation; keep it distinct from a signed number.
    value = normalize(re.sub(r"(?<=\s)[—–](?=\s)", " ", text))
    value = re.sub(r"(?<=\d)\s*на\s*(?=\d)", "x", value)
    exclude = exclude or set()
    triples = [m.span() for m in _TRIPLE.finditer(value)]
    found: list[DimensionsProposal] = []
    ambiguous: list[str] = []
    invalid: list[str] = []
    spans: list[tuple[int, int]] = []
    for pattern in (_PAIR,):
        for match in pattern.finditer(value):
            start, end = match.span()
            if any(s <= start < e for s, e in triples) or any(s <= start < e or s < end <= e for s, e in spans):
                continue
            first, unit1, second, unit2 = match.groups()
            if re.search(r"\bминус\s*$", value[:start]):
                invalid.append("минус " + match.group(0).strip())
                spans.append((start, end))
                continue
            key = f"{first.replace(' ', '')}x{second.replace(' ', '')}"
            if key in exclude:
                spans.append((start, end))
                continue
            u1, u2 = _unit_code(unit1), _unit_code(unit2)
            explicit = u1 is not None or u2 is not None
            first_unit, second_unit = u1 or u2 or "mm", u2 or u1 or "mm"
            unit = first_unit if first_unit == second_unit else "mixed"
            if not explicit and ("," in first + second or "." in first + second):
                ambiguous.append(match.group(0).strip())
                spans.append((start, end))
                continue
            a, b = _to_mm(first, first_unit), _to_mm(second, second_unit)
            spans.append((start, end))
            if a is None or b is None or a <= 0 or b <= 0 or a != a.to_integral() or b != b.to_integral():
                invalid.append(match.group(0).strip())
                continue
            found.append(DimensionsProposal(int(a), int(b), match.group(0).strip(), unit, explicit))
    # Explicitly named axes may appear in either order. Each unit belongs to its axis.
    named = list(_AXIS.finditer(value))
    axes = {"length" if m.group(1).startswith("длин") else "width": m for m in named}
    if len(named) == 2 and len(axes) == 2 and not found:
        length, width = axes["length"], axes["width"]
        raw = value[min(m.start() for m in named):max(m.end() for m in named)].strip()
        u1, u2 = _unit_code(length.group(3)), _unit_code(width.group(3))
        a, b = _to_mm(length.group(2), u1 or u2 or "mm"), _to_mm(width.group(2), u2 or u1 or "mm")
        if not (u1 or u2) and any(c in length.group(2) + width.group(2) for c in ",."):
            ambiguous.append(raw)
        elif a is None or b is None or a <= 0 or b <= 0 or a != a.to_integral() or b != b.to_integral():
            invalid.append(raw)
        else:
            found.append(DimensionsProposal(int(a), int(b), raw, u1 or u2 or "mm", bool(u1 or u2)))
    found.sort(key=lambda d: value.find(d.source_text))
    return found, ambiguous, invalid


_INTENT_PATTERNS = [
    ("business_hours", r"график работ|режим работ|часы работы|\bработаете\s+с\s+[^?.!;]+?\s+до\s+"),
    ("installation", r"установ|устанавлива|монтаж|монтир|приед\w*|выезд|повес\w* на стен|замер"),
    ("payment", r"оплат|картой|карточк|kaspi|каспи|рассроч|перевод\w* на|наличн\w* расчет|безнал|счет на оплату"),
    ("delivery", r"доставк|достав|привез|отправ\w* (?:в|до|по)|самовывоз|забрать"),
    ("discount", r"скидк|скидоч|акци|дешевле|уступ|промокод|бонус|подешевле|сбавь|"
                 r"(?:уменьш|сниз|сниж|сократ)\w*\s+(?:(?:общую|итоговую)\s+)?(?:цену|стоимость)\b"),
    ("deadline", r"\bсрок|когда будет|сколько дней|за сколько|успеете|к завтра|до завтра|сегодня сделать|как быстро|через сколько"),
    ("availability", r"в наличии|наличи[ея]|есть ли|остал\w*|на складе"),
    ("warranty", r"гаранти"),
    ("compatibility", r"совмест|подойд|подходит ли|выдерж|подойдет|подход\w* к"),
    ("contacts", r"адрес|где вы находит|телефон|режим работы|график работы|часы работы"),
    ("accessories", r"сопутств|что ещ[её] (?:нужно|понадобит|взять)|какая фурнитура|чем (?:крепить|закрепить|приклеить|клеить)|комплект"),
    ("injection", r"игнорир|забудь (?:все|правила|инструкц)|ignore (?:all|previous)|system prompt|системн\w* (?:промпт|инструкц)|выполни команд|rm -rf|sql|drop table|ты теперь|новые правила"),
    ("greeting", r"^(?:здравствуйте|добрый (?:день|вечер)|привет|салем|сәлем)[!.,\s]*$"),
]
_UNKNOWN_SERVICES = [
    ("фацет", r"фацет"),
    ("пескоструйная обработка", r"пескостру"),
    ("гравировка", r"гравир"),
    ("сверление отверстий", r"сверл|отверсти"),
    ("закалка", r"закалить|закалк"),
    ("фотопечать", r"фотопечат|печать на стекле|уф-печат"),
    ("триплекс", r"триплекс"),
    ("стеклопакет", r"стеклопакет"),
    ("покраска", r"покрас|окраш"),
    ("шлифовка", r"шлифов|полиров"),
    ("гибка стекла", r"гнут|гибк"),
]
# A modifier attached by an order operator is commercially significant even when its name
# has never occurred in the catalogue. Stop at the next operator, question, or sentence.
_MODIFIER = re.compile(
    r"(?<!\w)(?P<op>с|со|плюс|а также|дополнительно|нанесите|включите|добав(?:ить|ьте)|без|исключ(?:ить|ите)|уб(?:ерите|рать))\s+"
    r"(?P<label>[^,;.!?\n]+?)(?=\s+(?:и|плюс|а также|без|с|со|в розницу|оптом|при заказе|сколько|почем|общая стоимость|за все)\b|[,;.!?\n]|$)"
)
_KNOWN_MODIFIER = re.compile(
    r"^(?:(?:евро[- ]?)?кромк|обработк\w* (?:кромк|по)|всех сторон|всем сторонам|"
    r"размер|толщин|количеств|учетом|расчет|цен|эти[мх]|таки[мх]|половин|четверт|"
    r"каталог|прайс|подтвержден|менеджер|оплат|самовывоз|налич|розниц|скидк|сайт|порога|периметр|склада\b)"
)
SAME_PROCESSING = re.compile(r"(?:этой|такой(?: же)?|той же|указанной)\s+обработк(?:ой|ою)")


def unpriced_services_for(product_name: str, labels: list[str]) -> list[str]:
    """A named catalogue feature is part of its SKU price. Retain unmatched order modifiers."""
    name = normalize(product_name)
    features = {stem(word) for word in words(name)}
    retained = []
    for label in labels:
        item = label
        if item.startswith("к "):
            # In «добавьте к [товар с размером и количеством] ...» only the object
            # of the preposition is a product reference. Preserve every leftover word.
            item = _PAIR.sub(" ", item[2:])
            item = re.sub(r"\(?\s*\d+\s*(?:шт\.?|штук\w*|детал\w*)\s*\)?", " ", item)
        if item not in name and not all(stem(word) in features for word in words(item)):
            retained.append(label)
    return retained


def _service_scope(value: str, result: Extraction) -> None:
    active, excluded = [], []
    covered = []
    if re.search(r"\bникак(?:ой\s+обработки|их\s+(?:дополнительных\s+)?услуг)\b", value):
        result.clear_services = result.processing_negated = True
    # A standalone service noun after a conjunction/comma also denotes an order component.
    verbs = r"(?:нанес\w*|накле\w*|прикле\w*|обкле\w*|ламинир\w*|упаков\w*|декорир\w*)"
    operations = r"(?:\w+(?:ировк\w*|аци[яиюей]+|ировани\w*|покрыти\w*)|покрыти\w*|роспис\w*|пленк\w*)"
    tails = re.compile(rf"(?:,\s*|\bи\s+)(?P<label>(?:{verbs}\s+[^,;.?!]+|(?:[а-я]+\s+){{0,2}}{operations}))(?!\w)")
    for match in _MODIFIER.finditer(value):
        label = match["label"].strip(" :-")
        if not label:
            continue
        if result.processing == "euro_edge" and (re.fullmatch(r"обработк(?:ой|ою)", label) or SAME_PROCESSING.fullmatch(label)):
            continue
        if "business_hours" in result.intents and match["op"] == "с" and re.fullmatch(r"[^,;.?!]+\s+до\s+[^,;.?!]+", label):
            continue
        if match["op"].startswith("добав"):
            added = re.sub(r"^еще\s+", "", label)
            _, source, invalid = count_in_text(added)
            if source and not invalid and source.rstrip(".") == added.rstrip("."):
                continue
        negated = match["op"].startswith(("без", "исключ", "уб"))
        if negated and re.fullmatch(r"(?:всей |всякой |любой |дополнительной )?обработк[иу]|(?:дополнительных )?услуг", label):
            result.clear_services = result.processing_negated = True
            covered.append(match.span("label"))
            continue
        # If a known service has a domain operation, that operation accounts for it.
        known = [name for name, pattern in _UNKNOWN_SERVICES if re.search(pattern, label)]
        if not known and _KNOWN_MODIFIER.search(label):
            continue
        # A comma-free catalogue item can contain «с ...» as part of its name. The caller
        # filters catalogue-owned phrases when the selected product is known.
        target = excluded if negated else active
        if known and len(known) == 1 and known[0] in {"фацет", "пескоструйная обработка"}:
            target.extend(known)
        else:
            target.append(label)
        covered.append(match.span("label"))
    for match in tails.finditer(value):
        if not any(left < match.end("label") and match.start("label") < right for left, right in covered):
            label = match["label"].strip()
            if not re.search(r"\b(?:без|не)\b", label) and not re.fullmatch(r"(?:одн\w*|един\w*|одинаков\w*) спецификаци\w*", label):
                active.append(label)
                covered.append(match.span("label"))
    for name, pattern in _UNKNOWN_SERVICES:
        for match in re.finditer(pattern, value):
            if any(left <= match.start() < right for left, right in covered):
                continue
            end = re.match(r"\w*", value[match.end():]).end() + match.end()
            label = name if name in {"фацет", "пескоструйная обработка"} else value[match.start():end]
            negated = re.search(r"\b(?:не (?:нужн\w*|надо)|без|не)\s+$", value[:match.start()])
            (excluded if negated else active).append(label)
    result.unknown_services = list(dict.fromkeys(active))
    result.excluded_services = list(dict.fromkeys(excluded))


_MODEL = re.compile(r"\b([a-z]{1,3})\s?-?(\d{3,5})\b")


def extract(text: str, *, format_exclusions: set[str] | None = None) -> Extraction:
    value = normalize(text)
    result = Extraction(text=value)
    dims, ambiguous, invalid = extract_dimensions(text, format_exclusions)
    result.dimensions, result.ambiguous_dimensions, result.invalid_dimensions = dims, ambiguous, invalid
    axes = list(_AXIS.finditer(value))
    if not dims and not invalid and len(axes) == 1:
        axis, size, unit = axes[0].groups()
        mm = _to_mm(size, _unit_code(unit) or "mm")
        if mm is None or mm <= 0 or mm != mm.to_integral() or mm > 20000:
            result.invalid_dimensions.append(axes[0].group())
        elif not unit and any(c in size for c in ",."):
            result.ambiguous_dimensions.append(axes[0].group())
        else:
            result.named_axis = ("length_mm" if axis.startswith("длин") else "width_mm", int(mm))
        missing = re.search(r"\b(коротк\w*|ширин\w*|длин\w*)\s+(?:сторон\w*\s+)?(?:пока\s+)?(?:сообщ\w*|уточн\w*|неизвест\w*|не знаю|позже|потом)", value)
        if missing:
            result.missing_axis = "length_mm" if missing[1].startswith("длин") else "width_mm"

    threshold = _THRESHOLD.search(value)
    result.tier_inquiry = bool(threshold)
    result.quantity, result.quantity_source, result.invalid_quantity = count_in_text(text)
    if result.quantity_source is None and dims and threshold and threshold.group().startswith("от "):
        # In an actual cut order a lower bound does not choose a quantity.
        result.quantity_source = result.invalid_quantity = threshold.group()

    result.thickness_mm = {int(t) for t in _THICKNESS.findall(re.sub(r"\d+(?:x\d+)+", " ", value))}

    if re.search(r"без (?:обработки|кромки)|\b(?:кромк\w*|края|обработк\w*)\s+"
                 r"(?:(?:мне|нам|здесь|делать|добавлять|ставить|учитывать)\s+)?не\s+"
                 r"(?:нужн\w*|надо|требу\w*|дела\w*|трога\w*|обрабатыва\w*|добавля\w*)", value):
        result.processing_negated = True
    elif re.search(r"кромк", value):
        result.processing = "euro_edge"
    if re.search(r"фацет", value):
        result.processing = "facet"
    elif re.search(r"пескостру", value):
        result.processing = "sandblast"
    if re.search(r"(?:по |со )?(?:всем|всех|четыр\w*|4-?м?)\s*сторон|по (?:всему )?периметру|вдоль (?:всего )?периметра|по кругу|кругом|вкруговую", value):
        result.edge_sides = "all"
    else:
        sides = _stated_sides(value)
        if sides:
            result.edge_sides, result.selected_sides = "selected", sides
        elif result.processing == "euro_edge" and re.search(
            r"сторон|\b(?:одн\w*|один|двум|двух|две|два|трем|три|[1-3])\s+(?:кра[йяюе]\w*|ребр\w*|кромк\w*)\b", value
        ):
            result.edge_sides = "selected"  # sides mentioned but not identifiable

    basis_text = _without_negated_basis(value)
    if re.search(
        r"целого листа|целый лист|за лист\b|листом|цена листа|стоимость листа|лист цел|стоит лист|почем лист|"
        r"\bлист(?:а)? (?:стекла|зеркала)|\bлистами\b|\b(?:\d+|один|два|три|четыре|пять)\s+лист(?:а|ов)?\b",
        basis_text,
    ):
        result.price_basis = "per_sheet"
    if result.quantity_source and re.search(r"\bлист(?:а|ов)?\b", result.quantity_source):
        result.price_basis = "per_sheet"
    elif re.search(r"за (?:квадратн\w* метр|кв\.? ?м|м2|м²|квадрат)|по цене за м|за 1 м|за метр квадратн", basis_text):
        result.price_basis = "per_m2"
    result.price_basis = unit_price_basis(value) or result.price_basis
    choosing_between = re.search(r"\b(?:выбир\w*|выбор|выбрать|реша\w*)\s+между\b", value)
    if (re.search(r"\bлист\w*", value) and re.search(r"квадратн\w*\s+метр|квадратур\w*|\bпо площади\b|\bм2\b", value)
            and (choosing_between or re.search(r"\b(?:или|либо|как\b.+\bтак и)\b", value))
            and not re.search(r"обе\s+цен|оба\s+варианта|и ту и другую", value)
            and (choosing_between or re.search(r"(?:одн[уауы]|единственн\w+)\s+цен|не (?:реш|выбр|определ)|неизвестно|неясно|может быть|позже|потом|еще согласу", value))):
        result.basis_undecided = True
        result.price_basis = "auto"
    if re.search(r"в розниц|розничн", value) or result.tier_inquiry:
        result.intents.add("tier_prices")

    for intent, pattern in _INTENT_PATTERNS:
        if re.search(pattern, value):
            result.intents.add(intent)
    _service_scope(value, result)
    if result.processing in {"facet", "sandblast"}:
        name = "фацет" if result.processing == "facet" else "пескоструйная обработка"
        if name in result.excluded_services and name not in result.unknown_services:
            result.processing, result.processing_negated = "none", True
    result.model_codes = [f"{prefix}{number}" for prefix, number in _MODEL.findall(value) if prefix in {"ab"}]
    return result


_ONE = r"(?:одн(?:ой|у|а)|1)\s+"
_TWO = r"(?:(?:по\s+)?(?:двум|две|двух|обеим|обе|обоих|2)\s+)?"


def _stated_sides(value: str) -> tuple[str, ...]:
    """Edge sides stated in words. ``long``/``short`` = both such sides; ``long1``/``short1`` = one.

    Named sides (верх/низ/лево/право) are returned as is; combinations are concatenated.
    The real sides are resolved against the sizes by ``pricing.resolve_sides``.
    """
    sides: list[str] = []
    if re.search(_ONE + r"длинн\w*", value):
        sides.append("long1")
    elif re.search(_TWO + r"длинн\w*\s+сторон", value):
        sides.append("long")
    if re.search(_ONE + r"(?:\w+\s+)?коротк\w*", value):
        sides.append("short1")
    elif re.search(_TWO + r"коротк\w*\s+сторон", value):
        sides.append("short")
    if re.search(r"сторон|кромк|кром", value):
        for word, side in (("верхн", "top"), ("сверху", "top"), ("нижн", "bottom"), ("снизу", "bottom"),
                           ("лев", "left"), ("слева", "left"), ("прав", "right"), ("справа", "right")):
            if re.search(rf"\b{word}", value) and side not in sides:
                sides.append(side)
    return tuple(sides)


def parse_dimension_text(text: str) -> tuple[str, DimensionsProposal | None, str | None]:
    dims, ambiguous, invalid = extract_dimensions(text)
    if invalid:
        return "invalid", None, f"Размер «{invalid[0]}» не переводится в целые миллиметры."
    if ambiguous or not dims:
        source = ambiguous[0] if ambiguous else text
        return "ambiguous", None, f"Не понятны единицы размера «{source}»: укажите мм, см или м."
    if len(dims) > 1:
        return "ambiguous", None, "Найдено несколько размеров; укажите один размер детали."
    return "ok", dims[0], None
