# ADR-0064 — Một lịch sử giả lập đi trọn quyết định, kế hoạch, tài sản và xét lại

- Ngày 29/12/2026. Claude (Anthropic) đề xuất theo yêu cầu của Chủ sở hữu. Người chấm: PENDING, phải ngoài Anthropic. Chủ sở hữu gộp: PENDING.
- Bản 7. Bản 2 đã đối chiếu bảng 16 điều khoản do Claude Code rà cùng ngày, hai bên cùng Anthropic nên việc này không thay L-09. Bản 3 vá hai chỗ hở ở §4 do GPT1 và GPT2 (OpenAI) nêu khi soạn giao diện ngoài kho. Claude tính lại 12 ca của mỗi bên bằng mã riêng rồi tự viết câu sửa. Bản 4 thêm quy tắc mỗi quyết định dùng một lần và ý định hết hạn không sống lại, sau khi GPT1, GPT2 và Claude tính riêng sáu ca ghép và ra cùng số, cùng ba chỗ cần làm rõ do phiên mở PR #231 nêu. Bản 4 cũng buộc chấm yêu cầu giảm tại đúng hạn, theo phản ví dụ của GPT1 khi đối chiếu giao diện chung. Bản 5 sửa ba lỗi chặn do GPT3 (OpenAI) nêu khi chấm L-09 vòng một tại `da00994`: L0 và L1 tranh dấu mã, bất khả thi đã chứng minh vẫn ghi `UNKNOWN`, phép cắt B2 bác oan. Bản 5 cũng khóa điều kiện ghi hết hạn theo phản ví dụ của GPT2. Bản 6 sửa lỗi chặn còn lại do GPT3 nêu khi chấm vòng hai tại `ace6fce`: có quyết định và đủ cổ phần trước hạn nhưng không còn lúc nào khớp kịp hạn vẫn ghi `UNKNOWN`. Bản này nhận thêm hai góp ý của GPT3 về đáp án B4 và phạm vi khớp tới muộn, cùng ba chỗ hở do GPT1, GPT2 nêu khi đối chiếu giao diện: lượng giảm phải tròn lô, khớp trái với lệnh gốc, Q14 đọc quá mốc T. Phiên giữ PR #231 nêu thêm hai chỗ trước khi đẩy: chia lượng qua hai quyết định, và Q13 chưa trả lời khi đã hết cửa khớp. Bản 7 sửa lỗi chặn GPT3 nêu khi chấm vòng ba tại `6c12d7c`: thứ tự ưu tiên giữa bằng chứng bất khả thi đã có và việc thiếu câu trả lời của Q13. Phiên giữ PR #231 nêu thêm chỗ lệnh ra tại D1 chưa có kết cục khi tới T. Đây là vòng sửa thêm, làm theo quyết định một lần của Chủ sở hữu ngày 29/12/2026.
- Nền `a0f186ace6d08eee3034a3ae665d532785ae1d72`, cây `f11d37e9abcfe3d2318af7a1a37df12f52a4d85a`.
- PROPOSED / DESIGN ONLY / NOT IMPLEMENTED / NOT VALIDATED / NO BUILD. Có hiệu lực thiết kế sau CI, L-09 khác nhà cung cấp đúng HEAD và Chủ sở hữu gộp. Gộp không tự cấp PRECODE, SEAL, BUILD, INTEGRATE hay RELEASE. Số 0063 để trống, từng dự kiến cho phần bảo trì nay là gói L0 ở §5.

## 1. Quyết định

Mở đúng một phạm vi kỹ thuật giả lập, hữu hạn, để trả lời một câu hỏi: **cùng một thay đổi chứng cứ có truyền đúng qua quyết định (Q07), kế hoạch (Q12), trạng thái tài sản (Q13) và xét lại (Q14) trên một lịch sử hay không?** Đây là mốc hai kỳ quyết định và một sự kiện đổi thông tin của [ADR-0032 §4](ADR-0032-tich-hop-synthetic-theo-hop-dong.md), theo thứ tự ghép B1 → B4 của [ADR-0037 §4](ADR-0037-thi-cong-song-song-theo-hop-dong.md).

Giữ một kiến trúc và một đường tính. Không động cơ thứ ba, không bộ định giá thứ hai, không API U riêng, không sổ đăng ký mới. Kết quả tốt nhất có thể nhận là đúng về kỹ thuật trong thế giới giả lập. Không suy ra lợi thế đầu tư, chất lượng nguồn thật hay năng lực dự báo.

## 2. Khác các lượt đã đóng ở điểm nào

