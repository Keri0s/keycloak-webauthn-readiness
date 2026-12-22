"""Smoke test HTTP cho lab N15 (chỉ gọi host lab local *.readiness.test và 127.0.0.1).

Không dùng tài khoản quản trị, không đọc .env, không ghi file ngoài thư mục này.
Chạy: apps\\lab\\.venv\\Scripts\\python.exe tmp\\smoke-2026-12-21\\smoke_http.py
"""
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import requests

sys.stdout.reconfigure(encoding="utf-8")
ROOT = Path(__file__).resolve().parents[2]
CA = ROOT / "infra/.runtime/caddy-data/caddy/pki/authorities/local/root.crt"
AUTH = "https://auth.readiness.test:9443"
APP = "https://app.readiness.test:9443"
REALM = f"{AUTH}/realms/webauthn-lab"
CALLBACK = f"{APP}/auth/callback/"
results = []


def check(case, expected, ok, observed):
    results.append({"case": case, "expected": expected, "observed": observed, "result": "PASS" if ok else "FAIL"})
    print(f"[{'PASS' if ok else 'FAIL'}] {case}\n       expected: {expected}\n       observed: {observed}")


def s():
    sess = requests.Session()
    sess.verify = str(CA)
    return sess


started = datetime.now(timezone.utc).isoformat()

# 1. OIDC discovery
d = s().get(f"{REALM}/.well-known/openid-configuration", timeout=10).json()
check("S01 discovery issuer", REALM, d.get("issuer") == REALM, d.get("issuer"))
check("S02 PKCE S256 hỗ trợ", "S256 in code_challenge_methods_supported",
      "S256" in d.get("code_challenge_methods_supported", []), d.get("code_challenge_methods_supported"))
check("S03 backchannel logout hỗ trợ", "backchannel_logout_session_supported=true",
      d.get("backchannel_logout_session_supported") is True, d.get("backchannel_logout_session_supported"))

# 2. /private/ ẩn danh
r = s().get(f"{APP}/private/", allow_redirects=False, timeout=10)
check("S04 /private/ khi chưa đăng nhập bị từ chối", "403 (hoặc 302 về login)", r.status_code in (403, 302), r.status_code)
check("S05 header bảo mật app", "nosniff + X-Frame-Options DENY",
      r.headers.get("X-Content-Type-Options") == "nosniff" and r.headers.get("X-Frame-Options") == "DENY",
      {k: r.headers.get(k) for k in ("X-Content-Type-Options", "X-Frame-Options", "Strict-Transport-Security", "Content-Security-Policy", "Referrer-Policy")})

# 3. /auth/login/ → authorize với PKCE S256
browser = s()
r = browser.get(f"{APP}/auth/login/", allow_redirects=False, timeout=10)
loc = r.headers.get("Location", "")
q = {k: v[0] for k, v in parse_qs(urlparse(loc).query).items()}
check("S06 /auth/login/ chuyển tới authorize của realm lab", f"302 → {REALM}/protocol/openid-connect/auth",
      r.status_code == 302 and loc.startswith(f"{REALM}/protocol/openid-connect/auth"), f"{r.status_code} {loc[:90]}")
check("S07 tham số authorize", "response_type=code, client_id=app-lab, S256, state, nonce, redirect_uri đúng",
      q.get("response_type") == "code" and q.get("client_id") == "app-lab" and q.get("code_challenge_method") == "S256"
      and bool(q.get("code_challenge")) and bool(q.get("state")) and bool(q.get("nonce")) and q.get("redirect_uri") == CALLBACK,
      {k: (v if k not in ("state", "nonce", "code_challenge") else f"<{len(v)} ký tự>") for k, v in q.items()})
raw_cookies = r.raw.headers.getlist("Set-Cookie") if hasattr(r.raw.headers, "getlist") else [r.headers.get("Set-Cookie", "")]
cookie_flags = [re.sub(r"=[^;]+", "=<giá trị>", c, count=1) for c in raw_cookies]
sess_cookie = next((c for c in raw_cookies if c.startswith("__Host-")), "")
check("S08 cookie phiên app", "__Host- + Secure + HttpOnly + SameSite + Path=/",
      all(x in sess_cookie for x in ("Secure", "HttpOnly", "SameSite", "Path=/")), cookie_flags)

# 4. Trang Keycloak của flow app-lab: username trước, không có ô mật khẩu
r = browser.get(loc, timeout=10)
html = r.text
check("S09 bước 1 flow app-lab là Username Form, không có ô mật khẩu",
      "có input username, không có input password",
      r.status_code == 200 and 'name="username"' in html and 'type="password"' not in html,
      f"HTTP {r.status_code}; username={'name=\"username\"' in html}; password_input={'type=\"password\"' in html}")
m = re.search(r'action="([^"]+)"', html)
if m:
    action = m.group(1).replace("&amp;", "&")
    r2 = browser.post(action, data={"username": "lab-user-01"}, timeout=10)
    h2 = r2.text
    webauthn_page = "navigator.credentials" in h2 or "webauthn" in h2.lower()
    check("S10 sau username là WebAuthn Passwordless, không có ô mật khẩu",
          "trang WebAuthn (navigator.credentials / webauthn), không có input password",
          r2.status_code == 200 and webauthn_page and 'type="password"' not in h2,
          f"HTTP {r2.status_code}; webauthn={webauthn_page}; password_input={'type=\"password\"' in h2}; "
          f"userVerification={'required' if re.search(r'userVerification[^,]*required', h2) else 'không thấy chuỗi required'}; "
          f"rpId={'auth.readiness.test' in h2}")

