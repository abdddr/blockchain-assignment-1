# Written by OpenAI Codex for this educational project.
import unittest

from sha256 import different_bits, pad_message, rotate_right, sha256


class HashTests(unittest.TestCase):
    def test_published_vectors(self):
        vectors = [
            ("", "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"),
            ("abc", "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"),
            ("abcdbcdecdefdefgefghfghighijhijkijkljklmklmnlmnomnopnopq",
             "248d6a61d20638b8e5c026930c3e6039a33ce45964ff2167f6ecedd419db06c1"),
            ("abcdefghbcdefghicdefghijdefghijkefghijklfghijklmghijklmnhijklmno"
             "ijklmnopjklmnopqklmnopqrlmnopqrsmnopqrstnopqrstu",
             "cf5b16a778af8380036ce59e7b0492370b249b11e8f07a51afac45037afee9d1"),
        ]
        for message, expected in vectors:
            with self.subTest(length=len(message)):
                self.assertEqual(sha256(message), expected)
                self.assertEqual(sha256(message.encode()), expected)

    def test_nist_short_messages(self):
        # NIST CAVS 11.0, SHA256ShortMsg.rsp. Source links are in README.md.
        vectors = [
            (55, "3ebfb06db8c38d5ba037f1363e118550aad94606e26835a01af05078533cc25f"
                 "2f39573c04b632f62f68c294ab31f2a3e2a1a0d8c2be51",
             "6595a2ef537a69ba8583dfbf7f5bec0ab1f93ce4c8ee1916eff44a93af5749c4"),
            (56, "2d52447d1244d2ebc28650e7b05654bad35b3a68eedc7f8515306b496d75f3e7"
                 "3385dd1b002625024b81a02f2fd6dffb6e6d561cb7d0bd7a",
             "cfb88d6faf2de3a69d36195acec2e255e2af2b7d933997f348e09f6ce5758360"),
            (63, "e2f76e97606a872e317439f1a03fcd92e632e5bd4e7cbc4e97f1afc19a16fde9"
                 "2d77cbe546416b51640cddb92af996534dfd81edb17c4424cf1ac4d75aceeb",
             "18041bd4665083001fba8c5411d2d748e8abbfdcdfd9218cb02b68a78e7d4c23"),
            (64, "5a86b737eaea8ee976a0a24da63e7ed7eefad18a101c1211e2b3650c5187c2a8"
                 "a650547208251f6d4237e661c7bf4c77f335390394c37fa1a9f9be836ac28509",
             "42e61e174fbb3897d6dd6cef3dd2802fe67b331953b06114a65c772859dfc1aa"),
        ]
        for length, raw, expected in vectors:
            with self.subTest(length=length):
                data = bytes.fromhex(raw)
                self.assertEqual(len(data), length)
                self.assertEqual(sha256(data), expected)

    def test_65_bytes(self):
        self.assertEqual(sha256(b"a" * 65),
                         "635361c48bb9eab14198e76ea8ab7f1a41685d6ad62aa9146d301d4f17eb0ae0")

    def test_padding(self):
        for length in (0, 1, 55, 56, 63, 64, 65, 119, 120, 255):
            data = b"x" * length
            padded = pad_message(data)
            self.assertEqual(len(padded), ((length + 9 + 63) // 64) * 64)
            self.assertEqual(padded[:length], data)
            self.assertEqual(padded[length], 128)
            self.assertFalse(any(padded[length + 1:-8]))
            self.assertEqual(int.from_bytes(padded[-8:], "big"), length * 8)

    def test_utf8_and_mutable_bytes(self):
        data = bytearray.fromhex("c3a9")
        self.assertEqual(sha256("é"), sha256(data))
        self.assertEqual(data, b"\xc3\xa9")

    def test_rotation(self):
        self.assertEqual(rotate_right(0x00000003, 1), 0x80000001)

    def test_avalanche(self):
        self.assertEqual(different_bits(sha256("abc"), sha256("abb")), 124)
        self.assertEqual(different_bits(sha256("abc"), sha256("abc")), 0)
        self.assertEqual(different_bits("0" * 64, "f" * 64), 256)

    def test_bad_input(self):
        with self.assertRaises(TypeError):
            sha256(12)
