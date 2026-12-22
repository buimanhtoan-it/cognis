"""Rehearse the packaged Cognis extension through a real VS Code MCP client.

Pass a packaged VSIX, release engine asset (with sidecar), and a local model
folder containing model.onnx, tokenizer.json and pooling.json. Only those assets
are served on loopback. Never installs into the developer's editor profile.
"""
import argparse
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import threading
from zipfile import ZipFile


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ('vsix', 'engine', 'model'):
        p.add_argument(name, type=Path)
    p.add_argument('--public-assets', action='store_true', help='use the default public release URLs, never the staged mirror')
    p.add_argument('--marketplace', action='store_true', help='install the public extension by ID, require the candidate version and use public assets')
    p.add_argument('--code', type=Path, required=True, help='VS Code desktop executable')
    p.add_argument('--cli', required=True, help='VS Code CLI, e.g. code.cmd')
    args = p.parse_args()
    with ZipFile(args.vsix) as z:
        version = json.loads(z.read('extension/package.json'))['version']
    if version not in subprocess.check_output([args.engine.resolve(), '--version'], text=True).split():
        raise ValueError('VSIX and engine versions differ')
    with args.engine.open('rb') as f:
        if hashlib.file_digest(f, 'sha256').hexdigest() != Path(str(args.engine) + '.sha256').read_text().split()[0]:
            raise ValueError('Release engine does not match sidecar')
    files = {args.engine.name: args.engine, **{'bge-small-en-v1.5-' + n: args.model / n for n in ('model.onnx', 'pooling.json', 'tokenizer.json')}}
    sums = {}
    for name, file in files.items():
        with file.open('rb') as f:
            sums[name + '.sha256'] = (hashlib.file_digest(f, 'sha256').hexdigest() + '  ' + name + '\n').encode()

    class Handler(BaseHTTPRequestHandler):
        protocol_version = 'HTTP/1.1'

        def do_GET(self):
            name = self.path.removeprefix('/')
            if name not in files and name not in sums:
                self.send_error(404); return
            self.send_response(200)
            self.send_header('Content-Length', str(len(sums[name]) if name in sums else files[name].stat().st_size))
            self.end_headers()
            if name in sums:
                self.wfile.write(sums[name])
            else:
                with files[name].open('rb') as f:
                    shutil.copyfileobj(f, self.wfile)

    root = Path(tempfile.mkdtemp(prefix='cognis-native-host-')).resolve()
    print('Isolated profile and report:', root, flush=True)
    ws, profile, ext, probe = (root / n for n in ('workspace', 'user', 'extensions', 'probe'))
    for d in (ws, profile / 'User', ext, probe):
        d.mkdir(parents=True)
    env = {k: v for k, v in os.environ.items() if not k.startswith('COGNIS_') and k != 'ELECTRON_RUN_AS_NODE'}
    profile_args = ['--user-data-dir=' + str(profile), '--extensions-dir=' + str(ext)]
    install_source = 'ToanBui.cognis-mcp' if args.marketplace else str(args.vsix.resolve())
    subprocess.run([args.cli, *profile_args, '--install-extension', install_source], env=env, check=True, timeout=90)
    listed = subprocess.check_output([args.cli, *profile_args, '--list-extensions', '--show-versions'], env=env, text=True, timeout=30)
    if f'toanbui.cognis-mcp@{version}' not in listed.lower().splitlines():
        raise RuntimeError(f'Expected Cognis {version}; installed: {listed.strip()}')
    with ThreadingHTTPServer(('127.0.0.1', 0), Handler) as server:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        url = 'http://127.0.0.1:' + str(server.server_port)
        if not (args.public_assets or args.marketplace):
            (profile / 'User/settings.json').write_text(json.dumps({'cognis.binaryDownloadBaseUrl': url, 'cognis.modelDownloadBaseUrl': url}))
        (ws / 'shipping.py').write_text('def calculate_shipping_fee(weight):\n    return weight * 7\n')
        (probe / 'package.json').write_text(json.dumps({'name':'native-probe','publisher':'local-test','version':'0.0.1','engines':{'vscode':'^1.102.0'}}))
        shutil.copy(Path(__file__).with_name('native_mcp_probe.cjs'), probe / 'run.cjs')
        try:
            launch = [args.code, str(ws), *profile_args, '--new-window', '--disable-updates', '--disable-telemetry', '--skip-welcome', '--skip-release-notes', '--disable-workspace-trust', '--extensionDevelopmentPath=' + str(probe), '--extensionTestsPath=' + str(probe / 'run.cjs')]
            result = root / 'native-result.json'
            for phase in ('fresh', 'reopen'):
                result.unlink(missing_ok=True)
                subprocess.run(launch, env={**env, 'NATIVE_REOPEN': '1' if phase == 'reopen' else '0'}, check=True, timeout=210)
                report = json.loads(result.read_text())
                if not report.get('passed') or report.get('reopen') is not (phase == 'reopen'):
                    raise RuntimeError(f'Native invocation failed: {phase}')
                shutil.copy(result, root / f'{phase}.json')
                print(phase, result.read_text(), flush=True)
        finally:
            server.shutdown()
            if os.name == 'nt':
                # Only the installed binary under this run's unique storage can match.
                engine = profile / 'User/globalStorage/toanbui.cognis-mcp/bin/cognis.exe'
                subprocess.run(['powershell', '-NoProfile', '-Command', 'Get-Process cognis -ErrorAction SilentlyContinue | Where-Object { $_.Path -eq $env:NATIVE_TEST_EXE } | Stop-Process'], env={**env, 'NATIVE_TEST_EXE':str(engine)}, timeout=20, check=False)
            if (root / 'native-result.json').is_file():
                print((root / 'native-result.json').read_text())
    if not json.loads((root / 'native-result.json').read_text()).get('passed'):
        raise RuntimeError('Native invocation did not pass')
    return root


if __name__ == '__main__':
    main()
