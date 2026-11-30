# Đối chứng AI và các giả thuyết kiến trúc đầu tư

Ngày: 2026-11-30. Trạng thái: **đề cương nghiên cứu; chưa có kết quả đối chứng**.

Tài liệu này định nghĩa những gì cần đo trước khi kết luận kiến trúc tốt hơn một
AI độc lập hoặc tạo lợi thế đầu tư. Không có thí nghiệm ChatGPT, Gemini, Claude
hay giao dịch ngoài mẫu nào được thực hiện và báo cáo trong tài liệu này.
Kiểm thử phần mềm không thay thế kiểm chứng hiệu quả kinh tế.

## 1. Phạm vi của tuyên bố

AI đã có thành tựu nghiên cứu đáng kể. OpenAI công bố ngày 08/09/2026 một lời
giải cho bài toán Navier–Stokes, kèm bản hình thức hóa Lean; công bố cũng nói rõ
hệ thống nội bộ dùng cho kết quả mạnh hơn đáng kể GPT-6 Astra [1]. Đây là thông
tin do bên tạo hệ thống công bố, không phải kết quả kiểm chứng toán học của dự
án này hay xác nhận một giải thưởng.

Từ thành tựu đó không suy ra rằng mọi mô hình đang phát hành biết toàn bộ tri
thức, có dữ liệu doanh nghiệp cập nhật, hoặc chọn cổ phiếu sinh lời vượt trội.
Một kết quả toán học, chất lượng nghiên cứu tài chính và hiệu quả đầu tư là ba
đối tượng kiểm chứng khác nhau.

Phân biệt rõ các mức kết luận:

| Mức | Chứng cứ cần có | Chưa được suy ra |
| --- | --- | --- |
| Tính toán đúng | Kiểm thử dữ liệu, công thức, đơn vị, thời gian và trạng thái | Hệ số có ý nghĩa kinh tế hoặc dự báo đúng |
| Nghiên cứu tốt hơn | Đối chứng cùng nguồn lực, tập câu hỏi khóa trước, chấm độc lập | Danh mục tạo alpha |
| Quyết định đầu tư tốt hơn | Kết quả ngoài mẫu sau chi phí, phù hợp rủi ro và có độ bất định | Bảo đảm thành tích tương lai |
| Vận hành an toàn theo thiết kế | Đối soát, giới hạn, kiểm soát thay đổi và xử lý lỗi | Không bao giờ mất tiền |

## 2. Những thành phần đã có tiền lệ

FinRobot đã mô tả các agent chuyên môn tài chính, dữ liệu, công cụ và nhiều mô
hình nền [3]. TradingAgents tổ chức phân tích cơ bản, kỹ thuật, cảm xúc, tranh
luận mua/bán và quản trị rủi ro [4]. FinMem có bộ nhớ phân tầng cho agent đầu tư
[5]. FinCon kết hợp cấu trúc quản lý–phân tích, phản tỉnh và cập nhật niềm tin
đầu tư [6].

Vì vậy, tăng số agent, đặt tên các chuyên gia hoặc bổ sung bộ nhớ không đủ để
khẳng định tính mới. Dự án không tuyên bố "đầu tiên trên thế giới". Các thành
phần dưới đây là giả thuyết thiết kế cần phép thử loại bỏ, không phải lợi thế
tài chính đã được xác nhận.

## 3. Bốn giả thuyết có thể kiểm chứng

### H1. Truyền dẫn vĩ mô có cấu trúc giúp phân tích doanh nghiệp

Mô tả đường truyền từ cú sốc và phần bất ngờ của thông tin đến nhu cầu, chi phí
đầu vào, tỷ giá, tín dụng; từ đó đến doanh thu, lợi nhuận, vốn lưu động, nợ và
dòng tiền doanh nghiệp. Mỗi quan hệ phải có đơn vị, độ trễ, cơ chế giải thích,
nguồn và phạm vi áp dụng.

**Phép thử:** so phiên bản có mô hình truyền dẫn với phiên bản chỉ có số liệu
doanh nghiệp và bình luận vĩ mô, trên cùng tập sự kiện đã khóa trước. Đo sai số
của các biến tài chính trung gian và giá trị gia tăng của quyết định sau chi phí.

**Điều kiện bác bỏ:** không cải thiện ngoài mẫu; lợi ích chỉ xuất hiện khi nhìn
trước số liệu công bố; hoặc nhạy đến mức một thay đổi nhỏ trong hệ số đảo kết
luận mà hệ thống không phản ánh bất định.

Đồ thị có hướng do người hoặc LLM đề xuất không tự xác lập quan hệ nhân quả.
Quan hệ đồng biến và một cơ chế hợp lý chưa đủ để nhận diện hiệu ứng can thiệp.

### H2. Kỳ vọng hàm ý trong giá hữu ích hơn một giá mục tiêu duy nhất

