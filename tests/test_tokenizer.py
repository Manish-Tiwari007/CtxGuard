from pathlib import Path

from ctxguard.tokenizer import HeuristicCounter, load_pricing


def test_heuristic_counter_is_deterministic() -> None:
    counter = HeuristicCounter()
    assert counter.count("12345") == 2
    assert counter.count("") == 0
    assert counter.tokenizer_id == "heuristic:chars_div_4"


def test_custom_pricing_is_loaded(tmp_path: Path) -> None:
    pricing = tmp_path / "pricing.json"
    pricing.write_text(
        '{"example-model":{"input":1.5,"output":2.5}}\n',
        encoding="utf-8",
    )

    assert load_pricing(pricing) == {"example-model": (1.5, 2.5)}


def test_bundled_pricing_contains_models() -> None:
    assert "gpt-4o-mini" in load_pricing()
