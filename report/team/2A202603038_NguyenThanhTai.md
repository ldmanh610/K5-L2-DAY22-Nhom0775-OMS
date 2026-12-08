# Báo cáo cá nhân Day 22 OMS

- **Họ tên:** Nguyễn Thành Tài
- **MSSV:** `2A202603038`
- **Vai trò:** Thành viên B — Annotator B (Nhóm 0775 · K5-L2 · Ca sáng `class-a`)
- **GitHub:** `NTT19`

## Phần việc phụ trách

- **CP1 (Setup & Calibration):**
  - Clone repo nhóm `K5-L2-DAY22-Nhom0775-OMS`, cấu hình Git dùng email `noreply` (`150049048+NTT19@users.noreply.github.com`), tạo `.venv`, cài đặt thư viện, chạy kiểm tra `pytest` (33/33 pass), `python -m oms_lab preflight --config config/lab.yaml` (`OFFLINE_READY`) và cài gói ca sáng `class-a-student` (`install-pack`, 20 ảnh `d22_wa01.jpg`–`d22_wa20.jpg`).
  - Tham gia calibration chung 4 ảnh `d22_c01.jpg`–`d22_c04.jpg` để thống nhất seat map `zoe_rear_v1` (`S3`/`S4`/`S5`, không dùng `S1`/`S2`), quy tắc trẻ em (`age=child`, `can_review=true`), ghế trẻ em trống (`child_seat`), `belt` và Pose 17 scope.
- **CP2 (Gán nhãn chính trên CVAT — lượt `before`):**
  - **OMS Job 2 (5 ảnh trống — 9 box):** `d22_wa06.jpg`, `d22_wa07.jpg`, `d22_wa08.jpg`, `d22_wa09.jpg`, `d22_wa10.jpg`.
  - **Pose 17 Job 2 (4 ảnh — 5 skeleton):** `d22_wa08.jpg`, `d22_wa09.jpg`, `d22_wa13.jpg`, `d22_wa20.jpg` (đồng bộ thuộc tính `seat` trên `d22_wa13.jpg` = `S3` và `d22_wa20.jpg` = `S5` với box `person` của thành viên C).
- **CP3 (Tự kiểm, Review chéo, Phân xử & Sửa lỗi — lượt `after`):**
  - Chạy `oms_lab normalize` và `oms_lab check` cục bộ trên 2 bản export `before` (`tai_B_before_oms.xml`, `tai_B_before_pose.xml`), phát hiện và sửa trực tiếp trên CVAT các lỗi thuộc tính, sau đó xuất bản `after` (`tai_B_after_oms.xml`, `tai_B_after_pose.xml`) đạt `0 ERROR` (`--fail-on-confirmed-errors` pass).
  - Phối hợp review chéo nhóm ảnh `d22_wa11.jpg`–`d22_wa15.jpg` (đặc biệt đồng bộ `seat` và kiểm sót trẻ/ghế trẻ trống với C) và bàn giao dữ liệu phân xử các ảnh trùng bản độc lập R2 của D (`d22_wa08.jpg`, `d22_wa13.jpg`, `d22_wa20.jpg`) cho Reviewer E.

## Đóng góp và kiểm chéo

- **Các ca khó đã trực tiếp xử lý:**
  1. **Ảnh vùng tối nặng (`d22_wa09.jpg`, `d22_wa10.jpg`, `d22_wa13.jpg`):** Phải tăng độ sáng/tương phản trên CVAT để không bỏ sót nôi trẻ em trống ở `S3` trên `d22_wa09.jpg` (`bfbfd55b1e3ce714-b1`) và chiếc ba lô tối màu ở `S5` trên `d22_wa10.jpg` (`97140d707cb88cbb-b2`), cũng như chấm chính xác 15 điểm `visible` cho trẻ sơ sinh nằm nôi ở `d22_wa13.jpg` (`a227a59d85cedf62-p1`).
  2. **Ca Pose cắt mép khung hình (`d22_wa09.jpg`):** Người lớn ở `S5` cúi gập sát mép phải ảnh; sau khi tăng sáng xác định được 1 mốc đầu (`ID 5` tai trái ảnh `visible`) và tổng cộng `7/17` điểm `visible`, `1` điểm `occluded`, `9` điểm ngoài khung đặt `outside=1` (không kéo về `(0,0)`), thỏa điều kiện `IN_SCOPE` (≥ 6 `visible` + ≥ 1 mốc đầu).
  3. **Sửa lỗi từ `before` sang `after`:**
     - Trên `d22_wa08.jpg` (OMS), box trẻ em `2e0451039b057f52-b2` (`seat=S3`, `age=child`) ở lượt `before` bị cờ `R_CHILD_REVIEW_FLAG` do `can_review=false` → đã bật `can_review=true` trên CVAT, chuyển sang `R_PENDING` đúng quy định để E xác nhận trong `qc/review_log.csv`.
     - Trên `d22_wa08.jpg` và `d22_wa09.jpg` (Pose), 2 skeleton người lớn bên phải ảnh ở lượt `before` bị để mặc định `seat=S3` → đã sửa thành `seat=S5` trên CVAT để khớp 100% với box `person` trong `oms.xml` (tránh lỗi `verify-submission`).
