# Quickstart: from a repository to a useful agent query

**Editor:** [Install Cognis](install.md), open a repository folder, and click **Start Cognis** in the sidebar. Wait for initial indexing. In VS Code, use **MCP: List Servers** to start the workspace server if prompted. Local CodeLens and diagnostics work without automatic MCP requests on save. Enable `cognis.guardrails.analyzeOnSave` only if you want that deeper analysis.

**CLI alternative:** From the root of a test repository containing supported source files, run:

```sh
cognis bootstrap . --skip-embeddings
cognis health --json
cognis cli mcp-config --host cursor
```

The first command initializes `.cognis/` and builds a lexical/structural index without weights. The last prints JSON; it does **not** install that configuration. Add the entry to your [MCP client's config](mcp-client-config.md), preserving other servers. To keep the standalone index up to date, leave `cognis indexd --repo-root .` running in a separate terminal. Don't launch an extra watcher if the editor already manages it. For semantic search, configure the [model](../assets/models/README.md) and run `cognis index --full .`.

## Try it

1. Pick a function name that exists in this repo. Ask your agent: **“Use `symbol_lookup` for this function and show me its file and line range.”** Check the path. Records may contain a truncated `body_excerpt`, not the entire function.
2. Ask: **“Use `dependency_trace` with that symbol ID, direction `in`, depth 2. Which callers should I inspect before editing it?”** An empty result can be valid; dynamically dispatched calls may not appear in the static graph.
3. Ask `retrieve_context_capsule` for a task with a token budget, or send `analyze_patch_impact` a `file_path` and `new_content` to inspect an unsaved change. These read-only tools do not apply patches.
4. After saving a real edit, look up the changed symbol again. Inspect its content and `source_generation`; a watcher status or a successful Git checkout alone does not prove the change is visible. `semantic_generation` may lag while vectors are pending.

If a tool isn't visible, check the [12-tool reference and configuration](mcp-client-config.md). If lookup still returns stale content or semantic search is empty, see [diagnostics](observability.md).
