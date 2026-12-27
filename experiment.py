"""Run a fresh series in memory. Each block is signed and verified."""
from collections import Counter

from blockchain import Chain, replay


def run(count=100):
    chain = Chain.start({})
    chain.account("Alice")
    chain.account("Bob")
    chain.produce()
    chain.spend("stake", "Alice", 30)
    chain.spend("stake", "Bob", 20)
    chain.produce()
    stakes = chain.book.stakes()
    winners = Counter()
    for _ in range(count):
        block = chain.produce()
        winners[block["validator"]] += 1
    final = replay(chain.blocks)
    assert final.stakes() == stakes
    print(f"Proof of Stake | {count} measured blocks | setup blocks 0-2 excluded")
    print(f"{'Validator':<14}{'Locked':>8}{'Expected':>13}{'Blocks':>10}{'Observed':>12}")
    for addr, name in final.names.items():
        expected = stakes[addr] / sum(stakes.values())
        print(f"{name:<14}{stakes[addr]:>8}{expected:>13.1%}{winners[addr]:>10}"
              f"{winners[addr]/count:>12.1%}")
    print("Replay passed |", len(chain.blocks), "blocks |", sum(stakes.values()), "locked")
    print("Final hash:", chain.blocks[-1]["hash"])
    return winners


if __name__ == "__main__":
    run()
