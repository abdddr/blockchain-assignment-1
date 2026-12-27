"""Textbook RSA for local demonstrations only. No padding or production guarantees."""
import os

EXPONENT = 65537


def mod_exp(base, exponent, modulus):
    """Square the base at each bit. Multiply it in for each set bit."""
    if modulus < 2 or exponent < 0:
        raise ValueError("Invalid modulus or exponent")
    result = 1
    base %= modulus
    while exponent:
        if exponent & 1:
            result = result * base % modulus
        base = base * base % modulus
        exponent >>= 1
    return result


def inverse(a, modulus):
    """Extended Euclidean algorithm, tracking the coefficient of a."""
    r, s = modulus, a
    x, y = 0, 1
    while s:
        q = r // s
        r, s = s, r - q * s
        x, y = y, x - q * y
    if r != 1:
        raise ValueError("No modular inverse")
    return x % modulus


def random_below(limit):
    width = limit.bit_length()
    while True:
        candidate = int.from_bytes(os.urandom((width + 7) // 8), "big")
        candidate &= (1 << width) - 1
        if candidate < limit:
            return candidate


def is_prime(n, rounds=32):
    """Miller-Rabin probable prime test for RSA key generation."""
    if n < 2 or rounds < 1:
        return False
    for prime in (2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37, 41, 43, 47):
        if n % prime == 0:
            return n == prime
    odd, shifts = n - 1, 0
    while odd % 2 == 0:
        shifts += 1
        odd //= 2
    for _ in range(rounds):
        base = 2 + random_below(n - 3)
        value = mod_exp(base, odd, n)
        if value in (1, n - 1):
            continue
        for _ in range(shifts - 1):
            value = value * value % n
            if value == n - 1:
                break
        else:
            return False
    return True


def _prime():
    while True:
        # Two high bits guarantee a 512-bit product of two 256-bit primes.
        n = int.from_bytes(os.urandom(32), "big") | (3 << 254) | 1
        if (n - 1) % EXPONENT and is_prime(n):
            return n


def generate_keys():
    p, q = _prime(), _prime()
    while p == q:
        q = _prime()
    n = p * q
    d = inverse(EXPONENT, (p - 1) * (q - 1))
    return (n, EXPONENT), (n, d)


def apply_key(number, key):
    n, exponent = key
    if not 0 <= number < n:
        raise ValueError("Number outside the RSA modulus")
    return mod_exp(number, exponent, n)


def encrypt(message, public_key):
    """Encode UTF-8 in short chunks. A marker preserves leading zero bytes."""
    data = message.encode("utf-8")
    size = (public_key[0].bit_length() - 1) // 8 - 1
    if size < 1:
        raise ValueError("Key is too small for text")
    chunks = []
    for start in range(0, max(1, len(data)), size):
        chunk = b"\x01" + data[start:start + size]
        chunks.append(apply_key(int.from_bytes(chunk, "big"), public_key))
    return chunks


def decrypt(ciphertext, private_key):
    if not ciphertext:
        raise ValueError("Missing ciphertext")
    data = bytearray()
    for chunk in ciphertext:
        number = apply_key(chunk, private_key)
        raw = number.to_bytes((number.bit_length() + 7) // 8, "big")
        if not raw.startswith(b"\x01"):
            raise ValueError("Wrong key or invalid chunk")
        data.extend(raw[1:])
    return data.decode("utf-8")
