# Written by OpenAI Codex for this educational project.
import unittest
from copy import deepcopy

from block import block_hash
from blockchain import add_record, mine, new_chain, verify_chain
from merkle import merkle_root


class VerificationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        state = new_chain()
        add_record(state, "Alice -> Bob: 30")
        mine(state, "Miner1")
        mine(state, "Miner2")
        cls.original = state["blocks"]

    def setUp(self):
        self.blocks = deepcopy(self.original)

    def test_valid_chain(self):
        self.assertIsNone(verify_chain(self.blocks))
        self.assertEqual(self.blocks, self.original)

    def test_first_error_wins(self):
        self.blocks[1]["records"][1] = "Alice -> Bob: 999"
        self.blocks[2]["hash"] = "wrong"
        self.assertEqual(verify_chain(self.blocks), "Block 1: wrong Merkle root")

    def test_modified_genesis(self):
        self.blocks[0]["records"] = ["edited"]
        self.assertEqual(verify_chain(self.blocks), "Block 0: wrong Merkle root")
        self.blocks[0]["merkle_root"] = merkle_root(["edited"])
        self.blocks[0]["hash"] = block_hash(self.blocks[0])
        self.assertEqual(verify_chain(self.blocks), "Block 0: invalid genesis block")

    def test_previous_hash(self):
        self.blocks[2]["previous_hash"] = "f" * 64
        self.assertEqual(verify_chain(self.blocks), "Block 2: wrong previous hash")

    def test_wrong_number(self):
        self.blocks[1]["number"] = 4
        self.assertEqual(verify_chain(self.blocks),
                         "Block 1: wrong block number (expected 1, found 4)")

    def test_changed_header_or_hash(self):
        self.blocks[2]["timestamp"] = "changed"
        self.assertEqual(verify_chain(self.blocks), "Block 2: wrong block hash")
        self.blocks[1]["hash"] = "00ff"
        self.assertEqual(verify_chain(self.blocks), "Block 1: wrong block hash")

    def test_invalid_proof_of_work_with_matching_hash(self):
        block = self.blocks[2]
        while block["hash"].startswith("00"):
            block["nonce"] += 1
            block["hash"] = block_hash(block)
        self.assertEqual(verify_chain(self.blocks), "Block 2: invalid Proof of Work (expected 00)")

    def test_bad_reward_even_after_remining(self):
        block = self.blocks[2]
        block["records"][0] = "reward -> Miner2: 500"
        block["merkle_root"] = merkle_root(block["records"])
        block["nonce"] = 0
        block["hash"] = block_hash(block)
        while not block["hash"].startswith("00"):
            block["nonce"] += 1
            block["hash"] = block_hash(block)
        self.assertEqual(verify_chain(self.blocks), "Block 2: wrong miner reward")

    def test_missing_or_malformed_data(self):
        self.assertEqual(verify_chain([]), "Block 0: missing genesis block")
        self.assertEqual(verify_chain([None]), "Block 0: expected a block object")
        del self.blocks[1]["miner"]
        self.assertEqual(verify_chain(self.blocks), "Block 1: missing miner")
        for field, value in [("nonce", -1), ("nonce", True), ("number", False),
                             ("miner", None), ("records", []), ("records", [33]),
                             ("timestamp", []), ("records", ["\ud800"])]:
            with self.subTest(field=field, value=repr(value)):
                bad = dict(self.original[0])
                bad[field] = value
                self.assertTrue(verify_chain([bad]).startswith("Block 0:"))