Reverse DCF đặt câu hỏi: với giá hiện tại và giả định công khai, những tổ hợp
tăng trưởng, biên lợi nhuận, tái đầu tư và chi phí vốn nào giải thích được giá?
Sau đó đối chiếu các tổ hợp đó với dữ kiện doanh nghiệp và kịch bản vĩ mô.

**Phép thử:** so lựa chọn dựa trên khoảng cách kỳ vọng với DCF thông thường và
quy tắc định giá đơn giản, cùng universe, kỳ hạn và giới hạn rủi ro.

**Điều kiện bác bỏ:** không tạo giá trị gia tăng ổn định ngoài mẫu, hoặc kết quả
phụ thuộc một giả định chiết khấu không có căn cứ.

Một mức giá không xác định duy nhất tất cả tham số DCF. Đầu ra phải công khai
tham số nào cố định, tham số nào được giải và độ nhạy; không gọi một nghiệm
điều kiện là niềm tin chắc chắn của toàn thị trường.

### H3. Bộ nhớ theo cơ chế kinh tế giảm lỗi lặp lại

Lưu cả quyết định mua, bán, giữ, chờ và cơ hội bỏ lỡ. Hồ sơ cần chứa dữ kiện có
sẵn lúc quyết định, giả định, điều kiện phủ định, kết quả xảy ra sau đó và phân
loại nguyên nhân sai. Truy xuất theo cơ chế như nợ ngoại tệ, chu kỳ tồn kho,
rủi ro tái cấp vốn hoặc khả năng chuyển giá, thay vì chỉ theo tên cổ phiếu.

**Phép thử:** so bộ nhớ theo cơ chế với không bộ nhớ, bộ nhớ từ khóa và các hồ
sơ đối chứng được chọn theo quy tắc khóa trước.

**Điều kiện bác bỏ:** không giảm lỗi tái diễn, chỉ kể lại được câu chuyện quá
khứ, hoặc làm tăng quyết định sai do so sánh những bối cảnh khác nhau.

Không đưa kết quả tương lai vào bộ nhớ lịch sử. Hồ sơ sửa sai được ghi phiên
bản; không xóa quyết định thất bại để làm đẹp thành tích.

### H4. Giá trị thông tin giúp quyết định khi nào nên chờ

Xếp hạng thông tin cần lấy thêm theo khả năng thay đổi quyết định: lịch trả nợ,
chất lượng khoản phải thu, sự kiện sắp công bố, độ nhạy lợi nhuận hoặc thanh
khoản. So lợi ích kỳ vọng từ quyết định tốt hơn với chi phí thu thập và trì hoãn.

**Phép thử:** cùng ngân sách thu thập thông tin, so cơ chế này với lịch đọc cố
định hoặc quy tắc ưu tiên đơn giản. Ghi cả lợi ích tránh quyết định xấu và chi
phí cơ hội khi chờ.

**Điều kiện bác bỏ:** không cải thiện chất lượng quyết định, tốn thêm nguồn lực
mà không có lợi ích, hoặc hệ thống không nêu được điều kiện chấm dứt chờ.

Khi chưa hiệu chỉnh được xác suất, dùng xếp hạng hoặc khoảng bất định. Không
tạo độ chính xác giả cho giá trị thông tin.

## 4. Hợp đồng của module kịch bản hiện tại

`decision_support/scenarios.py` là bộ tính tuyến tính có điều kiện bằng thư
viện chuẩn Python, không gọi LLM, không ước lượng hệ số từ dữ liệu thị trường
và không tự đặt xác suất. Nó cung cấp nền để kiểm tra số học của H1; nó chưa
kiểm chứng H1 hay triển khai một mô hình nhân quả đã được nhận diện.

`TransmissionEdge` khai báo `source`, `target`, `coefficient`, `input_unit`,
`output_unit`, `lag_days`, `mechanism`, `evidence_refs`. Trạng thái cố định là
`ASSUMPTION`. Hệ số có đơn vị đầu ra chia đơn vị đầu vào. Nhãn đơn vị do kịch
bản khai báo, phải không rỗng và khớp chính xác tại từng biến; module không có
từ điển chuyển đổi và không tự coi phần trăm, điểm phần trăm hoặc tỷ lệ là một.

`propagate(shocks, edges, horizon_days)` nhận shock theo dạng
`{"ten_bien": {"value": 1.0, "unit": "percentage_points"}}`. Mỗi gốc của đồ
thị phải có shock; shock thừa, nguồn thiếu hoặc shock đồng thời là đích nội sinh
đều bị từ chối để tránh bỏ sót hoặc cộng hai lần không rõ nghĩa.

