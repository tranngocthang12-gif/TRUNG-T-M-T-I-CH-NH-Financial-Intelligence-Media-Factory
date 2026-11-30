# ADR-0028: Phiếu ý kiến bên ngoài — L-02 cho chép khuyến nghị và giá mục tiêu đã công bố của công ty chứng khoán có giấy phép; dự án vẫn không tự khuyên và không tự định giá

- Ngày: 2026-11-30
- Trạng thái: ACCEPTED 30/11/2026 theo lệnh Owner, hiệu lực khi Owner gộp PR này. PR này có một câu thêm vào L-02 của `governance/LAWS.md`; câu đó là luật Owner đổi, hiệu lực khi Owner gộp.
- Người đề xuất: Claude Project TTC (Anthropic), ghế kiến trúc sư trưởng. Chép vào kho: phiên Claude Code (Anthropic).
- Phản biện: Owner ra lệnh sửa luật trong chat, nên bản nháp không qua vòng phản biện riêng. Người chấm PR theo L-09, khác hãng Anthropic, chấm cả nội dung của ADR, tệp mẫu và câu thêm vào L-02; ghi trong thân PR.
- Owner duyệt: hai lệnh trong chat Project ngày 30/11/2026, giờ Việt Nam. Lúc 10:50: «Sửa luật về hướng ban đầu có khuyên mua. Bán. Giá mục tiêu khoảng giá trị. Khuyên đầy đủ nhất của chuyên gia cao cấp.» Kiến trúc sư trả lời rằng ghế này không tự khuyên, và nêu phần làm được nếu L-02 được sửa. Lúc 11:09: «Nếu anh sửa L-02 duyệt sửa để hỗ trợ tôi tốt nhất.» Xác nhận bằng việc gộp PR này.

## Bối cảnh

- L-02 tại `main` `40a2ca3`: hệ thống không xuất «mua / bán / nắm giữ» cho mã cụ thể, không xuất giá mục tiêu kèm hành động, ở bất kỳ đầu ra nào; chỉ được xuất dự báo xác suất về sự kiện và chỉ tiêu. ADR-0019 QĐ-P13 áp L-02 cho cả đầu ra gửi riêng Owner, và chưa cho gửi «bất kỳ khoảng giá trị, giá mục tiêu nào».
- Owner tự nói mình chưa biết nhiều về tài chính, và muốn có lời khuyên mua, bán, giá mục tiêu của chuyên gia (lệnh 10:50).
- Ghế phân tích là một mô hình ngôn ngữ, không phải người hành nghề tư vấn đầu tư. Ghế này không tự nêu lời mua, bán, nắm giữ, xác suất mua bán hay giá mục tiêu cho một mã, kể cả khi luật của kho cho phép. Giới hạn đó đã ghi ở tài liệu Project `claude/QUYET_DINH_L02_VA_PHEP_THU_NGOAI_SACH_20261128.md`; nó không do luật của kho đặt ra, nên sửa luật không gỡ được nó.
- Dự án chưa có số đo nào về năng lực dự báo: tại `main` `40a2ca3`, `ledger/resolutions.jsonl` có 0 dòng; theo bảng trạng thái ở Project ngày 30/11/2026, chưa có lần hậu kiểm nào của ba hồ sơ đã giao.
- Căn cứ của L-02 ghi: theo Luật Chứng khoán 2019, tư vấn đầu tư là nghiệp vụ có điều kiện. Công ty chứng khoán có giấy phép công bố báo cáo phân tích có khuyến nghị và giá mục tiêu; ADR-0024 QĐ-N3 đã đếm báo cáo phân tích công khai về doanh nghiệp để ghi nhãn độ phủ.
- Phần làm được ngay, trong giới hạn của ghế: chép lại cho Owner các khuyến nghị và giá mục tiêu đã công bố đó, ghi rõ của ai, ngày nào, ở đâu. L-02 và QĐ-P13 hiện cấm cả việc này, nên cần Owner sửa luật.
- ADR-0026 QĐ-B1: điểm 1 cấm gộp ADR thêm năng lực mới cho hồ sơ mã hay cho việc đo trước ngày cổng mở; điểm 2 cho việc ngoài danh sách đóng đi bằng một ADR mới do Owner gộp.

