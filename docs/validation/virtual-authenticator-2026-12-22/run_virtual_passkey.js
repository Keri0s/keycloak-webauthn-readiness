// Kiểm thử FR-04/FR-05/FR-07 bằng Virtual Authenticator của Chromium (Edge) qua CDP.
// Chỉ truy cập *.readiness.test; mọi request khác bị chặn. Không ghi private key ra đĩa.
// Chạy: node run_virtual_passkey.js [--user lab-user-02] [--headed]
'use strict';
const fs = require('fs');
const path = require('path');
const { execFileSync } = require('child_process');
const { chromium } = require('playwright-core');

const args = process.argv.slice(2);
const USER = args.includes('--user') ? args[args.indexOf('--user') + 1] : 'lab-user-02';
const HEADED = args.includes('--headed');
const APP = 'https://app.readiness.test:9443';
const AUTH = 'https://auth.readiness.test:9443';
const STAMP = new Date().toISOString().replace(/[-:]/g, '').replace(/\..+/, 'Z');
const OUT = path.join(__dirname, 'runs', STAMP);
fs.mkdirSync(OUT, { recursive: true });

const steps = [];
const blocked = new Set();
function record(id, expected, ok, observed) {
  const row = { id, at_utc: new Date().toISOString(), expected, observed, result: ok ? 'PASS' : 'FAIL' };
  steps.push(row);
  console.log(`[${row.result}] ${id}\n       expected: ${expected}\n       observed: ${JSON.stringify(observed)}`);
}
const b64ToUrl = (s) => s.replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');

async function shot(page, name) {
  await page.screenshot({ path: path.join(OUT, `${name}.png`), fullPage: true }).catch(() => {});
}

async function submitUsername(page) {
  await page.waitForSelector('#username', { timeout: 15000 });
  await page.fill('#username', USER);
  await Promise.all([page.waitForLoadState('load'), page.click('#kc-login')]);
  // Theme keycloak.v2 dựng nội dung bằng JS; chờ mạng yên rồi mới tìm nút.
  await page.waitForLoadState('networkidle').catch(() => {});
  await page.waitForTimeout(800);
}

async function passkeyButton(page) {
  const candidates = ['#authenticateWebAuthnButton', '#registerWebAuthn',
    'button:has-text("Passkey")', 'input[type=submit][value*="Passkey" i]', 'button:has-text("Register")'];
  for (const sel of candidates) {
    const el = await page.$(sel);
    if (el && await el.isVisible()) return { sel, el };
  }
  return null;
}

async function credentials(cdp, authenticatorId) {
  const { credentials } = await cdp.send('WebAuthn.getCredentials', { authenticatorId });
  // Chỉ giữ trường công khai; privateKey không được đọc ra ngoài hàm này.
  return credentials.map((c) => ({
    credential_id_b64url: b64ToUrl(c.credentialId), rp_id: c.rpId,
    is_resident: c.isResidentCredential, sign_count: c.signCount,
    // Keycloak dùng user ID làm user handle khi đăng ký WebAuthn.
    user_handle: c.userHandle ? Buffer.from(c.userHandle, 'base64').toString('utf8') : null,
  }));
}

function linkDjangoUser(subject) {
  const root = path.resolve(__dirname, '..', '..', '..');
  const py = process.platform === 'win32'
    ? path.join(root, 'apps', 'lab', '.venv', 'Scripts', 'python.exe')
    : path.join(root, 'apps', 'lab', '.venv', 'bin', 'python');
  const linkScript = path.join(__dirname, 'link_user.py');
  const code = `exec(compile(open(${JSON.stringify(linkScript)}, encoding='utf-8').read(), 'link_user.py', 'exec'))`;
  return execFileSync(py, ['manage.py', 'shell', '-c', code], {
    cwd: path.join(root, 'apps', 'lab'), encoding: 'utf8',
    env: { ...process.env, PYTHONIOENCODING: 'utf-8', LINK_USERNAME: USER, LINK_SUBJECT: subject },
  }).split(/\r?\n/).filter((l) => l.startsWith('Linked:')).join(' ');
}

