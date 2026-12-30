# BẢNG TỰ KIỂM VÀ HỒ SƠ NGHIỆM THU ĐỒ ÁN N15
*Căn cứ: SRS-TTTN-N15 v0.9 (Mục 4.1), Hướng dẫn HD-TTTN-N15 (Mục 11). Đối chiếu hiện hành ngày 30/12/2026; bản ngày 27/11/2026 xem lịch sử Git.*

**Đề tài:** Đánh giá mức sẵn sàng an ninh và kiểm chứng xác thực mạnh WebAuthn/FIDO2  
**Sinh viên thực hiện:** Trần Trung Hiếu (DH52300563) và Đoàn Trịnh Hiếu (DH52300541)  
**Thời điểm cập nhật:** 2026-12-30  

Đây là bảng tự kiểm của nhóm, chưa phải kết luận nghiệm thu của giảng viên. Phiếu đối chiếu hiện hành ngày 30/12/2026 (`phieu_cham_lab_2026-12-30.csv`) đạt `31 / 37`, kế thừa điểm 15 tiêu chí từ bản 22/12 v2 và cập nhật `XT-02` sau khi đính chính căn cứ của hai phiếu ngày 22/12 (không phải một lần tăng điểm mới). Đây là điểm tự chấm lab, không phải điểm nghiệm thu của giảng viên.

---

## 1. Bảng tự kiểm tra tiêu chí nghiệm thu (SRS Mục 4.1 & HD Mục 11)