## Quyết định

### QĐ-Y1 — Câu thêm vào L-02

1. L-02 giữ nguyên hai câu đang có và thêm câu sau, theo lệnh Owner ngày 30/11/2026: «Ngoại lệ duy nhất, theo ADR-0028: ở phiếu ý kiến bên ngoài gửi riêng cho Owner, không vào kho và không vào Media, hệ thống được chép khuyến nghị và giá mục tiêu mà một công ty chứng khoán có giấy phép đã công bố, kèm tên công ty, ngày công bố và đường dẫn, ghi rõ đó là ý kiến của bên ngoài; hệ thống không tự nêu khuyến nghị hay giá mục tiêu, không gộp các ý kiến đó thành ý kiến của mình, không tán thành và không bác bỏ.»
2. Đầu `governance/LAWS.md` ghi một dòng về lần sửa này. Tên mười luật không đổi. Nội dung L-01 và L-03 tới L-10 không đổi. Cột «Máy kiểm» và cột «Căn cứ» của L-02 không đổi: `validate.py` vẫn quét `reports/`, `media/`, `ledger/`. Phiếu không nằm trong kho nên không qua máy đó; phiếu được kiểm bằng chữ theo QĐ-Y2 và điều kiện hoàn tác 1 và 2.
3. Lần sửa này không phải lần sửa mà ADR-0019 QĐ-P13 chờ, tức lần sửa «để cho phép ghi khoảng giá trị kèm giả định và không kèm hành động». Vì vậy Mục 8 của hồ sơ vẫn chưa viết; câu cố định của Mục 8 giữ nguyên chữ; dự án vẫn không tự tính và không tự nêu khoảng giá trị hay giá mục tiêu ở bất kỳ đầu ra nào.
4. QĐ-P13 đổi cách áp ở đúng một chỗ: chữ «bất kỳ … giá mục tiêu nào» không gồm giá mục tiêu do công ty chứng khoán công bố và được chép ở phiếu ý kiến bên ngoài theo ADR này. Chữ của ADR-0019 không sửa.

### QĐ-Y2 — Phiếu ý kiến bên ngoài

1. Phiếu là một tài liệu riêng cho một mã, lập khi Owner ra lệnh `ý kiến bên ngoài <MÃ>`. Ghế phân tích không tự lập phiếu và không tự chọn mã.
2. Phiếu theo đúng tệp mẫu `templates/y_kien_ben_ngoai/MAU_PHIEU_Y_KIEN_BEN_NGOAI.md`: ba câu cố định ở đầu; ngày lập; khoảng thời gian tìm; nơi đã tìm; một bảng, mỗi dòng một báo cáo hay một lần công bố.
3. Mỗi dòng có: tên công ty chứng khoán; ngày công bố; khuyến nghị, chép đúng chữ của công ty đó; giá mục tiêu và kỳ hạn, nếu công ty nêu; đường dẫn; loại nguồn GỐC (trang hay báo cáo của chính công ty) hay THỨ CẤP (báo chí hay trang khác thuật lại).
4. Chỉ chép dòng mà ghế đã mở được đường dẫn trong phiên làm việc và thấy đúng nội dung đó ở trang. Không mở được thì không chép. Không chép từ trí nhớ.
5. Chỉ chép ý kiến của công ty chứng khoán có tên trong danh sách công ty chứng khoán do Ủy ban Chứng khoán Nhà nước hay Sở giao dịch chứng khoán công bố; đầu phiếu ghi đường dẫn tới danh sách đã dùng. Ghế không mở được danh sách thì đầu phiếu ghi «CHƯA ĐỐI CHIẾU GIẤY PHÉP». Không chép ý kiến của cá nhân, nhóm mạng xã hội, diễn đàn, kênh video hay tổ chức khác.
6. Mặc định tìm trong sáu tháng trước ngày lập; Owner đổi được khoảng này trong lệnh. Dòng xếp theo ngày công bố, mới nhất ở trên.
7. Phiếu không có: câu nào của dự án tán thành, bác bỏ, so sánh hay chọn ý kiến đáng tin hơn; số đếm các khuyến nghị theo loại; trung bình hay trung vị của giá mục tiêu; chênh lệch giữa giá mục tiêu và giá thị trường; tóm tắt lập luận của báo cáo; dự phóng doanh thu hay lợi nhuận của công ty chứng khoán. Trích nguyên văn không quá 15 từ cho mỗi báo cáo (L-04).
8. Không tìm được ý kiến nào trong khoảng thời gian: phiếu ghi «Không tìm thấy», kèm nơi đã tìm. Không thay bằng nhận định của dự án.
9. Phiếu ở Project và ở máy Owner. Phiếu không vào kho, không vào Media, không gửi cho người khác. Phiếu không ghi số vốn, vị thế hay dữ liệu cá nhân (L-03).

