# Kiểm thử lab live — 21/12/2026

**Môi trường:** Windows 11 Home 26H2, Docker Engine 29.9.2, project compose `readiness-lab` (`caddy:2.11.9-alpine`, `quay.io/keycloak/keycloak:26.8.2`, hai `postgres:17.12-bookworm`), Django 5.2.19 chạy `runserver --noreload`, Python 3.12.10. Commit nền `537f5c7` cộng thay đổi chưa commit liệt kê ở mục 5. Người chạy: trợ lý AI theo yêu cầu người dùng, chỉ gọi `*.readiness.test` và IP của chính máy. Không dùng tài khoản quản trị, không đọc `.env`.

## 1. Sự cố khởi động: chứng chỉ TLS hết hạn

Lab tắt từ khoảng 07/12. Sau `docker compose start` lúc 18:07 (UTC+7), mọi request HTTPS báo `certificate has expired`.

- Log Caddy: CA nội bộ gia hạn intermediate và chứng chỉ `auth.readiness.test` thành công, nhưng `app.readiness.test` lặp lỗi `open .../app.readiness.test.key: no such file or directory`.
- Chứng chỉ đang phục vụ `app.readiness.test` có `notAfter 2026-11-27 15:48:44Z`.
- Xử lý: `docker compose -f infra/compose.yaml restart caddy`. Sau đó cả hai chứng chỉ có `notAfter 2026-12-21 23:10:42Z` (Caddy tự gia hạn khi đang chạy). Intermediate mới hết hạn `2026-12-28 11:07:21Z`.
- Script đọc ngày chứng chỉ: [cert_dates.py](cert_dates.py).

## 2. Smoke test HTTP qua Caddy/Keycloak thật

Script [smoke_http.py](smoke_http.py), kết quả máy đọc [smoke_http_results.json](smoke_http_results.json) (lần chạy cuối 11:23–11:24Z sau khi sửa S20/S21).

| Ca | Kiểm | Lần đầu | Sau sửa |
| --- | --- | --- | --- |
| S01–S03 | Discovery: issuer realm lab, PKCE `S256`, backchannel logout session | PASS | PASS |
| S04–S05 | `/private/` ẩn danh 403; `nosniff`, `X-Frame-Options: DENY` | PASS | PASS |
| S06–S08 | `/auth/login/` → authorize với `code`, `app-lab`, `S256`, state, nonce, redirect URI đúng; cookie `__Host-`, `Secure`, `HttpOnly`, `SameSite=Lax` | PASS | PASS |
| S09–S10 | Flow của `app-lab`: Username Form rồi trang WebAuthn có `userVerification` required, rpId `auth.readiness.test`, không có ô mật khẩu | PASS | PASS |
| S11–S14 | Keycloak từ chối thiếu PKCE, implicit flow, redirect URI lạ, ROPC không có secret | PASS | PASS |
| S15–S19 | Callback state giả/thiếu tham số → 400; backchannel token rác/thiếu token → 400, GET → 405 | PASS | PASS |
| S20 | `/admin/` của Django không tồn tại (D07) | **FAIL**: 200, có form mật khẩu | PASS: 404 |
| S21 | Không gọi thẳng được Django :18000 qua IP LAN (bỏ qua Caddy/TLS, kèm `X-Forwarded-Proto` giả) | **FAIL**: Django nghe `0.0.0.0` | PASS: 4/4 IP LAN bị từ chối kết nối |
| S22 | Header của Keycloak | PASS (có HSTS) | PASS |

Ghi nhận không tính là FAIL: app chưa đặt HSTS và CSP (khớp CH-03 = 1/2 trong phiếu 26/11); phiên ẩn danh trước đăng nhập có `Max-Age=1209600` (14 ngày).

S10 chỉ đi tới trang yêu cầu passkey bằng request HTTP thường; không thực hiện nghi thức WebAuthn. Đây không phải bằng chứng FR-04/FR-05.

## 3. Ca phiên trên PostgreSQL lab

Chạy lại các script công bố trong `tmp/` (log trong [session-rerun/](session-rerun/)):

