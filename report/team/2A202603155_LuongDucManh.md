# Báo cáo cá nhân Day 22 OMS — Lương Đức Mạnh (`2A202603155`)

## Phần việc phụ trách

- **Vai trò:** Trưởng nhóm / Reviewer / QC Lead (Vai E — Nhóm 0775 · K5-L2 · Ca sáng `class-a`, GitHub: `ldmanh610`).
- **Phạm vi phụ trách:**
  - Khởi tạo fork public `https://github.com/ldmanh610/K5-L2-DAY22-Nhom0775-OMS`, mời 4 thành viên (`hungtun`, `NTT19`, `manhtotbung`, `MTrang0702`), cài môi trường `.venv`, xác minh starter (`pytest` 33/33 pass, `preflight` OK), cài gói ca sáng `class-a-student` (`install-pack`, 20 ảnh `d22_wa01.jpg`–`d22_wa20.jpg`) và giữ nguyên `qc/pack_manifest.jsonl`.
  - Chủ trì calibration trên 4 ảnh `d22_c01.jpg`–`d22_c04.jpg`, lập kế hoạch chia việc cho 5 thành viên, tạo 4 task CVAT (`class-a-Nhom0775-OMS`, `Pose`, `OMS-R2`, `Pose-R2`), và kiểm tra sớm `data/prelabels/work_noisy.xml` (phát hiện 3 ERROR + 1 REVIEW) để gửi riêng cho thành viên C.
  - Xây dựng công cụ Bonus chỉ đọc **`src/oms_qc_suite`** (`iaa.py`, `geom_qc.py`, `report_html.py`, `xml_merge.py`, `cli.py`) cùng bộ unit test `src/tests/test_oms_qc_suite.py` (7/7 pass, 0 hồi quy trên 33/33 test starter).
  - Gộp an toàn các lát cắt XML của A, B, C vào `exports/before/{oms.xml,pose.xml}` và `exports/after/{oms.xml,pose.xml}`, chạy pipeline `normalize` / `check` / `compare` / `strip-metadata` / `verify-submission`, đối chiếu & phân xử bản độc lập R2 của D, hoàn thiện `TEAM.md`, `qc/qc_form.csv`, `qc/review_log.csv` và gắn tag `day22-submission`.

## Đóng góp và kiểm chéo

- **Soát mắt 20/20 ảnh & kiểm tra vòng Before → After:**
  - Gộp toàn bộ 20 ảnh OMS + 8 ảnh Pose: lượt `before` có `36` box, `10` skeleton, **`3 ERROR`** (`E_SEAT_LAYOUT` `d22_wa11.jpg`, `E_SCHEMA` thiếu `belt` ở `d22_wa12.jpg` và `d22_wa19.jpg`) và **`4 REVIEW`** (`R_CHILD_REVIEW_FLAG` ở `wa04`, `wa05`, `wa08` và `R_DUP_SEAT` ở `wa14`).
  - Sau khi review và A/B/C sửa trên CVAT: lượt `after` có `41` box (`20 person` gồm `12 adult` + `8 child`; `15 child_seat` gồm `7` ghế trống; `6 item`), `8` skeleton `IN_SCOPE`, **`0 ERROR`** (`--fail-on-confirmed-errors` exit `0`), **`0 R_CHILD_REVIEW_FLAG`**, chỉ còn đúng `8 R_PENDING` trên 8 box trẻ em đã xác nhận.
- **Đối chiếu & phân xử bản độc lập R2 của D (Trang) bằng `src.oms_qc_suite full-audit`:**
  - **OMS (5 ảnh chung `wa08, wa11, wa13, wa15, wa17` — 14 cặp box):** `Box F1 = 1.0000` (`14/0/0`), `Mean IoU = 0.9650`, `label/seat/age` đồng thuận **`100%` (κ = `1.0000`)**, **`0` Critical Child Alerts**.
  - **Pose 17 (3 ảnh chung `wa08, wa13, wa20` — 4 cặp skeleton):** `Mean OKS = 0.9710`, `PCK@5px (visible) = 69.0%` (`n=58`), `0` nghi đảo trái/phải.
- **Các ca phân xử tiêu biểu đã giải quyết:**
  1. **`d22_wa11.jpg` (`S5` adult — `belt` R1 `unknown` vs R2 `not_fastened`):** Mở ảnh thấy người lớn quay ngang cúi sâu sang phải, vùng ngực không quan sát trực diện → chốt giữ R1 `belt=unknown` theo nguyên tắc bảo thủ khi thiếu bằng chứng.
  2. **`d22_wa13.jpg` (`S5` túi hồng `item` — IoU R1 vs R2 = `0.8335`):** Mở ảnh thấy túi có quai tối màu vươn sang trái → chốt giữ box R1 (`xtl=535`) ôm đủ quai túi.
  3. **`d22_wa04.jpg` (`S3` trẻ — `X_POSE_BONE_OUTLIER` right_arm ratio `5.66×`):** Kiểm tra trực tiếp ảnh thấy cẳng tay phải-ảnh của trẻ vươn thẳng về phía ống kính (foreshortening 2D) → xác nhận nhãn Pose của A là đúng (ghi nhận `false_positive` thực nghiệm trong phân tích giới hạn Bonus).
  4. **`d22_wa08.jpg` (`S5` người lớn — Pose J14/J15 chênh 77–85 px giữa B và D):** Ghi nhận `confirmed` trong `qc/review_log.csv` do B đặt gối cao ở giữa đùi trong khi D đặt sát mép dưới ảnh.

## Bằng chứng

- **Hồ sơ nhóm & QC:** [TEAM.md](../../TEAM.md), [pack_manifest.jsonl](../../qc/pack_manifest.jsonl), [qc_form.csv](../../qc/qc_form.csv), [review_log.csv](../../qc/review_log.csv), [group_report.md](group_report.md).
- **XML nộp bài (đã `strip-metadata`):** `exports/before/oms.xml`, `exports/before/pose.xml`, `exports/after/oms.xml`, `exports/after/pose.xml`.
- **Công cụ Bonus & kiểm thử:** [src/README.md](../../src/README.md), `src/oms_qc_suite/` (`iaa.py`, `geom_qc.py`, `report_html.py`, `xml_merge.py`, `cli.py`), `src/tests/test_oms_qc_suite.py` (`7/7 PASS`, `33/33` starter tests PASS).
- **Ảnh & mã annotation tiêu biểu:** `d22_wa03.jpg` (`S3` `OUT_OF_SCOPE`), `d22_wa04.jpg` (`7fceb871ac636a18-b1`/`-p1`), `d22_wa05.jpg` (`ccd364e53932983f-b1`, `mean_luma=10.3`), `d22_wa08.jpg` (`2e0451039b057f52-b1`/`-b2`/`-p1`), `d22_wa11.jpg` (`865da63d190cf090-b1`/`-b2`), `d22_wa13.jpg` (`a227a59d85cedf62-b2`/`-b3`), `d22_wa14.jpg` (`16596c5ce08d9d01-b1`).
