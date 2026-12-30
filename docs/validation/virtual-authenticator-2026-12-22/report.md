# Kiểm thử passkey bằng Virtual Authenticator — 22/12/2026 (UTC+7)

**Loại authenticator:** Chromium CDP virtual authenticator (ctap2.1, transport `internal`, resident key, UV mô phỏng). Đây là bộ xác thực giả lập do HD-TTTN-N15 mục 4 cho phép trong lab; không có TPM, Windows Hello hay PIN thật. Không thay thế bằng chứng Windows Hello ngày 23/11 và 27/11.

**Môi trường:** Windows 11 Home 26H2; Microsoft Edge 159.0.4402.72 headless qua `playwright-core` 1.66.1 (Node 26.15.0); Keycloak 26.8.2, Caddy 2.11.9, PostgreSQL 17.12 (compose `readiness-lab`); Django 5.2.19 trên `127.0.0.1:18000`. Script chặn mọi request không thuộc `*.readiness.test` (`blocked_non_lab_hosts` rỗng ở mọi lượt). SHA-256 `run_virtual_passkey.js` cuối: `13291f7d81be2f87024faf62069b25fdda635c8615cf456b1a3fe9bfe2d73921`.

**Tài khoản:** `lab-user-02` (tổng hợp, realm `webauthn-lab`, Keycloak user ID `300636b6-5f85-4fa7-b05b-a6450e2744a5`), do người dùng tạo trong Admin Console. Mật khẩu tổng hợp chỉ truyền qua biến môi trường của tiến trình, không có trong tệp nào của thư mục này.

**Cấu hình đang kiểm:** flow `browser-passkey-bootstrap` gán làm Browser Flow override của `app-lab` (quyết định thiết kế của người dùng ngày 22/12, chưa phải xác nhận của giảng viên). Required action `Webauthn Register Passwordless` bật Default action. Cấu trúc flow và các lượt thử trung gian: [live-smoke-2026-12-21/report.md mục 6–7](../live-smoke-2026-12-21/report.md).

```
Username Form                                Required
passkey-login                                Conditional
   Condition - user configured               Required
   WebAuthn Passwordless Authenticator       Required
first-login-password                         Conditional
   Condition - sub-flow executed             Required  (passkey-login, not-executed)
   Password Form                             Required
```

## Lượt chính `runs/20261221T172813Z` (17:28:14Z → 17:29:55Z)

Điều kiện trước: `lab-user-02` có mật khẩu, không có passkey (đã xóa passkey của lượt trước, mô phỏng khôi phục), admin gán lại required action; user Django `lab-user-02` không có mật khẩu đã liên kết từ lượt 17:19.

| Ca | Mã SRS | Expected | Observed | KQ |
| --- | --- | --- | --- | --- |
| V00 | — | Lần đầu: hỏi mật khẩu, không có nút passkey | Có ô mật khẩu | PASS |
| V01 | FR-04, IF-02 | Sau mật khẩu: trang đăng ký passkey | `login-actions/required-action`, nút `#registerWebAuthn` | PASS |
| V02 | FR-04 | 1 credential resident cho rpId `auth.readiness.test` | Credential `nM5u3QtCpccRf5w7mUkiSThs2BSBfPHxF88P3TG3bO0`, user handle = Keycloak user ID; callback 302, `/private/` 200 | PASS |
| V03 | — | Đăng xuất qua app có xác nhận Keycloak | Về `/auth/logged-out/` | PASS |
| V04 | FR-05 | Lần sau chỉ hỏi passkey, không có ô mật khẩu, không dùng lại SSO | Nút `#authenticateWebAuthnButton`, không có input password | PASS |
| V05 | FR-05, IF-03 | Đăng nhập bằng đúng credential đó vào `/private/` | 200, cùng credential ID, `sign_count` 1→2, `X-Lab-Session-Ref 6e1d0bb0…` | PASS |
| V06 | — | Đăng xuất: `/private/` 403 | logged-out, 403 | PASS |
| V07 | FR-07 (một phần) | UV=false → lỗi, không vào app, không lùi về mật khẩu | Không vào app (`/private/` 403), không có ô mật khẩu; nhưng **không có trang lỗi**: virtual authenticator treo yêu cầu, trình duyệt không trả lỗi trong 91 s | FAIL (giới hạn công cụ) |

Đối chiếu DB (`verify_db.txt`, chỉ đọc): 2 binding của `lab-user-02` trong khoảng chạy (lần vào app sau đăng ký và lần đăng nhập passkey). Binding thứ hai khớp `X-Lab-Session-Ref` của V05. Cả hai có `revoked_at`, marker thu hồi SID, và Django session đã bị xóa sau đăng xuất.

