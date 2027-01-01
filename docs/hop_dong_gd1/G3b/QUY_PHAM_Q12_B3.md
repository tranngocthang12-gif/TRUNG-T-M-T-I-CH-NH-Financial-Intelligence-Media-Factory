# G3b · Q12 · Quy phạm bản 3/3

Chỉ kiểm kỹ thuật trên tài sản giấy giả lập. Không cấp quyền BUILD. Nền giao diện #148/8179998568 §§1–6 và phụ lục V #148/8219438886 V1–V6. Phiếu sửa 1 đã thay đúng phần NAV trong §5. Phần A ghi điều kiện và thứ tự áp dụng của Lệnh 153, 160, 166, kể cả nơi câu gốc chưa ghi hết. Phần B giữ các quy tắc nền, phần C là bán tự nguyện. Phần D quy định khuôn trả. Khi có nhiều điều kiện, áp thứ tự ở A trước rồi mới chọn nhánh theo B và C.

## A. Điều kiện áp dụng và thứ tự bắt buộc

### A.1. Đầu vào, kiểu và giá trị

Giờ của các quyết định trong decision_schedule phải tăng nghiêm ngặt. Đây là tiền điều kiện của lịch. Đọc vị trí theo thứ tự đã cho, không sắp lại. Chỉ xét quyết định hiện tại và các mốc trong lịch đã biết, không đọc nội dung quyết định tương lai. Không tự thêm quyết định. Quyết định có V, không có V hay V null đều qua ba cửa sau theo thứ tự. Dừng ngay tại cửa đầu tiên không đạt.

1. Kiểm kiểu JSON của mọi trường, kể cả trường không dùng ở nhánh sẽ chọn. decision_id, price_ref, intent_expires_at và giờ nhận là chuỗi. buy, cap, authorized_reduce_qty, voluntary_sell_qty là số nguyên hoặc null. by và limit_price là chuỗi hoặc null. Vắng voluntary_sell_qty tương đương null. info bắt buộc là object. Trong info, allow_research và allow_wait là boolean, budget_points, work_points và delay_points là số nguyên. Boolean không phải số nguyên. Không ép kiểu. Sai kiểu trả `ERROR / Q07_INPUT_INVALID`.
2. Kiểm có ảnh Q13 đã xác nhận và state_ref trùng head tại lúc quyết định. Thiếu hoặc lệch trả `ERROR / STATE_UNAVAILABLE`. Mất câu trả lời nghiệp vụ trong khi có ảnh hợp lệ không phải lỗi tại cửa này.
3. Chỉ sau hai cửa trên mới xét mẫu chữ giá, giờ, ngày lịch, khớp lịch quyết định, khóa giá, lô, dấu, cận, liên kết và loại trừ. Sai trả `ERROR / Q07_INPUT_INVALID`. Giờ phải đúng mẫu §1 và là ngày giờ có thật theo lịch, gồm số ngày của tháng và năm nhuận. Không chuẩn hóa chữ số hay múi giờ sai. at trùng giờ của vị trí và intent_expires_at trùng hạn ý định tại vị trí đó. price_ref phải có trong markets. Điểm và số cổ phần không âm. Phân biệt số không với null.

Mọi lỗi trên không gửi thông điệp, không hỏi deliverable_by hoặc buy_bound, không ghi sổ, không tiêu quyết định, không đổi head, seq hay bảy số dư. NAV quan sát tại at theo §5. Không đưa yêu cầu tương lai vào lỗi hiện tại.

### A.2. Quyền và lượng

- `cap = null` thì cả `authorized_reduce_qty` và `by` bắt buộc null. Số 0 ở trường lượng cũng bị bác. Không có trần thì N dùng khi tính bằng 0.
- Có cap thì cap là số nguyên không âm theo cổ phần, không buộc tròn lô. Bắt buộc có by hợp lệ và authorized_reduce_qty đúng bằng N = L × ceil(max(0, Q − cap) / L), kể cả khi N bằng 0. L là lot_shares. Không tự đổi lượng, không lấy trần từ lượng. Với N bằng 0 và có cap vẫn giữ reduce_by bằng by. Hạn giảm có thể sớm hơn giờ xét. Nếu H < d thì không có giây khớp đúng hạn, vẫn xét quyết định hiện tại theo bảng §3.1 và đúng thứ tự ưu tiên.
- buy khác null phải dương và tròn lô. Có buy và có cap đồng thời thì bác bất kể N. Khi có buy, N dương hoặc V khác null thì limit_price phải là chuỗi đúng toàn bộ mẫu §1 và lớn hơn 0. V còn phải thỏa V2. Giá giới hạn do Q07 cấp khác vai trò với giá đánh dấu. Không làm tròn, không suy theo bước giá và không thay giá giới hạn bằng giá ảnh.
- Tiền và giá tính chính xác, kể cả phần lẻ đồng. Chỉ dùng phép so chính xác, không đổi sang số thực dấu phẩy động nhị phân và không dùng dung sai. Các kết quả tiền, giá là chuỗi thập phân chuẩn §1.
- Nếu N > 0 xét §3.1. Nếu V khác null xét V3, V4 và dừng. Trường hợp còn lại xét §3.2. Khi có quyền mua hợp lệ và có câu trả lời cận chi, BUY chỉ so tiền chi được với cận chi gồm phí, không xét còn cửa khớp. Không mua được thì xét RESEARCH trước WAIT theo §3.2, riêng trường hợp thiếu câu trả lời áp dụng quy tắc MISSING. Không có yêu cầu giảm thì min_excess_qty bằng 0, kể cả thiếu cận chi mua.
- B(x) chỉ cộng số cổ phần của nghĩa vụ BUY đang OPEN có due_at ≤ x. Không cộng SELL, tiền phải thu hoặc nghĩa vụ đã đóng. Quyết định hiện tại chỉ dùng S. Lượng ở mốc quyết định sau chỉ là dự phóng. Với MISSING khi cần giảm và đã chứng minh NO_POLICY, phải giữ đúng lý do và mức vượt tối thiểu tính theo §3.1.

