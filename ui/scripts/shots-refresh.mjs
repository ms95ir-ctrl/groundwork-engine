// UI refresh screenshots (mock mode, synthetic data, no key, no model call).
// Usage (repo root has .venv): cd ui && npm run build && WIDTH=1440 SHOTS=idle,running,waiting,approved,sentback,finished PREFIX=u3- node scripts/shots-refresh.mjs
// Starts the real API (GW_MOCK=1, temp data) and scripts/serve.mjs; writes PNGs to docs/shots/ui-refresh/ (or OUT).
import { chromium } from 'playwright-core';
import { spawn } from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const UI = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const ROOT = path.resolve(UI, '..');
const OUT = path.resolve(ROOT, process.env.OUT || 'docs/shots/ui-refresh');
const WIDTH = Number(process.env.WIDTH || 1440), HEIGHT = WIDTH <= 640 ? 844 : 900;
const PREFIX = process.env.PREFIX || '';
const SHOTS = (process.env.SHOTS || 'idle,running,waiting,approved,sentback,finished').split(',');
const TOOL = process.env.TOOL || 'qs-office.monthly-valuation-check';
const PORT = Number(process.env.PORT || 4181), API = Number(process.env.API_PORT || 8021);
const T = (id) => `[data-testid="${id}"]`;
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
fs.mkdirSync(OUT, { recursive: true });
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'gw-shots-'));
const env = { ...process.env, GW_MOCK: '1', GW_MOCK_STEP_MS: process.env.GW_MOCK_STEP_MS || '900', GROUNDWORK_DATA: path.join(tmp, 'data') };
for (const k of ['OPENAI_API_KEY', 'ANTHROPIC_API_KEY', 'OPENROUTER_API_KEY', 'GW_LIVE']) delete env[k];
const api = spawn(path.join(ROOT, '.venv/bin/uvicorn'), ['api.app:app', '--host', '127.0.0.1', '--port', String(API)], { cwd: ROOT, env, stdio: 'ignore' });
const web = spawn('node', ['scripts/serve.mjs'], { cwd: UI, env: { ...process.env, PORT: String(PORT), API: `http://127.0.0.1:${API}` }, stdio: 'ignore' });
const stop = () => { for (const c of [web, api]) try { c.kill(); } catch {} };
process.on('exit', stop);
let ok = false;
for (let i = 0; i < 80 && !ok; i++) { try { ok = (await fetch(`http://127.0.0.1:${PORT}/api/tools`)).ok; } catch {} if (!ok) await sleep(300); }
if (!ok) { stop(); throw new Error('API did not start'); }
const U = `http://127.0.0.1:${PORT}`;
const b = await chromium.launch({ executablePath: process.env.CHROME || '/usr/bin/google-chrome', args: ['--no-sandbox'] });
const want = new Set(SHOTS);
const full = WIDTH > 640;
const shot = async (p, name) => { const f = path.join(OUT, `${PREFIX}${name}-${WIDTH}.png`); await p.screenshot({ path: f, fullPage: full || name !== 'waiting' }); console.log('shot', path.relative(ROOT, f)); };
const page = async () => b.newPage({ viewport: { width: WIDTH, height: HEIGHT } });
const waiting = (p) => p.locator('[data-testid=signoff-panel][data-state=waiting]').waitFor({ timeout: 60000 });
const pick = async (p, re) => { const opts = p.locator(T('signoff-option')); const n = await opts.count();
  for (let i = 0; i < n; i++) { const o = await opts.nth(i).getAttribute('data-option'); if (re.test(o || '')) return opts.nth(i).click(); } return opts.first().click(); };

if (want.has('idle')) { const p = await page(); await p.goto(U); await p.locator(T('tool-picker')).waitFor(); await sleep(600); await shot(p, 'idle'); await p.close(); }
if (['running', 'waiting', 'approved', 'finished'].some((s) => want.has(s))) {
  const p = await page(); await p.goto(`${U}/?tool=${TOOL}&run=1`);
  await p.locator('[data-testid=run-status][data-status=running]').waitFor({ timeout: 20000 });
  await p.locator(T('handover-item')).first().waitFor({ timeout: 20000 }).catch(() => {});
  await sleep(1500);
  if (want.has('running')) await shot(p, 'running');
  await waiting(p); await sleep(500);
  if (want.has('waiting')) await shot(p, 'waiting');
  await pick(p, /^(accept|approve)/i);
  await p.locator('[data-testid=run-status][data-status=finished],[data-testid=run-status][data-status=waiting]').first().waitFor({ timeout: 60000 });
  await sleep(700);
  if (want.has('approved')) await shot(p, 'approved');
  if (want.has('finished')) { await p.locator('[data-testid=run-status][data-status=finished]').waitFor({ timeout: 60000 }); await sleep(500); await shot(p, 'finished'); }
  await p.close();
}
if (want.has('sentback')) {
  const p = await page(); await p.goto(`${U}/?tool=${TOOL}&run=1`); await waiting(p);
  await pick(p, /back|reject/i);
  await p.locator('[data-testid=run-status]:not([data-status=waiting])').waitFor({ timeout: 60000 }); await sleep(900);
  await shot(p, 'sentback'); await p.close();
}
await b.close(); stop(); fs.rmSync(tmp, { recursive: true, force: true });