## Ca thất bại `runs/20261221T173038Z` (17:30:38Z)

Virtual authenticator rỗng (không chứa credential của `lab-user-02`), mô phỏng người dùng không có đúng thiết bị.

| Ca | Expected | Observed | KQ |
| --- | --- | --- | --- |
| F01 | User đã có passkey: chỉ có nút passkey | `#authenticateWebAuthnButton`, không có ô mật khẩu | PASS |
| F02 | Keycloak báo lỗi passkey, không vào app, không lùi về mật khẩu | Sau 2 s: trang "Passkey Error — The Passkey operation was not allowed or timed out…", không có ô mật khẩu, `/private/` 403 | PASS |

F02 đi cùng đường lỗi `NotAllowedError` như khi người dùng bấm Cancel, nhưng không phải thao tác Cancel thật. Ca Cancel thật vẫn là bằng chứng Windows Hello ngày 23/11 và 27/11.

## Lượt trung gian (giữ để truy vết)

- `runs/20261221T171946Z`: 8/10 PASS; V06/V07 FAIL do script (chưa chờ nút xác nhận đăng xuất render; chờ lỗi UV 5 s). Đồng thời kiểm được app từ chối danh tính chưa liên kết (callback 403) và liên kết theo user handle.
- `runs/20261221T172451Z`: thử để Keycloak tự bắt đăng ký sau mật khẩu (thêm WebAuthn Passwordless Authenticator sau Password Form, không gán required action) → "Cannot login, credential setup required". Cách này không dùng được trên Keycloak 26.8.2.

## Đối chiếu sổ bằng chứng (pull 17:35:32Z, người dùng chạy)

`apps.ledger.cli pull --since 2026-12-21`: fetched 32, added 18, duplicates 14 (14 dòng đã có từ lượt pull 16:55:26Z), tổng 105 dòng. Kiểm kê cấu hình mới: [passwordless-preflight/20261221T173438896922Z](../passwordless-preflight/20261221T173438896922Z/inspection.json) xác nhận `effective_browser_flow = browser-passkey-bootstrap`, UV `required`, RP ID `auth.readiness.test`.

| Dòng sổ (UTC) | Đối chiếu |
| --- | --- |
| 17:19:51.314 `registration success`, cred `RWvEK7VQ…` | Khớp V02 lượt 17:19 |
| 17:19:55.638 `authentication success`, `uv=true`, `session_ref d29f4c9d…` | Khớp V05 lượt 17:19 (`X-Lab-Session-Ref` và binding DB) |
| 17:19:58.612 `failure not_allowed`, `webauthn-error-api-not-allowed` | Ca UV=false của lượt 17:19: Keycloak có nhận lỗi, script đánh FAIL nhầm vì chỉ đọc trang sau 5 s |
| 17:28:17.931 `registration success`, cred `nM5u3QtC…` | Khớp V02 lượt chính |
| 17:28:21.445 `authentication success`, `uv=true`, `session_ref 6e1d0bb0…` | Khớp V05 lượt chính |
| 17:30:40.518 `failure not_allowed`, `webauthn-error-api-not-allowed` | Khớp F02 |

Ca UV=false của lượt chính (khoảng 17:28:24Z–17:29:55Z) không có dòng nào trong sổ, phù hợp với quan sát virtual authenticator treo yêu cầu.

Vấn đề phân loại của sổ phát hiện trong đợt này:

- 17:19:51.346 và 17:28:17.942 là `LOGIN` kết thúc lượt mật khẩu + đăng ký, có credential ID của passkey vừa tạo nhưng `uv_checked` rỗng. Sổ ghi `authentication success` như một lần đăng nhập passkey, trong khi không có assertion passkey nào. Cần bắt buộc `uv_checked=true` cho dòng đăng nhập passkey thành công.
- 16 dòng `failure` không có tài khoản (`invalid_request`, `not_allowed`, `invalid_redirect_uri`, `invalid_client_credentials` lúc 11:11:05Z, 11:23:21Z, 11:23:37Z ngày 21/12 và 17:32:48Z) là các ca âm S11–S14 của smoke test (thiếu PKCE, implicit flow, redirect lạ, ROPC). Chúng không phải lần đăng nhập passkey bị hủy; FR-07 chỉ nên tính dòng có `webauthn_error`.
- 6 dòng `invalid_user_credentials` của `lab-user-02` (16:56Z–17:24Z) là nhiễu kiểm thử, ghi ở báo cáo 21/12.

