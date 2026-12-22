# Sổ bằng chứng WebAuthn (`apps/ledger`)

Sổ bằng chứng cấu trúc cho **FR-06, FR-07, IF-04, DR-03 và NFR-04** trong đồ án N15.

## Mục đích và nguồn dữ liệu

- **Nguồn gốc:** Keycloak 26.8.2 Admin REST API (`GET /admin/realms/webauthn-lab/events`), lọc cứng theo realm `webauthn-lab` và client `app-lab`.
- **Điểm lưu và xem chính:** tệp CSV `evidence/ledger/so_bang_chung.csv`, nhật ký mỗi lần kéo `evidence/ledger/pull-log.jsonl`, và giao diện CLI `python -m apps.ledger.cli show`.
- **Tách biệt với sổ mẫu:** không thay thế hoặc sửa `DU_LIEU_MAU/N15_San_sang_WebAuthn/so_bang_chung_mau.csv`.

## Các cột của sổ (allowlist cố định)

`COLUMNS` trong [schema.py](schema.py) chỉ gồm:
`evidence_id`, `occurred_at_utc`, `realm`, `client_id`, `lab_account`, `operation`, `outcome`, `credential_type`, `credential_id`, `credential_label`, `uv_checked`, `registration_context`, `source_event_type`, `error_code`, `webauthn_error`, `session_ref`, `subject_ref`, `pulled_at_utc`.

Không lưu và không hiển thị (ngay cả khi người chạy là quản trị viên lab): `ipAddress`, `sessionId` thô, `userId` thô, `code_id`, `redirect_uri`, access/refresh/ID token, cookie, raw WebAuthn response (`clientDataJSON`, `authenticatorData`, `signature`), `publicKey`, `attestation`, hay bất kỳ `privateKey` nào.

- `session_ref` và `subject_ref` là SHA-256 hex theo cùng công thức với `apps/lab/authn/evidence.py` và `infra/passwordless/fr05-login.sql` để đối chiếu lượt vào `/private/` mà không lưu SID/UID gốc.

## Quy tắc ca hủy / thất bại (FR-07)

- `LOGIN_ERROR` ánh xạ thành `operation=authentication`, `outcome=failure`.
- Nếu `userId` không có (`No user details`) và `details.username` không có, `lab_account` ghi `unknown`. **Không** suy đoán từ lần đăng nhập trước.
- Nếu sự kiện không có `public_key_credential_id`, `credential_id` để trống; **không** gán credential từ lần thành công khác.
- Chuỗi mô tả lỗi tự do trong `details` không được lưu nguyên văn; `error_code` và `webauthn_error` chỉ giữ mã ký tự an toàn (`^[A-Za-z0-9_.-]{1,80}$`), ngược lại ghi `other`.

## Phân loại bằng chứng (`evidence_class`, từ 22/12/2026)

Cột `outcome` chỉ phản ánh loại sự kiện Keycloak (`LOGIN` → success, `LOGIN_ERROR` → failure). Đợt kiểm thử 21–22/12 cho thấy cách đếm này lẫn các lần không phải passkey vào FR-06/FR-07. `mapping.classify_row` suy ra phân loại từ các cột đã lưu; không ghi thêm cột vào CSV, nên áp dụng được cho dòng lịch sử mà sự kiện gốc đã hết hạn trên Keycloak.

| `evidence_class` | Điều kiện | Dùng cho |
| --- | --- | --- |
| `passkey_registration_success` | `UPDATE_CREDENTIAL`, `credential_type=webauthn-passwordless`, có credential ID | FR-06 (đăng ký) |
| `passkey_login_success` | `LOGIN`, `credential_type=webauthn-passwordless`, có credential ID, `uv_checked=true` | FR-06 (đăng nhập) |
| `passkey_login_failure` | `LOGIN_ERROR` có `webauthn_error` | FR-07 |
| `webauthn_2fa_login_success` | `LOGIN` với `credential_type=webauthn` (flow mật khẩu + WebAuthn 2FA cũ, 16–19/11) | Không tính FR-06 |
| `other_login_success` | `LOGIN` thiếu credential ID hoặc UV không phải `true` (ví dụ `LOGIN` khép lại lượt mật khẩu + đăng ký, dùng lại SSO) | Không tính FR-06 |
| `other_failure` | `LOGIN_ERROR` không có lỗi WebAuthn (lỗi giao thức OIDC, user chưa có passkey, mật khẩu sai) | Không tính FR-07 |
| `registration_failure`, `other_registration_success` | Đăng ký lỗi, hoặc cập nhật credential không phải passkey | Không tính FR-06 |

`passkey_login_failure` không phân biệt được người dùng bấm Cancel, hết thời gian hay lỗi nền tảng Windows (cùng `NotAllowedError`); xem [retry-bug-2026-12-22](../../docs/validation/retry-bug-2026-12-22/report.md).

Kết quả `summary` trên sổ 105 dòng ngày 22/12/2026: 5 đăng ký passkey, 39 đăng nhập passkey UV=true, 18 lỗi WebAuthn; 7 đăng nhập 2FA cũ, 6 `LOGIN` không phải assertion passkey và 30 lỗi không phải WebAuthn không được tính vào FR-06/FR-07.

## Giới hạn đã biết

- Chỉ lấy `LOGIN`, `LOGIN_ERROR`, `UPDATE_CREDENTIAL`, `UPDATE_CREDENTIAL_ERROR` của `app-lab`.
- **Không** đếm `CUSTOM_REQUIRED_ACTION` để tránh trùng với `UPDATE_CREDENTIAL`, và **không** đếm `CODE_TO_TOKEN` thành lượt đăng nhập thứ hai.
- Realm lab hiện cấu hình lưu sự kiện `7 ngày` (`eventsExpiration=604800`); cần chạy `pull` trước khi sự kiện hết hạn trên Keycloak.
- Lệnh `show` chỉ đọc CSV hiện có và bỏ qua mọi cột ngoài `COLUMNS`.

## Lệnh chạy (dùng venv của lab vì có `requests`)

Từ thư mục gốc `D:\Projects\Do-an-thuctap-totnghiep`:

```powershell
# Kéo sự kiện từ Keycloak (dán Client secret của service account chỉ đọc lab-evidence-reader; nhập ẩn, không lưu)
# Nếu dán vào ô ẩn không được: copy secret rồi chạy $env:LAB_EVIDENCE_READER_SECRET = Get-Clipboard trước lệnh
.\apps\lab\.venv\Scripts\python.exe -m apps.ledger.cli pull --since 2026-11-16

# Xem toàn bộ bảng bằng chứng
.\apps\lab\.venv\Scripts\python.exe -m apps.ledger.cli show

# Lọc hoặc mở đúng một dòng bằng chứng (NFR-03)
.\apps\lab\.venv\Scripts\python.exe -m apps.ledger.cli show --operation authentication --outcome failure
.\apps\lab\.venv\Scripts\python.exe -m apps.ledger.cli show --id <evidence_id>

# Chỉ các dòng đạt FR-06 (đăng nhập passkey UV=true), và đếm theo phân loại
.\apps\lab\.venv\Scripts\python.exe -m apps.ledger.cli show --class passkey_login_success
.\apps\lab\.venv\Scripts\python.exe -m apps.ledger.cli summary
```

## Kiểm thử offline

```powershell
.\apps\lab\.venv\Scripts\python.exe -m unittest discover -s apps/ledger/tests -t . -v
```
