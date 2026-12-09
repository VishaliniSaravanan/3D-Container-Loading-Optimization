"""Stage timer for splitting wall-clock vs solver and validation time."""
import time
from contextlib import contextmanager


class StageTimer:
    def __init__(self):
        self.stages: dict[str, float] = {}
        self._t0 = time.perf_counter()

    @contextmanager
    def stage(self, name: str):
        t = time.perf_counter()
        try:
            yield
        finally:
            self.stages[name] = self.stages.get(name, 0.0) + time.perf_counter() - t

    @property
    def total(self) -> float:
        return time.perf_counter() - self._t0

    def report(self) -> dict:
        out = dict(self.stages)
        total = self.total
        out["total_wall"] = total
        out["other"] = max(0.0, total - sum(self.stages.values()))
        return out
