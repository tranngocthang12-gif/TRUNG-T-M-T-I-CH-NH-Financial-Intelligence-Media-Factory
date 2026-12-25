# ADR-0060 — Từ phân tích một doanh nghiệp đến ba lựa chọn trung và dài hạn trong VN30

- Ngày 25/12/2026. ChatGPT (OpenAI) đề xuất theo [chỉ đạo của Chủ sở hữu trên #148](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/issues/148#issuecomment-8069950914).
- Nền `fea333c036a7d54121da4ea63a7c8edeb07c1831` sau #226. Khi trình là PROPOSED / DESIGN ONLY / NO BUILD / NOT VALIDATED. Cần CI, L-09 khác nhà cung cấp đúng HEAD, chấp thuận và gộp của Chủ sở hữu. Không cấp quyền thi công hay quyền nguồn khi gộp.

## 1. Sản phẩm phải giao

Chủ sở hữu cần biết nên nghiên cứu và đầu tư vào ba doanh nghiệp nào trong VN30, ở giá và điều kiện nào, vì sao chọn chúng thay vì các phương án còn lại và điều gì có thể khiến nhận định sai. Từ bảng so sánh phải mở được hồ sơ từng mã và truy lại từng giả định có thể đổi lựa chọn. Đề xuất dùng hai mốc 24 tháng và 60 tháng. Chốt kỳ hạn trước khi thấy thứ hạng. Không đồng nhất mốc xem lại với thời điểm buộc bán.

Bổ sung tiêu chí sản phẩm vào [ADR-0055 §§2, 6](ADR-0055-hai-ai-danh-muc-gia-lap.md) cho Giai đoạn 1. Nghiệm thu gồm cả hai phần sau.

1. Phần mềm chạy trọn bài kỹ thuật cùng doanh nghiệp qua hai kỳ quyết định, biến cố mới, chuyển trạng thái giả lập, xét lại và phát lại. Bảo toàn các ca phải chặn. Giữ mốc một ngành, tối đa bốn doanh nghiệp giả lập của [ADR-0032 §4](ADR-0032-tich-hop-synthetic-theo-hop-dong.md) và miền hẹp của [ADR-0044](ADR-0044-mot-issuer-nen-kinh-te-va-bien-luu-giu.md). Không dùng ca có nợ để nhận đạt đường không nợ.
2. Phần mềm phân tích và người phản biện phải chứng minh được cách đi từ thành phần VN30 có hiệu lực tại một mốc tới ba hồ sơ riêng cho Chủ sở hữu, có đối chiếu với cả rổ theo §§2–5 dưới đây. Đánh giá nghiên cứu tại mốc khác với chạy thị trường liên tục. Chỉ dùng dữ kiện theo đúng quyền ở từng bước. Nếu chỉ đủ quyền đọc và dẫn thủ công, giữ bản nghiên cứu riêng và ghi phần phần mềm chưa chứng minh. Nếu chưa đủ quyền hay bằng chứng thì chưa nghiệm thu trọn phần này.

Quy mô 30 là yêu cầu bổ sung cho sản phẩm nghiên cứu. Không mở rộng ngầm miền tính của phép thử cũ, không chia rổ thành nhóm nhỏ để lách giới hạn. Phép kiểm công khai trên 30 hồ sơ giả định chỉ kiểm giao diện. Tích hợp nhiều ngành cần phạm vi thi công riêng với nguồn, mô hình, tập và đối chứng được khóa trước. Giữ phân biệt BUILD, INTEGRATE, RELEASE và ECONOMIC_VALIDATION.

## 2. Phân tích một mã trước khi xếp hạng

Dùng đường hiện có trong [kiến trúc A.1 và B.7](../ARCHITECTURE.md). Q05–Q06 định danh doanh nghiệp và quyền đối với dữ kiện. Q08–Q10 giải thích và tính. Q07 kiểm điều kiện. Q11–Q12 so sánh và lập kế hoạch. Không lập sổ dữ kiện hoặc hệ thống ra quyết định thứ hai. Một hồ sơ giữ đủ các nội dung sau, kể cả khi phải chờ.

| Câu hỏi của Chủ sở hữu | Bằng chứng phải truy được |
|---|---|
| Có thể tin con số nào? | Mã, thực thể, phạm vi, kỳ, mốc biết, phiên bản, đơn vị, nguồn, quyền, giá tham chiếu và điều chỉnh. Tách quan sát, suy luận, giả định và phần thiếu. |
| Tiền sẽ đến từ đâu? | Từ vĩ mô và ngành tới khách hàng, đối thủ, năng lực cạnh tranh, giá, lượng, chi phí, vốn cần thêm và phần còn cho mỗi cổ phần. Nêu độ trễ, nút thắt, chất lượng quản trị, phân bổ vốn và rủi ro mất vốn lâu dài. |
| Cách giải thích nào cạnh tranh? | Ít nhất hai cơ chế cùng giải thích được số hiện tại nhưng có thể cho tương lai khác nhau. Với mỗi cơ chế ghi dấu hiệu phân biệt, thời hạn, nguồn và kết luận phải rút nếu sai. |
| Thị giá đòi hỏi điều gì? | Định giá thuận và suy ngược cùng quyền lợi, mô hình, kỳ và đơn vị. Nêu điều phải đúng để biện minh cho giá, khoảng khả thi, độ nhạy, trường hợp vô nghiệm hoặc nhiều nghiệm. Không gán kỳ vọng có điều kiện của mô hình cho toàn thị trường. |
| Kết quả nào thuộc về cổ đông? | Trong từng kịch bản bất lợi, cơ sở, thuận lợi, tách giá trị hôm nay khỏi giá cuối kỳ, cổ tức, vốn góp thêm, pha loãng và chi phí. Dùng cùng quy ước lợi suất cho so sánh. Không cộng cổ tức hai lần hoặc lấy giá trị hiện tại làm giá thoát. |
| Khi nào hành động hay chờ? | Điều kiện giá và điều kiện kinh doanh, phản đề mạnh nhất, tổn thất, nguồn dễ sai nhất, thông tin đáng tìm tiếp, mốc kiểm lại, hạn dùng, kết quả kiểm rủi ro và lý do chờ. Không cấp quyền từ thứ hạng. |

Từng ngành phải có phương pháp phù hợp và giới hạn sử dụng. Ví dụ doanh nghiệp sản xuất cần đối chiếu lợi nhuận với tiền, tái đầu tư, nợ và thanh khoản. Ngân hàng cần chất lượng tài sản, chi phí tín dụng, vốn cần giữ, pha loãng và thu nhập thuộc cổ đông. Không ép ngân hàng qua FCFF công nghiệp. Với ngành chưa hỗ trợ, đánh dấu thiếu mô hình và tác động lên lựa chọn. Không tự cho điểm thấp.

## 3. Giá trị của suy đoán mới

Với mỗi ứng viên, đưa ra một nhận định có thể làm thay đổi cách hiểu thông thường, cùng chuỗi nguyên nhân và một quan sát ít tốn kém có thể bác nó. Cho biết kết luận nào thay đổi nếu bỏ nhận định mới. Nếu không có khác biệt đáng tin, ghi chưa tìm thấy. Không thể xác nhận một ý tưởng chưa từng nằm trong dữ liệu huấn luyện chỉ bằng lời của AI.

Ví dụ, biên gộp tăng có thể do giá thực thu tăng, hoặc do tỷ trọng dòng lãi cao tăng dù từng dòng suy yếu. Kiểm khách cũ, chiết khấu, trả hàng và sản lượng bán ra trước khi kéo dài biên cao qua nhiều năm. Theo [ADR-0058](ADR-0058-q10-cau-hoi-va-hau-kiem-q07.md), BH-26 cung cấp câu hỏi có điều kiện. Không biến một lần phù hợp thành bằng chứng nhân quả hay tự nâng hạng bài học.

Khi các AI bất đồng, giữ cả phản đề thiểu số. Xác định giả định nào tạo chênh lệch, tìm bằng chứng phân xử, chạy lại phần chịu ảnh hưởng và ghi quyết định khác đi ở đâu. So với một cách đơn giản đã định trước. Đo lợi thế so với AI mạnh cùng thông tin, công cụ và ngân sách theo [ADR-0030 §6](ADR-0030-nang-luc-quyet-dinh-dau-tu.md) khi có giao thức riêng. Không dùng số phiếu đồng thuận để định xác suất.

## 4. Từ rổ tới ba hồ sơ

Khóa nguồn thành phần, ngày hiệu lực và thời điểm biết, kể cả thay đổi đã công bố nhưng chưa hiệu lực. Đối chiếu đúng 30 định danh khác nhau với danh mục độc lập tại mốc. Thiếu, trùng, thừa hoặc thay nhầm một mã phải hiện rõ. Lưu kết quả xem xét và lý do giữ, loại hay thiếu cho từng mã trong phạm vi được phép. Mọi mã có đường hợp lý vào ba vị trí đầu cần phân tích đủ sâu hoặc phải ghi rõ chưa thể phân định.

Chốt cách so trước khi xem kết quả. Dùng cùng kỳ hạn, kịch bản chung và đơn vị lợi ích cổ đông sau chi phí. Giải thích riêng khả năng chống chịu, tái đầu tư, kỳ vọng trong giá, nguy cơ mất vốn và mức chắc chắn của bằng chứng. Không cộng đơn thuần chỉ số khác ngành, tự chọn trọng số sau kết quả hoặc giả định xác suất khi thiếu căn cứ. Kiểm rủi ro chung có thể làm cả ba luận điểm cùng sai. Ba mã nghiên cứu không xác định tỷ trọng danh mục.

Nêu mã thay thế gần nhất, vì sao vị trí thứ ba đứng trên thứ tư, điều kiện nhỏ nhất đủ làm đảo lựa chọn nếu xác định được, bất đồng giữa hai kỳ hạn và cái giá của việc chờ. Nếu hai thế giới còn hợp lệ đổi nhóm ba, công bố phần chắc chắn và các phương án phụ thuộc điều kiện. Không phá hòa bằng thứ tự tệp. Nếu một mã thiếu dữ kiện có thể chen vào thì không tuyên bố đã tìm được ba mã tốt nhất. Giữ kết quả hợp lệ của từng mã còn lại.

Giao riêng bảng 30 mã, ba bản tư vấn sâu và bản tổng hợp quyết định. Có thể cả ba đều nên chờ. Nếu thiếu căn cứ ngay cả để lựa chọn, ghi phần chưa đạt, không điền cho đủ ba. Trong hồ sơ có thay đổi, hiển thị riêng nhận định lúc đầu, dữ kiện mới, lý do đổi hay giữ và điều kiện kế tiếp. Chỉ phát hành ý kiến có điều kiện trong phạm vi L-02.

## 5. Phép thử có khả năng bác bỏ

| Thay đổi đầu vào | Điều phải quan sát tại đầu ra |
|---|---|
| Dịch mốc vài phút hoặc đổi phần lẻ trong giới hạn nguồn đã khai trước | Giữ kết luận vững nếu không vượt mốc biết, hạn, quyền, ngưỡng hoặc đổi thứ hạng có ý nghĩa. Nếu có thể vượt, chỉ treo kết luận bị ảnh hưởng. Không làm tròn trước so ngưỡng. |
| Thay đúng một cấu phần bằng mã ngoài rổ, vẫn đủ 30 dòng | Phát hiện sai danh sách. Đảo thứ tự tệp đúng phải cho cùng kết quả kinh tế. |
| Doanh nghiệp tốt nhưng thị giá đã phản ánh giả định cực thuận lợi | Chỉ ra kỳ vọng cần thiết và lý do có thể phải chờ. Cũng thử ca đủ điều kiện, tránh luôn trả chờ. |
| Hai giả thuyết cho cùng lợi nhuận nhưng khác tiền hoặc nhu cầu tăng vốn | Hiển thị rủi ro khác nhau nếu trọng yếu. Nêu chứng từ phân định thay vì chọn câu chuyện hấp dẫn hơn. |
| Sửa giả định chung hoặc rút một chứng cứ tại kỳ sau | Kiểm lại tất cả mã phụ thuộc và ứng viên thay thế. Giữ phần độc lập, không lộ số bị rút qua phép trừ hoặc ghép báo cáo. Phát lại đúng phiên bản từng kỳ, không sửa bản đầu. |
| Thay đổi giá hoặc rủi ro tại ranh giới 3/4 | Đưa ra trường hợp đổi lựa chọn và trường hợp không đổi. Nêu nguyên nhân bằng dữ kiện. Không dùng giá biết sau để chấm lựa chọn cũ. |

Đánh giá dung sai theo [LAWS](../../governance/LAWS.md) tại nơi sử dụng, kể cả sai số tích lũy. Không đòi chứng minh đến micro-giây cho luận điểm nhiều năm khi sai số không đổi quyết định. Giữ nguyên quy tắc lịch sử, thứ tự bằng chứng và yêu cầu lưu giữ của [ADR-0059](ADR-0059-q07-giu-lich-su-hai-dau.md). Chưa có bên giữ độc lập thì chưa công nhận kết quả cần bằng chứng đó.

## 6. Thi công và điểm dừng

Theo [ADR-0037 §§2–3](ADR-0037-thi-cong-song-song-theo-hop-dong.md), Claude Code phụ trách phân tích một doanh nghiệp. GPT1 phụ trách so sánh cả rổ và kế hoạch có điều kiện. Điều phối giữ một giao diện chung. Bên so sánh không định giá lại bằng mô hình khác. Bên phân tích không tự chọn danh sách. Hai bên chuẩn bị song song phép kiểm công khai ngoài kho, dùng mẫu chung ngay từ đầu. Không chờ bằng chứng lưu giữ để làm phần độc lập. Chỉ nhận tích hợp khi nối được đầu ra thực với nơi dùng thực.

Trước khi thi công sản phẩm, chốt trên #148 nền và môi trường, tệp, đầu vào, tiêu chí công khai đã khóa, phạm vi từng ngành, phép kiểm độc lập và hoàn tác. Một ứng viên mỗi gói, tối đa một lần sửa lỗi chặn được điều phối cấp sau rà soát. Không đổi đáp án hoặc mẫu số. Giữ lỗi, dừng phần không đạt, không tổ chức thêm vòng chỉ vì khác cách trình bày.

Giai đoạn 2 theo ADR-0055 giữ đúng hai AI vận hành. Cập nhật vĩ mô, doanh nghiệp và thị trường. Theo dõi sự kiện bác bỏ, kết quả sau chi phí và cơ hội bỏ qua. Thử phương pháp mới tách biệt, chỉ thay đổi cho kỳ sau khi được kiểm độc lập và duyệt. Cần quyền nguồn, Q15, Q16, giao thức Q17 và lệnh riêng. Không tự mở danh mục, tiền thật hoặc công bố.

Giữ [quyền G5](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/issues/148#issuecomment-7696757342), REAL/PIT đóng, ADR-0050 WAIT_CUSTODIAN / NO_BUILD, năm PR đóng băng, lịch Q03/Q04 và NL07. Không thu, lưu hoặc chuyển dữ liệu vượt quyền, không chi tiền hay dùng API trả phí. PR chỉ thêm tài liệu này, đoạn tham chiếu ở A.1 và dòng chỉ mục. Khi rút, đảo cùng ba phần thêm mà giữ nguyên lịch sử.
