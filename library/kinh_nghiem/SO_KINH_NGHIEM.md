# Sổ kinh nghiệm đầu tư (ADR-0027)

Bài học của các nhà đầu tư và nhà nghiên cứu, cùng bài học từ các vụ thất bại, viết lại bằng lời của dự án. Sổ không chép sách. Luật của sổ ở ADR-0027.

## Đọc trước khi dùng

- **Tài liệu đọc, chưa dùng trong hồ sơ.** Tới ngày cổng bằng chứng của ADR-0026 mở, sổ không được dùng trong hồ sơ mã, phiếu máy, bản phản biện hay việc đo. Sau đó muốn dùng thì phải đi theo ADR-0026 QĐ-B1 điểm 4 (ADR-0027 QĐ-E2).
- **Kinh nghiệm là câu hỏi, không phải bằng chứng.** Mỗi dòng của nhóm A tới G có một câu hỏi soi, viết để trả lời bằng tệp gốc đã ghim, và cột «Mục» ghi mục hồ sơ mà câu hỏi nhắm tới. Không tài liệu nào của dự án lấy sách hay dòng của sổ làm căn cứ cho một câu về doanh nghiệp (ADR-0027 QĐ-E3).
- **Cấp nguồn.** NHỚ: ghế soạn viết từ hiểu biết của mình về nguyên tác, chưa mở sách, chưa có trang; theo L-01 tối đa hạng OBSERVATION. CÓ TRANG: đã có người mở sách, ghi tên bản, năm in, trang và trích không quá 15 từ (L-04), và một ghế khác hãng với ghế ghi đã đối chiếu ý với trang. Bản đầu (29/11/2026) toàn bộ là NHỚ. Ghế soạn: Claude Project TTC (Anthropic).
- **Trùng việc đã có.** Dòng nào trùng một trong mười lăm điểm soi hay một bước đã có của quy trình thì ghi «trùng điểm soi n» hay tên bước. Sổ không thay, không sửa điểm soi, khung mười hai mục hay bước nào của B1 tới B8.
- **Mục 8 và Mục 10.** Mục 8 (định giá) đang khóa theo L-02 và ADR-0019 QĐ-P13; Mục 10 chỉ mô tả. Dòng của nhóm A tới G không nói về giá cổ phiếu, định giá, điểm mua bán hay xu hướng giá; bài học loại đó nằm ở nhóm KL (ADR-0027 QĐ-E3 điểm 2). Nhóm KL không dùng trong hồ sơ, kể cả sau khi cổng mở (ADR-0027 QĐ-E2 điểm 4).
- **Các trường phái trái nhau.** Cột «Ngược với» ghi chủ trương trái chiều của trường phái khác; dấu «—» nghĩa là ghế soạn không biết trường phái nào nói ngược với dòng đó. Dự án không chọn trường phái, tỷ trọng hay mức lỗ thay Owner.
- **Lời nhắc chung.** Các tín hiệu lợi suất mà nghiên cứu học thuật đã công bố yếu đi rõ sau khi công bố (McLean và Pontiff, 2016; NHỚ). Quy tắc trong sách được nhiều người biết cũng có thể như vậy; câu này là suy luận của ghế soạn. Sổ không hứa lợi nhuận.
- Mã BH không đổi và không dùng lại. Dòng bỏ thì ghi BỎ kèm lý do, không xóa. Thêm hay sửa dòng theo ADR-0027 QĐ-E4.

## Nhóm A — Hiểu doanh nghiệp (Mục 1, Mục 2)

