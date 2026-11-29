# Sổ kinh nghiệm đầu tư (ADR-0027)

Bài học của các nhà đầu tư và nhà nghiên cứu, cùng bài học từ các vụ thất bại, viết lại bằng lời của dự án. Sổ không chép sách. Luật dùng sổ ở ADR-0027; cách dùng trong hồ sơ ở `docs/QUY_TRINH_HO_SO_MA.md` B5.

## Đọc trước khi dùng

- **Kinh nghiệm là câu hỏi, không phải bằng chứng.** Mỗi dòng của nhóm A tới G cho một câu hỏi soi. Câu trả lời phải lấy từ tệp gốc đã ghim của mã đang làm, mang một trong bốn nhãn như mọi câu của hồ sơ. Không câu nào của hồ sơ lấy sách hay dòng của sổ làm căn cứ, và hồ sơ không ghi mã BH, tên sách, tên tác giả hay tên vụ việc lấy từ sổ (ADR-0027 QĐ-E2).
- **Cấp nguồn.** NHỚ: ghế soạn viết từ hiểu biết của mình về nguyên tác, chưa mở sách, chưa có trang; theo L-01 tối đa hạng OBSERVATION. CÓ TRANG: đã có người mở sách, ghi tên bản, năm in, trang và trích không quá 15 từ (L-04), và một ghế khác hãng với ghế ghi đã đối chiếu ý với trang. Bản đầu (29/11/2026) toàn bộ là NHỚ. Ghế soạn: Claude Project TTC (Anthropic).
- **Trùng việc đã có.** Dòng nào trùng một trong mười lăm điểm soi hay một bước đã có của quy trình thì ghi «trùng điểm soi n» hay tên bước. Sổ không thay, không sửa điểm soi, khung mười hai mục hay bước nào của B1 tới B8.
- **Mục 8 và Mục 10.** Mục 8 (định giá) đang khóa theo L-02 và ADR-0019 QĐ-P13; Mục 10 chỉ mô tả. Bài học về định giá, điểm mua bán và xu hướng giá nằm ở nhóm KL, không dùng trong hồ sơ.
- **Các trường phái trái nhau.** Cột «Ngược với» ghi chỗ trái. Dự án không chọn trường phái, tỷ trọng hay mức lỗ thay Owner.
- **Lời nhắc chung.** Các tín hiệu lợi suất mà nghiên cứu học thuật đã công bố yếu đi rõ sau khi công bố (McLean và Pontiff, 2016; NHỚ). Quy tắc trong sách được nhiều người biết cũng có thể như vậy; câu này là suy luận của ghế soạn. Sổ không hứa lợi nhuận.
- Mã BH không đổi và không dùng lại. Dòng bỏ thì ghi BỎ kèm lý do, không xóa. Thêm hay sửa dòng theo ADR-0027 QĐ-E5.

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
| BH-9 | Charlie Munger, qua Damn Right! (Janet Lowe) | Muốn hiểu một người làm gì thì xem họ được thưởng vì điều gì. | Thù lao, cổ phiếu thưởng của ban lãnh đạo gắn với chỉ tiêu nào theo tài liệu đại hội cổ đông? Có giao dịch lớn với bên liên quan không? Trùng một phần điểm soi 6 và 9 | 4 | — | NHỚ |
| BH-10 | Warren Buffett, thư gửi cổ đông Berkshire Hathaway | Việc chính của ban lãnh đạo là dùng tiền giữ lại: mỗi đồng giữ lại phải làm ra giá trị tương xứng. | Lợi nhuận giữ lại cộng dồn 5 năm so với mức tăng lợi nhuận trong cùng thời gian ra sao? Các thương vụ mua lại, đầu tư ngoài ngành nêu ở thuyết minh đã cho kết quả gì? | 4, 5 | — | NHỚ |
| BH-11 | Peter Lynch, One Up on Wall Street | Người nội bộ có thể bán vì nhiều việc riêng; khi họ bỏ tiền mua thêm thì lý do thường là họ tin vào doanh nghiệp. Đây là dấu hiệu, không phải bằng chứng. | Công bố giao dịch của người nội bộ trong 12 tháng là mua hay bán, quy mô so với phần họ đang sở hữu? Hồ sơ chỉ ghi dữ kiện, không suy ra ý định. Trùng điểm soi 10 | 4 | — | NHỚ |

