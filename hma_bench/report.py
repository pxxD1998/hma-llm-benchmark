from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path


def generate_report(results_dir: Path) -> Path:
    results_dir = Path(results_dir)
    source = results_dir / "results.jsonl"
    rows = []
    if source.exists():
        for line in source.read_text(encoding="utf-8").splitlines():
            if line.strip():
                rows.append(json.loads(line))
    groups = defaultdict(list)
    for row in rows:
        key = (
            row["resolved_provider"], row["resolved_model"],
            row["reasoning"], row["harness"],
        )
        groups[key].append(row)
    leaderboard = []
    for key, items in groups.items():
        scored = [item for item in items if not item["infra_error"]]
        passed = sum(item["verifier"].get("reward") == 1 for item in scored)
        partial = (
            sum(float(item["verifier"].get("partial_score", 0)) for item in scored) / len(scored)
            if scored else None
        )
        costs = [
            item.get("actual_cost_usd")
            if item.get("actual_cost_usd") is not None
            else item.get("estimated_cost_usd")
            for item in items
        ]
        leaderboard.append({
            "provider": key[0],
            "model": key[1],
            "reasoning": key[2],
            "harness": key[3],
            "attempts": len(items),
            "scored": len(scored),
            "passed": passed,
            "pass_at_1": passed / len(scored) if scored else None,
            "partial_score": partial,
            "known_cost_usd": sum(float(x) for x in costs if isinstance(x, (int, float))),
            "input_tokens": sum(int(x.get("input_tokens") or 0) for x in items),
            "output_tokens": sum(int(x.get("output_tokens") or 0) for x in items),
        })
    leaderboard.sort(key=lambda x: (
        -(x["pass_at_1"] if x["pass_at_1"] is not None else -1),
        -(x["partial_score"] if x["partial_score"] is not None else -1),
        x["known_cost_usd"],
    ))
    payload = json.dumps(leaderboard, ensure_ascii=False).replace("<", "\\u003c")
    html_text = f'''<!doctype html><html lang="zh-Hant"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>HMA LLM Benchmark</title>
<style>:root{{color-scheme:dark}}body{{font-family:system-ui,sans-serif;background:#0b1020;color:#e8ecf5;margin:0;padding:2rem}}main{{max-width:1200px;margin:auto}}.card{{background:#141b2d;border:1px solid #29334d;border-radius:14px;padding:1.2rem}}h1{{margin-top:0}}table{{width:100%;border-collapse:collapse}}th,td{{padding:.75rem;border-bottom:1px solid #29334d;text-align:right}}th{{cursor:pointer;color:#9fc3ff}}th:nth-child(-n+3),td:nth-child(-n+3){{text-align:left}}.muted{{color:#9ba8c2}}.scroll{{overflow:auto}}.pill{{background:#243354;border-radius:999px;padding:.15rem .55rem}}</style></head><body><main><h1>HMA LLM Benchmark</h1><p class="muted">固定 Hermes harness；每列是一組 provider × model × reasoning。點欄位排序。</p><div class="card"><div id="count"></div><div class="scroll"><table><thead><tr><th data-k="provider">Provider</th><th data-k="model">Model</th><th data-k="reasoning">Reasoning</th><th data-k="pass_at_1">Pass@1</th><th data-k="partial_score">Partial</th><th data-k="attempts">Attempts</th><th data-k="known_cost_usd">Known cost</th><th data-k="input_tokens">Input</th><th data-k="output_tokens">Output</th></tr></thead><tbody id="rows"></tbody></table></div></div>
<script>const data={payload};let key="pass_at_1",desc=true;const fmt=x=>x==null?"—":(100*x).toFixed(1)+"%";function draw(){{const a=[...data].sort((x,y)=>{{let A=x[key]??-1,B=y[key]??-1;return (A>B?1:A<B?-1:0)*(desc?-1:1)}});document.querySelector("#count").textContent=`${{a.length}} configurations`;document.querySelector("#rows").innerHTML=a.map(x=>`<tr><td>${{x.provider}}</td><td><span class="pill">${{x.model}}</span></td><td>${{x.reasoning}}</td><td>${{fmt(x.pass_at_1)}}</td><td>${{fmt(x.partial_score)}}</td><td>${{x.attempts}}</td><td>$${{x.known_cost_usd.toFixed(4)}}</td><td>${{x.input_tokens.toLocaleString()}}</td><td>${{x.output_tokens.toLocaleString()}}</td></tr>`).join("")}}document.querySelectorAll("th").forEach(th=>th.onclick=()=>{{const k=th.dataset.k;if(key===k)desc=!desc;else{{key=k;desc=true}}draw()}});draw();</script></main></body></html>'''
    report_dir = results_dir / "report"
    report_dir.mkdir(parents=True, exist_ok=True)
    out = report_dir / "index.html"
    out.write_text(html_text, encoding="utf-8")
    (report_dir / "leaderboard.json").write_text(
        json.dumps(leaderboard, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return out
