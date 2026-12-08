# Công cụ hỗ trợ QC & Bonus (Day 22 OMS — Nhóm 0775)

Hai công cụ Python độc lập bổ trợ cho `oms_lab` (dùng đúng `config/lab.yaml`, `config/thresholds.yaml`, `config/seat_maps/zoe_rear.json` và tái sử dụng trực tiếp các hàm ghép box / chấm pose của starter). Không cài thêm thư viện ngoài `requirements.txt`.

> **Lưu ý:** Hai công cụ chỉ đọc dữ liệu chuẩn hóa (`work/`) và JPEG gốc để sinh báo cáo/cảnh báo `REVIEW`/`INFO`. Người kiểm (Reviewer) **luôn phải mở ảnh gốc** để phân xử và sửa nhãn trực tiếp trên CVAT.

---

## 1. `src/iaa_oms_pose.py` — Đo đồng thuận gán độc lập (IAA: R1 vs R2)

So sánh 2 thư mục đã chuẩn hóa bằng `oms_lab normalize` (vd: `work/before` vs `work/r2` hoặc `work/after` vs `work/r2`) trên tập ảnh chung:
- **OMS Box:** ghép cặp greedy IoU ≥ `0.50`, tính Box F1, Mean/Median/Min IoU, tỷ lệ đạt ngưỡng IoU theo cạnh ngắn (`0.70` cho `[20, 50)` px, `0.85` cho `≥ 50` px), tỷ lệ đồng thuận `label`, `seat`, `age`, `belt`, `can_review`, `occluded`.
- **Pose 17:** ghép skeleton theo `(file_name, seat)` (nếu cùng ghế có ≥ 2 người như người lớn bế trẻ thì ghép theo khoảng cách khớp trung bình nhỏ nhất), tính đồng thuận trạng thái, PCK `both-visible` (`±5 px`), PCK `any-occluded` (`±20 px`), khoảng cách pixel theo từng khớp `1..17` và cảnh báo nghi đảo trái/phải ảnh (`suspected_lr_swap`).
- **Đầu ra:** `iaa_summary.json`, `iaa_report.md` (bảng Markdown dán trực tiếp vào `report/team/group_report.md`), và `disagreements_review_draft.csv` (đúng header `qc/review_log.csv` để Reviewer rà soát, phân xử).

```bash
# Chuẩn hóa bản độc lập R2 của thành viên D (cục bộ, KHÔNG commit bản R2 lên Git!)
python -m oms_lab normalize --input work_r2 --manifest work/images.jsonl --out work/r2

# Chạy IAA giữa lượt 1 (before) và bản độc lập (r2)
python src/iaa_oms_pose.py \
  --r1 work/before \
  --r2 work/r2 \
  --r1-label Before-R1 \
  --r2-label Independent-R2 \
  --reviewer "Luong Duc Manh" \
  --out reports/iaa_before_r2
```

**Giới hạn:** IAA chỉ đo độ đồng thuận giữa hai lượt gán, không thay thế `gold` (nếu cả hai cùng bỏ sót đối tượng tối màu thì IAA vẫn cao).

---

## 2. `src/extra_qc.py` — Kiểm tra chéo hình học OMS + Pose + Độ sáng cabin

Bổ sung các luật kiểm tra chéo cho `oms_lab check`:
- `X_POSE_NO_PERSON_BOX` (`ERROR`): skeleton không có box `person` cùng ảnh, cùng `seat` (bắt sớm lỗi khiến `verify-submission` từ chối).
- `X_POSE_OUTSIDE_BOX` (`REVIEW`): tỷ lệ điểm `visible` của skeleton nằm trong box `person` cùng ghế (kèm lề `--box-margin-px`, mặc định `8 px`) nhỏ hơn `--min-inside-ratio` (`0.85`).
- `X_POSE_LR_SWAP` (`REVIEW`): kiểm tra thứ tự trái/phải **theo ảnh** (ID chẵn = phải ảnh, ID lẻ = trái ảnh → `x_even > x_odd`) trên 4 cặp đầu/thân (`2/3` mắt, `4/5` tai, `6/7` vai, `12/13` hông); bỏ qua tay/chân để tránh báo giả khi bắt chéo.
- `X_SEAT_BAND_CHECK` (`REVIEW`): so sánh tâm ngang box với `bands_x_fraction` ± `ambiguous_band_half_width` (`0.04`) trong `config/seat_maps/zoe_rear.json`.
- `X_CLIPPED_NOT_OCCLUDED` (`REVIEW`): box chạm biên ảnh (`≤ 2 px`) nhưng `occluded=false`.
- `X_DARK_IMAGE_HINT` (`INFO`, khi truyền `--images-dir`): đo độ sáng trung vị vùng băng ghế sau (70% dưới ảnh; ngưỡng mặc định `8.0/255` được hiệu chỉnh trực tiếp từ 10 ảnh starter SVIRO Renault Zoe: ảnh sáng có trung vị `12.0–20.0`, ảnh tối/đổ bóng gắt có trung vị `1.0–4.0`) và nhắc bật Brightness/Gamma tạm thời trong CVAT cho ảnh rất tối (không chỉnh sửa JPEG gốc).

```bash
python src/extra_qc.py \
  --input work/after \
  --images-dir data/images \
  --config config/lab.yaml \
  --out reports/extra_qc_after \
  --fail-on-error
```

**Giới hạn:** `X_SEAT_BAND_CHECK` dùng tâm box để gợi ý kiểm tra, không thay thế quy tắc gán `seat` theo **vị trí hông** trong `docs/GUIDELINE.md`. Với `X_POSE_LR_SWAP`, khi người quay nghiêng mạnh, 2 vai hoặc 2 tai có thể gần nhau hoặc chồng lấp.

---

## 3. Chạy thử trên Demo Checkpoints & Unit Test

```bash
# Chạy toàn bộ test gốc + test công cụ bonus
python -m pytest -q tests src/tests

# Thử nhanh trên bộ demo có sẵn trong starter
python -m oms_lab normalize --input demo/checkpoints/D2_with_errors.xml --manifest data/manifests/images.jsonl --out work/demo_d2
python -m oms_lab normalize --input demo/checkpoints/D3_corrected.xml --manifest data/manifests/images.jsonl --out work/demo_d3
python src/iaa_oms_pose.py --r1 work/demo_d2 --r2 work/demo_d3 --r1-label D2 --r2-label D3 --out reports/demo_iaa
python src/extra_qc.py --input work/demo_d3 --images-dir data/images --out reports/demo_extra_qc --fail-on-error
```