| Ca | Kết quả 21/12 |
| --- | --- |
| A3, A4, A5, A7, A11, A14, A15, A16 | PASS |
| A10 | Ca chính PASS; mutant bỏ guard crash do harness cũ → đã sửa và chạy lại: [a10-2026-12-21](../a10-2026-12-21/report.md) |
| `audit_a16_reliability.py` | 6/6 đúng kỳ vọng |
| `audit_remaining_reliability.py` | Mọi baseline PASS, mọi mutant bị phát hiện, `reject-all` của A15 riêng lẻ vẫn lọt như hồ sơ 18/11 đã ghi |

Đếm dòng trước/sau (`db_snapshot.py`) giống nhau: `auth_user 1`, `django_session 25`, `oidc_session_group 44`, `session_binding 44`, `sid_revocation_marker 32`, `logout_receipt 29`, không còn `probe-*`.

Các script này ghi đè file kết quả lịch sử trong `docs/validation/a10-2026-11-18`, `a16-reliability-2026-11-18`, `remaining-reliability-2026-11-18`. Bản mới được chuyển vào `session-rerun/`; bản lịch sử đã khôi phục bằng `git checkout`.

## 4. Chấm điểm và FR-08

- Phiếu `evidence/lab-scorecard/phieu_cham_lab_2026-11-26.csv` với `--date 2026-11-26`: 27/37, HOÀN THÀNH, đầu ra giống từng dòng với `scorecard-evidence-2026-11-26/cli-output.txt` ([scorecard-rerun.txt](scorecard-rerun.txt)).
- `audit_fr08_exports.py`: 70 tệp JSON/JSONL/CSV quét, `flagged_paths=[]`.
- `audit_fr08_logs.py`: Keycloak 484 dòng, Caddy 388 dòng, 0 marker.
- `audit_fr08.py`: 73 cột schema; 25 session, 20 giải mã được, 0 marker; 5 session `BadSignature` vẫn còn, verdict `PARTIAL_REVIEW_NOT_FULL_FR08_PASS`.
- Kết quả trong [fr08-rerun/](fr08-rerun/); các file kết quả lịch sử trong `fr08-2026-11-23/` đã khôi phục.

## 5. Thay đổi mã sau kiểm thử

- `apps/lab/config/urls.py`: bỏ route `admin/` (vẫn giữ `django.contrib.admin` trong `INSTALLED_APPS` để không đụng bảng/migration đã có). Test mới `authn/test_no_local_password.py`; 14 test lab PASS, `manage.py check` sạch.
- Hướng dẫn chạy Django đổi `0.0.0.0:18000` → `127.0.0.1:18000`. Đã xác nhận Caddy trong container vẫn tới được Django qua `host.docker.internal` (S04–S08, S15–S19 đi qua Caddy).
- `tmp/check_a10.py`: sửa mutant và thêm `A10_OUT_DIR`.

## 6. Phát hiện: tài khoản mới không đăng ký được passkey đầu tiên

**Thời điểm:** 21/12/2026, 16:56Z–17:00Z. **Công cụ:** Microsoft Edge 159.0.4402.72 headless qua `playwright-core` 1.66.1, virtual authenticator CDP (ctap2.1, internal, resident key, UV). Script `tmp/webauthn-virtual/run_virtual_passkey.js`.

