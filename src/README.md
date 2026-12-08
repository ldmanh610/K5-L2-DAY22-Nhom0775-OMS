# Báo cáo & Bộ Công Cụ Bonus — Nhóm 0775 (Day 22 OMS · K5-L2)

**Nhóm thực hiện:** Nhóm 0775 (`K5-L2`, Ca sáng `class-a`) — Đồng phát triển bởi **Lương Đức Mạnh** (`2A202603155`, Vai E — gói `src/oms_qc_suite/`) và **Phạm Hữu Hưng** (`2A202603087`, Vai A — công cụ độc lập `src/iaa_oms_pose.py`, `src/extra_qc.py`).

**Nguyên tắc thiết kế bắt buộc:**
- **Chỉ đọc (read-only):** Không tự sửa XML/CSV nhãn, không suy đoán ground truth thay người kiểm.
- **Tương thích tuyệt đối starter `oms_lab`:** Dùng chung `config/lab.yaml`, `config/thresholds.yaml`, `config/seat_maps/zoe_rear.json`, không cài thêm thư viện ngoài `requirements.txt`.
- **Tuân thủ dữ liệu SVIRO (CC BY-NC-SA 4.0):** Báo cáo HTML/SVG không nhúng bất kỳ byte ảnh JPEG nào; chỉ phân tích pixel độ sáng cục bộ trên máy lab.

---

## 1. Tổng quan kiến trúc bộ công cụ Bonus trong `src/`

Bộ Bonus của Nhóm 0775 kết hợp **2 tầng công cụ bổ trợ chéo nhau** để kiểm chứng chéo cả thuật toán lẫn chất lượng dữ liệu trên toàn bộ 20 ảnh `class-a`:

| Thành phần | Tệp nguồn | Vai trò & Thuật toán chính |
|---|---|---|
| **1. Động cơ IAA R1 vs R2 & Phân xử trực quan** | `src/oms_qc_suite/iaa.py`<br>`src/oms_qc_suite/report_html.py`<br>`src/iaa_oms_pose.py` | • Ghép box 1-1 bằng cả **Hungarian / Kuhn-Munkres (`O(N³)`, thuần NumPy)** lẫn **Greedy IoU ≥ 0.50** để đối chiếu độ ổn định ghép cặp.<br>• Đo đồng thuận thuộc tính bằng **Exact Agreement**, **Cohen's κ**, **Krippendorff's α (nominal)** + ma trận nhầm lẫn cho `label`, `seat`, `age`, `belt`, `can_review`, `occluded`.<br>• **Critical Child Disagreement Gate:** cảnh báo mức `CRITICAL` nếu R1 & R2 lệch nhau về trẻ em (ngăn lỗi Rework).<br>• **Pose 17 IAA:** `PCK@5px` (visible), `PCK@20px` (occluded), **COCO-style OKS** chuẩn hóa theo diện tích box `person`, phân tích sai số từng khớp `1..17` (`mean`, `P90`, `max`) và cảnh báo **nghi đảo trái/phải ID**.<br>• Xuất **Interactive HTML5/SVG Adjudication Dashboard** (vector R1 Cyan vs R2 Amber, 0 CDN, 0 byte ảnh SVIRO), bảng Markdown và file ứng viên `review_log.csv`. |
| **2. Hệ thống 9 luật QC chéo `X_*` (chỉ đọc)** | `src/oms_qc_suite/geom_qc.py`<br>`src/extra_qc.py` | • `X_POSE_NO_PERSON_BOX` (`ERROR`): bắt sớm skeleton không có box `person` cùng ảnh, cùng `seat` (chặn lỗi trước `verify-submission`).<br>• `X_POSE_OUTSIDE_BOX` (`REVIEW`): kiểm tỷ lệ khớp `visible` nằm ngoài box `person` cùng ghế.<br>• `X_POSE_LR_SWAP` (`REVIEW`): kiểm quy ước ảnh `ID chẵn > ID lẻ` trên 4 cặp đầu/thân (`2/3`, `4/5`, `6/7`, `12/13`).<br>• `X_POSE_BONE_OUTLIER` (`REVIEW`): kiểm tỷ lệ đoạn chi trên/dưới bất thường (`ratio > 3.2×`).<br>• `X_SEAT_BAND_SOFT_CHECK` / `X_SEAT_BAND_CHECK` (`REVIEW`): tham chiếu tâm ngang box với `bands_x_fraction ± 0.04` trong `zoe_rear.json` *(chỉ gợi ý soi lại, không suy ghế từ x)*.<br>• `X_CHILD_SEAT_CONTAINMENT` (`REVIEW`): cảnh báo `adult` nằm lọt `IoA ≥ 70%` trong `child_seat` hoặc `child` thiếu `child_seat`/người lớn bế.<br>• `X_CLIPPED_NOT_OCCLUDED` (`REVIEW`): box chạm mép khung hình (`≤ 2 px`) nhưng `occluded=false`.<br>• `X_DARK_IMAGE_RISK` (`REVIEW`, `mean_luma < 35`) & `X_DARK_IMAGE_HINT` (`INFO`, trung vị vùng ghế sau `< 8.0/255` hiệu chỉnh trên 10 ảnh starter SVIRO): cảnh báo tăng Brightness/Gamma trên CVAT cho ảnh cabin tối. |
| **3. Tiện ích gộp XML an toàn** | `src/oms_qc_suite/xml_merge.py`<br>`src/oms_qc_suite/cli.py` | Gộp nhiều lát cắt XML CVAT 1.1 của các thành viên A/B/C theo đúng thứ tự `qc/pack_manifest.jsonl`, chặn ảnh trùng/ảnh lạ và xóa `<meta>` PII. |
| **4. Bộ kiểm thử tự động** | `src/tests/test_oms_qc_suite.py`<br>`src/tests/test_bonus_tools.py` | **14 unit test Bonus** (bao phủ cả ca hợp lệ lẫn ca lỗi/biên, chạy cùng 33 test starter đạt **47/47 PASS**). |

