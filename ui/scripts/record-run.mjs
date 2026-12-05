// Records one full run of the real UI against the real API in mock mode (no key, no model calls) and
// turns it into docs/media/run-mock.gif (embedded in the root README) and docs/media/run-mock.mp4.
// Usage (repo root, needs uv, node, ffmpeg and Chrome): cd ui && npm run build && node scripts/record-run.mjs
// Flow: type a plain request -> Coordinator pick and reason -> Confirm -> handover -> steps -> finding -> sign-off -> finished.
// Fallback if video recording fails: RECORDER=frames builds the GIF from screenshots (>= 8 frames).
import { chromium } from 'playwright-core';
import { spawn, execFileSync } from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const UI = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const ROOT = path.resolve(UI, '..');
const OUT = path.join(ROOT, 'docs/media');
const PORT = Number(process.env.PORT || 4175), API = Number(process.env.API_PORT || 8015);
const REQUEST = process.env.REQUEST || "Check this month's valuation against the measured quantities";
const MODE = process.env.RECORDER || 'video';
const WIDTH = Number(process.env.GIF_WIDTH || 1000), FPS = Number(process.env.GIF_FPS || 8);
const T = (id) => `[data-testid="${id}"]`;
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
fs.mkdirSync(OUT, { recursive: true });
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'gw-rec-'));

const env = { ...process.env, GW_MOCK: '1', GW_MOCK_STEP_MS: process.env.GW_MOCK_STEP_MS || '650', GROUNDWORK_DATA: path.join(tmp, 'data') };
for (const k of ['OPENAI_API_KEY', 'ANTHROPIC_API_KEY', 'OPENROUTER_API_KEY', 'GW_LIVE']) delete env[k];
const api = spawn('uv', ['run', 'uvicorn', 'api.app:app', '--port', String(API)], { cwd: ROOT, env, stdio: 'ignore' });
const web = spawn('node', ['scripts/serve.mjs'], { cwd: UI, env: { ...process.env, PORT: String(PORT), API: `http://127.0.0.1:${API}` }, stdio: 'ignore' });
const stop = () => { for (const c of [web, api]) try { c.kill(); } catch {} };
process.on('exit', stop);

let ok = false;
for (let i = 0; i < 60 && !ok; i++) { try { ok = (await fetch(`http://127.0.0.1:${PORT}/api/tools`)).ok; } catch { await sleep(500); } }
if (!ok) { stop(); throw new Error('API did not start'); }

const browser = await chromium.launch({ executablePath: process.env.CHROME || '/usr/bin/google-chrome', args: ['--no-sandbox'] });
const ctxOpts = { viewport: { width: 1440, height: 900 } };
if (MODE === 'video') ctxOpts.recordVideo = { dir: tmp, size: { width: 1440, height: 900 } };
const ctx = await browser.newContext(ctxOpts);
const page = await ctx.newPage();
const frames = []; let n = 0;
const snap = async () => { if (MODE === 'frames') { const f = path.join(tmp, `f${String(n++).padStart(3, '0')}.png`); await page.screenshot({ path: f }); frames.push(f); } };
const hold = async (ms) => { if (MODE === 'frames') { for (let i = 0; i < Math.max(1, Math.round(ms / 700)); i++) { await snap(); await sleep(250); } } else await sleep(ms); };
const errs = []; page.on('console', (m) => m.type() === 'error' && errs.push(m.text()));

