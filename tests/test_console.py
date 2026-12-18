# Written by OpenAI Codex for this educational project.
"""Drive real console processes against one temporary file."""

import json
import os
from pathlib import Path
import select
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

PROGRAM = Path(__file__).resolve().parents[1] / "main.py"


class ConsoleTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "chain.json"

    def stop_client(self, process):
        try:
            process.communicate(b"0\n", timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
            process.communicate()
            self.fail("Client did not stop")
        self.assertEqual(process.returncode, 0)

    def start_client(self, name, path):
        process = subprocess.Popen(
            [sys.executable, "-u", str(PROGRAM), "--file", str(path)],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        )
        self.addCleanup(self.stop_client, process)
        output = self.send(process, name)
        self.assertIn(f"Miner: {name}", output)
        self.assertIn(str(path.resolve()), output)
        return process

    def send(self, process, *answers):
        """Wait for the next menu so tests never rely on timing or sleeps."""
        process.stdin.write(("\n".join(answers) + "\n").encode())
        process.stdin.flush()
        output = b""
        while not output.endswith(b"Choice: "):
            ready, _, _ = select.select([process.stdout], [], [], 30)
            self.assertTrue(ready, f"Timed out waiting for menu: {output!r}")
            part = os.read(process.stdout.fileno(), 4096)
            self.assertTrue(part, f"Client closed unexpectedly: {output!r}")
            output += part
        return output.decode()

    def test_two_live_clients_and_tampered_copy(self):
        first = self.start_client("Miner1", self.path)
        second = self.start_client("Miner2", self.path)
        records = ["Alice -> Bob: 30", "Bob -> Carol: 10", "Carol -> Alice: 5"]
        for record in records:
            self.assertIn("Record added", self.send(first, "1", record))
        waiting = self.send(second, "2")
        for record in records:
            self.assertIn(record, waiting)
        mined = self.send(first, "3")
        for text in ["Block 1", "Records: 4", "Merkle root:", "Nonce:", "Block hash:",
                     "reward -> Miner1: 50"] + records:
            self.assertIn(text, mined)
        verified = self.send(second, "4")
        self.assertIn("Blockchain is valid", verified)
        self.assertIn("Blocks: 2", verified)
        self.send(second, "1", "Bob -> Alice: 7")
        self.assertIn("reward -> Miner2: 50", self.send(second, "3"))
        self.assertIn("Blockchain is valid", self.send(first, "4"))
        self.assertIn("Block 3 | Miner: Miner1 | Records: 1", self.send(first, "3"))
        self.assertIn("Waiting records: 0", self.send(second, "2"))
        details = self.send(second, "5", "1")
        self.assertIn("Blocks: 4", details)
        self.assertIn(records[0], details)
        proof = self.send(second, "6", "1", "2")
        for text in ["Merkle proof is valid", "left:", "right:", "Record: " + records[0]]:
            self.assertIn(text, proof)
        self.assertIn("Blockchain is valid", self.send(second, "4"))

        copy = self.path.with_name("chain-edited.json")
        shutil.copyfile(self.path, copy)
        data = json.loads(copy.read_text())
        self.assertEqual(len(data["blocks"]), 4)
        data["blocks"][1]["records"][1] = "Alice -> Bob: 999"
        copy.write_text(json.dumps(data))
        inspector = self.start_client("Miner2", copy)
        self.assertIn("Block 1: wrong Merkle root", self.send(inspector, "4"))
        self.assertIn("Blockchain is valid", self.send(first, "4"))

    def test_bad_menu_entries_and_single_record(self):
        user = self.start_client("Reader", self.path)
        self.assertIn("Unknown option", self.send(user, "9"))
        self.assertIn("nonempty text", self.send(user, "1", " ", "new"))
        self.assertIn("Enter a number", self.send(user, "5", "-1", "abc", ""))
        output = self.send(user, "6", "99", "0", "-1", "1")
        self.assertIn("No siblings", output)
        self.assertIn("Merkle proof is valid", output)

    def test_bad_json_and_recovery(self):
        self.path.write_text("{broken")
        user = self.start_client("Reader", self.path)
        self.assertIn("Invalid JSON", self.send(user, "4"))
        self.assertEqual(self.path.read_text(), "{broken")
        self.path.unlink()
        self.assertIn("Blockchain is valid", self.send(user, "4"))

    def test_empty_name_and_end_of_input(self):
        result = subprocess.run(
            [sys.executable, str(PROGRAM), "--file", str(self.path)],
            input="   \nMiner1\n", capture_output=True, text=True, timeout=10, check=True,
        )
        self.assertIn("nonempty text", result.stdout)
        self.assertIn("Goodbye.", result.stdout)
