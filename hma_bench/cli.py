from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

from .core import Benchmark
from .models import RunConfig
from .publication import export_public_site
from .report import generate_report
from .runners import HermesRunner, MockRunner


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="hma-bench", description="Fixed-harness Hermes LLM benchmark"
    )
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("list", help="List benchmark tasks (zero LLM calls)")
    run = sub.add_parser("run", help="Run selected LLM configuration")
    run.add_argument("--provider", required=True)
    run.add_argument("--model", required=True)
    run.add_argument(
        "--reasoning", default="low",
        choices=["none", "minimal", "low", "medium", "high", "xhigh", "max", "ultra"],
    )
    run.add_argument("--task", action="append", dest="tasks")
    run.add_argument("--runs", type=int, default=1)
    run.add_argument("--max-turns", type=int, default=30)
    run.add_argument("--max-cost-usd", type=float)
    run.add_argument("--runner", choices=["hermes", "mock"], default="hermes")
    run.add_argument("--results-dir", default="results")
    run.add_argument(
        "--yes", action="store_true",
        help="Confirm LLM calls and possible token/cost usage",
    )
    report = sub.add_parser("report", help="Regenerate report without calling an LLM")
    report.add_argument("--results-dir", default="results")
    publish = sub.add_parser(
        "publish-report",
        help="Export sanitized metrics for a public static site without calling an LLM",
    )
    publish.add_argument("--results-dir", action="append", required=True)
    publish.add_argument("--output-dir", default="public")
    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    root = Path(__file__).resolve().parents[1]
    if args.command == "list":
        for task in Benchmark(root).list_tasks():
            print(f"{task['id']:<16} {task['title']}")
        return 0
    if args.command == "report":
        print(generate_report(Path(args.results_dir).resolve()))
        return 0
    if args.command == "publish-report":
        try:
            page = export_public_site(
                [Path(path).resolve() for path in args.results_dir],
                Path(args.output_dir).resolve(),
            )
        except (OSError, ValueError, json.JSONDecodeError) as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            return 1
        print(page)
        return 0
    runner = MockRunner() if args.runner == "mock" else HermesRunner()
    bench = Benchmark(root, results_dir=Path(args.results_dir), runner=runner)
    tasks = tuple(args.tasks) if args.tasks else tuple(
        task["id"] for task in bench.list_tasks()
    )
    print("HMA LLM Benchmark 執行預覽")
    print(f"Provider: {args.provider}")
    print(f"Model: {args.model}")
    print(f"Reasoning: {args.reasoning}")
    print(f"範圍: {len(tasks)} tasks × {args.runs} runs = {len(tasks) * args.runs} 次")
    limit = args.max_cost_usd if args.max_cost_usd is not None else "未設定（單次請求仍可能產生成本）"
    print(f"成本上限: {limit}")
    if not args.yes:
        print("未提供 --yes：預覽結束，不會呼叫 LLM，也不會花費模型 Token。")
        return 2
    config = RunConfig(
        args.provider, args.model, args.reasoning, tasks,
        args.runs, args.max_turns, args.max_cost_usd,
    )
    try:
        summary = bench.run(config)
    except (ValueError, OSError, subprocess.SubprocessError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    print(f"Report: {Path(args.results_dir).resolve() / 'report' / 'index.html'}")
    return 0
