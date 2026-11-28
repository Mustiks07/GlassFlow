"""Exact scoped identity facts, distinct from fuzzy search and missing price."""

import hashlib
import json
import re

from glassflow.contracts.common import Evidence
from glassflow.contracts.intelligence import CatalogIdentityResult

from .matching import query_features
from .text import normalize

IDENTIFIER_FIELDS = {"артикул", "код", "модель", "sku", "model", "catalog_code", "aliases", "alias", "алиасы"}


def identity_key(value, model_prefixes=()):
    value = normalize(value).strip()
    # A named model like AX 1245/AX-1245 is one identity, not three fuzzy words.
    if any(re.fullmatch(rf"{re.escape(prefix)}[\s-]?\d{{3,6}}", value) for prefix in model_prefixes):
        return re.sub(r"[\s-]", "", value)
    return value


def lookup_identity(kb, identifier):
    prefixes = {kb.model_range[0]} if kb.model_range else set()
    prefixes.update(re.sub(r"\d+", "", code) for code, _ in kb.missing_models)
    key = identity_key(identifier, prefixes)
    products = {}
    opaque = []
    for product in kb.products:
        codes = {identity_key(code, prefixes) for code in query_features(product.name).codes}
        codes.add(identity_key(product.product_id, prefixes))
        for field, value in {**product.attributes, **product.unknown_fields}.items():
            mentioned = {identity_key(code, prefixes) for code in query_features(str(value)).codes}
            if normalize(field) in IDENTIFIER_FIELDS:
                codes.update(mentioned)
            elif key in mentioned:
                opaque.append(product.product_id)
        products[product.product_id] = sorted(codes)
    negative = {identity_key(code, prefixes): rule for code, rule in kb.missing_models}
    rule_codes = {rule.rule_id: sorted(identity_key(code, prefixes) for code in query_features(rule.text).codes)
                  for rule in kb.rules}
    opaque_rules = [rid for rid, codes in rule_codes.items() if key in codes]
    index = {"products": products, "model_range": kb.model_range, "explicit_missing": negative,
             "rule_codes": rule_codes}
    digest = hashlib.sha256(json.dumps(index, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()
    matched = [product for product in kb.products if key in products[product.product_id]]
    result = CatalogIdentityResult(identifier=identifier, normalized_identifier=key, status="unresolved",
        kb_version=kb.version, kb_sha256=kb.sha256, catalog_index_sha256=digest,
        checked_product_count=len(kb.products), matched_product_ids=[p.product_id for p in matched], rule_ids=[],
        opaque_mention_product_ids=sorted(set(opaque)),
        opaque_rule_ids=opaque_rules,
        message_ru="По этому описанию позиция не определена. Уточните точный артикул; отсутствие результата поиска не доказывает отсутствие товара.", evidence=[])
    model = re.fullmatch(r"([a-z]+)(\d+)", key)
    supported_range = bool(model and kb.model_range and model[1] == kb.model_range[0]
        and kb.model_range[1] <= int(model[2]) <= kb.model_range[2])
    if matched and key in negative:
        result.status, result.rule_ids = "conflict", [negative[key]]
        result.message_ru = f"Сведения об артикуле {key.upper()} в текущем каталоге противоречат друг другу. Нужна проверка менеджера."
    elif matched:
        result.known_price_types = sorted({p.price_type for product in matched for p in product.prices if p.amount is not None})
        result.missing_price_types = sorted({p.price_type for product in matched for p in product.prices if p.amount is None})
        result.status = "present_priced" if result.known_price_types else "present_price_unknown"
        result.message_ru = (f"{key.upper()} есть в текущем каталоге; опубликованы отдельные виды цен." if result.known_price_types
            else f"{key.upper()} есть в текущем каталоге, но цена не указана; её уточнит менеджер.")
    elif key in negative:
        result.status, result.absence_basis, result.rule_ids = "absent", "explicit_rule", [negative[key]]
    elif supported_range:
        result.status, result.rule_ids = "present_price_unknown", [kb.model_range[3]]
        result.message_ru = f"{key.upper()} относится к моделям текущего каталога, но цена в базе не указана; её рассчитает менеджер."
    elif opaque or opaque_rules:
        result.message_ru = f"Код {key.upper()} встречается в неструктурированных данных каталога. Его принадлежность позиции и цену должен проверить менеджер."
        result.evidence = [Evidence(source=kb.source, source_version=kb.version, record_id=pid,
            field="неструктурированное упоминание") for pid in sorted(set(opaque))]
        result.evidence += [Evidence(source=kb.source, source_version=kb.version, record_id=rid,
            field="неструктурированное упоминание в правиле") for rid in opaque_rules]
    elif re.search(r"\d", key) and (query_features(key).codes == {key} or (model and len(model[2]) >= 3)):
        result.status, result.absence_basis = "absent", "exhaustive_code_index"
    if result.status == "absent":
        result.message_ru = f"{key.upper()} в каталоге нет; наличие и цену вне текущей базы уточнит менеджер."
    result.evidence += [Evidence(source=kb.source, source_version=kb.version,
        record_id=product_id, field="идентификатор") for product_id in result.matched_product_ids]
    result.evidence += [Evidence(source=kb.source, source_version=kb.version, record_id=rule, field="правило")
                        for rule in result.rule_ids]
    if result.absence_basis == "exhaustive_code_index":
        result.evidence.append(Evidence(source=kb.source, source_version=kb.version,
            record_id=kb.sha256, field="полный индекс идентификаторов текущей KB"))
    return result


def identities_in_text(kb, text):
    prefixes = {kb.model_range[0]} if kb.model_range else set()
    prefixes.update(re.sub(r"\d+", "", code) for code, _ in kb.missing_models)
    codes = {identity_key(code, prefixes) for code in query_features(text).codes}
    for prefix in prefixes:
        codes.update(prefix+digits for digits in re.findall(
            rf"\b{re.escape(prefix)}[\s-]?(\d{{3,6}})\b", normalize(text)))
    return [lookup_identity(kb, code) for code in sorted(codes)]
