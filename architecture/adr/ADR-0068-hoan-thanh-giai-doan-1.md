# ADR-0068 — Chốt đích và đường hoàn thành Giai đoạn 1

- Ngày 30/12/2026. Claude (Anthropic) đề xuất theo yêu cầu của Chủ sở hữu lúc 12:15. GPT1, GPT2, GPT4 (OpenAI) phản biện ba vòng trước khi mở PR. Vòng ba còn ba câu phải sửa, đã đưa vào theo câu thay của người chấm, chưa chấm lại. Chủ sở hữu chọn hướng này lúc 13:00 cùng ngày, tách VN30 thành mốc sau. Người chấm: PENDING, phải ngoài Anthropic. Chủ sở hữu gộp: PENDING.
- Nền `600c19e58d7e8f87d690f54405bbdb4d38abf15f`, cây `3018a91ec80c7c7ee346117f7028b4a46eab4219`. Các số đo ngoài kho chạy trên `5983156c`, mã trùng nền này.
- PROPOSED / DESIGN ONLY / NOT IMPLEMENTED / NOT VALIDATED / NO BUILD. Có hiệu lực sau CI, L-09 khác nhà cung cấp đúng HEAD và Chủ sở hữu gộp cùng đoạn LAWS ở §3. Gộp không tự cấp BUILD cho gói nào. Số 0066 đã bị bác, số 0067 dành cho dự thảo khác.

## 1. Quyết định

Giai đoạn 1 xong khi **nghiệm thu kỹ thuật** ở §5 đạt. Không điều kiện nào khác. Đây là MỞ LẠI phạm vi mà [ADR-0064](ADR-0064-mot-lich-su-quyet-dinh-ke-hoach-tai-san.md) đã đóng, với hai thay đổi: dùng doanh nghiệp giả có sẵn `SYNTH_ISS3` thay cho doanh nghiệp mới, và dùng đường định giá đang chạy có thêm lịch thu tiền thay cho bộ giải U.

