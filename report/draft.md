# A local blockchain with proof of work

Two Python clients share one JSON file. They collect text records, mine blocks and verify the chain. A Merkle proof checks one transfer against its block header. Changing the transfer amount in a copy of the file makes the chain fail verification at block 1.

Repository https://github.com/abdddr/blockchain-assignment-1 · Branch `assignment-1`

## Contributions

The repository owner provided the requirements and edited the documentation. OpenAI Codex implemented all six tasks, wrote and ran the tests, captured the Terminal sessions and prepared the report. All code excerpts below come from that implementation.

## Implementation

### 1. SHA-256 compression

[Source excerpt](../sha256.py#L66-L75) · `sha256.py` · lines 66–75 · commit `ecd7383`

**Objective**

Implement SHA-256 from scratch and show the effect of changing one character.

```python
    for i in range(64):
        big1 = rotate_right(e, 6) ^ rotate_right(e, 11) ^ rotate_right(e, 25)
        choose = (e & f) ^ (~e & g)
        temp1 = (h + big1 + choose + ROUND_CONSTANTS[i] + words[i]) & MASK
        big0 = rotate_right(a, 2) ^ rotate_right(a, 13) ^ rotate_right(a, 22)
        majority = (a & b) ^ (a & c) ^ (b & c)
        temp2 = (big0 + majority) & MASK

        h, g, f, e = g, f, e, (d + temp1) & MASK
        d, c, b, a = c, b, a, (temp1 + temp2) & MASK
```

The compression loop mixes one schedule word and one constant into the state in each of 64 rounds. The choose operation selects bits from f or g, and majority takes the bit shared by at least two of a, b and c. The assignments update the working words while the mask keeps the sums within 32 bits. After the loop, the function adds these words to the incoming state so every chunk affects the digest.

### 2. Merkle tree construction

[Source excerpt](../merkle.py#L11-L21) · `merkle.py` · lines 11–21 · commit `9421647`

**Objective**

Build ordered Merkle trees and provide a proof for a selected record.

```python
    level = [sha256(record) for record in records]
    levels = [level]
    while len(level) > 1:
        parents = []
        for i in range(0, len(level), 2):
            left = level[i]
            right = level[i + 1] if i + 1 < len(level) else left
            parents.append(sha256(left + right))
        level = parents
        levels.append(level)
    return levels
```

Each leaf is the SHA-256 digest of one record. A parent hashes the two lowercase hexadecimal digests in left-to-right order, so each pair contributes 128 bytes of text. If a level has an odd number of nodes, the last node serves as its own sibling. Retaining the levels lets the proof generator retrieve one sibling per step without modifying the records.

### 3. Block headers and shared storage

[Source excerpt](../block.py#L15-L22) · `block.py` · lines 15–22 · commit `e427248`

**Objective**

Give both clients a shared JSON chain and a reproducible block hash.

```python
def serialize_header(block):
    """JSON quotes text safely even when it contains delimiters."""
    header = {name: block[name] for name in HEADER_FIELDS}
    return json.dumps(header, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def block_hash(block):
    return sha256(serialize_header(block))
```

The header contains the block number, timestamp, previous hash, Merkle root, miner and nonce. Sorting its keys and fixing the JSON separators gives both clients the same bytes for the same fields. The root commits the header to its records, and excluding the stored hash avoids a circular dependency. In storage.py, a file lock protects each update while a temporary file replaces the original JSON in one operation.

### 4. Proof of Work

[Source excerpt](../mining.py#L18-L25) · `mining.py` · lines 18–25 · commit `e427248`

**Objective**

Put the reward first, then find the first nonce that gives a hash starting with 00.

```python
    records = [reward_record(miner)] + pending
    block = new_block(previous["number"] + 1, previous["hash"], miner, records, timestamp)
    while True:
        digest = block_hash(block)
        if digest.startswith(PREFIX):
            block["hash"] = digest
            return block
        block["nonce"] += 1
```

The miner places its reward before the waiting records and computes the Merkle root once. The candidate starts with nonce zero, and each failed attempt increases it by one while the time and records stay fixed. Two leading hexadecimal zeros constrain eight bits, giving an expected 256 trials under a uniform hash model. For block 1, nonce 177 was the first match, so the miner tried 178 headers.

### 5. Chain verification

[Source excerpt](../blockchain.py#L40-L55) · `blockchain.py` · lines 40–55 · commit `e427248`

**Objective**

Check the chain from genesis and identify the first invalid block and reason.

```python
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
```

The caller walks the blocks in order and supplies the expected previous hash. After checking the position and link, the verifier rebuilds the Merkle root from the stored records before hashing the header. A change to the amount in block 1 therefore fails at the root check. Genesis has its own fixed fields, while later blocks must also satisfy the prefix and reward rules.

### 6. Console client

[Source excerpt](../main.py#L89-L98) · `main.py` · lines 89–98 · commit `f5831ed`

**Objective**

Run two interactive miners against one file and handle invalid input.

```python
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
```

The menu dispatches each selection only after the user enters it. For an addition, the client collects the text before asking storage to take its lock. For mining, the client passes the current miner name and prints the resulting block from the saved state. Reading the file at command time lets one window see changes made while the other window was idle.

## Demonstration

Two Python processes opened the same `chain.json` as Miner1 and Miner2. Miner1 added `Alice -> Bob: 30`, `Bob -> Carol: 10` and `Carol -> Alice: 5`. Miner2 saw all three records before Miner1 mined block 1. Miner2 verified it, added `Bob -> Alice: 7` and mined block 2. Miner1 verified that block and mined a reward-only block.

The first three mined blocks had nonces 177, 174 and 52. Their search took 406 trials in total. The second record of block 1 verified with a left sibling followed by a right sibling. On a separate copy, changing the amount from 30 to 999 produced `Block 1: wrong Merkle root`. The original chain still passed.

## Tests and limits

All 39 tests passed. Changing `abc` to `abb` changed 124 of the 256 output bits. The verifier checks the consistency of the local file. A person who rewrites a block and repeats the mining work for that block and every successor can produce another history that passes the same checks.
