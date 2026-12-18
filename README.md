# Blockchain Assignment 1

A small, local blockchain in Python. Two terminals can add plain text records, mine blocks, verify the chain and check Merkle inclusion proofs using the same JSON file.

**Educational use only.** This program is simplified and unaudited. Never use it for real money, personal information or other real data. OpenAI Codex wrote the Python implementation, including the tree, all tests and these study materials from the supplied brief. The generated files are `sha256.py`, `merkle.py`, `block.py`, `mining.py`, `blockchain.py`, `storage.py`, `main.py`, all Python files under `tests/`, `.gitignore` and the Markdown documents. See [PROMPTS.md](PROMPTS.md) for the user request and scope. This is a reference implementation for study. Course rules about individual work and AI assistance still affect grading.

## Run on macOS

Use Python 3.9 or later on macOS. The file lock uses the standard Unix `fcntl` module. Nothing needs to be installed with pip. If `python3` is missing, install Python 3 for macOS, then reopen Terminal.

Open Terminal in the folder containing `main.py`. In Finder you can drag the folder into Terminal after typing `cd ` and then press Return.

```sh
python3 --version
python3 main.py
```

Enter a nonempty miner name. The first run creates `chain.json` beside `main.py`. Start the same command in another Terminal window from the same project. The two windows should show the same **Shared path**. The block count includes genesis. An idle window refreshes on its next command.

For a separate dataset use `python3 main.py --file demo/chain.json` in both windows. A relative path supplied this way is relative to the working directory. The client creates missing parent folders. Enter `0` to quit.

## Check the implementation

Run these commands from the project root. The tests use memory or temporary folders and leave the normal chain untouched.

```sh
python3 -m unittest discover -v
python3 -m unittest -v tests.test_console.ConsoleTests.test_two_live_clients_and_tampered_copy
python3 sha256.py
```

The second command runs the end-to-end test alone. It starts two live clients, drives their menus, mines three blocks, checks an inclusion proof and opens a separate edited copy. The last command compares `abc` and `abb`. One bit of input changes and 124 of the 256 output bits differ for this pair.

## Files and six tasks

| Task | Files | What to trace |
| --- | --- | --- |
| 1. SHA-256 | [sha256.py](sha256.py) | Padding, word expansion, 64 rounds, digest, changed bits |
| 2. Merkle tree | [merkle.py](merkle.py) | Ordered leaves, parents, sibling paths and proof verification |
| 3. Blocks and storage | [block.py](block.py), [storage.py](storage.py), [blockchain.py](blockchain.py) | Genesis, header serialization, queue and shared file |
| 4. Mining | [mining.py](mining.py), [blockchain.py](blockchain.py) | Reward, nonce search, append and queue clearing |
| 5. Verification | [blockchain.py](blockchain.py) | Recompute commitments from block 0 and report the first error |
| 6. Console | [main.py](main.py) | Input, commands, block details and proofs |

The [tests](tests/) directory has one suite for each of hashing, trees, mining, verification, storage and the console. [DEFENSE.md](DEFENSE.md) explains the code in Russian and includes separate exercises. [DEMO.md](DEMO.md) contains a Russian walkthrough with actual terminal excerpts and a screenshot checklist.

### 1. Hashing

The only SHA-256 implementation is in `sha256.py`. It accepts UTF-8 text or bytes, appends the one bit, zeros and a 64-bit big-endian length, then processes 64-byte chunks. Each chunk supplies 16 initial words and 48 expanded words. Eight 32-bit working words are mixed and added to the previous state. Each final word contributes eight lowercase hex digits.

