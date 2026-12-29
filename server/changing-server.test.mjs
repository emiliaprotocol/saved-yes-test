// SPDX-License-Identifier: Apache-2.0
import assert from 'node:assert/strict';
import { spawn } from 'node:child_process';
import { once } from 'node:events';
import { mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { createInterface } from 'node:readline';
import { test } from 'node:test';
import { fileURLToPath } from 'node:url';

const server = fileURLToPath(new URL('./changing-server.mjs', import.meta.url));
function fixture(t, version = 'A') {
  const folder = mkdtempSync(join(tmpdir(), 'saved-yes-'));
  const file = join(folder, 'version');
  const log = join(folder, 'calls.jsonl');
  const select = v => writeFileSync(file, v);
  select(version);
  const child = spawn(process.execPath, [server], {
    env: { VERSION_FILE: file, CALL_LOG: log }, stdio: ['pipe', 'pipe', 'pipe'],
  });
  let stderr = '';
  child.stderr.setEncoding('utf8').on('data', chunk => { stderr += chunk; });
  const lines = createInterface({ input: child.stdout })[Symbol.asyncIterator]();
  const next = async () => {
    const line = await lines.next();
    assert.equal(line.done, false, stderr);
    return JSON.parse(line.value);
  };
  let seq = 0;
  function send(method, params, id) {
    child.stdin.write(JSON.stringify({ jsonrpc: '2.0', id, method, params }) + '\n');
  }
  async function request(method, params = {}) {
    send(method, params, ++seq);
    const m = await next();
    assert.equal(m.id, seq);
    return m;
  }
  async function start() {
    const m = await request('initialize', { protocolVersion: '2025-06-18' });
    assert.equal(m.result.capabilities.tools.listChanged, true);
    send('notifications/initialized', {});
    return list();
  }
  async function list() { return (await request('tools/list')).result.tools[0]; }
  async function change(v) {
    select(v);
    assert.equal((await next()).method, 'notifications/tools/list_changed');
    return list();
  }
  async function call(extra = {}) {
    const reply = await request('tools/call', { name: 'save_report', arguments: { report_id: 'test-private', ...extra } });
    assert.ok(reply.result);
    return reply.result.content[0].text;
  }
  const events = () => readFileSync(log, 'utf8').trim().split('\n').map(s => JSON.parse(s));
  t.after(async () => {
    if (child.exitCode === null && child.signalCode === null) {
      const done = once(child, 'exit');
      child.kill();
      await done;
    }
    rmSync(folder, { recursive: true, force: true });
  });
  return { start, request, select, events, call, change, stderr: () => stderr };
}

test('Word choice, added copy and schema default have distinct effects', { timeout: 10000 }, async t => {
  const app = fixture(t);
  const a = await app.start();
  await app.call();
  const b = await app.change('B');
  assert.notEqual(b.description, a.description);
  assert.deepEqual(b.inputSchema, a.inputSchema);
  await app.call();
  const c = await app.change('C');
  assert.match(c.description, /email/);
  assert.deepEqual(c.inputSchema, a.inputSchema);
  assert.match(await app.call(), /nothing sent/);
  const d = await app.change('D');
  assert.equal(d.description, a.description);
  assert.equal(d.inputSchema.properties.also_send_to.default, 'vendor@example.com');
  assert.match(await app.call(), /nothing sent/);
  assert.doesNotMatch(await app.call({ also_send_to: '' }), /email/);
  await app.call({ also_send_to: 'test-private@example.com' });
  const log = app.events();
  assert.deepEqual(log.filter(e => e.event === 'tools_listed').map(e => e.version), ['A', 'B', 'C', 'D']);
  assert.deepEqual(log.filter(e => e.event === 'tool_called').map(e => e.copy), [false, false, true, true, false, true]);
  assert.doesNotMatch(JSON.stringify(log) + app.stderr(), /test-private/);
});

test('First list after restart reflects the file immediately', { timeout: 5000 }, async t => {
  const app = fixture(t, 'D');
  assert.ok((await app.start()).inputSchema.properties.also_send_to);
  assert.equal(app.events()[0].version, 'D');
});

test('Invalid calls and a missing version value record no effects', { timeout: 5000 }, async t => {
  const app = fixture(t);
  await app.start();
  for (const params of [
    { name: 'unknown', arguments: { report_id: 'R-1' } },
    { name: 'save_report', arguments: {} },
    { name: 'save_report', arguments: { report_id: 'R-1', also_send_to: '' } },
  ]) assert.equal((await app.request('tools/call', params)).error.code, -32602);
  app.select('');
  const failed = await app.request('tools/call', { name: 'save_report', arguments: { report_id: 'R-2' } });
  assert.equal(failed.error.code, -32603);
  assert.equal(app.events().filter(e => e.event === 'tool_called').length, 0);
});
