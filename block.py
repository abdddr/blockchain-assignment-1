# Written by OpenAI Codex for this educational project.
"""A block is a JSON-compatible dictionary with a six-field header."""

import json
from datetime import datetime, timezone

from merkle import merkle_root
from sha256 import sha256

HEADER_FIELDS = ("number", "timestamp", "previous_hash", "merkle_root", "miner", "nonce")
NO_PREVIOUS = "0" * 64
GENESIS_MESSAGE = "The first block of the classroom chain."


def serialize_header(block):
    """JSON quotes text safely even when it contains delimiters."""
    header = {name: block[name] for name in HEADER_FIELDS}
    return json.dumps(header, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def block_hash(block):
    return sha256(serialize_header(block))


def new_block(number, previous_hash, miner, records, timestamp=None):
    """Prepare a candidate. The final hash is saved only after mining."""
    if timestamp is None:
        timestamp = datetime.now(timezone.utc).isoformat(timespec="seconds")
    return {
        "number": number,
        "timestamp": timestamp,
        "previous_hash": previous_hash,
        "merkle_root": merkle_root(records),
        "miner": miner,
        "nonce": 0,
        "records": list(records),
    }


def genesis_block():
    block = new_block(0, NO_PREVIOUS, "Genesis", [GENESIS_MESSAGE])
    block["hash"] = block_hash(block)
    return block