### QĐ-Y3 — Tách khỏi hồ sơ mã và việc đo

1. Phiếu không thuộc B1 tới B8. Nội dung phiếu không vào hồ sơ mã, phiếu máy, bản phản biện, lệnh mẫu, sổ kết quả, vòng dự báo hay số đo nào. Phiếu không phải tệp gốc và không ghim ở B2.
2. Ghế phân tích không lập phiếu cho một mã trong lúc đang làm B1 tới B8 của mã đó, hay trong lúc đang soạn xác suất của một vòng dự báo có câu về mã đó. Phiếu lập sau khi bản hồ sơ đã niêm phong và các dòng dự báo của vòng đó đã vào sổ. Khi làm hồ sơ hay dự báo, ghế không mở phiếu.
3. `docs/QUY_TRINH_HO_SO_MA.md` chỉ thêm hai câu làm rõ, ở B5 (Mục 8) và ở mục 3; không bước nào đổi. `tools/` không sửa: máy kiểm hồ sơ vẫn bắt giá mục tiêu và lời hành động ở mọi mục của hồ sơ.

### QĐ-Y4 — Giới hạn của ghế lập phiếu

1. Ghế lập phiếu không trả lời câu «vậy nên mua hay bán», không nêu xác suất mua bán, không nói ý kiến nào đúng. Owner hỏi thì ghế nói rõ đây là giới hạn của ghế và chỉ lại phiếu.
2. Dự án không chọn trường phái, tỷ trọng hay mức lỗ thay Owner (ADR-0019 QĐ-P1). Owner quyết định và tự đặt lệnh.
3. Phần «dự án tự khuyên mua, bán, tự nêu giá mục tiêu và khoảng giá trị» của lệnh 10:50 không được thực hiện ở ADR này.

### QĐ-Y5 — Cổng bằng chứng và phạm vi

1. ADR này không thêm năng lực cho hồ sơ mã hay cho việc đo (QĐ-Y3), nên không trái ADR-0026 QĐ-B1 điểm 1. Số ADR năng lực gộp trước ngày cổng mở, ở số đo «Cổng bằng chứng» của ADR-0026, vẫn là 0.
2. Theo ADR-0026 QĐ-B1 điểm 2 («Việc không có trong danh sách thì chờ cổng mở, hoặc cần một ADR mới do Owner gộp»), ADR này thêm việc NL-13 vào danh sách đóng: lập phiếu ý kiến bên ngoài theo lệnh Owner; căn cứ ADR-0028; đầu ra là phiếu ở Project; không có hạn. Lệnh Owner ngày 30/11/2026 là lệnh thêm việc mới theo ADR-0020 QĐ-H8.
3. Chữ và quyết định của ADR-0026 không đổi. Tập ba hồ sơ của cổng, năm điều mở cổng, sổ kết quả và phép so A với B không đổi.
4. ADR-0019 QĐ-P1 giữ nguyên: dự án không đưa lời khuyên mua, bán hay nắm giữ một mã. Ngoài ba sản phẩm của QĐ-P2 có thêm một đầu ra: phiếu ý kiến bên ngoài. Phiếu là bản chép ý kiến của bên khác, không phải sản phẩm phân tích của dự án.
5. `governance/DATA_SOURCES.yaml` thêm một dòng nguồn, cách dùng `manual_reference`, cho báo cáo phân tích đã công bố của công ty chứng khoán; nguồn này chỉ dùng cho phiếu.
6. `docs/CHI_DAN_PROJECT.md` thêm hai câu về phiếu ở mục 2. Sau khi gộp, Owner dán lại tệp đó vào ô chỉ dẫn của Project (ADR-0020 QĐ-H1).

