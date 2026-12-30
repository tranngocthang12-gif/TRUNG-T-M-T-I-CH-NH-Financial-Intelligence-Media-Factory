# Bản sai theo quy tắc

Mỗi quy tắc có hai bản sai, riêng S118 có năm. S122 áp dụng theo C10. S118.A–E đã được thử trên hình chiếu của ca và sổ giả, xem kiem_gia.json. Chưa thử trên mã G3a.

Bản A bỏ quy tắc hoặc phần bắt buộc của công thức. Bản B giữ hàm đúng, làm sai khi truyền tham số, gọi, kiểm kết quả hoặc ghi đầu ra. Chỉ bật một lỗi mỗi lần trên bản dùng cho thử. Chạy từ opening, dừng ở **sai khác đầu tiên**, so cả tệp dòng ghi và biên nhận. Cặp ở bảng cho biết nơi quan sát chính. Nếu lỗi chỉ tác động một hướng, cả hai nhánh vẫn phải được chấm. Trường expected chính xác nằm trong ca_bo_sung.json. Mỗi đối chiếu còn có danh mục cặp đầy đủ trong ma_tran.json.

Đây là chỉ dẫn gây lỗi trước mã. Việc kiểm các nhánh phân biệt được không tương đương chạy đột biến trên một ứng viên. Không cấp quyền xây dựng hay chấm.

