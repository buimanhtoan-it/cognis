# Maintainer release checklist

Cognis ships one source version, a platform-independent VSIX, one engine binary per supported platform, and separate model assets. Managed installation resolves `releases/download/v<extension-version>/…`. A passing local build is not a published or cross-platform-tested release.

## 1. Prepare the candidate

- Pick an unused version. Align `[workspace.package].version` in `Cargo.toml`, the workspace packages in `Cargo.lock`, and `apps/cognis-mcp/package.json` and its npm lockfile. From the extension directory `npm version <version> --no-git-tag-version` updates the two npm manifests. Update the root changelog; record the release date only when releasing.
- Package version and MCP contract version are separate. Do not bump the latter for packaging-only changes. For contract changes update the Rust/TypeScript constants and parity fixtures together.
- Run `npm audit` and `npm audit --omit=dev` separately in `apps/cognis-mcp`. Absence of runtime advisories is not clearance of the packaging toolchain: triage dev-only findings before releasing, especially before using publisher credentials. Do not force breaking transitive dependency changes without testing.
- Review `git status --short`, including **untracked** benchmark scripts and regression seeds needed by the changes. Never include `.cognis/`, local editor profiles, release staging directories or private benchmark archives in a source commit. Do not overwrite an existing tag or its sidecars.

## 2. Verify from a clean checkout

Use a shell without test-only `COGNIS_*` overrides. Run the Rust CI gates (`cargo fmt --all --check`, strict Clippy on all targets with and without sqlite-vec, and `cargo test --locked --workspace`). For Windows resource-limited builds use one Cargo job. Build and verify the artifact you will distribute, not an old binary in `dist/`:

```sh
cargo xtask verify-release --target x86_64-pc-windows-msvc --features release-full --out dist/0.1.1
```

Use the corresponding matrix target on Linux x64 and Apple Silicon. `verify-release` checks the sidecar and compares handshake, health and contract capabilities; it does not replace an actual semantic query. In a disposable repository set `COGNIS_ONNX_MODEL_DIR`, bootstrap without `--skip-embeddings`, then verify a known semantic hit over MCP. For the Windows load/typing regression see [performance](performance.md). The short eviction-interval test is not an 8 GiB qualification.

From `apps/cognis-mcp` run `npm ci`, `npm run lint`, `npm test` and `npm run package`. Run `python ../../scripts/verify_vsix.py cognis-mcp-0.1.1.vsix --tag v0.1.1` (Python 3.11+, substitute the candidate version). Inspect `cognis-mcp-<version>.vsix` (a ZIP): it must contain the expected manifest and publisher, compiled `out/extension.js`, README, license and media, not sources, tests, simulator, models, databases or credentials. Install into an isolated editor profile for acceptance. Before the public tag exists use a local `cognis.binaryPath` or a trusted staging mirror; after publication verify the **normal Start flow without overrides**.

## 3. Publish only after approval

1. Confirm a reviewed, clean commit, green CI for that commit, and the intended distribution channel. The GitHub workflow **publishes**, not just builds, on a pushed `v*` tag. Use the release workflow's manual Run workflow dispatch to rehearse the build, semantic smoke and VSIX checks on a branch without publishing. Do not push a tag for a rehearsal.
2. Tag that exact commit `v<version>`. The tag must match the engine, extension and npm lockfile; it must not refer to a previous release. Push that tag only when ready to publish.
3. [release.yml](../.github/workflows/release.yml) stages `release-full` binaries for Windows x64, Linux x64 and macOS arm64, plus the model files (`bge-small-en-v1.5-{model.onnx,tokenizer.json,pooling.json}`), the VSIX, and SHA-256 sidecars. Before uploading the GitHub Release it tests the shipped Linux engine with a semantic query and the packaged VSIX in a fresh and reopened Windows VS Code profile using native MCP invocation. Neither rehearsal proves a public Marketplace download; after releasing GitHub assets, verify the default download path before authorizing Marketplace publication. The VSIX is attached automatically. It does **not** publish to the VS Code Marketplace or Open VSX.
4. Check release asset names and sidecars, the license notices for all distributed components, and Start from the released VSIX on a clean profile **without** mirrors. For Microsoft Marketplace, upload that already-tested VSIX in [publisher management](https://marketplace.visualstudio.com/manage); do not rebuild a different archive. After propagation, repeat the fresh-profile test installing `ToanBui.cognis-mcp` by ID and confirm the installed version. Open VSX is a separate publisher and registry; until a listing exists, direct Cursor users to the same release VSIX. Do not store tokens in this repo.

## If something fails

Before publication, fix the candidate and rerun the relevant gates. After publication, flag the affected release for users and ship a **new patch version** rather than replacing assets at the same URL. To roll back locally, install a known-good matching VSIX/engine pair and back up any customized `.cognis/config.yaml` before rebuilding its index.
