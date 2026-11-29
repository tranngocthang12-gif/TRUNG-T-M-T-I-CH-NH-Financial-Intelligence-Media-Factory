# ADR-0027: Sổ kinh nghiệm đầu tư — kinh nghiệm có sẵn trong kho, là câu hỏi không là bằng chứng, chưa dùng trong hồ sơ tới khi cổng bằng chứng mở

- Ngày: 2026-11-29
- Trạng thái: ACCEPTED 29/11/2026 theo lệnh Owner, hiệu lực khi Owner gộp PR này. PR này có một câu thêm vào L-04 của `governance/LAWS.md`; câu đó là luật Owner đổi, hiệu lực khi Owner gộp.
- Người đề xuất: Claude Project TTC (Anthropic), ghế kiến trúc sư trưởng. Chép vào kho: phiên Claude Code (Anthropic).
- Phản biện: Owner ra lệnh «làm ngay», nên bản nháp không qua vòng phản biện riêng. Người chấm PR theo L-09, khác hãng Anthropic, chấm cả nội dung của ADR, sổ kinh nghiệm và câu thêm vào L-04; ghi trong thân PR.
  - Vòng chấm 1 (Grok, xAI, PR #143, HEAD `466e8e1`): CHƯA GỘP ĐƯỢC, bốn lỗi chặn (ADR chưa sửa ADR-0026 QĐ-B1 điểm 1; dòng nhóm A tới G nói về giá; BH-19 lệch ý CAN SLIM; nhóm KL viết như lời khuyên hay chỉ một phía). Bản sửa 1 sửa cả bốn.
  - Vòng chấm 2 (Grok, xAI, HEAD `f689f44`): CHƯA GỘP ĐƯỢC, một lỗi chặn. Bản sửa 1 lấy điều kiện hoàn tác 1 của ADR-0026 làm căn cứ để «sửa điều kiện» của cổng, nhưng theo chữ, Owner chỉ gỡ cổng được bất kỳ lúc nào, còn sửa điều kiện chỉ có khi tới hết 30/04/2027 mà cổng chưa mở. Bản sửa 2 bỏ phần đưa sổ vào hồ sơ: ADR này không thêm năng lực cho hồ sơ mã hay cho việc đo, nên không cần ngoại lệ với cổng. Vòng chấm 3 là vòng cuối.
- Owner duyệt: lệnh trong chat Project ngày 29/11/2026, 17:47 giờ Việt Nam, «mở luật cho kiến trúc có sãn kinh nghiệm đầu tư tài chính chứng khoán. bạn làm ngay»; xác nhận bằng việc gộp PR này.

## Bối cảnh

- Ngày 23/11/2026 Owner muốn dự án học kinh nghiệm từ sách đầu tư và gửi ảnh danh mục sách. Bản nháp kiến trúc v4 (tài liệu Project `claude/TTC_KIEN_TRUC_V4_NHAP_20261123.md`) có bảng tóm ý cốt lõi theo hiểu biết của ghế kiến trúc sư về nguyên tác, ghi rõ chưa đọc bản tiếng Việt và chưa có số trang. Bảng đó chưa vào kho.
- Tại `main` `113ee7c` ngày 29/11/2026: thư viện có hai văn bản luật và một ca mẫu «phím hàng»; `library/reading_queue.yaml` chỉ có luật, chuẩn mực và quy chế; Project không có tệp sách nào.
- L-01 cho ý không có địa chỉ tối đa hạng OBSERVATION. L-04 cho sách có bản quyền chỉ lưu địa chỉ và trích không quá 15 từ, và chưa nói gì về bài học viết lại bằng lời của dự án. Vì vậy kinh nghiệm của sách chưa có chỗ chính thức trong kho.
- ADR-0026 QĐ-B1: điểm 1 cấm gộp ADR thêm năng lực mới cho hồ sơ mã hay cho việc đo trước ngày cổng mở; điểm 2 cho việc ngoài danh sách đóng đi bằng một ADR mới do Owner gộp; điểm 4 đặt đường cho một năng lực mới sau khi cổng mở. Hai vòng chấm L-09 của PR này cho thấy đưa sổ vào hồ sơ ngay là trái điểm 1. Vì vậy ADR này chỉ lưu sổ và mở luật; việc đưa sổ vào hồ sơ chờ cổng mở.

## Quyết định

### QĐ-E1 — Sổ kinh nghiệm

1. Tệp `library/kinh_nghiem/SO_KINH_NGHIEM.md`. Mỗi dòng có: mã BH-n; nguồn (tác giả, tên sách hay tên vụ việc); bài học viết lại bằng lời của dự án, tối đa hai câu; với nhóm A tới G, một câu hỏi soi viết để trả lời bằng tệp gốc đã ghim, và mục hồ sơ mà câu hỏi nhắm tới; chỗ trường phái khác nói ngược; cấp nguồn.
2. Hai cấp nguồn:
   - NHỚ: ghế soạn viết từ hiểu biết của mình về nguyên tác; chưa mở sách, chưa có trang. Theo L-01, tối đa hạng OBSERVATION; không phải tri thức đã kiểm.
   - CÓ TRANG: đã có người mở sách (bản in hay bản điện tử hợp pháp), ghi tên bản, năm in, trang và trích không quá 15 từ (L-04); một ghế khác hãng với ghế ghi dòng đã đối chiếu ý với trang. Ảnh trang, nếu có, để ở Project, không vào kho.
3. Bản hiện hành có 44 dòng, toàn bộ NHỚ: nhóm A tới G (29 dòng) là câu hỏi về doanh nghiệp; nhóm KL (15 dòng) là bài học kỷ luật để Owner đọc khi tự viết bản quy tắc riêng.
4. Mã BH không đổi và không dùng lại. Dòng bỏ thì ghi BỎ kèm lý do, không xóa.

### QĐ-E2 — Sổ là tài liệu đọc; chưa dùng trong hồ sơ hay việc đo

1. Tới ngày cổng bằng chứng mở (ADR-0026 QĐ-B1 điểm 3), sổ không được dùng trong hồ sơ mã, phiếu máy, bản phản biện, lệnh mẫu, sổ kết quả, vòng dự báo hay số đo nào. `docs/QUY_TRINH_HO_SO_MA.md` không đổi.
2. Owner đọc sổ bất kỳ lúc nào, nhất là nhóm KL khi tự viết bản quy tắc riêng (ADR-0019 QĐ-P8). Ghế phân tích không gợi ý dòng KL nào cho Owner.
3. Đưa sổ vào hồ sơ, ví dụ câu hỏi soi ở B5, là một năng lực mới. Sau khi cổng mở, năng lực đó chỉ được đề xuất theo ADR-0026 QĐ-B1 điểm 4: phép thử tay đạt theo phiếu thử (điểm 5), qua chín phép lọc (điểm 6), bằng một ADR mới, và cần lệnh Owner. ADR này không mở phép thử tay nào.
4. Nhóm KL không dùng trong hồ sơ hay bản phản biện, kể cả sau khi cổng mở, vì nói về hành động của nhà đầu tư; Mục 8 đang khóa (L-02, ADR-0019 QĐ-P13) và Mục 10 chỉ mô tả.

### QĐ-E3 — Cách viết dòng của sổ

1. Kinh nghiệm là câu hỏi, không là bằng chứng. Không tài liệu nào của dự án lấy sách hay dòng của sổ làm căn cứ cho một câu về doanh nghiệp. Câu hỏi soi của nhóm A tới G viết để được trả lời bằng tệp gốc đã ghim.
2. Dòng của nhóm A tới G không nói về giá cổ phiếu, định giá, điểm mua bán hay xu hướng giá. Bài học loại đó thuộc nhóm KL.
3. Dòng KL không có con số. Mỗi dòng thuật lại chủ trương của tác giả, hay bài học thường được rút ra từ vụ việc, và ghi rõ của ai; không viết như chủ trương của dự án hay lời khuyên. Cột «Ngược với» ghi chủ trương trái chiều của trường phái khác; «—» nghĩa là ghế soạn không biết trường phái nào nói ngược. Dự án không chọn trường phái, tỷ trọng hay mức lỗ thay Owner. Mẫu kỷ luật ở `templates/ky_luat/` không đổi.
4. Dòng trùng một trong mười lăm điểm soi hay một bước đã có của quy trình thì ghi «trùng điểm soi n» hay tên bước. Sổ không thay, không sửa điểm soi, khung mười hai mục hay bước nào của B1 tới B8.

### QĐ-E4 — Thêm, sửa, nâng cấp nguồn

1. Thêm hay sửa dòng: PR chữ chỉ sửa sổ, qua chấm L-09, người chấm khác hãng với ghế soạn dòng đó. Giữ đúng QĐ-E1 tới QĐ-E3 thì không cần ADR mới.
2. Nâng NHỚ lên CÓ TRANG theo QĐ-E1 điểm 2. Ý trên trang khác dòng NHỚ thì sửa dòng theo trang và ghi ở mục «Lịch sử» của sổ.
3. Không chép mục lục, cấu trúc chương, ví dụ dài hay bảng số của sách. Không tóm tắt sách theo chương.
4. Sách mới: Owner nêu tên hay gửi ảnh bìa. Ghế soạn chỉ viết dòng NHỚ khi biết nội dung nguyên tác; không biết thì không viết.

### QĐ-E5 — Luật và cổng bằng chứng

1. L-04 thêm câu sau, theo lệnh Owner ngày 29/11/2026: «Bài học từ sách viết lại bằng lời của dự án, không trích nguyên văn, có tên tác giả và tên sách, được lưu ở `library/kinh_nghiem/` theo ADR-0027; trích nguyên văn vẫn theo giới hạn ≤ 15 từ kèm địa chỉ.» Đầu `governance/LAWS.md` ghi một dòng về lần sửa này. Nội dung L-01 tới L-03 và L-05 tới L-10 không đổi; tên mười luật không đổi.
2. ADR này không thêm năng lực cho hồ sơ mã hay cho việc đo (QĐ-E2), nên không trái ADR-0026 QĐ-B1 điểm 1. Số ADR năng lực gộp trước ngày cổng mở, ở số đo «Cổng bằng chứng» của ADR-0026, vẫn là 0.
3. Theo ADR-0026 QĐ-B1 điểm 2 («Việc không có trong danh sách thì chờ cổng mở, hoặc cần một ADR mới do Owner gộp»), ADR này thêm việc NL-12 vào danh sách đóng: lưu và bảo trì sổ kinh nghiệm theo QĐ-E4; căn cứ ADR-0027; đầu ra là sổ trong kho; không có hạn. Đây cũng là đường mà việc mới qua cổng bằng chứng theo ADR-0020 QĐ-H8, như ADR-0026 đã đổi cách áp.
4. Chữ và quyết định của ADR-0026 không đổi; danh sách đóng ở QĐ-B1 điểm 2 có thêm NL-12 theo đúng đường mà điểm đó cho phép. Tập ba hồ sơ của cổng, năm điều mở cổng, sổ kết quả và phép so A với B không đổi.
5. ADR-0019 QĐ-P4 và B5 của quy trình giới hạn sách có bản quyền ở địa chỉ trang và trích không quá 15 từ cho nền dữ kiện và cho hồ sơ. Câu thêm vào L-04 là luật cho cả kho và chỉ cho phép lưu bài học viết lại bằng lời của dự án ở `library/kinh_nghiem/`. Sổ không thuộc nền dữ kiện và không dùng trong hồ sơ (QĐ-E2), nên hai giới hạn đó giữ nguyên chữ và không trái ADR này.

## Hệ quả

- Kinh nghiệm của sách có chỗ chính thức trong kho, có mã, có cấp nguồn. Owner đọc được ngay, nhất là nhóm KL khi tự viết bản quy tắc riêng.
- Hồ sơ mã chưa dùng sổ. Việc đưa sổ vào hồ sơ chờ cổng mở và đi theo ADR-0026 QĐ-B1 điểm 4. Thiết kế câu hỏi soi ở B5 và phiếu kinh nghiệm trong bản PR vòng 1 và vòng 2 đã rút khỏi ADR này.

Điểm yếu đã biết:

- Toàn bộ bản hiện hành là NHỚ: trí nhớ của một mô hình về sách có thể sai, lệch ý hay gán nhầm tác giả. Chưa ai đối chiếu với sách.
- Sách phần lớn viết từ thị trường Mỹ và thời kỳ khác; nhiều câu hỏi có thể không hợp doanh nghiệp Việt Nam.
- Tín hiệu đã công bố rộng thường yếu đi; sổ không hứa lợi nhuận.
- Tới ngày cổng mở, sổ không giúp gì cho hồ sơ. Nếu tới hết 30/04/2027 cổng chưa mở, sổ vẫn chỉ là tài liệu đọc.
- Chưa đo được sổ có giúp hồ sơ đúng hơn không.

## Không đổi

- L-01 tới L-03, L-05 tới L-10; phần đã có của L-04.
- `docs/QUY_TRINH_HO_SO_MA.md`, `tools/`, `tests/`, `ledger/`, `paper/`, `research/`, `engine/`, `data/`, `templates/`.
- Chữ và quyết định của ADR-0001 tới ADR-0026; danh sách đóng của ADR-0026 QĐ-B1 điểm 2 chỉ thêm NL-12 theo đường của chính điểm đó (QĐ-E5 điểm 3). §0–§10 của `architecture/ARCHITECTURE.md`.

## Điều kiện hoàn tác

1. Bất kỳ lúc nào, mỗi việc sau là một lỗi phải dừng, báo Owner ngay và sửa bằng PR chữ: một tài liệu của dự án dùng sổ trước khi có ADR cho phép theo ADR-0026 QĐ-B1 điểm 4; một câu lấy sách hay dòng của sổ làm căn cứ cho một câu về doanh nghiệp; một dòng của sổ nêu lời hành động với một mã, khoảng giá trị hay một con số cho bản quy tắc của Owner; một dòng của nhóm A tới G nói về giá cổ phiếu, định giá, điểm mua bán hay xu hướng giá; một dòng KL viết như chủ trương của dự án.
2. Ghế chấm L-09 hay ghế phản biện chỉ ra một dòng có chuỗi từ 15 từ trở lên trùng hay dịch sát một câu của sách, hoặc một nhóm dòng đi theo đúng thứ tự mục của một chương: sửa hay bỏ dòng đó bằng PR chữ trong 7 ngày.
3. Trong 7 ngày sau ngày cổng bằng chứng mở, kiến trúc sư báo Owner rằng việc đưa sổ vào hồ sơ có thể được đề xuất theo ADR-0026 QĐ-B1 điểm 4. Owner chọn cho đề xuất hay giữ sổ là tài liệu đọc.
4. Hoàn tác: một PR đảo các thay đổi chữ của PR này, kể cả câu thêm vào L-04; Owner gộp.

## Ảnh hưởng tới ARCHITECTURE.md

- Dòng trạng thái đầu tệp: thêm ADR-0027.
- Thêm một đoạn ngắn sau đoạn «Từ ADR-0026», trỏ tới ADR này.
- Chữ của §0–§10 giữ nguyên.
