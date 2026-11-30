# ADR-0029: Phiếu soát sự cố — theo lệnh Owner, liệt kê sự cố khách quan đã công bố của tối đa mười mã, kèm nguồn; không chấm điểm, không xếp hạng, không lời hành động

- Ngày: 2026-11-30
- Trạng thái: ACCEPTED 30/11/2026 theo lệnh Owner, hiệu lực khi Owner gộp PR này. PR này không sửa `governance/`.
- Người đề xuất: Claude Project TTC (Anthropic), ghế kiến trúc sư trưởng. Chép vào kho: phiên Claude Code (Anthropic).
- Phản biện: Owner ra lệnh trong chat, nên bản nháp không qua vòng phản biện riêng. Người chấm PR theo L-09, khác hãng Anthropic, chấm cả nội dung của ADR và tệp mẫu; ghi trong thân PR.
  - Vòng chấm 1 (Grok, xAI, PR #146, HEAD `df41058`): CHƯA GỘP ĐƯỢC, ba nhóm lỗi chặn: câu nói S1 tới S5 lấy từ ADR-0025 QĐ-L2 điểm 5 không đúng, vì S1 và S4 có chỗ thêm không khai; quy tắc S5 cho CÓ ở cả hai chiều, trái chữ «thấp hơn»; ADR thuật B1 thiếu mệnh đề «trừ khi Owner giao việc chọn bằng lời trong chat». Bản sửa 1 sửa cả ba, và nhận ba góp ý không chặn (S4 trong `architecture/ARCHITECTURE.md`; chữ có thể đọc thành thang nặng nhẹ; S7).
- Owner duyệt: hai lệnh trong chat Project ngày 30/11/2026, giờ Việt Nam. Lúc 11:03, Owner nói mình chưa biết về tài chính và đầu tư chứng khoán, giao kiến trúc sư trưởng rà soát kiến trúc để tìm cách «vẫn đúng luật mà tôi nhìn ra được mã nào lên quan tâm và mã nào bỏ không quan tâm». Kiến trúc sư trả lời bằng kế hoạch phễu ba tầng, nêu các chỗ vướng luật, và chưa mở việc nào. Lúc 13:02: «Tiếp kế hoạch của bạn đề ra cho kiến trúc theo ý tôi đã bàn». Xác nhận bằng việc gộp PR này.

## Bối cảnh

- Kế hoạch ngày 30/11/2026 của kiến trúc sư có ba tầng: tầng loại (mã có sự cố khách quan); tầng thẻ (mỗi mã một trang với điểm cờ đỏ kế toán F, M, Z, chia nhóm theo số cờ); tầng hồ sơ (B1 tới B8 cho mã Owner chọn). Kèm một phép so: sau một năm, nhóm có sự cố có gặp sự cố và kết quả xấu nhiều hơn nhóm còn lại không.
- Tại `main` `320a306`, B1 ghi: «Owner nêu mã. Ghế phân tích không tự chọn mã, trừ khi Owner giao việc chọn bằng lời trong chat.» Dự án chưa có đầu ra nào giúp Owner bỏ bớt mã trước khi nêu.
- Các chữ đang hiệu lực chặn tầng thẻ và phép so:
  - ADR-0026 QĐ-B1 điểm 1: tới ngày cổng bằng chứng mở, không gộp ADR thêm năng lực mới cho hồ sơ mã hay cho việc đo.
  - ADR-0026 QĐ-B1 điểm 6, phép lọc 9, áp cho một ý mới trước khi lập phiếu thử, sau khi cổng mở: ý đó không được tạo đầu ra nêu hay ngụ ý điểm hấp dẫn hay thứ hạng của mã.
  - ADR-0025 QĐ-L2 điểm 4: không xếp hạng mã theo điểm, không cộng các điểm. QĐ-L2 điểm 6: hàm tính ba điểm chỉ làm khi đã có năm hồ sơ đã giao đủ điều kiện.
  - L-06: mọi lần thử giả thuyết phải đăng ký trước vào `research/trial_registry.jsonl`.
- Tầng loại thì khác. ADR-0025 QĐ-L2 điểm 5 đã có danh sách đóng các sự cố khách quan: ý kiến kiểm toán khác «chấp nhận toàn phần»; điều chỉnh hồi tố; chậm trả gốc hay lãi; diện cảnh báo, kiểm soát hay hạn chế giao dịch; lợi nhuận sau kiểm toán hay soát xét thấp hơn số tự lập. Mỗi sự cố là một việc đã xảy ra, có văn bản công bố. Liệt kê chúng là thuật lại dữ kiện, không phải phân tích doanh nghiệp, không phải dự báo, và không phải đo.
- Bài học đã xác minh: ở FPT bản 2, hồ sơ gán nghị quyết của Công ty Cổ phần Viễn thông FPT cho FPT (tài liệu Project `claude/SO_LOI_DA_XAC_MINH.md`, dòng 1). Máy kiểm hồ sơ không kiểm chủ thể của văn bản. Một phiếu liệt kê sự cố cho nhiều mã dễ mắc đúng lỗi đó.

## Quyết định

### QĐ-S1 — Phiếu soát sự cố

1. Owner ra lệnh `soát sự cố <MÃ 1> <MÃ 2> …`, tối đa mười mã một lệnh. Ghế phân tích lập phiếu cho đúng các mã đó. Ghế không tự thêm, bớt hay chọn mã. Owner nêu một rổ chỉ số hay hơn mười mã: ghế xin Owner nêu lại theo từng nhóm tối đa mười mã. Mệnh đề chọn mã thay Owner ở B1 không áp cho phiếu: phiếu chỉ lập cho mã Owner nêu tên.
2. Phiếu theo đúng tệp mẫu `templates/soat_su_co/MAU_PHIEU_SOAT_SU_CO.md`.
3. Bảy loại sự cố, danh sách đóng của phiếu:
   - S1. Ý kiến kiểm toán khác «chấp nhận toàn phần» (ngoại trừ, trái ngược, từ chối đưa ra ý kiến) ở báo cáo tài chính năm đã kiểm toán; hay kết luận soát xét ngoại trừ, trái ngược, hay từ chối đưa ra kết luận ở báo cáo tài chính bán niên đã soát xét.
   - S2. Điều chỉnh hồi tố số đã công bố.
   - S3. Chậm trả gốc hay lãi của khoản vay hay trái phiếu.
   - S4. Cổ phiếu bị sở giao dịch đưa vào diện cảnh báo, kiểm soát hay hạn chế giao dịch; bị tạm ngừng giao dịch; hay bị hủy niêm yết bắt buộc.
   - S5. Lợi nhuận sau thuế sau kiểm toán hay soát xét thấp hơn số doanh nghiệp tự lập đã công bố cho cùng kỳ.
   - S6. Quyết định xử phạt vi phạm hành chính trong lĩnh vực chứng khoán của Ủy ban Chứng khoán Nhà nước đối với doanh nghiệp.
   - S7. Khởi tố vụ án hay khởi tố bị can mà văn bản gốc nêu đúng tên doanh nghiệp của mã: doanh nghiệp là pháp nhân bị khởi tố, hay bị can được nêu là người nội bộ của doanh nghiệp (thành viên hội đồng quản trị, ban kiểm soát, ban điều hành, kế toán trưởng).

   S1 tới S5 lấy từ danh sách của ADR-0025 QĐ-L2 điểm 5. Phiếu thêm, chỉ cho phiếu: ở S1, kết luận soát xét ngoại trừ, trái ngược, hay từ chối đưa ra kết luận của báo cáo bán niên; ở S4, tạm ngừng giao dịch và hủy niêm yết bắt buộc. Ngoặc đơn ở S1 chỉ kể ba dạng ý kiến khác «chấp nhận toàn phần», không thêm loại. S6 và S7 chỉ dùng cho phiếu. Danh sách của ADR-0025 cho hồ sơ mã không đổi.
4. Khoảng thời gian: 36 tháng trước ngày lập. Với S4, ghi thêm trạng thái của cổ phiếu tại ngày lập. Owner đổi được khoảng này trong lệnh.
5. Mỗi ô (một mã, một loại) mang đúng một trong ba kết quả:
   - CÓ: ghi ngày, tên văn bản, đường dẫn, và trích không quá 15 từ (L-04). Ghế đã mở đường dẫn trong phiên làm việc và thấy đúng nội dung đó. Văn bản là văn bản gốc: của chính doanh nghiệp, của sở giao dịch, của Ủy ban Chứng khoán Nhà nước, của cơ quan nhà nước khác, hay báo cáo của công ty kiểm toán in trong báo cáo tài chính. Tên doanh nghiệp trên văn bản trùng tên doanh nghiệp của mã; văn bản của công ty mẹ, công ty con, công ty liên kết hay công ty trùng một phần tên không tính.
   - KHÔNG THẤY: ghi nơi đã tìm. KHÔNG THẤY chỉ có nghĩa là ghế không tìm thấy ở những nơi đã ghi.
   - CHƯA KIỂM ĐƯỢC: ghi lý do, ví dụ không mở được trang, tài liệu sau tường đăng nhập, hay chỉ thấy báo chí đưa tin mà không lần được văn bản gốc. Khi chỉ thấy báo chí, ghi đường dẫn bài báo và chữ «chỉ có nguồn thứ cấp».
   Không chép từ trí nhớ. Không ghi CÓ dựa trên báo chí, diễn đàn hay mạng xã hội.
6. S5: CÓ khi văn bản giải trình của doanh nghiệp cho thấy lợi nhuận sau thuế sau kiểm toán hay soát xét thấp hơn số tự lập đã công bố cho cùng kỳ, hoặc khi hai báo cáo của cùng kỳ (tự lập, và đã kiểm toán hay soát xét) ghi số sau kiểm toán hay soát xét thấp hơn số tự lập. Ghi cả hai số và hai đường dẫn. Số sau kiểm toán hay soát xét bằng hay cao hơn số tự lập thì không phải sự cố S5.
7. S7: chỉ ghi «doanh nghiệp» hay «người nội bộ»; không ghi tên, chức danh hay chi tiết nào nhận ra được người đó. Chỉ ghi CÓ khi văn bản gốc, của cơ quan nhà nước hay công bố thông tin của chính doanh nghiệp, nêu đúng tên doanh nghiệp của mã; văn bản về pháp nhân khác mà chỉ nhắc tới tên mã không tính. Thấy văn bản gốc về việc đình chỉ điều tra, đình chỉ vụ án hay miễn trách nhiệm hình sự trong vụ đó thì ghi kèm trong cùng ô.
8. Cuối phiếu có ba dòng tổng, chỉ thuật lại kết quả các ô: các mã có ít nhất một ô CÓ; các mã có bảy ô đều KHÔNG THẤY; các mã còn lại. Trong mỗi dòng, mã xếp theo thứ tự chữ cái. Không đếm số ô CÓ của một mã thành điểm, không xếp mã theo số sự cố, không cân loại này nặng hơn loại kia.
9. Phiếu không có: điểm F, M, Z hay tỷ số tài chính; nhận định về doanh nghiệp; giá cổ phiếu; lời mua, bán, nắm giữ; chữ «loại», «nên bỏ», «đáng quan tâm», «an toàn» hay chữ cùng nghĩa. Ba câu cố định của tệp mẫu đứng ở đầu phiếu.
10. Phiếu ở Project và ở máy Owner. Phiếu không vào kho và không gửi cho người khác. Phiếu không ghi số vốn, vị thế hay dữ liệu cá nhân của Owner (L-03).

### QĐ-S2 — Tách khỏi hồ sơ mã, dự báo và việc đo

1. Phiếu không thuộc B1 tới B8. Nội dung phiếu không vào hồ sơ mã, phiếu máy, bản phản biện, lệnh mẫu, sổ kết quả, vòng dự báo hay số đo nào. Phiếu không phải tệp gốc. Hồ sơ mã không dẫn phiếu; sự cố nào cần cho hồ sơ thì hồ sơ lấy từ tệp gốc đã ghim ở B2, như quy trình đang quy định.
2. Owner có thể đọc phiếu trước khi nêu mã ở B1. B1 không đổi, kể cả mệnh đề «trừ khi Owner giao việc chọn bằng lời trong chat». Phiếu không thay việc Owner nêu mã hay giao việc chọn mã.
3. Ghế không lập phiếu cho một mã trong lúc đang làm B1 tới B8 của mã đó, hay trong lúc đang soạn xác suất của một vòng dự báo có câu về mã đó.
4. Phiếu không dùng làm số đo. Không so các nhóm mã của phiếu với nhau về sau. Muốn đo việc đó thì phải theo L-06 và ADR-0026 QĐ-B1 điểm 4, sau khi cổng mở.

### QĐ-S3 — Phần chưa làm của kế hoạch

1. Tầng thẻ (điểm F, M, Z cho nhiều mã, chia nhóm theo cờ) và phép so nhóm sau một năm chưa làm. Lý do: đó là năng lực mới cho phân tích và cho việc đo (ADR-0026 QĐ-B1 điểm 1); chia nhóm theo điểm vướng ADR-0025 QĐ-L2 điểm 4, và khi được đề xuất sau ngày cổng mở sẽ phải qua phép lọc 9 của ADR-0026 QĐ-B1 điểm 6; phép so nhóm là thử giả thuyết theo L-06; hàm tính ba điểm chờ năm hồ sơ theo ADR-0025 QĐ-L2 điểm 6.
2. Trong 7 ngày sau ngày cổng mở, kiến trúc sư báo Owner phần này có thể đề xuất theo ADR-0026 QĐ-B1 điểm 4 không, và phải sửa những chữ nào. ADR này không hứa sẽ làm phần đó.
3. Owner gỡ cổng bằng một ADR bất kỳ lúc nào (ADR-0026, điều kiện hoàn tác 1). Khi đó phần ở điểm 1 vẫn cần ADR riêng, vì vướng ADR-0025 QĐ-L2 điểm 4 và L-06.

### QĐ-S4 — Cổng bằng chứng và phạm vi

1. ADR này không thêm năng lực cho hồ sơ mã hay cho việc đo (QĐ-S2), nên không trái ADR-0026 QĐ-B1 điểm 1. Số ADR năng lực gộp trước ngày cổng mở, ở số đo «Cổng bằng chứng» của ADR-0026, vẫn là 0.
2. Theo ADR-0026 QĐ-B1 điểm 2 («Việc không có trong danh sách thì chờ cổng mở, hoặc cần một ADR mới do Owner gộp»), ADR này thêm việc NL-14 vào danh sách đóng: lập phiếu soát sự cố theo lệnh Owner; căn cứ ADR-0029; đầu ra là phiếu ở Project; không có hạn. Lệnh Owner 13:02 ngày 30/11/2026 là lệnh thêm việc mới theo ADR-0020 QĐ-H8.
3. ADR-0019 QĐ-P1 giữ nguyên: dự án không đưa lời khuyên mua, bán hay nắm giữ một mã. Ngoài ba sản phẩm của QĐ-P2 và phiếu ý kiến bên ngoài của ADR-0028, có thêm một đầu ra: phiếu soát sự cố. Phiếu là bản liệt kê dữ kiện đã công bố, không phải sản phẩm phân tích của dự án.
4. L-01 tới L-10 không đổi. Phiếu chỉ thuật lại sự kiện đã xảy ra; không có lời hành động hay giá (L-02).
5. Chữ và quyết định của ADR-0001 tới ADR-0028 không đổi. Danh sách đóng của ADR-0026 QĐ-B1 điểm 2 chỉ thêm NL-14 theo đường của chính điểm đó.
6. `docs/CHI_DAN_PROJECT.md` thêm một câu ở mục 2: với mọi lệnh có trong bảng «Lệnh Owner đang dùng» của `BOOT.md`, ghế làm đúng ADR mà bảng đó dẫn. Câu này để lệnh mới về sau không cần sửa lại chỉ dẫn Project. Sau khi gộp, Owner dán lại tệp đó vào ô chỉ dẫn của Project (ADR-0020 QĐ-H1).

### QĐ-S5 — Không đưa vào

- Nhãn «loại», «nên bỏ», «đáng quan tâm», «an toàn»; điểm; thứ hạng; số sự cố dùng làm điểm; trọng số giữa các loại.
- Chỉ tiêu tài chính như vốn chủ sở hữu âm hay lỗ lũy kế: đó là phân tích, thuộc tầng thẻ (QĐ-S3).
- Tin đồn, mạng xã hội, diễn đàn; bài báo làm căn cứ cho một ô CÓ.
- Tên, chức danh hay chi tiết nhận ra được người ở S7.
- Ghế tự chọn mã, tự mở rộng danh sách mã, hay lập phiếu khi Owner chưa ra lệnh.

## Hệ quả

- Owner có một cách đúng luật để biết, trước khi bỏ công, mã nào đã có sự cố khách quan được công bố, kèm nguồn để tự mở.
- Phiếu chỉ trả lời một nửa câu của Owner: nó chỉ ra mã có sự cố để Owner tự cân nhắc bỏ. Nó không chỉ ra mã nào đáng quan tâm. Mã có bảy ô KHÔNG THẤY không phải mã tốt.
- Hồ sơ mã, phiếu máy, `tools/` và cổng bằng chứng không đổi.

Điểm yếu đã biết:

- Bảy loại khác nhau về bản chất. Phiếu không cân và không nói loại nào nặng hơn; Owner phải đọc nội dung từng ô.
- Sự cố là việc đã xảy ra; nó không nói gì chắc chắn về giá hay về kết quả kinh doanh sau này. Doanh nghiệp tốt cũng có thể có sự cố, và doanh nghiệp không có sự cố nào được công bố vẫn có thể yếu.
- Với cổ phiếu vốn hóa lớn, nhiều ô có thể là KHÔNG THẤY. Phiếu có ích nhất với mã Owner nghe nói tới mà chưa biết gì.
- Tìm trên mạng không đầy đủ; trang chính thức có thể không mở được; báo cáo tài chính dạng PDF lớn có thể không đọc được trong phiên. Khi đó ô là CHƯA KIỂM ĐƯỢC, và phiếu kém hữu ích.
- Ghế có thể gán nhầm chủ thể, như lỗi đã xảy ra ở FPT bản 2. Quy tắc chủ thể ở QĐ-S1 điểm 5 và việc đối chiếu ba phiếu đầu giảm rủi ro này, không loại được nó.
- Không đo được phiếu có giúp Owner tránh mã xấu hơn không. Tới khi cổng mở và có ADR đo theo L-06, chỉ có tự khai của Owner.
- ADR này không phải ý kiến pháp lý; ghế soạn không phải luật sư. Phiếu chỉ để Owner dùng riêng.

## Không đổi

- `governance/` (L-01 tới L-10, nguồn dữ liệu, cổng), `tools/`, `tests/`, `ledger/`, `paper/`, `research/`, `engine/`, `data/`, `library/`, `templates/hoso/`, `templates/ky_luat/`, `templates/y_kien_ben_ngoai/`.
- `docs/QUY_TRINH_HO_SO_MA.md`. Tám bước B1 tới B8, khung mười hai mục, câu cố định của Mục 8.
- Chữ và quyết định của ADR-0001 tới ADR-0028; danh sách đóng của ADR-0026 QĐ-B1 điểm 2 chỉ thêm NL-14 (QĐ-S4 điểm 2). §0–§10 của `architecture/ARCHITECTURE.md`.

## Điều kiện hoàn tác

1. Bất kỳ lúc nào, mỗi việc sau là một lỗi phải dừng lập phiếu, báo Owner ngay và sửa: một ô CÓ không có đường dẫn hay không dựa trên văn bản gốc; một ô CÓ gán văn bản của doanh nghiệp khác; phiếu có điểm, thứ hạng, trọng số, nhãn ở QĐ-S5, lời hành động, giá cổ phiếu hay khoảng giá trị; phiếu ghi tên, chức danh hay chi tiết nhận ra được người ở S7; nội dung phiếu xuất hiện trong kho, hồ sơ mã, bản phản biện, sổ kết quả, vòng dự báo hay số đo; ghế tự chọn hay tự thêm mã.
2. Ba phiếu đầu tiên: mỗi phiếu được một ghế khác hãng Anthropic đối chiếu; Owner chuyển lệnh; kết quả ghi ở Project.
   - Ghế đối chiếu mở mọi ô CÓ và ghi ĐÚNG, BỊA hay SAI. BỊA: văn bản ở đường dẫn không có sự cố đó, hay là văn bản của doanh nghiệp khác. SAI: sự cố có thật nhưng loại, ngày hay nội dung chép lệch.
   - Với S4 và S6 của mọi mã, ghế đối chiếu tự tìm lại ở nơi phiếu đã ghi. Thấy sự cố mà phiếu ghi KHÔNG THẤY thì ghi BỎ SÓT.
   - Có một ô BỊA: dừng NL-14 và báo Owner trong 7 ngày; Owner chọn sửa cách làm hay bỏ. Tính trên ba phiếu, số ô SAI vượt một phần mười số ô CÓ, hay có ít nhất một ô BỎ SÓT: báo Owner trong 7 ngày kèm danh sách; Owner chọn tiếp tục, sửa cách làm hay bỏ.
   - Từ phiếu thứ tư, đối chiếu khác hãng chỉ làm khi Owner yêu cầu.
   - Đây là kiểm bản chép, như đối chiếu số ở B7; không phải chấm điểm năng lực của một mô hình (L-05), không phải phép thử tay, và không được dẫn làm bằng chứng về năng lực.
3. Sau phiếu thứ ba, hoặc tới hết ngày 31/03/2027, tùy mốc nào tới trước: ghế phân tích hỏi Owner phiếu có được dùng không, và ghi ở Project một trong ba: CÓ DÙNG, KHÔNG DÙNG, CHƯA PHẢN HỒI. KHÔNG DÙNG: bỏ NL-14 bằng một PR chữ. CHƯA PHẢN HỒI: hỏi lại ở lần lập phiếu kế tiếp; không suy thành không dùng.
4. Trong 7 ngày sau ngày cổng mở: kiến trúc sư báo Owner theo QĐ-S3 điểm 2.
5. Hoàn tác: một PR đảo các thay đổi chữ của PR này; Owner gộp. Phiếu đã lập giữ ở Project; không lập thêm.

## Ảnh hưởng tới ARCHITECTURE.md

- Dòng trạng thái đầu tệp: thêm ADR-0029.
- Thêm một đoạn ngắn sau đoạn «Từ ADR-0028», trỏ tới ADR này.
- Chữ của §0–§10 giữ nguyên.
