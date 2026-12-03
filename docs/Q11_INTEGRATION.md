# Q11 — khám phá cơ hội và tranh tiên, lát cắt synthetic (hợp đồng tích hợp)

Lệnh C1 (#148/7384117989); hợp đồng #148/7372860730; quyết định khóa #148/7373833730; ADR-0031 §2–4 (ACCEPTED theo
#148/7384117989). Phạm vi **synthetic, diagnostic_only**: thứ tự ưu tiên **nghiên cứu/chẩn đoán**, không phải lệnh, không dự
báo lợi nhuận, không định vị cổ phiếu thật. Không mở Q12/DDRE, Q13/sổ vốn, Q15/benchmark.

| Nhãn bắt buộc | Giá trị |
|---|---|
| `economic_edge` | `NOT_VALIDATED` |
| `real_case_authorized` | `false` |
| `decision_authorized` | `false` |
| `execution_available` | `false` |
| `causal_attribution` | `NOT_IDENTIFIED` |
| `diagnostic_only` | `true` |
| `market_gate` | `NOT_INVOKED` (không gọi ENTRY/EXIT/SCAN) |
| `q05_k5_e2e` | `NOT_ACCEPTED` |
| `multi_issuer_upstream_e2e` | `NOT_ACCEPTED` (upstream chỉ một issuer SYNTH_STEEL) |

Không có action, quantity, order, portfolio, expected/realized return, probability.

## 1. Pin và bố trí

- **main ghim** `3cfbac8b6796179395156c1114fce8e232756bcd` (merge #164), tree `3940da592f82c63e3514a5d69a3311f63ed7b32d`.
- Blob upstream dùng thật và không đổi: `q08q10_slice.py` `b15d02e1`, `valuation_constrained.py` `8a739a2f`, `macro_bridge.py`
  `ef3b4092`, `q05q07_slice.py` `488a98ef`, `market_window.py` `f8e718fd`, 12 tệp `q0607` (tree SHA-256 gộp `7805959f…ce72`),
  `LAWS.md` `d3d145cd`, `review_gate.yml` `942608a6`. Thẻ demo Q08–Q10 trên main: `card_sha256`
  `dde1501c90597af67043a609b021e10fb0704940913c76057ddd0c978b023d8f` (giữ nguyên).

| Đường dẫn | Vai trò | Quy tắc |
|---|---|---|
| `decision_support/q11_scan.py` | Scanner thuần + tranh tiên: `validate_manifest`, `scan`, `verify_result`, `first_mover`, `first_mover_sweep` | `Fraction` chính xác; không I/O; không gọi upstream |
| `decision_support/q11_slice.py` | Consumer read-only: fixture 4 issuer `TEST_FIXTURE_ONLY`; đường E2E thật từ `q08q10_slice.analyze/replay` cho một `SYNTH_STEEL`; CLI `--demo` | Không ghi store, không gọi evaluator/PaperDesk/market_gate |
| `tests/_q11_oracle.py` | Oracle `Fraction` công khai (không import mã Q11) | Hồi quy, không phải holdout |
| `tests/test_q11_scan.py`, `tests/test_q11_slice.py` | Ca khóa trước mã | Chạy đỏ trước khi có mã |
| `.github/workflows/tests.yml` | +2 test bắt buộc | Không chạm gate/L-09 |

Không sửa: q0607, solver, evaluator, policy, q05q07_slice, K5, scenarios, valuation, experience, facts, q08q10_slice,
macro_bridge, valuation_constrained, luật, sổ, legacy, ruleset, safety.

## 2. Manifest scan (`Q11_SCAN_MANIFEST_v1`)

Trường bắt buộc, sai/thiếu/thừa ⇒ `MANIFEST_INVALID` (ngoại lệ `ScanInvalid`, toàn scan không chạy):
- `schema`, `namespace = SYNTHETIC`, `universe_id`, `issuers` (1–4 id duy nhất, `^SYNTH_[A-Z0-9_]+$`, khóa trước);
- `cutoff` (ISO có múi giờ), `valuation_date` (≤ ngày cutoff), `horizon {years, label}`;
- `scenarios {sid: {label, rationale, refutation_condition}}` (≥ 1), `baseline_scenario ∈ scenarios`;
- `cost_rule {kind = PROPORTIONAL_ROUND_TRIP, unit = FRACTION_OF_PRICE}`;
- `liquidity_rule {adv_window_days > 0, basis = DECLARED_SYNTHETIC_FIXTURE}`; `max_price_age_days ≥ 0`;
- `risk_rule {kind = DECLARED_SYNTHETIC_VETO_FLAG}`;
- `baseline {version = single-scenario-gap-minus-cost-1, comparator = fixed-no-priority-1}`;
- `price_unit = VND_PER_SHARE`, `currency = VND`, `provenance {kind, ref}`, `registered_at` (≤ cutoff).
- Bản ghi issuer trùng id hoặc ngoài universe ⇒ `MANIFEST_INVALID`. Không đổi universe/kịch bản sau khi nhìn kết quả.

## 3. Bản ghi issuer và bảng trạng thái (khóa theo #148/7373833730 QĐ 2)

Bản ghi: `issuer_id`, `label`, `entity`, `price {value, unit, currency, price_date, available_at, provenance}`,
`values {sid: {value | "UNKNOWN", unit, currency, valuation_date, available_at, provenance, reverse {status, eligibility}}}`
(hoặc `{revisions: [...]}`: chọn bản mới nhất có `available_at ≤ cutoff`; bản sau cutoff bị bỏ qua, không đổi kết quả as-of),
`cost {value | "UNKNOWN", unit}`, `adv {value | "UNKNOWN", unit, window_start, window_end, available_at, provenance}`,
`risk {status PASS | VETO | UNKNOWN, reasons}`, tùy chọn `catalyst`, tùy chọn `block {reasons}` (fail closed từ boundary).

Mỗi issuer đã đăng ký **đúng một dòng**, kể cả thiếu bản ghi. Ưu tiên `BLOCKED` > `NEEDS_REVIEW` > điểm.

| Điều kiện | Trạng thái | Lý do |
|---|---|---|
| Không có bản ghi | BLOCKED | `MISSING_RECORD` |
| `block` từ boundary | BLOCKED | lý do truyền qua |
| `entity ≠ issuer_id`; giá không canon (NaN/Inf/float/bool/khoảng trắng); giá ≤ 0; sai đơn vị/tiền tệ; `price_date ≠ valuation_date`; `available_at > cutoff`; giá cũ hơn `max_price_age_days`; nhãn nguồn gốc ngoài tập (`VERIFIED` tự khai) | BLOCKED | `ENTITY_MISMATCH`, `PRICE_INVALID`, `PRICE_NONPOSITIVE`, `UNIT_MISMATCH`, `PERIOD_MISMATCH`, `FUTURE_PRICE`, `STALE_PRICE`, `CLAIM_NOT_ACCEPTED` |
| Kịch bản thiếu khóa hoặc thừa so với manifest | BLOCKED | `SCENARIO_OMITTED`, `SCENARIO_NOT_REGISTERED` |
| Giá trị kịch bản không canon; sai đơn vị/tiền/kỳ; `available_at > cutoff` (không còn bản nào ≤ cutoff) | BLOCKED | `VALUE_INVALID`, `UNIT_MISMATCH`, `PERIOD_MISMATCH`, `FUTURE_VALUE` |
| Reverse báo lỗi input/metadata (`INVALID_INPUT`, `METADATA_INVALID`, `UNIT_MISMATCH`, `PERIOD_SCOPE_MISMATCH`, `AS_OF_VIOLATION`, `CLAIM_NOT_ACCEPTED`, `BASIS_MISMATCH`, `MISSING_INPUT`, `INTERNAL_INCONSISTENCY`) | BLOCKED | `REVERSE_INPUT_ERROR` |
| ADV sai cửa sổ (`window_end ≠ valuation_date`, độ dài ≠ `adv_window_days`), khai trước khi cửa sổ kết thúc, hoặc sau cutoff; chi phí không canon/âm/> 1; risk `VETO`; risk/cost/ADV sai đơn vị | BLOCKED | `ADV_WINDOW_INVALID`, `ADV_AVAILABLE_BEFORE_WINDOW_END`, `ADV_FUTURE`, `COST_INVALID`, `RISK_VETO`, `RISK_INVALID`, `UNIT_MISMATCH` |
| Giá trị kịch bản `UNKNOWN`; giá trị ≤ 0; cost/ADV `UNKNOWN`; risk `UNKNOWN`; reverse không duy nhất/ổn định (`MULTIPLE_ROOTS`, `NO_ROOT_PROVEN`, `ROOT_CONTINUUM`, `OUTSIDE_DOMAIN`, `UNSUPPORTED`, `INCOMPLETE_UNCERTIFIED_MODEL`, `NEEDS_REVIEW`, `UNIQUE_ROOT` nhưng eligibility ≠ `ALL_ROOTS_STABLE`, hoặc thiếu) | NEEDS_REVIEW | `VALUE_UNKNOWN`, `VALUE_NONPOSITIVE`, `COST_UNKNOWN`, `ADV_UNKNOWN`, `RISK_UNKNOWN`, `REVERSE_NOT_UNIQUE_OR_UNSTABLE` |
| Đủ điều kiện | `RESEARCH_PRIORITY` nếu score > 0, `NO_ROBUST_GAP` nếu ≤ 0 | — |

- `gap_s = (V_s − P)/P`; `score = min_s gap_s − c` (c khai báo, không ngầm 0). `baseline_score = gap_baseline − c`.
- BLOCKED/NEEDS_REVIEW: `score`, `rank`, `baseline_score`, `baseline_status` đều `null`. Nếu dữ liệu số hợp lệ nhưng chỉ reverse
  không đủ điều kiện, giữ `raw_diagnostic {gap_min_minus_cost, label = RAW_DIAGNOSTIC_NOT_FOR_RANKING}`; không tính từ dữ liệu sai.
- `rank` chỉ cho `RESEARCH_PRIORITY`, theo `(−score, issuer_id)`; hòa điểm ⇒ `tie = true`, không ngụ ý kinh tế.
- `coverage {registered, processed, coverage = processed/registered, data_complete, eligible, …}`: processed = registered.
- Đầu ra canonical (dòng theo `issuer_id`), `as_of_sha256` (dòng), `result_sha256` (toàn thẻ), `manifest_sha256`, `records_sha256`.
  Hoán vị thứ tự đầu vào không đổi hash. `verify_result` ⇒ `RESULT_HASH_MISMATCH` khi bị sửa.

## 4. Baseline và đối chứng (cùng điều kiện)

- Baseline một kịch bản: `baseline_score`, `baseline_status`, `baseline_rank` trên đúng tập eligible, cùng cutoff/kịch bản/phí.
- Comparator cố định không ưu tiên: thứ tự `issuer_id`, không rank.
- `comparison`: thứ tự ưu tiên của phương pháp và của baseline; `same_sequence`; `disagreements`; `harmful_false_eligibility` (số dòng
  BLOCKED/NEEDS_REVIEW nhận điểm ở bất kỳ phương pháp nào, phải = 0); `verdict` = `NO_ADDITIONAL_VALUE_IN_FIXTURE` khi cùng thứ
  tự, ngược lại `ORDER_DIFFERS_NOT_EVIDENCE_OF_ADVANTAGE`. Không ép thắng.

## 5. Tranh tiên (`first_mover`, `first_mover_sweep`) — khóa theo QĐ 3

- Ba chính sách cố định, khóa trước: `EARLY` (mua ở `early.fill_price`), `LATE_FORCED` (mua ở `late.fill_price`), `NO_TRADE` (0).
  Không `max(net_late, 0)`, không chọn theo giá thoát.
- `net = (exit − fill − fee)/fill` cho một cổ phiếu; `fee` là phí khứ hồi tuyệt đối/cp. Giá thoát chỉ dùng để chấm ex-post.
- Thiếu fill ⇒ `UNKNOWN_MISSING_FILL` (các delta null). `decision_at < news_usable_at` hoặc `fill_at < decision_at` ⇒ `INVALID_LOOKAHEAD`.
- Oracle công khai: W1 (100/112/110, phí 2) early 8/100, late −1/28, Δ 81/700, Δ vs no-trade 2/25; W2 hấp thụ tức thời Δ = 0 (cả hai lỗ);
  W3 UNKNOWN; W4 báo động giả early −7/100, late −4/97, Δ −279/9700.
- Dải tham số khóa trước: phí {0, 2, 5} × early fill {100, 106, 112, 115}, late 112, exit 110; báo số ô Δ > 0, = 0, < 0.
  Nhãn `SIMULATED_UTILITY_NOT_ALPHA`. Không backtester; Q13/Q15–Q17 mới đo phí/khớp/rủi ro thật.

## 6. E2E một issuer thật (SYNTH_STEEL)

- Đường: `q08q10_slice.analyze(store, cutoff, assumptions, price, ledger)` ⇒ thẻ v2 ⇒ `q08q10_slice.replay` phải `REPLAY_MATCH`
  (pin mã + pin đầu vào + tính lại) ⇒ bản ghi issuer ⇒ `scan` universe một issuer `SYNTH_STEEL_E2E`.
- Boundary trước `analyze`: kiểm hình dạng và số canon của giá (> 0, chuỗi thập phân chuẩn). Vi phạm ⇒ dòng BLOCKED
  `PRICE_SHAPE_INVALID` / `PRICE_INVALID` / `PRICE_NONPOSITIVE`, không gọi upstream.
- Ngoại lệ `valuation_constrained.Refuse` từ upstream (U1: giá NaN/float/bool/số mũ lớn lọt qua `_baseline_main`) ⇒ dòng BLOCKED
  `UPSTREAM_REFUSE:<status>`. Ngoại lệ hệ thống khác **không** bị nuốt. Không sửa upstream (U1/U2 ghi riêng).
- Thẻ không `REPLAY_MATCH` (v1 superseded, hash sai, pin đầu vào sai, mã khác, tính lại khác) hoặc `status ≠ DIAGNOSTIC_ONLY`
  ⇒ dòng BLOCKED kèm lý do upstream. Cutoff của thẻ phải bằng cutoff manifest.
- Giá trị kịch bản = `forward.value_per_share` khi `forward.status = OK`; `reverse.status/eligibility` chuyển nguyên; kịch bản
  `NOT_COMPUTED_*` ⇒ `UNKNOWN`.
- Chi phí, ADV, risk của E2E là giả định synthetic khai rõ và ghim (`SYNTHETIC_ASSUMPTION` / `SYNTHETIC_FIXTURE`), không lấy từ
  K5, không tạo từ shares × giá, không có danh mục.
- Kỳ vọng khóa: giá 12800 ⇒ `NO_ROBUST_GAP`, score −719852659/6286579200; 11000 ⇒ `RESEARCH_PRIORITY`, 36375709/1080505800;
  10000 ⇒ `NEEDS_REVIEW` (hai `NO_ROOT_PROVEN`), raw diagnostic +27313613/196455600 (+13,9032%), score/rank/baseline null.
- Thẻ demo và frozen q0607 không đổi.

## 7. Bảng ca khóa (hồi quy, không phải quota, không phải holdout)

Scanner: manifest hợp lệ; id trùng; ngoài universe; > 4 / rỗng; cutoff không múi giờ / valuation sau cutoff; baseline ngoài tập;
namespace REAL; A/B/C/D exact; coverage 4/4; rank chỉ A; baseline A 18/100, B 23/100; raw diagnostic D null; thiếu issuer ⇒
BLOCKED vẫn 4 dòng; hoán vị đầu vào; c = 10/100 ⇒ điểm 0; tie D' = A; sửa kết quả ⇒ hash lệch; revision tương lai không đổi as-of;
sai entity/tiền tệ/đơn vị/kỳ; NaN/bool/float; giá ≤ 0; giá tương lai; giá cũ; reverse đa nghiệm/không nghiệm ⇒ NEEDS_REVIEW có raw
diagnostic; UNIQUE_ROOT nhưng ROOTS_NEED_REVIEW; reverse lỗi input ⇒ BLOCKED; risk VETO/UNKNOWN; kịch bản thiếu/thừa; cost/ADV
UNKNOWN; provenance VERIFIED; giá trị ≤ 0; block boundary; bất biến nhãn/khóa cấm; baseline đủ tốt nhiều issuer; thứ tự khác;
comparator không ưu tiên; tất định và không sửa đầu vào. Tranh tiên: W1–W4; dải; lookahead; không max(late, 0).
E2E: ba giá; pin/byte/tính lại; thẻ sửa/v1/pin sai/cutoff sai ⇒ BLOCKED; Refuse biên ⇒ BLOCKED không ngoại lệ; thiếu `value` ⇒
BLOCKED; lỗi hệ thống lan truyền; `market_gate = NOT_INVOKED`, không khóa portfolio/ADV từ shares; thẻ demo và q0607 không đổi; CLI
tất định.

## 8. Giới hạn

- Universe và kịch bản là fixture; giá/ADV/chi phí/risk synthetic; oracle cùng ghế tác giả ⇒ hồi quy, không holdout.
- Upstream chỉ một issuer; Q05/K5 chưa nối. Không có dữ liệu thật, quyền nguồn, backtester hay phép đo lợi thế.
- Thứ tự ưu tiên nghiên cứu không phải ngưỡng mua; nghiệm reverse không phải xác suất hay kỳ vọng thị trường.

## 9. Kết quả thực chạy (sau mã; giữ nguyên §1–8 đã khóa)

- **Khóa trước mã:** commit `75931c4` (hợp đồng, oracle, 2 bộ test, đăng ký CI). Chạy đỏ trên cây chưa có mã: 2 lỗi collection,
  exit 2.
- **Gói chuẩn bị `CLAUDE_Q11_PREP_READY.zip`** (SHA-256 `895aa4d1…17b44`) không có byte trong phiên này (không trong tệp tải lên,
  không trong thư mục được cấp quyền trên máy Owner). Dùng hợp đồng và quyết định khóa công khai ở #148; ba điểm E2E và các số
  A/B/C/D, W1–W4 được dẫn lại chính xác từ oracle Q08–Q10 công khai (`tests/_q08q10_oracle.py`) và khớp từng phân số đã khóa.
- **Sửa test sau khóa** (công khai, commit `3b6cf10`, diff trong gói bàn giao, không đổi giá trị kỳ vọng hay oracle):
  1. khóa `*_priority_order` / `same_order` chứa token cấm `order` của chính bộ test ⇒ `*_priority_ids` / `same_sequence`;
  2. một khẳng định danh sách baseline theo issuer_id mâu thuẫn với khẳng định `baseline_rank` B = 1, A = 2 cùng test ⇒ theo rank;
  3. helper `record()` bind nhầm dict `price` vào tham số `price` và `str()` giá float ⇒ helper ghi đè riêng, giá không-chuỗi giữ nguyên.
- **Mã** (commit `57d45c4`): `q11_scan.py` (scanner + tranh tiên), `q11_slice.py` (consumer). Không chạm tệp nào khác ngoài
  `tests.yml` (+2 test).
- **Xanh:** `test_q11_scan` 28 test, `test_q11_slice` 11 test ⇒ 39 passed + 49 subtests (Python 3.12.3 và 3.13.18).
- **Đột biến MQ11-01..14** (max thay min, bỏ chi phí, điểm 0 thành ưu tiên, UNKNOWN không chặn điểm, bỏ kiểm tương lai, reverse
  không nghiệm được chấm, coverage theo bản ghi, bỏ chặn boundary, max(late, 0), bỏ kiểm lookahead, bỏ replay trước scan, nuốt mọi
  ngoại lệ upstream, id trùng không invalid, baseline dùng min gap): **14/14 bị giết**.
- **Fixture A/B/C/D:** A `RESEARCH_PRIORITY` 8/100 rank 1; B `NO_ROBUST_GAP` −12/100; C `BLOCKED` (ADV); D `NEEDS_REVIEW`; coverage
  4/4; baseline xếp B trước A ⇒ `ORDER_DIFFERS_NOT_EVIDENCE_OF_ADVANTAGE`; `harmful_false_eligibility` = 0.
- **E2E SYNTH_STEEL** (analyze → replay `REPLAY_MATCH` → scan): 12800 `NO_ROBUST_GAP` −719852659/6286579200; 11000
  `RESEARCH_PRIORITY` 36375709/1080505800 (baseline 121926709/1080505800); 10000 `NEEDS_REVIEW` (BASELINE và S2 `NO_ROOT_PROVEN`),
  raw diagnostic 27313613/196455600, score/rank/baseline null. Thẻ 12800 chính là thẻ demo main `dde1501c…`.
- **Tranh tiên:** W1 Δ 81/700 (vs no-trade 2/25); W2 Δ 0 (cả hai lỗ); W3 `UNKNOWN_MISSING_FILL`; W4 early −7/100, late −4/97, Δ −279/9700.
  Dải 3 phí × 4 giá khớp sớm: 6 ô dương, 3 ô 0, 3 ô âm.
- **Bất biến:** thẻ demo Q08–Q10 `dde1501c…` không đổi; 12 tệp q0607 (tree `7805959f…ce72`) không đổi; demo Q11 trùng byte
  py3.12/py3.13; không khóa action/quantity/order/portfolio/probability trong đầu ra.
- **CI:** 9 bước `tests.yml` tái lập cục bộ và `ledger_audit --github` ghi trong gói bàn giao; CI GitHub thật trên HEAD của PR là cổng.
- **Phán quyết đề xuất:** `Q11_SYNTHETIC_CANDIDATE_READY_FOR_INDEPENDENT_REVIEW` (công cụ synthetic/diagnostic). Không ACCEPTED, không Q11
  DONE, không mở Q12. Phần bổ sung so với baseline một kịch bản: khác thứ tự trên fixture công khai, **không** phải bằng chứng ưu thế;
  với fixture baseline-đủ-tốt ⇒ `NO_ADDITIONAL_VALUE_IN_FIXTURE`.
