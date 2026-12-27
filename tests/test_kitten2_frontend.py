from __future__ import annotations

import json
from types import SimpleNamespace

from generators.kitten2.frontend import evaluate_frontend_result


def test_frontend_result_preserves_final_chunks_and_diagnostics() -> None:
    report = SimpleNamespace(
        fallback=[("word", "misaki", "bart")],
        skipped=[],
        dropped=[],
    )

    vocabulary = {char: index for index, char in enumerate("ˈwɜːd")}
    result = evaluate_frontend_result("word", ["ˈwɜːd"], report, vocabulary)

    assert result["status"] == "accepted"
    assert result["phonemes"] == "ˈwɜːd"
    assert result["token_ids"] == [vocabulary[char] for char in "ˈwɜːd"]
    assert result["chunks"] == ["ˈwɜːd"]
    assert result["fallback"] == [("word", "misaki", "bart")]
    json.dumps(result, ensure_ascii=False)


def test_frontend_result_rejects_lossy_or_ambiguous_results() -> None:
    vocabulary = {char: index for index, char in enumerate("abc")}

    cases = (
        ([], SimpleNamespace(fallback=[], skipped=[], dropped=[]), "empty_output"),
        ([""], SimpleNamespace(fallback=[], skipped=[], dropped=[]), "empty_output"),
        (["a", "b"], SimpleNamespace(fallback=[], skipped=[], dropped=[]), "multi_chunk"),
        (["a"], SimpleNamespace(fallback=[], skipped=["b"], dropped=[]), "skipped_input"),
        (["a"], SimpleNamespace(fallback=[], skipped=[], dropped=["?"]), "dropped_symbol"),
        (["?"], SimpleNamespace(fallback=[], skipped=[], dropped=[]), "unsupported_symbol"),
    )

    for chunks, report, reason in cases:
        result = evaluate_frontend_result("input", chunks, report, vocabulary)
        assert result["status"] == "rejected"
        assert reason in result["reasons"]
        assert result["phonemes"] is None
