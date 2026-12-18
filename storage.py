# Written by OpenAI Codex for this educational project.
"""Store the whole chain in a single JSON file shared by local clients."""

import fcntl
import json
from pathlib import Path
from tempfile import NamedTemporaryFile

from blockchain import new_chain, valid_text, verify_chain

DEFAULT_FILE = Path(__file__).resolve().with_name("chain.json")


def read_state(path):
    """A missing file is handled separately from a broken existing file."""
    try:
        state = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        raise ValueError(f"Invalid JSON at line {error.lineno}, column {error.colno}") from error
    if not isinstance(state, dict) or not isinstance(state.get("blocks"), list):
        raise ValueError("Expected a JSON object with a blocks list")
    pending = state.get("pending")
    if not isinstance(pending, list) or not all(map(valid_text, pending)):
        raise ValueError("Expected a pending list of text records")
    return state


def save_state(path, state):
    """Finish writing a sibling file before atomically replacing the old one."""
    data = json.dumps(state, ensure_ascii=False, indent=2)
    stream = NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent,
                                prefix=path.name + ".", suffix=".tmp", delete=False)
    temporary = Path(stream.name)
    try:
        with stream:
            stream.write(data + "\n")
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def shared_state(path=DEFAULT_FILE, action=None, value=None):
    """Read a fresh snapshot. For a change, hold the lock through saving."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    # Use a stable lock file because the JSON file itself is replaced on save.
    lock_path = path.with_name(path.name + ".lock")
    with lock_path.open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        try:
            state = read_state(path)
        except FileNotFoundError:
            state = new_chain()
            save_state(path, state)
        if action is not None:
            error = verify_chain(state["blocks"])
            if error:
                raise ValueError(f"{error}. File left unchanged")
            action(state, value)
            save_state(path, state)
        return state
