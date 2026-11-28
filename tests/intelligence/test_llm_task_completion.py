"""Scripted-provider completeness regressions; not measured live quality."""

import asyncio

from . import test_ai_resilience as fixtures
from .fakes import ScriptedProvider, reply, tool_call

TEXT = "Два обычных прозрачных стекла 6 мм 450х370 мм, евро-кромка по всем сторонам"


def test_model_uses_current_confirmed_context_and_completes_the_quote(kb, mappings):
    provider = ScriptedProvider([
        reply(tool_call("search_catalog", {"query": "стекло 6 мм прозрачное"})),
        reply(tool_call("submit_answer", {"answer_ru": "Уточните размеры и количество.", "clarification": "Какие размеры?"})),
        reply(tool_call("calculate_quote", dict(catalog_product_id="steklo-6-prozrachnoe", length_mm=450,
            width_mm=370, quantity=2, processing="euro_edge", edge_sides="all"))),
        reply(tool_call("submit_answer", {"answer_ru": "[[quote]]"})),
    ])
    runtime = fixtures.runtime_with({"gemini:gemini-3.8-flash": provider},
        fixtures.profile(fallbacks=[], max_retries=0, max_tool_iterations=4))
    result = asyncio.run(fixtures.engine_with(kb, mappings, runtime).turn(TEXT, strategy="ai_first"))
    assert result.answer_path == "llm_tools" and "3976.00" in result.answer
    assert not result.clarification
    assert len(provider.requests) == 4
    assert '"quantity": "2"' in provider.requests[0].messages[0].text
    assert '"length_mm": "450"' in provider.requests[0].messages[0].text


def test_unfinished_model_question_is_not_accepted_as_completed_answer(kb, mappings):
    provider = ScriptedProvider([
        reply(tool_call("submit_answer", {"answer_ru": "Назовите размеры.", "clarification": "Размеры?"})),
        reply(tool_call("submit_answer", {"answer_ru": "Назовите количество.", "clarification": "Количество?"})),
    ])
    runtime = fixtures.runtime_with({"gemini:gemini-3.8-flash": provider},
        fixtures.profile(fallbacks=[], max_retries=0, max_tool_iterations=2))
    result = asyncio.run(fixtures.engine_with(kb, mappings, runtime).turn(TEXT, strategy="ai_first"))
    assert result.answer_path == "fallback" and "3 976" in result.answer
    assert len(provider.requests) == 2