Các kiểm tra bao gồm giá trị hữu hạn, loại bỏ boolean giả số, nhãn đơn vị khớp,
độ trễ không âm, cạnh lặp, cạnh tự nối và chu trình. Độ trễ được cộng trên toàn
đường truyền. Hai cạnh mỗi cạnh 20 ngày không thể tạo tác động cuối cùng trong
kịch bản 30 ngày. Đường đến đúng ngày cuối được tính vào kết quả.

Đầu ra có đóng góp của từng đường, cơ chế và nguồn tương ứng, tác động cộng
gộp theo biến, cùng các đường bị dừng do vượt kỳ hạn. Các đường hội tụ giữ độ
trễ riêng; tác động đến sớm không kéo tác động đến muộn vào một đích phía sau.
Kết quả không chứa mức nền của biến, nên không được đọc một mức thay đổi doanh
thu thành chính doanh thu của doanh nghiệp.

Cộng đường truyền là một **giả định cộng tuyến tính có điều kiện**. Hai đường
khác nhau về mặt đồ thị chưa chứng minh hai cơ chế kinh tế độc lập. Người tạo
kịch bản phải kiểm tra phơi nhiễm chồng lặp. Module không mô hình hóa tương tác,
phản hồi, tác động lan theo thời gian liên tục hoặc biến đổi chế độ thị trường.
Nó giới hạn 10.000 đường được xét để từ chối đồ thị tổ hợp quá lớn, thay vì trả
một kết quả cắt bớt mà không thông báo.

Nguồn được ghi trong `evidence_refs` là dấu vết giải thích, không phải xác nhận
tự động nguồn đã được thẩm định hay hệ số đã được ước lượng. Ví dụ và kiểm thử
dùng nhãn `SYNTHETIC:` là dữ liệu giả định, không phải chứng cứ đầu tư thực tế.

## 5. Đối chứng công bằng với AI độc lập

Một nghiên cứu về scaling agent đã kiểm soát công cụ, prompt và compute trên
260 cấu hình; kết quả thay đổi đáng kể theo loại tác vụ. Multiagent cải thiện
tác vụ tài chính có thể phân rã nhưng làm giảm hiệu quả ở một số tác vụ tuần tự
[2]. Đây là kết quả benchmark, không phải tỷ lệ lợi nhuận chứng khoán.

### Các nhánh thử nghiệm

| Nhánh | Nội dung | Câu hỏi trả lời |
| --- | --- | --- |
| A — AI độc lập mạnh | Một agent, cùng mô hình nền, dữ liệu và công cụ cơ sở; được lập kế hoạch và tự kiểm tra | Hệ thống có hơn một đối chứng đủ mạnh không? |
| B — Hệ thống đầy đủ | Cấu hình các thành phần đã được triển khai và khóa trước | Hiệu quả tổng thể là bao nhiêu? |
| C — Loại bỏ từng phần | B bỏ lần lượt truyền dẫn, reverse DCF, bộ nhớ hoặc chọn thông tin khi phần tương ứng tồn tại | Thành phần nào tạo giá trị, thành phần nào chỉ tăng chi phí? |
| D — Quy tắc đơn giản | Benchmark phù hợp và chiến lược định lượng xác định trước | Lợi ích có vượt giải pháp dễ duy trì không? |

Không dùng một câu hỏi ngắn cho A rồi cấp cho B dữ liệu riêng, nhiều lượt gọi
và thời gian lớn hơn mà gọi đó là ưu thế kiến trúc. Nếu B có dữ liệu hoặc công
cụ bổ sung, phải gọi đúng đây là phép thử cả hệ thống và đo thêm tác động riêng
của các nguồn lực bổ sung.

### Những điều phải khóa trước khi chạy

1. Cùng snapshot dữ liệu đúng thời điểm, quyền truy xuất và công cụ cơ sở.
2. Cùng model/version và cấu hình suy luận khi muốn cô lập tác động kiến trúc.
3. Cùng giới hạn tổng tài nguyên và thời gian. Báo số token, lượt công cụ, chi
   phí tiền, độ trễ và mức sử dụng thực tế; token bằng nhau chưa chắc compute
   hoặc giá bằng nhau giữa các nhà cung cấp.
4. Universe, kỳ hạn, tác vụ, tiêu chí chấm, luật dừng, số lần lặp và ngân sách
   thử cấu hình. Giữ lịch sử thử thất bại, không chỉ phiên bản thắng.
5. Dữ kiện nguồn có thời điểm công bố và nhận; câu trả lời được ghi trước kết
   quả. Model có thể nhớ tương lai của dữ liệu lịch sử nên backtest LLM cần
   đánh giá contamination và thử nghiệm tiến về trước [8].
6. Chấm ẩn danh theo rubric bởi người độc lập khi cần chuyên môn. Không dùng
   chính agent đề xuất làm người chấm duy nhất. Các cộng tác viên cùng mô hình
   hoặc cùng nhà cung cấp không được gọi là những AI độc lập đã xác nhận.

