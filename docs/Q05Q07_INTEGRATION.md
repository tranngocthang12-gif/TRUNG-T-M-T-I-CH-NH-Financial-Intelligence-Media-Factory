# Q05 → Q06 → Q07 — tích hợp lát cắt quyết định synthetic (V3 đóng băng + biên K5 có bảo vệ)

Gói tích hợp theo #148/7345269730 (lệnh 06). Phạm vi **synthetic only**. Không mở REAL, Ledger, legacy, QĐ-B1, tiền, API.
`real_case_authorized=false`, `REAL_CASE_PIT_ADAPTER_NOT_READY`, `economic_edge=NOT_VALIDATED`,
`causal_attribution=NOT_IDENTIFIED`.

## 1. Bố trí và nguồn

| Đường dẫn | Nguồn | Quy tắc |
|---|---|---|
| `decision_support/q0607/` (12 tệp) | V3 đóng băng, ZIP `890c61c9…691e1`, tree `7805959f…ce72` | **Nguyên byte**. Thư mục chỉ chứa đúng 12 tệp `.py`, vì `running_code_pins()` băm mọi `*.py` trong thư mục gói. V3 dùng import tương đối nên chạy được dưới tên `decision_support.q0607` |
| `decision_support/market_window.py` | delta K5 G10/G11/G12 (`6488dd73…` → `2e2d9c75…`, diff `12cfaa8f…`) | Áp nguyên văn: G10 `TIMESTAMP_CONFLICT` theo ngày; G11 đếm khối lượng bằng `Decimal`→`int`; G12 `conditional_blocked_by` khi receipt được chọn là late claim |
| `decision_support/q05q07_slice.py` | lát cắt Claude `18b545c4…` (v1) → adapter v2 | Cổng thị trường, bản ghi lát cắt, hậu kiểm. Không engine mới |
| `tests/test_q0607_v3.py` | bộ 87 test V3 | Chỉ đổi khối đường dẫn và tiền tố import `q0607` → `decision_support.q0607` |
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
