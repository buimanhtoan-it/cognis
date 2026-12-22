# Performance and memory

## What was measured

On 21 December 2026 the release candidate code was built with `release-full` for `x86_64-pc-windows-msvc` and the real `bge-small-en-v1.5` model. These measurements predate the 0.1.1 version bump and are not measurements of the final packaged executable. The host ran Windows 11 (build 26100), with 15.9 GiB installed RAM and eight logical CPUs. Four concurrent **MCP protocol clients**, not four local LLMs, requested `retrieve_context_capsule` while a disposable Git repository switched branches three times and a file was edited. Each synthetic Python file had two functions. The harness polled `symbol_lookup`: freshness required new content in a newer committed generation, not simply an empty watcher queue.

| Metric | 48 files, 12 changed; VS Code 1.144.0 open | 256 files, 64 changed; no test IDE |
| --- | ---: | ---: |
| Owner + indexd peak sampled private bytes | 450.1 MiB | 451.2 MiB |
| Owner + indexd private bytes after idle | 51.1 MiB | 49.9 MiB |
| Owner + indexd summed working set, peak / idle | 484.3 / 82.9 MiB | 484.5 / 84.0 MiB |
| Isolated editor process tree + backend private bytes, peak / idle | 1,720.6 / 1,025.7 MiB | Not applicable |
| Successful capsule calls / errors | 130 / 0 | 276 / 0 |
| Capsule latency, p50 / p95 | 342.7 / 636.2 ms | 235.0 / 299.3 ms |
| Git exit to fresh markers, three switches | 4.917 / 3.099 / 3.171 s | 7.519 / 6.004 / 6.079 s |
| Single file write to fresh marker | 1.701 s | 1.359 s |

The isolated editor kept Cognis activated while the harness managed the daemons. Typing `x` into a small Python document during load took **5.8 ms p95** from the editor command to its document-change event (241 samples). Before load it was 19.9 ms p95 (25 samples); those short, differently warmed samples do not show that loading makes typing faster. Neither number measures physical key-to-pixel latency.

Private bytes are committed process-private memory, not physical RAM. Summed working sets can double-count shared pages. The peaks are sampled; the largest sampling gap during the 48-file load was 373 ms. Idle is the median over the last second of an 11-second quiet period, with **both eviction intervals shortened to 6 seconds**. One run per configuration, no default-TTL overnight soak, no 8 GiB machine/VM measurement and no monorepo memory guarantee. Do not interpret the editor total as the extension's standalone cost.

## Limits and operator controls

- **Index planning:** up to 4 MiB of source per admitted file and 64 MiB of accounted staging per plan (changed input, extracted symbol payloads, and deleted IDs). This is not a bound on parser scratch space, SQLite, ONNX, or total process memory. An over-budget plan fails before publication: readers retain the previous committed generation, not a partial new index. Add large generated/vendor directory names to `repo.ignore` in `.cognis/config.yaml` **without dropping the existing exclusions**, or use a narrower workspace; rerun indexing and check a known changed symbol. Rebuilding the same oversized scope is not a fix.
- **Graph:** concurrent cache misses serialize graph construction; an in-flight reader can still retain an older pinned graph. The measured owner built one graph for each of generations 1–5.
- **Model:** MCP queries and the owner use the same model slot; the live `indexd` is a separate process and can load another session. Both dropped their ONNX sessions during the test and a subsequent semantic query returned results. Owner idle default: `owner.idle_evict_after_s: 900`; standalone indexer default: 300 seconds (`COGNIS_MODEL_IDLE_EVICT_S`). Pending embeddings can delay release. A shorter interval trades idle memory for cold-start latency. `COGNIS_TRACE_RESOURCES=1` emits session-ready/drop and graph-built events to stderr; leave it unset for normal use.
- **Editor:** local guardrails skip documents over 5,000 lines or 262,144 UTF-16 code units. Deep MCP patch analysis on save is opt-in. These bounds are separate from index admission.

## Reproduce on Windows

Requirements: Git, Python 3.11+ with `psutil`, a Windows `release-full` executable and [real model assets](../assets/models/README.md). For typing measurements also compile the extension (`npm ci` from `apps/cognis-mcp`) and supply `Code.exe`. From the repo root, replace the model path:

```powershell
$bin = 'target/x86_64-pc-windows-msvc/release/cognis.exe';
$model = 'D:/models/bge-small-en-v1.5';
$code = "$env:LOCALAPPDATA/Programs/Microsoft VS Code/Code.exe";
python scripts/bench_branch_load.py --binary $bin --model $model --code $code --files 48 --changed 12 --ttl 6 --out "$env:TEMP/cognis-editor-48.json";
python scripts/bench_branch_load.py --binary $bin --model $model --files 256 --changed 64 --ttl 6 --out "$env:TEMP/cognis-backend-256.json";
```

The harness creates and removes its own repo and editor profile. Output includes per-client counts, latency summaries, memory, the binary digest, and lifecycle events. Repeat on a real 8 GiB machine or VM before claiming support at that size. For release packaging and other test layers see [release](release.md) and [end-to-end testing](e2e-testing.md).
