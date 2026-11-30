# V23 / NL-08 — Hậu kiểm chỉ đọc

Phạm vi: ADR-0021 QĐ-K5, ADR-0024 QĐ-N4/QĐ-N7 (V23), ADR-0026 QĐ-B1 và QĐ-B4 điểm 1–3, 6. Công cụ in các trường của sổ kết quả do ghế phân tích nhập, không tự chấm nghĩa, không ghi sổ, không tính điểm/cổng. Không thay B8/5.4/5.5. Chưa có bản phát hành; lược đồ bản Draft c3c354d được thay bằng lược đồ này để đủ ADR.

## 1. Làm việc ngoài kho công khai

Chạy từ gốc kho, dùng đường dẫn tuyệt đối tới thư mục riêng, ví dụ trên Windows:

```
python -B -m tools.hoso.hau_kiem trich --ho-so "C:\TTC_RIENG\HO_SO.md" --sha256 <SHA_BAN_DA_GIAO>
python -B -m tools.hoso.hau_kiem lap --ho-so "C:\TTC_RIENG\HO_SO.md" --sha256 <SHA_BAN_DA_GIAO> --danh-sach "C:\TTC_RIENG\DANH_SACH.json" --sha256-danh-sach <SHA_DANH_SACH_DA_NIEM_PHONG> --ket-qua "C:\TTC_RIENG\KET_QUA.json"
```

SHA phải lấy từ phiếu máy và danh sách đã niêm phong tại Project, không tự băm bản đang mở rồi gọi đó là bản đã giao. Trích nguyên văn cả Mục 9/11, người phân tích lập danh sách đủ mọi điều kiện; không sửa hồ sơ cho hợp máy. Tập cổng ba hồ sơ phải có danh sách đầy đủ, đối chiếu khác Anthropic, khóa trước hậu kiểm đầu tiên. Mỗi JSON danh sách là một phần của danh sách cổng, có mã, bản và SHA riêng; ghế phân tích giữ liên kết/niêm phong toàn bộ tập ở Project.

Mọi hồ sơ, SHA thật, báo cáo, danh sách, kết quả và stdout giữ ngoài repo, không chạy Actions trên dữ liệu riêng. Công cụ ghi stdout UTF-8 bằng byte; nếu lưu dùng đường dẫn riêng, kiểm mã thoát và đọc lại JSON; shell có thể tự đổi bảng mã khi chuyển hướng (đặc biệt Windows PowerShell 5.1); ưu tiên cmd.exe hoặc PowerShell 7.4 trở lên khi lưu stdout, kiểm byte UTF-8 và đọc lại nguyên văn JSON trên máy trước khi sử dụng. Chưa kiểm trên Windows thật. Lỗi đọc/kiểm trả 1, lỗi ghi đầu ra trả 1 và báo bỏ đầu ra dở, lỗi cú pháp CLI của argparse trả 2. Không coi đầu ra dở là hợp lệ.

## 2. Lược đồ danh sách (ví dụ tổng hợp)

```json
{
  "ma_ck": "SYNTH", "ban": "bản giả", "sha256_ho_so": "<SHA từ Project>",
  "muc9": "KHONG_AP_DUNG", "ly_do_muc9": "Hồ sơ cũ không có bảng",
  "dieu_kien": [
    {"muc": 11, "ma": "H1-1", "ky": "2027Q1", "dong_dau": 7, "dong_cuoi": 7,
     "nguyen_van": "Dòng tiền không thấp hơn lợi nhuận."}
  ]
}
```

