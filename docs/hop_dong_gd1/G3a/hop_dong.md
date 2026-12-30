# Hợp đồng G3a · Q13 · Bản 3/3 · Lệnh 165

**NO_BUILD.** Bản nộp cuối theo ADR-0069, chờ hoàn tất điều kiện khóa. Phạm vi là tài sản giả lập. Thông điệp đi thẳng tới Q13 có thể không do Q12 lập. Phải tách quy tắc lập đúng kế hoạch khỏi quy tắc tiếp nhận thông điệp.

Văn bản này ghép các điều khoản kỹ thuật của [giao diện gốc](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/issues/148#issuecomment-8179998568) §§1–6, biên nhận #148/8182941913, [phụ lục V](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/issues/148#issuecomment-8219438886), Phiếu sửa 1 và các phân xử của điều phối. Ở §5 câu giá đánh dấu đã được thay bằng Phiếu sửa 1. Trong §6, C8 xác định chính xác các số còn thiếu. C1–C10 dưới đây là câu quy phạm, áp dụng tại đúng bước nêu trong từng điều. Không đổi thứ tự các bước ở §4.

## I. Phân xử áp dụng cho bản 3

### C1 · Nội dung JSON và tập khớp

Ở S07 so cấu trúc JSON của nội dung. Kiểu và giá trị phải trùng, tên khóa trong đối tượng phải trùng, thứ tự viết các khóa không có nghĩa. Thứ tự phần tử của mọi mảng có nghĩa, kể cả mảng `fills`. Không tính `at` vào nội dung. Chỉ khi đối chiếu `fills` của FEED_COMPLETE với sổ (S57–64) mới so theo tập `fill_id`, khớp đủ sáu trường ứng với từng mã. Không chuẩn hóa mảng thành tập trước S07.

Cùng mã chứng nhận đã ghi, cùng `through`, chỉ đảo vị trí hai khớp khác mã là khác nội dung. Thực hiện §4 bước 3. Nếu không có căn cứ dừng nhánh thì trả REFUSED / EVENT_ID_CONFLICT. Kết quả HALTED vẫn được ưu tiên theo bước 3.

### C2 · Cửa kiểu của thông điệp

Kiểm từng trường của đúng 22 khóa §3.3. Ngoài kiểm kiểu và miền giá trị của từng trường, chỉ kiểm đúng ba quan hệ sau.

1. Nếu `action=NO_ORDER` thì `qty=0` và `limit_price=null`.
2. Nếu `action` là BUY hoặc REDUCE thì `qty` dương, tròn lô và `limit_price` là chuỗi giá dương.
3. `warning=REDUCTION_OUTSTANDING` khi và chỉ khi `required_qty` của **chính thông điệp** lớn hơn 0. Khi `required_qty=0`, `warning` phải null. Không thay bằng lượng của Q07 để xét điều kiện này.

Không kiểm chéo `action` với `outcome`. Mỗi nhãn vẫn phải thuộc tập của nó. `required_qty`, `excess_qty`, `min_excess_qty` nhận số nguyên không âm, không đòi tròn lô. Riêng `min_excess_qty` được null. Sai tại cửa kiểu thì REFUSED / TYPE_INVALID. Qua cửa này vẫn phải đi hết các bước áp dụng còn lại. Quy tắc tạo thông điệp của Q12 giữ nguyên.

### C3 · Ba trường giờ trong thông điệp

Cả ba khóa đều bắt buộc. `cutoff` và `expires_at` phải khác null. Chỉ `reduce_by` được null. Giá trị khác null phải hợp lệ theo C4. Sai thì REFUSED / TYPE_INVALID trước bước kiểm dòng dõi.

### C4 · Giờ có thật

Mọi giờ trong nội dung phải vừa đúng toàn mẫu ở §1 vừa có ngày và giờ thực trên lịch. Kiểm năm, tháng, số ngày của tháng, năm nhuận, giờ, phút và giây. Không tự chuyển ngày không tồn tại sang tháng khác. Sai thì REFUSED / TYPE_INVALID trước so thời điểm. Áp dụng cả trong từng phần tử của danh sách khớp. Trường `at` do Q13 cấp thuộc C9.

### C5 · Công bố quyết định

Người gọi chỉ gửi thông điệp của quyết định đã công bố. Đây là tiền điều kiện như giờ trong `decision_schedule` tăng nghiêm ngặt. Q13 không kiểm thời điểm công bố, không thêm mã lỗi hoặc ca cho việc gửi trước công bố. Việc kiểm dòng dõi ở §4 vẫn bao gồm trường hợp `decision_id` lạ. Không miễn tra mã quyết định.

### C6 · Lượng giảm ở cửa quyền

Với REDUCE không có V, khi quyết định cấp quyền giảm, các bước trước đã thông và giá đúng, chỉ bác vì vượt lượng khi `qty > authorized_reduce_qty`. Nếu lượng dương tròn lô nhỏ hơn hoặc bằng quyền, giá đúng và đủ bán thì nhận đúng lượng gửi. Không tự nâng lên N. Khi có V, lượng đặt phải bằng đúng V theo V5. Bất biến lập lệnh giảm bắt buộc đúng N thuộc Q12. Quy tắc một lần dùng vẫn áp dụng.

### C7 · READ_ONLY

Chỉ điền ô đọc được hỏi trong `reads`, ô còn lại null. Khi đầu vào nêu quyết định có N dương thì ô được hỏi là `deliverable_by`. Khi hỏi cận chi theo quyết định mua thì đó là `buy_bound`. Cả hai dùng cùng trạng thái đã xác nhận và `state_ref=head`. Trả `receipt=null`, không sinh thông điệp, không ghi dòng, không dùng quyền. Trả `after` với NAV tại `at`.

### C8 · Lát cắt chấm hạn Q14

Dùng tiền tố đã khóa bằng T, `seq_T`, `head_T`. `Q_T` là Q của tiền tố đó. Q tại hạn bắt đầu từ Q mở đầu, chỉ cộng khớp mua và trừ khớp bán **phát sinh sau mở đầu** đã ghi trong tiền tố có `matched_at` không muộn hơn hạn. Không cộng lại khoản mua mở đầu đã có trong Q. Không tính thêm khi tất toán, phát lại hay từ chối.

Mỗi dòng `deadline_records` có đúng tám trường. Khi chưa có dòng chốt hoặc nhánh đã dừng trong tiền tố, giữ `source_decision_id`, `deadline`, `cap` của quyết định gốc và đặt `status=UNKNOWN`. Đặt cả bốn trường `as_of_event`, `as_of_seq`, `Q_at_deadline`, `overdue_qty` bằng null. Không xóa `cap`, không điền 0, không giữ vị trí của lần chứng nhận cũ cho dòng UNKNOWN. Khi chấm được, hai trường vị trí là mã và số thứ tự của dòng chốt đầu tiên, hai trường lượng và trạng thái theo §6. Không lập dòng khi `cap` null.

### C9 · Giờ nhận

`at` do Q13 gán, luôn đúng mẫu, có thật và không lùi. Đây là tiền điều kiện của bộ chạy. Khi trùng giờ, giữ thứ tự gửi. Không thêm nhánh từ chối cho đồng hồ ngoài miền.

### C10 · Quyền xung đột và giá đánh dấu

Tại bước NOT_AUTHORIZED của §4, khi `voluntary_sell_qty` vắng hoặc null và cả `buy` lẫn `cap` đều khác null, bác cả BUY và REDUCE bằng REFUSED / NOT_AUTHORIZED. Các bước ưu tiên trước đó giữ nguyên. Không ghi, không tiêu quyết định. NO_ORDER không đổi. Trường hợp có V khác null theo V5.

Áp dụng Phiếu sửa 1 tại §5. Các ảnh trong `opening.markets` có `cutoff` khác nhau và ít nhất một ảnh có `cutoff` không muộn hơn bước đầu. Tiền, giá, phí, thuế và NAV tính chính xác theo chuỗi thập phân, không qua số thực nhị phân.

## II. Khuôn đầu vào và giao ước nhận kết quả

- Mỗi phần tử của `cases` là một lần chạy độc lập. Dùng `rules` cấp tệp, `opening`, `q07_decisions` và mảng `steps` theo thứ tự. Cùng mã ở hai ca không chia sẻ sổ. Không dùng `case_id` để chọn hành vi. Mỗi bước có `kind`, `event_id`, `at` và `input`. Đếm bước theo vị trí trong mảng vì mã có thể lặp.
- PLAN gọi Q12 với quyết định tương ứng rồi mới chuyển thông điệp sang Q13 nếu có. MESSAGE nhận trực tiếp. `input` phải là đối tượng JSON, trường `message` phải là đối tượng. Không sửa hay bổ sung trường trước khi kiểm. Các định danh trong thông điệp và `reason` là chuỗi khác rỗng, kể cả `plan_id`, `intent_id`, `rule_id`. Không ép kiểu. JSON boolean không phải số nguyên. `actual_executable_quantity` phải là số nguyên 0 và `execution_available` phải là boolean false.
- FILL có đúng `fill_id`, `order_id`, `side`, `qty`, `price`, `matched_at`. `side` thuộc BUY, SELL. FEED_COMPLETE có đúng `through`, `fills`. `fills` là mảng, mỗi phần tử là một đối tượng đúng khuôn FILL. EXPIRE có đúng `order_id`. SETTLE có đúng `fill_id`. Mỗi mã khớp và mã lệnh bắt buộc là chuỗi khác rỗng. Lỗi khuôn hoặc kiểu của nội dung trả REFUSED / TYPE_INVALID và không ghi. Không tự động tất toán khi tới hạn.
- `source_reason` sao nguyên trường `reason` của thông điệp kể cả ở bước bác. Nếu có chuỗi rỗng thì giữ nguyên chuỗi rỗng. Nếu không có đối tượng thông điệp mang `reason` thì `source_reason=null`. Với loại sự kiện khác thông điệp, trường này null.
- Mỗi sự kiện gửi trực tiếp có kết quả gồm `receipt` và `after`. Biên nhận có đủ bảy trường §1. Khi không có mã lệnh theo §1 thì `order_id=null`. `after` có đúng `C,P,R,J,Qs,Qb,Qd,Q,S,cash_available,NAV`. Tiền biểu diễn bằng chuỗi số chuẩn §1, số cổ phần bằng số nguyên. Khi không ghi phải giữ nguyên từng dòng sổ, các quyền và nghĩa vụ, không chỉ giữ đầu chuỗi.
- Khi so riêng bằng máy, trả một đối tượng chứa mảng `cases`. Mỗi ca giữ `case_id`, mảng `steps` đúng thứ tự. Mỗi bước có `expected` chứa đủ các trường kết quả. Nếu ghi kèm `kind`, `at`, `event_id` thì giữ nguyên. Không phụ thuộc thứ tự khóa JSON của đối tượng.

## III. Giao diện nền Q12 và Q13

## 1. Kiểu dữ liệu

- Tiền và giá là chuỗi khớp toàn bộ mẫu `(0|[1-9][0-9]*)(\.[0-9]*[1-9])?`. Cổ phần, phiên, `seq`, điểm là số nguyên không âm. Vị thế, lệnh và mọi lần khớp tròn lô `lot_shares`. Lượng và giá của lệnh, của lần khớp phải dương.
- Giờ là chuỗi `YYYY-MM-DDTHH:MM:SS+07:00`, không cách viết khác. So chuỗi cũng là so thời điểm.
- Mỗi bước có `event_id`, `at` là giờ Q13 nhận và ghi, và nội dung. «Cùng nội dung» là bằng nhau mọi trường của nội dung, không tính `at`. Với một thông điệp, nội dung là chính thông điệp ấy.
- `head` là mã của lần ghi gần nhất, mở đầu là `H0`. Mã ấy là `event_id`, trừ trường hợp `HALT/` ở mục 4. `seq` tăng một sau mỗi lần ghi.
- Biên nhận có `verdict`, `reason`, `source_reason`, `committed`, `order_id`, `head`, `seq`. `source_reason` là `reason` của thông điệp, với mọi kết quả của sự kiện loại thông điệp, loại khác là null. `order_id` chỉ có khi dòng được ghi là nhận lệnh, khớp hoặc hết hạn. `head`, `seq` là giá trị sau khi xử lý.
- `at` do Q13 gán, không lùi.
- `intent_id` = `I/` + `decision_id`, `plan_id` = `P/` + `decision_id`, `order_id` = `O/` + `plan_id`.

## 2. Đầu vào

- `opening`: số dư, khoản mua mở đầu, mốc nguồn đã chứng nhận `feed_complete_through`, ảnh giá `markets`, `decision_schedule` gồm giờ và hạn ý định của từng quyết định, `match_calendar` là tên một lịch khớp trong `rules.match_calendars`. Mỗi cửa khớp là một cặp giờ, tính cả hai đầu.
- `q07_decisions` theo đúng thứ tự của `decision_schedule`. `cap` là vị thế tối đa cho phép, `by` là hạn giảm. `authorized_reduce_qty` là số nguyên lô nhỏ nhất đưa Q về không quá `cap`, bằng 0 khi Q đã không quá `cap`. Q12 không tự làm tròn.
- Khoản mua mở đầu thuộc một lệnh mua đã đóng, không có giờ mở và không có hạn ý định.
- Lượng này không khớp với Q, lô và `cap`, một quyết định có cả `buy` và `cap`, hoặc giờ và hạn ý định khác `decision_schedule`: Q12 trả `ERROR / Q07_INPUT_INVALID` và không gửi thông điệp.

## 3. Q12 chọn kết quả

Lệnh chỉ được ra tại các giờ trong `decision_schedule`. Quyết định đã gửi `NO_ORDER` thì không ra lệnh về sau.

**3.1. `authorized_reduce_qty` = N > 0.** S là lượng bán được, B(x) là tổng khoản mua có hạn giao không muộn hơn x, H là hạn giảm.

- Q13 trả lời về nguồn cổ phần: `ENOUGH` khi S ≥ N, `SHORT` khi S + B(H) < N, còn lại `UNCLEAR`. Kèm `source_shortfall_qty` = max(0, N − S − B(H)).
- Bộ quy tắc này không có trần khớp theo phiên. L4 phải dừng trước khi gọi Q12 nếu trần thanh khoản ngày của Q07 thấp hơn lượng của lệnh. Khớp một phần là kết quả quan sát sau.
- Xét quyết định đang làm, cùng mọi quyết định sau có giờ d không muộn hơn H. Lượng có được là S với quyết định đang làm, S + B(d) với quyết định sau.
- Một quyết định **còn cửa** khi có ít nhất một giây t nằm trong một cửa khớp, t không sớm hơn d, t muộn hơn `feed_complete_through` hiện tại, t không muộn hơn cả hạn ý định của nó và H.

| Theo thứ tự | Kết quả |
|---|---|
| Quyết định đang làm có đủ N và còn cửa | `REDUCE / INDEPENDENT_RISK_REDUCTION`, lượng N |
| Một quyết định sau có đủ N và còn cửa | `UNKNOWN`. Mã `DELIVERY_UNCLEAR_BY_DEADLINE`, hoặc `WINDOW_AT_LATER_DECISION_ONLY` khi Q13 trả `ENOUGH` |
| Q13 trả `SHORT` | `NO_POLICY / REDUCTION_INFEASIBLE_BY_DEADLINE` |
| Có quyết định đủ N nhưng không quyết định nào như vậy còn cửa | `NO_POLICY / REDUCTION_WINDOW_CLOSED` |
| Còn lại | `NO_POLICY / NO_DECISION_BETWEEN_DELIVERY_AND_DEADLINE` |

`excess_qty` = max(0, Q − `cap`). `min_excess_qty` = max(0, Q − `cap` − lượng tốt nhất), lượng tốt nhất là số lớn nhất của min(N, lượng có được, làm tròn xuống theo lô) trên các quyết định còn cửa, bằng 0 khi không quyết định nào còn cửa.

**Thiếu câu trả lời của Q13** (`q13_answer` là `MISSING`). Chứng cứ Q12 được dùng khi ấy gồm trạng thái Q13 đã xác nhận có `state_ref` trùng `head`, tức số dư và các khoản mua đang chờ kèm hạn giao, cùng lịch quyết định, hạn và cửa khớp. Q12 vẫn đi bảng trên từ các chứng cứ này. Ra `NO_POLICY` thì ghi đúng mã và `min_excess_qty` ấy. Ra kết quả khác thì ghi `UNKNOWN / SOURCE_ANSWER_MISSING`, `min_excess_qty` null, không đặt lệnh. Không có trạng thái trùng `head` là lỗi hệ thống, không phải thiếu chứng cứ: trả `ERROR / STATE_UNAVAILABLE` và không gửi thông điệp.

**3.2. Không cần giảm.** Theo thứ tự: mua khi cận chi ≤ tiền chi được, `BUY_WITHIN_CASH_BOUND`; nghiên cứu khi được phép và ngân sách ≥ công kiểm + chi phí trễ, `VERIFY_JOINT_EVIDENCE_WITHIN_BUDGET`; chờ khi được phép và ngân sách ≥ chi phí trễ, mã `CASH_BELOW_BOUND_WAIT_AUTHORIZED` nếu vừa thiếu tiền mua, nếu không thì `WAIT_FOR_SCHEDULED_EVIDENCE`; còn lại `NO_POLICY / NO_ELIGIBLE_ACTION`. Cận chi = lượng × giá giới hạn × (1 + phí), do Q13 tính. Q07 cho mua mà thiếu câu trả lời ấy: `UNKNOWN / SOURCE_ANSWER_MISSING`, không đặt lệnh.

**3.3. Thông điệp** có đúng các trường: `history_id`, `branch_id`, `state_ref`, `decision_id`, `intent_id`, `plan_id`, `rule_id`, `price_ref`, `cutoff`, `expires_at`, `action` (`BUY`, `REDUCE`, `NO_ORDER`), `outcome` (`BUY`, `REDUCE`, `RESEARCH`, `WAIT`, `UNKNOWN`, `NO_POLICY`), `reason`, `qty`, `limit_price`, `required_qty` = N, `reduce_by`, `excess_qty`, `min_excess_qty`, `warning` (`REDUCTION_OUTSTANDING` khi N > 0, nếu không thì null), `actual_executable_quantity` = 0, `execution_available` = false. `NO_ORDER` có `qty` 0 và `limit_price` null.

## 4. Q13 kiểm từng sự kiện, đúng thứ tự

Ba bước đầu chung cho mọi sự kiện:

1. Sai kiểu: `TYPE_INVALID`. Nhánh đã dừng: `BRANCH_HALTED`.
2. `event_id` đã ghi trong nhánh, cùng loại và nội dung: `REPLAY / SAME_EVENT`.
3. `event_id` đã ghi, khác loại hoặc nội dung: với `FILL` và `FEED_COMPLETE`, chạy trọn bảng dưới như thể mã chưa dùng. Kết quả là `HALTED` thì dừng nhánh đúng lý do ấy. Mọi kết quả khác, và mọi loại sự kiện khác, đều trả `REFUSED / EVENT_ID_CONFLICT` và không ghi.

`H0` và mọi mã bắt đầu bằng `HALT/` tính là đã ghi. Dòng dừng có mã đã dùng thì Q13 ghi bằng mã `HALT/` nối `seq` mới. Sau ba bước:

| Sự kiện | Thứ tự kiểm và lý do |
|---|---|
| Thông điệp | Quyết định đã dùng: cùng nội dung `REPLAY / SAME_PLAN`, khác `DECISION_ALREADY_USED`; quyết định lạ, hoặc `history_id`, `branch_id`, `intent_id`, `plan_id`, `rule_id`, `price_ref`, `cutoff`, `expires_at` khác giá trị suy ra từ nhánh, quy tắc và quyết định Q07 `LINEAGE_MISMATCH`; `INTENT_EXPIRED` khi `at` sau hạn; `STATE_CHANGED`; `ORDER_OPEN`; hành động không phải loại quyết định cho, lượng lớn hơn lượng cho phép, hoặc giá giới hạn khác `NOT_AUTHORIZED`; `CASH_INCLUDING_FEE` hoặc `INSUFFICIENT_SELLABLE` |
| `FILL` | `fill_id` đã ghi: cùng nội dung `REPLAY / SAME_FILL`; khác nội dung mà một trong hai giờ khớp không muộn hơn mốc đã chứng nhận `HALTED / LATE_FILL_CONFLICT`, nếu không `FILL_ID_CONFLICT`. Rồi `matched_at` không muộn hơn mốc đã chứng nhận `HALTED / LATE_FILL_CONFLICT`, kể cả khi mã lệnh lạ; `UNKNOWN_ORDER`; `FUTURE_EVENT` khi `matched_at` sau `at`; sớm hơn lúc mở lệnh `FILL_BEFORE_ORDER`; khác bên với lệnh `FILL_SIDE_MISMATCH`; `matched_at` sau hạn ý định của lệnh, kể cả lệnh đã khớp đủ, hoặc lệnh đã hết hạn `ORDER_ALREADY_EXPIRED`; ngoài cửa khớp `OUTSIDE_MATCH_WINDOW`; `ORDER_NOT_OPEN`; `FILL_EXCEEDS_ORDER`; `LIMIT_PRICE` |
| `FEED_COMPLETE` | `FUTURE_EVENT` khi `through` sau `at`; danh sách `fills` khác các lần khớp đã ghi `HALTED / FEED_MISMATCH`; `through` không mới hơn mốc cũ `REPLAY / ALREADY_CERTIFIED` |
| `EXPIRE` | `ORDER_NOT_OPEN`; `NOT_YET_EXPIRED`; mốc chứng nhận sớm hơn hạn ý định `FILL_FEED_INCOMPLETE` |
| `SETTLE` | `OBLIGATION_ALREADY_CLOSED`; `UNKNOWN_OBLIGATION`; `NOT_DUE` |

- Khi được nhận: thông điệp không đặt lệnh `NO_ORDER / NO_ORDER_RECORDED`; lệnh mua `APPLIED / RESERVED`; lệnh bán `APPLIED / SELL_ORDER_OPEN`; khớp một phần `PARTIAL_FILL / BUY_PARTIAL` hoặc `SELL_PARTIAL`; khớp hết phần còn lại `FULL_FILL / BUY_COMPLETE` hoặc `SELL_COMPLETE`; `APPLIED / FEED_CERTIFIED`; `APPLIED / EXPIRED_REMAINDER`; `APPLIED / BUY_SETTLED` hoặc `SELL_SETTLED`.
- Lý do không ghi kèm chữ `REPLAY` hay `HALTED` là `REFUSED`. `REFUSED` và `REPLAY` không ghi, không đổi `head`, `seq`, số dư. `HALTED` ghi một dòng, không đổi số dư, và từ đó mọi sự kiện bị `BRANCH_HALTED`. Nhánh dừng không được nhận là lịch sử đạt.
- `FEED_COMPLETE` nghĩa là nguồn khớp cam kết đã trả đủ mọi lần khớp có `matched_at` không muộn hơn `through`. `fills` là toàn bộ lần khớp của nhánh có `matched_at` sau mốc chứng nhận mở đầu và không muộn hơn `through`, kể cả khoản đã tất toán, đủ sáu trường của `FILL`. So theo tập, không theo thứ tự. Hai phần tử cùng `fill_id` là `TYPE_INVALID`.

## 5. Đẳng thức cập nhật

M là tiền ròng của lần khớp, q lượng, g giá khớp, L giá giới hạn, f phí 0,001, x thuế bán 0,001.

| Sự kiện được ghi | Thay đổi |
|---|---|
| Nhận lệnh mua N | J += N·L·(1+f) |
| Nhận lệnh bán, `NO_ORDER`, `FEED_COMPLETE` | Không đổi số dư |
| Khớp mua | M = q·g·(1+f); J −= q·L·(1+f); P += M; Qb += q |
| Khớp bán | M = q·g·(1−f−x); R += M; Qd += q |
| Hết hạn phần mua còn lại r | J −= r·L·(1+f) |
| Tất toán mua | C −= M; P −= M; Qs += q; Qb −= q |
| Tất toán bán | C += M; R −= M; Qs −= q; Qd −= q |

Q = Qs + Qb − Qd, S = Qs − Qd, tiền chi được = C − P − J.

NAV tại giờ x = C + R − P + p(x) × Q. p(x) là mark_price của ảnh trong markets có cutoff lớn nhất không muộn hơn x, kể cả bằng x. Ở mỗi bước, x là at của bước ấy, kể cả bước bị từ chối, phát lại, dừng nhánh hay chỉ đọc. NAV không lưu trong sổ. Trong các câu "không đổi số dư", số dư là C, P, R, J, Qs, Qb, Qd.

Sau mỗi dòng: C ≥ P + J, Qs ≥ Qd, và P, Qb, R, Qd bằng tổng các nghĩa vụ đang mở. Hạn tất toán là 09:00 của phiên khớp cộng hai, tính từ `matched_at`.

## 6. Q14 chấm yêu cầu giảm

- Đầu vào là T, `head_T`, `seq_T`, khóa tại T. Q14 chỉ đọc các dòng có `seq` không quá `seq_T`, kể cả khi xét chứng nhận và trạng thái dừng.
- Duyệt mọi quyết định Q07 có `cap` và có giờ trong `decision_schedule` không muộn hơn T, kể cả khi kết quả là không đặt lệnh.
- Vị trí chốt là dòng `FEED_COMPLETE` được ghi đầu tiên có `through` không sớm hơn hạn giảm. Q tại hạn = Q mở đầu cộng, trừ các lần khớp có `matched_at` không muộn hơn hạn. `overdue_qty` = max(0, Q tại hạn − `cap`). `MET` khi bằng 0, nếu không `OVERDUE`.
- Chưa có dòng chốt, hoặc nhánh đã dừng: `UNKNOWN`, các số là null, không ghi 0. Quyết định sau không đổi được kết quả đã chốt.

## IV. Phụ lục V · Bán tự nguyện

V1. Quyết định Q07 có thêm trường `voluntary_sell_qty` = V, mặc định null. Vắng trường tính là null. V null thì mọi quy tắc cũ chạy như trước.
V2. V khác null thì Q12 kiểm theo thứ tự: (a) kiểu của mọi trường; (b) có trạng thái Q13 đã xác nhận có `state_ref` trùng `head`, không có thì `ERROR / STATE_UNAVAILABLE`; (c) V nguyên lô, dương, không quá Q hiện tại; `limit_price` là chuỗi giá đúng §1 bản khóa và lớn hơn 0; `buy`, `cap`, `by`, `authorized_reduce_qty` đều null. Sai ở (a) hoặc (c) thì `ERROR / Q07_INPUT_INVALID`. Mọi lỗi ở V2 không gửi thông điệp, không ghi gì.
V3. Đặt giữa §3.1 và §3.2, không xét nhánh mua, không xét quyết định sau. S lấy từ trạng thái ở V2(b). Q12 không gọi câu hỏi nào của Q13, hai ô đọc đều null, nên `q13_answer` là `MISSING` không đổi kết quả. «Còn cửa» là có ít nhất một giây t trong một cửa khớp, t không sớm hơn giờ quyết định, muộn hơn `feed_complete_through` hiện tại, không muộn hơn hạn ý định.
| Theo thứ tự | action / outcome / reason | qty |
|---|---|---|
| S ≥ V và còn cửa | REDUCE / REDUCE / VOLUNTARY_VALUE_EXIT | V |
| S < V | NO_ORDER / theo bảng dưới / VOLUNTARY_SHARES_SHORT | 0 |
| S ≥ V, hết cửa | NO_ORDER / theo bảng dưới / VOLUNTARY_WINDOW_CLOSED | 0 |

Khi không bán, `outcome` xét như §3.2 bản khóa đã bỏ nhánh mua, theo thứ tự: `RESEARCH` khi `allow_research` và `budget_points` ≥ `work_points` + `delay_points`; `WAIT` khi `allow_wait` và `budget_points` ≥ `delay_points`; còn lại `NO_POLICY`. `reason` luôn giữ lý do không bán. Quyết định vẫn tính là đã dùng.
V4. Mọi kết quả ở V3: `required_qty`, `excess_qty`, `min_excess_qty` bằng 0; `reduce_by`, `warning` null. `NO_ORDER` có `limit_price` null.
V5. Q13: với quyết định có V, thông điệp `REDUCE` phải có lượng đúng bằng V và giá đúng bằng `limit_price`, nếu không thì `NOT_AUTHORIZED`. Tại bước `NOT_AUTHORIZED` của §4, với quyết định có V khác null, Q13 luôn bác `BUY` và chỉ cấp quyền `REDUCE` khi quyết định gốc hợp lệ theo V2, lượng và giá đúng V5. Các bước ưu tiên trước đó giữ nguyên. Thứ tự kiểm, khớp, hết hạn, tất toán và đẳng thức số dư giữ nguyên. `NO_ORDER` được ghi và dùng hết quyết định như cũ.
V6. Q14 không lập dòng chấm hạn cho quyết định có `cap` null.
