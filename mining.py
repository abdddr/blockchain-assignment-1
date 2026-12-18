# Written by OpenAI Codex for this educational project.
"""Fixed-difficulty Proof of Work."""

from block import block_hash, new_block

PREFIX = "00"
REWARD = 50


def reward_record(miner):
    return f"reward -> {miner}: {REWARD}"


def mine_block(previous, pending, miner, timestamp=None):
    """Return a complete block without changing the pending list."""
    if not isinstance(miner, str) or not miner.strip():
        raise ValueError("Miner name cannot be empty")
    records = [reward_record(miner)] + pending
    block = new_block(previous["number"] + 1, previous["hash"], miner, records, timestamp)
    while True:
        digest = block_hash(block)
        if digest.startswith(PREFIX):
            block["hash"] = digest
            return block
        block["nonce"] += 1