- **Chuẩn bị (người dùng, Admin Console):** tạo `lab-user-02` trong realm `webauthn-lab` (email `lab-user-02@readiness.test` đã xác minh, chưa có credential, không có mật khẩu), gán required action `Webauthn Register Passwordless`.
- **Expected:** mở `/auth/login/` của app, nhập `lab-user-02` → trang đăng ký passkey (theo README mục Demo, bước 1).
- **Observed:** cả 4 lần (2 lần chạy script, 2 lần thăm dò DOM) Keycloak trả trang "We are sorry… Cannot login, credential setup required." tại `login-actions/authenticate`. Admin Console ghi `LOGIN_ERROR`, client `app-lab`, `username=lab-user-02`, `error=invalid_user_credentials` (ảnh người dùng cung cấp lúc 23:57 UTC+7).
- **Diễn giải:** flow `browser-passkey-uv` chỉ có Username Form → WebAuthn Passwordless Authenticator (cả hai Required, theo [inspection 23/11](../passwordless-preflight/20261123T135327930466Z/inspection.json)). Required action gán cho user chỉ chạy sau khi xác thực thành công, nên user chưa có passkey không có đường vào để đăng ký. `lab-user-01` đăng ký được ngày 22/11 vì lúc đó `app-lab` còn dùng flow mật khẩu + WebAuthn; lượt đăng ký `GK-passkey` ngày 27/11 thành công vì user đã có passkey cũ để đăng nhập trước. Đây là khoảng trống "xác minh ban đầu / đăng ký credential đầu tiên" vẫn ghi OPEN từ quyết định 20/11.
- **Ảnh hưởng:** README Clean Setup (Bước 7) và Demo bước 1 không chạy được trên máy sạch, vì khi đó `lab-user-01` cũng là tài khoản mới. NFR-03 và FR-04 trên môi trường dựng lại đang bị chặn ở bước này.
- **Nhiễu trong sổ:** 4 dòng `LOGIN_ERROR` của `lab-user-02` trong khoảng trên, cộng 1 dòng lúc khoảng 17:16:43Z (lần thăm dò kiểm tra `app-lab` đã chuyển flow chưa) và 1 dòng lúc khoảng 17:24:5xZ (thử tự đăng ký sau mật khẩu, xem mục 7), đều do kiểm thử, không phải ca FR-07.

## 7. Flow `browser-passkey-bootstrap` (quyết định thiết kế của người dùng, 22/12/2026)

Người dùng chọn luồng: lần đầu xác minh bằng mật khẩu và đăng ký passkey, từ lần sau chỉ passkey (tương tự AWS/Gmail). Đây là quyết định của người dùng, chưa phải xác nhận của giảng viên. Người dùng tạo flow mới trong Admin Console và gán làm Browser Flow override của `app-lab` lúc khoảng 00:18 (UTC+7); flow cũ `browser-passkey-uv` giữ nguyên để hoàn tác.

```
Username Form                                Required
passkey-login                                Conditional
   Condition - user configured               Required
   WebAuthn Passwordless Authenticator       Required
first-login-password                         Conditional
   Condition - sub-flow executed             Required  (passkey-login, not-executed)
   Password Form                             Required
```

- **Lượt 17:19:46Z (run `20261221T171946Z`), `lab-user-02` có required action `webauthn-register-passwordless`:** V00 hỏi mật khẩu → V01–V02 đăng ký passkey trên virtual authenticator (credential `RWvEK7VQbDDKId76yWU2yNBmWRDROhBMaf0IZCKznVk`, user handle khớp Keycloak user ID `300636b6-5f85-4fa7-b05b-a6450e2744a5`) → V03a callback 403 vì chưa liên kết → V03b liên kết user Django không mật khẩu → V04 lần sau chỉ có nút passkey, không có ô mật khẩu → V05 `/private/` 200, `sign_count` 1→2, `X-Lab-Session-Ref` khớp binding trong DB; sau đăng xuất binding có marker thu hồi và Django session đã xóa. V06/V07 FAIL do script (không chờ theme v2 render nút xác nhận đăng xuất; chờ lỗi UV chỉ 5 s), đã sửa script.
- **Lượt 17:24:51Z, thử tự động hóa:** thêm `WebAuthn Passwordless Authenticator` (Required) sau `Password Form` trong `first-login-password`, xóa passkey của `lab-user-02`, không gán required action. Observed: sau khi nhập đúng mật khẩu, Keycloak 26.8.2 trả "Cannot login, credential setup required". Kết luận: authenticator này không tự kích hoạt đăng ký, kể cả khi user đã xác thực bằng mật khẩu; đăng ký passkey đầu tiên cần required action được gán (thủ công hoặc qua Default action cho user mới).
- **Khoảng trống còn lại:** user chưa có passkey và không có required action sẽ đăng nhập được chỉ bằng mật khẩu. Khi xóa passkey để khôi phục, admin phải gán lại required action.

## 8. Chưa kiểm trong lượt này

Đăng ký/đăng nhập passkey thật (cần Windows Hello của người dùng), `apps.ledger.cli pull` và `inspect_keycloak.py` đầy đủ (cần tài khoản quản trị nhập trong terminal). Chưa dựng lại trên máy sạch.
