# ADR-0068 — Chốt đích và đường hoàn thành Giai đoạn 1

- Ngày 30/12/2026. Claude (Anthropic) đề xuất theo yêu cầu của Chủ sở hữu lúc 12:15. GPT1, GPT2, GPT4 (OpenAI) phản biện ba vòng trước khi mở PR. Chủ sở hữu chọn hướng này lúc 13:00 cùng ngày, tách VN30 thành mốc sau. Bản 2 sửa sáu lỗi chặn GPT3 (OpenAI) nêu khi chấm L-09 vòng một tại `79bbadb` và bốn lỗi chặn của Gemini (Google), bài do Chủ sở hữu chuyển lúc 13:14. Bản 3 sửa năm lỗi chặn GPT3 nêu ở vòng hai tại `40ccea3`. Bản 4 sửa một lỗi chặn còn lại ở vòng ba tại `15fb5a0`, là vòng thêm do Chủ sở hữu cho phép. Người chấm: PENDING, phải ngoài Anthropic. Chủ sở hữu gộp: PENDING.
- Nền `600c19e58d7e8f87d690f54405bbdb4d38abf15f`, cây `3018a91ec80c7c7ee346117f7028b4a46eab4219`. Các số đo ngoài kho chạy trên `5983156c`, mã trùng nền này.
- PROPOSED / DESIGN ONLY / NOT IMPLEMENTED / NOT VALIDATED / NO BUILD. Có hiệu lực sau CI, L-09 khác nhà cung cấp đúng HEAD và Chủ sở hữu gộp cùng đoạn LAWS ở §3. Gộp không tự cấp BUILD cho gói nào. Số 0066 đã bị bác, số 0067 dành cho dự thảo khác.

## 1. Quyết định

Giai đoạn 1 xong khi **nghiệm thu kỹ thuật** ở §5 đạt. Không điều kiện nào khác. Đây là MỞ LẠI phạm vi mà [ADR-0064](ADR-0064-mot-lich-su-quyet-dinh-ke-hoach-tai-san.md) đã đóng, với hai thay đổi: dùng doanh nghiệp giả có sẵn `SYNTH_ISS3` thay cho doanh nghiệp mới, và dùng đường định giá đang chạy có thêm lịch thu tiền thay cho bộ giải U.

