# Written by OpenAI Codex for this educational project.
"""Interactive client. Run two copies against the same file."""

import argparse
from pathlib import Path

from blockchain import add_record, mine, valid_text, verify_chain
from merkle import merkle_proof, verify_proof
from storage import DEFAULT_FILE, shared_state

MENU = """1. Add a record
2. Show waiting records
3. Mine
4. Verify
5. Show blocks and block details
6. Check a record with a Merkle proof
0. Exit"""


def ask_text(prompt):
    while True:
        text = input(prompt).strip()
        if valid_text(text):
            return text
        print("Please enter nonempty text.")


def ask_number(prompt, minimum, maximum, optional=False):
    while True:
        text = input(prompt).strip()
        if optional and not text:
            return None
        try:
            number = int(text)
            if minimum <= number <= maximum:
                return number
        except ValueError:
            pass
        print(f"Enter a number from {minimum} to {maximum}.")


def show_records(records):
    for number, record in enumerate(records, start=1):
        print(f"  {number}. {record}")


def show_block(block, details=False):
    print(f"Block {block['number']} | Miner: {block['miner']} | Records: {len(block['records'])}")
    if details:
        print("Timestamp:    ", block["timestamp"])
        print("Previous hash:", block["previous_hash"])
    print("Merkle root:  ", block["merkle_root"])
    print("Nonce:        ", block["nonce"])
    print("Block hash:   ", block["hash"])
    if details:
        show_records(block["records"])


def browse_blocks(blocks):
    for block in blocks:
        show_block(block)
    index = ask_number("Block number for details (Enter to return): ",
                       0, len(blocks) - 1, optional=True)
    if index is not None:
        show_block(blocks[index], details=True)


def check_record(blocks):
    index = ask_number("Block number: ", 0, len(blocks) - 1)
    block = blocks[index]
    records = block["records"]
    show_records(records)
    position = ask_number("Record number: ", 1, len(records)) - 1
    proof = merkle_proof(records, position)
    root = block["merkle_root"]
    print("Record:", records[position])
    print("Merkle root:", root)
    print("Sibling path (leaf to root):")
    if not proof:
        print("  No siblings. The record hash is the root.")
    for side, sibling in proof:
        print(f"  {side}: {sibling}")
    if verify_proof(records[position], proof, root):
        print("Merkle proof is valid")
    else:
        print("Invalid Merkle proof")


def run_command(choice, path, miner):
    # Read after the user chooses, even if this client has been idle.
    if choice == "1":
        text = ask_text("Record: ")
        state = shared_state(path, add_record, text)
        print("Record added. Waiting:", len(state["pending"]))
    elif choice == "3":
        state = shared_state(path, mine, miner)
        print("Block mined")
        show_block(state["blocks"][-1], details=True)
    else:
        state = shared_state(path)
        blocks = state["blocks"]
        if choice == "2":
            print("Waiting records:", len(state["pending"]))
            show_records(state["pending"])
        elif choice == "4":
            print(verify_chain(blocks) or "Blockchain is valid")
        elif choice in ("5", "6"):
            error = verify_chain(blocks)
            if error:
                print(error)
            elif choice == "5":
                browse_blocks(blocks)
            else:
                check_record(blocks)
        else:
            print("Unknown option. Choose 0 to 6.")
    return len(state["blocks"])


def run_client(path):
    print("=== My Blockchain ===  author: OpenAI Codex  interface: automatic")
    miner = ask_text("Miner name: ")
    print("Shared path:", path)
    try:
        count = len(shared_state(path)["blocks"])
    except (ValueError, OSError) as error:
        print("File error:", error)
        count = "unavailable"
    while True:
        print(f"\nMiner: {miner} | File: {path.name} | Blocks: {count}")
        print(MENU)
        choice = input("Choice: ").strip()
        if choice == "0":
            return
        try:
            count = run_command(choice, path, miner)
        except (ValueError, OSError) as error:
            print("Error:", error)
            count = "unavailable"


def main():
    parser = argparse.ArgumentParser(description="Educational blockchain console")
    parser.add_argument("--file", type=Path, default=DEFAULT_FILE, help="Shared JSON file")
    args = parser.parse_args()
    try:
        run_client(args.file.expanduser().resolve())
    except (EOFError, KeyboardInterrupt):
        print("\nGoodbye.")


if __name__ == "__main__":
    main()
