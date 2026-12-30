# Kiểm chứng bổ sung ba ca quản lý phiên ngày 30/12/2026

## Phạm vi và kết quả tổng hợp

Mục 6.3.3 của báo cáo cuối kỳ ghi nhận **17/19 ca đạt**. Hai ca A8 và A13b chưa chạy. [Bảng đối chiếu 19 ca](status-19.csv) phân biệt trạng thái trong đặc tả tại thời điểm chạy với kết quả bổ sung.

- Chín ca đã có biên bản trước đó gồm A3, A4, A5, A7, A10, A11, A14, A15 và A16.
- [Đợt năm ca trên Windows](../session-5cases-2026-12-30/report.md) bổ sung A1, A2, A9b, A12 và A13a.
- Đợt này bổ sung A6a, A6b và A9a. Mỗi ca chỉ tính một lần dù được thực hiện hai lượt.

Tổng số ca phiên được báo cáo riêng với 145 kiểm thử ngoại tuyến, các ca HTTP, bộ xác thực ảo và điểm sẵn sàng 31/37.

## Môi trường và phương pháp

Mã nguồn ứng dụng tại commit `8b863d02cb344914cd455600683e2165f729b059`. Mỗi lượt sử dụng một cơ sở dữ liệu trống, chạy migration rồi tạo cơ sở dữ liệu thử của Django. Hai container Linux trên Docker Desktop chỉ chia sẻ mạng loopback riêng, không mở cổng ra máy chủ và không gắn ổ dữ liệu của lab chính. Python 3.12.16, Django 5.2.19, psycopg 3.3.9, PostgreSQL 17.12, mức cô lập READ COMMITTED.

Đặc tả tại [session-mapping-cases.yaml](../../../tests/fixtures/session-mapping-cases.yaml) quy định điểm đồng bộ trước khóa ghi. Mỗi ca dùng TransactionTestCase, hai kết nối ghi riêng và một kết nối quan sát. Hai tác vụ cùng dừng trước khóa ghi. Tác vụ sau chỉ tiếp tục khi đã quan sát kết quả của tác vụ trước. Các lượt kiểm tra đọc lại dữ liệu sau giao dịch và yêu cầu mới tới trang riêng bằng Django test client.

Lượt 1 từ 22:52:39 đến 22:52:52 và lượt 2 từ 22:53:00 đến 22:53:12 theo giờ Việt Nam. Cả hai lượt đều xác nhận đã dọn container tạm.

## Đối chiếu

| Ca | Kỳ vọng | Quan sát ở cả hai lượt | Kết quả |
|---|---|---|---|
| A6a | Phiên vừa tạo không còn hiệu lực sau khi đăng xuất hoàn tất. | Callback hoàn tất trước. Đăng xuất thu hồi nhóm và liên kết, xóa phiên khỏi kho Django. Cả hai yêu cầu tới trang riêng nhận 403. | Đạt |
| A6b | Nếu đăng xuất hoàn tất trước, callback đang chờ không được cấp phiên. | Dấu thu hồi được giữ nguyên. Giao dịch callback bị từ chối và hoàn tác. Không có liên kết hoạt động. Cả hai yêu cầu nhận 403. | Đạt |
| A9a | Ghi nhận thu hồi ngay cả khi nhóm chưa được tạo. Phiên mới có SID khác vẫn đăng nhập được. | Không tạo nhóm hoạt động cho S01. Hai yêu cầu liên quan S01 nhận 403. Ca đối chứng S02 đăng nhập thành công và nhận 200 ở trang riêng. | Đạt |

Trong [lượt 1](run-1.json) và [lượt 2](run-2.json), xem `checks.session_checks` để đối chiếu `expected`, `observed`, `protected_http` và `trace` theo từng ca. `checks.fixture_status` ghi trạng thái đầu vào trước khi chạy. `checks.transactions` chỉ là kiểm tra hạ tầng trên bảng phụ.

## Giới hạn

Ngữ cảnh sau xác minh OIDC dùng dữ liệu tổng hợp theo đặc tả. Callback và xử lý phiên chạy bằng mã Django hiện có. Lượt này không gọi Keycloak, không xác minh chữ ký token, trình duyệt hoặc thiết bị WebAuthn. Hai thứ tự giao dịch có kiểm soát không bao phủ mọi cách xen kẽ. Kết quả này chưa xác nhận NFR-03 trên máy sạch.

Codex hỗ trợ viết và chạy các kiểm thử bổ sung, đối chiếu kết quả và cập nhật báo cáo. Dữ liệu đối chiếu không chứa mật khẩu, token hoặc mã phiên Django.

## Dấu vết nguồn

- SHA-256 của đặc tả ban đầu: `72fc406d5d3b299d19ad29a6baa5abe7c55833883e4a1c10e7632cf50e2d34b8`
- SHA-256 của mô-đun kiểm thử bổ sung: `b9e3deb8427505165c423dab1261e12b60e12879688497e9b20ec1d12a05cfbb`
- SHA-256 của danh mục tệp đưa vào môi trường thử: `697b52f0429b0755e279618fd6f4284d6dd5c08d14570afe8841fa8eeba02014`
