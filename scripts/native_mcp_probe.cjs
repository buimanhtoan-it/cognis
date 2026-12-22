// Runs inside an independent VS Code test extension, not in the Cognis extension.
const vscode = require('vscode');
const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');
const delay = ms => new Promise(r => setTimeout(r, ms));
async function until(fn, seconds, message) {
  const end = Date.now() + seconds * 1000;
  do { const value = await fn(); if (value) return value; await delay(200); } while (Date.now() < end);
  throw Error(message);
}
exports.run = async () => {
  const base = path.dirname(__dirname), root = path.join(base, 'workspace');
  const report = { editor: vscode.version, trusted: vscode.workspace.isTrusted, phases: {} };
  const save = () => fs.writeFileSync(path.join(base, 'native-result.json'), JSON.stringify(report, null, 2));
  const start = Date.now(); const mark = name => { report.phases[name] = Date.now() - start; save(); };
  try {
    const ext = vscode.extensions.getExtension('ToanBui.cognis-mcp');
    assert.equal(path.dirname(ext.extensionPath).toLowerCase(), path.join(base, 'extensions').toLowerCase());
    report.extension = ext.packageJSON.version;
    const settings = vscode.workspace.getConfiguration('cognis');
    assert.equal(settings.get('mcpHost'), 'auto'); assert.ok(!settings.get('binaryPath'));
    const cfg = path.join(root, '.vscode', 'mcp.json');
    const reopen = process.env.NATIVE_REOPEN === '1'; report.reopen = reopen;
    if (!reopen) assert.ok(!fs.existsSync(cfg) && !fs.existsSync(path.join(root, '.cognis')));
    await ext.activate(); mark(reopen ? 'reopened' : 'startClicked');
    let startError;
    if (!reopen) void vscode.commands.executeCommand('cognis.startCognis').then(() => mark('startReturned'), e => { startError = e; });
    await until(() => {
      if (startError) throw startError;
      return fs.existsSync(cfg) && Object.keys(JSON.parse(fs.readFileSync(cfg, 'utf8')).servers ?? {}).length;
    }, 120, 'Start did not register a workspace server');
    const doc = JSON.parse(fs.readFileSync(cfg, 'utf8'));
    assert.ok(!doc.mcpServers); assert.equal(Object.keys(doc.servers).length, 1);
    mark('configOnDisk');
    const serverId = 'mcp.config.ws0.' + Object.keys(doc.servers)[0];
    const tools = () => vscode.lm.tools.filter(t => /symbol_lookup$/i.test(t.name));
    // The isolated host has exactly one configured workspace server. Ask the workbench
    // to start it as MCP: List Servers → Start would; never spawn the server ourselves.
    await until(async () => {
      if (tools().length) return true;
      await vscode.commands.executeCommand('workbench.mcp.startServer', serverId, { waitForLiveTools: true });
      return tools().length;
    }, 45, 'VS Code did not expose symbol_lookup via vscode.lm.tools');
    const [tool] = tools(); report.nativeTool = tool.name; mark('toolDiscovered');
    async function lookup() {
      const result = await vscode.lm.invokeTool(tool.name, { input: { name_or_id: 'calculate_shipping_fee' }, toolInvocationToken: undefined });
      return result.content.map(p => p.value).filter(v => typeof v === 'string').map(v => { try { return JSON.parse(v); } catch { return {}; } }).find(v => v.file_path === 'shipping.py');
    }
    const first = await until(lookup, 30, 'Native lookup did not return shipping.py');
    if (reopen) {
      assert.match(first.body_excerpt, /weight \* 23/); assert.ok(first.source_generation >= 2);
      report.persistedGeneration = first.source_generation; mark('firstHit'); report.passed = true; return;
    }
    assert.match(first.body_excerpt, /weight \* 7/); mark('firstHit');
    report.startToHitMs = report.phases.firstHit - report.phases.startClicked;
    const warm = [];
    for (let i = 0; i < 10; i++) { const t = performance.now(); assert.ok(await lookup()); warm.push(performance.now() - t); }
    report.warmLookupMs = warm;
    fs.writeFileSync(path.join(root, 'shipping.py'), 'def calculate_shipping_fee(weight):\n    return weight * 23\n');
    const changed = await until(async () => { const hit = await lookup(); return hit?.body_excerpt.includes('weight * 23') && hit.source_generation > first.source_generation && hit; }, 30, 'Saved edit not visible to native MCP tool');
    report.generations = [first.source_generation, changed.source_generation];
    const watcher = () => JSON.parse(fs.readFileSync(path.join(root, '.cognis', 'indexd-status.json'), 'utf8')).pid;
    const alive = pid => { try { process.kill(pid, 0); return true; } catch { return false; } };
    const old = watcher(); assert.ok(alive(old));
    void vscode.commands.executeCommand('cognis.pauseSync');
    await until(() => !alive(old), 12, 'Pause did not stop watcher');
    await delay(2200); // cover at least two background reconciliation ticks
    assert.ok(Object.keys(JSON.parse(fs.readFileSync(cfg, 'utf8')).servers).length);
    assert.equal((await lookup()).source_generation, changed.source_generation);
    void vscode.commands.executeCommand('cognis.resumeSync');
    await until(() => { try { const pid = watcher(); return pid !== old && alive(pid); } catch { return false; } }, 15, 'Resume did not restart watcher');
    report.pauseResume = true; report.passed = true;
  } catch (e) { report.error = String(e); throw e; } finally { save(); }
};
