# Q06 → Q08 → Q09 → Q10 — lát cắt phân tích synthetic (hợp đồng tích hợp)

Lệnh 09 (#148/7352185684), kế thừa #148/7332690571, 7345500418, 7345581463, 7346484864, 7351845835. Phạm vi **synthetic,
diagnostic_only**. Không mở REAL, Ledger, legacy, QĐ-B1, Q11–Q15, tiền hay API.

| Nhãn bắt buộc | Giá trị |
|---|---|
| `economic_edge` | `NOT_VALIDATED` |
| `real_case_authorized` | `false` |
| `real_case` | `REAL_CASE_PIT_ADAPTER_NOT_READY` |
| `causal_attribution` | `NOT_IDENTIFIED` |
| `decision_authorized` | `false` |
| `diagnostic_only` | `true` |
| `q07_gate` | `NOT_INVOKED_UNCHANGED` |

Thẻ phân tích không có hành động, khối lượng hay giao dịch. Cổng Q07 không bị gọi, không bị sửa.

## 1. Bố trí

| Đường dẫn | Vai trò | Quy tắc |
|---|---|---|
| `decision_support/valuation_constrained.py` | Q09: port STEADY_STATE và TWO_STAGE_LEAD từ gói Claude Q09 (`9fb287da…01f9`), sửa D01–D06 | Hàm thuần, `Fraction` chính xác. **Không FIXED_RR**: `dcf`/`implied_growth` của main đủ cho FCFF tăng trưởng cố định |
| `decision_support/macro_bridge.py` | Q08: cơ chế FX/lãi suất hai kỳ, cầu EBIT → NOPAT → FCFF theo kỳ, lịch lãi vay, so baseline `propagate` | Hàm thuần. `propagate` giữ nguyên, chỉ dùng làm baseline so sánh theo kỳ |
| `decision_support/q08q10_slice.py` | Consumer read-only duy nhất: đọc Q06 as-of, gọi Q08/Q09/Q10, thẻ có phiên bản, phát lại, CLI `--demo` | Không ghi store, không gọi evaluator/PaperDesk, không khóa giả thuyết |
| `tests/_q08q10_oracle.py` | Oracle độc lập (`Fraction`, không import mã thực thi) | Cùng ghế tác giả: kiểm tính toán, **không** phải holdout |
| `tests/test_q09_constrained.py`, `tests/test_q08q10_slice.py` | Ca khóa trước mã | Chạy đỏ trước khi có mã |

Không sửa: 12 tệp `decision_support/q0607/` (pin trong test), `decision.py`, `policy.py`, `q05q07_slice.py`, K5
(`market_window.py`), `scenarios.py`, `valuation.py`, `experience.py`, `facts.py`, ledger, legacy, ruleset, safety, schema.

## 2. Q06 as-of (đầu vào)

- Đọc bằng API công khai: khung `{version_id: interp_from(v)}` của `FactStore.known_observations(cutoff)` rồi
  `paper.resolve_key(frame, key, period, cutoff, store, entity, scope, currency, dim=…)` với **khóa kinh tế đầy đủ**
  (statement, row, basis, kỳ đầy đủ start/end, entity, scope, dim, currency).
- Chỉ nhận `RESOLVED`. `NONE` ⇒ `NOT_AVAILABLE:<tên>`; cùng dòng/kỳ nhưng khác dim/currency ⇒ `UNIT_MISMATCH:<tên>`;
  `AMBIGUOUS` ⇒ `AMBIGUOUS:<tên>`; chiều bằng chứng `CONTRADICTED`/`CONFLICTED` ⇒ `EVIDENCE_CONTRADICTED:<tên>`.
  Không lùi về kỳ cũ, không tự điền.
- Lineage mỗi dữ kiện: khóa đầy đủ, `version_id`, `doc_sha256`, `available_at`, `recorded_at`, trạng thái chiều bằng
  chứng `store.status(…, at=cutoff)`. Nhãn `SYNTHETIC_UNVERIFIED`. Không thêm trust, verifier hay sự kiện xác minh.
- Revision ghi sau cutoff không nhìn thấy (`require_recorded`), nên sửa dữ liệu tương lai không đổi thẻ as-of.

Fixture `SYNTH_STEEL` FY2025 hợp nhất (một báo cáo năm hư cấu, ghi 2026-03-30). Đơn vị Q06: `VND_BN` = money/VND/10^9,
`USD_MN` = money/USD/10^6, `MN_SHARES` = shares/10^6, `RATIO`.

| Tên | Dòng | Kỳ | Đơn vị | Giá trị |
|---|---|---|---|---|
| revenue | B02.10 | FY2025 | VND_BN | 60000 |
| revenue_domestic, revenue_export | NOTE_SEGMENT.REV_DOM, REV_EXP | FY2025 | VND_BN | 42000, 18000 |
| revenue_export_usd | NOTE_SEGMENT.REV_EXP_USD | FY2025 | USD_MN | 720 |
| import_cost, import_cost_usd | NOTE_COST.IMPORT_MATERIALS, IMPORT_MATERIALS_USD | FY2025 | VND_BN, USD_MN | 30000, 1200 |
| other_cash_opex | NOTE_COST.OTHER_CASH_OPEX | FY2025 | VND_BN | 15000 |
| da, capex_cash | B03.02, B03.21 | FY2025 | VND_BN | 5000, −9000 |
| chg_receivables, chg_inventory, chg_payables | B03.09, B03.10, B03.11 | FY2025 | VND_BN | −1000, −1500, 1000 |
| interest_expense | B02.23 | FY2025 | VND_BN | 1750 |
| cit_rate | NOTE_TAX.CIT_RATE | FY2025 | RATIO | 0.2 |
| cash, receivables, inventory, payables | B01.110, 130, 140, 311 | 31/12/2025 | VND_BN | 5000, 7000, 8000, 5000 |
| debt_fixed, debt_floating | NOTE_DEBT.FIXED_PRINCIPAL, FLOATING_PRINCIPAL | 31/12/2025 | VND_BN | 15000, 10000 |
| debt_fixed_rate, debt_floating_spread | NOTE_DEBT.FIXED_RATE, FLOATING_SPREAD | 31/12/2025 | RATIO | 0.07, 0.02 |
| shares_out, dilutive_shares | NOTE_SHARES.SHARES_OUT, DILUTIVE_POTENTIAL | 31/12/2025 | MN_SHARES | 6000, 150 |

**Dẫn xuất (công thức ghi trong thẻ):**
- EBIT = revenue − import_cost − other_cash_opex − da.
- Capex = −capex_cash.
- ΔNWC = −(chg_receivables + chg_inventory + chg_payables).
- Nợ gộp = debt_fixed + debt_floating; cổ phiếu pha loãng = shares_out + dilutive_shares (pha loãng do người khai, không
  tính treasury method).
- Tỷ lệ NWC = (receivables + inventory − payables) / revenue; tỷ trọng nội địa α = revenue_domestic / revenue.

**Kiểm nhất quán (chặn):**
- `SEGMENT_SUM_MISMATCH`: REV_DOM + REV_EXP ≠ revenue.
- `EXPOSURE_INCONSISTENT`: tỷ giá ngầm định revenue_export/revenue_export_usd hoặc import_cost/import_cost_usd khác giả định
  `A_FX_BASE`.

V3 `derive_inputs` (`fcff_proxy` = CFO + CFI, nợ ròng giả định không nợ) **không** được dùng hay đổi tên thành FCFF.

## 3. Q09 — `valuation_constrained` (port + D01–D06)

### 3.1 Đầu vào typed (D04)
- Ngữ cảnh: `entity`, `scope`, `currency`=`VND`, `base_period` {start, end, basis=`FY`}, `balance_date`, `valuation_date`,
  `cutoff` (có múi giờ). Thiếu, rỗng, sai kiểu ⇒ `METADATA_INVALID`.
- Đại lượng: `value`, `unit`, `currency`, `entity`, `scope`, `period` {start, end, basis}, `available_at`, `provenance` {kind, ref}.
  - Dòng chảy dùng đúng `base_period`; số dư là INSTANT tại `balance_date`.
  - `NONE` là `currency` của đại lượng không phải tiền.
  - `kind` thuộc {`Q06_RESOLVED_SYNTHETIC`, `DERIVED_FROM_Q06`, `DERIVED_FROM_BRIDGE`, `SYNTHETIC_ASSUMPTION`,
    `SCENARIO_ASSUMPTION`, `SYNTHETIC_FIXTURE`}. Nhãn khác, ví dụ `VERIFIED`, ⇒ `CLAIM_NOT_ACCEPTED`. Lời khai không thành
    chứng cứ.
- Lỗi:
  - thiếu/rỗng/sai kiểu/khung kỳ sai cơ sở ⇒ `METADATA_INVALID`;
  - đúng kiểu nhưng khác thực thể/kỳ/phạm vi ⇒ `PERIOD_SCOPE_MISMATCH`;
  - đơn vị/tiền tệ ⇒ `UNIT_MISMATCH`;
  - `available_at` > cutoff ⇒ `AS_OF_VIOLATION`.
- Giá: `price_date` = `valuation_date`, `available_at` ≤ cutoff.
- Số: int, chuỗi thập phân/phân số chuẩn (không khoảng trắng, `_`, NaN/Inf, số mũ > 30), `Decimal` hữu hạn hoặc `Fraction`.
  `float`/`bool` ⇒ `INVALID_INPUT`; `None` ⇒ `MISSING_INPUT`.

### 3.2 Cầu (D02)
- `fcff_identity(ebit, t, da, capex, ΔNWC)` là công thức duy nhất: NOPAT = EBIT(1 − t), FCFF = NOPAT + D&A − Capex − ΔNWC,
  tái đầu tư ròng = Capex − D&A + ΔNWC. Q08 dùng lại đúng hàm này.
- Lãi vay **không** vào FCFF:
  - `INTEREST_DOUBLE_COUNT` chỉ khi lãi > 0 **và** FCFF báo cáo = FCFF − lãi(1 − t);
  - lãi = 0 không bị chặn.
- NOPAT khác EBIT(1 − t) ⇒ `BRIDGE_INCONSISTENT`.
- FCFF gốc ≤ 0 với NOPAT > 0 được giữ, kèm cờ `BASE_FCFF_NONPOSITIVE`.
- Vốn chủ (mỗi thành phần đúng một lần, cùng phạm vi):
  - `net_debt` hoặc (`gross_debt` + `cash`); khai cả hai ⇒ `CASH_DOUBLE_COUNT_RISK`.
  - `diluted_shares` hoặc (`basic_shares` + `dilutive_shares`); khai cả hai ⇒ `DILUTION_DOUBLE_COUNT_RISK`.
  - `minority_interest`, `preferred` mỗi khoản một lần.

### 3.3 Miền (D01) và ổn định (D03)
- Một hàm `domain_check` dùng chung cho xuôi (g_lo = g_hi = g) và ngược. Miền **khai báo của mô hình, không phải luật kinh tế**:
  - `G_FLOOR` ⇒ g ≥ −0,10;
  - `SELF_FINANCING` ⇒ g/ROIC_mới ≤ 1;
  - 0 ≤ g_T/ROIC_T ≤ 1; 0 < ROIC ≤ 1; NOPAT₁ > 0.
  - Vi phạm ⇒ `OUTSIDE_DOMAIN` (hoặc `UNSUPPORTED` với tham số mô hình), kèm `domain_rule` giống nhau cho xuôi và ngược.
- Sàn chênh lệch (D06): `SPREAD_FLOOR` = `Fraction(str(MIN_DECISION_SPREAD))` = 1/100; trần terminal `TERMINAL_CAP` = 99/100.
  - Một giai đoạn: W − g ≥ 1/100. Hai giai đoạn: W − g_T ≥ 1/100.
  - Chính xác hữu tỷ, cùng nghĩa với `decision_spread_ok` của main; không nới cổng.
  - Vi phạm ⇒ xuôi `NEEDS_REVIEW` (vẫn kèm số), ngược `NEEDS_REVIEW` (không giải).
- `stability(m, g)` (một hàm, cùng nghĩa ở xuôi và ở từng nghiệm ngược) trả: g, tỷ trọng terminal, chênh lệch, RR tại g, và lý do
  (`TERMINAL_FRACTION_ABOVE_CAP`, `SPREAD_BELOW_FLOOR`, `EV_NONPOSITIVE`).
- Mỗi nghiệm:
  - mang thêm `root_flags` (`BOUNDARY_ROOT`, `TANGENT_ROOT`);
  - `eligibility` = `STABLE_FOR_DIAGNOSTIC` hoặc `NEEDS_REVIEW`.
- Kết quả ngược tách:
  - `status` = chứng nhận toán học (`UNIQUE_ROOT`/`MULTIPLE_ROOTS`/`NO_ROOT_PROVEN`/`ROOT_CONTINUUM`);
  - `eligibility.status` = `ALL_ROOTS_STABLE`/`ROOTS_NEED_REVIEW`/`NOT_APPLICABLE`.
- Không có quyền quyết định ở bất kỳ nhánh nào.

### 3.4 Chứng nhận nghiệm (D05)
- Sturm trên phần square-free, hệ số hữu tỷ. Bội nghiệm lấy từ phân rã square-free Yun:
  - nghiệm chính xác: đánh giá từng nhân tử tại đúng điểm;
  - nghiệm khoảng: đếm Sturm từng nhân tử trên đúng khoảng (lo, hi] đã cô lập.
  - Không dùng cửa sổ lấn sang nghiệm kề.
- Nhân tử square-free bậc 1 ⇒ nghiệm hữu tỷ chính xác.
- Đa thức hằng:
  - 0 ⇒ `ROOT_CONTINUUM`;
  - khác 0 ⇒ `NO_ROOT_PROVEN`, `proof` = `CONSTANT_NONZERO`.
- N = 1 ⇒ `proof.shape` = `CONSTANT_IN_G` (không còn nhãn `MONOTONE`).
- Giới hạn:
  - bậc ≤ 30;
  - độ dài bit hệ số ≤ 20000;
  - ngân sách bước hữu hạn;
  - vượt giới hạn ⇒ `INCOMPLETE_UNCERTIFIED_MODEL`, không trả `NO_ROOT` giả.

### 3.5 Cầu → dự báo (D06)
- `nopat_next_from_bridge`: NOPAT₁ = NOPAT₀ + ρ × tái đầu tư ròng₀ + ΔNOPAT₁(Q08). ρ là giả định chuyển kỳ khai rõ, nhất quán
  quy ước "vốn năm t tạo NOPAT năm t+1" của TWO_STAGE_LEAD.
  - `provenance.kind` = `DERIVED_FROM_BRIDGE`, có công thức và tham chiếu cầu.
  - Thiếu ρ ⇒ `MISSING_INPUT`; NOPAT₀ ≤ 0 ⇒ `UNSUPPORTED`.
- Phương pháp chính: TWO_STAGE_LEAD từ NOPAT₁. Xuôi (g giả định) và ngược (giá) dùng cùng đầu vào, cùng `input_digest`.
- Đối soát: `reconcile_explicit_path` thay hai kỳ đầu bằng ΔFCFF/ΔNOPAT tường minh của Q08 rồi tiếp nối cùng mô hình. Chỉ báo
  chênh lệch (`RECONCILIATION_ONLY_NOT_ADDED`), **không** cộng vào EV chính.
- Không trung bình nghiệm; báo vùng điều kiện (lưới W × ROIC_mới, miền g_hi giới hạn ở ROIC_mới) và đối soát làm phản chứng.

### 3.6 Mapping hồi quy với gói Q09 gốc
- 50 ca gốc chạy **ngoài kho** bằng harness gốc nguyên byte (`chay_q09.py`) với một shim dịch hợp đồng:
  - `CTX`/kỳ `FY2025` → khung đầy đủ;
  - số dư → INSTANT 31/12/2025;
  - thêm entity `SYNTH_STEEL`, mốc as-of, provenance `SYNTHETIC_ASSUMPTION`.
- Oracle gốc và fixture gốc không sửa.
- Bảy ca FIXED_RR (A2×6, A3) **ngoài phạm vi port**:
  - chúng kiểm tương đương với `dcf`/`implied_growth` main;
  - main không đổi, nên được chạy riêng trên solver gốc làm baseline.
- Đột biến M01–M10 port sang mã mới, mỗi đột biến một dòng tương ứng. M07 (terminal FIXED_RR) ánh xạ sang terminal TWO_STAGE.
- Thêm đột biến D01–D06 riêng. Kết quả ở gói bàn giao, không phải holdout.

## 4. Q08 — `macro_bridge` (hai kỳ FY2026, FY2027)

**Cú sốc chung:**
- VND mất giá s = 10% so với USD từ đầu FY2026 (tỷ giá gốc S₀ = 25000 VND/USD);
- lãi tham chiếu +2 điểm % từ đầu FY2026.
- Cả hai là `SCENARIO_ASSUMPTION`, không phải dự báo.

**Hai kịch bản cạnh tranh** (cơ chế khác nhau, có điều kiện, không nhân quả):

| Kịch bản | Pass-through π | Trễ | Độ co giãn cầu nội địa ε |
|---|---|---|---|
| `S1_IMPORT_PARITY` | 0,9 | 1 kỳ | −0,5 |
| `S2_DOMESTIC_COMPETITION` | 0,2 | 0 | −1,5 |

`BASELINE` là không có cú sốc.

**ΔEBIT kỳ t** (exposure giữ ở mức FY2025, khai báo `FY2025_STRUCTURE_HELD`; quy đổi VND_BN = USD_MN × tỷ giá/1000).
Tổng các đóng góp đúng bằng ΔEBIT:

| Đóng góp | Công thức |
|---|---|
| `export_translation` | REV_EXP_USD·S₀·s |
| `import_cost_spot` | −IMP_USD·S₀·s |
| `hedge_settlement` | h·(IMP_USD − REV_EXP_USD)·S₀·s, chỉ FY2026 (forward = S₀, không điểm kỳ hạn); h = 0,5 |
| `commercial_pass_through` | REV_DOM·p, với p = π·α·IMP_USD·S₀·s/REV_DOM từ kỳ 1 + trễ |
| `demand_volume` | v·[REV_DOM(1 + p) − α(IMP_USD·S₀(1 + s) + OPEX)], với v = ε·p |

- Phòng hộ tài chính và chuyển giá thương mại là hai cơ chế riêng trên hai dòng khác nhau. Pass-through tính trên chi phí giao
  ngay của thị trường. Không lấy tích (1 − h)(1 − π) trên cùng một exposure.
- ΔDoanh thu = REV_DOM[(1 + p)(1 + v) − 1] + REV_EXP_USD·S₀·s.
- ΔNWC_t = tỷ lệ NWC × (ΔDoanh thu_t − ΔDoanh thu_{t−1}).
- ΔD&A = ΔCapex = 0 là giả định khai rõ (`A_DA_SHOCK`, `A_CAPEX_SHOCK`), không phải mặc định.
- `period_bridge(base, delta, t)` trả mức cơ sở / delta / mức kịch bản. Mọi khoản phải khai; thiếu ⇒ `MISSING_INPUT`, không tự
  điền 0.
- Thiếu π, trễ hoặc ε của một kịch bản ⇒ kịch bản đó `UNKNOWN` (`missing`), Q09 của nó `NOT_COMPUTED_Q08_UNKNOWN`. 0 khai rõ là
  hợp lệ.
- Kênh không mô hình hóa (`RATE_TO_DEMAND`, `EXPORT_PRICING_TO_MARKET`) liệt kê `UNKNOWN`, không gán 0 ngầm.

**Lãi vay:**
- Tranche cố định 15000 @7% đáo hạn cuối FY2026, tái tài trợ ở lãi tham chiếu + spread (giả định `A_DEBT_FIXED_MATURITY`).
- Tranche thả nổi 10000 tái giá đầu mỗi kỳ.
- Lịch lãi tách khỏi FCFF (`included_in_fcff=false`). WACC là giả định kịch bản riêng, không suy từ lãi vay.

**Baseline `propagate` theo kỳ:**
- Cùng exposure/cú sốc/đơn vị. Horizon = 365 (FY2026), 730 (FY2027) ngày từ 31/12/2025; trễ cạnh = 1 + 365·L. Hết hạn phòng hộ
  là một cạnh âm trễ 366.
- So sánh: bậc nhất chính xác + tương tác bậc hai chính xác = ΔEBIT; `propagate` khớp phần bậc nhất.
- Giá trị thêm của Q08 chỉ là: tương tác chính xác, ΔNWC theo kỳ, cầu EBIT→NOPAT→FCFF, tách lãi vay, thiếu ⇒ UNKNOWN.
  `propagate` không phải tổng FCFF nhiều kỳ.

## 5. Q10 — BH-21, BH-25, BH-48 (sổ hiện hành, cấp NHỚ)

- Đọc `library/kinh_nghiem/SO_KINH_NGHIEM.md` bằng `tools.experience_audit.parse_lessons`, ghim SHA-256. Ba dòng phải ở cấp
  `NHỚ`.
- `SourceAttribution("NHỚ", tác giả, tên sách)` tách từ cột nguồn. Đánh giá bằng `experience.evaluate_application`. Kho fact id:
  `Q06:<tên>` đã RESOLVED và `ASSUMPTION:<id>` đã kiểm nhãn.

| Bài | Đầu vào bắt buộc | Kết quả demo | Ảnh hưởng |
|---|---|---|---|
| BH-21 | trạng thái tín dụng/lãi suất as-of (`MARKET:CREDIT_CONDITIONS_ASOF`) | `INSUFFICIENT_EVIDENCE` | lịch lãi chỉ là số học kịch bản, không nói vị trí chu kỳ |
| BH-25 | nhóm so sánh có quyền, cohort trưởng thành, khóa thời điểm (`PEER:ROIC_PERSISTENCE_COHORT_ASOF`) | `INSUFFICIENT_EVIDENCE`, `base_rate=UNKNOWN`, không tạo prior | nghiệm g không xếp hạng theo độ hợp lý |
| BH-48 | nhãn giả định của mọi đầu vào FX/lãi suất | `APPLICABLE_FOR_RESEARCH` (attribution `UNVERIFIED`) | đầu vào vĩ mô gắn nhãn khác giả định ⇒ thẻ `BLOCKED` (`MACRO_INPUT_NOT_ASSUMPTION`) |

- Mỗi bài: điều kiện/ngoại lệ, câu hỏi có thể bác bỏ, ảnh hưởng tới phân tích. `probability_adjustment=NONE`,
  `decision_effect=NONE`.
- Ba bài **không** là Q10 hoàn thành (`PARTIAL_3_LESSONS_NOT_Q10_COMPLETE`). Không học lại sách, không tăng quota.

## 6. Thẻ, phát lại, CLI

- `analyze(store, cutoff, assumptions, price, ledger)` ⇒ thẻ `Q08Q10_SYNTHETIC_ANALYSIS_CARD_v1`, adapter `q08q10-slice-1`.
  - `status` = `DIAGNOSTIC_ONLY`. Nếu một cổng chặn ⇒ `BLOCKED`, kèm `blocked_reasons`, không có `q09`.
  - Các mục: `limits`, `as_of`, `q06` (facts + derived), `assumptions`, `q08`, `q09`, `q10`, `trace` (pin mã, gồm 12 tệp
    q0607; pin đầu vào: chain head as-of, SHA giả định/giá/sổ), `card_sha256`.
- Số hữu tỷ tuần tự hóa chính xác:
  - thập phân hữu hạn khi mẫu số chỉ có ước 2 và 5;
  - ngược lại `p/q` tối giản.
- Đầu ra không có khóa chứa mean/average/point/action/buy/sell/target/quantity/order/trade (trừ `target_enterprise_value`,
  `target_price`).
- `replay(card, store, …)`:
  - `REPLAY_MATCH` khi tính lại trùng SHA;
  - `CARD_HASH_MISMATCH` khi thẻ bị sửa;
  - `INPUT_PIN_MISMATCH` khi đầu vào đổi;
  - `RUNNING_CODE_DIFFERS` khi mã đổi.
- `python -m decision_support.q08q10_slice --demo`: in thẻ demo ra stdout, tất định, không ghi tệp.

## 7. Bảng ca (khóa trước mã)

| Nhóm | Ca | Kỳ vọng |
|---|---|---|
| Seed cầu | EBIT 10000, t 0,2, D&A 5000, Capex 9000, ΔNWC 1500; Δ(−1000, 0, +200, +100) | NOPAT 8000 → 7200, FCFF 2500 → 1400, ΔNOPAT −800, ΔFCFF −1100; thiếu Δ ⇒ `MISSING_INPUT` |
| Q08 | ΔEBIT S1 FY2026/27 | −600 / +458,475 |
| Q08 | ΔEBIT S2 FY2026/27 | −312,3 / −912,3 (trái dấu S1 ở FY2027) |
| Q08 | ΔNWC S1 / S2 | 300, 150,4125 / 263,95, 0 |
| Q08 | phòng hộ, pass-through | phòng hộ 600 chỉ FY2026; S1 pass-through FY2026 = 0 |
| Q08 | lãi vay Δ FY2026/27 | 200 / 500, không vào FCFF; cú sốc lãi = 0 không đổi ΔFCFF |
| Q08 | biên | thiếu ε ⇒ UNKNOWN; ε = 0 khai rõ ⇒ OK; cú sốc 0 ⇒ mọi Δ = 0; NaN/Inf/float/bool ⇒ `INVALID_INPUT` |
| Q09 NOPAT₁ | BASELINE / S1 / S2 | 8660 / 8180 / 8410,16 (`DERIVED_FROM_BRIDGE`) |
| Q09 | xuôi g = 0,05, ngược giá 12800 | EV và nghiệm khớp oracle; đối soát khác EV chính ở S1, không cộng |
| D01 | P01 g 0,16 > ROIC 0,15; P02 g −0,2 | `OUTSIDE_DOMAIN` cả xuôi và ngược, cùng `domain_rule` |
| D02 | P03 lãi 0 | OK; FCFF báo cáo 1060 với lãi 1800 ⇒ `INTEREST_DOUBLE_COUNT` |
| D03 | P04 N 2, W 0,02, g_T 0,01, g 0,15 | xuôi `NEEDS_REVIEW` (101/102); ngược `UNIQUE_ROOT` + `ROOTS_NEED_REVIEW`, cùng `stability` |
| D04 | P05 bỏ period/scope | `METADATA_INVALID`; nhãn tự khai `VERIFIED` ⇒ `CLAIM_NOT_ACCEPTED` |
| D05 | P08 x(x + 10⁻¹⁶)² | −10⁻¹⁶ bội 2, 0 bội 1; P07 N = 1 ⇒ `CONSTANT_IN_G` |
| D06 | P06 W 0,1, g_hi 0,09 | không `NEEDS_REVIEW`, nghiệm chính xác 0,05; g_hi 0,0901 ⇒ `NEEDS_REVIEW` |
| Hồi quy | B1, B2, B3, B3b, B4, B6, B6m, B7, B8, B10, C1, C2, C4, C5, D1, D2, D9, D11, D12, B12 | như gói gốc (port) |
| Cổng Q06 | thiếu, cutoff cũ, ambiguous, sai đơn vị, sai cơ sở kỳ, tỷ giá ngầm định lệch, tổng segment lệch | `BLOCKED` đúng mã |
| As-of | revision ghi sau cutoff | thẻ cùng cutoff trùng SHA; cutoff sau dùng trị mới |
| Phát lại | trùng / sửa thẻ / đổi giả định | `REPLAY_MATCH` / `CARD_HASH_MISMATCH` / `INPUT_PIN_MISMATCH` |
| Bất biến | q0607 12/12 pin, store chỉ đọc, đầu vào không bị sửa, CLI tất định | đúng |

## 8. Giới hạn

- Exposure giữ ở mức FY2025 (không co giãn theo tăng trưởng). Không có stub kỳ:
  - dòng tiền cuối năm t = 1..N tính từ ngày định giá;
  - lệch giữa ngày định giá và 31/12 được ghi, không mô hình hóa.
- Phương pháp chính một NOPAT₁ mang tác động FY2026 sang mọi năm sau. Đối soát hai kỳ cho thấy chênh lệch đó; không tự chọn
  phương pháp "đúng".
- Pass-through, độ trễ, độ co giãn, phòng hộ, ρ, WACC, ROIC đều là giả định synthetic chưa hiệu chỉnh. Không có dữ liệu thị
  trường, nhóm so sánh hay quyền nguồn thật.
- Oracle và fixture cùng ghế tác giả: hồi quy/kiểm tính toán, không phải holdout, không phải review khác hãng.

## 9. Kết quả thực chạy (sau mã; giữ nguyên các mục 1–8 đã khóa)

- **Khóa trước mã:** commit `5a16e6a`; chạy đỏ: 2 lỗi import ở bước collection, exit 2.
- **Sửa sau khóa** (công khai, không đổi giá trị kỳ vọng hay oracle), commit `d96eac7`:
  1. helper `_q` của `test_q09_constrained.py` trùng tên tham số với khóa ghi đè, gây TypeError ở 7 ca con trước khi mã chạy;
  2. khóa `first_order_exact` chứa token cấm `order` mà chính bộ test khẳng định, nên đổi tên thành `linear_terms_exact`.
- **Bổ sung sau khóa:** `q09.baseline_main` cùng một test, ghi rõ không thuộc bộ khóa.
- **Test mới:** `test_q09_constrained.py` 33 test; `test_q08q10_slice.py` 30 test (29 khóa + 1 bổ sung).

**Hồi quy Q09 gốc ngoài kho** (harness/oracle/fixture nguyên byte + shim §3.6):
- 43/43 ca trong phạm vi đạt;
- 7 ca FIXED_RR ngoài phạm vi port, trả `INCOMPLETE_UNCERTIFIED_MODEL`;
- đồng nhất thức 288/288, monotone 63, trái dấu 9 (0 cực trị trong miền);
- hai lượt tất định.
- Gói gốc trên main `a26c4b1`: 50/50, đột biến 10/10, stdout trùng byte log lượt 2.

**Đột biến:** 23/23 bị giết.
- M01–M10 port: harness gốc + test mới.
- MD01–MD09 (D01–D06): test mới.
- MQ01–MQ04 (Q08): test mới.

**Probe TTC P01–P08** (script nguyên byte, chạy qua shim) trên bản port:

| Probe | Kết quả |
|---|---|
| P01 | `OUTSIDE_DOMAIN` (SELF_FINANCING) ở cả xuôi và ngược |
| P02 | `OUTSIDE_DOMAIN` (G_FLOOR) |
| P03 | OK |
| P04 | xuôi `NEEDS_REVIEW` 101/102; nghiệm ngược `NEEDS_REVIEW` (`TERMINAL_FRACTION_ABOVE_CAP` + `BOUNDARY_ROOT`) |
| P05 | `METADATA_INVALID` |
| P06 | `UNIQUE_ROOT` chính xác 1/20 |
| P07 | `ROOT_CONTINUUM`, `CONSTANT_IN_G` |
| P08 | bội 2 tại −10⁻¹⁶, bội 1 tại 0 |

**Thẻ demo** (`--demo`): trùng byte giữa Python 3.12 và 3.13.
- NOPAT₁: BASELINE / S1 / S2 = 8660 / 8180 / 8410,16.
- g hàm ý (giá 12800): 0,0664 / 0,1086 / 0,0883, mỗi kịch bản một nghiệm, `ALL_ROOTS_STABLE`.
- Đối soát BASELINE: chênh lệch 0 (không cộng hai lần). S1 và S2 lệch, vì phương pháp một NOPAT₁ mang tác động FY2026 sang các
  năm sau.
- Lưới W × ROIC_mới đổi trạng thái giữa `UNIQUE_ROOT` và `NO_ROOT_PROVEN`; nghiệm g từ khoảng −4% tới 15%.
- Baseline main trên cùng input: g FCFF ≈ 28%, cần tái đầu tư 1,87 × NOPAT ở ROIC_mới 15% (ngoài miền tự tài trợ khai báo).
  Đây là khác biệt giữa hai mô hình có điều kiện, không chứng minh mô hình nào đúng.

**Phán quyết đề xuất** (chờ L-09 khác nhà cung cấp đúng HEAD; Owner merge): `INTEGRATION_CANDIDATE_READY_FOR_L09`,
phạm vi synthetic/diagnostic.
- Không phải `ACCEPTED`, không phải Q08/Q09/Q10 DONE.
- `economic_edge=NOT_VALIDATED`; giữ các nhãn ở đầu tài liệu.

## 10. Vòng sửa một lần — lệnh 12 (khóa trước sửa)

Căn cứ: #148/7353624630, 7353793088 và #163/7353792505; báo cáo Grok và L-09 Gemini KHÔNG GỘP ĐƯỢC do Owner chuyển. HEAD lỗi
`036df58`, base `a26c4b1`. Đây là đúng một vòng sửa blocker, không mở nghiên cứu mới. D01–D06 của solver không đổi.

### 10.1 B1/E163-1 — miền kinh tế của truyền dẫn (`macro_bridge`, consumer)
- Mô hình tuyến tính đã chọn chỉ có nghĩa khi hệ số mức giá **1+p > 0** và hệ số mức lượng **1+v > 0** ở **mọi** kỳ.
  - Kiểm bằng `Fraction` chính xác **trước** khi dựng cầu.
  - Biên 1+p = 0 hoặc 1+v = 0 (đóng toàn thị trường nội địa) là `OUTSIDE_DOMAIN`.
  - Không clamp, không lấy trị tuyệt đối, không đặt p/v hay chi phí về 0.
  - EBIT/NOPAT/FCFF âm vẫn hợp lệ nếu mức doanh thu có nghĩa.
- Kết quả bị chặn (`mechanism_deltas`): `{status: OUTSIDE_DOMAIN, reason, violations[], mechanism}`, **không** có `periods`.
  - Mỗi vi phạm có: `period`, `p`, `v`, `price_level_factor`, `volume_level_factor`, `domestic_revenue_level`, `rule`
    (`PRICE_LEVEL_FACTOR_NONPOSITIVE` / `VOLUME_LEVEL_FACTOR_NONPOSITIVE`).
  - Một kỳ ngoài miền chặn **cả** kịch bản, kể cả khi chỉ FY2027 vi phạm (trễ 1).
- **B1a.** Doanh thu nội địa = 0 với cơ chế nội địa ⇒ `UNSUPPORTED` (`NO_DOMESTIC_REVENUE`), trước mọi phép chia.
  - Không phải dữ liệu thiếu.
  - BASELINE (không cú sốc) vẫn hợp lệ.
  - `propagate_comparison` không ném ngoại lệ.
  - Chưa triển khai nhánh không-nội-địa (fail closed tối thiểu).

### 10.2 N1 — truyền lý do Q08 → Q09
- Q09 của kịch bản bị chặn: `status = NOT_COMPUTED_Q08_<status Q08>`, kèm `source_status`, `source_reason` (và `missing` nếu
  UNKNOWN).
- `OUTSIDE_DOMAIN` ≠ `UNKNOWN`; `UNSUPPORTED` ≠ `MISSING_INPUT`.
- Không gọi `nopat_next_from_bridge`, `forward`, `reverse`, `reconcile_explicit_path` hay lưới nhạy cho kịch bản đó; không có
  khóa giá trị nào.
- BASELINE và các kịch bản độc lập hợp lệ vẫn tính bình thường.

### 10.3 B2/E163-2 — ngữ nghĩa tăng trưởng (`_baseline_main`)
- Main `dcf`/`implied_growth`/`expectation_surface` giữ nguyên. Nghiệm main là tăng trưởng **FCFF**:
  `implied_growth_quantity = FCFF`, trường `implied_fcff_growth`.
- `nopat_growth_first_step` = NOPAT₁ BASELINE / NOPAT₀ − 1 (FY2025 → FY2026, có lineage).
  - Đây là một bước chuyển kỳ, không phải tăng trưởng dài hạn. Demo: 0,0825.
- Bỏ `required_roic_at_base_reinvestment_rate` và `reinvestment_rate_needed_at_constrained_roic_new`.
- Thay bằng `counterfactual_mapping`:
  - nhãn `COUNTERFACTUAL_ONLY_NOT_A_REQUIREMENT`, `is_requirement_of_baseline = false`;
  - điều kiện: g_NOPAT = g_FCFF, RR ổn định, ROIC_mới áp dụng cho tái đầu tư, g = ROIC × RR;
  - RR₀ = 0 ⇒ trường ROIC là null, kèm lý do `BASE_REINVESTMENT_RATE_ZERO`, không chia cho 0.
- Phản ví dụ khóa: NOPAT 100 → 100, RR 0,5 → 0,36 ⇒ FCFF 50 → 64 (+28%), g_NOPAT = 0. Không suy "RR bắt buộc 1,87".
- Không chấm baseline sai, không chọn mô hình hơn.

### 10.4 N2 — đối soát lãi vay kỳ gốc
`fy2025_fact_check` gồm:
- dữ kiện (giá trị, kỳ FY2025, version);
- lịch ở lãi tham chiếu gốc (giá trị, cơ sở, đầu vào);
- `difference`;
- `status`: `CONSISTENT_AT_DECLARED_BASIS` | `MISMATCH_NEEDS_REVIEW`;
- `comparability`: số dư 31/12 so với dòng chảy FY2025, lãi tham chiếu là giả định;
- `effect_on_fcff_wacc = NONE`.

Ví dụ: A_RATE_REF_BASE = 0,08 ⇒ lịch 2050, chênh +300 ⇒ `MISMATCH_NEEDS_REVIEW`; thẻ vẫn chẩn đoán. Không hiệu chỉnh lãi/nợ, không
truyền chênh lệch vào FCFF hay WACC.

### 10.5 Phiên bản và test
- Đổi ngữ nghĩa đầu ra ⇒ phiên bản mới:
  - adapter `q08q10-slice-2`;
  - thẻ `Q08Q10_SYNTHETIC_ANALYSIS_CARD_v2`;
  - cơ chế `q08-fx-rate-2period-2`.
- Thẻ v1 không repin: `replay` ⇒ `CARD_SCHEMA_SUPERSEDED` kèm lý do. Thẻ v2 phải phát lại/chống sửa đạt.
- Test mới khóa: `tests/test_q08q10_repair.py` + oracle `tests/_q08q10_oracle_r1.py`.
- Ba test cũ đổi nghĩa có chủ đích (ghi riêng): `test_card_identity_and_limits` và `CliTests` (v1 → v2);
  `BaselineMainComparisonTests` (bỏ khẳng định RR > 1, giữ đối chiếu chính xác `implied_growth`).
- Ca s = 0,1999 chỉ kiểm cổng kinh tế qua, không buộc Q09 có nghiệm.

## 11. Kết quả vòng sửa lệnh 12 (sau sửa; giữ nguyên §1–10)

- **Khóa trước sửa:** commit `104ad29`.
  - Đỏ trên mã của HEAD lỗi: 26 fail (tính cả subtest), 63 pass, exit 1.
  - Ca cơ chế dương S1/S2 vẫn đạt trên mã cũ.
- **Tái hiện trên mã thật của `036df58`** (module + consumer, không AST):
  - s = 0,25 / 0,21 / 0,20 / 0,1999 và (0,8; π 0,3) đi tới Q09 `COMPUTED` với doanh thu nội địa ≤ 0;
  - s = 0,30 chỉ dừng vì NOPAT₁ âm;
  - vi phạm chỉ FY2027 vẫn vào Q09;
  - 1 + p ≤ 0 được nhận;
  - doanh thu nội địa 0 ném `ZeroDivisionError` ở module, comparator và consumer.
- **Sửa sau khóa** (công khai, không đổi giá trị kỳ vọng): tên trường `implied_growth_quantity` do lệnh chỉ định chứa token cấm
  `quantity`. Cho phép đúng khóa này trong danh sách khóa chính xác, như `target_enterprise_value`; khóa con đổi thành `measure`.
- **Sau sửa** (commit `adc7976`):
  - mọi ca vi phạm ⇒ `OUTSIDE_DOMAIN` / `UNSUPPORTED` có chẩn đoán, không đi vào Q09 (spy đếm lời gọi);
  - BASELINE và S2 vẫn tính;
  - thẻ demo chỉ đổi phiên bản, khối `baseline_main` và `fy2025_fact_check`; mọi số Q08/Q09/Q10 khác giữ nguyên, trùng byte
    py3.12/3.13;
  - thẻ v1 thật ⇒ `CARD_SCHEMA_SUPERSEDED`; thẻ v2 ⇒ `REPLAY_MATCH`.
- **Test:** 63 test cũ đạt, trong đó 3 test đổi nghĩa có chủ đích (§10.5); 14 test vòng sửa đạt.
- **Hồi quy Q09 gốc:** 43/43 trong phạm vi, 7 FIXED_RR loại trừ, 288 đồng nhất thức, tất định.
- **Đột biến:** 34/34 bị giết (23 cũ + MR01–MR11).
- **Đề xuất:** `REPAIR_CANDIDATE_READY_FOR_L09` chỉ khi CI GitHub thật trên HEAD mới có kết quả. Nếu chưa có thì `WAIT_CI`.
  Không phải ACCEPTED hay DONE.


## 12. Scope reduction B2 after the one repair round (architect, OpenAI)

On `7b9cd59`, the optional numeric counterfactual mapping still divides by `A_ROIC_NEW`. With zero ROIC it raises `ZeroDivisionError` in the consumer; negative ROIC produces a negative conditional ratio while the constrained solver refuses that domain. Do not start another general repair round. Narrow the diagnostic output instead: retain the FCFF growth, first-step NOPAT growth, conceptual conditions and counterexample, but omit both numeric RR/ROIC mappings (null with reasons; `NOT_COMPUTED_SCOPE_REDUCED`). This supersedes only the optional numeric mapping in section 10.3. Keep the main DCF and constrained solver unchanged. This is not an economic validation. Existing candidate cards retain their original code pins; changed running code must not repin them. Existing locked tests remain unchanged; two new regression tests cover zero/negative ROIC and positive control. No decision, real data, ledger or capital authorization is added.

## 13. Bảo trì M1 (08/12/2026): NOPAT₀ ≤ 0 và ngày giá chính tắc (giữ nguyên §1–12)

- **Căn cứ:** ADR-0030 §1, §7, §8 và L-07, L-10. Đây là sửa lỗi tuân thủ hợp đồng đã khóa (§3.1, §3.5, §6, §10.1, §10.2), không mở năng lực mới. Lệnh và điều kiện: #148/7515844631 III.1, #7516095451, #7517873880.
- **Kỳ vọng:** lấy từ khóa công khai độc lập `GROK_Q08_NATIVE_MAINTENANCE_PRECODE_20261208` (ZIP SHA-256 `512323829e33…4b73`), khóa trước mã. Trên base `e035def` khóa này cho 8 xanh và 6 đỏ.
- **NOPAT₀ ≤ 0:**
  - Trước: `fcff_bridge` chỉ phát `reinvestment_rate` khi NOPAT > 0, còn adapter lấy cứng khóa này nên ném `KeyError`.
  - Nay `q08.base_bridge.reinvestment_rate` = `null`, kèm đúng một trường `reinvestment_rate_status` = `UNDEFINED_NONPOSITIVE_NOPAT`, và chỉ khi NOPAT ≤ 0. Không chia, không điền 0.
  - Thiếu RR mà NOPAT > 0 vẫn là lỗi (không gắn nhãn).
  - Q08 giữ số cầu, cờ `BASE_FCFF_NONPOSITIVE` và ba kịch bản `OK` (miền §10.1 không thu hẹp).
  - Q09 mỗi kịch bản là `UNSUPPORTED` "NOPAT kỳ gốc không dương: ngoài miền value-driver", không xuôi/ngược/đối soát/nhạy.
  - `baseline_main` theo miền FCFF riêng của nó: FCFF ≤ 0 ⇒ `BASELINE_REJECTS_NONPOSITIVE_FCFF`.
  - Ưu tiên `NOT_COMPUTED_Q08_*` (§10.2) giữ nguyên.
- **Ngày giá:**
  - `price_date` chỉ nhận `YYYY-MM-DD` chính tắc (round-trip như `facts_v2.iso_date`, `valuation_constrained._date`), và so theo lịch, không theo thứ tự chuỗi.
  - Biên đóng: bằng `2025-12-31` (stub 0) và bằng ngày cutoff vẫn hợp lệ.
  - Trước mốc hoặc sau cutoff ⇒ `AS_OF_VIOLATION:price_date`.
  - Dạng không chính tắc (`20260414`, `20250601`, `2026-W16-2`, ngày không tồn tại, có ký tự thừa) ⇒ `METADATA_INVALID:price` ngay tại cổng giá, stub `null`, không lý do hạ lưu `fcff_bridge`.
  - Lỗi giả định độc lập (ví dụ `MISSING_INPUT:A_WACC`) được báo cùng, không che lỗi ngày.
  - Chuỗi gốc giữ nguyên trong `as_of.valuation_date`, không chuẩn hóa ngầm.
- **Phiên bản:** giữ thẻ `Q08Q10_SYNTHETIC_ANALYSIS_CARD_v2` và adapter `q08q10-slice-2` theo khóa (#7515671025 §3).
  - Thẻ lãi giữ nguyên nghĩa và byte, trừ pin mã và `card_sha256`.
  - Nhánh NOPAT ≤ 0 trước đây không phát thẻ.
  - Ngày không chính tắc trước đây ra thẻ `BLOCKED` sai tầng; nay bị chặn đúng cổng.
  - Byte mã đổi, nên thẻ cũ phát lại ra `RUNNING_CODE_DIFFERS`. Không repin; thẻ cũ được giữ.
- **Phạm vi:**
  - Chỉ sửa `decision_support/q08q10_slice.py`, `tests/test_q08q10_slice.py` và tài liệu này.
  - Không sửa `valuation_constrained`, `macro_bridge`, `q0607/` (12 pin không đổi), CI, oracle hay expected lịch sử.
  - Test thêm vào tệp hiện có: lớp `M1MaintenanceLockTests` (14 ca của khóa công khai, cộng replay/tamper thẻ NOPAT ≤ 0 và chốt chặn trạng thái).
- **Giới hạn:** chẩn đoán synthetic, không thẩm định kinh tế. Holdout độc lập Gemini, L-09 khác nhà cung cấp đúng HEAD, CI và Owner merge vẫn bắt buộc. Không quyết định, dữ liệu thật, sổ hay vốn.
