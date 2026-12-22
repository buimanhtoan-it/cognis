# Cognis

Cognis gives coding agents a local index of a repository. Ask an agent to find a symbol, follow callers, assemble a small context capsule, or estimate the impact of an unsaved patch. The Rust engine runs on your machine; the VS Code / Cursor extension manages setup and live indexing. Complexity estimates and suggested tests are review aids, not proofs of correctness.

## Start in an editor

1. In VS Code, install [Cognis MCP from the Marketplace](https://marketplace.visualstudio.com/items?itemName=ToanBui.cognis-mcp). If your editor's gallery does not list it, download the matching VSIX from a [published GitHub Release](https://github.com/buimanhtoan-it/cognis/releases) and choose **Extensions → … → Install from VSIX…**.
2. Open the repository folder you want to index, open the **Cognis** sidebar and click **Start Cognis**. On a fresh install this downloads the matching engine and attempts to install the semantic model, sets up `.cognis/`, starts live indexing and connects the workspace to MCP. Allow time for the first download and index. Opening a new folder alone is not consent to provision it.
3. Reload the MCP client if necessary. Ask: *“Use Cognis `symbol_lookup` on a function in this repo, then show its direct callers with `dependency_trace`.”* Verify the path in the result. Use the panel's **Pause** control when live indexing isn't needed.

The extension's local CodeLens and diagnostics do not require an MCP call on every save. Deep patch analysis on save is **off by default**. An unreleased source-built VSIX needs a matching local engine or release asset mirror; see [installation](docs/install.md).

## Use the CLI instead

From the repository you want to index, with `cognis` on `PATH`:

```sh
cognis bootstrap . --skip-embeddings
cognis health --json
cognis cli mcp-config --host cursor
```

This builds the lexical/structural index. For semantic search, install the [model assets](assets/models/README.md) and run `cognis index --full .` with a `release-full` binary. To keep a CLI-only index current, run `cognis indexd --repo-root .` in a separate terminal. The MCP client launches `cognis mcpd` with the repository paths in its configuration; `mcpd` is not a replacement for the live indexer.

## What the agent can read

- **Retrieve:** `symbol_search`, `semantic_search`, `discover_symbols`, `symbol_lookup`, `resolve_symbols`, `dependency_trace`, `diffuse_context`, `retrieve_context_capsule`.
- **Review:** `analyze_patch_impact`, `inspect_symbol_complexity`, `trace_blast_radius`, `suggest_optimal_refactor`. The MCP resource `cognis://live/guardrails` exposes a guardrail snapshot.
- Results identify files and line ranges and may include truncated source excerpts. Read the actual file at the relevant revision when exact source is required. A tool call pins one committed index generation; after a checkout it may still see the previous one.

Indexing, embedding and retrieval run locally. Your MCP host may send tool results to its configured model provider. Treat `.cognis/`, diagnostic logs and generated host configuration as local data; don't publish them with your repository.

## Performance and limits

On a Windows machine with **15.9 GiB RAM**, four MCP clients queried during three branch switches in a 48-file Python fixture with VS Code open. Backend private memory peaked at **450.1 MiB sampled**, falling to **51.1 MiB** after 11 seconds with a **6-second test eviction interval**. Typing-command-to-document-change p95 was **5.8 ms**; context-capsule p95 was **636 ms**. These are workload measurements, not memory ceilings or minimum hardware requirements. [Method, larger fixture, limits and reproduction](docs/performance.md). No 8 GiB result is available.

## Repository guide

- [Installation](docs/install.md) · [Quickstart](docs/quickstart.md) · [MCP client configuration and tool reference](docs/mcp-client-config.md) · [Editor settings](apps/cognis-mcp/README.md)
- [Architecture and crate map](docs/architecture.md) · [Diagnostics](docs/observability.md) · [Security and reporting](docs/security.md)
- [Test suites](docs/e2e-testing.md) · [Maintainer release checklist](docs/release.md) · [Changelog](CHANGELOG.md) · [All documentation](docs/README.md)

Cognis is licensed under [Apache-2.0](LICENSE). The separately distributed model and third-party components have their own licenses.
