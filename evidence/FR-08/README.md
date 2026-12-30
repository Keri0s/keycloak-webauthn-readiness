# Hồ sơ bằng chứng FR-08 — Không lưu khóa riêng

- **Yêu cầu (SRS 3.2, FR-08):** *"Cơ sở dữ liệu và nhật ký không có trường khóa riêng của passkey."* (Mức: Bắt buộc)
- **Phương thức kiểm tra theo SRS:** `Rà soát`
- **Trạng thái hiện tại:** `Đã rà có giới hạn` (rà lại ngày 21/12/2026, cập nhật 30/12/2026)

## Cập nhật tháng 12/2026
- Rà lại ngày 21/12 ([`live-smoke-2026-12-21/report.md`](../../docs/validation/live-smoke-2026-12-21/report.md), kết quả trong [`fr08-rerun/`](../../docs/validation/live-smoke-2026-12-21/fr08-rerun/)):
  - `audit_fr08_exports.py`: 70 tệp JSON/JSONL/CSV, `flagged_paths=[]`.
  - `audit_fr08_logs.py`: log Keycloak 484 dòng, Caddy 388 dòng, 0 marker.
  - `audit_fr08.py`: 73 cột schema; 25 session, 20 giải mã được, 0 marker; 5 session `BadSignature` còn lại; verdict `PARTIAL_REVIEW_NOT_FULL_FR08_PASS`.
- Từ 22/12, công cụ đọc Keycloak dùng tài khoản dịch vụ chỉ đọc; secret nhập qua ô ẩn hoặc biến môi trường, không ghi vào tệp.
- 25 tests của `infra/passwordless` PASS ngày 30/12: [`offline-tests-2026-12-30/summary.txt`](../../docs/validation/offline-tests-2026-12-30/summary.txt).
- Giới hạn giữ nguyên: bộ dò heuristic, không kiểm tra volume ngoài project hoặc log đã xoay; nguyên nhân 5 session `BadSignature` chưa xác định.

## Bằng chứng tháng 11/2026 (lịch sử)
- Báo cáo tổng hợp FR-08: [`docs/validation/fr08-2026-11-23/report.md`](../../docs/validation/fr08-2026-11-23/report.md) và [`app-audit.json`](../../docs/validation/fr08-2026-11-23/app-audit.json).
  - DB ứng dụng: 73 cột schema không có cột khóa riêng passkey; 16/21 session giải mã không có marker.
  - 5 session `BadSignature`: [`session-review.md`](../../docs/validation/fr08-2026-11-23/session-review.md) — đã đọc JSON nén, không thấy marker khóa riêng (chưa rõ nguyên nhân chữ ký lỗi).
  - DB Keycloak (từ ảnh truy vấn `fr08-keycloak.sql` và `fr08-events-long.sql`): 2 bản ghi `webauthn-passwordless` có `secret_data` object rỗng và `credential_data` chỉ chứa `credentialPublicKey` cùng metadata công khai; 67 sự kiện thuộc 4 loại có `marker_rows=0` và `long_marker_rows=0`.
  - Log container (`container-log-audit-20261123T110754904136Z.json`): Keycloak 297 dòng, Caddy 164 dòng, mọi bộ đếm marker đều `0`.
  - Export/backup: [`export-review.md`](../../docs/validation/fr08-2026-11-23/export-review.md) — đợt rà bổ sung lúc `2026-11-23T14:04:31Z` kiểm tra **62 tệp JSON/JSONL/CSV** (bao gồm `evidence/ledger/so_bang_chung.csv`, `evidence/ledger/pull-log.jsonl`, `docs/truy_vet.csv`, `evidence/lab-scorecard/phieu_cham_lab_draft.csv` và `inspection.json` mới), không phát hiện marker (`flagged_paths = []`), không tìm thấy tệp backup theo định dạng nhận diện.

## Giới hạn
- Bộ dò heuristic phát hiện tên trường/JWK riêng `d`/PEM, không chứng nhận mọi dạng mã hóa nhị phân tùy biến; không kiểm tra volume ngoài phạm vi project hoặc log container đã xoay/xóa; nguyên nhân 5 Django session `BadSignature` chưa xác định.

## Ảnh người dùng cần tự lưu vào thư mục này
1. Hai ảnh terminal chạy `fr08-keycloak.sql` và `fr08-events-long.sql` ngày 23/11/2026.
