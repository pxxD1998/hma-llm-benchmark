import json
import tempfile
import unittest
from pathlib import Path

from hma_bench.core import Benchmark, RunConfig
from hma_bench.runners import MockRunner

ROOT = Path(__file__).resolve().parents[1]


class BenchmarkTests(unittest.TestCase):
    def test_agent_workspace_never_contains_hidden_verifier(self):
        with tempfile.TemporaryDirectory() as td:
            bench = Benchmark(ROOT, results_dir=Path(td) / "results")
            prepared = bench.prepare_task("slugify")
            try:
                self.assertTrue((prepared.agent_dir / "src" / "textops.py").exists())
                self.assertFalse((prepared.agent_dir / "verifier").exists())
                self.assertFalse(any("verify.py" in str(p) for p in prepared.agent_dir.rglob("*")))
            finally:
                prepared.cleanup()

    def test_mock_run_scores_and_persists_machine_readable_result(self):
        with tempfile.TemporaryDirectory() as td:
            results = Path(td) / "results"
            bench = Benchmark(ROOT, results_dir=results, runner=MockRunner())
            cfg = RunConfig(provider="mock", model="perfect", reasoning="low", tasks=("slugify",), runs=1)
            summary = bench.run(cfg)
            self.assertEqual(summary["attempted"], 1)
            self.assertEqual(summary["passed"], 1)
            self.assertEqual(summary["pass_at_1"], 1.0)
            rows = [json.loads(x) for x in (results / "results.jsonl").read_text().splitlines()]
            self.assertEqual(rows[0]["verifier"]["reward"], 1.0)
            self.assertFalse(rows[0]["infra_error"])
            self.assertFalse(rows[0]["llm_called"])
            self.assertFalse(rows[0]["token_cost"])
            run_dir = results / "runs" / rows[0]["run_id"]
            self.assertTrue((run_dir / "model.patch").exists())
            self.assertTrue((run_dir / "agent-stdout.txt").exists())
            self.assertTrue((run_dir / "agent-stderr.txt").exists())
            self.assertIn("task_fingerprint_sha256", rows[0])
            self.assertIn("environment", rows[0])

    def test_zero_tasks_never_invokes_runner(self):
        class ExplodingRunner:
            def run(self, *args, **kwargs):
                raise AssertionError("runner must not be called")
        with tempfile.TemporaryDirectory() as td:
            bench = Benchmark(ROOT, results_dir=Path(td), runner=ExplodingRunner())
            summary = bench.run(RunConfig(provider="x", model="y", tasks=(), runs=1))
            self.assertEqual(summary["attempted"], 0)
            self.assertFalse(summary["llm_called"])


if __name__ == "__main__":
    unittest.main()
