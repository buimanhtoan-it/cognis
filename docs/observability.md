# Diagnostics and freshness

Start with **Cognis: Show Activity Log** for setup, downloads and daemon messages. **Cognis: Show Diagnostics Log** opens the extension's `diagnostics.jsonl` in editor global storage; `cognis.logLevel` controls verbosity. Review paths and messages before sharing a log. Do not post `.cognis/mcpd.endpoint`, which can contain a live route credential.

## Check each layer

1. **Binary:** `cognis --version` and `cognis cli handshake` identify the engine, advertised tools, contract and build capabilities. If the panel and terminal disagree, check `cognis.binaryPath` and which binary your terminal resolves.
2. **Index:** run `cognis health --json` from the intended repo. `.cognis/indexd-status.json` describes the incremental indexer; `.cognis/owner-status.json` describes the query owner. A live PID or `watching` status is not proof that the latest file change was published.
3. **Freshness:** ask `symbol_lookup` for a known changed name and inspect `file_path`, content and `source_generation`. Compare `semantic_generation` and `pending_vector_count` when investigating embeddings. Successful lexical lookup does not imply any semantic result. Try `semantic_search` and check for an actual hit.
4. **After a rejected plan:** the previous generation is still readable. Look in the activity log for `index file budget` or `index staging budget`; narrow the scope before retrying. See [limits](performance.md).
5. **Memory:** distinguish the owner, separate indexer and editor. A model-free proxy is not a second model session. For a disposable diagnostic run, set `COGNIS_TRACE_RESOURCES=1` in the backend environment before launch to log ONNX ready/drop and graph build events to stderr. `owner-status.json` describes the owner's model, not all process memory.

## Audit trail

The server writes best-effort JSONL tool audit entries (`ts`, `tool`, `args_hash`, `ok`), by default in `.cognis/audit.log`. `COGNIS_AUDIT_LOG` selects a path for the managed server. The entries contain an argument digest, not raw arguments, results or a per-call duration. Use client-side timings or the [benchmark harness](performance.md) for latency.
