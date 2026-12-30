"""Demo 2PC: commit, abort, participant sập rồi khôi phục, coordinator sập gây blocking."""

from __future__ import annotations

import argparse
from pathlib import Path

from cluster import PARTICIPANTS, Cluster
from two_phase_commit import ProtocolError

HERE = Path(__file__).resolve().parent
WAL_FILENAMES = ("coordinator.wal", "P1.wal", "P2.wal", "P3.wal")


def check(actual, expected, what: str) -> None:
    if actual != expected:
        raise AssertionError(f"{what}: expected {expected}, got {actual}")


def everyone(state: str) -> dict[str, str]:
    return dict.fromkeys(PARTICIPANTS, state)


def run_demo(wal_dir: Path, echo=None) -> list[str]:
    wal_dir = Path(wal_dir)
    wal_dir.mkdir(parents=True, exist_ok=True)
    for filename in WAL_FILENAMES:
        (wal_dir / filename).unlink(missing_ok=True)

    with Cluster(
        wal_dir,
        conflicts={"P3": {"102"}},
        crash_on_commit={"P2": {"103"}},
        crash_before_decision={"104"},
        echo=echo,
    ) as cluster:
        cluster.log("SYSTEM", "=== Scenario 1: all participants vote commit ===")
        check(cluster.execute("101")["decision"], "GLOBAL_COMMIT", "Tx 101")
        check(cluster.states("101"), everyone("COMMIT"), "Tx 101 states")

        cluster.log("SYSTEM", "=== Scenario 2: P3 votes abort, then reboots from its WAL ===")
        check(cluster.execute("102")["decision"], "GLOBAL_ABORT", "Tx 102")
        check(cluster.states("102"), everyone("ABORT"), "Tx 102 states")
        cluster.kill("P3")
        cluster.restart("P3")
        check(cluster.states("101")["P3"], "COMMIT", "P3 recovery of Tx 101")
        check(cluster.states("102")["P3"], "ABORT", "P3 recovery of Tx 102")

        cluster.log("SYSTEM", "=== Scenario 3: P2 crashes in READY and asks for the decision ===")
        result = cluster.execute("103")
        check(result["decision"], "GLOBAL_COMMIT", "Tx 103")
        check(result["acknowledgements"]["P2"] == "ACK", False, "P2 ACK for Tx 103")
        cluster.expect_exit("P2")
        cluster.restart("P2")
        check(cluster.states("103"), everyone("COMMIT"), "Tx 103 states")

        cluster.log("SYSTEM", "=== Scenario 4: coordinator crashes, participants block ===")
        try:
            cluster.execute("104")
        except (OSError, ProtocolError):
            pass
        else:
            raise AssertionError("coordinator should have crashed during Tx 104")
        cluster.expect_exit("COORD")
        check(cluster.states("104"), everyone("READY"), "Tx 104 blocked states")
        cluster.log("SYSTEM", "P1, P2, P3 are BLOCKED in READY: no one may decide alone.")
        cluster.restart("COORD")
        check(cluster.states("104"), everyone("ABORT"), "Tx 104 states")

        cluster.log("SYSTEM", "ALL CHECKS PASSED")
        return cluster.trace


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--wal-dir", type=Path, default=HERE / "wal", help="thư mục chứa WAL")
    parser.add_argument("--output", type=Path, default=HERE / "execution_trace.log", help="tệp ghi trace")
    arguments = parser.parse_args()
    lines = run_demo(arguments.wal_dir, echo=print)
    arguments.output.write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