Nếu mục tiêu là so nhiều nhà cung cấp, ghi rõ đó là phép thử khác: khóa phiên
bản của từng nhà cung cấp, dữ liệu, ngân sách và lịch chạy; lưu câu trả lời thật.
Không gán kết quả cho một AI chưa được gọi trong thí nghiệm.

## 6. Tiêu chí kết luận và các cổng bằng chứng

**Chất lượng nghiên cứu:** đo độ đúng dữ kiện/đơn vị, dẫn nguồn đúng, suy luận
có thể kiểm tra, độ hiệu chỉnh và khả năng từ chối khi thiếu dữ liệu. Đo thêm
chi phí, độ trễ và lỗi nghiêm trọng. Không lấy độ dài báo cáo hoặc đồng thuận
giữa agent làm điểm năng lực.

**Hiệu quả đầu tư:** chốt benchmark phù hợp trước khi xem kết quả; cùng cách
xử lý cổ tức và cùng giả định chi phí. Báo lợi nhuận ròng, mức giảm tài sản,
rủi ro đuôi, vòng quay, thanh khoản, khả năng khớp và bất định. Dùng khoảng tin
cậy phù hợp phụ thuộc thời gian; không coi các quan sát chồng lấn là độc lập.
Nhiều lần thử chiến lược cần kiểm soát thiên lệch chọn lọc; DSR là một phương
pháp tham khảo cho Sharpe và multiple testing, không phải chứng nhận alpha [7].

Lộ trình bằng chứng:

1. Dữ liệu và phép tính tái lập được, các đầu vào sai bị chặn.
2. Kiểm tra ngoài mẫu theo thời gian, đánh giá độ nhạy và các phần bị loại bỏ.
3. Forward paper ghi nhận trước sự kiện và đối chiếu khả năng thực thi.
4. Chỉ cân nhắc vận hành vốn giới hạn theo quyết định và cổng quản trị áp dụng.

Một mốc phát triển phần mềm 30, 60 hay 90 ngày không phải thời gian đủ để chứng
minh chiến lược kỳ hạn 6–12 tháng. Paper trading kiểm tra được nhiều lỗi vận
hành nhưng không xác nhận đầy đủ market impact của vốn thật. Khi không đạt
ngưỡng khóa trước, kết luận là chưa có bằng chứng ưu thế; không đổi thước đo sau
khi biết kết quả để tạo một kết luận thắng.

## Nguồn tham khảo

[1] OpenAI. *On the Navier–Stokes Millennium Prize Problem*. 08/09/2026.
https://openai.com/index/navier-stokes-solution/

[2] Kim và cộng sự. *Towards a Science of Scaling Agent Systems*. arXiv
2512.08296, v3 ngày 08/04/2026. Bản v3 nêu 260 cấu hình và sáu benchmark; không
trộn số liệu này với bài blog mô tả phiên bản cũ.
https://arxiv.org/abs/2512.08296v3

[3] Yang và cộng sự. *FinRobot: An Open-Source AI Agent Platform for Financial
Applications using Large Language Models*. 23/05/2024; v2 ngày 27/05/2024.
https://arxiv.org/abs/2405.14767v2

[4] Xiao và cộng sự. *TradingAgents: Multi-Agents LLM Financial Trading
Framework*. 28/12/2024; v7 ngày 03/06/2025.
https://arxiv.org/abs/2412.20138v7

[5] Yu và cộng sự. *FinMem: A Performance-Enhanced LLM Trading Agent with
Layered Memory and Character Design*. 23/11/2023; v2 ngày 03/12/2023.
https://arxiv.org/abs/2311.13743v2

[6] Yu và cộng sự. *FinCon: A Synthesized LLM Multi-Agent System with Conceptual
Verbal Reinforcement for Enhanced Financial Decision Making*. 09/07/2024;
v3 ngày 07/11/2024.
https://arxiv.org/abs/2407.06567v3

[7] Bailey và López de Prado. *The Deflated Sharpe Ratio: Correcting for
Selection Bias, Backtest Overfitting and Non-Normality*. 31/07/2014.
https://papers.ssrn.com/sol3/papers.cfm?abstract_id=2460551

[8] Gao, Jiang và Yan. *Detecting Lookahead Bias in LLM Forecasts*. arXiv
2512.23847, v2 ngày 12/06/2026; preprint.
https://arxiv.org/abs/2512.23847v2

Các nguồn về hệ thống tài chính mô tả phương pháp và thực nghiệm của tác giả.
Chúng không xác nhận hiệu quả ngoài mẫu, mức rủi ro hay tính tuân thủ của dự án
này. Các giả thuyết H1–H4 là đề xuất nghiên cứu ở đây, không phải kết luận được
các tài liệu đó bảo đảm.
