# Phiếu chấm lab 22/12/2026 — 28/37

**Phiếu:** [`evidence/lab-scorecard/phieu_cham_lab_2026-12-22.csv`](../../../evidence/lab-scorecard/phieu_cham_lab_2026-12-22.csv) (SHA-256 `a89c0c3bdee45893ce3656765e991177f6c34741ed92e596303ac1a154d9e093`). **Người đánh giá:** Trần Trung Hiếu (chốt điểm XT-01, XT-02 ngày 22/12). **Lệnh:** `python -m apps.readiness.cli --scorecard evidence/lab-scorecard/phieu_cham_lab_2026-12-22.csv --evaluator "Trần Trung Hiếu" --date 2026-12-22`, Python 3.12.10, catalog `tieu_chi.yaml` `0.1-mau`. **Đầu ra:** [cli-output.txt](cli-output.txt).

**Kết quả:** HOÀN THÀNH (16/16 tiêu chí), tổng **28 / 37**.

| Mã | 26/11 | 22/12 | Lý do | Nguồn |
| --- | --- | --- | --- | --- |
| XT-01 | 3 | 3 | Giữ; khoảng trống `/admin/` của Django đã đóng | [xt01-xt02.md](xt01-xt02.md) |
| XT-02 | 2 | **3** | Quản trị viên `lab-owner` đăng nhập bằng mật khẩu + WebAuthn; `admin-cli` tắt Direct access grants; công cụ dùng service account chỉ đọc | [xt01-xt02.md](xt01-xt02.md) |

14 tiêu chí còn lại **chép nguyên điểm và nguồn** từ [phiếu 26/11](../../../evidence/lab-scorecard/phieu_cham_lab_2026-11-26.csv); chưa chấm lại trong lượt này. Một số nguồn của chúng ghi số liệu cũ (ví dụ NK-01 ghi sổ 67 dòng, nay sổ có 114 dòng) mà không làm thay đổi mức điểm đã chọn ngày 26/11.

Phiếu 26/11 (`27/37`) giữ nguyên làm mốc lịch sử; chấm trên flow `browser-passkey-uv`, trước các thay đổi D10, D11. Không dùng điểm fixture `29/37`.

Giới hạn: catalog chỉ định nghĩa điểm tối đa, không định nghĩa từng mức; mức điểm là phán đoán của người đánh giá, đồng thời cũng là người dựng lab.
