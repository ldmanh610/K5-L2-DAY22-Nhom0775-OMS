# Bonus Toolkit — `src/oms_qc_suite` (Nhóm 0775 · Day 22 OMS)

**Tác giả phụ trách:** Lương Đức Mạnh (`2A202603155`, Vai E — Trưởng nhóm / Reviewer / QC Lead).  
**Nguyên tắc thiết kế:** **Chỉ đọc (read-only)**, không bao giờ tự sửa nhãn hay suy đoán ground truth thay người kiểm; tuân thủ nghiêm dữ liệu SVIRO CC BY-NC-SA 4.0 (Dashboard HTML dùng đồ họa vector SVG thuần, **0 byte ảnh JPEG nhúng**).

---

## 1. Mục tiêu & Kiến trúc hệ thống

Bộ công cụ `src/oms_qc_suite` giải quyết 4 bài toán thực tế trong dây chuyền QC OMS & Pose 17 của Day 22 mà bộ kiểm tra nền `oms_lab` chưa có:

| Module | Vai trò | Thuật toán / Kỹ thuật áp dụng |
|---|---|---|
| `src/oms_qc_suite/iaa.py` | Đo đồng thuận độc lập **R1 vs R2** (5 ảnh OMS + 3 ảnh Pose) & sinh ứng viên phân xử | • **Hungarian / Kuhn-Munkres (`O(N³)`, thuần NumPy)** tối ưu hóa tổng IoU 1-1 (so sánh trực tiếp với greedy).<br>• **Cohen's κ** & **Krippendorff's α (nominal)** kèm ma trận nhầm lẫn cho `label`, `seat`, `age`, `belt`, `can_review`, `occluded` và trạng thái khớp Pose.<br>• **Critical Child Disagreement Gate:** báo mức `CRITICAL` nếu R1 và R2 bất đồng về trẻ em (ngăn nguy cơ Rework).<br>• **Pose 17 IAA:** `PCK@5px` (visible), `PCK@20px` (occluded), **COCO-style OKS** chuẩn hóa theo diện tích box `person`, phân tích sai số theo từng khớp (`mean`, `P90`), và phát hiện **nghi đảo trái/phải ID** bằng phép hoán đổi chẵn/lẻ. |
| `src/oms_qc_suite/geom_qc.py` | 6 luật kiểm tra chéo hình học, sinh cơ học & độ sáng (**tiền tố `X_`**, chỉ đọc `REVIEW`) | • `X_SEAT_BAND_SOFT_CHECK`: tham chiếu tâm box với dải `bands_x_fraction` trong `zoe_rear.json` *(chỉ gợi ý soi lại, không suy ghế từ x)*.<br>• `X_CHILD_SEAT_CONTAINMENT`: phát hiện `person(age=adult)` nằm lọt `IoA ≥ 70%` trong `child_seat` (nguy cơ gán nhầm trẻ thành người lớn) hoặc `child` không có `child_seat`/người lớn bế.<br>• `X_POSE_OUTSIDE_BOX`: phát hiện khớp `visible` nằm ngoài box `person` cùng ghế (`margin = max(12 px, 5% đường chéo)`).<br>• `X_POSE_LR_SWAP`: phát hiện toàn bộ các cặp ngang quan sát được (`eyes 2/3`, `ears 4/5`, `shoulders 6/7`, `hips 12/13`) ngược quy ước ảnh (`ID chẵn < ID lẻ`).<br>• `X_POSE_BONE_OUTLIER`: kiểm tỷ lệ đoạn chi trên/dưới bất thường (`ratio > 3.2×`).<br>• `X_DARK_IMAGE_RISK`: đo độ sáng ảnh cabin cục bộ (`mean_luma < 35`) để cảnh báo Reviewer bật Brightness/Contrast trên CVAT tránh bỏ sót trẻ/vật tối màu. |
| `src/oms_qc_suite/report_html.py` | Giao diện phân xử trực quan (HTML5/SVG) & xuất bảng Markdown | Dashboard single-file tối màu, **0 CDN, 0 byte ảnh SVIRO**, hiển thị lớp phủ vector **R1 (Cyan) vs R2 (Amber)** trên hệ tọa độ `960×640` với nút bật/tắt R1, R2, Pose 17, dải ghế `S3/S4/S5`, lọc bảng bất đồng và nút 1-click copy dòng ứng viên `review_log.csv`. |
| `src/oms_qc_suite/xml_merge.py` | Gộp an toàn nhiều lát cắt XML CVAT 1.1 | Đối chiếu `qc/pack_manifest.jsonl`, chặn ảnh trùng/ảnh lạ, sắp xếp đúng thứ tự manifest và xóa `<meta>` PII. |