## Nhóm C — Sức khỏe tài chính và chất lượng lợi nhuận (Mục 5, Mục 6)

| Mã | Nguồn | Bài học | Câu hỏi soi | Mục | Ngược với | Cấp |
|---|---|---|---|---|---|---|
| BH-12 | Howard Marks, The Most Important Thing (Điều quan trọng nhất) | Rủi ro là khả năng mất vốn vĩnh viễn, không phải giá dao động. Với doanh nghiệp, đó là mất khả năng trả nợ hay mất vốn chủ. | Lịch đáo hạn nợ vay và trái phiếu ra sao? Dòng tiền kinh doanh có đủ trả lãi và phần gốc đến hạn không? Có bảo lãnh hay cam kết ngoài bảng không? Trùng điểm soi 8 | 5 | — | NHỚ |
| BH-13 | Benjamin Graham, The Intelligent Investor (Nhà đầu tư thông minh) | Nhà đầu tư phòng thủ chọn doanh nghiệp đủ lớn, tài chính vững, lợi nhuận ổn định, trả cổ tức nhiều năm. | Trong 10 năm có năm nào lỗ không? Tài sản ngắn hạn so với nợ ngắn hạn ra sao? Lịch sử cổ tức tiền mặt theo tệp gốc thế nào? | 5 | Peter Lynch và William O'Neil chấp nhận doanh nghiệp tăng trưởng không trả cổ tức | NHỚ |
| BH-14 | Peter Lynch, One Up on Wall Street; Warren Buffett, thư gửi cổ đông | Lợi nhuận phải thành tiền. | Lợi nhuận sau thuế so với dòng tiền kinh doanh qua nhiều năm ra sao? Trùng điểm soi 1 | 6 | — | NHỚ |
| BH-15 | Peter Lynch, One Up on Wall Street | Tồn kho tăng nhanh hơn doanh thu là dấu hiệu cần soi, nhất là ở doanh nghiệp sản xuất. | Tồn kho và phải thu tăng nhanh hơn doanh thu không? Dự phòng giảm giá tồn kho đổi thế nào? Trùng điểm soi 2 | 6 | — | NHỚ |
| BH-16 | Warren Buffett, thư gửi cổ đông Berkshire Hathaway | Khấu hao là chi phí thật; cẩn trọng với các chỉ tiêu lợi nhuận tự đặt, bỏ bớt chi phí. | Doanh nghiệp có tự nêu chỉ tiêu ngoài chuẩn mực kế toán không? Chi đầu tư tài sản cố định so với khấu hao nhiều năm ra sao? | 6 | — | NHỚ |
| BH-17 | George Soros, The Alchemy of Finance | Giá cổ phiếu và niềm tin của thị trường có thể tác động ngược vào chính doanh nghiệp, như khi doanh nghiệp dựa vào giá cao để phát hành hay vay. | Doanh nghiệp có dựa vào phát hành cổ phiếu, trái phiếu hay cầm cố cổ phiếu để tài trợ hoạt động không? Trùng một phần điểm soi 9 và 10 | 5 | — | NHỚ |
| BH-18 | Ray Dalio, Principles for Navigating Big Debt Crises | Nợ tăng nhanh hơn thu nhập trong thời gian dài thì dễ vỡ khi điều kiện tín dụng đổi. | Nợ vay có tăng nhanh hơn doanh thu và lợi nhuận trước lãi vay trong nhiều năm không? | 5, 9 | — | NHỚ |

## Nhóm D — Tăng trưởng (Mục 7)

