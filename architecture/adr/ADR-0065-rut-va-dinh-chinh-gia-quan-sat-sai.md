# ADR-0065 — Rút và đính chính các dòng giá quan sát sai, không sửa kho gốc

- Ngày 29/12/2026. Claude (Anthropic) đề xuất. Người chấm: PENDING, phải ngoài Anthropic. Chủ sở hữu gộp: PENDING.
- Bản 4. Bản 3 sửa sau hai lượt phản biện của GPT1 (OpenAI) ngày 29/12/2026. Lượt một: sửa dấu hiệu nhận dòng giữ chỗ, thêm nhóm C, tách giờ hỏi lại khỏi đơn vị giá, bổ sung nơi đọc kho. Lượt hai: đơn vị giá phải dùng ở cả bốn nơi dựng sự kiện, tách phép kiểm hệ số khỏi trạng thái verified, cấm biến phiên không đo được thành 0. Bản 4 chốt ba chỗ và sửa số đếm do phiên mở PR #233 (Claude, Anthropic) nêu khi chạy lại trên main: cửa sổ của nhãn thị trường, phạm vi kiểm thử quét, nghĩa của ngày mới nhất, câu về cổ tức. Claude đã chạy lại số đếm và đọc lại các dòng mã được dẫn.
- Nền đo `365e6bbda028c03db7cc7a184ac1dddb2975b59c`, 77.022 dòng, 2.275 dòng sau 26/09/2026.
- PROPOSED / DESIGN ONLY / NOT IMPLEMENTED. Mã và dữ liệu chỉ làm sau khi PR #230 đã gộp, ADR này có hiệu lực và có lệnh riêng.

## 1. Vấn đề, đã đo

Kho giữ bản quan sát đầu tiên của mỗi cặp (ngày, mã) theo [ADR-0006](ADR-0006-kho-gia-ghi-tang-dan.md). PR #230 chặn dòng sai mới. Dòng sai đã vào kho thì còn đó:

| Nhóm | Ngày | Số dòng | Dấu hiệu đo được |
|---|---|---|---|
| A. Giữ chỗ | 05/10 (30 mã); 23/11 (BSR, LPB, MCH, TCX, VPL); 30/11; 07, 09, 16, 17, 18, 21, 22, 23, 24, 25, 28/12 (35 mã mỗi ngày) | 455 | Khối lượng 0, bốn giá bằng nhau. Không đòi điều kiện lặp giá đứng trước trong kho: chỉ 156 trên 455 dòng có dấu hiệu ấy, vì khi nhiều phiên giữ chỗ liền nhau thì dòng đứng trước cũng đã lệch một phiên |
| B. Giữa phiên | 01, 02, 08, 10/12 (35 mã mỗi ngày) | 140 | Lấy lúc 10:51, 14:05, 09:58, 11:08 giờ Việt Nam cùng ngày, trước giờ đóng cửa |
| C. Bốn giá bất nhất | ACB 15/10 (giá đóng cao hơn giá cao nhất); BCM 26/11 (giá đóng thấp hơn giá thấp nhất) | 2 | Trái điều kiện thấp nhất ≤ mở, đóng ≤ cao nhất |

Tổng 597 dòng. Ngày 03/12 lấy lúc 18:48, sau giờ đóng cửa, không nằm trong danh sách. Không thuộc ADR này: 5.086 dòng khối lượng 0 trước 26/09/2026 (4.924 dòng ở kho cũ đã đóng băng, 162 dòng ở tệp tháng của năm mã nạp ngày 23/11, trong đó 137 dòng rơi vào ngày cả bảng không giao dịch) và 29 dòng bốn giá bất nhất từ 02/11/2021 tới 05/06/2025. Các dòng ấy nạp theo lô lịch sử, không phải do lỗi thu hằng ngày. Muốn sửa phải có số đo và ADR riêng.

**Đối chiếu nguồn thứ hai.** GPT2 (OpenAI) thu độc lập ba phiên 30/11, 08/12, 28/12 từ CafeF, soát chéo ba nơi khác, khóa dấu trước khi Claude so (`1857b83b…6cc5`, 105 dòng). Kết quả so: hai phiên nhóm A có giá trong kho bằng đúng giá đóng của phiên **trước** ở 35/35 mã và chỉ trùng giá đóng của chính phiên ấy ở 1/35. Phiên nhóm B 08/12 trùng 2/35, lệch nhiều nhất 4,06%. Giá đóng thật của 08/12 lại nằm ở dòng giữ chỗ 09/12, 35/35 mã. Vậy dòng giữ chỗ là giá phiên trước, không còn là suy luận.

