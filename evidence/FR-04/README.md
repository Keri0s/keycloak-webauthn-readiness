# Hồ sơ bằng chứng FR-04 — Đăng ký passkey

- **Yêu cầu (SRS 3.2, FR-04):** *"Tài khoản lab đăng ký được một passkey trên realm Keycloak lab."* (Mức: Bắt buộc)
- **Phương thức kiểm tra theo SRS:** `Demo`
- **Trạng thái hiện tại:** `Đã quan sát` (cập nhật 30/12/2026)

## Cập nhật tháng 12/2026
- Từ 22/12, client `app-lab` dùng flow `browser-passkey-bootstrap` (quyết định D10, Bảng 3.3 của báo cáo cuối kỳ): tài khoản chưa có passkey xác minh lần đầu bằng mật khẩu, sau đó required action `webauthn-register-passwordless` (Default action ON) bắt buộc đăng ký passkey. Flow cũ `browser-passkey-uv` chặn tài khoản mới với lỗi "credential setup required".
- Ca V00–V02 ngày 22/12 với bộ xác thực ảo của Edge 159 cho `lab-user-02`: có ô mật khẩu ở lần đầu, sau đó trang Passkey Registration, tạo một credential cho RP ID `auth.readiness.test`: [`virtual-authenticator-2026-12-22/report.md`](../../docs/validation/virtual-authenticator-2026-12-22/report.md). Ảnh chụp: `01-after-username.png`, `01b-after-password.png` trong [`runs/20261221T172813Z/`](../../docs/validation/virtual-authenticator-2026-12-22/runs/20261221T172813Z/).
- Windows Hello thật: `lab-user-02` đăng ký passkey trên Chrome lúc 17:50:15Z ngày 21/12 (00:50 UTC+7 ngày 22/12), lưu ở Microsoft Password Manager: [`retry-bug-2026-12-22/report.md`](../../docs/validation/retry-bug-2026-12-22/report.md).
- Sổ [`so_bang_chung.csv`](../ledger/so_bang_chung.csv) có 124 dòng sau lượt pull 22/12; lệnh `python -m apps.ledger.cli summary` xếp 6 dòng vào `passkey_registration_success` (`lab-user-01`, `lab-user-02`).
- Giới hạn mới: quy trình dựng lại sau D10 chưa chạy trên máy sạch độc lập; khi khôi phục (xóa passkey), quản trị viên phải gán lại required action.

## Bằng chứng tháng 11/2026 (lịch sử)
- Quan sát giao diện đăng ký passwordless ngày 22/11/2026 (`PL-REG-01`–`PL-REG-03`): [`docs/validation/passwordless-enrollment-2026-11-22/report.md`](../../docs/validation/passwordless-enrollment-2026-11-22/report.md).
- Quan sát sự kiện `UPDATE_CREDENTIAL` ngày 23/11/2026 lúc `09:47` cho `lab-user-01`, client `app-lab`, `credential_type=webauthn-passwordless`, `custom_required_action=webauthn-register-passwordless`, `public_key_credential_id=gGCUOjoWoGQwWgLe3SMDow`: [`docs/validation/callback-recovery-2026-11-23/registration-event-0947.md`](../../docs/validation/callback-recovery-2026-11-23/registration-event-0947.md).
- Dữ liệu kéo về sổ cấu trúc [`evidence/ledger/so_bang_chung.csv`](../ledger/so_bang_chung.csv) ([báo cáo sổ live](../../docs/validation/ledger-2026-11-23/report.md)): đã lưu cả 2 sự kiện đăng ký `UPDATE_CREDENTIAL` (`52a3a562-b588-4713-8352-bedadb8929ff` ngày 22/11 `dndRW6XS6qIJg61vLgTUVw` và `165052bf-adf9-4cac-b04f-f73fd25a480e` ngày 23/11 `gGCUOjoWoGQwWgLe3SMDow`).

## Giới hạn
- Ảnh gốc hiện nằm trong lịch sử hội thoại, chưa sao chép trực tiếp vào thư mục này.
- Bằng chứng hiện ghi nhận ca đăng ký thực hiện thành công của `lab-user-01`; chưa kiểm chứng toàn bộ nhánh khôi phục hoặc cấp lại khi mất tất cả passkey.

## Ảnh người dùng cần tự lưu vào thư mục này
1. Ảnh màn hình đăng ký passkey thành công ngày 22/11 (hộp thoại Windows Security / thông báo `Passkey saved`, đã che query phiên nếu có).
2. Ảnh tab **Credentials** của tài khoản `lab-user-01` trong Keycloak Admin Console (`Webauthn-passwordless`, nhãn `Edge-Passkey` / `Passkey (Default Label)`).
3. Ảnh chi tiết sự kiện `UPDATE_CREDENTIAL` lúc `09:47` ngày 23/11 (đã che `code_id` / IP nếu cần).
4. Đầu ra `.\apps\lab\.venv\Scripts\python.exe -m apps.ledger.cli show --operation registration` từ dữ liệu đã kéo trong [`so_bang_chung.csv`](../ledger/so_bang_chung.csv).
