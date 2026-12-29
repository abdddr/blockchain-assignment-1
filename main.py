"""Interactive local client and explorer."""
import argparse
from pathlib import Path

from block import records
from merkle import merkle_proof, verify_proof
from storage import DEFAULT_FILE, shared_state
from transactions import require

MENU = """  new NAME             accounts              account NAME
  send FROM TO N [note]                       pending
  stake NAME N         unstake NAME N        turn
  create               verify                blocks
  block HEIGHT         tx ID                 proof HEIGHT POSITION
  help                 quit"""


def short(addr):
    return addr[:6] + ".." + addr[-12:-6]


def accounts(c):
    print(f"{'Account':<24} {'Address':<16} {'Available':>10} {'Locked':>9}   Wallet")
    for addr, name in c.book.names.items():
        print(f"{name:<24} {short(addr):<16} {c.book.balance(addr):>10}"
              f" {c.book.balance(addr, True):>9}   {'local' if addr in c.wallet else '-'}")
    print("Confirmed coins:", sum(o["amount"] for o in c.book.utxo.values()),
          "| Waiting transactions:", len(c.pending))


def transactions(c):
    for b in c.blocks:
        for tx in b["transactions"]:
            yield b["number"], tx
    for tx in c.pending:
        yield None, tx


def describe(c, tx):
    outputs = [f"{o['amount']} to {c.waiting.names[o['address']]}"
               + (" (locked)" if o["locked"] else "") for o in tx["outputs"]]
    return f"{tx['id'][:12]}  {tx['type']:<9} " + ", ".join(outputs)


def show_account(c, name):
    addr = c.waiting.resolve(name)
    print(c.waiting.names[addr], "| Available:", c.book.balance(addr),
          "| Locked:", c.book.balance(addr, True))
    print("Public key:", addr)
    outputs = {}
    for height, tx in transactions(c):
        sent = sum(outputs[i["id"], i["index"]] for i in tx["inputs"])
        received = 0
        involved = False
        for i, out in enumerate(tx["outputs"]):
            own = out["address"] == addr
            outputs[tx["id"], i] = out["amount"] if own else 0
            received += outputs[tx["id"], i]
            involved |= own
        if sent or involved:
            block = "waiting" if height is None else f"Block {height}"
            print(f"{block:<9} {received-sent:+5}  {describe(c, tx)}")


def show_transaction(c, prefix):
    found = [(h, t) for h, t in transactions(c) if t["id"].startswith(prefix)]
    require(found, "Transaction not found")
    require(len(found) == 1, "Ambiguous ID. Use a longer prefix.")
    height, tx = found[0]
    print("Transaction:", tx["id"])
    print("Status:", "waiting" if height is None else f"confirmed in block {height}")
    print("Type:", tx["type"], "| Time:", tx["timestamp"], "| Note:", tx["note"])
    print("Inputs:", len(tx["inputs"]))
    for item in tx["inputs"]:
        print(" ", item["id"], "index", item["index"])
        print("  Signature:", item["signature"])
    for i, out in enumerate(tx["outputs"]):
        print("Output", i, c.waiting.names[out["address"]], out["amount"],
              "locked" if out["locked"] else "available")
        print(" ", out["address"])


def get_block(c, height):
    index = int(height)
    require(0 <= index < len(c.blocks), "Unknown block")
    return c.blocks[index]


def validator_name(c, b):
    return c.book.names[b["validator"]] if b["number"] else "Genesis"


def show_block(c, b):
    print(f"Block {b['number']} | Validator: {validator_name(c, b)} | {b['timestamp']}")
    for label, field in (("Hash", "hash"), ("Previous", "previous_hash"), ("Root", "merkle_root")):
        print(f"{label:<9} {b[field]}")
    for pos, tx in enumerate(b["transactions"], 1):
        print(f"{pos:>2}. {describe(c, tx)}")


def proof(c, height, position):
    b = get_block(c, height)
    items = records(b)
    i = int(position) - 1
    require(0 <= i < len(items), "Position starts at 1")
    path = merkle_proof(items, i)
    for side, digest in path:
        print(side, digest)
    print("Merkle proof is valid" if verify_proof(items[i], path, b["merkle_root"])
          else "Invalid Merkle proof")


def execute(c, parts):
    cmd, *args = parts
    cmd = cmd.lower()
    n = len(args)
    if cmd == "new" and n == 1:
        print("Waiting:", describe(c, c.account(args[0])))
    elif cmd == "send" and n >= 3:
        tx = c.spend("transfer", args[0], int(args[2]), args[1], " ".join(args[3:]))
        print("Waiting:", describe(c, tx))
    elif cmd in ("stake", "unstake") and n == 2:
        print("Waiting:", describe(c, c.spend(cmd, args[0], int(args[1]))))
    elif cmd == "pending" and not n:
        print("Waiting:", len(c.pending))
        for tx in c.pending:
            print(describe(c, tx))
    elif cmd == "accounts" and not n:
        accounts(c)
    elif cmd == "account" and n == 1:
        show_account(c, args[0])
    elif cmd == "tx" and n == 1:
        show_transaction(c, args[0])
    elif cmd == "turn" and not n:
        print("Next validator:", c.book.names[c.next_validator()])
    elif cmd == "create" and not n:
        b = c.produce()
        print(f"Block {b['number']} signed by {validator_name(c, b)} | "
              f"{len(b['transactions'])} transactions | Reward: 10")
    elif cmd == "blocks" and not n:
        for b in c.blocks:
            print(f"Block {b['number']:<4} {validator_name(c, b):<16} "
                  f"{len(b['transactions'])} tx   {b['hash'][:24]}...")
    elif cmd == "block" and n == 1:
        show_block(c, get_block(c, args[0]))
    elif cmd == "proof" and n == 2:
        proof(c, *args)
    elif cmd == "verify" and not n:
        # A fresh replay already ran on entry to shared_state.
        total = sum(o["amount"] for o in c.book.utxo.values())
        print(f"Blockchain is valid | {len(c.blocks)} blocks | {total} coins including stake")
    else:
        print("Unknown command or missing arguments. Type help.")


def main():
    parser = argparse.ArgumentParser(description="Local Proof of Stake ledger")
    parser.add_argument("--file", type=Path, default=DEFAULT_FILE)
    parser.add_argument("--wallet", type=Path, help="Private .json file for this client")
    args = parser.parse_args()
    print("Proof of Stake  /  Shared file:", args.file.expanduser().resolve())
    try:
        with shared_state(args.file, args.wallet) as chain:
            print("Blocks:", len(chain.blocks), "| Next:", chain.book.names[chain.next_validator()])
    except (ValueError, OSError) as exc:
        print("Cannot open:", exc)
        return 1
    print(MENU)
    while True:
        try:
            parts = input("pos> ").split()
            if not parts:
                continue
            if parts[0].lower() in ("quit", "exit", "0"):
                return 0
            if parts[0].lower() == "help":
                print(MENU)
                continue
            # Never hold a lock while waiting for a user's input.
            with shared_state(args.file, args.wallet) as chain:
                execute(chain, parts)
        except (EOFError, KeyboardInterrupt):
            print()
            return 0
        except (ValueError, OSError) as exc:
            print("Rejected:", exc)


if __name__ == "__main__":
    raise SystemExit(main())