Hệ quả hiện có: sự kiện tách BID 08/12 bị ghi `KHONG_KHOP` vì bước nhảy nằm ở dòng 07/12; khi giá đúng của 29/12 vào kho, dòng 28/12 sai sẽ tạo bước nhảy giả. Sổ giấy toàn tiền từ đầu nên chưa có giao dịch sai. Sổ dự báo hiện không có câu hỏi nào chấm bằng kho giá này.

## 2. Quyết định

1. **Kho gốc không đổi một byte.** Dòng sai vẫn nằm trong `data/store/`, làm bằng chứng hệ thống đã thấy gì.
2. **Một bảng đính chính**, `data/price_corrections.csv`, mỗi (ngày, mã) đúng một dòng: lý do (`PLACEHOLDER`, `INTRADAY` hoặc `OHLC_INCONSISTENT`), dấu SHA-256 của dòng gốc, năm số mới hoặc để trống, hệ số đưa về đơn vị ngày đó, `observed_at` của lần hỏi lại, `unit_as_of` là mốc đơn vị của giá đã ghi, `source_id`. Chỉ nhận 597 khóa ở §1. Thêm khóa ngoài danh sách phải có ADR mới.
3. **Bản trả của nguồn được giữ nguyên byte** trong `data/evidence/price_reobservation/`, có manifest và SHA-256, theo cách của các thư mục chứng cứ hiện có.
4. **Một đường đọc có phiên bản cho mọi phép tính mới.** Thêm `data.load_prices()` = kho gốc, bỏ dòng có trong bảng đính chính, thay bằng số mới nếu có, giữ nguyên trục phiên và ô thiếu. Danh sách nơi đọc ở §6. `load_store()` giữ nghĩa cũ, chỉ dành cho nạp giá, kiểm toán và đối chiếu. Phát lại một lần tính cũ dùng đúng mã, ảnh kho và manifest đã ghim của lần ấy, không đi qua bảng này.
5. **Không có số đúng thì để thiếu.** Dòng bị rút mà nguồn không trả được số hợp lệ thì ô đó không có giá. Không điền bằng giá phiên trước, không nội suy. Cấm biến ô bị rút hoặc lợi suất không đo được thành giá lấp hay số 0 trong mọi phép tính mới: không `ffill(5)`, không khối lượng `fillna(0)`. Phiên mà không mã nào có lợi suất thì nhãn chế độ thị trường ghi `UNKNOWN` và `attribution.py` bỏ phiên ấy khỏi phép hồi quy, nêu số phiên đã bỏ. GPT1 đo: rút 597 dòng mà không thay số thì 20 phiên có lợi suất thị trường bị ghi thành 0% vì [`market_returns`](../../engine/regime.py#L4-L8) lấp 0. Điều kiện đo: rổ 30 mã, giữ trục ngày, không lấp giá; gồm 17 ngày bị rút và ba phiên kế sau. Trung bình 120 phiên và độ biến động của nhãn tính trên trục **chỉ gồm các phiên đo được**, vẫn đòi đủ số phiên như hiện nay, rồi mới trả về trục đầy đủ. Như vậy chỉ phiên không đo được mang `UNKNOWN`, ô thiếu không lan ra các phiên sau. Nếu chỉ bỏ phép lấp 0 mà giữ cửa sổ cũ thì 60 trên 65 phiên sau 26/09 thành `UNKNOWN`, đó là thi công sai. Giá gần nhất dùng riêng cho định giá sổ thì giữ như hợp đồng hiện có.
6. **Danh tính dẫn xuất.** SHA-256 của bảng đính chính và của manifest đi vào `derivation_id`. Đổi bảng thì đổi danh tính.
7. **Nhãn.** Số mới là quan sát sau, `observed_at` là ngày hỏi lại. Mọi phép tính lùi dùng số này mang nhãn `RETROSPECTIVE`, không được gọi là điều hệ thống đã biết lúc đó.

8. **Giờ biết và đơn vị giá là hai trường.** Hiện [`build_events`](../../engine/adjust.py#L83-L91) lấy `observed_at` lớn nhất của toàn đoạn trước ngày tách để đoán nguồn đã chia giá hay chưa. Chỉ một dòng hỏi lại sau ngày tách cũng làm cả đoạn bị coi là đã chia, hệ số thành 1. GPT1 tái hiện: đổi riêng giờ của dòng 05/10, giữ nguyên giá, lợi suất ngày tách của TCB từ +0,07% thành −33,28%, của HDB từ +4% thành −20%. Vì vậy dùng cùng `unit_as_of` thay cho `observed_at` tại mọi đường dựng sự kiện mới, đủ bốn nơi: `load_market`, `risk_gate.market_snapshot`, `fwd.py` và `tools/build_verified_derivation.py`. Sót một nơi thì hai đường cho hai kết quả trên cùng một giá, TCB +0,07% và −33,28%. Không sửa `adjust.py`. Dòng gốc có `unit_as_of` bằng `observed_at`; dòng đính chính đã đưa về đơn vị ngày đó thì `unit_as_of` bằng `observed_at` của dòng gốc bị rút. Giữ nguyên biểu diễn thời gian UTC của kho gốc, không chuyển sang giờ địa phương rồi bỏ múi: dòng BID 07/12 ghi 23:04 UTC, đổi thành 06:04 ngày 08/12 thì hệ số bị bỏ và lợi suất thành −15,38%.

   Đổi `observed_at` thành `unit_as_of` trên dòng gốc không đổi gì: GPT1 chạy lại, 440 trên 440 sự kiện của rổ và 457 trên 457 của toàn kho giữ nguyên, kể cả các sự kiện trước 26/09 mà nguồn đã chia giá sẵn.

## 3. Bẫy đơn vị khi có tách cổ phiếu

Nguồn trả giá quá khứ đã chia theo mọi lần tách xảy ra sau ngày đó, trong khi các dòng bên cạnh của kho được lấy trước lần tách và chưa chia. Chép thẳng số mới sẽ tạo bước nhảy giả. Bảy ô dính bẫy này:

| Mã | Ngày của dòng | Tách sau ngày đó | Hệ số |
|---|---|---|---|
| BID | 05/10, 30/11, 01/12, 02/12, 07/12 | 08/12/2026 | 1,179636 |
| HDB | 05/10 | 09/10/2026 | 1,3 |
| TCB | 05/10 | 29/10/2026 | 1,5 |

Quy tắc: nhân ngược hệ số; kết quả phải rơi đúng bước giá của HOSE, lệch không quá 0,5 đồng. Không rơi thì để thiếu theo §2.5. Hệ số phải đối chiếu với bản gốc của sự kiện; mới chỉ có số của nguồn tự động thì ghi rõ. Khối lượng của bảy ô này phải nói rõ đã đưa về đơn vị nào, không chứng minh được thì để trống. Trước khi thi công phải quét lại danh sách này, vì có thể thêm lần tách mới. Tám sự kiện cổ tức tiền có ngày hưởng quyền sau ít nhất một dòng bị rút của cùng mã, hai trong số đó rơi đúng ngày bị rút (SAB 28/12, VNM 17/12). Cổ tức tiền không làm đổi đơn vị OHLC gốc: không nhân cổ tức vào giá. Kho hiện không có chứng cứ đầy đủ về quyền mua, nên ô nào lệch biên độ mà bảng quyền không giải thích được thì để thiếu.

## 4. Điều không làm

- Không sửa `paper/`, `ledger/`, `research/trials.csv`, sổ NAV hay báo cáo đã phát hành. Không khớp lùi lệnh nào.
- Không chạy lại các lần thử đã ghi để lấy kết quả đẹp hơn. Các lần thử có ngày chu trình từ 05/10/2026 được nêu tên trong báo cáo trước và sau, kèm nhãn đầu vào có dòng sai.
- Không nâng cấp mô hình nào nhờ số mới. Không sửa kho cũ, không thêm nguồn giá mới vào vận hành.

## 5. Nghiệm thu

1. Mọi tệp trong `data/store/` giữ nguyên từng byte; `tools/ledger_audit.py` xanh.
2. Bảng có đúng 597 khóa, không trùng, dấu dòng gốc khớp hết.
3. Dòng thay thế có khối lượng lớn hơn 0, giá cao nhất không thấp hơn và giá thấp nhất không cao hơn các giá còn lại, thay đổi so với phiên trước nằm trong biên độ của sàn sau khi xét sự kiện quyền.
4. Ít nhất hai phiên trọn rổ của nhóm A và một phiên của nhóm B được ghế khác hãng đối chiếu với một nguồn thứ hai do ghế ấy tự chọn. Bộ số của GPT2 nêu ở §1 dùng cho phép này: đã khóa trước khi có số hỏi lại. Lệch thì cả phiên để thiếu cho tới khi rõ.
5. Kiểm hai tầng riêng cho ba sự kiện tách BID 08/12, HDB 09/10, TCB 29/10. Tầng dựng hệ số, trên dữ liệu đủ giá: trạng thái `APPLIED`, ngày hiệu lực đúng ngày tách, hệ số, lợi suất quanh ngày tách nằm trong biên độ. Tầng verified theo chứng cứ thực: thiếu giá hoặc thiếu chứng cứ thì giữ cách ly và không ghi là đã phục hồi. Hiện BID còn `CACH_LY_THIEU_BANG_CHUNG` dù đủ giá. Chỉ kiểm trạng thái là không đủ: rút dòng mà không thay số cũng cho BID `APPLIED` nhưng ngày hiệu lực trôi tới 11/12.
6. Báo cáo trước và sau theo ADR-0009 §5: số dòng, số phiên, lợi suất điều chỉnh, cờ chất lượng, sự kiện quyền, đặc trưng và nhãn bị đổi, đầu ra của sổ giấy và FWD.
7. Bỏ bảng đính chính thì số tính ra trở lại đúng như trước. Danh tính dẫn xuất có thể khác vì dấu của mã đã đổi, phải nêu rõ phần khác ấy.
8. Phép cắt: bỏ bước nhân ngược hệ số ở §3 thì phải có kiểm thử hỏng ở đúng bảy ô. Trả lại `observed_at` ở bất kỳ nơi nào trong bốn nơi của §2.8 thì cũng phải có kiểm thử hỏng.
9. Hai dòng nhóm C được hỏi lại như nhóm A và B. Không tự sửa giá cao nhất hay thấp nhất theo giá đóng. Không có số hợp lệ thì để thiếu.

## 6. Trần tệp của gói thi công

Đổi sang đường đọc mới: `engine/data.py` (`load_market`), `engine/paper.py` (NAV, thanh khoản, và `_no_price` do PR #230 thêm), `engine/risk_gate.py` (giá, thanh khoản bình quân, đơn vị), `engine/fwd.py` (chỉ lịch sử mới, gồm hai chỗ lấp giá), `tools/build_verified_derivation.py` (đơn vị và chỗ lấp giá), `tools/fpt_readonly_report.py`. Chặn lấp 0 cho phiên không đo được: `engine/regime.py`, `engine/attribution.py`. Thêm danh tính bảng đính chính, giữ dấu kho gốc: `engine/verified_adjust.py`. Ngày mới nhất: `engine/run_cycle.py`. Trục ngày vẫn giữ theo §2.4, nên «ngày mới nhất» phải là phiên cuối có ít nhất một mã trong rổ có giá hợp lệ sau đính chính, không phải phiên cuối của trục. Ngày ấy nhỏ hơn ngày trạng thái thì lượt tự động dừng như hiện nay, không chạy lùi.

Giữ nguyên `load_store()`: `tools/b1_price_evidence.py`, `tools/corporate_action_evidence.py`, `tools/corporate_action_evidence_2026h2.py`, `tools/price_integrity_b1.py`, `tools/ledger_audit.py`, `tools/pit001_audit.py`, `tools/laws_checks.py`, và `save_store`, `ingest` trong `engine/data.py`. Một kiểm thử quét mọi tệp `.py` ngoài `tests/`, thấy nơi gọi `load_store()` hoặc đọc thẳng tệp CSV, gz của kho giá ngoài danh sách này thì hỏng. Danh sách được miễn ghi theo tệp và tên hàm, không theo số dòng, và có thêm hai nơi không đọc giá: hàm tính dấu tệp `derivation_manifest` trong `engine/verified_adjust.py`, phép xem kho có tồn tại không trong `main` của `engine/run_cycle.py`.

Tệp thêm mới: một công cụ trong `tools/`, `data/price_corrections.csv`, `data/evidence/price_reobservation/`, một tệp kiểm thử mới và dòng khai của nó trong `.github/workflows/tests.yml`. Gói này không chạm `decision_support/`, nên không tranh tệp với ADR-0064.

## 7. Điều kiện hoàn tác

Xét lại sau 20 phiên kể từ ngày gộp mã. Gỡ con trỏ về đường đọc cũ, giữ nguyên bảng và chứng cứ, nếu xảy ra một trong ba điều: đối chiếu nguồn thứ hai cho thấy hơn 2% số ô thay thế sai quá một bước giá; hai lần dựng cùng đầu vào cho hai danh tính khác nhau; một nơi tính toán vẫn đọc `load_store()` thay cho `load_prices()` mà kiểm thử không bắt được.

## 8. Phương án đã bỏ

- **Ghi đè dòng sai.** Trái ADR-0006 và xóa mất bằng chứng.
- **Chỉ gắn cờ, không thay số.** An toàn hơn, nhưng mỗi mã mất 17 phiên trong 65 phiên, riêng ACB và BCM mất 18. Phiên cuối còn giá lùi về 15/12, thanh khoản bình quân 20 phiên mất ở cả 35 mã, và chế độ tự động dừng vì ngày mới nhất của kho nhỏ hơn ngày trạng thái. Cách này vẫn là đường lùi khi nguồn không trả được số hợp lệ.
- **Nối số mới vào chính tệp tháng.** `load_store()` luôn lấy bản đầu tiên nên số mới không có tác dụng, còn đổi luật chọn thì phá nghĩa của kho.