| Mã | Nguồn | Bài học | Câu hỏi soi | Mục | Ngược với | Cấp |
|---|---|---|---|---|---|---|
| BH-1 | Peter Lynch, One Up on Wall Street; Learn to Earn (Peter Lynch, John Rothchild) | Phải nói được trong vài câu doanh nghiệp kiếm tiền bằng cách nào; chưa nói được là chưa hiểu. | Từ một bảng chia doanh thu của tệp gốc, viết được ba câu về tiền đến từ đâu, từ khách hàng nào, vì sao khách trả tiền không? Trùng bước tính độ phủ doanh thu ở B4 | 1 | — | NHỚ |
| BH-2 | Peter Lynch, One Up on Wall Street | Mỗi loại doanh nghiệp (tăng trưởng chậm, ổn định, tăng trưởng nhanh, theo chu kỳ, phục hồi, giàu tài sản) có câu hỏi riêng và cách sai riêng; nhầm loại thì hỏi sai câu. | Chuỗi nhiều năm của doanh thu, lợi nhuận và biên lợi nhuận cho thấy loại nào? Có dấu hiệu đang chuyển loại không, ví dụ tăng trưởng nhanh chậm lại? Hồ sơ dùng năm loại của ADR-0019 QĐ-P5 | 2 | — | NHỚ |
| BH-3 | Warren Buffett, thư gửi cổ đông Berkshire Hathaway | Ở trong vòng hiểu biết của mình; biết rõ ranh giới quan trọng hơn biết rộng. | Phần nào của cách doanh nghiệp kiếm tiền mà hồ sơ không giải thích được bằng tệp đã ghim? Phần đó vào danh sách CHƯA BIẾT | 1 | — | NHỚ |
| BH-4 | Mohnish Pabrai, The Dhandho Investor (Nghệ thuật đầu tư Dhandho) | Doanh nghiệp đơn giản, ngành thay đổi chậm thì dễ hiểu và ít bất ngờ hơn. | Doanh thu dựa vào bao nhiêu sản phẩm, khách hàng hay hợp đồng lớn? Thuyết minh có nêu khách hàng chiếm phần lớn doanh thu không? Tệp gốc có nêu thay đổi lớn về công nghệ hay chính sách của ngành không? | 1, 2 | Nhà đầu tư tăng trưởng chấp nhận ngành thay đổi nhanh nếu doanh nghiệp dẫn đầu (O'Neil) | NHỚ |

## Nhóm B — Lợi thế và ban lãnh đạo (Mục 3, Mục 4)

| Mã | Nguồn | Bài học | Câu hỏi soi | Mục | Ngược với | Cấp |
|---|---|---|---|---|---|---|
| BH-5 | Warren Buffett, thư gửi cổ đông Berkshire Hathaway | Lợi thế bền hiện ra ở mức sinh lời trên vốn cao, giữ được nhiều năm, mà không phải bỏ thêm nhiều vốn. | Sinh lời trên vốn chủ và trên vốn đầu tư 5 tới 10 năm có giữ được qua năm xấu không? Tăng trưởng có đi kèm vay thêm hay phát hành thêm lớn không? | 3 | Trường phái tăng trưởng coi trọng tăng tốc gần đây hơn độ bền nhiều năm (O'Neil) | NHỚ |
| BH-6 | Phil Town, Rule #1; Payback Time (Ngày đòi nợ) | Kiểm lợi thế bằng nhiều chuỗi tăng trưởng nhiều năm cùng lúc, không bằng một năm đẹp. | Vốn chủ sở hữu, doanh thu, lợi nhuận trên mỗi cổ phiếu và dòng tiền kinh doanh tăng đều hay giật cục trong 5 tới 10 năm? Chuỗi nào lệch hướng với các chuỗi còn lại? | 3 | — | NHỚ |
| BH-7 | Philip Fisher, Common Stocks and Uncommon Profits | Đối chiếu lời doanh nghiệp với bên ngoài: khách hàng, nhà cung cấp, đối thủ, cơ quan quản lý. Xem doanh nghiệp có đầu tư cho sản phẩm của những năm sau không. | Tài liệu của bên thứ ba đã ghim (đối thủ, hiệp hội, cơ quan quản lý) có khớp với lời doanh nghiệp về thị phần, giá bán, sản lượng không? Chi nghiên cứu phát triển hay đầu tư mở rộng theo thuyết minh là bao nhiêu và xu hướng ra sao? | 3, 4 | — | NHỚ |
| BH-8 | Philip Fisher, Common Stocks and Uncommon Profits | Ban lãnh đạo đáng tin thì nói thẳng cả lúc kết quả xấu. | Báo cáo thường niên của năm kết quả kém có giải thích nguyên nhân cụ thể không, hay chỉ nói điều tốt? Lời ban lãnh đạo kỳ trước so với kết quả kỳ này ra sao? Trùng điểm soi 12 | 4 | — | NHỚ |
| BH-9 | Charlie Munger, Poor Charlie's Almanack; Damn Right! (Janet Lowe) | Muốn hiểu một người làm gì thì xem họ được thưởng vì điều gì. | Thù lao, cổ phiếu thưởng của ban lãnh đạo gắn với chỉ tiêu nào theo tài liệu đại hội cổ đông? Có giao dịch lớn với bên liên quan không? Trùng một phần điểm soi 6 và 9 | 4 | — | NHỚ |
| BH-10 | Warren Buffett, thư gửi cổ đông Berkshire Hathaway | Việc chính của ban lãnh đạo là dùng tiền giữ lại; mỗi đồng giữ lại phải tạo thêm ít nhất một đồng giá trị. Câu hỏi soi ở đây đo phần đó bằng lợi nhuận, là cách đo hẹp hơn phép thử gốc của Buffett. | Lợi nhuận giữ lại cộng dồn 5 năm so với mức tăng lợi nhuận trong cùng thời gian ra sao? Các thương vụ mua lại, đầu tư ngoài ngành nêu ở thuyết minh đã cho kết quả gì? | 4, 5 | — | NHỚ |
| BH-11 | Peter Lynch, One Up on Wall Street | Người nội bộ có thể bán vì nhiều việc riêng; khi họ bỏ tiền mua thêm thì lý do thường là họ tin vào doanh nghiệp. Đây là dấu hiệu, không phải bằng chứng. | Công bố giao dịch của người nội bộ trong 12 tháng là mua hay bán, quy mô so với phần họ đang sở hữu? Câu trả lời chỉ là dữ kiện, không suy ra ý định. Trùng điểm soi 10 | 4 | — | NHỚ |

## Nhóm C — Sức khỏe tài chính và chất lượng lợi nhuận (Mục 5, Mục 6)

| Mã | Nguồn | Bài học | Câu hỏi soi | Mục | Ngược với | Cấp |
|---|---|---|---|---|---|---|
| BH-12 | Howard Marks, The Most Important Thing (Điều quan trọng nhất) | Rủi ro đáng sợ nhất là khả năng mất vốn vĩnh viễn. Với doanh nghiệp, đó là mất khả năng trả nợ hay mất vốn chủ. | Lịch đáo hạn nợ vay và trái phiếu ra sao? Dòng tiền kinh doanh có đủ trả lãi và phần gốc đến hạn không? Có bảo lãnh hay cam kết ngoài bảng không? Trùng điểm soi 8 | 5 | — | NHỚ |
| BH-13 | Benjamin Graham, The Intelligent Investor (Nhà đầu tư thông minh) | Nhà đầu tư phòng thủ chọn doanh nghiệp đủ lớn, tài chính vững, lợi nhuận ổn định, trả cổ tức nhiều năm. | Trong 10 năm có năm nào lỗ không? Tài sản ngắn hạn so với nợ ngắn hạn ra sao? Lịch sử cổ tức tiền mặt theo tệp gốc thế nào? | 5 | Peter Lynch và William O'Neil chấp nhận doanh nghiệp tăng trưởng không trả cổ tức | NHỚ |
| BH-14 | Peter Lynch, One Up on Wall Street; Warren Buffett, thư gửi cổ đông | Lợi nhuận phải thành tiền. | Lợi nhuận sau thuế so với dòng tiền kinh doanh qua nhiều năm ra sao? Trùng điểm soi 1 | 6 | — | NHỚ |
| BH-15 | Peter Lynch, One Up on Wall Street | Tồn kho tăng nhanh hơn doanh thu là dấu hiệu cần soi, nhất là ở doanh nghiệp sản xuất. | Tồn kho và phải thu tăng nhanh hơn doanh thu không? Dự phòng giảm giá tồn kho đổi thế nào? Trùng điểm soi 2 | 6 | — | NHỚ |
| BH-16 | Warren Buffett, thư gửi cổ đông Berkshire Hathaway | Khấu hao là chi phí thật; cẩn trọng với các chỉ tiêu lợi nhuận tự đặt, bỏ bớt chi phí. | Doanh nghiệp có tự nêu chỉ tiêu ngoài chuẩn mực kế toán không? Chi đầu tư tài sản cố định so với khấu hao nhiều năm ra sao? | 6 | — | NHỚ |
| BH-17 | George Soros, The Alchemy of Finance | Niềm tin của thị trường vốn và tình hình doanh nghiệp tác động qua lại: doanh nghiệp càng dựa vào việc huy động vốn từ thị trường thì càng dễ bị ảnh hưởng khi niềm tin đó đổi chiều. | Doanh nghiệp có dựa vào phát hành cổ phiếu, trái phiếu hay cầm cố cổ phiếu để tài trợ hoạt động không? Trùng một phần điểm soi 9 và 10 | 5 | — | NHỚ |
| BH-18 | Ray Dalio, Principles for Navigating Big Debt Crises | Nợ tăng nhanh hơn thu nhập trong thời gian dài thì dễ vỡ khi điều kiện tín dụng đổi. | Nợ vay có tăng nhanh hơn doanh thu và lợi nhuận trước lãi vay trong nhiều năm không? | 5, 9 | — | NHỚ |

## Nhóm D — Tăng trưởng (Mục 7)

| Mã | Nguồn | Bài học | Câu hỏi soi | Mục | Ngược với | Cấp |
|---|---|---|---|---|---|---|
| BH-19 | William O'Neil, How to Make Money in Stocks (Làm giàu từ chứng khoán) | Trong bảy tiêu chí CAN SLIM, phần nói về doanh nghiệp là C (lợi nhuận quý gần nhất tăng mạnh), A (lợi nhuận năm tăng đều) và phần doanh nghiệp của N (sản phẩm, dịch vụ, ban lãnh đạo mới). Phần còn lại ở BH-44, nhóm KL. | Lợi nhuận quý gần nhất so với cùng kỳ năm trước ra sao? Lợi nhuận ba năm gần nhất thế nào? Thuyết minh doanh thu có sản phẩm, dịch vụ hay thị trường mới không? | 7 | Benjamin Graham coi trọng độ ổn định nhiều năm hơn tăng tốc gần đây | NHỚ |
| BH-20 | Peter Lynch, One Up on Wall Street | Doanh nghiệp tăng trưởng nhanh thường sai khi hết chỗ để mở rộng. | Tăng trưởng đến từ mở rộng (thêm cửa hàng, công suất, khách hàng) hay từ tăng giá bán? Tệp gốc cho thấy còn bao nhiêu chỗ để mở rộng? | 7, 11 | — | NHỚ |

## Nhóm E — Thị trường chung, chu kỳ, tâm lý (Mục 9)

| Mã | Nguồn | Bài học | Câu hỏi soi | Mục | Ngược với | Cấp |
|---|---|---|---|---|---|---|
| BH-21 | Howard Marks, Mastering the Market Cycle | Không đoán được tương lai, nhưng biết được mình đang ở đâu trong chu kỳ: tín dụng dễ hay khó, tâm lý hưng phấn hay sợ hãi. | Bảng thời thế ở Mục 9 đã có trạng thái lãi suất và tín dụng theo tệp ngoài đã ghim chưa? Chỉ ghi trạng thái ở ngày ghi, không đoán hướng (ADR-0023) | 9 | — | NHỚ |
| BH-22 | Robert Shiller, Irrational Exuberance (Lạc quan tếu) | Một câu chuyện lan truyền rộng có thể làm nhiều người tin một điều mà số liệu chưa ủng hộ, và niềm tin đó có thể kéo dài. | Hồ sơ có dựa vào một câu chuyện đang được nhắc nhiều mà tệp gốc chưa chứng minh không? Câu đó phải mang nhãn GIẢ ĐỊNH hay CHƯA BIẾT | 9, 11 | — | NHỚ |

## Nhóm F — Kịch bản, điều kiện sai, tự nghi ngờ (Mục 11)

| Mã | Nguồn | Bài học | Câu hỏi soi | Mục | Ngược với | Cấp |
|---|---|---|---|---|---|---|
| BH-23 | Charlie Munger, Poor Charlie's Almanack; Damn Right! (Janet Lowe) | Nghĩ ngược: hỏi điều gì làm việc này thất bại, rồi tìm cách tránh. | Giả sử nhận định chính đã sai: những lý do nào, nằm ở khoản mục nào của báo cáo, có thể làm nó sai? Trùng ADR-0025 QĐ-L1 (Khám nghiệm trước) | 11 | — | NHỚ |
| BH-24 | Howard Marks, The Most Important Thing (Điều quan trọng nhất) | Nghĩ sâu hơn một tầng: điều ai cũng thấy thì không cho mình lợi thế. | Điều nào ở «Một trang» ai đọc báo cáo cũng thấy, điều nào chỉ thấy khi đọc kỹ thuyết minh? Câu hỏi chỉ xét độ sâu của việc đọc tài liệu | 11 | — | NHỚ |
| BH-25 | Daniel Kahneman, Thinking, Fast and Slow (Tư duy nhanh và chậm) | Bắt đầu từ tỷ lệ chung của nhóm tương tự trước khi xét trường hợp riêng; người ta thường tự tin quá mức. | Trước khi viết rằng doanh nghiệp giữ được mức tăng trưởng hay biên lợi nhuận cao, tệp đã ghim cho biết bao nhiêu doanh nghiệp cùng ngành giữ được mức đó? Không có tệp thì câu đó là GIẢ ĐỊNH | 11 | — | NHỚ |
| BH-26 | Philip Tetlock, Dan Gardner, Superforecasting | Chia câu hỏi lớn thành câu nhỏ đo được, cập nhật từng bước theo bằng chứng, và ghi lại để chấm. | Mỗi điều kiện sai đã đủ chỉ tiêu, kỳ, mốc so sánh, ngưỡng chưa? Trùng ADR-0026 QĐ-B5 điểm 2 | 11 | — | NHỚ |

## Nhóm G — Ca thất bại (Mục 12)

| Mã | Nguồn | Bài học | Câu hỏi soi | Mục | Ngược với | Cấp |
|---|---|---|---|---|---|---|
| BH-27 | Enron (Mỹ, 2001) | Lợi nhuận và cả dòng tiền kinh doanh được làm đẹp: khoản vay trá hình được ghi như tiền thu từ hoạt động kinh doanh, và rủi ro nằm ở các đơn vị liên quan ngoài bảng cân đối. | Dòng tiền kinh doanh có khoản thu lớn, bất thường nào mang tính chất tiền vay không? Có đơn vị liên quan hay đơn vị đặc biệt nào doanh nghiệp không hợp nhất mà vẫn chịu rủi ro không? Trùng điểm soi 1, 6 và 8 | 6, 12 | — | NHỚ |
| BH-28 | Wirecard (Đức, 2020) | Một khoản tiền lớn được báo cáo nhưng không có thật; kiểm toán không xác nhận được số dư ở bên thứ ba. | Tiền và tiền gửi lớn nằm ở đâu, kiểm toán có xác nhận không? Thu nhập lãi tiền gửi có tương xứng với số dư tiền bình quân không? Trùng một phần điểm soi 7 | 6, 12 | — | NHỚ |
| BH-29 | Long-Term Capital Management (Mỹ, 1998); When Genius Failed (Roger Lowenstein) | Chiến lược lãi đều khi thị trường yên, rồi gãy khi thị trường biến động mạnh và các tài sản cùng đi một chiều; đòn bẩy cao biến khoản thua đó thành sụp đổ. | Đòn bẩy của doanh nghiệp, hợp đồng phái sinh và bảo lãnh cho bên khác ra sao? Trùng điểm soi 8 | 5, 12 | — | NHỚ |

## Nhóm KL — Kỷ luật (chỉ cho bản quy tắc riêng của Owner)

Nhóm này nói về cỡ vị thế, mức lỗ, đòn bẩy, chi phí, lúc mua bán và cách cư xử khi giá biến động. Đó là việc riêng của Owner (ADR-0019 QĐ-P8). Hồ sơ và bản phản biện không dùng nhóm này, kể cả sau khi cổng mở. Ghế phân tích không gợi ý dòng nào cho Owner. Mỗi dòng thuật lại chủ trương của tác giả, hay bài học thường được rút ra từ vụ việc, và ghi rõ của ai; không dòng nào là chủ trương của dự án hay lời khuyên. Không dòng nào có con số. Chỗ các trường phái trái nhau được ghi cả hai phía; Owner chọn.

| Mã | Nguồn | Chủ trương của tác giả, hay bài học thường rút ra | Ngược với | Cấp |
|---|---|---|---|---|
| BH-30 | Benjamin Graham, The Intelligent Investor | Graham ví thị trường như một người tên Ông Thị Trường, mỗi ngày đưa ra một mức giá theo tâm trạng; theo Graham, nhà đầu tư dùng lời chào đó khi có lợi và không để nó dẫn mình. | Trường phái xu hướng coi diễn biến giá là thông tin để đi theo (William O'Neil, Jesse Livermore; BH-32, BH-33) | NHỚ |
| BH-31 | Benjamin Graham, The Intelligent Investor; Seth Klarman, Margin of Safety | Graham và Klarman chủ trương chỉ mua khi giá thấp hơn nhiều so với giá trị ước tính, để chừa chỗ cho sai sót (biên an toàn). Hồ sơ không có khoảng giá trị (Mục 8 khóa); khoảng đó, nếu có, do Owner tự lập ở chỗ riêng (ADR-0026 QĐ-B6). | Trường phái tăng trưởng và xu hướng mua khi lợi nhuận và giá đang tăng mạnh, không đợi giá thấp (William O'Neil; BH-32, BH-44) | NHỚ |
| BH-32 | William O'Neil, How to Make Money in Stocks; Mark Minervini và cộng sự, Momentum Masters | O'Neil và Minervini chủ trương định mức cắt lỗ trước khi mua, không mua thêm khi giá đang giảm, và viết sẵn quy tắc bán. | Trường phái giá trị: giá giảm mà luận điểm về doanh nghiệp còn đúng thì có thể mua thêm (Graham, Buffett, Marks) | NHỚ |
| BH-33 | Jesse Livermore, How to Trade in Stocks; Reminiscences of a Stock Operator (Edwin Lefèvre) | Livermore chủ trương chờ thời điểm then chốt, theo cổ phiếu dẫn đầu và không bình quân giá lỗ. Chính ông phá sản nhiều lần khi làm trái quy tắc của mình. | Trường phái giá trị không dùng đồ thị giá để quyết định (Graham, Buffett) | NHỚ |
| BH-34 | Edward Thorp, A Man for All Markets (Người đàn ông đánh bại mọi thị trường) | Thorp chủ trương chỉ đặt tiền khi có lợi thế kiểm được, cỡ cược theo lợi thế và nhỏ hơn mức công thức Kelly cho, và coi việc tránh phá sản là trước hết. | John Bogle chủ trương mua cả thị trường qua quỹ chỉ số, không cần tìm lợi thế riêng (BH-39) | NHỚ |
| BH-35 | Van Tharp, Super Trader | Van Tharp cho rằng cỡ vị thế quyết định kết quả nhiều hơn điểm mua, đo mỗi lệnh bằng phần rủi ro ban đầu, và hệ thống phải hợp với người dùng. | Trường phái giá trị tập trung đặt cỡ theo mức hiểu và mức tin vào doanh nghiệp, không theo phần rủi ro của từng lệnh (Buffett, Pabrai; BH-37) | NHỚ |
| BH-36 | Jack Schwager, Market Wizards; Unknown Market Wizards (Các phù thủy chứng khoán ẩn danh) | Theo Schwager, những nhà giao dịch thành công ông phỏng vấn không dùng chung một phương pháp; điểm chung là quản trị rủi ro, phương pháp hợp với mình, kiên nhẫn và ghi chép. | — | NHỚ |
| BH-37 | Mohnish Pabrai, The Dhandho Investor | Pabrai chủ trương ít lần đặt cược, đặt lớn, và chỉ khi phần thua nhỏ còn phần thắng lớn. | Trường phái xu hướng vào lệnh nhiều lần hơn và cắt lỗ nhanh hơn (William O'Neil; BH-32) | NHỚ |
| BH-38 | Guy Spier, The Education of a Value Investor (Lột xác để trở thành nhà đầu tư giá trị) | Spier kể việc dựng môi trường làm việc và danh sách kiểm để chặn sai lầm của chính mình, và tránh quyết định theo bảng giá chạy từng phút. | Người giao dịch ngắn hạn dựa vào việc theo dõi giá liên tục trong phiên | NHỚ |
| BH-39 | John Bogle, The Little Book of Common Sense Investing | Bogle chỉ ra phí, thuế và giao dịch nhiều ăn mòn lợi nhuận, và phần đông người chọn cổ phiếu thua chỉ số sau phí. | Người chọn cổ phiếu chủ động cho rằng nghiên cứu sâu có thể bù được phí | NHỚ |
| BH-40 | Sir John Templeton, qua các sách viết về ông | Templeton nổi tiếng vì tìm cơ hội ở nơi và lúc mà đa số đang bi quan, bán tháo. | Trường phái xu hướng tránh mua khi thị trường chung đang đi xuống (William O'Neil; BH-44) | NHỚ |
| BH-41 | Bong bóng South Sea (Anh, 1720); Isaac Newton | Newton được ghi lại là đã mất tiền khi quay lại mua theo đám đông lúc thị trường hưng phấn. Bài học thường rút ra: hiểu biết rộng không thay được kỷ luật. | — | NHỚ |
| BH-42 | Long-Term Capital Management (Mỹ, 1998) | Bài học thường rút ra từ vụ này: đòn bẩy cao biến một sai lệch nhỏ của thị trường thành phá sản, nên giới hạn đòn bẩy được đặt trước khi tính tới lợi nhuận. | Theo tiêu chí Kelly mà Thorp dùng, khi lợi thế đủ lớn thì cỡ cược tối ưu có thể vượt vốn tự có, tức là có đòn bẩy (BH-34) | NHỚ |
| BH-43 | Thomas Bulkowski, Encyclopedia of Chart Patterns | Bulkowski đo được rằng mẫu hình đồ thị nào cũng có tỷ lệ thất bại; không mẫu nào chắc. Hồ sơ Mục 10 chỉ mô tả, không sinh tín hiệu. | Trường phái xu hướng dùng mẫu hình làm điểm vào lệnh | NHỚ |
| BH-44 | William O'Neil, How to Make Money in Stocks (Làm giàu từ chứng khoán) | Theo O'Neil, phần còn lại của CAN SLIM nói về cổ phiếu và thị trường: N gồm cả việc giá lập đỉnh mới; S là cung cầu cổ phiếu; L là chọn cổ phiếu dẫn đầu, đo bằng sức mạnh giá tương đối; I là có tổ chức nắm giữ; M là đi theo hướng của thị trường chung. | Trường phái giá trị không dùng đỉnh giá, sức mạnh giá hay hướng thị trường để chọn cổ phiếu (Graham, Buffett) | NHỚ |

## Lịch sử

- 29/11/2026, sửa 2 (sau bản chấm L-09 vòng 2 của Grok, xAI, HEAD `f689f44`): sổ là tài liệu đọc, chưa dùng trong hồ sơ tới khi cổng bằng chứng mở; mục «Đọc trước khi dùng» và đầu nhóm KL sửa theo; câu hỏi soi của BH-11 và BH-23 bỏ chữ ra lệnh cho hồ sơ. Các dòng BH khác không đổi.
- 29/11/2026, sửa 1 (sau bản chấm L-09 vòng 1 của Grok, xAI, PR #143): BH-19 tách phần thị trường của CAN SLIM sang BH-44 mới (nhóm KL), sửa nghĩa chữ N; BH-12, BH-17, BH-22, BH-24 bỏ chữ nói về giá; nhóm KL viết lại thành lời thuật chủ trương của tác giả và điền cột «Ngược với»; bỏ mục «Điểm chung»; BH-9, BH-23 thêm Poor Charlie's Almanack; sửa BH-10, BH-27, BH-29, BH-40 theo góp ý. Tổng 44 dòng.
- 29/11/2026: bản đầu, 43 dòng, toàn bộ NHỚ. Theo lệnh Owner 17:47 ngày 29/11/2026. Soạn: Claude Project TTC (Anthropic). Danh sách sách lấy từ ảnh danh mục sách Owner gửi ngày 23/11/2026 và bảng ở bản nháp kiến trúc v4 (tài liệu Project), thêm Graham, Buffett, Fisher, Munger, Templeton, Klarman, Bogle, Soros, Dalio, Kahneman, Tetlock và ba ca thất bại.
