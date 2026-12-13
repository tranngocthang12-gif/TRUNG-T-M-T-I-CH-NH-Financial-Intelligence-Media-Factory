# Q05 → Q06 → Q07 — tích hợp lát cắt quyết định synthetic (V3 đóng băng + biên K5 có bảo vệ)

Gói tích hợp theo #148/7345269730 (lệnh 06). Phạm vi **synthetic only**. Không mở REAL, Ledger, legacy, QĐ-B1, tiền, API.
`real_case_authorized=false`, `REAL_CASE_PIT_ADAPTER_NOT_READY`, `economic_edge=NOT_VALIDATED`,
`causal_attribution=NOT_IDENTIFIED`.

## 1. Bố trí và nguồn

| Đường dẫn | Nguồn | Quy tắc |
|---|---|---|
| `decision_support/q0607/` (12 tệp) | V3 đóng băng, ZIP `890c61c9…691e1`, tree `7805959f…ce72` | **Nguyên byte**. Thư mục chỉ chứa đúng 12 tệp `.py`, vì `running_code_pins()` băm mọi `*.py` trong thư mục gói. V3 dùng import tương đối nên chạy được dưới tên `decision_support.q0607`. Ngoại lệ bảo trì duy nhất: `constraints.py` theo ADR-0043 (§6) |
| `decision_support/market_window.py` | delta K5 G10/G11/G12 (`6488dd73…` → `2e2d9c75…`, diff `12cfaa8f…`) | Áp nguyên văn: G10 `TIMESTAMP_CONFLICT` theo ngày; G11 đếm khối lượng bằng `Decimal`→`int`; G12 `conditional_blocked_by` khi receipt được chọn là late claim |
| `decision_support/q05q07_slice.py` | lát cắt Claude `18b545c4…` (v1) → adapter v2 | Cổng thị trường, bản ghi lát cắt, hậu kiểm. Không engine mới |
| `tests/test_q0607_v3.py` | bộ 87 test V3 | Chỉ đổi khối đường dẫn và tiền tố import `q0607` → `decision_support.q0607`. ADR-0043 chỉ nối thêm lớp test mới (§6) |
| `tests/test_q05q07_slice.py`, `tests/_q05q07_fixtures.py` | test/fixture lát cắt | Di trú sang khai báo v2. Bản gốc nguyên byte chạy hồi quy ngoài kho trên lát cắt v1 |
| `tests/test_q05q07_d1d2.py` | mới | Ca D1/D2/tamper, khóa trước khi viết mã v2 |
| `tests/test_market_window_k5_delta.py` | delta K5 | Nguyên byte |

Holdout Gemini (raw 28/36, diag 36/36) chỉ dùng hồi quy ngoài kho. **Không** commit runner hay ca holdout.

## 2. Hợp đồng adapter v2 (`q05q07-slice-2`)

### 2.1 Khai báo `Q05Q07_MARKET_DECLARATION_v2` (đúng tập trường; thiếu hoặc thừa ⇒ `DECLARATION_SCHEMA_INVALID`)
- `price`: {`value` (chuỗi thập phân), `unit`=`VND_PER_SHARE`, `revision_id`, `known_at`, `evidence`=`SYNTHETIC_FIXTURE`}.
- `adv_value` (ENTRY; có thể `null` ⇒ chặn): {`value`, `unit`=`VND_PER_DAY`, `window_start`, `window_end`, `available_at`,
  `basis`=`DECLARED_SYNTHETIC_FIXTURE`, `evidence`, `provenance` (chuỗi không rỗng)}.
- `portfolio` (ENTRY): {`nav`, `cash`, `sector_value` (chuỗi thập phân), `quantity`, `tradable` (int, không bool),
  `period`, `available_at`, `evidence`, `provenance`}.
- Khai báo v1 cũ (thiếu các mốc trên) bị chặn. Không có đường nâng cấp tự động.

### 2.2 D1 — mốc thời gian tách riêng, không dùng giờ nguồn để hợp thức revision ghi muộn
- Revision được chọn phải gắn đúng prefix của receipt mà K5 chọn. Trace khóa riêng từng mốc:
  - `session_end_at`, `source_available_at`, `received_at`, `recorded_at` của revision;
  - receipt (`receipt_id`, `witnessed_at`, nhãn `DECLARED_UNVERIFIED`);
  - checkpoint được chọn (nhãn `UNKNOWN`);
  - `as_of` của K5 và `decision_at` (cutoff gốc).