| Mã tiêu chí | Tiêu chí nghiệm thu bắt buộc | Đường dẫn bằng chứng / Kiểm thử | Trạng thái tự kiểm |
| :--- | :--- | :--- | :---: |
| **SRS 4.1-1** | Một phiếu mẫu chấm đủ bốn nhóm và ra điểm tổng đúng. Thiếu tiêu chí thì phiếu chưa hoàn thành; điểm vượt max/trống/thiếu nguồn bị từ chối. | • 81 tests readiness PASS ngày 30/12: [`offline-tests-2026-12-30/summary.txt`](../docs/validation/offline-tests-2026-12-30/summary.txt)<br>• Phiếu mẫu `29/37`: [`phieu_cham_mau_day_du.csv`](../DU_LIEU_MAU/N15_San_sang_WebAuthn/phieu_cham_mau_day_du.csv)<br>• Bốn phiếu lab: [`26/11` = 27/37](lab-scorecard/phieu_cham_lab_2026-11-26.csv), [`22/12` = 28/37](lab-scorecard/phieu_cham_lab_2026-12-22.csv), [`22/12 v2` = 31/37](lab-scorecard/phieu_cham_lab_2026-12-22-v2.csv) *(mốc trước, đã đính chính căn cứ XT-02)*, và [`30/12` = 31/37](lab-scorecard/phieu_cham_lab_2026-12-30.csv) (phiếu hiện hành, cập nhật XT-02); đầu ra CLI [`cli-output-v2.txt`](../docs/validation/scorecard-recheck-2026-12-22/cli-output-v2.txt), biên bản [`scorecard-recheck-2026-12-22/report.md`](../docs/validation/scorecard-recheck-2026-12-22/report.md) và [`scorecard-recheck-2026-12-30/xt02.md`](../docs/validation/scorecard-recheck-2026-12-30/xt02.md)<br>• Chi tiết: [`FR-01`](FR-01/README.md), [`FR-02`](FR-02/README.md), [`FR-03`](FR-03/README.md) | **[✓] CÓ BẰNG CHỨNG** |
| **SRS 4.1-2** | Đăng ký và đăng nhập passkey thành công trên realm lab. | • Flow `browser-passkey-bootstrap` (quyết định D10); kiểm kê [`20261222T102224493810Z`](../docs/validation/passwordless-preflight/20261222T102224493810Z/inspection.json)<br>• Ca V00–V06, F01–F02 ngày 22/12 (Windows) và lượt bổ sung ngày 30/12 trên Ubuntu đạt `8/8 PASS` (`V00–V07`, gồm V07 với `UV=false`, bộ xác thực ảo Edge 159): [`virtual-authenticator-2026-12-22/report.md`](../docs/validation/virtual-authenticator-2026-12-22/report.md), [`results-public.json`](../docs/validation/virtual-authenticator-2026-12-22/runs/20261230T122735Z/results-public.json)<br>• Windows Hello thật `lab-user-02` trên Chrome 21–22/12: [`retry-bug-2026-12-22/report.md`](../docs/validation/retry-bug-2026-12-22/report.md) (cập nhật sự cố 1 passkey ngày 30/12 tại [`xt02.md`](../docs/validation/scorecard-recheck-2026-12-30/xt02.md))<br>• Ca 23/11 (lịch sử): [`fr05-observed-185955.md`](../docs/validation/requirements-review-2026-11-23/fr05-observed-185955.md)<br>• Chi tiết: [`FR-04`](FR-04/README.md), [`FR-05`](FR-05/README.md) | **[✓] CÓ BẰNG CHỨNG TRONG LAB** (V00–V07 đạt 8/8 trên bộ ảo CDP Ubuntu ngày 30/12; kết quả V07 ngày 22/12 giữ làm lịch sử; lỗi *Try again* mới có cách tránh) |
| **SRS 4.1-3** | Có dòng bằng chứng thành công và dòng thất bại trong Sổ bằng chứng. | • Sổ 124 dòng, 10 lượt pull (lượt cuối 22/12 bằng tài khoản dịch vụ chỉ đọc): [`so_bang_chung.csv`](ledger/so_bang_chung.csv), [`pull-log.jsonl`](ledger/pull-log.jsonl)<br>• Phân loại `evidence_class`: 6 đăng ký, 45 đăng nhập passkey, 19 lỗi WebAuthn ([`apps/ledger/README.md`](../apps/ledger/README.md))<br>• Ca bấm Hủy thật: [`ledger-2026-11-23/report.md`](../docs/validation/ledger-2026-11-23/report.md) mục C, [`cancel-event-1416.md`](../docs/validation/callback-recovery-2026-11-23/cancel-event-1416.md)<br>• 25 unit test `apps/ledger` PASS ngày 30/12<br>• Chi tiết: [`FR-06`](FR-06/README.md), [`FR-07`](FR-07/README.md) | **[✓] CÓ BẰNG CHỨNG** (không suy mọi dòng lỗi là bấm Hủy) |
| **SRS 4.1-4** | Rà soát kho dữ liệu không thấy khóa riêng. | • Rà lại 21/12: 73 cột schema, 70 tệp xuất, log Keycloak 484 dòng và Caddy 388 dòng, 0 marker; 5/25 session `BadSignature`: [`live-smoke-2026-12-21/report.md`](../docs/validation/live-smoke-2026-12-21/report.md), [`fr08-rerun/`](../docs/validation/live-smoke-2026-12-21/fr08-rerun/)<br>• Đợt 23/11 (lịch sử): [`fr08-2026-11-23/report.md`](../docs/validation/fr08-2026-11-23/report.md)<br>• Chi tiết: [`FR-08`](FR-08/README.md), [`NFR-04`](NFR-04/README.md) | **[~] ĐÃ RÀ CÓ GIỚI HẠN** |
| **Chung-01** | README dựng lại được trên máy sạch, có phiên bản công cụ thực dùng; README hướng dẫn đăng ký, đăng nhập và mở một dòng bằng chứng (NFR-03). | • Bảng phiên bản và hướng dẫn 9 bước (cập nhật theo D10 ngày 22/12 và bổ sung ghi chú Linux ngày 30/12): [`README.md`](../README.md)<br>• Video giữa kỳ 27/11 (flow cũ): [`demo_giua_ky_N15.mp4`](../docs/reports/demo_giua_ky_N15.mp4)<br>• Lượt triển khai chạy lại `V00–V07` trên máy ảo Ubuntu (30/12): [`virtual-authenticator-2026-12-22/report.md`](../docs/validation/virtual-authenticator-2026-12-22/report.md)<br>• Chi tiết: [`NFR-03`](NFR-03/README.md) | **[⏳] CHƯA XÁC NHẬN** trọn 12 bước dựng sạch sau D10 |
| **Chung-02** | Ma trận truy vết đầy đủ mọi yêu cầu FR-01…FR-08, NFR-01…NFR-04, IF-01…IF-04, DR-01…DR-04. | • [`docs/truy_vet.csv`](../docs/truy_vet.csv) đủ 20 mã, cập nhật bằng chứng tháng 12 ngày 30/12 | **[✓] ĐỦ 20 MÃ** |
| **Chung-03** | Không có bí mật, dữ liệu thật hay địa chỉ hệ thống đang vận hành trong repo (NFR-01, NFR-02). | • Rà tĩnh 23/11: [`nfr01-02-2026-11-23/report.md`](../docs/validation/nfr01-02-2026-11-23/report.md)<br>• Kiểm kê cấu hình 22/12: [`20261222T102224493810Z`](../docs/validation/passwordless-preflight/20261222T102224493810Z/inspection.json)<br>• Rà 70 tệp xuất ngày 21/12, `flagged_paths=[]`<br>• Chi tiết: [`NFR-01`](NFR-01/README.md), [`NFR-02`](NFR-02/README.md) | **[✓] ĐÃ RÀ** (cần rà lại gói nộp tại thời điểm bàn giao) |

