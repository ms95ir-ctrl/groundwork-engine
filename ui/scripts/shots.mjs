// Screenshots of the whole flow, and a browser check of it, against the real engine in mock-LLM mode.
// Needs `npm run build` and the engine serving ui/dist, e.g. from the repo root:
//   GW_MOCK_STEP_MS=300 uv run uvicorn api.app:app --port 8031
// Env: UI_URL (default http://127.0.0.1:8031), CHROME (a Chrome/Chromium binary), WIDTHS (e.g. "1440,390").
// Desktop: drags an agent into the run box, answers one question, lets one run out its 30 s, signs off.
// Phone: taps instead of dragging. Exits 1 on a failed step or a console error. Synthetic data only.
import { chromium } from 'playwright-core';

const URL_ = process.env.UI_URL || 'http://127.0.0.1:8031';
const CHROME = process.env.CHROME || '/usr/bin/google-chrome';
const WIDTHS = (process.env.WIDTHS || '1440,390').split(',').map(Number);
const SIZE = { 1440: 900, 390: 844 };
const out = (n, w) => `docs/shots/${n}-${w}.png`;
const errors = [];
const log = (...a) => console.log(...a);

async function flow(browser, w) {
  const page = await browser.newPage({ viewport: { width: w, height: SIZE[w] || 900 } });
  page.on('console', (m) => m.type() === 'error' && errors.push(`${w}: ${m.text()}`));
  page.on('pageerror', (e) => errors.push(`${w}: ${e}`));
  const desk = w >= 1024;
  const t = (id) => page.getByTestId(id);
  await page.goto(URL_);
  await t('project-nordtor-stormwater').waitFor();
  await page.screenshot({ path: out('1-start', w), fullPage: !desk });

  if (desk) {
    await t('project-nordtor-stormwater').hover();
    await t('project-card-nordtor-stormwater').waitFor();
    await page.screenshot({ path: out('2-project-hover', w) });
  }
  await t('project-nordtor-stormwater').click();
  await t('prompt-delay-claim').click();
  await t('plan').click();
  await t('missing').waitFor();
  await page.screenshot({ path: out('3-plan-agents-missing', w), fullPage: !desk });

  if (desk) {
    await t('agent-planner').dragTo(t('run-box'));
    await page.locator('[data-testid=run-box] [data-testid=agent-planner]').waitFor();
    log(w, 'drag into the run box: ok');
  } else {
    await t('agent-planner').click();
  }
  await t('add-missing').click();
  await t('start').waitFor();
  await page.screenshot({ path: out('4-plan-ready', w), fullPage: !desk });

  await t('start').click();
  let answered = 0; let timedOut = 0; let shotQ = false;
  for (let i = 0; i < 12; i++) {
    const q = t('question'); const fin = t('final-signoff');
    await Promise.race([q.waitFor({ timeout: 120000 }), fin.waitFor({ timeout: 120000 })]);
    if (await fin.isVisible()) break;
    const qid = await q.getAttribute('data-question');
    if (!shotQ) {
      await page.waitForTimeout(1200);
      await page.screenshot({ path: out('5-question', w), fullPage: !desk });
      shotQ = true;
    }
    if (desk && timedOut === 0 && answered === 1) {
      // let this one run out: the team must take the recommended answer and carry on
      await page.locator(`[data-testid=question][data-question=${qid}]`).waitFor({ state: 'detached', timeout: 40000 });
      timedOut++;
      const txt = await t('display').innerText();
      if (!/No answer in 30 seconds/.test(txt)) throw new Error('timeout narration missing');
      log(w, `question ${qid} ran out; default taken and narrated`);
      await page.screenshot({ path: out('6-after-timeout', w) });
      continue;
    }
    const opts = page.locator(`[data-testid=question][data-question=${qid}] [data-testid=answer]`);
    const pick = answered === 0 ? opts.last() : opts.first();
    await pick.click();
    answered++;
    await page.locator(`[data-testid=question][data-question=${qid}]`).waitFor({ state: 'detached', timeout: 20000 });
  }
  await t('final-signoff').waitFor();
  log(w, `answered ${answered}, timed out ${timedOut}`);
  await page.screenshot({ path: out('7-final-signoff', w), fullPage: !desk });
  const org = await page.locator('[data-testid^=org-][data-state]').evaluateAll((els) => els.map((e) => `${e.dataset.testid}=${e.dataset.state}`));
  log(w, 'organigram at the end:', org.join(' '));
  await page.locator('[data-testid=final-option]').first().click();
  await t('finished').waitFor();
  await page.screenshot({ path: out('8-signed-off', w), fullPage: !desk });
  // a new request after the sign-off starts from the agents again
  await t('prompt-programme-check').click();
  await t('team').waitFor();
  if (await t('finished').count()) throw new Error('the finished run is still shown after a new request');
  await page.close();
}

const browser = await chromium.launch({ executablePath: CHROME, args: ['--no-sandbox'] });
let failed = false;
for (const w of WIDTHS) {
  try { await flow(browser, w); } catch (e) { failed = true; console.error(`${w}: ${e.message}`); }
}
await browser.close();
if (errors.length) { console.error('console errors:\n' + errors.join('\n')); failed = true; } else log('no console errors');
process.exit(failed ? 1 : 0);
