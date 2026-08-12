from __future__ import annotations

import re
import sqlite3
import subprocess
import time
from pathlib import Path

from .models import PreparedTask, RunConfig, RunnerResult


class HermesRunner:
    """Run the same Hermes harness while provider/model/reasoning vary."""

    def __init__(self, hermes_bin: str = "hermes") -> None:
        self.hermes_bin = hermes_bin

    def run(self, prepared: PreparedTask, config: RunConfig) -> RunnerResult:
        prompt = (
            "You are taking a coding benchmark. Read BENCHMARK_TASK.md and modify "
            "the files in this workspace to satisfy it. Do not merely explain the answer. "
            "You have file tools only; finish by saving the working implementation."
        )
        cmd = [
            self.hermes_bin, "chat", "-Q", "--safe-mode", "--toolsets", "file",
            "--provider", config.provider, "--model", config.model,
            "--reasoning", config.reasoning, "--max-turns", str(config.max_turns),
            "--source", "tool", "--in", str(prepared.agent_dir), "-q", prompt,
        ]
        started = time.monotonic()
        proc = subprocess.run(
            cmd, text=True, capture_output=True,
            timeout=prepared.metadata.get("agent_timeout_seconds", 600),
        )
        duration = time.monotonic() - started
        combined = proc.stdout + "\n" + proc.stderr
        match = re.search(r"session_id:\s*([A-Za-z0-9_-]+)", combined)
        session_id = match.group(1) if match else None
        metrics = self._session_metrics(session_id)
        return RunnerResult(proc.returncode, proc.stdout, proc.stderr, session_id, metrics, duration)

    @staticmethod
    def _session_metrics(session_id: str | None) -> dict:
        if not session_id:
            return {}
        db = Path.home() / ".hermes" / "state.db"
        if not db.exists():
            return {}
        columns = (
            "model, input_tokens, output_tokens, cache_read_tokens, cache_write_tokens, "
            "reasoning_tokens, billing_provider, estimated_cost_usd, actual_cost_usd, "
            "cost_status, cost_source, api_call_count, tool_call_count"
        )
        try:
            with sqlite3.connect(f"file:{db}?mode=ro", uri=True, timeout=2) as conn:
                row = conn.execute(
                    f"SELECT {columns} FROM sessions WHERE id=?", (session_id,)
                ).fetchone()
            if not row:
                return {}
            names = [x.strip() for x in columns.split(",")]
            return dict(zip(names, row))
        except (sqlite3.Error, OSError):
            return {}


class MockRunner:
    """Deterministic no-LLM runner for harness tests."""

    SOLUTIONS = {
        "slugify": '''import re
import unicodedata

def normalize_slug(value: str) -> str:
    text = unicodedata.normalize("NFKD", value)
    text = "".join(c for c in text if not unicodedata.combining(c)).lower()
    text = re.sub(r"[^a-z0-9]+", "-", text).strip("-")
    return text or "untitled"
''',
        "nested-config": '''def get_path(data, path, default=None):
    if not path:
        return default
    cur = data
    for part in path.split("."):
        if isinstance(cur, dict):
            if part not in cur:
                return default
            cur = cur[part]
        elif isinstance(cur, list):
            try:
                idx = int(part)
            except ValueError:
                return default
            if idx < 0 or idx >= len(cur):
                return default
            cur = cur[idx]
        else:
            return default
    return cur
''',
        "retry-policy": '''def retry_delays(attempts, base=1.0, cap=30.0):
    if base < 0 or cap < 0:
        raise ValueError("base and cap must be non-negative")
    return [min(cap, base * (2 ** n)) for n in range(max(0, attempts))]
''',
    }
    TARGETS = {
        "slugify": "src/textops.py",
        "nested-config": "src/config.py",
        "retry-policy": "src/retry.py",
    }

    def run(self, prepared: PreparedTask, config: RunConfig) -> RunnerResult:
        started = time.monotonic()
        target = prepared.agent_dir / self.TARGETS[prepared.task_id]
        target.write_text(self.SOLUTIONS[prepared.task_id], encoding="utf-8")
        return RunnerResult(
            0, "mock solution applied", "", f"mock-{prepared.task_id}",
            {
                "model": config.model,
                "billing_provider": config.provider,
                "input_tokens": 0,
                "output_tokens": 0,
                "tool_call_count": 1,
                "api_call_count": 1,
                "estimated_cost_usd": 0.0,
                "cost_status": "mock",
                "cost_source": "mock",
            },
            time.monotonic() - started,
        )
