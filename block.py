"""Block construction and deterministic Proof of Stake."""
from merkle import merkle_root
from sha256 import sha256
from signature import sign
from transactions import encode, issue, now, require
from wallet import private_key

HEADER_FIELDS = ("number", "timestamp", "previous_hash", "merkle_root", "validator")
NO_PREVIOUS = "0" * 64


def choose_validator(previous_hash, number, stakes):
    total = sum(stakes.values())
    require(total > 0, "No active stake")
    seed = int(sha256(previous_hash + str(number)), 16)
    ticket = seed % total
    running = 0
    for address in sorted(stakes):
        running += stakes[address]
        if running > ticket:
            return address
    raise ValueError("Invalid stakes")


def block_hash(block):
    header = {key: block[key] for key in HEADER_FIELDS}
    return sha256(encode(header))


def records(block):
    return [encode(tx) for tx in block["transactions"]]


def new_block(previous, validator, transactions, wallet):
    number = previous["number"] + 1 if previous else 0
    block = dict(number=number, timestamp=now(), validator=validator,
                 previous_hash=previous["hash"] if previous else NO_PREVIOUS,
                 transactions=list(transactions), signature=None)
    block["merkle_root"] = merkle_root(records(block))
    block["hash"] = block_hash(block)
    if previous:
        block["signature"] = sign(block["hash"], private_key(wallet, validator))
    return block


def genesis_block(address, name):
    return new_block(None, None, [issue("genesis", address, name)], {})
