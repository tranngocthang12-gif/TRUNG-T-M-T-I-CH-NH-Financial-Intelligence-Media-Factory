# ADR-0049 — Q07 chặn tăng vị thế khi đầu vào của thẻ mua bị bác, xung đột hoặc không kiểm tra được

**Đề xuất R2 ngày 18/12/2026 · PROPOSED / DESIGN_ONLY / NOT_IMPLEMENTED / NOT_VALIDATED / NO_BUILD**

ChatGPT (OpenAI) đề xuất cho V3 giả lập của #162. Chờ CI, L-09 trên đúng HEAD và Chủ sở hữu gộp. Nền phân tích [5dacc8c2](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/tree/5dacc8c2ca2e4f2b8ccf0e6a85195418aa198f71), cây `5553ec7134fd1d1af912b9bc61c712224f914f39`. Áp dụng [kiểm soát tác động](../../governance/LAWS.md#L28-L35) và [L-07, L-09, L-10](../../governance/LAWS.md#L71-L74). Phạm vi chuẩn bị tài liệu theo chỉ thị Chủ sở hữu ngày 18/12, giữ giới hạn [Q07](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/issues/148#issuecomment-7745130651) và tách [Q06](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/issues/148#issuecomment-7765360934).

## 1. Vấn đề và phạm vi thay đổi

Một số có thể được đọc đúng từng chữ số nhưng sai đơn vị. Trong [paper.py](../../decision_support/q0607/paper.py) dòng 262–269, 425–428, 465–481 và 515–546, Q07 đã có bốn ID và có thể đọc chín chiều của từng ID. Việc dùng chứng cứ để loại phương án thay thế và gộp riêng trạng thái chữ số chưa bảo đảm chặn trực tiếp mọi lời bác trên đầu vào chính. Đây là kết luận đọc tĩnh. Các cổng khác vẫn có thể chặn.

R2 thay phương án chỉ xét `VALUE_TOKEN` của bản nháp R1. Đề xuất bổ sung đúng một ngoại lệ bảo trì cho V3 trong giới hạn §4, bên cạnh phạm vi của [ADR-0039](ADR-0039-bao-tri-loi-native-co-chung-cu.md) §2. Không sửa Q06, thứ tự ghi hoặc hiệu lực chứng cứ của [ADR-0048](ADR-0048-bao-tri-thu-tu-ghi-q06.md) §3. Giữ D4, các STOP, V4, SR1, M2-C, B1, P2-A và cách ly lượt phục hồi B.

## 2. Quy tắc trước khi khóa V3

### 2.1. Đúng thẻ, đúng mốc, đúng bốn vai

Chỉ xét `card.action=BUY` của thẻ chính, kể cả khi một cổng cũ đã chặn. Số dư đã kiểm bằng 0 là mua mới, dương là mua thêm. Giữ số dư, không suy hành động từ lượng. Không thêm nhãn ADD. Không suy số dư thiếu bằng 0. Giữ nguyên K5 chặn trước V3, đường không tạo được thẻ và mọi hành động khác BUY.

Đọc theo vị trí trong `derived` trước khi gom tập. Các tên vai và thứ tự dưới đây là cố định.

| Vai | Vị trí của ID | Nguồn |
|---|---|---|
| `CFO` | `fcff_proxy.inputs[0]` | B03.20 |
| `CFI` | `fcff_proxy.inputs[1]` | B03.30 |
| `CASH` | `net_debt.inputs[0]` | B01.110 |
| `SHARES_OUT` | `shares.inputs[0]` | NOTE_SHARES.SHARES_OUT |

Dùng đúng bốn ID phiên bản khác nhau, đầy đủ, khớp vai đã chọn trong cùng lượt. Đọc một ảnh trạng thái Q06 tại `decision_at` trên cùng phần nhật ký đã khóa. Tái sử dụng ảnh đó cho kiểm phương án, tổng hợp và phủ quyết. Không tra lại kho sống để thay kết quả. Kiểm dạng trước khi lọc ID, đọc khóa hoặc xét tiền tố. Không đổi cách chọn nguồn, tính giá trị, tập phụ thuộc, giả thuyết hoặc cách đánh giá phương án hợp lệ. Phủ quyết bổ sung chỉ xét bốn vai trên, không quét cả `closure` để chặn.

### 2.2. Hợp đồng trạng thái đóng

Mỗi ID phải có đúng chín khóa theo [facts_v2.py](../../decision_support/q0607/facts_v2.py) dòng 41, 433–476 và [registry.py](../../decision_support/q0607/registry.py) dòng 23–29. Mỗi ô chỉ nhận hai trạng thái phủ quyết `CONTRADICTED`, `CONFLICTED`, một dạng chưa xác nhận của chính hàng đó, hoặc dạng xác nhận hợp lệ.

