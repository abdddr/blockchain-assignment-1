# Written by OpenAI Codex for this educational project.
"""Chain operations and first-error verification, independent of the console."""

from block import GENESIS_MESSAGE, HEADER_FIELDS, NO_PREVIOUS, block_hash, genesis_block
from merkle import merkle_root
from mining import PREFIX, mine_block, reward_record


def new_chain():
    return {"blocks": [genesis_block()], "pending": []}


def valid_text(value):
    if not isinstance(value, str) or not value.strip():
        return False
    try:
        value.encode("utf-8")
    except UnicodeEncodeError:
        return False
    return True


def verify_block(block, number, previous_hash):
    """Return the first local error or None. Never repair the data here."""
    if not isinstance(block, dict):
        return "expected a block object"
    for field in HEADER_FIELDS + ("records", "hash"):
        if field not in block:
            return f"missing {field}"
    if type(block["number"]) is not int or block["number"] != number:
        return f"wrong block number (expected {number}, found {block['number']!r})"
    if block["previous_hash"] != previous_hash:
        return "wrong previous hash"
    if type(block["nonce"]) is not int or block["nonce"] < 0:
        return "invalid nonce"
    if not valid_text(block["timestamp"]):
        return "invalid timestamp"
    if not valid_text(block["miner"]):
        return "invalid miner name"
    records = block["records"]
    if not isinstance(records, list) or not records or not all(map(valid_text, records)):
        return "expected a nonempty list of text records"
    if merkle_root(records) != block["merkle_root"]:
        return "wrong Merkle root"
    if block_hash(block) != block["hash"]:
        return "wrong block hash"
    if number == 0:
        if records != [GENESIS_MESSAGE] or block["miner"] != "Genesis" or block["nonce"] != 0:
            return "invalid genesis block"
    else:
        if not block["hash"].startswith(PREFIX):
            return "invalid Proof of Work (expected 00)"
        if records[0] != reward_record(block["miner"]):
            return "wrong miner reward"
    return None


def verify_chain(blocks):
    """Use the expected position even when the stored number is corrupt."""
    if not isinstance(blocks, list) or not blocks:
        return "Block 0: missing genesis block"
    previous_hash = NO_PREVIOUS
    for number, block in enumerate(blocks):
        reason = verify_block(block, number, previous_hash)
        if reason:
            return f"Block {number}: {reason}"
        previous_hash = block["hash"]
    return None


def add_record(state, record):
    if not valid_text(record):
        raise ValueError("Record cannot be empty")
    state["pending"].append(record)


def mine(state, miner):
    block = mine_block(state["blocks"][-1], state["pending"], miner)
    state["blocks"].append(block)
    state["pending"].clear()
    return block
