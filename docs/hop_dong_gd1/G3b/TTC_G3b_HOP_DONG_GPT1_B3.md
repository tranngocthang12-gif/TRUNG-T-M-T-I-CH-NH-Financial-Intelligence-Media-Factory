# G3b · Q12 · Hợp đồng kiểm kỹ thuật, bản 3/3

**GPT1 · OpenAI · Lệnh 166 · 30/12/2026 · Bản nộp cuối · NO_BUILD**

Đọc `QUY_PHAM_Q12_B3.md` để lấy toàn bộ quy tắc thực hiện, gồm giao diện Q12/Q13, phụ lục V, Phiếu sửa 1 và các phân xử. Tệp hiện tại chỉ dẫn ca, phép bác, giới hạn và số liệu kiểm. Hai tệp là một hợp đồng. Giữ nền d744c4b710ada358440addcc40d3e9e8db11a8b7 và các nguồn đã ghim ở mục 1. Bản nộp này chưa thay người có thẩm quyền khóa gói hoặc cho phép BUILD.

## Những gì phải so

| Phạm vi | Số lượng | Trường lá expected |
|---|---:|---:|
| Bước trong 303 ca cũ | 684 | 20.198 |
| Q14 còn lại ở 12 ca cũ | 12 | 108 |
| Ảnh D1 thử riêng theo ADR-0069 A.2 | 24 | 738 |
| Kiểm riêng giá và NAV | 8 | 16 |
| Tổng nền B2 sau bỏ dòng sai | | **21.060** |
| Sáu ca mới Y01–Y06 | 10 bước | **359** |
| Tổng bản 3 | **309 ca đi từ opening** | **21.419** |

Trong 694 bước có 417 PLAN, gồm 278 thông điệp, 115 lỗi Q07_INPUT_INVALID và 24 lỗi STATE_UNAVAILABLE. Tính riêng bước được 20.557 trường. Cộng 108 trường Q14 thành 20.665 trường lịch sử. Chỉ cộng 754 trường của ảnh và NAV riêng một lần. Không cộng số của phụ lục V, tài liệu, chỉ mục hoặc bản sao đầu vào. 97 quy tắc có 194 bản sai thiết kế, 271 cặp ở điểm vào và 18 cặp trên ảnh D1.

### Sửa đúng 12 dòng Q14

Bỏ duy nhất `q14[1]` của **J06, J07, J08, J09, J16, J17, L17, U17, Z1R, Z104, Z105, Z109**. Mỗi lịch sử có ba bước. Dòng bị bỏ đòi head_T ở bước 7 và seq_T=6, không hề có trong sổ. Mỗi dòng bỏ chứa 17 trường kết quả, tổng 204. Giữ `q14[0]` tại 08/01 09:00 đúng head bước 2, seq_T=2, Q_T=400. Chưa có chứng nhận đủ hạn nên dòng D0 là UNKNOWN. Không chế thêm biên nhận. Giữ nguyên tất cả đáp số cũ còn lại, kể cả các chuỗi số, null và thứ tự khóa.

### Sáu ca tự tính lại

| Ca và đối chứng | Dữ kiện thay đổi | Kết quả tại PLAN đích và căn cứ | Trường cả ca |
|---|---|---|---:|
| Y01 từ T18 | cap từ 0 xuống −100, Q=400 và L=100, lượng phụ thuộc từ 400 lên 500 | Lượng 500 đúng công thức nhưng cap âm. ERROR / Q07_INPUT_INVALID tại cửa giá trị. Không gửi, không ghi. | 85 |
| Y02 từ J21 | Thêm buy=100 khi cap=Q=400 | N=0 vẫn có cap. ERROR / Q07_INPUT_INVALID. Không gửi, không ghi. | 85 |
| Y03 từ C01 | Chỉ đổi limit_price thành "10000.0000000000001" | 100 × giá × 1,001 = 1001000.00000000001001, cao hơn tiền chi được 1.001.000 đúng 0,00000000001001 đồng. NO_ORDER / WAIT / CASH_BELOW_BOUND_WAIT_AUTHORIZED. | 48 |
| Y04 từ B02 | Chỉ đổi q13_answer thành MISSING | Q=400, cap=250, N=200, S=100, B(H)=0. Chứng minh SHORT từ ảnh. NO_ORDER / NO_POLICY / REDUCTION_INFEASIBLE_BY_DEADLINE. Hai ô đọc null. Vượt 150, còn ít nhất 150−100=50. | 42 |
| Y05 từ A09 | Chỉ đổi limit_price thành "10000.01" | Q=400, cap=299, phần vượt 101. N=200 và S=300. REDUCE / REDUCE / INDEPENDENT_RISK_REDUCTION, qty=200, giữ nguyên giá "10000.01", không làm tròn. | 51 |
| Y06 từ C06 | Chỉ tắt info.allow_wait | Thiếu đúng một đồng để mua. Cho nghiên cứu, 9=6+3. NO_ORDER / RESEARCH / VERIFY_JOINT_EVIDENCE_WITHIN_BUDGET. Đổi quyền chờ không đổi đáp số sau khi chuẩn hóa mã ca. | 48 |

Cả năm ca ở mục 3 Lệnh 166 đều khớp kết quả được nêu. Ở Y03, giá dùng để so cận chi là limit_price của Q07. mark_price giữ 10.000. Nếu chỉ đổi mark_price thì cận mua vẫn bằng tiền chi được và BUY vẫn hợp lệ. Trường hợp Y01 thay một đầu vào kinh tế là cap, đồng thời tính lại đúng lượng ủy quyền để không tạo thêm sai sót.

### Quy tắc bổ sung và phép cắt

Mỗi hàng dưới đây dẫn một phép cắt tại quy tắc và một phép cắt ở nơi gọi. Phải bắt ở PLAN đích, cả thông điệp thực nhận, số lần gửi và số dư sau bước. Với Y01 và Y02, phải kiểm cả không gọi hai phép hỏi nghiệp vụ, không phát thông điệp và giữ nguyên vị trí sau SETTLE.

| Mã | Cặp | Điều kiện | Bản bỏ quy tắc | Bản sai nơi gọi | Bắt ở |
|---|---|---|---|---|---|
| P92 | T18/Y01 | cap là số nguyên không âm. Sau kiểm kiểu và ảnh, cap < 0 → Q07_INPUT_INVALID dù lượng khớp công thức. | Bỏ điều kiện không âm, nhận trần khi lượng tính khớp. | Làm mất dấu âm, đưa cap=100 và lượng tính lại vào cổng. | Y01-3 |
| P93 | J21/Y02 | buy và cap không đồng thời khác null, kể cả cap=Q và N=0. | Chỉ cấm mua khi N dương. | Giữ hàm kiểm nhưng bỏ cap khi truyền quyết định N=0. | Y02-3 |
| P94 | C01/Y03 | So cận chi gồm phí chính xác đến chữ số cuối. Phần lẻ đồng có thể đổi nhánh. | Đổi giá và cận chi sang float trước khi so. | Bỏ giá giới hạn, đưa giá đánh dấu vào phép hỏi. | Y03-1 |
| P95 | B02/Y04 | Khi thiếu trả lời và vẫn chứng minh SHORT, tính phần vượt tối thiểu từ Q−cap, không lấy N thay phần vượt. | Đặt min_excess_qty=null mỗi khi thiếu trả lời. | Truyền N thay cho excess_qty vào phép trừ lượng khả thi. | Y04-1 |
| P96 | A09/Y05 | REDUCE bắt buộc giữ đúng N và đúng chuỗi giá Q07 cấp, không làm tròn. | Làm tròn giá bán bắt buộc tới đồng. | Chép giá từ ảnh thay vì giá giới hạn khi đóng gói. | Y05-1 |
| P97 | C06/Y06 | Nếu đã đạt điều kiện RESEARCH thì quyền WAIT không làm đổi kết quả. | Buộc cả quyền chờ để được nghiên cứu. | Kiểm allow_wait trước và trả NO_POLICY khi bị tắt. | Y06-1 |

Quy tắc xuyên suốt P53–P54 áp cho mọi nhánh. **Thông điệp Q12 phát luôn có warning=REDUCTION_OUTSTANDING khi và chỉ khi required_qty>0. REDUCE bắt buộc luôn đúng bằng N, không nhỏ hơn.** Khi required_qty=0 thì warning=null. Vẫn cho khớp từng phần sau khi nhận lệnh. Đã so 278 thông điệp lịch sử, gồm 44 REDUCE bắt buộc, 17 REDUCE tự nguyện, 25 BUY, 192 NO_ORDER. 127 NO_ORDER còn yêu cầu giảm nên phải giữ cảnh báo.

### Phạm vi tính độc lập

Gói độc lập chỉ có quy phạm và tệp đầu vào 18 ca, gồm 12 ca sửa và Y01–Y06. Chạy đủ 46 bước và 12 mốc Q14, lần lượt 1.379 và 108 trường. Tổng 1.487 trường cần tính. Không gộp số này vào 21.419. Quy cách so ở phần D của quy phạm. Cần ghế khác tính riêng phần thay đổi trước khi khóa theo A.5.

## 0. Các quy tắc kế thừa và làm rõ

**Đồng ý cả bốn mục Lệnh 160.** Mục 160.2 thay điều kiện ở 153.2. Giữ nguyên cả 188 ca cũ, kể cả S15-1 và S43-1. Mã ca E/J, U/L/Z, H, W, X và Y là ca đi từ opening. Mã I chỉ kiểm phép tính tại ảnh D1 theo ADR-0069 A.2. Chi tiết dưới đây và các bảng cũ hợp thành một hợp đồng duy nhất.

### 0.1. Thứ tự bắt buộc

Tiền điều kiện của lịch là các mốc `decision_schedule[i].at` tăng nghiêm ngặt. D0 đứng trước D1. Mọi mốc giờ phải đúng mẫu và là ngày giờ có thật, kể cả ngày cuối tháng và ngày nhuận. Không tạo D2. Không gán thêm mã lỗi Q12 cho lịch nằm ngoài miền. Trong P01–P56, “đường cũ” chỉ nói về lựa chọn sau khi đã kiểm đầu vào theo mục 0.1. P06 áp dụng khi có cap.

| Bước | Kiểm trên quyết định đang làm, kể cả khi V vắng hoặc null | Khi không đạt |
|---|---|---|
| (a) | Kiểu JSON của mọi trường, cả trường không dùng ở nhánh cuối. `decision_id`, `price_ref`, `intent_expires_at` và giờ nhận là chuỗi. `buy`, `cap`, `authorized_reduce_qty`, `voluntary_sell_qty` là số nguyên hoặc null. `by` và `limit_price` là chuỗi hoặc null. `info` là đối tượng, hai trường cho phép là boolean, ba trường điểm là số nguyên. Không ép kiểu. Boolean không phải số nguyên. Vắng V tương đương null. | ERROR / Q07_INPUT_INVALID trước khi đòi ảnh |
| (b) | Có ảnh Q13 xác nhận đúng đầu chuỗi, `state_ref = head`. Không thay bằng số tự điền. | ERROR / STATE_UNAVAILABLE |
| (c) | Kiểm toàn bộ giá trị theo §1–2, V2 và bảng dưới. Gồm mẫu chữ của giá và giờ, thành viên markets, khớp lịch, dấu, lô, cận theo Q, quan hệ giữa các quyền, hạn và lượng. | ERROR / Q07_INPUT_INVALID |
| Sau (c) | Chọn theo §3.1, V3 hoặc §3.2. Ảnh hợp lệ nhưng thiếu trả lời nghiệp vụ đi theo nhánh MISSING. | Giữ mã và thứ tự của bản khóa |

Lỗi ở bất kỳ cửa nào đều dừng bước, không hỏi cận chi hoặc lượng đến hạn, không gửi thông điệp, không ghi, không dùng quyền. Hai ô đọc, message và receipt đều null. Trường error chứa mã lỗi. Không đụng lịch sử đã ghi của D0 khi gặp lỗi tại D1.

### 0.2. Quyết định không có V

Đồng ý đóng an toàn từng mục. Bảng ghi rõ phần cụ thể hóa của Lệnh 153 và phần thay thế của Lệnh 160. Các lỗi dưới đây đều có ảnh hợp lệ, trừ khi kiểm kiểu đã chặn trước ảnh. Không áp điều kiện giá lệnh khi Q07 không cấp mua, không cấp bán và N bằng 0.

| Quy tắc | Ca D0/D1 | Một giá trị sai | Ý kiến | Căn cứ |
| --- | --- | --- | --- | --- |
| P57 | E01/J01 | `buy` = `0` | Đồng ý | Lượng mua phải dương. 0 không phải null. |
| P58 | E02/J02 | `buy` = `99` | Đồng ý | 99 thiếu 1 cp để tròn lô 100. |
| P59 | E03/J03 | `limit_price` = `null` | Đồng ý | Không thể khóa cận chi nếu thiếu giá. |
| P60 | E04/J04 | `limit_price` = `"0"` | Đồng ý | Giá mua 0 làm cận chi bằng 0. |
| P61 | E05/J05 | `limit_price` = `"10000.0"` | Đồng ý | Giá mua có số 0 thừa cuối phần lẻ, sai mẫu toàn chuỗi. |
| P62 | E06/J06 | `limit_price` = `null` | Đồng ý | N > 0 cần giá gốc để Q13 đối chiếu bán. |
| P63 | E07/J07 | `limit_price` = `"0"` | Đồng ý | Lệnh giảm bắt buộc vẫn cần giá dương. |
| P64 | E08/J08 | `limit_price` = `"10000.0"` | Đồng ý | Cùng trị số vẫn sai dạng giá bán theo §1. |
| P65 | E09/J09 | `by` = `null` | Đồng ý | Không có H thì không xác định được B(H) hay hạn chấm. |
| P66 | E10/J10 | `authorized_reduce_qty` = `100` | Đồng ý | Không trần thì không có nguồn cấp N dương. |
| P67 | E11/J11 | `by` = hạn ý định | Đồng ý | H không gắn với trần nào, dễ sinh yêu cầu giả. |
| P68 | E12/J12 | `price_ref` = `"M9"` | Đồng ý | Không truy được cutoff. Không tự chọn ảnh thay. |
| P69 | E13/J13 | `decision_id` = `7` | Đồng ý | Mã phải là chuỗi để nối I/ và P/ chính xác. |
| P70 | E14/J14 | `intent_expires_at` = `150000` | Đồng ý | Hạn ý định phải là chuỗi giờ §1 trước khi so lịch. |
| P71 | E15/J15 | `buy` = `"100"` | Đồng ý | Chuỗi chữ số không phải số nguyên cp. |
| P72 | E16/J16 | `cap` = `"200"` | Đồng ý | Trần tính bằng cp nguyên, không phải chuỗi. |
| P73 | E17/J17 | `by` = `150000` | Đồng ý | H là mốc có ngày, giờ và múi giờ theo §1. |
| P74 | E18/J18 | `info` = `[]` | Đồng ý | info phải là đối tượng ngay cả khi đủ tiền mua. |
| P75 | E19/J19 | `by` = `null` | Đồng ý | cap vẫn cần hạn khi N=0, reduce_by phải giữ by. |
| P83 | E20/J20 | `authorized_reduce_qty` = 0, cap null | Đồng ý 160.2 | Giữ ranh giới giữa không có quyền và quyền có trần nhưng chưa vượt. |

