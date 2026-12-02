# ADR-0031: Hoạch định chiến lược thích nghi trong decision_support

- Ngày: 2026-12-03
- Trạng thái: **PROPOSED — chuẩn bị trên nhánh tài liệu, chưa L-09, chưa Owner merge, chưa có hiệu lực trên main.**
- Người đề xuất: ChatGPT (OpenAI), Tổng kiến trúc sư theo ủy quyền của Owner ngày 03/12/2026 về bổ sung, chỉnh sửa kiến trúc và đưa kế hoạch vào hàng đợi thành mệnh lệnh thực thi.
- Base tham chiếu: `a26c4b1b3f0e489e2190735e188e31c9d2a08860`.
- Mức triển khai của phần bổ sung: **PLANNED / NOT_IMPLEMENTED / NOT_VALIDATED**. Không nâng trạng thái của các Q-ID hoặc quyền REAL. Kế thừa các năng lực đã tích hợp synthetic theo PR #162.
- Người chấm L-09: PENDING; Owner merge: PENDING. Phạm vi chỉ là làn decision_support của ADR-0030.

## 1. Căn cứ và bài học phải chuyển thành hành động

1. ADR-0001/ARCHIVE: sáu bản kiến trúc bị thay thế; tại lần rà soát 21–22/10/2026, 0 dự báo và thư viện/học viện rỗng. Không xây nhiều tầng trước một lát cắt đầu cuối.
2. ADR-0005 và ADR-0007: ý tưởng cờ kinh tế của Owner đã có từ 17/11/2026, từng được gác trước khi viết mã. Không gọi đây là phát minh mới; không hồi sinh engine cũ hoặc điều kiện mở lại cũ. Chỉ phát triển hợp đồng năng lực trong làn ADR-0030.
3. ADR-0019, PIT-001 và PRICE-INTEGRITY B1 (21/11): 222 lượt thử legacy đều REJECTED, không mô hình ACTIVE; dữ liệu chưa đạt chuẩn PIT, có thiên lệch sống sót và lỗi sự kiện quyền. Không suy ra thị trường không có alpha; không chạy lại sổ thử hay dùng dữ liệu chưa đủ quyền/đúng thời điểm.
4. ADR-0024/0026: phép đo cũ thiếu lực thống kê ở quy mô vận hành; hai phép thống kê đã ngừng, các giao thức đã khóa giữ nguyên. Đo quyết định với đối chứng công bằng, không dùng số phiếu/PR/test/đồng thuận làm thước đo trí tuệ.
5. Q06/Q07 V2 holdout 25/30; V3 và Q05–Q07 đã tích hợp synthetic qua #162. Q08–Q10 PR #163 còn lỗi chặn kinh tế; gói Grok Q08/Q10 đã mất, Q11/Q12-R1 thiếu hiện vật. Bảo toàn sai sót và hiện vật, không nhận kết quả chỉ từ báo cáo. Nguồn: #148/7332395584, 7346484864, 7352185684, 7353982507.
6. Tổng hợp phản biện ASEI của ba AI ngày 03/12: giữ giá trị quyền chờ, giá trị thông tin, hoạch định nhiều kỳ, kiểm tra sai mô hình và lựa chọn độ sâu. Các nguyên lý MPC/MCTS/POMDP/VOI/VOC đã có tiền lệ quốc tế; không tuyên bố tính mới toàn cầu. Hai chương trình tổng hợp Claude (vii_example.py, depth_vs_model_error.py) chỉ hỗ trợ thiết kế phép thử, không chứng minh alpha hoặc độ sâu tối ưu cố định. Không yêu cầu thêm vòng phản biện tổng thể.

## 2. Quyết định kiến trúc

