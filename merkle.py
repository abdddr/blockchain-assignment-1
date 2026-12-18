# Written by OpenAI Codex for this educational project.
"""Ordered Merkle trees using lowercase hexadecimal text at every level."""

from sha256 import sha256


def build_tree(records):
    """Keep the original width of each level, from the leaves to the root."""
    if not records:
        raise ValueError("A tree needs at least one record")
    level = [sha256(record) for record in records]
    levels = [level]
    while len(level) > 1:
        parents = []
        for i in range(0, len(level), 2):
            left = level[i]
            right = level[i + 1] if i + 1 < len(level) else left
            parents.append(sha256(left + right))
        level = parents
        levels.append(level)
    return levels


def merkle_root(records):
    return build_tree(records)[-1][0]


def merkle_proof(records, index):
    """Return (side, sibling hash) steps for a zero-based record index."""
    if not 0 <= index < len(records):
        raise IndexError("Record index out of range")
    proof = []
    for level in build_tree(records)[:-1]:
        if index % 2 == 1:
            proof.append(("left", level[index - 1]))
        elif index + 1 < len(level):
            proof.append(("right", level[index + 1]))
        else:
            proof.append(("right", level[index]))
        index //= 2
    return proof


def is_digest(value):
    return (isinstance(value, str) and len(value) == 64
            and all(ch in "0123456789abcdef" for ch in value))


def verify_proof(record, proof, root):
    """Only the record, its sibling path and the trusted root are needed."""
    if not isinstance(record, str) or not isinstance(proof, list) or not is_digest(root):
        return False
    current = sha256(record)
    for step in proof:
        if not isinstance(step, (tuple, list)) or len(step) != 2:
            return False
        side, sibling = step
        if not is_digest(sibling):
            return False
        if side == "left":
            current = sha256(sibling + current)
        elif side == "right":
            current = sha256(current + sibling)
        else:
            return False
    return current == root
