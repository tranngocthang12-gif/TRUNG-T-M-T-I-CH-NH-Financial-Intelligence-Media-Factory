# Kiểm toán kinh nghiệm đầu tư trong sách — 30/11/2026

## Kết luận

**Dự án đã ghi lại kinh nghiệm nhớ từ sách; chưa có bằng chứng trong kho rằng các sách đó đã được mở, đối chiếu trang và chuyển thành năng lực đầu tư đã đo được.** Điều này không có nghĩa mô hình nền chưa biết đầu tư. Kiến thức sẵn có của mô hình có thể giúp hình thành giả thuyết ngay. Việc phải làm là kiểm nguồn khi gán một ý cho tác giả, kiểm điều kiện áp dụng khi dùng ý đó với doanh nghiệp cụ thể, rồi đo tác dụng của quy trình trên kết quả độc lập.

Mốc nguồn của kiểm toán: `c1b9b16f5afb3107760c02d95137cbbb3dfd4bee`. Phạm vi gồm toàn bộ sổ BH, hàng đợi đọc, manifest nguồn, ghi chú, học viện, luật thăng cấp tri thức và ADR liên quan có trong kho ở mốc đó. Không suy ra nội dung tệp riêng trong Project chưa được cung cấp. Không nhận là đã đọc toàn bộ bất kỳ cuốn sách nào.

Theo lệnh xây dựng mới ngày 30/11/2026, gói này bổ sung công cụ kiểm toán chỉ đọc và bộ kiểm điều kiện dùng kinh nghiệm cho câu hỏi nghiên cứu. Phạm vi kiến trúc mới do ADR-0030 và chính sách tương ứng quy định. Gói này giữ nguyên 56 dòng BH, chữ nguồn, cấp nguồn, sổ dự báo và kết quả lịch sử.

## 1. Số liệu tái lập được

Chạy tại thư mục gốc:

```bash
python -m tools.experience_audit --summary
python -m tools.experience_audit
python -m unittest tests.test_experience_audit -v
```

Hai lệnh kiểm toán in JSON ra stdout. Lệnh đầy đủ giữ cả dòng nguyên văn, số dòng nguồn, mã BH, danh sách tên sách và tên người. Công cụ không ghi lại tệp nguồn hay nâng cấp trạng thái. SHA-256 của sổ tại mốc kiểm toán là `08ad52280a0cbf9578797650d5f31cfd4fa10b7a92e10355bec26918fc499332`.

| Hạng mục | Đếm tại mốc nguồn | Ý nghĩa chính xác |
|---|---:|---|
| Dòng kinh nghiệm | 56 | BH-1 tới BH-56, mỗi mã một lần; thứ tự trong sổ theo nhóm |
| Nhóm A/B/C/D/E/F/G | 5/7/7/2/4/6/3 | Tổng 34 dòng có câu hỏi soi |
| Nhóm KL | 22 | Bài học về kỷ luật, trường phái và hành động theo phạm vi cũ |
| Cấp NHỚ | 56 | Người soạn tự ghi chưa mở sách, chưa có trang |
| Cấp CÓ TRANG | 0 | Không có locator sách đã đối chiếu trong sổ |
| Chuỗi nguồn khác nhau | 43 | Một chuỗi có thể nhắc nhiều sách và nhiều người |
| Tên sách được nêu cụ thể | 38 | Tên như sổ viết; chưa phải danh mục thư mục học đã xác minh |
| Tên người trong cột nguồn | 40 | Gồm tác giả, nhà đầu tư, người đề xuất phương pháp và chủ thể ca thất bại |
| Tên người gắn với sách được nêu tên | 36 | Không phải 36 tác giả đã xác minh; không tự thêm đồng tác giả từ trí nhớ |
| Hàng đợi đọc | 30 | 1 SOURCED, 29 QUEUED; 0 mục BOOK |
| Nguồn trong manifest | 2 | Cả hai loại LAW, tổng 3 PDF gốc; 0 BOOK |
| Ghi chú JSON | 1 | DRAFT, về Luật Kế toán; 8 ý và 1 hệ quả có thể kiểm, chưa phải phép kiểm đã chạy |
| Ghi chú từ sách | 0 | Không có chuỗi nguồn sách → ghi chú có trang |
| Bản đồ học viện | 20 mục | 18 NOT_STARTED, 2 SYNTHESIZED; tệp ghi last_reviewed 26/09/2026 |

