# Phiếu chấm lab 22/12/2026 — 28/37, bản v2 — 31/37

**Bản hiện hành: v2 — 31/37.** Phiếu [`phieu_cham_lab_2026-12-22-v2.csv`](../../../evidence/lab-scorecard/phieu_cham_lab_2026-12-22-v2.csv) (SHA-256 `7e6b9e7a8dbef1ae667fa3aa1bf9ee188a0f69b5ea1e5c8520724dca63921eb4`), người đánh giá Trần Trung Hiếu chốt XT-03 = 2 và NK-03 = 1 ngày 22/12 sau các phép kiểm ở hai mục "Bổ sung" bên dưới; 14 tiêu chí khác giống bản v1. Đầu ra: [cli-output-v2.txt](cli-output-v2.txt). Nhóm `xac_thuc` 9/10, `nhat_ky` 7/8, `cau_hinh` 8/10, `va_loi` 7/9. Bản v1 (28/37) bên dưới giữ làm mốc trước khi bật brute force detection và W32Time.

## Bản v1 — 28/37

**Phiếu:** [`evidence/lab-scorecard/phieu_cham_lab_2026-12-22.csv`](../../../evidence/lab-scorecard/phieu_cham_lab_2026-12-22.csv) (SHA-256 `a89c0c3bdee45893ce3656765e991177f6c34741ed92e596303ac1a154d9e093`). **Người đánh giá:** Trần Trung Hiếu (chốt điểm XT-01, XT-02 ngày 22/12). **Lệnh:** `python -m apps.readiness.cli --scorecard evidence/lab-scorecard/phieu_cham_lab_2026-12-22.csv --evaluator "Trần Trung Hiếu" --date 2026-12-22`, Python 3.12.10, catalog `tieu_chi.yaml` `0.1-mau`. **Đầu ra:** [cli-output.txt](cli-output.txt).

**Kết quả:** HOÀN THÀNH (16/16 tiêu chí), tổng **28 / 37**.

| Mã | 26/11 | 22/12 | Lý do | Nguồn |
| --- | --- | --- | --- | --- |
| XT-01 | 3 | 3 | Giữ; khoảng trống `/admin/` của Django đã đóng | [xt01-xt02.md](xt01-xt02.md) |
| XT-02 | 2 | **3** | Quản trị viên `lab-owner` đăng nhập bằng mật khẩu + WebAuthn; `admin-cli` tắt Direct access grants; công cụ dùng service account chỉ đọc | [xt01-xt02.md](xt01-xt02.md) |

14 tiêu chí còn lại **chép nguyên điểm và nguồn** từ [phiếu 26/11](../../../evidence/lab-scorecard/phieu_cham_lab_2026-11-26.csv); chưa chấm lại trong lượt này. Một số nguồn của chúng ghi số liệu cũ (ví dụ NK-01 ghi sổ 67 dòng, nay sổ có 114 dòng) mà không làm thay đổi mức điểm đã chọn ngày 26/11.

## Bổ sung sau khi chấm: NK-03 (đồng hồ đồng bộ NTP, tối đa 1)

Phiếu 26/11 và 22/12 đều ghi NK-03 = 0 vì `W32Time` chưa chạy (`0x80070426`). Ngày 22/12 khoảng 16:56–17:00 (UTC+7) người dùng chạy trong PowerShell Administrator: `Set-Service W32Time -StartupType Automatic`, `Start-Service W32Time`, `w32tm /resync /force` (lần đầu "no time data", lần hai thành công).

Kiểm lúc 10:01Z ([nk03-time-sync.txt](nk03-time-sync.txt), chỉ đọc): `W32Time` Running/Automatic; `Leap Indicator: 0`, `Stratum: 5`, `Source: time.windows.com,0x9`, `Last Successful Sync Time 17:00:34`; `w32tm /stripchart` 5 mẫu lệch `-0,099` đến `+0,041 s` so với `time.windows.com`; giờ UTC của `keycloak`, `caddy`, `app-db`, `keycloak-db` trùng giây với giờ host đọc ngay trước mỗi `docker exec` (Docker Desktop dùng đồng hồ của VM WSL2 bám theo host).

