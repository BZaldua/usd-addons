"""Reusable QThread worker primitives with strong lifecycle tracking."""

from __future__ import annotations

import traceback
from typing import Any, Callable

from PySide6.QtCore import QObject, Qt, QThread, Signal, Slot


class _TaskRelay(QObject):
    """Lives on the GUI main thread so queued worker signals always run on the UI thread."""

    def __init__(
        self,
        task_id: int,
        manager: "TaskManager",
        *,
        on_success: Callable[[Any], None] | None = None,
        on_error: Callable[[Exception], None] | None = None,
        on_progress: Callable[[int, int], None] | None = None,
        on_finished: Callable[[], None] | None = None,
    ) -> None:
        super().__init__(manager)
        self._task_id = task_id
        self._manager = manager
        self._on_success = on_success
        self._on_error = on_error
        self._on_progress = on_progress
        self._on_finished = on_finished

    @Slot(object)
    def handle_success(self, result: Any) -> None:
        if not self._manager._shutting_down and self._on_success is not None:
            self._on_success(result)

    @Slot(object)
    def handle_error(self, exc: Any) -> None:
        if not self._manager._shutting_down and self._on_error is not None:
            self._on_error(exc)

    @Slot(int, int)
    def handle_progress(self, current: int, total: int) -> None:
        if not self._manager._shutting_down and self._on_progress is not None:
            self._on_progress(current, total)

    @Slot()
    def handle_finished(self) -> None:
        self._manager._on_task_finished(self._task_id)
        if not self._manager._shutting_down and self._on_finished is not None:
            self._on_finished()
        self.deleteLater()


class FunctionWorker(QObject):
    """Runs an arbitrary callable on a QThread and emits structured Qt signals."""

    succeeded = Signal(object)
    failed = Signal(object)
    progress = Signal(int, int)
    finished = Signal()

    def __init__(
        self,
        fn: Callable[..., Any],
        args: tuple[Any, ...] = (),
        kwargs: dict[str, Any] | None = None,
        *,
        inject_progress: bool = False,
    ) -> None:
        super().__init__()
        self._fn = fn
        self._args = args
        self._kwargs = dict(kwargs or {})
        self._inject_progress = inject_progress

    @Slot()
    def run(self) -> None:
        try:
            if self._inject_progress:
                self._kwargs["progress_cb"] = self._emit_progress
            result = self._fn(*self._args, **self._kwargs)
            self.succeeded.emit(result)
        except Exception as exc:  # noqa: BLE001 - forwarded to UI error handler
            if not getattr(exc, "__ams_tb__", None):
                exc.__ams_tb__ = traceback.format_exc()  # type: ignore[attr-defined]
            self.failed.emit(exc)
        finally:
            self.finished.emit()

    def _emit_progress(self, current: int, total: int) -> None:
        self.progress.emit(int(current), int(total))


class TaskManager(QObject):
    """Tracks live QThread/worker pairs to prevent premature garbage collection."""

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._tasks: dict[int, tuple[QThread, FunctionWorker, _TaskRelay]] = {}
        self._detached: list[tuple[QThread, FunctionWorker]] = []
        self._counter = 0
        self._shutting_down = False

    def run(
        self,
        fn: Callable[..., Any],
        *args: Any,
        on_success: Callable[[Any], None] | None = None,
        on_error: Callable[[Exception], None] | None = None,
        on_progress: Callable[[int, int], None] | None = None,
        on_finished: Callable[[], None] | None = None,
        inject_progress: bool = False,
        **kwargs: Any,
    ) -> int:
        self._counter += 1
        task_id = self._counter

        thread = QThread()
        worker = FunctionWorker(
            fn,
            args=args,
            kwargs=kwargs,
            inject_progress=inject_progress,
        )
        worker.moveToThread(thread)

        relay = _TaskRelay(
            task_id,
            self,
            on_success=on_success,
            on_error=on_error,
            on_progress=on_progress,
            on_finished=on_finished,
        )

        self._tasks[task_id] = (thread, worker, relay)

        thread.started.connect(worker.run)
        worker.succeeded.connect(
            relay.handle_success, Qt.ConnectionType.QueuedConnection
        )
        worker.failed.connect(relay.handle_error, Qt.ConnectionType.QueuedConnection)
        worker.progress.connect(
            relay.handle_progress, Qt.ConnectionType.QueuedConnection
        )

        worker.finished.connect(thread.quit)
        worker.finished.connect(worker.deleteLater)
        thread.finished.connect(
            relay.handle_finished, Qt.ConnectionType.QueuedConnection
        )
        thread.finished.connect(thread.deleteLater)

        thread.start()
        return task_id

    def _on_task_finished(self, task_id: int) -> None:
        self._tasks.pop(task_id, None)

    def active_count(self) -> int:
        return len(self._tasks)

    def shutdown(self, timeout_ms: int = 3000) -> None:
        self._shutting_down = True
        for thread, worker, _relay in list(self._tasks.values()):
            if thread.isRunning():
                thread.requestInterruption()
                thread.quit()
                if not thread.wait(timeout_ms):
                    self._detached.append((thread, worker))
                    thread.finished.connect(
                        lambda t=thread, w=worker: self._release_detached(t, w)
                    )
        self._tasks.clear()

    def _release_detached(self, thread: QThread, worker: FunctionWorker) -> None:
        pair = (thread, worker)
        if pair in self._detached:
            self._detached.remove(pair)