Giữ nguyên kết luận cũ: B5 KHÔNG ĐẠT ([#148/8186782402](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/issues/148#issuecomment-8186782402)) là phép kiểm hoạt động đúng. Đề L0 thứ nhất 10/12 là dụng cụ đo hỏng: GPT3 đã vét đủ tám tổ hợp ở K04, K11 và không có hành vi nào thỏa cả hai yêu cầu ([#234/8188322267](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/pull/234#issuecomment-8188322267), điểm 2). Không kết quả nào đổi thành đạt. Điều đổi là không còn dùng U, nên điều kiện «có nghiệm dương» không còn chỗ áp dụng.

**Đường ngắn hơn đã xét và không chọn.** Gemini đề nghị bỏ Q12–Q14, đi thẳng tới một mã thật chỉ đọc và dừng ở thẻ Q07. Đường ấy cần ba thứ chưa có: bộ nối nguồn thật đúng thời điểm (Q07 đang chặn mọi hồ sơ thật), cổng giá sạch (§7) và cách xử lý nợ vay (§8). Nó là ứng viên đầu tiên cho mốc sau Giai đoạn 1, không được mở ở ADR này.

**Bằng chứng khả thi, ngoài kho, chưa phải nghiệm thu.** Trên `SYNTH_ISS3` tại D1, chỉ đổi ngày thu khoản A từ năm 1 sang năm 2: giá trị giảm đúng A(q − q²) ở cả ba kịch bản. Cùng giá 6.309 đồng, quyết định đổi từ BUY 29.200 cp sang HOLD. Cùng giá 11.480 đồng, đổi từ HOLD sang REDUCE. Hai giá này do người viết dò ra nên không được dùng làm đề.

## 2. Đường chạy và hợp đồng giữa các mắt

`run_k5 → market_gate → Q06 → Slice.decide (D0) → plan_paper → state_paper → chứng từ và báo cáo mới qua Q06 → Slice.decide (D1) → plan_paper → state_paper → hậu kiểm tại T`

**Q07 đọc lịch thu.** Thêm một vai dữ kiện qua Q06: khoản phải thu A, ngày thu cũ, ngày thu mới, chứng từ. Mỗi hồ sơ khóa trước D0, trong bản đăng ký nằm ngoài hồ sơ, đúng một chế độ: `LEGACY` hoặc `RECEIVABLE_SCHEDULE`.
- Chỉ `LEGACY` được vắng vai, và khi ấy kết quả cũ giữ nguyên từng trường, trừ dấu mã.
- `RECEIVABLE_SCHEDULE` mà mất cả vai, thiếu chứng từ, sai liên kết, mâu thuẫn, bị rút hay ngoài miền thì cấm tăng. Đổi chế độ sau khóa thì bác. Mọi lịch sử ở §5 dùng chế độ này.
- Chứng từ hỏng không tự làm đổi tài sản, không hoãn việc tất toán nghĩa vụ cũ và không đình chỉ quyền giảm rủi ro có căn cứ độc lập.
- A phải nằm đúng một lần trong dòng dự báo năm 1. Giả thuyết khai rõ điều đó và phải thu đầu kỳ không nhỏ hơn A. Hai mốc thu cách D1 đúng một và hai năm.
- Khi chưa có chứng từ dời, ngày thu mới bằng ngày thu cũ và không dòng nào đổi. Khi đã dời, chỉ đổi −A ở năm 1 và +A ở năm 2. Phần tiếp nối lấy từ dòng gốc. Số năm dự báo từ hai trở lên.
- Chứng từ tiền và nợ, cần ở mọi quyết định thuộc chế độ này. Q06 khóa bốn thứ, tính tới đúng lúc quyết định: (1) phải thu đầu kỳ; (2) dư nợ vay cuối kỳ báo cáo gần nhất, mọi khoản vay và trả từ đó tới lúc quyết định, dư nợ lúc quyết định, tất cả phải bằng 0; (3) tiền tự do C₁, nối từ B01.110 = B03.70 của kỳ ấy, trừ phần bị ràng buộc, cộng trừ thu chi từ cuối kỳ tới lúc quyết định; (4) danh sách mọi thu chi đã biết chưa vào C₁, có ngày tới hết năm dự báo cuối, không gồm A, không gồm tiền vay hay góp vốn dự kiến. Thiếu một thứ, không đối soát được, hoặc có nợ vay ở bất kỳ mục nào của (2), thì cấm tăng.
- Phép kiểm khả năng thanh toán, chạy ở mọi quyết định thuộc chế độ này, dù A đã dời hay chưa. Năm 1 đi từ ngày liền sau quyết định tới hết ngày thu cũ, mỗi năm sau dài đúng một năm, tới hết năm dự báo cuối. Với từng kịch bản và từng năm k, F là dòng gốc của năm ấy, X là tổng thu trừ chi trong danh sách của năm ấy. Phần âm chưa có ngày là min(0, F − A − X) ở năm 1 và min(0, F − X) ở các năm sau, chia đều cho số ngày của năm ấy. Phần dương không được tính là tiền. L bắt đầu bằng C₁. Đi từng ngày, khoản có ngày sớm hơn ngày đầu thì tính vào ngày đầu. Mỗi ngày làm đúng thứ tự: cộng phần âm của ngày, trừ mọi khoản chi của ngày, đòi L ≥ 0, rồi mới cộng mọi khoản thu của ngày. A cộng đúng một lần, cùng các khoản thu của ngày thu đang có hiệu lực: ngày cuối năm 1 nếu chưa dời, ngày cuối năm 2 nếu đã dời. Bất kỳ ngày nào L < 0 thì cấm tăng. Tính bằng số chính xác. Không lấy tiền danh mục của Q13 làm tiền doanh nghiệp.
- Ba ví dụ, năm 365 ngày, A = 50 trừ ví dụ một. Một: C₁ = 50, F − A = −30, danh sách có −60 giữa năm 1 và +30 gần cuối năm 1, ngày chi có L = −10. Hai: C₁ = 10, F = 50, chỉ có khoản thu 60 ở ngày 180, L âm từ ngày 61. Ba: A chưa dời, C₁ = 10, F = 50, chi 11 ở ngày 1 và thu 11 ở ngày 180, ngày 1 có L = −1. Cả ba đều cấm tăng.
- Mọi kịch bản, định giá thuận, kỳ vọng ngược và từng khung thay thế dùng cùng một dãy sau khi dời A. Dòng năm 1 là dòng thuần nên được nhỏ hơn A, sau khi dời được âm. Không thu hẹp miền tìm nghiệm ngược vì lý do ấy. Nghiệm ngược chỉ để ghi trên thẻ, không là điều kiện mua hay bán, đúng như mã hiện hành. Khi tìm nghiệm, điểm có giá trị doanh nghiệp không dương vẫn tính giá mỗi cổ phần là max(0, vốn chủ) chia số cổ phần, không ném lỗi. Kịch bản thuận không dương thì từ chối như mã hiện hành. Ngoài miền tìm thì ghi `OUTSIDE_SEARCH_RANGE`, không ghi là vô nghiệm và không suy ra rẻ hay đắt.

**Q07 xuất khối giảm riêng.** Gồm căn cứ chính, căn cứ phụ, trần kinh tế gốc bằng tỷ số chính xác, `cap` là phần nguyên của trần theo từng cổ phần chứ không theo lô, lượng N = L × ceil(max(0, Q − cap) / L), hạn giảm đã đăng ký. Q nguyên lô theo giao diện khóa, lẻ lô thì `Q07_INPUT_INVALID`. Quá hạn = max(0, Q tại hạn − cap). Cấm suy trần từ lượng. Ví dụ Q = 400, lô 100, hạn mức 2.505.000 đồng, giá 10.000 đồng: cap = 250, N = 200, bán được 100 thì quá hạn 50.

| Căn cứ | Trần | Hạn và nghĩa vụ |
|---|---|---|
| Vượt hạn mức mã hoặc ngành | Hạn mức mã chia giá, hoặc hạn mức ngành trừ phần ngành ngoài mã rồi chia giá, âm thì lấy 0 | Bắt buộc, chấm tại đúng hạn |
| Luận điểm bị bác bằng chứng cứ qua Q06, đúng điều kiện bác đã đăng ký | 0 | Bắt buộc, chấm tại đúng hạn |
| Hết dư địa giá trị | Không có | Tự nguyện, không có hạn, không sinh lỗi quá hạn |

Khi nhiều căn cứ bắt buộc cùng có: bản đăng ký khóa trước D0 ghi đúng một hạn giảm cho mỗi quyết định, dùng chung cho mọi căn cứ bắt buộc. Trần gửi Q12 là `cap` nhỏ nhất trong các căn cứ đang bị vượt, căn cứ ấy là căn cứ chính. `cap` bằng nhau thì theo thứ tự luận điểm bị bác, hạn mức mã, hạn mức ngành. Q07 ghi đủ từng cặp căn cứ và trần, Q14 chấm quá hạn riêng từng cặp. Ví dụ Q = 400, luận điểm bị bác có trần 0, hạn mức có trần 200: gửi trần 0, tại hạn còn 100 thì quá hạn 100 theo luận điểm và 0 theo hạn mức. Có căn cứ bắt buộc thì dư địa giá trị chỉ là căn cứ phụ. Không cộng lượng, không cấp lệnh thứ hai.

**Q12, Q13.** Theo giao diện [#148/8179998568](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/issues/148#issuecomment-8179998568), đã khóa tại [#148/8182941913](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/issues/148#issuecomment-8182941913), và hợp đồng [ADR-0064 §4](ADR-0064-mot-lich-su-quyet-dinh-ke-hoach-tai-san.md). Thêm đúng một phụ lục bán tự nguyện, GPT1 và GPT2 tính riêng, khớp nhau rồi mới khóa trên #148. Giữ nguyên 22 trường và 29 nhánh cũ. Dưới đây là ý chính, câu chữ và đáp số theo bản phụ lục đã khóa.
- Đầu vào Q07: `voluntary_sell_qty` = V, mặc định null. Khác null thì phải nguyên lô, dương, không quá Q và có giá giới hạn dương. Không đi cùng `buy`, `cap`, `by` hay `authorized_reduce_qty`. Sai thì `Q07_INPUT_INVALID`. Quyết định có V không cấp quyền `BUY`, kể cả khi thông điệp gửi thẳng tới Q13.
- Quy tắc Q12, đặt giữa §3.1 và §3.2 của giao diện: S ≥ V và còn cửa trong hạn ý định thì `REDUCE / REDUCE / VOLUNTARY_VALUE_EXIT`, lượng V. Thiếu S, hoặc đủ S mà hết cửa, thì không bán và xét tiếp §3.2 không có nhánh mua: `outcome` là `RESEARCH`, `WAIT`, hoặc `NO_POLICY` khi không còn phương án hợp lệ, `action` là `NO_ORDER`, còn `reason` giữ lý do không bán là `VOLUNTARY_SHARES_SHORT` hoặc `VOLUNTARY_WINDOW_CLOSED`. Quyết định ấy vẫn tính là đã dùng. Ba trường lượng giảm bắt buộc bằng 0, `reduce_by` và `warning` null.
- V là lượng đề nghị đủ quyền của Q07, độc lập với S hiện có, không lấy lượng đã cắt theo thanh khoản. Q13 chỉ đối chiếu lượng bằng V và giá giới hạn bằng giá Q07 khi `action = REDUCE`. Khi `action = NO_ORDER` thì lượng bằng 0, giá null, vẫn ghi nhận quyết định đã dùng theo giao diện khóa, và không khớp nào được sinh ra từ đó. Khớp từng phần theo lượng còn lại của lệnh. Q14 không chấm quá hạn khi `cap` null.
- Ca bắt buộc: Q = 200, S = 100, V = 200, cho phép cả nghiên cứu và chờ, công kiểm 6, chi phí trễ 3. Ngân sách 9, 8, 2 lần lượt cho `RESEARCH`, `WAIT`, `NO_POLICY`. Cả ba là `NO_ORDER` và dùng hết quyết định. Không bán một phần V là giới hạn đã biết của phụ lục này. Khi 100 cổ phần còn lại về mà dùng lại quyết định cũ thì phải bị bác.

**Trạng thái gửi Q07** lấy từ Q13 cùng nhánh, cùng thời điểm, cùng đầu chuỗi: cổ phần = Qs + Qb − Qd, tiền chi được = C − P − J, NAV = C + R − P + p × cổ phần, giá trị ngành = p × cổ phần. Không nhập tay.

**Q07 kiểm xong mới ghi.** Theo [ADR-0062 §2](ADR-0062-q07-kiem-tra-truoc-khi-ghi.md): tính với `log=False`, dựng xong bản ghi, khóa giả thuyết, rồi mới nối sổ. Lỗi kiểm tra không để lại bản ghi dở.

**Q14** phát lại D0, D1, cắt lịch sử theo vị trí đã khóa chứ không theo giờ, tách phần do thời gian, giá, vốn, tin mới, phần chưa tách được, và chấm mọi yêu cầu giảm bắt buộc tại đúng hạn. Chưa có cơ chế tự học.

## 3. Điều khoản thay thế

Ngoại lệ của [ADR-0064](ADR-0064-mot-lich-su-quyet-dinh-ke-hoach-tai-san.md) đã hết hiệu lực và không được kế thừa. Mọi thay thế dưới đây cấp mới, chỉ cho G2, G3a, G3b, G4, hết hiệu lực theo §6.

| Điều khoản | Thay trong phạm vi này | Giữ nguyên |
|---|---|---|
| [ADR-0064 §§4, 6, 7](ADR-0064-mot-lich-su-quyet-dinh-ke-hoach-tai-san.md): doanh nghiệp mới, U, cổng nghiệm dương, phạm vi đóng | `SYNTH_ISS3`, đường dòng tiền hiện có kèm lịch thu A, không cổng nghiệm dương | B5 KHÔNG ĐẠT. Hợp đồng Q12, Q13, Q14 ở §4 và các phép cắt B2–B4 |
| [ADR-0061 §2](ADR-0061-q07-su-dung-phan-tich.md) mục 3, 4 và hàng đầu bảng §5: đường U, cấm lùi về DCF cũ | Không dùng U nên không có việc lùi. Phép ngắt áp vào lịch thu A | Một đường tính, cùng kết quả cho mọi số trên thẻ. U đóng |
| [ADR-0061 §2](ADR-0061-q07-su-dung-phan-tich.md) mục 2, [ADR-0060 §1](ADR-0060-vn30-ba-ho-so-dai-han.md) mục 1 và [ADR-0044 §2](ADR-0044-mot-issuer-nen-kinh-te-va-bien-luu-giu.md) kể cả O1, O2, O3: doanh nghiệp giả mới tách mẫu cũ, chứng minh đủ quyền lợi và dòng tiền, Q07 tính lại U | Bài kỹ thuật dùng `SYNTH_ISS3` và lịch thu A, Q07 tính lại trên từng khung. Đối soát quyền lợi, nguồn khoản A, khả năng thanh toán và chống tính trùng trong miền đã khóa | Miền không nợ vay, không dùng ca có nợ để nhận đạt đường không nợ, và mọi phủ quyết rủi ro. Không nhận là đã đạt O1, O2, O3 |
| [ADR-0032 §3](ADR-0032-tich-hop-synthetic-theo-hop-dong.md) B-01, kể cả chỗ nhắc lại ở [ADR-0033](ADR-0033-phuc-hoi-b1-lat-cat-hep.md), [ADR-0034 §3](ADR-0034-b1-hop-dong-kinh-te-nhat-quan.md) và hàng B2 của [ADR-0064 §4](ADR-0064-mot-lich-su-quyet-dinh-ke-hoach-tai-san.md): hành động tăng cần Q08, Q09 thuận, ngược và đối soát hợp lệ | Chỉ trong lịch sử giả lập này, miễn điều kiện Q08, Q09 và nghiệm ngược đủ điều kiện cho cả quyết định `BUY`, kế hoạch tăng và khớp giấy tăng. `BUY` cần cổng K5 đúng mục đích, Q06 PASS cả khung thay thế và thẻ Q07 đủ điều kiện. Khớp tăng cần thêm kế hoạch Q12 và quyền Q13. Mỗi khớp tăng truy được cả năm chứng cứ ấy trên cùng lịch sử, nhánh, mốc và căn cứ đã khóa. Nghiệm ngược vẫn tính và ghi đúng trạng thái. Nhãn `ENGINEERING_FILL`, không là chứng cứ kinh tế | Quyền phủ quyết của rủi ro. Cấm dùng `ELIGIBLE` của Q11 hay thẻ tự khai. B-01 nguyên vẹn ở mọi nơi khác |
| [ADR-0033 §4](ADR-0033-phuc-hoi-b1-lat-cat-hep.md), [ADR-0034 §4](ADR-0034-b1-hop-dong-kinh-te-nhat-quan.md), [ADR-0044 §3](ADR-0044-mot-issuer-nen-kinh-te-va-bien-luu-giu.md), [ADR-0061 §6](ADR-0061-q07-su-dung-phan-tich.md): đạt B1 rồi mới B2–B4, P3 chờ P2-B | Bốn mắt trong một phạm vi, không chờ P2-B, không mở P2-B hay P3 | Các suất cũ vẫn đóng. Không mở nhiều mã |
| ARCHITECTURE A.1 và [ADR-0055 §1](ADR-0055-hai-ai-danh-muc-gia-lap.md): không thi công mới | Ngoại lệ cho G2, G3a, G3b, G4, từng gói, chỉ khi có lệnh BUILD riêng trên #148 | Lệnh cấm với mọi mã khác |
| [ADR-0035 §§1, 2, 4](ADR-0035-kiem-nhan-dau-vao-va-khep-kin-ngu-nghia.md), [ADR-0036 §§1, 4](ADR-0036-bien-dau-vao-bao-toan-chung-cu.md), [ADR-0037 §§1, 3, 4](ADR-0037-thi-cong-song-song-theo-hop-dong.md), [ADR-0038 §1](ADR-0038-hoan-thien-kien-truc-phan-kha-dung.md): kiểm nhận cấu trúc P và khép kín ngữ nghĩa S trên cùng bản chụp, nền Q05/Q06 đủ điều kiện rồi mới tới B1 | Riêng các gói này, thay tiền điều kiện P, S và nền ấy bằng §2 và năm chứng cứ ở hàng B-01 phía trên. Không chờ và không mở lại nền ấy | P, S cũ không được công nhận là đạt. B-02, B-03. Thứ tự ghép thật B1 → B4 |
| [ADR-0037 §2](ADR-0037-thi-cong-song-song-theo-hop-dong.md) và [ADR-0060 §6](ADR-0060-vn30-ba-ho-so-dai-han.md): GPT1 viết Q12 và kế hoạch, GPT2 viết Q13, Q14 | Theo phân công ở §4 | Q13 sở hữu hợp đồng trạng thái |
| [ADR-0037 §3](ADR-0037-thi-cong-song-song-theo-hop-dong.md), [ADR-0060 §6](ADR-0060-vn30-ba-ho-so-dai-han.md), [ADR-0064 §§6, 7](ADR-0064-mot-lich-su-quyet-dinh-ke-hoach-tai-san.md): một lượt sửa, đề kín đạt trong một lần chấm, dừng khi đề không phân định được, tệp không giao nhau | Ngân sách ở §6: mỗi gói một ứng viên, tối đa ba vòng chấm tức hai lần sửa, kể cả lần sửa sau nghiệm thu. G3a, G3b, G4 mỗi gói thêm một tệp kiểm thử mới và đúng tên ấy vào dòng `UNITTEST`. G2 không đổi CI | Một người viết mỗi biên |
| [ADR-0058 §§4, 6](ADR-0058-q10-cau-hoi-va-hau-kiem-q07.md), [ADR-0059 §§5, 7](ADR-0059-q07-giu-lich-su-hai-dau.md), [ADR-0061 §5](ADR-0061-q07-su-dung-phan-tich.md), [ADR-0062 §4](ADR-0062-q07-kiem-tra-truoc-khi-ghi.md): có bên giữ lịch sử độc lập trước mã | Hoãn cho phần kiểm kỹ thuật của các gói này | Lịch sử không được gọi là đã giữ độc lập. Người giữ đề nghiệm thu vẫn độc lập |
| [ADR-0062 §§2–4](ADR-0062-q07-kiem-tra-truoc-khi-ghi.md), [ADR-0064 §§5, 7](ADR-0064-mot-lich-su-quyet-dinh-ke-hoach-tai-san.md), [ADR-0039 §§3, 4](ADR-0039-bao-tri-loi-native-co-chung-cu.md), [ADR-0059 §7](ADR-0059-q07-giu-lich-su-hai-dau.md), ARCHITECTURE A.1 và B.5, lệnh [#148/8183559653](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/issues/148#issuecomment-8183559653): trần hai tệp riêng cho thứ tự ghi, không đổi dấu `q0607`, không sửa `valuation.py`, một lần sửa, đề độc lập khóa trước mã, L0 đã dừng | Riêng G2, trần tệp ở §4 và ngân sách ở §6 thay giới hạn tương ứng ở ADR-0039 §3 và ADR-0062 §§2–4. Dấu của các tệp thực đổi trong trần, cùng dấu phụ thuộc, đổi theo byte thật. Thứ tự ghi được viết trong G2, cùng PR với phần còn lại của Q07. [PR #232](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/pull/232) đóng, không gộp. Mã của nó đã công khai, người viết G2 được đọc, nên các ca thứ tự ghi là hồi quy công khai, không gọi là đề giữ độc lập. Nghĩa vụ có đề độc lập ở ADR-0062 §3 và ADR-0039 §4 chuyển cho đề nghiệm thu §5 do GPT4 giữ. Trước khi đề ấy đạt, không ai được nói thứ tự ghi đã qua đề độc lập | Hai biên nhận L0 nguyên vẹn, đề cũ và 16/16 không là căn cứ nhận. Phép kiểm công khai ở ADR-0062 §3, chạy ở chế độ `LEGACY`. Kết quả `LEGACY` từng trường trừ dấu mã. Dấu lịch sử, phát lại chéo và mọi nghĩa vụ hồi quy |
| [ADR-0064 §5](ADR-0064-mot-lich-su-quyet-dinh-ke-hoach-tai-san.md): L0 phải gộp rồi mới tới L1, L4 chờ đủ L0–L3 | Thay bằng thứ tự ở §4 | Không xếp chồng hai việc chung dấu mã |
| [ADR-0060 §1](ADR-0060-vn30-ba-ho-so-dai-han.md) mục 2 và [ADR-0055 §2](ADR-0055-hai-ai-danh-muc-gia-lap.md): ba hồ sơ từ đủ VN30 | Tách thành mốc riêng sau Giai đoạn 1, mở khi có quyền nguồn cho 30 mã và mô hình ngân hàng | Yêu cầu sản phẩm còn nguyên và **chưa được nghiệm thu** |

Bảng trên liệt kê những chỗ trái đã biết. Điều khoản cũ không trái với §§2, 4, 5, 6 thì vẫn áp dụng đủ. Nếu còn chỗ trái mà bảng chưa nêu thì trong bốn gói này, trên lịch sử giả lập này, ADR này được áp dụng ở đúng chỗ trái và không rộng hơn. Chỗ trái ấy phải nêu trong lệnh BUILD của gói liên quan, phát hiện sau thì nêu trong PR, và người chấm L-09 phải kiểm. Quy tắc này không chạm các điều sau, ở đó điều khoản cũ luôn thắng: LAWS ngoài đoạn dưới đây, B-02, B-03, phủ quyết rủi ro, tách người viết, người giữ đề và người chấm, mọi kết quả và dấu lịch sử, lệnh cấm hồ sơ thật và thực thi thật.

**Đoạn thêm vào LAWS, chỉ Chủ sở hữu gộp.**

> **Ngoại lệ hữu hạn theo ADR-0068.** Chủ sở hữu mở lại đúng một việc đã dừng: đường Q07, Q12, Q13, Q14 của ADR-0064, kể cả thứ tự ghi của Q07 ở gói L0, theo phạm vi viết lại trong ADR-0068. Riêng việc ấy, chia thành bốn gói G2, G3a, G3b, G4, thay các quy tắc tương ứng ở phần mệnh lệnh thường trực (đóng gói khi hết giới hạn, không giao lại việc đã đóng, không cứu suất đã đóng), ở L-07 (tên mới) và ở mục Giai đoạn 1 của phần Phân vai xây dựng và vận hành (không giao lại việc có biên nhận), chỉ trong phạm vi cần để giao lại, thi công theo lệnh riêng, nộp, chấm và nghiệm thu kỹ thuật. Giữ nguyên L-09, L-10 và mọi kết quả lịch sử, không kết quả nào đổi thành đạt. Ngoại lệ chỉ cấp kết luận kỹ thuật. Loại công việc khóa trước khi thấy đáp án. Phép thử nào dùng kết quả kinh tế để chọn phương pháp, tham số, mẫu hay quyền vận hành thì theo L-05, L-06 và không được chuyển loại về sau. Mỗi gói tối đa ba vòng chấm, tính cả lần sửa sau nghiệm thu, cộng dồn qua mọi PR, nhánh, tác giả và cách chia việc. Nghiệm thu cuối tối đa hai lượt, bằng các đề đã khóa cùng lúc trước khi viết gói ghép. Hết lượt, hoặc hết ngày 31/01/2027 giờ Việt Nam mà chưa công bố đủ kết quả và nhật ký, thì ngoại lệ tự hết. Không là tiền lệ cho gói khác.

## 4. Các gói

| Gói | Nội dung và trần tệp | Thứ tự |
|---|---|---|
| **G0** giấy | ADR này, đoạn LAWS, mục «Đích Giai đoạn 1» trước ARCHITECTURE A.1, một đoạn trỏ ở BOOT, chỉ mục ADR (sửa trạng thái [ADR-0056](ADR-0056-thoi-diem-q06.md), [ADR-0057](ADR-0057-q06-vong-lap-va-quyen-dinh-chinh.md), [ADR-0058](ADR-0058-q10-cau-hoi-va-hau-kiem-q07.md) cho khớp mã đã gộp) | Đầu tiên |
| **G2** Q07 | `decision.py`, `valuation.py`, `q05q07_slice.py`, `q0607/paper.py`, `q0607/postmortem.py`; kiểm thử `test_decision_support.py`, `test_q05q07_slice.py`, `test_q0607_v3.py`, `test_q08q10_slice.py` (thêm bảng dấu mới, giữ bảng cũ, phát lại chéo theo [ADR-0039 §4](ADR-0039-bao-tri-loi-native-co-chung-cu.md)). Nội dung: lịch thu A, khối giảm, kiểm xong mới ghi, cắt theo vị trí khóa, trên đường mới khóa thêm dấu của mọi mô-đun mà quyết định nạp theo [ADR-0064 §5](ADR-0064-mot-lich-su-quyet-dinh-ke-hoach-tai-san.md). Gom một PR vì chung dấu mã | Sau G0 |
| **G3a** Q13 | `state_paper.py`, kiểm thử | Song song G2, gộp trước G3b |
| **G3b** Q12 | `plan_paper.py`, kiểm thử | Song song G2 |
| **G4** ghép | `cycle_paper.py`, kiểm thử, rồi nghiệm thu §5 | Sau G2, G3a, G3b |

Không có gói G1: việc của nó nằm trong G2. Claude Code viết toàn bộ mã. GPT5 viết ca công khai của G2, khóa trên #148 trước mã. GPT1, GPT2 giữ đặc tả và ca công khai của Q12, Q13. GPT4 giữ đề nghiệm thu G4. GPT3 chấm L-09 của G2, GPT3 hoặc GPT5 chấm các gói còn lại. Trong một gói, người viết mã, người viết ca hay giữ đề, và người chấm là ba ghế khác nhau. Cần tệp ngoài trần thì dừng và phân xử.

## 5. Nghiệm thu

Chạy ở tiến trình mới, trên một commit, một môi trường, một bộ dấu, **sau khi G2, G3a, G3b, G4 đã gộp**. Nhờ vậy lịch thu A và vòng đời tài sản được kiểm trên cùng một lịch sử.

**Khóa trước khi viết G4**, bởi người giữ đề, độc lập với ứng viên: trạng thái mở đầu S0 đối soát đủ tài sản và nghĩa vụ, có một khoản mua chờ về; giá tuyệt đối; lịch; chính sách; khoản A; và đáp số từng trường gồm hành động, căn cứ, lượng, quyền, từng dòng tiền, hai mức giá trị, từng biến động tài sản, kết quả xét lại. Không lấy giá từ đầu ra ứng viên. Không bắt buộc D0 phải là BUY.

| Lịch sử | Chỉ khác nhau ở | Đáp số phải có |
|---|---|---|
| Cặp 1 | Ngày thu A | Một bên mua thêm và tài sản đổi theo, một bên giữ |
| Cặp 2 | Ngày thu A | Một bên giữ, một bên bán tự nguyện |
| Cặp 3 | Ngày thu A, một cổng khác đang chặn | Hành động giống nhau, dư địa khác nhau |
| Cặp 4 | Giờ bán nốt trước hay sau hạn | Cuối kỳ cùng vị thế, phần quá hạn khác nhau đúng số đã khóa. Hạn giảm sớm hơn hạn ý định, giờ nhận chứng cứ giữ nguyên |
| Nhóm 5 | Mất cả vai A, chứng từ bị rút, chứng từ mâu thuẫn, nợ vay cuối kỳ khác 0, vay phát sinh sau kỳ báo cáo kể cả khi đã trả hết trước lúc quyết định, thiếu tiền trước ngày thu A ở cả hai trường hợp A đã dời và chưa dời. Mỗi loại có một bên không cần giảm và một bên phải giảm vì căn cứ độc lập | Không khớp tăng nào từ chứng cứ bị chặn. Bên phải giảm vẫn giảm đúng lượng. Nghĩa vụ cũ vẫn tất toán |

Hai nhánh của cặp 1, 2 cùng trạng thái Q13 trước D1, không lệnh mở, khoản mua S0 đã tất toán, phép kiểm khả năng thanh toán đạt ở cả hai nhánh, các khoảng trống hạn mức, tiền, thanh khoản và cửa khớp đều đủ, để tác động của A không bị cổng khác che.

Thêm tối thiểu 12 biến thể kín về giá, giờ, lượng khớp và nghĩa vụ, mỗi biến thể có quan hệ đáp số định trước. Máy chấm phải được thử trên một bản đúng và các bản sai trước khi khóa đề.

**Bản sai nào sau đây lọt thì không đạt.** Hoán đổi hai căn cứ giảm. Hai căn cứ bắt buộc cùng có mà mất một. Bỏ qua chi có ngày trước khi nhận A. Lấy khoản thu tới sau che ngày đã cạn tiền. Cho mua khi A chưa dời nhưng tiền đã âm trước hạn thu cũ. Vay sau kỳ báo cáo mà vẫn được mua. Xóa nguyên vai A hoặc đổi chế độ sau khóa mà vẫn được mua. Đóng băng cả yêu cầu giảm độc lập khi chứng từ A hỏng. Trừ thẳng A(q − q²) khỏi tổng giá trị. Trừ A khỏi nền lặp. Lấy năm đã cộng A làm phần tiếp nối. Thuận dùng lịch mới mà ngược dùng lịch cũ. Suy trần từ lượng. Cổ phần về sớm một phiên. Một quyết định dùng hai lần với mã kế hoạch khác. Tất toán lại nghĩa vụ đã đóng. NAV lệch một đồng. Trạng thái Q13 thay bằng số tự điền. Kế hoạch mẫu thay kế hoạch thật. Nối một dòng cùng giây sau khóa. Giảm trễ mà báo đạt. Lượt bị từ chối ở bước kiểm tra mà để lại bản ghi dở. Mã không phải `SYNTH_` ra được hành động.

Nhãn tối đa: `ACCEPTED_SYNTHETIC_ENGINEERING / NOT_VALIDATED`.

## 6. Ngân sách, dừng, hoàn tác

- Mỗi gói tối đa ba vòng chấm L-09, tức hai lần sửa. Sửa sau nghiệm thu dùng phần còn lại trong ba vòng của chính gói bị sửa. Gói ấy hết vòng thì dừng.
- **Trước khi viết G4**, người giữ đề khóa cùng lúc: đề 1, đề 2 tương đương, một đề dự phòng, đáp số, máy chấm, danh sách biến thể. Công bố dấu băm và thứ tự dùng. Không soạn hay đổi đề nào sau đó.
- Đề 1 chạy một lần. Trượt thật thì sửa một lần qua L-09, rồi chạy đề 2 một lần. Trượt đề 2 thì dừng. Biên nhận cuối ghi rõ đạt ở lượt nào và mọi lần trượt.
- Mọi ca hợp lệ đã lộ, dù ở đề đạt, đề trượt hay đề hỏng, đều thành hồi quy bắt buộc. Đề kế chỉ mở khi mọi ca ấy đã đạt.
- Đề dự phòng chỉ mở khi một đề hỏng, thay đúng vị trí đề ấy, tối đa một lần. Sai lệch của ứng viên được chứng minh độc lập với lỗi đề thì tính là trượt thật và mất lượt. Chỉ khi không có sai lệch ấy, đề hỏng mới không tính là một lượt. Đề hỏng do ghế không viết mã, không giữ đề, không điều phối kết luận, bằng chứng minh không có hành vi nào thỏa cả yêu cầu và phép chấm.
- Hết ngày 12/01/2027 mà G2 chưa gộp thì chưa viết G4, báo Chủ sở hữu nguyên nhân và ngày dự kiến mới.
- Hết ngày 31/01/2027 giờ Việt Nam mà chưa công bố đủ kết quả và nhật ký đạt §5: dừng, trình Chủ sở hữu một trang gồm phần đã có, chỗ vướng, nên tiếp tục hay không.
- Trong thời gian này không mở ADR hay gói nào khác, trừ lỗi làm hỏng `main` và nghĩa vụ có hạn ([ADR-0026](ADR-0026-cong-bang-chung-va-thu-gon.md), NL07).
- Hoàn tác từng gói bằng PR đảo riêng. Không sửa dấu hay bản ghi cũ.

## 7. Nợ có điều kiện chặn

Tình trạng ngày 30/12/2026: [PR #235](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/pull/235) (cổng ghi giá) trượt vòng cuối và đã dừng, `main` chưa có cổng ghi giá, không gói nào đang làm. Chủ sở hữu đã tắt robot giá đêm lúc 12:55. Kho đứng ở phiên 29/12 với 632 dòng sai đã biết.

| Nợ của kho giá và sổ giấy cũ | Chưa trả thì |
|---|---|
| Cổng ghi giá | Không bật lại robot giá đêm |
| Cách ly dòng giá sai và thu hồi số báo cáo tính trên chúng ([ADR-0065](ADR-0065-rut-va-dinh-chinh-gia-quan-sat-sai.md), thi công sau cổng ghi giá) | Không dùng các số ấy làm bằng chứng |
| Robot đi lần lượt từng phiên (nhánh Q05 PR-A), quyền cổ tức và chia tách đến muộn | Không trình Chủ sở hữu duyệt mô hình ACTIVE nào, không mở đường sinh lệnh mua |

Các nợ này không chặn Giai đoạn 1 vì `decision_support/` không đọc `data/store`. Chúng chặn mọi bước vận hành sau đó.

## 8. Không chứng minh điều gì

Đạt §5 nghĩa là phần mềm chạy đúng trên một doanh nghiệp giả. Không nói phần mềm chọn cổ phiếu giỏi, không mở hồ sơ thật, không mở Giai đoạn 2. Dòng tiền nền là lưu chuyển kinh doanh cộng đầu tư, một đại diện thô. Q07 đang lấy nợ ròng bằng âm tiền mặt (`derive_inputs` trong `q0607/paper.py`), chỉ đúng với doanh nghiệp không vay nợ, và lấy tiền cuối kỳ báo cáo chứ chưa lấy tiền tại ngày quyết định. Chế độ `LEGACY` giữ nguyên mã cũ nên không có phép kiểm khả năng thanh toán ở §2, và không được dùng cho lịch sử nào ở §5. Doanh nghiệp có nợ sẽ bị định giá quá cao, nên phải tách nợ vay trước khi dùng cho hồ sơ thật. Giữ `real_case_authorized=false`, `execution_available=false`, `actual_executable_quantity=0`.
