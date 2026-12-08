# Báo cáo cá nhân Day 22 OMS — Phạm Hữu Hưng (`2A202603087`)

## Phần việc phụ trách

- **Vai trò:** Annotator A (Nhóm 0775 · K5-L2 · Ca sáng `class-a`, gói `class-a-student`, bộ ảnh 960×640).
- **OMS (Job 1, ảnh trống — 5 ảnh):** Gán mới toàn bộ box `person`, `child_seat`, `item` cùng các thuộc tính `seat`, `age`, `belt`, `can_review`, `occluded` trên `d22_wa01.jpg`, `d22_wa02.jpg`, `d22_wa03.jpg`, `d22_wa04.jpg`, `d22_wa05.jpg` (tổng 8 box: 6 `person`, 2 `child_seat`).
- **Pose 17 (Job 1, ảnh trống — 4 ảnh):** Gán skeleton 17 điểm (1-based, ID chẵn = phải ảnh, ID lẻ = trái ảnh, liên kết qua thuộc tính `seat`) trên phạm vi `d22_wa01.jpg`, `d22_wa03.jpg`, `d22_wa04.jpg`, `d22_wa05.jpg` (3 skeleton `IN_SCOPE` sau review; 2 người `OUT_OF_SCOPE` được ghi nhận bằng chứng, giữ nguyên box OMS).
- **Công cụ QC / Bonus (`src/`):** Xây dựng và kiểm thử 2 công cụ bổ trợ trong [src/](../../src/README.md): [iaa_oms_pose.py](../../src/iaa_oms_pose.py) (đo đồng thuận bản độc lập R1 vs R2) và [extra_qc.py](../../src/extra_qc.py) (kiểm tra chéo Pose–Box, phát hiện đảo trái/phải ảnh, kiểm dải ghế `zoe_rear.json`, cờ cắt mép `occluded` và cảnh báo ảnh cabin tối) kèm bộ unit test [test_bonus_tools.py](../../src/tests/test_bonus_tools.py).

## Đóng góp và kiểm chéo

- **Calibration & phát hiện ảnh tối:** Tham gia rà soát 4 ảnh `d22_c01.jpg`–`d22_c04.jpg`, đo độ sáng vùng ghế sau (hiệu chỉnh ngưỡng trung vị `8.0/255` trên 10 ảnh starter SVIRO) để cảnh báo cả nhóm tăng tạm Brightness/Gamma trên CVAT ở 6 ảnh tối trong ca `class-a` (`d22_wa05`, `wa09`, `wa10`, `wa12`, `wa13`, `wa16`).
- **Tự kiểm & sửa lỗi vòng Before → After trên phần Job 1:**
  - Chạy `oms_lab check` phát hiện `2` cờ `R_CHILD_REVIEW_FLAG` trên box trẻ em `d22_wa04.jpg` và `d22_wa05.jpg` → đã bật `can_review=true` trên CVAT, sau sửa còn `0 ERROR`, `0 R_CHILD_REVIEW_FLAG`, chỉ còn 2 cờ `R_PENDING` đúng thiết kế cho box trẻ.
  - Chạy `src/extra_qc.py` phát hiện 6 box chạm mép khung hình chưa bật `occluded=true` (`d22_wa01`, `wa02`, `wa03`×2, `wa04 child_seat`, `wa05 child_seat`) và lỗi đảo trái/phải + `OUT_OF_SCOPE` trên skeleton `d22_wa05.jpg` → đã bật đầy đủ `occluded=true` trên các box cắt biên, co gọn box trẻ và chỉnh điểm gối `14, 15` trên `d22_wa04.jpg`, chuyển tai `id 4` sang `occluded` trên `d22_wa03.jpg` (`S5`), đưa `extra_qc` về `0 ERROR, 0 REVIEW`.
- **Các ca khó đã giải quyết (Pose `OUT_OF_SCOPE` & bẫy ảnh tối):**
  1. **`d22_wa05.jpg` (`S3` — trẻ sơ sinh trong nôi tối):** Ảnh có độ sáng trung vị vùng ghế sau chỉ `1.0/255`. Khi tăng sáng trên CVAT phát hiện trẻ sơ sinh nằm trong nôi quay ngược (`child_seat` + `person`, `age=child`, `can_review=true`, `occluded=true`), tránh lỗi bỏ sót trẻ (Rework). Về Pose 17, đầu và thân trên bị che/tối đặc trong lòng nôi (`id 1–5` đều `outside`), không đủ tiêu chí `≥ 1` mốc đầu `visible`/`occluded` → xác định `OUT_OF_SCOPE`, bỏ skeleton ở bản cuối nhưng giữ nguyên box `person` trong `oms.xml`.
  2. **`d22_wa03.jpg` (`S3` — người lớn áo len xám cúi gập về mép trái):** Mặt úp hẳn xuống dưới-trái, toàn bộ mốc đầu `1–5` không đủ căn cứ (`outside`) → xác định `OUT_OF_SCOPE` cho Pose 17 (giữ nguyên box `person` trong `oms.xml` và chỉ giữ skeleton `IN_SCOPE` cho người ngồi `S5`).
