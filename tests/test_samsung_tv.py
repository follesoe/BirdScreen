"""Uploads to the Frame give up instead of waiting on the TV forever."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from birdscreen import samsung_tv


class FakeArt:
    def upload(self, _data: bytes, **_kwargs: object) -> str:
        return "MY_F0002"

    def select_image(self, _content_id: str, *, show: bool) -> None:
        pass

    def set_artmode(self, _on: bool) -> None:
        pass

    def delete(self, _content_id: str) -> None:
        pass


def test_replace_art_sets_a_timeout_on_every_connection(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    timeouts: list[Any] = []

    class FakeTVWS:
        def __init__(self, **kwargs: Any) -> None:
            timeouts.append(kwargs.get("timeout"))

        def art(self) -> FakeArt:
            return FakeArt()

    monkeypatch.setattr(samsung_tv, "SamsungTVWS", FakeTVWS)
    image = tmp_path / "poster.jpg"
    image.write_bytes(b"jpeg")

    new_id = samsung_tv.replace_art(
        "10.0.0.5", image, token_file=str(tmp_path / "token"), previous_id="MY_F0001"
    )
    assert new_id == "MY_F0002"
    assert len(timeouts) == 2  # upload + delete of the previous poster
    assert timeouts == [samsung_tv.UPLOAD_TIMEOUT_S] * 2