---

## 2. Kết quả thực nghiệm trên bộ ảnh thật `class-a` (20 ảnh · 41 box · 8 skeleton)

### 2A. So sánh vòng lặp `before` → `after` qua cả 3 lớp kiểm tra (starter + 2 bộ Bonus)

| Công cụ kiểm tra | `exports/before` (`36` box, `10` pose) | `exports/after` (`41` box, `8` pose) | Tác động thực tế trong quy trình QC |
|---|---|---|---|
| **Starter `oms_lab check`** | `3 ERROR` (`E_SEAT_LAYOUT` `wa11`, `E_SCHEMA` `wa12`/`wa19`), `4 REVIEW` (`3 R_CHILD_REVIEW_FLAG`, `1 R_DUP_SEAT`) | **`0 ERROR`**, `8 REVIEW` (`8 R_PENDING` hợp lệ trên 8 box trẻ) | Sạch 100% lỗi cấu trúc & `R_CHILD_REVIEW_FLAG` |
| **Bonus `src/extra_qc.py`** | **`3 ERROR`** (`X_POSE_NO_PERSON_BOX` ×3), `14 REVIEW` (`12 X_CLIPPED_NOT_OCCLUDED`, `1 X_POSE_LR_SWAP`, `1 X_POSE_OUTSIDE_BOX`), `6 INFO` (`X_DARK_IMAGE_HINT`) | **`0 ERROR`**, `6 REVIEW` (`X_CLIPPED_NOT_OCCLUDED` ở Job 2), `6 INFO` (`wa05, wa09, wa10, wa12, wa13, wa16`) | Bắt sớm lỗi `seat=S3` mặc định trên Pose `wa08`/`wa09` và lỗi đảo trái/phải `wa05` trước khi chạy `verify-submission` |
| **Bonus `src.oms_qc_suite qc-extra`** | `1 X_POSE_LR_SWAP`, `1 X_POSE_OUTSIDE_BOX`, `2 X_POSE_BONE_OUTLIER`, `17 X_DARK_IMAGE_RISK` | **`0 X_POSE_LR_SWAP`**, **`0 X_POSE_OUTSIDE_BOX`**, **`0 X_SEAT_BAND_SOFT_CHECK`**, **`0 X_CHILD_SEAT_CONTAINMENT`**, `1 X_POSE_BONE_OUTLIER` (FP phối cảnh), `17 X_DARK_IMAGE_RISK` | Khẳng định bản `after` không có lỗi chéo Pose–Box hay nhầm trẻ thành người lớn; định lượng 17/20 ảnh tối |

### 2B. Kết quả đo đồng thuận độc lập R1 (`exports/after`) vs R2 (`work/r2` của D)

Chạy kiểm chứng chéo bằng cả `src.oms_qc_suite full-audit` và `src/iaa_oms_pose.py` trên tập giao R1–R2:

