"""md2docx - Batch conversion worker (runs in a background thread)."""

import os
import sys
import threading
from dataclasses import dataclass, field
from queue import Queue
from typing import Callable

# ── 确保 app 包可导入 ──
_wkr_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _wkr_root not in sys.path:
    sys.path.insert(0, _wkr_root)

from app.core import convert_md_to_docx, ConversionOptions


@dataclass
class ConversionJob:
    md_path: str
    docx_path: str
    opts: ConversionOptions = field(default_factory=ConversionOptions)


@dataclass
class ConversionResult:
    md_path: str
    docx_path: str
    error: str = ""  # empty = success
    elapsed_sec: float = 0.0


class BatchWorker:
    """
    Runs conversions in a background thread, posting results to a callback.
    """

    def __init__(
        self,
        on_progress: Callable[[str], None],
        on_result: Callable[[ConversionResult], None],
        on_finished: Callable[[], None],
    ) -> None:
        self._on_progress = on_progress
        self._on_result = on_result
        self._on_finished = on_finished
        self._queue: Queue[ConversionJob | None] = Queue()
        self._thread: threading.Thread | None = None
        self._cancel_flag = threading.Event()
        self._total = 0
        self._completed = 0

    def submit(self, *jobs: ConversionJob) -> None:
        for j in jobs:
            self._queue.put(j)
        self._total += len(jobs)

    def start(self) -> None:
        if self._thread is not None and self._thread.is_alive():
            return
        self._cancel_flag.clear()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def cancel(self) -> None:
        self._cancel_flag.set()

    def reset(self) -> None:
        """Clear pending jobs and counters."""
        # Drain queue
        while not self._queue.empty():
            try:
                self._queue.get_nowait()
            except Exception:
                break
        self._total = 0
        self._completed = 0

    @property
    def pending(self) -> int:
        return self._total - self._completed

    def _run(self) -> None:
        import time

        self._completed = 0
        while True:
            job: ConversionJob | None = None
            try:
                job = self._queue.get(timeout=0.5)
            except Exception:
                if self._cancel_flag.is_set():
                    break
                continue
            if job is None:
                break
            if self._cancel_flag.is_set():
                break

            t0 = time.time()
            self._on_progress(os.path.basename(job.md_path))
            err = convert_md_to_docx(
                job.md_path,
                job.docx_path,
                opts=job.opts,
                callback=lambda m: self._on_progress(m),
            )
            elapsed = time.time() - t0
            self._completed += 1
            self._on_result(
                ConversionResult(
                    md_path=job.md_path,
                    docx_path=job.docx_path,
                    error=err,
                    elapsed_sec=elapsed,
                )
            )

        self._on_finished()

    def stop(self) -> None:
        self._queue.put(None)