Mỗi khóa điều kiện/kỳ đúng chữ gốc, thêm số thứ tự nếu nhiều điều kiện, tách kỳ khi gốc có nhiều kỳ. Mục 9 có bảng: CO_DANH_SACH, lý do rỗng. KHONG_AP_DUNG do người đọc khai, không tự chứng nhận. Mã/kỳ/mã tệp/nhãn định danh phải NFC, không khoảng trắng đầu/cuối hoặc lặp, không ký tự điều khiển/vô hình thuộc các nhóm C, Zl, Zp, Mn, Mc, Me, U+2800, ký tự có FILLER trong tên Unicode hoặc khoảng trắng khác dấu cách thường. Dùng chữ Việt NFC dựng sẵn; nếu định danh cần ký tự ngoài khuôn này, xử lý thủ công, không sửa hồ sơ đã niêm phong. Không tự chuẩn hóa chữ hồ sơ. Chặn cùng đoạn (mục, khoảng dòng, nguyên văn, kỳ) dưới nhiều mã; trường hợp có lý do ngoại lệ phải xử lý thủ công. Không đảm bảo nhận ra các từ đồng nghĩa hoặc chữ nhìn giống nhau thuộc bảng chữ khác.

## 3. Lược đồ kết quả B8 và thời điểm hậu kiểm (ví dụ tổng hợp)

```json
{
  "sha256_ho_so": "<SHA từ Project>",
  "sha256_danh_sach": "<SHA danh sách từ Project>",
  "lan_hau_kiem": {
    "ma_bao_cao": "R1", "ky_bao_cao": "2027Q1", "hinh_thuc": "THEO SỰ KIỆN",
    "ngay_cong_bo": "2027-05-01", "ngay_phat_hien": "2027-05-02", "ngay_gui": null
  },
  "ket_qua": [
    {"muc": 11, "ma": "H1-1", "ky": "2027Q1",
     "trang_thai": "CHƯA CHẤM ĐƯỢC", "can_cu": [],
     "ly_do": "Chưa đủ tài liệu kỳ ghi trong điều kiện",
     "ngay_cham": "2027-05-02", "phan_quyet": "CHƯA RÕ",
     "tai_lieu_con_thieu": ["Thuyết minh dòng tiền"],
     "nguyen_nhan": null,
     "doi_chieu": {"trang_thai": "CHƯA KIỂM", "nha_cung_cap": null, "ghe": null,
                   "ngay": null, "pham_vi": null, "y_phan_tich": null, "y_doi_chieu": null}}
  ]
}
```

- `ma_bao_cao` giữ cùng mã báo cáo gốc khi chạy lại định kỳ hoặc theo sự kiện; `ky_bao_cao` là kỳ báo cáo thực tế, không nhất thiết đồng nhất với kỳ điều kiện. Ngày dạng YYYY-MM-DD, ngày công bố ≤ phát hiện ≤ gửi nếu đã gửi. `ngay_gui: null` khi chưa gửi; sau khi gửi ghi ngày thật ở Project. Ngày chấm không trước phát hiện; ngày đối chiếu không trước chấm, có thể sau gửi. Hình thức ĐỊNH KỲ hoặc THEO SỰ KIỆN. Cờ phát hiện muộn >14 ngày, gửi >7 ngày chỉ tính từ ngày khai, không xác thực ngày.
- Mỗi khóa có đúng một kết quả, kể cả CHƯA CHẤM ĐƯỢC. Mục 11 nhận ĐÚNG/SAI/CHƯA RÕ; Mục 9 nhận ĐỔI/ĐỔI MỘT PHẦN/GIỮ NGUYÊN/CHƯA CHẤM ĐƯỢC. Trạng thái chạm riêng với phán quyết; không tự suy ra một từ trường kia. Khi đã/chưa chạm hoặc phán quyết đã rõ cần căn cứ tệp/trang. Khi chưa rõ/chưa chấm được ghi lý do và tài liệu còn thiếu (nếu bản gốc không chấm được dù có thêm tài liệu, ghi rõ điều đó, không bịa tài liệu).
- Chỉ với phán quyết SAI, `nguyen_nhan` là object thay vì null:
```json
{"loai":"LỖI DỮ KIỆN","nguon_truoc":[{"ma_tep":"D1","trang":1}],
 "nguon_sau":[{"ma_tep":"D2","trang":2}],"ly_do":"Giải trình liên quan",
 "loi_phu":[],"thieu_nguon":""}
```
  Sáu nhãn nguyên nhân đúng QĐ-B4 điểm 2. Nếu thiếu nguồn trước/sau, khai rõ trong thieu_nguon, không bịa mã/trang; ghế đối chiếu quyết định loại có đứng hay không. Lý do, lỗi phụ, hai ý kiến giữ nguyên chữ, không tự suy ra nguyên nhân hay lỗi liên quan.
