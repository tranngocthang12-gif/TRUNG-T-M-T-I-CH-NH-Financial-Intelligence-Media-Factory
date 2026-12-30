# ADR-0070 — Một cổ phiếu thật lên trước trong Giai đoạn 1

- Ngày 30/12/2026. Claude (Anthropic) đề xuất, theo lời Chủ sở hữu cùng ngày: lúc 18:59 nêu đích là phân tích được, khuyên mua khuyên bán được, hiểu vĩ mô vi mô, có kinh nghiệm từ sách và người đi trước, tìm đột phá theo sáu mệnh lệnh; lúc 19:01 duyệt đưa một mã thật lên sớm, không chờ VN30; lúc 19:02 đồng ý cho nêu mua, bán và mức giá trong phiếu riêng. Người chấm: PENDING, phải ngoài Anthropic. Chủ sở hữu gộp: PENDING.
- Nền `d744c4b710ada358440addcc40d3e9e8db11a8b7`. PROPOSED / NOT IMPLEMENTED / NOT VALIDATED. Có hiệu lực sau CI, L-09 khác nhà cung cấp đúng HEAD và Chủ sở hữu gộp. Không sửa LAWS: L-02 đã cho đề xuất mua, bán hoặc chờ có điều kiện ở chế độ giấy, gửi riêng Chủ sở hữu.

## 1. Đích mới

Giai đoạn 1 có hai phần, làm song song, không phần nào chờ phần kia.

- **Phần A, ưu tiên: phiếu mã thật.** Một doanh nghiệp niêm yết thật, phân tích từ tài liệu gốc tới kết luận có điều kiện, rồi xem lại khi có báo cáo mới.
- **Phần B: bốn gói của [ADR-0069](ADR-0069-dich-giai-doan-1.md)** trên doanh nghiệp giả, giữ nguyên nội dung, ngân sách và hạn 31/01/2027. Phần này cần cho việc theo dõi danh mục về sau.

Giai đoạn 1 xong khi cả hai đạt. Một phần dừng thì phần kia vẫn đi tiếp và Chủ sở hữu quyết định phần đã dừng. Ba hồ sơ từ đủ VN30 vẫn là mốc sau, chỉ mở khi phần A đạt.

## 2. Phiếu mã thật có tám ô

| Ô | Phải có |
|---|---|
| 1. Sự thật | Số từ báo cáo gốc, kèm trang, kỳ, đơn vị, hợp nhất hay riêng. Phần chưa biết ghi rõ |
| 2. Vĩ mô | Tối đa ba biến. Mỗi biến chỉ ra dòng nào trong báo cáo của chính doanh nghiệp ấy đổi, theo chiều nào, trễ bao lâu |
| 3. Vi mô | Tiền đến từ đâu: khách hàng, giá bán, sản lượng, chi phí, đối thủ, vốn phải bỏ thêm |
| 4. Hai cách giải thích | Hai cơ chế cùng khớp số hiện tại nhưng dẫn tới tương lai khác nhau, và chứng từ nào phân xử được |
| 5. Kinh nghiệm | Tối đa năm bài học từ sách hay người đi trước. Mỗi bài có điều kiện dùng, trường hợp sai, cấp nguồn, và phải làm đổi một giả định, một kịch bản hay một điều kiện của phiếu. Bài không làm đổi gì thì bỏ |
| 6. Đột phá | Một giả thuyết khác cách hiểu thông thường, một phép thử rẻ có thể bác nó, và kết luận nào đổi nếu bỏ nó đi. Không được là căn cứ duy nhất để mua. Không tìm thấy thì ghi chưa tìm thấy |
| 7. Giá trị | Ba kịch bản xấu, cơ sở, tốt, và thị giá đang đòi hỏi điều gì. Số do mã tính. Nợ ròng lấy từ bảng cân đối. Phương pháp hợp với ngành. Phương pháp không dùng được thì ghi chưa định giá được, không ép |
| 8. Kết luận | Mua, giữ, bán hoặc chờ, viết riêng cho hai trường hợp chưa có và đang có cổ phiếu, vì dự án không hỏi vị thế. Kèm mức giá, điều kiện, trường hợp bất lợi, dấu hiệu cho thấy kết luận sai, hạn dùng và mức kiểm chứng theo L-02 |

**Quy tắc ra kết luận**, gồm biên an toàn và các ngưỡng, ghi vào phiếu trước khi tính giá trị. Chủ sở hữu đổi được quy tắc mà không cần cho biết số vốn. Đổi quy tắc thì ra phiếu bản mới, giữ bản cũ. Đúng bằng ngưỡng mua hay ngưỡng bán thì chưa mua, chưa bán.

