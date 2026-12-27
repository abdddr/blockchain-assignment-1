"""Canonical signed messages and the unspent output rules."""
import json
from datetime import datetime, timezone

from sha256 import sha256
from signature import sign, verify
from wallet import check_name, public_key

GENESIS, FAUCET, REWARD = 50, 100, 10
SPENDS = ("transfer", "stake", "unstake")


def encode(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def now():
    return datetime.now(timezone.utc).isoformat(timespec="microseconds")


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def positive(value):
    return type(value) is int and value > 0


def output(address, amount, locked=False):
    return {"address": address, "amount": amount, "locked": locked}


def message(tx):
    body = {k: tx[k] for k in ("type", "outputs", "note", "timestamp")}
    body["inputs"] = [{"id": i["id"], "index": i["index"]} for i in tx["inputs"]]
    return encode(body)


def transaction(kind, refs, outputs, note="", key=None):
    inputs = [{"id": txid, "index": i} for txid, i in refs]
    tx = dict(type=kind, inputs=inputs, outputs=outputs, note=note, timestamp=now())
    payload = message(tx)
    tx["id"] = sha256(payload)
    if inputs:
        proof = sign(payload, key)
        for item in inputs:
            item["signature"] = proof
    return tx


def issue(kind, address, name):
    coins = {"genesis": GENESIS, "faucet": FAUCET, "reward": REWARD}[kind]
    return transaction(kind, [], [output(address, coins, kind == "genesis")], name)


def check_format(tx):
    fields = {"id", "type", "inputs", "outputs", "note", "timestamp"}
    require(type(tx) is dict and set(tx) == fields, "Malformed transaction")
    require(isinstance(tx["type"], str) and isinstance(tx["id"], str), "Invalid ID or type")
    require(type(tx["inputs"]) is list and type(tx["outputs"]) is list, "Invalid lists")
    require(tx["outputs"], "Missing outputs")
    require(isinstance(tx["note"], str) and len(tx["note"]) <= 120
            and (not tx["note"] or tx["note"].isprintable()), "Invalid note")
    require(isinstance(tx["timestamp"], str) and tx["timestamp"], "Invalid time")
    for item in tx["inputs"]:
        require(type(item) is dict and set(item) == {"id", "index", "signature"}, "Invalid input")
        require(isinstance(item["id"], str) and type(item["index"]) is int
                and item["index"] >= 0, "Invalid reference")
    for out in tx["outputs"]:
        require(type(out) is dict and set(out) == {"address", "amount", "locked"}, "Invalid output")
        public_key(out["address"])
        require(positive(out["amount"]), "Amount must be a positive integer")
        require(type(out["locked"]) is bool, "Invalid lock flag")
    require(sha256(message(tx)) == tx["id"], "Transaction ID mismatch")


class Ledger:
    """Rebuilt from the chain. Only unspent outputs contribute to balances."""

    def __init__(self):
        self.utxo = {}
        self.names = {}
        self.seen = set()

    def copy(self):
        other = Ledger()
        other.utxo = self.utxo.copy()
        other.names = self.names.copy()
        other.seen = self.seen.copy()
        return other

    def resolve(self, name):
        for address, label in self.names.items():
            if name.lower() == label.lower() or name == address:
                return address
        raise ValueError("Unknown account: " + name)

    def balance(self, address, locked=False):
        return sum(o["amount"] for o in self.utxo.values()
                   if o["address"] == address and o["locked"] == locked)

    def stakes(self):
        totals = {}
        for out in self.utxo.values():
            if out["locked"]:
                addr = out["address"]
                totals[addr] = totals.get(addr, 0) + out["amount"]
        return totals

    def payment(self, kind, sender, receiver, amount, key, note="", confirmed=None):
        require(kind in SPENDS, "Invalid payment type")
        require(positive(amount), "Amount must be a positive integer")
        locked = kind == "unstake"
        refs, total = [], 0
        for ref, out in self.utxo.items():
            if confirmed is not None and ref not in confirmed:
                continue
            if out["address"] == sender and out["locked"] == locked:
                refs.append(ref)
                total += out["amount"]
                if total >= amount:
                    break
        label = "locked" if locked else "available"
        require(total >= amount, f"Insufficient {label} funds: need {amount}, have {total}")
        outputs = [output(receiver, amount, kind == "stake")]
        if total > amount:
            outputs.append(output(sender, total - amount, locked))
        return transaction(kind, refs, outputs, note, key)

    def _mint(self, tx, validator):
        kind = tx["type"]
        require(not tx["inputs"] and len(tx["outputs"]) == 1, "Invalid issuance")
        out = tx["outputs"][0]
        addr, name = out["address"], tx["note"]
        check_name(name)
        if kind == "reward":
            require(addr == validator and addr in self.names and self.names[addr] == name
                    and out == output(addr, REWARD), "Wrong validator reward")
            return
        if kind == "genesis":
            require(not self.seen and out == output(addr, GENESIS, True), "Invalid genesis")
        else:
            require(kind == "faucet" and self.names and out == output(addr, FAUCET),
                    "Invalid faucet")
        require(addr not in self.names, "Account already funded")
        require(name.lower() not in (n.lower() for n in self.names.values()), "Name already used")
        self.names[addr] = name

    def _spend(self, tx):
        kind, outs = tx["type"], tx["outputs"]
        require(tx["inputs"], "Missing inputs")
        refs, total, owner = set(), 0, None
        payload = message(tx)
        for item in tx["inputs"]:
            ref = item["id"], item["index"]
            require(ref not in refs, "Repeated input")
            require(ref in self.utxo, "Missing or already spent input")
            refs.add(ref)
            old = self.utxo[ref]
            owner = owner or old["address"]
            require(old["address"] == owner, "Inputs have different owners")
            require(old["locked"] == (kind == "unstake"), "Wrong input lock state")
            require(verify(payload, item["signature"], public_key(owner)), "Wrong signature")
            total += old["amount"]
        require(all(o["address"] in self.names for o in outs), "Unknown receiver")
        require(total == sum(o["amount"] for o in outs), "Input and output totals differ")
        if kind == "transfer":
            require(not any(o["locked"] for o in outs), "Transfer cannot lock funds")
        else:
            require(all(o["address"] == owner for o in outs), "Stake must stay with its owner")
            require(any(o["locked"] == (kind == "stake") for o in outs), "No change in stake")
            if kind == "unstake":
                unlocked = sum(o["amount"] for o in outs if not o["locked"])
                require(sum(self.stakes().values()) > unlocked, "Cannot unlock the last stake")
        return refs

    def apply(self, tx, *, system=None, validator=None):
        check_format(tx)
        require(tx["id"] not in self.seen, "Duplicate transaction")
        if tx["type"] in SPENDS:
            require(system is None, "Expected a system transaction")
            refs = self._spend(tx)
            for ref in refs:
                del self.utxo[ref]
        else:
            require(system is not None and tx["type"] == system, "Unexpected issuance")
            self._mint(tx, validator)
        self.seen.add(tx["id"])
        for index, out in enumerate(tx["outputs"]):
            self.utxo[tx["id"], index] = out.copy()
