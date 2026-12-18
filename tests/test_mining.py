# Written by OpenAI Codex for this educational project.
import unittest

from block import (GENESIS_MESSAGE, NO_PREVIOUS, block_hash, genesis_block,
                   new_block, serialize_header)
from blockchain import add_record, mine, new_chain, verify_chain
from merkle import merkle_root
from mining import mine_block
from sha256 import sha256


class MiningTests(unittest.TestCase):
    def test_genesis(self):
        genesis = genesis_block()
        self.assertEqual(genesis["number"], 0)
        self.assertEqual(genesis["previous_hash"], "0" * 64)
        self.assertEqual(genesis["records"], [GENESIS_MESSAGE])
        self.assertEqual(genesis["merkle_root"], sha256(GENESIS_MESSAGE))
        self.assertEqual(genesis["hash"], block_hash(genesis))
        self.assertIsNone(verify_chain([genesis]))

    def test_header_is_deterministic(self):
        block = new_block(1, "f" * 64, 'M|":é', ["x"], "2026-01-01T00:00:01+00:00")
        reverse = dict(reversed(list(block.items())))
        reverse["hash"] = "ignored"
        self.assertEqual(serialize_header(block), serialize_header(reverse))
        self.assertIn("é", serialize_header(block))
        self.assertNotIn("records", serialize_header(block))
        self.assertNotIn("ignored", serialize_header(reverse))
        for key in ("number", "timestamp", "previous_hash", "merkle_root", "miner", "nonce"):
            changed = dict(block)
            changed[key] = "changed"
            self.assertNotEqual(block_hash(block), block_hash(changed))

    def test_first_valid_nonce(self):
        genesis = new_block(0, NO_PREVIOUS, "Genesis", [GENESIS_MESSAGE],
                            "2026-01-01T00:00:00+00:00")
        genesis["hash"] = block_hash(genesis)
        pending = ["Alice -> Bob: 30"]
        block = mine_block(genesis, pending, "Miner1", "2026-01-01T00:00:01+00:00")
        self.assertEqual(block["nonce"], 23)
        self.assertEqual(block["hash"],
                         "006bc2877a0e2684ded0aeeefe355b6be89b372a7e143fd843677458dd73928c")
        for nonce in range(block["nonce"]):
            self.assertFalse(block_hash(dict(block, nonce=nonce)).startswith("00"))
        self.assertEqual(pending, ["Alice -> Bob: 30"])

    def test_all_pending_in_order_and_reward_first(self):
        state = new_chain()
        records = ["Alice -> Bob: 30", "Bob -> Carol: 10", "Carol -> Alice: 5"]
        for record in records:
            add_record(state, record)
        block = mine(state, "Miner1")
        self.assertEqual(block["records"], ["reward -> Miner1: 50"] + records)
        self.assertEqual(block["merkle_root"], merkle_root(block["records"]))
        self.assertEqual(block["previous_hash"], state["blocks"][0]["hash"])
        self.assertTrue(block["hash"].startswith("00"))
        self.assertEqual(state["blocks"][1], block)
        self.assertEqual(state["pending"], [])

    def test_reward_only(self):
        state = new_chain()
        block = mine(state, "Miner2")
        self.assertEqual(block["records"], ["reward -> Miner2: 50"])
        self.assertEqual(block["merkle_root"], sha256("reward -> Miner2: 50"))
        self.assertIsNone(verify_chain(state["blocks"]))

    def test_rejected_inputs_leave_state_intact(self):
        state = new_chain()
        with self.assertRaises(ValueError):
            add_record(state, "  ")
        add_record(state, "saved")
        with self.assertRaises(ValueError):
            mine(state, "")
        self.assertEqual(len(state["blocks"]), 1)
        self.assertEqual(state["pending"], ["saved"])
