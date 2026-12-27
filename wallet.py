"""Account names are labels. The full RSA public key is the address."""
import re

from asymmetric import EXPONENT, generate_keys


def address_of(public):
    n, e = public
    return f"{n:x}:{e:x}"


def public_key(address):
    if not isinstance(address, str) or not re.fullmatch("[0-9a-f]{128}:10001", address):
        raise ValueError("Invalid public address")
    n = int(address.split(":")[0], 16)
    if n.bit_length() != 512 or n % 2 == 0:
        raise ValueError("Invalid RSA modulus")
    return n, EXPONENT


def check_name(name):
    if not isinstance(name, str) or not re.fullmatch("[A-Za-z][A-Za-z0-9_-]{0,23}", name):
        raise ValueError("Use a short name starting with a letter")


def create_key(wallet, name):
    check_name(name)
    if any(entry["name"].lower() == name.lower() for entry in wallet.values()):
        raise ValueError("Name already in use in this wallet")
    public, private = generate_keys()
    address = address_of(public)
    wallet[address] = {"name": name, "d": format(private[1], "x")}
    return address


def private_key(wallet, address):
    if address not in wallet:
        raise ValueError("Private key is not in this wallet")
    return public_key(address)[0], int(wallet[address]["d"], 16)
