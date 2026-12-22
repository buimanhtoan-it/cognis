# Cognis for VS Code and Cursor

Find code and review changes with a local Rust index. Cognis exposes 12 read-only MCP tools to your agent and shows local complexity hints in the editor. No external database service is needed.

## First use

1. In VS Code, install [Cognis MCP](https://marketplace.visualstudio.com/items?itemName=ToanBui.cognis-mcp) from Extensions (ID: `ToanBui.cognis-mcp`). In Cursor, if your gallery does not list it, use the VSIX from [Cognis Releases](https://github.com/buimanhtoan-it/cognis/releases) via **Extensions → … → Install from VSIX…**.
2. Open a repository folder and click **Start Cognis** in the Cognis sidebar. This installs a missing engine, attempts to download the local semantic model, builds the workspace index, starts live indexing and connects MCP. Repeated clicks share the same in-progress Start operation.
3. In VS Code, run **MCP: List Servers**, select the Cognis entry and choose **Start** if needed. Review any trust prompt from the editor. In Cursor, check **Settings → MCP**. Ask your agent to look up a known function using `symbol_lookup`, then request callers using `dependency_trace` with `direction: "in"`. No JSON edits are needed.

The download must match the extension version. For an unpublished build set `cognis.binaryPath` to the matching local binary. Release assets are checksum-verified before replacement. If model assets are missing, lexical search and graph navigation can still work; a lexical hit is not evidence that semantic search is ready.

## Editor controls

- **Start / Pause / Resume:** manage the current workspace from the sidebar. Opening a new folder does not automatically install an engine for it.
- **Local hints:** `cognis.guardrails.enabled` and `cognis.guardrails.codeLens` default to `true`. Files over 5,000 lines or 262,144 UTF-16 code units skip live guardrails; this does not change indexer limits.
- **Deep analysis:** `cognis.guardrails.analyzeOnSave` defaults to `false`. Opt in to run MCP patch-impact analysis on save. Rapid saves retain only the latest pending version; they do not queue an analysis for every keystroke.
- **MCP:** `cognis.mcpConfigScope` defaults to `workspace`; `cognis.mcpStdioMode` defaults to `proxy`. Clients for one repository can reuse a query owner. The live indexer is a separate process with its own model. `cognis.mcpWarmSemanticOnStartup` defaults to `false` for generated MCP configs.
- **Troubleshooting:** open **Cognis: Show Activity Log** or **Cognis: Show Diagnostics Log**. Enable `cognis.advancedMode` for detailed controls. Do not choose **Remove Everything** to troubleshoot a stale result: it removes local state, not just a running process.

## What an agent can do

Use `retrieve_context_capsule` for a ranked starting point, `resolve_symbols` for indexed records, and `analyze_patch_impact` for an unsaved change. Excerpts may be truncated. Complexity and blast-radius estimates depend on the indexed code; confirm recommendations with source and tests. Indexing and inference run locally, but an MCP client may forward retrieved text to a remote model.

[Setup and troubleshooting](https://github.com/buimanhtoan-it/cognis/blob/main/docs/install.md) · [MCP configuration and all tools](https://github.com/buimanhtoan-it/cognis/blob/main/docs/mcp-client-config.md) · [Measured performance and memory limits](https://github.com/buimanhtoan-it/cognis/blob/main/docs/performance.md) · [Apache-2.0 license](LICENSE.txt)
