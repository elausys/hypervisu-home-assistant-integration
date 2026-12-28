"""All languages say the same things, and the code uses no text that is missing."""

import json
from pathlib import Path
import re
from typing import Any

import pytest

from custom_components.hypervisu.hub import COMMAND_ERRORS, REFUSALS

ROOT = Path(__file__).parents[1] / "custom_components" / "hypervisu"
LANGUAGES = sorted(path.stem for path in (ROOT / "translations").glob("*.json"))


def _flat(data: dict[str, Any], prefix: str = "") -> dict[str, str]:
    found: dict[str, str] = {}
    for key, value in data.items():
        if isinstance(value, dict):
            found |= _flat(value, f"{prefix}{key}.")
        else:
            found[f"{prefix}{key}"] = value
    return found


def _texts(language: str) -> dict[str, str]:
    return _flat(
        json.loads(
            (ROOT / "translations" / f"{language}.json").read_text(encoding="utf-8")
        )
    )


ENGLISH = _texts("en")


@pytest.mark.parametrize("language", LANGUAGES)
def test_complete(language: str) -> None:
    """The same keys, with the same placeholders, and nothing empty."""
    texts = _texts(language)
    assert texts.keys() == ENGLISH.keys()
    assert [key for key, text in texts.items() if not text.strip()] == []
    for key, text in texts.items():
        assert set(re.findall(r"{(\w+)}", text)) == set(
            re.findall(r"{(\w+)}", ENGLISH[key])
        ), key


def test_languages() -> None:
    """The languages of HyperVisu."""
    assert LANGUAGES == [
        "ar",
        "de",
        "el",
        "en",
        "es",
        "fr",
        "hi",
        "it",
        "ko",
        "nl",
        "pl",
        "pt",
        "ro",
    ]


def test_errors_have_a_text() -> None:
    """Each error the code can raise."""
    for key in {
        *COMMAND_ERRORS,
        *REFUSALS,
        "failed",
        "not_authorized",
        "server_not_ready",
        "unsupported_version",
    }:
        assert f"exceptions.{key}.message" in ENGLISH
    source = (ROOT / "client.py").read_text(encoding="utf-8")
    pairing = source[
        source.index("async def async_identify") : source.index("async def async_open")
    ]
    codes = set(re.findall(r'HyperVisuError\("(\w+)"\)', pairing)) | set(
        re.findall(r'": "(\w+)",', pairing)
    )
    assert len(codes) > 5
    for key in codes | {"unknown"}:
        assert f"config.error.{key}" in ENGLISH
