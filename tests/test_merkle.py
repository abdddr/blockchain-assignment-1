# Written by OpenAI Codex for this educational project.
import json
import unittest

from merkle import build_tree, merkle_proof, merkle_root, verify_proof
from sha256 import sha256


class MerkleTests(unittest.TestCase):
    def test_assignment_roots(self):
        self.assertEqual(merkle_root(["a", "b"]),
                         "62af5c3cb8da3e4f25061e829ebeea5c7513c54949115b1acc225930a90154da")
        self.assertEqual(merkle_root(["a", "b", "c"]),
                         "0bdf27bf7ec894ca7cadfe491ec1a3ece840f117989e8c5e9bd7086467bf6c38")

    def test_single_leaf(self):
        root = merkle_root(["only"])
        self.assertEqual(root, sha256("only"))
        self.assertEqual(merkle_proof(["only"], 0), [])
        self.assertTrue(verify_proof("only", [], root))
        self.assertFalse(verify_proof("edited", [], root))

    def test_odd_levels_and_order(self):
        records = list("abcde")
        levels = build_tree(records)
        self.assertEqual([len(row) for row in levels], [5, 3, 2, 1])
        last = sha256("e")
        parent = sha256(last + last)
        proof = merkle_proof(records, 4)
        self.assertEqual(proof, [("right", last), ("right", parent), ("left", levels[2][0])])
        self.assertNotEqual(merkle_root(records), merkle_root(records[::-1]))
        self.assertEqual(records, list("abcde"))

    def test_paths_without_the_tree(self):
        for size in range(1, 11):
            records = [str(i % 3) for i in range(size)]
            root = merkle_root(records)
            for i, record in enumerate(records):
                with self.subTest(size=size, index=i):
                    path = merkle_proof(records, i)
                    exported = json.loads(json.dumps(path))
                    self.assertTrue(verify_proof(record, exported, root))
                    self.assertFalse(verify_proof(record + "!", path, root))
                    self.assertFalse(verify_proof(record, path, "0" * 64))

    def test_bad_proofs(self):
        root = merkle_root(["a", "b"])
        for proof in [None, [], [None], [("right",)], [("left", sha256("b"))],
                      [("right", sha256("c"))], [("up", sha256("b"))],
                      [("right", "z" * 64)], [("right", sha256("b").upper())]]:
            self.assertFalse(verify_proof("a", proof, root))

    def test_empty_and_bad_indices(self):
        with self.assertRaises(ValueError):
            merkle_root([])
        for index in (-1, 2):
            with self.assertRaises(IndexError):
                merkle_proof(["a", "b"], index)