Đề xuất NK-03 = 1/1, chưa ghi vào phiếu; cần người đánh giá chốt cùng XT-03. Giới hạn: một máy lab duy nhất; độ chính xác container chỉ đo tới giây.

## Bổ sung sau khi chấm: XT-03 (giới hạn đăng nhập sai, tối đa 2)

Phiếu 26/11 và 22/12 ghi XT-03 = 0 (`Brute Force Mode: Disabled`). Ngày 22/12 khoảng 17:05 (UTC+7) người dùng đặt trong realm `webauthn-lab` → Realm settings → Security defenses → Brute force detection: `Lockout temporarily`, Max login failures 5, Maximum secondary authentication failures 0, Strategy `Multiple`, Wait increment 1 phút, Max wait 15 phút, Failure reset time 12 giờ, Quick login check 1000 ms, Minimum quick login wait 1 phút (ảnh Admin Console, "Realm successfully updated").

**Phép thử** ([xt03-bruteforce/](xt03-bruteforce/), Edge 159 headless qua `run_bruteforce_check.js`, 10:08:25Z–10:10:27Z): tài khoản tổng hợp `lab-user-03` chỉ có mật khẩu, chưa có passkey; các lần thử cách nhau > 5 s để không kích hoạt Quick login check.

| Bước | Expected | Observed | KQ |
| --- | --- | --- | --- |
| B01–B05 nhập sai mật khẩu | Bị từ chối, đếm lỗi | "Invalid password."; Keycloak `LOGIN_ERROR invalid_user_credentials` × 5 (10:08:29–10:08:54Z) | PASS |
| B06 nhập đúng mật khẩu ngay sau đó | Bị từ chối vì tạm khóa, không tới app | Từ chối ngay ở Username Form ("Invalid username or password.", không hiện ô mật khẩu); `LOGIN_ERROR error=user_temporarily_disabled` 10:08:58Z; không có callback về app | PASS |
| B07 nhập đúng sau 75 s | Hết khóa, Keycloak chấp nhận | Mật khẩu được chấp nhận, chuyển sang `login-actions/required-action` (trang Passkey Registration) | PASS |

Script tự chấm B06/B07 là FAIL do điều kiện kỳ vọng viết sai (giả định B06 còn hiện ô mật khẩu; giả định B07 về thẳng callback). Kết luận trên dựa trên trang thực tế, ảnh chụp và event Keycloak ([keycloak-events.txt](xt03-bruteforce/keycloak-events.txt)); không đổi file kết quả gốc.

**Đối chiếu bằng công cụ (service account, 22/12 10:22Z):** inspection [`20261222T102224493810Z`](../passwordless-preflight/20261222T102224493810Z/inspection.json) ghi `bruteForceProtected=true`, `bruteForceStrategy=MULTIPLE`, `permanentLockout=false`, `failureFactor=5`, `waitIncrementSeconds=60`, `maxFailureWaitSeconds=900`, `maxDeltaTimeSeconds=43200`, `quickLoginCheckMilliSeconds=1000`, `minimumQuickLoginWaitSeconds=60`. Pull sổ cùng lượt (fetched 51, added 10, tổng 124 dòng) có đủ 6 dòng của `lab-user-03`: 5 `invalid_user_credentials` và 1 `user_temporarily_disabled` (10:08:58.825Z), phân loại `other_failure` (không tính FR-07).

Đề xuất XT-03 = 2/2. Giới hạn: chỉ kiểm realm `webauthn-lab` (realm `master` chưa bật brute force); thông báo khi bị khóa giống thông báo sai mật khẩu nên người dùng không biết mình bị khóa; chưa kiểm lần khóa thứ hai (tăng thời gian chờ theo `Multiple`); lần thất bại passkey (NotAllowedError) có tính vào bộ đếm hay không chưa kiểm. Bước B07 cũng cho thấy `lab-user-03` vẫn bị bắt đăng ký passkey sau mật khẩu đầu tiên (Default action).

Phiếu 26/11 (`27/37`) giữ nguyên làm mốc lịch sử; chấm trên flow `browser-passkey-uv`, trước các thay đổi D10, D11. Không dùng điểm fixture `29/37`.

Giới hạn: catalog chỉ định nghĩa điểm tối đa, không định nghĩa từng mức; mức điểm là phán đoán của người đánh giá, đồng thời cũng là người dựng lab.