- `known_floor` = max(source_available, received, recorded). Quy tắc:
  - `price.known_at` < `known_floor` ⇒ `PRICE_KNOWN_BEFORE_REVISION_RECORDED`;
  - `price.known_at` > decision ⇒ `PRICE_KNOWN_AFTER_DECISION`;
  - receipt sau decision ⇒ `RECEIPT_AFTER_DECISION`.
- **ADV:**
  - `window_end` phải bằng kỳ thị trường và `window_start` ≤ `window_end` ⇒ nếu không, `ADV_WINDOW_INVALID`.
  - `available_at` không sớm hơn `session_end_at` của phiên cuối ⇒ `ADV_AVAILABLE_BEFORE_WINDOW_END`.
  - `available_at` không sau decision ⇒ `ADV_AVAILABLE_AFTER_DECISION`.
  - tuổi ≤ `max_quote_age_hours` ⇒ `ADV_STALE`.
  - `provenance` rỗng ⇒ `ADV_PROVENANCE_MISSING`.
  - Không bao giờ tính ADV tiền từ cổ phiếu × giá.
- **Danh mục:**
  - `period` phải bằng kỳ thị trường (Market V3 chỉ có một `period`) ⇒ `PORTFOLIO_PERIOD_NOT_MARKET_PERIOD`.
  - `available_at` không trước `session_end_at` của kỳ ⇒ `PORTFOLIO_AVAILABLE_BEFORE_PERIOD_END`.
  - `available_at` không sau decision ⇒ `PORTFOLIO_AVAILABLE_AFTER_DECISION`.
  - tuổi ≤ `max_quote_age_hours` ⇒ `PORTFOLIO_STALE`.
  - `provenance` rỗng ⇒ `PORTFOLIO_PROVENANCE_MISSING`.
- **Độ tươi của từng thành phần (chỉ ENTRY; giá thoát của hậu kiểm là quan sát kết quả, không phải đầu vào quyết định):**
  - Lấy **cùng** `rules` của template evaluator (`max_quote_age_hours`, `max_market_age_days`).
  - Giá quá tuổi ⇒ `PRICE_STALE`; kỳ thị trường quá `max_market_age_days` ⇒ `MARKET_PERIOD_STALE`.
  - Thiếu hoặc sai rules ⇒ `POLICY_RULES_INVALID`. Evaluator vẫn kiểm lại theo cách của nó.
- **Chiếu sang `Market` V3** (một `period`, một `available_at`):
  - chỉ khi cổng đạt;
  - `available_at` = thời điểm ảnh chụp **đầy đủ** = max(`price.known_at`, `adv.available_at`, `portfolio.available_at`)
    (quy tắc `SNAPSHOT_COMPLETE_AT_MAX_COMPONENT_TIME_V1`);
  - không thành phần nào bị gán thời điểm sớm hơn lúc nó được biết; độ cũ của từng thành phần đã kiểm riêng ở cổng;
  - mốc từng thành phần và quy tắc chiếu được khóa trong bản ghi lát cắt (`market_gate.provenance`, `market_projection`).
- Mọi thời điểm receipt/checkpoint vẫn là lời khai (`temporal_evidence=UNKNOWN`). Không nâng trust, rights hay time.

### 2.3 D2 — kiểm hữu hạn/miền/biểu diễn trước mọi chuyển đổi
- Số tiền/giá là chuỗi thập phân **chuẩn** ASCII `^-?(0|[1-9][0-9]*)(\.[0-9]+)?$`, không `-0`. Ngoài dạng đó (số mũ, NaN, Inf,
  khoảng trắng, `_`, `+`, chữ số Unicode, bool, float, int) ⇒ `NUMBER_INVALID:<trường>`.
- **Miền:**
  - giá thuộc (0, 10^12] VND/cp;
  - ADV, NAV, tiền, ngành thuộc [0, 10^18] VND (NAV > 0); ngoài miền ⇒ `NUMBER_OUT_OF_DOMAIN:<trường>`;
  - `quantity` là int (không bool) trong [0, 10^12] ⇒ nếu không, `QUANTITY_INVALID` / `QUANTITY_OUT_OF_DOMAIN`;
  - `tradable` thuộc {0, 1} và là int ⇒ nếu không, `TRADABLE_INVALID`;
  - cash + sector ≤ NAV ⇒ nếu không, `PORTFOLIO_CONSTRAINT_VIOLATED`.
