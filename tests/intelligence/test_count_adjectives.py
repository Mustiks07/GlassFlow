"""Count spans retain signs/fractions across descriptive product adjectives."""

import pytest

from glassflow.modules.intelligence.nlu.extract import extract


@pytest.mark.parametrize("text,quantity", [
    ("2 обычных прозрачных стекла 6 мм 450х370 мм", 2),
    ("три серых стекла 450х370 мм", 3),
    ("12 матовых листов", 12),
])
def test_count_with_product_adjectives(text, quantity):
    assert extract(text).quantity == quantity


@pytest.mark.parametrize("text", [
    "−2 обычных прозрачных стекла", "1,5 обычных стекла", "ноль матовых листов",
])
def test_invalid_count_with_adjectives_never_changes_sign_or_fraction(text):
    result = extract(text)
    assert result.quantity is None and result.invalid_quantity


def test_thickness_and_dimensions_are_not_quantity():
    result = extract("Обычное прозрачное стекло 6 мм 450х370 мм")
    assert result.quantity is None
