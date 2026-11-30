# MẪU PHIẾU SOÁT SỰ CỐ (ADR-0029)

Phiếu liệt kê sự cố khách quan đã được công bố của các mã Owner nêu, kèm nguồn. Phiếu không phải nhận định, xếp hạng hay lời khuyên của dự án. Căn cứ: ADR-0029.

## Cách lập

1. Chỉ lập khi Owner ra lệnh `soát sự cố <MÃ 1> <MÃ 2> …`, tối đa mười mã một lệnh. Chỉ lập cho mã Owner nêu tên; không tự thêm, bớt hay chọn mã. Owner nêu một rổ chỉ số hay hơn mười mã: xin Owner nêu lại theo từng nhóm tối đa mười mã.
2. Không lập cho một mã trong lúc đang làm B1 tới B8 của mã đó, hay trong lúc đang soạn xác suất của một vòng dự báo có câu về mã đó.
3. Khoảng thời gian mặc định: 36 tháng trước ngày lập. Với S4, ghi thêm trạng thái tại ngày lập. Owner đổi được khoảng này trong lệnh.
4. Mỗi mã có một bảng bảy dòng, S1 tới S7. Mỗi dòng mang đúng một kết quả: CÓ, KHÔNG THẤY hoặc CHƯA KIỂM ĐƯỢC.
5. CÓ:
   - Đã mở đường dẫn trong phiên làm việc và thấy đúng nội dung đó. Không chép từ trí nhớ.
   - Văn bản gốc: của chính doanh nghiệp, của sở giao dịch, của Ủy ban Chứng khoán Nhà nước, của cơ quan nhà nước khác, hay báo cáo của công ty kiểm toán in trong báo cáo tài chính. Báo chí, diễn đàn, mạng xã hội không đủ cho CÓ.
   - Kiểm chủ thể: tên doanh nghiệp trên văn bản trùng tên doanh nghiệp của mã. Văn bản của công ty mẹ, công ty con, công ty liên kết hay công ty trùng một phần tên không tính.
   - Ghi ngày, tên văn bản, đường dẫn, và trích không quá 15 từ (L-04).
6. KHÔNG THẤY: ghi nơi đã tìm. KHÔNG THẤY chỉ có nghĩa là không tìm thấy ở những nơi đã ghi.
7. CHƯA KIỂM ĐƯỢC: ghi lý do. Chỉ thấy báo chí đưa tin mà không lần được văn bản gốc: ghi đường dẫn bài báo và chữ «chỉ có nguồn thứ cấp».
8. S5: CÓ khi văn bản giải trình của doanh nghiệp cho thấy lợi nhuận sau thuế sau kiểm toán hay soát xét thấp hơn số tự lập đã công bố cho cùng kỳ, hoặc khi hai báo cáo của cùng kỳ (tự lập, và đã kiểm toán hay soát xét) ghi số sau kiểm toán hay soát xét thấp hơn số tự lập. Ghi cả hai số và hai đường dẫn. Số sau kiểm toán hay soát xét bằng hay cao hơn số tự lập thì không phải sự cố S5.
9. S7: chỉ ghi «doanh nghiệp» hay «người nội bộ»; không ghi tên, chức danh hay chi tiết nào nhận ra được người đó. Chỉ ghi CÓ khi văn bản gốc, của cơ quan nhà nước hay công bố thông tin của chính doanh nghiệp, nêu đúng tên doanh nghiệp của mã; văn bản về pháp nhân khác mà chỉ nhắc tới tên mã không tính. Thấy văn bản gốc về việc đình chỉ điều tra, đình chỉ vụ án hay miễn trách nhiệm hình sự trong vụ đó thì ghi kèm trong cùng ô.
10. Phiếu không có: điểm F, M, Z hay tỷ số tài chính; nhận định về doanh nghiệp; giá cổ phiếu; lời mua, bán, nắm giữ; chữ «loại», «nên bỏ», «đáng quan tâm», «an toàn» hay chữ cùng nghĩa. Không đếm số ô CÓ thành điểm, không xếp mã theo số sự cố, không cân loại này nặng hơn loại kia.
11. Phiếu ở Project và ở máy Owner. Phiếu không vào kho, không vào hồ sơ mã, bản phản biện, sổ kết quả hay vòng dự báo, và không gửi cho người khác. Phiếu không ghi số vốn, vị thế hay dữ liệu cá nhân của Owner (L-03).

## Bảy loại sự cố

S1 tới S5 lấy từ danh sách của ADR-0025 QĐ-L2 điểm 5; phiếu thêm, chỉ cho phiếu: ở S1, kết luận soát xét ngoại trừ, trái ngược, hay từ chối đưa ra kết luận của báo cáo bán niên; ở S4, tạm ngừng giao dịch và hủy niêm yết bắt buộc. S6 và S7 chỉ dùng cho phiếu.

