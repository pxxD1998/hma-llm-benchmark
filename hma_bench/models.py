from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class RunConfig:
    provider: str
    model: str
    reasoning: str = "low"
    tasks: tuple[str, ...] = ()
    runs: int = 1
    max_turns: int = 30
    max_cost_usd: float | None = None


@dataclass
class PreparedTask:
    task_id: str
    metadata: dict[str, Any]
    task_dir: Path
    root: Path
    agent_dir: Path

    def cleanup(self) -> None:
        import shutil
        shutil.rmtree(self.root, ignore_errors=True)


@dataclass
class RunnerResult:
    returncode: int
    stdout: str
    stderr: str
    session_id: str | None = None
    metrics: dict[str, Any] = field(default_factory=dict)
    duration_seconds: float = 0.0
