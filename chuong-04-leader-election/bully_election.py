"""Thuật toán bầu chọn Bully: mỗi nút là một process, trao đổi JSON qua TCP."""

from __future__ import annotations

import json
import multiprocessing as mp
import os
import socket
import threading
import time

HOST = "127.0.0.1"
HEARTBEAT_INTERVAL = 0.1
RPC_TIMEOUT = 0.4
COORDINATOR_TIMEOUT = 2.0
# P2 có thời gian chờ ngắn nhất nên thường phát hiện lỗi trước, giống trace trong slide.
FAILURE_TIMEOUTS = {1: 1.8, 2: 0.7, 3: 1.2, 4: 1.5, 5: 2.0}

Address = tuple[str, int]


def send_json(connection: socket.socket, message: dict) -> None:
    connection.sendall(json.dumps(message).encode("utf-8") + b"\n")


def receive_json(connection: socket.socket) -> dict | None:
    """Đọc đúng một dòng JSON; trả None nếu lỗi mạng hoặc dữ liệu hỏng."""
    data = bytearray()
    try:
        while not data.endswith(b"\n"):
            chunk = connection.recv(4096)
            if not chunk or len(data) > 65_536:
                return None
            data.extend(chunk)
        message = json.loads(data)
    except (OSError, ValueError):
        return None
    return message if isinstance(message, dict) else None


def call(address: Address, message: dict, timeout: float = RPC_TIMEOUT) -> dict | None:
    """Gửi một yêu cầu và chờ trả lời; None nghĩa là nút không phản hồi."""
    try:
        with socket.create_connection(address, timeout=timeout) as connection:
            connection.settimeout(timeout)
            send_json(connection, message)
            return receive_json(connection)
    except OSError:
        return None


class Node:
    """Máy trạng thái Bully của một process."""

    def __init__(self, node_id, listener, addresses, initial_leader, emit) -> None:
        self.node_id = node_id
        self.listener = listener
        self.addresses = addresses
        self.emit = lambda text: emit(f"P{node_id}", text)
        self.leader = initial_leader
        self.last_heartbeat = time.monotonic()
        self.lock = threading.Lock()
        self.election_running = False
        self.coordinator_seen = threading.Event()

    def run(self) -> None:
        threading.Thread(target=self._heartbeat_loop, daemon=True).start()
        threading.Thread(target=self._failure_detector, daemon=True).start()
        if self.leader is None:
            self.emit("Restarted without a leader. Initiating Election...")
            self.start_election()
        while True:
            connection, _ = self.listener.accept()
            threading.Thread(target=self._serve, args=(connection,), daemon=True).start()

    # --- Nhận thông điệp ---

    def _serve(self, connection: socket.socket) -> None:
        with connection:
            connection.settimeout(RPC_TIMEOUT)
            message = receive_json(connection)
            if message is None:
                return
            kind, sender = message.get("type"), message.get("sender")
            try:
                if kind == "STATUS":
                    send_json(connection, {"leader": self.leader, "pid": os.getpid()})
                elif kind == "ELECTION" and sender < self.node_id:
                    self.emit(f"Recv ELECTION <- P{sender}; reply OK")
                    send_json(connection, {"type": "OK", "sender": self.node_id})
                    self.start_election()
                elif kind in ("HEARTBEAT", "COORDINATOR"):
                    self._on_leader_message(kind, sender)
                    send_json(connection, {"type": "ACK", "sender": self.node_id})
            except OSError:
                pass  # Bên gửi đã đóng kết nối.

    def _on_leader_message(self, kind: str, sender: int) -> None:
        if sender < self.node_id:
            # Quy tắc Bully: không chấp nhận leader có ID thấp hơn mình.
            self.start_election()
            return
        with self.lock:
            self.leader = sender
            self.last_heartbeat = time.monotonic()
        if kind == "COORDINATOR":
            self.emit(f"Recv COORDINATOR <- P{sender}; leader is P{sender}")
        self.coordinator_seen.set()

    # --- Heartbeat và phát hiện lỗi ---

    def _heartbeat_loop(self) -> None:
        while True:
            time.sleep(HEARTBEAT_INTERVAL)
            for target, address in self.addresses.items():
                if self.leader == self.node_id and target != self.node_id:
                    call(address, {"type": "HEARTBEAT", "sender": self.node_id})

    def _failure_detector(self) -> None:
        while True:
            time.sleep(0.05)
            with self.lock:
                expired = (
                    self.leader not in (None, self.node_id)
                    and not self.election_running
                    and time.monotonic() - self.last_heartbeat
                    > FAILURE_TIMEOUTS[self.node_id]
                )
                old_leader = self.leader
                if expired:
                    self.leader = None
            if expired:
                self.emit(f"Timeout detected! P{old_leader} is silent. Initiating Election...")
                self.start_election()

    # --- Bầu chọn ---

    def start_election(self) -> None:
        with self.lock:
            if self.election_running or self.leader == self.node_id:
                return
            self.election_running = True
            self.coordinator_seen.clear()
        threading.Thread(target=self._election, daemon=True).start()

    def _election(self) -> None:
        try:
            while not self._election_round():
                self.emit("No COORDINATOR after OK. Restarting election...")
        finally:
            with self.lock:
                self.election_running = False

    def _election_round(self) -> bool:
        """Trả True khi đã có leader; False nếu nút cao hơn trả OK rồi im lặng."""
        higher = [node for node in sorted(self.addresses) if node > self.node_id]
        if higher:
            self.emit("Send ELECTION -> " + ", ".join(f"P{node}" for node in higher))
        got_ok = False
        for target in higher:
            reply = call(self.addresses[target], {"type": "ELECTION", "sender": self.node_id})
            if reply and reply.get("type") == "OK":
                got_ok = True
                self.emit(f"Recv OK <- P{target}")
            else:
                self.emit(f"Timeout waiting for P{target}")
        if got_ok:
            return self.coordinator_seen.wait(COORDINATOR_TIMEOUT)

        with self.lock:
            self.leader = self.node_id
        lower = [node for node in sorted(self.addresses) if node < self.node_id]
        self.emit("No higher process replied -> NEW LEADER!")
        if lower:
            self.emit("Broadcast COORDINATOR victory to " + ", ".join(f"P{n}" for n in lower))
        for target in lower:
            call(self.addresses[target], {"type": "COORDINATOR", "sender": self.node_id})
        return True