| Mã loại | Sự cố |
|---|---|
| S1 | Ý kiến kiểm toán khác «chấp nhận toàn phần» (ngoại trừ, trái ngược, từ chối đưa ra ý kiến) ở báo cáo tài chính năm đã kiểm toán; hay kết luận soát xét ngoại trừ, trái ngược, hay từ chối đưa ra kết luận ở báo cáo tài chính bán niên đã soát xét |
| S2 | Điều chỉnh hồi tố số đã công bố |
| S3 | Chậm trả gốc hay lãi của khoản vay hay trái phiếu |
| S4 | Cổ phiếu bị sở giao dịch đưa vào diện cảnh báo, kiểm soát hay hạn chế giao dịch; bị tạm ngừng giao dịch; hay bị hủy niêm yết bắt buộc |
| S5 | Lợi nhuận sau thuế sau kiểm toán hay soát xét thấp hơn số doanh nghiệp tự lập đã công bố cho cùng kỳ |
| S6 | Quyết định xử phạt vi phạm hành chính trong lĩnh vực chứng khoán của Ủy ban Chứng khoán Nhà nước đối với doanh nghiệp |
| S7 | Khởi tố vụ án hay khởi tố bị can mà văn bản gốc nêu đúng tên doanh nghiệp của mã: doanh nghiệp là pháp nhân bị khởi tố, hay bị can được nêu là người nội bộ của doanh nghiệp (thành viên hội đồng quản trị, ban kiểm soát, ban điều hành, kế toán trưởng) |

## Mẫu

Ba câu trong khối trích dưới đây là câu cố định; chép nguyên chữ, không thêm, không bớt.

```markdown
# PHIẾU SOÁT SỰ CỐ — <MÃ 1>, <MÃ 2>, … — <ngày lập>

> Phiếu này liệt kê sự cố đã được công bố của các mã Owner nêu. Đây không phải nhận định, xếp hạng hay lời khuyên của dự án TRUNG TÂM TÀI CHÍNH.
> Có sự cố không cho biết giá cổ phiếu sẽ đi thế nào; không thấy sự cố không có nghĩa là doanh nghiệp tốt. KHÔNG THẤY chỉ có nghĩa là không tìm thấy ở những nơi đã ghi.
> Bảy loại sự cố không nặng như nhau, và phiếu không cân. Owner đọc nội dung từng ô, quyết định và tự đặt lệnh.

- Lệnh Owner: `soát sự cố <…>`, ngày <…>, giờ <…>.
- Ghế lập: <tên ghế, hãng>.
- Khoảng thời gian: từ <…> tới <…>.

## <MÃ> — <tên doanh nghiệp đầy đủ>

| Loại | Kết quả | Ngày | Văn bản và đường dẫn | Trích (≤ 15 từ) | Nơi đã tìm, hay lý do chưa kiểm được |
|---|---|---|---|---|---|
| S1 | CÓ / KHÔNG THẤY / CHƯA KIỂM ĐƯỢC | <…> | <…> | <…> | <…> |
| S2 | … | | | | |
| S3 | … | | | | |
| S4 | … (ghi thêm trạng thái tại ngày lập) | | | | |
| S5 | … (CÓ: ghi hai số và hai đường dẫn; chỉ khi số sau kiểm toán hay soát xét thấp hơn) | | | | |
| S6 | … | | | | |
| S7 | … (ghi «doanh nghiệp» hay «người nội bộ»; không ghi tên, chức danh) | | | | |

(Lặp lại bảng cho từng mã.)

## Tổng

- Mã có ít nhất một ô CÓ: <các mã, theo thứ tự chữ cái>, hoặc «không có».
- Mã có bảy ô đều KHÔNG THẤY: <các mã, theo thứ tự chữ cái>, hoặc «không có».
- Mã còn lại (có ô CHƯA KIỂM ĐƯỢC, không có ô CÓ): <các mã, theo thứ tự chữ cái>, hoặc «không có».

- Đối chiếu khác hãng (bắt buộc ở ba phiếu đầu; về sau khi Owner yêu cầu): ghế <…>, ngày <…>, số ô CÓ đã mở <…>, ĐÚNG <…>, BỊA <…>, SAI <…>; số ô S4 và S6 đã tìm lại <…>, BỎ SÓT <…>.
```

## Đối chiếu khác hãng (ADR-0029, điều kiện hoàn tác 2)

- Ghế đối chiếu, khác hãng Anthropic, mở mọi ô CÓ và ghi ĐÚNG, BỊA hay SAI.
- BỊA: văn bản ở đường dẫn không có sự cố đó, hay là văn bản của doanh nghiệp khác.
- SAI: sự cố có thật nhưng loại, ngày hay nội dung chép lệch.
- Với S4 và S6 của mọi mã, ghế đối chiếu tự tìm lại ở nơi phiếu đã ghi; thấy sự cố mà phiếu ghi KHÔNG THẤY thì ghi BỎ SÓT.
- Có một ô BỊA: dừng lập phiếu và báo Owner trong 7 ngày. Tính trên ba phiếu đầu, số ô SAI vượt một phần mười số ô CÓ, hay có ít nhất một ô BỎ SÓT: báo Owner trong 7 ngày kèm danh sách.