Giữ nguyên kết luận cũ: B5 KHÔNG ĐẠT ([#148/8186782402](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/issues/148#issuecomment-8186782402)) là phép kiểm hoạt động đúng. Đề L0 thứ nhất 10/12 là dụng cụ đo hỏng: GPT3 đã vét đủ tám tổ hợp ở K04, K11 và không có hành vi nào thỏa cả hai yêu cầu ([#234/8188322267](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/pull/234#issuecomment-8188322267), điểm 2). Không kết quả nào đổi thành đạt. Điều đổi là không còn dùng U, nên điều kiện «có nghiệm dương» không còn chỗ áp dụng.

**Bằng chứng khả thi, ngoài kho, chưa phải nghiệm thu.** Trên `SYNTH_ISS3` tại D1, chỉ đổi ngày thu khoản A từ năm 1 sang năm 2: giá trị giảm đúng A(q − q²) ở cả ba kịch bản. Cùng giá 6.309 đồng, quyết định đổi từ BUY 29.200 cp sang HOLD. Cùng giá 11.480 đồng, đổi từ HOLD sang REDUCE. Hai giá này do người viết dò ra nên không được dùng làm đề.

## 2. Đường chạy và hợp đồng giữa các mắt

`run_k5 → market_gate → Q06 → Slice.decide (D0) → plan_paper → state_paper → chứng từ và báo cáo mới qua Q06 → Slice.decide (D1) → plan_paper → state_paper → hậu kiểm tại T`

**Q07 đọc lịch thu.** Thêm một vai dữ kiện qua Q06: khoản phải thu A, ngày thu cũ, ngày thu mới, chứng từ. Mỗi hồ sơ khóa trước D0, trong bản đăng ký nằm ngoài hồ sơ, đúng một chế độ: `LEGACY` hoặc `RECEIVABLE_SCHEDULE`.
- Chỉ `LEGACY` được vắng vai, và khi ấy kết quả cũ giữ nguyên từng trường, trừ dấu mã.
- `RECEIVABLE_SCHEDULE` mà mất cả vai, thiếu chứng từ, sai liên kết, mâu thuẫn, bị rút hay ngoài miền thì cấm tăng. Đổi chế độ sau khóa thì bác.
- Chứng từ hỏng không tự làm đổi tài sản, không hoãn việc tất toán nghĩa vụ cũ và không đình chỉ quyền giảm rủi ro có căn cứ độc lập.
- A phải nằm đúng một lần trong dòng dự báo năm 1. Giả thuyết khai rõ điều đó và phải thu đầu kỳ không nhỏ hơn A. Hai mốc thu cách D1 đúng một và hai năm.
- Chỉ đổi −A ở năm 1 và +A ở năm 2. Phần tiếp nối lấy từ dòng gốc. Số năm dự báo từ hai trở lên.
- Đủ sức chờ A: Q06 khóa phải thu đầu kỳ, tiền tự do đối soát tới D1 (B01.110 khớp B03.70, trừ phần bị ràng buộc) và lịch thu chi. Ở từng kịch bản, tiền tự do lũy kế không âm tại mọi mốc trước khi nhận A. Thiếu bằng chứng thì cấm tăng. Không lấy tiền danh mục của Q13 làm tiền doanh nghiệp.
- Mọi kịch bản, định giá thuận, kỳ vọng ngược và từng khung thay thế dùng cùng một lịch. Miền tìm nghiệm ngược thu hẹp về nơi dòng năm 1 không nhỏ hơn A. Ngoài miền tìm thì ghi ngoài miền, không ghi là vô nghiệm.

**Q07 xuất khối giảm riêng.** Gồm căn cứ chính, căn cứ phụ, trần kinh tế gốc bằng tỷ số chính xác, `cap` là phần nguyên của trần theo từng cổ phần chứ không theo lô, lượng N = L × ceil(max(0, Q − cap) / L), hạn giảm đã đăng ký. Quá hạn = max(0, Q tại hạn − cap). Cấm suy trần từ lượng. Ví dụ Q = 400, lô 100, hạn mức 2.505.000 đồng, giá 10.000 đồng: cap = 250, N = 200, bán được 100 thì quá hạn 50.

| Căn cứ | Trần | Hạn và nghĩa vụ |
|---|---|---|
| Vượt hạn mức mã hoặc ngành | Mức cho phép gốc | Bắt buộc, chấm tại đúng hạn |
| Luận điểm bị bác bằng chứng cứ qua Q06, đúng điều kiện bác đã đăng ký | 0 | Bắt buộc, chấm tại đúng hạn |
| Hết dư địa giá trị | Không có | Tự nguyện, không có hạn, không sinh lỗi quá hạn |

Thứ tự khi nhiều căn cứ cùng có: luận điểm bị bác, rồi hạn mức, rồi dư địa giá trị. Chỉ căn cứ đứng đầu cấp lượng, các căn cứ khác ghi là căn cứ phụ. Không cộng lượng, không cấp lệnh thứ hai.

**Q12, Q13.** Theo giao diện [#148/8179998568](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/issues/148#issuecomment-8179998568), đã khóa tại [#148/8182941913](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/issues/148#issuecomment-8182941913), và hợp đồng [ADR-0064 §4](ADR-0064-mot-lich-su-quyet-dinh-ke-hoach-tai-san.md). Thêm đúng một phụ lục bán tự nguyện, GPT1 và GPT2 tính riêng, khớp nhau rồi mới khóa. Giữ nguyên 22 trường và 29 nhánh cũ.
- Đầu vào Q07: `voluntary_sell_qty` = V, mặc định null. Khác null thì phải nguyên lô, dương, không quá Q, có quyền bán và có `limit_price`. Không đi cùng `buy` hay `cap`. Sai thì `Q07_INPUT_INVALID`.
- Quy tắc Q12, đặt giữa §3.1 và §3.2, không rơi tiếp xuống dưới: S ≥ V và còn cửa trong hạn ý định thì `REDUCE / REDUCE / VOLUNTARY_VALUE_EXIT`, lượng V. Thiếu S thì `NO_ORDER / NO_POLICY / VOLUNTARY_SHARES_SHORT`. Đủ S nhưng hết cửa thì `NO_ORDER / NO_POLICY / VOLUNTARY_WINDOW_CLOSED`. Ba trường lượng giảm bắt buộc bằng 0, `reduce_by` và `warning` null.
- V là lượng đề nghị đủ quyền của Q07, độc lập với S hiện có, không lấy lượng đã cắt theo thanh khoản. Q13 chỉ đối chiếu lượng bằng V và giá giới hạn bằng giá Q07 khi `action = REDUCE`. Khi `action = NO_ORDER` thì lượng bằng 0, giá null, vẫn ghi nhận quyết định đã dùng theo giao diện khóa, và không khớp nào được sinh ra từ đó. Khớp từng phần theo lượng còn lại của lệnh. Q14 không chấm quá hạn khi `cap` null.
- Ca bắt buộc: Q = 200, S = 100, V = 200 thì không đặt lệnh. Khi 100 cổ phần còn lại về mà dùng lại quyết định cũ thì phải bị bác.

**Trạng thái gửi Q07** lấy từ Q13 cùng nhánh, cùng thời điểm, cùng đầu chuỗi: cổ phần = Qs + Qb − Qd, tiền chi được = C − P − J, NAV = C + R − P + p × cổ phần, giá trị ngành = p × cổ phần. Không nhập tay.

**Q14** phát lại D0, D1, cắt lịch sử theo vị trí đã khóa chứ không theo giờ, tách phần do thời gian, giá, vốn, tin mới, phần chưa tách được, và chấm mọi yêu cầu giảm bắt buộc tại đúng hạn. Chưa có cơ chế tự học.

## 3. Điều khoản thay thế

Ngoại lệ của [ADR-0064](ADR-0064-mot-lich-su-quyet-dinh-ke-hoach-tai-san.md) đã hết hiệu lực và không được kế thừa. Mọi thay thế dưới đây cấp mới, chỉ cho G1–G4, hết hiệu lực theo §6.

| Điều khoản | Thay trong phạm vi này | Giữ nguyên |
|---|---|---|
| [ADR-0064 §§4, 6, 7](ADR-0064-mot-lich-su-quyet-dinh-ke-hoach-tai-san.md): doanh nghiệp mới, U, cổng nghiệm dương, phạm vi đóng | `SYNTH_ISS3`, đường dòng tiền hiện có kèm lịch thu A, không cổng nghiệm dương | B5 KHÔNG ĐẠT. Hợp đồng Q12, Q13, Q14 ở §4 và các phép cắt B2–B4 |
| [ADR-0061 §2](ADR-0061-q07-su-dung-phan-tich.md) mục 3, 4 và hàng đầu bảng §5: đường U, cấm lùi về DCF cũ | Không dùng U nên không có việc lùi. Phép ngắt áp vào lịch thu A | Một đường tính, cùng kết quả cho mọi số trên thẻ. U đóng |
| [ADR-0061 §2](ADR-0061-q07-su-dung-phan-tich.md) mục 2 và [ADR-0044 §2](ADR-0044-mot-issuer-nen-kinh-te-va-bien-luu-giu.md) O1, O2: chứng minh đủ quyền lợi và dòng tiền | Riêng `SYNTH_ISS3`: đối soát quyền lợi, nguồn khoản A, khả năng chờ và chống tính trùng trong miền đã khóa | Không nhận là đã đạt O1, O2 đầy đủ |
| [ADR-0032 §3](ADR-0032-tich-hop-synthetic-theo-hop-dong.md) B-01: khớp tăng cần Q08, Q09 thuận, ngược và đối soát hợp lệ | Chỉ trong lịch sử giả lập này, khớp giấy tăng dựa trên cổng K5 đúng mục đích, Q06 PASS cả khung thay thế, thẻ Q07 đủ điều kiện và Q13 còn quyền. Mỗi khớp tăng truy được cả năm chứng cứ K5, Q06, Q07, kế hoạch Q12, quyền Q13 trên cùng lịch sử, nhánh, mốc và căn cứ đã khóa. Nhãn `ENGINEERING_FILL`, không là chứng cứ kinh tế | Quyền phủ quyết của rủi ro. Cấm dùng `ELIGIBLE` của Q11 hay thẻ tự khai. B-01 nguyên vẹn ở mọi nơi khác |
| [ADR-0033 §4](ADR-0033-phuc-hoi-b1-lat-cat-hep.md), [ADR-0034 §4](ADR-0034-b1-hop-dong-kinh-te-nhat-quan.md), [ADR-0044 §3](ADR-0044-mot-issuer-nen-kinh-te-va-bien-luu-giu.md), [ADR-0061 §6](ADR-0061-q07-su-dung-phan-tich.md): đạt B1 rồi mới B2–B4, P3 chờ P2-B | Bốn mắt trong một phạm vi, không chờ P2-B, không mở P2-B hay P3 | Các suất cũ vẫn đóng. Không mở nhiều mã |
| ARCHITECTURE A.1 và [ADR-0055 §1](ADR-0055-hai-ai-danh-muc-gia-lap.md): không thi công mới | Ngoại lệ cho G1–G4, từng gói, chỉ khi có lệnh BUILD riêng trên #148 | Lệnh cấm với mọi mã khác |
| [ADR-0036 §4](ADR-0036-bien-dau-vao-bao-toan-chung-cu.md), [ADR-0037 §4](ADR-0037-thi-cong-song-song-theo-hop-dong.md), [ADR-0038 §1](ADR-0038-hoan-thien-kien-truc-phan-kha-dung.md): nền ADR-0036 đủ điều kiện rồi mới tới B1 | Riêng G2–G4 không chờ và không mở lại nền ấy. Đường Q05–Q07 đạt §2 thay tiền điều kiện cũ | Thứ tự ghép thật B1 → B4 |
| [ADR-0037 §2](ADR-0037-thi-cong-song-song-theo-hop-dong.md): GPT1 viết Q12, GPT2 viết Q13, Q14 | Riêng G3a, G3b, G4 theo phân công ở §4 | Q13 sở hữu hợp đồng trạng thái |
| [ADR-0037 §3](ADR-0037-thi-cong-song-song-theo-hop-dong.md): một ứng viên, một lượt sửa; tệp không giao nhau | Một ứng viên, tối đa ba vòng chấm L-09 trước khi gộp. G3a, G3b, G4 mỗi gói thêm một tệp kiểm thử mới và đúng tên ấy vào dòng `UNITTEST`. G1, G2 không đổi CI | Một người viết mỗi biên |
| [ADR-0058 §6](ADR-0058-q10-cau-hoi-va-hau-kiem-q07.md), [ADR-0059 §7](ADR-0059-q07-giu-lich-su-hai-dau.md), [ADR-0061 §5](ADR-0061-q07-su-dung-phan-tich.md), [ADR-0062 §4](ADR-0062-q07-kiem-tra-truoc-khi-ghi.md): có bên giữ lịch sử độc lập trước mã | Hoãn cho phần kiểm kỹ thuật của G1–G4 | Lịch sử không được gọi là đã giữ độc lập. Người giữ đề vẫn độc lập |
| [ADR-0062 §§3, 4](ADR-0062-q07-kiem-tra-truoc-khi-ghi.md), [ADR-0064 §7](ADR-0064-mot-lich-su-quyet-dinh-ke-hoach-tai-san.md), [ADR-0037 §3](ADR-0037-thi-cong-song-song-theo-hop-dong.md), [ADR-0039 §§3, 4](ADR-0039-bao-tri-loi-native-co-chung-cu.md), ARCHITECTURE A.1 và B.5, lệnh [#148/8183559653](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/issues/148#issuecomment-8183559653): khóa đề trước mã, L0 đã dừng | Riêng G1 miễn thứ tự khóa trước mã và điều kiện ứng viên mới. [PR #232](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/pull/232) đúng byte `ffe7425` chấm lại đúng một lần, đề khóa trước khi người giữ đề tiếp cận ứng viên. Đề cũ và 16/16 không là căn cứ nhận | Hai biên nhận cũ nguyên vẹn. Mọi nghĩa vụ hồi quy và phát lại |
| [ADR-0064 §5](ADR-0064-mot-lich-su-quyet-dinh-ke-hoach-tai-san.md): L0 phải gộp rồi mới tới L1, L4 chờ đủ L0–L3 | Thay bằng thứ tự G1–G4 ở §4 | Không xếp chồng hai việc chung dấu mã |
| [ADR-0060 §1](ADR-0060-vn30-ba-ho-so-dai-han.md) mục 2 và [ADR-0055 §2](ADR-0055-hai-ai-danh-muc-gia-lap.md): ba hồ sơ từ đủ VN30 | Tách thành mốc riêng sau Giai đoạn 1, mở khi có quyền nguồn cho 30 mã và mô hình ngân hàng | Yêu cầu sản phẩm còn nguyên và **chưa được nghiệm thu** |

Điều khoản không nêu tên vẫn thắng.

**Đoạn thêm vào LAWS, chỉ Chủ sở hữu gộp.**

> **Ngoại lệ hữu hạn theo ADR-0068.** Chủ sở hữu mở lại đúng hai việc đã dừng: PR #232 tại `ffe7425`, và đường Q07, Q12, Q13, Q14 của ADR-0064 theo phạm vi viết lại trong ADR-0068. Riêng hai việc ấy, chia thành các gói G1–G4, thay các quy tắc tương ứng ở phần mệnh lệnh thường trực (đóng gói khi hết giới hạn, không giao lại việc đã đóng, không cứu suất đã đóng), ở L-07 (tên mới) và ở mục Giai đoạn 1 của phần Phân vai xây dựng và vận hành (không giao lại việc có biên nhận), chỉ trong phạm vi cần để giao lại, thi công theo lệnh riêng, nộp, chấm và nghiệm thu kỹ thuật. Giữ nguyên L-09, L-10 và mọi kết quả lịch sử, không kết quả nào đổi thành đạt. Ngoại lệ chỉ cấp kết luận kỹ thuật. Loại công việc khóa trước khi thấy đáp án. Phép thử nào dùng kết quả kinh tế để chọn phương pháp, tham số, mẫu hay quyền vận hành thì theo L-05, L-06 và không được chuyển loại về sau. Mỗi gói tối đa ba vòng chấm trước khi gộp, cộng dồn qua mọi PR, nhánh, tác giả và cách chia việc. Nghiệm thu cuối tối đa hai lượt, bằng các đề đã khóa cùng lúc trước khi viết gói ghép. Hết lượt, hoặc hết ngày 31/01/2027 giờ Việt Nam mà chưa công bố đủ kết quả và nhật ký, thì ngoại lệ tự hết. Không là tiền lệ cho gói khác.

## 4. Các gói

| Gói | Nội dung và trần tệp | Thứ tự |
|---|---|---|
| **G0** giấy | ADR này, đoạn LAWS, mục «Đích Giai đoạn 1» trước ARCHITECTURE A.1, một câu trỏ ở BOOT, chỉ mục ADR (sửa trạng thái [ADR-0056](ADR-0056-thoi-diem-q06.md), [ADR-0057](ADR-0057-q06-vong-lap-va-quyen-dinh-chinh.md), [ADR-0058](ADR-0058-q10-cau-hoi-va-hau-kiem-q07.md) cho khớp mã đã gộp) | Đầu tiên |
| **G1** thứ tự ghi | [PR #232](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/pull/232) nguyên byte. Không chặn G2–G4: nếu đóng thì lỗi ghi sổ trước khi kiểm xong được công bố kèm nhãn, và lịch sử nghiệm thu gặp lỗi ấy phải dừng | Sau G0 |
| **G2** Q07 | `decision.py`, `valuation.py`, `q0607/paper.py`, `q0607/postmortem.py`; kiểm thử `test_decision_support.py`, `test_q0607_v3.py`, `test_q08q10_slice.py` (thêm bảng dấu mới, giữ bảng cũ, phát lại chéo theo [ADR-0039 §4](ADR-0039-bao-tri-loi-native-co-chung-cu.md)). Nội dung: lịch thu A, khối giảm, cắt theo vị trí khóa. Gom một PR vì chung dấu mã | Sau khi G1 gộp hoặc đóng |
| **G3a** Q13 | `state_paper.py`, kiểm thử | Song song G1, G2, gộp trước G3b |
| **G3b** Q12 | `plan_paper.py`, kiểm thử | Song song G1, G2 |
| **G4** ghép | `cycle_paper.py`, kiểm thử, rồi nghiệm thu §5 | Sau cả bốn |

Claude Code viết toàn bộ mã. GPT1, GPT2 giữ đặc tả và ca công khai của Q12, Q13. GPT4 giữ đề nghiệm thu G4. Đề G1 giao một ghế chưa từng tiếp cận [PR #232](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/pull/232) qua bất kỳ kênh nào, không phải người giữ hai đề trước. GPT3 hoặc GPT5 chấm L-09. Trong một gói, người viết, người giữ đề và người chấm là ba ghế khác nhau. Cần tệp ngoài trần thì dừng và phân xử.

## 5. Nghiệm thu

Chạy ở tiến trình mới, trên một commit, một môi trường, một bộ dấu, **sau khi mọi gói đã gộp**. Nhờ vậy lịch thu A và vòng đời tài sản được kiểm trên cùng một lịch sử.

**Khóa trước khi viết G4**, bởi người giữ đề, độc lập với ứng viên: trạng thái mở đầu S0 đối soát đủ tài sản và nghĩa vụ, có một khoản mua chờ về; giá tuyệt đối; lịch; chính sách; khoản A; và đáp số từng trường gồm hành động, căn cứ, lượng, quyền, từng dòng tiền, hai mức giá trị, từng biến động tài sản, kết quả xét lại. Không lấy giá từ đầu ra ứng viên. Không bắt buộc D0 phải là BUY.

| Lịch sử | Chỉ khác nhau ở | Đáp số phải có |
|---|---|---|
| Cặp 1 | Ngày thu A | Một bên mua thêm và tài sản đổi theo, một bên giữ |
| Cặp 2 | Ngày thu A | Một bên giữ, một bên bán tự nguyện |
| Cặp 3 | Ngày thu A, một cổng khác đang chặn | Hành động giống nhau, dư địa khác nhau |
| Cặp 4 | Giờ bán nốt trước hay sau hạn | Cuối kỳ cùng vị thế, phần quá hạn khác nhau đúng số đã khóa. Hạn giảm sớm hơn hạn ý định, giờ nhận chứng cứ giữ nguyên |
| Nhóm 5 | Mất cả vai A, chứng từ bị rút, chứng từ mâu thuẫn. Mỗi loại có một bên không cần giảm và một bên phải giảm vì căn cứ độc lập | Không khớp tăng nào từ chứng cứ bị chặn. Bên phải giảm vẫn giảm đúng lượng. Nghĩa vụ cũ vẫn tất toán |

Hai nhánh của cặp 1, 2 cùng trạng thái Q13 trước D1, không lệnh mở, khoản mua S0 đã tất toán, các khoảng trống hạn mức, tiền, thanh khoản và cửa khớp đều đủ, để tác động của A không bị cổng khác che.

Thêm tối thiểu 12 biến thể kín về giá, giờ, lượng khớp và nghĩa vụ, mỗi biến thể có quan hệ đáp số định trước. Máy chấm phải được thử trên một bản đúng và các bản sai trước khi khóa đề.

**Bản sai nào sau đây lọt thì không đạt.** Hoán đổi hai căn cứ giảm. Xóa nguyên vai A hoặc đổi chế độ sau khóa mà vẫn được mua. Đóng băng cả yêu cầu giảm độc lập khi chứng từ A hỏng. Trừ thẳng A(q − q²) khỏi tổng giá trị. Trừ A khỏi nền lặp. Lấy năm đã cộng A làm phần tiếp nối. Thuận dùng lịch mới mà ngược dùng lịch cũ. Suy trần từ lượng. Cổ phần về sớm một phiên. Một quyết định dùng hai lần với mã kế hoạch khác. Tất toán lại nghĩa vụ đã đóng. NAV lệch một đồng. Trạng thái Q13 thay bằng số tự điền. Kế hoạch mẫu thay kế hoạch thật. Nối một dòng cùng giây sau khóa. Giảm trễ mà báo đạt. Mã không phải `SYNTH_` ra được hành động.

Nhãn tối đa: `ACCEPTED_SYNTHETIC_ENGINEERING / NOT_VALIDATED`.

## 6. Ngân sách, dừng, hoàn tác

- Ba vòng chỉ dành cho chấm L-09 trước khi gộp, cộng dồn như đoạn LAWS.
- **Trước khi viết G4**, người giữ đề khóa cùng lúc: đề 1, đề 2 tương đương, một đề dự phòng, đáp số, máy chấm, danh sách biến thể. Công bố dấu băm và thứ tự dùng. Không soạn hay đổi đề nào sau đó.
- Đề 1 chạy một lần. Trượt thật thì mọi ca đã lộ thành hồi quy, sửa một lần qua L-09, rồi chạy đề 2 một lần. Trượt đề 2 thì dừng. Biên nhận cuối ghi rõ đạt ở lượt nào và mọi lần trượt.
- Đề 2 chỉ mở khi mọi ca hồi quy đã đạt và còn vòng L-09.
- Đề dự phòng chỉ mở khi một đề hỏng, thay đúng vị trí đề ấy, tối đa một lần. Đề hỏng không tính là một lượt. Đề hỏng do ghế không viết mã, không giữ đề, không điều phối kết luận, bằng chứng minh không có hành vi nào thỏa cả yêu cầu và phép chấm.
- Đề của G1 mở đúng một lần. Trượt hay hỏng đều đóng G1.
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

Đạt §5 nghĩa là phần mềm chạy đúng trên một doanh nghiệp giả. Không nói phần mềm chọn cổ phiếu giỏi, không mở hồ sơ thật, không mở Giai đoạn 2. Dòng tiền nền là lưu chuyển kinh doanh cộng đầu tư, một đại diện thô. Giữ `real_case_authorized=false`, `execution_available=false`, `actual_executable_quantity=0`.
