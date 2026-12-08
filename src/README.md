# Công cụ hỗ trợ QC & Bonus (Day 22 OMS — Nhóm 0775)

Thư mục `src/` gồm hai nhóm công cụ bổ trợ **chỉ đọc (read-only)** dùng đúng cấu hình starter (`config/lab.yaml`, `config/thresholds.yaml`, `config/seat_maps/zoe_rear.json`), không cài thêm thư viện ngoài `requirements.txt`, không tự sửa nhãn và không nhúng bất kỳ byte ảnh JPEG nào vào báo cáo HTML (tuân thủ **SVIRO CC BY-NC-SA 4.0**).

> **Nguyên tắc chung:** Mọi cảnh báo `CRITICAL` / `REVIEW` / `INFO` chỉ nhằm dẫn đường cho Reviewer mở đúng ảnh gốc trên CVAT đối chiếu `docs/GUIDELINE.md` và ghi bằng chứng vào `qc/review_log.csv`.

---

## Phần I · Bộ công cụ `src/oms_qc_suite` (Lương Đức Mạnh — `2A202603155`, Vai E)

| Module | Vai trò | Thuật toán / Kỹ thuật áp dụng |
|---|---|---|
| `src/oms_qc_suite/iaa.py` | Đo đồng thuận độc lập **R1 vs R2** (5 ảnh OMS + 3 ảnh Pose) & sinh ứng viên phân xử | • **Hungarian / Kuhn-Munkres (`O(N³)`, thuần NumPy)** tối ưu hóa tổng IoU 1-1 (so sánh trực tiếp với greedy).<br>• **Cohen's κ** & **Krippendorff's α (nominal)** kèm ma trận nhầm lẫn cho `label`, `seat`, `age`, `belt`, `can_review`, `occluded` và trạng thái khớp Pose.<br>• **Critical Child Disagreement Gate:** báo mức `CRITICAL` nếu R1 và R2 bất đồng về trẻ em (ngăn nguy cơ Rework).<br>• **Pose 17 IAA:** `PCK@5px` (visible), `PCK@20px` (occluded), **COCO-style OKS** chuẩn hóa theo diện tích box `person`, phân tích sai số từng khớp (`mean`, `P90`), và phát hiện **nghi đảo trái/phải ID**. |
| `src/oms_qc_suite/geom_qc.py` | 6 luật kiểm tra chéo hình học, sinh cơ học & độ sáng (**tiền tố `X_`**, chỉ đọc `REVIEW`) | • `X_SEAT_BAND_SOFT_CHECK`: tham chiếu tâm box với dải `bands_x_fraction` trong `zoe_rear.json` *(chỉ gợi ý soi lại, không suy ghế từ x)*.<br>• `X_CHILD_SEAT_CONTAINMENT`: phát hiện `person(age=adult)` nằm lọt `IoA ≥ 70%` trong `child_seat` hoặc `child` thiếu `child_seat`/người lớn bế.<br>• `X_POSE_OUTSIDE_BOX`: phát hiện khớp `visible` nằm ngoài box `person` cùng ghế (`margin = max(12 px, 5% đường chéo)`).<br>• `X_POSE_LR_SWAP`: phát hiện toàn bộ các cặp ngang quan sát được (`2/3`, `4/5`, `6/7`, `12/13`) ngược quy ước ảnh (`ID chẵn < ID lẻ`).<br>• `X_POSE_BONE_OUTLIER`: kiểm tỷ lệ đoạn chi trên/dưới bất thường (`ratio > 3.2×`).<br>• `X_DARK_IMAGE_RISK`: đo độ sáng ảnh cabin cục bộ (`mean_luma < 35`) để cảnh báo bật Brightness/Contrast trên CVAT. |
| `src/oms_qc_suite/report_html.py` | Giao diện phân xử trực quan (HTML5/SVG) & xuất bảng Markdown | Dashboard single-file tối màu, **0 CDN, 0 byte ảnh SVIRO**, hiển thị lớp phủ vector **R1 (Cyan) vs R2 (Amber)** trên tọa độ `960×640` với nút bật/tắt R1, R2, Pose 17, dải ghế `S3/S4/S5`, lọc bảng bất đồng và nút 1-click copy ứng viên `review_log.csv`. |
| `src/oms_qc_suite/xml_merge.py` | Gộp an toàn nhiều lát cắt XML CVAT 1.1 | Đối chiếu `qc/pack_manifest.jsonl`, chặn ảnh trùng/ảnh lạ, sắp xếp đúng thứ tự manifest và xóa `<meta>` PII. |

