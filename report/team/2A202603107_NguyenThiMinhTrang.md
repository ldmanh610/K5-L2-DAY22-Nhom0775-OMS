# Báo cáo cá nhân Day 22 OMS

## Phần việc phụ trách

Vai trò D: Annotator độc lập lượt 2 (R2) + Report Lead. Gán độc lập từ ảnh trống, không mở nhãn A/B/C hay `work_noisy.xml` trước khi export:

- OMS: `w08,w11,w13,w15,w17` → `d22_wa08/11/13/15/17.jpg`
- Pose 17: `w08,w13,w20` → `d22_wa08/13/20.jpg`

Phụ trách chủ trì hoàn thiện `report/team/group_report.md` và rà soát nhất quán số liệu toàn nhóm.

## Đóng góp và kiểm chéo

- Gán 8 lượt annotation trên 6 ảnh unique; export `work_r2/oms_r2.xml` (5 ảnh) và `work_r2/pose_r2.xml` (3 ảnh), gửi E qua file local/`trang_r2_xmls.zip`, không commit `work_r2/`.
- Tự soát trước export bằng CVAT API: OMS 14 shapes (person 8, child_seat 5, item 1); Pose 4 skeleton đủ 17 ID `1..17`, đạt scope; đã sửa `d22_wa15.jpg` `can_review=true` cho trẻ, `d22_wa08.jpg` skeleton phải `seat=S5`, `d22_wa20.jpg` `seat=S5`.
- Sẽ bổ sung kết quả phân xử bất đồng và phần kiểm chéo sau khi E gửi `reports/`, `qc_form.csv`, `review_log.csv`.

## Bằng chứng

- CVAT R2: `class-a-Nhom0775-OMS-R2` (task/job 23), `class-a-Nhom0775-Pose-R2` (task/job 24), assignee `minhtrang`.
- XML local: `work_r2/oms_r2.xml`, `work_r2/pose_r2.xml` (không commit).
- Seat map/package: `config/seat_maps/zoe_rear.json`, `qc/pack_manifest.jsonl` (ca `class-a`, license `CC-BY-NC-SA-4.0`).
- Ví dụ đã sửa trước export: `d22_wa15.jpg` person `age=child` + `can_review=true`; `d22_wa08.jpg` hai skeleton `seat` S3/S5; `d22_wa20.jpg` skeleton `seat=S5`.
