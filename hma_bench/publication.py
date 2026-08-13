from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path
from typing import Any, Iterable

PUBLIC_RUN_FIELDS = (
    "benchmark_version",
    "task_id",
    "task_title",
    "task_fingerprint_sha256",
    "repetition",
    "requested_provider",
    "requested_model",
    "resolved_provider",
    "resolved_model",
    "reasoning",
    "harness",
    "agent_returncode",
    "agent_duration_seconds",
    "changed_files",
    "input_tokens",
    "output_tokens",
    "cache_read_tokens",
    "reasoning_tokens",
    "tool_calls",
    "api_calls",
    "estimated_cost_usd",
    "actual_cost_usd",
    "cost_status",
    "cost_source",
    "infra_error",
    "environment",
)


def _read_rows(result_dirs: Iterable[Path]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for directory in result_dirs:
        source = Path(directory) / "results.jsonl"
        if not source.exists():
            raise FileNotFoundError(f"Missing benchmark result file: {source}")
        for line in source.read_text(encoding="utf-8").splitlines():
            if line.strip():
                rows.append(json.loads(line))
    return rows


def _sanitize_run(row: dict[str, Any]) -> dict[str, Any]:
    public = {field: row.get(field) for field in PUBLIC_RUN_FIELDS}
    verifier = row.get("verifier") or {}
    public.update({
        "reward": verifier.get("reward"),
        "partial_score": verifier.get("partial_score"),
        "verifier_passed": verifier.get("passed"),
        "verifier_total": verifier.get("total"),
        "failure_class": verifier.get("failure_class"),
    })
    return public


def _known_cost(row: dict[str, Any]) -> float | None:
    value = row.get("actual_cost_usd")
    if value is None:
        value = row.get("estimated_cost_usd")
    return float(value) if isinstance(value, (int, float)) else None


def _build_payload(rows: list[dict[str, Any]]) -> dict[str, Any]:
    public_runs = [_sanitize_run(row) for row in rows]
    scored = [run for run in public_runs if not run["infra_error"]]
    passed = sum(run["reward"] == 1 for run in scored)
    known_costs = [_known_cost(run) for run in public_runs]
    groups: dict[tuple[str, str, str, str], list[dict[str, Any]]] = defaultdict(list)
    for run in public_runs:
        groups[(
            run["resolved_provider"], run["resolved_model"],
            run["reasoning"], run["harness"],
        )].append(run)
    leaderboard = []
    for key, items in groups.items():
        group_scored = [item for item in items if not item["infra_error"]]
        group_passed = sum(item["reward"] == 1 for item in group_scored)
        partial = (
            sum(float(item["partial_score"] or 0) for item in group_scored) / len(group_scored)
            if group_scored else None
        )
        costs = [_known_cost(item) for item in items]
        cost_statuses = {str(item.get("cost_status") or "unknown") for item in items}
        if cost_statuses == {"included"}:
            cost_display = "Included"
        elif any(cost is not None for cost in costs):
            cost_display = f"${sum(cost for cost in costs if cost is not None):.6f}"
        else:
            cost_display = "Unavailable"
        leaderboard.append({
            "provider": key[0],
            "model": key[1],
            "reasoning": key[2],
            "harness": key[3],
            "attempts": len(items),
            "scored": len(group_scored),
            "passed": group_passed,
            "pass_at_1": group_passed / len(group_scored) if group_scored else None,
            "partial_score": partial,
            "known_cost_usd": sum(cost for cost in costs if cost is not None),
            "cost_display": cost_display,
            "cost_statuses": sorted(cost_statuses),
            "input_tokens": sum(int(item.get("input_tokens") or 0) for item in items),
            "output_tokens": sum(int(item.get("output_tokens") or 0) for item in items),
        })
    leaderboard.sort(key=lambda item: (
        -(item["pass_at_1"] if item["pass_at_1"] is not None else -1),
        -(item["partial_score"] if item["partial_score"] is not None else -1),
        item["known_cost_usd"],
    ))
    return {
        "schema_version": 1,
        "publication_scope": (
            "Sanitized benchmark metrics only. Session identifiers, raw agent logs, "
            "patches, local paths, timestamps, and per-check details are excluded."
        ),
        "summary": {
            "attempts": len(public_runs),
            "scored": len(scored),
            "passed": passed,
            "pass_at_1": passed / len(scored) if scored else None,
            "partial_score": (
                sum(float(run["partial_score"] or 0) for run in scored) / len(scored)
                if scored else None
            ),
            "known_cost_usd": sum(cost for cost in known_costs if cost is not None),
            "included_usage_attempts": sum(
                run.get("cost_status") == "included" for run in public_runs
            ),
        },
        "leaderboard": leaderboard,
        "runs": public_runs,
    }


def _page(payload: dict[str, Any]) -> str:
    data = json.dumps(payload, ensure_ascii=False).replace("<", "\\u003c")
    return f'''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>HMA LLM Benchmark</title>
<style>
:root{{color-scheme:dark}}*{{box-sizing:border-box}}body{{font-family:Inter,ui-sans-serif,system-ui,sans-serif;background:#09101f;color:#e9eef8;margin:0;padding:32px}}main{{max-width:1200px;margin:auto}}h1{{font-size:clamp(2rem,6vw,4.4rem);letter-spacing:-.045em;margin:.2em 0}}h2{{margin-top:2rem}}a{{color:#9fc3ff}}.lead,.muted{{color:#9daac3}}.grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:12px;margin:24px 0}}.card{{background:#121b2e;border:1px solid #273452;border-radius:16px;padding:18px}}.metric{{font-size:1.7rem;font-weight:700}}.scroll{{overflow:auto}}table{{width:100%;border-collapse:collapse;min-width:820px}}th,td{{padding:12px;border-bottom:1px solid #273452;text-align:right}}th{{cursor:pointer;color:#a9c8ff}}th:nth-child(-n+3),td:nth-child(-n+3){{text-align:left}}.pill{{background:#24365d;border-radius:999px;padding:.15rem .55rem}}code{{background:#17233b;padding:.15rem .35rem;border-radius:5px}}footer{{margin:32px 0;color:#8390aa}}
</style></head><body><main>
<p><a href="https://github.com/pxxD1998/hma-llm-benchmark">Source code</a></p>
<h1>HMA LLM Benchmark</h1>
<p class="lead">A fixed Hermes Agent harness for comparing provider × model × reasoning configurations with executable hidden verifiers.</p>
<div class="grid"><div class="card"><div class="muted">Attempts</div><div class="metric" id="attempts"></div></div><div class="card"><div class="muted">Pass@1</div><div class="metric" id="pass"></div></div><div class="card"><div class="muted">Known metered cost</div><div class="metric" id="cost"></div></div><div class="card"><div class="muted">Configurations</div><div class="metric" id="configs"></div></div></div>
<section class="card"><h2>Leaderboard</h2><p class="muted">Click a heading to sort. These v0.1 results are smoke-test evidence, not a general coding leaderboard.</p><div class="scroll"><table><thead><tr><th data-k="provider">Provider</th><th data-k="model">Model</th><th data-k="reasoning">Reasoning</th><th data-k="pass_at_1">Pass@1</th><th data-k="partial_score">Partial</th><th data-k="attempts">Attempts</th><th data-k="known_cost_usd">Known cost</th><th data-k="input_tokens">Input</th><th data-k="output_tokens">Output</th></tr></thead><tbody id="rows"></tbody></table></div></section>
<h2>Method and limitations</h2><ul><li>The tested model edits a temporary Git workspace using Hermes in safe mode with file tools only.</li><li>Only the Git patch is applied to a fresh copy and evaluated in a network-disabled, read-only Docker verifier.</li><li>Model aliases are recorded separately from the resolved model.</li><li>The current corpus has three small Python tasks. Results do not establish broad software-engineering capability.</li><li>Costs can be estimates derived from a pricing snapshot rather than provider billing.</li><li>The agent process itself runs on the host; only the verifier has the stronger Docker isolation in v0.1.</li></ul>
<footer>Public export excludes session IDs, raw agent output, patches, local paths, timestamps, and per-check details. See <code>results.json</code> for the machine-readable sanitized data.</footer>
<script>
const payload={data};let key="pass_at_1",desc=true;const table=document.querySelector("#rows");const pct=x=>x==null?"—":(100*x).toFixed(1)+"%";const cell=(row,value,cls="")=>{{const td=row.insertCell();if(cls){{const span=document.createElement("span");span.className=cls;span.textContent=String(value);td.appendChild(span)}}else td.textContent=String(value);return td}};
function draw(){{const rows=[...payload.leaderboard].sort((a,b)=>{{const A=a[key]??-1,B=b[key]??-1;return(A>B?1:A<B?-1:0)*(desc?-1:1)}});table.replaceChildren();for(const item of rows){{const row=table.insertRow();cell(row,item.provider);cell(row,item.model,"pill");cell(row,item.reasoning);cell(row,pct(item.pass_at_1));cell(row,pct(item.partial_score));cell(row,item.attempts);cell(row,item.cost_display);cell(row,item.input_tokens.toLocaleString());cell(row,item.output_tokens.toLocaleString())}}}}
document.querySelector("#attempts").textContent=payload.summary.attempts;document.querySelector("#pass").textContent=pct(payload.summary.pass_at_1);document.querySelector("#cost").textContent="$"+payload.summary.known_cost_usd.toFixed(6)+(payload.summary.included_usage_attempts?" + included usage":"");document.querySelector("#configs").textContent=payload.leaderboard.length;document.querySelectorAll("th").forEach(th=>th.addEventListener("click",()=>{{const selected=th.dataset.k;if(key===selected)desc=!desc;else{{key=selected;desc=true}}draw()}}));draw();
</script></main></body></html>'''


def export_public_site(result_dirs: Iterable[Path], output_dir: Path) -> Path:
    rows = _read_rows(result_dirs)
    payload = _build_payload(rows)
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    (output / ".nojekyll").write_text("", encoding="utf-8")
    (output / "results.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    page = output / "index.html"
    page.write_text(_page(payload), encoding="utf-8")
    return page
