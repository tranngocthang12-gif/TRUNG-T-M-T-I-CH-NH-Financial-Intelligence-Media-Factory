# ADR-0030: Năng lực hỗ trợ quyết định đầu tư có điều kiện

- Ngày: 2026-11-30
- Trạng thái quyết định: **ACCEPTED — 30/11/2026, PR #147 đã qua CI, L-09 và Owner gộp**.
- Mức kiểm chứng phần mềm của làn mới: **IMPLEMENTED_NOT_VALIDATED**. Có mã và kiểm thử kỹ thuật không đồng nghĩa đã kiểm chứng hiệu quả đầu tư.
- Người đề xuất/thi công bản sửa: ChatGPT (OpenAI), theo ủy quyền kiến trúc trong phiên làm việc ngày 30/11/2026.
- Phản biện nội bộ: các tác tử cùng nhà cung cấp chỉ được ghi là nội bộ; không thay người chấm L-09.
- Người chấm khác nhà cung cấp: Grok (xAI) vòng 1 SỬA TRƯỚC trên `0aa06a0461221fd001cea19964841af36d13292f`; Gemini (Google) GỘP ĐƯỢC trên `5f7597acbba12c269ee2376b303ebe1772cbadb7`, [bản chấm](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/pull/147#issuecomment-7284159908). Gemini dùng MD_REVIEW và kiểm thử độc lập module trích xuất, không tự chạy toàn bộ suite.
- Owner duyệt/gộp: **ACCEPTED** theo [PR #147](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/pull/147), Gemini (Google) GỘP ĐƯỢC đúng `5f7597acbba12c269ee2376b303ebe1772cbadb7`, [CI 46453369633](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/actions/runs/46453369633), [L-09 46458327205](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/actions/runs/46458327205), Owner gộp 23:08 VN 30/11/2026, main `6e1e46eccb180e296d9c85c6d19ddade00b790ef`. Tree main và HEAD đã chấm trùng `484ed0bc19cefea3ded689b62cfef2af3f897141`. Không áp bản chấm này cho commit thay đổi sau.

## 1. Quyết định và phạm vi ủy quyền

Owner đã giao quyền thiết kế, xây dựng và sửa luật theo mục tiêu hệ thống hỗ trợ đầu tư tốt hơn việc chỉ hỏi một AI; đồng thời yêu cầu phản biện mục tiêu đó và soát lại kinh nghiệm từ sách. Quyền này bao gồm sửa mã, tài liệu, luật trong nhánh phát triển và chuẩn bị thay đổi có thể kiểm tra. Không cần hỏi lại từng bước thuận nghịch thuộc phạm vi đã giao.

Ủy quyền này không tự mở tiền thật, API trả phí, công bố khuyến nghị cho công chúng, dữ liệu riêng của Owner, sửa `SAFETY_STATE.yaml`, thay ruleset hoặc bỏ phản biện L-09. Các hành động đó không thuộc lần triển khai này. Bản sửa có hiệu lực quản trị trên `main` khi được chấp thuận và gộp; trước đó là bản đề xuất có mã để review.

Mở làn **`decision_support`** riêng cho nghiên cứu và quyết định trên giấy. Làn này được tính giá trị theo kịch bản, xem xét cổ phiếu và đưa ra điều kiện mua, bán hoặc chờ, có nguồn, giả định, thời hạn và cổng rủi ro. Kết quả cho mã thật được giao riêng cho Owner; kho công khai chỉ chứa mã, chính sách và ví dụ tổng hợp. Không coi nhãn paper là quyền công bố tư vấn đại chúng.

Mục tiêu «tốt hơn AI độc lập» là giả thuyết phải đo theo nhiệm vụ, đối chứng và ngân sách đã khóa. ADR này không tuyên bố lợi nhuận vượt thị trường, khả năng luôn chọn đúng thời điểm, ưu thế hơn mọi con người, hay tính mới chưa từng có trên thế giới.

## 2. Hai làn và ranh giới bảo toàn

| Làn | Được làm | Giới hạn và bằng chứng |
|---|---|---|
| Hồ sơ/đo lường đã khóa | Tiếp tục quy trình `tools/hoso/`, hậu kiểm hồ sơ đã giao, tiếp nhận và phân định đúng giao thức Ledger/ADR-0024 | Không thêm khuyến nghị hay giá trị vào Mục 8 cũ; không đổi câu hỏi, prompt B, cách chấm, dấu nhận, bản niêm phong hay số liệu lịch sử |
| `decision_support` | Xây và kiểm thử dữ kiện có kiểu, định giá kịch bản, truyền dẫn kinh tế, áp dụng bài học có điều kiện, quyết định giấy và phủ quyết rủi ro | Nhãn IMPLEMENTED_NOT_VALIDATED; chưa được dùng để tự tuyên bố hiệu quả; đầu ra mới không tự trở thành hồ sơ ĐẠT theo `tools/hoso/` hay một dòng hợp lệ trong Ledger |

Một hồ sơ cũ có thể được đọc làm đầu vào nếu đúng quyền, nguồn và thời điểm, nhưng đầu ra mới phải có mã phiên bản và dấu thời gian riêng. Không ghi đè bản đã giao để tạo thành tích tốt hơn. Cổng năm điều kiện của ADR-0026 vẫn được chấm đúng trên các hồ sơ đã khóa, không tuyên bố nó đã mở chỉ vì có ADR mới.

Máy nghiên cứu giá cũ trong `engine/` và `research/` tiếp tục bị khóa: `research.trials_per_cycle = 0`, không chạy thử tay để vượt khóa. `ledger.engine_forecasts = closed`. FWD-001, thang vốn, Media, quyền giao dịch thật và API trả phí không được mở lại.

## 3. Những quy định được thay thế trong đúng làn mới

Các ADR cũ được giữ nguyên làm lịch sử. Bảng dưới là phạm vi thay thế; phần không nêu trong bảng tiếp tục áp dụng theo phạm vi của nó.

| Quy định cũ | Thay thế cho `decision_support` | Phần giữ nguyên |
|---|---|---|
| ADR-0019 QĐ-P1, P4, P5, P8, P13: không đo ưu thế, giá chỉ mô tả, không định giá/hành động, các quy tắc quyết định chỉ do Owner viết | Cho phép thiết kế phép đo ưu thế có đối chứng, định giá kịch bản và quy tắc quyết định giấy minh bạch | Owner quyết định việc dùng vốn thật; không thay hồ sơ cũ hoặc tự mở công tắc tiền |
| ADR-0019 QĐ-P15, ADR-0010 và chỉ dẫn ghế cũ: giao cố định một hãng làm kiến trúc/thi công | Phân công kiến trúc và thi công theo ủy quyền hiện tại; có thể dùng tác tử để chia việc | Không đổi nguồn gốc nhà cung cấp; không dùng tác tử cùng hãng để vượt L-09 |
| ADR-0020 QĐ-H1/H3/H8 và Mục 8 của mẫu hồ sơ: ghế/phạm vi cũ và chưa định giá | Làn mới có cấu trúc đầu ra riêng | Toàn bộ mẫu, máy kiểm, niêm phong và nghĩa của phiếu ĐẠT cũ không đổi |
| ADR-0023, ADR-0025 QĐ-L4: chỉ bảng phơi nhiễm mô tả, chưa dùng khoảng cách kỳ vọng | Cho phép mô hình truyền dẫn theo giả định và kỳ vọng hàm ý từ giá | Không gọi mô hình giả định là quan hệ nhân quả đã xác định; không sửa Mục 9 cũ |
| ADR-0026 QĐ-B1 và B5: đóng phát triển năng lực mới, chỉ danh sách công việc đóng, không kết luận hành động/giá | Không dùng cổng hồ sơ cũ để cấm xây và kiểm thử làn mới đã được giao | Vẫn cần bằng chứng trước khi nâng mức tin cậy; năm điều kiện và hậu kiểm hồ sơ cũ được giữ nguyên |
| ADR-0027 QĐ-E2/E3/E4: sách chỉ để đọc cho tới khi mở cổng, không ứng dụng nhóm kỷ luật, chỉ thêm sách theo lệnh riêng | Được rà soát và dùng tri thức nền/bài học làm giả thuyết, câu hỏi và ràng buộc nghiên cứu trong làn mới | NHỚ không thành CÓ TRANG; biết câu chuyện không thành bằng chứng hiệu quả; giữ nguồn, bản quyền và phản biện khi nâng cấp |
| ADR-0028: chỉ được chép ý kiến khuyến nghị của bên ngoài | Làn mới được tự tính và lập kết luận có điều kiện theo L-02 sửa đổi | Phiếu ý kiến bên ngoài vẫn giữ tác giả, ngày, nguồn và trạng thái ý kiến của bên ngoài |
| ADR-0029: chỉ soát sự cố tối đa mười mã do Owner chọn, không xếp hạng | Được thiết kế phương pháp sàng lọc/ranking nghiên cứu với tập mã và tiêu chí khóa trước | Phiếu sự cố cũ và nghĩa CÓ/KHÔNG THẤY/CHƯA KIỂM ĐƯỢC không thay; chưa có bằng chứng screening hiệu quả |
| L-02, L-05, L-07, L-09, L-10 | Sửa đúng các dòng trong `governance/LAWS.md` | L-01, L-03, L-04, L-06, L-08; tính bất biến của lịch sử; cổng L-09 hiện hành |

ADR-0024 và các giao thức cũ không bị sửa để tạo nhóm đối chứng mới. ADR-0005/0007 không được hiểu là lệnh cấm mọi mô hình truyền dẫn trong làn mới; kiến trúc engine kịch bản cũ và các cổng vốn không vì thế được hồi sinh. ADR-0015 đang đề xuất, các cấu phần FWD-001/SCN-001 đã dừng và các kiến trúc trong `ARCHIVE.md` không tự có hiệu lực trở lại.

## 4. Kiến trúc triển khai tối thiểu

Chỉ có một bản kiến trúc hợp nhất ở `architecture/ARCHITECTURE.md`. Làn mới dùng `decision_support/` và `governance/DECISION_POLICY.yaml`, không sửa schema hồ sơ cũ để giả vờ rằng máy cũ đã kiểm được nghĩa đầu tư.

| Thành phần | Hợp đồng cần giữ | Giới hạn phải công bố |
|---|---|---|
| Dữ kiện có kiểu | Đúng chủ thể, chỉ tiêu, kỳ, phạm vi báo cáo, đơn vị/tiền tệ, nguồn và thời điểm; phép tính tham chiếu đúng dữ kiện | Kiểm đúng kiểu/hash/địa chỉ không tự chứng minh rằng người trích đã hiểu đúng câu trong nguồn |
| Định giá theo kịch bản | Công thức có thể tái hiện; ghi rõ giả định tăng trưởng, biên, vốn, pha loãng, chiết khấu và đơn vị khi được sử dụng | Khoảng giá trị có điều kiện, không phải giá chắc chắn; bất định đầu vào không mất đi nhờ nhiều chữ số |
| Truyền dẫn kinh tế | Liên kết biến vĩ mô/ngành với lượng bán, giá bán, chi phí, vốn lưu động, tài trợ và giá trị; tách dữ kiện khỏi hệ số giả định | Mô phỏng cơ chế, chưa phải ước lượng quan hệ nhân quả được nhận dạng từ dữ liệu |
| Kỳ vọng hàm ý từ giá | Tìm giả định cần có để giải thích một giá quan sát dưới mô hình đã chọn | Có thể có nhiều bộ giả định cùng giải thích một giá; phần chưa có mã phải ghi chưa triển khai |
| Soát và áp dụng sách | Ghi bài học, cấp nguồn, điều kiện dùng, phản ví dụ, dữ kiện doanh nghiệp cần kiểm, phần đã áp dụng | Không huấn luyện lại kiến thức phổ thông chỉ để tạo cảm giác «AI đã học»; không coi uy tín tác giả là kiểm định lợi nhuận |
| Quyết định giấy và phủ quyết rủi ro | Kết quả có điều kiện, hạn dùng, lý do và điều kiện thay đổi; dữ kiện thiếu/sai hoặc rủi ro chặn phải được ưu tiên hơn đề xuất hấp dẫn | Không có quyền lệnh thật, không dùng vốn/vị thế riêng trong kho, không tự quảng bá hiệu quả |

Đây là hợp đồng kiến trúc và phạm vi triển khai tối thiểu, không xác nhận mọi thành phần đã được kiểm định kinh tế. Tài liệu/mã phải ghi rõ phần đã có và phần còn thiếu; unit test chỉ chứng minh hành vi được kiểm trong điều kiện test. Không dùng số schema, số tác tử hay số test làm số năng lực đã đạt.

Chính sách ban đầu:

```yaml
version: 1
mode: paper
capabilities:
  analysis: true
  book_application: true
  conditional_decisions: true
  legacy_research: false
  live_orders: false
  autonomous_spending: false
  public_recommendations: false
```

Quy tắc vòng phản biện: yêu cầu legacy trial dương phải có chính sách tường minh tại gốc mã và gốc dữ liệu nếu khác; không fallback sang config, không có cờ môi trường mở quyền. Case v2 dùng Fact cho toàn bộ đầu vào rủi ro/định giá và buộc evidence_ids phủ chúng; hạn phiếu lấy min của mọi hạn dữ liệu. Cổng ổn định DCF cho quyết định giấy tạm dùng spread tối thiểu 0,01 và tỷ trọng PV terminal tối đa 0,99; ngưỡng này chưa hiệu chỉnh và không thay công thức DCF thuần. Phiếu bị chặn không dùng để hành động. Các xác nhận nghĩa, thời điểm công bố và danh mục đầy đủ vẫn cần kiểm chứng nguồn.

Đây là quyền nghiên cứu trong làn mới, không phải thay thế `SAFETY_STATE.yaml`. Khi không nạp được chính sách, thiếu khóa bắt buộc, sai kiểu hoặc có xung đột với khóa an toàn thì không được tự mở quyền. Chỉ đổi YAML không đủ để hợp thức hóa việc chi tiền, đặt lệnh hay công bố. Lần triển khai này không gọi mô hình trả phí hay kết nối broker.

## 5. Sách và tri thức nền: dùng đúng, không học lại hình thức

Tri thức mô hình đã biết được dùng làm điểm khởi đầu cho giả thuyết và câu hỏi. Việc cần xây thêm là dữ kiện riêng có thể truy xuất, công thức đúng đơn vị, phương pháp nhận ra khi bài học không còn phù hợp và cách học từ kết quả thật. Chép lại nhiều sách, tạo nhiều vai Buffett/Graham hoặc nhiều «hội đồng» không chứng minh hệ thống biết đầu tư.

Mỗi bài học đưa vào quyết định cần trả lời: nó nói điều gì; bản nguồn nào đã thực sự mở; tình huống nào phù hợp; điều gì sẽ bác bỏ; có mâu thuẫn với bài học khác không; dữ kiện nào của doanh nghiệp làm nó liên quan; đã ảnh hưởng bước tính/quy tắc nào. Bài học NHỚ phải giữ nhãn NHỚ, có thể sinh câu hỏi nhưng không làm chứng cứ thực nghiệm độc lập. Không nâng thành CÓ TRANG từ tên sách, số trang đoán hoặc trí nhớ mô hình. Quy định bản quyền L-04 tiếp tục áp dụng.

Áp dụng một kinh nghiệm đã kiểm nguồn cũng chưa chứng minh nó sinh lợi tại thị trường, chu kỳ và mức giá hiện tại. Muốn kết luận tác dụng của phần sách phải có phép bỏ từng thành phần trong benchmark, tránh thay cả dữ kiện, prompt và ngân sách rồi quy công cho sách.

## 6. Cách kiểm chứng mục tiêu hơn AI độc lập

Gói này **chưa chạy một benchmark hiệu quả đầu tư mới**. Trước khi chạy phải khóa giao thức, tập câu hỏi, ngân sách, dữ liệu theo thời điểm, đối chứng, quy tắc thiếu dữ liệu và số lần thử. L-05/L-06 áp dụng; demo tổng hợp và unit test không được đổi tên thành thành tích đầu tư.

Ít nhất cần phân biệt các đối chứng sau trong thiết kế phép đo:

1. AI độc lập dùng theo cách thông thường, ghi rõ dữ liệu/công cụ/ngân sách thật được cấp. Kết quả chỉ so với cách dùng đó.
2. Cùng mô hình nền, cùng dữ kiện và công cụ, cùng ngân sách chi phí/thời gian; cho phép AI độc lập tự kiểm nhiều lượt tương xứng.
3. Hệ thống đầy đủ; và các bản bỏ riêng bộ nhớ, kinh nghiệm sách, nhiều tác tử, mô hình kinh tế hoặc cổng rủi ro để nhận diện phần đóng góp.

Chấm riêng độ đúng dữ kiện, dự báo/calibration, chất lượng từ chối và kết quả quyết định trên giấy sau phí/giả định khớp lệnh. Không suy từ Brier tốt hơn sang lợi nhuận tốt hơn. Quy tắc tránh nhìn trước, dữ liệu doanh nghiệp đã hủy niêm yết, thanh khoản, hành động doanh nghiệp, thời điểm công bố và chi phí phải được chỉ rõ nếu phép đo dùng lợi nhuận.

Tách người giữ đáp án/phân định khỏi người xây và khóa thời điểm trước khi thông tin có thể lộ. Báo mọi lần thử, trường hợp bị loại, khoảng bất định và hiệu quả theo nhóm nhiệm vụ; không chọn riêng giai đoạn thuận lợi. Nếu chưa đủ mẫu hoặc không hơn đối chứng thì báo chưa đủ bằng chứng/không có ưu thế. Không nâng nhãn hiệu quả chỉ nhờ review khác nhà cung cấp: review kiểm thiết kế và lỗi, không tạo kết quả kinh tế.

## 7. Cổng kỹ thuật và cổng sử dụng

- **Được phát triển:** theo ủy quyền hiện tại; được soạn luật, mã và kiểm thử thuận nghịch trên nhánh.
- **Được gộp:** CI cần thiết và review khác nhà cung cấp đúng commit theo L-09, Owner gộp theo L-10. Tác tử OpenAI chấm nhau chỉ là phản biện nội bộ. PR tự sửa luật không làm vô hiệu `pull_request_target` kiểm luật ở `main`.
- **Được thử tiến với dữ liệu thật:** dữ liệu có quyền sử dụng, giao thức khóa trước, nguồn gốc/thời điểm đầy đủ và đường ghi kết quả không làm thay Ledger đã khóa. Chưa có giao thức phù hợp thì chuẩn bị thiết kế, không tự chạy một thử nghiệm kinh tế rồi đăng ký sau.
- **Được nói đã có ưu thế:** phải qua phép đo tiến với đối chứng thích hợp, đủ bằng chứng theo giao thức; phạm vi kết luận không rộng hơn phép đo.
- **Được dùng tiền/công khai:** không mở ở ADR này. Các công tắc hiện có giữ nguyên.

Review bắt buộc kiểm cả sai nghĩa dữ kiện, sai đơn vị, dữ liệu lỗi thời, giả định định giá vô lý và xung đột chính sách. Ví dụ đối kháng quan trọng: cùng con số đúng nhưng đổi nhãn doanh thu thành lợi nhuận; sai chủ thể/kỳ; thiếu nguồn; giá trị không hữu hạn; một cổng rủi ro thất bại dù kịch bản cơ sở hấp dẫn. Không hạ giới hạn của `tools/hoso/` hoặc bộ quét đầu ra cũ để làm test xanh.

## 8. Điều kiện hoàn tác

1. Nếu làn mới có đường đặt lệnh thật, chi API hoặc công bố trái chính sách: dừng đường gọi đó ngay, khóa năng lực làn mới hoặc hoàn tác commit triển khai, giữ chứng cứ lỗi và toàn bộ lịch sử. Không đổi `SAFETY_STATE.yaml` để làm đường đó hợp lệ.
2. Nếu không nạp được chính sách, dữ kiện trọng yếu không đạt hợp đồng, hoặc cổng rủi ro bị bỏ qua: không phát hành quyết định đủ điều kiện cho trường hợp đó; sửa và tái hiện test trước khi mở lại.
3. Nếu chưa qua review/CI: không gộp và không tự ghi ACCEPTED. Nếu đã gộp rồi phát hiện mâu thuẫn scope: thêm ADR sửa/hoàn tác, không sửa ngược hồ sơ hay kết quả đã khóa.
4. Nếu phép đo tiến không cho thấy ưu thế, hoặc kết quả xấu hơn giới hạn đã đăng ký: hạ mức kết luận, ngừng quy tắc thua ở phạm vi đã đo và giữ đối chứng. Không đổi đề, đổi thước đo sau khi thấy kết quả để giữ nhãn «vượt AI».

Lần sửa này không buộc chờ 30 ngày để sửa lỗi. Khi có benchmark thật, mốc đọc và ngưỡng dừng phải được khóa trong chính giao thức benchmark trước khi thu kết quả; ADR này không bịa mốc hay kích thước mẫu từ dữ liệu chưa có.

## 9. Ảnh hưởng tới tài liệu và vận hành

Sửa L-02/L-05/L-07/L-09/L-10; cập nhật đầu `BOOT.md`, `ARCHITECTURE.md`, chỉ dẫn Project và hướng dẫn vận hành để phân biệt hai làn. Các phần v3.0 và ADR-0019–0029 trong kiến trúc được giữ làm lịch sử/phạm vi legacy, không dùng để phủ nhận ủy quyền làn mới hoặc hồi sinh engine cũ.

Không sửa `SAFETY_STATE.yaml`, cổng review, ruleset, sổ đã ghi, prompt B đã khóa, mẫu Mục 8 cũ hoặc hàm kiểm người phân định dùng chung. Các công tắc và test hiện có cần được kiểm tương thích; mọi khác biệt còn mở phải ghi trong PR, không giấu bằng cách bỏ test. `governance/DECISION_POLICY.yaml` điều khiển quyền làn mới và bổ sung khóa nghiên cứu legacy ở đường chạy/đăng ký thử; nó không cấp quyền cao hơn các giới hạn trên và không thay giao thức sổ cũ.
