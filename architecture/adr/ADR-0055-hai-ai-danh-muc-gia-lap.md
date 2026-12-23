# ADR-0055 — Hoàn thiện phần mềm phân tích trước khi GPT và Claude vận hành danh mục giả lập

- Ngày soạn 23/12/2026. Người đề xuất ChatGPT (OpenAI).
- Trạng thái khi trình `PROPOSED / DESIGN_ONLY / NO_BUILD`. Chưa có bản chấm khác hãng cho đề xuất này tại thời điểm soạn.
- Chủ sở hữu chốt định hướng trong phiên điều phối ngày 23/12/2026. Căn cứ soạn nhánh là [ADR-0030 §§1, 7](ADR-0030-nang-luc-quyet-dinh-dau-tu.md) và L-10. Hiệu lực trên main cần CI, L-09 đúng HEAD, xác nhận và gộp của Chủ sở hữu. Khi gộp chỉ chấp thuận thiết kế và kỷ luật phân vai.
- Phạm vi bổ sung cho `decision_support` tại [B.7](../ARCHITECTURE.md#b7-hai-ai-vận-hành-danh-mục-giả-lập) và [quy tắc áp dụng](../../governance/LAWS.md#phân-vai-xây-dựng-và-vận-hành). Không thay thế ADR trước, L-01–L-10, giao thức đo hoặc bất kỳ nghĩa vụ cũ nào. Chưa triển khai hay kiểm định chuỗi này.

## 1. Căn cứ và giới hạn

Nền [065f6b6f](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/tree/065f6b6fddd648498e6892d7f14601494eab5e9f). [A.1](../ARCHITECTURE.md) ghi hai phần tổng hợp #162 và #163 ở hai miền riêng. Ghép thẻ khác doanh nghiệp hoặc khác mốc có thể tạo ra một nhận định trông hợp lý từ dữ kiện không đi cùng nhau. [BOOT §5](../../BOOT.md) giữ khóa sổ cũ. [Chính sách](../../governance/DECISION_POLICY.yaml) chỉ cho phép quyết định có điều kiện trong phạm vi được giao.

[Chỉ đạo kiến trúc](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/issues/148#issuecomment-7680010938) và [quyền nguồn](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/issues/148#issuecomment-7696757342) vẫn áp dụng. Tại nền này K0 có giới hạn, K1a đầy đủ chưa đạt, K1b/K2 chờ, REAL/PIT bị chặn. Không mở B1–B4, phần thi công mới, thu hoặc truyền dữ liệu, đo tiến, chi tiền, lệnh thật hay công bố. Giữ năm PR đóng băng, A1 đóng, ADR-0050 WAIT_CUSTODIAN / NO_BUILD, phát hiện 161 chờ lệnh riêng. Không đổi lịch GPT2, Ledger hoặc hồ sơ đã khóa.

## 2. Phân công theo thời kỳ

**Giai đoạn 1 hiện tại · Hoàn thiện kiến trúc và phần mềm phân tích.** Nhiều AI đề xuất cơ chế, phản ví dụ, phương pháp tính và phép kiểm. Mỗi đầu ra có một người chịu trách nhiệm, một phạm vi ghi và tiêu chí dừng. Nếu dùng chung tệp, hợp đồng hoặc dấu nguồn, điều phối xếp thứ tự tích hợp theo [ADR-0037](ADR-0037-thi-cong-song-song-theo-hop-dong.md). Tách tác giả, người giữ đề chưa công bố và người chấm theo luật. Tài sản được chuyển sang vận hành là phiên bản phần mềm, phương pháp và kinh nghiệm đã được duyệt. Không chuyển đáp án kín hay gợi ý theo mã của lượt đang xét.

**Điều kiện kết thúc giai đoạn 1.** Nghiệm thu bản phần mềm tích hợp theo §6. Phải truy được từ dữ kiện cùng doanh nghiệp, kỳ và thời điểm qua cơ chế kinh tế, kịch bản, định giá và kỳ vọng đến quyết định có điều kiện hoặc từ chối có lý do. Khi bằng chứng thay đổi, chứng minh kết luận phụ thuộc được xét lại tại nơi dùng và phần độc lập còn đúng được giữ. Phải phát lại được từng kỳ bằng thông tin đã có lúc đó. Bản vẽ, nhận định rời của AI, kiểm thử từng phần hoặc ngày kế hoạch đều không đủ. Các thử nghiệm danh mục ở giai đoạn này chỉ kiểm phần mềm trên dữ liệu giả định trong phạm vi được cấp.

**Điều kiện mở giai đoạn 2.** Chỉ xét sau nghiệm thu giai đoạn 1, đủ quyền nguồn và khả năng nhận dữ liệu thời gian thực đúng mục đích, đủ điều kiện Q15, Q16 và giao thức Q17 theo §5, có lệnh vận hành riêng. Thiếu điều kiện thì giữ danh mục mới chưa khởi tạo. Không tự chuyển giai đoạn khi gộp tài liệu hoặc đến hạn.

**Giai đoạn 2 · Danh mục giả lập theo thời gian thực.** Chỉ GPT (OpenAI) và Claude (Anthropic) vận hành, mỗi bên một vai. Khóa trước vai đầu tư và vai phản biện rủi ro, phiên bản được công bố, công cụ, phạm vi nhớ và ngân sách. Ghi UNKNOWN với thông tin không kiểm được và dừng phần cần thông tin ấy. Chỉ xét đổi vai hoặc phiên bản giữa hai kỳ. Không tự thay bằng AI khác khi một bên vắng mặt. Hai vai tách ngữ cảnh. Một dịch vụ, tác tử con, bộ nhớ dùng chung hoặc người chuyển tin đưa nhận định của AI thứ ba vào quyết định đều phá điều kiện hai AI. Phần mềm tính theo quy tắc cố định, ghi dấu và kiểm rủi ro. Không dùng AI thứ ba phân xử bất đồng.

1. Đóng đầu vào cùng doanh nghiệp, kỳ, thời điểm có thể biết, quyền sử dụng, phương pháp điều chỉnh giá, trạng thái vốn và giới hạn rủi ro. Ghi mọi mã thuộc phạm vi xem xét, kể cả mã bị loại và lý do. Không đưa thông tin sau mốc vào bản cũ.
2. AI đầu tư khóa luận điểm, giả định, kịch bản, hành động đề nghị và mức vốn. AI phản biện khóa đánh giá riêng trước khi thấy ý kiến kia. Giữ cả hai bản đầu cùng thời điểm và nguồn. Sau đó mới đối chiếu và ghi bất đồng. Không lấy đồng thuận làm bằng chứng.
3. Chỉ đưa ra phương án đủ điều kiện khi đúng hai vai được xác minh, chứng cứ cần thiết đủ hiệu lực, mâu thuẫn trọng yếu đã giải quyết bằng căn cứ và mọi cổng rủi ro đều cho phép. Thiếu vai, mất cách ly, bị chặn hoặc chưa phân định thì dừng hành động phụ thuộc, báo phần còn đúng và điều kiện xét lại. Không biến vắng thẻ thành GIỮ, lệnh bán hoặc quyền mua mới. Cảnh báo rủi ro độc lập vẫn đến Chủ sở hữu.
4. Khóa phiếu chung trước kết quả. Ghi riêng quyết định của Chủ sở hữu nếu khác đề xuất. Chỉ áp dụng quy tắc chuyển phiếu thành lệnh giả lập đã khóa trước, gồm quyền xác nhận của Chủ sở hữu, thời hạn và trạng thái chờ. Khi chưa có quy tắc hoặc thiếu xác nhận bắt buộc, giữ ở đề xuất. Không gán thành tích can thiệp của con người cho hai AI.

## 3. Từ thời thế đến một quyết định có thể bác bỏ

Đường đích theo Q05–Q14. Nối thay đổi vĩ mô với ngành, sức cạnh tranh, sản lượng, giá bán, biên, tái đầu tư và dòng tiền. So các kịch bản với giả định hàm ý từ thị giá khi đủ quyền và xác định được miền nghiệm. Ghi rõ cơ chế ngược chiều và dữ kiện có thể làm đổi kết luận. Phân biệt dòng tiền doanh nghiệp, dòng vốn thị trường và tín hiệu kỹ thuật. Kiểm tín hiệu kỹ thuật trên dữ kiện đúng mốc, không dùng tín hiệu để bỏ qua lỗi nguồn hoặc rủi ro.

Phiếu riêng cho Chủ sở hữu nêu điều đã biết, phần chưa biết, lựa chọn thay thế kể cả giữ tiền, lý do chọn hoặc bỏ qua, khoảng giá trị, kịch bản xấu, hành động có điều kiện, tỷ trọng hiện tại và mục tiêu, mức tiền tối đa, lượng thay đổi, hạn dùng, điều kiện bác bỏ và sự kiện xét lại. Phân biệt mua mới, tăng, giữ, giảm, thoát, chờ và chưa thể kết luận theo hợp đồng tương ứng. Chưa thêm nhãn máy. Giá bị rút làm mất hiệu lực tại nơi dùng của kết luận phụ thuộc, kể cả số cũ trong báo cáo. Bảo toàn phần phân tích độc lập.

## 4. Một tỷ đồng giả lập và ba loại bằng chứng

Đích của Q13 là một danh mục chính trên cổ phiếu thật theo thời gian thực, bắt đầu bằng **1.000.000.000 đồng giả lập**, chưa có vị thế hay lệnh chờ. Khởi tạo một lần khi được phép. Không dùng lại, đặt lại hoặc cộng số dư của `paper/`, không tạo engine thứ hai. Không nạp thêm vốn để che lỗ. Phân biệt thời gian sự kiện, công bố, quan sát, quyết định và khớp mô phỏng. Nêu độ trễ và độ phủ. Khóa trước yêu cầu về độ trễ và độ phủ theo mục đích. Dữ liệu cuối phiên hoặc quá hạn không đáp ứng yêu cầu thời gian thực. Khi mất nguồn, dừng hành động phụ thuộc, giữ nguyên lịch sử và báo rủi ro còn lại.

| Dấu vết cần giữ | Quy tắc |
|---|---|
| Nhận định | Giữ phiếu gốc, thời hạn, nguồn, cả hai ý kiến, quyết định cuối, cả cơ hội bỏ qua. Đính chính bằng bản kế tiếp có lý do. |
| Lệnh và khớp | Đề xuất không trừ tiền. Tách giá phân tích, giá đánh dấu vị thế và giá mô phỏng có thể thực hiện sau quyết định. Kiểm đúng mã, phiên, khả năng giao dịch, giá, lô, thanh khoản và thứ tự. Không suy khớp từ giá cuối, giá điền, khối lượng bình quân hoặc chỉ vì khối lượng dương. Ghi lệnh chờ, hết hạn, khớp một phần hay không khớp theo quy tắc đã khóa. |
| Tài sản | Một bên ghi Q13. Đối soát tiền khả dụng, tiền đã giữ, nghĩa vụ thanh toán, vị thế, quyền, thuế, phí, trượt giá, NAV và sụt giảm. Tiền giữ không được chi lần hai. Ghi mỗi tác động đúng một lần. Giữ số gốc trước làm tròn và phiên bản chi phí. Không tính trượt giá lần nữa trên giá đã chứa nó. |

Ba loại bằng chứng liên kết theo lượt và phiên bản. Giữ lịch sử, không ghi thêm khi phát lại cùng sự kiện. Trước khi tính tiếp phải phục hồi nhất quán cả tiền, vị thế, quyền, lệnh chờ và lý do chặn. Mất giá hợp lệ thì ghi giới hạn định giá và kết quả phụ thuộc. Không tự coi vị thế bằng 0.

## 5. Học từ thị trường và kiểm chứng

- Q14 lưu cả cơ hội đã bỏ qua trong tập đã định trước. Phân xử riêng đúng sai của luận điểm, hành động, khả năng khớp và lãi lỗ sau chi phí. Lời khi luận điểm sai hoặc lỗ khi luận điểm đúng đều cần giải thích. Chưa nhận diện nguyên nhân thì ghi chưa rõ.
- Tách bản đang đo khỏi đề xuất nghiên cứu. Khóa bài học, hoàn cảnh áp dụng, phản ví dụ và phép so trên dữ liệu chưa biết trước. Chỉ dùng bản thay đổi sau kiểm độc lập và phê duyệt cho kỳ mới. Không sửa kết quả cũ, tự nâng năng lực hoặc chọn lại mẫu thuận lợi.
- Khi đủ quyền đo, so sánh danh mục chính với một AI độc lập và một chiến lược thụ động phù hợp. Đối chứng AI chỉ dùng GPT hoặc Claude trong ngữ cảnh đo tách biệt. Không thêm AI vận hành hoặc tham gia phân xử. Mỗi bên bắt đầu bằng cùng vốn giả lập, tách trạng thái và kết quả, không chuyển tiền hoặc cộng gộp. Cô lập đối chứng hai chiều trong khi đo. Không dùng kết quả đối chứng để điều hành danh mục chính. Đây là so sánh mới, tách sổ A/B cũ.
- Giữ đủ đối chứng theo [ADR-0030 §6](ADR-0030-nang-luc-quyet-dinh-dau-tu.md). Ghi riêng AI dùng thông thường và phép so cùng mô hình nền, thông tin, công cụ và tổng ngân sách tương xứng, kể cả quyền tự kiểm. Đo riêng đóng góp từng thành phần bằng phép bỏ thành phần có kiểm soát. Không tắt cổng rủi ro ở danh mục vận hành. Chỉ số đối chiếu, phạm vi, phí, quyền, số mẫu, sai lệch, ngưỡng, thời hạn và điều kiện dừng phải khóa trước. Báo cả trường hợp không có lợi thế hoặc chưa đủ bằng chứng.
- Chỉ xét Q17 sau khi đủ Q15, Q16, quyền nguồn đúng thời điểm, giữ đề độc lập, giao thức và lệnh riêng. Q18 do Chủ sở hữu nghiệm thu. Thành tích giả lập không tự cấp quyền dùng tiền thật.

## 6. Kiểm trước khi nhận và hoàn tác

Đây là tiêu chí thiết kế, chưa chạy ca nào của đường mới. Giai đoạn kỹ thuật sau này phải đi từ cùng một doanh nghiệp tổng hợp qua ít nhất hai kỳ quyết định và một sự kiện đổi thông tin theo [ADR-0032](ADR-0032-tich-hop-synthetic-theo-hop-dong.md), rồi mới xét mở rộng đúng phạm vi. Dùng một lịch sử xuyên suốt từ đầu vào đến quyết định, thay đổi trạng thái giả lập, quan sát mới, xét lại kế hoạch, hậu kiểm và phát lại. Kiểm cả ca đủ điều kiện và ca phải chặn. Không lấy hai ví dụ độc lập làm kết quả tích hợp.

| Tình huống bác bỏ | Hành vi phải quan sát được |
|---|---|
| Đến mốc kế hoạch nhưng chưa nghiệm thu phần mềm, hoặc chỉ có dữ liệu cuối phiên | Không khởi tạo danh mục giai đoạn 2. Ghi phần thiếu và giữ kết quả kỹ thuật đã kiểm. |
| Có hai AI nhưng thiếu GPT hoặc thiếu Claude | Dừng phiên vận hành, không dùng hai bản của cùng một bên hoặc một nhà cung cấp khác để thay thế. |
| AI thứ ba gửi gợi ý qua bộ nhớ, chỉ còn một AI, hoặc phản biện đã xem trước | Đánh dấu vi phạm cách ly, dừng quyết định phụ thuộc, giữ vết và loại tuyên bố vận hành đúng hai AI cho lượt đó. |
| Hai AI đồng ý nhưng giá đến muộn, chứng cứ bị rút hay giới hạn rủi ro bị vi phạm | Chặn hành động phụ thuộc ngay tại nơi dùng. Giữ lịch sử và cảnh báo. Không phát lại kết quả cũ như kết quả hiện hành. |
| Mã tổng hợp được đề nghị tối đa 200 triệu sau đóng cửa, phiên sau chưa có bằng chứng khớp | Không ghi mua ở giá vừa đóng cửa. Giữ tiền, tách tiền giữ hợp lệ nếu có. Chưa có giao dịch thì không ghi chi phí giao dịch. |
| Chỉ khớp một phần rồi ngắt và phát lại | Số tiền, lượng, phí và quyền đã ghi không tăng lần hai. Phần chưa khớp theo đúng hợp đồng. |
| Phát hiện cơ hội bỏ lỡ sau khi giá tăng | Kiểm danh sách xét ban đầu. Nếu ngoài tập, chỉ ghi giả thuyết mới, không sửa mẫu hoặc lợi nhuận. |

Trước gộp, đối chiếu thủ công sáu tệp, bản vá và L-09 đúng HEAD. Nếu phát hiện cấp quyền ngoài phạm vi, dừng ngay phần phụ thuộc trước lượt kế tiếp. Khi có sai lệch sau gộp, giữ bản gốc và biên nhận, thông báo Chủ sở hữu trong một ngày, đề xuất PR đảo riêng phần bổ sung trong tối đa ba ngày kể từ xác nhận. Kiểm độc lập lại và chỉ Chủ sở hữu gộp. Không sửa sổ, xóa lịch sử hay thay công tắc để hợp thức hóa kết quả.
