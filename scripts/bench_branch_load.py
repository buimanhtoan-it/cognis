"""Windows release benchmark. Requires psutil, git, a Cognis binary and a real ONNX asset directory.
Creates two branches in a disposable repository only. No changes to the invoking repository.
"""
import argparse
import concurrent.futures
import hashlib
import json
import math
import os
from pathlib import Path
import statistics
import subprocess
import tempfile
import threading
import time
from urllib.request import Request, build_opener, ProxyHandler

import psutil

MIB = 2**20
CLOCK = time.perf_counter


def bench(args, root):
    control = root.parent / 'control'
    control.mkdir()
    (control / 'bench-control').touch()
    config = root / '.cognis'
    config.mkdir()
    (config / 'config.yaml').write_text(f'owner:\n  idle_evict_after_s: {args.ttl}\n', encoding='utf8')
    env = {k: v for k, v in os.environ.items() if not k.startswith('COGNIS_')}
    env.update(COGNIS_REPO_ROOT=str(root), COGNIS_DB_PATH=str(config / 'uckg.db'),
               COGNIS_ONNX_MODEL_DIR=str(args.model), COGNIS_MODEL_IDLE_EVICT_S=str(args.ttl),
               COGNIS_MCP_WARM_SEMANTIC_ON_STARTUP='0', COGNIS_TRACE_RESOURCES='1',
               GIT_AUTHOR_NAME='Fixture', GIT_COMMITTER_NAME='Fixture',
               GIT_AUTHOR_EMAIL='fixture@example.invalid', GIT_COMMITTER_EMAIL='fixture@example.invalid')
    def git(*cmd):
        subprocess.run(['git', '-c', 'core.hooksPath=NUL', '-c', 'commit.gpgSign=false', *cmd], cwd=root, env=env,
                       capture_output=True, check=True, timeout=30)
    git('init', '-b', 'a')
    for branch, n in [('a', args.files), ('b', args.changed)]:
        if branch == 'b':
            git('switch', '-c', 'b')
        for i in range(n):
            (root / f'unit_{i:03d}.py').write_text(
                f'def marker_{i:03d}():\n    return "branch_{branch}_{i}"\n\ndef caller_{i:03d}():\n    return marker_{i:03d}()\n', encoding='utf8')
        git('add', '--', '*.py')
        git('commit', '-m', f'synthetic fixture {branch}')
    git('switch', 'a')
    editor = None
    editor_samples = []
    procs, logs, samples, errors = {}, {}, [], []
    report = {}
    stop, finish, danger = threading.Event(), threading.Event(), threading.Event()
    phase = 'seed'
    def launch(key, *argv):
        logs[key] = tempfile.TemporaryFile()
        p = subprocess.Popen([str(args.binary), *argv], cwd=root, env=env,
                             stdin=subprocess.DEVNULL, stdout=logs[key], stderr=subprocess.STDOUT)
        procs[key] = p
        return p
    def check():
        if danger.is_set():
            raise RuntimeError('Resource guard stopped benchmark')
    def monitor():
        while not finish.is_set():
            by_role = {}
            for k, p in procs.copy().items():
                if p.poll() is not None:
                    continue
                try:
                    m = psutil.Process(p.pid).memory_info()
                    by_role[k] = (m.private / MIB, m.rss / MIB)
                except psutil.NoSuchProcess:
                    pass
            available = psutil.virtual_memory().available / MIB
            samples.append((CLOCK(), phase, by_role, available))
            if editor and editor.poll() is None:
                try:
                    parent = psutil.Process(editor.pid)
                    tree = [parent, *parent.children(recursive=True)]
                    private = sum(p.memory_info().private for p in tree) / MIB
                    editor_samples.append((phase, private, private + sum(m[0] for m in by_role.values()), CLOCK()))
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    pass
            if sum(m[0] for m in by_role.values()) > 1280 or available < 384:
                danger.set()
                stop.set()
                for p in procs.copy().values():
                    if p.poll() is None:
                        p.kill()
                break
            finish.wait(0.05)
    def wait(predicate, seconds):
        until = CLOCK() + seconds
        while CLOCK() < until:
            check()
            if predicate():
                return
            time.sleep(0.04)
        raise TimeoutError('Timed out in ' + phase)
    monitor_thread = threading.Thread(target=monitor)
    monitor_thread.start()
    try:
        seed = launch('cold_cli', 'cli', '--repo-root', str(root), 'index', '--full')
        wait(lambda: seed.poll() is not None, 120)
        if seed.returncode:
            raise RuntimeError('Cold index failed')
        phase = 'startup'
        owner = launch('owner', 'owner', '--repo-root', str(root))
        wait(lambda: (config / 'mcpd.endpoint').exists() or owner.poll() is not None, 60)
        if owner.poll() is not None:
            raise RuntimeError('Owner exited early')
        indexd = launch('indexd', 'indexd', '--repo-root', str(root))
        status = config / 'indexd-status.json'
        def watching():
            if indexd.poll() is not None:
                raise RuntimeError('indexd exited early')
            try:
                return json.loads(status.read_bytes())['phase'] == 'watching'
            except (OSError, ValueError):
                return False
        wait(watching, 45)
        url, credential, fingerprint = (config / 'mcpd.endpoint').read_text().splitlines()[:3]
        owner_status = config / 'owner-status.json'
        key = json.loads(owner_status.read_bytes())['canonicalWorkspace']
        headers = {'Content-Type': 'application/json', 'X-Cognis-Route-Token': credential,
                   'X-Cognis-Model-Fingerprint': fingerprint, 'X-Cognis-Repo-Key': key}
        def call(name, arguments):
            request = Request(url, json.dumps({'jsonrpc':'2.0', 'id':1, 'method':'tools/call',
                              'params':{'name': name, 'arguments':arguments}}).encode(), headers)
            with build_opener(ProxyHandler({})).open(request, timeout=12) as reply:
                result = json.load(reply)['result']
            if result.get('isError'):
                raise RuntimeError(str(result['structuredContent'])[:350])
            return result['structuredContent']
        def marker(i):
            return call('symbol_lookup', {'name_or_id':f'marker_{i:03d}'})
        initial = marker(0)
        assert 'branch_a_0' in initial['body_excerpt']
        semantic = call('semantic_search', {'query':'marker', 'k':3})
        assert semantic['result'] and semantic['semantic_available'], 'No actual ONNX semantic hits; refusing lexical-only measurement'
        if args.code:
            phase = 'editor_baseline'
            if psutil.virtual_memory().available < 1000*MIB:
                raise RuntimeError('Not enough available RAM for a second editor')
            profile = control / 'profile'
            settings = profile / 'User'
            settings.mkdir(parents=True)
            (settings / 'settings.json').write_text(json.dumps({'cognis.autoManageOnActivate':False,'cognis.autoStartLiveIndexing':False,'cognis.autoIndexOnFileChange':False,'workbench.startupEditor':'none','update.mode':'none','telemetry.telemetryLevel':'off'}))
            extension = Path(__file__).resolve().parents[1] / 'apps' / 'cognis-mcp'
            editor = subprocess.Popen([str(args.code), str(root), '--new-window', '--disable-extensions', '--disable-workspace-trust', '--skip-welcome', '--skip-release-notes', '--disable-updates', '--disable-gpu', '--user-data-dir='+str(profile),'--extensions-dir='+str(control/'extensions'),'--extensionDevelopmentPath='+str(extension), '--extensionTestsPath='+str(Path(__file__).with_name('bench_editor.cjs').resolve())], env={**env,'COGNIS_BENCH_CONTROL':str(control),'COGNIS_BINARY_PATH':str(args.binary)}, cwd=root, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            wait(lambda: (control/'editor-ready').exists() or editor.poll() is not None, 80)
            if not (control/'editor-ready').exists():
                raise RuntimeError(f'Editor probe exited {editor.returncode} before readiness')
        phase = 'load'
        latencies = [[] for _ in range(4)]
        busy = [threading.Event() for _ in range(4)]
        gate = threading.Barrier(4)
        def client(i):
            gate.wait(timeout=8)
            while not stop.is_set():
                t = CLOCK()
                try:
                    payload = call('retrieve_context_capsule', {'task': 'marker caller', 'max_tokens': 500})
                    if payload.get('truncated'):
                        raise RuntimeError('truncated capsule')
                    latencies[i].append(1000 * (CLOCK() - t))
                except Exception as e:
                    errors.append(str(e))
                finally:
                    busy[i].set()
                stop.wait(0.08)
        def fresh(branch, previous):
            # Check markers at both ends of the changed set, in the same published generation.
            first, last = marker(0), marker(args.changed - 1)
            return (first['source_generation'] == last['source_generation'] > previous and
                    f'branch_{branch}_0' in first['body_excerpt'] and
                    f'branch_{branch}_{args.changed-1}' in last['body_excerpt'])
        timings = []
        with concurrent.futures.ThreadPoolExecutor(4) as pool:
            jobs = [pool.submit(client, i) for i in range(4)]
            try:
                wait(lambda: all(b.is_set() for b in busy), 25)
                (control / 'load').touch()
                for branch in ['b', 'a', 'b']:
                    old = marker(0)['source_generation']
                    t = CLOCK()
                    git('switch', branch)
                    switched = CLOCK()
                    wait(lambda: fresh(branch, old), 40)
                    timings.append({'branch':branch, 'git_ms':round(1000*(switched-t)), 'fresh_from_git_exit_ms':round(1000*(CLOCK()-switched))})
                old = marker(0)['source_generation']
                edited = root / 'unit_000.py'
                edited.write_text(edited.read_text().replace('branch_b_0', 'saved_marker'), encoding='utf8')
                saved = CLOCK()
                def saved_fresh():
                    value = marker(0)
                    return value['source_generation'] > old and 'saved_marker' in value['body_excerpt']
                wait(saved_fresh, 40)
                report['single_save_to_fresh_ms'] = round(1000*(CLOCK()-saved))
            finally:
                stop.set()
            for job in jobs:
                job.result()
        (control / 'done').touch()
        idle_start = CLOCK()
        phase = 'idle'
        active_status = json.loads(owner_status.read_bytes())
        wait(lambda: CLOCK() - idle_start >= args.ttl + 5, args.ttl + 10)
        idle_status = json.loads(owner_status.read_bytes())
        assert owner.poll() is None and indexd.poll() is None
        post = [s for s in samples if s[0] >= CLOCK()-1 and s[1]=='idle']
        loaded = [s for s in samples if s[1] in ('startup', 'load', 'idle')]
        def total(s, col):
            return sum(m[col] for m in s[2].values())
        def summary(data):
            data = sorted(data)
            return {'n':len(data), 'p50_ms':round(statistics.median(data), 1), 'p95_ms':round(data[math.ceil(len(data)*.95)-1], 1)} if data else {'n':0}
        editor_report = {}
        if args.code:
            wait(lambda: (control/'typing.json').exists(), 10)
            readings = json.loads((control/'typing.json').read_bytes())
            editor_report = {'vscode':readings['vscode'], 'baseline_typing':summary(readings['baseline']), 'load_typing':summary(readings['load']),
                             'peak_editor_tree_plus_backend_private_mib': round(max(row[2] for row in editor_samples if row[0]=='load'),1),
                             'idle_editor_tree_plus_backend_private_mib': round(statistics.median(row[2] for row in editor_samples if row[0]=='idle' and row[3] >= idle_start+args.ttl+4),1)}
        phase = 'reload'
        after = call('semantic_search', {'query':'marker','k':3})
        report.update(editor=editor_report, physical_gib=round(psutil.virtual_memory().total/2**30,2), binary_sha256=hashlib.file_digest(args.binary.open('rb'),'sha256').hexdigest(),
                    files=args.files, changed=args.changed, switches=timings, ttl_s=args.ttl, idle_s=args.ttl+5,
                    caps_per_client=[len(a) for a in latencies], errors=errors, capsule=summary(sum(latencies, [])),
                    pre_semantic_hits=len(semantic['result']), post_semantic_hits=len(after['result']),
                    owner_status_active={k:v for k,v in active_status.items() if k.startswith('model')},
                    owner_status_idle={k:v for k,v in idle_status.items() if k.startswith('model')},
                    peak_private_mib=round(max(total(s,0) for s in loaded),1), peak_summed_working_set_mib=round(max(total(s,1) for s in loaded),1),
                    idle_private_mib=round(statistics.median(total(s,0) for s in post),1), idle_summed_working_set_mib=round(statistics.median(total(s,1) for s in post),1),
                    idle_private_per_role={k:round(statistics.median(s[2][k][0] for s in post),1) for k in ('owner','indexd')},
                    cold_cli_peak_private_mib=round(max(total(s,0) for s in samples if s[1]=='seed'),1), min_host_available_mib=round(min(s[3] for s in samples)),
                    max_sample_gap_ms=round(max((b[0]-a[0])*1000 for a,b in zip(samples,samples[1:]) if a[1]==b[1]=='load')), samples=len(loaded))
        return report
    finally:
        stop.set()
        finish.set()
        monitor_thread.join()
        (control / 'exit-editor').touch()
        if editor and editor.poll() is None:
            try:
                editor.wait(timeout=5)
            except subprocess.TimeoutExpired:
                subprocess.run(['taskkill','/PID',str(editor.pid),'/T','/F'],capture_output=True,timeout=10)
                editor.wait(timeout=10)
        for key,p in procs.items():
            if p.poll() is None:
                p.terminate()
            p.wait(timeout=10)
            logs[key].seek(0)
            text = logs[key].read().decode('utf8','replace')
            report.setdefault('resource_events', {})[key] = [line.removeprefix('cognis-resource: ') for line in text.splitlines() if line.startswith('cognis-resource: ')]
            print(key, text[-2000:], flush=True)
            logs[key].close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for opt in ('binary','model','out'):
        parser.add_argument('--'+opt, type=Path, required=True)
    parser.add_argument('--code', type=Path, help='VS Code executable for an isolated extension-host typing test')
    parser.add_argument('--files', type=int, default=48)
    parser.add_argument('--changed', type=int, default=12)
    parser.add_argument('--ttl', type=int, default=6)
    args = parser.parse_args()
    assert os.name == 'nt' and 1 <= args.changed <= args.files and args.ttl >= 1
    args.binary = args.binary.resolve(strict=True)
    args.model = args.model.resolve(strict=True)
    with tempfile.TemporaryDirectory(prefix='cognis-branch-soak-') as tmp:
        repo = Path(tmp) / 'repo'
        repo.mkdir()
        result = bench(args, repo)
    print(json.dumps(result, indent=2), flush=True)
    args.out.write_text(json.dumps(result, indent=2)+'\n', encoding='utf8')
