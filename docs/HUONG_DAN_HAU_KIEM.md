# V23 / NL-08 — Công cụ hậu kiểm chỉ đọc

Phạm vi: ADR-0021 QĐ-K5; ADR-0024 QĐ-N4, QĐ-N7 (V23); ADR-0026 NL-08. Chỉ giúp in danh sách điều kiện đã chạm, chưa chạm, chưa chấm được; không tự chấm, không tính điểm năng lực, không sửa bản đã giao, không tự mở cổng.

## Quy trình ở máy/Project riêng

1. Lấy đúng tệp hồ sơ đã giao và SHA-256 từ phiếu máy ĐẠT **đã ghi tại Project lúc giao**, không dùng SHA tự tính của bản đang mở làm chứng cứ niêm phong.
2. Chạy `python -m tools.hoso.hau_kiem trich --ho-so HO_SO.md --sha256 <SHA_BAN_DA_GIAO>`. Nếu lệch SHA hoặc không nhận diện duy nhất hai mục theo tiêu đề cấp hai Mục 9/Mục 11, dừng. Không sửa hồ sơ để máy đọc được. Với khuôn khác, hậu kiểm thủ công.
3. Ghế phân tích mở cả hai mục, lập JSON danh sách, gồm nguyên văn từng điều kiện, mã điều kiện (thêm số thứ tự nếu một giả thuyết nhiều điều kiện), kỳ theo chữ gốc, số dòng đầu/cuối (tính từ 1). Không tách bỏ chữ phủ định, không thêm ngưỡng hay kỳ mới. Nếu điều kiện không chấm được, giữ nguyên và ghi lý do trong kết quả. Mục 9 cũ không có bảng ADR-0023 thì khai KHONG_AP_DUNG và ghi lý do; máy không tự xác minh. Ghế khác hãng kiểm danh sách đủ và đúng chữ theo QĐ-B1/QĐ-B4; niêm phong danh sách ở Project trước hậu kiểm đầu tiên của tập cổng.
4. Sau công bố, thực hiện B8 bước 5 bằng báo cáo mới, ghế phân tích nhập JSON kết quả. Mỗi khóa phải có một dòng (kể cả CHƯA CHẤM ĐƯỢC), với trạng thái chạm, lý do, mã tệp và trang căn cứ. Trạng thái chạm của điều kiện không thay phán quyết ĐÚNG/SAI/CHƯA RÕ của giả thuyết hay ĐỔI/ĐỔI MỘT PHẦN/GIỮ NGUYÊN của dòng Mục 9.
5. Chạy `python -m tools.hoso.hau_kiem lap --ho-so HO_SO.md --sha256 <SHA_BAN_DA_GIAO> --danh-sach DANH_SACH.json --sha256-danh-sach <SHA_DANH_SACH_DA_NIEM_PHONG> --ket-qua KET_QUA.json`. JSON ra stdout, có ngữ cảnh nguyên văn dòng, nhóm và căn cứ, hash của ba tệp. Đối chiếu với báo cáo mới, ghi sổ kết quả và gửi danh sách theo quy trình 5.4/5.5. Lỗi trả mã thoát 1; không ra danh sách một phần.

Tất cả tệp/hashes/đầu ra của hồ sơ thật chỉ giữ ngoài kho công khai. Không redirect vào thư mục repo, không ghi lên GitHub Actions/Issue, không đưa vị thế/vốn thật vào đầu vào. Không gọi workflow chạy công cụ trên hồ sơ thật. Các tệp JSON dưới đây chỉ là **ví dụ cấu trúc tổng hợp**, chưa chạy.

Danh sách:
```json
{
  "sha256_ho_so": "<64 hex từ bản niêm phong>",
  "muc9": "KHONG_AP_DUNG",
  "ly_do_muc9": "Hồ sơ cũ không có bảng phơi nhiễm",
  "dieu_kien": [
    {"muc": 11, "ma": "H1-1", "ky": "2027Q1", "dong_dau": 7, "dong_cuoi": 7,
     "nguyen_van": "Dòng tiền không thấp hơn lợi nhuận."}
  ]
}
```
Kết quả:
```json
{
  "sha256_ho_so": "<64 hex từ bản niêm phong>",
  "sha256_danh_sach": "<64 hex từ danh sách niêm phong>",
  "ket_qua": [
    {"muc": 11, "ma": "H1-1", "ky": "2027Q1", "trang_thai": "CHƯA CHẤM ĐƯỢC",
     "can_cu": [], "ly_do": "Chưa có tài liệu kỳ ghi trong điều kiện"}
  ]
}
```
Khi ĐÃ CHẠM hoặc CHƯA CHẠM, cần ít nhất một căn cứ dạng `{"ma_tep":"D3","trang":2}`; khi Mục 9 có điều kiện dùng CO_DANH_SACH, lý do không áp dụng là chuỗi rỗng.

## Giới hạn và kiểm thử

- Máy kiểm hash trên byte thực, chữ nguyên văn tại dòng chỉ định, khóa trùng/thiếu/thừa và dạng căn cứ. Máy **không chứng minh** hash do Project ghi đúng thời điểm, đoạn trích đã bao quát đủ điều kiện hay không bị cắt ý, mã/kỳ đúng nghĩa, nguồn đã được ghim/mở thật, hoặc phán quyết đúng. Ngữ cảnh cả dòng và bản trích cả mục giúp người phản biện phát hiện thiếu/sai. Trạng thái KHONG_AP_DUNG là khai báo người đọc, không phải máy chứng nhận. Cần đối chiếu độc lập theo ADR-0026.
- Khuôn có tiêu đề mơ hồ, khối mã hoặc mã hóa không hỗ trợ: dừng và xử lý thủ công, không sửa lại bản niêm phong. Không đọc PDF, không phân tích kế toán, không thay công cụ phiếu máy, không cập nhật sổ, không xác nhận cổng bằng chứng.
- `python -m pytest -q tests/test_hau_kiem.py` chạy ca tổng hợp; kiểm CI chung. Chưa sử dụng hồ sơ FPT/HPG/GAS thật vì các tệp không có trong repo.
- Hoàn tác: bỏ sử dụng V23; B8, sổ kết quả và quy trình thủ công không đổi. Không cần sửa/xóa dữ liệu lịch sử.
