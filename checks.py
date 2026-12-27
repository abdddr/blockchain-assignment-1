"""Negative verification tests on four separate JSON copies of a local demo."""
import argparse
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory

from blockchain import replay, verify_chain
from storage import read_state, save_state


def check_copies(source, folder):
    state = read_state(source)
    blocks = state["blocks"]
    book = replay(blocks)
    # Pick a confirmed transfer with a later block for the repeated spend.
    case = next(((b["number"], j) for b in blocks[:-1]
                 for j, t in enumerate(b["transactions"]) if t["type"] == "transfer"), None)
    if case is None:
        raise ValueError("Confirm a transfer and create one more block first")
    height, index = case
    print("Original: valid |", len(blocks), "blocks")
    for kind in ("amount", "double-spend", "signature", "validator"):
        copy = deepcopy(state)
        b = copy["blocks"][height]
        tx = b["transactions"][index]
        if kind == "amount":
            tx["outputs"][0]["amount"] += 1
        elif kind == "double-spend":
            copy["blocks"][height + 1]["transactions"].insert(0, deepcopy(tx))
        elif kind == "signature":
            tx["inputs"][0]["signature"] = "0" * 128
        else:
            b["validator"] = next(addr for addr in book.names if addr != b["validator"])
        path = folder / (kind + ".json")
        save_state(path, copy)
        error = verify_chain(read_state(path)["blocks"])
        if not error:
            raise RuntimeError(f"Invalid copy accepted: {kind}")
        print(f"{path.name:<21} {error}")
    replay(read_state(source)["blocks"])
    print("Original: still valid | 4 of 4 modified copies rejected")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--file", type=Path, default=Path("pos-chain.json"))
    args = parser.parse_args()
    with TemporaryDirectory() as temp:
        try:
            check_copies(args.file, Path(temp))
        except (OSError, ValueError) as error:
            parser.error(str(error))
