"""Drive real console processes against one temporary file."""

import json
import os
from pathlib import Path
import re
import select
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

    def start_client(self, path):
        process = subprocess.Popen(
            [sys.executable, "-u", str(PROGRAM), "--file", str(path)],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        )
        self.addCleanup(self.stop_client, process)
        output = self.send(process)
        self.assertIn("Proof of Stake", output)
        self.assertIn(str(path.resolve()), output)
        return process

    def send(self, process, *answers):
        """Wait for the next menu so tests never rely on timing or sleeps."""
        if answers:
            process.stdin.write(("\n".join(answers) + "\n").encode())
            process.stdin.flush()
        output = b""
        while not output.endswith(b"pos> "):
            ready, _, _ = select.select([process.stdout], [], [], 30)
            self.assertTrue(ready, f"Timed out waiting for menu: {output!r}")
            part = os.read(process.stdout.fileno(), 4096)
            self.assertTrue(part, f"Client closed unexpectedly: {output!r}")
            output += part
        return output.decode()

    def test_two_live_clients(self):
        a = self.start_client(self.path)
        b = self.start_client(self.path)
        for name in ("Alice", "Bob"):
            self.assertIn("faucet", self.send(a, "new " + name))
        self.assertIn("Waiting: 2", self.send(b, "pending"))
        self.assertIn("Block 1 signed by Victor", self.send(b, "create"))
        output = self.send(a, "send Alice Bob 30 lunch")
        prefix = re.search("Waiting: ([0-9a-f]{12})", output).group(1)
        self.assertIn("Status: waiting", self.send(b, "tx " + prefix))
        self.assertIn("signed by Victor", self.send(a, "create"))
        self.assertIn("confirmed in block 2", self.send(b, "tx " + prefix))
        self.assertIn("Available: 70", self.send(b, "account Alice"))
        self.assertIn("Available: 130", self.send(a, "account Bob"))
        self.assertIn("Available: 20", self.send(b, "account Victor"))
        self.assertIn("Insufficient", self.send(a, "send Bob Alice 500"))
        self.assertIn("locked", self.send(b, "stake Bob 50"))
        self.assertIn("Block 3", self.send(a, "create"))
        self.assertIn("have 80", self.send(a, "send Bob Alice 130"))
        self.assertIn("Merkle proof is valid", self.send(b, "proof 2 1"))
        self.assertIn("Validator: Victor", self.send(b, "block 2"))
        self.assertIn("Blockchain is valid", self.send(b, "verify"))
        self.assertIn("Waiting:", self.send(a, "unstake Bob 10"))
        self.send(b, "create")
        self.assertIn("Locked: 40", self.send(a, "account Bob"))
        before = self.path.read_bytes()
        result = subprocess.run([sys.executable, str(PROGRAM.with_name("checks.py")),
                                 "--file", str(self.path)], text=True, capture_output=True, check=True)
        self.assertIn("4 of 4", result.stdout)
        self.assertEqual(before, self.path.read_bytes())

    def test_bad_commands_do_not_close_session(self):
        a = self.start_client(self.path)
        for bad in ("send", "new !", "new Victor", "block -1", "tx bad", "proof 0 2",
                    "stake Victor -5", "unstake Victor 50", "send Victor Victor 0.5"):
            self.assertRegex(self.send(a, bad), "Rejected|Unknown command")
        self.assertIn("Blockchain is valid", self.send(a, "verify"))

    def test_verify_reports_bad_disk_data(self):
        a = self.start_client(self.path)
        state = json.loads(self.path.read_text())
        state["blocks"][0]["hash"] = "1" * 64
        self.path.write_text(json.dumps(state))
        self.assertIn("Block 0: Wrong block hash", self.send(a, "verify"))