async function keycloakLogout(page, label) {
  // RP-initiated logout tại Keycloak khi app chưa có phiên (không có id_token_hint → trang xác nhận).
  const url = `${AUTH}/realms/webauthn-lab/protocol/openid-connect/logout?client_id=app-lab`
    + `&post_logout_redirect_uri=${encodeURIComponent(`${APP}/auth/logged-out/`)}`;
  await page.goto(url);
  const confirm = await page.waitForSelector('#kc-logout', { timeout: 15000 }).catch(() => null);
  if (confirm) {
    await shot(page, `${label}-keycloak-logout-confirm`);
    await Promise.all([page.waitForURL(`${APP}/auth/logged-out/**`, { timeout: 15000 }), confirm.click()]);
  }
  return { ok: page.url().startsWith(`${APP}/auth/logged-out/`), observed: { final_url: page.url(), confirm_clicked: !!confirm } };
}

async function clickAndWaitApp(page, el) {
  // Trả về status của callback và /private/ sau khi bấm nút passkey.
  const seen = {};
  const onResp = (r) => {
    const u = r.url().replace(/\?.*/, '');
    if (u === `${APP}/auth/callback/`) seen.callback = r.status();
    if (u === `${APP}/private/`) { seen.private = r.status(); seen.headers = r.headers(); }
  };
  page.on('response', onResp);
  await el.click({ noWaitAfter: true, timeout: 10000 });
  await page.waitForURL((u) => u.href.startsWith(APP), { timeout: 30000 }).catch(() => {});
  await page.waitForLoadState('domcontentloaded');
  await page.waitForTimeout(500);
  page.off('response', onResp);
  return seen;
}

async function privateStatus(page) {
  const resp = await page.goto(`${APP}/private/`);
  return resp.status();
}

async function appLogout(page, label) {
  const btn = await page.$('form[action$="/auth/logout/"] button');
  if (!btn) return { ok: false, observed: 'không thấy nút Đăng xuất' };
  await Promise.all([page.waitForLoadState('domcontentloaded'), btn.click()]);
  let confirmed = false;
  if (page.url().startsWith(AUTH)) {
    // Theme v2 render nút xác nhận bằng JS.
    const confirm = await page.waitForSelector('#kc-logout', { timeout: 15000 }).catch(() => null);
    if (confirm) {
      await shot(page, `${label}-keycloak-logout-confirm`);
      await Promise.all([page.waitForURL(`${APP}/auth/logged-out/**`, { timeout: 15000 }), confirm.click()]);
      confirmed = true;
    }
  }
  return { ok: page.url().startsWith(`${APP}/auth/logged-out/`), observed: { final_url: page.url(), keycloak_confirm_clicked: confirmed } };
}

