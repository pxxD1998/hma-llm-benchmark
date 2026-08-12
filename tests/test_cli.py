import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class CliTests(unittest.TestCase):
    def run_cli(self, *args):
        return subprocess.run([sys.executable, "-m", "hma_bench", *args], cwd=ROOT, text=True, capture_output=True)

    def test_run_without_yes_is_preview_only(self):
        with tempfile.TemporaryDirectory() as td:
            p = self.run_cli("run", "--provider", "deepseek", "--model", "deepseek-chat", "--task", "slugify", "--results-dir", td)
            self.assertEqual(p.returncode, 2)
            self.assertIn("不會呼叫 LLM", p.stdout)
            self.assertFalse((Path(td) / "results.jsonl").exists())

    def test_list_is_deterministic_and_free(self):
        p = self.run_cli("list")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("slugify", p.stdout)
        self.assertIn("nested-config", p.stdout)
        self.assertIn("retry-policy", p.stdout)

    def test_mock_cli_generates_report(self):
        with tempfile.TemporaryDirectory() as td:
            p = self.run_cli("run", "--provider", "mock", "--model", "perfect", "--runner", "mock", "--task", "slugify", "--yes", "--results-dir", td)
            self.assertEqual(p.returncode, 0, p.stderr)
            html = Path(td) / "report" / "index.html"
            self.assertTrue(html.exists())
            self.assertIn("HMA LLM Benchmark", html.read_text())

    def test_publish_report_accepts_multiple_result_sources(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            first, second, output = root / "a", root / "b", root / "site"
            for source in (first, second):
                p = self.run_cli(
                    "run", "--provider", "mock", "--model", "perfect",
                    "--runner", "mock", "--task", "slugify", "--yes",
                    "--results-dir", str(source),
                )
                self.assertEqual(p.returncode, 0, p.stderr)
            p = self.run_cli(
                "publish-report", "--results-dir", str(first),
                "--results-dir", str(second), "--output-dir", str(output),
            )
            self.assertEqual(p.returncode, 0, p.stderr)
            payload = __import__("json").loads((output / "results.json").read_text())
            self.assertEqual(payload["summary"]["attempts"], 2)


if __name__ == "__main__":
    unittest.main()
