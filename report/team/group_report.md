# Báo cáo nhóm Day 22 OMS — Nhóm 0775 (K5-L2)

## Seat map và bộ dữ liệu

- **Lớp, ca học & mã gói đề:** Lớp **K5-L2**, **Ca sáng (`class-a`)**, mã gói **`class-a-student`** (20 ảnh bài làm `d22_wa01.jpg`–`d22_wa20.jpg`, kích thước `960×640`, đã xác thực SHA-256 qua `oms_lab install-pack` và giữ nguyên [qc/pack_manifest.jsonl](../../qc/pack_manifest.jsonl)).
- **Phạm vi dữ liệu:**
  - **Calibration (4 ảnh, không nộp):** `d22_c01.jpg`–`d22_c04.jpg` dùng thống nhất seat map, trẻ em, ghế trống, dây an toàn và quy tắc tăng sáng trên CVAT.
  - **OMS (20 ảnh):** 10 ảnh trống (`d22_wa01`–`wa10`) + 10 ảnh sửa từ prelabel có lỗi `work_noisy.xml` (`d22_wa11`–`wa20`).
  - **Pose 17 (8 ảnh):** `d22_wa01, wa03, wa04, wa05, wa08, wa09, wa13, wa20`.
  - **Gán độc lập lần 2 (R2):** 5 ảnh OMS (`wa08, wa11, wa13, wa15, wa17`) và 3 ảnh Pose (`wa08, wa13, wa20`) do thành viên D thực hiện độc lập từ ảnh trống trên task riêng.
- **Seat map áp dụng (`config/seat_maps/zoe_rear.json`, ID `zoe_rear_v1`):** Camera nhìn băng ghế sau xe **Renault Zoe**:
  - `S1` (ghế lái) và `S2` (ghế phụ hàng trước): **`not_present`** — không nhìn thấy, cấm gán.
  - `S3` (trái ảnh), `S4` (giữa băng sau), `S5` (phải ảnh): **`observable`** — gán theo vị trí **hông** trên bệ ghế (trong bộ `class-a`, cả 41 box nằm ở `S3` = 25 và `S5` = 16; `S4` để trống hợp lệ).
- **Nguồn & giấy phép dữ liệu:** Bộ ảnh tổng hợp render **SVIRO** (DFKI, `capture_kind=synthetic`, `subject_kind=synthetic_person`), giấy phép **CC BY-NC-SA 4.0** (chi tiết tại `data/licenses/SVIRO.md`). Toàn bộ 20 ảnh JPEG của gói lớp, `work_noisy.xml` và thông tin tài khoản được giữ cục bộ ngoài fork public; cả 4 file XML nộp đã được xóa khối `<meta>` bằng `oms_lab strip-metadata`.

---

## Before/after và ca khó

### 1. So sánh tổng hợp lượt `before` → `after` (`reports/compare/compare.json`)

| Chỉ số | `exports/before` | `exports/after` | Ghi chú thay đổi |
|---|---:|---:|---|
| Số ảnh OMS / Pose | `20 / 8` | `20 / 8` | Đủ 100% phạm vi manifest `class-a-student` |
| Tổng số box OMS (`n_boxes`) | `36` | `41` | Bổ sung đủ box bị sót trong `work_noisy.xml` (ghế trẻ trống, trẻ em, item) & xóa 1 box trùng ở `wa14` |
| Tổng số skeleton Pose (`n_poses`) | `10` | `8` | Gỡ 2 skeleton `OUT_OF_SCOPE` (`wa03 S3`, `wa05 S3`), giữ nguyên box OMS |
| Số lỗi cấu trúc (`n_error`) | **`3`** | **`0`** | Sửa sạch `E_SEAT_LAYOUT` (`wa11`) và 2 lỗi `E_SCHEMA` thiếu `belt` (`wa12`, `wa19`) |
| Số cờ xem lại (`n_review`) | `4` *(3 `R_CHILD_REVIEW_FLAG`, 1 `R_DUP_SEAT`)* | `8` *(8 `R_PENDING`)* | 100% `8/8` box `age=child` đã bật `can_review=true` (`0 R_CHILD_REVIEW_FLAG`, `0 R_DUP_SEAT`, `0 R_BELT_OCC`) |