### Lệnh chạy `src.oms_qc_suite`
```bash
# Kiểm tra bổ sung X_* trên exports/after + ảnh ca sáng
python -m src.oms_qc_suite qc-extra --input work/after --images-dir data/images --config config/lab.yaml --out reports/bonus_after

# Đối chiếu đầy đủ R1 vs R2 -> HTML Dashboard + Markdown + review_candidates.csv
python -m oms_lab normalize --input work_r2 --manifest work/images.jsonl --out work/r2
python -m src.oms_qc_suite full-audit --r1 work/after --r2 work/r2 --images-dir data/images --config config/lab.yaml --out reports/bonus_audit

# Gộp nhiều lát cắt XML CVAT 1.1 theo đúng thứ tự manifest
python -m src.oms_qc_suite merge-xml --inputs job1.xml job2.xml job3_4.xml --manifest qc/pack_manifest.jsonl --out exports/after/oms.xml
```

---

## Phần II · Công cụ bổ trợ độc lập `src/iaa_oms_pose.py` & `src/extra_qc.py` (Phạm Hữu Hưng — `2A202603087`, Vai A)

1. **`src/iaa_oms_pose.py`** — Đo đồng thuận R1 vs R2 dùng ghép cặp greedy IoU ≥ `0.50` của starter `oms_lab`, tính Box F1, Mean/Median/Min IoU, PCK `both-visible` (`±5 px`), `any-occluded` (`±20 px`), phát hiện `suspected_lr_swap` và xuất `iaa_summary.json`, `iaa_report.md`, `disagreements_review_draft.csv`.
2. **`src/extra_qc.py`** — Bổ sung các luật: `X_POSE_NO_PERSON_BOX` (`ERROR`), `X_POSE_OUTSIDE_BOX` (`REVIEW`), `X_POSE_LR_SWAP` (`REVIEW`), `X_SEAT_BAND_CHECK` (`REVIEW`), `X_CLIPPED_NOT_OCCLUDED` (`REVIEW`, box chạm biên `≤ 2 px` nhưng `occluded=false`), và `X_DARK_IMAGE_HINT` (`INFO`, trung vị vùng ghế sau `< 8.0/255` hiệu chỉnh từ 10 ảnh starter SVIRO).

```bash
python src/iaa_oms_pose.py --r1 work/before --r2 work/r2 --r1-label Before-R1 --r2-label Independent-R2 --reviewer "Luong Duc Manh" --out reports/iaa_before_r2
python src/extra_qc.py --input work/after --images-dir data/images --config config/lab.yaml --out reports/extra_qc_after --fail-on-error
```

---

## Phần III · Thực nghiệm trên bộ ảnh `class-a`, Đối chiếu ảnh & Giới hạn quan sát được

