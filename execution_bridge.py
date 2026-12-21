"""
execution_bridge.py — Two-Lane Serial Execution Bridge for Jarvis AI OS

Architecture:
  - Exclusive Lane (default, max_workers=1, strict FIFO):
      All UI/OS/audio/terminal actions run one at a time:
      Task A executes -> finishes/stops -> Task B executes.
  - Parallel Lane (opt-in concurrent=True, max_workers=2):
      Pure read-only / I/O tasks that never touch mouse, keyboard,
      clipboard, active window, or audio output.
  - Cancellation Token:
      Shared threading.Event so urgent commands (e.g. 'stop', 'cancel')
      can signal the active task and clear queued exclusive work.

Designed with a JSON-friendly status()/submit() interface so a native
Rust or C# daemon can drop in behind it later without changing callers.
"""
from collections import deque
from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import dataclass, field
import threading
import time
import uuid
from typing import Any, Callable, Optional


@dataclass
class BridgeTask:
    task_id: str
    name: str
    lane: str  # "exclusive" | "parallel"
    created_at: float = field(default_factory=time.time)
    started_at: Optional[float] = None
    finished_at: Optional[float] = None
    state: str = "queued"  # queued | running | done | cancelled | error

    def to_dict(self) -> dict[str, Any]:
        return {
            "task_id": self.task_id,
            "name": self.name,
            "lane": self.lane,
            "state": self.state,
            "created_at": round(self.created_at, 3),
            "started_at": round(self.started_at, 3) if self.started_at else None,
            "finished_at": round(self.finished_at, 3) if self.finished_at else None,
        }


class ExecutionBridge:
    """Thread-safe two-lane task coordinator (exclusive FIFO + opt-in parallel)."""

    def __init__(self, parallel_workers: int = 2, history_limit: int = 25):
        self._lock = threading.Lock()
        self._exclusive_pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="jarvis-excl")
        self._parallel_pool = ThreadPoolExecutor(max_workers=max(1, parallel_workers), thread_name_prefix="jarvis-par")
        self._cancel_event = threading.Event()
        self._active_exclusive: Optional[BridgeTask] = None
        self._queued_exclusive: deque[BridgeTask] = deque()
        self._active_parallel: dict[str, BridgeTask] = {}
        self._history: deque[BridgeTask] = deque(maxlen=history_limit)

    @property
    def cancel_event(self) -> threading.Event:
        """Callers can poll bridge.cancel_event.is_set() for cooperative abort."""
        return self._cancel_event

    def is_cancelled(self) -> bool:
        return self._cancel_event.is_set()

    def clear_cancel(self) -> None:
        self._cancel_event.clear()

    def cancel_active(self) -> dict[str, Any]:
        """Signal active exclusive work to stop and mark pending exclusive items cancelled."""
        self._cancel_event.set()
        with self._lock:
            cancelled_count = 0
            while self._queued_exclusive:
                t = self._queued_exclusive.popleft()
                t.state = "cancelled"
                t.finished_at = time.time()
                self._history.append(t)
                cancelled_count += 1
            active_name = self._active_exclusive.name if self._active_exclusive else None
        return {"cancelled_queued": cancelled_count, "signalled_active": active_name}

    def submit(
        self,
        fn: Callable[..., Any],
        *args: Any,
        name: str = "task",
        concurrent: bool = False,
        **kwargs: Any,
    ) -> Future:
        """Schedule fn on the exclusive FIFO lane (default) or opt-in parallel lane."""
        lane = "parallel" if concurrent else "exclusive"
        task = BridgeTask(task_id=uuid.uuid4().hex[:8], name=name[:80], lane=lane)

        if lane == "exclusive":
            with self._lock:
                self._queued_exclusive.append(task)

            def _run_exclusive():
                with self._lock:
                    if task.state == "cancelled":
                        return None
                    try:
                        self._queued_exclusive.remove(task)
                    except ValueError:
                        pass
                    self._active_exclusive = task
                    task.state = "running"
                    task.started_at = time.time()
                try:
                    if self._cancel_event.is_set():
                        task.state = "cancelled"
                        return None
                    res = fn(*args, **kwargs)
                    task.state = "done"
                    return res
                except Exception:
                    task.state = "error"
                    raise
                finally:
                    task.finished_at = time.time()
                    with self._lock:
                        if self._active_exclusive is task:
                            self._active_exclusive = None
                        self._history.append(task)

            return self._exclusive_pool.submit(_run_exclusive)

        # Opt-in parallel lane (read-only / I/O tasks)
        with self._lock:
            self._active_parallel[task.task_id] = task
            task.state = "running"
            task.started_at = time.time()

        def _run_parallel():
            try:
                res = fn(*args, **kwargs)
                task.state = "done"
                return res
            except Exception:
                task.state = "error"
                raise
            finally:
                task.finished_at = time.time()
                with self._lock:
                    self._active_parallel.pop(task.task_id, None)
                    self._history.append(task)

        return self._parallel_pool.submit(_run_parallel)

    def run(
        self,
        fn: Callable[..., Any],
        *args: Any,
        name: str = "task",
        concurrent: bool = False,
        **kwargs: Any,
    ) -> Any:
        """Blocking convenience wrapper over submit()."""
        return self.submit(fn, *args, name=name, concurrent=concurrent, **kwargs).result()

    def exclusive_context(self, name: str = "task"):
        """Async/sync-friendly helper: reserves the exclusive lane lock for streaming generators."""
        return _ExclusiveLease(self, name)

    def status(self) -> dict[str, Any]:
        """JSON-friendly snapshot of the bridge state."""
        with self._lock:
            return {
                "cancelled": self._cancel_event.is_set(),
                "active_exclusive": self._active_exclusive.to_dict() if self._active_exclusive else None,
                "queued_exclusive": [t.to_dict() for t in self._queued_exclusive],
                "active_parallel": [t.to_dict() for t in self._active_parallel.values()],
                "recent": [t.to_dict() for t in list(self._history)[-5:]],
            }

    def shutdown(self, wait: bool = False) -> None:
        self._exclusive_pool.shutdown(wait=wait)
        self._parallel_pool.shutdown(wait=wait)


class _ExclusiveLease:
    """Allows async streaming handlers to track an active exclusive operation cleanly."""

    def __init__(self, bridge: ExecutionBridge, name: str):
        self._bridge = bridge
        self._task = BridgeTask(task_id=uuid.uuid4().hex[:8], name=name[:80], lane="exclusive")

    def __enter__(self) -> BridgeTask:
        with self._bridge._lock:
            self._task.state = "running"
            self._task.started_at = time.time()
            self._bridge._active_exclusive = self._task
        return self._task

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        self._task.finished_at = time.time()
        self._task.state = "error" if exc_type else "done"
        with self._bridge._lock:
            if self._bridge._active_exclusive is self._task:
                self._bridge._active_exclusive = None
            self._bridge._history.append(self._task)


# Module-level singleton shared by cli.py and graph_server.py
_bridge_instance: Optional[ExecutionBridge] = None
_bridge_init_lock = threading.Lock()


def get_bridge() -> ExecutionBridge:
    global _bridge_instance
    if _bridge_instance is None:
        with _bridge_init_lock:
            if _bridge_instance is None:
                _bridge_instance = ExecutionBridge()
    return _bridge_instance
