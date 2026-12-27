import unittest

from asymmetric import apply_key, decrypt, encrypt, generate_keys, inverse, is_prime, mod_exp
from signature import sign, verify


class KeyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pub, cls.key = generate_keys()
        cls.other, cls.wrong = generate_keys()

    def test_assignment_vector(self):
        self.assertEqual(inverse(17, 3120), 2753)
        self.assertEqual(apply_key(65, (3233, 17)), 2790)
        self.assertEqual(apply_key(2790, (3233, 2753)), 65)
        self.assertEqual(mod_exp(7, 0, 13), 1)
        with self.assertRaises(ValueError):
            inverse(6, 9)

    def test_prime_check(self):
        for value in (2, 3, 23, 127, 65537):
            self.assertTrue(is_prime(value))
        for value in (-2, 0, 1, 4, 561, 1105, 97 * 101):
            self.assertFalse(is_prime(value))

    def test_distinct_moduli(self):
        self.assertNotEqual(self.pub[0], self.other[0])
        self.assertEqual(self.pub[0].bit_length(), 512)

    def test_round_trip(self):
        for text in ("", "Hello", "a" * 62, "b" * 63, "\x00Привет 🌐" * 30):
            self.assertEqual(decrypt(encrypt(text, self.pub), self.key), text)

    def test_different_key(self):
        text = "This message spans multiple RSA chunks. " * 5
        try:
            result = decrypt(encrypt(text, self.pub), self.wrong)
        except ValueError:
            return
        self.assertNotEqual(result, text)

    def test_signature(self):
        proof = sign("Pay 30", self.key)
        self.assertTrue(verify("Pay 30", proof, self.pub))
        self.assertFalse(verify("Pay 31", proof, self.pub))
        self.assertFalse(verify("Pay 30", proof, self.other))
        for malformed in ("", proof.upper(), "f" * 128, "+1", None):
            self.assertFalse(verify("Pay 30", malformed, self.pub))
