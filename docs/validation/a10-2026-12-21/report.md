# A10 chạy lại sau khi sửa harness — 21/12/2026

**Thời điểm:** 2026-12-21T11:24:07Z → 11:24:08Z (UTC). **Môi trường:** Windows 11 26H2, Python 3.12.10, Django 5.2.19, PostgreSQL `postgres:17.12-bookworm` (`app-db` của lab, cổng `127.0.0.1:15432`), Docker Engine 29.9.2. Commit nền `537f5c7` cộng các thay đổi chưa commit ghi bên dưới. Người chạy: trợ lý AI theo yêu cầu của người dùng.

## Lý do chạy lại

Lần chạy lại ngày 21/12 trên mã hiện tại (có header bằng chứng `X-Lab-*` thêm ngày 23/11) cho thấy:

- Ca chính A10 vẫn PASS.
- Mutant `bypass-binding` crash với `AttributeError: 'types.SimpleNamespace' object has no attribute 'group'` ở `authn/evidence.py:12`. Mutant cũ trả về đối tượng giả chỉ có `user`, trong khi `private_page` giờ cần `binding.group` và `binding.created_at`. Như vậy kết luận "phát hiện lỗi bỏ guard" của hồ sơ [a10-2026-11-18](../a10-2026-11-18/report.md) không còn được kiểm lại trên mã hiện tại.

## Thay đổi trong `tmp/check_a10.py`

- Mutant `bypass` trả về `SessionBinding` thật của phiên hợp lệ cho mọi request, mô phỏng guard bị bỏ mà không làm trang crash.
- Thêm biến môi trường `A10_OUT_DIR` để ghi kết quả mới ra thư mục riêng; mặc định vẫn là `docs/validation/a10-2026-11-18` như cũ.
- SHA-256 script sau sửa: `dba052887b9002af20e4bb56edbd2710e10df91ff3985a922ae7664e07922337`. Hash nguồn ứng dụng tại thời điểm chạy nằm trong [results.json](results.json).

Mã ứng dụng `apps/lab/authn/` không thay đổi trong bước này.

## Kết quả

| Chế độ | Expected | Observed |
| --- | --- | --- |
| baseline | Phiên đã đăng nhập nhưng thiếu binding → 403; phiên có binding → 200; không dùng mật khẩu nội bộ | 403 / 200; `local_password_fallback_used=false` → PASS |
| bypass-binding (lỗi giả lập) | Test phải phát hiện: phiên thiếu binding được 200 | `orphan_http=200`, assertion `orphan_denied` bắt được |
| deny-all (lỗi giả lập) | Test phải phát hiện: phiên hợp lệ bị 403 | `valid_http=403`, assertion `valid_allowed` bắt được |

`source_unchanged=true`, `guard_restored=true`, dọn dữ liệu thử đã xác minh. Đếm dòng các bảng `auth_user`, `django_session`, `authn_*` trước và sau loạt chạy ngày 21/12 không đổi, không còn user `probe-*`.

## Giới hạn

Django test client không đi qua Caddy hoặc Keycloak. Hai lỗi giả lập được chọn thủ công trong process kiểm thử, không phải mutation testing toàn diện. Đây là ca A10 trong ma trận 19 ca; không làm tăng số ca PASS (vẫn 9/19).
