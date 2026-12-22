// XT-03: kiểm brute force detection của realm webauthn-lab bằng tài khoản tổng hợp chỉ có mật khẩu.
// 5 lần sai (cách nhau > Quick login check 1000 ms) → lần 6 nhập ĐÚNG phải bị từ chối → chờ hết thời gian khóa
// → nhập đúng được Keycloak chấp nhận. Chỉ truy cập *.readiness.test. Mật khẩu đọc từ biến môi trường VA_PASSWORD.
'use strict';
const fs = require('fs');
const path = require('path');
const { chromium } = require('playwright-core');

const USER = 'lab-user-03';
const APP = 'https://app.readiness.test:9443';
const AUTH = 'https://auth.readiness.test:9443';
const GOOD = process.env.VA_PASSWORD;
if (!GOOD) { console.error('Thiếu VA_PASSWORD'); process.exit(2); }
const STAMP = new Date().toISOString().replace(/[-:]/g, '').replace(/\..+/, 'Z');
const OUT = path.join(__dirname, 'runs', `bruteforce-${STAMP}`);
fs.mkdirSync(OUT, { recursive: true });
const steps = [];
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

async function attempt(browser, label, password) {
  const ctx = await browser.newContext({ locale: 'en-US' });
  await ctx.route('**/*', (r) => (new URL(r.request().url()).hostname.endsWith('.readiness.test') ? r.continue() : r.abort()));
  const page = await ctx.newPage();
  const seen = {};
  page.on('response', (r) => {
    const u = r.url().replace(/\?.*/, '');
    if (u === `${APP}/auth/callback/`) seen.callback = r.status();
  });
  await page.goto(`${APP}/auth/login/`);
  await page.fill('#username', USER);
  await Promise.all([page.waitForLoadState('load'), page.click('#kc-login')]);
  await page.waitForLoadState('networkidle').catch(() => {});
  const pw = await page.waitForSelector('input[type=password]', { timeout: 10000 }).catch(() => null);
  if (!pw) {
    const text = (await page.textContent('body')).replace(/\s+/g, ' ').trim();
    await ctx.close();
    return { label, at_utc: new Date().toISOString(), password_form: false, page_text: text.slice(0, 160) };
  }
  await pw.fill(password);
  await Promise.all([page.waitForLoadState('load'), page.click('#kc-login')]);
  await page.waitForLoadState('networkidle').catch(() => {});
  await page.waitForTimeout(800);
  await page.screenshot({ path: path.join(OUT, `${label}.png`) }).catch(() => {});
  const url = page.url().replace(/\?.*/, '');
  const err = await page.$eval('#input-error, .kc-feedback-text, .pf-v5-c-alert__title, .alert-error', (e) => e.innerText.trim()).catch(() => '');
  await ctx.close();
  return { label, at_utc: new Date().toISOString(), password_form: true, final_url: url, keycloak_error: err,
           reached_app_callback: seen.callback || null };
}

(async () => {
  const browser = await chromium.launch({ channel: 'msedge', headless: true });
  const started = new Date().toISOString();
  try {
    for (let i = 1; i <= 5; i++) {
      const r = await attempt(browser, `B0${i}-wrong`, `wrong-password-${i}`);
      steps.push(r); console.log(JSON.stringify(r));
      await sleep(2500);
    }
    const locked = await attempt(browser, 'B06-correct-while-locked', GOOD);
    locked.expected = 'bị từ chối (tài khoản tạm khóa), không tới callback của app';
    locked.result = locked.password_form && !locked.reached_app_callback && locked.final_url.startsWith(AUTH) ? 'PASS' : 'FAIL';
    steps.push(locked); console.log(JSON.stringify(locked));
    console.log('Chờ 75 s cho hết thời gian khóa (wait increment 1 phút)...');
    await sleep(75000);
    const after = await attempt(browser, 'B07-correct-after-wait', GOOD);
    after.expected = 'Keycloak chấp nhận mật khẩu đúng và chuyển về callback của app (app trả 403 vì user chưa liên kết)';
    after.result = after.reached_app_callback ? 'PASS' : 'FAIL';
    steps.push(after); console.log(JSON.stringify(after));
  } finally {
    fs.writeFileSync(path.join(OUT, 'results.json'), JSON.stringify({ user: USER, started_utc: started,
      finished_utc: new Date().toISOString(), browser: `msedge ${browser.version()}`, steps }, null, 2), 'utf8');
    console.log('→', OUT);
    await browser.close();
  }
})();