Đối chứng lần lượt ở D0 và D1. C01/C28 có quyền mua 100. G02/G19 có N=200, đối chiếu G19 tới bước 3. C10/T19 không cấp quyền. A12/J21 có cap=400, Q=400, N=0 và by hợp lệ. E13/J13 dùng cùng mã sai kiểu ở quyết định và bản sao định danh trong PLAN, chỉ thay một dữ kiện. Đối chiếu theo vị trí đã đăng ký, không biến lỗi kiểu thành lỗi tra cứu. E14/J14 cần bắt ngay ở (a), dù về sau cũng không trùng hạn lịch. Kiểm thêm Z002/Z102 để phân biệt hai đường.

**Không có cap thì cả authorized_reduce_qty và by phải là null.** Khi ấy N dùng trong phép tính và required_qty của thông điệp là 0. Không truyền số 0 ở đầu vào thay cho null. Nếu có cap, bắt buộc có by và lượng đúng công thức, kể cả khi lượng bằng 0. Đây là lý do E20/J20 bị bác trong khi A12/A22/J21 vẫn hợp lệ. S03 đã bác 0 trên đường có V.

### 0.3. Cặp phân biệt thứ tự kiểm

Mỗi cặp dưới đây chỉ đổi khả năng lấy ảnh, từ có sang thiếu. Bên trái trả Q07_INPUT_INVALID, bên phải trả STATE_UNAVAILABLE. Không sửa các đối chứng đã có.

| Lỗi giá trị được cô lập | D0 | D1 |
|---|---|---|
| Giá mua "10000.0" | E05/U01 | J05/U11 |
| V = −100 | S60/U02 | L12/U12 |
| Giờ quyết định muộn đúng 1 giây | A07/U03 | A14/U13 |
| Đồng thời buy 100 và cap 200 | A05/U04 | A17/U14 |
| Giá bán tự nguyện "10000.0" | S06/U05 | L15/U15 |
| Không cap nhưng lượng giảm 0 | E20/U06 | J20/U16 |
| by có hậu tố Z | L07/U07 | L17/U17 |

Chiều ngược lại, Z0B/Z1B là mua, Z0R/Z1R là giảm, S13/S57 là bán tự nguyện, đều thiếu ảnh và đúng kiểu. Từ mỗi gốc, thay đúng một trường sai kiểu, kết quả chuyển từ STATE_UNAVAILABLE sang Q07_INPUT_INVALID. Z0xx là D0, Z1xx là D1. Đuôi 01–15 theo thứ tự decision_id, hạn ý định, buy, cap, by, info, limit_price, price_ref, authorized_reduce_qty, budget_points, allow_research, allow_wait, work_points, delay_points, V. Z003 thử true, Z004 thử false. S15 thiếu ảnh, S43 có ảnh. Cả hai sai kiểu `info.allow_wait` nên đều dừng ở (a). S14 đã kiểm V là chuỗi. V12 kiểm đúng kiểu nhưng lẻ lô khi thiếu ảnh.

### 0.4. Hạn đã qua và BUY hết cửa

**Đồng ý Lệnh 153.3.** H sớm hơn d không phải lỗi dạng giờ. Với N > 0, vẫn xét chính quyết định đang làm để biết S. Mọi giây t ≥ d đều muộn hơn H. Do lịch tăng nghiêm ngặt, cũng không có quyết định sau nào đúng hạn. Giữ nguyên H, N và cảnh báo. Không có cửa nên min_excess_qty = excess_qty.

| Cặp | H = d | H = d − 1 giây |
|---|---|---|
| T01/H01 và T07A/H02 | REDUCE 200 | NO_POLICY / REDUCTION_WINDOW_CLOSED, mức vượt thấp nhất 200 |
| H06/H03 | SHORT, mức vượt thấp nhất 100 | SHORT vẫn đứng trước hết cửa, REDUCTION_INFEASIBLE_BY_DEADLINE, mức vượt thấp nhất 200 |
| H05/H04 | Thiếu trả lời, UNKNOWN / SOURCE_ANSWER_MISSING, mức vượt thấp nhất null | Đủ bằng chứng hết cửa, REDUCTION_WINDOW_CLOSED, mức vượt thấp nhất 200 |

**Đồng ý Lệnh 160.4.** Khi quyền mua hợp lệ và cận chi không vượt tiền chi được, chọn BUY. Không xét cửa khớp ở §3.2. W01/W02 và W03/W04 chỉ đổi `FEED_COMPLETE.through` từ 09:04:59 sang 09:05:00. Giờ nhận chứng nhận, quyết định và hạn ý định đều 09:05:00, theo đúng thứ tự ghi. Còn đúng một giây hoặc không còn giây nào. Q13 chỉ từ chối do hết hạn khi at sau hạn. Cả hai bên đều BUY 100 giá 10.000 và ghi RESERVED, J=1.001.000. Tiền còn chi được là 0 ở D0, 996.000 ở D1. Điều này không cho phép khớp lùi. Cần kiểm cả thông điệp và khoản giữ tiền thực nhận tại Q13.

### 0.5. X là nghĩa vụ bán, không phải cổ phần sắp về

`due_by_qty = B(H)` chỉ cộng lượng của các nghĩa vụ **BUY, OPEN** có `due_at ≤ H`. Đơn vị là cổ phần. Không cộng R, Qd, các khoản SELL hoặc khoản đã tất toán. Dùng cùng bộ lọc khi dựng chứng cứ từ ảnh đúng head nếu mất câu trả lời.

**Giới hạn của lịch sử hai quyết định.** ADR-0064 §4 dòng 62, 76–79, 86–92 yêu cầu S0 chỉ có một khoản mua chờ về, tất toán trước D1. D0 chỉ cho một lệnh, mọi khớp của lệnh cùng bên. Nếu có X bán trước D1, D0 chỉ có thể bán. Vì thế Qb=0 tại D1, S=Q và N ≤ Q vì cap không âm, Q tròn lô. Ngay cả nếu chỉ nhìn hạn của khoản mua mở đầu, §5 quy định cùng độ trễ T+2. Mua mở đầu không muộn hơn X nên với H sau hạn X, phần mua đó đã vào S hoặc B(H). Không thể làm S+B(H) < N bằng một lịch sử như vậy. Không thêm mua thứ hai vào S0 hoặc thêm D2 để lách cổng.

**Qua đầu vào thật của hợp đồng.** X1, X2, X3 mỗi nhóm có ba nhánh. D0 bán 300 qua ba lần khớp 100 theo thứ tự XYZ, YXZ, YZX. Nguồn chứng nhận đủ, tất toán A trước D1. X nằm đầu, giữa, cuối danh sách ba nghĩa vụ còn mở. Cả ba cùng đến hạn 09/01 09:00. H ở A/B/C lần lượt 08:59:59, 09:00:00, 09:00:01 ngày đó. Tại bước 7, Q=S=N=100, R=2.994.000, B(H)=0, ENOUGH, REDUCE 100. Nếu tính X ở B/C sẽ sai thành 100, tính cả ba sẽ thành 300. So chính ô đọc dù hành động vẫn đúng. F0/F1 cũ chỉ có các khoản mua. F3A/B, F4A/B có bán trước đó nhưng D1 không hỏi nguồn cho N > 0.

**Phép thử tách riêng theo ADR-0069 A.2.** Tệp `TTC_G3b_ANH_D1_GPT1_B3.json` kiểm phép đọc và phép chọn sau khi cấp ảnh. Truyền state, q07_decision, at, input và rules. Đầu vào là ảnh ghép để thử riêng phép tính. Không coi là opening, không nạp vào sổ, không tạo biên nhận và không cộng vào số lịch sử. So reads và 22 trường message. Mỗi nhóm I1, I2, I3 giữ X lần lượt đầu, giữa, cuối. Mọi ảnh có Qs=200, Qb=200, Qd=100, S=100, Q=N=300, cap=0, P=2.002.000, R=998.000, C=5.000.000, NAV=6.996.000. Tại D1 còn cửa nhưng chỉ có S, nên mức vượt thấp nhất bằng 200.

| Đuôi | Đầu vào thay đổi | B(H) | Thiếu | Kết quả đúng |
|---|---|---:|---:|---|
| A | H 09/01 08:59:59 | 0 | 200 | SHORT, K |
| B, C | H đúng 09:00 hoặc sau 1 giây. X bán và Y mua cùng hạn. Z mua đến 10/01 | 100 | 100 | SHORT, K |
| D, E | H 10/01 lúc 08:59:59 hoặc 09:00:00 | 100 rồi 200 | 100 rồi 0 | SHORT, K rồi UNCLEAR, D |
| G | Giữ H như C, chỉ chuyển khớp mua Z về phiên trước, hạn T+2 chuyển theo | 200 | 0 | UNCLEAR, D |
| F, H | Như C, G nhưng q13_answer=MISSING | 100 rồi 200 theo ảnh | 100 rồi 0 | Hai ô đọc null. Vẫn K rồi D |

Cặp yêu cầu ở H sau hạn X là I1C/I1G, I2C/I2G, I3C/I3G. Bản sai tính X ở C đạt 100 + 100 + 100 = 300 và trả D thay K. K là REDUCTION_INFEASIBLE_BY_DEADLINE, D là NO_DECISION_BETWEEN_DELIVERY_AND_DEADLINE. Cả hai đều NO_ORDER / NO_POLICY nên chỉ kiểm hành động sẽ lọt. I1F/I1H, I2F/I2H và I3F/I3H phân biệt cùng lỗi khi Q12 phải tự dựng lại từ ảnh. Kiểm tại H ở D1 không dùng dự kiến tất toán làm cổ phần đã nhận.

### 0.6. Phiếu sửa 1 · Thay đúng câu NAV của §5

«NAV tại giờ x = C + R − P + p(x) × Q. p(x) là mark_price của ảnh trong markets có cutoff lớn nhất không muộn hơn x, kể cả bằng x. Ở mỗi bước, x là at của bước ấy, kể cả bước bị từ chối, phát lại, dừng nhánh hay chỉ đọc. NAV không lưu trong sổ. Trong các câu "không đổi số dư", số dư là C, P, R, J, Qs, Qb, Qd.»

Điều kiện của opening: các ảnh có cutoff khác nhau, và có ít nhất một ảnh có cutoff không muộn hơn bước đầu.

X4A-6/X4B-6 chỉ thay giờ tất toán từ 09:00:59 sang 09:01:00 ngày 08/01. Q=100, C=999.000, R=2.994.000, P=0. NAV đổi từ 4.993.000 lên 5.093.000. X4C-6/X4B-6 giữ giờ, chỉ đổi mark_price M1. D1 dùng ảnh M1, giá giới hạn của lệnh vẫn 10.000. Khối nav_check kèm ảnh D1 kiểm riêng hàm NAV trên bảy số dư sau bước. K1–K4 theo Phiếu 1, K5/K6 thử đọc lại sau phát lại hoặc dừng, không giả lập thêm lịch sử. C36 có M0 và M7 cùng 10.000, NAV vẫn 3.001.000.

### 0.7. Phạm vi kiểm

Theo thông báo điều phối, GPT2 đã khớp 21.060 trường bản 2 sau loại 12 dòng không có căn cứ. Bản 3 đã được cùng ghế tính lại bằng số chính xác và kiểm cả lịch sử. Các mã tham chiếu tới G và V nằm ở nguồn gốc. Không chạy mô-đun sản phẩm, không khẳng định đã đạt 194 phép cắt trên sản phẩm.

## 1. Cách đọc và cách chạy

- `TTC_G3b_CA_GPT1_B3.json` giữ khuôn gốc. Nạp rules một lần, tách từng case_id bằng sổ mới, cấp opening, q07_decisions và các bước theo thứ tự. Không nạp expected làm đầu vào. Không truyền quyết định tương lai ở D0. Chỉ truyền lịch tương lai đã biết.
- `TTC_G3b_CHI_MUC_GPT1_B3.json` ghép mỗi case_id với rule_ids, plan_step, các cặp và hai phép cắt. Để ngoài dữ liệu chạy nhằm giữ nguyên khuôn và 22 trường. Mã G, V tham chiếu đúng bình luận khóa. Những mã khác chỉ thuộc gói này.
- Ở bước PLAN, qua điểm vào công khai của G3b với ảnh Q13 xác nhận. Đối chiếu hai phép đọc, 22 trường và thông điệp thực nhận ở Q13. Chạy các bước còn lại trên Q13. So từng trường biên nhận và số dư sau mỗi bước. Ví dụ F3B-8 phải giữ J=0 dù R đủ bù phần thiếu trên giấy. Không lấy kết quả của hàm con thay cho phép thử ở nơi dùng.
- Khi `input.state=UNAVAILABLE`, nguồn không cấp được ảnh đã xác nhận trùng đầu chuỗi. Khi `input.q13_answer=MISSING`, ảnh vẫn có nếu không ghi khác, nhưng phép hỏi tương ứng không có câu trả lời. Kiểm cả số lượt hỏi thực tế. Ô đọc null một mình không chứng minh hàm chưa được gọi. Với V phải có 0 lần hỏi cả hai loại. Trường hợp MISSING của yêu cầu bắt buộc hoặc mua phải thử mất trả lời trên đường gọi thật.
- Cùng một PLAN, so cả kiểu dữ liệu, tập khóa và giá trị, phân biệt 0, null, false, chuỗi và vắng trường. Nếu lỗi, hai ô đọc null, message và receipt null, error chứa mã. Không có lần gửi hoặc thay đổi tài sản. NO_ORDER hợp lệ phải được ghi và dùng quyết định.
- Mỗi cặp bắt đầu lại độc lập, so tới PLAN đích. Tên ca, ID tạo theo tên và các bản sao tất định không phải tác nhân thay đổi. Ở cặp giờ hợp lệ, giờ lịch kéo theo trường giờ trùng lịch. Khi chủ ý cho lệch, chỉ bản sao sai đổi. Cặp G19 dùng PLAN thứ hai ở G19-3. Các dòng sau PLAN đích không được nhìn trước.
- Với B01/G03, B15/G04 và G03/B04, thay một lượng phân bổ đã về trong Q cố định theo phép cắt B2. Qb, A, P và số dư dẫn xuất phải khớp theo. B12/B14 đổi cap, tính N bắt buộc kèm theo. F0 và F1 bỏ đúng một sự kiện SETTLE. Đây là thay một đầu vào nghiệp vụ, không phải tùy ý thay riêng một ô số dư. Các phép thử đơn trường khác như S19/V02, A09/A10 và T04/T05 giữ nguyên các đầu vào độc lập còn lại.

### Nguồn và thứ tự có hiệu lực

