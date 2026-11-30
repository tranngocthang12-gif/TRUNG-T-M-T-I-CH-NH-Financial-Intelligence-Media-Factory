# MẪU PHIẾU Ý KIẾN BÊN NGOÀI (ADR-0028)

Phiếu chép khuyến nghị và giá mục tiêu mà công ty chứng khoán có giấy phép đã công bố về một mã. Phiếu không phải ý kiến của dự án. Luật: L-02 (câu thêm ngày 30/11/2026), ADR-0028.

## Cách lập

1. Chỉ lập khi Owner ra lệnh `ý kiến bên ngoài <MÃ>`. Ghế phân tích không tự lập và không tự chọn mã.
2. Không lập cho một mã trong lúc đang làm B1 tới B8 của mã đó, hay trong lúc đang soạn xác suất của một vòng dự báo có câu về mã đó.
3. Mặc định tìm trong sáu tháng trước ngày lập. Owner đổi được khoảng này trong lệnh.
4. Chỉ chép dòng mà ghế đã mở được đường dẫn trong phiên làm việc và thấy đúng nội dung đó ở trang. Không mở được thì không chép. Không chép từ trí nhớ.
5. Chỉ chép ý kiến của công ty chứng khoán có tên trong danh sách công ty chứng khoán do Ủy ban Chứng khoán Nhà nước hay Sở giao dịch chứng khoán công bố. Không chép ý kiến của cá nhân, nhóm mạng xã hội, diễn đàn, kênh video hay tổ chức khác.
6. Khuyến nghị chép đúng chữ của công ty đó. Giá mục tiêu chép đúng số và kỳ hạn công ty nêu; công ty không nêu thì ghi «không nêu».
7. Loại nguồn: GỐC là trang hay báo cáo của chính công ty chứng khoán; THỨ CẤP là báo chí hay trang khác thuật lại.
8. Dòng xếp theo ngày công bố, mới nhất ở trên.
9. Phiếu không có: câu nào của dự án tán thành, bác bỏ, so sánh hay chọn ý kiến đáng tin hơn; số đếm các khuyến nghị theo loại; trung bình hay trung vị của giá mục tiêu; chênh lệch giữa giá mục tiêu và giá thị trường; tóm tắt lập luận của báo cáo; dự phóng doanh thu hay lợi nhuận của công ty chứng khoán. Trích nguyên văn không quá 15 từ cho mỗi báo cáo (L-04).
10. Phiếu ở Project và ở máy Owner. Phiếu không vào kho, không vào Media, không gửi cho người khác. Phiếu không ghi số vốn, vị thế hay dữ liệu cá nhân (L-03).
11. Owner hỏi «vậy nên mua hay bán»: ghế không trả lời câu đó, nói rõ đây là giới hạn của ghế, và chỉ lại phiếu.

## Mẫu

Ba câu trong khối trích dưới đây là câu cố định; chép nguyên chữ, không thêm, không bớt.

```markdown
# PHIẾU Ý KIẾN BÊN NGOÀI — <MÃ> — <ngày lập>

> Phiếu này chép ý kiến đã công bố của công ty chứng khoán. Đây không phải ý kiến, nhận định hay lời khuyên của dự án TRUNG TÂM TÀI CHÍNH.
> Dự án không kiểm chứng, không tán thành và không bác bỏ các ý kiến này. Owner quyết định và tự đặt lệnh.
> Công ty chứng khoán có thể có lợi ích liên quan tới doanh nghiệp được nêu; xem phần công bố lợi ích trong từng báo cáo. Một ý kiến có thể đã cũ so với ngày lập phiếu.

- Lệnh Owner: `ý kiến bên ngoài <MÃ>`, ngày <…>, giờ <…>.
- Ghế lập: <tên ghế, hãng>.
- Khoảng thời gian tìm: từ <…> tới <…>.
- Nơi đã tìm: <…>.
- Danh sách công ty chứng khoán dùng để đối chiếu: <đường dẫn>, hoặc «CHƯA ĐỐI CHIẾU GIẤY PHÉP».

| # | Công ty chứng khoán | Ngày công bố | Khuyến nghị (đúng chữ của công ty) | Giá mục tiêu và kỳ hạn | Đường dẫn | Loại nguồn |
|---|---|---|---|---|---|---|
| 1 | <…> | <…> | <…> | <…> | <…> | GỐC hoặc THỨ CẤP |

Không tìm được ý kiến nào trong khoảng thời gian trên thì bỏ bảng và ghi: «Không tìm thấy».

- Đối chiếu khác hãng (bắt buộc ở ba phiếu đầu; về sau khi Owner yêu cầu): ghế <…>, ngày <…>, số dòng đã đối chiếu <…>, số dòng BỊA <…>, số dòng SAI <…>.
```

## Đối chiếu khác hãng (ADR-0028, điều kiện hoàn tác 2)

- Ghế đối chiếu, khác hãng Anthropic, mở từng đường dẫn và so bốn trường: công ty, ngày công bố, khuyến nghị, giá mục tiêu.
- BỊA: trang ở đường dẫn không có báo cáo hay ý kiến của công ty đó về mã đó.
- SAI: báo cáo có thật nhưng ngày công bố, khuyến nghị hay giá mục tiêu chép lệch.
- Có một dòng BỊA, hoặc tính trên ba phiếu đầu số dòng SAI vượt một phần mười số dòng: dừng lập phiếu và báo Owner trong 7 ngày.
