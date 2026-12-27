# Accounts, signatures and Proof of Stake

The repository owner provided the brief. An automated coding assistant implemented the seven tasks, ran the tests, captured the demonstration and prepared this report.

[assignment-2](https://github.com/abdddr/blockchain-assignment-1/tree/assignment-2) builds on [Assignment 1](https://github.com/abdddr/blockchain-assignment-1/commit/20bce09e4985bc7a4ea6a2c0b3c685b2ce307998). The original SHA-256 and Merkle modules are unchanged.

The work covered a local console, verification tests, a two-client run and a 100-block stake experiment. The code excerpts below refer to the implementation used for the demonstration.

## 1. RSA key generation

Build encryption and decryption from integer operations.

[asymmetric.py, lines 76–82](https://github.com/abdddr/blockchain-assignment-1/blob/42cfd436c167b5fa01c864c9b86ea9db7df6670f/asymmetric.py#L76-L82) · dbe375f

```python
def generate_keys():
    p, q = _prime(), _prime()
    while p == q:
        q = _prime()
    n = p * q
    d = inverse(EXPONENT, (p - 1) * (q - 1))
    return (n, EXPONENT), (n, d)
```

Each key pair uses two distinct 256-bit probable primes checked with Miller-Rabin. Setting the two highest bits of each prime makes the product 512 bits long. Extended Euclid computes the private exponent for the public exponent 65,537. The encryption routine splits UTF-8 into chunks of up to 62 bytes and adds a marker to preserve leading zero bytes.

## 2. Digital signatures

Check a signature against a message and the signer’s public key.

[signature.py, lines 6–19](https://github.com/abdddr/blockchain-assignment-1/blob/42cfd436c167b5fa01c864c9b86ea9db7df6670f/signature.py#L6-L19) · dbe375f

```python
def sign(message, private_key):
    digest = int(sha256(message), 16)
    return format(apply_key(digest, private_key), "0128x")


def verify(message, signature, public_key):
    if not isinstance(signature, str) or len(signature) != 128:
        return False
    if any(c not in "0123456789abcdef" for c in signature):
        return False
    value = int(signature, 16)
    if value >= public_key[0]:
        return False
    return apply_key(value, public_key) == int(sha256(message), 16)
```

The signer converts the SHA-256 digest to an integer and applies the private exponent. The 256-bit digest fits inside this RSA modulus. The verifier validates the signature format and compares the public-key result with a fresh digest. Changing the message or using a different public key fails the comparison.

## 3. Accounts and wallets

Separate the private exponent from the address used on the ledger.

[wallet.py, lines 26–33](https://github.com/abdddr/blockchain-assignment-1/blob/42cfd436c167b5fa01c864c9b86ea9db7df6670f/wallet.py#L26-L33) · 0a58604

```python
def create_key(wallet, name):
    check_name(name)
    if any(entry["name"].lower() == name.lower() for entry in wallet.values()):
        raise ValueError("Name already in use in this wallet")
    public, private = generate_keys()
    address = address_of(public)
    wallet[address] = {"name": name, "d": format(private[1], "x")}
    return address
```

Each account gets a fresh key pair. The public modulus and exponent form its address, while the wallet stores the private exponent locally. A short label helps users select the account in the console. Only a confirmed faucet output adds the first 100 spendable coins.

## 4. Transactions and UTXO

Authorize a spend by checking each input against an unspent output.

[transactions.py, lines 150–165](https://github.com/abdddr/blockchain-assignment-1/blob/42cfd436c167b5fa01c864c9b86ea9db7df6670f/transactions.py#L150-L165) · 0a58604

```python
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
```

An input identifies a transaction and an output index. The verifier looks up the owner in the current unspent set and checks the signature against that public key. It rejects repeated inputs and allows only an unstake to consume a locked output. The remaining checks enforce positive integer amounts and equal input and output totals before the ledger changes.

## 5. Choosing a validator

Select a validator using only stake confirmed before this block.

[block.py, lines 12–22](https://github.com/abdddr/blockchain-assignment-1/blob/42cfd436c167b5fa01c864c9b86ea9db7df6670f/block.py#L12-L22) · 39688eb

```python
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
```

Each locked coin represents one ticket. The previous hash and the next block number determine a ticket from zero to the total stake minus one. Sorting full addresses gives every client the same ranges. A new stake can affect selection only after its own block is confirmed.

## 6. Full verification

Rebuild ownership from genesis and stop at the first invalid block.

[blockchain.py, lines 24–36](https://github.com/abdddr/blockchain-assignment-1/blob/42cfd436c167b5fa01c864c9b86ea9db7df6670f/blockchain.py#L24-L36) · 39688eb

```python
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
```

Replay starts with an empty ledger and checks the previous hash and block number in sequence. It checks the selected validator before applying any transaction in the block. The Merkle root includes the signed transactions, while the header hash excludes the block signature. The final supply check counts both locked and available outputs.

## 7. Transaction explorer

Trace a transfer by ID before and after it enters a block.

[main.py, lines 65–76](https://github.com/abdddr/blockchain-assignment-1/blob/42cfd436c167b5fa01c864c9b86ea9db7df6670f/main.py#L65-L76) · c2546d0

```python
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
```

The explorer scans both the confirmed blocks and the waiting list. A prefix must identify exactly one transaction. The search reports its status, time, note and input references, then prints the destination and amount for each output. The same ID remains visible after confirmation.

## Two-client run

Victor started with 50 locked. After block 1, the two faucets gave Alice and Bob 100 each. Alice paid Bob 30. At height 2 she held 70 and Bob held 130. A request for 500 failed. Bob then locked 50 and could no longer send 130. At height 4 Bob sent Victor 12 and Victor sent Alice 5. Bob signed blocks 4 and 6. Victor signed 1, 2, 3 and 5.

| Account | Available | Locked | Total |
|---|---:|---:|---:|
| Victor | 47 | 50 | 97 |
| Alice | 75 | 0 | 75 |
| Bob | 88 | 50 | 138 |
| Total | 210 | 100 | 310 |

## Verification and experiment

All 50 automated tests passed. Replay rejected four independent copies with an edited amount, a repeated transaction, an invalid signature and a wrong validator. The original seven-block chain passed again.

The recorded experiment used a separate in-memory chain. With 50, 30 and 20 coins locked, Victor, Alice and Bob signed 45, 30 and 25 of the 100 measured blocks. The full replay included the three setup blocks. Other runs have different keys and timestamps.

The shared file provides no independent history checkpoint. Small unpadded RSA keys and unencrypted local wallets make this a classroom simulation only.

The repository owner provided the brief. An automated coding assistant implemented the seven tasks, ran the tests, captured the demonstration and prepared this report.