- Đối chiếu CHƯA KIỂM: mọi trường còn lại null. ĐỒNG Ý: khai nhà cung cấp (OpenAI, Google hoặc xAI), tên ghế, ngày, các trường bất đồng null. KHÔNG ĐỒNG Ý: thêm phạm vi PHÁN QUYẾT, NGUYÊN NHÂN hoặc CẢ HAI, nguyên văn cả hai ý. Chỉ SAI có bất đồng nguyên nhân. Nhà cung cấp là tự khai, máy không xác thực danh tính. Ghế khác ngoài ba ghế trên xử lý thủ công.
- Công cụ in nguyên phán quyết/nguồn/ý kiến và trường `trang_thai_theo_doi_chieu` cho chính dòng đó: bất đồng phán quyết => CHƯA RÕ/CHƯA CHẤM ĐƯỢC, không tính như kết quả rõ; chỉ bất đồng nguyên nhân của SAI => giữ SAI, loại CHƯA RÕ. Nhóm danh sách dùng trạng thái chạm sau quy tắc bất đồng. Đây là cách đọc thận trọng có chủ ý: không trình bày một điều kiện đang bất đồng phán quyết như đã có kết luận rõ trong danh sách QĐ-N4; trạng thái gốc vẫn nguyên vẹn để người đối chiếu xử lý, không tự quyết định cổng QĐ-B1. CHƯA KIỂM vẫn mang nhãn CHƯA KIỂM, không tự nâng kết quả. Khi giải quyết bất đồng, ghi dòng lịch sử mới tại Project, không xóa dòng cũ.
- Output có khóa sổ bốn phần [mã, SHA hồ sơ, mã điều kiện, kỳ] và định danh lần hậu kiểm [mã, SHA hồ sơ, mã báo cáo, kỳ báo cáo], không phụ thuộc hình thức. Mã báo cáo ổn định do ghế giữ; máy không nhận biết hai mã thực ra là một báo cáo. Mỗi dòng có ngữ cảnh, ngày chấm, căn cứ, phán quyết, nguyên nhân, đối chiếu. Người giữ sổ xác định trạng thái hiện hành theo lịch sử và quy trình 5.4/5.5, giữ phán quyết đã đủ nguồn đúng kỳ; công cụ chỉ in, không đọc lịch sử, không đếm lũy kế, không xác nhận cổng, không thay các trường riêng ADR-0023/0025.

## 4. Giới hạn, kiểm thử và hoàn tác

Máy chỉ kiểm byte/hash, lược đồ, dạng ngày/khóa/nguồn, ranh giới mục theo khuôn Markdown cấp hai LF/CRLF, trích đoạn duy nhất trong phạm vi dòng, đủ khóa so với danh sách và quy tắc bất đồng khai báo. Tiêu đề dạng Mục 11.5, xuống dòng Unicode, khối mã, chú thích HTML, tiêu đề cấp hai thụt lề bị từ chối; khuôn khác hoặc phức tạp dùng thủ công. Không chứng minh danh sách đủ điều kiện, trích hết vế nghĩa, mã/kỳ đúng, danh tính/ngày/nguồn khai đúng, tính đúng của B8, đã xử lý bất đồng hay hiệu quả đầu tư. Cần đối chiếu nguyên tác và người chấm khác hãng. Ngữ cảnh cả dòng giúp phát hiện trích thiếu chữ. Không sửa hồ sơ đã niêm phong.

Chạy `python -B -m pytest -q tests/test_hau_kiem.py` trên dữ liệu tổng hợp. Ca Windows chỉ mô phỏng PYTHONIOENCODING, chưa kiểm máy Windows thật; chưa kiểm ba hồ sơ FPT/HPG/GAS thật. Hoàn tác: bỏ dùng V23; B8 và sổ kết quả thủ công giữ nguyên.