| Chiều | Chưa xác nhận hợp lệ | Phương thức trong dạng xác nhận |
|---|---|---|
| `ENTITY`, `LINE_ITEM`, `PERIOD`, `SCALE_UNIT`, `SCOPE`, `SIGN` | `UNCHECKED` | `INDEPENDENT_REEXTRACT`, `PAGE_REVIEW` |
| `VALUE_TOKEN` | `GAP_NL09_NOT_ACCEPTED` hoặc `AMBIGUOUS:NL09_UNSUPPORTED` | `INDEPENDENT_REEXTRACT`, `NL09_TOKEN`, `PAGE_REVIEW` |
| `AVAILABILITY` | `TIMESTAMPED_UNANCHORED` | `K3B_WITNESS` |
| `SOURCE_AUTHENTIC` | `UNCHECKED` | `SOURCE_SIGNATURE` |

Dạng xác nhận là `VERIFIED:` nối với một hay nhiều tên phương thức đúng hàng, duy nhất, xếp tăng theo thứ tự từ điển và nối bằng `+`. So nguyên chuỗi, đúng hoa thường, không sửa khoảng trắng. Tiền tố đơn thuần không đủ. Q06 quyết tư cách chứng cứ. Q07 kiểm dạng và sử dụng kết quả đó. Trạng thái chưa xác nhận hợp lệ tự nó không kích hoạt phủ quyết bổ sung và không cấp quyền kinh tế. Không đòi cả 36 ô được xác nhận.

### 2.3. Lý do và thứ tự bắt buộc

Giữ mọi kiểm tra độc lập, kể cả vòng xét phương án khi điều kiện cũ cho phép. Không dừng ở lỗi đầu. Giữ nguyên toàn bộ tiền tố lý do cũ theo thứ tự phát sinh. Sau đó nối hai nhóm vào `q06_gate.reasons` trước khi kết luận cổng.

1. Với mọi lời bác hoặc xung đột đọc được trên ID đã xác định, ghi đúng `BUY_INPUT_STATUS:<ID>:<chiều>:<trạng thái>`. Mỗi bộ khác nhau xuất hiện một lần, xếp tăng theo ID, chiều rồi trạng thái. Vẫn ghi nếu một ô hoặc vai khác hỏng. Chỉ dùng tên chiều trong §2.2.
2. Với mỗi vai không kiểm tra được, ghi đúng một lần `BUY_INPUT_STATUS_UNAVAILABLE:<vai>:<ID>` theo thứ tự §2.1. Dùng ID nguyên vẹn gồm 64 ký tự hex thường nếu xác định được duy nhất, nếu không dùng đúng `MISSING`. Áp dụng khi liên kết thiếu, sai vai, trùng ID (đánh dấu tất cả vai trùng), sai số phần tử (đánh dấu các vai của nhóm sai), ID vắng trong kho hoặc ảnh, bản đồ thiếu/thừa khóa, ô không đọc được hoặc sai dạng. Không gán lời bác cho ô hỏng, không lấy ô hỏng làm xác nhận để loại phương án, không điền trạng thái giả. Chỉ gắn lời bác với ID truy được về thẻ chính.

Đây là mã lý do của Q07, không thêm trạng thái Q06. Nếu có BUY và đủ dữ liệu lập hồ sơ an toàn, phải chặn theo §2.4 khi ít nhất một nhóm có mục. Nếu lỗi đã ngăn tạo thẻ, giữ đường dừng gốc. Nếu không thể lập hồ sơ an toàn, không phát hành quyết định đủ điều kiện, không bịa thẻ, không bắt ngoại lệ bao trùm. Phân biệt lỗi phòng vệ được gây ra để kiểm với đường chuẩn. Nếu đầu vào hợp lệ của kho chuẩn dẫn tới nhóm 2 hoặc thiếu khả năng ghi nhận an toàn, dừng nghiệm thu tại bước phát hiện, gồm cả trước BUILD khi khóa điều kiện. Chỉ xử lý tiếp bằng quyết định riêng.

### 2.4. Bản ghi khi có lý do mới

Đối chiếu trên cùng đầu vào và cùng lịch sử. Trên đường chuẩn, ngoài các thay đổi bắt buộc dưới đây và dấu phiên bản tại §2.5, giữ nguyên từng trường của thân V3, kể cả kiểu và thứ tự danh sách. Khi dữ liệu hỏng khiến nền không trả bản ghi, chỉ kiểm bất biến quan sát được và quy tắc phòng vệ, không dựng bản nền giả.