- **Review chéo cho thành viên B (Nguyễn Thành Tài — `d22_wa06.jpg`–`d22_wa10.jpg`):** Soi kỹ các ảnh tối `d22_wa09.jpg` (ghế trẻ em trống ẩn trong bóng tối ở `S3`, người cúi sát mép phải ở `S5`), `d22_wa10.jpg` (2 `item` ở `S3` & `S5`), ghế trẻ trống ở `d22_wa06.jpg`–`d22_wa07.jpg` và cờ `can_review=true` cho trẻ ở `d22_wa08.jpg`. *(Cập nhật chi tiết dòng review chéo cuối cùng sau khi B hoàn tất Job 2 ở CP3.)*
- **Ghi nguồn công cụ / AI (theo `RULES.md`):** Có sử dụng trợ lý AI hỗ trợ đọc lỗi checker, rà soát hình học/độ sáng và viết khung công cụ bonus trong `src/`; toàn bộ nhãn và tọa độ trên ảnh được tự vẽ, tự kiểm bằng mắt và lưu trực tiếp trên CVAT.

## Bằng chứng

- **Ảnh OMS đã gán (Job 1, 8 box):**
  - `d22_wa01.jpg`: `4dd4babc76e23466-b1` (`person`, `S3`, `adult`, `not_fastened`, `can_review=false`, `occluded=true`).
  - `d22_wa02.jpg`: `3b9f1166138f40e0-b1` (`person`, `S5`, `adult`, `not_fastened`, `can_review=false`, `occluded=true`).
  - `d22_wa03.jpg`: `9a8d59567e9aa209-b1` (`person`, `S3`, `adult`, `not_fastened`, `can_review=false`, `occluded=true`) và `9a8d59567e9aa209-b2` (`person`, `S5`, `adult`, `not_fastened`, `can_review=false`, `occluded=true`).
  - `d22_wa04.jpg`: `7fceb871ac636a18-b1` (`person`, `S3`, `child`, `not_fastened`, `can_review=true`, `occluded=false`) và `7fceb871ac636a18-b2` (`child_seat`, `S3`, `occluded=true`).
  - `d22_wa05.jpg`: `ccd364e53932983f-b1` (`person`, `S3`, `child`, `not_fastened`, `can_review=true`, `occluded=true`) và `ccd364e53932983f-b2` (`child_seat`, `S3`, `occluded=true`).
- **Ảnh Pose 17 đã gán (Job 1, 3 skeleton `IN_SCOPE`):**
  - `d22_wa01.jpg`: `4dd4babc76e23466-p1` (`seat=S3`, `11 visible / 2 occluded / 4 outside`).
  - `d22_wa03.jpg`: `9a8d59567e9aa209-p1` (`seat=S5`, `14 visible / 1 occluded / 2 outside`; người `S3` `OUT_OF_SCOPE`).
  - `d22_wa04.jpg`: `7fceb871ac636a18-p1` (`seat=S3`, `15 visible / 1 occluded / 1 outside`).
  - `d22_wa05.jpg`: `OUT_OF_SCOPE` (đầu trẻ sơ sinh khuất tối trong nôi, giữ box OMS).
- **Kết quả tự kiểm & mã nguồn bonus:**
  - `python -m oms_lab check --input work/hung_norm_after --out reports/hung_check_after --config config/lab.yaml --fail-on-confirmed-errors` → `n_error = 0`, `n_review = 2` (`R_PENDING` cho 2 box trẻ `d22_wa04.jpg`, `d22_wa05.jpg`).
  - `python src/extra_qc.py --input work/hung_norm_after --images-dir data/images --out reports/hung_extra_qc_after --fail-on-error` → `n_error = 0`, `n_review = 0`.
  - `python -m pytest -q tests src/tests` → **40/40 tests passed**.
- **Tệp liên kết của nhóm:** [TEAM.md](../../TEAM.md), [group_report.md](group_report.md), [qc_form.csv](../../qc/qc_form.csv), [review_log.csv](../../qc/review_log.csv).