Nguồn: `library/kinh_nghiem/SO_KINH_NGHIEM.md`, `library/reading_queue.yaml`, `library/SOURCE_MANIFEST.json`, `library/notes/KN-T2-luat-ke-toan-88-2015-goc.json`, `academy/competency_map.yaml`. Sổ tự giải thích NHỚ/CÓ TRANG ở dòng 9 và lịch sử tăng lên 56 dòng ở dòng 116. Con số 44 trong ADR-0027 QĐ-E1 là số của bản gốc khi ADR được gộp, không phải số hiện tại.

Cách đếm tránh ba nhầm lẫn:

- `How to Make Money in Stocks` và `How to Make Money in Stocks Getting Started` là hai tên riêng trong sổ; một dòng BH-19 chứa ba tên sách. `Market Wizards` và `Unknown Market Wizards` cũng được đếm riêng.
- Thư cổ đông Buffett là một tập nguồn chưa nêu bản cụ thể; sách về Templeton chưa nêu tên; Ichimoku là tên phương pháp trong dòng BH-53. Không tự biến chúng thành một cuốn sách đã đọc. Newton là người trong ca South Sea, không được gọi là tác giả một sách đầu tư trong sổ.
- BH-46 ghi `Facts and Fallacies of Economics`. Kiểm toán giữ nguyên nhãn này và chưa xác minh tên ấn bản với nguồn gốc. Việc máy nhận diện một nhãn không chứng minh nhãn đúng thư mục học.

Manifest ghim PDF của Luật Các tổ chức tín dụng nhưng hàng đợi vẫn ghi QUEUED. Đây là sự khác nhau giữa có tệp và hoàn tất đọc/đối chiếu, không được tự nâng thành SOURCED. Công cụ kiểm SHA-256 của cả ba PDF gốc và báo sự khác nhau này. Nó không thay người đọc kiểm lại nghĩa của toàn bộ văn bản.

## 2. Dự án đã “học” đến đâu?

| Lớp năng lực | Đã có gì tại mốc nguồn | Chưa chứng minh được gì |
|---|---|---|
| Kiến thức nền | Mô hình dùng hiểu biết sẵn có để viết 56 dòng, tự gắn NHỚ | Kiểm toán này không đo toàn bộ kiến thức trong trọng số mô hình |
| Gán nguồn | Tên tác giả/nhà đầu tư, tên sách hoặc ca, mã BH ổn định | Chưa đối chiếu tác giả, ấn bản, trang và ý nguyên tác cho 56 dòng |
| Đọc nguồn | Hai văn bản luật có tệp; một ghi chú Luật Kế toán DRAFT | Không có tài sản sách hoặc ghi chú sách để xác nhận đã đọc những sách được nhắc |
| Câu hỏi nghiên cứu | 34 câu hỏi A–G, nhiều câu trùng điểm soi đã có | Chưa đo câu hỏi BH bổ sung gì so với quy trình đang dùng |
| Áp dụng có điều kiện | Cột “Ngược với” ghi một số xung đột trường phái | Chưa có hồ sơ máy chuẩn hóa thị trường, ngành, kỳ hạn, ngoại lệ, dữ kiện ca và cách xử lý xung đột cho mỗi BH |
| Kiểm thực nghiệm | Quy định thăng cấp tri thức và học viện tồn tại bằng văn bản | Chưa có chuỗi BH → luật thực thi → ca kiểm → quyết định đăng ký trước → kết quả đủ để chứng minh hiệu quả đầu tư |

ADR-0027 QĐ-E1/QĐ-E2 và mục “Điểm yếu đã biết” nói rõ toàn bộ là trí nhớ, có thể lệch ý hoặc gán nhầm, chưa ai đối chiếu sách. A–G chỉ là tài liệu đọc trước cổng và còn cần ADR sau cổng; KL bị loại khỏi hồ sơ ngay cả sau cổng. Đây là trạng thái lịch sử phải báo đúng, không biến sự thận trọng có chủ ý của phạm vi cũ thành lỗi triển khai ngầm.