Đã xử lý ngày 22/12 bằng phân loại `evidence_class` trong `apps/ledger` (không sửa CSV): các dòng trên được xếp `other_login_success` hoặc `other_failure`, không còn tính vào FR-06/FR-07. Quy tắc và số đếm: [apps/ledger/README.md](../../../apps/ledger/README.md#phân-loại-bằng-chứng-evidence_class-từ-22122026); 11 test mới trong `apps/ledger/tests/test_classify.py`.

## Giới hạn

- UV chỉ là cờ mô phỏng; không chứng minh khóa nằm trong TPM hay có PIN.
- Đăng ký passkey đầu tiên cần required action (Default action cho user mới, hoặc admin gán thủ công khi khôi phục). User chưa có passkey và không có required action đăng nhập được chỉ bằng mật khẩu.
- Trang hiển thị (mật khẩu hay passkey) cho biết user đã có passkey hay chưa.
- Chưa kéo các sự kiện này vào `evidence/ledger/so_bang_chung.csv` (cần tài khoản quản trị). 6 dòng `LOGIN_ERROR` của `lab-user-02` từ 16:56Z đến 17:24Z là nhiễu kiểm thử, xem báo cáo 21/12.
- Chưa có bản `inspection.json` mới sau khi đổi flow.
## Phụ lục: Kiểm thử bổ sung trên Ubuntu — 30/12/2026

### 1. Mục tiêu và môi trường

Thực hiện lại bộ kiểm thử Virtual Authenticator sau khi điều chỉnh script xử lý thao tác đăng nhập Passkey và chờ kết quả xác thực thất bại.

- Hệ điều hành: Ubuntu (máy ảo).
- Browser: Microsoft Edge 159.0.4402.72.
- Playwright Core: 1.66.1.
- Chế độ chạy: headless.
- Authenticator: Chromium CDP Virtual Authenticator, CTAP 2.1, internal transport, resident key.
- User Verification: mô phỏng bằng CDP.
- Keycloak: 26.8.2.
- RP ID: `auth.readiness.test`.

### 2. Kết quả kiểm thử

Lần chạy chính thức: `runs/20261230T122735Z`

Thời điểm bắt đầu: `2026-12-30T12:27:37.537Z` (UTC).

| Ca kiểm thử | Nội dung | Kết quả |
|---|---|---|
| V00 | Tài khoản chưa có Passkey, yêu cầu xác minh ban đầu bằng mật khẩu | PASS |
| V01 | Keycloak yêu cầu đăng ký Passkey | PASS |
| V02 | Đăng ký Passkey trên Virtual Authenticator | PASS |
| V03 | Đăng xuất sau đăng ký | PASS |
| V04 | Đăng nhập lại, yêu cầu Passkey thay vì mật khẩu | PASS |
| V05 | Đăng nhập bằng credential vừa đăng ký, truy cập `/private/` | PASS |
| V06 | Đăng xuất qua ứng dụng, truy cập `/private/` bị từ chối | PASS |
| V07 | Đặt UV=false, kiểm tra đăng nhập thất bại và không fallback mật khẩu | PASS |

**Tổng kết: 8/8 PASS.**

### 3. Bằng chứng chính

- V02: Virtual Authenticator tạo được resident credential với RP ID `auth.readiness.test`.
- V05: Đăng nhập thành công bằng credential vừa đăng ký; bộ đếm sign count tăng từ 1 lên 2; ứng dụng trả HTTP 200.
- V06: Sau đăng xuất, truy cập `/private/` bị từ chối với HTTP 403.
- V07: Sau khi đặt User Verification thành false, thao tác Passkey kết thúc tại trang lỗi Passkey của Keycloak; không xuất hiện ô mật khẩu dự phòng và `/private/` trả HTTP 403.

Bằng chứng kết quả đã loại bỏ các định danh credential, user handle, Keycloak user ID và session/subject reference được lưu tại:

`runs/20261230T122735Z/results-public.json`

### 4. Giới hạn và cách diễn giải

V07 sử dụng Virtual Authenticator và cờ UV=false được điều khiển bằng Chromium CDP. Kết quả quan sát cho thấy thao tác Passkey thất bại, không có fallback mật khẩu và ứng dụng không cấp quyền truy cập.

Thông báo trên giao diện là lỗi Passkey chung của trình duyệt/Keycloak. Vì vậy, kết quả này không được xem là bằng chứng độc lập xác định chính xác nguyên nhân giao thức là UV bị Keycloak từ chối.

Bài kiểm thử không chứng minh việc sử dụng TPM, Windows Hello hoặc PIN phần cứng thực tế.

### 5. Kết luận

Bộ kiểm thử bổ sung trên Ubuntu xác nhận các luồng đăng ký Passkey, đăng nhập, đăng xuất và từ chối truy cập sau đăng xuất hoạt động đúng theo các điều kiện kiểm thử đã thiết lập. Cả 8 ca V00–V07 đều đạt PASS trong lần chạy được ghi nhận ngày 30/12/2026.
