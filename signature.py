"""RSA operations on the integer value of the Assignment 1 SHA-256 digest."""
from asymmetric import apply_key
from sha256 import sha256


def sign(message, private_key):
    digest = int(sha256(message), 16)
    return format(apply_key(digest, private_key), "0128x")


def verify(message, signature, public_key):
    if not isinstance(signature, str) or len(signature) != 128:
        return False
    if any(c not in "0123456789abcdef" for c in signature):
        return False
    value = int(signature, 16)
    if value >= public_key[0]:
        return False
    return apply_key(value, public_key) == int(sha256(message), 16)


if __name__ == "__main__":
    from asymmetric import generate_keys, encrypt, decrypt

    public, private = generate_keys()
    other, _ = generate_keys()
    text = input("Message: ")
    chunks = encrypt(text, public)
    print("Modulus:", public[0].bit_length(), "bits | Chunks:", len(chunks))
    print("First encrypted chunk:", format(chunks[0], "x"))
    print("Decrypted:", decrypt(chunks, private))
    proof = sign(text, private)
    print("Original message:", verify(text, proof, public))
    print("Changed message: ", verify(text + "!", proof, public))
    print("Different key:   ", verify(text, proof, other))
