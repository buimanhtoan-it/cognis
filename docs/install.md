# Install Cognis

## Install a published version

1. In VS Code, install [Cognis MCP from the Marketplace](https://marketplace.visualstudio.com/items?itemName=ToanBui.cognis-mcp), or run `code --install-extension ToanBui.cognis-mcp`. Use a VS Code release with native MCP support (1.102+ recommended); extension activation on older editors does not provide a native agent client. For Cursor, if your gallery does not list Cognis, install the matching VSIX from [GitHub Releases](https://github.com/buimanhtoan-it/cognis/releases) via **Extensions → … → Install from VSIX…**.
2. Open the repository folder, select the Cognis sidebar and click **Start Cognis**. Provisioning downloads the matching engine and attempts to install the local model. The large model is separate from the VSIX. The workspace index lives at `.cognis/uckg.db`.
3. After indexing, open the MCP host and try a known symbol. Restart the MCP client if it hasn't picked up the new configuration. See the [quickstart](quickstart.md).

Managed binaries: **Windows x64 (MSVC), Linux x64 (GNU), macOS Apple Silicon**. Users installing release artifacts don't need Rust, Node or Python. First managed setup needs network access. No 8 GiB hardware qualification has been performed; see [measured memory usage](performance.md).

## Build or test before publication

Use stable Rust, a native C/C++ build toolchain, Git, and recent Node.js (22 LTS or newer recommended for extension packaging). From the repo root:

```sh
# Fast lexical / structural engine, no ONNX
cargo build --locked --release -p cognis
# Native release configuration: static ONNX Runtime and sqlite-vec
cargo build --locked --release -p cognis --features release-full
```

On Windows use Visual Studio C++ Build Tools and `--target x86_64-pc-windows-msvc` with the second command (install the target with `rustup target add x86_64-pc-windows-msvc` if necessary). The binary is `target/release/cognis` for a native build, or `target/x86_64-pc-windows-msvc/release/cognis.exe` with the explicit Windows target. For semantic queries supply [the three model files](../assets/models/README.md); compiling ONNX does not install weights.

```sh
cd apps/cognis-mcp
npm ci
npm run lint
npm test
npm run package
```

Install the resulting VSIX from that directory. Before its GitHub tag exists the managed installer **cannot** download the new version from the default URL. Set `cognis.binaryPath` to the absolute path of the matching local binary. To test actual downloads instead, use a trusted staging mirror with the release filenames and checksum sidecars and set `cognis.binaryDownloadBaseUrl` and `cognis.modelDownloadBaseUrl`. Don't disable verification.

## Verify, recover, uninstall

From the repository being indexed:

```sh
cognis --version
cognis cli handshake
cognis health --json
```

Check the reported version, capabilities and index state. For CLI-only use start with `cognis bootstrap . --skip-embeddings`; vector search is not expected to return results then. For real semantic search run a full index **without** that flag using the release engine and configured model. If the panel says watching but returns old content after checkout, verify `indexd` is running, inspect the activity log and look up a changed symbol. See [diagnostics](observability.md) and [model troubleshooting](troubleshooting-huggingface.md).

Use **Pause** to suspend managed live operation. To uninstall, use the extension's removal command only if you intend to remove its local assets, index and MCP wiring. Back up any customized `.cognis/config.yaml` first; then uninstall the extension. For a manual install stop the processes you started and remove only the files you installed.
