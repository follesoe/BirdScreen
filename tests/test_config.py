"""Tests for the config schema."""

import pytest
from pydantic import ValidationError

from birdscreen.config import SettingsConfig, default_pricing


def test_default_image_model_is_nano_banana_3() -> None:
    assert SettingsConfig().model == "gemini-nano-banana-3"


@pytest.mark.parametrize("model", ["gemini-nano-banana-2.1", "gemini-3-pro-image"])
def test_older_image_models_are_still_selectable(model: str) -> None:
    assert SettingsConfig.model_validate({"model": model}).model == model


def test_every_selectable_image_model_has_a_price() -> None:
    pricing = default_pricing()
    for model in ("gemini-nano-banana-3", "gemini-nano-banana-2.1", "gemini-3-pro-image"):
        assert model in pricing


def test_retired_image_model_is_rejected() -> None:
    with pytest.raises(ValidationError):
        SettingsConfig.model_validate({"model": "gemini-2.5-flash-image"})
