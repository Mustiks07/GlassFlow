"""Exact captured runtime92 seal; migration compatibility without blanket default waivers."""

import copy
import json
from pathlib import Path

import pytest

from glassflow.contracts.orders import OrderSheet
from glassflow.core.uow import canonical_hash
from glassflow.modules.platform.orders import same_authoritative_facts, same_reservation, valid_facts_seals


def captured_order():
    evidence = json.loads((Path(__file__).parent / 'evidence/night-legacy-92-order.json').read_text(encoding='utf-8'))
    assert evidence['old_build'].startswith('92beb00')
    raw = evidence['order']
    assert 'unpriced_services' not in raw['facts']['quote']['processing']
    assert canonical_hash(raw['facts']) == raw['facts_hash']
    return raw


def test_real_92_seal_remains_valid_after_new_default_is_serialized_twice():
    raw = captured_order()
    order = OrderSheet.model_validate(raw)
    original_hash = raw['facts_hash']
    assert order.facts.quote.processing.unpriced_services == []
    assert original_hash != canonical_hash(order.facts.model_dump(mode='json'))
    for _ in range(3):
        assert original_hash in valid_facts_seals(order.facts)
        assert same_authoritative_facts(order.facts, order.facts.model_copy(deep=True), original_hash)
        saved = order.model_dump(mode='json')
        assert saved['facts']['quote']['processing']['unpriced_services'] == []
        order = OrderSheet.model_validate(saved)
        assert 'unpriced_services' in order.facts.quote.processing.model_fields_set


@pytest.mark.parametrize('tamper', ['total', 'nonempty_services', 'seal', 'another_default'])
def test_legacy_projection_never_waives_corruption_or_other_defaults(tamper):
    raw = captured_order()
    order = OrderSheet.model_validate(raw)
    saved_hash = raw['facts_hash']
    if tamper == 'total':
        order.facts.quote.total_tg = '0.01'
    elif tamper == 'nonempty_services':
        order.facts.quote.processing.unpriced_services = ['сверление']
    elif tamper == 'seal':
        saved_hash = '0' * 64
    else:
        malformed = copy.deepcopy(raw['facts'])
        # A different default being absent is NOT an authorized legacy shape.
        malformed['quote']['processing'].pop('selected_sides')
        saved_hash = canonical_hash(malformed)
    # Matching saved/current corrupt content cannot make a mismatching seal valid.
    assert not same_authoritative_facts(order.facts, order.facts.model_copy(deep=True), saved_hash)


@pytest.mark.parametrize('field', ['customer', 'price', 'version', 'dimensions', 'services', 'mapping'])
def test_every_current_authoritative_fact_still_matters_for_legacy_order(field):
    order = OrderSheet.model_validate(captured_order())
    current = order.facts.model_copy(deep=True)
    if field == 'customer':
        current.quote.customer_id = current.quote_customer_ref = 'OTHER-CUSTOMER'
    elif field == 'price':
        current.quote.total_tg = '1999.00'
    elif field == 'version':
        current.remnant.version += 1
    elif field == 'dimensions':
        current.remnant.dimensions.length_mm += 1
    elif field == 'services':
        current.quote.processing.unpriced_services = ['сверление']
    else:
        current.mapping_version = 'changed-mapping'
    assert not same_authoritative_facts(order.facts, current, order.facts_hash)


def test_legacy_alternatives_remain_advisory_but_reservation_owner_does_not():
    order = OrderSheet.model_validate(captured_order())
    current = order.facts.model_copy(deep=True)
    current.alternative_remnant_ids = ['a-different-available-option']
    assert same_authoritative_facts(order.facts, current, order.facts_hash)
    reservation = order.reservation.model_copy(deep=True)
    reservation.order_id = 'a-different-owner'
    assert not same_reservation(order.reservation, reservation)