- **OMS Box (5 ảnh R2 OMS: `wa08, wa11, wa13, wa15, wa17` — 14 cặp box):**
  - Cả hai bộ (Hungarian và Greedy) đều khớp **14/14 box** (`greedy_vs_hungarian_diff_images = 0`), **`Box F1 = 1.0000`** (khi tách riêng tập ảnh OMS R2 khỏi ảnh Pose-only `wa20`), **`Mean IoU = 0.9650`**, `Median IoU = 0.9754`, `Min IoU = 0.8335`, đạt ngưỡng IoU theo kích thước **13/14 (`92.9%`)**.
  - **Đồng thuận thuộc tính:** `label` = **100%** (κ = `1.000`), `seat` = **100%** (κ = `1.000`), `age` = **100%** (κ = `1.000`, **`0` Critical Child Alerts**), `belt` = `87.5%` (7/8), `can_review` = `75.0%` (κ = `0.500`), `occluded` = `42.9%` (6/14).
  - *Ghi nhận kỹ thuật khi đối chiếu 2 công cụ:* Vì `work/r2` chứa chung cả 5 ảnh OMS R2 lẫn ảnh `d22_wa20.jpg` (chỉ có Pose R2, không có box OMS R2), `src/oms_qc_suite/iaa.py` tách riêng tập giao `oms_uids` (5 ảnh) và `pose_uids` (3 ảnh) nên cho `F1 = 1.000`, trong khi `src/iaa_oms_pose.py` giao trên toàn bộ `images.jsonl` (6 ảnh) nên liệt kê 3 box của `wa20` vào `only_in_r1` (`F1 = 0.903`) — minh họa rõ tầm quan trọng của việc tách mẫu số theo phạm vi tác vụ.
- **Pose 17 (3 ảnh R2 Pose: `wa08, wa13, wa20` — 4 cặp skeleton):**
  - Cả hai công cụ cho kết quả khớp từng khớp giống hệt nhau: **4/4 skeleton khớp**, đồng thuận trạng thái **60/68 (`88.2%`, κ = `0.5904`, α = `0.5890`)**, **`Mean OKS = 0.9710`** (`wa08 S3: 0.9690`, `wa08 S5: 0.9441`, `wa13 S3: 0.9797`, `wa20 S5: 0.9911`), `both-visible PCK@5px = 40/55 (72.7%)`, `visible PCK@5px (R1-ref) = 40/58 (69.0%)`, **`0` nghi đảo trái/phải**.
  - Nhóm khớp đầu & vai có sai số rất thấp (`eye_R 0.82 px`, `wrist_R 2.07 px`, `nose 2.09 px`, `shoulder_L 2.55 px`), trong khi vùng hông/gối tối màu có độ phân tán cao nhất (`hip 14.7–16.7 px`, `knee 23.0–27.1 px`).

### 2C. Cách Reviewer đối chiếu với ảnh gốc & Bảng True Positive / False Positive thực tế

Khi công cụ bắn cờ, Reviewer (E) **luôn mở ảnh gốc trên CVAT** (kích sáng tạm khi ảnh tối) trước khi kết luận:

| Ảnh | Luật kích hoạt | Kết luận sau khi soi ảnh gốc | Phân loại |
|---|---|---|---|
| `d22_wa05.jpg` (`before`) | `X_POSE_LR_SWAP` + `X_DARK_IMAGE_RISK` (`10.3`) + `X_DARK_IMAGE_HINT` (`1.0/255`) | Trẻ sơ sinh nằm nôi ngược tối đặc, đầu khuất hoàn toàn (`ID 1–5 outside`) → đã gỡ skeleton `OUT_OF_SCOPE`, giữ box OMS `age=child`, `can_review=true` | **True Positive** |
| `d22_wa08.jpg` & `wa09.jpg` (`before`) | `X_POSE_NO_PERSON_BOX` | 2 skeleton người lớn `S5` bị để mặc định `seat=S3` → đã sửa thành `S5` trên CVAT | **True Positive** |
| `d22_wa08.jpg` (`after` vs R2) | `R2_POSE_DIFF` (`J14/J15` chênh `77.5–84.6 px`) | B đặt gối `S5` hơi cao trên đùi (`y=536–556`), D đặt sát mép dưới (`y=613–627`) → ghi nhận `confirmed` vào `qc/review_log.csv` | **True Positive** |
| `d22_wa13.jpg` (`after` vs R2) | `R2_OMS_DIFF` (`IoU = 0.8335 < 0.85`) | Túi hồng ở `S5` có quai tối vươn sang trái; R1 (`xtl=535`) ôm đủ quai, R2 (`xtl=572`) cắt hụt → chốt giữ R1 | **True Positive** |
| `d22_wa16.jpg` | `X_DARK_IMAGE_RISK` (`15.0`) + `X_DARK_IMAGE_HINT` | Tăng sáng gamma xác nhận rõ vật ở `S3` là túi xách có quai (`item`) và `S5` là `child_seat` trống | **True Positive** |
| `d22_wa04.jpg` (`after`) | `X_POSE_BONE_OUTLIER` (`right_arm` 6–8–10, `5.66×`) | Cẳng tay phải-ảnh của trẻ vươn thẳng về ống kính gây rút ngắn phối cảnh 2D (foreshortening); tọa độ 6–8–10 đúng thực tế | **False Positive** |