| Mã | Nguồn | Bài học | Câu hỏi soi | Mục | Ngược với | Cấp |
|---|---|---|---|---|---|---|
| BH-19 | William O'Neil, How to Make Money in Stocks (Làm giàu từ chứng khoán) | Trong bảy tiêu chí CAN SLIM, ba tiêu chí đầu nói về doanh nghiệp: lợi nhuận quý gần nhất tăng mạnh, lợi nhuận năm tăng đều, và có cái mới (sản phẩm, thị trường, ban lãnh đạo). Bốn tiêu chí còn lại nói về giá, cung cầu và thị trường chung, nằm ở nhóm KL. | Lợi nhuận quý gần nhất so với cùng kỳ năm trước ra sao? Lợi nhuận ba năm gần nhất thế nào? Thuyết minh doanh thu có sản phẩm, dịch vụ hay thị trường mới không? | 7 | Benjamin Graham coi trọng độ ổn định nhiều năm hơn tăng tốc gần đây | NHỚ |
| BH-20 | Peter Lynch, One Up on Wall Street | Doanh nghiệp tăng trưởng nhanh thường sai khi hết chỗ để mở rộng. | Tăng trưởng đến từ mở rộng (thêm cửa hàng, công suất, khách hàng) hay từ tăng giá bán? Tệp gốc cho thấy còn bao nhiêu chỗ để mở rộng? | 7, 11 | — | NHỚ |

## Nhóm E — Thị trường chung, chu kỳ, tâm lý (Mục 9)

| Mã | Nguồn | Bài học | Câu hỏi soi | Mục | Ngược với | Cấp |
|---|---|---|---|---|---|---|
| BH-21 | Howard Marks, Mastering the Market Cycle | Không đoán được tương lai, nhưng biết được mình đang ở đâu trong chu kỳ: tín dụng dễ hay khó, tâm lý hưng phấn hay sợ hãi. | Bảng thời thế ở Mục 9 đã có trạng thái lãi suất và tín dụng theo tệp ngoài đã ghim chưa? Chỉ ghi trạng thái ở ngày ghi, không đoán hướng (ADR-0023) | 9 | — | NHỚ |
| BH-22 | Robert Shiller, Irrational Exuberance (Lạc quan tếu) | Giá có thể lệch xa giá trị rất lâu vì một câu chuyện lan truyền. | Hồ sơ có dựa vào một câu chuyện đang được nhắc nhiều mà tệp gốc chưa chứng minh không? Câu đó phải mang nhãn GIẢ ĐỊNH hay CHƯA BIẾT | 9, 11 | — | NHỚ |

## Nhóm F — Kịch bản, điều kiện sai, tự nghi ngờ (Mục 11)

| Mã | Nguồn | Bài học | Câu hỏi soi | Mục | Ngược với | Cấp |
|---|---|---|---|---|---|---|
| BH-23 | Charlie Munger, qua Damn Right! (Janet Lowe) | Nghĩ ngược: hỏi điều gì làm việc này thất bại, rồi tìm cách tránh. | Dùng câu này khi viết ba lý do của «Khám nghiệm trước». Trùng ADR-0025 QĐ-L1 | 11 | — | NHỚ |
| BH-24 | Howard Marks, The Most Important Thing (Điều quan trọng nhất) | Nghĩ sâu hơn một tầng: điều ai cũng thấy thì không cho mình lợi thế. | Điều nào ở «Một trang» ai đọc báo cáo cũng thấy, điều nào chỉ thấy khi đọc kỹ thuyết minh? Hồ sơ không bàn giá, nên chỉ hỏi về độ sâu của việc đọc | 11 | — | NHỚ |
| BH-25 | Daniel Kahneman, Thinking, Fast and Slow (Tư duy nhanh và chậm) | Bắt đầu từ tỷ lệ chung của nhóm tương tự trước khi xét trường hợp riêng; người ta thường tự tin quá mức. | Trước khi viết rằng doanh nghiệp giữ được mức tăng trưởng hay biên lợi nhuận cao, tệp đã ghim cho biết bao nhiêu doanh nghiệp cùng ngành giữ được mức đó? Không có tệp thì câu đó là GIẢ ĐỊNH | 11 | — | NHỚ |
| BH-26 | Philip Tetlock, Dan Gardner, Superforecasting | Chia câu hỏi lớn thành câu nhỏ đo được, cập nhật từng bước theo bằng chứng, và ghi lại để chấm. | Mỗi điều kiện sai đã đủ chỉ tiêu, kỳ, mốc so sánh, ngưỡng chưa? Trùng ADR-0026 QĐ-B5 điểm 2 | 11 | — | NHỚ |

