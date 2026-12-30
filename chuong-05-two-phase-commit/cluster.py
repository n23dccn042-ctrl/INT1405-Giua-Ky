"""Chạy 1 coordinator và 3 participant, mỗi nút là một process riêng."""

from __future__ import annotations

import multiprocessing as mp
import os
import time
from pathlib import Path

from two_phase_commit import Coordinator, JsonLineServer, Participant, WriteAheadLog, rpc

PARTICIPANTS = ("P1", "P2", "P3")
CRASH_EXIT_CODE = 86


class QueueTrace:
    """Gửi từng dòng trace về process cha."""

    def __init__(self, events) -> None:
        self.events = events

    def emit(self, actor: str, text: str) -> None:
        self.events.put((actor, text))


def _serve(server: JsonLineServer, node_id: str, events) -> None:
    server.start()
    events.put(("READY", (node_id, server.address)))
    while True:
        time.sleep(3600)


def participant_main(node_id, wal_path, address, conflicts, crash_on_commit, coordinator, events):
    trace = QueueTrace(events)
    participant = Participant(node_id, WriteAheadLog(wal_path, node_id), conflicts, trace)

    def handler(message: dict) -> dict:
        if message.get("type") == "STATUS":
            return {"type": "STATUS", "pid": os.getpid(), "states": participant.states}
        if message.get("type") == "GLOBAL_COMMIT" and message.get("tx_id") in crash_on_commit:
            trace.emit(node_id, "CRASH before logging GLOBAL_COMMIT (WAL still says VOTE_COMMIT)")
            os._exit(CRASH_EXIT_CODE)
        return participant.handle(message)

    server = JsonLineServer(handler, address=address)
    if participant.states:
        states = ", ".join(f"Tx {tx}={state}" for tx, state in sorted(participant.states.items()))
        trace.emit(node_id, f"Reboot: recovered from WAL: {states}")
        if coordinator:
            participant.resolve_in_doubt(coordinator)
    _serve(server, node_id, events)


def coordinator_main(wal_path, address, participants, crash_before_decision, events):
    trace = QueueTrace(events)

    def crash_point(tx_id: str) -> None:
        if tx_id in crash_before_decision:
            trace.emit("COORD", "CRASH after collecting votes, before logging a decision")
            os._exit(CRASH_EXIT_CODE)

    coordinator = Coordinator(
        participants, WriteAheadLog(wal_path, "COORD"), trace, before_decision=crash_point
    )

    def handler(message: dict) -> dict:
        if message.get("type") == "STATUS":
            return {"type": "STATUS", "pid": os.getpid()}
        return coordinator.handle(message)

    server = JsonLineServer(handler, address=address)
    coordinator.recover()
    _serve(server, "COORD", events)


class Cluster:
    """Quản lý vòng đời 4 process, gom trace và gây lỗi."""

    def __init__(self, wal_dir: Path, conflicts=None, crash_on_commit=None,
                 crash_before_decision=(), echo=None) -> None:
        self.wal_dir = Path(wal_dir)
        self.conflicts = conflicts or {}
        self.crash_on_commit = crash_on_commit or {}
        self.crash_before_decision = set(crash_before_decision)
        self.echo = echo
        self.trace: list[str] = []
        self.context = mp.get_context("spawn")
        self.events = self.context.SimpleQueue()
        self.processes: dict[str, mp.Process] = {}
        self.addresses: dict[str, tuple[str, int]] = {}
        self.ready: set[str] = set()

    def __enter__(self) -> "Cluster":
        try:
            for node_id in PARTICIPANTS:
                self.start(node_id)
            self.start("COORD")
        except BaseException:
            self.stop()
            raise
        for node_id, process in self.processes.items():
            self.log("SYSTEM", f"{node_id} started: PID={process.pid}, port={self.addresses[node_id][1]}")
        return self

    def __exit__(self, *_) -> None:
        self.stop()

    def log(self, actor: str, text: str) -> None:
        line = f"[{actor}] {text}"
        self.trace.append(line)
        if self.echo:
            self.echo(line)

    def drain(self) -> None:
        while not self.events.empty():
            actor, payload = self.events.get()
            if actor == "READY":
                node_id, address = payload
                self.addresses[node_id] = tuple(address)
                self.ready.add(node_id)
            else:
                self.log(actor, payload)

    def start(self, node_id: str) -> None:
        """Khởi động (hoặc khởi động lại) một nút trên đúng cổng cũ."""
        address = self.addresses.get(node_id, ("127.0.0.1", 0))
        if node_id == "COORD":
            target = coordinator_main
            peers = {node: self.addresses[node] for node in PARTICIPANTS}
            args = (self.wal_dir / "coordinator.wal", address, peers, self.crash_before_decision)
        else:
            target = participant_main
            args = (node_id, self.wal_dir / f"{node_id}.wal", address,
                    self.conflicts.get(node_id, set()), self.crash_on_commit.get(node_id, set()),
                    self.addresses.get("COORD"))
        self.ready.discard(node_id)
        process = self.context.Process(target=target, args=(*args, self.events), name=node_id)
        process.start()
        self.processes[node_id] = process
        deadline = time.monotonic() + 20
        while node_id not in self.ready:
            self.drain()
            if time.monotonic() > deadline or (not process.is_alive() and self.events.empty()):
                raise RuntimeError(f"{node_id} failed to start")
            time.sleep(0.01)

    def restart(self, node_id: str) -> None:
        self.log("SYSTEM", f"Rebooting {node_id}.")
        self.start(node_id)

    def kill(self, node_id: str) -> None:
        self.drain()
        self.processes[node_id].kill()
        self.expect_exit(node_id)

    def expect_exit(self, node_id: str) -> None:
        process = self.processes[node_id]
        process.join(timeout=10)
        self.drain()
        if process.is_alive():
            raise RuntimeError(f"{node_id} is still running")
        self.log("SYSTEM", f"{node_id} is down (exit code {process.exitcode}).")

    def execute(self, tx_id: str) -> dict:
        """Client gửi EXECUTE tới coordinator."""
        try:
            return rpc(self.addresses["COORD"], {"type": "EXECUTE", "tx_id": tx_id}, timeout=10)
        finally:
            self.drain()

    def states(self, tx_id: str) -> dict[str, str | None]:
        """Trạng thái của giao dịch tại mỗi participant còn sống."""
        return {
            node: rpc(self.addresses[node], {"type": "STATUS"}, timeout=5)["states"].get(tx_id)
            for node in PARTICIPANTS
            if self.processes[node].is_alive()
        }

    def stop(self) -> None:
        for process in self.processes.values():
            if process.is_alive():
                process.kill()
            process.join()
