# Accounts and Proof of Stake

Two Python terminals share one local ledger. Each payment consumes previous outputs. A validator signs the next block using the stake distribution at the end of the previous block.

| Version | Branch | Entry point |
| --- | --- | --- |
| Text records and Proof of Work | [assignment-1](https://github.com/abdddr/blockchain-assignment-1/tree/assignment-1) | `python3 main.py` on that branch |
| Signed transactions and Proof of Stake | [assignment-2](https://github.com/abdddr/blockchain-assignment-1/tree/assignment-2) | `python3 main.py --file live.json` |

The second branch starts at [20bce09](https://github.com/abdddr/blockchain-assignment-1/commit/20bce09e4985bc7a4ea6a2c0b3c685b2ce307998). It imports the original [SHA-256](sha256.py) and [Merkle tree](merkle.py) modules unchanged. The new file format keeps the old chain separate.

**Use disposable classroom data only.** The 512-bit textbook RSA example has no secure padding. Local wallets contain unencrypted private keys. The implementation has not been audited. Never use it with real funds, sensitive messages or real credentials.

## Start two clients on macOS or Linux

Python 3.9+ with the standard library is enough. File locking uses POSIX `fcntl`. On Windows use a Linux environment such as WSL.

```sh
git clone --branch assignment-2 https://github.com/abdddr/blockchain-assignment-1.git pos-demo
cd pos-demo
python3 main.py --file live.json
```

Open a second terminal in the same directory and run the last command again. Compare the two absolute paths in the startup messages. The first launch creates Victor with 50 locked coins. Both clients in this example use the same local wallet. Use a new file name for a fresh run.

## Reproduce the walkthrough

Type one command at a time at the `pos>` prompt. Switch terminals between rows. Each command rereads the shared file.

| Client | Commands in order | Expected result |
| --- | --- | --- |
| Left | `new Alice`, `new Bob`, `create`, `accounts` | Each new account has 100. Victor has 10 available and 50 locked. |
| Left | `send Alice Bob 30 lunch` | A signed transaction waits for confirmation. |
| Right | `pending`, then `tx ID` using the printed ID prefix | Status is waiting. The outputs are 30 to Bob and 70 to Alice. |
| Left | `create`, `accounts`, `send Bob Alice 500` | Alice has 70, Bob has 130 and Victor has 20 available. The last command fails. |
| Right | `stake Bob 50`, `create`, `accounts`, `send Bob Alice 130` | Bob has 80 available and 50 locked. The last command fails. |
| Left | `send Bob Victor 12 book`, `send Victor Alice 5 bus`, `create` | Block 4 contains two transfers and one reward. |
| Either | `block 2`, `block 4`, `proof 2 1`, `account Bob` | Inspect both blocks, check inclusion and review Bob's history. |
| Either | `turn`, `create`, `blocks` | Repeat until both Bob and Victor appear. Each new block awards 10. |
| Right | `verify`, `accounts`, `quit` | Replay checks every block. The final total includes locked coins. |

Use `unstake Bob 10` and `create` to return 10 locked coins to the available balance. A validator reward can add another 10. The last active stake cannot be released. Transaction positions in `proof` start at 1. Output indices in transaction references start at 0. Search accepts a full ID or a unique prefix. The account history shows net change including locked coins.

### Run the checks from the shell

```sh
python3 signature.py
python3 -m unittest discover -v
python3 checks.py --file live.json
python3 experiment.py
```

- Enter a message for the RSA round trip and three signature checks. UTF-8 bytes are split into chunks of at most 62 bytes. A leading marker preserves zero bytes. The entire 256-bit SHA-256 digest fits into the 512-bit modulus.
- The tests cover known answers, signed field changes, input ownership and reuse, pending reservations, staking, the supply rule, disk writes and two concurrent clients.
- Run the copy checks after confirming a transfer and at least one later block. The script tests an amount edit, repeated spend, invalid signature and wrong validator on separate temporary copies. It rereads the original at the end.
- The experiment runs in memory. It excludes genesis and the two setup blocks, holds the weights at 50/30/20 for 100 signed blocks and replays all 103 blocks. Fresh keys and times change the results.

## Files and rules

| Module | Responsibility |
| --- | --- |
| [asymmetric.py](asymmetric.py), [signature.py](signature.py) | RSA, square-and-multiply, extended Euclid, Miller-Rabin, signing and verification |
| [wallet.py](wallet.py), [storage.py](storage.py) | Public addresses, private exponents, independent file locks and atomic replacements |
| [transactions.py](transactions.py) | Canonical transaction IDs, inputs, change, locked outputs, balances and issuance |
| [block.py](block.py), [blockchain.py](blockchain.py) | Stake ticket, construction, replay, signatures, rewards and conservation |
| [main.py](main.py) | Console, explorer, account history, transaction lookup and Merkle proof |
| [checks.py](checks.py), [experiment.py](experiment.py), [tests](tests) | Reproducible demonstrations and regression tests |

An address encodes the full hexadecimal modulus and public exponent. The console shortens it for display. The shared JSON contains blocks and pending transactions. A default wallet for `live.json` is `live.wallet.json`. Use `--wallet other.json` to isolate keys in a second client. If the selected validator's key is missing, the client names the validator and leaves the block unchanged. Keep wallets local. Losing a wallet loses access to its keys.

A transaction ID hashes sorted compact JSON with input references, outputs, type, time and note. Each input signs that same message. The verifier takes the key from the referenced output. Change is a new output. Pending inputs are reserved, and pending change must wait for its own confirmation. Genesis and faucet transactions register names in their notes. They are the only ways to introduce accounts.

The block Merkle tree commits to complete serialized transactions, including signatures. The ticket is SHA-256 of the previous hash followed by the decimal block number, interpreted as a hexadecimal integer and reduced modulo total stake. Sorted addresses own consecutive ticket ranges. The unsigned header includes number, time, previous hash, root and validator. The selected account signs its block hash. Replay checks that all coins sum to 50 + 100 per confirmed faucet + 10 per non-genesis block.

This is a shared local simulation. It has no independent network consensus, trusted external checkpoint, identity verification, password protection or backup service. Creating accounts is unrestricted. The client replays history on each command, so long histories are slow. A snapshot can establish internal consistency only.

See [report notes](report/draft-2.md) and [development record](PROMPTS.md).
