"""Demo bầu chọn leader: P5 sập, P4 sập tiếp, rồi P5 quay lại."""

import argparse
from pathlib import Path

from bully_election import Cluster

HERE = Path(__file__).resolve().parent


def run_demo(echo=print) -> list[str]:
    with Cluster(echo=echo) as cluster:
        cluster.run_for(0.5)

        cluster.log("SYSTEM", "=== Scenario 1: coordinator P5 crashes ===")
        cluster.crash(5)
        cluster.log("SYSTEM", "Active Leader P5 terminated.")
        cluster.wait_for_leader(4)

        cluster.log("SYSTEM", "=== Scenario 2: new leader P4 crashes too ===")
        cluster.crash(4)
        cluster.wait_for_leader(3)

        cluster.log("SYSTEM", "=== Scenario 3: P5 recovers and takes over ===")
        cluster.restart(5)
        cluster.wait_for_leader(5)

        cluster.log("SYSTEM", "ALL CHECKS PASSED")
        return cluster.trace


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=HERE / "execution_trace.log", help="tệp ghi trace")
    arguments = parser.parse_args()
    trace = run_demo()
    arguments.output.write_text("\n".join(trace) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