---

## 2. Lệnh chạy lại & Kiểm thử (từ gốc repo, đã bật `.venv`)

### Chạy toàn bộ Unit Test (cả ca hợp lệ lẫn ca lỗi/biên)
```bash
python -m pytest -q                 # 33/33 test starter gốc (0 hồi quy)
python -m pytest src/tests -v       # 7/7 test của bộ Bonus src/oms_qc_suite
```

### Chạy kiểm tra bổ sung `X_*` (thử nghiệm ngay trên `work_noisy.xml` + ảnh `class-a`)
```bash
python -m oms_lab normalize --input data/prelabels/work_noisy.xml --manifest work/images.jsonl --out work/noisy
python -m src.oms_qc_suite qc-extra --input work/noisy --images-dir data/images --config config/lab.yaml --out reports/bonus_noisy_demo
```

### Chạy đối chiếu R1 vs R2 & tạo Dashboard phân xử đầy đủ (bước CP3)
```bash
# 1. Chuẩn hóa bản R2 độc lập của D (lưu cục bộ ngoài exports/)
python -m oms_lab normalize --input work_r2 --manifest work/images.jsonl --out work/r2

# 2. Chạy tổng kiểm tra IAA + Extra QC -> HTML Dashboard + Markdown + review_candidates.csv
python -m src.oms_qc_suite full-audit --r1 work/after --r2 work/r2 --images-dir data/images --config config/lab.yaml --out reports/bonus_audit
```

### Gộp nhiều lát cắt XML của các thành viên A/B/C thành 1 file nộp chuẩn manifest
```bash
python -m src.oms_qc_suite merge-xml --inputs job1.xml job2.xml job3_4.xml --manifest qc/pack_manifest.jsonl --out exports/before/oms.xml
```

---

## 3. Thực nghiệm trên bộ ảnh `class-a`, Cách đối chiếu với ảnh & Giới hạn quan sát được