# 5. Keycloak từ chối các biến thể không an toàn
base = {"client_id": "app-lab", "redirect_uri": CALLBACK, "scope": "openid", "state": "x", "nonce": "y"}
r = s().get(f"{REALM}/protocol/openid-connect/auth", params={**base, "response_type": "code"}, allow_redirects=False, timeout=10)
txt = (r.headers.get("Location", "") + r.text)
check("S11 authorize thiếu PKCE bị từ chối", "error (Missing parameter: code_challenge_method)",
      "code_challenge" in txt and ("error" in txt.lower()), f"HTTP {r.status_code}; {re.sub(r'state=[^&]+', 'state=…', r.headers.get('Location', ''))[:160] or 'trang lỗi'}")
r = s().get(f"{REALM}/protocol/openid-connect/auth", params={**base, "response_type": "token", "code_challenge": "a" * 43, "code_challenge_method": "S256"}, allow_redirects=False, timeout=10)
txt = (r.headers.get("Location", "") + r.text)
check("S12 implicit flow (response_type=token) bị từ chối", "unauthorized_client / not allowed",
      "unauthorized_client" in txt or "not allowed" in txt.lower() or "invalid" in txt.lower(), f"HTTP {r.status_code}; {r.headers.get('Location', '')[:160] or 'trang lỗi'}")
r = s().get(f"{REALM}/protocol/openid-connect/auth", params={**base, "response_type": "code", "redirect_uri": "https://evil.example/cb", "code_challenge": "a" * 43, "code_challenge_method": "S256"}, allow_redirects=False, timeout=10)
check("S13 redirect_uri lạ bị từ chối, không chuyển hướng ra ngoài", "HTTP 400, không có Location tới evil.example",
      r.status_code == 400 and "evil.example" not in r.headers.get("Location", ""), f"HTTP {r.status_code}; Location={r.headers.get('Location')}")
r = s().post(f"{REALM}/protocol/openid-connect/token", data={"grant_type": "password", "client_id": "app-lab", "username": "lab-user-01", "password": "x"}, timeout=10)
check("S14 ROPC với app-lab không có secret bị từ chối", "HTTP 401 invalid_client hoặc 400 unauthorized_client",
      r.status_code in (400, 401), f"HTTP {r.status_code}; {r.text[:120]}")

# 6. Callback giả mạo
r = s().get(f"{APP}/auth/callback/", params={"code": "fake", "state": "forged"}, allow_redirects=False, timeout=10)
check("S15 callback state giả mạo bị từ chối", "HTTP 400/403, không tạo phiên",
      r.status_code in (400, 403), r.status_code)
r = s().get(f"{APP}/auth/callback/", allow_redirects=False, timeout=10)
check("S16 callback thiếu tham số bị từ chối", "HTTP 400", r.status_code == 400, r.status_code)

# 7. Back-channel logout endpoint
r = s().post(f"{APP}/auth/backchannel-logout/", data={"logout_token": "not.a.jwt"}, timeout=10)
check("S17 backchannel token rác", "HTTP 400 (không phải 403 CSRF, không 500)", r.status_code == 400, r.status_code)
r = s().post(f"{APP}/auth/backchannel-logout/", data={}, timeout=10)
check("S18 backchannel thiếu logout_token", "HTTP 400", r.status_code == 400, r.status_code)
r = s().get(f"{APP}/auth/backchannel-logout/", timeout=10)
check("S19 backchannel GET", "HTTP 405", r.status_code == 405, r.status_code)

# 8. Bề mặt phụ: /admin/ và truy cập Django trực tiếp bỏ qua Caddy
r = s().get(f"{APP}/admin/login/", timeout=10)
check("S20 /admin/ của Django (đường mật khẩu nội bộ)", "không tồn tại (404) theo D07",
      r.status_code == 404, f"HTTP {r.status_code}; password_input={'type=\"password\"' in r.text}")
# Rủi ro là máy khác trong LAN gọi thẳng Django qua HTTP. Loopback luôn tới được nên
# thử qua các IPv4 không phải loopback của chính máy này (mô phỏng đường vào từ LAN).
import socket
lan_ips = sorted({ai[4][0] for ai in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET)
                  if not ai[4][0].startswith("127.")})
reachable = {}
for ip in lan_ips:
    try:
        r = requests.get(f"http://{ip}:18000/private/", headers={"Host": "app.readiness.test", "X-Forwarded-Proto": "https"},
                         allow_redirects=False, timeout=3)
        reachable[ip] = f"HTTP {r.status_code}"
    except requests.RequestException as exc:
        reachable[ip] = type(exc).__name__
check("S21 HTTP thẳng vào Django :18000 qua IP LAN (bỏ qua Caddy/TLS)", "mọi IP LAN đều bị từ chối kết nối",
      bool(lan_ips) and not any(v.startswith("HTTP") for v in reachable.values()), reachable or "không tìm thấy IP LAN để thử")

# 9. Keycloak headers
r = s().get(f"{REALM}/account", allow_redirects=False, timeout=10)
check("S22 header Keycloak", "có HSTS hoặc ghi nhận thiếu", "Strict-Transport-Security" in r.headers,
      {k: r.headers.get(k) for k in ("Strict-Transport-Security", "X-Frame-Options", "Content-Security-Policy")})

out = Path(__file__).with_name("smoke_http_results.json")
out.write_text(json.dumps({"started_utc": started, "finished_utc": datetime.now(timezone.utc).isoformat(),
                           "targets": [AUTH, APP, "http://127.0.0.1:18000"], "results": results}, ensure_ascii=False, indent=2), encoding="utf-8")
print(f"\nTổng: {sum(r['result'] == 'PASS' for r in results)}/{len(results)} PASS → {out}")
