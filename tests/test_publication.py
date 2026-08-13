import json
import tempfile
import unittest
from pathlib import Path

from hma_bench.publication import export_public_site


class PublicationTests(unittest.TestCase):
    def make_source(
        self, root: Path, name: str, *, session_id: str, cost: float,
        cost_status: str = "estimated",
    ):
        source = root / name
        source.mkdir()
        row = {
            "schema_version": 1,
            "benchmark_version": "0.1.0",
            "run_id": f"private-run-{name}",
            "task_id": "slugify",
            "task_title": "Unicode-safe slug normalizer",
            "task_fingerprint_sha256": "a" * 64,
            "environment": {
                "python": "Python 3.11.15",
                "hermes": "Hermes Agent v0.20.0",
                "docker": "Docker version 29.5.3",
                "verifier_image": "python:3.11-alpine",
                "verifier_image_digest": "python@sha256:" + "b" * 64,
            },
            "repetition": 1,
            "requested_provider": "deepseek",
            "requested_model": "deepseek-chat",
            "resolved_provider": "deepseek",
            "resolved_model": "deepseek-v4-flash",
            "reasoning": "low",
            "harness": "hermes-safe-file-only",
            "llm_called": True,
            "token_cost": True,
            "session_id": session_id,
            "agent_returncode": 0,
            "agent_duration_seconds": 12.3,
            "changed_files": 1,
            "input_tokens": 4000,
            "output_tokens": 400,
            "cache_read_tokens": 12000,
            "reasoning_tokens": 10,
            "tool_calls": 3,
            "api_calls": 4,
            "estimated_cost_usd": cost,
            "actual_cost_usd": None,
            "cost_status": cost_status,
            "cost_source": "official_docs_snapshot",
            "verifier": {
                "reward": 1.0,
                "partial_score": 1.0,
                "passed": 6,
                "total": 6,
                "checks": [{"name": "private check", "passed": True}],
                "failure_class": None,
                "infra_error": False,
            },
            "infra_error": False,
            "created_at": "2026-08-13T00:00:00+00:00",
            "private_path": "/home/private-user/work",
        }
        (source / "results.jsonl").write_text(json.dumps(row) + "\n", encoding="utf-8")
        return source

    def test_public_export_aggregates_runs_and_removes_private_fields(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            first = self.make_source(root, "first", session_id="private-session-1", cost=0.001)
            second = self.make_source(root, "second", session_id="private-session-2", cost=0.002)
            out = root / "site"
            export_public_site([first, second], out)
            payload = json.loads((out / "results.json").read_text(encoding="utf-8"))
            self.assertEqual(payload["summary"]["attempts"], 2)
            self.assertEqual(payload["summary"]["passed"], 2)
            self.assertAlmostEqual(payload["summary"]["known_cost_usd"], 0.003)
            self.assertEqual(len(payload["runs"]), 2)
            published = json.dumps(payload)
            for forbidden in (
                "session_id", "private-session", "run_id", "created_at",
                "private_path", "/home/", "/tmp/", "agent-stdout", "agent-stderr",
            ):
                self.assertNotIn(forbidden, published)
            self.assertEqual(payload["runs"][0]["verifier_passed"], 6)
            self.assertNotIn("checks", payload["runs"][0])

    def test_included_subscription_usage_is_not_displayed_as_free(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            source = self.make_source(
                root, "included", session_id="private-session", cost=0.0,
                cost_status="included",
            )
            out = root / "site"
            export_public_site([source], out)
            payload = json.loads((out / "results.json").read_text(encoding="utf-8"))
            self.assertEqual(payload["leaderboard"][0]["cost_display"], "Included")
            self.assertEqual(payload["summary"]["included_usage_attempts"], 1)
            page = (out / "index.html").read_text(encoding="utf-8")
            self.assertIn("cost_display", page)

    def test_public_html_uses_text_content_not_inner_html(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            source = self.make_source(root, "source", session_id="secret", cost=0.001)
            export_public_site([source], root / "site")
            page = (root / "site" / "index.html").read_text(encoding="utf-8")
            self.assertIn("textContent", page)
            self.assertNotIn("innerHTML", page)
            self.assertIn("HMA LLM Benchmark", page)


if __name__ == "__main__":
    unittest.main()
