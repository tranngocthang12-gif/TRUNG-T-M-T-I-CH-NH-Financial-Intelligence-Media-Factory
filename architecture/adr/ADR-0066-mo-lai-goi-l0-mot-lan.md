# ADR-0066 — Mở lại gói L0 đúng một lần, khi máy chấm của đề kín tự mâu thuẫn

- Ngày 29/12/2026. Claude (Anthropic) đề xuất, cùng hãng với người viết L0. Người chấm: PENDING, phải ngoài Anthropic. Chủ sở hữu gộp: PENDING.
- Chủ sở hữu đã chọn hướng «Mở lại, thi đề thứ ba» lúc 20:13 ngày 29/12/2026 giờ Việt Nam, trong chat dự án. Lựa chọn ấy cho phép soạn ADR này, không thay việc chấm và gộp.
- Nền `365e6bbda028c03db7cc7a184ac1dddb2975b59c`.
- PROPOSED / DESIGN ONLY / NO BUILD. Có hiệu lực sau CI, L-09 khác nhà cung cấp đúng HEAD và Chủ sở hữu gộp. Gộp ADR này không phải là nhận gói L0 và không tự cấp lệnh nào.

## 1. Việc đã xảy ra

1. Gói L0 của [ADR-0064 §5](ADR-0064-mot-lich-su-quyet-dinh-ke-hoach-tai-san.md) được cấp một ứng viên, một đề kín, một lần mở, theo [#148/8183559653](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/issues/148#issuecomment-8183559653). Ứng viên là PR #232, HEAD `ffe7425c4be110a07294dc93701c1c2f8085a7b9`.
2. Đề một do GPT2 (OpenAI) giữ, mở một lần, ra 10 trên 12 ca. Hai ca K04 và K11 đòi ba sổ không tăng ở lượt thiếu đăng ký, đồng thời đòi có bản ghi Slice trùng với nền ở đúng lượt ấy. Người giữ đề tự báo lỗi, xem [#148/8185408878](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/issues/148#issuecomment-8185408878).
3. Ghế điều phối cho soạn đề hai. Đề hai do GPT4 (OpenAI) giữ, ra 16 trên 16 ca, [#148/8186253793](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/issues/148#issuecomment-8186253793).
4. GPT3 (OpenAI) chấm L-09 tại [PR #232/8186652158](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/pull/232#issuecomment-8186652158): sáu điểm kỹ thuật đạt, một góp ý, một lỗi chặn về quy trình. Mở đề không phân định đã kích hoạt điều kiện dừng của ADR-0064 §7. Điều phối không có quyền tự cho thi lại.

Kết luận của GPT3 được giữ nguyên. Tới khi ADR này có hiệu lực, L0 ở trạng thái đã dừng.

Trong cùng ngày, L1 tới L4 dừng vì lý do khác: bản đăng ký doanh nghiệp giả lập không có nghiệm dương, xem [#148/8186782402](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/issues/148#issuecomment-8186782402). ADR này không mở lại phần ấy. L0 vẫn có giá trị riêng vì sửa lỗi ghi sổ khi lượt gọi bị từ chối theo [ADR-0062 §1](ADR-0062-q07-kiem-tra-truoc-khi-ghi.md), và ADR-0064 §6 ghi rõ L0 không chờ bước đăng ký ấy.

## 2. Quyết định

Mở lại L0 đúng một lần, với đủ bảy điều kiện sau. Thiếu một điều thì L0 vẫn dừng.

1. **Lệnh mới.** Cần lệnh BUILD mới trên #148, ghi nền, tệp, dấu, người giữ đề, người chấm và ngân sách. Lệnh cũ 8183559653 đã hết hiệu lực. Ngân sách sửa mã là 0: ứng viên giữ nguyên byte hai tệp của `ffe7425`. Cần đổi một byte thì L0 đóng.
2. **Đề ba.** Do một ghế chưa viết, chưa giữ đề, chưa chấm L0 và chưa xem PR #232 soạn. Đề một và đề hai đã công bố kết quả nên chỉ dùng hồi quy nếu cần, không lấy điểm, không dùng làm căn cứ nhận. Kết quả 10 trên 12 và 16 trên 16 giữ nguyên, không tính lại.
3. **Thử máy chấm trước khi khóa.** Trước khi thấy ứng viên, người giữ đề phải chạy máy chấm trên nền, trên một bản sửa đúng do mình tự viết và trên ít nhất bốn bản sửa sai. Nền phải hỏng đúng các ca đã dự kiến. Bản sửa đúng phải đạt mọi ca. Mỗi bản sửa sai phải có ít nhất một ca bắt được, trong đó có bản nối Slice trước V3, là lỗi mà lớp hồi quy hiện nay để lọt.
4. **Xác nhận lỗi của đề một.** Trước lệnh mới, một ghế ngoài Anthropic, không phải GPT2, mở gói đề một do điều phối chuyển, đúng SHA-256 `507f20196227bcd2455cb0ae03ed1d3f08327dc10ef344e13d1ae0f23aa85694`, ghi dấu tệp máy chấm và số dòng, rồi trả lời hai câu ở §4. Biên nhận đăng trên #148. Không xác nhận được thì L0 vẫn dừng.
5. **Thứ tự không đảo.** ADR có hiệu lực, xác nhận ở điều 4, lệnh mới, đăng dấu đề ba trên #148, mở đề một lần trên đúng HEAD, rồi một ghế ngoài Anthropic chấm L-09 lại. Đề ba được soạn ngoài kho trước khi ADR có hiệu lực, nhưng đó chỉ là chuẩn bị, chưa phải khóa dấu và không tạo quyền mở. ADR không được gộp thì bỏ đề ba.
6. **Biên nhận đủ ba lần.** Mọi hồ sơ nhận gói phải ghi cả ba lần mở: đề một 10 trên 12, không phân định; đề hai 16 trên 16, không dùng để nhận; đề ba theo kết quả thật.
7. **Kết cục cuối.** Một ca hỏng, hoặc lại không phân định được, thì L0 đóng hẳn. Không đề bốn, không ADR nào khác để cứu ứng viên này.

Điều 3 áp dụng cho mọi đề kín về sau của làn này, ngay từ lần khóa đầu tiên.

## 3. Điều khoản được thay, chỉ trong phạm vi này

| Điều khoản | Thay bằng | Phần giữ nguyên |
|---|---|---|
| ADR-0064 §7: «Dừng đúng phần phụ thuộc khi … mở đề không phân định được trạng thái» | Riêng L0, lần dừng ngày 29/12/2026 được mở lại một lần theo §2 | Mọi gói khác dừng như cũ |
| ADR-0064 §7: đề kín đạt «trong một lần chấm», «Không đổi đề, kỳ vọng hay mẫu số sau kết quả». [ADR-0039 §3](ADR-0039-bao-tri-loi-native-co-chung-cu.md): không chạy lại hay đổi đề cũ | Riêng L0, căn cứ nhận là đề ba, dù kết quả hai đề trước đã biết. Căn cứ nhận được chuyển sang đề khác sau khi đã biết kết quả, được phép đúng một lần | Đề một và đề hai không sửa, không chạy lại, không tính lại: 12 ca và 16 ca giữ nguyên kỳ vọng và mẫu số. Đề ba có mẫu số riêng, không ghép, không trừ, chấm một lần, không đổi kỳ vọng hay mẫu số sau khi mở. Vì vậy quy tắc không sửa kỳ vọng hay mẫu số sau kết quả ở [LAWS](../../governance/LAWS.md#L49), ADR-0037 §3 và [ARCHITECTURE A.1](../ARCHITECTURE.md#L64) được giữ, không bị thay |
| Khóa đề trước mã: [ADR-0062 §§3, 4](ADR-0062-q07-kiem-tra-truoc-khi-ghi.md), [ADR-0037 §3](ADR-0037-thi-cong-song-song-theo-hop-dong.md), ADR-0039 §4, [ADR-0059 §7](ADR-0059-q07-giu-lich-su-hai-dau.md) «kỳ vọng và đề độc lập trước mã», [ARCHITECTURE A.1](../ARCHITECTURE.md#L64) «expected và calibration observer known-good/known-bad trước candidate», [B.5](../ARCHITECTURE.md#L171) «expected khóa trước code» | Riêng đề ba được khóa sau mã và trước khi mở. Bù lại: mã đứng yên ở `ffe7425` từ trước khi soạn đề ba, ngân sách sửa bằng 0, người giữ đề khai chưa xem PR #232, máy chấm thử theo §2 điều 3 | Tiêu chí ở ADR-0062 §3 có trước mã và không đổi. Mọi gói khác khóa đề trước mã |
| ADR-0037 §3: phạm vi mới phải khác việc cứu ứng viên hết ngân sách, không cấp lượt thử lại cho ứng viên cũ. [ADR-0034 §4](ADR-0034-b1-hop-dong-kinh-te-nhat-quan.md), [ADR-0044 §4](ADR-0044-mot-issuer-nen-kinh-te-va-bien-luu-giu.md): không ADR tiếp theo để cứu thất bại. [ADR-0033 §4](ADR-0033-phuc-hoi-b1-lat-cat-hep.md): bác phạm vi chỉ lặp lại việc cũ. ARCHITECTURE A.1: chỉ chạy lại theo giao thức được cấp trước; B.5: không đổi tên để mở lại slot đã dừng | Riêng L0 được dùng lại đúng byte của `ffe7425` cho lệnh mới, chỉ vì dụng cụ đo hỏng theo §4 và Chủ sở hữu đã chọn. Đây là ngoại lệ, không phải cách hiểu mới của các điều ấy | L-07 và «không cứu slot đã đóng» của [LAWS](../../governance/LAWS.md#L55) không bị thay, xem §4. Ứng viên hỏng một ca do chính nó thì không được cứu. Không gói nào khác được viện hàng này |
| ADR-0064 §7: phần hoãn ở §3 hết hiệu lực khi gói dừng | Phần hoãn ở hàng «bên giữ lịch sử hai mốc» có lại cho riêng L0, tới khi L0 gộp hoặc đóng | Người giữ đề độc lập, L-09, L-10. Lịch sử tạo ra không được gọi là đã giữ độc lập |

ADR-0062 §4 còn một vế giữ nguyên: lượt mới không kế thừa quyền, lượt thử hay đề cũ. Quyền phải cấp lại bằng lệnh mới, kết quả đề hai không dùng để nhận. Thứ duy nhất được dùng lại là byte của ứng viên, theo hàng thứ tư. Bảng dẫn những nơi đã tìm thấy hai quy tắc được nới cho riêng L0: khóa đề trước mã ở hàng ba, và không dùng lại ứng viên sau một lượt dừng ở hàng tư. ADR khác hoặc ARCHITECTURE.md nhắc lại đúng một trong hai quy tắc ấy thì cũng được nới cùng mức, chỉ cho L0, chỉ một lần. LAWS không bị nới. Điều khoản khác không có trong bảng thì giữ nguyên hiệu lực.

## 4. Vì sao đây không phải cứu một lượt thất bại

ADR-0034 §4 và ADR-0044 §4 cấm mở ADR chỉ để cứu một lượt thất bại. ADR-0037 §3 cấm mở lệnh thi công chỉ để cứu ứng viên đã hết ngân sách. L-07 cấm dùng tên mới để né cổng. Khác biệt phải chứng minh được mà không dựa vào việc ứng viên đúng hay sai:

- Ở K04 và K11, máy chấm đòi hai điều ở cùng một lượt: sổ Slice không tăng, và có bản ghi Slice trùng nền, lấy từ kết quả trả về hoặc từ bản vừa nối. Lượt ấy phải ném `ValueError` nên không trả bản ghi nào. Sổ không tăng nên không có bản vừa nối. Nếu mô tả này đúng thì không chương trình nào đạt cả hai, kể cả một bản sửa hoàn hảo, và lỗi nằm ở dụng cụ đo.
- Căn cứ hiện có là lời khai và nhật ký của chính người giữ đề một. Vì vậy §2 điều 4 đòi một ghế khác trả lời, có số dòng: (a) phép so lấy bản ghi Slice ở đâu; (b) sổ của hai ca có mang sẵn một bản ghi trùng nền mà phép so chấp nhận được không.
- Phép kiểm để bác lập luận này: chỉ ra một chương trình đạt cả hai đòi hỏi ở K04 hoặc K11. Có thì ADR này sai căn cứ, phải bị bác, hoặc rút nếu đã gộp.
- LAWS cấm cứu slot đã đóng, và ADR không thay được LAWS. Suất cũ theo lệnh 8183559653 vẫn đóng: không chấm lại, không đổi kết quả, không dùng lại quyền. Suất mới có lệnh, đề và người giữ đề khác. Thứ duy nhất đi qua là byte của ứng viên, và chỉ sau khi điều 4 xác nhận dụng cụ đo hỏng. ARCHITECTURE đòi [tách lỗi sản phẩm với lỗi dụng cụ](../ARCHITECTURE.md#L64) và cho mở đúng phạm vi theo lệnh riêng, không hồi tố, [khi có điều kiện thực sự mới](../ARCHITECTURE.md#L158). Người chấm thấy như vậy vẫn là cứu suất đã đóng thì phải bác ADR này, và L0 đóng. Muốn đi tiếp khi ấy phải có Chủ sở hữu sửa LAWS, không phải thêm một ADR.
- Ứng viên không được sửa để thi lại, nên không có chuyện dò đáp án bằng nhiều bản mã.

Điểm yếu còn lại: người đề xuất cùng hãng với người viết L0, và ứng viên đã công khai từ trước khi soạn đề ba. Điều kiện 2, 3 và 4 ở §2 giảm rủi ro ấy chứ không xóa hết. Người giữ đề phải khai rõ đã xem gì.

## 5. Hoàn tác và ranh giới

- Rút bằng một PR đảo hai phần thêm: ADR này và dòng chỉ mục. Nếu L0 đã gộp thì đảo riêng hai tệp của L0 theo ADR-0062 §4.
- Hết hiệu lực khi L0 gộp hoặc đóng, hoặc hết ngày 31/01/2027 giờ Việt Nam mà chưa mở đề ba.
- Không đổi `governance/LAWS.md`, `state/`, trần tệp, trạng thái dừng của L1 tới L4, năm PR đóng băng #165 #167 #172 #175 #187, ADR-0050 WAIT_CUSTODIAN, 161, REAL/PIT. Không chi phí, API trả phí hay giao dịch.
