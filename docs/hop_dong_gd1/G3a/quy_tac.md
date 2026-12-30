# Q13 · Bảng quy tắc G3a, bản 3

Mỗi hàng chỉ ra điểm kiểm, quan hệ cần giữ, kết quả và cặp kiểm. Cột nguồn chỉ dòng của #148/8179998568, mục V của #148/8219438886, Phiếu sửa 1 và các lệnh 152, 161, 165. S122 áp dụng theo C10. Số sau dấu chấm ở nhóm 74–78 dùng để tra thứ tự con của từng dòng, không phải số dòng mới của đặc tả. Cột G/V dùng số thứ tự bước từ 1, kể cả khi mã sự kiện trùng. Dấu “-” là chưa có ca độc lập. Xem `ma_tran.json` để lấy toàn bộ cặp, điều kiện thay đổi và kết quả khác nhau. A và B là hai nhánh, không mặc định B sai.

## Thứ tự bắt buộc

1. Kiểm kiểu, nhánh dừng, cùng mã cùng nội dung, cùng mã khác nội dung. H0 và HALT/ là mã đã dùng. Nếu khác nội dung với FILL hoặc FEED_COMPLETE thì chạy trọn bảng như mã mới, chỉ kết luận HALTED được vượt EVENT_ID_CONFLICT. Xét S01–11, S55–56, S112.
2. Thông điệp đi theo S12–24, S25 rồi S26–28 và S31–38 tại cùng bước kiểm quyền. Cuối cùng mới kiểm S29–30. S110–111 xử lý không đặt lệnh. Đừng lấy thứ tự mã S làm thứ tự chạy.
3. Khớp theo S39–53. Chứng nhận theo S54 rồi đối chiếu cả tập S57–62/S74 và sau cùng S63. S64 thử đảo thứ tự. Hết hạn theo S65–67. Tất toán xét đã đóng S73, mã lạ S68 rồi thời hạn S69–72. Không tra lệnh theo giờ nhận thay cho giờ khớp.
4. S76–82 áp xuyên suốt. Chỉ sau khi qua kiểm mới ghi. Dòng dừng có committed=true, không đổi tài sản. Ghi sổ và tính lại theo S83–105, S113–117. S106–109 là hai phép đọc độc lập. S118 định giá sau mỗi bước. S119–122 kiểm quyền sau ORDER_OPEN. S123–145 kiểm kiểu trước hết. S146–149 chi tiết hóa EXPIRE, FILL và chứng nhận. S150–169 làm rõ kiểm kiểu và nhận diện mã. S170 xét tại bước kiểm quyền. Luôn đối soát cả 11 ô, biên nhận 7 ô hoặc null và số dòng thực.
5. Mã lý do không kèm verdict tra theo từng bước. Từ chối là REFUSED, phát lại là REPLAY, dừng là HALTED. Nhận lệnh và tất toán là APPLIED, bán/mua khớp có PARTIAL_FILL hoặc FULL_FILL. NO_ORDER hợp lệ có verdict NO_ORDER. Phép đọc không có biên nhận.
6. Tiền, phí, J, P, R và NAV bằng đồng chính xác. Giá bằng đồng/cp. Q, S và lượng tính bằng cp, lô 100. Thời điểm tính tới giây +07:00. Cận bằng được nhận trừ điều kiện phải muộn hơn mốc đã chứng nhận. Công thức phí ở §5 áp cho cả giá thập phân. Chỉ Q13 cấp at và seq. Kiểm trật tự bằng sổ, không nhận hai biến này từ thông điệp Q12.

## Chi tiết

