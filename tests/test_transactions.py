import unittest
from copy import deepcopy

from sha256 import sha256
from transactions import Ledger, check_format, issue, message, output, transaction
from wallet import create_key, private_key


class CoinTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        wallet = {}
        cls.v, cls.a, cls.b = [create_key(wallet, name) for name in ("Victor", "Alice", "Bob")]
        cls.vk, cls.ak, cls.bk = [private_key(wallet, a) for a in (cls.v, cls.a, cls.b)]

    def setUp(self):
        self.book = Ledger()
        for addr, name in [(self.v, "Victor"), (self.a, "Alice"), (self.b, "Bob")]:
            kind = "genesis" if addr == self.v else "faucet"
            self.book.apply(issue(kind, addr, name), system=kind)
        self.ref = next(r for r, o in self.book.utxo.items() if o["address"] == self.a)

    def pay(self, amount=30, key=None):
        return self.book.payment("transfer", self.a, self.b, amount, key or self.ak, "lunch")

    def test_change_and_combined_inputs(self):
        self.book.apply(self.pay())
        self.assertEqual(self.book.balance(self.a), 70)
        self.assertEqual(self.book.balance(self.b), 130)
        tx = self.book.payment("transfer", self.b, self.a, 110, self.bk)
        self.assertEqual(len(tx["inputs"]), 2)
        self.book.apply(tx)
        self.assertEqual(self.book.balance(self.b), 20)

    def test_bad_amounts(self):
        for value in (0, -5, 1.25, True, "10", 101):
            with self.assertRaises(ValueError):
                self.pay(value)

    def test_bad_spends(self):
        for refs, amount, error in [([self.ref] * 2, 200, "Repeated"), ([], 5, "Missing"),
                                    ([("0"*64, 0)], 100, "Missing"), ([self.ref], 99, "totals")]:
            with self.assertRaisesRegex(ValueError, error):
                self.book.apply(transaction("transfer", refs, [output(self.b, amount)], key=self.ak))
        with self.assertRaisesRegex(ValueError, "signature"):
            self.book.apply(self.pay(key=self.bk))
        self.assertEqual(self.book.balance(self.a), 100)

    def test_signed_fields(self):
        tx = self.pay()
        for field, value in [("note", "dinner"), ("timestamp", "x"), ("type", "stake")]:
            changed = deepcopy(tx)
            changed[field] = value
            with self.assertRaisesRegex(ValueError, "ID"):
                check_format(changed)
        tx["inputs"][0]["signature"] = "0" * 128
        check_format(tx)
        with self.assertRaisesRegex(ValueError, "signature"):
            self.book.apply(tx)

    def test_reservations(self):
        first, second = self.pay(10), self.pay(20)
        self.book.apply(first)
        with self.assertRaisesRegex(ValueError, "spent"):
            self.book.apply(second)

    def test_lock_and_release(self):
        with self.assertRaisesRegex(ValueError, "last stake"):
            self.book.apply(self.book.payment("unstake", self.v, self.v, 50, self.vk))
        self.book.apply(self.book.payment("stake", self.a, self.a, 60, self.ak))
        with self.assertRaisesRegex(ValueError, "Insufficient"):
            self.pay(50)
        self.book.apply(self.book.payment("unstake", self.a, self.a, 15, self.ak))
        self.assertEqual(self.book.balance(self.a), 55)
        self.assertEqual(self.book.balance(self.a, True), 45)

    def test_only_one_faucet(self):
        for addr in (self.v, self.a):
            with self.assertRaisesRegex(ValueError, "funded"):
                self.book.apply(issue("faucet", addr, "Extra"), system="faucet")

    def test_locked_input_cannot_pay_or_stake_again(self):
        ref = next(r for r, o in self.book.utxo.items() if o["address"] == self.v)
        for kind in ("stake", "transfer"):
            tx = transaction(kind, [ref], [output(self.v, 50, kind == "stake")], key=self.vk)
            with self.assertRaisesRegex(ValueError, "lock state"):
                self.book.apply(tx)

    def test_reusing_signature_after_editing_note_or_destination(self):
        for note, receiver in [("other", self.b), ("lunch", self.v)]:
            original = self.pay()
            altered = self.book.payment("transfer", self.a, receiver, 30, self.ak, note)
            altered["timestamp"] = original["timestamp"]
            altered["id"] = sha256(message(altered))
            altered["inputs"][0]["signature"] = original["inputs"][0]["signature"]
            with self.assertRaisesRegex(ValueError, "signature"):
                self.book.apply(altered)
