// Real extension-host command -> matching document-change event, not key-to-pixel latency.
const fs = require('node:fs');
const path = require('node:path');
const { performance } = require('node:perf_hooks');
const vscode = require('vscode');
const pause = ms => new Promise(resolve => setTimeout(resolve, ms));
exports.run = async function () {
  const dir = process.env.COGNIS_BENCH_CONTROL;
  const at = name => path.join(dir, name);
  if (!dir || !fs.existsSync(at('bench-control'))) throw Error('Missing private control directory');
  await vscode.extensions.getExtension('ToanBui.cognis-mcp').activate();
  const doc = await vscode.workspace.openTextDocument({ language: 'python', content: '# ' });
  await vscode.window.showTextDocument(doc);
  await vscode.commands.executeCommand('cursorEnd');
  fs.writeFileSync(at('editor-pid'), String(process.pid));
  const values = { baseline: [], load: [] };
  let accept;
  const sub = vscode.workspace.onDidChangeTextDocument(ev => {
    if (accept && ev.document === doc && ev.contentChanges.some(c => c.text === 'x')) accept(performance.now());
  });
  async function type() {
    let timer;
    const event = new Promise((ok, fail) => {
      accept = ok;
      timer = setTimeout(() => fail(Error('type did not produce document change')), 3000);
    });
    const t = performance.now();
    try {
      const [, changed] = await Promise.all([vscode.commands.executeCommand('default:type', { text: 'x' }), event]);
      return changed - t;
    } finally { accept = undefined; clearTimeout(timer); }
  }
  try {
    for (let i = 0; i < 30; i++) { const ms = await type(); if (i >= 5) values.baseline.push(ms); await pause(45); }
    fs.writeFileSync(at('editor-ready'), 'ok');
    const deadline = Date.now() + 120000;
    while (!fs.existsSync(at('load'))) { if (Date.now() > deadline) throw Error('load did not start'); await pause(20); }
    while (!fs.existsSync(at('done'))) {
      if (Date.now() > deadline) throw Error('load did not finish');
      values.load.push(await type()); await pause(45);
    }
    fs.writeFileSync(at('typing.json'), JSON.stringify({ vscode: vscode.version, ...values }));
    while (!fs.existsSync(at('exit-editor'))) { if (Date.now() > deadline) throw Error('idle phase did not finish'); await pause(100); }
  } finally { sub.dispose(); }
};
