# HMA LLM Benchmark

[繁體中文版](README.zh-TW.md) · [Live leaderboard](https://pxxd1998.github.io/hma-llm-benchmark/)

A small, reproducible benchmark for comparing LLM configurations while holding the Hermes Agent harness constant.

Change only:

```text
provider × model × reasoning effort
```

The benchmark gives each model the same task workspace and file-only Hermes harness, captures the resulting Git patch, applies that patch to a fresh copy, and runs an executable verifier inside a network-disabled Docker container. It does not use an LLM as the judge.

## Published smoke-test results

The sanitized public snapshot currently contains 11 successful attempts across four model configurations:

| Provider | Resolved model | Reasoning | Tasks / attempts | Passes | Pass@1 | Cost status |
|---|---|---|---:|---:|---:|---|
| DeepSeek | `deepseek-v4-flash` | low | `slugify` × 2 | 2/2 | 100% | US$0.00155470 estimated total |
| OpenAI Codex | `gpt-5.6-luna` | medium | 3 tasks × 1 | 3/3 | 100% | Included subscription usage; no standalone USD bill |
| OpenAI Codex | `gpt-5.6-luna` | high | 3 tasks × 1 | 3/3 | 100% | Included subscription usage; no standalone USD bill |
| OpenAI Codex | `gpt-5.6-luna` | xhigh | 3 tasks × 1 | 3/3 | 100% | Included subscription usage; no standalone USD bill |

Across the three Luna efforts, medium used 1,383 reasoning tokens in 82.985 seconds, high used 2,016 in 92.370 seconds, and xhigh used 2,937 in 119.384 seconds. All three achieved the same score on this small task set. These are single-run observations, not stability estimates.

This is pipeline evidence, not a general model ranking. The current corpus contains only three small Python tasks. DeepSeek Flash covers one task twice; each Luna effort covers all three tasks once.

The public export intentionally excludes session identifiers, raw agent output, patches, local paths, timestamps, and per-check details. Machine-readable sanitized metrics are available in [`docs/results.json`](docs/results.json).

## How it works

```text
Select provider/model/reasoning
        ↓
Create a temporary Git workspace
        ↓
Hermes Agent edits files in safe mode with file tools only
        ↓
Capture the Git binary patch
        ↓
Apply the patch to a fresh task copy
        ↓
Run a hidden verifier in a network-disabled, read-only Docker container
        ↓
Store JSONL results and generate a sortable report
```

### Fairness contract

- The Hermes Agent harness remains fixed across model configurations.
- Runs use `--safe-mode --toolsets file`.
- User memory, skills, plugins, and MCP servers are not loaded.
- The agent workspace contains the task instructions and editable files, but not the verifier directory.
- Only the patch relative to the baseline is transferred for grading.
- The patch is applied to a fresh task copy.
- The verifier runs with no network, a read-only filesystem, dropped Linux capabilities, and bounded CPU, memory, and process count.
- Requested aliases and resolved model IDs are recorded separately.
- Each `provider × resolved model × reasoning × harness` tuple receives its own leaderboard row.

## Requirements

- Python 3.11 or newer
- Git
- Docker
- [Hermes Agent](https://github.com/NousResearch/hermes-agent) with at least one configured provider

Verify the local environment:

```bash
python3 --version
git --version
docker version
hermes --version
```

## Quick start

List the bundled tasks without calling an LLM:

```bash
python3 -m hma_bench list
```

Preview a run without calling an LLM or spending model tokens:

```bash
python3 -m hma_bench run \
  --provider deepseek \
  --model deepseek-chat \
  --reasoning low \
  --task slugify
```

Execute after explicit confirmation:

```bash
python3 -m hma_bench run \
  --provider deepseek \
  --model deepseek-chat \
  --reasoning low \
  --task slugify \
  --runs 3 \
  --max-cost-usd 0.10 \
  --yes
```

To test another LLM, change only:

```text
--provider ... --model ... --reasoning ...
```

If `--task` is omitted, all bundled tasks run.

## Bundled tasks

| Task | Capability |
|---|---|
| `slugify` | Unicode normalization and deterministic slug generation |
| `nested-config` | Nested dictionary/list traversal with edge cases |
| `retry-policy` | Deterministic exponential backoff and validation |

These tasks are intentionally small. They validate the evaluation pipeline and provide an initial model-swapping harness; they are not sufficient to measure broad software-engineering ability.

## Results and reports

Private local execution artifacts are written under the selected results directory:

```text
results/
├── results.jsonl
├── latest-summary.json
├── report/
│   ├── index.html
│   └── leaderboard.json
└── runs/<run-id>/
    ├── result.json
    ├── model.patch
    ├── agent-stdout.txt
    └── agent-stderr.txt
```

Those raw directories are ignored by Git because they can contain local audit data.

Generate a sanitized static site from one or more result directories:

```bash
python3 -m hma_bench publish-report \
  --results-dir results \
  --results-dir results-smoke \
  --output-dir docs
```

The exporter keeps aggregate metrics and reproducibility metadata while removing private execution identifiers and raw logs.

## Cost boundary

A real run requires `--yes`. Without it, the command prints a preview and exits before invoking an LLM.

`--max-cost-usd` is a post-request stop gate: after a completed request, the benchmark stops launching additional runs when the known cumulative cost reaches the threshold. It cannot cancel a provider request that has already been accepted, and it is not a substitute for a provider-side hard budget.

When provider billing is unavailable, Hermes may record an estimated cost and its pricing source instead of an actual billed amount.

## Testing

```bash
python3 -m unittest discover -s tests -v
python3 -m compileall -q hma_bench tasks tests
```

The current candidate passes nine unit/integration tests, including Docker-backed verification, no-LLM preview behavior, hidden-verifier separation, public-export sanitization, and multi-source result aggregation.

## Security and privacy

The public site publishes sanitized metrics only. It excludes:

- Hermes session IDs
- raw agent stdout/stderr
- model patches
- local filesystem paths
- execution timestamps
- per-check verifier details
- credentials and provider tokens

The v0.1 agent process still runs on the host. Its workspace is path-separated from the hidden verifier, but this is not a strong sandbox against a malicious agent. The verifier has the stronger Docker isolation. A public anti-cheating leaderboard should also containerize the agent runtime.

## Limitations

- Three small Python tasks are not representative of general coding performance.
- A single success is not a stability estimate; use at least three repetitions per configuration.
- Provider availability, aliases, pricing, and model behavior can change.
- Reported cost may be estimated rather than billed.
- Wall-clock time is affected by provider and host load.
- This project is independent and is not an official Nous Research, Hermes Agent, DataCurve, or DeepSWE benchmark.

## License

No open-source license has been selected for this initial public release. Public visibility does not grant reuse rights. A license can be added in a later, explicit decision.