| Trường | Kết quả trước lần tính `lock_sha256` đầu tiên |
|---|---|
| `q06_gate` | `status=BLOCKED` và `reasons` theo §2.3. Giữ `notes`, số phương án, độ phủ, chứng cứ và các chẩn đoán gốc. |
| `q06_gate.value_token` | Trên đầu vào chuẩn, giữ nhãn tổng hợp gốc. Chỉ `VERIFIED_ALL_INPUTS` khi đủ bốn liên kết duy nhất và cả bốn `VALUE_TOKEN` được xác nhận đúng dạng. Trong các trường hợp còn lại dùng nhãn gộp cũ `GAP_NL09_NOT_ACCEPTED`. Nhãn gộp không xác định nguyên nhân, tư cách từng checker hay tình trạng tám chiều khác. |
| `display` | Đặt `value_range_conditional=None`. Giữ `point_estimate_certain=False` và `basis`. Giữ nguyên toàn bộ `card`, kể cả khoảng giá trị và lượng thô để kiểm toán. Không dùng chúng hay ghi chú về độ bền làm kết luận có hiệu lực. |
| Quyền và lượng | `intent=NEEDS_REVIEW`, `qualified=False`, `eligible_quantity` là số nguyên 0. Giữ `authority` chế độ giấy, cả hai quyền thực thi đều False. |
| `vetoes` | Theo công thức gốc, đúng một `DATA_QUALITY`, kế đến `RISK` khi và chỉ khi `card.risk_gate` khác `PASS`, cuối cùng `POLICY_PAPER_ONLY`. |
| `outcome_spec` | Khóa luôn hiện diện. Nếu nền có điều khoản, giữ cấu trúc, tập khóa, kiểu và giá trị của mọi trường khác, chỉ đặt `quantity` là số nguyên 0. Nếu nền có `None` hợp lệ, giữ `None` và nguyên lý do cũ. Không xóa điều khoản. |

Mỗi trường lượng phải đặt về 0 ở trên đều phải có kiểu số nguyên, loại `False`, `0.0`, chuỗi và `None`. Không sửa sau khóa. Khi không có lý do mới, giữ nguyên hành vi, kể cả khi cổng cũ tự chặn. Không biến điều kiện này thành quyền mua.

### 2.5. Dấu, nơi nhận và hậu kiểm

Ghi đúng `running_code_pins` của phiên bản đang chạy. Trong gói q0607 chỉ dấu `paper.py` được đổi khi thi công. Đối chiếu riêng dấu do bên gọi cung cấp trong `code_pins` nếu chúng phản ánh đúng thay đổi này. Giữ `evaluator_pin`, `policy_pin` và định danh bộ chuyển đổi. Tính lại khóa từ thân thực tế, cả với đối chứng, và truy mọi dấu phụ thuộc. Kiểm thân ngay trước băm, bản trả, bản ghi sổ khi `log=True`, cùng dấu và điều khoản phản chiếu qua [Slice](../../decision_support/q05q07_slice.py) dòng 478–504.

Khi phủ quyết mới kích hoạt, Slice có V3 phải phản chiếu đúng ý định, tư cách, cổng, lý do, điều khoản và khóa V3. Kết quả là `NOT_QUALIFIED`, có `V3_NOT_QUALIFIED`, không tạo khóa giả thuyết mới hoặc xóa khóa cũ. Không tạo vị thế, lợi suất hay bài học sinh lời từ phần tăng bị chặn. Bảo toàn hậu kiểm chẩn đoán. Phân biệt tư cách kiểm hồ sơ V3 trực tiếp với tư cách tăng vị thế. Thiếu trường ở bản tóm tắt thì phải kiểm V3 gốc.

## 3. Điều kiện bác bỏ và giới hạn kinh tế

| Phép kiểm cần khóa trước mã | Bác hoặc dừng khi |
|---|---|
| M11, P1, DQ05_05, A43_05 và trường hợp chỉ chưa xác nhận hợp lệ | Chặn tràn mọi BUY, mất ca dương kỹ thuật hoặc cấp quyền từ nhãn gộp. |
| Bốn vai, chín chiều, hai trạng thái phủ quyết, số dư bằng 0 và dương | Còn lượng tăng ở bất kỳ nơi dùng nào, sai ID hoặc chiều, không chặn khi chỉ đơn vị bị bác dù chữ số được xác nhận. |
| Nhiều lời bác, lẫn ô hỏng và phủ quyết cũ, kể cả R07 | Mất lý do, sai thứ tự, lặp, bỏ kiểm phương án hoặc xóa chẩn đoán độc lập. |
| Sai phiên bản, sau mốc, ngoài bốn vai | Thêm lý do mới vô căn cứ hoặc làm mất tác động hợp lệ của cổng cũ. |
| Thiếu liên kết, khóa, phương thức sai, chuỗi sai dạng | Lọt lượng tăng, nhầm với lời bác, lọt xác nhận giả hoặc báo ca gây lỗi là đường chuẩn. |
| Giữ, chờ, giảm, thoát, không có thẻ, K5 chặn | Đổi hành vi gốc, bán do thiếu chứng cứ mua hoặc tự mở quyền thực hiện. |
| Cùng giờ khai và đăng ký | Nếu thứ tự Q06 làm sai trạng thái, dừng kết luận phụ thuộc. Cùng quyết định chưa chứng minh đúng lý do. |
| Khóa, sổ, phát lại, hậu kiểm | Sửa sau khóa, sai thân hay dấu, mất điều khoản. Thiếu quan sát hoặc chưa chứng minh đường gọi thì ghi chưa đo được. |

