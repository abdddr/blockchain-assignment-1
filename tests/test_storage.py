# Written by OpenAI Codex for this educational project.
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from blockchain import add_record, mine, verify_chain
from storage import shared_state


class StorageTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "chain.json"

    def test_new_subfolder(self):
        path = self.path.parent / "demo" / "chain.json"
        state = shared_state(path)
        self.assertEqual(state, json.loads(path.read_text()))

    def test_initialize_only_once(self):
        first = shared_state(self.path)
        self.assertEqual(len(first["blocks"]), 1)
        self.assertEqual(first["pending"], [])
        self.assertEqual(first, shared_state(self.path))
        self.assertEqual(first, json.loads(self.path.read_text()))

    def test_two_clients_see_updates(self):
        first = shared_state(self.path, add_record, "first")
        second = shared_state(self.path, add_record, "second")
        self.assertEqual(first["pending"], ["first"])
        self.assertEqual(second["pending"], ["first", "second"])
        shared_state(self.path, mine, "Miner1")
        reloaded = shared_state(self.path)
        self.assertEqual(reloaded["pending"], [])
        self.assertEqual(reloaded["blocks"][1]["records"][1:], ["first", "second"])
        self.assertIsNone(verify_chain(reloaded["blocks"]))

    def test_bad_files_are_not_overwritten(self):
        for data in ["", "{", "[]", "{}", '{"blocks":[],"pending":[42]}',
                     '{"blocks":[],"pending":[]}', '{"blocks":[null],"pending":[]}']:
            with self.subTest(data=data):
                self.path.write_text(data)
                with self.assertRaises(ValueError):
                    shared_state(self.path, add_record, "test")
                self.assertEqual(self.path.read_text(), data)

    def test_invalid_chain_blocks_writes(self):
        state = shared_state(self.path)
        state["blocks"][0]["records"][0] = "edited"
        self.path.write_text(json.dumps(state))
        for action in (add_record, mine):
            with self.assertRaisesRegex(ValueError, "Block 0: wrong Merkle root"):
                shared_state(self.path, action, "test")
        self.assertEqual(shared_state(self.path), state)

    def test_failed_replace_preserves_original(self):
        before = shared_state(self.path, add_record, "saved")
        with patch.object(Path, "replace", side_effect=OSError("save failed")):
            with self.assertRaises(OSError):
                shared_state(self.path, add_record, "new")
        self.assertEqual(shared_state(self.path), before)
        self.assertEqual(list(self.path.parent.glob("*.tmp")), [])
