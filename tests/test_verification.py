import unittest
from copy import deepcopy

from block import block_hash, choose_validator
from blockchain import Chain, replay, verify_chain
from sha256 import sha256
from transactions import issue


class ChainTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.chain = c = Chain.start({})
        c.account("Alice")
        c.account("Bob")
        c.produce()
        c.spend("transfer", "Alice", 30, "Bob", "lunch")
        c.produce()
        c.spend("stake", "Bob", 50)
        c.produce()

    def setUp(self):
        self.blocks = deepcopy(self.chain.blocks)

    def test_validator_ticket(self):
        stakes = {"C": 20, "B": 30, "A": 50}
        for i in range(1, 76):
            ticket = int(sha256("prev" + str(i)), 16) % 100
            expected = "A" if ticket < 50 else "B" if ticket < 80 else "C"
            self.assertEqual(choose_validator("prev", i, stakes), expected)
        with self.assertRaisesRegex(ValueError, "No active"):
            choose_validator("prev", 1, {})

    def test_supply_and_pre_block_stakes(self):
        victor = self.chain.book.resolve("Victor")
        self.assertTrue(all(b["validator"] == victor for b in self.blocks[1:]))
        for i in range(4):
            book = replay(self.blocks[:i+1])
            self.assertEqual(sum(o["amount"] for o in book.utxo.values()),
                             [50, 260, 270, 280][i])
        self.assertEqual(book.balance(book.resolve("Bob")), 80)
        self.assertEqual(book.balance(book.resolve("Bob"), True), 50)

    def test_wrong_wallet(self):
        c = Chain(deepcopy(self.chain.state()), {})
        self.assertEqual(c.blocks, self.blocks)
        with self.assertRaisesRegex(ValueError, "turn"):
            c.produce()
        with self.assertRaisesRegex(ValueError, "Private key"):
            c.spend("transfer", "Bob", 1, "Alice")

    def test_changed_amount(self):
        self.blocks[2]["transactions"][0]["outputs"][0]["amount"] = 999
        self.assertIn("Block 2: Transaction ID", verify_chain(self.blocks))

    def test_wrong_signature(self):
        self.blocks[2]["transactions"][0]["inputs"][0]["signature"] = "0"*128
        self.assertIn("Block 2: Wrong signature", verify_chain(self.blocks))

    def test_duplicate_spend(self):
        self.blocks[3]["transactions"].insert(0, self.blocks[2]["transactions"][0])
        self.assertIn("Block 3: Duplicate", verify_chain(self.blocks))

    def test_wrong_validator(self):
        self.blocks[3]["validator"] = self.chain.book.resolve("Bob")
        self.assertIn("Block 3: Wrong validator", verify_chain(self.blocks))

    def test_header(self):
        for field, value, reason in [("number", True, "number"), ("previous_hash", "", "previous"),
                                     ("hash", "0"*64, "block hash"), ("merkle_root", "", "Merkle"),
                                     ("signature", "", "block signature")]:
            blocks = deepcopy(self.blocks)
            blocks[1][field] = value
            self.assertIn(reason, verify_chain(blocks))
        self.blocks[2]["timestamp"] = "changed"
        self.blocks[2]["hash"] = block_hash(self.blocks[2])
        self.assertIn("signature", verify_chain(self.blocks))

    def test_missing_or_extra_reward(self):
        reward = self.blocks[1]["transactions"].pop()
        self.assertIn("one reward", verify_chain(self.blocks))
        self.blocks[1]["transactions"].extend([reward, reward])
        self.assertIn("one reward", verify_chain(self.blocks))

    def test_wrong_reward_destination(self):
        self.blocks[2]["transactions"][-1] = issue("reward", self.chain.book.resolve("Bob"), "Bob")
        self.assertIn("Wrong validator reward", verify_chain(self.blocks))

    def test_genesis_and_faucet(self):
        self.assertIn("Block 0", verify_chain([]))
        self.assertIn("Block 0", verify_chain([None]))
        genesis = self.blocks[0]
        genesis["signature"] = ""
        self.assertIn("Signed genesis", verify_chain(self.blocks))
        genesis["signature"] = None
        victor = self.chain.book.resolve("Victor")
        self.blocks[1]["transactions"].insert(0, issue("faucet", victor, "Test"))
        self.assertIn("funded", verify_chain(self.blocks))

    def test_pending_cannot_mint_or_reuse(self):
        c = Chain(deepcopy(self.chain.state()), dict(self.chain.wallet))
        with self.assertRaisesRegex(ValueError, "issuance"):
            c.queue(issue("reward", c.book.resolve("Victor"), "Victor"))
        c.spend("transfer", "Alice", 10, "Bob")
        with self.assertRaisesRegex(ValueError, "Insufficient"):
            c.spend("transfer", "Alice", 10, "Bob")
        self.assertEqual(len(c.pending), 1)

    def test_stake_returned_as_pending_change_still_counts(self):
        c = Chain(deepcopy(self.chain.state()), dict(self.chain.wallet))
        c.spend("unstake", "Bob", 20)
        c.spend("unstake", "Victor", 50)
        c.produce()
        self.assertEqual(c.book.stakes(), {c.book.resolve("Bob"): 30})
        self.assertEqual(c.next_validator(), c.book.resolve("Bob"))

    def test_no_pending_change_chains(self):
        c = Chain(deepcopy(self.chain.state()), dict(self.chain.wallet))
        c.spend("transfer", "Alice", 5, "Bob")
        with self.assertRaisesRegex(ValueError, "Insufficient"):
            c.spend("transfer", "Alice", 5, "Bob")
        c.produce()
        c.spend("transfer", "Alice", 5, "Bob")
        self.assertEqual(len(c.pending), 1)
