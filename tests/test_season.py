"""Tests for the environment (season/scenery/Christmas) text-model call, with a fake client."""

from datetime import datetime
from types import SimpleNamespace
from typing import Any

import pytest

from birdscreen import season
from birdscreen.season import describe_environment_llm, is_christmas_season


class _FakeModels:
    def __init__(self, parsed: Any) -> None:
        self.parsed = parsed
        self.calls: list[dict[str, Any]] = []

    def generate_content(self, **kwargs: Any) -> Any:
        self.calls.append(kwargs)
        return SimpleNamespace(parsed=self.parsed, usage_metadata=None)


def _client(parsed: Any) -> Any:
    return SimpleNamespace(models=_FakeModels(parsed))


_BASE = {
    "season": "It is early winter.",
    "foliage": "bare birches, dark spruce.",
    "scenery": "red and white wooden houses among fields",
    "light": "deep blue polar twilight",
}


def test_is_christmas_season_only_in_december() -> None:
    assert is_christmas_season(datetime(2026, 12, 1))
    assert is_christmas_season(datetime(2026, 12, 31, 23, 59))
    assert not is_christmas_season(datetime(2026, 11, 30))
    assert not is_christmas_season(datetime(2027, 1, 1))


def test_december_asks_for_and_returns_local_christmas_details() -> None:
    parsed = season._ChristmasEnvironment(**_BASE, festive="a julenek on a pole.")
    client = _client(parsed)
    info = describe_environment_llm(
        "Trondheim", 63.4, 10.4, datetime(2026, 12, 8, 7), client=client
    )
    call = client.models.calls[0]
    assert call["config"].response_schema is season._ChristmasEnvironment
    assert "- festive:" in call["contents"]
    assert "semi-rural residential area" in call["contents"]
    assert info.festive == "a julenek on a pole"
    assert info.season == "early winter"


def test_other_months_skip_christmas() -> None:
    client = _client(season._Environment(**_BASE))
    info = describe_environment_llm(
        "Trondheim", 63.4, 10.4, datetime(2026, 11, 8, 7), client=client
    )
    call = client.models.calls[0]
    assert call["config"].response_schema is season._Environment
    assert "festive" not in call["contents"]
    assert info.festive == ""


@pytest.mark.parametrize("answer", ["none", "None.", "N/A"])
def test_none_answer_means_no_christmas(answer: str) -> None:
    parsed = season._ChristmasEnvironment(**_BASE, festive=answer)
    info = describe_environment_llm(
        "Somewhere", 0.0, 0.0, datetime(2026, 12, 8, 7), client=_client(parsed)
    )
    assert info.festive == ""