**Cổng rủi ro của phiếu.** Còn bất kỳ điều nào dưới đây thì không được ghi mua, giữ, hay bán vì lý do giá trị. Kết luận là chờ hoặc chưa đủ căn cứ, nêu rõ còn thiếu gì.

1. Số ở ô 1 thiếu nguồn hoặc chưa được ghế khác hãng đối chiếu.
2. Ô 7 chưa định giá được hoặc thiếu kịch bản xấu.
3. Có kịch bản không qua cổng ổn định của [ADR-0030](ADR-0030-nang-luc-quyet-dinh-dau-tu.md): lãi suất chiết khấu phải cao hơn tăng trưởng dài hạn ít nhất 0,01, và phần giá trị sau kỳ dự báo không quá 0,99 tổng giá trị doanh nghiệp. Một kịch bản trượt thì cả ô 7 chưa định giá được, không bỏ riêng kịch bản ấy. Phương pháp khác chiết khấu dòng tiền phải ghi ngưỡng ổn định của nó vào phiếu trước khi tính.
4. Giá và giá trị mỗi cổ phần chưa cùng một nền quyền. Phiếu phải ghi phiên của giá, các lần chia tách, thưởng, phát hành, cổ tức từ ngày báo cáo tới phiên ấy, rồi quy số cổ phần, nợ ròng và giá về cùng một nền. Chưa kiểm được quyền thì coi như chưa cùng nền.
5. Giá cũ hơn năm ngày giao dịch.

Cổng này không chặn cảnh báo rủi ro. Khi luận điểm đã bị bác bằng chứng từ gốc đã đối chiếu, kết luận bán chỉ được miễn những điều từ 2 tới 5 đã chứng minh không ảnh hưởng tới căn cứ bác luận điểm và mọi điều kiện bán đã ghi. Điều kiện bán có dùng giá thì phải qua điều 4 và 5, có dùng giá trị thì phải qua cả điều 2 và 3. Chưa chứng minh được thì chỉ cảnh báo.

**Hết hạn dùng thì phiếu không còn kết luận hành động nào**, kể cả bán, chỉ còn cảnh báo. Muốn kết luận lại phải lập phiếu mới và kiểm rằng chứng cứ vẫn còn đúng.

## 3. Ba bước

| Bước | Việc | Đạt khi | Hạn |
|---|---|---|---|
| **A1** Phiếu bản đầu | Claude soạn bằng công cụ hiện có, không cần mã mới. Ghế khác hãng đối chiếu số và phản biện một lượt, sửa một lượt | Mọi số ở ô 1 khớp trang gốc, giá trị ở ô 7 tính lại không lệch, đủ tám ô, và Chủ sở hữu đọc xong nói dùng được | 10/01/2027 |
| **A2** Phần mềm | Claude Code viết `decision_support/real_card.py`, GPT3 chấm: đọc sổ số liệu của mã, một mức giá và quy tắc, tính ô 7, áp cổng rủi ro và quy tắc ô 8. Không đọc `data/store`, không nhận danh mục, không ra số lượng. Chỉ bắt đầu sau khi A1 đạt và có lệnh BUILD riêng trên #148 | Bốn điều kiện bên dưới. Một PR, tối đa ba vòng chấm | 31/01/2027 |
| **A3** Xem lại | Khi doanh nghiệp ra báo cáo quý IV/2026: chạy lại phiếu, đặt cạnh bản đầu, ghi giả định nào đúng, giả định nào sai, kết luận có đổi không, bài học nào phải sửa. Không sửa bản đầu | Có bản xem lại, ghế khác hãng đối chiếu số | 20/02/2027 |

**A2 đạt khi** đủ bốn điều:

1. Phát lại phiếu A1 tại đúng thời điểm gốc của nó, tính lại đúng mọi số, ra đúng kết luận cùng lý do của phiếu ấy.
2. Trên các ca dựng sẵn, ra đủ mua và chờ cho người chưa có, đủ giữ, bán và chờ cho người đang có. Mỗi ngưỡng thử ba điểm: ngay dưới, đúng bằng, ngay trên. Một bản luôn trả chờ phải trượt.
3. Từ chối đúng lý do khi vướng từng điều của cổng rủi ro, khi sai kỳ, sai đơn vị, quá hạn. Với kết luận bán vì luận điểm bị bác, thử cả ca được miễn và ca không được miễn từng điều 2 tới 5.
4. Chủ sở hữu tự đổi giá và quy tắc, nhận phiếu mới mà không gõ lệnh, không sửa mã.

A2 chỉ được đụng: `real_card.py`, tệp kiểm `tests/test_real_card.py`, một tệp để Chủ sở hữu mở phiếu do lệnh BUILD đặt tên, và tên tệp kiểm ở dòng `UNITTEST` của `.github/workflows/tests.yml`. Dòng ấy các gói phần B cũng phải thêm, nên các PR gộp lần lượt, PR sau cập nhật theo `main` rồi mới chấm. Ngoài dòng ấy, A2 không sửa tệp nào của phần B.

