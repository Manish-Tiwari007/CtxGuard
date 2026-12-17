import json
from importlib import import_module, resources
from pathlib import Path
from typing import Protocol

from ctxguard.errors import ConfigurationError


class TokenCounter(Protocol):
    @property
    def tokenizer_id(self) -> str: ...

    def count(self, text: str) -> int: ...


class HeuristicCounter:
    @property
    def tokenizer_id(self) -> str:
        return "heuristic:chars_div_4"

    def count(self, text: str) -> int:
        return (len(text) + 3) // 4


class TiktokenCounter:
    def __init__(self, encoding: str = "o200k_base") -> None:
        try:
            tiktoken = import_module("tiktoken")
        except ModuleNotFoundError as exc:
            raise ConfigurationError(
                "tiktoken is not installed; install ctxguard[tokens] or use heuristic mode"
            ) from exc
        self._encoding = tiktoken.get_encoding(encoding)
        self._encoding_name = encoding

    @property
    def tokenizer_id(self) -> str:
        return f"tiktoken:{self._encoding_name}"

    def count(self, text: str) -> int:
        return len(self._encoding.encode(text))


def get_counter(mode: str = "auto") -> TokenCounter:
    if mode == "heuristic":
        return HeuristicCounter()
    if mode not in {"auto", "tiktoken"}:
        raise ConfigurationError(f"Unknown tokenizer mode: {mode}")
    try:
        return TiktokenCounter()
    except ConfigurationError:
        if mode == "tiktoken":
            raise
        return HeuristicCounter()


def load_pricing(path: Path | None = None) -> dict[str, tuple[float, float]]:
    try:
        if path is None:
            pricing_path = resources.files("ctxguard").joinpath("data/pricing.json")
            data = json.loads(pricing_path.read_text(encoding="utf-8"))
        else:
            data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ConfigurationError(f"Unable to read pricing data: {exc}") from exc
    if not isinstance(data, dict):
        raise ConfigurationError("Pricing data must be a JSON object")
    result: dict[str, tuple[float, float]] = {}
    for model, rates in data.items():
        if (
            not isinstance(model, str)
            or not isinstance(rates, dict)
            or not isinstance(rates.get("input"), (int, float))
            or not isinstance(rates.get("output"), (int, float))
        ):
            raise ConfigurationError(f"Invalid pricing entry: {model}")
        input_rate = float(rates["input"])
        output_rate = float(rates["output"])
        if input_rate < 0 or output_rate < 0:
            raise ConfigurationError(f"Pricing rates cannot be negative: {model}")
        result[model] = (input_rate, output_rate)
    return result