| Mã | Nguồn | Quy tắc | Kết quả | Ca khóa / phía đã phủ | Khoảng trống A.2 | Cặp bổ sung |
|---|---|---|---|---|---|---|
| S01 | §1:20 → §4.1 | Giá và tiền là chuỗi khớp toàn bộ (0\|[1-9][0-9]*)(\.[0-9]*[1-9])? Không ép kiểu. | TYPE_INVALID | G16:4 chỉ thử 0 | Có ví dụ hoặc bị che, cần cặp A.2 | P001, P002, P003, P004, P005, P006, P007, P008, P009, P010, P011, P012, P013, P014, P015, P016, P017, P292, P293, P296 |
| S02 | §1:20 → §4.1 | Cổ phần nguyên không âm, không nhận bool, chuỗi hoặc số lẻ. | TYPE_INVALID | G16:6 thử lẻ lô | Có ví dụ hoặc bị che, cần cặp A.2 | P018, P019, P020, P021, P022, P294 |
| S03 | §1:20 → §4.1 | Lượng lệnh và lượng khớp là bội 100 cp. | TYPE_INVALID | G16:6 ↔ 7, lẻ lô khớp. Thiếu nhánh lệnh | Có đối chứng cục bộ, bổ sung chiều, vị trí hoặc nơi gọi | P023, P024, P025, P289, P290, P291 |
| S04 | §1:20 → §4.1 | Lượng lệnh và khớp > 0 cp. | TYPE_INVALID | G16:5 ↔ 7 chỉ lượng khớp | Có đối chứng cục bộ, bổ sung chiều, vị trí hoặc nơi gọi | P026, P027 |
| S05 | §1:20 → §4.1 | Giá lệnh và giá khớp dương, đơn vị đồng/cp. | TYPE_INVALID | G16:4 ↔ 7 chỉ giá khớp, V11 ở Q12 | Có đối chứng cục bộ, bổ sung chiều, vị trí hoặc nơi gọi | P028, P029 |
| S06 | §1:21 → §4.1 | Giờ bên trong nội dung đúng YYYY-MM-DDTHH:MM:SS+07:00, ngày và giờ có thật. at do Q13 cấp là tiền điều kiện C9. | TYPE_INVALID | G09A:5, G18:3 | Có ví dụ hoặc bị che, cần cặp A.2 | P030, P031, P032, P033, P034, P035 |
| S07 | §1:22,25 · §4.2 | So cấu trúc JSON, bỏ at. Thứ tự khóa đối tượng không có nghĩa, thứ tự mảng có nghĩa, kể cả fills. Cùng mã, loại và nội dung mới phát lại. | REPLAY / SAME_EVENT | G16:9, V01:6–7 | Có ví dụ hoặc bị che, cần cặp A.2 | P036, P037, P234 |
| S08 | §4.3 | Mã cũ khác loại hoặc khác nội dung, không dừng → không ghi. | EVENT_ID_CONFLICT | G16:8 | Có ví dụ hoặc bị che, cần cặp A.2 | P038, P039, P040, P232, P297 |
| S09 | §4:70 | H0 và mọi tiền tố HALT/ là mã đã ghi. | EVENT_ID_CONFLICT | G20/21 chỉ thử mã đã ghi thật | Có ví dụ hoặc bị che, cần cặp A.2 | P041, P042, P043 |
| S10 | §4.3,70 | Mã cũ xung đột FILL hoặc FEED_COMPLETE vẫn chạy bảng. Nếu dừng thì head=HALT/ nối seq mới. | HALTED / LATE_FILL_CONFLICT hoặc FEED_MISMATCH | G20:5, G21:4 giữ nguyên | Có ví dụ hoặc bị che, cần cặp A.2 | P044, P045, P046, P190, P191, P279 |
| S11 | §4.1,81 | Một khi đã dừng, sự kiện hợp kiểu tiếp theo bị bác, kể cả tất toán đến giờ. | BRANCH_HALTED | G12B:6, G17:6, G20:6, G21:5 | Có ví dụ hoặc bị che, cần cặp A.2 | P047, P298 |
| S12 | §4:74.1 | Quyết định đã dùng, cùng đủ 22 trường bất kể at. | REPLAY / SAME_PLAN | G07:4, V02:3 | Có ví dụ hoặc bị che, cần cặp A.2 | P048, P049, P216, P220, P224 |
| S13 | §4:74.2 | Đã dùng nhưng khác thông điệp. Xét trước dòng dõi, hạn và trạng thái. | DECISION_ALREADY_USED | G04:3, G07:3, V02:4 | Có ví dụ hoặc bị che, cần cặp A.2 | P050, P051, P216, P219, P217, P220, P223, P221, P224, P227, P225, P233 |
| S14 | §4:74.3 | Tra decision_id trong Q07. Mã lạ sai dòng dõi. Giờ công bố của quyết định có thật do người gọi bảo đảm, không kiểm thêm tại Q13. | LINEAGE_MISMATCH | - | Thiếu ca độc lập ở cổng này | P052 |
| S15 | §4:74.3 | Đối chiếu history_id theo nhánh, quy tắc, quyết định gốc trước hạn. | LINEAGE_MISMATCH | - | Thiếu ca độc lập ở cổng này | P053 |
| S16 | §4:74.3 | Đối chiếu branch_id theo nhánh, quy tắc, quyết định gốc trước hạn. | LINEAGE_MISMATCH | - | Thiếu ca độc lập ở cổng này | P054 |
| S17 | §4:74.3 | Đối chiếu intent_id theo nhánh, quy tắc, quyết định gốc trước hạn. | LINEAGE_MISMATCH | - | Thiếu ca độc lập ở cổng này | P055, P299 |
| S18 | §4:74.3 | Đối chiếu plan_id theo nhánh, quy tắc, quyết định gốc trước hạn. | LINEAGE_MISMATCH | - | Thiếu ca độc lập ở cổng này | P056, P300 |
| S19 | §4:74.3 | Đối chiếu rule_id theo nhánh, quy tắc, quyết định gốc trước hạn. | LINEAGE_MISMATCH | - | Thiếu ca độc lập ở cổng này | P057 |
| S20 | §4:74.3 | Đối chiếu price_ref theo nhánh, quy tắc, quyết định gốc trước hạn. | LINEAGE_MISMATCH | - | Thiếu ca độc lập ở cổng này | P058 |
| S21 | §4:74.3 | Đối chiếu cutoff theo nhánh, quy tắc, quyết định gốc trước hạn. | LINEAGE_MISMATCH | - | Thiếu ca độc lập ở cổng này | P059 |
| S22 | §4:74.3 | Đối chiếu expires_at theo nhánh, quy tắc, quyết định gốc trước hạn. | LINEAGE_MISMATCH | - | Thiếu ca độc lập ở cổng này | P060, P281 |
| S23 | §4:74.4 | Giờ nhận > expires_at, đúng giây cuối còn hợp lệ. | INTENT_EXPIRED | V02:4 bị ưu tiên đã dùng che | Có ví dụ hoặc bị che, cần cặp A.2 | P061, P282 |
| S24 | §4:74.5 | state_ref phải bằng head lúc nhận. | STATE_CHANGED | V12 là lỗi Q12 | Có ví dụ hoặc bị che, cần cặp A.2 | P062, P241, P242, P283 |
| S25 | §4:74.6 | Còn một lệnh mở tại Q13 thì chặn thông điệp mới. Kiểm ranh giới nhận, không dùng làm lịch sử G4. | ORDER_OPEN | - | Thiếu ca độc lập ở cổng này | P063, P284 |
| S26 | §4:74.7 | Hành động phải có quyền tương ứng từ Q07. | NOT_AUTHORIZED | V17/V18 chỉ cho V | Có ví dụ hoặc bị che, cần cặp A.2 | P064 |
| S27 | §4:74.8 | BUY hoặc REDUCE thông thường chỉ bác lượng vượt quyền. Với V khác null phải đúng V ở bước quyền. Q12 vẫn phải lập đúng N khi giảm bắt buộc. | NOT_AUTHORIZED | V05 biên V, thiếu quyền thường | Có ví dụ hoặc bị che, cần cặp A.2 | P065, P066 |
| S28 | §4:74.9 | Giá giới hạn phải bằng giá gốc (đồng/cp). | NOT_AUTHORIZED | V05 biên V, thiếu quyền thường | Có ví dụ hoặc bị che, cần cặp A.2 | P067, P068, P285 |
| S29 | §4:74.10 · §5:90 | C−P−J ≥ qL(1+f) tính theo đồng, bằng thì nhận. | RESERVED / CASH_INCLUDING_FEE | G01 đủ, G08 chỉ Q12 | Có ví dụ hoặc bị che, cần cặp A.2 | P069, P295 |
| S30 | §4:74.11 | S=Qs−Qd ≥ lượng bán, tính bằng cp. | SELL_ORDER_OPEN / INSUFFICIENT_SELLABLE | V02 là NO_ORDER | Có ví dụ hoặc bị che, cần cặp A.2 | P070, P280 |
| S31 | V5 · §4:74.7 | V khác null luôn chặn BUY, kể cả có buy. | NOT_AUTHORIZED | V17/V18 | Có ví dụ hoặc bị che, cần cặp A.2 | P071 |
| S32 | V2(c) → V5 | REDUCE với V đòi buy null. | NOT_AUTHORIZED | V13:1 ↔ V05:3 khác cả định danh | Có ví dụ hoặc bị che, cần cặp A.2 | P072 |
| S33 | V2(c) → V5 | REDUCE với V đòi cap null. | NOT_AUTHORIZED | V04F ở Q12, nhiều lỗi cùng lúc | Có ví dụ hoặc bị che, cần cặp A.2 | P073 |
| S34 | V2(c) → V5 | REDUCE với V đòi by null. | NOT_AUTHORIZED | V04F ở Q12, nhiều lỗi cùng lúc | Có ví dụ hoặc bị che, cần cặp A.2 | P074 |
| S35 | V2(c) → V5 | REDUCE với V đòi authorized_reduce_qty null. | NOT_AUTHORIZED | V04F ở Q12, đồng thời cap và by | Có ví dụ hoặc bị che, cần cặp A.2 | P075 |
| S36 | V5 | Lượng bán đúng V, không tự cắt. | NOT_AUTHORIZED | V05:1 ↔ 3 lượng thấp hơn V, thiếu lượng cao hơn | Có đối chứng cục bộ, bổ sung chiều, vị trí hoặc nơi gọi | P076, P077, P236, P237 |
| S37 | V5 | Lệnh bán có V đúng giá gốc. | NOT_AUTHORIZED | V05:2 ↔ 3 giá thấp hơn L, thiếu chiều cao hơn | Có đối chứng cục bộ, bổ sung chiều, vị trí hoặc nơi gọi | P078, P079, P235, P238 |
| S38 | V2(c) → V5 | V≤Q. V hợp lệ nhưng S thiếu khác V vượt Q. | NOT_AUTHORIZED / INSUFFICIENT_SELLABLE | V04C ở Q12 | Có ví dụ hoặc bị che, cần cặp A.2 | P080 |
| S39 | §4:75.1 | Trùng fill_id, cùng sáu trường, không kể at, kể cả đã chứng nhận. | REPLAY / SAME_FILL | G09A:3 G10B:5 | Có ví dụ hoặc bị che, cần cặp A.2 | P081, P082, P083 |
| S40 | §4:75.2 | Trùng fill_id khác nội dung, cả hai giờ đều sau mốc chứng nhận. | FILL_ID_CONFLICT | G09A:4 | Có ví dụ hoặc bị che, cần cặp A.2 | P081, P084 |
| S41 | §4:75.3a | Trùng fill_id nhưng khác nội dung, chỉ giờ cũ ≤ mốc cũng phải dừng. | HALTED / LATE_FILL_CONFLICT | G17 G20 cả hai giờ trong mốc | Có ví dụ hoặc bị che, cần cặp A.2 | P085, P192 |
| S42 | §4:75.3b | Cùng fill_id, chỉ giờ mới ≤ mốc vẫn dừng. | HALTED / LATE_FILL_CONFLICT | G17 G20 cả hai giờ trong mốc | Có ví dụ hoặc bị che, cần cặp A.2 | P086 |
| S43 | §4:75.4 | Khớp mới matched_at ≤ mốc đã chứng nhận, kể cả sai lệnh. | HALTED / LATE_FILL_CONFLICT | G12B:5 G22:5 | Có ví dụ hoặc bị che, cần cặp A.2 | P087, P088 |
| S44 | §4:75.5 | order_id chưa từng ghi lệnh. | UNKNOWN_ORDER | G22 bị mốc che | Có ví dụ hoặc bị che, cần cặp A.2 | P089, P228 |
| S45 | §4:75.6 | matched_at > at. | FUTURE_EVENT | - | Thiếu ca độc lập ở cổng này | P090 |
| S46 | §4:75.7 | matched_at < lúc mở lệnh, cho phép bằng. | FILL_BEFORE_ORDER | G16:2 ↔ 7, G19:4, thiếu đúng giây mở | Có đối chứng cục bộ, bổ sung chiều, vị trí hoặc nơi gọi | P091 |
| S47 | §4:75.8 | Bên khớp phải trùng bên lệnh. | FILL_SIDE_MISMATCH | G16:3 ↔ 7 | Có đối chứng cục bộ, bổ sung chiều, vị trí hoặc nơi gọi | P092, P093 |
| S48 | §4:75.9 | matched_at > hạn ý định, kể cả khi đã khớp đủ. Hết hạn đã ghi cũng chặn. | ORDER_ALREADY_EXPIRED | G10B:6 bị trùng điều kiện | Có ví dụ hoặc bị che, cần cặp A.2 | P094, P095, P258 |
| S49 | §4:75.10 | Cửa khớp lấy cả hai đầu, trong hạn nhưng ngoài mọi cửa thì bác. | OUTSIDE_MATCH_WINDOW | - | Thiếu ca độc lập ở cổng này | P096, P097 |
| S50 | §4:75.11 | Lệnh đã đủ không khớp thêm, kể cả trong cửa. | ORDER_NOT_OPEN | - | Thiếu ca độc lập ở cổng này | P098 |
| S51 | §4:75.12 | q ≤ phần chưa khớp tính theo cp, sau mọi lần khớp trước đó. | FILL_EXCEEDS_ORDER | - | Thiếu ca độc lập ở cổng này | P099, P100 |
| S52 | §4:75.13a | Mua chỉ nhận g ≤ L đồng/cp. | LIMIT_PRICE | V10 chỉ bán | Có ví dụ hoặc bị che, cần cặp A.2 | P101, P204 |
| S53 | §4:75.13b | Bán chỉ nhận g ≥ L đồng/cp. | LIMIT_PRICE | V10:2–3 khác cả giờ | Có ví dụ hoặc bị che, cần cặp A.2 | P102, P103, P205 |
| S54 | §4:76,82 | through ≤ at. | FUTURE_EVENT | - | Thiếu ca độc lập ở cổng này | P104 |
| S55 | §4:76,82 | Kiểm kiểu từng phần tử danh sách, kể cả ngày và giá. | TYPE_INVALID | G18:3 chỉ gói riêng | Có ví dụ hoặc bị che, cần cặp A.2 | P111, P112, P122, P123, P133, P134, P286, P287, P288 |
| S56 | §4:76,82 | Hai phần tử trùng fill_id, dù các trường khác khác nhau. | TYPE_INVALID | - | Thiếu ca độc lập ở cổng này | P113, P124, P135, P243, P244, P245 |
| S57 | §4:76,82 | Đúng tập khớp theo cả sáu trường, không khớp gần đúng. | HALTED / FEED_MISMATCH | G18 G21 thiếu đối chứng từng vị trí | Có ví dụ hoặc bị che, cần cặp A.2 | P105, P106, P107, P108, P109, P110, P116, P117, P118, P119, P120, P121, P127, P128, P129, P130, P131, P132, P240 |
| S58 | §4:76,82 | Không được thiếu bất kỳ khớp nào trong khoảng chứng nhận. | HALTED / FEED_MISMATCH | G18 G21 chỉ dư | Có ví dụ hoặc bị che, cần cặp A.2 | P114, P125, P136 |
| S59 | §4:76,82 | Không được thừa bất kỳ khớp nào. | HALTED / FEED_MISMATCH | G18:4 G21:4, thiếu ba vị trí | Có ví dụ hoặc bị che, cần cặp A.2 | P115, P126, P137 |
| S60 | §4:76,82 | Chỉ khi đối chiếu fills với sổ theo fill_id và đủ sáu trường thì thứ tự danh sách không làm đổi kết luận. Không áp tại S07. | FEED_CERTIFIED | G10B:10 chưa đảo thứ tự | Có ví dụ hoặc bị che, cần cặp A.2 | P138, P139, P140 |
| S61 | §4:76,82 | Chỉ ảnh khớp sau mốc mở đầu, tới và gồm through. | FEED_CERTIFIED / FEED_MISMATCH | G10B:10 chưa tách cận | Có ví dụ hoặc bị che, cần cặp A.2 | P141, P142 |
| S62 | §4:76,82 | Chứng nhận tích lũy từ mốc ban đầu, không từ lần gần nhất. | FEED_MISMATCH | G10B:10 | Có ví dụ hoặc bị che, cần cặp A.2 | P143 |
| S63 | §4:76,82 | Tập đúng, through không mới hơn mốc hiện tại. | REPLAY / ALREADY_CERTIFIED | - | Thiếu ca độc lập ở cổng này | P144, P145 |
| S64 | §4:76,82 | So tập trước khi kết luận đã chứng nhận. | HALTED / FEED_MISMATCH | - | Thiếu ca độc lập ở cổng này | P146 |
| S65 | §4:77 · §5:94 | EXPIRE chỉ cho lệnh còn mở. | ORDER_NOT_OPEN | - | Thiếu ca độc lập ở cổng này | P147 |
| S66 | §4:77 · §5:94 | at ≥ expires_at, trước một giây bác trước kiểm nguồn. | NOT_YET_EXPIRED | G12A:3 đúng hạn nhưng nguồn thiếu | Có ví dụ hoặc bị che, cần cặp A.2 | P148 |
| S67 | §4:77 · §5:94 | Mốc chứng nhận phải ≥ hạn ý định mới giải tỏa phần dư. | FILL_FEED_INCOMPLETE / EXPIRED_REMAINDER | G12A:3 G12B:4 | Có ví dụ hoặc bị che, cần cặp A.2 | P149 |
| S68 | §4:78 · §5:95–98 | Mã khớp gốc phải tồn tại. | UNKNOWN_OBLIGATION | - | Thiếu ca độc lập ở cổng này | P150 |
| S69 | §4:78 · §5:95–98 | Giờ đến hạn từ matched_at, 09:00 phiên +2, không theo giờ nhận. | NOT_DUE / BUY_SETTLED | G04 G10A đúng hạn | Có ví dụ hoặc bị che, cần cặp A.2 | P151, P152 |
| S70 | §4:78 · §5:95–98 | Khớp phiên 1 nhận phiên 2 vẫn đến hạn phiên 3. | BUY_SETTLED / NOT_DUE | - | Thiếu ca độc lập ở cổng này | P153 |
| S71 | §4:78 · §5:95–98 | A, X, Y, Z tra đúng theo mã, kể cả khi giá gần nhau. | BUY_SETTLED / SELL_SETTLED | G10A:4–5 V01:5–7 | Có ví dụ hoặc bị che, cần cặp A.2 | P156, P162, P168, P174, P180, P186 |
| S72 | §4:78 · §5:95–98 | Chỉ đến hạn mới cho mở khóa từng khoản mua hoặc bán. | NOT_DUE | G10A:4–5 chỉ đúng hạn | Có ví dụ hoặc bị che, cần cặp A.2 | P154, P160, P166, P172, P178, P184, P247, P249, P251, P253, P255, P257 |
| S73 | §4:78 · §5:95–98 | Một khoản đã đóng không được tất toán lại với event_id mới. | OBLIGATION_ALREADY_CLOSED | G10A:6 G10B:12 | Có ví dụ hoặc bị che, cần cặp A.2 | P157, P163, P169, P175, P181, P187, P158, P164, P170, P176, P182, P188, P246, P248, P250, P252, P254, P256 |
| S74 | §4:76,82 | Khớp đã tất toán vẫn nằm trong danh sách chứng nhận. | FEED_MISMATCH | - | Thiếu ca độc lập ở cổng này | P159, P165, P171, P177, P183, P189 |
| S75 | §4:78 · §5:95–98 | Ba khoản mở cùng bên, không suy mã lạ từ vị trí. | UNKNOWN_OBLIGATION | - | Thiếu ca độc lập ở cổng này | P155, P161, P167, P173, P179, P185 |
| S76 | §1:23 · §4:81 | Lượt bị bác không tiêu event_id, quyết định hay seq. Đếm dòng thật trước và sau. | REFUSED → APPLIED, không ghi dở | V05 từ chối rồi mã mới | Có ví dụ hoặc bị che, cần cặp A.2 | P193 |
| S77 | §1:23 | head khởi đầu H0. Mỗi lần ghi dùng event_id thực nếu chưa dùng, bỏ qua số thứ tự gửi. | head mới hoặc giữ nguyên | V05:3, G20:5 | Có ví dụ hoặc bị che, cần cặp A.2 | P195, P193, P194 |
| S78 | §1:23 | seq mới bằng seq cũ cộng 1 đúng khi committed, kể cả HALTED. | seq +1 hoặc giữ nguyên | G20 G21 V05 | Có ví dụ hoặc bị che, cần cặp A.2 | P194, P047, P193 |
| S79 | §1:24 | committed đúng cho cả HALTED và NO_ORDER, sai cho từ chối, phát lại. | boolean | G12B V02 | Có ví dụ hoặc bị che, cần cặp A.2 | P194, P196 |
| S80 | §1:24 | Sao reason của thông điệp, kể cả chuỗi rỗng, từ chối hay phát lại. Không có đối tượng mang reason hoặc loại khác thì source_reason=null. | source_reason | G07:3–4 V05 V13 | Có ví dụ hoặc bị che, cần cặp A.2 | P197, P194 |
| S81 | §1:24,26 | order_id chỉ ở dòng nhận lệnh, khớp, hết hạn đã ghi, bằng O/ nối plan_id. | order_id hoặc null | G10B G16 V01 | Có ví dụ hoặc bị che, cần cặp A.2 | P194, P149, P198 |
| S82 | §1:25 · §4 | Giờ nhận do Q13 cấp, at bằng nhau xử lý theo thứ tự gửi. Không sắp lại theo loại. | FEED_CERTIFIED trước giờ khớp đã chốt → HALTED | V01:6–7 G16 | Có ví dụ hoặc bị che, cần cặp A.2 | P199 |
| S83 | §5:90 | Nhận mua n cp giữ J+=n·L·1,001 đồng. Chưa ghi P. | APPLIED / RESERVED | G01 G07:1 | Có ví dụ hoặc bị che, cần cặp A.2 | P069, P206 |
| S84 | §5:91 | Nhận lệnh bán chưa đổi Qd hay R. | APPLIED / SELL_ORDER_OPEN | G02 V01:1 | Có ví dụ hoặc bị che, cần cặp A.2 | P070, P207 |
| S85 | §5:92 | Khớp mua q cp tại g ghi P+=q·g·1,001 đồng, kể cả phần lẻ đồng. | BUY_PARTIAL / BUY_COMPLETE | G09A G09B | Có ví dụ hoặc bị che, cần cặp A.2 | P200, P202 |
| S86 | §5:92 | Giải tỏa J đúng q·L·1,001 theo giá giới hạn, không theo giá khớp. | BUY_PARTIAL / BUY_COMPLETE | G09A G12B | Có ví dụ hoặc bị che, cần cặp A.2 | P202, P200 |
| S87 | §5:92 | Qb+=q, S đứng yên cho tới tất toán, mỗi khớp có nghĩa vụ riêng. | BUY_PARTIAL / BUY_COMPLETE | G09A G12A | Có ví dụ hoặc bị che, cần cặp A.2 | P202 |
| S88 | §5:93 | R+=q·g·(1−f−x) đồng, f=x=0,001. | SELL_PARTIAL / SELL_COMPLETE | V01:2–3 V10 | Có ví dụ hoặc bị che, cần cặp A.2 | P201, P203 |
| S89 | §5:93 | Qd+=q cp, giữ nguyên Qs đến tất toán. | SELL_PARTIAL / SELL_COMPLETE | G14 V01 | Có ví dụ hoặc bị che, cần cặp A.2 | P203 |
| S90 | §4:80 · §5 | Mua khớp đủ khi q bằng lượng còn lại. | PARTIAL_FILL / FULL_FILL | G09B | Có ví dụ hoặc bị che, cần cặp A.2 | P202, P099 |
| S91 | §4:80 · V5 | Bán tự nguyện cho khớp từng phần. Chỉ khi nhận lệnh mới đòi lượng đúng V. | PARTIAL_FILL / FULL_FILL | V01:2–3 V06 | Có ví dụ hoặc bị che, cần cặp A.2 | P203 |
| S92 | §5:94 | Hết hạn mua giải J đúng r·L·1,001, r là phần chưa khớp. | APPLIED / EXPIRED_REMAINDER | G12B:4 G17:4 | Có ví dụ hoặc bị che, cần cặp A.2 | P149 |
| S93 | §5:94 | Hết hạn bán chỉ đóng phần dư, không hủy nghĩa vụ đã sinh. | APPLIED / EXPIRED_REMAINDER | G14:4 V06:4 | Có ví dụ hoặc bị che, cần cặp A.2 | P208 |
| S94 | §5:95 | Tất toán BUY ghi C ← C−M đúng một lần, đồng. | APPLIED / BUY_SETTLED | V01:5 G10A:4 | Có ví dụ hoặc bị che, cần cặp A.2 | P154, P160, P166 |
| S95 | §5:95 | Tất toán BUY ghi P ← P−M đúng một lần, đồng. | APPLIED / BUY_SETTLED | V01:5 G10A:4 | Có ví dụ hoặc bị che, cần cặp A.2 | P154, P160, P166 |
| S96 | §5:95 | Tất toán BUY ghi Qs ← Qs+q đúng một lần, cp. | APPLIED / BUY_SETTLED | V01:5 G10A:4 | Có ví dụ hoặc bị che, cần cặp A.2 | P154, P160, P166 |
| S97 | §5:95 | Tất toán BUY ghi Qb ← Qb−q đúng một lần, cp. | APPLIED / BUY_SETTLED | V01:5 G10A:4 | Có ví dụ hoặc bị che, cần cặp A.2 | P154, P160, P166 |
| S98 | §5:96 | Tất toán SELL ghi C ← C+M đúng một lần, đồng. | APPLIED / SELL_SETTLED | V01:6–7 G10A:5 | Có ví dụ hoặc bị che, cần cặp A.2 | P172, P178, P184 |
| S99 | §5:96 | Tất toán SELL ghi R ← R−M đúng một lần, đồng. | APPLIED / SELL_SETTLED | V01:6–7 G10A:5 | Có ví dụ hoặc bị che, cần cặp A.2 | P172, P178, P184 |
| S100 | §5:96 | Tất toán SELL ghi Qs ← Qs−q đúng một lần, cp. | APPLIED / SELL_SETTLED | V01:6–7 G10A:5 | Có ví dụ hoặc bị che, cần cặp A.2 | P172, P178, P184 |
| S101 | §5:96 | Tất toán SELL ghi Qd ← Qd−q đúng một lần, cp. | APPLIED / SELL_SETTLED | V01:6–7 G10A:5 | Có ví dụ hoặc bị che, cần cặp A.2 | P172, P178, P184 |
| S102 | §5:98 | Q = Qs+Qb−Qd (cp) sau mỗi bước, kể cả bị từ chối. | after.Q | G09A G10B V01 | Có ví dụ hoặc bị che, cần cặp A.2 | P202, P203 |
| S103 | §5:98 | S = Qs−Qd (cp) sau mỗi bước, kể cả bị từ chối. | after.S | G10B V01 | Có ví dụ hoặc bị che, cần cặp A.2 | P203, P209 |
| S104 | §5:98 | cash_available = C−P−J (đồng) sau mỗi bước, kể cả bị từ chối. | after.cash_available | G09A G10B V01 | Có ví dụ hoặc bị che, cần cặp A.2 | P069, P149, P295 |
| S105 | §5:98 | NAV(x) = C+R−P+p(x)·Q (đồng) sau mỗi bước, kể cả khi bị từ chối. Chọn p(x) theo S118. | after.NAV | G09A G10B V01 | Có ví dụ hoặc bị che, cần cặp A.2 | P200, P201, P202, P203, P210 |
| S106 | §3.1:41 · §5:98 | S≥N → ENOUGH, nếu S+B(H)<N → SHORT, còn lại UNCLEAR. B gồm nghĩa vụ mua đến đúng H. | READ_ONLY / deliverable_by | G02 G04 G23A/B | Có ví dụ hoặc bị che, cần cặp A.2 | P211, P212, P239 |
| S107 | §3.1:41 | source_shortfall_qty=max(0,N−S−B(H)) cp. | READ_ONLY / deliverable_by | G03 G04 | Có ví dụ hoặc bị che, cần cặp A.2 | P211, P213, P239 |
| S108 | §3.2:58 · §5:90 | buy_bound=n·L·(1+f) đồng chính xác, không ghi. | READ_ONLY / buy_bound | G01 G07 PLAN | Có ví dụ hoặc bị che, cần cặp A.2 | P214 |
| S109 | §1:23 · §3.1–2 | READ_ONLY chỉ điền ô được hỏi. Ô kia null, receipt null. Không ghi, không tiêu quyền. state_ref=head thật. | receipt=null, không có dòng | G04 READ_ONLY giữa hai lượt | Có ví dụ hoặc bị che, cần cặp A.2 | P211, P215 |
| S110 | V5 · §4:80 | NO_ORDER ghi một lần, không mở lệnh, không đổi số dư dù giá Q07 khác null. | NO_ORDER / NO_ORDER_RECORDED | V02 V14–16 | Có ví dụ hoặc bị che, cần cặp A.2 | P218, P222, P226 |
| S111 | V5 · §4:74,75 | NO_ORDER tiêu quyết định, không tạo lệnh ngay cả khi cổ phần về sau đó. | UNKNOWN_ORDER và DECISION_ALREADY_USED | V02:3–4, G04 | Có ví dụ hoặc bị che, cần cặp A.2 | P219, P223, P227 |
| S112 | §1 · §3.3 → §4.1 | Kiểm input và message là đối tượng, message đủ đúng 22 khóa, kiểm từng trường và đúng ba quan hệ tại C2. | TYPE_INVALID | - | Thiếu ca độc lập ở cổng này | P229, P230, P231, P259, P260, P261, P262, P263, P264, P265, P266, P267, P268, P269, P270, P271, P272, P273, P274, P275, P276, P277, P278 |
| S113 | §5:98 · ADR-0069 §3.7 | C ≥ P+J và Qs ≥ Qd. Không bù tiền hoặc cổ phần ảo để đạt bất biến. | CASH_INCLUDING_FEE / INSUFFICIENT_SELLABLE | V02 V09 chỉ ở Q12 | Có ví dụ hoặc bị che, cần cặp A.2 | P069, P070 |
| S114 | §5:98 | P,Qb bằng tổng tiền và lượng nghĩa vụ mua mở. Đóng đúng một X, Y hoặc Z. | BUY_SETTLED | G10A chưa đủ ba vị trí | Có ví dụ hoặc bị che, cần cặp A.2 | P156, P162, P168, P157, P163, P169 |
| S115 | §5:98 | R,Qd bằng tổng tiền và lượng nghĩa vụ bán mở. Đóng đúng một X, Y hoặc Z. | SELL_SETTLED | V01 hai khoản bán | Có ví dụ hoặc bị che, cần cặp A.2 | P174, P180, P186, P175, P181, P187, P301, P302, P303 |
| S116 | §5:91 | FEED_COMPLETE chỉ chốt, giữ nguyên từng số dư. | FEED_CERTIFIED | G12B G14 V01 | Có ví dụ hoặc bị che, cần cặp A.2 | P138, P139, P140 |
| S117 | §4:81 · §5 | REFUSED, REPLAY giữ bảy số dư và sổ. HALTED chỉ thêm dòng dừng. NAV mỗi bước theo S118. | REFUSED / REPLAY / HALTED | G20 G21, V02 | Có ví dụ hoặc bị che, cần cặp A.2 | P193, P044, P045, P081, P194 |
| S118 | Phiếu sửa 1 · §5 dòng 98 | cutoff phân biệt, có ảnh không muộn hơn bước đầu. Tại mọi bước x=at, lấy p của cutoff lớn nhất ≤ x. NAV(x)=C+R−P+p(x)×(Qs+Qb−Qd), tính trên số dư sau bước. Không lưu NAV vào sổ. | after.NAV bằng đồng. Không thay biên nhận, head, seq hoặc bảy số dư vì đổi ảnh. | G19 là nền. G và V chỉ một mức giá mỗi nhánh. | Đã phân xử CHO-P bằng Phiếu sửa 1, thử K1–K7. | P304 |
| S119 | V5 · S31 · 152.1 | V=200 hợp lệ, BUY 200 đúng giá vẫn bị bác dù đủ tiền. | REFUSED / NOT_AUTHORIZED | V18:1 lượng 100 | Bổ sung lệnh 152 | P305 |
| S120 | §4:74 · S26 · 152.2 | Quyết định chỉ cho BUY 200 phải bác REDUCE 200 đúng giá dù S=300. | REFUSED / NOT_AUTHORIZED | – | Bổ sung lệnh 152 | P306 |
| S121 | §4:74 · S26 · 152.2 | Quyết định không cấp lệnh nào phải bác REDUCE 200 đúng giá dù S=300. | REFUSED / NOT_AUTHORIZED | – | Bổ sung lệnh 152 | P307 |
| S122 | 152.3 · 165 C10 · §4:74 | V null hoặc vắng, buy và cap cùng khác null. Bác cả BUY và REDUCE ở bước kiểm quyền, giữ mọi ưu tiên trước đó. | REFUSED / NOT_AUTHORIZED | – | Đã phân xử C10 | P308, P309, P337 |
| S123 | §1, §3.3, §4.1 · 152.4 | execution_available phải bằng false. | REFUSED / TYPE_INVALID | – | Bổ sung lệnh 152 | P310 |
| S124 | §1, §3.3, §4.1 · 152.4 | actual_executable_quantity là số nguyên 0, không nhận false. | REFUSED / TYPE_INVALID | – | Bổ sung lệnh 152 | P311 |
| S125 | §1, §3.3, §4.1 · 152.4 | outcome thuộc sáu nhãn §3.3, không kiểm chéo với action. | REFUSED / TYPE_INVALID | – | Bổ sung lệnh 152 | P312 |
| S126 | §1, §3.3, §4.1 · 152.4 | warning là REDUCTION_OUTSTANDING khi và chỉ khi required_qty của thông điệp dương. Khi bằng 0 phải null. | REFUSED / TYPE_INVALID | – | Bổ sung lệnh 152 | P313 |
| S127 | §1, §3.3, §4.1 · 152.4 | NO_ORDER đòi qty = 0. | REFUSED / TYPE_INVALID | – | Bổ sung lệnh 152 | P314 |
| S128 | §1, §3.3, §4.1 · 152.4 | NO_ORDER đòi limit_price null. | REFUSED / TYPE_INVALID | – | Bổ sung lệnh 152 | P315 |
| S129 | §1, §3.3, §4.1 · 152.4 | cutoff bắt buộc khác null và đúng giờ lịch theo §1, trước khi xét dòng dõi. | REFUSED / TYPE_INVALID | – | Bổ sung lệnh 152 | P316 |
| S130 | §1, §3.3, §4.1 · 152.4 | expires_at bắt buộc khác null và đúng giờ lịch theo §1, trước khi xét dòng dõi. | REFUSED / TYPE_INVALID | – | Bổ sung lệnh 152 | P317 |
| S131 | §1, §3.3, §4.1 · 152.4 | reduce_by là null hoặc giờ lịch hợp lệ theo §1. | REFUSED / TYPE_INVALID | – | Bổ sung lệnh 152 | P318 |
| S132 | §1, §3.3, §4.1 · 152.4 | excess_qty không nhận boolean, kể cả false bằng 0 khi so lỏng. | REFUSED / TYPE_INVALID | – | Bổ sung lệnh 152 | P319 |
| S133 | §1, §3.3, §4.1 · 152.4 | excess_qty không nhận số âm. | REFUSED / TYPE_INVALID | – | Bổ sung lệnh 152 | P320 |
| S134 | §1, §3.3, §4.1 · 152.4 | min_excess_qty không nhận boolean, kể cả false bằng 0 khi so lỏng. | REFUSED / TYPE_INVALID | – | Bổ sung lệnh 152 | P321 |
| S135 | §1, §3.3, §4.1 · 152.4 | min_excess_qty không nhận số âm. | REFUSED / TYPE_INVALID | – | Bổ sung lệnh 152 | P322 |
| S136 | 152.5 → §4.1 | FILL thừa một trường bị bác tại bước kiểm kiểu. | REFUSED / TYPE_INVALID | – | Bổ sung lệnh 152 | P323 |
| S137 | 152.5 → §4.1 | FILL thiếu price bị bác tại bước kiểm kiểu. | REFUSED / TYPE_INVALID | – | Bổ sung lệnh 152 | P324 |
| S138 | 152.5 → §4.1 | FILL side ngoài BUY, SELL bị bác tại bước kiểm kiểu. | REFUSED / TYPE_INVALID | – | Bổ sung lệnh 152 | P325 |
| S139 | 152.5 → §4.1 | FILL fill_id rỗng bị bác tại bước kiểm kiểu. | REFUSED / TYPE_INVALID | – | Bổ sung lệnh 152 | P326 |
| S140 | 152.5 → §4.1 | FILL order_id rỗng bị bác tại bước kiểm kiểu. | REFUSED / TYPE_INVALID | – | Bổ sung lệnh 152 | P327 |
| S141 | 152.5 → §4.1 | FEED_COMPLETE thừa một trường bị bác tại bước kiểm kiểu. | REFUSED / TYPE_INVALID | – | Bổ sung lệnh 152 | P328 |
| S142 | 152.5 → §4.1 | EXPIRE thừa một trường bị bác tại bước kiểm kiểu. | REFUSED / TYPE_INVALID | – | Bổ sung lệnh 152 | P329 |
| S143 | 152.5 → §4.1 | SETTLE thừa một trường bị bác tại bước kiểm kiểu. | REFUSED / TYPE_INVALID | – | Bổ sung lệnh 152 | P330 |
| S144 | 152.5 → §4.1 | EXPIRE order_id rỗng bị bác tại bước kiểm kiểu. | REFUSED / TYPE_INVALID | – | Bổ sung lệnh 152 | P331 |
| S145 | 152.5 → §4.1 | SETTLE fill_id rỗng bị bác tại bước kiểm kiểu. | REFUSED / TYPE_INVALID | – | Bổ sung lệnh 152 | P332 |
| S146 | §4:77 · S65 · 152.6 | EXPIRE sau khi khớp đủ và đã chứng nhận tới hạn phải bị bác. | REFUSED / ORDER_NOT_OPEN | – | Bổ sung lệnh 152 | P333 |
| S147 | §4:67,77 · S65 · 152.6 | EXPIRE lần hai bằng mã mới bị bác, cùng mã và nội dung là phát lại. | REFUSED / ORDER_NOT_OPEN | – | Bổ sung lệnh 152 | P334 |
| S148 | §2:32, §4:75 · 152.7 | Lệnh gốc của A đã đóng, không có giờ mở và hạn ý định. FILL mới trong cửa, sau mốc nguồn, đúng bên phải bị bác. | REFUSED / ORDER_NOT_OPEN | – | Bổ sung lệnh 152 | P335 |
| S149 | §4:82 · 152.8 | A khớp đúng feed_complete_through mở đầu bị loại khỏi tập. Liệt kê A là thừa. | APPLIED / FEED_CERTIFIED hoặc HALTED / FEED_MISMATCH | – | Bổ sung lệnh 152 | P336 |
| S150 | 161 · S112, S80 | plan_id phải là chuỗi khác rỗng. | REFUSED / TYPE_INVALID | – | Bổ sung B3 | P338 |
| S151 | 161 · S112, S80 | intent_id phải là chuỗi khác rỗng. | REFUSED / TYPE_INVALID | – | Bổ sung B3 | P339 |
| S152 | 161 · S112, S80 | rule_id phải là chuỗi khác rỗng. | REFUSED / TYPE_INVALID | – | Bổ sung B3 | P340 |
| S153 | 161 · S112, S80 | reason phải là chuỗi khác rỗng. | REFUSED / TYPE_INVALID | – | Bổ sung B3 | P341 |
| S154 | 161 · S02 | qty không nhận true. | REFUSED / TYPE_INVALID | – | Bổ sung B3 | P342 |
| S155 | 161 · S124 | actual_executable_quantity phải là số nguyên 0, không nhận false. | REFUSED / TYPE_INVALID | – | Bổ sung B3 | P343 |
| S156 | 161 · S112 | input của MESSAGE phải là đối tượng. | REFUSED / TYPE_INVALID | – | Bổ sung B3 | P344 |
| S157 | 161 · S112 | message bên trong input phải là đối tượng. | REFUSED / TYPE_INVALID | – | Bổ sung B3 | P345 |
| S158 | 161 · S55 | fills phải là mảng, không phải đối tượng. | REFUSED / TYPE_INVALID | – | Bổ sung B3 | P346 |
| S159 | 161 · S55 | Mỗi phần tử của fills phải là đối tượng khớp. | REFUSED / TYPE_INVALID | – | Bổ sung B3 | P347 |
| S160 | 165 · C1 | Cùng mã FEED_COMPLETE, phân biệt đổi thứ tự mảng và đổi thứ tự khóa đối tượng. | SAME_EVENT / EVENT_ID_CONFLICT | – | Bổ sung B3 | P348 |
| S161 | 165 · C2 | required_qty dương đòi cảnh báo. | REFUSED / TYPE_INVALID | – | Bổ sung B3 | P349 |
| S162 | 165 · C2 | required_qty bằng 0 buộc warning null. | REFUSED / TYPE_INVALID | – | Bổ sung B3 | P350 |
| S163 | 165 · C2 | required_qty có thể lẻ lô. So warning bằng giá trị của chính thông điệp. | TYPE_INVALID / RESERVED | – | Bổ sung B3 | P351 |
| S164 | 165 · C2 | Chỉ kiểm miền outcome, không đối chiếu với action. | TYPE_INVALID / RESERVED | – | Bổ sung B3 | P352 |
| S165 | 165 · C2 | min_excess_qty nhận số nguyên không âm lẻ lô. | TYPE_INVALID / RESERVED | – | Bổ sung B3 | P353 |
| S166 | 165 · C2 | min_excess_qty được null, không được boolean. | TYPE_INVALID / RESERVED | – | Bổ sung B3 | P354 |
| S167 | 165 · C3 | cutoff không nhận null. | REFUSED / TYPE_INVALID | – | Bổ sung B3 | P355 |
| S168 | 165 · C3 | expires_at không nhận null. | REFUSED / TYPE_INVALID | – | Bổ sung B3 | P356 |
| S169 | 165 · C4 | matched_at đúng mẫu nhưng ngày không có thật bị bác trước kiểm giờ tương lai. | REFUSED / TYPE_INVALID | – | Bổ sung B3 | P357 |
| S170 | 165 · C6 | Không có V, REDUCE nguyên lô nhỏ hơn N, đúng giá và đủ bán thì được nhận. | NOT_AUTHORIZED / SELL_ORDER_OPEN | – | Bổ sung B3 | P358 |