def node_main(node_id, listener, addresses, initial_leader, events, start) -> None:
    """Điểm vào của mỗi process con."""

    def emit(actor: str, text: str) -> None:
        events.put((actor, text))

    emit("READY", str(node_id))
    start.wait()
    try:
        Node(node_id, listener, addresses, initial_leader, emit).run()
    except KeyboardInterrupt:
        pass


class Cluster:
    """Tạo 5 process P1..P5, gây lỗi và quan sát kết quả."""

    def __init__(self, echo=None) -> None:
        self.context = mp.get_context("spawn")
        # SimpleQueue ghi đồng bộ: một sự kiện đã nằm trong queue trước khi nút gửi
        # thông điệp kế tiếp, nên trace giữ đúng thứ tự nhân quả.
        self.events = self.context.SimpleQueue()
        self.echo = echo
        self.trace: list[str] = []
        self.processes: dict[int, mp.Process] = {}
        self.addresses: dict[int, Address] = {}
        self.ready: set[int] = set()

    def __enter__(self) -> "Cluster":
        try:
            listeners = {node: self._listen(0) for node in range(1, 6)}
            self.addresses = {node: s.getsockname() for node, s in listeners.items()}
            start = self.context.Event()
            for node, listener in listeners.items():
                self._spawn(node, listener, initial_leader=5, start=start)
            self._wait(lambda: self.ready == set(self.addresses), 20, "startup")
            start.set()
        except BaseException:
            self.stop()
            raise
        for node, process in self.processes.items():
            self.log("SYSTEM", f"P{node} started: PID={process.pid}, port={self.addresses[node][1]}")
        self.log("SYSTEM", "Initial leader is P5.")
        return self

    def __exit__(self, *_) -> None:
        self.stop()

    @staticmethod
    def _listen(port: int) -> socket.socket:
        listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        if os.name == "posix":
            listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        listener.bind((HOST, port))
        listener.listen(32)
        return listener

    def _spawn(self, node, listener, initial_leader, start) -> None:
        process = self.context.Process(
            target=node_main,
            args=(node, listener, self.addresses, initial_leader, self.events, start),
            name=f"P{node}",
        )
        process.start()
        self.processes[node] = process
        self._wait(lambda: node in self.ready, 20, f"P{node} startup")
        listener.close()  # Chỉ process con giữ socket, nên nó chết thì cổng đóng thật.

    def log(self, actor: str, text: str) -> None:
        line = f"[{actor}] {text}"
        self.trace.append(line)
        if self.echo:
            self.echo(line)

    def _drain(self) -> None:
        while not self.events.empty():
            actor, text = self.events.get()
            if actor == "READY":
                self.ready.add(int(text))
            else:
                self.log(actor, text)

    def _wait(self, condition, timeout: float, what: str) -> None:
        deadline = time.monotonic() + timeout
        while True:
            self._drain()
            if condition():
                return
            if time.monotonic() > deadline:
                raise TimeoutError(f"timed out: {what}")
            time.sleep(0.02)

    def run_for(self, seconds: float) -> None:
        deadline = time.monotonic() + seconds
        while time.monotonic() < deadline:
            self._drain()
            time.sleep(0.02)

    def alive(self) -> list[int]:
        return sorted(node for node, process in self.processes.items() if process.is_alive())

    def leader_views(self) -> dict[int, int | None]:
        """Hỏi từng nút còn sống qua TCP xem nó đang công nhận leader nào."""
        views = {}
        for node in self.alive():
            reply = call(self.addresses[node], {"type": "STATUS"})
            views[node] = reply.get("leader") if reply else None
        return views

    def crash(self, node: int) -> None:
        """Dừng đột ngột: process không kịp dọn dẹp hay báo cho nút khác."""
        self._drain()
        process = self.processes[node]
        process.kill()
        process.join()
        self.log("SYSTEM", f"Process P{node} killed (exit code {process.exitcode}).")

    def restart(self, node: int) -> None:
        self.ready.discard(node)
        start = self.context.Event()
        start.set()
        self.log("SYSTEM", f"Restarting P{node}.")
        self._spawn(node, self._listen(self.addresses[node][1]), None, start)

    def wait_for_leader(self, leader: int, timeout: float = 15.0) -> dict[int, int | None]:
        views: dict[int, int | None] = {}

        def agreed() -> bool:
            views.clear()
            views.update(self.leader_views())
            return bool(views) and set(views.values()) == {leader}

        self._wait(agreed, timeout, f"agreement on P{leader}; views={views}")
        self.run_for(0.2)  # Nhận nốt các dòng trace cuối.
        names = ", ".join(f"P{node}" for node in views)
        self.log("SYSTEM", f"Verification passed: {names} agree that P{leader} is leader.")
        return dict(views)

    def stop(self) -> None:
        for process in self.processes.values():
            if process.is_alive():
                process.kill()
            process.join()