- **Kiểm chéo & phối hợp nhóm:**
  - Đối chiếu đồng bộ thuộc tính `seat` trên `d22_wa13.jpg` (`S3`) và `d22_wa20.jpg` (`S5`) với phần OMS của thành viên C, và hỗ trợ kiểm chéo phạm vi `d22_wa11.jpg`–`d22_wa15.jpg` (tập trung kiểm ghế trẻ trống, quy tắc `S3`–`S5` và cờ `can_review` cho trẻ em).
  - Kiểm tra hình học trái/phải theo phía ảnh (`x` của mọi ID chẵn lớn hơn ID lẻ tương ứng) trên cả 5 skeleton trước khi bàn giao XML cho E gộp.

## Bằng chứng

- **Ảnh OMS phụ trách (Job 2 — 9 box):**
  - `d22_wa06.jpg`: `27536920911a2cff-b1` (`child_seat`, `S3`)
  - `d22_wa07.jpg`: `22da5db6e05d25b9-b1` (`child_seat`, `S3`)
  - `d22_wa08.jpg`: `2e0451039b057f52-b1` (`person`, `S5`, `adult`, `belt=not_fastened`), `2e0451039b057f52-b2` (`person`, `S3`, `child`, `belt=not_fastened`, `can_review=true`), `2e0451039b057f52-b3` (`child_seat`, `S3`)
  - `d22_wa09.jpg`: `bfbfd55b1e3ce714-b1` (`child_seat`, `S3`), `bfbfd55b1e3ce714-b2` (`person`, `S5`, `adult`, `belt=not_fastened`)
  - `d22_wa10.jpg`: `97140d707cb88cbb-b1` (`item`, `S3`), `97140d707cb88cbb-b2` (`item`, `S5`)
- **Ảnh Pose 17 phụ trách (Job 2 — 5 skeleton):**
  - `d22_wa08.jpg`: `2e0451039b057f52-p1` (`S5`, 14 `visible`, 3 `outside`), `2e0451039b057f52-p2` (`S3`, 13 `visible`, 2 `occluded`, 2 `outside`)
  - `d22_wa09.jpg`: `bfbfd55b1e3ce714-p1` (`S5`, 7 `visible`, 1 `occluded`, 9 `outside`)
  - `d22_wa13.jpg`: `a227a59d85cedf62-p1` (`S3`, 15 `visible`, 1 `occluded`, 1 `outside`)
  - `d22_wa20.jpg`: `693a2f20979fcd5f-p1` (`S5`, 16 `visible`, 1 `outside`)
- **Tệp bàn giao & đối chiếu:**
  - Bản `before` & `after` gửi trưởng nhóm E gộp: `tai_B_before_oms.xml`, `tai_B_after_oms.xml`, `tai_B_before_pose.xml`, `tai_B_after_pose.xml` → gộp vào `exports/before/oms.xml`, `exports/before/pose.xml`, `exports/after/oms.xml`, `exports/after/pose.xml`.
  - Kết quả tự kiểm cục bộ lượt `after` (`oms_lab check --fail-on-confirmed-errors`): `n_images=7`, `n_boxes=9`, `n_poses=5`, `n_error=0`, `n_review=1` (`R_PENDING` trên `d22_wa08.jpg` / `2e0451039b057f52-b2`).
  - Đối chiếu chung của nhóm tại `qc/review_log.csv`, `qc/qc_form.csv` và `report/team/group_report.md`.