- **Biểu diễn:** float(x) hữu hạn và `Decimal(repr(float(x))) == x`; nếu không ⇒ `NUMBER_NOT_REPRESENTABLE:<trường>`.
  Giữ thêm mã cũ `PRICE_INVALID`, `PRICE_NOT_REPRESENTABLE`, `ADV_INVALID`, `ADV_NOT_REPRESENTABLE`,
  `PORTFOLIO_FIELDS_INVALID`.
- Đầu vào không canon được (ví dụ float NaN/Inf trong khai báo hoặc mapping) ⇒ `decide` trả chẩn đoán
  `Q05Q07_SLICE_DIAGNOSTIC_v1` / `INPUT_NOT_CANONICAL`, **không** ghi bản ghi lát cắt, không gọi evaluator, không ghi V3, không khóa
  giả thuyết. Các lỗi khác vẫn nổi lên (không bắt chung mọi ngoại lệ).
- Cổng chặn ⇒ không gọi evaluator, không ghi V3, không khóa giả thuyết. Bản ghi chặn có trace, nhưng **không** phải quyết định
  hay khóa hành động.

### 2.4 Hậu kiểm và phiên bản
- Hậu kiểm replay cổng từ byte lưu giữ (cùng rules). Cổng giá thoát dùng cùng quy tắc D1 với mốc review.
- `price_known_at` của outcome là `known_at` đã kiểm của giá thoát.
- Bản ghi của adapter khác (kể cả v1) ⇒ `adapter_code` `RUNNING_CODE_DIFFERS` ⇒ `NOT_ELIGIBLE`. **Không repin** bản ghi cũ.

## 3. Kiểm thử (khóa trước mã v2)
- V3 87 test; lát cắt di trú 25 ca; D1/D2/tamper trong `tests/test_q05q07_d1d2.py`; K5 delta 6 + K5 gốc 19.
- Hồi quy ngoài kho:
  - V3 gốc nguyên byte trên module của PR;
  - lát cắt gốc nguyên byte trên main đã ghim;
  - holdout Gemini raw/diag trên module của PR.
- Hồi quy và holdout cũ **không** phải holdout mới. Không cộng các bộ thành một mẫu số.