The constants and algorithm follow [RFC 6234, sections 4–6](https://www.rfc-editor.org/rfc/rfc6234). Tests use [published examples](https://di-mgt.com.au/sha_testvectors.html), the assignment values and [NIST CAVS short-message data](https://raw.githubusercontent.com/pyca/cryptography/main/vectors/cryptography_vectors/hashes/SHA2/SHA256ShortMsg.rsp) at 440, 448, 504 and 512 bits. The data are fixed test inputs and outputs. No external code or network access is needed to run the tests.

### 2. Merkle tree and proofs

Hash each record in order. For a pair, hash the concatenated **lowercase hex strings**, a total of 128 ASCII characters. At any odd level wider than one, pair the last hash with itself. A single leaf is already the root. Empty blocks are disallowed.

| Records | Expected root from the assignment |
| --- | --- |
| `a, b` | `62af5c3cb8da3e4f25061e829ebeea5c7513c54949115b1acc225930a90154da` |
| `a, b, c` | `0bdf27bf7ec894ca7cadfe491ec1a3ece840f117989e8c5e9bd7086467bf6c38` |

A proof lists the side and hash of each sibling from the chosen leaf upwards. The creator needs the records. The verifier uses only the selected text, path and trusted root. Try this from the project directory.

```python
from merkle import merkle_proof, merkle_root, verify_proof

records = ["a", "b", "c"]
path = merkle_proof(records, 2)
root = merkle_root(records)
del records
assert verify_proof("c", path, root)
assert not verify_proof("edited", path, root)
```

### 3. Blocks and the shared file

The top-level JSON object has `blocks` and `pending` lists. The header has exactly six fields, `number`, `timestamp`, `previous_hash`, `merkle_root`, `miner` and `nonce`. A compact JSON object with sorted keys and literal UTF-8 text fixes the header bytes. The body is `records`. Its root is in the header. The saved `hash` is SHA-256 of the header alone. UTC timestamps are fixed before mining. Block 0 uses 64 zero digits as the previous hash, one classroom message and nonce zero.

Each command reads the latest file. A writer validates the chain, updates a fresh snapshot, writes a temporary file beside the original and replaces the original atomically. A stable `.lock` sidecar coordinates local clients through this sequence, including mining. The lock holds no blockchain data. Leave it in place while the clients run. A malformed file produces an error and is preserved.

### 4. Proof of Work

The first record is the reward, for example `reward -> Miner1: 50`. All queued records follow in order. The miner computes the root once and tries nonce 0, 1, 2 and so on, stopping at the first hash starting with `00`. More leading zeros also satisfy the fixed rule. The block is appended and the pending list is emptied in the same update. With no pending records the reward is the only leaf.

### 5. Verification

Starting from genesis, check the expected position, previous hash, header and record types, recalculated Merkle root, recalculated header hash and the `00` prefix for each mined block. Genesis and the first reward record have additional format checks. The console prints `Blockchain is valid` or a message such as `Block 1: wrong Merkle root`. The number points to the expected chain position even if the stored number is false.

### 6. Two-window example

Use a fresh shared file for these block numbers. The number after a menu item in the table is the answer to its next prompt.

| Window | Input | Expected result |
| --- | --- | --- |
| Both | Start as `Miner1` and `Miner2` | Both see one genesis block |
| Miner1 | Choose `1` three times, entering `Alice -> Bob: 30`, `Bob -> Carol: 10`, `Carol -> Alice: 5` | Three records wait |
| Miner2 | `2` | Same three records |
| Miner1 | `3` | Block 1 has four records including the reward |
| Miner2 | `4`, then `1` with `Bob -> Alice: 7`, then `3` | The chain verifies and Miner2 mines block 2 |
| Miner1 | `4`, then `3` | Verification succeeds and block 3 has only a reward |
| Miner2 | `4`, then `5` and block `1` | Four blocks including genesis, plus details of block 1 |
| Miner2 | `6`, block `1`, record `2` | The path for Alice's record verifies |
| Both | `0` | Exit |

Block numbers start at zero. Displayed record numbers start at one. To demonstrate corruption safely, run the following in the project folder after this example with the default file.

```sh
demo_dir=$(mktemp -d)
cp chain.json "$demo_dir/chain-edited.json"
nano "$demo_dir/chain-edited.json"
```

In the copy change `Alice -> Bob: 30` to `Alice -> Bob: 999`. Keep the JSON syntax intact, save with Control-O, Return and exit with Control-X. Run `python3 main.py --file "$demo_dir/chain-edited.json"`, enter a name and choose `4`. Block 1 should fail. The original still verifies.

## Report materials

The [English report draft](report/draft.md) describes a separate recorded run of the same code. Its timestamps, nonces and block hashes differ from the earlier walkthrough in DEMO.md. Codex prepared both documents. The standalone PDF identifies the full Git commit, so the PDF itself is kept outside that commit.

## Limits

- Records are plain text. Anyone can type a name or a reward-like message. There are no accounts, balances, signatures, networking or consensus.
- A local editor can replace a whole valid history or remove its tail. Re-mining a changed block and every successor can pass local verification. The two-zero rule is deliberately inexpensive.
- A proof assumes an independently trusted root. Duplicating the last node makes the root of `[a,b,c]` equal to that of `[a,b,c,c]`. The six-field header does not separately commit to the count. This exercise also uses the same hashing format for leaves and internal nodes.
- Data are held in memory. Updates validate the chain and rewrite the JSON. The file lock serializes writers on one Mac and can delay another command during mining. Manual editors do not honor the lock. Stop editing before resuming clients.
- Never submit this reference as independent work. Check the course rules before preparing a submission. No public repository or report is created by running the program.