### 2D. Giới hạn quan sát được
1. **IAA ≠ Accuracy so với Gold:** Đồng thuận cao giữa R1 và R2 (`F1 = 1.000`, `OKS = 0.971`) chỉ đo độ nhất quán giữa hai người gán; nếu cả hai cùng bỏ sót vật tối màu thì IAA vẫn cao.
2. **Hiệu ứng phối cảnh 2D (`X_POSE_BONE_OUTLIER`, `X_POSE_LR_SWAP`):** Chi hướng thẳng vào camera hoặc trẻ sơ sinh nằm quay ngược/người nghiêng mạnh có thể tạo False Positive → bắt buộc chỉ đặt mức `REVIEW`.
3. **Tham chiếu tâm x (`X_SEAT_BAND_*`):** Không thay thế quy tắc xác định `seat` theo **vị trí hông trên bệ ghế** trong `docs/GUIDELINE.md`.
4. **Hiệu chỉnh ngưỡng sáng:** Ngưỡng trung vị `8.0/255` (`X_DARK_IMAGE_HINT`, lọc 6 ảnh tối nhất) và ngưỡng trung bình toàn khung `35.0/255` (`X_DARK_IMAGE_RISK`, lọc 17 ảnh tối/đổ bóng) phụ thuộc đặc trưng render SVIRO Renault Zoe và cần hiệu chỉnh lại nếu đổi camera cabin thật.

---

## 3. Lệnh chạy lại & Kiểm thử (từ gốc repo, đã bật `.venv`)

```bash
# 1. Chạy toàn bộ 47 unit test (33 test starter + 14 test Bonus)
python -m pytest -v tests src/tests

# 2. Chạy kiểm tra bổ sung X_* trên bản nộp cuối exports/after
python -m oms_lab normalize --input exports/after --manifest work/images.jsonl --out work/after
python -m src.oms_qc_suite qc-extra --input work/after --images-dir data/images --config config/lab.yaml --out reports/bonus_after
python src/extra_qc.py --input work/after --images-dir data/images --config config/lab.yaml --out reports/extra_qc_after --fail-on-error

# 3. Chạy đối chiếu R1 vs R2 (khi có thư mục cục bộ work_r2 chứa XML R2 của D)
python -m oms_lab normalize --input work_r2 --manifest work/images.jsonl --out work/r2
python -m src.oms_qc_suite full-audit --r1 work/after --r2 work/r2 --images-dir data/images --config config/lab.yaml --out reports/bonus_audit
python src/iaa_oms_pose.py --r1 work/after --r2 work/r2 --r1-label After-R1 --r2-label Independent-R2 --reviewer "Luong Duc Manh" --out reports/iaa_after_r2

# 4. Thử nhanh không cần gói lớp (dùng demo checkpoints có sẵn trong starter)
python -m oms_lab normalize --input demo/checkpoints/D2_with_errors.xml --manifest data/manifests/images.jsonl --out work/demo_d2
python -m oms_lab normalize --input demo/checkpoints/D3_corrected.xml --manifest data/manifests/images.jsonl --out work/demo_d3
python -m src.oms_qc_suite full-audit --r1 work/demo_d3 --r2 work/demo_d2 --config config/lab.yaml --out reports/demo_bonus_audit
python src/extra_qc.py --input work/demo_d3 --images-dir data/images --out reports/demo_extra_qc --fail-on-error
```

---

## 4. Tài liệu kỹ thuật tham khảo
1. Kuhn, H. W. (1955). *The Hungarian Method for the assignment problem*. Naval Research Logistics Quarterly.
2. Cohen, J. (1960). *A coefficient of agreement for nominal scales*; Krippendorff, K. (2011). *Computing Krippendorff's Alpha-Reliability*.
3. Lin, T.-Y. et al. (2014). *Microsoft COCO: Common Objects in Context* (Object Keypoint Similarity — OKS).
