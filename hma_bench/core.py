from __future__ import annotations

import json
import hashlib
import shutil
import subprocess
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .models import PreparedTask, RunConfig
from .runners import HermesRunner


class Benchmark:
    def __init__(
        self,
        root: Path,
        results_dir: Path | None = None,
        runner=None,
        docker_image: str = "python:3.11-alpine",
    ) -> None:
        self.root = Path(root).resolve()
        self.tasks_dir = self.root / "tasks"
        self.results_dir = Path(results_dir or self.root / "results").resolve()
        self.runner = runner or HermesRunner()
        self.docker_image = docker_image

    def list_tasks(self) -> list[dict[str, Any]]:
        tasks = []
        if not self.tasks_dir.exists():
            return tasks
        for path in sorted(self.tasks_dir.iterdir()):
            meta = path / "task.json"
            if meta.exists():
                tasks.append(json.loads(meta.read_text(encoding="utf-8")))
        return tasks

    def prepare_task(self, task_id: str) -> PreparedTask:
        task_dir = self.tasks_dir / task_id
        if not task_dir.is_dir():
            raise ValueError(f"Unknown task: {task_id}")
        metadata = json.loads((task_dir / "task.json").read_text(encoding="utf-8"))
        root = Path(tempfile.mkdtemp(prefix=f"hma-bench-{task_id}-"))
        agent_dir = root / "agent"
        shutil.copytree(task_dir / "workspace", agent_dir)
        shutil.copy2(task_dir / "instruction.md", agent_dir / "BENCHMARK_TASK.md")
        self._git(agent_dir, "init", "-q")
        self._git(agent_dir, "config", "user.email", "benchmark@invalid.local")
        self._git(agent_dir, "config", "user.name", "HMA Benchmark")
        self._git(agent_dir, "add", ".")
        self._git(agent_dir, "commit", "-qm", "benchmark baseline")
        return PreparedTask(task_id, metadata, task_dir, root, agent_dir)

    @staticmethod
    def _git(cwd: Path, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run(
            ["git", *args], cwd=cwd, text=True, capture_output=True, check=True
        )

    def _extract_patch(self, prepared: PreparedTask) -> tuple[Path, int]:
        self._git(prepared.agent_dir, "add", "-N", ".")
        proc = self._git(prepared.agent_dir, "diff", "--binary", "HEAD")
        patch = prepared.root / "model.patch"
        patch.write_text(proc.stdout, encoding="utf-8")
        changed = subprocess.run(
            ["git", "diff", "--name-only", "HEAD"],
            cwd=prepared.agent_dir,
            text=True,
            capture_output=True,
            check=True,
        ).stdout.splitlines()
        return patch, len(changed)

    @staticmethod
    def _task_fingerprint(task_dir: Path) -> str:
        digest = hashlib.sha256()
        for path in sorted(p for p in task_dir.rglob("*") if p.is_file()):
            digest.update(path.relative_to(task_dir).as_posix().encode("utf-8"))
            digest.update(b"\0")
            digest.update(path.read_bytes())
            digest.update(b"\0")
        return digest.hexdigest()

    def _environment_manifest(self) -> dict[str, Any]:
        def output(command: list[str]) -> str | None:
            try:
                proc = subprocess.run(command, text=True, capture_output=True, timeout=15)
                return proc.stdout.strip().splitlines()[0] if proc.returncode == 0 and proc.stdout.strip() else None
            except (OSError, subprocess.SubprocessError):
                return None

        return {
            "python": output(["python3", "--version"]),
            "hermes": output(["hermes", "--version"]),
            "docker": output(["docker", "--version"]),
            "verifier_image": self.docker_image,
            "verifier_image_digest": output([
                "docker", "image", "inspect", self.docker_image,
                "--format", "{{index .RepoDigests 0}}",
            ]),
        }

    def _verify(self, prepared: PreparedTask, patch: Path) -> dict[str, Any]:
        verify_dir = prepared.root / "verify"
        shutil.copytree(prepared.task_dir / "workspace", verify_dir)
        if patch.stat().st_size:
            proc = subprocess.run(
                ["git", "apply", "--binary", str(patch)],
                cwd=verify_dir,
                text=True,
                capture_output=True,
            )
            if proc.returncode:
                return {
                    "reward": 0.0, "partial_score": 0.0, "passed": 0, "total": 1,
                    "infra_error": False, "failure_class": "patch_apply_failed",
                    "stderr": proc.stderr[-4000:],
                }
        cmd = [
            "docker", "run", "--rm", "--network", "none", "--read-only",
            "--cap-drop", "ALL", "--security-opt", "no-new-privileges",
            "--pids-limit", "64", "--memory", "256m", "--cpus", "1",
            "-e", "PYTHONDONTWRITEBYTECODE=1",
            "-v", f"{verify_dir}:/workspace:ro",
            "-v", f"{prepared.task_dir / 'verifier'}:/verifier:ro",
            self.docker_image, "python", "/verifier/verify.py", "/workspace",
        ]
        try:
            proc = subprocess.run(
                cmd, text=True, capture_output=True,
                timeout=int(prepared.metadata.get("timeout_seconds", 120)),
            )
        except subprocess.TimeoutExpired:
            return {
                "reward": 0.0, "partial_score": 0.0, "passed": 0, "total": 1,
                "infra_error": False, "failure_class": "verifier_timeout",
            }
        if proc.returncode:
            return {
                "reward": 0.0, "partial_score": 0.0, "passed": 0, "total": 1,
                "infra_error": True, "failure_class": "verifier_error",
                "stderr": proc.stderr[-4000:],
            }
        try:
            data = json.loads(proc.stdout.strip().splitlines()[-1])
        except (json.JSONDecodeError, IndexError):
            return {
                "reward": 0.0, "partial_score": 0.0, "passed": 0, "total": 1,
                "infra_error": True, "failure_class": "invalid_verifier_output",
                "stdout": proc.stdout[-4000:],
            }
        data.setdefault("infra_error", False)
        data.setdefault(
            "failure_class", None if data.get("reward") == 1 else "tests_failed"
        )
        return data

    def _append_result(
        self,
        record: dict[str, Any],
        patch: Path,
        agent_stdout: str,
        agent_stderr: str,
    ) -> None:
        self.results_dir.mkdir(parents=True, exist_ok=True)
        with (self.results_dir / "results.jsonl").open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n")
        run_dir = self.results_dir / "runs" / record["run_id"]
        run_dir.mkdir(parents=True, exist_ok=True)
        (run_dir / "result.json").write_text(
            json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        shutil.copy2(patch, run_dir / "model.patch")
        (run_dir / "agent-stdout.txt").write_text(agent_stdout, encoding="utf-8")
        (run_dir / "agent-stderr.txt").write_text(agent_stderr, encoding="utf-8")

    def run(self, config: RunConfig) -> dict[str, Any]:
        if not config.tasks or config.runs <= 0:
            return {
                "attempted": 0, "passed": 0, "pass_at_1": None,
                "partial_score": None, "llm_called": False,
                "token_cost": False, "state": "nothing_to_analyze",
            }
        known = {task["id"] for task in self.list_tasks()}
        unknown = set(config.tasks) - known
        if unknown:
            raise ValueError(f"Unknown tasks: {', '.join(sorted(unknown))}")
        records = []
        environment = self._environment_manifest()
        cumulative_cost = 0.0
        stopped_for_budget = False
        for task_id in config.tasks:
            for repetition in range(1, config.runs + 1):
                if config.max_cost_usd is not None and cumulative_cost >= config.max_cost_usd:
                    stopped_for_budget = True
                    break
                prepared = self.prepare_task(task_id)
                now = datetime.now(timezone.utc)
                run_id = f"{now.strftime('%Y%m%dT%H%M%S%fZ')}-{task_id}-r{repetition}"
                try:
                    runner_result = self.runner.run(prepared, config)
                    patch, changed_files = self._extract_patch(prepared)
                    if runner_result.returncode == 0:
                        verifier = self._verify(prepared, patch)
                    else:
                        verifier = {
                            "reward": 0.0, "partial_score": 0.0,
                            "passed": 0, "total": 1, "infra_error": False,
                            "failure_class": "agent_error",
                        }
                    metrics = runner_result.metrics
                    cost = metrics.get("actual_cost_usd")
                    if cost is None:
                        cost = metrics.get("estimated_cost_usd")
                    if isinstance(cost, (int, float)):
                        cumulative_cost += float(cost)
                    is_hermes = isinstance(self.runner, HermesRunner)
                    record = {
                        "schema_version": 1,
                        "benchmark_version": "0.1.0",
                        "run_id": run_id,
                        "task_id": task_id,
                        "task_title": prepared.metadata["title"],
                        "task_fingerprint_sha256": self._task_fingerprint(prepared.task_dir),
                        "environment": environment,
                        "repetition": repetition,
                        "requested_provider": config.provider,
                        "requested_model": config.model,
                        "resolved_provider": metrics.get("billing_provider", config.provider),
                        "resolved_model": metrics.get("model", config.model),
                        "reasoning": config.reasoning,
                        "harness": "hermes-safe-file-only" if is_hermes else "mock",
                        "llm_called": is_hermes,
                        "token_cost": is_hermes,
                        "session_id": runner_result.session_id,
                        "agent_returncode": runner_result.returncode,
                        "agent_duration_seconds": round(runner_result.duration_seconds, 3),
                        "changed_files": changed_files,
                        "input_tokens": metrics.get("input_tokens"),
                        "output_tokens": metrics.get("output_tokens"),
                        "cache_read_tokens": metrics.get("cache_read_tokens"),
                        "reasoning_tokens": metrics.get("reasoning_tokens"),
                        "tool_calls": metrics.get("tool_call_count"),
                        "api_calls": metrics.get("api_call_count"),
                        "estimated_cost_usd": metrics.get("estimated_cost_usd"),
                        "actual_cost_usd": metrics.get("actual_cost_usd"),
                        "cost_status": metrics.get("cost_status"),
                        "cost_source": metrics.get("cost_source"),
                        "verifier": verifier,
                        "infra_error": bool(verifier.get("infra_error")),
                        "created_at": now.isoformat(),
                    }
                    self._append_result(
                        record, patch, runner_result.stdout, runner_result.stderr
                    )
                    records.append(record)
                finally:
                    prepared.cleanup()
            if stopped_for_budget:
                break
        scored = [record for record in records if not record["infra_error"]]
        passed = sum(record["verifier"].get("reward") == 1 for record in scored)
        partial = (
            sum(float(record["verifier"].get("partial_score", 0)) for record in scored) / len(scored)
            if scored else None
        )
        summary = {
            "attempted": len(records),
            "scored": len(scored),
            "passed": passed,
            "pass_at_1": passed / len(scored) if scored else None,
            "partial_score": partial,
            "llm_called": isinstance(self.runner, HermesRunner) and bool(records),
            "token_cost": isinstance(self.runner, HermesRunner) and bool(records),
            "cumulative_known_cost_usd": round(cumulative_cost, 8),
            "stopped_for_budget": stopped_for_budget,
        }
        from .report import generate_report
        generate_report(self.results_dir)
        (self.results_dir / "latest-summary.json").write_text(
            json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        return summary


__all__ = ["Benchmark", "RunConfig"]
