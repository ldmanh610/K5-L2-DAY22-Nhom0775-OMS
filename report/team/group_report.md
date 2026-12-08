# Báo cáo nhóm Day 22 OMS

## Seat map và bộ dữ liệu

- Lab: `day22-oms`, schema `oms_v1`, pose schema `pose17_v1` (`config/lab.yaml`).
- Ca làm: **ca sáng `class-a`**, 20 ảnh bài làm `d22_wa01.jpg`–`d22_wa20.jpg` (960×640), manifest `qc/pack_manifest.jsonl`.
- Seat map: `zoe_rear_v1` (`config/seat_maps/zoe_rear.json`) — camera SVIRO Renault Zoe nhìn băng sau; `S3` trái ảnh, `S4` giữa, `S5` phải ảnh; `S1`/`S2` = `not_present`.
- Nguồn/giấy phép: SVIRO `zoe_RGB_wholeImage`, license `CC-BY-NC-SA-4.0` theo `qc/pack_manifest.jsonl`.

## Before/after và ca khó

Chờ E chạy `normalize/check` trên `exports/before` và `exports/after`, gửi `reports/before`, `reports/after`, `qc/qc_form.csv`, `qc/review_log.csv` cùng kết quả phân xử bản R2; sau đó D tổng hợp ca khó và bất đồng vào mục này.

## QC và quyết định bàn giao

Chờ E chốt `qc/qc_form.csv` (8 câu), `qc/review_log.csv` và quyết định Release/Hold/Rework; D sẽ liên kết bằng chứng vào đây.

## Phân công và lệnh chạy lại

Phân công chi tiết và vai trò từng người: [TEAM.md](../../TEAM.md) (E cập nhật đủ 5 thành viên). Phần D phụ trách gán độc lập R2 (OMS `w08,w11,w13,w15,w17`; Pose `w08,w13,w20`), đối chiếu bất đồng và chủ trì báo cáo nhóm.

Lệnh chuẩn hóa/kiểm tra từ gốc fork (đã kích hoạt `.venv`):

```bash
python -m oms_lab normalize --input exports/before --manifest work/images.jsonl --out work/before
python -m oms_lab check --input work/before --out reports/before --config config/lab.yaml
python -m oms_lab normalize --input exports/after --manifest work/images.jsonl --out work/after
python -m oms_lab check --input work/after --out reports/after --config config/lab.yaml --fail-on-confirmed-errors
python -m oms_lab compare --before reports/before --after reports/after --out reports/compare
python -m oms_lab strip-metadata
python -m oms_lab verify-submission
```
