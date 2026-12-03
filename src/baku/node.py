"""This machine's Naga identity: its Machine ID, the public wallet it is bonded
from, and the state of its node and rewards.

For now this is stored on the device only. Reading bonding status, node state
and rewards from the network comes later, as an opt-in feature; until then they
are reported as not available rather than guessed.

Baku never asks for, stores or accepts a private key or recovery phrase.
"""
from __future__ import annotations

import json
import re
import time

from .config import data_dir

MACHINE_ID = re.compile(r"[A-Za-z0-9:._#-]{1,120}")
WALLET = re.compile(r"[A-Za-z0-9]{20,100}")
HEX_SECRET = re.compile(r"(0x)?[0-9a-fA-F]{64}")


class SecretRefused(ValueError):
    """Raised when the input looks like a private key or recovery phrase."""


def _file():
    return data_dir() / "node.json"


def _load() -> dict:
    try:
        return json.loads(_file().read_text())
    except (OSError, ValueError):
        return {}


def looks_secret(text: str) -> bool:
    words = text.split()
    if len(words) >= 12 and all(w.isalpha() for w in words):
        return True  # a 12-24 word recovery phrase
    return any(HEX_SECRET.fullmatch(w) for w in words)  # a raw private key


def status() -> dict:
    saved = _load()
    linked = bool(saved.get("machine_id"))
    return {
        "linked": linked,
        "machine_id": saved.get("machine_id"),
        "wallet": saved.get("wallet"),
        "linked_at": saved.get("linked_at"),
        # Not read from the network yet, so never reported as true or false.
        "bonded": None,
        "bond": {"usd": 50, "php": 3840, "token": "NAGA"},
        "node": {"state": "not_available",
                 "note": "Node status will appear here once the Naga network is connected."},
        "rewards": {"available": False,
                    "currency": "USDC",
                    "note": "Rewards are paid in USDC. They will appear here once this machine "
                            "is linked and bonded."},
    }


def link(machine_id: str, wallet: str = "") -> dict:
    machine_id, wallet = str(machine_id).strip(), str(wallet or "").strip()
    for value in (machine_id, wallet):
        if value and looks_secret(value):
            raise SecretRefused("That looks like a private key or recovery phrase. Never share it "
                                "with anyone, including Baku. Only the Machine ID and the public "
                                "wallet address are needed.")
    if not MACHINE_ID.fullmatch(machine_id):
        raise ValueError("Enter the Machine ID exactly as machinefun shows it.")
    if wallet and not WALLET.fullmatch(wallet):
        raise ValueError("That doesn't look like a wallet address. Use the public address, "
                         "not a name or a private key.")
    record = {"machine_id": machine_id, "wallet": wallet or None,
              "linked_at": time.strftime("%Y-%m-%d %H:%M")}
    _file().write_text(json.dumps(record))
    return status()


def unlink() -> dict:
    try:
        _file().unlink()
    except FileNotFoundError:
        pass
    return status()