`library/notes/README.md:7` yêu cầu bản kiểm độc lập gắn hash để lên CITED và chưa hỗ trợ TESTED/PROVEN khi chưa có cơ chế học viện. `engine/knowledge_notes.py` đã có kiểm địa chỉ, trích dẫn, tệp và biên bản; nên không nói dự án hoàn toàn thiếu kiểm nguồn. `knowledge/PROMOTION_RULES.md` cũng quy định evidence_refs và valid_regimes. Tuy nhiên, tại mốc kiểm toán, kiểm tra tham chiếu BH trong `engine/`, `tools/`, `tests/`, `contracts/`, `knowledge/`, `academy/`, `fact/`, `memory/` không thấy liên kết BH thực thi. Sự tồn tại của bộ kiểm ghi chú luật không tự tạo bằng chứng cho kinh nghiệm sách.

Bản đồ học viện cũ không phải kết luận rằng mô hình nền chưa biết kế toán, ngành hay định giá. ADR-0024 QĐ-N6 vẫn ghi học viện và máy dò tín hiệu đang ngừng theo phạm vi đó. Hai trạng thái SYNTHESIZED là tin tức và định lượng của dự án, không phải hai cuốn sách đã học xong. Không có tác vụ huấn luyện trọng số nào được thực hiện bởi gói này.

## 3. Cách dùng kiến thức sẵn có mà không học lại tất cả

Giữ riêng ba câu hỏi:

1. **Ý này có đúng là ý của tác giả ở trang đó không?** Khi cần gán nguồn chính xác, kiểm tên sách, ấn bản, trang, trích ngắn và bản đối chiếu. Một mô hình nhớ tốt vẫn có thể nhớ sai tên hoặc câu chữ.
2. **Ý này có phù hợp với ca đang xét không?** Dùng kiến thức nền để đề xuất câu hỏi ngay; phải nêu điều kiện, ngoại lệ, phản ví dụ và dữ kiện nào sẽ trả lời câu hỏi. Không đợi đọc lại toàn bộ kinh điển mới được suy nghĩ.
3. **Áp dụng ý này có cải thiện quyết định sau chi phí không?** Câu hỏi này cần dữ liệu và kết quả ngoài mẫu hoặc theo thời gian thực. Nổi tiếng, đúng trang, có code, hay qua unit test đều chưa trả lời được nó.

Do đó, một ý có thể đồng thời là “nguồn nhớ, chưa xác minh”, “có ích để hỏi” và “hiệu quả đầu tư chưa đo”. Không ép ba trạng thái này thành một bậc “đã học”.

## 4. Hợp đồng áp dụng đã được xây dựng

`decision_support/experience.py` thêm các bản ghi có kiểu dữ liệu: `SourceAttribution`, `AttributionVerification`, `ApplicabilityContext`, `ExperienceRule`, `ExperienceApplication`, `ExceptionCheck`, `ConflictResolution`. Hàm `evaluate_application` thuần túy, không có thao tác ghi hay giao dịch.

Một luật phải khai báo:

- Mã phiên bản, mã BH liên quan, câu hỏi nghiên cứu và cấp nguồn; MODEL_PRIOR không mượn tên tác giả, NHỚ không mang hồ sơ xác nhận trang.
- Thị trường, ngành, loại doanh nghiệp, trường phái và khoảng kỳ hạn được hỗ trợ. Không chấp nhận ký hiệu `*`/`all`/`any` thay cho phạm vi cụ thể.
- Điều kiện áp dụng bằng lời, ngoại lệ có mã riêng, phản ví dụ và phép kiểm quan sát được.
- Mã dữ kiện bắt buộc; các mã BH xung đột và ghi chú tìm xung đột, kể cả khi chưa biết mã nào đối lập.

Một lần áp dụng phải mang ngữ cảnh và ngày, các mã dữ kiện của ca, kết quả kiểm từng ngoại lệ, cùng lời giải thích và dữ kiện cho từng xung đột đã khai báo. Thiếu hoặc chưa biết không được coi là ngoại lệ sai. Hai trường phái trái nhau không được giải bằng cách lấy đa số hoặc trung bình lời khuyên.

| Kết quả kiểm | Ý nghĩa |
|---|---|
| INVALID_RECORD | Thiếu/hỏng cấu trúc, nguồn hay tham chiếu, hoặc yêu cầu nâng thành sự thật/lệnh/lợi nhuận đã chứng minh |
| UNSUPPORTED_CONTEXT | Ngoài thị trường, ngành, loại doanh nghiệp, trường phái hoặc kỳ hạn khai báo |
| INSUFFICIENT_EVIDENCE | Thiếu dữ kiện hoặc chưa kiểm đủ ngoại lệ |
| EXCLUDED | Có ngoại lệ đúng trong ca |
| CONFLICT_UNRESOLVED | Có BH đối lập chưa được xử lý bằng lý do và dữ kiện ca |
| APPLICABLE_FOR_RESEARCH | Đủ kiểm cấu trúc để đặt câu hỏi; chưa xác nhận câu trả lời hoặc lợi nhuận |