**Phân bố bản cuối `exports/after/oms.xml` (41 box):** `20 person` (`12 adult`, `8 child` đều có `can_review=true`), `15 child_seat` (trong đó **`7` ghế trẻ trống**: `wa06 S3`, `wa07 S3`, `wa09 S3`, `wa16 S5`, `wa17 S5`, `wa18 S5`, `wa20 S3`), `6 item` (`wa10 S3/S5`, `wa12 S5`, `wa13 S5`, `wa16 S3`, `wa19 S3`; cạnh ngắn `186.3–241.0 px`). Dây an toàn trên 20 `person`: `16 not_fastened`, `4 unknown` (`wa11 S5`, `wa12 S3`, `wa18 S3`, `wa19 S5`), `0 fastened`.

### 2. Đối chiếu bản độc lập R1 vs R2 (công cụ Bonus `src.oms_qc_suite full-audit`)

- **OMS (5 ảnh chung `wa08, wa11, wa13, wa15, wa17` — 14 cặp box ghép bằng Hungarian Optimal Matching):**
  - `Box F1 = 1.0000` (`14 matched / 0 R1-only / 0 R2-only`) · **`Mean IoU = 0.9650`** (median `0.9754`, `13/14` box ≥ `0.85`).
  - **Đồng thuận thuộc tính:** `label` = **100%** (κ = `1.0000`), `seat` = **100%** (κ = `1.0000`), `age` = **100%** (κ = `1.0000`, **`0` Critical Child Alerts**), `belt` = `87.5%` (7/8 khớp), `can_review` = `75.0%` (κ = `0.5000`), `occluded` = `42.9%`.
- **Pose 17 (3 ảnh chung `wa08, wa13, wa20` — 4 cặp skeleton):**
  - `Matched = 4/4` · **`Mean OKS = 0.9710`** (`wa08 S3: 0.9690`, `wa08 S5: 0.9441`, `wa13 S3: 0.9797`, `wa20 S5: 0.9911`) · `Joint State Agreement = 88.2%` (κ = `0.5904`) · `PCK@5px (visible) = 69.0%` (`n=58`) · `0` nghi đảo trái/phải.
- **Cách Reviewer (E) phân xử các bất đồng chính:**
  1. `d22_wa11.jpg` (`865da63d190cf090-b2`, `S5` adult — `belt`: R1 `unknown` vs R2 `not_fastened`): Người lớn cúi quay ngang về phải, không thấy trực diện vùng ngực → giữ **R1 (`unknown`)** theo nguyên tắc bảo thủ khi thiếu bằng chứng.
  2. `d22_wa13.jpg` (`a227a59d85cedf62-b3`, `S5` túi hồng `item` — IoU = `0.8335`): R1 (`xtl=535`) ôm trọn quai túi tối màu bên trái, R2 (`xtl=572`) cắt hụt quai → giữ **R1**.
  3. `d22_wa08.jpg` (`S5` adult) & `d22_wa15.jpg` (`S3` adult — `can_review`: R1 `false` vs R2 `true`): Không phải ca nghi trẻ → giữ **R1 (`false`)**.
  4. `d22_wa11, wa13, wa15, wa17` (`occluded`: R1 `true` vs R2 `false`): Các box chạm biên khung hình (`x=0/959`, `y=639`) bị cắt phần thân/ghế → giữ **R1 (`occluded=true`)**.
  5. `d22_wa08.jpg` (`2e0451039b057f52-p1`, `S5` adult — Pose gối `J14/J15`): Ghi nhận chênh lệch vị trí đầu gối giữa B (`y=536–556`) và D (`y=613–627`, gần mép ảnh hơn) trong `qc/review_log.csv` (`status=confirmed`) để minh bạch hạn chế chấm khớp vùng tối/sát biên.

### 3. Ca khó & trường hợp Pose chưa đủ scope (`OUT_OF_SCOPE`)

