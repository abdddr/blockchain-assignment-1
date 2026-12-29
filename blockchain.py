"""Replay and verify a chain without reading any private key."""
from block import (HEADER_FIELDS, NO_PREVIOUS, block_hash, choose_validator,
                   genesis_block, new_block, records)
from merkle import merkle_root
from signature import verify
from transactions import FAUCET, GENESIS, REWARD, Ledger, issue, require
from wallet import create_key, private_key, public_key


def check_block(block, number, previous_hash, book):
    fields = set(HEADER_FIELDS) | {"transactions", "signature", "hash"}
    require(type(block) is dict and set(block) == fields, "Invalid block fields")
    require(type(block["number"]) is int and block["number"] == number, "Wrong block number")
    require(block["previous_hash"] == previous_hash, "Wrong previous hash")
    require(isinstance(block["timestamp"], str) and block["timestamp"], "Invalid block time")
    txs = block["transactions"]
    require(type(txs) is list and txs, "Empty block")
    require(all(type(tx) is dict for tx in txs), "Invalid transaction")
    if number == 0:
        require(block["validator"] is None and block["signature"] is None, "Signed genesis")
        require(len(txs) == 1, "Expected one genesis transaction")
        book.apply(txs[0], system="genesis")
    else:
        expected = choose_validator(previous_hash, number, book.stakes())
        require(block["validator"] == expected, "Wrong validator")
        require(sum(tx.get("type") == "reward" for tx in txs) == 1, "Expected one reward")
        for tx in txs:
            system = tx.get("type") if tx.get("type") in ("reward", "faucet") else None
            book.apply(tx, system=system, validator=expected)
    require(merkle_root(records(block)) == block["merkle_root"], "Wrong Merkle root")
    require(block_hash(block) == block["hash"], "Wrong block hash")
    if number:
        require(verify(block["hash"], block["signature"], public_key(expected)),
                "Wrong block signature")
    supply = GENESIS + FAUCET * (len(book.names) - 1) + REWARD * number
    require(sum(out["amount"] for out in book.utxo.values()) == supply, "Wrong coin supply")


def replay(blocks):
    require(type(blocks) is list and blocks, "Block 0: missing genesis")
    book = Ledger()
    previous_hash = NO_PREVIOUS
    for number, block in enumerate(blocks):
        try:
            check_block(block, number, previous_hash, book)
        except ValueError as error:
            raise ValueError(f"Block {number}: {error}") from error
        previous_hash = block["hash"]
    return book


def verify_chain(blocks):
    try:
        replay(blocks)
    except ValueError as error:
        return str(error)
    return None


class Chain:
    """One snapshot under a file lock. Pending inputs are reserved immediately."""

    def __init__(self, state, wallet):
        self.wallet = wallet
        self.blocks = state["blocks"]
        self.pending = state["pending"]
        self.book = replay(self.blocks)
        self.waiting = self.book.copy()
        for tx in self.pending:
            self.reserve(tx)

    @classmethod
    def start(cls, wallet, name="Victor"):
        victor = create_key(wallet, name)
        return cls({"blocks": [genesis_block(victor, name)], "pending": []}, wallet)

    def state(self):
        return {"blocks": self.blocks, "pending": self.pending}

    def reserve(self, tx):
        require(type(tx) is dict, "Invalid pending transaction")
        system = "faucet" if tx.get("type") == "faucet" else None
        # Retain pending change for stake accounting but never spend it early.
        if system is None and isinstance(tx.get("inputs"), list):
            for item in tx["inputs"]:
                if isinstance(item, dict) and isinstance(item.get("id"), str):
                    require(item["id"] in self.book.seen, "Input is not confirmed")
        self.waiting.apply(tx, system=system)

    def queue(self, tx):
        self.reserve(tx)
        self.pending.append(tx)
        return tx

    def account(self, name):
        require(name.lower() not in (v.lower() for v in self.waiting.names.values()),
                "Name already registered")
        addr = create_key(self.wallet, name)
        return self.queue(issue("faucet", addr, name))

    def spend(self, kind, name, amount, recipient=None, note=""):
        sender = self.book.resolve(name)
        dest = self.book.resolve(recipient) if kind == "transfer" else sender
        key = private_key(self.wallet, sender)
        tx = self.waiting.payment(kind, sender, dest, amount, key, note, self.book.utxo)
        return self.queue(tx)

    def next_validator(self):
        return choose_validator(self.blocks[-1]["hash"], len(self.blocks), self.book.stakes())

    def produce(self):
        addr = self.next_validator()
        name = self.book.names[addr]
        require(addr in self.wallet, f"It is {name}'s turn. Open the wallet with that key.")
        reward = issue("reward", addr, name)
        previous = self.blocks[-1]
        block = new_block(previous, addr, self.pending + [reward], self.wallet)
        updated = self.book.copy()
        check_block(block, len(self.blocks), previous["hash"], updated)
        self.blocks.append(block)
        self.pending.clear()
        self.book = updated
        self.waiting = updated.copy()
        return block