[P2-A](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/issues/148#issuecomment-7621902965) dừng trước BUILD vì thiếu bằng chứng đăng ký công khai có trước phép tính số. Lượt ấy không bác bỏ đường U và cũng không nghiệm thu đường U. Biên nhận đóng yêu cầu căn cứ mới thực chất và phạm vi duyệt riêng cho mọi hướng sau này.

| | P2-A | Phạm vi này |
|---|---|---|
| Câu hỏi | Dựng được bộ sinh U đúng số học không | Thay đổi chứng cứ có tới được nơi dùng qua bốn mắt xích không |
| Nơi dùng | Cố ý không gọi Q07 | Q07, Q12, Q13, Q14 thật là đối tượng kiểm |
| Đăng ký | Một lệnh gộp, tính số trước khi có mốc ngoài | Hai lượt tách nhau, xem §6 |
| Dữ liệu | Doanh nghiệp, giá, hạt giống, kỳ vọng riêng | Không dùng lại phần nào, kể cả để hiệu chỉnh |

Căn cứ có sau khi P2-A đóng, đều nằm ở phía nơi dùng:

1. Lượt gọi bị từ chối vẫn để lại dấu trong sổ, đo được 1/1/0 và 1/0/0 ở [ADR-0062 §1](ADR-0062-q07-kiem-tra-truoc-khi-ghi.md).
2. Lát lịch sử của hậu kiểm cắt theo giờ nên nhận cả dòng nối sau khóa nhưng trùng giờ, [ADR-0059](ADR-0059-q07-giu-lich-su-hai-dau.md), thấy ở [`_cut`](../../decision_support/q0607/postmortem.py#L93-L100). Phần dùng số đã bị bác theo ADR-0058 đã có bảo trì riêng, không tính ở đây.
3. Chỉ dời ngày thu một khoản cũ thì công thức vốn lưu động theo doanh thu không truyền được phần chênh, [ADR-0061 §1](ADR-0061-q07-su-dung-phan-tich.md).
4. Q07 chỉ đọc bốn vai dữ kiện tài chính tại [`derive_inputs`](../../decision_support/q0607/paper.py#L262-L269). Chứng cứ ngoài bốn vai ấy không tới được quyết định.

[ADR-0044 §4](ADR-0044-mot-issuer-nen-kinh-te-va-bien-luu-giu.md), ADR-0034 §4 và [L-07](../../governance/LAWS.md#L71) cấm mở ADR tiếp theo chỉ để cứu một lượt thất bại, hoặc dùng tên mới để né cổng. [ADR-0033 §4](ADR-0033-phuc-hoi-b1-lat-cat-hep.md) buộc bác phạm vi chỉ lặp lại việc cũ dưới tên khác. ADR này phải chịu đúng phép kiểm ấy. Nếu người chấm hoặc người giữ đề chứng minh được bốn căn cứ trên không tạo câu hỏi khác P2-A thì dừng tại đây, trước khi dựng dữ liệu. Chỉ thay tên doanh nghiệp, ngày hoặc giá không phải khác biệt.

## 3. Điều khoản được thay, chỉ trong phạm vi này

| Điều khoản hiện hành | Thay trong phạm vi này | Phần giữ nguyên |
|---|---|---|
| [ADR-0044 §§3–4](ADR-0044-mot-issuer-nen-kinh-te-va-bien-luu-giu.md): một suất P2-A, không doanh nghiệp thứ hai. [ADR-0034 §4](ADR-0034-b1-hop-dong-kinh-te-nhat-quan.md): không bộ mẫu thứ hai. [ADR-0061 §6](ADR-0061-q07-su-dung-phan-tich.md): không dựng doanh nghiệp mới | Cho đăng ký đúng một doanh nghiệp giả lập mới, tên miền riêng, qua §6. Thất bại thì phạm vi này đóng, không có doanh nghiệp tiếp theo | Không cấp lại suất cũ, không chấm lại, không chỉnh giá, miền hay rủi ro theo kết quả. P2-A, P2-B, P3 giữ trạng thái đã ghi. Miền kinh tế O1–O3 và hợp đồng U |
| ADR-0044 §3 và ADR-0061 §6: P3 chờ P2-B, chưa mở Q12, Q13, Q14. ADR-0033 §4 và ADR-0034 §4: đạt B1 rồi mới xét B2, B3, B4 | Thiết kế cả bốn mắt xích trong một phạm vi, chỉ qua các gói L1–L4. Các gói này không chờ P2-B hay P3 và không mở chúng | Ghép theo thứ tự B1 → B4. Q12 V0, Q13 R1, Q14 V0 vẫn đóng. Không mở danh mục nhiều mã hay bộ quét |
| [ARCHITECTURE A.1, hàng Q09](../ARCHITECTURE.md#L27) và B.5: không nối Q09→Q07 cấp quyền | Q07 được gọi phép tính U của Q09 để ra quyết định giấy trên doanh nghiệp giả lập của phạm vi này | Thẻ Q08–Q10 không cấp quyền. U đứng riêng vẫn NO_NEW_CODE |
| [ARCHITECTURE A.1](../ARCHITECTURE.md#L60): NO_NEW_PRODUCTION_BUILD. [ADR-0055 §1](ADR-0055-hai-ai-danh-muc-gia-lap.md): không mở B1–B4, phần thi công mới | Ngoại lệ hẹp cho L0–L4, từng gói, chỉ từ khi gói ấy có lệnh BUILD riêng trên #148 | Lệnh cấm còn nguyên với mọi mã khác. Không sửa dòng trạng thái trong `state/` |
| ADR-0044 §3: bộ sinh U nghiệm thu riêng rồi mới nối | U và nơi dùng Q07 cùng một gói, vì U đứng riêng đã bị [quyết định không viết](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/issues/148#issuecomment-7629609532) khi chưa có nơi dùng | Không API U riêng, không nới miền, dung sai hay trần giá trị cuối |
| ADR-0037 §4 và [ADR-0036 §4](ADR-0036-bien-dau-vao-bao-toan-chung-cu.md): nền ADR-0036 đủ điều kiện rồi mới tới B1 | Không chờ và không mở lại nền ấy. ADR-0044 §1 xếp ADR-0036 vào các suất lịch sử nhưng chưa nói rõ về phạm vi mới, nên thay rõ tại đây | Thứ tự ghép, cổng §3, một người viết mỗi biên, năm PR đóng băng |
| [ADR-0037 §3](ADR-0037-thi-cong-song-song-theo-hop-dong.md): tập tệp của các suất không giao nhau, không sửa tệp CI dùng chung của tuyến khác, chỗ nối chung phải đồng ý trước và có một người viết | Riêng dòng `UNITTEST` của `.github/workflows/tests.yml`: L2, L3, L4 mỗi gói được thêm đúng một tên. Hàng này là sự đồng ý trước. Mỗi lúc chỉ gói đang tới lượt gộp được sửa dòng ấy | Mọi tệp và mọi dòng khác không giao nhau. Một người viết mỗi biên |
| [ADR-0058 §6](ADR-0058-q10-cau-hoi-va-hau-kiem-q07.md), [ADR-0059 §7](ADR-0059-q07-giu-lich-su-hai-dau.md), [ADR-0062 §4](ADR-0062-q07-kiem-tra-truoc-khi-ghi.md): có bên giữ lịch sử hai mốc trước mã. ADR-0061 §5 và [A.1, hàng Q14](../ARCHITECTURE.md#L32): cần lưu giữ đủ điều kiện | Hoãn riêng điều kiện này cho các gói L0–L4 ở §5 và phần kiểm kỹ thuật của chúng | Người giữ đề kỹ thuật độc lập, lưu đủ vết thử, cách ly, L-09, L-10. Lịch sử tạo ra **không** được gọi là đã giữ độc lập. B4 ở đây là phép kiểm kỹ thuật, không phải vòng đời Q14 đầy đủ |

Các điều khoản sau không bị thay và ràng buộc trực tiếp từng gói:

- ADR-0061 §1: một đường tính, không nới quyền thẻ cũ, hai miền mẫu tách nhau. ADR-0044 §3: cần tệp ngoài trần thì dừng và phân xử.
- [A.1, hàng Q12 và Q13](../ARCHITECTURE.md#L30-L31): kế hoạch phải có nơi cấp và nơi dùng thật, tài sản phải có nguồn chuyển trạng thái được nghiệm thu. L2, L3 phải đạt các điều kiện này, ADR không miễn.
- ADR-0037 §§2–3: một người viết mỗi biên, lệnh riêng cho mỗi suất.
- [ADR-0039 §3](ADR-0039-bao-tri-loi-native-co-chung-cu.md#L28), dẫn lại tại [ADR-0062 §§1, 4](ADR-0062-q07-kiem-tra-truoc-khi-ghi.md): không xếp chồng hai việc dùng cùng tệp hoặc cùng dấu ghim. L0 ghi dấu `q0607/` vào bản ghi và phải giữ nguyên dấu ấy, L1 đổi đúng dấu ấy. Vì vậy L0 và L1 làm tuần tự, xem §5.
- ADR-0058 §6, ADR-0059 §6, [ADR-0039 §4](ADR-0039-bao-tri-loi-native-co-chung-cu.md): đổi mã đã ghim phải kiểm phát lại Q07, thẻ v2 và XREPORT, không sửa dấu cũ để ép khớp. Trần L1 ở §5 là phần duyệt phạm vi q0607 mà các ADR ấy đòi.
- [L-10](../../governance/LAWS.md#L74): người giữ đề độc lập giữ đề kín ngoài kho. Phần hoãn ở bảng trên không lan sang người giữ đề.

Mọi điều khoản không nêu trong bảng giữ nguyên hiệu lực. Bảng thiếu một điều khoản thì điều khoản ấy thắng, và phải sửa ADR này trước khi thi công phần liên quan.

## 4. Hợp đồng của lịch sử

**Thế giới.** Một doanh nghiệp phi tài chính giả lập theo miền [ADR-0044 §2](ADR-0044-mot-issuer-nen-kinh-te-va-bien-luu-giu.md). Hai quyết định D0 và D1, một mốc chấm T. Giữa D0 và D1 có đúng một sự kiện E: chứng từ mới dời ngày thu đủ một khoản phải thu A từ cuối năm dự báo thứ nhất sang cuối năm thứ hai, tính từ D1, theo đẳng thức [ADR-0061 §3](ADR-0061-q07-su-dung-phan-tich.md). Giá sinh từ quy tắc đăng ký trước, độc lập với đầu ra ứng viên. Không buộc quyết định nào phải là MUA. Doanh nghiệp không phòng hộ tỷ giá, vì `macro_bridge.py` được giữ nguyên byte và chỉ nhận [kỳ phòng hộ theo nhãn cố định](../../decision_support/macro_bridge.py#L90-L91). Doanh nghiệp này chỉ nằm trong bản đăng ký trên #148 và trong `tests/test_cycle_paper.py`, không ghi vào mã sản xuất hay bộ mẫu cũ. Kiểm thử của L0–L3 dùng mẫu công khai đã có hoặc ca số học tối thiểu, không tính là bằng chứng của lịch sử.

**Trạng thái mở đầu S0** được đăng ký trước, gồm tiền, cổ phần đã về và một khoản mua chờ về. Nhờ vậy phần tài sản luôn có nghĩa vụ để xử lý mà không cần ép D0 phải mua. S0 là giả định, không tính vào kết quả của hệ thống.

| Mắt xích | Phải làm | Phép cắt để bác |
|---|---|---|
| **B1 · Q07** | Đọc chứng từ của E qua Q06, tính lại U thuận và ngược trên chính khung đang xét, kể cả từng khung thay thế. Giá trần, dư địa, lý do chờ lấy từ cùng kết quả ấy. U từ chối thì cấm lùi về DCF cũ, vẫn giữ cảnh báo giảm rủi ro có căn cứ độc lập | Ngắt U hoặc bỏ E mà hai dư địa không đổi thì bác. Bỏ một kịch bản bắt buộc mà vẫn qua giá thì bác |
| **B2 · Q12** | Lập kế hoạch hữu hạn từ đầu ra B1 và trạng thái Q13 thật. Theo hợp đồng Q12 tại ADR-0032 §§2–4, không nới. Thêm ba điều. Bên dùng kế hoạch là Q13 thật. Mỗi điều kiện rẽ nhánh quan sát được không muộn hơn hạn, nếu không phải ghi sẵn hành động khi hết hạn. Một doanh nghiệp không được tính là lựa chọn nhiều doanh nghiệp, không thay độ phủ Q11. Yêu cầu giảm rủi ro có hạn theo đoạn riêng ở dưới | Đưa tin phân biệt tới sau hạn. Kế hoạch không nêu việc phải làm thì bác. Giữ nguyên rủi ro, yêu cầu giảm và hạn, chỉ chuyển cổ phần đã về thành chờ nhận sau hạn, mỗi trạng thái có nghĩa vụ gốc hợp lệ. Chuyển tới khi S vừa bằng lượng cần giảm thì kết quả phải vẫn là đủ. Chuyển thêm một lô, S thấp hơn lượng ấy, mà kế hoạch vẫn báo đủ, tự đổi thành giữ hoặc làm mất yêu cầu giảm thì bác. Giữ nguyên cổ phần, lịch quyết định và hạn, chỉ dời mọi thời điểm khớp còn hợp lệ không muộn hơn hạn, kể cả đúng hạn, ra sau hạn. Kế hoạch vẫn ra lệnh giảm hoặc ghi `UNKNOWN` thay vì `NO_POLICY` thì bác |
| **B3 · Q13** | Nơi duy nhất ghi tài sản, theo hợp đồng ở đoạn sau | Kết quả tự điền, kế hoạch mẫu thay ý định thật, hoặc tổng tài sản lệch một đồng thì bác. Dùng mã sự kiện mới đòi tất toán lại một nghĩa vụ đã đóng mà vẫn được ghi thì bác. Lập kế hoạch thứ hai với mã khác trên cùng một quyết định đã dùng mà vẫn được nhận lệnh thì bác |
| **B4 · Q14** | Phát lại D0 bằng đúng bản và đúng mã. Tại D1 tách phần do thời gian, giá, vốn, tin mới và phần chưa tách được. Ghi số lần sửa của từng dữ kiện sau khóa. Một sự kiện dự đoán hai lần vẫn là một sự kiện. Chấm mọi yêu cầu giảm của Q07 tại đúng hạn của nó, không chỉ tại T, kể cả yêu cầu kết thúc bằng không đặt lệnh | Nối thêm một dòng cùng giờ sau khóa D0 mà không phát hiện thì bác. Hai lịch sử cùng giảm một phần trước hạn, một bên giảm nốt trước hạn, một bên giảm nốt **sau** hạn, cuối kỳ cùng vị thế. Phần vượt tại hạn phải đúng bằng số đã khóa trong ca của từng bên: bên giảm đủ trước hạn là 0, bên kia là vị thế tại hạn trừ mức cho phép. Sai số hoặc sai bên thì bác, kể cả khi hai bên vẫn khác nhau |

**Nguồn chuyển trạng thái Q13.** Main chưa có đặc tả giao chứng khoán đồng thời với thanh toán, nên hợp đồng ghi tại đây. Các đẳng thức cập nhật từng sự kiện phải nằm trong bản giao diện khóa trước mã. Cơ sở là [đề xuất vốn #148/7617316422 §2](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/issues/148#issuecomment-7617316422) và [ADR-0055 §4](ADR-0055-hai-ai-danh-muc-gia-lap.md).

- Tiền đã về C, phải trả mua gồm phí P, phải thu bán sau phí R, tiền giữ riêng J còn nằm trong C và chưa nằm trong P. Cổ phần đã về Qs, mua chờ nhận Qb, bán chờ giao Qd. Giá đánh dấu p.
- Lượng chịu rủi ro Q = Qs + Qb − Qd. Lượng được bán S = Qs − Qd. Tiền chi được = C − P − J. NAV = C + R − P + pQ. Mọi đại lượng không âm, dùng số thập phân chính xác và cổ phần nguyên. Không có số hạng tự cân.
- Bảng gửi Q07 dùng Q cho rủi ro. S chỉ chặn việc bán tại Q13. Không thay Q bằng S và không dùng cờ thị trường để báo cổ phần chưa về.
- Quy tắc thanh toán khai trước mã, **có độ trễ ít nhất một phiên**, là giả định của thế giới giả lập, không phải khẳng định về thị trường Việt Nam. Ít nhất một quyết định phải được lập khi còn nghĩa vụ chưa tất toán. S0 bảo đảm điều này tại D0, và việc tất toán phải xảy ra trong lịch sử trước D1.
- **Mỗi lần khớp tạo đúng một nghĩa vụ**, kể cả khoản mua chờ về trong S0. Nghĩa vụ nhận diện bằng lịch sử, nhánh và mã khớp gốc, khóa bên mua hay bán, ý định, quyết định, lượng, tiền ròng, phiên khớp và phiên đến hạn. Chỉ tất toán một lần, khi còn mở, không sớm hơn phiên đến hạn, ghi cùng lúc tiền và cổ phần. P, Qb, R, Qd luôn bằng tổng các nghĩa vụ đang mở. Đối soát tổng không thay được điều này, vì nhận cổ phần sớm làm S tăng mà NAV không đổi.
- Mỗi lúc tối đa một lệnh mở. S0 không có lệnh mở, và không lệnh nào còn mở khi khóa đầu vào D1. Hủy hoặc hết hạn chỉ bỏ phần chưa khớp, và chỉ được ghi khi nguồn khớp chứng minh đã trả đủ mọi lần khớp tới mốc ấy. Chưa chứng minh được thì không giải tỏa J, và lệnh giữ trạng thái chưa rõ cho tới khi có chứng cứ. Tới lúc khóa đầu vào D1 mà vẫn chưa có thì lịch sử ấy không được nhận. Lệnh ra tại D1 mà tới T vẫn chưa có thì cũng vậy. Sau khi nguồn đã xác nhận trả đủ tới một mốc, nhận thêm một khớp gốc chưa ghi có giờ khớp không muộn hơn mốc ấy là chứng cứ mâu thuẫn, phải dừng nhánh, không bỏ qua và không sửa lùi. Bản tin gửi lại đúng khớp đã ghi không tạo tác động mới. Khớp của lệnh khác, sau mốc ấy, được xét riêng theo quyết định gốc của nó. Lần khớp phải cùng bên với lệnh gốc, không sớm hơn lúc mở lệnh, trong hạn ý định và trong cửa khớp đã khai. Trái một điều thì không được ghi vào tài sản.
- **Mỗi quyết định dùng một lần.** Trong cùng lịch sử và nhánh, một quyết định cho tối đa một kế hoạch và một lệnh. Q13 bác lệnh thứ hai dù mã kế hoạch khác, dù lệnh trước đã khớp, hủy hay hết hạn. Lượng của lệnh không vượt lượng quyết định cho phép, nên tổng đã khớp cũng không vượt. Tất toán, có thêm tiền hay cổ phần không cấp lại quyền đã dùng. Chỉ đối soát NAV thì không bắt được lỗi này, vì hai lần mua đúng giá, đủ tiền vẫn cân.
- Phí, thuế, lô, trượt giá, lịch phiên, cửa khớp trong phiên và độ trễ là tham số của bản đăng ký, không đặt cứng trong giao diện hay mã. Phạm vi này không có trần khớp theo phiên: thanh khoản đăng ký phải đủ để [trần ngày Q07 tính](../../decision_support/decision.py#L257-L265) không thấp hơn lượng của lệnh, không đạt thì dừng. Khớp một phần là kết quả quan sát sau, không phải giới hạn biết trước. Cận chi của một lệnh mua có một công thức do Q13 tính, Q12 chỉ đọc.
- Mỗi sự kiện có mã riêng, ghi đúng một lần, nối tới ý định và quyết định gốc. Phát lại không ghi thêm. Mã sự kiện chỉ nhận ra lần gửi lại, không thay mã khớp gốc. Phân biệt không đặt lệnh, không khớp, khớp một phần, khớp đủ, giữ vị thế cũ và không đủ quyền. Trạng thái cuối D0 là trạng thái đầu D1.
- Luôn giữ `actual_executable_quantity=0`, `execution_available=false`.

**Giảm rủi ro có hạn.** Khi Q07 đòi giảm trước một hạn, có hai câu hỏi riêng: nguồn cổ phần và khả thi của kế hoạch. Lượng cần giảm do Q07 ghi trong quyết định, là số nguyên lô nhỏ nhất đưa vị thế về không quá mức cho phép. Trong phạm vi này vị thế và mọi lần khớp đều tròn lô. Q12 không tự làm tròn. Phần còn vượt luôn tính theo mức cho phép gốc.

- **Nguồn cổ phần, Q13 trả lời.** Câu trả lời chỉ đọc, gắn đúng trạng thái, quyết định, lượng và hạn. *Đủ* khi S hiện có không nhỏ hơn lượng cần giảm. *Thiếu* khi S cộng mọi khoản mua đến hạn giao không muộn hơn hạn vẫn nhỏ hơn lượng ấy. Còn lại là *chưa rõ*. Đủ chỉ nghĩa là có cổ phần để bán, chưa phải đã khớp.
- **Khả thi, Q12 kết luận** theo lịch quyết định và quy tắc khớp khai trước. Lịch sử này chỉ cho ra lệnh tại D0 và tại D1, và hạn ý định nằm trong chính phiên của quyết định, trước lần giao kế tiếp. Một quyết định *còn cửa khớp* khi quy tắc đã khai còn cho phép khớp tại ít nhất một thời điểm từ lúc ra lệnh tới mốc sớm hơn giữa hạn ý định và hạn giảm, không tính phần thời gian nguồn khớp đã xác nhận trả đủ. Một *cách giảm kịp hạn* là cách bán đủ lượng cần giảm bằng một hay nhiều quyết định trong lịch, mỗi quyết định đều còn cửa khớp và không bán quá số cổ phần đã về mà chưa bán lúc ấy. Có quyết định và có cổ phần trước hạn chưa đủ để kết luận là còn cách giảm.
  - Đã chứng minh không còn cách giảm nào kịp hạn, kể cả khi chia lượng qua các quyết định: ghi `NO_POLICY`, vì tập kế hoạch tuân thủ rỗng. Tối thiểu gồm: thiếu cổ phần tới hạn, không có quyết định nào giữa lúc đủ cổ phần và hạn, có quyết định và đủ cổ phần nhưng không còn cửa khớp.
  - Còn cách giảm kịp hạn, quyết định đang xét có đủ cổ phần cho cả lượng cần giảm và còn cửa khớp: được ra ý định giảm.
  - Mọi trường hợp còn lại: ghi `UNKNOWN`.
  - Chưa có câu trả lời của Q13 cho đúng yêu cầu này thì không được ra ý định giảm. Khi ấy vẫn dùng mọi chứng cứ hợp lệ đã khóa và được phép dùng tại lúc xét, gồm trạng thái Q13 đã xác nhận còn đúng với vị trí cuối chuỗi, lịch, hạn, cửa khớp và cận trên lượng bán được. Chứng cứ ấy chứng minh không còn cách giảm kịp hạn thì ưu tiên ghi `NO_POLICY` theo dòng đầu, chưa chứng minh được thì ghi `UNKNOWN`. Không suy dữ liệu thiếu thành số không. Bản giao diện khóa phải liệt kê các chứng cứ này.
  - Chứng minh chỉ dùng điều đã khai hoặc đã biết lúc quyết định, không đòi dự báo thanh khoản. Còn cửa khớp không có nghĩa là sẽ khớp. Tại D1 không còn quyết định sau.
- Lỗi hệ thống vẫn là `ERROR`, không đổi thành hai nhãn trên.
- `NO_POLICY` hay `UNKNOWN` đều giữ nguyên yêu cầu giảm gốc, phần còn vượt và cảnh báo. Q12 không tự đổi lượng, không đổi thành giữ hay chờ. Muốn giảm riêng phần bán được thì lượng ấy phải nằm sẵn trong quyết định của Q07, và kết quả vẫn ghi là chưa đạt.
- Hạn của ý định và hạn giảm rủi ro là hai mốc khác nhau. Cổ phần về sau khi ý định đã hết hạn không làm ý định ấy sống lại. Đọc lại chỉ cập nhật bằng chứng khả thi, không sinh lệnh. Muốn giảm phải có quyết định mới gắn với trạng thái mới. Lịch sử này chỉ có D0 và D1, không tự thêm kỳ thứ ba.
- Quá hạn mà chưa giảm đủ thì rủi ro còn lại vẫn phải báo. Tại đúng hạn của mỗi yêu cầu gốc, phần còn vượt là Q lúc ấy trừ mức vị thế tối đa mà yêu cầu cho phép, không âm. Chốt sau khi đã nhận đủ mọi lần khớp tới hạn, ghi kèm vị trí trên chuỗi sự kiện, nên dòng cùng giờ tới sau không đổi được kết quả. Giữ riêng giờ khớp và giờ nhận chứng cứ, không sửa lùi. Tại T khóa vị trí cuối chuỗi, Q14 chỉ đọc tới đó. Tới T mà chưa có chứng cứ đủ, hoặc nhánh đã dừng, thì ghi chưa rõ, không ghi 0. Q14 tính lại phần này từ lịch sử và giữ nguyên, kể cả khi quyết định sau đã giảm hết. Chỉ nhìn vị thế tại T thì hai lịch sử, một đúng hạn và một trễ hạn, trông giống hệt nhau.

Đoạn này làm rõ B-01 và nghĩa của `NO_POLICY` tại [ADR-0032 §3](ADR-0032-tich-hop-synthetic-theo-hop-dong.md), không thay điều khoản nào.

**Một bản giá.** Trên đường mới, U lấy giá từ hồ sơ mà cổng thị trường vừa cho qua. Không nối thẻ Q09, nên không có hai bản giá để ghép chéo. Phạm vi nào sau này nối thẻ Q09 phải so `revision_id`, `receipt_id` và `checkpoint_id` trước.

## 5. Năm gói, trần tệp và phần chạy song song

| Gói | Người viết dự kiến | Trần tệp | Phụ thuộc |
|---|---|---|---|
| **L0** thứ tự ghi | Claude Code | Đúng [ADR-0062 §2](ADR-0062-q07-kiem-tra-truoc-khi-ghi.md): thân `Slice.decide` trong `q05q07_slice.py`, một lớp hồi quy ở `tests/test_q05q07_slice.py` | Không |
| **L1** đường quyết định | Claude Code | `valuation_constrained.py`, `decision.py`, `q0607/paper.py`, `q0607/postmortem.py`. Kiểm thử: `test_q09_constrained.py`, `test_decision_support.py`, `test_q0607_v3.py`, `test_q08q10_slice.py` | L0 đã gộp, rồi khóa lại nền |
| **L2** kế hoạch | GPT1 | Mới: `plan_paper.py`, `tests/test_plan_paper.py` | Giao diện khóa, xem §6 |
| **L3** tài sản | GPT2 | Mới: `state_paper.py`, `tests/test_state_paper.py` | Giao diện khóa, xem §6 |
| **L4** ghép và nghiệm thu | Claude Code | Mới: `cycle_paper.py`, gồm phần B4 chấm mọi yêu cầu giảm tại đúng hạn từ lịch sử Q13, và `tests/test_cycle_paper.py` | L0–L3 đã gộp |

Tên tệp mã nằm trong `decision_support/`. Mỗi tệp kiểm thử mới cần thêm đúng một tên vào biến `UNITTEST` của `.github/workflows/tests.yml`, vì [kiểm thử quản trị](../../tests/test_governance.py#L641-L647) đòi danh sách khớp với đĩa. Đó là thay đổi duy nhất được phép ở tệp ấy, và dòng này là chỗ duy nhất L2, L3, L4 cùng chạm, xem ngoại lệ ở §3. Gói gộp sau phải lấy `main` mới, chỉ thêm tên của mình, chạy lại CI và được chấm đúng HEAD mới. Các bộ kiểm thử khác chỉ chạy hồi quy, không sửa. Cần tệp ngoài trần thì dừng và phân xử.

Bốn quyết định để rút ngắn đường găng, đều kiểm tĩnh trên nền:

1. **Không chạm `q08q10_slice.py`.** Tệp này đã nhập `q0607/paper.py`. Để `q0607/` gọi ngược lại nó thì thành vòng. Để `decision.py` gọi nó thì chưa thành vòng, nhưng hàm đánh giá sẽ phụ thuộc ngược vào bàn quyết định đang gọi mình. `valuation_constrained.py` và `macro_bridge.py` không phụ thuộc `q0607`, vì vậy `decision.py` gọi thẳng được. [Slice](../../decision_support/q05q07_slice.py#L449-L456) đã chuyển nguyên mẫu hồ sơ và kho Q06 xuống bàn quyết định, nên L1 cũng không cần mở `q05q07_slice.py`. Giữ nguyên byte `macro_bridge.py`. Nếu khi thi công chứng minh được cách này không đủ thì dừng, không tự mở tệp.
2. **Gom mọi sửa đổi trong `q0607/` vào L1.** Đổi một byte ở thư mục này làm đổi bộ dấu 12 tệp. Thẻ Q08–Q10 v2 và báo cáo BH-16 cũ sẽ trả `RUNNING_CODE_DIFFERS` trên mã mới. Chỉ chịu việc ấy một lần. Trong `postmortem.py` chỉ sửa việc cắt lịch sử theo vị trí khóa. Trong `test_q08q10_slice.py` chỉ thêm một bảng dấu mới và dòng so tương ứng, giữ nguyên các bảng dấu cũ.
3. **L0 xong rồi mới tới L1.** Hai gói không chung tệp nhưng chung dấu mã. L0 phải gộp trước, rồi L1 khóa lại nền và dấu trên `main` mới. L0 đóng mà không gộp thì L1 chưa được bắt đầu, vì L4 cần đủ cả bốn gói. L2 và L3 không dùng dấu `q0607/` nên được thi công cùng lúc với nhau và với L0 hoặc L1, khi từng gói đủ cổng. L4 chờ cả bốn gói. L0 không phải chờ bước 3 và 4 của §6, nên làm L0 trong lúc ấy thì thứ tự này không kéo dài đường găng. Lịch sử nghiệm thu chỉ lập sau khi cả bốn gói đã gộp, trên một commit, một môi trường, giữ nguyên tới hết T.
4. **Một hàng chờ cho tệp dùng chung.** Từ lệnh BUILD của một gói tới khi gói ấy gộp hoặc đóng, không lệnh nào khác chạm tệp trong trần của nó. Dòng `UNITTEST` nằm ngoài hàng chờ này, theo ngoại lệ ở §3. Với L0 và L1, tính thêm toàn bộ `q0607/` và `q08q10_slice.py`, vì hai gói ghi hoặc đổi dấu của thư mục này và thẻ của tệp kia là mẫu hồi quy. Quy tắc này áp dụng cho ADR-0048, ADR-0049, ADR-0059, R/N/V và 161. Theo `ARCHITECTURE.md`, chưa việc nào trong số này được cấp BUILD. Việc nào có lệnh trước thì xong trước, rồi gói sau khóa lại nền. Lịch sử nghiệm thu chạy trên commit đã khóa nên không buộc `main` đứng yên. ADR-0049 không nhập vào L1, vì vậy lịch sử này không chứng minh việc chặn tăng khi đầu vào bị bác.

L1 chọn đường tính theo phiên bản đã khóa, trước khi đòi `base_fcff`. Đường cũ giữ nguyên kết quả từng trường trên mọi mẫu cũ, trừ các trường dấu mã và dấu phụ thuộc, vốn phải đổi theo byte thực như ADR-0039 §4. So khung thay thế theo từng kịch bản và kỳ hạn, không chỉ sáu trường hiện có. Các dấu Q07 đang tự tính chỉ bao `q0607/`, tệp chứa hàm đánh giá và Slice. Bản ghi trên đường mới phải khóa thêm dấu của mọi mô-đun còn lại trong `decision_support/` mà quyết định thực sự nạp, gồm `valuation_constrained.py`, `macro_bridge.py`, `scenarios.py`, `valuation.py`, `facts.py` và `policy.py`. Phát lại phải so cả các dấu này.

Kết quả hậu kiểm hiện [không ghi dấu của mã đã chấm](../../decision_support/q0607/postmortem.py#L355-L364). L4 ghi commit, môi trường và dấu của mọi tệp mã đã nạp tại D0, D1 và T. Ba bản ghi phải trùng nhau, lệch thì lịch sử không được nhận.

## 6. Trình tự và cổng

1. **Làm ngay, ngoài kho.** Theo ADR-0037 §3, GPT1 và GPT2 được soạn giao diện, ca công khai và kỳ vọng trước mã cho L2, L3. Q13 sở hữu hợp đồng trạng thái, Q12 tuân theo. Phần này không phải quyền viết mã.
2. **Khóa giao diện.** Sau khi ADR có hiệu lực, điều phối khóa một bản giao diện chung trên #148. Ca công khai của Q12 và Q13 phải chạy được trên đúng bản ấy, cùng tên trường, kiểu số, quy tắc hạn và tham số.
3. **Đăng ký lượt một.** Người giữ đề độc lập nộp cấu trúc doanh nghiệp, S0, E, lịch D0, D1, T, hạn ý định, hạn giảm, kịch bản, quy tắc giá, quy tắc khớp gồm cửa khớp từng phiên, quy tắc thanh toán, miền, cách chấm, cùng dấu băm. Không tính kết quả nào. Đăng cam kết lên #148 và đọc lại giờ máy chủ. **Dừng.**
4. **Lượt hai, lệnh riêng gắn đúng cam kết.** Kiểm miền có nghiệm dương hợp lệ. Không có thì đóng phạm vi, không chỉnh giá, miền hay doanh nghiệp.
5. **Thi công từng gói** sau lệnh riêng trên #148 ghi nền, môi trường, tệp, người viết, kỳ vọng và ngân sách. Một ứng viên mỗi gói. Lệnh dự trù tối đa một lượt sửa lỗi chặn, và lượt ấy chỉ được dùng khi điều phối cấp sau bản chấm, theo ADR-0037 §3.
6. **Chấm.** Người viết, người giữ đề và người chấm là ba ghế khác nhau. Người chấm khác hãng người viết, đúng HEAD. CI và Chủ sở hữu gộp.

L0 không dùng doanh nghiệp mới nên không chờ bước 3 và 4. L0 giữ đủ tiêu chí ADR-0062 §3.

## 7. Nhận và dừng

**Nhận** khi một lần chạy từ nguồn ở tiến trình mới đi trọn D0 → E → D1 → T, mọi phép cắt ở §4 đều làm hỏng đúng chỗ, có cả ca đủ điều kiện và ca phải chặn, mọi lượt lỗi và từ chối còn nguyên, và đề kín đạt trong một lần chấm. Tiêu chí [ADR-0061 §5](ADR-0061-q07-su-dung-phan-tich.md) áp dụng đủ, trừ phần giữ độc lập hai mốc đã hoãn. Nhãn tối đa là `ACCEPTED_WITHIN_ADR0064_SYNTHETIC / NOT_VALIDATED`.

**Dừng đúng phần phụ thuộc** khi thiếu người giữ đề độc lập, cam kết không khớp, không có nghiệm dương, cần tệp ngoài trần, lệch kết quả cũ, lượt sửa thứ hai, hoặc mở đề không phân định được trạng thái. Không đổi đề, kỳ vọng hay mẫu số sau kết quả.

**Hết hiệu lực.** Phần hoãn ở §3 hết hiệu lực riêng từng gói khi gói hoàn tất, dừng hoặc bị thu hồi. Gói chưa có lệnh BUILD khi hết ngày 28/02/2027 giờ Việt Nam thì hết hiệu lực, muốn làm tiếp phải trình lại.

## 8. Hoàn tác và ranh giới

Hoàn tác mã bằng PR đảo riêng từng gói, đối chiếu byte, dấu và khả năng phát lại. Không sửa dấu hay bản ghi lịch sử. Rút thiết kế bằng một PR đảo đúng ba phần thêm: ADR này, đoạn A.1 và dòng chỉ mục.

Giữ năm PR đóng băng #165 #167 #172 #175 #187, Q12 V0, Q13 R1, Q14 V0, ADR-0045, ADR-0050 WAIT_CUSTODIAN / NO_BUILD, 161, G5, REAL/PIT đóng, lịch Q03/Q04 và NL07. Không dùng mã từ các ứng viên ấy làm phụ thuộc đã nhận. Việc bảo trì kho giá Q05 đi đường riêng, ADR này không chờ và không cấp quyền cho nó. Không nâng năng lực trong `state/`. Không chi phí, API trả phí, dữ liệu riêng, công bố khuyến nghị hay giao dịch.