(async () => {
  const browser = await chromium.launch({ channel: 'msedge', headless: !HEADED });
  const context = await browser.newContext({ locale: 'en-US' });
  await context.route('**/*', (route) => {
    const host = new URL(route.request().url()).hostname;
    if (host.endsWith('.readiness.test')) return route.continue();
    blocked.add(host);
    return route.abort();
  });
  const page = await context.newPage();
  page.on('dialog', (d) => d.accept(`VA-${STAMP}`)); // nhãn passkey khi Keycloak hỏi
  const cdp = await context.newCDPSession(page);
  await cdp.send('WebAuthn.enable', { enableUI: false });
  const { authenticatorId } = await cdp.send('WebAuthn.addVirtualAuthenticator', {
    options: { protocol: 'ctap2', ctap2Version: 'ctap2_1', transport: 'internal', hasResidentKey: true,
      hasUserVerification: true, isUserVerified: true, automaticPresenceSimulation: true },
  });
  const meta = { started_utc: new Date().toISOString(), user: USER, browser: `msedge ${browser.version()}`,
    playwright_core: require('playwright-core/package.json').version, headless: !HEADED,
    authenticator: 'Chromium CDP virtual authenticator: ctap2.1, internal, resident key, UV=true (simulated)' };

  try {
    if (args.includes('--fail-only')) {
      // Ca thất bại riêng: authenticator không chứa credential của user (thiết bị sai / không có passkey).
      meta.mode = 'fail-only: virtual authenticator rỗng, không có credential của user';
      await page.goto(`${APP}/auth/login/`);
      await submitUsername(page);
      const btn = await passkeyButton(page);
      record('F01 User đã có passkey: trang chỉ có nút passkey', 'có #authenticateWebAuthnButton, không có ô mật khẩu',
        !!btn && btn.sel === '#authenticateWebAuthnButton' && !(await page.$('input[type=password]')), { button: btn && btn.sel });
      if (!btn) throw new Error('Không thấy nút passkey');
      let reached = false;
      page.on('response', (r) => { if (r.url().startsWith(`${APP}/private/`) && r.status() === 200) reached = true; });
      const t0 = Date.now();
      await btn.el.click();
      const nav = await page.waitForNavigation({ timeout: 90000 }).then(() => true).catch(() => false);
      await page.waitForLoadState('networkidle').catch(() => {});
      await page.waitForTimeout(800);
      await shot(page, 'F02-after-failure');
      const body = (await page.textContent('body')).replace(/\s+/g, ' ').trim();
      const pwFallback = !!(await page.$('input[type=password]'));
      const url = page.url().replace(/\?.*/, '');
      const priv = await privateStatus(page);
      record('F02 Không có credential phù hợp → Keycloak báo lỗi passkey, không vào app, không lùi về mật khẩu',
        'chuyển trang lỗi trên auth.readiness.test, không có ô mật khẩu, /private/ 403',
        nav && url.startsWith(AUTH) && !pwFallback && !reached && priv === 403,
        { navigated: nav, seconds: Math.round((Date.now() - t0) / 1000), url, page_text: body.slice(0, 200), password_fallback: pwFallback, private_http: priv });
      return;
    }
    // ---- Pha 1: đăng ký passkey (FR-04 / IF-02)
    await page.goto(`${APP}/auth/login/`);
    await submitUsername(page);
    await shot(page, '01-after-username');
    // Lần đầu (chưa có passkey): Keycloak hỏi mật khẩu để xác minh ban đầu.
    const pw = await page.$('input[type=password]');
    record('V00 Lần đầu, user chưa có passkey: Keycloak hỏi mật khẩu (xác minh ban đầu)', 'có ô mật khẩu, không có nút đăng nhập passkey',
      !!pw && !(await page.$('#authenticateWebAuthnButton')), { url: page.url().replace(/\?.*/, ''), password_input: !!pw });
    if (pw) {
      if (!process.env.VA_PASSWORD) throw new Error('Thiếu biến môi trường VA_PASSWORD');
      await page.fill('input[type=password]', process.env.VA_PASSWORD);
      await Promise.all([page.waitForLoadState('load'), page.click('#kc-login')]);
      await page.waitForLoadState('networkidle').catch(() => {});
      await page.waitForTimeout(800);
      await shot(page, '01b-after-password');
    }
    const regBtn = await passkeyButton(page);
    const onRegister = page.url().includes('required-action') || (regBtn && regBtn.sel === '#registerWebAuthn');
    record('V01 Keycloak yêu cầu đăng ký passkey cho tài khoản chưa có credential',
      'trang required action webauthn-register-passwordless có nút đăng ký', !!(onRegister && regBtn),
      { url: page.url().replace(/\?.*/, ''), button: regBtn && regBtn.sel });
    if (!onRegister || !regBtn) throw new Error('Không ở trang đăng ký passkey (user chưa tạo hoặc chưa gán required action?)');
    const s1 = await clickAndWaitApp(page, regBtn.el);
    await shot(page, '02-app-after-registration');
    const creds1 = await credentials(cdp, authenticatorId);
    meta.registration = { credential_id_b64url: creds1[0] && creds1[0].credential_id_b64url, keycloak_user_id: creds1[0] && creds1[0].user_handle };
    record('V02 Keycloak tạo passkey trên virtual authenticator', '1 credential resident, rpId auth.readiness.test, có user handle',
      creds1.length === 1 && creds1[0].rp_id === 'auth.readiness.test' && /^[0-9a-f-]{36}$/.test(creds1[0].user_handle || ''),
      { credentials: creds1, callback_http: s1.callback, private_http: s1.private });

    if (s1.private === 200) {
      // User đã được liên kết từ trước: đăng xuất qua app.
      const lo = await appLogout(page, '03');
      record('V03 Đăng xuất sau đăng ký', 'logged-out', lo.ok, lo.observed);
    } else {
      // Chưa liên kết: app phải từ chối (403), rồi liên kết theo user handle và kết thúc SSO ở Keycloak.
      record('V03a App từ chối danh tính chưa liên kết', 'callback 403, không có /private/ 200',
        s1.callback === 403 && s1.private !== 200, { callback_http: s1.callback, private_http: s1.private || null });
      const linked = linkDjangoUser(creds1[0].user_handle);
      record('V03b Liên kết user Django không mật khẩu với Keycloak user ID', 'Linked ... usable_password= False',
        /usable_password= False/.test(linked), linked);
      const lo = await keycloakLogout(page, '03');
      record('V03c Kết thúc phiên SSO Keycloak trước khi thử đăng nhập passkey', 'về /auth/logged-out/', lo.ok, lo.observed);
    }

    // ---- Pha 2: đăng nhập mới bằng passkey vừa tạo (FR-05 / IF-03)
    await page.goto(`${APP}/auth/login/`);
    await submitUsername(page);
    await shot(page, '04-passkey-prompt');
    const loginBtn = await passkeyButton(page);
    record('V04 Sau đăng xuất, Keycloak đòi passkey (không tái dùng SSO, không có ô mật khẩu)',
      'trang WebAuthn Passwordless có nút Sign in with Passkey, không có input password',
      !!loginBtn && loginBtn.sel !== '#registerWebAuthn' && !(await page.$('input[type=password]')),
      { url: page.url().replace(/\?.*/, ''), button: loginBtn && loginBtn.sel });
    if (!loginBtn) throw new Error('Không thấy nút đăng nhập passkey');
    meta.login_clicked_utc = new Date().toISOString();
    const s2 = await clickAndWaitApp(page, loginBtn.el);
    await shot(page, '05-private-after-login');
    const h = s2.headers || {};
    const creds2 = await credentials(cdp, authenticatorId);
    meta.login_evidence = { x_lab_session_ref: h['x-lab-session-ref'], x_lab_subject_ref: h['x-lab-subject-ref'],
      x_lab_binding_created: h['x-lab-binding-created'], credential_id_b64url: creds2[0] && creds2[0].credential_id_b64url };
    record('V05 Đăng nhập bằng đúng credential vừa đăng ký vào /private/', 'HTTP 200, chào đúng user, cùng credential ID, sign_count tăng, có X-Lab-Session-Ref',
      s2.private === 200 && (await page.textContent('body')).includes(USER) && creds2.length === 1
        && creds2[0].credential_id_b64url === creds1[0].credential_id_b64url && creds2[0].sign_count > creds1[0].sign_count
        && !!h['x-lab-session-ref'],
      { callback_http: s2.callback, private_http: s2.private, sign_count: [creds1[0].sign_count, creds2[0].sign_count], ...meta.login_evidence });

    const lo2 = await appLogout(page, '06');
    const after2 = await privateStatus(page);
    record('V06 Đăng xuất qua app: về /auth/logged-out/, /private/ bị từ chối', 'logged-out + /private/ 403',
      lo2.ok && after2 === 403, { ...lo2.observed, private_http: after2 });

    // ---- Pha 3: thất bại xác minh người dùng (FR-07)
    await cdp.send('WebAuthn.setUserVerified', { authenticatorId, isUserVerified: false });
    await page.goto(`${APP}/auth/login/`);
    await submitUsername(page);
    const failBtn = await passkeyButton(page);
    if (!failBtn) throw new Error('Không thấy nút passkey ở pha thất bại');
    let reachedApp = false;
    page.on('response', (r) => { if (r.url().startsWith(`${APP}/private/`) && r.status() === 200) reachedApp = true; });
    const failClicked = Date.now();
    await failBtn.el.click({ noWaitAfter: true, timeout: 10000 });
    // UV=false làm virtual authenticator treo yêu cầu (quan sát 21/12). Gỡ authenticator sau 3 s,
    // mô phỏng thiết bị bị rút giữa chừng để trình duyệt trả NotAllowedError về trang Keycloak.
    if (args.includes('--abort-authenticator')) {
      await page.waitForTimeout(3000);
      await cdp.send('WebAuthn.removeVirtualAuthenticator', { authenticatorId }).catch(() => {});
      meta.uv_failure_method = 'UV=false, sau đó gỡ virtual authenticator khi yêu cầu đang chờ';
    }
    // UV=false: trình duyệt có thể chờ hết timeout của policy (60 s) rồi mới báo NotAllowedError
    // và Keycloak mới nhận form lỗi. Chờ tối đa 90 s cho lần chuyển trang đó.
    const navigated = await page.waitForNavigation({ timeout: 90000 }).then(() => true).catch(() => false);
    await page.waitForLoadState('networkidle').catch(() => {});
    await page.waitForTimeout(800);
    meta.uv_failure = { navigated_after_click: navigated, seconds_to_result: Math.round((Date.now() - failClicked) / 1000) };
    await shot(page, '07-after-uv-failure');
    const body = (await page.textContent('body')).replace(/\s+/g, ' ').trim();
    const errorShown = page.url().startsWith(AUTH) && /error|failed|not allowed|lỗi/i.test(body);
    const fallbackPassword = !!(await page.$('input[type=password]'));
    const failUrl = page.url().replace(/\?.*/, '');
    const after3 = await privateStatus(page);
    record('V07 Authenticator không xác minh được người dùng (UV=false) → đăng nhập thất bại, không vào app, không lùi về mật khẩu',
      'Keycloak hiện lỗi passkey, không có ô mật khẩu dự phòng, không có /private/ 200, sau đó /private/ 403',
      errorShown && !fallbackPassword && !reachedApp && after3 === 403,
      { url_before_private_check: failUrl, page_text: body.slice(0, 200), password_fallback: fallbackPassword,
        private_http: after3, ...meta.uv_failure });
    await cdp.send('WebAuthn.setUserVerified', { authenticatorId, isUserVerified: true }).catch(() => {});
  } catch (err) {
    record('V99 Lỗi kịch bản', 'không có ngoại lệ', false, String(err && err.message || err));
    await shot(page, '99-error');
  } finally {
    await cdp.send('WebAuthn.removeVirtualAuthenticator', { authenticatorId }).catch(() => {});
    meta.finished_utc = new Date().toISOString();
    meta.blocked_non_lab_hosts = [...blocked].sort();
    meta.note = 'Private key chỉ tồn tại trong bộ nhớ virtual authenticator và bị hủy khi removeVirtualAuthenticator; không ghi ra đĩa.';
    fs.writeFileSync(path.join(OUT, 'results.json'), JSON.stringify({ ...meta, steps }, null, 2), 'utf8');
    console.log(`\nTổng: ${steps.filter((s) => s.result === 'PASS').length}/${steps.length} PASS → ${OUT}`);
    await browser.close();
  }
})();