## 4. Giới hạn
- **Mốc:** receipt/checkpoint/custodian vẫn là lời khai; K3b-2b BLOCKED (#151/7344549689).
- **Nguồn:** chưa có quyền/nguồn thật (#151/7344625495).
- **Market V3:** vẫn một `period`/`available_at`; mốc riêng nằm ở bản ghi lát cắt (khai báo interface v2), không ở case evaluator.
- **ADV:** cửa sổ ADV vẫn không đi vào case V3 (B5), chỉ được kiểm ở cổng.
- **Phạm vi thử:** chỉ dữ liệu synthetic; không đo hiệu quả kinh tế.

## 5. Adapter v3 (`q05q07-slice-3`) — biên ngày lịch DATE-Q05 (prospective)
Căn cứ: #148/7542444533 §§2–3 (phạm vi đã phân xử) và #148/7543103199 §2 (lệnh BUILD); hợp đồng công khai DATE-Q05
(`PROSPECTIVE_DATE_Q05_CONTRACT.md` `2c591d88…`) và runner gốc (`4484c51e…`). Chỉ đổi biên nhận ngày lịch ở tầng khai báo
và danh tính/phiên bản adapter. Không đổi wire schema, `PROJECTION_RULE`, V3 `q0607` (12/12 pin), Q08, M1 hay tập import.

### 5.1 Quy tắc ngày lịch chính tắc
- Bốn trường ngày, năm vị trí trường–mục đích: `declaration.period` (ENTRY và EXIT), `portfolio.period` (ENTRY),
  `adv_value.window_start` và `adv_value.window_end` (ENTRY, chỉ khi `adv_value` khác `None`).
- Hợp lệ khi và chỉ khi giá trị là `str` ASCII đúng mẫu `YYYY-MM-DD` (10 ký tự), là ngày Gregorian có thật và khứ hồi đúng
  `date.fromisoformat(v).isoformat() == v`. `YYYY-02-29` chỉ được nhận ở năm nhuận Gregorian (2000, 2024, 2028; không 1900, 2100).
- Mọi vi phạm ⇒ đúng một mã `DECLARATION_SCHEMA_INVALID`: basic `YYYYMMDD`, ISO week (`YYYY-Www-D`, `YYYYWwwD`), thiếu số 0,
  có giờ/múi giờ, khoảng trắng/xuống dòng, dấu `/`, chuỗi rỗng, chữ số không ASCII, ngày không tồn tại, thiếu khóa, sai kiểu
  JSON (`None`, số, bool, list, dict).
- Không chuẩn hóa: không đổi chuỗi thô, không sửa dict của caller. `inputs.declaration_sha256` vẫn là `jsha` của khai báo
  nguyên trạng (biểu diễn canon JSON hiện có, không phải lưu giữ byte vận chuyển thô).

### 5.2 Ngắt mạch có chủ đích và phần giữ nguyên
- Tầng khai báo trả `DECLARATION_SCHEMA_INVALID` ⇒ `market_gate` dừng trước mọi kiểm hạ lưu (kể cả khi `decision_at` lỗi):
  `BLOCKED`, `binding`/`adv_money`/`market_projection` là `None`, không dựng `Market`. Trong `decide`: 0 lần gọi evaluator,
  0 bản ghi V3, không khóa giả thuyết; `slice_log` vẫn nhận đúng một bản ghi chặn có trace (`NOT_QUALIFIED` /
  `MARKET_GATE_BLOCKED`). `run_k5` vẫn chạy trước `market_gate` như v2 (không tuyên bố K5 không được gọi).
- EXIT: cổng thoát bị chặn ⇒ không gắn giá thoát (`EXIT_PRICE_NOT_BOUND`), không đủ điều kiện chấm; hậu kiểm không thiết kế lại.
- Giữ nguyên: tiền kiểm D2 `INPUT_NOT_CANONICAL` (NaN/Inf); `adv_value = None` ⇒ `ADV_MONEY_NOT_DECLARED`; trên ngày chính tắc,
  các mã ngữ nghĩa `ADV_WINDOW_INVALID`, `PORTFOLIO_PERIOD_NOT_MARKET_PERIOD`, `WINDOW_END_NOT_MARKET_PERIOD`, các mốc
  available/known/cutoff/độ tươi, K5 và `DECISION_TIME_INVALID`.

### 5.3 Bất tương thích prospective, phiên bản và replay
- Đây là thay đổi **bất tương thích chiều vào** so với v2: có khai báo v2 từng được nhận (ví dụ `adv_value.window_start =
  "20260316"` dẫn tới `PAPER_QUALIFIED_SYNTHETIC_ONLY`) nay bị chặn. Vì vậy `ADAPTER_VERSION` = `q05q07-slice-3` và
  `code_identity()` = `q05q07-slice-3:<sha16>`; năm wire schema giữ nguyên vì cấu trúc bản ghi không đổi.
- Hậu kiểm: `adapter_code` = `MATCH` khi và chỉ khi **cả** `adapter_version` **lẫn** `adapter_sha256` của bản ghi khớp mã đang
  chạy; ngược lại `RUNNING_CODE_DIFFERS` ⇒ `NOT_ELIGIBLE`. Vẫn đánh giá đủ 6 chiều; `NOT_ELIGIBLE` không che `VETO`.
- Bản ghi v2 lưu giữ (#162) replay dưới v3: `RUNNING_CODE_DIFFERS`/`NOT_ELIGIBLE`, không đủ điều kiện chấm, **không repin**.
  Bản ghi v2 từng lọt ngày không chính tắc còn nhận `market_gate_replay` `MISMATCH` ⇒ `VETO`. Lỗi R5 JSON thô của Q07 giữ
  nguyên, không sửa ở đây.

### 5.4 Rollback
- Hoàn tác riêng delta ba tệp về base `ee1687a7…` khôi phục `q05q07_slice.py` SHA-256 `55e4fbe1…` (v2). Dưới bản hoàn tác,
  bản ghi #162 chuẩn replay khớp `postmortem_sha256` `fe77a35f…`; bản ghi sinh dưới v3 thành `RUNNING_CODE_DIFFERS` /
  `NOT_ELIGIBLE`. Không migration dữ liệu, không viết lại bản ghi cũ ở cả hai chiều.

### 5.5 Kiểm thử và giới hạn
- Nối thêm lớp `DATE_Q05_NgayChinhTac` vào cuối `tests/test_q05q07_d1d2.py`; 30 phương thức / 29 test lịch sử giữ nguyên
  byte tiền tố. Chạy bằng pytest như CI; chế độ script `python tests/test_q05q07_d1d2.py` dừng ở `unittest.main()` lịch sử nên
  chỉ chạy 29 test cũ.
- Chỉ synthetic; không đo hiệu quả kinh tế (`economic_edge = NOT_VALIDATED`); không phải dữ liệu thật/PIT. Chưa nghiệm thu:
  cần chấm độc lập (public 16/16 và đề kín), CI và review L-09 khác hãng trên đúng HEAD; chỉ Owner merge.

## 6. Bảo trì ADR-0043 — CASH_LINK cùng tài liệu (maintenance có giới hạn, synthetic only)
Căn cứ: ADR-0043 (`architecture/adr/ADR-0043-bao-tri-cash-link-native.md`, blob `f68cf679…`, gộp qua PR #188, main `c7bcb3de…`,
tree `bf4832a0…`), lệnh BUILD #148/7614736781 §§2–3, nhân chứng native #148/7595972473, khóa công khai 28 nghĩa vụ
(`1c31b9ef…` + addendum `ad55bf66…`). Là bảo trì mới, không mở lại Q06 SR1/#187 hay slot STOP/PARKED.

### 6.1 Thay đổi (chỉ `decision_support/q0607/constraints.py`)
- Thêm vị từ `_cash_link_compatible` cho nhánh `CASH_LINK` cùng tài liệu. Khóa ghép hiện có (entity, regime, doc, ngày đóng,
  scope, currency), thứ tự (B03.70, B01.110) và định danh instance giữ nguyên.
- Cặp trong khóa chỉ được so bằng `_close` khi cả hai `dim = money`, B03 basis ∈ {FY, Q, YTD, TTM} và B01 là `INSTANT` với
  `p_start = p_end` = ngày đóng. Mọi cặp khác trong khóa ⇒ `(None, (b03_fid, b01_fid))` (UNKNOWN): không TRUE/FALSE từ số
  trùng/khác, không xóa fact, instance hay participants. Cặp ngoài khóa vẫn không sinh instance cùng tài liệu.
- Cặp tương thích giữ nguyên `_close` (scale/sign về base, rounding khai báo; thiếu rounding ⇒ UNKNOWN).
- Không đổi: `_close`, `_xreport_compatible`/`CASH_LINK_XREPORT`, `paper.cross_report_links`, `analyze`, thư viện confuser
  `q06-confusers-v1`, `PaperDesk.decide`, reader, schema/wire, 11 module `q0607` còn lại.

### 6.2 Hậu quả và giới hạn phạm vi
- E1/E2 (#7595972473): decoy UNMAPPED B01.110 `money_per_share` cùng tài liệu không còn tạo `DATA_CONTRADICTED:CASH_LINK`
  giả; liên kết tiền thật vẫn TRUE; mâu thuẫn tiền tệ thật vẫn FALSE ⇒ `DATA_CONTRADICTED`; thiếu B01.110 tiền tệ vẫn bị từ
  chối; veto rủi ro/mơ hồ độc lập giữ nguyên (không ép BUY, không coi UNKNOWN là bằng chứng).
- UNKNOWN có thể đổi confuser survival theo luật hiện hành (decoy trùng số không còn loại `SCALE_TABLE` của B03 ⇒
  `AMBIGUOUS` thay vì `IDENTIFIED` giả).
- Ngoài phạm vi, vẫn mở: XREPORT (decoy cùng tài liệu có thể suppress XREPORT; cặp non-money bằng số ở XREPORT), NCI, ID-1,
  durability/replay JSON đĩa (`tuple`/`list` vẫn BLOCKED), full B1–B4.

### 6.3 Pin và replay
- `tests/test_q08q10_slice.py`: literal `Q0607_PINS` (12 pin V3 lịch sử) giữ nguyên; pin bảo trì riêng
  `Q0607_PINS_ADR0043_MAINTENANCE` cùng 12 module, chỉ `constraints.py` đổi `63b78940…` → `52dbd62b…`, 11 module còn lại nguyên
  byte; `running_code_pins()` và trace Q08 khớp pin bảo trì. Ngữ nghĩa thẻ Q08 ngoài digest pin không đổi.
- Bản ghi cũ (V3 và lát cắt #162) replay trên mã mới ⇒ `INCONCLUSIVE` / `RUNNING_CODE_DIFFERS_FROM_LOCKED_PINS`, không đủ
  điều kiện chấm, **không repin**. Bản ghi mới replay `VERIFIED` trên cùng runtime/mã.

### 6.4 Rollback
- Trước merge: bỏ nhánh ứng viên, giữ chứng cứ. Inverse delta 4 tệp về `c7bcb3de…` khôi phục tree `bf4832a0…`, 12/12
  `Q0607_PINS`, replay lịch sử `VERIFIED`; lỗi CASH_LINK lịch sử (E2 ⇒ `DATA_CONTRADICTED:CASH_LINK`) **quay lại**.
- Sau merge: PR hoàn tác riêng (revert đúng commit ADR-0043, giữ commit rời rạc về sau), CI, L-09, Owner merge; không reset
  main, không sửa bản ghi cũ.

### 6.5 Kiểm thử và giới hạn
- Nối lớp `A43_SameDocCashLinkTests` vào cuối `tests/test_q0607_v3.py`; 87 test và helper lịch sử giữ nguyên AST.
- Chỉ synthetic; không nâng capability, không REAL/PIT, `economic_edge = NOT_VALIDATED`. Chưa nghiệm thu: cần public 28/28,
  CI, review nguồn khác hãng trước chấm kín, chấm kín một lần trên đúng HEAD, L-09 GỘP ĐƯỢC; chỉ Owner merge.

## 7. Bảo trì ADR-0046 — XREPORT đúng danh tính và nghĩa vụ quyết định (maintenance có giới hạn, synthetic only)

Căn cứ: ADR-0046 (`architecture/adr/ADR-0046-bao-tri-xreport-dung-danh-tinh.md`, blob `24c99e8b…`, gộp qua PR #198, main
`b5cb89ec…`, tree `14faf7b9…`), lệnh BUILD #148/7673346448 §§2–3 và #148/7673555270, nhân chứng native #148/7666749374, gói
công khai V2 `701f6c9c…`. Là bảo trì XREPORT riêng; không mở lại ADR-0043 same-doc, Q06 SR1 hay slot STOP/PARKED.

### 7.1 Thay đổi (chỉ `decision_support/q0607/paper.py` và `constraints.py`)
- `constraints._xreport_compatible`: cặp `CASH_LINK_XREPORT` chỉ so bằng `_close` khi cả hai `dim = money`, currency xác định và
  bằng nhau, hai fact ở **hai tài liệu khác nhau**; các điều kiện cũ (B03.70 FY, B01.110 `INSTANT` `p_start = p_end` = ngày đóng,
  entity/regime/scope khớp) giữ nguyên. Mọi cặp khác ⇒ `(None, (b03_fid, b01_fid))`. `_close`, nhánh `CASH_LINK` cùng tài
  liệu, `analyze`, thư viện confuser và `evaluate` (ngoài vị từ) không đổi.
- `paper.cross_report_links` (gọi không roster) **không đổi**: cùng tập cặp, cùng trace, kể cả nhánh broad same-doc.
- `paper._xreport_obligations`: với mỗi B01.110 được chọn (`f110`) và mỗi tài liệu B03 của closure khác tài liệu của `f110`
  (đúng roster R2(a) cũ), lấy anchor B03 trực tiếp trong tài liệu đó từ input được chọn và `hypothesis.supporting_fact_ids`;
  anchor phải cùng một danh tính (entity, regime, scope, basis, `p_start`, `p_end`, dim, currency), là FY money và tương thích
  `f110`. Chọn đúng một lineage head B03.70 cùng danh tính trong tài liệu; cohort as-of qua `DocMeta.cohort`; resolve khóa kinh
  tế của `f110` trên mọi observation cùng khóa tại cut bằng `resolve_observations` (cùng backing/`target_of`). Chỉ khi
  `RESOLVED`, head đúng `f110`, nằm trong cohort và cặp qua `_xreport_compatible` mới lập cặp; ngược lại UNKNOWN với lý do
  `B03_ANCHOR_MISSING`, `B03_ANCHOR_IDENTITY_CONFLICT`, `B03_ANCHOR_NOT_FY_MONEY`, `B03_ANCHOR_INCOMPATIBLE_WITH_SELECTED_CASH`,
  `NO_B03_70_IN_DOCUMENT`, `MULTIPLE_B03_70_HEADS_FOR_ANCHOR_IDENTITY`, lý do cohort gốc, `EFFECTIVE_B01_110_<status>`,
  `EFFECTIVE_B01_110_IS_NOT_SELECTED_CASH`, `EFFECTIVE_B01_110_OUTSIDE_COHORT` hoặc `PAIR_NOT_XREPORT_COMPATIBLE`.
- `PaperDesk.decide`: link = cặp lịch sử theo thứ tự cũ + cặp của nghĩa vụ chưa có (sắp theo ID đầy đủ); trace = trace lịch sử +
  một dòng `XREPORT_OBLIGATION_LINKED|UNKNOWN` cho mỗi nghĩa vụ. Consumer R2(a) chỉ chấp nhận đúng cặp của nghĩa vụ và chỉ khi
  cặp được evaluate: `CROSS_STATEMENT` tắt hoặc thiếu instance ⇒ `LINK_NOT_EVALUATED`; UNKNOWN ⇒ `LINK_NOT_EVALUABLE`; FALSE vẫn
  là `DATA_CONTRADICTED`. Không thêm field wire; `derive_inputs`, `_lookup`, `resolve_key`, `_closure`, kernel, view, FactStore,
  registry, schema, policy, valuation, risk không đổi.

### 7.2 Hậu quả và giới hạn phạm vi
- Decoy B01.110 cùng tài liệu B03 (sai chiều, sai basis) không còn xóa nghĩa vụ chéo: cặp tiền đúng ID được khôi phục, 6
  confuser `SCALE_DOC`/`SCALE_TABLE` của tài liệu sửa đổi trở về bị loại bằng ràng buộc; quyết định bằng quyết định của thế giới
  không decoy. Mâu thuẫn tiền thật (kể cả cặp lịch sử ngoài roster và CASH_LINK cùng tài liệu) vẫn veto.
- Full amendment tự nhất quán không sinh link mới ngoài roster; partial amendment có nghĩa vụ thật được đối chiếu đúng ID; số
  trùng nhưng sai version hiệu lực bị gọi tên. Cặp phi tiền tệ lịch sử chỉ còn UNKNOWN (chẩn đoán), không TRUE/FALSE.
- Ngoài phạm vi, vẫn mở: NCI, ID-1, B03 reader, durability/replay JSON đĩa, full B1–B4, mọi REAL/PIT.

### 7.3 Pin và replay
- `tests/test_q08q10_slice.py`: `Q0607_PINS` (V3) và `Q0607_PINS_ADR0043_MAINTENANCE` giữ nguyên literal; map mới
  `Q0607_PINS_ADR0046_MAINTENANCE` cùng 12 module, đổi đúng `constraints.py` `52dbd62b…` → `313f8e17…` và `paper.py` `e78d3c29…`
  → `4430b3e9…`, 10 module còn lại nguyên byte; `running_code_pins()` và trace Q08 khớp map mới, ngữ nghĩa thẻ Q08 ngoài digest
  pin không đổi.
- Bản ghi cũ (V3, base ADR-0046, lát cắt #162) replay trên mã mới ⇒ `INCONCLUSIVE` / `RUNNING_CODE_DIFFERS_FROM_LOCKED_PINS`,
  không đủ điều kiện chấm, **không repin**. Bản ghi mới replay `VERIFIED` trên cùng mã/runtime.

### 7.4 Rollback
- Trước merge: bỏ nhánh ứng viên, giữ chứng cứ. Inverse delta 5 tệp về `b5cb89ec…` khôi phục tree `14faf7b9…` và map ADR-0043;
  hành vi XREPORT lịch sử (decoy làm mất link) **quay lại**.
- Sau merge: PR hoàn tác riêng, CI, L-09, Owner merge; không reset main, không sửa bản ghi cũ.

### 7.5 Kiểm thử và giới hạn
- Nối lớp `A46_XReportIdentityTests` vào cuối `tests/test_q0607_v3.py`; 95 test và helper lịch sử giữ nguyên AST.
- Chỉ synthetic; không nâng capability, không REAL/PIT, `economic_edge = NOT_VALIDATED`. Chưa nghiệm thu: cần kết quả public V2
  trên đúng HEAD, CI, review nguồn khác hãng trước chấm kín, chấm kín một lần trên đúng HEAD, L-09 GỘP ĐƯỢC; chỉ Owner merge.
