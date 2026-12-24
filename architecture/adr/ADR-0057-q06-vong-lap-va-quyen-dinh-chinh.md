# ADR-0057 — Q06 giữ mâu thuẫn khi các bản lặp tạo vòng

- Ngày đề xuất 25/12/2026. **PROPOSED · DESIGN ONLY · NO BUILD · NOT IMPLEMENTED · NOT VALIDATED**.
- ChatGPT (OpenAI) soạn và kiểm nội bộ. Claude Chat (Anthropic) đề xuất quy tắc vòng F-04. GPT1 (OpenAI) lập bảng quyền F-03. Chờ L-09 khác nhà cung cấp trên đúng HEAD và Chủ sở hữu quyết định gộp.
- [Phạm vi được giao trên #148](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/issues/148#issuecomment-8041143322) chỉ gồm thiết kế, CI và chuẩn bị hồ sơ chấm. Nền khảo sát `5d0b0200197238f9ed39c1389252e9886e4f6680`, cây `2b7fb6be932650206e127c5acf186bf8bb0fb5d7`. [BH-16 R4](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/pull/219#issuecomment-8037351222) là nhánh nháp riêng tại `dca6b43176852f6f58268f8685041b7efc8eceaf`.
- Áp dụng [L-07, L-09 và L-10](../../governance/LAWS.md), [ADR-0032](ADR-0032-tich-hop-synthetic-theo-hop-dong.md), [ADR-0037 §3](ADR-0037-thi-cong-song-song-theo-hop-dong.md), [ADR-0039](ADR-0039-bao-tri-loi-native-co-chung-cu.md), [ADR-0046](ADR-0046-bao-tri-xreport-dung-danh-tinh.md), [ADR-0056](ADR-0056-thoi-diem-q06.md). Giữ các giới hạn cũ. Không mở lại XREPORT, thay luật, đổi tín hiệu hay xét dữ liệu thật.

## 1. Quyết định đề xuất

Một vòng chỉ gồm các bản lặp khớp số không có nguồn gốc để đứng đầu. **Giữ số của vòng trong phép so mâu thuẫn.** Muốn bỏ tiếng nói của vòng phải có đính chính hợp lệ tới chính thành viên vòng. Ở nơi sử dụng có điều kiện quyền riêng, phải kiểm thêm quyền thực hiện việc loại đó tại mốc đang xét.

Phần thay thế có giới hạn. [Bộ phân giải](../../decision_support/q0607/kernel.py#L100-L153) hiện loại mọi bản lặp khớp khỏi cả hai việc chọn đầu và so số. Chỉ thay cách so số và giải thích khi còn vòng. Giữ thứ tự chọn đầu, kiểm giờ, quyền chung, quan hệ và từ chối hiện hành cho khung hợp lệ không có vòng. Không chọn đại diện tùy ý, hồi sinh bản cũ, từ chối ghi lịch sử, tự sửa liên kết hoặc chỉ bắt ngoại lệ.

## 2. Hợp đồng đọc tại mốc

1. Dùng nguyên [chỉ mục phiên bản và khung đang đọc](../../decision_support/q0607/view.py#L20-L58). Giữ lọc giờ khả dụng và giờ ghi của đường quyết định. Không dùng hồi cứu để cấp quyền. Dùng cùng đối tượng đích hiện hành đã tra theo `target_of` khi kiểm thời gian, khóa, số và lần theo quan hệ. Với khung đã biến đổi, cấm tra số gốc ngoài khung để đi tiếp. Giữ cách từ chối đích thiếu, sai khóa, khác số, sai chiều đính chính hoặc sai quyền. Kiểm độ chính xác trước chuyển đổi như ADR-0056.
2. Xét trên cùng khóa kinh tế. Mỗi bản `REPEAT` khớp giá trị quy về đơn vị cơ sở, chiều đo và tiền tệ có một cạnh tới đích hiện hành trong tập xét. Dừng tại bản không lặp. Chỉ đoạn khép kín của đường đang lần là vòng. Một nhánh dẫn vào vòng không phải thành viên. Gặp lại đoạn đã kết luận ở đường khác thì dùng lại kết luận, không đếm thêm vòng. Duyệt hữu hạn, không phụ thuộc thứ tự nhập, không đệ quy theo độ dài chuỗi. Không sáng tạo cạnh cho đích ngoài tập.
3. Giữ nguyên các lý do chặn cũ và kết quả xác định đích bị đính chính. Mỗi vòng còn hiệu lực đóng góp **một** trị số vào tập giá trị so sánh. Không cho thành viên hoặc nhánh lặp đứng đầu. Chỉ ngừng góp số của vòng nếu đích thực tế của một `RESTATEMENT` hợp lệ thuộc chính vòng đó. Giữ các ứng viên đính chính và xét xung đột giữa chúng như cũ. Không áp ngoại lệ của một vòng cho vòng khác. Giữ `STALE_REPEAT_IGNORED` khi thích hợp.
4. Chặn bằng `AMBIGUOUS`, không có đầu, khi còn lỗi chặn, không còn ứng viên đứng đầu dù có vòng, hoặc tập số có hơn một giá trị. Khi khác số phải có `CONFLICTING_UNRESOLVED_OBSERVATIONS`. Tập đầu vào thật sự rỗng vẫn trả `NONE`. Nếu chỉ có một số và có gốc ngoài vòng hợp lệ, chọn theo thứ tự cũ và giữ cảnh báo. Gốc ngoài vòng nghĩa là gốc theo quan hệ đã khai, chưa xác minh độc lập về kinh tế.
5. Dùng mã chung `REPEAT_CYCLE` đứng trước các lý do khác khi còn vòng, một mã cho toàn lần phân giải. Khi cần kiểm đếm, truy từ khung đã ghim theo từng vòng trong bằng chứng kiểm nội bộ. Không đưa ID, số, kích thước vòng hoặc văn bản nguồn vào mã này. Giữ danh sách ứng viên theo định nghĩa có thể đứng đầu. Không đưa thành viên vòng vào căn cứ, kể cả khi chặn.

Lựa chọn ở mục 5 thu hẹp đề xuất F-04. Dạng `REPEAT_CYCLE:<12 ký tự>:N=2` lọt phép xóa hậu tố của BH-16 R4. [Đường đọc thẻ](../../decision_support/q08q10_slice.py#L236-L262) chỉ chuyển ba lý do đầu khi chặn và không chuyển danh sách lý do khi đã chọn được số. K5 yêu cầu cảnh báo tại bộ phân giải. Chưa hứa cảnh báo hiện trên thẻ thành công. Cần lệnh riêng nếu phải đổi lược đồ, nơi hiển thị hoặc cách truyền lý do. Không dùng sự vắng mặt của cảnh báo trên thẻ để xác nhận sạch vòng.

## 3. Bằng chứng và đối chứng công khai

A gốc ghi 100. B ghi 100 lặp A. Ghi thêm A′ thay A trong cùng tài liệu và khai lặp B. B nay trỏ tới A′ theo lịch sử hiện hành. Chỉ dùng API ghi thông thường. Tên chữ cái trong bảng là nhãn tài liệu hoặc phiên bản. C là gốc ngoài vòng. R là đính chính đủ quyền chung, cùng khóa, khả dụng muộn hơn đích. Kiểm nền ngoài kho trên dữ liệu giả lập, CPython 3.12.16, PyYAML 6.0.3, Linux x86_64, UTC, UTF-8, PYTHONHASHSEED=0.

| Ca | Tình huống | Đã đo ở nền | Phải có sau bảo trì |
|---|---|---|---|
| K1–K4 | Vòng hai đỉnh, ba đỉnh, bảy đỉnh kèm nhánh, hai vòng rời 100 và 90 | Cả bốn văng `IndexError` | Đều chưa phân định, K4 có xung đột |
| K5 | C = 100 | Chọn C, không lý do | Chọn C và ghi cảnh báo vòng |
| K6 | C = 90 | Chọn C, không lý do | Chặn do 100 khác 90 |
| K7 | A′ = 101 khác B | Chưa phân định | Giữ `REPEAT_MISMATCH` |
| K8 | R sửa A′ thành 80 | Chọn R | Giữ R nếu đủ mọi quyền cần thiết |
| K9 | D lặp B, R chỉ sửa D thành 80 | Chọn R | Chặn do vòng 100 còn hiệu lực |
| K10–K11 | Đọc trước A′, hoặc sau khi A″ được ghi lại là gốc | Chọn A hoặc A″ tương ứng | Giữ cả hai và giữ nguyên lần đọc quá khứ |
| K12 | A gốc, B lặp A, C = 90 | Chưa phân định | Giữ xung đột |
| K13 | A′ lặp B, B đính chính A hợp lệ, cùng số | Chọn B | Giữ B, đường lặp dừng tại đính chính |

13/13 là độ khớp với dự đoán về **lỗi và hành vi cũ**. Chưa có bản sửa. Thử thêm khi thi công với thứ tự hợp lệ đảo, hai vòng cùng số, nhiều nhánh cùng đích, một vòng được sửa và một vòng còn lại, chuỗi dài, khung biến đổi, đúng T và T ± 1 µs, sai đích, thời điểm sai và các nhánh từ chối cũ.

## 4. Ranh giới riêng của BH-16

Quyền làm căn cứ, quyền loại đối trọng và quyền công bố kết quả là ba phép kiểm. [Q06 kiểm vai trò chung](../../decision_support/q0607/registry.py#L292-L293). Không gắn điều kiện riêng của TT200 vào mọi người đọc. Với [BH-16 tại R4](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/blob/dca6b43176852f6f58268f8685041b7efc8eceaf/decision_support/q10_conditional_report.py#L123-L194), việc chỉ lọc các ứng viên sau khi chọn đầu không khôi phục được đối trọng đã biến mất.

- Giữ khung TT200 gốc chưa ánh xạ, đúng khóa, kỳ, đơn vị và thời điểm. Xét quyền từng phiên bản W có thể loại một số, kể cả W không đứng đầu. W cần đủ quyền trực tiếp tại mốc, đúng tài liệu, ISSUER, chỉ mục độc lập nhất quán về kỳ và phạm vi, nguồn không rỗng sau bỏ khoảng trắng, nhóm tài liệu hợp lệ và không có chứng cứ bị bác hay xung đột. Cần thêm quan hệ đính chính hợp lệ tới đúng đích hiện hành. Quyền không truyền giữa hai dòng của cùng tài liệu.
- Kết quả tại nơi dùng phải còn đứng vững khi cùng lúc vô hiệu hóa tác dụng loại đối trọng của **mọi** W không đủ quyền riêng. Giữ bản thân các quan sát trong phép so và các lý do chặn chung. Giữ hiệu lực của các đính chính đủ quyền khác. Đây là điều kiện kiểm, không cho sao chép bộ phân giải hay sửa kho. Nếu hai đường đọc bất đồng, không chứng minh được quyền, hoặc kết quả phụ thuộc vào lần loại không hợp lệ thì chặn phần phụ thuộc. Không nâng một kết quả Q06 đang chặn lên có số. Bản phụ đồng trị không đủ quyền, không được chọn và không gây thay đổi không tự làm hỏng dòng đủ căn cứ.
- Khi chặn một dòng, giữ dòng kia nếu độc lập. Rút chênh lệch và tỷ số. Không xuất giá trị hay dấu nhận diện của bản bị bác, kể cả tiền tố trong lý do. Không mượn kết quả trước khi bị rút quyền.

Đối chứng F-03 dùng SYNTH_STEEL FY2025 hợp nhất. B03.02 có X = Z = W = 5.000, Y = 4.800. Đối xứng B03.21 có X = Z = W = −9.000, Y = −8.800. Z sửa X, W xin sửa Y, Z khả dụng trước W. T là `2026-04-15T09:00:00+07:00`, T₁ sau 1 µs. Giữ 12 nhánh × 2 mốc và 8 nhóm đối chứng GPT1. Chỉ hai lượt có chỉ mục đúng ở T₁ cho 4.000 và 9/5. R4 mở sai 8/24. Phải thử riêng W đúng quyền nhưng sửa nhầm đích, W sửa đúng nhưng khác số Z, nhiều W thiếu quyền cùng tác động, và W bị bác sau T.

Kiểm giao F-03 × F-04 tách riêng. Thay Y bằng vòng Y′ và B cùng số Y, D lặp B. X, Z và W giữ số như trên. Đo cả hai dòng trên R4, tổng 16 lượt. Mỗi nhánh giữ nguyên quá khứ. Sáu lượt ở T₁ mở sai dù phát lại khớp.

| Nhánh | Tác động của W | Yêu cầu T → T₁ | R4 tại T₁ |
|---|---|---|---|
| I1 | Sửa Y′, chỉ mục vắng rồi sai kỳ | Chặn → chặn | Mở sai |
| I2 | Sửa Y′, chỉ mục vắng rồi đúng | Chặn → đủ | Đúng |
| I3 | Chỉ sửa D, chỉ mục vắng rồi đúng | Chặn → chặn | Mở sai |
| I4 | Sửa Y′, đủ tại T, chứng cứ FAIL đúng phiên bản tại T₁ | Đủ → chặn | Mở sai |

## 5. Nơi dùng và điều kiện dừng

- **Q07 V3.** Tại `2026-04-15T03:00:00Z`, giữ C của mẫu SYNTH_ISS3, A và B cùng cao hơn C một đơn vị hiển thị. Đổi quan hệ của A′ từ gốc sang lặp B. Cả B02.20 (giả thuyết) và B03.30 (dẫn xuất) chuyển từ `NEEDS_REVIEW` sang `BUY` giả lập, `qualified=true`. Phải tiếp tục chặn. K1 hiện làm văng đường giả thuyết và chặn đường dẫn xuất với lý do lỗi danh sách. Phải có bản ghi và lý do chưa phân định, không tăng rủi ro.
- **XREPORT.** K1 ở B01.110 của doanh nghiệp khác chung khung có thể làm [quét B03.70](../../decision_support/q0607/paper.py#L140-L176) văng trước khi ghi quyết định. K6 có thể nối nhầm C cùng nhóm. Cả hai phải bỏ cặp thiếu căn cứ, giữ `EFFECTIVE_B01_110_AMBIGUOUS` và không cản quyết định độc lập. Không đổi tiêu chuẩn ghép cặp, dòng B03.70 trực tiếp hoặc quy tắc kỳ so sánh.
- **Hậu kiểm.** Sau quyết định, tạo vòng ở B03.20. Không có C thì văng. Có C khác số ghi sau quyết định thì đường hậu kiểm không dùng tính lại phản thực có thể kết luận lỗi từng biết hoặc thay đổi sau quyết định tùy giờ khả dụng. Đường có tính lại phản thực còn gặp `LookupError` trong ca thử. Phải giữ `DATA_AMBIGUOUS_AT_REVIEW`, tránh quy lỗi hoặc công nhận sửa đổi do C và vẫn phát lại được bản gốc. Không mở rộng sửa mọi nguyên nhân lỗi phản thực.
- **Thẻ v2 và Q10.** K6 tại khấu hao 5.000 đối lập 4.800 làm thẻ từ `BLOCKED` chuyển sang tính EBIT 10.200 và FCFF 2.460 trên 4.800. K9 cũng lọt. Phải chặn trước phép tính, giữ K5 và K8 hợp lệ. Kiểm hồi quy BH-14/15/18/20, nhất là [BH-20](../../decision_support/q10_price_volume.py) nhận kho bên ngoài. Đối chiếu đúng nền sau mỗi thay đổi. Không suy kết quả BH-12 hay các PR khác từ đây.

## 6. Phạm vi, kiểm nhận và hoàn tác

PR này chỉ thêm ADR, một dòng chỉ mục và ghi chú A.1. Để thi công sau này cần Chủ sở hữu gộp thiết kế sau CI và L-09, rồi lệnh #148 riêng đáp ứng ADR-0037 §3. Dự kiến kiểm F-04 trước trên bản sao nền, một người viết, trần đề xuất là `decision_support/q0607/kernel.py`, `tests/test_q0607_v3.py` và bảng ghim bổ sung trong `tests/test_q08q10_slice.py`. Giữ nguyên bảng ghim cũ. Nếu không đủ, dừng và trình lại phạm vi. BH-16 chỉ xét sau khi xác nhận lại nền Q06 và có quyền riêng. Chưa cấp R5, không đẩy thay đổi #219.

Trước mỗi lượt phải khóa mã nguồn, kỳ vọng, chứng cứ đối chiếu, môi trường, quyền, người kiểm biệt lập, ngân sách và điểm dừng. Chạy lại các đường trên, kiểm lịch sử cùng mốc, hai phía mốc và ca không có vòng. Với đầu vào hợp lệ, so nội dung tách khỏi dấu mã và băm bao ngoài. Cùng mã phải phát lại khớp. Khác mã, khi đủ tiền điều kiện, V3 từ chối bằng `RUNNING_CODE_DIFFERS_FROM_LOCKED_PINS` và thẻ v2 bằng `RUNNING_CODE_DIFFERS`. Không ghim lại hồ sơ cũ. Giữ nguyên 161, ADR-0050, năm PR đóng băng, REAL/PIT và mọi quyền thực thi.

Dừng ngay trước tích hợp nếu còn một lần mở sai, chặn oan, lộ dữ kiện, văng lỗi, thay đổi nghiệp vụ không giải thích được hoặc sai lịch sử. Giữ chứng cứ và cô lập kết luận phụ thuộc ngay khi phát hiện. Nếu đã chuyển kết quả, báo Chủ sở hữu trong một ngày và trình bản đảo trong tối đa ba ngày kể từ xác nhận. Đảo trọn phần thay đổi cùng các kiểm và dấu mới của chính lượt đó trên bản sao sạch, kiểm cây Git và phát lại bằng mã gốc. Không xóa dữ kiện, lịch sử hoặc thay đổi của PR khác. Đối với thiết kế, đảo riêng ba phần tài liệu trên cùng một PR qua CI, L-09 và Chủ sở hữu.

## 7. Ảnh hưởng tới ARCHITECTURE.md

A.1 ghi nhận rủi ro đối với Q06 và các nơi dùng trong giai đoạn 1 theo [ADR-0055 §6](ADR-0055-hai-ai-danh-muc-gia-lap.md). Không nâng trạng thái năng lực, không mở giai đoạn 2.