[Main d744c4b](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/tree/d744c4b710ada358440addcc40d3e9e8db11a8b7) · [ADR-0069 §3 và phụ lục A, B, C](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/blob/d744c4b710ada358440addcc40d3e9e8db11a8b7/architecture/adr/ADR-0069-dich-giai-doan-1.md) · [ADR-0064 §4](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/blob/d744c4b710ada358440addcc40d3e9e8db11a8b7/architecture/adr/ADR-0064-mot-lich-su-quyet-dinh-ke-hoach-tai-san.md#L60-L96) · [Dự thảo ADR-0068 §§2, 5](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/blob/41db50ad20f2fa1d758feb641503492aae697664/architecture/adr/ADR-0068-hoan-thanh-giai-doan-1.md). Dự thảo là danh mục cần xét theo A.4. ADR-0069 là căn cứ khi có khác biệt.

[Nền Q12/Q13](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/issues/148#issuecomment-8179998568) · [G phần 1](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/issues/148#issuecomment-8179999132) · [G phần 2](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/issues/148#issuecomment-8179999747) · [V bản 3](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/issues/148#issuecomment-8219438886) · [Đáp số V](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/issues/148#issuecomment-8219439414).

### Thứ tự kiểm và đơn vị

Cụm “đường cũ” ở P07 chỉ cách chọn sau khi qua kiểm đầu vào chung A.1, áp dụng cho mọi quyết định. Các bảng cặp cũ giữ các liên kết của bản gốc. Chỉ mục JSON đã nối thêm các cặp Y cho các hàng liên quan.

1. Ghép PLAN với vị trí đang xét trong decision_schedule. Trên đường V khác null giữ thứ tự V2(a) kiểu, V2(b) ảnh, V2(c) giá trị. Áp kiểm chung §2, kể cả giờ và hạn. Không tự sửa dữ liệu sai. Cả khi V null hoặc vắng đều áp dụng thứ tự (a), (b), (c) ở mục 0.1.
2. N>0 hợp lệ đi §3.1 theo hàng 1 đến 5. Dùng chứng cứ được phép tại mốc hiện tại để tính khả thi và m. Xử lý thiếu trả lời theo §3.1 trước khi phát thông điệp. V hợp lệ loại trừ N, cap, by, buy và dùng V3, V4. Phần còn lại đi §3.2 theo mua, nghiên cứu, chờ, hết phương án.
3. Đóng gói §3.3, chuyển Q13 đúng một lần khi có thông điệp. Không tự sinh lệnh sau NO_ORDER. Trần thanh khoản ngày thấp hơn lượng lệnh phải dừng tại G4 trước Q12 theo §3.1 dòng 42. G3b không có trường thanh khoản, không tự chia lệnh.
4. Đơn vị lượng, cap, S, Q, N, V, B(x), m là cổ phần. L là cp/lô, trong rules này bằng 100. Giá p là đồng/cp, tiền là đồng, phí f=0,001. b, w, z lần lượt là điểm ngân sách, công kiểm và chi phí trễ. H là by. d là giờ quyết định. Mọi mốc chính xác tới giây, UTC+07:00.
5. Cửa [u,wₜ] dùng được nếu max(u,d,feed_complete_through+1 giây) ≤ min(wₜ,hạn ý định,H). Bán tự nguyện bỏ H. Đây là điều kiện tồn tại, không cộng lượng cho mỗi cửa. Mỗi lần xét phải dùng mốc nguồn hiện tại của Q13.
6. Hai quy ước đã được điều phối chấp nhận khi nhận đặc tả L2 và nhắc lại trong lệnh L4, L1 bản 2. Không có yêu cầu giảm thì min_excess_qty=0, kể cả thiếu cận mua. Nếu có cap nhưng N=0, reduce_by giữ by. A12/A22 áp dụng đúng quy ước ấy. V không có cap và V4 luôn đặt reduce_by=null.

### Mã dùng trong bảng

Ký hiệu chỉ dùng để đọc bảng. JSON ghi đúng chuỗi đầy đủ.

| Ký hiệu | action | outcome | reason | qty |
|---|---|---|---|---:|
| E, X | Không có thông điệp | ERROR tại Q12 | Q07_INPUT_INVALID, STATE_UNAVAILABLE tương ứng | – |
| R | REDUCE | REDUCE | INDEPENDENT_RISK_REDUCTION | N |
| U | NO_ORDER | UNKNOWN | DELIVERY_UNCLEAR_BY_DEADLINE | 0 |
| LATER | NO_ORDER | UNKNOWN | WINDOW_AT_LATER_DECISION_ONLY | 0 |
| K | NO_ORDER | NO_POLICY | REDUCTION_INFEASIBLE_BY_DEADLINE | 0 |
| F | NO_ORDER | NO_POLICY | REDUCTION_WINDOW_CLOSED | 0 |
| D | NO_ORDER | NO_POLICY | NO_DECISION_BETWEEN_DELIVERY_AND_DEADLINE | 0 |
| M | NO_ORDER | UNKNOWN | SOURCE_ANSWER_MISSING | 0 |
| VSELL | REDUCE | REDUCE | VOLUNTARY_VALUE_EXIT | V |
| VS | NO_ORDER | RESEARCH, WAIT hoặc NO_POLICY | VOLUNTARY_SHARES_SHORT | 0 |
| VW | NO_ORDER | RESEARCH, WAIT hoặc NO_POLICY | VOLUNTARY_WINDOW_CLOSED | 0 |
| BUY | BUY | BUY | BUY_WITHIN_CASH_BOUND | buy |
| I | NO_ORDER | RESEARCH | VERIFY_JOINT_EVIDENCE_WITHIN_BUDGET | 0 |
| CWAIT | NO_ORDER | WAIT | CASH_BELOW_BOUND_WAIT_AUTHORIZED | 0 |
| WAIT | NO_ORDER | WAIT | WAIT_FOR_SCHEDULED_EVIDENCE | 0 |
| NONE | NO_ORDER | NO_POLICY | NO_ELIGIBLE_ACTION | 0 |

## 2. Quy tắc P01–P56 giữ từ bản 1

Cột nền đánh giá riêng số ca khóa G và V trước khi thêm ca. “Đủ” xét theo ranh giới của hàng. “Thiếu” có thể đã phủ một cặp nhưng thiếu trạng thái, vị trí hoặc điều kiện độc lập khác. Đây là đánh giá thiết kế. Chưa có kết luận rằng mã đã qua A.2 hoặc A.3.

| Mã | Nguồn | Công thức, điều kiện và kết quả | Nền G/V trước bổ sung | Cặp đối chiếu |
|---|---|---|---|---|
| P01 | §2 | Giờ PLAN bằng d tại đúng vị trí trong lịch, chính xác tới giây. Sai → E. | **Thiếu** · G02, G19 chỉ có giờ đúng | G02/A07, G19/A14 |
| P02 | §2 | Hạn ý định trùng đúng hạn của vị trí trong lịch. Sai → E. | **Thiếu** · G02, G19 chưa lệch hạn | G02/A06, G19/A15 |
| P03 | §2 | Không cho buy đi với cap dù N đúng. Sai → E. | **Thiếu** · Chưa cô lập ngoài V | G02/A05, G19/A17 |
| P04 | §2 | Q = Qs+Qb−Qd cp. S = Qs−Qd không thay Q. Lượng sai → E. | **Thiếu** · G03, G10B-8 thiếu vế sai | G02/A08, G19/A16, F4A/F4B |
| P05 | §2 | N phải bằng L × ceil(max(0,Q−cap)/L) cp. Đối chiếu lô đủ nhỏ nhất, không sửa N. Sai → E. | **Thiếu** · G14 chỉ kiểm phía làm tròn đúng | G02/A01, G02/A02, G02/A04, G02/A03, A09/A10, A11/A21, A20/A23, G19/T20, T18/T20 |
| P06 | §2 | Q ≤ cap thì N=0, sang §3.2, warning null. Giữ by nếu có cap. | **Thiếu** · G08A không có cap, thiếu điểm bằng | A12/A13, A12/A22, A20/A13, A12/A23, G02/A19 |
| P07 | V1 | V vắng hoặc null theo đường cũ. Có V khác null vào V2 trước khi chọn hành động. | **Thiếu** · G01 vắng V, V01 có V | C01/C21, S16/S17, S16/V01, S17/V01, S67/S55 |
| P08 | V2a | Kiểm kiểu mọi trường trước kiểm trạng thái. V nguyên cp, không chấp nhận boolean. Sai → E. | **Thiếu** · V04B là số 0, chưa sai kiểu | V01/S04, V01/S49, V01/S43, S13/S14, S13/S15, V01/S07 |
| P09 | V2b | Cần ảnh đã xác nhận trùng head rồi mới kiểm giá trị. Thiếu → X kể cả V lệch lô. | **Thiếu** · V04A/V12, thiếu V đúng và D1 | V04A/V12, V01/S13, S55/S57, V08/S73 |
| P10 | V2c | V dương, 0 bị bác kể cả Q>0. Sai → E. | **Thiếu** · V04B/V01 chưa sát nhau | V04B/S10, V04B/S60 |
| P11 | V2c | V chia hết cho L. Sai → E. | **Thiếu** · V04A lệch lô, chưa sát | V01/S05, V01/V04A |
| P12 | V2c | V ≤ Q. Thiếu S không làm V sai. Vượt Q → E. | **Thiếu** · V04C vượt, V02 bằng trên ảnh khác | S11/V04C, S55/S56, F4A/F4B |
| P13 | V2c | Giá có mặt, chuỗi chuẩn §1, dương. Sai → E. | **Thiếu** · V01/V04D, V11. Thiếu biên dạng số | V01/V04D, V11/S09, S69/S70, V01/S06, V01/S08, V01/S59, V01/S07, V01/S18 |
| P14 | V2c | buy phải null. Sai → E. | **Đủ** · V01/V04E | V01/V04E |
| P15 | V2c | cap phải null, kể cả cap=0 cũng bị bác. Sai → E. | **Thiếu** · V04F đổi ba trường | V01/S02, V01/S62 |
| P16 | V2c | by phải null. Sai → E. | **Thiếu** · V04F chưa cô lập | V01/S01, S55/S58 |
| P17 | V2c | authorized_reduce_qty phải null, kể cả 0 cũng bị bác. Sai → E. | **Thiếu** · V04F chưa cô lập | V01/S03 |
| P18 | V2 và §2 | Có V vẫn kiểm giờ và hạn ý định. E hoặc X không đọc cận, không gửi. | **Thiếu** · V04, V12 chưa sai giờ | V01/S50, V01/S51, V01/S13 |
| P19 | §3.1 | S lấy từ đầu chuỗi hiện tại. S ≥ N → ENOUGH. Đọc deliverable_by gắn nhánh, quyết định, ảnh, N, H. | **Thiếu** · G02/G03 chưa sát điểm bằng | B01/G03, B15/G04, F0A/F0X |
| P20 | §3.1 | B(x) cộng các khoản mua còn mở đến hạn không muộn hơn x, theo cp. S+B(H) < N → SHORT, còn lại UNCLEAR nếu S < N. Thiếu = max(0,N−S−B(H)). | **Thiếu** · G03/G04 chưa sát giây giao | B05/B06, F2A/F2B, F0A/F0X, F0A/F0Y, F0A/F0Z |
| P21 | §3.1 | Hiện tại dùng S, kể cả đã đến giờ giao nhưng chưa SETTLE. Quyết định sau dùng S+B(d). | **Thiếu** · G04, G11, G19 chưa sát lúc giao | B11/B08, F0A/F0X, F0A/F0Y, F0A/F0Z |
| P22 | §3.1 | Xét vị trí hiện tại rồi mọi vị trí sau với d ≤ H. D1 cuối cùng. Dự phóng không sinh quyền. | **Thiếu** · G11, G13A, G19 thiếu d=H±1 giây | B08/B09, B09/B10, T04/T05, T07A/T07B |
| P23 | §3.1 | Tồn tại giây t trong một cửa đóng [u,w], t ≥ d. Đúng một giây vẫn đủ. | **Thiếu** · G13A/G13B cho cửa đơn, thiếu d dịch sát | G13A/G13B, T12/T13, T01/G15 |
| P24 | §3.1 | t > feed_complete_through hiện tại, loại đúng mốc cả ở cuối cửa. | **Thiếu** · G15 thiếu vế kề | T01/G15, T03/T04, T07A/T07B, T08A/T08B, T09A/T09B |
| P25 | §3.1 | t ≤ hạn ý định của đúng vị trí, tách với H. | **Thiếu** · G13A/G13B không đổi hạn này | T10/T11, T04/T06 |
| P26 | §3.1 | t ≤ H. Lấy cả giây đúng H dù ý định dài hơn. | **Thiếu** · G15, G13A thiếu cặp H±1 giây | T14/T15, T02/G15, B09/B10 |
| P27 | §3.1 hàng 1 | Hiện tại đủ và còn cửa → R, lượng N, dù D1 cũng có thể đủ. | **Thiếu** · G02, G04 chưa cô lập ưu tiên | T03/T04, B15/G04 |
| P28 | §3.1 hàng 2 | Chỉ lần sau bán được, S < N → U. Chưa bán ngay. | **Thiếu** · G13A/G13B, thiếu sát lúc giao | G13A/G13B, B08/B09, B15/G04 |
| P29 | §3.1 hàng 2 | Chỉ lần sau bán được, S≥N → LATER. | **Thiếu** · G chưa có mã này | T03/T04, T04/T05, T04/T06 |
| P30 | §3.1 hàng 3 | Không có cách đủ và SHORT → K, kể cả hết cửa. | **Thiếu** · G03, G23A chưa đồng thời hết cửa | B05/B06, T16/T17, B13/B14, B12/B14 |
| P31 | §3.1 hàng 4 | Có vị trí đủ cp nhưng mọi vị trí đủ đều hết cửa → F. | **Đủ** · G13A/G13B, G15 | G13A/G13B, T04/T05, M06/M11 |
| P32 | §3.1 hàng 5 | Còn lại D, không có quyết định giữa khi đủ và H. | **Thiếu** · G11 thiếu vế kề | B05/B06, B08/B09, F2A/F2B |
| P33 | §3.1 | excess_qty=E₀=max(0,Q−cap) cp, không thay bằng N. | **Thiếu** · G14 và G02 thiếu sai biệt 1 cp | B02/B03, A09/G14, A20/A23 |
| P34 | §3.1 | m = max các min(N,L×floor(lượng có/L)) trên các vị trí còn cửa, rỗng lấy 0. min_excess_qty=max(0,E₀−m). | **Thiếu** · G03, G13A/B, G14 thiếu dư lẻ | B02/B03, G03/B04, T16/T17, T10/T11, T03/T04 |
| P35 | §3.1 MISSING | Chứng minh bất khả thi thì giữ K, F hoặc D và số tối thiểu dù MISSING. | **Thiếu** · G23A chỉ phủ K | G23A/M02, G13B/M04, G11/M05, G15/M07, M06/M11 |
| P36 | §3.1 MISSING | Nếu lẽ ra R, U hoặc LATER → M với min_excess_qty=null. Không bán. | **Thiếu** · G23B chỉ một phía | M01/G23B, G04/M03, T04/M06, G19/M08 |
| P37 | §3.1 MISSING | Không có ảnh xác nhận trùng đầu chuỗi → X, kể cả khi dữ kiện khác gợi ý K. | **Thiếu** · Chưa có X ngoài V | G23B/A18, G23A/M10, M08/M09 |
| P38 | V3 | Đủ S ≥ V và còn cửa → VSELL đúng V, không hạ lượng. Xét cả tại D1. | **Thiếu** · V01/V02 khác nhiều đầu vào | S19/V02, S12/S11, S42/V15, F1A/F1X, F1A/F1Y, F1A/F1Z |
| P39 | V3 | S < V → VS kể cả hết cửa. Không xét lần sau dù A sắp về. | **Thiếu** · V02, V09 chưa cô lập ưu tiên | V09/S36, S19/V02, V02/S40 |
| P40 | V3 | Khi S ≥ V, không giây hợp lệ → VW. Cửa đóng hai đầu, t ≥ d, t ≤ hạn ý định, không có H. | **Thiếu** · V03 chỉ phía hết cửa | S31/S32, S33/S34, S38/S39 |
| P41 | V3 | Phải có t > mốc nguồn mới nhất. Quét hết các cửa, trước khi xét thông tin. | **Thiếu** · V03, V08 chưa chạm mốc | S37/S38, S52A/S52B, S53A/S53B, S54A/S54B |
| P42 | V3 | Không gọi hai phép đọc cho V, kể cả khi MISSING. Hai ô null. Không được chuyển sang mua. | **Thiếu** · V01/V08 khi bán | V01/V08, V08/S73, V02/S40, V03/S41, S27/S65, S38/S66 |
| P43 | V3 | Không bán thì giữ VS hoặc VW. Cho nghiên cứu và b≥w+z → RESEARCH trước WAIT. | **Thiếu** · V15/V16 cho VS, thiếu VW và tắt quyền | V15/V16, S27/S28, V15/S23, V15/S24, V15/S25, S46/S47 |
| P44 | V3 | Nghiên cứu không đạt, được chờ và b≥z → WAIT. Không đạt → NO_POLICY. Vẫn giữ VS hoặc VW. | **Thiếu** · V02/V14 chỉ thay quyền, thiếu biên 2/3 | V02/V14, V02/S20, S21/S22, S22/S26, V03/S29, V03/S30, V02/S45 |
| P45 | V3 | NO_ORDER dùng hết quyết định bất kể nhãn. Thông điệp đã ghi trùng → SAME_PLAN, khác → DECISION_ALREADY_USED. | **Thiếu** · V02-3/4, G04-3, G07-3/4. Thiếu NO_POLICY sau V | S21/S22, S71/S72 |
| P46 | V4 | Trong cả ba kết quả V, required_qty=excess_qty=min_excess_qty=0, warning=reduce_by=null. | **Thiếu** · V01, V02, V03. Thêm biên chuyển có và không có V | S12/S11, S31/S32, S16/V01, S67/S55 |
| P47 | §3.2 | N=0 và không V. Có buy thì Q13 tính Bₘ=buy×p×(1+f) đồng chính xác. Bₘ ≤ C−P−J → BUY trước các nhánh thông tin. | **Thiếu** · G01/G05 khác lượng, thiếu bằng tiền | G05/C01, C06/C08, C19/C20, C28/C35, C33/C34, C01/C25, C01/C27, F3A/F3B |
| P48 | §3.2 | Có buy, thiếu trả lời cận → M ngay, không đặt, min_excess_qty=0. Nếu không có buy thì không hỏi cận. | **Thiếu** · Chưa có M khi xin mua | C01/C02, G05/C03, C06/C09, C28/C29, G06/C22 |
| P49 | §3.2 | Không mua, được nghiên cứu và b≥w+z → I trước chờ. | **Thiếu** · G06/G08A sát 9/8, thiếu tắt quyền và mua thiếu tiền | G06/G08A, G06/C10, G06/C11, G06/C12, C06/C07, C16/C17 |
| P50 | §3.2 | Không đủ nghiên cứu, cho chờ và b≥z → chờ. Nếu vừa thiếu tiền mua → CWAIT, nếu không → WAIT. | **Thiếu** · G05, G08A/B thiếu sát 2/3 | G05/C04, G05/C05, G05/C18, G08B/C13, C13/C14, C13/C15, C18/C30 |
| P51 | §3.2 | Mọi lựa chọn đều không đạt → NONE. Giữ nguyên tiền và không có lệnh. | **Thiếu** · G08B chỉ một vế | G08B/C13, C13/C14, G05/C05, T19/S67 |
| P52 | §3.3 | Sao đúng lịch sử, nhánh, vị trí, quyết định, quy tắc, ảnh và mốc. intent_id=I/decision_id, plan_id=P/decision_id. | **Thiếu** · G10B, G19 có đổi ảnh, không đổi riêng cutoff | C23/C24, C36/C23, G19/A14 |
| P53 | §3.3 | Bán hoặc mua giữ nguyên lượng và giá do Q07 cho. NO_ORDER có qty=0, giá null. | **Thiếu** · G13A/B đều không đặt, thiếu điểm chuyển giá lẻ | G05/C01, C01/C26, V01/S18, S19/V02, T03/T04 |
| P54 | §3.3 | required_qty=N, reduce_by=by của yêu cầu, warning=REDUCTION_OUTSTANDING khi N>0, còn lại null. Giữ cả khi không đặt. | **Thiếu** · G03, G23B, G08B, thiếu N=0 có cap | A12/A13, T03/T04, G04/M03, M01/G23B |
| P55 | §3.3 | Đúng 22 khóa. Giữ actual_executable_quantity=0 và execution_available=false cả khi có lệnh giấy. | **Đủ** · G01, G02, V01, G08B, mọi thông điệp | G05/C01, T03/T04 |
| P56 | §3.3 | NO_ORDER ghi một lần. Phân biệt ERROR không gửi, NO_ORDER ghi, và lệnh thật sự được Q13 nhận. | **Đủ** · V01/V04E, V02-3, G04-3, G07-4 | V01/V04E, S21/S22, C01/C02 |

### Truyền đủ 22 trường

| Nhóm | Trường | Cần đối chiếu |
|---|---|---|
| Nhánh và trạng thái | history_id, branch_id, state_ref | Nhánh của sổ và head ngay trước PLAN, không lấy head sau ghi. |
| Quyết định và kế hoạch | decision_id, intent_id, plan_id | Đúng quyết định, I/ và P/ nối cùng decision_id. |
| Chính sách và giá | rule_id, price_ref, cutoff, expires_at | Từ rules, quyết định và đúng markets[price_ref]. cutoff khác giờ ra quyết định. |
| Kết quả | action, outcome, reason, qty, limit_price | Theo bảng trên. NO_ORDER luôn 0 và null. Mã không bán V vẫn giữ cả khi chuyển sang nghiên cứu hoặc chờ. |
| Yêu cầu giảm | required_qty, reduce_by, excess_qty, min_excess_qty, warning | Theo P06, P33–P36, P46, P48, P54. V không tạo hạn giảm. |
| Chế độ | actual_executable_quantity, execution_available | Số nguyên 0 và boolean false. |

### Vị trí và phản ví dụ có số

- ADR-0064 §4 dòng 60, 87, 92, 95 được bảo lưu bởi ADR-0069 phụ lục B dòng 85. Tại D0 tập gồm D0 và nhiều nhất D1. Tại D1 chỉ còn D1. Không có phần tử giữa hoặc D2. Không đưa q07_decisions tương lai thay lịch. D0 hiện tại mất đúng một giây ở T03/T04 làm R thành LATER. T04/T05 chỉ loại D1 khỏi hạn, LATER thành F. T07A/B thử riêng tại D1. A07/A14, A06/A15, A05/A17, A01/A16 lần lượt vi phạm giờ, hạn, mua kèm trần và lượng tại mỗi vị trí được xét.
- B11/B08 chỉ xét phép dự phóng tại D0 với d sau là 08:59:59 hoặc 09:00:00, A đến 09:00:00. Đây là ca dừng tại PLAN D0. Không thực hiện D1 trước khi A tất toán. B08/B09/B10 tách giây d=H khỏi d>H. Với T10–T15, giây 09:04:00 của 09/01 đứng đơn lẻ trong S3_0904. T10/T11 đổi hạn ý định, T12/T13 đổi d, T14/T15 đổi H.
- Cửa ngày đầu, hai vị trí giữa và cuối của DAY lần lượt bị cắt đúng một giây ở T01/G15, T07A/B, T08A/B, T09A/B. Các cặp V tương ứng là S37/S38, S52A/B, S53A/B, S54A/B. Ở lịch S3_0904, chỉ một cửa giữa có thể cứu quyết định. S33/S34 thử ngay tại đầu cửa và muộn một giây.
- D0 dùng S0 có một khoản A. Tại D1, F0A và F1A đã nhận X,Y,Z. Thay đúng một khoản chưa giao ở đầu, giữa hoặc cuối bằng các nhánh X, Y, Z. Q=500, S giảm từ 500 về 400, phần tối thiểu của nhánh bắt buộc tăng từ 0 lên 100. Nhánh V chuyển thành VS. F2A/F2B có cả ba khoản cùng đến hạn 09:00. Chênh một giây làm B(H) từ 0 thành 300, K thành D vì D1 không còn quyết định sau. Không bịa hạn giao riêng cho các khớp cùng phiên.
- B02/B03 giữ N=200, S=100, chỉ đổi cap 250 thành 249. Phần vượt 150 thành 151, phần còn vượt tốt nhất 50 thành 51. T16/T17 đều K nhưng tối thiểu 200 và 100. Chỉ so action sẽ bỏ lọt.
- C01/G05 cho chi được 1.001.000 và 1.000.999 đồng. C19/C20 so đúng cận 1.001.001,001 đồng với thiếu 0,001 đồng. F3A/F3B có tiền chi được 999.000, R=998.000. Cận 998.999,001 được mua, 999.000,002 bị chặn. J không thể dương trước PLAN trên lịch sử hợp lệ chỉ có D0/D1 và không lệnh mở tại hai mốc. Kiểm J ngay sau đặt mua và qua khớp, không tạo số dư mở đầu vô căn cứ.
- C02, C03, C09, C29 đều không có yêu cầu giảm, thiếu cận mua, M và min_excess_qty=0. G23B, M03, M06, M08 cùng mã M khi còn khả năng giảm nhưng min_excess_qty=null. M04, M05, M07 và M11 vẫn là NO_POLICY. S73 thiếu cả trả lời lẫn ảnh, nên X.

## 3. Bản sai P01–P56 phải bị bác

Mỗi hàng là hai bản sai độc lập. Bản thứ hai giữ đúng hàm đích. Tạo sai lệch tại nơi dùng bằng cách bỏ lời gọi, bỏ kết quả hoặc truyền thiếu dữ liệu. Mã bước nêu một điểm quan sát bắt buộc, lệch sớm hơn cũng trượt. Tại PLAN phải kiểm đồng thời reads, message, receipt, after và lời gọi thật, kể cả khi Q13 còn một lớp chặn khác. Với P45, kiểm thêm biên nhận sau tất toán. Không thay hàm thật bằng phép giả lập trả đáp số. Chưa chạy 112 bản sai trên mã sản phẩm.

| Mã | Bản bỏ quy tắc | Bước phải bắt | Bản giữ hàm đúng, làm sai ở nơi gọi | Bước phải bắt |
|---|---|---|---|---|
| P01 | Bỏ đối chiếu giờ PLAN với d | A07-1 | Bỏ at, điền d thay cho giờ nhận | A14-3 |
| P02 | Bỏ so hạn ý định với lịch | A06-1 | Ghi đè hạn Q07 bằng hạn lịch trước khi kiểm | A15-3 |
| P03 | Bỏ loại trừ buy và cap ngoài V | A05-1 | Chỉ truyền cap, làm mất buy trước kiểm | A17-3 |
| P04 | Bỏ Qb khỏi phép xác định Q | G02-1 | Truyền Qs+Qb, bỏ Qd ở D1 | F4B-8 |
| P05 | Bỏ kiểm N bằng lượng nguyên lô nhỏ nhất | A01-1 | Tự thay N bằng số đúng trước khi kiểm | A03-1 |
| P06 | Bỏ nhánh Q=cap được phép N=0 | A12-1 | Bỏ by khi xuất nếu N=0 | A12-1 |
| P07 | Bỏ quy ước null tương đương vắng V | C21-1 | Bỏ V khi chuyển quyết định sang bước chọn | S55-3 |
| P08 | Bỏ kiểm kiểu V trước khi xét ảnh | S14-1 | Thay info.allow_wait bằng giá trị mặc định trước kiểm | S43-1 |
| P09 | Bỏ kiểm ảnh trước kiểm lô | V12-1 | Bỏ kết quả kiểm không có ảnh, dùng ảnh mở đầu | S57-3 |
| P10 | Bỏ điều kiện V>0 | V04B-1 | Xử lý 0 như vắng trường | V04B-1 |
| P11 | Bỏ kiểm V chia hết cho L | S05-1 | Làm tròn V trước V2 | S05-1 |
| P12 | Bỏ quyền bán đúng Q, chỉ nhận V < Q | S11-1 | Đưa S thay cho Q ở V2 | S11-1 |
| P13 | Bỏ điều kiện giá phải dương | V11-1 | Xóa xuống dòng cuối trước kiểm chuỗi gốc | S59-1 |
| P14 | Bỏ kiểm buy null khi có V | V04E-1 | Lọc mất buy trước V2 | V04E-1 |
| P15 | Bỏ kiểm cap null khi có V | S62-1 | Loại cap khi truyền V | S02-1 |
| P16 | Bỏ kiểm by null khi có V | S01-1 | Bỏ by khi chuyển quyết định | S58-3 |
| P17 | Bỏ kiểm authorized_reduce_qty null khi có V | S03-1 | Đổi N=0 thành null trước kiểm | S03-1 |
| P18 | Bỏ kiểm giờ chung trên đường V | S51-1 | Vẫn gọi Q13 bằng NO_ORDER sau lỗi | S50-1 |
| P19 | Bỏ điểm bằng ở S≥N | B01-1 | Giữ S của D0 sau giao | F0A-10 |
| P20 | Bỏ khoản có giờ giao đúng H | B06-1 | Đưa duy nhất khoản đầu vào phép đọc, bỏ Y và Z | F2B-7 |
| P21 | Bỏ giới hạn chỉ dùng S ở quyết định hiện tại | F0X-9 | Truyền H thay d cho lần sau | B11-1 |
| P22 | Bỏ D1 khỏi tập ứng viên tại D0 | B08-1 | Chỉ truyền vị trí hiện tại | T04-2 |
| P23 | Bỏ cửa chỉ có một giây | G13A-1 | Không truyền d vào phép giao cửa | T13-1 |
| P24 | Bỏ điều kiện t phải sau mốc nguồn | T04-2 | Giữ mốc mở đầu sau FEED_COMPLETE | T09B-4 |
| P25 | Bỏ giây cuối của hạn ý định | T11-1 | Dùng hạn ý định D0 cho D1 | T11-1 |
| P26 | Bỏ giây đúng H | T14-1 | Chỉ truyền hạn ý định | T15-1 |
| P27 | Bỏ ưu tiên bán ngay khi cả hai lần đều được | T03-2 | Bỏ kết quả đủ hiện tại và tiếp tục tìm | B15-1 |
| P28 | Bỏ nhánh đủ nhờ giao ở lần sau | G04-1 | Thay lượng tại lần sau bằng S hiện tại | G13A-1 |
| P29 | Bỏ phân biệt ENOUGH khi chỉ lần sau còn cửa | T04-2 | Bỏ trạng thái ENOUGH ở nơi chọn lý do | T04-2 |
| P30 | Bỏ ưu tiên SHORT khi đồng thời hết cửa | T16-2 | Dừng ở cửa đóng đầu tiên, bỏ qua nguồn | T16-2 |
| P31 | Bỏ nhánh đã đủ nhưng hết cửa | G13B-1 | Ghép cửa của vị trí khác với vị trí đủ cp | G13B-1 |
| P32 | Bỏ nhánh không có quyết định sau giao kịp H | B06-1 | Tạo thêm quyết định tại giờ giao | F2B-7 |
| P33 | Bỏ phần vượt gốc, ghi N | B02-1 | Đánh mất cap gốc rồi suy ngược từ N | B03-1 |
| P34 | Bỏ lọc cửa khi tính lượng tốt nhất | T16-2 | Không truyền phần có thể bán khi S nhỏ hơn N | B02-1 |
| P35 | Bỏ ngoại lệ bất khả thi đã có chứng cứ | M04-1 | Truyền danh sách nghĩa vụ rỗng khi MISSING | M05-1 |
| P36 | Bỏ phủ quyết MISSING khi còn cách giảm | M03-1 | Đổi min_excess_qty null thành 0 ở nơi ghi | G23B-1 |
| P37 | Bỏ lỗi hệ thống khi không có ảnh xác nhận | A18-1 | Dùng ảnh gần nhất dù không trùng đầu chuỗi | M09-3 |
| P38 | Bỏ điều kiện đủ toàn bộ V, bán phần đang có | S11-1 | Truyền Q thay cho S ở phép kiểm đủ V | F1Y-9 |
| P39 | Bỏ ưu tiên thiếu cổ phần khi cùng hết cửa | V09-1 | Cộng khoản A sẽ giao vào S tại D0 | V02-1 |
| P40 | Bỏ chặn hết hạn ý định khi bán V | S31-1 | Không truyền giờ quyết định khi kiểm cửa | S34-1 |
| P41 | Bỏ loại giây đúng mốc chứng nhận trên đường V | S38-2 | Không cập nhật mốc chứng nhận từ sổ | S54B-4 |
| P42 | Bỏ miễn hỏi nguồn khi có V, chuyển MISSING thành UNKNOWN | V08-1 | Vẫn gọi phép đọc rồi bỏ trả lời, kiểm số lần gọi bằng 0 | S65-1 |
| P43 | Bỏ ưu tiên nghiên cứu khi V không bán được | V15-1 | Đặt cứng công kiểm bằng 6 ở nhánh không bán | S24-1 |
| P44 | Bỏ ngưỡng chờ khi không bán được V | S21-1 | Truyền quyền chờ mặc định true khi thiếu điểm nghiên cứu | S26-1 |
| P45 | Bỏ hiệu lực dùng hết quyết định sau NO_ORDER | S71-3 | Không gửi NO_ORDER tới Q13, mất lý do DECISION_ALREADY_USED | S21-3 |
| P46 | Bỏ quy ước ba số 0, điền V vào required_qty | V01-1 | Dùng lại cảnh báo từ D0 bắt buộc tại D1 tự nguyện | S55-3 |
| P47 | Bỏ dấu bằng ở so cận với tiền chi được | C01-1 | Cộng R vào tiền chi được ở nơi so cận | F3B-8 |
| P48 | Bỏ nhánh thiếu cận chi, tự tính để mua | C02-1 | Bỏ kết quả thiếu cận rồi xét RESEARCH | C09-1 |
| P49 | Bỏ dấu bằng tại ngưỡng nghiên cứu | G06-1 | Truyền công kiểm bằng 0 dù Q07 khai 6 | C07-1 |
| P50 | Bỏ phân biệt vừa thiếu tiền ở nhánh chờ | G05-1 | Mặc định được chờ, bỏ giá trị allow_wait | C14-1 |
| P51 | Bỏ kết quả cuối NO_POLICY, chờ mặc định | G08B-1 | Bỏ kết quả cuối, phát WAIT khi không có quyền | C05-1 |
| P52 | Bỏ sao cutoff, dùng giờ quyết định | C24-1 | Truyền M0 thay M7 | C23-1 |
| P53 | Bỏ phần lẻ của giá giới hạn | C26-1 | Chuyển giá đánh dấu thay giá giới hạn khi gửi Q13 | S18-1 |
| P54 | Bỏ yêu cầu giảm ở UNKNOWN | M03-1 | Ghi hạn ý định thay cho by | T04-2 |
| P55 | Bỏ khóa thực thi giấy, bật khi có lệnh | C01-1 | Ghi đè hai trường bằng quyền giấy khi đưa thông điệp sang Q13 | T03-2 |
| P56 | Bỏ phân biệt ERROR với NO_ORDER | V04E-1 | Bỏ lời gọi Q13 sau PLAN, chỉ trả thông điệp mẫu | C02-1 |

## 4. Kiểm đủ danh mục A.4 và giới hạn của G3b

| Nguồn | Phần xét tại Q12 | Phần thuộc nơi khác và lý do |
|---|---|---|
| ADR-0068 §2 dòng 19–30 | Dùng đúng quyền từ Q07. Không có quyền thì không tự tăng, không suy hành động từ trạng thái nghiệm ngược. | G2 kiểm chế độ, chứng từ, nợ xuyên kỳ, thanh toán từng ngày, dời A, chống tính trùng, tiếp nối, khung thay thế, miền tìm. Ba ví dụ L âm ở dòng 29 và các phản ví dụ tiền, nợ thuộc dữ kiện mà PLAN không nhận. |
| §2 dòng 32–40 | G14, B02/B03 giữ trần gốc. T18 kiểm cap=0, Q=N=400. B12–B14 kiểm hai hạn tách rời. | G2 tính 2.505.000/10.000 → 250,5 → 250 và chọn trần nhỏ nhất. G4 bác đăng ký nhiều hạn, Q14 chấm từng căn cứ. Ví dụ Q=400, trần 0 và 200, cuối hạn 100 → quá hạn 100 và 0. Không nhét căn cứ thứ hai vào thông điệp. |
| §2 dòng 42–46 | P07–P18, P38–P46. V15/V16 và S21 đủ 9/8/2. S71/S72/S21 nhận A rồi gửi lại bằng mã kế hoạch khác. Cả ba phải DECISION_ALREADY_USED. | Q13 bác BUY trực tiếp qua V17/V18 và đối chiếu giá, lượng V05/V13. Q14 không lập dòng khi cap null. Không sửa V5 hoặc V6. |
| §2 dòng 48–52 | F3 và F4 thử Qd, R, tiền, NAV ở nơi dùng. Đường ghi đi qua Q13. | G2 kiểm xong mới ghi. G4 cấp trạng thái, cắt lịch sử, phân rã và khóa Q14. PLAN không nhận sổ chứng từ thô. |
| §5 dòng 94–108 | Cặp 1 và 2 có các đường mua, chờ, bán V. Cặp 3 giữ phủ quyết. Cặp 4 giữ nguyên H. Nhóm 5 có hai đầu ra G19-3 và T19-3 tùy có giảm độc lập. | Một commit, môi trường, dấu, S0, điều kiện thông cổng, phép đổi ngày thu, hai lịch bán nốt và nhóm 5 phải chạy qua G4. Bộ biến thể kín, số lượng tối thiểu cũ và người giữ đề theo phụ lục C hiện hành. G3b không giữ hay tạo đề kín. |
| §5 dòng 110–112 | Bác tráo loại giảm, suy trần từ lượng, giao sớm, mất một lô, dùng lại quyết định, NAV sai 1 đồng, thay kế hoạch thật và phát thông điệp sau lỗi. Quan sát Q13 thật. | G2/G4 kiểm mất căn cứ thứ hai, bỏ chi có ngày, che thiếu tiền bằng thu sau, thiếu tiền khi A chưa dời, vay sau kỳ, mất vai/đổi chế độ, khóa nhầm giảm độc lập, trừ thẳng A(q−q²), trừ nền lặp, sai tiếp nối, thuận ngược khác lịch, thay trạng thái, nối dòng cùng giây, trễ mà báo đạt, ghi dở và mã thật. G3a kiểm tất toán lại. Nhãn tối đa ACCEPTED_SYNTHETIC_ENGINEERING / NOT_VALIDATED. |

**Phản ví dụ ở các bản chấm.** Đường dẫn dùng số PR và số bình luận.

- [#236/8212166429 C5](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/pull/236#issuecomment-8212166429), [8212401584 B5](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/pull/236#issuecomment-8212401584) và [8212570885](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/pull/236#issuecomment-8212570885). Q=200, S=100, V=200, giá 10.000, công 6, trễ 3. V15/V16, S21/S22 và S71/S72 kiểm đồng thời hành động, quyền chờ, nghiên cứu, giá null và tiêu quyết định.
- Các ví dụ thu 60 ngày 180, vay 100, giá 100 và BUY 500.000, chi 11 rồi thu bù, chi 60/61 năm 5 tại [#236/8213026020](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/pull/236#issuecomment-8213026020) và ba bản chấm trước đi qua G2/G4. Không gán số tiền doanh nghiệp cho tiền danh mục.
- [#237/8218024904 C1–C2](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/pull/237#issuecomment-8218024904). S=100, Q=400, A=300. B12 cap 200 trước 10:00 D0 → K. B13 cap 0 trước 11:00 D1 → U. B14 cap 0 cùng hạn sớm → K. Đây là ba quyết định thuộc ba lịch sử riêng. Đăng ký hai hạn cho một quyết định bị bác trước Q12. Dùng G19 kiểm từng vị trí, không thêm D2.
- [#237/8218350539](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/pull/237#issuecomment-8218350539) và [8218609718 §2](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/pull/237#issuecomment-8218609718). G19-3 và T19-3 có Q=S=400, tiền 1.997.000, NAV 5.997.000. Khi chứng từ hỏng, G2/G4 phải bỏ tăng và V, vẫn gửi yêu cầu độc lập nếu có. Với cap=200 Q12 giảm 200. Không có yêu cầu, quyền chờ đang bật thì WAIT. Không lấy cặp này làm bằng chứng Q12 phát hiện việc rút chứng từ. Cắt lịch 5 xuống 2 năm, nợ 0→10→0 trong ngày cần kiểm tại G2/G4.

## 5. So máy phụ lục V

Tính riêng 43 bước tại 23 nhánh từ bình luận 8219438886 bằng số hữu tỷ. Đối chiếu Q và NAV lần nữa từ tổng khớp ròng. Trước khi mở bình luận 8219439414, đã lưu bảng trung gian gồm 43 hàng theo khuôn Lệnh 136 và ba mốc T, SHA-256 `fb5bbdfa27768ae9d1046a10b5576bf8a6e158d204b406953f07e39270a1212f`. Đó là dấu của bảng trung gian, không phải dấu tệp giao.

Sau khi mở đáp số, dùng khuôn JSON và định danh, ảnh giá, giờ của phần đầu vào để triển khai các trường còn lại. So đệ quy toàn bộ expected từng bước, kiểm thêm và thiếu khóa, kiểu và giá trị. Một trường lá có giá trị null hoặc danh sách rỗng tính một. Không tính metadata, trường đầu vào, tên bước, hay cộng lặp bảng trung gian. Dữ liệu trước so có trong before. Có thể tái tạo byte bảng trung gian bằng JSON thụt hai dấu cách, giữ thứ tự khóa, ký tự ngoài ASCII viết escape, xuống dòng LF cuối.

| Phần | Phạm vi | Số trường | Lệch |
|---|---|---:|---:|
| Bước | 43 bước gồm cả lỗi Q12 không sinh biên nhận | 1.055 | 0 |
| Q14 theo đề chữ | V01 Q=200, V06 Q=300 không dòng. V07 Q=100, D1-V07 MET, quá hạn 0, chốt V07-5 | 13 | 0 |
| Q14 kiểm thêm | V02 tại 08/01/2031 09:05:00, head V02-2, seq 2. Chỉ bản JSON nêu mốc này. Tính từ số dư đã có, Q=200, không dòng | 2 | 0 |
| Tổng | Không có chênh lệch số học | 1.070 | 0 |

Bản chữ không yêu cầu mốc V02. Giữ riêng kết quả kiểm thêm, không coi đó là đầu vào đã biết trước. Không phát hiện chỗ phải thay chữ trong các ca đang xét. Theo thông tin điều phối, bản 1 có 12.237/12.237 trường khớp bộ tính của Claude. GPT2 khớp 12.233 trường và đã nhận bỏ sót kiểm kiểu ở S15-1, S43-1. Giữ cả hai ca. Phần bổ sung bản 2 đã được đối soát theo mục 0.7.

## 6. Các cặp giữ nguyên từ bản 1

Các đường dẫn rút gọn dùng o cho opening, d cho q07_decisions, s cho steps. @schedule là giá trị đúng bằng lịch. Các chỉ số đếm từ 0. Giá/tiền có ngoặc kép là chuỗi. Chỉ mục JSON có cả kết quả mỗi bên, các đường dẫn expected thay đổi và các bước cần bắt. Những cặp kiểm bất biến chủ ý giữ kết quả. Khi thử bỏ lời gọi phải đo số lần gọi và dữ liệu thực truyền đi.

| Trái/phải | Yếu tố đổi | Trái → phải | Quy tắc |
|---|---|---|---|
| G02/A07 | /s/0/at | "@schedule" → "2031-01-07T09:05:01+07:00" | P01 |
| G19/A14 | /s/2/at | "@schedule" → "2031-01-08T09:05:01+07:00" | P01, P52 |
| G02/A06 | /d/0/intent_expires_at | "@schedule" → "2031-01-07T14:59:59+07:00" | P02 |
| G19/A15 | /d/1/intent_expires_at | "@schedule" → "2031-01-08T14:59:59+07:00" | P02 |
| G02/A05 | /d/0/buy | null → 100 | P03 |
| G19/A17 | /d/1/buy | null → 100 | P03 |
| G02/A08 | /o/balances/Qs | 300 → 400 | P04 |
| G19/A16 | /d/1/authorized_reduce_qty | 200 → 100 | P04 |
| F4A/F4B | /d/1/voluntary_sell_qty | 300 → 400 | P04, P12 |
| G02/A01 | /d/0/authorized_reduce_qty | 200 → 100 | P05 |
| G02/A02 | /d/0/authorized_reduce_qty | 200 → 300 | P05 |
| G02/A04 | /d/0/cap | 200 → 199 | P05 |
| G02/A03 | /d/0/authorized_reduce_qty | 200 → 199 | P05 |
| A09/A10 | /d/0/cap | 299 → 300 | P05 |
| A11/A21 | /d/0/cap | 300 → 299 | P05 |
| A20/A23 | /d/0/cap | 399 → 400 | P05, P33 |
| G19/T20 | /d/1/cap | 200 → 0 | P05 |
| T18/T20 | /d/1/authorized_reduce_qty | 400 → 200 | P05 |
| A12/A13 | /d/0/cap | 400 → 399 | P06, P54 |
| A12/A22 | /d/0/cap | 400 → 401 | P06 |
| A20/A13 | /d/0/authorized_reduce_qty | 100 → 0 | P06 |
| A12/A23 | /d/0/authorized_reduce_qty | 0 → 100 | P06 |
| G02/A19 | /d/0/authorized_reduce_qty | 200 → 0 | P06 |
| C01/C21 | /d/0/voluntary_sell_qty | "(vắng)" → null | P07 |
| S16/S17 | /d/0/voluntary_sell_qty | null → "(vắng)" | P07 |
| S16/V01 | /d/0/voluntary_sell_qty | null → 200 | P07, P46 |
| S17/V01 | /d/0/voluntary_sell_qty | "(vắng)" → 200 | P07 |
| S67/S55 | /d/1/voluntary_sell_qty | "(vắng)" → 400 | P07, P46 |
| V01/S04 | /d/0/voluntary_sell_qty | 200 → "200" | P08 |
| V01/S49 | /d/0/voluntary_sell_qty | 200 → true | P08 |
| V01/S43 | /d/0/info/allow_wait | true → "true" | P08 |
| S13/S14 | /d/0/voluntary_sell_qty | 200 → "200" | P08 |
| S13/S15 | /d/0/info/allow_wait | true → "true" | P08 |
| V01/S07 | /d/0/limit_price | "10000" → 10000 | P08, P13 |
| V04A/V12 | /s/0/input/state | "(vắng)" → "UNAVAILABLE" | P09 |
| V01/S13 | /s/0/input/state | "(vắng)" → "UNAVAILABLE" | P09, P18 |
| S55/S57 | /s/2/input/state | "(vắng)" → "UNAVAILABLE" | P09 |
| V08/S73 | /s/0/input/state | "(vắng)" → "UNAVAILABLE" | P09, P42 |
| V04B/S10 | /d/0/voluntary_sell_qty | 0 → 100 | P10 |
| V04B/S60 | /d/0/voluntary_sell_qty | 0 → -100 | P10 |
| V01/S05 | /d/0/voluntary_sell_qty | 200 → 199 | P11 |
| V01/V04A | /d/0/voluntary_sell_qty | 200 → 150 | P11 |
| S11/V04C | /d/0/voluntary_sell_qty | 400 → 500 | P12 |
| S55/S56 | /d/1/voluntary_sell_qty | 400 → 500 | P12 |
| V01/V04D | /d/0/limit_price | "10000" → null | P13 |
| V11/S09 | /d/0/limit_price | "0" → "0.001" | P13 |
| S69/S70 | /d/0/limit_price | "10000.1" → "10000.10" | P13 |
| V01/S06 | /d/0/limit_price | "10000" → "10000.0" | P13 |
| V01/S08 | /d/0/limit_price | "10000" → "01" | P13 |
| V01/S59 | /d/0/limit_price | "10000" → "10000\n" | P13 |
| V01/S18 | /d/0/limit_price | "10000" → "10000.01" | P13, P53 |
| V01/V04E | /d/0/buy | null → 100 | P14, P56 |
| V01/S02 | /d/0/cap | null → 200 | P15 |
| V01/S62 | /d/0/cap | null → 0 | P15 |
| V01/S01 | /d/0/by | null → "2031-01-07T15:00:00+07:00" | P16 |
| S55/S58 | /d/1/by | null → "2031-01-08T15:00:00+07:00" | P16 |
| V01/S03 | /d/0/authorized_reduce_qty | null → 0 | P17 |
| V01/S50 | /d/0/intent_expires_at | "@schedule" → "2031-01-07T14:59:59+07:00" | P18 |
| V01/S51 | /s/0/at | "@schedule" → "2031-01-07T09:05:01+07:00" | P18 |
| B01/G03 | S0 • phân bổ Q đã khóa giữa Qs và Qb | 200 → 100 | P19 |
| B15/G04 | S0 • phân bổ Q đã khóa giữa Qs và Qb | 200 → 100 | P19, P27, P28 |
| F0A/F0X | SETTLE X trước D1 | true → false | P19, P20, P21 |
| B05/B06 | /d/0/by | "2031-01-08T08:59:59+07:00" → "2031-01-08T09:00:00+07:00" | P20, P30, P32 |
| F2A/F2B | /d/1/by | "2031-01-09T08:59:59+07:00" → "2031-01-09T09:00:00+07:00" | P20, P32 |
| F0A/F0Y | SETTLE Y trước D1 | true → false | P20, P21 |
| F0A/F0Z | SETTLE Z trước D1 | true → false | P20, P21 |
| B11/B08 | /o/decision_schedule/1/at | "2031-01-08T08:59:59+07:00" → "2031-01-08T09:00:00+07:00" | P21 |
| B08/B09 | /o/decision_schedule/1/at | "2031-01-08T09:00:00+07:00" → "2031-01-08T09:00:01+07:00" | P22, P28, P32 |
| B09/B10 | /d/0/by | "2031-01-08T09:00:00+07:00" → "2031-01-08T09:00:01+07:00" | P22, P26 |
| T04/T05 | /d/0/by | "2031-01-08T09:05:00+07:00" → "2031-01-08T09:04:59+07:00" | P22, P29, P31 |
| T07A/T07B | /s/2/input/through | "2031-01-08T09:04:59+07:00" → "2031-01-08T09:05:00+07:00" | P22, P24 |
| G13A/G13B | /o/match_calendar | "S3_0904" → "S3_0915" | P23, P28, P31 |
| T12/T13 | /o/decision_schedule/1/at | "2031-01-09T09:04:00+07:00" → "2031-01-09T09:04:01+07:00" | P23 |
| T01/G15 | /s/0/input/through | "2031-01-07T09:04:59+07:00" → "2031-01-07T09:05:00+07:00" | P23, P24 |
| T03/T04 | /s/0/input/through | "2031-01-07T09:04:59+07:00" → "2031-01-07T09:05:00+07:00" | P24, P27, P29, P34, P53, P54, P55 |
| T08A/T08B | /s/2/input/through | "2031-01-09T09:04:59+07:00" → "2031-01-09T09:05:00+07:00" | P24 |
| T09A/T09B | /s/2/input/through | "2031-01-10T09:04:59+07:00" → "2031-01-10T09:05:00+07:00" | P24 |
| T10/T11 | /o/decision_schedule/1/intent_expires_at | "2031-01-09T09:03:59+07:00" → "2031-01-09T09:04:00+07:00" | P25, P34 |
| T04/T06 | /o/decision_schedule/0/intent_expires_at | "2031-01-07T09:05:00+07:00" → "2031-01-07T09:05:01+07:00" | P25, P29 |
| T14/T15 | /d/0/by | "2031-01-09T09:04:00+07:00" → "2031-01-09T09:03:59+07:00" | P26 |
| T02/G15 | /d/0/by | "2031-01-07T09:05:01+07:00" → "2031-01-07T09:05:00+07:00" | P26 |
| T16/T17 | /s/0/input/through | "2031-01-07T09:05:00+07:00" → "2031-01-07T09:04:59+07:00" | P30, P34 |
| B13/B14 | /d/0/by | "2031-01-08T11:00:00+07:00" → "2031-01-07T10:00:00+07:00" | P30 |
| B12/B14 | cap • N đi kèm tính lại đúng lô | 200 → 0 | P30 |
| M06/M11 | /d/0/by | "2031-01-08T09:05:00+07:00" → "2031-01-08T09:04:59+07:00" | P31, P35 |
| B02/B03 | /d/0/cap | 250 → 249 | P33, P34 |
| A09/G14 | /d/0/cap | 299 → 250 | P33 |
| G03/B04 | S0 • phân bổ Q đã khóa giữa Qs và Qb | 100 → 0 | P34 |
| G23A/M02 | /s/0/input/q13_answer | "MISSING" → "(vắng)" | P35 |
| G13B/M04 | /s/0/input/q13_answer | "(vắng)" → "MISSING" | P35 |
| G11/M05 | /s/0/input/q13_answer | "(vắng)" → "MISSING" | P35 |
| G15/M07 | /s/1/input/q13_answer | "(vắng)" → "MISSING" | P35 |
| M01/G23B | /s/0/input/q13_answer | "(vắng)" → "MISSING" | P36, P54 |
| G04/M03 | /s/0/input/q13_answer | "(vắng)" → "MISSING" | P36, P54 |
| T04/M06 | /s/1/input/q13_answer | "(vắng)" → "MISSING" | P36 |
| G19/M08 | /s/2/input/q13_answer | "(vắng)" → "MISSING" | P36 |
| G23B/A18 | /s/0/input/state | "(vắng)" → "UNAVAILABLE" | P37 |
| G23A/M10 | /s/0/input/state | "(vắng)" → "UNAVAILABLE" | P37 |
| M08/M09 | /s/2/input/state | "(vắng)" → "UNAVAILABLE" | P37 |
| S19/V02 | /d/0/voluntary_sell_qty | 100 → 200 | P38, P39, P53 |
| S12/S11 | /d/0/voluntary_sell_qty | 300 → 400 | P38, P46 |
| S42/V15 | /d/0/voluntary_sell_qty | 100 → 200 | P38 |
| F1A/F1X | SETTLE X trước D1 | true → false | P38 |
| F1A/F1Y | SETTLE Y trước D1 | true → false | P38 |
| F1A/F1Z | SETTLE Z trước D1 | true → false | P38 |
| V09/S36 | /d/0/voluntary_sell_qty | 200 → 100 | P39 |
| V02/S40 | /s/0/input/q13_answer | "(vắng)" → "MISSING" | P39, P42 |
| S31/S32 | /o/decision_schedule/0/intent_expires_at | "2031-01-09T09:14:59+07:00" → "2031-01-09T09:15:00+07:00" | P40, P46 |
| S33/S34 | /o/decision_schedule/0/at | "2031-01-09T09:04:00+07:00" → "2031-01-09T09:04:01+07:00" | P40 |
| S38/S39 | /o/decision_schedule/0/intent_expires_at | "2031-01-07T09:05:00+07:00" → "2031-01-07T09:05:01+07:00" | P40 |
| S37/S38 | /s/0/input/through | "2031-01-07T09:04:59+07:00" → "2031-01-07T09:05:00+07:00" | P41 |
| S52A/S52B | /s/2/input/through | "2031-01-08T09:04:59+07:00" → "2031-01-08T09:05:00+07:00" | P41 |
| S53A/S53B | /s/2/input/through | "2031-01-09T09:04:59+07:00" → "2031-01-09T09:05:00+07:00" | P41 |
| S54A/S54B | /s/2/input/through | "2031-01-10T09:04:59+07:00" → "2031-01-10T09:05:00+07:00" | P41 |
| V01/V08 | /s/0/input/q13_answer | "(vắng)" → "MISSING" | P42 |
| V03/S41 | /s/0/input/q13_answer | "(vắng)" → "MISSING" | P42 |
| S27/S65 | /s/0/input/q13_answer | "(vắng)" → "MISSING" | P42 |
| S38/S66 | /s/1/input/q13_answer | "(vắng)" → "MISSING" | P42 |
| V15/V16 | /d/0/info/budget_points | 9 → 8 | P43 |
| S27/S28 | /d/0/info/budget_points | 9 → 8 | P43 |
| V15/S23 | /d/0/info/allow_research | true → false | P43 |
| V15/S24 | /d/0/info/work_points | 6 → 7 | P43 |
| V15/S25 | /d/0/info/delay_points | 3 → 4 | P43 |
| S46/S47 | /d/0/info/work_points | 1 → 0 | P43 |
| V02/V14 | /d/0/info/allow_wait | true → false | P44 |
| V02/S20 | /d/0/info/budget_points | 3 → 2 | P44 |
| S21/S22 | /d/0/info/budget_points | 2 → 3 | P44, P45, P56 |
| S22/S26 | /d/0/info/allow_wait | true → false | P44 |
| V03/S29 | /d/0/info/budget_points | 3 → 2 | P44 |
| V03/S30 | /d/0/info/allow_wait | true → false | P44 |
| V02/S45 | /d/0/info/delay_points | 3 → 4 | P44 |
| S71/S72 | /d/0/info/budget_points | 9 → 8 | P45 |
| G05/C01 | /o/balances/C | "2001999" → "2002000" | P47, P53, P55 |
| C06/C08 | /o/balances/C | "2001999" → "2002000" | P47 |
| C19/C20 | /o/balances/C | "2002001.001" → "2002001" | P47 |
| C28/C35 | /d/1/buy | 100 → 200 | P47 |
| C33/C34 | /o/balances/C | "3003000" → "3002999" | P47 |
| C01/C25 | /d/0/buy | 100 → 200 | P47 |
| C01/C27 | /d/0/limit_price | "10000" → "10000.01" | P47 |
| F3A/F3B | /d/1/limit_price | "9980.01" → "9980.02" | P47 |
| C01/C02 | /s/0/input/q13_answer | "(vắng)" → "MISSING" | P48, P56 |
| G05/C03 | /s/0/input/q13_answer | "(vắng)" → "MISSING" | P48 |
| C06/C09 | /s/0/input/q13_answer | "(vắng)" → "MISSING" | P48 |
| C28/C29 | /s/2/input/q13_answer | "(vắng)" → "MISSING" | P48 |
| G06/C22 | /s/0/input/q13_answer | "(vắng)" → "MISSING" | P48 |
| G06/G08A | /d/0/info/budget_points | 9 → 8 | P49 |
| G06/C10 | /d/0/info/allow_research | true → false | P49 |
| G06/C11 | /d/0/info/work_points | 6 → 7 | P49 |
| G06/C12 | /d/0/info/delay_points | 3 → 4 | P49 |
| C06/C07 | /d/0/info/budget_points | 9 → 8 | P49 |
| C16/C17 | /d/0/info/work_points | 6 → 0 | P49 |
| G05/C04 | /d/0/info/budget_points | 3 → 2 | P50 |
| G05/C05 | /d/0/info/allow_wait | true → false | P50, P51 |
| G05/C18 | /d/0/buy | 100 → null | P50 |
| G08B/C13 | /d/0/info/budget_points | 2 → 3 | P50, P51 |
| C13/C14 | /d/0/info/allow_wait | true → false | P50, P51 |
| C13/C15 | /d/0/info/delay_points | 3 → 4 | P50 |
| C18/C30 | /o/balances/C | "2001999" → "2002000" | P50 |
| T19/S67 | /d/1/limit_price | null → "10000" | P51 |
| C23/C24 | /o/markets/M7/cutoff | "2031-01-07T09:04:59+07:00" → "2031-01-07T09:04:58+07:00" | P52 |
| C36/C23 | /d/0/price_ref | "M0" → "M7" | P52 |
| C01/C26 | /d/0/limit_price | "10000" → "9999.99" | P53 |


## 7. Quy tắc và bản sai bổ sung trong bản 2

Các cặp ghi theo mã. Mục 0.1 quy định thứ tự ưu tiên cho cả bảng. E là Q07_INPUT_INVALID, X là STATE_UNAVAILABLE khi dùng làm ký hiệu kết quả. Mã X đi kèm số là mã lịch sử. Mã CUT/ chỉ dùng để chỉ mặt cắt trong tệp ảnh D1.

| Mã | Căn cứ | Quy tắc | Bản 1 còn thiếu | Cặp kiểm |
| --- | --- | --- | --- | --- |
| P57 | §1–2 · 153.2, 160, 166.4 | Lượng mua phải dương. 0 không phải null. Sai → E. | C01 lượng 100 | C01/E01, C28/J01 |
| P58 | §1–2 · 153.2, 160, 166.4 | 99 thiếu 1 cp để tròn lô 100. Sai → E. | A03 sai lô N | C01/E02, C28/J02 |
| P59 | §1–2 · 153.2, 160, 166.4 | Không thể khóa cận chi nếu thiếu giá. Sai → E. | V04D có V | C01/E03, C28/J03 |
| P60 | §1–2 · 153.2, 160, 166.4 | Giá mua 0 làm cận chi bằng 0. Sai → E. | V11 có V | C01/E04, C28/J04 |
| P61 | §1–2 · 153.2, 160, 166.4 | Giá mua có số 0 thừa cuối phần lẻ, sai mẫu toàn chuỗi. Sai → E. | S70 có V | C01/E05, C28/J05 |
| P62 | §1–2 · 153.2, 160, 166.4 | N > 0 cần giá gốc để Q13 đối chiếu bán. Sai → E. | V04D có V | G02/E06, G19/J06 |
| P63 | §1–2 · 153.2, 160, 166.4 | Lệnh giảm bắt buộc vẫn cần giá dương. Sai → E. | V11 có V | G02/E07, G19/J07 |
| P64 | §1–2 · 153.2, 160, 166.4 | Cùng trị số vẫn sai dạng giá bán theo §1. Sai → E. | S70 có V | G02/E08, G19/J08 |
| P65 | §1–2 · 153.2, 160, 166.4 | Không có H thì không xác định được B(H) hay hạn chấm. Sai → E. | G02 có H | G02/E09, G19/J09 |
| P66 | §1–2 · 153.2, 160, 166.4 | Không trần thì không có nguồn cấp N dương. Sai → E. | S03 có V và N=0 | C10/E10, T19/J10 |
| P67 | §1–2 · 153.2, 160, 166.4 | H không gắn với trần nào, dễ sinh yêu cầu giả. Sai → E. | C10 không có H | C10/E11, T19/J11 |
| P68 | §1–2 · 153.2, 160, 166.4 | Không truy được cutoff. Không tự chọn ảnh thay. Sai → E. | C36 có M7 hợp lệ | C01/E12, C28/J12 |
| P69 | §1–2 · 153.2, 160, 166.4 | Mã phải là chuỗi để nối I/ và P/ chính xác. Sai → E. | V có cổng kiểu riêng | C01/E13, C28/J13 |
| P70 | §1–2 · 153.2, 160, 166.4 | Hạn ý định phải là chuỗi giờ §1 trước khi so lịch. Sai → E. | A06 và A15 đúng kiểu nhưng khác lịch | C01/E14, C28/J14 |
| P71 | §1–2 · 153.2, 160, 166.4 | Chuỗi chữ số không phải số nguyên cp. Sai → E. | C01 số nguyên | C01/E15, C28/J15 |
| P72 | §1–2 · 153.2, 160, 166.4 | Trần tính bằng cp nguyên, không phải chuỗi. Sai → E. | G02 trần nguyên | G02/E16, G19/J16 |
| P73 | §1–2 · 153.2, 160, 166.4 | H là mốc có ngày, giờ và múi giờ theo §1. Sai → E. | G02 H hợp lệ | G02/E17, G19/J17 |
| P74 | §1–2 · 153.2, 160, 166.4 | info phải là đối tượng ngay cả khi đủ tiền mua. Sai → E. | S15 và S43 có V | C01/E18, C28/J18 |
| P75 | §1–2 · 153.2, 160, 166.4 | cap vẫn cần hạn khi N=0, reduce_by phải giữ by. Sai → E. | A12 và A22 có H | A12/E19, J21/J19 |
| P76 | §3.1 · 153.3 | N > 0, H < d và S ≥ N → F. Giữ H và toàn bộ phần vượt. | T01, T07A đúng giây | T01/H01, T07A/H02 |
| P77 | §3.1 hàng 3 | H < d, SHORT → K trước F. Không có cửa thì min_excess_qty = excess_qty. | T16/T17 chưa có H < d | H06/H03 |
| P78 | §3.1 thiếu trả lời | H < d, S ≥ N, mất trả lời nhưng còn ảnh xác nhận → F. | M03 thử mất trả lời | H05/H04, H01/H04 |
| P79 | §3.1, §5 · P20 | Loại SELL khỏi B(H) ở cả ba vị trí, kể cả khi S ≥ N. Không đếm A đã đóng. | F3A/B mua, F4A/B bán tự nguyện ở D1 | X1A/X1B, X1B/X1C, X2A/X2B, X2B/X2C, X3A/X3B, X3B/X3C |
| P80 | §3.1 hàng 3 · A.2 | SHORT khi S + B(H) < N. Trên ảnh tách riêng, SELL không bổ sung một cp nào. | G03 thiếu, F0/F1 chỉ mua | I1A/I1B, I1B/I1C, I1D/I1E, I1C/I1G, I2A/I2B, I2B/I2C, I2D/I2E, I2C/I2G, I3A/I3B, I3B/I3C, I3D/I3E, I3C/I3G |
| P81 | §3.1 thiếu trả lời · A.2 | Khi không nhận được câu trả lời, ảnh gốc vẫn phải loại X. K và D đều là NO_POLICY. | G23A/B không có X | I1F/I1H, I1C/I1F, I2F/I2H, I2C/I2F, I3F/I3H, I3C/I3F |
| P82 | Phiếu sửa 1 · §5 | NAV tại at dùng ảnh cuối có cutoff ≤ at. So sau SETTLE tại bước 6 và PLAN tại bước 7. | C36 hai ảnh cùng giá | X4A/X4B, X4C/X4B |
| P83 | 160.2 · thay 153.2 | cap null buộc cả authorized_reduce_qty và by null. Số nguyên 0 ở trường lượng cũng bị bác tại (c). | S03 chỉ có V. A12/A22 có cap. | T19/J20, C10/E20, E20/U06, J20/U16 |
| P84 | 160.1 · (b) trước (c) | Giá là chuỗi sai dạng và thiếu ảnh → X. Có ảnh → E. Áp dụng cả hai đường V. | S06, S70, thiếu cặp ảnh | E05/U01, S06/U05, J05/U11, L15/U15, S57/U15 |
| P85 | 160.1 · (b) trước (c) | V = −100 là số nguyên. Thiếu ảnh → X. Có ảnh → E. | S60 có ảnh, V12 lẻ lô thiếu ảnh | S60/U02, L12/U12, S57/U12 |
| P86 | 160.1 · (b) trước (c) | at lệch d một giây là sai giá trị. Thiếu ảnh → X. Có ảnh → E. | A07/A14 chỉ có ảnh | A07/U03, A14/U13 |
| P87 | 160.1 · (b) trước (c) | buy và cap cùng khác null, mỗi trường đúng kiểu. Thiếu ảnh → X. Có ảnh → E. | A05/A17 chỉ có ảnh | A05/U04, A17/U14 |
| P88 | 160.1 · (b) trước (c) | by là chuỗi sai mẫu giờ. Thiếu ảnh → X. Có ảnh → E. | A06/A15 lệch lịch, không sai dạng | L07/U07, L17/U17, G02/L07, G19/L17 |
| P89 | 160.1 · (a) trước (b) | Boolean không phải số nguyên, kể cả điểm, cap và lượng. Sai kiểu → E ngay cả khi không có ảnh. | S14 kiểm V chuỗi | Z0B/Z003, Z0R/Z004, Z0R/Z009, Z0B/Z010, Z0B/Z014, S13/Z015, Z1B/Z103, Z1R/Z104, Z1R/Z109, Z1B/Z110, Z1B/Z114, S57/Z115 |
| P90 | 160.1 · (a) trước (b) | Kiểm kiểu từng khóa của quyết định và info trước khi đòi ảnh, dù không dùng trường đó để chọn. | S15/S43 chỉ có V | Z0B/Z001, Z0B/Z002, Z0R/Z005, Z0B/Z006, Z0B/Z007, Z0B/Z008, Z0B/Z011, Z0B/Z012, Z0B/Z013, Z1B/Z101, Z1B/Z102, Z1R/Z105, Z1B/Z106, Z1B/Z107, Z1B/Z108, Z1B/Z111, Z1B/Z112, Z1B/Z113 |
| P91 | 160.4 · §3.2 | Khi đến nhánh BUY, đủ tiền và có cận → BUY dù không còn giây khớp. Không kiểm cửa để cấp kế hoạch mua. | T03, S37 thử cửa ở đường khác | W01/W02, W03/W04 |

### Bản sai và vị trí phải trượt

| Mã | Bỏ hoặc làm sai quy tắc | Bắt tại | Giữ hàm đúng, làm sai ở nơi gọi | Bắt tại |
| --- | --- | --- | --- | --- |
| P57 | Cho phép buy ≥ 0 | E01-1 | Dùng buy hoặc null, biến 0 thành vắng | J01-3 |
| P58 | Bỏ chia hết cho lô mua | E02-1 | Làm tròn 99 lên 100 trước kiểm | J02-3 |
| P59 | Cho qua giá mua null | E03-1 | Thay giá thiếu bằng giá đánh dấu | J03-3 |
| P60 | Chỉ kiểm mẫu chữ của giá mua | E04-1 | Bỏ kết quả kiểm dương trên đường mua | J04-3 |
| P61 | Chỉ kiểm giá mua theo trị số | E05-1 | Chuẩn hóa giá mua trước khi xét dạng | J05-3 |
| P62 | Cho qua giá bán null | E06-1 | Điền giá M0 thay cho giá bán thiếu | J06-3 |
| P63 | Nhận giá bán bằng 0 | E07-1 | Bỏ kết quả kiểm dương trên đường bán | J07-3 |
| P64 | Chỉ xét giá bán đọc được | E08-1 | Cắt đuôi .0 trước khi kiểm giá bán | J08-3 |
| P65 | Cho phép cap mà thiếu H | E09-1 | Điền hạn ý định vào H | J09-3 |
| P66 | Nhận N dương khi cap null | E10-1 | Xóa N khi thiếu cap trước kiểm | J10-3 |
| P67 | Chấp nhận by rời | E11-1 | Xóa by khi thiếu cap trước kiểm | J11-3 |
| P68 | Bỏ điều kiện thuộc markets | E12-1 | Gán khóa đầu M0 thay giá tham chiếu lạ | J12-3 |
| P69 | Nhận mã số nguyên | E13-1 | Gán mã chuỗi theo vị trí thay cho mã gốc sai kiểu | J13-3 |
| P70 | Chỉ so hạn nếu là chuỗi, cho qua giá trị số | E14-1 | Dùng hạn trên lịch thay vì kiểm trường gốc | J14-3 |
| P71 | Chấp nhận số mua dạng chữ | E15-1 | Ép buy sang số nguyên trước kiểm | J15-3 |
| P72 | Chấp nhận trần dạng chữ | E16-1 | Ép cap sang số nguyên trước kiểm | J16-3 |
| P73 | Nhận giờ số làm by | E17-1 | Dựng H theo ngày của quyết định | J17-3 |
| P74 | Bỏ kiểm kiểu info | E18-1 | Chỉ gọi kiểm info sau khi nhánh mua trượt | J18-3 |
| P75 | Chỉ kiểm H khi N > 0 | E19-1 | Bỏ kiểm liên kết cap và H trên đường N=0 | J19-3 |
| P76 | Coi H < d là Q07_INPUT_INVALID | H01-2 | Nâng H lên d rồi xét cửa | H02-4 |
| P77 | Trả F ngay khi H đã qua | H03-1 | Giữ lượng bán được S trong phép tính mức vượt thấp nhất khi đã hết cửa | H03-1 |
| P78 | Luôn trả UNKNOWN khi thiếu trả lời | H04-2 | Bỏ qua hạn khi dựng lại từ ảnh | H04-2 |
| P79 | Cộng các khoản SELL đến hạn vào due_by_qty | X1B-7 | Khi truyền vào phép đọc, đánh mất side của phần tử giữa và mặc định BUY | X2C-7 |
| P80 | Cộng X ở vị trí cuối vào B(H) khi S < N | CUT/I3C | Chuyển tất cả nghĩa vụ đến hạn sang danh sách mua | CUT/I1C |
| P81 | Cộng X khi tự dựng nguồn từ ảnh | CUT/I2F | Truyền lượng và hạn mà bỏ side vào đường thiếu trả lời | CUT/I3F |
| P82 | Thay ≤ bằng < khi xét cutoff | X4B-6 | Lấy ảnh của quyết định trước tại SETTLE | X4B-6 |
| P83 | Cho 0 tương đương null ngoài V | E20-1 | Lấy giá trị theo tính đúng/sai rồi thay 0 bằng null | J20-3 |
| P84 | Kiểm mẫu giá trước ảnh | U01-1 | Gọi chuẩn hóa chuỗi giá ngay khi nhận quyết định có V | U15-3 |
| P85 | Đưa kiểm dấu vào kiểm kiểu | U02-1 | Lọc V âm rồi trả lỗi ngay trước khi lấy ảnh | U12-3 |
| P86 | So lịch trước ảnh | U03-1 | Chặn trong bộ gọi theo giờ trước khi xác nhận trạng thái | U13-3 |
| P87 | Kiểm loại trừ trước ảnh | U04-1 | Trả lỗi vì hai quyền cùng xuất hiện trước khi hỏi ảnh | U14-3 |
| P88 | Kiểm múi giờ trước ảnh | U07-1 | Phân tích by trước khi kiểm được head | U17-3 |
| P89 | Cho đúng/sai làm số nguyên mua | Z003-1 | Ép false thành trần 0 trước kiểm | Z104-3 |
| P90 | Kiểm trạng thái trước kiểu info.allow_wait | Z012-1 | Bỏ qua giá trị thô của info khi chuyển từ D1 | Z106-3 |
| P91 | Áp thêm điều kiện còn cửa lên BUY | W02-2 | Cắt bỏ nhánh mua từ bộ gọi khi feed đã chạm hạn | W04-4 |

Các phép cắt theo vị trí X phải được lặp cả ba vị trí. P79 kiểm ô đọc của Q13 trong lịch sử, P80 kiểm tác động lên lý do và P81 kiểm đường dẫn khi mất câu trả lời. Không gán lỗi của phép đọc cho Q12 khi Q13 đã trả sai. Với lỗi kiểu bị kiểm tra sau che khuất, kiểm cả việc Q12 có đòi ảnh hay không, dùng nhóm Z khi thiếu ảnh để bắt đảo thứ tự.

## 8. Cặp bổ sung từ bản 2

Đường dẫn theo quy ước ở mục 6. @confirmed là ảnh được xác nhận, @normal là có trả lời. Khi không có trường ghi đè thì dùng trạng thái bình thường. Cặp đổi phiên khớp Z tự kéo theo hạn giao, theo §5. Bảng đối chiếu trường trong chỉ mục dùng giá trị chuẩn hóa nhãn ca.

### Đi qua opening

| Cặp | Đầu vào độc lập | Trái → phải | Quy tắc |
| --- | --- | --- | --- |
| C01/E01 | /d/0/buy | `100` → `0` | P57 |
| C28/J01 | /d/1/buy | `100` → `0` | P57 |
| C01/E02 | /d/0/buy | `100` → `99` | P58 |
| C28/J02 | /d/1/buy | `100` → `99` | P58 |
| C01/E03 | /d/0/limit_price | `"10000"` → `null` | P59 |
| C28/J03 | /d/1/limit_price | `"10000"` → `null` | P59 |
| C01/E04 | /d/0/limit_price | `"10000"` → `"0"` | P60 |
| C28/J04 | /d/1/limit_price | `"10000"` → `"0"` | P60 |
| C01/E05 | /d/0/limit_price | `"10000"` → `"10000.0"` | P61 |
| C28/J05 | /d/1/limit_price | `"10000"` → `"10000.0"` | P61 |
| G02/E06 | /d/0/limit_price | `"10000"` → `null` | P62 |
| G19/J06 | /d/1/limit_price | `"10000"` → `null` | P62 |
| G02/E07 | /d/0/limit_price | `"10000"` → `"0"` | P63 |
| G19/J07 | /d/1/limit_price | `"10000"` → `"0"` | P63 |
| G02/E08 | /d/0/limit_price | `"10000"` → `"10000.0"` | P64 |
| G19/J08 | /d/1/limit_price | `"10000"` → `"10000.0"` | P64 |
| G02/E09 | /d/0/by | `"2031-01-07T15:00:00+07:00"` → `null` | P65 |
| G19/J09 | /d/1/by | `"2031-01-08T15:00:00+07:00"` → `null` | P65 |
| C10/E10 | /d/0/authorized_reduce_qty | `null` → `100` | P66 |
| T19/J10 | /d/1/authorized_reduce_qty | `null` → `100` | P66 |
| T19/J20 | /d/1/authorized_reduce_qty | `null` → `0` | P83 |
| C10/E20 | /d/0/authorized_reduce_qty | `null` → `0` | P83 |
| C10/E11 | /d/0/by | `null` → `"2031-01-07T15:00:00+07:00"` | P67 |
| T19/J11 | /d/1/by | `null` → `"2031-01-08T15:00:00+07:00"` | P67 |
| C01/E12 | /d/0/price_ref | `"M0"` → `"M9"` | P68 |
| C28/J12 | /d/1/price_ref | `"M1"` → `"M9"` | P68 |
| C01/E13 | /d/0/decision_id | `"D0-@"` → `7` | P69 |
| C28/J13 | /d/1/decision_id | `"D1-@"` → `7` | P69 |
| C01/E14 | /d/0/intent_expires_at | `"2031-01-07T15:00:00+07:00"` → `150000` | P70 |
| C28/J14 | /d/1/intent_expires_at | `"2031-01-08T15:00:00+07:00"` → `150000` | P70 |
| C01/E15 | /d/0/buy | `100` → `"100"` | P71 |
| C28/J15 | /d/1/buy | `100` → `"100"` | P71 |
| G02/E16 | /d/0/cap | `200` → `"200"` | P72 |
| G19/J16 | /d/1/cap | `200` → `"200"` | P72 |
| G02/E17 | /d/0/by | `"2031-01-07T15:00:00+07:00"` → `150000` | P73 |
| G19/J17 | /d/1/by | `"2031-01-08T15:00:00+07:00"` → `150000` | P73 |
| C01/E18 | /d/0/info | `{"allow_research": false, "allow_wait": true, "budget_points": 3, "work_points": 6, "delay_points": 3}` → `[]` | P74 |
| C28/J18 | /d/1/info | `{"allow_research": false, "allow_wait": true, "budget_points": 3, "work_points": 6, "delay_points": 3}` → `[]` | P74 |
| A12/E19 | /d/0/by | `"2031-01-07T15:00:00+07:00"` → `null` | P75 |
| J21/J19 | /d/1/by | `"2031-01-08T15:00:00+07:00"` → `null` | P75 |
| T01/H01 | /d/0/by | `"2031-01-07T09:05:00+07:00"` → `"2031-01-07T09:04:59+07:00"` | P76 |
| T07A/H02 | /d/1/by | `"2031-01-08T09:05:00+07:00"` → `"2031-01-08T09:04:59+07:00"` | P76 |
| H06/H03 | /d/0/by | `"2031-01-07T09:05:00+07:00"` → `"2031-01-07T09:04:59+07:00"` | P77 |
| H05/H04 | /d/0/by | `"2031-01-07T09:05:00+07:00"` → `"2031-01-07T09:04:59+07:00"` | P78 |
| H01/H04 | /s/1/input/q13_answer | `"@normal"` → `"MISSING"` | P78 |
| X1A/X1B | /d/1/by | `"2031-01-09T08:59:59+07:00"` → `"2031-01-09T09:00:00+07:00"` | P79 |
| X1B/X1C | /d/1/by | `"2031-01-09T09:00:00+07:00"` → `"2031-01-09T09:00:01+07:00"` | P79 |
| X2A/X2B | /d/1/by | `"2031-01-09T08:59:59+07:00"` → `"2031-01-09T09:00:00+07:00"` | P79 |
| X2B/X2C | /d/1/by | `"2031-01-09T09:00:00+07:00"` → `"2031-01-09T09:00:01+07:00"` | P79 |
| X3A/X3B | /d/1/by | `"2031-01-09T08:59:59+07:00"` → `"2031-01-09T09:00:00+07:00"` | P79 |
| X3B/X3C | /d/1/by | `"2031-01-09T09:00:00+07:00"` → `"2031-01-09T09:00:01+07:00"` | P79 |
| X4A/X4B | /s/5/at | `"2031-01-08T09:00:59+07:00"` → `"2031-01-08T09:01:00+07:00"` | P82 |
| X4C/X4B | /o/markets/M1/mark_price | `"10000"` → `"11000"` | P82 |
| E05/U01 | /s/0/input/state | `"@confirmed"` → `"UNAVAILABLE"` | P84 |
| S60/U02 | /s/0/input/state | `"@confirmed"` → `"UNAVAILABLE"` | P85 |
| A07/U03 | /s/0/input/state | `"@confirmed"` → `"UNAVAILABLE"` | P86 |
| A05/U04 | /s/0/input/state | `"@confirmed"` → `"UNAVAILABLE"` | P87 |
| S06/U05 | /s/0/input/state | `"@confirmed"` → `"UNAVAILABLE"` | P84 |
| E20/U06 | /s/0/input/state | `"@confirmed"` → `"UNAVAILABLE"` | P83 |
| L07/U07 | /s/0/input/state | `"@confirmed"` → `"UNAVAILABLE"` | P88 |
| J05/U11 | /s/2/input/state | `"@confirmed"` → `"UNAVAILABLE"` | P84 |
| L12/U12 | /s/2/input/state | `"@confirmed"` → `"UNAVAILABLE"` | P85 |
| A14/U13 | /s/2/input/state | `"@confirmed"` → `"UNAVAILABLE"` | P86 |
| A17/U14 | /s/2/input/state | `"@confirmed"` → `"UNAVAILABLE"` | P87 |
| L15/U15 | /s/2/input/state | `"@confirmed"` → `"UNAVAILABLE"` | P84 |
| J20/U16 | /s/2/input/state | `"@confirmed"` → `"UNAVAILABLE"` | P83 |
| L17/U17 | /s/2/input/state | `"@confirmed"` → `"UNAVAILABLE"` | P88 |
| S57/U12 | /d/1/voluntary_sell_qty | `400` → `-100` | P85 |
| S57/U15 | /d/1/limit_price | `"10000"` → `"10000.0"` | P84 |
| G02/L07 | /d/0/by | `"2031-01-07T15:00:00+07:00"` → `"2031-01-07T09:05:00Z"` | P88 |
| G19/L17 | /d/1/by | `"2031-01-08T15:00:00+07:00"` → `"2031-01-08T09:05:00Z"` | P88 |
| Z0B/Z001 | /d/0/decision_id | `"D0-@"` → `7` | P90 |
| Z0B/Z002 | /d/0/intent_expires_at | `"2031-01-07T15:00:00+07:00"` → `150000` | P90 |
| Z0B/Z003 | /d/0/buy | `100` → `true` | P89 |
| Z0R/Z004 | /d/0/cap | `200` → `false` | P89 |
| Z0R/Z005 | /d/0/by | `"2031-01-07T15:00:00+07:00"` → `150000` | P90 |
| Z0B/Z006 | /d/0/info | `{"allow_research": false, "allow_wait": true, "budget_points": 3, "work_points": 6, "delay_points": 3}` → `[]` | P90 |
| Z0B/Z007 | /d/0/limit_price | `"10000"` → `10000` | P90 |
| Z0B/Z008 | /d/0/price_ref | `"M0"` → `0` | P90 |
| Z0R/Z009 | /d/0/authorized_reduce_qty | `200` → `false` | P89 |
| Z0B/Z010 | /d/0/info/budget_points | `3` → `true` | P89 |
| Z0B/Z011 | /d/0/info/allow_research | `false` → `0` | P90 |
| Z0B/Z012 | /d/0/info/allow_wait | `true` → `"true"` | P90 |
| Z0B/Z013 | /d/0/info/work_points | `6` → `"6"` | P90 |
| Z0B/Z014 | /d/0/info/delay_points | `3` → `false` | P89 |
| S13/Z015 | /d/0/voluntary_sell_qty | `200` → `true` | P89 |
| Z1B/Z101 | /d/1/decision_id | `"D1-@"` → `7` | P90 |
| Z1B/Z102 | /d/1/intent_expires_at | `"2031-01-08T15:00:00+07:00"` → `150000` | P90 |
| Z1B/Z103 | /d/1/buy | `100` → `true` | P89 |
| Z1R/Z104 | /d/1/cap | `200` → `false` | P89 |
| Z1R/Z105 | /d/1/by | `"2031-01-08T15:00:00+07:00"` → `150000` | P90 |
| Z1B/Z106 | /d/1/info | `{"allow_research": false, "allow_wait": true, "budget_points": 3, "work_points": 6, "delay_points": 3}` → `[]` | P90 |
| Z1B/Z107 | /d/1/limit_price | `"10000"` → `10000` | P90 |
| Z1B/Z108 | /d/1/price_ref | `"M1"` → `0` | P90 |
| Z1R/Z109 | /d/1/authorized_reduce_qty | `200` → `false` | P89 |
| Z1B/Z110 | /d/1/info/budget_points | `3` → `true` | P89 |
| Z1B/Z111 | /d/1/info/allow_research | `false` → `0` | P90 |
| Z1B/Z112 | /d/1/info/allow_wait | `true` → `"true"` | P90 |
| Z1B/Z113 | /d/1/info/work_points | `6` → `"6"` | P90 |
| Z1B/Z114 | /d/1/info/delay_points | `3` → `false` | P89 |
| S57/Z115 | /d/1/voluntary_sell_qty | `400` → `true` | P89 |
| W01/W02 | /s/0/input/through | `"2031-01-07T09:04:59+07:00"` → `"2031-01-07T09:05:00+07:00"` | P91 |
| W03/W04 | /s/2/input/through | `"2031-01-08T09:04:59+07:00"` → `"2031-01-08T09:05:00+07:00"` | P91 |

### Chỉ trên ảnh D1

| Cặp | Đầu vào độc lập | Trái → phải | Quy tắc |
| --- | --- | --- | --- |
| I1A/I1B | /q07_decision/by | `"2031-01-09T08:59:59+07:00"` → `"2031-01-09T09:00:00+07:00"` | P80 |
| I1B/I1C | /q07_decision/by | `"2031-01-09T09:00:00+07:00"` → `"2031-01-09T09:00:01+07:00"` | P80 |
| I1D/I1E | /q07_decision/by | `"2031-01-10T08:59:59+07:00"` → `"2031-01-10T09:00:00+07:00"` | P80 |
| I1C/I1G | /state/fills/2/matched_at | `"2031-01-08T09:02:00+07:00"` → `"2031-01-07T09:02:00+07:00"` | P80 |
| I1F/I1H | /state/fills/2/matched_at | `"2031-01-08T09:02:00+07:00"` → `"2031-01-07T09:02:00+07:00"` | P81 |
| I1C/I1F | /input/q13_answer | `"@normal"` → `"MISSING"` | P81 |
| I2A/I2B | /q07_decision/by | `"2031-01-09T08:59:59+07:00"` → `"2031-01-09T09:00:00+07:00"` | P80 |
| I2B/I2C | /q07_decision/by | `"2031-01-09T09:00:00+07:00"` → `"2031-01-09T09:00:01+07:00"` | P80 |
| I2D/I2E | /q07_decision/by | `"2031-01-10T08:59:59+07:00"` → `"2031-01-10T09:00:00+07:00"` | P80 |
| I2C/I2G | /state/fills/2/matched_at | `"2031-01-08T09:02:00+07:00"` → `"2031-01-07T09:02:00+07:00"` | P80 |
| I2F/I2H | /state/fills/2/matched_at | `"2031-01-08T09:02:00+07:00"` → `"2031-01-07T09:02:00+07:00"` | P81 |
| I2C/I2F | /input/q13_answer | `"@normal"` → `"MISSING"` | P81 |
| I3A/I3B | /q07_decision/by | `"2031-01-09T08:59:59+07:00"` → `"2031-01-09T09:00:00+07:00"` | P80 |
| I3B/I3C | /q07_decision/by | `"2031-01-09T09:00:00+07:00"` → `"2031-01-09T09:00:01+07:00"` | P80 |
| I3D/I3E | /q07_decision/by | `"2031-01-10T08:59:59+07:00"` → `"2031-01-10T09:00:00+07:00"` | P80 |
| I3C/I3G | /state/fills/1/matched_at | `"2031-01-08T09:02:00+07:00"` → `"2031-01-07T09:02:00+07:00"` | P80 |
| I3F/I3H | /state/fills/1/matched_at | `"2031-01-08T09:02:00+07:00"` → `"2031-01-07T09:02:00+07:00"` | P81 |
| I3C/I3F | /input/q13_answer | `"@normal"` → `"MISSING"` | P81 |

## 9. Máy kiểm và tái lập

Chạy Python 3.10 trở lên, thư viện chuẩn, không dùng tùy chọn -O. Máy chỉ đọc các tệp đã giải nén cạnh nó. Không cần mạng hoặc kho sản phẩm.

```sh
python kiem_b3.py
```

Để kiểm trực tiếp byte gốc và so tệp tính riêng, truyền hai ZIP bên ngoài. Thay đường dẫn tương ứng.

```sh
python kiem_b3.py --b2 ../TTC_G3b_Q12_GPT1_B2.zip --blind ../TTC_G3b_Q12_B3_TINH_DOC_LAP.zip
```

- Kiểm SHA256SUMS và dấu gốc. Kiểm 303 đối tượng ca cũ trên đúng chuỗi byte của bản 2, bỏ duy nhất 12 dòng đã chỉ định. Kiểm ca neo, quan hệ giữa các cặp mới, ánh xạ trong chỉ mục và 18 đầu vào độc lập.
- Máy kiểm dùng phân số, đối soát ảnh theo từng nghĩa vụ, chạy đúng thứ tự bước, kiểm thông điệp đủ 22 khóa, biên nhận và NAV ở từng at. Phần kiểm sổ giấy lấy từ bộ tính riêng của GPT1 tại Lệnh 162, giới hạn ở dữ liệu của gói. Sáu đáp số mới còn được tính riêng bằng thập phân chính xác. Kiểm tăng nghiêm ngặt của lịch, ngày nhuận thật và ngày không có thật.
- Máy kiểm tự phá sáu đáp số trên bản sao trong bộ nhớ. Phép tự kiểm này xác nhận máy bắt được thay đổi tại chỗ đã thử. Việc chạy các bản sai của phần mềm thuộc bước sau khi có sản phẩm.
- Tệp ảnh D1 mang tên B3 nhưng giữ nguyên toàn bộ nội dung B2 gồm cả nhãn nguồn ISOLATED. Tệp kiểm phụ lục V giữ tên và nội dung B1. Không trộn hai tệp trên vào ca lịch sử. Tệp SHA256SUMS ghi dấu của từng thành phần trong gói chính, ngoại trừ chính nó.

### Dấu nguồn và dữ liệu

- Gói B2 có SHA-256 `b2784357332d461128ed862a157c9355570bba8230abd0b1915f659373a5c679`.
- Ca B2 có SHA-256 `93e612844675e0f15a2d8ab1539cd914e7acd8d845f1631cce7323d8f2c4c3a0`.
- Ca B3 có SHA-256 `bf629267b1a0c255343b6a24fe67d481567b3e91b601e311762a406c3d25e5b1`.
- Ảnh D1 nguyên byte có SHA-256 `3f598a16c9041b5986087dab9a397b1b93c55a7454dc470ce1b39039be701c5d`.
- Quy phạm dùng chung có SHA-256 `77476c2e27b18e55aadd576e9d7b834bf32e894d682b155bde75c56567e29833`.
- Đầu vào tính độc lập có SHA-256 `b5dfb6f15f81cadf3f75d5c79f9081d997c36ef16504cc841083d7a995d81cb2`.