Một vòng lặp decision_support: **dữ kiện as-of → giả thuyết/cơ chế cạnh tranh → định giá và kỳ vọng → khám phá cơ hội → kế hoạch hành động có điều kiện → quyết định giấy có phủ quyết rủi ro → quan sát kết quả/tái tối ưu → hậu kiểm và kiểm định phương pháp**. Không thêm engine ASEI/EMR, orchestrator, hội đồng thường trực mới, sổ song song hoặc Q19. Tái sử dụng facts, scenarios, valuation, experience, decision, q0607 và cổng thị trường hiện có. Không coi tên năng lực là module bắt buộc.

Bổ sung ba hợp đồng chức năng:
- **Khám phá/tranh tiên (Q11):** quét đủ universe nhỏ khóa trước; ghi cơ chế, khoảng cách kỳ vọng có điều kiện, nguồn và thời điểm có thể hành động, thanh khoản, chi phí, lý do loại, quyền chờ. Đo lợi ích phát hiện sớm so với cùng thông tin/nguồn khả dụng, sau phản ứng giá, trễ và sai báo động; không thưởng chỉ vì dự báo sớm. Liên kết doanh nghiệp chỉ là giả thuyết có nguồn, dấu, độ trễ và điều kiện mất hiệu lực, không tự nhận nhân quả.
- **Hoạch định chiến lược (Q12):** phân biệt cây hành động vốn với cây nghiên cứu DDRE. Chính sách là ánh xạ từ lịch sử thông tin quan sát hợp lệ tới hành động khả thi; các nhánh chưa phân biệt được tại thời điểm chọn phải có cùng quyết định (non-anticipativity). Mỗi kế hoạch có as-of, phiên bản giả thuyết/dữ kiện, vị thế/vốn, hành động hiện tại, nhánh điều kiện tương lai, hạn, chi phí/rủi ro, lựa chọn thay thế và điều kiện mất hiệu lực. Khi có thay đổi trọng yếu, tái kiểm nguồn và cổng rủi ro, xét phương án cũ và mới kể cả giữ/chờ, tính chi phí chuyển đổi; không tự giao dịch theo nhiễu. Không đồng nhất hậu kiểm với replan. Không bịa phân phối hoặc phản ứng của chủ thể; dùng khoảng/tập mô hình/UNKNOWN nếu không có xác suất có căn cứ.
- **Siêu suy luận (Q12, Q14):** lựa chọn bài toán, phương pháp và độ sâu theo giá trị bổ sung kỳ vọng, chi phí tính toán, độ trễ và ngân sách. Tách VOI (thông tin mới), VOC (khai thác dữ kiện/tính toán), chi phí vốn và chi phí đã chìm. Quyết định ở thời điểm hiện tại không bị phạt lại vì chi phí nghiên cứu đã phát sinh; toàn bộ chi phí vẫn vào đối chứng kinh tế. Khi không định lượng đáng tin, ghi UNKNOWN và dùng giới hạn ngân sách/độ nhạy; không giả xác suất. Cho phép nghiên cứu tổ hợp 2 bước với ngân sách khám phá khóa trước, không dừng tham lam nếu thông tin bổ sung nhau. Không tự học/đổi luật hoặc tăng độ sâu vì tự tin. Q14 ghi hiệu lực phương pháp, lỗi dữ kiện/cơ chế/thời điểm/thực thi/UNKNOWN, giữ quyết định trước sửa và rollback; chỉ thay thế phương pháp qua đối chứng ngoài mẫu độc lập.

## 3. Đường thi công, dùng Q-ID hiện hành

Kế thừa kế hoạch #148/7332690571 và mệnh lệnh #148/7332778696, điều phối mới nhất #148/7353982507. Không sửa phạm vi PR #163; đóng lỗi B1/B1a/B2/N1/N2 theo lệnh 12, một vòng sửa đã giao, L-09 đúng HEAD mới, Owner quyết. Nếu không đạt thì dừng/thu hẹp và xác định phụ thuộc, không đi vòng. Q05 REAL tiếp tục BLOCKED đến khi nguồn/quyền/giờ khả dụng, custodian/checkpoint và PIT được chứng minh. Q03/Q04 giữ nguyên nghĩa vụ lịch sử, thời hạn và khóa.

