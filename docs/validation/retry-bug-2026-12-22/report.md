# Lỗi "Something went wrong → Try again" khi đăng nhập passkey — khoanh vùng 22/12/2026

Trạng thái trước đó: `DEFERRED_OPEN` (tạm hoãn theo yêu cầu người dùng ngày 23/11). Trạng thái sau lượt này: **đã khoanh vùng, chưa xác nhận nguyên nhân, chưa sửa**.

## Mô tả của người dùng

Với `lab-user-01` trên Edge: đăng nhập bằng passkey bình thường; sau khi đăng xuất và đăng nhập lại, hộp thoại Windows hiện cửa sổ chọn khóa → chọn đúng passkey → nhập đúng PIN → "Something went wrong" → Try again → lần hai vào được `/private/`.

## Dữ liệu

**Sổ bằng chứng** (`evidence/ledger/so_bang_chung.csv`, 105 dòng tại pull 17:35:32Z ngày 21/12): Keycloak ghi lỗi thành `LOGIN_ERROR not_allowed` kèm `webauthn_error = webauthn-error-api-not-allowed`, tức trình duyệt trả `NotAllowedError` trước khi gửi assertion. Có 13 lần mẫu "NotAllowedError rồi `lab-user-01` đăng nhập thành công sau 10 s – 6 phút" từ 22/11 đến 21/12, với cả ba credential passwordless. Lần gần nhất: `16:52:34Z` lỗi → `16:52:44Z` thành công bằng `GK-passkey` (ngày 21/12, UTC).

Sổ không phân biệt được lỗi này với thao tác bấm Cancel (cùng mã lỗi). Một số dòng FR-07 lịch sử có thể là lỗi này, không phải Cancel.

**Passkey trên máy** (`tmp/webauthn-virtual/list_platform_passkeys.py`, gọi `WebAuthNGetPlatformCredentialList` của `webauthn.dll` API v9, chỉ đọc siêu dữ liệu, 22/12 khoảng 01:00 UTC+7):

| Credential ID (đầu) | User | Nơi lưu trên máy | Keycloak / sổ |
| --- | --- | --- | --- |
| `RB1PYh3L…` | lab-user-01 | Windows Hello | Credential loại `webauthn` (2FA của flow mật khẩu cũ, 16–19/11); không thuộc flow passwordless |
| `dndRW6XS…` | lab-user-01 | **Không có trên máy** | Passwordless "Passkey (Default Label)", đăng ký 22/11, dùng lần cuối 23/11 02:34Z |
| `gGCUOjoW…` | lab-user-01 | Microsoft Password Manager | Passwordless "Edge-Passkey", đăng ký 23/11 02:47Z |
| `5DEAhcI4…` | lab-user-01 | Microsoft Password Manager | Passwordless "GK-passkey", đăng ký 27/11 |
| `v4blDAZI…` | lab-user-02 | Microsoft Password Manager | Đăng ký bằng Chrome lúc khoảng 00:49 UTC+7 ngày 22/12; chưa có trong sổ (cần pull) |

**Quan sát đối chứng (người dùng, 22/12 khoảng 00:49–00:50 UTC+7, Chrome):** `lab-user-02` có đúng 1 passkey, cũng lưu ở Microsoft Password Manager; đăng xuất rồi đăng nhập lại không gặp lỗi.

## Diễn giải

- Keycloak liệt kê cả ba credential passwordless của `lab-user-01` khi yêu cầu assertion, trong đó `dndRW6XS…` không còn trên máy. Credential này ngừng được dùng 13 phút trước khi `Edge-Passkey` được tạo, nên có thể đã bị thay thế trong Microsoft Password Manager. Đây là giả thuyết đứng đầu (H2), chưa chứng minh là nguyên nhân.
- Giả thuyết "do Microsoft Password Manager" (H1) yếu đi vì `lab-user-02` dùng cùng nơi lưu mà không lỗi. Khác biệt trình duyệt (Edge so với Chrome) chưa được tách.

## Phép thử của người dùng (22/12, sau khoảng 01:00 UTC+7, Edge, `lab-user-01`)

| Bước | Credential passwordless còn trên Keycloak | Observed (người dùng mô tả) |
| --- | --- | --- |
| 1. Xóa `Passkey (Default Label)` `dndRW6XS…` (không còn trên máy) | `Edge-Passkey`, `GK-passkey` (cả hai có trên máy, cùng ở Microsoft Password Manager) | Vẫn lỗi khi chọn passkey đầu tiên trong cửa sổ chọn khóa |
| 2. Xóa thêm một passkey, chỉ giữ 1 | 1 credential | Đăng nhập lại 2 lần liên tiếp không lỗi |

Kiểm lại máy sau phép thử: cả `gGCUOjoW…` và `5DEAhcI4…` vẫn nằm trong Microsoft Password Manager (xóa trên Keycloak không xóa trên máy).

Sổ bằng chứng (pull 18:56:20Z, service account) xác nhận credential được giữ là `GK-passkey` `5DEAhcI4…`: `17:58:47Z` `LOGIN_ERROR not_allowed` (lần thử còn hai passkey), sau đó `17:59:10Z` và `17:59:26Z` đăng nhập thành công bằng `5DEAhcI4…`, `uv=true`, không có lỗi xen giữa. `Edge-Passkey` `gGCUOjoW…` đã bị xóa trên Keycloak nhưng còn trên máy; nên xóa nốt trong Windows Settings → Accounts → Passkeys.

Đối chứng `lab-user-02` (Chrome, Windows Hello lưu ở Microsoft Password Manager): đăng ký `17:50:15Z` credential `v4blDAZI…`, sau đó 4 lần đăng nhập passkey `uv=true` (`17:50:42Z`, `17:50:58Z`, `17:54:37Z`, `17:55:04Z`), không có `LOGIN_ERROR` nào.

## Kết luận hiện tại

- Credential "ma" `dndRW6XS…` **không phải nguyên nhân duy nhất**: bỏ nó đi vẫn lỗi.
- Lỗi xuất hiện khi Keycloak cho phép từ hai passkey trở lên của cùng user và các passkey đó nằm cùng Microsoft Password Manager (Windows hiện cửa sổ chọn khóa). Chỉ một passkey thì không lỗi (`lab-user-01` sau bước 2; `lab-user-02` trên Chrome).
- Lỗi xảy ra trước khi trình duyệt gửi assertion cho Keycloak (`NotAllowedError`), nên nằm ở tầng Windows/Microsoft Password Manager, ngoài mã ứng dụng và cấu hình flow. Chưa xác định cơ chế cụ thể, chưa tách yếu tố trình duyệt (Edge/Chrome) với trường hợp hai passkey.
- Cách tránh trong lab: mỗi user chỉ giữ một passkey passwordless trên Keycloak cho mỗi nơi lưu; khi đăng ký passkey mới, xóa credential cũ trên Keycloak và trong Windows Settings → Accounts → Passkeys.

Trạng thái: **đã có cách tránh, nguyên nhân gốc thuộc môi trường, chưa xác nhận**. Không ghi là đã sửa.