## Phạm vi cần giữ khi chuyển thành kiểm thử

- S105 dùng p(x) theo S118. P210 đổi giá một đồng. P304 chỉ đổi at một giây. K3–K6 kiểm cả khi không có dòng kinh tế mới. Đối soát lưu trữ riêng cho S118.E.
- Các ca N04, N05, N38 giữ nguyên, áp dụng S122 theo C10. Quy định chi tiết về tập trường và mã rỗng của sự kiện dựa trên lệnh 152 mục 5.
- Giá, tiền, lượng, thời gian và lô của thông điệp hay sự kiện đi qua kiểm kiểu. Vị thế mở, seq mở đầu, phiên và điểm là điều kiện của bộ đầu vào theo §1 dòng 20. Kiểm dữ liệu hợp lệ khi nạp, không tạo trái phép một sự kiện ghi đè để thử. Số thứ tự do sổ cấp chứ không do người gửi. S17, S18 và S81 kiểm I/, P/, O/ qua nơi dùng.
- Khi nhập đúng trường reason, kể cả bước bị bác, phải giữ source_reason. Không suy một lý do nghiệp vụ từ chính lý do biên nhận. Khi chuỗi reason rỗng thì giữ nguyên. Nếu không có đối tượng mang reason thì source_reason null.
- Giao diện bắt buộc ghi NO_ORDER hợp lệ, không dùng lại quyết định sau khi đã ghi. V5 kiểm lượng đúng tại lệnh, không cấm khớp từng phần. Quyền bán tự nguyện không thể hợp thức hóa một BUY gửi thẳng.
- Chỉ số sau dấu hai chấm của cột G/V đếm vị trí bước trong mảng, không suy từ hậu tố event_id. Số lượng và các nhãn cũ giữ nguyên dù ca mới có cùng mã lý do.