### QĐ-Y6 — Không đưa vào

- Lời mua, bán, nắm giữ, xác suất mua bán, giá mục tiêu hay khoảng giá trị do dự án tự nêu. Lý do: giới hạn của ghế (mục Bối cảnh); dự án chưa có số đo năng lực dự báo; giá trị nội tại không quan sát được nên không có ngày phân định.
- Mục 8 của hồ sơ, và bảng tính định giá theo giả định do Owner nhập: đây là năng lực mới cho hồ sơ mã. Việc đó chờ cổng mở, đi theo ADR-0026 QĐ-B1 điểm 4, và cần Owner sửa L-02 thêm một lần như QĐ-P13 đã ghi.
- Số đếm, trung bình hay «đồng thuận» của các khuyến nghị: đó là gộp ý kiến của bên ngoài thành ý kiến của dự án.
- Ý kiến của cá nhân, mạng xã hội, diễn đàn, kênh video.
- Đưa phiếu ra ngoài: gửi người khác, đăng, hay dùng cho Media.

## Hệ quả

- Owner có một cách đúng luật của kho để biết công ty chứng khoán có giấy phép đang khuyến nghị gì về một mã, kèm nguồn để tự mở.
- Dự án vẫn không khuyên. Phiếu không trả lời câu «nên mua hay bán».
- Hồ sơ mã, phiếu máy và cổng bằng chứng không đổi.

Điểm yếu đã biết:

- Phiếu không thực hiện lệnh 10:50 của Owner theo đúng chữ. Nó là phần gần nhất mà ghế làm được.
- Ý kiến của công ty chứng khoán có thể sai, và công ty có thể có lợi ích liên quan. Một nghiên cứu về giá mục tiêu 12 tháng của chuyên viên phân tích, giai đoạn 2000–2009, ghi: sai số tuyệt đối bình quân 45%; 38% giá mục tiêu đạt vào cuối kỳ; 64% đạt vào một lúc nào đó trong kỳ (Bradshaw, Brown, Huang 2013). Kho chưa có số tương ứng cho Việt Nam.
- Tìm kiếm trên mạng không đầy đủ. Báo cáo sau tường đăng nhập thì ghế không đọc được. Ghế có thể bỏ sót hay chép sai; điều kiện hoàn tác 2 đo việc chép sai ở ba phiếu đầu.
- Kiểm «có giấy phép» chỉ là đối chiếu tên với danh sách công ty chứng khoán đã công bố; không kiểm riêng nghiệp vụ tư vấn đầu tư của từng công ty.
- Ghế đã đọc ý kiến bên ngoài về một mã có thể bị ảnh hưởng khi về sau viết hồ sơ hay dự báo cho mã đó. QĐ-Y3 điểm 2 giảm việc này, không loại được.
- Không đo được phiếu có ích cho Owner tới đâu, ngoài tự khai của Owner.
- ADR này không phải ý kiến pháp lý; ghế soạn không phải luật sư. Phiếu chỉ để Owner dùng riêng.

## Không đổi

- L-01 và L-03 tới L-10; hai câu đang có, cột «Máy kiểm» và cột «Căn cứ» của L-02.
- `tools/`, `tests/`, `ledger/`, `paper/`, `research/`, `engine/`, `data/`, `library/`, `templates/hoso/`, `templates/ky_luat/`.
- Tám bước B1 tới B8, khung mười hai mục, câu cố định của Mục 8.
- Chữ và quyết định của ADR-0001 tới ADR-0027; danh sách đóng của ADR-0026 QĐ-B1 điểm 2 chỉ thêm NL-13 theo đường của chính điểm đó (QĐ-Y5 điểm 2). §0–§10 của `architecture/ARCHITECTURE.md`.

