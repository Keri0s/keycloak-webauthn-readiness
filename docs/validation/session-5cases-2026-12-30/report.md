# Kiểm chứng bổ sung 5 ca quản lý phiên (A1, A2, A9b, A12, A13a) — 30/12/2026

**Môi trường:** Windows 11 Home 26H2; Python `3.12.10`, Django `5.2.19`, Authlib `1.9.6`, `joserfc 1.8.0`; cơ sở dữ liệu thật `PostgreSQL 17.12` (`readiness-lab-app-db-1`, `127.0.0.1:15432`, `autocommit=True`, giao dịch commit thật ngoài `TestCase`). Mã nguồn cơ sở tại `main @ 8b863d0`.

**Thời điểm thực thi (UTC):** `2026-12-30T15:31:06Z` → `2026-12-30T15:31:19Z` (`22:31:06` → `22:31:19` giờ Việt Nam UTC+7).

**Nguồn kịch bản & mã băm SHA-256 gói mã:**
- [`tmp/check_a1_a2.py`](../../../tmp/check_a1_a2.py) (`e82dcd086c5550f4971f074f32e0984bc0514ca74091dc09374d00322334e135`) → [`a1_a2_results.json`](a1_a2_results.json)
- [`tmp/check_a9b.py`](../../../tmp/check_a9b.py) (`5471c371ebd182b303ea0bcf3f0ecf03057f26e5ba6006f3d64576769e39dc06`) → [`a9b_results.json`](a9b_results.json)
- [`tmp/check_a12.py`](../../../tmp/check_a12.py) (`b3b9f74d09df9a4912231c144c3ee982f6509acfa0b628cfb3f583926ea659b0`) → [`a12_results.json`](a12_results.json)
- [`tmp/check_a13a.py`](../../../tmp/check_a13a.py) (`7a3e1b7e7e74db69bb13dc14e9d9591cc202a273e9b67c5277390d8afe3c87cc`) → [`a13a_results.json`](a13a_results.json)

## Kết quả đối chiếu Expected / Observed

| Ca | Nội dung theo `session-mapping-cases.yaml` | Expected | Observed | KQ |
| --- | --- | --- | --- | --- |
| **A1** | Tạo liên kết đúng sau đăng nhập hợp lệ (`identity_only`, `KC-A`, `SUB-A-U1`, `S01`) | `new_group_count=1`, `new_binding_count=1`, khớp `issuer/client_id/subject/sid/user`, `/private/` ALLOW cho `D-NEW` với `U1` | Callback thực trả `HTTP 302 -> /private/`; tạo đúng 1 group và 1 binding khớp đủ 6 trường; `django_session` ở trạng thái `AUTHENTICATED`; `/private/` trả `HTTP 200` (`no-store`) với `resolved_user=U1` | **PASS** |
| **A2** | Binding dùng mã phiên sau rotation (`anonymous_login`, chống *session fixation*) | `session_key_rotated=true`, `active_binding_count_for_old_session=0`, `D-TEMP: DENY`, `D-NEW: ALLOW` | So sánh nội bộ xác nhận khóa phiên sau callback khác `D-TEMP` (`session_key_rotated=true`), bản ghi `D-TEMP` bị xóa khỏi `django_session` (`0` binding cho phiên cũ); `D-TEMP -> HTTP 403`, `D-NEW -> HTTP 200` (`U1`) | **PASS** |
| **A9b** | Marker thu hồi SID đã lưu từ trước chặn tạo group sau đó (`revoked_sid_without_group`) | Chưa có group cho `S01`; callback `S01` bị từ chối (`0` group tạo mới, marker giữ nguyên, `D-PENDING` & `D-CANDIDATE` DENY); đăng nhập `S02` mới thành công (`D-NEW-S02` ALLOW) | Callback `S01` trả `HTTP 403`, `0` group cho `S01`, `revoked_at` của marker giữ nguyên, `D-PENDING` & `D-CANDIDATE` trả `HTTP 403` (`NO_AUTHENTICATED_SESSION`); callback `S02` trả `HTTP 302` và `/private/` trả `HTTP 200` (`AUTHENTICATED`) | **PASS** |
| **A12** | Từ chối danh tính lạ dù `email` trùng tài khoản có sẵn (`SUB-B-U1` trên `KC-B` mang email đã xác thực của `U1`) | `REJECTED`, không tạo `User`, không tự liên kết `ExternalIdentity` theo email, `0` group/binding mới, `D-CANDIDATE: DENY` | Callback `SUB-B-U1` trả `HTTP 403`; danh sách PK của `User` và `ExternalIdentity` không đổi (`0` tạo mới, `0` liên kết theo email, `0` group/binding); `D-CANDIDATE -> HTTP 403`. Ca đối chứng dương `SUB-B-U2` (đã liên kết trên cùng `KC-B`) trả `302 -> /private/ 200` | **PASS** |
| **A13a** | Thu hồi theo `sid` không vượt phạm vi `client_id` (`cross_client_sessions`: `app-lab` vs `app-other` cùng `KC-A`, `SUB-A-U1`, `S01`) | Thu hồi `(KC-A, app-lab, S01)` chỉ hủy `B01, B02` (`D01, D02` INVALIDATED/DENY); giữ nguyên `B03..B07` (`D03..D07` AUTHENTICATED/ALLOW, gồm `G05/D06` của `app-other` có cùng `S01`) | Trước thu hồi cả `D01..D07` đều trả `HTTP 200`; sau commit thu hồi, chỉ `D01, D02` bị xóa khỏi `django_session` và trả `HTTP 403`; `app-other` không có marker thu hồi và cả `D03..D07` tiếp tục `AUTHENTICATED / HTTP 200` | **PASS** |