- **Kết quả thực nghiệm trực tiếp trên 20 ảnh `class-a` (`exports/after` vs bản độc lập R2 `work/r2`):**
  - **OMS (5 ảnh chung `wa08, wa11, wa13, wa15, wa17` — 14 cặp box):** `Box F1 = 1.0000` (`14/0/0`), `Mean IoU = 0.9650`, `label/seat/age` đạt **`100%` (κ = `1.0000`)**, **`0` Critical Child Alerts**; phát hiện 1 ca chênh `belt` (`d22_wa11.jpg` S5), 1 ca chênh `IoU = 0.8335` (`d22_wa13.jpg` S5 túi hồng có quai tối bên trái → soi ảnh chốt giữ R1), 2 ca chênh `can_review` trên adult (`wa08`, `wa15` → chốt R1 `false`) và 8 ca chênh `occluded` chạm mép khung hình.
  - **Pose 17 (3 ảnh chung `wa08, wa13, wa20` — 4 cặp skeleton):** `Mean OKS = 0.9710`, `Joint State κ = 0.5904`, `PCK@5px (visible) = 69.0%` (`n=58`), `0` nghi đảo trái/phải. **True Positive giá trị cao:** bắt được độ lệch `77.5–84.6 px` ở khớp gối `J14/J15` trên `d22_wa08.jpg` (`S5` adult) giữa R1 (`y=536–556`) và R2 (`y=613–627`) để ghi nhận vào `qc/review_log.csv`.
  - **Kiểm tra chéo trên 20 ảnh / 41 box / 8 skeleton (`exports/after`):**
    - `X_DARK_IMAGE_RISK` / `X_DARK_IMAGE_HINT`: cảnh báo các ảnh cabin cực tối (`d22_wa05.jpg` `10.3`, `d22_wa12.jpg` `12.8`, `d22_wa16.jpg` `15.0`, `d22_wa09.jpg` `15.8`) — giúp Reviewer kích sáng gamma kiểm chứng chắc chắn em bé ở `wa05 S3` và túi xách có quai ở `wa16 S3`.
    - `X_POSE_LR_SWAP` & `X_CLIPPED_NOT_OCCLUDED`: phát hiện **True Positive** trên lượt `before` của Job 1 (`d22_wa05.jpg` đảo trái/phải và 6 box chạm biên chưa bật `occluded`), đã sửa sạch ở `after`.
    - `X_POSE_BONE_OUTLIER`: bắn 1 cờ `REVIEW` trên `d22_wa04.jpg` (`7fceb871ac636a18-p1`, `right_arm` 6–8–10 tỷ lệ `5.66×`) — soi ảnh xác nhận **False Positive do phối cảnh (foreshortening)** vì cẳng tay bé đưa thẳng về ống kính.
- **Giới hạn & False Positive / False Negative đã biết:**
  1. `X_POSE_LR_SWAP`: có thể tạo **False Positive** ở tư thế trẻ nằm quay ngược đầu về camera hoặc người quay nghiêng mạnh.
  2. `X_SEAT_BAND_SOFT_CHECK` / `X_SEAT_BAND_CHECK`: chỉ tham chiếu theo tâm x, không thay thế quy tắc gán `seat` theo **vị trí hông** trong `docs/GUIDELINE.md`.
  3. `X_POSE_BONE_OUTLIER`: nhạy với hiệu ứng phối cảnh 2D (foreshortening) khi chi duỗi hướng về camera.
  4. **IAA (Cohen's κ / OKS) ≠ Accuracy so với Gold:** Đồng thuận cao chỉ đo nhất quán giữa 2 người gán, không loại trừ lỗi chung nếu không đối chiếu ảnh và Guideline.

---

## Phần IV · Chạy toàn bộ Unit Test & Tài liệu tham khảo

```bash
# Chạy toàn bộ test starter + cả 2 bộ test Bonus
python -m pytest -q tests src/tests
```

**Tài liệu tham khảo:**
1. Kuhn, H. W. (1955). *The Hungarian Method for the assignment problem*. Naval Research Logistics Quarterly.
2. Cohen, J. (1960). *A coefficient of agreement for nominal scales*; Krippendorff, K. (2011). *Computing Krippendorff's Alpha-Reliability*.
3. Lin, T.-Y. et al. (2014). *Microsoft COCO: Common Objects in Context* (Object Keypoint Similarity — OKS).