- **Ảnh cabin cực tối:** Bộ đo độ sáng `X_DARK_IMAGE_RISK` ghi nhận 17/20 ảnh có `mean_luma < 35`, đặc biệt tối sâu ở `d22_wa05.jpg` (`10.3`), `d22_wa12.jpg` (`12.8`), `d22_wa16.jpg` (`15.0`), `d22_wa09.jpg` (`15.8`) — cả nhóm phải tăng Brightness/Contrast trên CVAT để không bỏ sót trẻ sơ sinh (`wa05 S3`) và ghế trẻ trống (`wa09 S3`, `wa16 S5`).
- **2 ca Pose `OUT_OF_SCOPE` (giữ nguyên box OMS, đã gỡ skeleton ở bản cuối):**
  1. **`d22_wa03.jpg` (`9a8d59567e9aa209-b1`, người lớn `S3`):** Cúi gập úp mặt xuống mép trái khung hình; cả 5 mốc đầu (`ID 1–5`) đều `outside`, không thỏa điều kiện có ≥ 1 mốc đầu `visible`/`occluded` → `OUT_OF_SCOPE`. Chỉ giữ skeleton `IN_SCOPE` cho người `S5` (`9a8d59567e9aa209-p1`).
  2. **`d22_wa05.jpg` (`ccd364e53932983f-b1`, trẻ sơ sinh `S3`):** Nằm ngửa trong nôi quay ngược chìm trong bóng tối (`mean_luma=10.3`); toàn bộ mốc đầu (`ID 1–5`) khuất tối hoàn toàn (`outside`) → `OUT_OF_SCOPE`. Giữ nguyên box `person` (`age=child`, `can_review=true`) và `child_seat` trong `oms.xml`.
- **1 ca Pose sát biên đạt `IN_SCOPE`:** `d22_wa09.jpg` (`bfbfd55b1e3ce714-p1`, người lớn `S5`) cúi sát mép phải nhưng vẫn thấy tai trái ảnh (`ID 5` `visible`) cùng tổng `7/17` điểm `visible` (`1 occluded`, `9 outside`) → đủ tiêu chí `IN_SCOPE`.

---

## QC và quyết định bàn giao

- **Bằng chứng QC:** Đã hoàn thiện đầy đủ 8/8 mục trong [qc/qc_form.csv](../../qc/qc_form.csv) và 20 dòng vết kiểm toán (lỗi `before`, xác nhận 8 `R_PENDING` trẻ em, sửa seat Pose, phân xử R1–R2 và review chéo C→A trên `d22_wa05.jpg`) trong [qc/review_log.csv](../../qc/review_log.csv).
- **Quyết định đề xuất:** **`Release`** *(có kèm ghi chú minh bạch về giới hạn dữ liệu và 1 ca lệch vị trí gối J14/J15 ở `d22_wa08.jpg` S5)*:
  - **Căn cứ định lượng:** Bản cuối đạt **`0 ERROR`** schema/layout/bbox/pose (`oms_lab check --fail-on-confirmed-errors` exit `0`), **`0 R_CHILD_REVIEW_FLAG`**, 8/8 box trẻ đều có `can_review=true` kèm bằng chứng ảnh; đối chiếu độc lập R1 vs R2 đạt `Box F1 = 1.0000`, `Mean IoU = 0.9650`, `label/seat/age` đạt **`100%`** (vượt ngưỡng `≥ 98%`, tỷ lệ lỗi ước lượng `≤ 5%`), `0` bỏ sót trẻ, `Pose Mean OKS = 0.9710`, và đủ 8/8 mục bằng chứng Phiếu QC 4.
  - **Giới hạn & lưu ý trung thực:** (1) Dữ liệu là ảnh render tổng hợp SVIRO (`real_child_support = 0`), chưa thay thế cho kiểm định hành khách thật trong cabin thực tế; (2) Gold của lớp chưa có nhãn `belt` đã duyệt (`belt_adjudicated = false`), nên độ tin cậy `belt` dựa trên kiểm mắt của nhóm trong `qc/qc_form.csv` câu 5; (3) Đồng thuận R1–R2 đo tính nhất quán giữa 2 người gán, không thay thế bước đối chiếu gold riêng của Coach.

