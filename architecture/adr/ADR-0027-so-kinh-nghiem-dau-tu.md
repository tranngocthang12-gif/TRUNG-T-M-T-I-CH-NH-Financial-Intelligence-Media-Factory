# ADR-0027: Sổ kinh nghiệm đầu tư — kinh nghiệm có sẵn trong kiến trúc, dùng làm câu hỏi, không làm bằng chứng

- Ngày: 2026-11-29
- Trạng thái: ACCEPTED 29/11/2026 theo lệnh Owner, hiệu lực khi Owner gộp PR này. PR này có một câu thêm vào L-04 của `governance/LAWS.md`; câu đó là luật Owner đổi, hiệu lực khi Owner gộp.
- Người đề xuất: Claude Project TTC (Anthropic), ghế kiến trúc sư trưởng. Chép vào kho: phiên Claude Code (Anthropic).
- Phản biện: Owner ra lệnh «làm ngay», nên bản nháp không qua vòng phản biện riêng. Người chấm PR theo L-09, khác hãng Anthropic, chấm cả nội dung của ADR, sổ kinh nghiệm và câu thêm vào L-04; ghi trong thân PR. Vòng chấm 1 (Grok, xAI, PR #143, HEAD `466e8e1`): CHƯA GỘP ĐƯỢC, bốn lỗi chặn (ADR chưa sửa ADR-0026 QĐ-B1 điểm 1; dòng nhóm A tới G nói về giá; BH-19 lệch ý CAN SLIM; nhóm KL viết như lời khuyên hay chỉ một phía). Bản sửa 1 sửa cả bốn và nhận phần lớn góp ý không chặn.
- Owner duyệt: lệnh trong chat Project ngày 29/11/2026, 17:47 giờ Việt Nam, «mở luật cho kiến trúc có sãn kinh nghiệm đầu tư tài chính chứng khoán. bạn làm ngay»; xác nhận bằng việc gộp PR này.

## Bối cảnh

- Ngày 23/11/2026 Owner muốn dự án học kinh nghiệm từ sách đầu tư và gửi ảnh danh mục sách. Bản nháp kiến trúc v4 (tài liệu Project `claude/TTC_KIEN_TRUC_V4_NHAP_20261123.md`) có bảng tóm ý cốt lõi theo hiểu biết của ghế kiến trúc sư về nguyên tác, ghi rõ chưa đọc bản tiếng Việt và chưa có số trang. Bảng đó chưa vào kho.
- Tại `main` `113ee7c` ngày 29/11/2026: thư viện có hai văn bản luật và một ca mẫu «phím hàng»; `library/reading_queue.yaml` chỉ có luật, chuẩn mực và quy chế; Project không có tệp sách nào.
- L-01 cho ý không có địa chỉ tối đa hạng OBSERVATION. L-04 cho sách có bản quyền chỉ lưu địa chỉ và trích không quá 15 từ, và chưa nói gì về bài học viết lại bằng lời của dự án. Quy trình hồ sơ mã chỉ nhận căn cứ từ tệp gốc đã ghim. Vì vậy kinh nghiệm của sách chưa có chỗ chính thức trong kiến trúc.
- ADR-0026 QĐ-B1 điểm 1 cấm gộp ADR thêm năng lực mới cho hồ sơ mã trước ngày cổng mở, và số đo «Cổng bằng chứng» của ADR-0026 đòi số ADR năng lực gộp trước ngày đó bằng 0. ADR này thêm một năng lực cho hồ sơ mã, nên là một ngoại lệ với điều cấm đó. Điều kiện hoàn tác 1 của ADR-0026 cho Owner sửa điều kiện của cổng bằng một ADR; ADR này đi đường đó, theo lệnh Owner (QĐ-E6 điểm 2).

## Quyết định

### QĐ-E1 — Sổ kinh nghiệm

1. Tệp `library/kinh_nghiem/SO_KINH_NGHIEM.md`. Mỗi dòng có: mã BH-n; nguồn (tác giả, tên sách hay tên vụ việc); bài học viết lại bằng lời của dự án, tối đa hai câu; câu hỏi soi, trả lời được bằng tệp gốc đã ghim; mục hồ sơ áp dụng; chỗ trường phái khác nói ngược; cấp nguồn.
2. Hai cấp nguồn:
   - NHỚ: ghế soạn viết từ hiểu biết của mình về nguyên tác; chưa mở sách, chưa có trang. Theo L-01, tối đa hạng OBSERVATION; không phải tri thức đã kiểm.
   - CÓ TRANG: đã có người mở sách (bản in hay bản điện tử hợp pháp), ghi tên bản, năm in, trang và trích không quá 15 từ (L-04); một ghế khác hãng với ghế ghi dòng đã đối chiếu ý với trang. Ảnh trang, nếu có, để ở Project, không vào kho.
3. Bản hiện hành có 44 dòng, toàn bộ NHỚ: nhóm A tới G (29 dòng) cho hồ sơ; nhóm KL (15 dòng) cho bản quy tắc riêng của Owner.
4. Mã BH không đổi và không dùng lại. Dòng bỏ thì ghi BỎ kèm lý do, không xóa.

### QĐ-E2 — Kinh nghiệm là câu hỏi, không là bằng chứng

1. Ở B5, trước khi viết Mục 1 tới Mục 7, Mục 9, Mục 11 và Mục 12, ghế phân tích đọc các dòng của nhóm A tới G ghi mục đó, và trả lời từng câu hỏi soi bằng tệp gốc đã ghim, theo bốn nhãn như mọi câu của hồ sơ.
2. Không câu nào của hồ sơ lấy sách hay dòng của sổ làm căn cứ cho một câu ĐÃ KIỂM, một SUY LUẬN về doanh nghiệp, một ngưỡng hay một giả thuyết. «Sách nói vậy» không là bằng chứng về doanh nghiệp. Ngưỡng gợi từ sách vẫn viết dưới nhãn GIẢ ĐỊNH như mọi ngưỡng.
3. Hồ sơ không ghi mã BH, tên sách, tên tác giả hay tên vụ việc lấy từ sổ, để câu của hồ sơ chỉ đứng trên tệp gốc, không đứng trên danh tiếng của người viết sách. Ca tương tự ở Mục 12 vẫn theo `library/casebook/` và cần nguồn riêng của vụ việc. Chỗ nối giữa sổ và hồ sơ là phiếu kinh nghiệm (QĐ-E3).
4. Câu hỏi soi không trả lời được bằng tệp đã ghim mà trọng yếu với hồ sơ: ghi vào danh sách CHƯA BIẾT. Không trả lời bằng trí nhớ hay tìm kiếm trên mạng thay cho tệp gốc.
5. Dòng của nhóm A tới G không nói về giá cổ phiếu, định giá, điểm mua bán hay xu hướng giá. Bài học loại đó nằm ở nhóm KL và không dùng trong hồ sơ, vì Mục 8 đang khóa (L-02, ADR-0019 QĐ-P13) và Mục 10 chỉ mô tả.
6. Sổ không thay, không sửa mười lăm điểm soi, khung mười hai mục hay bước nào của B1 tới B8. Dòng trùng việc đã có thì ghi «trùng điểm soi n» hay tên bước.

### QĐ-E3 — Phiếu kinh nghiệm

1. Mỗi hồ sơ giao sau ngày gộp có một phiếu kinh nghiệm ở Project, lập ở B5. Với từng dòng của nhóm A tới G: ĐÃ DÙNG (mục nào; câu trả lời mang nhãn gì) hoặc KHÔNG ÁP DỤNG (một câu lý do).
2. Phiếu giao Owner cùng hồ sơ ở B8 bước 3. Khi niêm phong hồ sơ (ADR-0021 QĐ-K5), sha256 của phiếu ghi cạnh sha256 của hồ sơ.
3. Phiếu không phải số đo. ADR này không thêm phép so, số đếm hay số đo nào.

### QĐ-E4 — Nhóm KL: kỷ luật của Owner

1. Nhóm KL gồm bài học về cỡ vị thế, mức lỗ, đòn bẩy, chi phí, lúc mua bán và cách cư xử khi giá biến động. Đây là việc riêng của Owner (ADR-0019 QĐ-P8).
2. Hồ sơ, phiếu kinh nghiệm và bản phản biện không dùng nhóm KL. Ghế phân tích không gợi ý dòng KL nào cho Owner và không hỏi Owner chọn dòng nào.
3. Dòng KL không có con số. Mỗi dòng thuật lại chủ trương của tác giả, hay bài học thường được rút ra từ vụ việc, và ghi rõ của ai; không viết như chủ trương của dự án. Cột «Ngược với» ghi chủ trương trái chiều của trường phái khác; «—» nghĩa là ghế soạn không biết trường phái nào nói ngược. Dự án không chọn trường phái, tỷ trọng hay mức lỗ thay Owner. Mẫu kỷ luật ở `templates/ky_luat/` không đổi.

### QĐ-E5 — Thêm, sửa, nâng cấp nguồn

1. Thêm hay sửa dòng: PR chữ chỉ sửa sổ, qua chấm L-09, người chấm khác hãng với ghế soạn dòng đó. Giữ đúng QĐ-E1 tới QĐ-E4 thì không cần ADR mới.
2. Nâng NHỚ lên CÓ TRANG theo QĐ-E1 điểm 2. Ý trên trang khác dòng NHỚ thì sửa dòng theo trang và ghi ở mục «Lịch sử» của sổ.
3. Không chép mục lục, cấu trúc chương, ví dụ dài hay bảng số của sách. Không tóm tắt sách theo chương. Chỉ ghi ý dùng được cho một câu hỏi soi hay cho bản quy tắc riêng của Owner.
4. Sách mới: Owner nêu tên hay gửi ảnh bìa. Ghế soạn chỉ viết dòng NHỚ khi biết nội dung nguyên tác; không biết thì không viết.

### QĐ-E6 — Luật và cổng bằng chứng

1. L-04 thêm câu sau, theo lệnh Owner ngày 29/11/2026: «Bài học từ sách viết lại bằng lời của dự án, không trích nguyên văn, có tên tác giả và tên sách, được lưu ở `library/kinh_nghiem/` theo ADR-0027; trích nguyên văn vẫn theo giới hạn ≤ 15 từ kèm địa chỉ.» Đầu `governance/LAWS.md` ghi một dòng về lần sửa này. Nội dung L-01 tới L-03 và L-05 tới L-10 không đổi; tên mười luật không đổi.
2. ADR này sửa ADR-0026 QĐ-B1 điểm 1 bằng một ngoại lệ có tên, theo điều kiện hoàn tác 1 của ADR-0026 và lệnh Owner ngày 29/11/2026:
   - ADR-0027 là ADR năng lực duy nhất được gộp trước ngày cổng mở. Điều cấm gộp ADR năng lực mới khác, điều cấm mở phép thử tay mới và điều cấm bắt đầu gói Pha 2 giữ nguyên.
   - Thêm việc NL-12 vào danh sách đóng của QĐ-B1 điểm 2: sổ kinh nghiệm, câu hỏi soi ở B5 và phiếu kinh nghiệm; căn cứ ADR-0027; đầu ra là sổ trong kho và phiếu ở Project; hạn theo hồ sơ.
   - Ở số đo «Cổng bằng chứng» của ADR-0026, kiến trúc sư ghi số ADR năng lực gộp trước ngày cổng mở là 1 (ADR-0027, lệnh Owner ngày 29/11/2026), không ghi 0. Điều «cả ba phải bằng 0» đọc là: bằng 0 ngoài ADR-0027.
   - Chữ của ADR-0026 không sửa; ADR-0026 đọc cùng ADR này. Phần còn lại của ADR-0026 không đổi.
3. Tập ba hồ sơ của cổng (FPT bản 2, HPG bản 2, GAS bản 1 sửa 1), năm điều mở cổng, sổ kết quả và phép so A với B không đổi. Ba hồ sơ đã niêm phong không sửa, không lập phiếu kinh nghiệm hồi tố; hậu kiểm của chúng không dùng sổ.
4. ADR-0019 QĐ-P4 và B5 của quy trình giới hạn sách có bản quyền ở địa chỉ trang và trích không quá 15 từ cho nền dữ kiện và cho hồ sơ. Câu thêm vào L-04 là luật cho cả kho và chỉ cho phép lưu bài học viết lại bằng lời của dự án ở `library/kinh_nghiem/`. Sổ kinh nghiệm không thuộc nền dữ kiện (QĐ-E2) và hồ sơ không ghi tên sách, nên hai giới hạn đó giữ nguyên chữ và không trái ADR này.

## Hệ quả

- Kinh nghiệm của sách có chỗ chính thức trong kho, có mã, có cấp nguồn, và được đưa vào mỗi hồ sơ mới dưới dạng câu hỏi soi.
- Ghế phân tích có thêm khoảng 29 câu hỏi để trả lời hay ghi KHÔNG ÁP DỤNG ở mỗi hồ sơ.
- Owner có một danh sách bài học kỷ luật, cả hai phía, để tự viết bản quy tắc riêng.

Điểm yếu đã biết:

- Toàn bộ bản đầu là NHỚ: trí nhớ của một mô hình về sách có thể sai, lệch ý hay gán nhầm tác giả. Chưa ai đối chiếu với sách.
- Tên của bậc thầy làm một câu hỏi có vẻ chắc hơn. Lớp chặn là QĐ-E2 điểm 3: hồ sơ không ghi tên.
- Sách phần lớn viết từ thị trường Mỹ và thời kỳ khác; nhiều câu hỏi có thể không hợp doanh nghiệp Việt Nam. Khi đó ghi KHÔNG ÁP DỤNG.
- Tín hiệu đã công bố rộng thường yếu đi; sổ không hứa lợi nhuận.
- ADR-0026 đóng cổng vì dự án «thiếu bằng chứng, không thiếu ý tưởng». ADR này là ngoại lệ với điều cấm của QĐ-B1 điểm 1: thêm việc trước khi cổng mở, và số ADR năng lực gộp trước ngày cổng mở không còn bằng 0. Phần bù: không thêm số đo, không sửa máy, không đổi hồ sơ đã giao, không mở ngoại lệ cho ADR nào khác.
- Trước khi cổng mở, không đo được sổ có giúp hồ sơ đúng hơn không.

## Không đổi

- L-01 tới L-03, L-05 tới L-10; phần đã có của L-04.
- `tools/`, `tests/`, `ledger/`, `paper/`, `research/`, `engine/`, `data/`, `templates/`.
- Chữ của ADR-0001 tới ADR-0026 và §0–§10 của `architecture/ARCHITECTURE.md`. Quyết định của ADR-0026 ngoài QĐ-B1 điểm 1, điểm 2 (thêm NL-12) và cách ghi số đo «Cổng bằng chứng» (QĐ-E6 điểm 2).
- Khung hồ sơ, mười lăm điểm soi, bốn nhãn, phiếu máy. Ở `docs/QUY_TRINH_HO_SO_MA.md` chỉ đổi: mục 1 (chỗ để sổ và phiếu), B5 (một gạch đầu dòng), B8 bước 3 và bước 4 (giao và niêm phong phiếu), mục 6 (thêm NL-12).

## Điều kiện hoàn tác

1. Bất kỳ lúc nào: một câu của hồ sơ lấy sách hay dòng của sổ làm căn cứ, hay ghi tên sách, tên tác giả, mã BH hay tên vụ việc lấy từ sổ; một dòng của sổ nêu lời hành động với một mã, khoảng giá trị, hay một con số cho bản quy tắc của Owner; một dòng của nhóm A tới G nói về giá cổ phiếu, định giá, điểm mua bán hay xu hướng giá; hoặc một dòng KL viết như chủ trương của dự án: dừng phần đó, báo Owner ngay, sửa bằng PR chữ.
2. Ghế chấm L-09 hay ghế phản biện chỉ ra một dòng có chuỗi từ 15 từ trở lên trùng hay dịch sát một câu của sách, hoặc một nhóm dòng đi theo đúng thứ tự mục của một chương: sửa hay bỏ dòng đó bằng PR chữ trước hồ sơ kế tiếp.
3. Sau hồ sơ thứ ba có phiếu kinh nghiệm: ghế phân tích hỏi Owner sổ có được dùng không, và ghi ở Project CÓ DÙNG, KHÔNG DÙNG hay CHƯA PHẢN HỒI. KHÔNG DÙNG: bỏ bước ở B5 và phiếu bằng PR chữ; sổ giữ làm tra cứu. CHƯA PHẢN HỒI: hỏi lại ở lần giao kế tiếp; không suy thành không dùng.
4. Ba hồ sơ liền mà ở mỗi hồ sơ, hơn nửa số dòng của nhóm A tới G ghi KHÔNG ÁP DỤNG: kiến trúc sư báo Owner trong 7 ngày, kèm danh sách dòng; Owner chọn rút gọn sổ hay giữ.
5. Sau khi cổng bằng chứng mở: muốn đo sổ (ví dụ phán quyết theo từng dòng ở hậu kiểm) thì đi đường của ADR-0026 QĐ-B1 điểm 4 tới 6.
6. Hoàn tác: một PR đảo các thay đổi chữ của PR này, kể cả câu thêm vào L-04; Owner gộp. Phiếu kinh nghiệm đã ghi ở Project giữ nguyên.

## Ảnh hưởng tới ARCHITECTURE.md

- Dòng trạng thái đầu tệp: thêm ADR-0027.
- Thêm một đoạn ngắn sau đoạn «Từ ADR-0026», trỏ tới ADR này.
- Chữ của §0–§10 giữ nguyên.