Ngay cả CÓ TRANG cũng chỉ cho `PAGE_REVIEW_ATTESTED`: bản ghi tên tác giả/tựa sách phải khớp, có ấn bản, số trang, trích ngắn, hash và hai nhà cung cấp khác nhau. Kiểm cấu trúc bản ghi không chứng minh người đó thật sự đọc đúng trang; việc đối chiếu nguyên tác vẫn cần quy trình kiểm nguồn. Mọi kết quả đều giữ `profitability_status=UNTESTED`, `financial_fact_verified=false`, `execution_authorized=false`.

Ví dụ trong test dùng BH-14 để hỏi chênh lệch lợi nhuận và dòng tiền ở một doanh nghiệp sản xuất với các kỳ hợp nhất tương thích. Thiếu thuyết minh thay đổi phạm vi thì chưa đủ bằng chứng; ngân hàng hoặc kỳ hạn giao dịch một ngày thì ngoài phạm vi. Đây là fixture kiểm hành vi của bộ kiểm, không phải số liệu doanh nghiệp thật, lời kết tội gian lận, chỉ báo bán, hoặc thuật toán lợi nhuận đã kiểm chứng.

`tools/experience_audit.py` kiểm toàn vẹn bảng và mã BH, đếm theo 43 chuỗi nguồn đã xem tại mốc nguồn, phân tách tên sách dài/ngắn, phát hiện JSON/YAML trùng khóa và nguồn ghim sai hash. Nhãn nguồn mới hoặc đổi phải được xem lại; thay NHỚ thành CÓ TRANG trong Markdown mà không có hồ sơ locator không được tính là tiến bộ. Công cụ hiện chưa có luồng tiếp nhận hồ sơ locator sách mới; cần bổ sung luồng đó có kiểm thử khi thật sự có trang nguồn.

22 test kiểm các rủi ro thực: gán nhầm tác giả/tựa sách, thiếu trang/ấn bản/hash, tự kiểm cùng hãng, đổi nhãn giả, bảng bị cắt hoặc trùng mã, nguồn đổi sau ghim, dữ kiện thiếu, ngoại lệ đúng/chưa biết, ngữ cảnh không hỗ trợ, xung đột chưa giải và việc biến kiểm nguồn thành chứng minh lợi nhuận. Mọi đường đọc đều kiểm đường dẫn đã resolve nằm trong gốc kiểm toán trước khi mở tệp hoặc liệt kê thư mục; symlink tới tệp/thư mục bên ngoài bị từ chối, còn chính gốc có thể là symlink được chuẩn hóa. Các test này không phải phép thử alpha.

## 5. Chuỗi thời thế → ngành → doanh nghiệp → kỳ vọng

**Không phải xây từ số không.** ADR-0023 đã đặt biến thời thế cạnh mức phơi nhiễm doanh nghiệp, nối đến dòng doanh thu/giá vốn/chi phí tài chính/dòng tiền và điều kiện đổi trạng thái. ADR ghi thử tay HPG, đồng thời ghi rõ chưa có hậu kiểm. ADR-0024 QĐ-N2 có thiết kế gom phơi nhiễm nhiều mã. `library/value_chain/README.md` có mẫu tỷ trọng chi phí, độ trễ và phòng hộ; `library/vietnam/policy/README.md` có chuỗi chính sách đến ngành, doanh nghiệp và chỉ tiêu.

Khoảng trống cần giải quyết theo phạm vi xây dựng mới:

| Mắt xích | Đã có | Phần phải bổ sung và đo |
|---|---|---|
| Sự kiện/biến vĩ mô | Trạng thái nguồn ghim và điều kiện đổi | Kịch bản có thời điểm thông tin, không dùng dữ liệu tương lai |
| Ngành | Mẫu chuỗi đầu vào/đầu ra và chính sách | Cơ chế truyền dẫn có điều kiện, hai chiều chi phí/doanh thu, độ trễ |
| Doanh nghiệp | Quy mô phơi nhiễm từ tệp doanh nghiệp | Độ nhạy với bằng chứng, khoảng bất định, tỷ lệ phòng hộ/chuyển giá; không lấy quy mô làm độ nhạy |
| Dòng tài chính | Liên kết giả thuyết tới khoản mục | Tính nhất quán kỳ/phạm vi/đơn vị và tránh cộng hai lần một cú sốc |
| Giá trị/kỳ vọng | INFORMATION_MAP có ô kỳ vọng hàm ý trong giá còn trống | Định giá có giả định, kỳ vọng thị trường có nguồn hoặc phép suy ngược rõ giới hạn |
| Quyết định/kết quả | Phạm vi cũ chủ ý tách khỏi hành động | Luật quyết định, rủi ro, chi phí và bản ghi trước kết quả, theo thiết kế mới |

Bản trước của `library/INFORMATION_MAP.md:23` đã đồng nhất “điều AI thông thường đang nghĩ” với “điều đã vào giá”; lỗi thiết kế này đã được sửa trong PR ADR-0030. Đây chưa phải một phép đo kỳ vọng thị trường. Nhóm AI đối chứng đo chất lượng quy trình so với AI độc lập; kỳ vọng đã phản ánh trong giá phải có quan sát thị trường phù hợp hoặc mô hình định giá suy ngược có giả định và bất định. Không có nguồn thì trạng thái là CHƯA BIẾT. BH-24 ở dòng 71 cũng tự giới hạn câu hỏi vào độ sâu đọc tài liệu, nên chưa lấp mắt xích này.

Thiết kế cạnh truyền dẫn nên ghi: mã cú sốc, mã dữ kiện nguồn, ngày thông tin có thể biết, ngành/doanh nghiệp, khoản mục chịu tác động, dấu tác động có điều kiện, độ nhạy và nguồn của nó, độ trễ, phòng hộ, chuyển giá, tác động ngược và phạm vi chưa đo. Ví dụ thiết kế: lãi suất tăng chỉ đi tới chi phí lãi qua phần nợ có thể tái định giá trong kỳ; tác động cầu và doanh thu là kênh khác. Không gán mặc định “lãi suất tăng thì mọi doanh nghiệp đều xấu” hay “xuất khẩu thì luôn hưởng lợi khi tỷ giá tăng”. Đây là yêu cầu mô hình hóa, không phải kết quả đầu tư được báo cáo.

## 6. Thứ tự chuyển kinh nghiệm thành năng lực có thể kiểm

1. Dùng kiến thức nền để chọn ít câu hỏi có giá trị cho ca cụ thể; BH-14/BH-15 là ứng viên chẩn đoán kế toán, BH-25 là yêu cầu tỷ lệ nền, BH-23 là phản biện giả thuyết. Đây là ứng viên, chưa tự gán là luật sinh lợi.
2. Khai báo điều kiện và ngoại lệ trước khi nhìn kết quả. Nếu cần nói “tác giả X viết”, đối chiếu đúng trang cho ý đó; không yêu cầu đọc lại mọi sách trước khi làm nghiên cứu.
3. Gắn câu hỏi với dữ kiện gốc, phép tính tái lập, ca phản ví dụ và trường phái/kỳ hạn rõ. Một khoảng cách dòng tiền không tự sinh BUY/SELL; nó thay đổi giả thuyết và độ bất định sau khi giải thích.
4. Nối tác động doanh nghiệp với định giá và kỳ vọng thị trường, sau đó mới tới ràng buộc rủi ro và luật hành động của tầng quyết định. Không ghép bất kỳ đoạn kinh nghiệm nào trực tiếp thành quyền thực thi.
5. Khóa quyết định và bộ so sánh trước kết quả; theo dõi cả trường hợp không biết, không áp dụng và thất bại. Đo quy trình có kinh nghiệm so với cùng quy trình bỏ thành phần đó, trên cùng tập thông tin và chi phí. Kết quả nguồn được kiểm và kết quả đầu tư phải báo thành hai trục riêng.

Thành quả của gói này là kiểm toán tái lập được và một hợp đồng chặn sử dụng sai kinh nghiệm. Nó chưa chứng minh dự án đầu tư giỏi hơn một mô hình AI độc lập hoặc tạo lợi nhuận vượt chuẩn.