## Tổng hợp trạng thái ma trận 19 ca phiên (cập nhật 30/12/2026)

- **Đã đạt (`14 / 19` ca lá):** `A1`, `A2`, `A3`, `A4`, `A5`, `A7`, `A9b`, `A10`, `A11`, `A12`, `A13a`, `A14`, `A15`, `A16`.
- **Chưa chạy (`5 / 19` ca lá):**
  - `3` ca tương tranh hai giao dịch độc lập có barrier: `A6a`, `A6b`, `A9a`.
  - `2` ca thu hồi diện rộng theo `sub` không có `sid` (câu hỏi thiết kế về `cutoff/auth_time` còn mở): `A8`, `A13b`.

## Vệ sinh dữ liệu & Giới hạn thực tế

1. **Không rò rỉ bí mật:** Mọi kịch bản chỉ so sánh `session_key` trong bộ nhớ và xuất tham chiếu lô-gic (`D-TEMP`, `D-NEW`, `D01..D07`), không ghi cookie, `session_key` thật hay JWT ra log/tệp JSON. Toàn bộ dữ liệu probe trên PostgreSQL được dọn sạch và kiểm chứng `0` bản ghi tồn dư trong khối `finally`.
2. **Phạm vi tích hợp:** Các ca `A1`, `A2`, `A9b`, `A12` đi qua endpoint `/auth/callback/` thật của Django, kiểm tra chữ ký RS256 và claim (`iss`, `aud`, `nonce`, `sid`) qua Authlib trên PostgreSQL thật, nhưng giả lập phản hồi HTTP trao đổi mã/JWKS bằng khóa RSA tổng hợp và dùng `override_settings` cho hai issuer/client lô-gic (`KC-A`, `KC-B`, `app-lab`, `app-other`). Ca `A13a` gọi dịch vụ `create_verified_session` và `revoke_verified_sid` với giao dịch commit thật và đối chứng qua `/private/`.
3. **Không thay đổi điểm sẵn sàng (`31 / 37`):** Theo nguyên tắc đề tài, số ca kiểm chứng phiên (`14 / 19`) được báo cáo độc lập, không cộng vào phiếu chấm sẵn sàng. Tiêu chí `XT-04` trên phiếu `30/12` vẫn giữ `1 / 2` do chưa có biên bản đo thời hạn hết hạn phiên vì nhàn rỗi (*idle timeout*) tách biệt với hạn tuyệt đối 15 phút.
