# ADR-0050 — Bảo toàn kết quả Q08 → Q09 → Q10 khi dữ kiện hoặc giá trị ở biên

**Đề xuất ngày 19/12/2026 · PROPOSED / DESIGN_ONLY / NOT_IMPLEMENTED / NOT_VALIDATED / NO_BUILD**

ChatGPT (OpenAI) đề xuất. Chủ sở hữu giữ quyền gộp. Phạm vi là đường phân tích giả lập SYNTH_STEEL của #163. Nền [47d233a5](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/tree/47d233a54df1c0607a5bae008cd48d737e6e13ff), cây `b286e10c3ee21c85b92cde4fb96f980c721b5fef`. Các số dòng dưới đây chỉ áp dụng tại nền này.

Căn cứ [A.1 và B.5](../ARCHITECTURE.md), [kiểm soát tác động toàn hệ thống](../../governance/LAWS.md#kiểm-soát-tác-động-toàn-hệ-thống), [L-07, L-09 và L-10](../../governance/LAWS.md#L71-L74), [ADR-0030 §§1,7](ADR-0030-nang-luc-quyet-dinh-dau-tu.md), [ADR-0032 §2](ADR-0032-tich-hop-synthetic-theo-hop-dong.md), [ADR-0037 §3](ADR-0037-thi-cong-song-song-theo-hop-dong.md), [ADR-0038](ADR-0038-hoan-thien-kien-truc-phan-kha-dung.md) và [ADR-0039 §§1–3](ADR-0039-bao-tri-loi-native-co-chung-cu.md).

## 1. Quyết định và giới hạn

Đề xuất một ngoại lệ bảo trì riêng cho ba hành vi của [`analyze`](../../decision_support/q08q10_slice.py), Git blob `77a6cc139da38f5b821407082c4caef10dcdff64`. Mục tiêu là giữ đúng lý do chặn, giờ sẵn có của dữ kiện và phần kết quả còn hợp lệ. Thiết kế dựa trên đọc mã và phép tính độc lập. Chưa xác nhận bằng chạy ứng viên hay đo hiệu quả kinh tế.

| Điểm | Hiện tượng tại nền | Phần được thay thế sau khi đủ quyền |
| --- | --- | --- |
| R · Doanh thu | Hai phép chia cho tổng doanh thu ở dòng 281–286 có thể làm mất cả thẻ trước Q08. | Quyết định có gọi `_derive` ở 510–516. Dùng đường chặn chung hiện có. |
| N · NOPAT năm đầu (N1) | Cầu gốc đủ lúc 08 giờ, phân khúc đủ lúc 09 giờ. Hai kịch bản có cú sốc vẫn ghi 08 giờ. | Gắn giờ cho N1 thành công tại 649–655, trước lần lập đặc tả định giá đầu tiên. |
| V · Tỷ trọng giá trị cuối kỳ | EV bằng 0 khiến tỷ trọng không xác định. Dòng 680 gọi `decimal12(None)`, cắt đường tới đối chiếu cơ sở, Q10 và thẻ. | Riêng phép trình bày `readable_decimal.pv_terminal_fraction` ở 675–683. |

Giữ nguyên các phạm vi đã đóng của M1 và M2-C. Quyền cũ cho ID-1 không cấp ba thay đổi này. Giữ các điều kiện dừng riêng của [ADR-0035 §4](ADR-0035-kiem-nhan-dau-vao-va-khep-kin-ngu-nghia.md) và [ADR-0036 §§3–4](ADR-0036-bien-dau-vao-bao-toan-chung-cu.md). Không thay trạng thái Q01–Q18, điều kiện K1/K2, W2, REAL/PIT, nguồn dữ liệu hoặc quyền quyết định. Không nối #162 và #163.

## 2. Thứ tự áp dụng

### R · Chỉ xét mẫu số khi Q06 đã giải đủ

Giữ nguyên cổng cutoff, giả định, giá, sổ và [đường giải Q06](../../decision_support/q08q10_slice.py#L236-L263). Nếu `b_q6` có lỗi, giữ các lý do đã thu được kể cả lỗi độc lập trước đó. Không suy thêm lỗi mẫu từ tập dữ kiện dở dang. Dữ kiện thiếu, mơ hồ, sai đơn vị hoặc bị bác giữ đúng lý do tại nguồn.

Khi Q06 đầy đủ và tổng doanh thu đã giải chính xác bằng 0, thêm đúng một `UNDEFINED_DENOMINATOR:revenue` kể cả khi giá hoặc giả định đã có lỗi. Sắp xếp và khử trùng theo đường cũ. Trả `BLOCKED` qua `_finish` một lần, giữ `as_of`, facts, giả định, giới hạn, dấu nguồn và băm. Vắng `derived`, Q08, Q09 và Q10. Không gọi phép chia, kiểm phơi nhiễm, định giá hay bài học. Số âm và tổng dương theo hành vi cũ, kể cả trường hợp nội địa bằng 0.

### N · Giờ theo nguồn đã dùng, trước mọi phép định giá

- Nếu Q08 loại kịch bản, giữ `NOT_COMPUTED_Q08_*` và lý do. Nếu Q08 hợp lệ nhưng [cầu từ chối N1](../../decision_support/valuation_constrained.py#L377-L398), giữ trực tiếp trạng thái và lý do từ chối của Q09. Cả hai đường đều không có N1, định giá, đối soát hay ô nhạy của nhánh bị loại. Nhánh khác tiếp tục.
- BASELINE giữ giờ của cầu. Với S1/S2 có N1, lấy thời điểm muộn nhất giữa giờ cầu và `available_at` của phiên bản được chọn cho từng mục trong bảy mục [`M.EXPOSURE_ITEMS`](../../decision_support/macro_bridge.py#L25-L26). Gồm `revenue`, `revenue_domestic`, `revenue_export`, `revenue_export_usd`, `import_cost`, `import_cost_usd` và `other_cash_opex`. Áp dụng cả khi cú sốc bằng 0 hay đóng góp triệt tiêu.
- So theo thời điểm tuyệt đối bằng `ts`. Giữ chuỗi của nguồn thắng, ưu tiên cầu rồi thứ tự bộ khóa trên khi đồng thời. Không dùng giờ ghi sổ, giá hay giờ muộn nhất toàn thẻ. Dùng cùng N1 cho xuôi, ngược, đối soát và toàn bộ lưới. Không chỉ đổi nhãn đầu ra sau khi tính.
- Đây là cận dưới theo dữ kiện được dùng. Q06 vẫn đòi cả thời điểm sẵn có và ghi nhận trong hạn. Chưa có giờ khóa cho từng giả định. Lỗi ghi giờ sớm chưa chứng minh đã sử dụng thông tin tương lai.

### V · Phân biệt số 0, tỷ trọng không xác định và vắng khối đọc

Chỉ lập khối đọc khi kịch bản là `COMPUTED` **và** `forward.status` thuộc `OK` hoặc `NEEDS_REVIEW`. Khi ấy bắt buộc có khóa tỷ trọng nguồn. Kịch bản `COMPUTED` vẫn có thể có `forward.status=OUTSIDE_DOMAIN`. Giữ từ chối và vắng khối đọc khi đó.

| Dữ kiện [định giá xuôi](../../decision_support/valuation_constrained.py#L468-L513) | Hành vi |
| --- | --- |
| Tỷ trọng là số xác định, kể cả 0 | Giữ định dạng 12 chữ số sau dấu thập phân. Số 0 thành chuỗi `0.000000000000`. |
| Đồng thời có `kind=TWO_STAGE_LEAD`, `status=NEEDS_REVIEW`, EV số chính xác bằng 0, tỷ trọng nguồn là `None`, danh sách lý do chứa `EV_NONPOSITIVE` | Giữ khóa và ghi JSON `null` ở khối đọc. Giữ nguồn, giá trị và thứ tự mọi lý do. |
| Thiếu khóa, `None` không đủ các điều kiện trên hoặc trường số khác sai | Giữ lỗi nghiêm tại biên đang kiểm. Không tạo thẻ hoàn tất giả hay mở rộng `decimal12`. |

Không xét số đã làm tròn, dấu vốn chủ, vị trí lý do hay quan hệ giữa các giả định thay cho đầu ra chính xác. Đối soát giữ nghĩa riêng, không cộng vào EV. Với N = 1 giữ `UNSUPPORTED` của đối soát và các giá trị rỗng hợp lệ tương ứng.

## 3. Bảo toàn tới nơi nhận và phát lại

Khi đủ điều kiện, giữ `baseline_main`, gắn Q09, gọi Q10 một lần rồi hoàn tất một thẻ `DIAGNOSTIC_ONLY`. Trên demo, BH-21 thiếu đúng `MARKET:CREDIT_CONDITIONS_ASOF`, BH-21 và BH-25 giữ `INSUFFICIENT_EVIDENCE`, BH-48 giữ `APPLICABLE_FOR_RESEARCH`. Không đổi sổ, cấp NHỚ, prior, giả định 730 ngày hay mức quyền. Giữ `decision_authorized=false`, `economic_edge=NOT_VALIDATED`, `money_or_api=CLOSED` và các giới hạn khác.

Giữ [schema v2 và adapter q08q10-slice-2](../../docs/Q08Q10_INTEGRATION.md#L393-L396). [CLI](../../decision_support/q08q10_slice.py#L797-L808) xuất JSON. [`decision.py`](../../decision_support/decision.py#L188-L194) so tỷ trọng của DCF riêng. Chưa thấy nơi đọc bắt buộc chuỗi ở trường trình bày này khi tìm theo tên. Cần kiểm bên đọc trực tiếp, gián tiếp, báo cáo và tác vụ tự động trước thi công. Chưa xác nhận bên ngoài kho. Nếu có nơi nhận không chấp nhận null, dừng V trước ghép để phân xử tương thích.

Với đầu vào giống hệt và đã có thẻ, kiểm băm thật trước khi so từng trường. Chỉ đổi dấu mô-đun `q08q10_slice.py`, băm thẻ và những giờ `q09.scenarios[...].nopat_next.available_at` của S1/S2 buộc phải đổi. Giữ nguyên dấu đầu vào, mọi dấu mã khác, nguồn gốc, `bridge_digest`, `input_digest`, trị số, lý do và ô nhạy. Không bỏ toàn bộ trace khi so. Với ca nền ném lỗi, giữ bằng chứng điểm lỗi đầu tiên và đối chiếu thẻ mới bằng kỳ vọng đã khóa. Không dựng thẻ nền giả.

[Phát lại](../../decision_support/q08q10_slice.py#L772-L794) kiểm schema trước, rồi băm nội dung, dấu mã, dấu đầu vào và tính lại. V1 giữ `CARD_SCHEMA_SUPERSEDED`. V2 bị sửa giữ băm cũ trả `CARD_HASH_MISMATCH`. Khác mã trả `RUNNING_CODE_DIFFERS` trước khi xét khác đầu vào. Cùng mã, khác đầu vào trả `INPUT_PIN_MISMATCH`. Tính lại khác băm trả `RECOMPUTATION_DIFFERS`. Chỉ trùng toàn bộ mới `REPLAY_MATCH`. Không đóng dấu lại thẻ cũ.

## 4. Điều kiện bác bỏ trên dữ liệu công khai

Dùng [demo](../../decision_support/q08q10_slice.py#L144-L222) mới cho từng ca. Đơn vị tỷ VND, xuất khẩu bằng USD dùng triệu USD. Kiểm riêng từng điểm rồi kiểm chung trên cùng một ứng viên. Ca đã biết chỉ dùng hồi quy.

| Phép thay đổi | Kỳ vọng bắt buộc |
| --- | --- |
| Tổng 0, giờ giá sau cutoff một giây, thiếu `A_FX_BASE`, đáo hạn FY2028 | Bốn lý do độc lập. Nếu còn thiếu cash, thay riêng lý do mẫu số bằng `NOT_AVAILABLE:cash`. |
| Phân khúc nội địa, xuất khẩu, USD là 42.000/18.000/720 hoặc 40.000/20.000/800, sẵn có 09 giờ thay cho 08 giờ ngày 30/03/2026 giờ VN | N1 lần lượt là 8.660 / 8.180 / 8.410,16 và 8.660 / 8.260 / 8.479,20. BASELINE giữ 08 giờ, S1/S2 ghi 09 giờ. Kiểm cả giờ bằng nhau khác múi, ghi nhận trễ và biên bằng cutoff. |
| Tổng dương, nội địa 0, xuất khẩu 60.000 và 2.400 triệu USD | Chỉ BASELINE có 9 ô. Nếu chỉ một nhánh bị loại thì giữ 18 ô. Đủ ba nhánh có 27 ô. Kiểm cả tọa độ và kết quả. |
| ROIC cuối 3% và tăng trưởng đầu 15%, hoặc ROIC cuối 3% và N = 1 | EV bằng 0, tỷ trọng null. Với nợ gộp 25.000, tiền mặt 5.000 hoặc 30.000, vốn chủ lần lượt âm 20.000 hoặc dương 5.000. Không ép đối soát về 0 theo EV. Với kỳ hạn 5 năm, phần đối soát của S1 và S2 lần lượt là −256653/484 và −1295009/1210 tỷ. |
| Chỉ đặt ROIC cuối 3%, chỉ đặt tăng trưởng đầu 15%, hoặc chỉ đặt ROIC cuối 2% | Ba ca riêng cho tỷ trọng 0 xác định, 103/110 và từ chối ngoài miền. |
| ROIC cuối 3%, tăng trưởng đầu 15%, cú sốc FX bằng 2 trong ca kiểm biên | Q08 hợp lệ cả ba nhánh. N1 tính sơ bộ của S1 là −940, Q09 từ chối riêng S1 với `UNSUPPORTED`. BASELINE và S2 giữ 18 ô. |
| N = 1, ROIC cuối `0.03000000000000000001` | EV dương nhưng hiển thị 0 ở 12 chữ số. Tỷ trọng vẫn là 103/110. |
| ROIC cuối 3%, tăng trưởng đầu 15%, WACC 3,9% | `SPREAD_BELOW_FLOOR` đứng trước `EV_NONPOSITIVE`. Vẫn giữ tỷ trọng null. |

## 5. Quyền, kiểm nhận và hoàn tác

1. PR thiết kế chỉ thêm ADR này, một đoạn ở B.5 và một dòng chỉ mục. Hiệu lực cần CI, L-09 khác nhà cung cấp đúng HEAD và Chủ sở hữu gộp. Nếu bị bác, dừng trước thi công. Nếu sai sau gộp, rút đúng phần tài liệu bằng PR riêng qua cùng các cổng. Không đặt lại main.
2. Sau khi thiết kế có hiệu lực, cần lệnh riêng trên [#148](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/issues/148) ghi nguồn, cây, dấu tệp, runtime và phụ thuộc thực, quyền chạy, người viết, ghế kiểm độc lập, kỳ vọng khóa trước mã, phạm vi, tiêu chí dừng và hoàn nguyên. Không tái dùng đề công khai làm đề kín. Không cấp BUILD từ ADR này.
3. Trần thi công sau này gồm đúng ba điểm trong adapter, bổ sung kiểm thử ở `tests/test_q08q10_repair.py` và phụ lục `docs/Q08Q10_INTEGRATION.md` nếu cần. Giữ nguyên ca và đáp án cũ. [CI](../../.github/workflows/tests.yml#L18-L43) liệt kê tệp tường minh. Kiểm danh sách ca thực thu. Không thêm tệp chạy, sửa CI, lõi, bộ giải, sổ, chính sách, fixture lịch sử hay bảng ghim. Tuần tự hóa khi đổi nguồn chung với ADR-0048/0049. Nếu cần vượt trần thì dừng trước mã.
4. Một người viết, một ứng viên. Tách người giữ đề kín khỏi người viết, giữ ghế chấm độc lập theo L-09. Dùng ba cây cách ly cho nền, ứng viên và bản hoàn nguyên, mỗi cây dùng tiến trình mới, xác minh đường dẫn và băm tệp thực nạp. So cùng đầu vào, hồi quy cũ, chặn từng tầng, thẻ, số lần gọi, phát lại hai chiều trên thẻ thật và bất biến không ghi. Hoàn nguyên phải phục hồi byte, dấu và hành vi nền kể cả lỗi đã ghi.
5. Nếu sai ngoài phạm vi, giữ lỗi đầu, ngừng phần bị ảnh hưởng, truy tới nơi nhận và đính chính trong thẩm quyền. Tối đa một lần sửa lỗi chặn khi có lệnh riêng sau rà soát và trước chấm kín. Không đổi kỳ vọng theo kết quả. Khi cần gỡ sau gộp, cách ly đầu ra và trình PR hoàn tác đúng thay đổi, không xóa lịch sử. Mã sau này cần CI, L-09 riêng trên đúng HEAD và Chủ sở hữu gộp.