let t0 = Date.now();
await page.goto(`http://127.0.0.1:${PORT}/`);
await page.locator(T('request-input')).waitFor();
await hold(900);
const t1 = Date.now();                                   // video time at which the story starts (trim what precedes)
await page.locator(T('request-input')).click();
if (MODE === 'frames') { await page.locator(T('request-input')).fill(REQUEST); await snap(); }
else await page.locator(T('request-input')).pressSequentially(REQUEST, { delay: 35 });
await hold(500);
await page.click(T('request-submit'));
await page.locator(T('route-reason')).waitFor();
await hold(3200);                                        // the pick and its reason stay readable
await page.click(T('route-confirm'));
await page.locator(T('handover-item')).first().waitFor({ timeout: 15000 });
await hold(2600);                                        // department handover
await page.locator(T('finding-f1')).waitFor({ timeout: 60000 }).catch(() => {});
await hold(1800);                                        // a finding appears
await page.locator('[data-testid=signoff-panel][data-state=waiting]').waitFor({ timeout: 60000 });
await page.locator(T('signoff-panel')).scrollIntoViewIfNeeded().catch(() => {});
await hold(2500);                                        // sign-off panel with its buttons
await page.locator(T('signoff-option')).first().click();
await page.locator('[data-testid=run-status][data-status=finished]').waitFor({ timeout: 60000 });
await hold(2200);                                        // finished
if (MODE === 'video') await hold(4500);                  // Playwright's video runs a few seconds behind the page; let it catch up so the end is not cut off
const finalErrs = errs.slice();
await page.close(); await ctx.close(); await browser.close(); stop();
if (finalErrs.length) console.log('console errors:', finalErrs);

const gif = path.join(OUT, 'run-mock.gif'), mp4 = path.join(OUT, 'run-mock.mp4'), pal = path.join(tmp, 'pal.png');
const ff = (...a) => execFileSync('ffmpeg', ['-y', '-loglevel', 'error', ...a]);
const vf = `fps=${FPS},scale=${WIDTH}:-1:flags=lanczos`;
if (MODE === 'video') {
  const webm = fs.readdirSync(tmp).find((f) => f.endsWith('.webm'));
  if (!webm) throw new Error('no video was recorded');
  if (process.env.KEEP_WEBM) fs.copyFileSync(path.join(tmp, webm), process.env.KEEP_WEBM);
  const src = path.join(tmp, webm), ss = Math.max(0, (t1 - t0) / 1000 - 0.3).toFixed(2);  // trim the page load only; the video ends when the context closes (after the final hold)
  ff('-ss', ss, '-i', src, '-vf', 'scale=1280:-2,fps=25', '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '28', '-preset', 'slow', '-movflags', '+faststart', '-an', mp4);
  ff('-ss', ss, '-i', src, '-vf', `${vf},palettegen=max_colors=96:stats_mode=diff`, pal);
  ff('-ss', ss, '-i', src, '-i', pal, '-lavfi', `${vf}[x];[x][1:v]paletteuse=dither=bayer:bayer_scale=4:diff_mode=rectangle`, '-loop', '0', gif);
} else {
  const list = path.join(tmp, 'frames.txt');
  fs.writeFileSync(list, frames.map((f) => `file '${f}'\nduration 0.8`).join('\n'));
  ff('-f', 'concat', '-safe', '0', '-i', list, '-vf', `${vf},palettegen=max_colors=96`, pal);
  ff('-f', 'concat', '-safe', '0', '-i', list, '-i', pal, '-lavfi', `${vf}[x];[x][1:v]paletteuse=dither=bayer:bayer_scale=4`, '-loop', '0', gif);
  ff('-f', 'concat', '-safe', '0', '-i', list, '-vf', 'scale=1280:-2,format=yuv420p', '-c:v', 'libx264', '-crf', '28', '-movflags', '+faststart', mp4);
}
const probe = (f, s) => execFileSync('ffprobe', ['-v', 'error', '-select_streams', 'v:0', '-count_frames', '-show_entries', `stream=${s}`, '-of', 'default=nw=1:nk=1', f]).toString().trim();
const dur = execFileSync('ffprobe', ['-v', 'error', '-show_entries', 'format=duration', '-of', 'default=nw=1:nk=1', gif]).toString().trim();
if (process.env.KEEP_WEBM) console.log('wall ms to final hold:', Date.now() - t0, 't1-t0 ms:', t1 - t0);
console.log(`recorder: ${MODE === 'video' ? 'Playwright recordVideo' : 'Playwright screenshots (fallback)'} | gif ${(fs.statSync(gif).size / 1e6).toFixed(2)} MB, ${Number(dur).toFixed(1)} s, ${probe(gif, 'nb_read_frames')} frames | mp4 ${(fs.statSync(mp4).size / 1e6).toFixed(2)} MB`);
fs.rmSync(tmp, { recursive: true, force: true });