---

## 2. Danh mục 16 hồ sơ bằng chứng mẫu (Fixture 29/37 — phân biệt với phiếu lab thực)

*Lưu ý: 16 tệp `CH-01.md`…`NK-04.md` dưới đây vẫn giữ vai trò dữ liệu minh chứng giả lập (DRAFT FIXTURE) phục vụ kiểm thử thuật toán tính điểm `29/37` của [`phieu_cham_mau_day_du.csv`](../DU_LIEU_MAU/N15_San_sang_WebAuthn/phieu_cham_mau_day_du.csv). Đối chiếu bằng chứng thực tế của cụm lab hiện tại để phục vụ chấm điểm được tách riêng tại [`evidence/lab-scorecard/ghi_chu_tieu_chi.md`](lab-scorecard/ghi_chu_tieu_chi.md).*

### Miền 1: Cấu hình an toàn (`cau_hinh` — mẫu 8/10 điểm)
- [x] [evidence/CH-01.md](CH-01.md)
- [x] [evidence/CH-02.md](CH-02.md)
- [x] [evidence/CH-03.md](CH-03.md)
- [x] [evidence/CH-04.md](CH-04.md)

### Miền 2: Quản lý vá lỗi (`va_loi` — mẫu 8/9 điểm)
- [x] [evidence/VA-01.md](VA-01.md)
- [x] [evidence/VA-02.md](VA-02.md)
- [x] [evidence/VA-03.md](VA-03.md)
- [x] [evidence/VA-04.md](VA-04.md)

### Miền 3: Xác thực an toàn (`xac_thuc` — mẫu 8/10 điểm)
- [x] [evidence/XT-01.md](XT-01.md)
- [x] [evidence/XT-02.md](XT-02.md)
- [x] [evidence/XT-03.md](XT-03.md)
- [x] [evidence/XT-04.md](XT-04.md)

### Miền 4: Quản lý nhật ký (`nhat_ky` — mẫu 5/8 điểm)
- [x] [evidence/NK-01.md](NK-01.md)
- [x] [evidence/NK-02.md](NK-02.md)
- [x] [evidence/NK-03.md](NK-03.md)
- [x] [evidence/NK-04.md](NK-04.md)
