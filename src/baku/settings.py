"""The owner's preferences, kept on this device in settings.json."""
from __future__ import annotations

import json

from .config import data_dir

# Answer languages the owner can pick. "auto" answers in the language each message is written in.
LANGUAGES = {
    "english": "English",
    "auto": "Match my message",
    "filipino": "Filipino (Tagalog)",
    "cebuano": "Cebuano (Bisaya)",
    "spanish": "Spanish",
    "chinese": "Chinese (Simplified)",
    "japanese": "Japanese",
    "korean": "Korean",
    "indonesian": "Indonesian",
    "arabic": "Arabic",
}
DEFAULTS = {"language": "english"}


def _file():
    return data_dir() / "settings.json"


def load() -> dict:
    try:
        saved = json.loads(_file().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        saved = {}
    out = dict(DEFAULTS)
    if saved.get("language") in LANGUAGES:
        out["language"] = saved["language"]
    return out


def save(changes: dict) -> dict:
    current = load()
    if "language" in changes:
        if changes["language"] not in LANGUAGES:
            raise ValueError("Pick one of the listed languages.")
        current["language"] = changes["language"]
    _file().write_text(json.dumps(current), encoding="utf-8")
    return current


def public() -> dict:
    return {**load(), "languages": [{"id": k, "name": v} for k, v in LANGUAGES.items()]}


def language_rule() -> str:
    """The line the model is given about which language to answer in."""
    lang = load()["language"]
    if lang == "auto":
        return "Answer in the language the owner writes in."
    name = LANGUAGES[lang].split(" (")[0]
    return (f"Always answer in {name}, whatever language the owner writes in, unless they ask you in this "
            f"chat to switch. Keep file names, program names and numbers as they are.")
