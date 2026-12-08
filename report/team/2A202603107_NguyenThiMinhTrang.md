# Báo cáo cá nhân Day 22 OMS — Nguyễn Thị Minh Trang (`2A202603107`)

## Phần việc phụ trách

- **Vai trò:** Annotator độc lập lượt 2 (R2) + Report Lead (Nhóm 0775 · K5-L2 · Ca sáng `class-a`, gói `class-a-student`).
- **OMS R2 (ảnh trống — 5 ảnh):** Gán độc lập `person`, `child_seat`, `item` cùng `seat`, `age`, `belt`, `can_review`, `occluded` trên `d22_wa08.jpg`, `d22_wa11.jpg`, `d22_wa13.jpg`, `d22_wa15.jpg`, `d22_wa17.jpg`.
- **Pose 17 R2 (ảnh trống — 3 ảnh):** Gán skeleton 17 điểm (ID chẵn = phải ảnh, ID lẻ = trái ảnh, `outside` giữ ID) trên `d22_wa08.jpg`, `d22_wa13.jpg`, `d22_wa20.jpg`.
- **Report Lead:** Chủ trì `report/team/group_report.md`, rà soát nhất quán số liệu nhóm và liên kết bằng chứng QC/báo cáo.
- Không mở nhãn A/B/C hay `work_noisy.xml` trước khi export R2.

## Đóng góp và kiểm chéo

- Tạo/kiểm tra CVAT R2: `class-a-Nhom0775-OMS-R2` (task/job `23`, 5 ảnh) và `class-a-Nhom0775-Pose-R2` (task/job `24`, 3 ảnh), assignee `minhtrang`, không prelabel.
- Gán xong và tự soát bằng CVAT API: OMS `14` shapes (`person 8`, `child_seat 5`, `item 1`); Pose `4` skeleton đủ `17/17` ID, đạt scope. Đã sửa trước export: `d22_wa15.jpg` `age=child` + `can_review=true`; `d22_wa08.jpg` skeleton phải `seat=S5`; `d22_wa20.jpg` `seat=S5`.
- Export `work_r2/oms_r2.xml`, `work_r2/pose_r2.xml` (CVAT for images 1.1, không Save images), đóng gói `work_r2/trang_r2_xmls.zip` gửi E; không commit `work_r2/`.
- Kết quả đối chiếu R1 vs R2 do E chạy (`src.oms_qc_suite full-audit`): OMS `14` box đạt `Box F1 = 1.0000`, `Mean IoU = 0.9650`, `label/seat/age` khớp `100%` (`κ = 1.0000`), `0` lỗi trẻ em; Pose `4` skeleton đạt `Mean OKS = 0.9710`, `PCK@5px = 69.0%`, `0` đảo trái/phải.
- Tham gia phân xử các bất đồng. E chốt giữ R1 ở các ca: `belt` `d22_wa11.jpg S5` (`unknown`), `item` `d22_wa13.jpg S5` (box ôm trọn quai), `can_review=false` ở `d22_wa08/wa15` adult, `occluded=true` cho box chạm biên `wa11/wa13/wa15/wa17`; ghi nhận chênh gối `J14/J15` ở `d22_wa08.jpg S5` vào `qc/review_log.csv`.
- Ghi nguồn công cụ/AI (theo `RULES.md`): có dùng trợ lý AI hỗ trợ kiểm tra CVAT API, đối chiếu số liệu và soạn báo cáo; toàn bộ nhãn/tọa độ do tôi tự gán và kiểm trên CVAT.

## Bằng chứng

- CVAT R2: `class-a-Nhom0775-OMS-R2` (task/job `23`), `class-a-Nhom0775-Pose-R2` (task/job `24`), assignee `minhtrang`.
- XML local (không commit): `work_r2/oms_r2.xml`, `work_r2/pose_r2.xml`, `work_r2/trang_r2_xmls.zip`.
- Số liệu tổng hợp: [group_report.md](group_report.md) mục Before/after & QC; `qc/qc_form.csv`, `qc/review_log.csv`, `reports/compare/compare.json` (do E chốt).
- Seat map/package: `config/seat_maps/zoe_rear.json` (`zoe_rear_v1`), `qc/pack_manifest.jsonl` (ca `class-a`, license `CC-BY-NC-SA-4.0`).
- Ví dụ đã sửa trước export: `d22_wa15.jpg` person `age=child` + `can_review=true`; `d22_wa08.jpg` hai skeleton `seat` S3/S5; `d22_wa20.jpg` skeleton `seat=S5`.