---

## Phân công và lệnh chạy lại

- **Danh sách & đóng góp 5 thành viên:** Xem [TEAM.md](../../TEAM.md) và 5 báo cáo cá nhân:
  - [2A202603155_LuongDucManh.md](2A202603155_LuongDucManh.md) *(Vai E — Trưởng nhóm / Reviewer / QC Lead / Bonus `src/oms_qc_suite`)*
  - [2A202603087_PhamHuuHung.md](2A202603087_PhamHuuHung.md) *(Vai A — OMS `wa01–wa05` + Pose Job 1)*
  - [2A202603038_NguyenThanhTai.md](2A202603038_NguyenThanhTai.md) *(Vai B — OMS `wa06–wa10` + Pose Job 2)*
  - [2A202603148_DoPhuongManh.md](2A202603148_DoPhuongManh.md) *(Vai C — Sửa prelabel OMS `wa11–wa20`)*
  - [2A202603107_NguyenThiMinhTrang.md](2A202603107_NguyenThiMinhTrang.md) *(Vai D — Gán độc lập R2 + Report Lead)*
- **Công cụ Bonus của nhóm (`src/`):** Bộ công cụ chỉ đọc tổng hợp gồm `src/oms_qc_suite/` (Vai E — Hungarian IAA, Cohen's κ, Krippendorff's α, COCO OKS, Dashboard HTML/SVG 0 byte ảnh nhúng, 6 luật `X_*`, `merge-xml`) và `src/iaa_oms_pose.py` + `src/extra_qc.py` (Vai A — IAA greedy, `X_POSE_NO_PERSON_BOX`, `X_CLIPPED_NOT_OCCLUDED`, `X_DARK_IMAGE_HINT`). Thực nghiệm trên 20 ảnh `class-a` giúp bắt sớm 3 lỗi `X_POSE_NO_PERSON_BOX` (`wa08`/`wa09`), lỗi đảo trái/phải `wa05`, độ lệch gối `77.5–84.6 px` ở `wa08 S5` và ghi nhận 1 False Positive phối cảnh (`wa04` `X_POSE_BONE_OUTLIER`). Chi tiết xem [src/README.md](../../src/README.md).
- **Môi trường kiểm chứng:** Python `3.14.7`, `oms_lab 1.0.0`, `pytest 9.2.0` (**47/47 tests PASS**: 33 test starter + 14 test Bonus trong `src/tests/`).

### Lệnh tái lập toàn bộ kết quả (chạy từ gốc fork, đã kích hoạt `.venv`)
```bash
# 1. Cài gói ảnh ca sáng (giải nén ngoài fork) & kiểm tra starter
python -m oms_lab preflight --config config/lab.yaml
python -m oms_lab install-pack --pack "../class-a-student"
python -m pytest -q

# 2. Chuẩn hóa, kiểm tra và so sánh before vs after
python -m oms_lab normalize --input exports/before --manifest work/images.jsonl --out work/before
python -m oms_lab check --input work/before --out reports/before --config config/lab.yaml
python -m oms_lab normalize --input exports/after --manifest work/images.jsonl --out work/after
python -m oms_lab check --input work/after --out reports/after --config config/lab.yaml --fail-on-confirmed-errors
python -m oms_lab compare --before reports/before --after reports/after --out reports/compare

# 3. Xóa metadata CVAT & kiểm tra bài nộp chính thức
python -m oms_lab strip-metadata
python -m oms_lab verify-submission

# 4. (Bonus) Chạy unit test & kiểm tra bổ sung X_* / đối chiếu R2
python -m pytest src/tests -v
python -m src.oms_qc_suite qc-extra --input work/after --images-dir data/images --config config/lab.yaml --out reports/bonus_after
# (Khi có thư mục work/r2 chuẩn hóa từ bản độc lập của D:)
python -m src.oms_qc_suite full-audit --r1 work/after --r2 work/r2 --images-dir data/images --config config/lab.yaml --out reports/bonus_audit
```