## Nhóm G — Ca thất bại (Mục 12)

| Mã | Nguồn | Bài học | Câu hỏi soi | Mục | Ngược với | Cấp |
|---|---|---|---|---|---|---|
| BH-27 | Enron (Mỹ, 2001) | Lợi nhuận đẹp đi cùng dòng tiền yếu, và giao dịch phức tạp với các đơn vị liên quan nằm ngoài bảng cân đối. | Có đơn vị liên quan hay đơn vị đặc biệt nào doanh nghiệp không hợp nhất mà vẫn chịu rủi ro không? Trùng điểm soi 1, 6 và 8 | 6, 12 | — | NHỚ |
| BH-28 | Wirecard (Đức, 2020) | Một khoản tiền lớn được báo cáo nhưng không có thật; kiểm toán không xác nhận được số dư ở bên thứ ba. | Tiền và tiền gửi lớn nằm ở đâu, kiểm toán có xác nhận không? Thu nhập lãi tiền gửi có tương xứng với số dư tiền bình quân không? Trùng một phần điểm soi 7 | 6, 12 | — | NHỚ |
| BH-29 | Long-Term Capital Management (Mỹ, 1998); When Genius Failed (Roger Lowenstein) | Mô hình đúng trong điều kiện thường; đòn bẩy cao biến một sai lệch nhỏ của thị trường thành sụp đổ. | Đòn bẩy của doanh nghiệp, hợp đồng phái sinh và bảo lãnh cho bên khác ra sao? Trùng điểm soi 8 | 5, 12 | — | NHỚ |

## Nhóm KL — Kỷ luật (chỉ cho bản quy tắc riêng của Owner)

Nhóm này nói về cỡ vị thế, mức lỗ, đòn bẩy, chi phí, lúc mua bán và cách cư xử khi giá biến động. Đó là việc riêng của Owner (ADR-0019 QĐ-P8). Hồ sơ, phiếu kinh nghiệm và bản phản biện không dùng nhóm này. Ghế phân tích không gợi ý dòng nào cho Owner. Không dòng nào có con số. Các trường phái trái nhau được ghi cả hai phía; Owner chọn. Không dòng nào là lời khuyên.

