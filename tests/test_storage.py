import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from storage import read_state, shared_state


class StorageTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "demo" / "chain.json"

    def test_private_wallet(self):
        with shared_state(self.path) as c:
            c.account("Alice")
        wallet = self.path.with_suffix(".wallet.json")
        self.assertEqual(wallet.stat().st_mode & 0o777, 0o600)
        for item in json.loads(wallet.read_text()).values():
            self.assertNotIn(item["d"], self.path.read_text())
        self.assertNotIn("balance", self.path.read_text())
        with self.assertRaisesRegex(ValueError, "separate"):
            with shared_state(self.path, self.path):
                pass

    def test_own_keys_only(self):
        with shared_state(self.path):
            pass
        other = self.path.with_name("other.json")
        with shared_state(self.path, other) as c:
            c.account("Bob")
        with shared_state(self.path) as c:
            c.produce()
            self.assertEqual(c.book.balance(c.book.resolve("Bob")), 100)
            with self.assertRaisesRegex(ValueError, "Private key"):
                c.spend("stake", "Bob", 50)

    def test_invalid_chain_blocks_writes(self):
        with shared_state(self.path):
            pass
        for data in ["", "{", "[]", "{}", '{"blocks":[],"pending":[]}',
                     '{"blocks":[null],"pending":[]}']:
            self.path.write_text(data)
            with self.assertRaises(ValueError):
                with shared_state(self.path):
                    pass
            self.assertEqual(self.path.read_text(), data)

    def test_failed_replace_preserves_original(self):
        with shared_state(self.path):
            pass
        before = read_state(self.path)
        with patch.object(Path, "replace", side_effect=OSError("save failed")):
            with self.assertRaises(OSError):
                with shared_state(self.path) as c:
                    c.produce()
        self.assertEqual(read_state(self.path), before)
        self.assertEqual(list(self.path.parent.glob("*.tmp")), [])
