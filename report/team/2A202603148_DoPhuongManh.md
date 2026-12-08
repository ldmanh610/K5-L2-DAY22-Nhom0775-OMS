# Báo cáo cá nhân Day 22 OMS — Đỗ Phương Mạnh

MSSV `2A202603148` · Nhóm 0775 · Ca sáng `class-a`

## Phần việc phụ trách

Rà và sửa box OMS trên 10 ảnh `d22_wa11.jpg`–`d22_wa20.jpg`. Đã lưu lượt sửa đầu vào hai job CVAT local, mỗi job 5 ảnh.

## Đóng góp và kiểm chéo

- Tăng sáng để rà ảnh tối, đối chiếu box với vật thể nhìn thấy và kiểm tra lại thuộc tính theo sơ đồ ghế.
- Với `d22_wa12.jpg`, đổi box thùng carton ở S5 sang `item`. Điền `belt=unknown` cho người ở S3 vì vùng dây thiếu bằng chứng.
- Với `d22_wa14.jpg`, giữ một box người ở S3 sau khi xác nhận hai box khởi tạo cùng bao một người.
- Với `d22_wa16.jpg`, xác định box S3 là túi và đổi sang `item`. Giữ box ghế trẻ trống ở S5.
- Đã review chéo OMS của Hưng trên `d22_wa01.jpg`–`d22_wa05.jpg` bằng ảnh gốc và hai bản export. Bản sau có 8 box, 0 ERROR và 2 REVIEW `R_PENDING` vì cờ `can_review` đã bật trên hai box trẻ.
- Tại `d22_wa05.jpg` (S3), phần vai–hông tối và bị ghế che một phần. Đề nghị kiểm lại căn cứ cho `belt=not_fastened` và dùng `unknown` nếu không xác định được.
- Đối chiếu Pose cho `d22_wa03.jpg` (S3) và `d22_wa05.jpg` (S3). Bản trước có skeleton nhưng cả hai thiếu mốc đầu ID 1–5 đủ căn cứ. Bản sau đã gỡ hai skeleton và vẫn giữ box OMS.
- Đã đối chiếu hoàn tất với bản độc lập R2 của Trang trên 4 ảnh `d22_wa11.jpg`, `d22_wa13.jpg`, `d22_wa15.jpg`, `d22_wa17.jpg` (100% khớp `label`/`seat`/`age`, `0` lỗi trẻ em; chốt giữ R1 cho `wa11` `belt=unknown`, `wa13` túi hồng ôm đủ quai, `wa15` `can_review=false` cho adult và `occluded=true` cho các box cắt mép khung hình).

## Bằng chứng

- Kiểm chứng bàn giao trên commit nộp bài `1c68572`. So sánh XML xuất từ hai job của C với lát cắt `d22_wa11.jpg`–`d22_wa20.jpg` trong `exports/after/oms.xml`. Cả 10 ảnh khớp theo tên lớp, tọa độ, cờ `occluded` và các thuộc tính của từng box. Tổng cộng 24 box gồm 11 `person`, 9 `child_seat` và 4 `item`.
- Bản export riêng dùng CVAT for images 1.1 (`work/slices/C_manhdo/after_oms.xml` → gộp vào `exports/after/oms.xml`). Checker Day 22 xác nhận 10 ảnh, 24 box, 0 ERROR và 5 REVIEW `R_PENDING` từ cờ `can_review` trên box trẻ.
- Bằng chứng đối chiếu chung của nhóm tại `qc/review_log.csv`, `qc/qc_form.csv` và `report/team/group_report.md`.

### Dòng bàn giao cho review log của nhóm

```csv
image,issue,status,reason,reviewer
d22_wa05.jpg,Kiểm lại belt=not_fastened của box person ở S3 (ccd364e53932983f-b1),confirmed,Vùng vai–hông tối (mean_luma=10.3) và bị ghế che một phần; dây đỏ xe treo thẳng bên trụ nhưng đai nôi khó quan sát rõ nên ghi nhận cần lưu ý/dùng unknown nếu thiếu căn cứ.,Đỗ Phương Mạnh
```