| Q-ID | Đầu ra bổ sung và cổng |
|---|---|
| Q05–Q10 | Dùng mã và hợp đồng hiện hành; chỉ khi tiền đề phù hợp mới chạy thử dữ liệu thật. Không tái tạo ZIP mất, không mở lại #162 nếu thiếu lỗi trọng yếu mới. Một nguồn/cửa sổ/miền hẹp có quyền; kiểm nghĩa và miền kinh tế, không clamp hoặc bỏ lý do chặn. |
| Q11 | Một universe synthetic nhỏ đăng ký trước (kế thừa đề cương tối đa 4 doanh nghiệp), đủ coverage/loại bỏ/khả năng hành động; dữ liệu thật chỉ khi eligible. Không tạo bộ quét toàn thị trường. |
| Q12 | Trước hết triển khai một bài toán tổng hợp hữu hạn có ít nhất hai kỳ quyết định, một sự kiện phân biệt nhánh, vốn/vị thế, mua/giữ/giảm/thoát/chờ/nghiên cứu khi khả thi, chi phí và risk gate. Dùng exact enumeration/quy hoạch động nhỏ làm oracle; chỉ thêm MPC/MCTS/phương pháp phức tạp nếu baseline đơn giản không đáp ứng mục tiêu đã khóa. |
| Q13 | Kế thừa sổ giấy mới và quy ước cash/settlement/lot/fees/slippage/ADV/corporate actions, giới hạn rủi ro và replay. Risk gate không bảo đảm không lỗ khi gap/thiếu thanh khoản; không coi risk PASS synthetic là quyền thực thi. |
| Q14 | Dùng sổ giả thuyết/phiếu phiên bản và hậu kiểm đã có; thêm trigger tái tối ưu có căn cứ, lưu plan cũ và mới, lý do giữ/đổi/từ chối, sai lệch mô hình/phương pháp, rollback. Không làm biến dạng lịch sử; nguyên nhân không nhận diện ghi UNKNOWN. |
| Q15–Q18 | Khóa trước endpoint lợi ích quyết định/hiệu quả giấy ròng, ngưỡng kinh tế và lực thống kê, rủi ro, cụm/phụ thuộc, cỡ mẫu/hạn/stop, chi phí và dữ kiện PIT, đối chứng AI mạnh cùng ngân sách; Q16 release paper hẹp có quyền, Q17 forward, Q18 Owner nghiệm thu hoặc loại/thu hẹp. Không lấy backtest cũ hoặc mô phỏng làm bằng chứng vượt AI. |

## 4. Phép thử quyết định có thể bác bỏ

Q12 dùng bốn nhóm A/B/C/D: quyết định một bước cập nhật theo sự kiện, một bước + nghiên cứu chủ động, nhiều bước cập nhật, nhiều bước + nghiên cứu chủ động. Cả bốn đều có quyền chờ và cùng dữ liệu thông thường, tập hành động vốn, quy tắc khớp, ngân sách, risk gate, hàm lợi ích cuối kỳ; khác nhau đúng cơ chế đang đo. Định nghĩa trước cách đánh giá một bước và giá trị cuối kỳ để không tạo đối chứng yếu. Giữ DDRE no-research/fixed/greedy/adaptive/exact để cô lập giá trị thông tin; không đổi đề/oracle sau xem kết quả. So thêm phương pháp đơn giản với một AI mạnh được cấp tương xứng công cụ/dữ kiện/budget ở Q15.

