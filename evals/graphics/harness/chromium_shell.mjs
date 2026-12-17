// The browser-harness shell: drives a Chromium-family browser over its debugging protocol, with no dependency
// beyond Node 22 (built-in fetch and WebSocket). It does what the page cannot do for itself: screenshots of what
// is on screen, including page elements over the canvas, and real pointer input.
//   node chromium_shell.mjs BROWSER_BINARY PROFILE_DIR SERVER_URL PAGE_URL WIDTH HEIGHT SCALE
import { spawn } from 'node:child_process';

const [binary, profile, server, page, width, height, scale] = process.argv.slice(2);
const browser = spawn(binary, ['--headless=new', '--remote-debugging-port=0', `--user-data-dir=${profile}`, '--no-first-run',
  '--no-default-browser-check', '--disable-extensions', '--use-mock-keychain', '--password-store=basic', '--disable-background-networking',
  '--disable-component-update', '--disable-sync', '--hide-scrollbars', `--window-size=${width},${height}`, 'about:blank'], { stdio: ['ignore', 'ignore', 'pipe'] });
for (const signal of ['SIGTERM', 'SIGINT', 'exit']) process.on(signal, () => { browser.kill(); if (signal !== 'exit') process.exit(1); });   // never leave the browser behind
const port = await new Promise((resolve, reject) => {
  let text = '';
  browser.stderr.on('data', (d) => { text += d; const m = text.match(/DevTools listening on ws:\/\/127\.0\.0\.1:(\d+)\//); if (m) resolve(m[1]); });
  browser.on('exit', (code) => reject(new Error(`the browser exited (${code}): ${text.slice(-400)}`)));
  setTimeout(() => reject(new Error('the browser did not open its debugging port')), 20000);
});
const targets = await (await fetch(`http://127.0.0.1:${port}/json`)).json();
const socket = new WebSocket(targets.find((t) => t.type === 'page').webSocketDebuggerUrl);
await new Promise((resolve) => socket.addEventListener('open', resolve));
let serial = 0;
const waiting = new Map();
socket.addEventListener('message', (m) => { const r = JSON.parse(m.data); if (waiting.has(r.id)) { waiting.get(r.id)(r); waiting.delete(r.id); } });
const send = (method, params = {}) => new Promise((resolve, reject) => {
  const id = ++serial;
  waiting.set(id, (r) => (r.error ? reject(new Error(`${method}: ${r.error.message}`)) : resolve(r.result)));
  socket.send(JSON.stringify({ id, method, params }));
});
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

await send('Emulation.setDeviceMetricsOverride', { width: Number(width), height: Number(height), deviceScaleFactor: Number(scale), mobile: false });
const version = await send('Browser.getVersion');
await fetch(`${server}/evidence?name=shell.json`, { method: 'POST', body: JSON.stringify({ evidence: 'browser-harness', runtime: { name: 'Chromium (headless, debugging protocol)', version: version.product }, input: 'Input.dispatchMouseEvent' }) });
await send('Page.navigate', { url: page });

const mouse = (type, [x, y], buttons) => send('Input.dispatchMouseEvent', { type, x, y, button: 'left', buttons, clickCount: 1 });
for (;;) {
  const request = await (await fetch(`${server}/shell/next`)).json();
  if (request.op === 'wait') continue;
  if (request.op === 'quit') break;
  let body = '{}';
  if (request.op === 'capture') {
    const shot = await send('Page.captureScreenshot', { format: 'png', fromSurface: true });
    body = Buffer.from(shot.data, 'base64');
  } else if (request.op === 'drag') {
    const { from, to, steps, ms } = request;
    await mouse('mousePressed', from, 1);
    for (let i = 1; i <= steps; i++) {
      await mouse('mouseMoved', [from[0] + (to[0] - from[0]) * i / steps, from[1] + (to[1] - from[1]) * i / steps], 1);
      await sleep(ms / steps);
    }
    await mouse('mouseReleased', to, 0);
  } else if (request.op === 'mark') {
    console.log(`MARK ${request.label}`);
  }
  await fetch(`${server}/shell/result?id=${request.id}`, { method: 'POST', body });
}
socket.close();
browser.kill();