| Mã | Nguồn | Bài học | Ngược với | Cấp |
|---|---|---|---|---|
| BH-30 | Benjamin Graham, The Intelligent Investor | Ông Thị Trường mỗi ngày đưa ra một mức giá theo tâm trạng; mình dùng lời chào đó khi có lợi, không để nó dẫn mình. | — | NHỚ |
| BH-31 | Benjamin Graham, The Intelligent Investor; Seth Klarman, Margin of Safety | Chỉ mua khi giá thấp hơn nhiều so với giá trị mình tự ước, để chừa chỗ cho sai sót. Hồ sơ không có khoảng giá trị (Mục 8 khóa); khoảng đó do Owner tự lập ở chỗ riêng (ADR-0026 QĐ-B6). | Trường phái tăng trưởng và xu hướng mua khi giá và lợi nhuận đang tăng mạnh, không đợi giá thấp (O'Neil) | NHỚ |
| BH-32 | William O'Neil, How to Make Money in Stocks; Mark Minervini và cộng sự, Momentum Masters | Cắt lỗ ở mức đã định trước khi mua; không mua thêm khi giá đang giảm; viết sẵn quy tắc bán. | Trường phái giá trị: giá giảm mà luận điểm còn đúng thì có thể mua thêm (Graham, Buffett, Marks) | NHỚ |
| BH-33 | Jesse Livermore, How to Trade in Stocks; Reminiscences of a Stock Operator (Edwin Lefèvre) | Chờ thời điểm then chốt, đi theo cổ phiếu dẫn đầu, không bình quân giá lỗ. Chính Livermore phá sản nhiều lần khi làm trái quy tắc của mình. | Trường phái giá trị không dùng đồ thị giá để quyết định | NHỚ |
| BH-34 | Edward Thorp, A Man for All Markets (Người đàn ông đánh bại mọi thị trường) | Chỉ đặt tiền khi có lợi thế kiểm được; cỡ cược theo lợi thế và nhỏ hơn mức công thức cho; tránh phá sản trước hết. | — | NHỚ |
| BH-35 | Van Tharp, Super Trader | Cỡ vị thế quyết định kết quả nhiều hơn điểm mua; đo mỗi lệnh bằng phần rủi ro ban đầu; hệ thống phải hợp với người dùng. | — | NHỚ |
| BH-36 | Jack Schwager, Market Wizards; Unknown Market Wizards (Các phù thủy chứng khoán ẩn danh) | Không có một phương pháp chung cho mọi người. Điểm chung của người làm lâu là quản trị rủi ro, phương pháp hợp với mình, kiên nhẫn và ghi chép. | — | NHỚ |
| BH-37 | Mohnish Pabrai, The Dhandho Investor | Ít lần đặt cược, chỉ khi phần thua nhỏ và phần thắng lớn. | Trường phái xu hướng giao dịch nhiều hơn, cắt lỗ nhanh hơn | NHỚ |
| BH-38 | Guy Spier, The Education of a Value Investor (Lột xác để trở thành nhà đầu tư giá trị) | Dựng môi trường và danh sách kiểm để chặn sai lầm của chính mình; không ra quyết định theo bảng giá chạy từng phút. | — | NHỚ |
| BH-39 | John Bogle, The Little Book of Common Sense Investing | Phí, thuế và giao dịch nhiều ăn mòn lợi nhuận; phần đông người chọn cổ phiếu thua chỉ số sau phí. | Người chọn cổ phiếu chủ động cho rằng nghiên cứu sâu có thể bù được phí | NHỚ |
| BH-40 | Sir John Templeton, lời được nhiều sách ghi lại | Lúc bi quan cùng cực thường là lúc giá rẻ nhất. | Trường phái xu hướng tránh mua khi thị trường chung đang giảm (O'Neil) | NHỚ |
| BH-41 | Bong bóng South Sea (Anh, 1720); Isaac Newton | Người rất giỏi vẫn mất tiền khi chạy theo đám đông hưng phấn; trí tuệ không thay được kỷ luật. | — | NHỚ |
| BH-42 | Long-Term Capital Management (Mỹ, 1998) | Đòn bẩy biến sai số nhỏ thành phá sản; giới hạn đòn bẩy trước khi nghĩ tới lợi nhuận. | — | NHỚ |
| BH-43 | Thomas Bulkowski, Encyclopedia of Chart Patterns | Mẫu hình đồ thị nào cũng có tỷ lệ thất bại đo được; không mẫu nào chắc. Hồ sơ Mục 10 chỉ mô tả, không sinh tín hiệu. | Trường phái xu hướng dùng mẫu hình làm điểm vào lệnh | NHỚ |

## Điểm chung mà nhiều trường phái cùng nói

Phần này chỉ để đọc, không phải quy tắc của dự án và không phải lời khuyên.

1. Biết mình sở hữu gì và vì sao, nói được trong vài câu.
2. Viết quy tắc trước; làm theo quy tắc, không theo cảm xúc lúc đó.
3. Giới hạn phần thua trước khi nghĩ tới phần thắng: cỡ vị thế, mức lỗ, đòn bẩy.
4. Ít quyết định; kiên nhẫn chờ.
5. Dùng danh sách kiểm để chống thiên kiến của chính mình.
6. Thị trường chung và chu kỳ ảnh hưởng tới mọi mã.
7. Ghi chép và xem lại.

## Lịch sử

- 29/11/2026: bản đầu, 43 dòng, toàn bộ NHỚ. Theo lệnh Owner 17:47 ngày 29/11/2026. Soạn: Claude Project TTC (Anthropic). Danh sách sách lấy từ ảnh danh mục sách Owner gửi ngày 23/11/2026 và bảng ở bản nháp kiến trúc v4 (tài liệu Project), thêm Graham, Buffett, Fisher, Munger, Templeton, Klarman, Bogle, Soros, Dalio, Kahneman, Tetlock và ba ca thất bại.