Ca bắt buộc: (i) một bước đã tối ưu (không ép thắng), (ii) hai bước có tương tác/chi phí giao dịch/giới hạn vốn, (iii) thông tin trùng và bổ sung (XOR), (iv) giá hấp thụ tin/trễ/không khớp, (v) mô hình/xác suất sai hoặc UNKNOWN, chế độ thay đổi, (vi) dữ liệu sai nghĩa/sai kỳ/tamper, (vii) rủi ro phủ quyết, no-trade, stale/replan/replay; (viii) chi phí suy luận đã chìm không đổi xếp hạng hành động hiện tại và tổng chi phí được hạch toán. Khóa fixture/oracle trước mã, dùng đề công khai làm regression, holdout mới khác nhà cung cấp. Đo utility/regret ròng, số lần đổi hành động, false stop/overresearch, thời gian/tài nguyên và các lỗi nguy hại. Không ép >0 lợi thế, chấp nhận NO_ADDITIONAL_VALUE/INCONCLUSIVE/BLOCKED/INVALID; chỉ giữ độ phức tạp tạo đóng góp. Một lần sửa tổng hợp sau holdout nếu được cấp trong slot, hết hạn thì dừng/thu hẹp, không nới tiêu chí. Q17 dùng dữ liệu tiến, không coi che tên/ngày là bảo đảm chống nhiễm huấn luyện.

## 5. Kỷ luật thực thi và điều kiện hoàn tác

Sáu mệnh lệnh Khám phá – Đột phá – Kiểm chứng – Sửa sai – Tiến hóa – Thực thi áp dụng cho mọi ghế. Chọn bài toán đầu tư cụ thể, tích hợp sớm, ưu tiên tri thức AI có sẵn; mọi thay đổi quan trọng phải có phạm vi, căn cứ, test và hiện vật thực nhận (source/commit, hash khi cần, log/raw, oracle, lệnh chạy, exit code, giới hạn). Không thay độc lập L-09 bằng đồng thuận hoặc đường dẫn máy khác. Lỗi kỹ thuật/kinh tế chặn khác với bất đồng; dừng nếu thiếu điều kiện mở chặn. Không dùng quota tài liệu, độ sâu cố định, ngưỡng Sharpe/50bp/20% chi phí/3 sigma tùy ý làm luật phổ quát. Nếu không chứng minh giá trị bổ sung, giữ baseline và thu hẹp/loại phần mới. Đánh giá quản trị theo công sức và lỗi thực sự ngăn được, không cắt tỷ lệ tùy ý.

Không mở legacy, Ledger engine, FWD-001, QĐ-B1, Media, REAL, tiền, API trả phí, giao dịch thật, công bố khuyến nghị hay dữ liệu riêng; không sửa chính sách an toàn, ruleset, sổ niêm phong, test/fixture đã khóa. Q03/Q04 vẫn theo giao thức riêng. L-01–L-10 và ADR-0030 giữ nguyên. Phạm vi thực nghiệm synthetic không cấp quyền REAL. Giữ `economic_edge=NOT_VALIDATED`, `real_case_authorized=false`, `REAL_CASE_PIT_ADAPTER_NOT_READY`, `decision_authorized=false` theo hiện trạng của lát cắt, cho đến bằng chứng/gate tương ứng; không tự nâng năng lực.

Hoàn tác: nếu phần bổ sung không tạo giá trị trong phạm vi thử, không qua cổng độc lập, làm sai replay/risk hoặc làm phát sinh đường vòng quyền hạn, không tích hợp hoặc revert riêng phần bổ sung, giữ lịch sử và baseline. Khi giả định/dependency đổi, ghi lại phạm vi bằng ADR/queue đã kiểm, không tái thiết kế toàn dự án. Tài liệu này không đổi trạng thái mã, không mở production slot, không thêm PR khi #163 đang xử lý. Chỉ trình PR tài liệu/thực thi theo slot hiện hữu, L-09 đúng HEAD và Owner merge.

## 6. Ảnh hưởng tệp kiến trúc

Bổ sung B.5 trong ARCHITECTURE.md, một chỉ dẫn đọc trong BOOT.md và dòng chỉ mục ADR. Không thay phần C lịch sử. Bản chuẩn bị không phải architecture ACCEPTED; không thay LAWS, policy, state hay mã. Điều phối theo #148 và xác minh trạng thái trước mỗi lần tiếp tục.