- **Quy trình đối chiếu bắt buộc:** Khi công cụ bắn cờ `CRITICAL` (như bất đồng `child` hoặc nghi đảo trái/phải) hay cờ `REVIEW` (`X_*`), Reviewer **bắt buộc mở đúng ảnh trên CVAT** (tăng Brightness/Contrast với các ảnh dính `X_DARK_IMAGE_RISK`), kiểm tra bằng mắt theo `docs/GUIDELINE.md`, chỉ sửa trên CVAT các lỗi thật đã xác nhận và ghi rõ bằng chứng vào `qc/review_log.csv`.
- **Kết quả thực nghiệm trực tiếp trên 20 ảnh `class-a` (`exports/after` vs bản độc lập R2 `work/r2`):**
  - **Đối chiếu R1 vs R2 (OMS 5 ảnh `wa08, wa11, wa13, wa15, wa17` — 14 cặp box):** `Box F1 = 1.0000` (`14/0/0`), `Mean IoU = 0.9650`, `label/seat/age` đạt **`100%` (κ = `1.0000`)**, **`0` Critical Child Alerts**; phát hiện 1 ca chênh `belt` (`d22_wa11.jpg` S5), 1 ca chênh `IoU = 0.8335` (`d22_wa13.jpg` S5 túi hồng có quai tối bên trái → soi ảnh chốt giữ R1), 2 ca chênh `can_review` trên adult (`wa08`, `wa15` → chốt R1 `false`) và 8 ca chênh `occluded` chạm mép khung hình.
  - **Đối chiếu R1 vs R2 (Pose 17 trên 3 ảnh `wa08, wa13, wa20` — 4 cặp skeleton):** `Mean OKS = 0.9710`, `Joint State κ = 0.5904`, `PCK@5px (visible) = 69.0%` (`n=58`), `0` nghi đảo trái/phải. **True Positive giá trị cao:** Công cụ tự động bắt được độ lệch `77.5–84.6 px` ở khớp gối `J14/J15` trên `d22_wa08.jpg` (`S5` adult) giữa R1 (`y=536–556`) và R2 (`y=613–627`) để Reviewer ghi nhận vào `qc/review_log.csv`.
  - **Kiểm tra chéo `qc-extra` trên 20 ảnh / 41 box / 8 skeleton (`exports/after`):**
    - `X_DARK_IMAGE_RISK`: cảnh báo **17/20 ảnh** có `mean_luma < 35`, cực tối ở `d22_wa05.jpg` (`10.3`), `d22_wa12.jpg` (`12.8`), `d22_wa16.jpg` (`15.0`), `d22_wa09.jpg` (`15.8`) — giúp Reviewer kích sáng gamma kiểm chứng chắc chắn em bé ở `wa05 S3` và túi xách có quai ở `wa16 S3`.
    - `X_POSE_LR_SWAP`: bắt được **True Positive** trên bản `before` của `d22_wa05.jpg` (sau khi gỡ skeleton `OUT_OF_SCOPE` ở `after` còn `0`).
    - `X_POSE_BONE_OUTLIER`: bắn 1 cờ `REVIEW` trên `d22_wa04.jpg` (`7fceb871ac636a18-p1`, `right_arm` 6–8–10 tỷ lệ `5.66×`) — soi ảnh xác nhận **False Positive do phối cảnh (foreshortening)** vì cẳng tay bé đưa thẳng về ống kính.
    - `X_POSE_OUTSIDE_BOX`, `X_SEAT_BAND_SOFT_CHECK`, `X_CHILD_SEAT_CONTAINMENT`: **`0` cờ** trên toàn bộ `exports/after`.
- **Giới hạn & False Positive / False Negative đã biết:**
  1. `X_POSE_LR_SWAP`: có thể tạo **False Positive** ở tư thế trẻ sơ sinh nằm quay ngược đầu về phía camera (tương tự `d22_c01.jpg`) hoặc người quay nghiêng gắt; do đó luật chỉ đặt mức `REVIEW` và yêu cầu ít nhất 2 cặp ngang cùng ngược chiều với `|dx| ≥ 6 px`.
  2. `X_SEAT_BAND_SOFT_CHECK`: chỉ là tham chiếu hình học mềm; khi hành khách nghiêng người sang cạnh ghế kế bên trong khi hông vẫn ở ghế cũ, luật có thể báo FP — Reviewer luôn chốt theo **vị trí hông trên bệ ghế**.
  3. `X_POSE_BONE_OUTLIER`: góc nhìn phối cảnh (foreshortening) khi tay/chân duỗi thẳng về phía camera có thể làm tỷ lệ hình chiếu 2D ngắn lại đột ngột → cần kiểm tra trực tiếp trên ảnh.
  4. **IAA (Cohen's κ / OKS) ≠ Accuracy so với Gold:** Đồng thuận cao giữa R1 và R2 chỉ đo mức nhất quán giữa hai người gán, không loại trừ trường hợp cả hai cùng hiểu sai một quy tắc nếu không có bước phân xử đối chiếu Guideline.

---

## 4. Tài liệu kỹ thuật tham khảo
1. Kuhn, H. W. (1955). *The Hungarian Method for the assignment problem*. Naval Research Logistics Quarterly.
2. Cohen, J. (1960). *A coefficient of agreement for nominal scales*. Educational and Psychological Measurement; Krippendorff, K. (2011). *Computing Krippendorff's Alpha-Reliability*.
3. Lin, T.-Y. et al. (2014). *Microsoft COCO: Common Objects in Context* (Object Keypoint Similarity — OKS).