### A.3. Thông điệp và ghi nhận

Thông điệp Q12 phát luôn có `warning=REDUCTION_OUTSTANDING` khi và chỉ khi `required_qty>0`, còn lại warning=null. `REDUCE` bắt buộc luôn có qty đúng bằng N, không nhỏ hơn. Bán tự nguyện theo V5 phải đúng bằng V. Điều kiện này áp tại lệnh. Một lần khớp có thể khớp một phần. NO_ORDER hợp lệ phải gửi và tiêu quyết định. Cấm bỏ gửi hoặc tự ghi thay Q13.

Các trường lineage lấy đúng từ opening, đầu chuỗi trước khi gửi, quyết định hiện tại và rules. price_ref và cutoff trong thông điệp lấy từ ảnh được quyết định tham chiếu, expires_at bằng intent_expires_at. Phiếu 1 quy định riêng cách lấy ảnh tính NAV. Trong kiểm kiểu thông điệp, warning được xét theo required_qty của thông điệp đó. Q13 không nhận lệnh BUY hoặc REDUCE từ quyết định cùng có buy và cap, theo thứ tự ưu tiên của §4. Chỉ Q13 thay đổi tài sản.

## B. Giao diện chung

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

Điều kiện của opening: các ảnh có cutoff khác nhau, và có ít nhất một ảnh có cutoff không muộn hơn bước đầu.

Sau mỗi dòng: C ≥ P + J, Qs ≥ Qd, và P, Qb, R, Qd bằng tổng các nghĩa vụ đang mở. Hạn tất toán là 09:00 của phiên khớp cộng hai, tính từ `matched_at`.

## 6. Q14 chấm yêu cầu giảm

- Đầu vào là T, `head_T`, `seq_T`, khóa tại T. Q14 chỉ đọc các dòng có `seq` không quá `seq_T`, kể cả khi xét chứng nhận và trạng thái dừng.
- Duyệt mọi quyết định Q07 có `cap` và có giờ trong `decision_schedule` không muộn hơn T, kể cả khi kết quả là không đặt lệnh.
- Vị trí chốt là dòng `FEED_COMPLETE` được ghi đầu tiên có `through` không sớm hơn hạn giảm. Q tại hạn = Q mở đầu cộng, trừ các lần khớp có `matched_at` không muộn hơn hạn. `overdue_qty` = max(0, Q tại hạn − `cap`). `MET` khi bằng 0, nếu không `OVERDUE`.
- Chưa có dòng chốt, hoặc nhánh đã dừng: `UNKNOWN`, các số là null, không ghi 0. Quyết định sau không đổi được kết quả đã chốt.

## C. Phụ lục V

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

## D. Khuôn máy

Tách sổ theo case_id. Mỗi ca bắt đầu bằng opening, danh sách q07_decisions và mảng steps. Nếu có q14 thì xét từng input tại đúng lát sổ đã khóa. Các bước cùng giờ theo thứ tự mảng. Các tệp đầu vào tính riêng không chứa trường expected.

- Ghép kết quả bằng case_id, vị trí trong steps hoặc q14, tính từ 1. Trong mỗi bước PLAN, expected gồm reads, message, receipt, after. Lỗi thêm error chứa mã lý do Q12, hai ô reads đều null, message và receipt null. Khi thành công không thêm error. Các bước ghi trực tiếp qua Q13 có receipt và after.
- reads luôn có deliverable_by và buy_bound. Ô không dùng hoặc không có trả lời là null. deliverable_by có history_id, branch_id, state_ref, decision_id, qty, by, status, S, due_by_qty, source_shortfall_qty. qty ở phép đọc là N. buy_bound có history_id, branch_id, state_ref, decision_id, qty, limit_price, buy_bound. qty ở phép đọc là lượng mua. Hai phép đọc không ghi. input.state=UNAVAILABLE đánh dấu thiếu ảnh. input.q13_answer=MISSING chỉ đánh dấu thiếu trả lời.
- after gồm C, P, R, J, Qs, Qb, Qd, Q, S, cash_available, NAV. Dùng null cho order_id, source_reason hay warning không có giá trị. Receipt của sự kiện loại thông điệp giữ source_reason của thông điệp, kể cả khi bị bác. Khi phản hồi lỗi ở Q12 thì không có biên nhận Q13.
- Mỗi expected của q14 gồm Q_T và deadline_records. Mỗi dòng gồm source_decision_id, deadline, cap, as_of_event, as_of_seq, Q_at_deadline, overdue_qty, status. Khi chưa thể chấm, giữ mã quyết định, hạn và cap đã giao, bốn trường vị trí và số đo từ as_of_event đến overdue_qty là null, status theo §6. Q_T tính từ tiền tố khóa. Không cộng lại nghĩa vụ đã nằm trong số dư opening. Chỉ dùng khớp ghi sau opening. Trường hợp giờ nhận trùng nhau phải giữ vị trí theo seq.
- So từng khóa, kiểu và giá trị. Đếm một trường lá cho mỗi số, chuỗi, boolean, null hoặc tập rỗng. Không cộng các định danh và dữ kiện nằm ngoài expected.