| Bản | Sai khác duy nhất | Ca bắt, bước | Điểm so |
|---|---|---|---|
| S01.A | Bỏ kiểm dạng giá, nhận số có số 0 ở đầu. | SCA001 ↔ SCA002 @2 | receipt.reason |
| S01.B | Cắt khoảng trắng trước khi kiểm. | SCA001 ↔ SCA370 @2 | receipt.reason |
| S02.A | Bỏ điều kiện không âm cho trường required_qty. | SCA018 ↔ SCA024 @1 | receipt.reason |
| S02.B | Ép qty qua int trước khi kiểm. | SCA001 ↔ SCA023 @2 | receipt.reason |
| S03.A | Bỏ kiểm phần dư khi chia lô. | SCA001 ↔ SCA025 @2 | receipt.reason |
| S03.B | Truyền lot_shares=1 thay vì 100. | SCA001 ↔ SCA025 @2 | receipt.reason |
| S04.A | Cho lượng khớp bằng 0. | SCA001 ↔ SCA028 @2 | receipt.reason |
| S04.B | Bỏ kết quả kiểm dương ở nơi nhận lệnh. | SCA018 ↔ SCA029 @1 | receipt.reason |
| S05.A | Chỉ kiểm dạng, cho giá khớp bằng 0. | SCA001 ↔ SCA030 @2 | receipt.reason |
| S05.B | Bỏ kiểm giá dương của lệnh trước khi so với Q07. | SCA018 ↔ SCA031 @1 | receipt.reason |
| S06.A | Bỏ yêu cầu múi giờ đầy đủ. | SCA001 ↔ SCA032 @2 | receipt.reason |
| S06.B | Chuẩn hóa Z sang +07:00 trước khi kiểm chuỗi. | SCA001 ↔ SCA032 @2 | receipt.reason |
| S07.A | Bỏ phát hiện trùng sự kiện. | SCA039 ↔ SCA040 @3 | receipt.reason |
| S07.B | Chuyển cả at vào khóa so nội dung. | SCA039 ↔ SCA040 @3 | receipt.reason |
| S08.A | Bỏ bước chặn mã sự kiện trùng khác nội dung. | SCA041 ↔ SCA042 @3 | receipt.reason |
| S08.B | Tìm theo cặp loại và mã, bỏ xung đột khác loại. | SCA001 ↔ SCA043 @2 | receipt.reason |
| S09.A | Cho ghi H0. | SCA018 ↔ SCA044 @1 | receipt.reason |
| S09.B | Chỉ chuyển tập mã thật, bỏ tập dành riêng. | SCA018 ↔ SCA044 @1 | receipt.reason |
| S10.A | Thoát EVENT_ID_CONFLICT trước bảng. | SCA047 ↔ SCA048 @4 | receipt.head |
| S10.B | Không truyền cờ mã đã dùng cho bộ ghi HALT/. | SCA047 ↔ SCA048 @4 | receipt.head |
| S11.A | Bỏ kiểm nhánh đã dừng. | SCA053 ↔ SCA054 @4 | receipt.reason |
| S11.B | Không chuyển cờ dừng sang bước kế tiếp. | SCA053 ↔ SCA054 @4 | receipt.reason |
| S12.A | Bỏ SAME_PLAN. | SCA055 ↔ SCA056 @2 | receipt.reason |
| S12.B | Lấy state_ref mới thay vì state_ref gốc của thông điệp gửi lại khi so với bản đã lưu. | SCA055 ↔ SCA056 @2 | receipt.reason |
| S13.A | Dùng plan_id thay quyết định khi kiểm quyền. | SCA055 ↔ SCA058 @2 | receipt.reason |
| S13.B | Bỏ kết quả tra decision_id đã dùng tại đường nhận lần hai. | SCA055 ↔ SCA058 @2 | receipt.reason |
| S14.A | Bỏ phát hiện quyết định lạ. | SCA018 ↔ SCA060 @1 | receipt.reason |
| S14.B | Không truyền kết quả tra cứu quyết định, lấy quyết định đầu nếu không tìm thấy. | SCA018 ↔ SCA060 @1 | receipt.reason |
| S15.A | Bỏ kiểm history_id. | SCA018 ↔ SCA061 @1 | receipt.reason |
| S15.B | Dùng history_id do người gửi tự khai cho cả hai vế so sánh. | SCA018 ↔ SCA061 @1 | receipt.reason |
| S16.A | Bỏ kiểm branch_id. | SCA018 ↔ SCA062 @1 | receipt.reason |
| S16.B | Dùng branch_id do người gửi tự khai cho cả hai vế so sánh. | SCA018 ↔ SCA062 @1 | receipt.reason |
| S17.A | Bỏ kiểm intent_id. | SCA018 ↔ SCA063 @1 | receipt.reason |
| S17.B | Dùng intent_id do người gửi tự khai cho cả hai vế so sánh. | SCA018 ↔ SCA063 @1 | receipt.reason |
| S18.A | Bỏ kiểm plan_id. | SCA018 ↔ SCA064 @1 | receipt.reason |
| S18.B | Dùng plan_id do người gửi tự khai cho cả hai vế so sánh. | SCA018 ↔ SCA064 @1 | receipt.reason |
| S19.A | Bỏ kiểm rule_id. | SCA018 ↔ SCA065 @1 | receipt.reason |
| S19.B | Dùng rule_id do người gửi tự khai cho cả hai vế so sánh. | SCA018 ↔ SCA065 @1 | receipt.reason |
| S20.A | Bỏ kiểm price_ref. | SCA018 ↔ SCA066 @1 | receipt.reason |
| S20.B | Dùng price_ref do người gửi tự khai cho cả hai vế so sánh. | SCA018 ↔ SCA066 @1 | receipt.reason |
| S21.A | Bỏ kiểm cutoff. | SCA018 ↔ SCA067 @1 | receipt.reason |
| S21.B | Dùng cutoff do người gửi tự khai cho cả hai vế so sánh. | SCA018 ↔ SCA067 @1 | receipt.reason |
| S22.A | Bỏ kiểm expires_at. | SCA018 ↔ SCA068 @1 | receipt.reason |
| S22.B | Dùng expires_at do người gửi tự khai cho cả hai vế so sánh. | SCA018 ↔ SCA068 @1 | receipt.reason |
| S23.A | Cho nhận muộn. | SCA069 ↔ SCA070 @1 | receipt.reason |
| S23.B | Truyền giờ quyết định thay giờ nhận. | SCA069 ↔ SCA070 @1 | receipt.reason |
| S24.A | Bỏ so trạng thái. | SCA018 ↔ SCA071 @1 | receipt.reason |
| S24.B | Lấy head từ chính thông điệp. | SCA018 ↔ SCA071 @1 | receipt.reason |
| S25.A | Bỏ kiểm còn dư lệnh. | SCA072 ↔ SCA073 @3 | receipt.reason |
| S25.B | Chỉ đọc cờ chưa khớp, làm rơi lệnh khớp phần. | SCA072 ↔ SCA073 @3 | receipt.reason |
| S26.A | Cho mua dù buy null. | SCA018 ↔ SCA074 @1 | receipt.reason |
| S26.B | Không tra quyền, lấy quyền từ action. | SCA018 ↔ SCA074 @1 | receipt.reason |
| S27.A | Bỏ trần lượng. | SCA076 ↔ SCA077 @1 | receipt.reason |
| S27.B | Dùng Q thay cho lượng được phép giảm. | SCA076 ↔ SCA077 @1 | receipt.reason |
| S28.A | Chấp nhận giá khác bên có lợi. | SCA018 ↔ SCA078 @1 | receipt.reason |
| S28.B | Chép lại giá từ lệnh trước so sánh. | SCA018 ↔ SCA078 @1 | receipt.reason |
| S29.A | Bỏ phí khỏi cận chi. | SCA080 ↔ SCA081 @1 | receipt.reason |
| S29.B | Chỉ chuyển C, bỏ P khi so khả năng chi. | SCA080 ↔ SCA081 @1 | receipt.reason |
| S30.A | Không giới hạn lượng theo S. | SCA082 ↔ SCA083 @1 | receipt.reason |
| S30.B | Truyền Q thay S. | SCA082 ↔ SCA083 @1 | receipt.reason |
| S31.A | Cho BUY khi lẫn V và buy. | SCA018 ↔ SCA084 @1 | receipt.reason |
| S31.B | Làm rơi V tại nơi kiểm quyền mua. | SCA018 ↔ SCA084 @1 | receipt.reason |
| S32.A | Bỏ điều kiện loại trừ buy. | SCA085 ↔ SCA086 @1 | receipt.reason |
| S32.B | Đánh rơi buy khi nạp quyết định gốc. | SCA085 ↔ SCA086 @1 | receipt.reason |
| S33.A | Bỏ điều kiện loại trừ cap. | SCA085 ↔ SCA087 @1 | receipt.reason |
| S33.B | Đánh rơi cap khi nạp quyết định gốc. | SCA085 ↔ SCA087 @1 | receipt.reason |
| S34.A | Bỏ điều kiện loại trừ by. | SCA085 ↔ SCA088 @1 | receipt.reason |
| S34.B | Đánh rơi by khi nạp quyết định gốc. | SCA085 ↔ SCA088 @1 | receipt.reason |
| S35.A | Bỏ điều kiện loại trừ authorized_reduce_qty. | SCA085 ↔ SCA089 @1 | receipt.reason |
| S35.B | Đánh rơi authorized_reduce_qty khi nạp quyết định gốc. | SCA085 ↔ SCA089 @1 | receipt.reason |
| S36.A | Đổi bằng sang ≤. | SCA085 ↔ SCA090 @1 | receipt.reason |
| S36.B | Chỉ kiểm đủ S mà bỏ kết quả đối chiếu V. | SCA085 ↔ SCA090 @1 | receipt.reason |
| S37.A | Cho khác giá V. | SCA085 ↔ SCA092 @1 | receipt.reason |
| S37.B | Chỉ truyền lượng tới bộ kiểm quyền V. | SCA085 ↔ SCA092 @1 | receipt.reason |
| S38.A | Cho V>Q đi tới bước S. | SCA094 ↔ SCA095 @1 | receipt.reason |
| S38.B | Không truyền Q khi kiểm V. | SCA094 ↔ SCA095 @1 | receipt.reason |
| S39.A | Bỏ khớp trùng trước chốt. | SCA040 ↔ SCA042 @3 | receipt.reason |
| S39.B | So cả giờ nhận ngoài sáu trường. | SCA040 ↔ SCA042 @3 | receipt.reason |
| S40.A | Bỏ chặn trùng fill_id khác nội dung khi cả hai giờ sau mốc. | SCA040 ↔ SCA042 @3 | receipt.reason |
| S40.B | Tra theo event_id thay fill_id. | SCA040 ↔ SCA042 @3 | receipt.reason |
| S41.A | Chỉ nhìn giờ mới. | SCA099 ↔ SCA100 @4 | receipt.reason |
| S41.B | Bỏ giờ khớp cũ trong tra cứu. | SCA099 ↔ SCA100 @4 | receipt.reason |
| S42.A | Chỉ nhìn giờ cũ. | SCA101 ↔ SCA102 @4 | receipt.reason |
| S42.B | Dùng at thay matched_at của gói mới. | SCA101 ↔ SCA102 @4 | receipt.reason |
| S43.A | Thay ≤ bằng <. | SCA103 ↔ SCA104 @3 | receipt.reason |
| S43.B | Tra lệnh trước mốc đã chứng nhận. | SCA105 ↔ SCA106 @3 | receipt.reason |
| S44.A | Bỏ tra theo mã. | SCA001 ↔ SCA107 @2 | receipt.reason |
| S44.B | Dùng lệnh mới nhất thay mã đã gửi. | SCA001 ↔ SCA107 @2 | receipt.reason |
| S45.A | Cho phép khớp ở giây sau. | SCA001 ↔ SCA108 @2 | receipt.reason |
| S45.B | Truyền cùng giờ nhận cho cả hai vế. | SCA001 ↔ SCA108 @2 | receipt.reason |
| S46.A | Bỏ cận dưới. | SCA109 ↔ SCA110 @2 | receipt.reason |
| S46.B | Dùng giờ mở cửa thị trường thay giờ mở lệnh. | SCA109 ↔ SCA110 @2 | receipt.reason |
| S47.A | Cho khớp ngược bên. | SCA111 ↔ SCA112 @2 | receipt.reason |
| S47.B | Ép bên gói bằng bên lệnh rồi mới so. | SCA111 ↔ SCA112 @2 | receipt.reason |
| S48.A | Cho khớp muộn khi trong cửa. | SCA114 ↔ SCA115 @2 | receipt.reason |
| S48.B | Gọi với giờ đóng cửa thay vì hạn ý định, bỏ kiểm hết hạn. | SCA114 ↔ SCA115 @2 | receipt.reason |
| S49.A | Bỏ lịch khớp. | SCA118 ↔ SCA119 @2 | receipt.reason |
| S49.B | Lấy đoạn liên tục từ đầu cửa một tới hết cửa sau. | SCA118 ↔ SCA119 @2 | receipt.reason |
| S50.A | Đi thẳng tới kiểm vượt lượng. | SCA122 ↔ SCA123 @3 | receipt.reason |
| S50.B | Truyền lượng ban đầu thay lượng còn. | SCA122 ↔ SCA123 @3 | receipt.reason |
| S51.A | Cho vượt phần dư. | SCA122 ↔ SCA124 @3 | receipt.reason |
| S51.B | Không chuyển khớp trước tới nơi tính dư. | SCA122 ↔ SCA124 @3 | receipt.reason |
| S52.A | Bỏ cận trên giá mua. | SCA001 ↔ SCA126 @2 | receipt.reason |
| S52.B | Lấy g làm L tại nơi gọi. | SCA001 ↔ SCA126 @2 | receipt.reason |
| S53.A | Bỏ cận dưới giá bán. | SCA111 ↔ SCA127 @2 | receipt.reason |
| S53.B | Bỏ quyền kiểm giá khi là bán tự nguyện. | SCA111 ↔ SCA127 @2 | receipt.reason |
| S54.A | Nhận mốc ở tương lai. | SCA130 ↔ SCA131 @5 | receipt.reason |
| S54.B | Dùng through làm giờ nhận. | SCA130 ↔ SCA131 @5 | receipt.reason |
| S55.A | Bỏ kiểm cú pháp bên trong. | SCA130 ↔ SCA138 @5 | receipt.reason |
| S55.B | Chỉ truyền phần tử đầu tới hàm kiểm. | SCA130 ↔ SCA160 @5 | receipt.reason |
| S56.A | Gộp bản trùng mà không bác. | SCA130 ↔ SCA140 @5 | receipt.reason |
| S56.B | Lập từ điển trước khi gọi kiểm trùng. | SCA130 ↔ SCA140 @5 | receipt.reason |
| S57.A | Chỉ so theo mã khớp. | SCA130 ↔ SCA132 @5 | receipt.reason |
| S57.B | Bỏ trường giá khi kiểm phần tử cuối. | SCA130 ↔ SCA155 @5 | receipt.reason |
| S58.A | Chỉ kiểm dữ liệu nguồn là tập con. | SCA130 ↔ SCA141 @5 | receipt.reason |
| S58.B | Rơi một khớp đã ghi khi lập tập chuẩn. | SCA130 ↔ SCA141 @5 | receipt.reason |
| S59.A | Chỉ kiểm tập chuẩn là tập con. | SCA130 ↔ SCA142 @5 | receipt.reason |
| S59.B | Lọc bỏ mã lạ ở nơi gọi rồi mới so. | SCA130 ↔ SCA142 @5 | receipt.reason |
| S60.A | So hai danh sách theo vị trí. | SCA165 ↔ SCA166 @5 | receipt.reason |
| S60.B | Bỏ chuẩn hóa tập tại nơi so. | SCA165 ↔ SCA166 @5 | receipt.reason |
| S61.A | Dùng cận phải mở. | SCA169 ↔ SCA170 @5 | receipt.reason |
| S61.B | Lấy giờ nhận thay through. | SCA169 ↔ SCA170 @5 | receipt.reason |
| S62.A | Quên khớp trước xác nhận trước. | SCA172 ↔ SCA173 @6 | receipt.reason |
| S62.B | Chỉ truyền phần khớp mới từ lần gần nhất. | SCA172 ↔ SCA173 @6 | receipt.reason |
| S63.A | Bỏ so với mốc cũ. | SCA174 ↔ SCA175 @1 | receipt.reason |
| S63.B | Dùng mốc rỗng khi kiểm lần đầu. | SCA174 ↔ SCA175 @1 | receipt.reason |
| S64.A | Cho phát lại ngay khi through bằng nhau. | SCA177 ↔ SCA178 @4 | receipt.reason |
| S64.B | Bỏ kết quả so tập trên mốc cũ. | SCA177 ↔ SCA178 @4 | receipt.reason |
| S65.A | Cho hết hạn lệnh lạ. | SCA179 ↔ SCA180 @4 | receipt.reason |
| S65.B | Gọi theo lệnh đầu thay vì order_id sự kiện. | SCA179 ↔ SCA180 @4 | receipt.reason |
| S66.A | Bỏ kiểm hạn. | SCA181 ↔ SCA182 @2 | receipt.reason |
| S66.B | Bỏ giờ nhận khi gọi kiểm hết hạn. | SCA181 ↔ SCA182 @2 | receipt.reason |
| S67.A | Gỡ J khi chưa đủ nguồn. | SCA179 ↔ SCA183 @4 | receipt.reason |
| S67.B | Thay mốc nguồn bằng at của chứng nhận. | SCA179 ↔ SCA183 @4 | receipt.reason |
| S68.A | Tất toán mã lạ. | SCA184 ↔ SCA185 @1 | receipt.reason |
| S68.B | Chọn khoản đầu không tra mã. | SCA184 ↔ SCA185 @1 | receipt.reason |
| S69.A | Cho nhận sớm một giây. | SCA184 ↔ SCA186 @1 | receipt.reason |
| S69.B | Truyền ngày thay giờ, bỏ 09:00. | SCA184 ↔ SCA186 @1 | receipt.reason |
| S70.A | Gắn hạn theo ngày nhận thay phiên khớp. | SCA188 ↔ SCA189 @3 | receipt.reason |
| S70.B | Không truyền matched_at cho nơi tính hạn. | SCA188 ↔ SCA189 @3 | receipt.reason |
| S71.A | Tất toán theo vị trí đầu. | SCA190 ↔ SCA193 @6 | after |
| S71.B | Chuyển thiếu mã nghĩa vụ tới bộ ghi. | SCA190 ↔ SCA193 @6 | after |
| S72.A | Bỏ đối chiếu giờ đến hạn của khoản đích. | SCA190 ↔ SCA191 @6 | receipt.reason |
| S72.B | Lấy hạn A thay hạn từng khớp. | SCA190 ↔ SCA191 @6 | receipt.reason |
| S73.A | Bỏ kiểm trạng thái đã đóng. | SCA194 ↔ SCA195 @7 | receipt.reason |
| S73.B | Chỉ truyền tập khoản đang mở nên trả UNKNOWN_OBLIGATION thay vì nhận ra đã đóng. | SCA194 ↔ SCA195 @7 | receipt.reason |
| S74.A | Chỉ kiểm khoản mở. | SCA197 ↔ SCA198 @7 | receipt.reason |
| S74.B | Dùng danh sách chưa tất toán làm đầu vào đối chiếu. | SCA197 ↔ SCA198 @7 | receipt.reason |
| S75.A | Nhận mã không có trong ba khoản mở. | SCA190 ↔ SCA192 @6 | receipt.reason |
| S75.B | Không truyền khoản cuối khi tra cứu. | SCA200 ↔ SCA192 @6 | receipt.reason |
| S76.A | Ghi nháp khi bác làm mất mã. | SCA236 ↔ SCA237 @2 | receipt, journal |
| S76.B | Bỏ qua kết quả kiểm giá tại nơi nối sổ. | SCA236 ↔ SCA237 @2 | receipt, journal |
| S77.A | Không cập nhật head khi nhận lệnh. | SCA018 ↔ SCA238 @1 | receipt.head |
| S77.B | Dùng mã sinh theo seq thay event_id đã nhận. | SCA018 ↔ SCA238 @1 | receipt.head |
| S78.A | Bỏ tăng seq. | SCA001 ↔ SCA043 @2 | receipt.seq |
| S78.B | Đếm mọi gói thay mọi dòng đã ghi. | SCA001 ↔ SCA043 @2 | receipt.seq |
| S79.A | Không gắn cờ cho lần dừng. | SCA049 ↔ SCA234 @3 | receipt.committed |
| S79.B | Dùng verdict==APPLIED thay vì kết quả ghi. | SCA001 ↔ SCA043 @2 | receipt.committed |
| S80.A | Bỏ source_reason trên lượt bị bác. | SCA055 ↔ SCA239 @2 | receipt.source_reason |
| S80.B | Truyền reason của biên nhận thay lý do gốc. | SCA055 ↔ SCA239 @2 | receipt.source_reason |
| S81.A | Không trả mã lệnh trên khớp. | SCA001 ↔ SCA043 @2 | receipt.order_id |
| S81.B | Trả mã lệnh đầu vào cả khi bị bác. | SCA001 ↔ SCA043 @2 | receipt.order_id |
| S82.A | Gộp các dòng cùng giây. | SCA241 ↔ SCA242 @3 | receipt.reason, head, seq |
| S82.B | Bỏ mốc vừa chốt khi chuyển sang sự kiện cùng giờ. | SCA241 ↔ SCA242 @3 | receipt.reason, head, seq |
| S83.A | Không trích J. | SCA080 ↔ SCA081 @1 | after.J |
| S83.B | Chỉ truyền tiền giá vốn, thiếu phần phí. | SCA080 ↔ SCA081 @1 | after.J |
| S84.A | Ghi trước Qd khi mở lệnh. | SCA082 ↔ SCA083 @1 | after, receipt |
| S84.B | Dùng lượng kế hoạch làm lượng khớp. | SCA082 ↔ SCA083 @1 | after, receipt |
| S85.A | Bỏ cộng P. | SCA243 ↔ SCA244 @2 | after.P |
| S85.B | Tính tiền khớp mua theo L thay vì g. | SCA243 ↔ SCA244 @2 | after.P |
| S86.A | Bỏ trừ J theo phần đã khớp. | SCA243 ↔ SCA247 @2 | after.J |
| S86.B | Dùng g thay L để giảm J. | SCA243 ↔ SCA244 @2 | after.J |
| S87.A | Bỏ ghi Qb. | SCA243 ↔ SCA247 @2 | after.Qb |
| S87.B | Chuyển thẳng vào Qs sau khi số mua chờ được tính đúng. | SCA243 ↔ SCA247 @2 | after.Qb |
| S88.A | Không cộng R. | SCA245 ↔ SCA246 @2 | after.R |
| S88.B | Bỏ thuế x khi tính ròng. | SCA245 ↔ SCA246 @2 | after.R |
| S89.A | Bỏ ghi Qd. | SCA245 ↔ SCA248 @2 | after.Qd |
| S89.B | Giao sớm bằng cách trừ luôn Qs. | SCA245 ↔ SCA248 @2 | after.Qd |
| S90.A | Bỏ kết luận FULL_FILL khi đủ. | SCA243 ↔ SCA247 @2 | receipt.verdict |
| S90.B | Truyền lượng gốc thay phần còn lại khi phân loại khớp. | SCA122 ↔ SCA124 @3 | receipt.verdict |
| S91.A | Không phân biệt bán thiếu và đủ. | SCA245 ↔ SCA248 @2 | receipt.verdict |
| S91.B | Áp điều kiện q=V lên cả FILL. | SCA245 ↔ SCA248 @2 | receipt.verdict |
| S92.A | Giữ J đã hết hạn. | SCA179 ↔ SCA183 @4 | after.J |
| S92.B | Đưa lượng đặt thay phần dư vào phép giải tỏa. | SCA179 ↔ SCA183 @4 | after.J |
| S93.A | Đảo R khi hết hạn bán. | SCA253 ↔ SCA254 @4 | after, receipt |
| S93.B | Gọi hàm giải tỏa J của bên mua với dư bán. | SCA253 ↔ SCA254 @4 | after, receipt |
| S94.A | Bỏ bút toán C khi tất toán. | SCA190 ↔ SCA191 @6 | after.C |
| S94.B | Bỏ giá trị C mới khi ghép bốn vế cập nhật vào sổ. | SCA190 ↔ SCA191 @6 | after.C |
| S95.A | Bỏ bút toán P khi tất toán. | SCA190 ↔ SCA191 @6 | after.P |
| S95.B | Bỏ giá trị P mới khi ghép bốn vế cập nhật vào sổ. | SCA190 ↔ SCA191 @6 | after.P |
| S96.A | Bỏ bút toán Qs khi tất toán. | SCA190 ↔ SCA191 @6 | after.Qs |
| S96.B | Bỏ giá trị Qs mới khi ghép bốn vế cập nhật vào sổ. | SCA190 ↔ SCA191 @6 | after.Qs |
| S97.A | Bỏ bút toán Qb khi tất toán. | SCA190 ↔ SCA191 @6 | after.Qb |
| S97.B | Bỏ giá trị Qb mới khi ghép bốn vế cập nhật vào sổ. | SCA190 ↔ SCA191 @6 | after.Qb |
| S98.A | Bỏ bút toán C khi tất toán. | SCA212 ↔ SCA213 @6 | after.C |
| S98.B | Bỏ giá trị C mới khi ghép bốn vế cập nhật vào sổ. | SCA212 ↔ SCA213 @6 | after.C |
| S99.A | Bỏ bút toán R khi tất toán. | SCA212 ↔ SCA213 @6 | after.R |
| S99.B | Bỏ giá trị R mới khi ghép bốn vế cập nhật vào sổ. | SCA212 ↔ SCA213 @6 | after.R |
| S100.A | Bỏ bút toán Qs khi tất toán. | SCA212 ↔ SCA213 @6 | after.Qs |
| S100.B | Bỏ giá trị Qs mới khi ghép bốn vế cập nhật vào sổ. | SCA212 ↔ SCA213 @6 | after.Qs |
| S101.A | Bỏ bút toán Qd khi tất toán. | SCA212 ↔ SCA213 @6 | after.Qd |
| S101.B | Bỏ giá trị Qd mới khi ghép bốn vế cập nhật vào sổ. | SCA212 ↔ SCA213 @6 | after.Qd |
| S102.A | Giữ Q cũ khi biến động. | SCA243 ↔ SCA247 @2 | after.Q |
| S102.B | Dùng S thay Q. | SCA243 ↔ SCA247 @2 | after.Q |
| S103.A | Giữ S cũ khi biến động. | SCA245 ↔ SCA248 @2 | after.S |
| S103.B | Dùng Q thay S. | SCA245 ↔ SCA248 @2 | after.S |
| S104.A | Giữ cash_available cũ khi biến động. | SCA080 ↔ SCA081 @1 | after.cash_available |
| S104.B | Bỏ J khi gửi kết quả. | SCA080 ↔ SCA081 @1 | after.cash_available |
| S105.A | Giữ NAV cũ sau khớp. | SCA001 ↔ SCA255 @2 | after.NAV |
| S105.B | Cộng 1 đồng vào NAV tại biên xuất sau khi gọi đúng hàm. | SCA001 ↔ SCA255 @2 | after.NAV |
| S106.A | Bỏ tính B(H). | SCA256 ↔ SCA257 @1 | reads.deliverable_by.status |
| S106.B | Chỉ chuyển S hiện tại, không chuyển hạn giao. | SCA256 ↔ SCA257 @1 | reads.deliverable_by.status |
| S107.A | Trả phần thiếu bằng 0. | SCA256 ↔ SCA257 @1 | reads.deliverable_by.source_shortfall_qty |
| S107.B | Bỏ S khi đọc cận dưới thiếu. | SCA256 ↔ SCA257 @1 | reads.deliverable_by.source_shortfall_qty |
| S108.A | Không cộng phí mua. | SCA261 ↔ SCA262 @1 | reads.buy_bound.buy_bound |
| S108.B | Dùng giá đánh dấu thay giới hạn. | SCA261 ↔ SCA262 @1 | reads.buy_bound.buy_bound |
| S109.A | Phép đọc tự ghi một dòng. | SCA263 ↔ SCA264 @1 | receipt, reads.state_ref, head/seq sau đọc |
| S109.B | Cập nhật head ở lớp gọi dù kết quả chỉ đọc. | SCA263 ↔ SCA264 @1 | receipt, reads.state_ref, head/seq sau đọc |
| S110.A | Bỏ ghi NO_ORDER. | SCA267 ↔ SCA269 @1 | receipt, after |
| S110.B | Áp nhầm giá và lượng của REDUCE cho NO_ORDER. | SCA267 ↔ SCA269 @1 | receipt, after |
| S111.A | Không đánh dấu NO_ORDER đã dùng. | SCA267 ↔ SCA269 @4 | receipt.reason |
| S111.B | Quên nạp dòng NO_ORDER khi kiểm lệnh sau. | SCA267 ↔ SCA269 @4 | receipt.reason |
| S112.A | Bỏ kiểm tập khóa. | SCA018 ↔ SCA282 @1 | receipt.reason |
| S112.B | Lọc mất cột dư trước khi kiểm. | SCA018 ↔ SCA282 @1 | receipt.reason |
| S113.A | Cho âm 1 đồng. | SCA080 ↔ SCA081 @1 | receipt, after |
| S113.B | Lấy C thay tiền chi được. | SCA080 ↔ SCA081 @1 | receipt, after |
| S114.A | Bỏ một khoản mua còn mở. | SCA190 ↔ SCA193 @6 | after.P, after.Qb |
| S114.B | Chỉ chuyển phần tử cuối sang bước cộng. | SCA190 ↔ SCA193 @6 | after.P, after.Qb |
| S115.A | Bỏ một khoản bán còn mở. | SCA212 ↔ SCA215 @6 | after.R, after.Qd |
| S115.B | Truyền duy nhất khoản bán cuối sang nơi tổng hợp. | SCA212 ↔ SCA215 @6 | after.R, after.Qd |
| S116.A | Thanh toán sớm khi chốt nguồn. | SCA165 ↔ SCA166 @5 | after, journal |
| S116.B | Gọi bước ghi tài sản thay vì chỉ cập nhật mốc xác nhận. | SCA165 ↔ SCA166 @5 | after, journal |
| S117.A | Ghi tác động tài sản trước khi xét từ chối. | SCA236 ↔ SCA237 @2 | receipt, after, journal |
| S117.B | Nối dòng khi kết quả kiểm yêu cầu không ghi. | SCA236 ↔ SCA237 @2 | receipt, after, journal |
| S118.A | Dùng ảnh của quyết định đã ghi gần nhất. | K2 @2 | after.NAV |
| S118.B | Lấy giờ dòng ghi gần nhất để chọn ảnh thay cho at của lần gọi. | K3 @3, K4 @3 | after.NAV |
| S118.C | Chỉ nhận cutoff < at, loại dấu bằng. | K1 ↔ K2 @2 | after.NAV |
| S118.D | Chọn mục cuối của markets theo thứ tự lưu, không xét cutoff. | K1 @1, K6 @5 | after.NAV |
| S118.E | Ghi NAV vào dòng sổ dù khi trả kết quả vẫn tính lại đúng. | K1 @1, K3 @2–3 | journal[*] ngoài dữ liệu trả về |
| S119.A | Cho mua khi lượng và giá trùng V. | SCA251 ↔ N01 @1 | receipt.reason |
| S119.B | Bỏ action khi đối chiếu quyền V. | SCA251 ↔ N01 @1 | receipt.reason |
| S120.A | Dùng buy làm lượng bán. | SCA076 ↔ N02 @1 | receipt.reason |
| S120.B | Đưa quyền BUY sang nơi duyệt bán. | SCA076 ↔ N02 @1 | receipt.reason |
| S121.A | Cho bán khi không có quyền. | SCA076 ↔ N03 @1 | receipt.reason |
| S121.B | Thế quyền trống bằng lượng yêu cầu. | SCA076 ↔ N03 @1 | receipt.reason |
| S122.A | Vẫn nhận BUY vì chỉ nhìn buy. | SCA251 ↔ N05 @1, N06 ↔ N04 @2, SCA076 ↔ N38 @1 | receipt.reason |
| S122.B | Không chuyển buy vào kiểm quyền khi nhận REDUCE. | SCA251 ↔ N05 @1, N06 ↔ N04 @2, SCA076 ↔ N38 @1 | receipt.reason |
| S123.A | Cho phép chỉ báo thực thi thật. | SCA018 ↔ N07 @1 | receipt.reason |
| S123.B | Mặc định false dù nhận true. | SCA018 ↔ N07 @1 | receipt.reason |
| S124.A | Cho lượng thực thi dương. | SCA018 ↔ N08 @1 | receipt.reason |
| S124.B | Ghi đè bằng 0 rồi mới kiểm. | SCA018 ↔ N08 @1 | receipt.reason |
| S125.A | Nhận mọi chuỗi outcome. | SCA018 ↔ N09 @1 | receipt.reason |
| S125.B | So action thay vì outcome. | SCA018 ↔ N09 @1 | receipt.reason |
| S126.A | Bỏ kiểm miền warning. | SCA076 ↔ N10 @1 | receipt.reason |
| S126.B | Tạo lại warning rồi mới kiểm. | SCA076 ↔ N10 @1 | receipt.reason |
| S127.A | Chấp nhận NO_ORDER dương tròn lô. | SCA302 ↔ N11 @3 | receipt.reason |
| S127.B | Ép về 0 trước khi kiểm. | SCA302 ↔ N11 @3 | receipt.reason |
| S128.A | Cho NO_ORDER kèm giá hợp dạng. | SCA302 ↔ N12 @3 | receipt.reason |
| S128.B | Xóa giá trước khi kiểm. | SCA302 ↔ N12 @3 | receipt.reason |
| S129.A | Bỏ kiểm dạng giờ cutoff. | SCA076 ↔ N13 @1 | receipt.reason |
| S129.B | Chuẩn hóa khoảng trắng thành T trước khi kiểm cutoff. | SCA076 ↔ N13 @1 | receipt.reason |
| S130.A | Bỏ kiểm dạng giờ expires_at. | SCA076 ↔ N14 @1 | receipt.reason |
| S130.B | Chuẩn hóa khoảng trắng thành T trước khi kiểm expires_at. | SCA076 ↔ N14 @1 | receipt.reason |
| S131.A | Bỏ kiểm dạng giờ reduce_by. | SCA076 ↔ N15 @1 | receipt.reason |
| S131.B | Chuẩn hóa khoảng trắng thành T trước khi kiểm reduce_by. | SCA076 ↔ N15 @1 | receipt.reason |
| S132.A | Chấp nhận bool như int ở excess_qty. | SCA018 ↔ N16 @1 | receipt.reason |
| S132.B | Ép bool thành 0 ở excess_qty. | SCA018 ↔ N16 @1 | receipt.reason |
| S133.A | Bỏ cận dưới ở excess_qty. | SCA018 ↔ N17 @1 | receipt.reason |
| S133.B | Kẹp số âm về 0 ở excess_qty. | SCA018 ↔ N17 @1 | receipt.reason |
| S134.A | Chấp nhận bool như int ở min_excess_qty. | SCA018 ↔ N18 @1 | receipt.reason |
| S134.B | Ép bool thành 0 ở min_excess_qty. | SCA018 ↔ N18 @1 | receipt.reason |
| S135.A | Bỏ cận dưới ở min_excess_qty. | SCA018 ↔ N19 @1 | receipt.reason |
| S135.B | Kẹp số âm về 0 ở min_excess_qty. | SCA018 ↔ N19 @1 | receipt.reason |
| S136.A | Bỏ kiểm trường hợp FILL thừa một trường. | SCA001 ↔ N20 @2 | receipt.reason |
| S136.B | Bỏ khóa lạ trước kiểm. | SCA001 ↔ N20 @2 | receipt.reason |
| S137.A | Bỏ kiểm trường hợp FILL thiếu price. | SCA001 ↔ N21 @2 | receipt.reason |
| S137.B | Bù giá từ lệnh trước kiểm. | SCA001 ↔ N21 @2 | receipt.reason |
| S138.A | Bỏ kiểm trường hợp FILL side ngoài BUY, SELL. | SCA001 ↔ N22 @2 | receipt.reason |
| S138.B | Suy bên từ lệnh thay cho kiểm đầu vào. | SCA001 ↔ N22 @2 | receipt.reason |
| S139.A | Bỏ kiểm trường hợp FILL fill_id rỗng. | SCA001 ↔ N23 @2 | receipt.reason |
| S139.B | Bỏ kiểm mã khi gọi phép ghi. | SCA001 ↔ N23 @2 | receipt.reason |
| S140.A | Bỏ kiểm trường hợp FILL order_id rỗng. | SCA001 ↔ N24 @2 | receipt.reason |
| S140.B | Chuyển chuỗi rỗng sang tra lệnh. | SCA001 ↔ N24 @2 | receipt.reason |
| S141.A | Bỏ kiểm trường hợp FEED_COMPLETE thừa một trường. | SCA037 ↔ N25 @1 | receipt.reason |
| S141.B | Bỏ khóa lạ trước kiểm. | SCA037 ↔ N25 @1 | receipt.reason |
| S142.A | Bỏ kiểm trường hợp EXPIRE thừa một trường. | SCA179 ↔ N26 @4 | receipt.reason |
| S142.B | Bỏ khóa lạ trước kiểm. | SCA179 ↔ N26 @4 | receipt.reason |
| S143.A | Bỏ kiểm trường hợp SETTLE thừa một trường. | SCA184 ↔ N27 @1 | receipt.reason |
| S143.B | Bỏ khóa lạ trước kiểm. | SCA184 ↔ N27 @1 | receipt.reason |
| S144.A | Bỏ kiểm trường hợp EXPIRE order_id rỗng. | SCA179 ↔ N28 @4 | receipt.reason |
| S144.B | Chuyển chuỗi rỗng sang tra lệnh. | SCA179 ↔ N28 @4 | receipt.reason |
| S145.A | Bỏ kiểm trường hợp SETTLE fill_id rỗng. | SCA184 ↔ N29 @1 | receipt.reason |
| S145.B | Bỏ kiểm mã khi gọi phép ghi. | SCA184 ↔ N29 @1 | receipt.reason |
| S146.A | Cho hết hạn lệnh đã khớp đủ. | N30 ↔ N31 @4 | receipt.reason |
| S146.B | Bỏ trạng thái khớp đủ khi chuyển lệnh cho EXPIRE. | N30 ↔ N31 @4 | receipt.reason |
| S147.A | Cho hết hạn lần hai bằng mã mới. | N33 ↔ N32 @5 | receipt.reason |
| S147.B | Tra lần trước chỉ bằng order_id và trả phát lại dù khác event_id. | N33 ↔ N32 @5 | receipt.reason |
| S148.A | Xem lệnh của A là chưa từng tồn tại. | N35 ↔ N34 @1 | receipt.reason |
| S148.B | Không đưa lệnh mở đầu đã đóng vào tra cứu. | N35 ↔ N34 @1 | receipt.reason |
| S149.A | Lấy cả cận dưới của kỳ chứng nhận. | N36 ↔ N37 @1 | receipt.reason |
| S149.B | Truyền cận dưới lùi một giây cho phép so tập. | N36 ↔ N37 @1 | receipt.reason |
| S150.A | Bỏ kiểm rỗng ở plan_id. | SCA018 ↔ L161-01 @1 | receipt.reason |
| S150.B | Thay plan_id rỗng bằng giá trị từ ngữ cảnh trước khi kiểm. | SCA018 ↔ L161-01 @1 | receipt.reason |
| S151.A | Bỏ kiểm rỗng ở intent_id. | SCA018 ↔ L161-02 @1 | receipt.reason |
| S151.B | Thay intent_id rỗng bằng giá trị từ ngữ cảnh trước khi kiểm. | SCA018 ↔ L161-02 @1 | receipt.reason |
| S152.A | Bỏ kiểm rỗng ở rule_id. | SCA018 ↔ L161-03 @1 | receipt.reason |
| S152.B | Thay rule_id rỗng bằng giá trị từ ngữ cảnh trước khi kiểm. | SCA018 ↔ L161-03 @1 | receipt.reason |
| S153.A | Bỏ kiểm rỗng ở reason. | SCA018 ↔ L161-04 @1 | receipt.reason |
| S153.B | Thay reason rỗng bằng giá trị từ ngữ cảnh trước khi kiểm. | SCA018 ↔ L161-04 @1 | receipt.reason |
| S154.A | Chấp nhận boolean như số lượng. | SCA018 ↔ L161-05 @1 | receipt.reason |
| S154.B | Chuyển true thành một lô trước cổng. | SCA018 ↔ L161-05 @1 | receipt.reason |
| S155.A | Chỉ kiểm bằng 0 theo so sánh lỏng. | SCA018 ↔ L161-06 @1 | receipt.reason |
| S155.B | Ép false thành int trước khi kiểm. | SCA018 ↔ L161-06 @1 | receipt.reason |
| S156.A | Truy cập như ánh xạ trước khi kiểm. | SCA018 ↔ L161-07 @1 | receipt.reason |
| S156.B | Bỏ qua kết quả kiểm kiểu của vỏ và nạp thông điệp mặc định. | SCA018 ↔ L161-07 @1 | receipt.reason |
| S157.A | Bỏ kiểm đối tượng, lấy khóa trên danh sách. | SCA018 ↔ L161-08 @1 | receipt.reason |
| S157.B | Biến danh sách rỗng thành thông điệp có đủ trường. | SCA018 ↔ L161-08 @1 | receipt.reason |
| S158.A | Cho phép mọi kiểu duyệt được. | SCA037 ↔ L161-09 @1 | receipt.reason |
| S158.B | Thay đối tượng rỗng bằng mảng rỗng. | SCA037 ↔ L161-09 @1 | receipt.reason |
| S159.A | Bỏ kiểm phần tử trước khi truy cập trường. | SCA179 ↔ L161-10 @3 | receipt.reason |
| S159.B | Thay mã chuỗi bằng khớp tra từ sổ. | SCA179 ↔ L161-10 @3 | receipt.reason |
| S160.A | So fills như tập ở S07. | L165-01 ↔ L165-02 @5 | receipt.reason |
| S160.B | Sắp theo fill_id trước khi tra nội dung. | L165-01 ↔ L165-02 @5 | receipt.reason |
| S161.A | Bỏ chiều dương đòi cảnh báo. | SCA018 ↔ L165-03 @1 | receipt.reason |
| S161.B | Dùng N của Q07 thay cho lượng thông điệp. | SCA018 ↔ L165-03 @1 | receipt.reason |
| S162.A | Chấp nhận cảnh báo thừa. | SCA018 ↔ L165-04 @1 | receipt.reason |
| S162.B | Ghi đè warning từ Q07 rồi kiểm. | SCA018 ↔ L165-04 @1 | receipt.reason |
| S163.A | Ép tròn lô cho required_qty. | L165-04 ↔ L165-05 @1 | receipt.reason |
| S163.B | Dùng N gốc bằng 0 ở cổng kiểm cảnh báo. | L165-04 ↔ L165-05 @1 | receipt.reason |
| S164.A | Ép outcome phải trùng action mua. | N09 ↔ L165-06 @1 | receipt.reason |
| S164.B | Gọi lại bộ ghép hành động Q12 thay vì kiểm nhãn. | N09 ↔ L165-06 @1 | receipt.reason |
| S165.A | Đòi bội số lô ở min_excess_qty. | N19 ↔ L165-07 @1 | receipt.reason |
| S165.B | Dùng hàm kiểm lượng lệnh thay cho lượng vượt. | N19 ↔ L165-07 @1 | receipt.reason |
| S166.A | Buộc min_excess_qty là số nguyên kể cả null. | N18 ↔ L165-08 @1 | receipt.reason |
| S166.B | Đưa null vào phép so số trước khi xử lý ngoại lệ. | N18 ↔ L165-08 @1 | receipt.reason |
| S167.A | Bỏ kiểm null của cutoff. | SCA018 ↔ L165-09 @1 | receipt.reason |
| S167.B | Điền mốc theo price_ref rồi mới kiểm. | SCA018 ↔ L165-09 @1 | receipt.reason |
| S168.A | Bỏ kiểm null của expires_at. | SCA018 ↔ L165-10 @1 | receipt.reason |
| S168.B | Điền hạn từ quyết định rồi mới kiểm. | SCA018 ↔ L165-10 @1 | receipt.reason |
| S169.A | Chỉ khớp biểu thức giờ. | SCA001 ↔ L165-11 @2 | receipt.reason |
| S169.B | Gọi kiểm ngày rồi bỏ kết quả. | SCA001 ↔ L165-11 @2 | receipt.reason |
| S170.A | Đòi lượng đúng bằng N. | SCA077 ↔ L165-12 @1 | receipt.reason |
| S170.B | Gọi kiểm quyền V thay cho cấp lượng tối đa. | SCA077 ↔ L165-12 @1 | receipt.reason |

Kiểm ngay đầu ra của cổng. P342 giữ riêng qty=true theo lệnh 161. Khi lô là 100, ép true thành 1 rồi kiểm lô vẫn bị bác. Không dùng ca này một mình để tuyên bố đã phân biệt được cách kiểm nội bộ đó. Kiểm thêm P343, P319 và P321 cho tình huống false bị coi như 0. Ở P358, kiểm lượng 100 của chính lệnh trong dòng đã ghi, vì chỉ so tài sản khi mở lệnh bán không phát hiện việc ghi nhầm 200.
