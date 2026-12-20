# Chấm phiếu trắc nghiệm THPT 2025 bằng xử lý ảnh

Project Xử lý ảnh 2025.2, Đề 1. Hệ thống nhận ảnh chụp hoặc ảnh quét phiếu trả lời mẫu THPT 2025 và:

- **Nắn phiếu**: phiếu nghiêng, xoay 90°/180° hoặc bị cắt một phần vẫn nắn được nhờ 38 vạch định vị (có dự phòng ngưỡng thích nghi), 9 khung bảng, căn mẫu ECC và dịch cục bộ từng khối ô.
- **Đo tâm & đọc phiếu**: dò tâm ô thích ứng theo ngưỡng động vùng, giải mã bằng ngưỡng tương đối (phân vị 25%) cho SBD, mã đề, Phần I (40 câu), Phần II (8 câu đúng/sai), Phần III (6 câu trả lời ngắn).
- **Báo cảnh báo**: tô nhiều ô, tô mờ, vết bẩn/lệch tâm, cột trống ở giữa, phiếu bị cắt, sai mẫu phiếu.
- **Chấm điểm**: tự động nạp `dap_an.csv` chuẩn thang 10 điểm THPT 2025 (tính điểm phi tuyến cho Phần II, so khớp cả chuỗi lẫn giá trị số cho Phần III).
- **Xuất kết quả**: `output.json` theo mẫu của đề (gồm cả phiếu lỗi), `ket_qua.csv` mở bằng Excel, và ảnh kiểm tra `kiem_tra/` (2 chế độ màu rõ ràng: chỉ nhận diện hoặc chấm điểm xanh lá đúng / đỏ sai).
- **Giao diện** tkinter (`app.py`): chọn thư mục hoặc ảnh lẻ, thanh thống kê điểm, bộ lọc nhanh (*Tất cả / Có cảnh báo / Phiếu lỗi*), tab xem **Ảnh kiểm tra** tự co giãn + nút *Mở ảnh lớn*, và tab **Chi tiết từng câu** (kèm lọc *Chỉ xem câu sai*).
- **Đánh giá độ chính xác**: so với đáp án chuẩn và kiểm thử độ bền dưới nhiều điều kiện ảnh (`danh_gia.py`).

```
pip install -r requirements.txt
python app.py                 giao diện
python main.py <thư_mục_ảnh>  dòng lệnh
```

Xem hướng dẫn đầy đủ (cài đặt, sử dụng, định dạng file, xử lý lỗi) trong [HUONG_DAN.md](HUONG_DAN.md).