Phiếu bản đầu, kể cả kết luận chờ, được niêm phong bằng dấu băm trước khi có kết quả. Lãi hay lỗ của cổ phiếu không phải điều kiện đạt.

Chủ sở hữu thấy phiếu A1 chưa dùng được thì nêu chỗ thiếu và sửa tiếp trong hạn, việc này không tính là lượt sửa số. Sau lượt sửa số của A1 mà số vẫn sai, hoặc hết hạn một bước, thì dừng bước ấy và báo Chủ sở hữu một trang.

## 4. Phần được thay thế

| Điều khoản cũ | Thay bằng | Giữ nguyên |
|---|---|---|
| ADR-0069 §1 «Không điều kiện nào khác», ARCHITECTURE A.0 «định nghĩa duy nhất» và chỗ để hồ sơ thật ra ngoài | Đích hai phần ở §1 | Phụ lục C là nghiệm thu của phần B |
| ADR-0069 §4 «không mở ADR hay gói khác», hàng cuối phụ lục B, và đoạn Đích Giai đoạn 1 ở BOOT | Cho phép đúng phần A. Không mở việc thứ ba | Ngân sách, hạn và quy tắc một gói dừng thì bốn gói dừng, chỉ trong phần B |
| [Q05-A](../../docs/Q05_A_MARKET_EVIDENCE.md) «hàm DCF không biến thành hành động đủ điều kiện cho mã thật» cho tới khi có bộ nối nguồn, ARCHITECTURE A.1 «REAL/PIT BLOCKED», chỉ cho phiếu này | Phiếu dùng hàm tính thuần trên số đã đối chiếu tay với trang gốc, kết luận theo §2 và cổng rủi ro của phiếu | `evaluate_case` và Q07 vẫn từ chối mọi mã thật. Không nhận là đã có bộ nối nguồn hay dữ liệu đúng thời điểm |
| Trạng thái D1 «chưa cấp» ở [#148/7696757342](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/issues/148#issuecomment-7696757342), chỉ cho phiếu này | Đọc tay từng mức giá đóng cửa công khai, ghi nguồn, phiên và giờ đọc, giữ trong phiếu riêng. Ghế đối chiếu tự mở nguồn ấy | Không thu tự động, không lưu hàng loạt, không đưa giá vào kho công khai, không dùng `data/store` |
| [ARCHITECTURE A.1](../ARCHITECTURE.md) `NO_NEW_PRODUCTION_BUILD`, [ADR-0055](ADR-0055-hai-ai-danh-muc-gia-lap.md) §1 không mở phần thi công mới, và [ADR-0060](ADR-0060-vn30-ba-ho-so-dai-han.md) «Không lập sổ dữ kiện hoặc hệ thống ra quyết định thứ hai» | Ngoại lệ hữu hạn cho đúng `real_card.py`, đúng một mã đã chọn ở A1, sau lệnh BUILD riêng. Tệp này đọc phiếu và áp quy tắc đã ghi trong phiếu, không gọi và không thay Q07 | Q07 vẫn là nơi quyết định duy nhất của danh mục giấy. Mã thứ hai, danh mục thật hay Q16 đều cần quyết định khác của Chủ sở hữu |

Giữ nguyên: khóa mã thật ở `decision.py` và Q07; Q16 đóng; hồ sơ FPT, HPG, GAS đã niêm phong cùng việc hậu kiểm chúng; Ledger; L-03, L-05, L-06, L-09; mọi khóa lệnh thật, tiền, API trả phí và công bố. Phiếu thuộc làn `decision_support`, có mã và giờ riêng, không phải hồ sơ có phiếu máy ĐẠT. Phiếu và tài liệu gốc ở chỗ riêng của Chủ sở hữu, không vào kho công khai.

## 5. Không chứng minh điều gì

Dự án chưa có bằng chứng chọn cổ phiếu tốt hơn thị trường. Một phiếu đúng hay sai không chứng minh năng lực, và đo năng lực phải theo L-05, L-06. Phiếu là nghiên cứu chung về một doanh nghiệp, không phải tư vấn cá nhân: không ghế nào có giấy phép tư vấn, và dự án không biết vốn hay mức chịu lỗ của Chủ sở hữu. Chủ sở hữu tự quyết định và tự đặt lệnh.

**Hoàn tác** bằng một PR đảo ADR này cùng các đoạn ở ARCHITECTURE A.0, BOOT và chỉ mục. Đích quay về ADR-0069. Phiếu đã niêm phong vẫn giữ.
