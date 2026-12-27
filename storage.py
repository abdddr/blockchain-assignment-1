"""Shared JSON chain and separate local wallets for macOS and Linux."""
import fcntl
import json
from contextlib import ExitStack, contextmanager
from pathlib import Path
from tempfile import NamedTemporaryFile

from blockchain import Chain
from transactions import require
from wallet import check_name, public_key

DEFAULT_FILE = Path("pos-chain.json")


def read_state(path):
    state = json.loads(path.read_text(encoding="utf-8"))
    require(type(state) is dict and set(state) == {"blocks", "pending"}
            and type(state["pending"]) is list, "Invalid chain file")
    return state


def read_wallet(path):
    if not path.exists():
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))
    require(type(data) is dict, "Invalid wallet")
    for addr, entry in data.items():
        public_key(addr)
        require(type(entry) is dict and set(entry) == {"name", "d"}, "Invalid wallet entry")
        check_name(entry["name"])
        require(isinstance(entry["d"], str) and 0 < int(entry["d"], 16) < public_key(addr)[0],
                "Invalid wallet key")
    return data


def save_state(path, state):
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


@contextmanager
def shared_state(path=DEFAULT_FILE, wallet_path=None):
    path = Path(path).expanduser().resolve()
    wallet_path = (Path(wallet_path).expanduser().resolve() if wallet_path
                   else path.with_suffix(".wallet.json"))
    require(path != wallet_path, "Use a separate wallet file")
    require(all(p.suffix == ".json" for p in (path, wallet_path)), "Use .json files")
    with ExitStack() as stack:
        for target in sorted((path, wallet_path)):
            target.parent.mkdir(parents=True, exist_ok=True)
            lock = stack.enter_context(Path(str(target) + ".lock").open("a"))
            fcntl.flock(lock, fcntl.LOCK_EX)
        wallet = read_wallet(wallet_path)
        count = len(wallet)
        fresh = not path.exists()
        chain = Chain.start(wallet) if fresh else Chain(read_state(path), wallet)
        before = len(chain.blocks), len(chain.pending)
        yield chain
        if len(wallet) != count:
            save_state(wallet_path, wallet)
        if fresh or before != (len(chain.blocks), len(chain.pending)):
            save_state(path, chain.state())