Theo [L-02](../../governance/LAWS.md) và [B.6.1](../ARCHITECTURE.md), M11 và P1 chỉ là đối chứng kỹ thuật. Lượng tăng từ P1 được công nhận về kinh tế vẫn bằng 0. Chưa đo được từ chối oan về kinh tế. Không xác nhận căn cứ HOLD hay REDUCE phụ thuộc vào định giá bị bác. Giữ riêng cảnh báo hạn mức độc lập và quyền bán. Mất cảnh báo khi định giá lỗi, tính sức mua, phí, thanh toán và Q13 nằm ngoài phạm vi. K2 chờ, Q08 W2 BLOCKED. Không nối #162 với #163, không mở REAL/PIT hoặc DvP.

## 4. Trần tệp và bảo toàn lịch sử

Nếu đề xuất được duyệt, chỉ một người viết có thể được giao riêng phần lõi `decision_support/q0607/paper.py`. Tệp hỗ trợ tối đa gồm `tests/test_q0607_v3.py` và `tests/test_q05q07_slice.py` chỉ bổ sung hồi quy, `tests/test_q08q10_slice.py` chỉ đối chiếu dấu mới, `docs/Q05Q07_INTEGRATION.md` chỉ thêm giới hạn phiên bản. Không thay fixture, đáp án lịch sử, schema, evaluator, chính sách, công thức, API, K5, Q06, Q08, CI hay cấu trúc sổ. Cần thêm tệp hay đổi hợp đồng thì dừng.

Giữ mọi bảng dấu lịch sử. So từng byte và trace thực của đủ 12 mô-đun q0607 với nền khóa. Chỉ `paper.py` được đổi dấu trong gói đó. Tuần tự hóa với mọi thay đổi chạm cùng tệp hoặc cùng bảng dấu, kể cả ADR-0048. Nếu nền đổi, phải xác minh lại ảnh hưởng và khóa đúng nền cho lượt sau. Không tự đưa mã hai việc vào một nhánh.

## 5. Điều kiện chuyển bước và hoàn tác

Nếu được phép mở PR tài liệu, chỉ thêm ADR này và tham chiếu tại kiến trúc hợp nhất cùng chỉ mục ADR. Chỉ có hiệu lực sau CI, L-09 khác nhà cung cấp đúng HEAD và Chủ sở hữu gộp. Chưa có lệnh thi công.

Trước mã cần lệnh #148 riêng theo [ADR-0037 §3](ADR-0037-thi-cong-song-song-theo-hop-dong.md), phạm vi thực sự mới, nguồn và môi trường chính xác, phụ thuộc công khai, lịch sử giữ được, kiểm thử và kỳ vọng khóa trước, tách tác giả với ghế kiểm, điều kiện đạt, dừng và hoàn tác. Không dùng đề cũ làm kiểm chứng mới. Một ứng viên, tối đa một lần sửa lỗi chặn khi được giao riêng trước chấm kín. Không sửa tiêu chí theo kết quả. Giữ lỗi đầu tiên. Khóa riêng thay đổi kỳ vọng R2 trước khi nhìn ứng viên. Không chuyển kết quả của bản chỉ xét chữ số thành nghiệm thu R2. L-09 cho mã là lượt riêng đúng HEAD. Chỉ Chủ sở hữu gộp.

Phải tái hiện lỗi trên nền rồi so ứng viên cùng dữ liệu và môi trường. Thử đảo trong bản sao cách ly. Đổi dấu lõi phải được phát hiện khi đối chiếu bản ghi cũ trên mã mới và chiều ngược lại. Với V3, kiểm `INCONCLUSIVE / RUNNING_CODE_DIFFERS_FROM_LOCKED_PINS` trước dấu evaluator. Với Q08, kiểm `RUNNING_CODE_DIFFERS` tại nơi đối chiếu dấu. Sau đảo, kiểm đúng byte, dấu, hành vi và phát lại trên lịch sử gốc. Không ghim lại hồ sơ. Thiếu chứng cứ hoặc sai lệch ngoài dự kiến thì dừng trước gộp. Sau gộp nếu phát hiện lỗi, cách ly phần bị ảnh hưởng, truy đến nơi nhận, trình PR hoàn tác qua CI, L-09 và Chủ sở hữu. Không đặt lại main.