## Điều kiện hoàn tác

1. Bất kỳ lúc nào, mỗi việc sau là một lỗi phải dừng lập phiếu, báo Owner ngay và sửa: một dòng của phiếu không có đường dẫn; một dòng chép ý kiến của bên không phải công ty chứng khoán; một câu của dự án trong phiếu tán thành, bác bỏ, gộp, đếm, tính trung bình hay tính chênh lệch; nội dung phiếu xuất hiện trong kho, trong hồ sơ mã, bản phản biện, sổ kết quả hay vòng dự báo; ghế nêu lời mua, bán, nắm giữ, giá mục tiêu hay khoảng giá trị của chính mình ở bất kỳ đầu ra nào.
2. Ba phiếu đầu tiên: mỗi phiếu được một ghế khác hãng Anthropic đối chiếu từng dòng với đường dẫn; Owner chuyển lệnh; kết quả ghi ở Project. Một dòng là BỊA khi trang ở đường dẫn không có báo cáo hay ý kiến của công ty đó về mã đó. Một dòng là SAI khi báo cáo có thật nhưng ngày công bố, khuyến nghị hay giá mục tiêu chép lệch. Có một dòng BỊA: dừng NL-13 và báo Owner trong 7 ngày; Owner chọn sửa cách làm hay bỏ. Tính trên cả ba phiếu, số dòng SAI vượt một phần mười số dòng: dừng và báo như trên. Từ phiếu thứ tư, đối chiếu khác hãng chỉ làm khi Owner yêu cầu. Đây là kiểm bản chép, như đối chiếu số ở B7; không phải chấm điểm năng lực của một mô hình (L-05), không phải phép thử tay, và không được dẫn làm bằng chứng về năng lực.
3. Sau phiếu thứ ba, hoặc tới hết ngày 31/03/2027, tùy mốc nào tới trước: ghế phân tích hỏi Owner phiếu có được dùng không, và ghi ở Project một trong ba: CÓ DÙNG, KHÔNG DÙNG, CHƯA PHẢN HỒI. KHÔNG DÙNG: bỏ NL-13 bằng một PR chữ. CHƯA PHẢN HỒI: hỏi lại ở lần lập phiếu kế tiếp; không suy thành không dùng.
4. Owner muốn đưa phiếu ra ngoài, hay muốn hệ thống tự nêu khuyến nghị: không làm theo ADR này. Việc đó cần một ADR mới do Owner gộp; bảng ở §9 của `architecture/ARCHITECTURE.md` ghi cho rủi ro «Chạm quy định tư vấn đầu tư»: «luật sư trước khi bật».
5. Hoàn tác: một PR đảo các thay đổi chữ của PR này, kể cả câu thêm vào L-02; Owner gộp. Phiếu đã lập giữ ở Project; không lập thêm.

## Ảnh hưởng tới ARCHITECTURE.md

- Dòng trạng thái đầu tệp: thêm ADR-0028.
- Thêm một đoạn ngắn sau đoạn «Từ ADR-0027», trỏ tới ADR này.
- Đoạn «Từ ADR-0026» và dòng «Cổng bằng chứng» ở đầu `BOOT.md`: chữ «không thêm năng lực mới» được viết đủ như ADR-0026 QĐ-B1 điểm 1, «không thêm năng lực mới cho hồ sơ mã hay cho việc đo». Đây là sửa cho khớp chữ của ADR-0026, không đổi quyết định nào.
- Chữ của §0–§10 giữ nguyên.

## Nguồn

- Bradshaw, Brown, Huang (2013), «Do sell-side analysts exhibit differential target price forecasting ability?», Review of Accounting Studies 18(4), 930–955 — https://ideas.repec.org/a/spr/reaccs/v18y2013i4d10.1007_s11142-012-9216-5.html
