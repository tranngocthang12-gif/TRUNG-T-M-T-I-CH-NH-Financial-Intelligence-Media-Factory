# PUBLIC_PS_CONTRACT — cổng P/S (ADR-0035), bản khóa trước code

- Trạng thái: **LOCKED BEFORE CODE — NOT_VALIDATED**. Khóa ngày 2026-12-05/06 bởi ghế viết Claude Code (Anthropic), trước khi có dòng mã seam nào.
- Pin: main `67fe89c5dcfba4e3ac6b961cb47606f6109161bc`, tree `ba1490a3c104cb5b052554421b5c91617fe68946`; CI main 47549945267 SUCCESS đúng SHA.
- Lệnh: #148/7442533062. ADR: `architecture/adr/ADR-0035-kiem-nhan-dau-vao-va-khep-kin-ngu-nghia.md` §2–§4.
- Runtime khóa: CPython 3.12.3, PyYAML 6.0.3, pytest 9.2.0 (venv từ `requirements.txt` + pytest). CI dùng Python 3.12.
- Harness: `python -m pytest -q tests/test_ps_admission.py` (thêm `test_ps_admission` vào `UNITTEST` của `.github/workflows/tests.yml`).
- Đây là đề **công khai** của ghế viết. Không phải holdout độc lập; holdout do ghế khác hãng khóa riêng, không gửi cho ghế viết.

## 1. Phạm vi

Một module read-only duy nhất `decision_support/ps_admission.py` cùng test `tests/test_ps_admission.py`. Seam chỉ dùng native primitives:

- K5/Q05: `q05q07_slice.run_k5`, `market_gate`, `bundle_digest`.
- V3/Q06: `FactStore.known_observations/status/head_at/registry_snapshot`, `constraints.interp_from/evaluate/analyze`, `paper.resolve_key/derive_inputs/cross_report_links/lineage_index/PaperDesk._closure`, `hypothesis.validate_for_decision`, `facts_v2.sha/canonical/ts`.
- Q08: `q08q10_slice.read_q06/_derive`.

Không sửa A/B/C, expected/verdict lịch sử, K5, V3/Q08 (code, schema, digest), U, engine, registry, risk, decision. Không tạo fixture prospective B1. Không gọi `evaluate_case`, valuation, `PaperDesk.decide`, `q08q10_slice.analyze`. Không ghi store, Ledger hay tệp.

## 2. API công khai (khóa)

```python
SEAM_VERSION = "adr0035-ps-1"
P_SCHEMA = "ADR0035_P_STRUCTURAL_ADMISSION_v1"
S_SCHEMA = "ADR0035_S_SEMANTIC_ADMISSION_v1"
SEVEN = ("ENTITY", "LINE_ITEM", "PERIOD", "SCALE_UNIT", "SCOPE", "SIGN", "VALUE_TOKEN")

@dataclass(frozen=True)
class RosterEntry:   # consumer, name, statement, row_code, basis, period_start, period_end, entity, scope,
                     # dim, currency ("NONE" nếu không phải tiền), scale_exp (int|None), sign_domain
                     # ("ANY"|"NONNEG"|"NONPOS"), role, observation

registered_roster(*, v3=None, q08=False, required_extra=()) -> list[dict]
u_risk_roster(*, entity, scope, balance_date) -> tuple[RosterEntry, ...]
admit_structure(*, cutoff, purpose="ENTRY", market=None, store=None, v3=None, q08=False, required_extra=()) -> dict
admit_semantics(store, *, cutoff, purpose="ENTRY", v3=None, q08=False, hypothesis=None, required_extra=(),
                declared_reads=None, max_confusers=20000) -> dict
recheck_structure(record, **same_kwargs_as_admit_structure) -> {"status": str, "fields": list[str]}
recheck_semantics(record, store, **same_kwargs_as_admit_semantics) -> {"status": str, "fields": list[str]}
to_wire(record) -> bytes
from_wire(data) -> (record | None, code | None)
code_pins() -> dict
```

- `v3 = {"fy": (start, end), "entity": str, "scope": "CONSOLIDATED"|"SEPARATE"}` — đúng tham số của `derive_inputs`.
- `q08 = True` — consumer `read_q06` (entity `SYNTH_STEEL`, scope `CONSOLIDATED`, FY2025 cố định trong Q08).
- `market = {"bundle", "declaration", "mapping", "entity", "rules"}` — đúng đầu vào của `run_k5`/`market_gate`.
- `declared_reads = {"<consumer>.<name>": version_id}` — danh sách caller tự khai; chỉ để đối chiếu, không bao giờ thay read thực.
- `purpose`: seam này chỉ hỗ trợ `"ENTRY"`.

## 3. Kết quả và trạng thái

- P: `P_ADMITTED` khi không có lý do; ngược lại `P_REFUSED`.
- S: `S_ADMITTED` khi không có lý do; `S_UNKNOWN` khi **mọi** lý do thuộc lớp chưa xác định {`S_CONSTRAINT_UNKNOWN`, `S_CONFUSER_COVERAGE_INCOMPLETE`, `S_CROSS_REPORT_LINK_MISSING`, `S_CROSS_REPORT_LINK_NOT_EVALUABLE`}; còn lại `S_BLOCKED`. `S_UNKNOWN` không phải admission.
- P và S độc lập: P_ADMITTED không suy ra S_ADMITTED và ngược lại.
- Lý do: danh sách chuỗi, duy nhất, sắp xếp. Mọi veto được thu thập, không dừng sớm, trừ lỗi đầu vào (purpose, cutoff, cấu hình roster, namespace REAL, integrity store): khi đó trả ngay, không gọi reader/K5.
- Mỗi bản ghi có `limits` cố định (§8), `pins` (§7) và `admission_sha256 = facts_v2.sha(record không gồm admission_sha256)`.

## 4. Reason codes (khóa)

**P:** `P_PURPOSE_NOT_SUPPORTED`, `P_CUTOFF_INVALID`, `P_NO_COMPONENT`, `P_MARKET_INPUT_INVALID:<chi tiết>`, `P_MARKET_GATE_ERROR:<Exc>` (phòng thủ: market_gate ném lỗi), `P_MARKET_GATE_BLOCKED:<mã native của market_gate>`, `P_ROSTER_INVALID:<V3_CONFIG|REQUIRED_EXTRA|ENTITY_INCONSISTENT|EMPTY>`, `P_ENTITY_INCONSISTENT` (entity thị trường khác entity roster), `P_REAL_NAMESPACE_NOT_SUPPORTED`, `P_STORE_INTEGRITY:<CHAIN_BROKEN:i|VERSION_ID_MISMATCH:fid12|FACT_LOG_MISMATCH|EVENT_NOT_LOGGED:i|NL09_NOT_LOGGED:i>`, `P_FACT_NOT_AVAILABLE:<c>.<n>`, `P_FACT_UNIT_MISMATCH:<c>.<n>`, `P_FACT_AMBIGUOUS:<c>.<n>`, `P_FACT_SCALE_NOT_CONTRACT:<c>.<n>`, `P_FACT_SIGN_DOMAIN:<c>.<n>`.

**S:** `S_PURPOSE_NOT_SUPPORTED`, `S_CUTOFF_INVALID`, `S_NO_CONSUMER`, `S_ROSTER_INVALID:<…>`, `S_REAL_NAMESPACE_NOT_SUPPORTED`, `S_STORE_INTEGRITY:<…>`, `S_READ_REFUSED:<c>:<thông điệp native>`, `S_READER_ERROR:<c>:<Exc>`, `S_ROSTER_ENTRY_NOT_READ:<c>.<n>`, `S_READ_NOT_REGISTERED:<c>:<st>.<row>.<basis>`, `S_READ_NOT_RESOLVED:<c>.<n>`, `S_READ_TYPE_NOT_CONTRACT:<c>.<n>:<scale_exp|sign>`, `S_READ_OUTSIDE_FRAME:<c>:<CUTOFF|FRAME>`, `S_OUTPUT_NOT_FROM_READ:<c>.<n>`, `S_DERIVED_STRUCTURE_DRIFT:<c>.<n>`, `S_DECLARED_VERSION_MISMATCH:<c>.<n>`, `S_DECLARED_READ_UNKNOWN:<key>`, `S_REQUIRED_FACT_MISSING:<c>.<n>`, `S_REQUIRED_FACT_AMBIGUOUS:<c>.<n>`, `S_SUPPORT_INVALID:<issue native>`, `S_SUPPORT_NOT_IN_FRAME:<fid12>`, `S_CROSS_REPORT_LINK_MISSING:<doc12>:<why native>`, `S_CROSS_REPORT_LINK_NOT_EVALUABLE:<doc12>`, `S_CONSTRAINT_CONTRADICTED:<cid>`, `S_CONSTRAINT_UNKNOWN:<cid>`, `S_CONFUSER_COVERAGE_INCOMPLETE:skipped=<n>:facts=<m>`, `S_EVIDENCE_NOT_VERIFIED:<fid12>:<DIM+…>`, `S_EVIDENCE_CONTRADICTED:<fid12>:<DIM+…>`, `S_CONFUSER_UNREFUTED:<family>:<dims>`.

Consumer: `V3_DERIVE_INPUTS`, `Q08_READ_Q06`, `U_DECLARED` (roster khai, không phải consumer chạy). `fid12`/`doc12` = 12 ký tự hex đầu; bản ghi giữ id đầy đủ. Dimensions trong một lý do nối bằng `+` theo thứ tự `SEVEN`.

**Recheck:** `REPLAY_MATCH`, `NOT_A_RECORD`, `RECORD_DIGEST_MISMATCH`, `RUNNING_CODE_DIFFERS`, `INPUT_PIN_MISMATCH` (+ danh sách `fields` dạng `<nhóm>.<khóa>`), `RECOMPUTATION_DIFFERS` — kiểm theo đúng thứ tự này.

**Wire:** `WIRE_NOT_BYTES`, `WIRE_TOO_LARGE` (> 8 MiB), `WIRE_NOT_UTF8`, `WIRE_JSON_INVALID`, `WIRE_DUPLICATE_KEY`, `WIRE_NUMBER_NOT_INTEGER` (float/NaN/Infinity), `WIRE_NOT_CANONICAL`, `WIRE_SCHEMA_UNKNOWN`, `WIRE_DIGEST_MISMATCH`.

## 5. Roster typed đăng ký (khóa, literal trong seam, không đọc lại từ consumer lúc chạy)

**V3_DERIVE_INPUTS** (`role=CONSUMER_READ`, `observation=OBSERVED_NATIVE_READ`, `scale_exp=None` vì V3 đọc giá trị cơ sở; entity/scope/fy theo `v3`):

| name | key | kỳ | dim / currency | sign_domain |
|---|---|---|---|---|
| cfo | B03.20.FY | (fy0, fy1) | money / VND | ANY |
| cfi | B03.30.FY | (fy0, fy1) | money / VND | ANY |
| cash | B01.110.INSTANT | (fy1, fy1) | money / VND | NONNEG (DOMAIN_NONNEG native) |
| shares | NOTE_SHARES.SHARES_OUT.INSTANT | (fy1, fy1) | shares / NONE | NONNEG (DOMAIN_NONNEG native) |

Dẫn xuất đăng ký: `fcff_proxy ← (cfo, cfi)`, `net_debt ← (cash)`, `shares ← (shares)`. Native: V3 `net_debt = -cash`, **không đọc nợ**.

**Q08_READ_Q06** (`role=CONSUMER_READ`, `observation=OBSERVED_NATIVE_READ`, entity `SYNTH_STEEL`, scope `CONSOLIDATED`, FY = (2025-01-01, 2025-12-31), INSTANT = (2025-12-31, 2025-12-31)): bản sao literal 24 dòng `FACT_SPECS` tại pin với `UNIT_DEFS` (VND_BN = money/VND/9, USD_MN = money/USD/6, RATIO = ratio/NONE/0, MN_SHARES = shares/NONE/6). `sign_domain`: `cash` NONNEG, `shares_out` và `dilutive_shares` NONNEG (dim shares), `capex_cash` NONPOS (`_derive`: "B03.21 in dấu chi"), còn lại ANY. Dẫn xuất đăng ký = cấu trúc `_derive` tại pin: `ebit ← revenue, import_cost, other_cash_opex, da`; `capex ← capex_cash`; `delta_nwc ← chg_receivables, chg_inventory, chg_payables`; `gross_debt ← debt_fixed, debt_floating`; `net_debt ← gross_debt, cash`; `diluted_shares ← shares_out, dilutive_shares`; `nwc_ratio ← receivables, inventory, payables, revenue`; `domestic_allocation ← revenue_domestic, revenue`. Lá đệ quy được mở tới tên `FACT_SPECS`.

**U_DECLARED** (`u_risk_roster`, `role=U_RISK_REQUIRED`, `observation=SCHEMA_ONLY_NOT_OBSERVED`, `scale_exp=None`, mọi dòng INSTANT tại `balance_date`, NONNEG): `debt_like` NOTE_RISK.DEBT_LIKE (money/VND), `other_claims` NOTE_RISK.OTHER_CLAIMS (money/VND), `debt_fixed` NOTE_DEBT.FIXED_PRINCIPAL (money/VND), `debt_floating` NOTE_DEBT.FLOATING_PRINCIPAL (money/VND), `dilutive_potential` NOTE_SHARES.DILUTIVE_POTENTIAL (shares/NONE), `cash` B01.110 (money/VND, funding). Đây là roster/schema cho U tương lai theo ADR-0034/0035; seam chỉ `resolve_key` trực tiếp, ghi `DIRECT_RESOLVE_NOT_CONSUMER_READ`, **không** tuyên bố đã quan sát read của U. Thiếu là `S_REQUIRED_FACT_MISSING`, không bao giờ suy thành 0. Continuation có vốn là đại lượng mô hình, ngoài roster dữ kiện.

## 6. Thuật toán

**P (cấu trúc).** (1) Kiểm purpose/cutoff (`facts_v2.ts`, bắt buộc múi giờ)/thành phần/cấu hình roster/namespace/integrity store. (2) Nếu có `market`: gọi đúng `run_k5(bundle)` rồi `market_gate(report, bundle, declaration, mapping, entity=, at=cutoff, purpose=, rules=, k5_error=)` trên byte gốc; mỗi mã native thành `P_MARKET_GATE_BLOCKED:<mã>`; giữ `bundle_digest`, `k5_error`, binding revision/close/receipt, giá khai báo dạng chuỗi; không sửa byte, không fallback, không tự sửa. (3) Nếu có `store`: mỗi dòng roster đọc bằng `paper.resolve_key` trên frame `known_observations(cutoff)`: NONE → `NOT_AVAILABLE` hoặc `UNIT_MISMATCH` (có cùng dòng/kỳ/entity/scope nhưng khác dim/currency), AMBIGUOUS → `AMBIGUOUS`, RESOLVED → kiểm `scale_exp` theo hợp đồng (nếu có) và `sign_domain`. Entity thị trường phải trùng entity roster. P không đọc evidence, không đánh giá nghĩa.

**Integrity store (P và S).** Theo thứ tự, dừng ở lỗi **đầu tiên** (một lý do): tính lại chuỗi băm `sha256(prev + kind + id)` của log (`CHAIN_BROKEN:<chỉ số đầu tiên>`); `versions[vid].version_id == vid` (`VERSION_ID_MISMATCH`); tập id FACT trong log = tập versions (`FACT_LOG_MISMATCH`); mỗi `VerificationEvent` rồi NL09 có `sha(asdict(e))` trong log (`EVENT_NOT_LOGGED:<i>`, `NL09_NOT_LOGGED:<i>`). Registry được ghim qua `registry_snapshot(cutoff)`.

**S (ngữ nghĩa).**
1. Frame chuẩn `{vid: interp_from(vid, v) for v in store.known_observations(cutoff)}`.
2. Gọi reader thật qua thuộc tính module tại lúc gọi (`paper.derive_inputs(frame, store, cutoff, fy, entity, scope)`, `q08q10_slice.read_q06(store, cutoff)`, rồi `q08q10_slice._derive(facts)`), quan sát **mọi** lời gọi `paper.resolve_key` thực bằng `sys.setprofile` (nối hook có sẵn, khôi phục sau): tham số (frame, key, period, decision_at, entity, scope, currency, dim) và kết quả.
3. Đối chiếu read thực với roster theo khóa kinh tế đầy đủ (statement, row, basis, start, end, entity, scope, dim, currency): thiếu/thừa/không RESOLVED/sai scale hoặc dấu/khác cutoff hoặc frame khác frame chuẩn → lý do; reader từ chối → `S_READ_REFUSED` và bỏ qua đối chiếu roster của consumer đó; đầu ra consumer phải là head của read thực: Q08 — tên đăng ký phải có `version_id` = head của read đăng ký cùng tên, tên không đăng ký phải trùng head của một read không đăng ký (đã có `S_READ_NOT_REGISTERED`); V3 — mọi input fid của mỗi đại lượng dẫn xuất phải là head của một read RESOLVED của V3. Cấu trúc dẫn xuất khớp literal: Q08 so tập tên và input của `_derive`; V3 chỉ so khi mọi input fid ánh xạ được về tên đăng ký (nếu không, `S_OUTPUT_NOT_FROM_READ` đã chặn).
4. `declared_reads` đối chiếu với read thực; `required_extra` đọc trực tiếp bằng `resolve_key`; support của luận đề qua `validate_for_decision` và phải nằm trong frame.
5. Lá = head mọi read RESOLVED + required_extra RESOLVED + support trong frame. Closure = điểm bất động của `PaperDesk._closure` (nhóm doc/statement/p_end) và đối tác `cross_report_links`.
6. Quy tắc R2(a) native: với mỗi lá B01.110 và mỗi doc B03 trong closure khác doc của nó, phải có link cross-report và link phải đánh giá được.
7. `constraints.evaluate` (họ đầy đủ IDENTITY, CROSS_STATEMENT, PERIOD_AGG, COMPARATIVE, ANCHORS, HEADERS, FILING, DOMAIN; không cho caller thu hẹp) với docmeta/lineage/links as-of: constraint liên quan (ids ∩ closure ≠ ∅) CONTRADICTED/UNKNOWN → lý do. Fact neo (ids của constraint liên quan ngoài closure) là "fact dùng để xác nhận nghĩa".
8. `analyze(focus=closure, max_confusers)`: skip/UNKNOWN_RESOURCE_LIMIT → coverage incomplete. Mọi survivor liên quan (cả tainted) phân xử bằng đúng vị từ native `refuted`: fact bị ảnh hưởng (ids ∩ closure) phải VERIFIED trên mọi chiều bị đổi as-of cutoff; không bác được → `S_CONFUSER_UNREFUTED`. Không dùng robustness waiver.
9. Mọi fact trong closure ∪ neo phải `store.status(fid, at=cutoff)` = `VERIFIED:*` trên đủ 7 chiều; CONTRADICTED/CONFLICTED → `S_EVIDENCE_CONTRADICTED`, khác → `S_EVIDENCE_NOT_VERIFIED`. Seam không tạo TrustRegistry/VerificationEvent, không nâng AVAILABILITY/SOURCE_AUTHENTIC/NL09.

## 7. Pins, replay, wire

- `pins.code`: SHA-256 của `ps_admission.py`, `q05q07_slice.py`, `market_window.py`, `market_evidence.py`, `market_custody.py`, `q08q10_slice.py` và `paper.running_code_pins()`.
- `pins.policy`: S = 7 chiều, họ constraint, `max_confusers`, thư viện confuser, lớp UNKNOWN, quy tắc closure; P = `rules`, purpose hỗ trợ.
- `pins.context`: purpose, cutoff. `pins.snapshot`: namespace, `head_at(cutoff)`, sha `registry_snapshot(cutoff)`, sha danh sách fid của frame. `pins.inputs`: sha roster, hypothesis (`sha(asdict(h))`), declared_reads, cấu hình v3/q08; P thêm `bundle_digest` native, sha declaration/mapping, entity.
- Recheck tính lại với ngữ cảnh consumer đưa vào; không dùng lại admission cho frame/cutoff/policy/purpose/roster/bytes khác. Append sau cutoff giữ `REPLAY_MATCH`; ghi lùi bị store native chặn (`ValueError`); ghi thêm hợp lệ trước cutoff đổi `snapshot.store_head_at_cutoff` → `INPUT_PIN_MISMATCH`.
- Wire = `facts_v2.canonical(record)` (JSON sort_keys, separators gọn, UTF-8). Bản ghi chỉ chứa str/int/bool/None/list/dict.

## 7b. Hình dạng bản ghi (các trường test công khai dùng)

- Chung: `schema`, `seam_version`, `status`, `reasons`, `context{purpose, cutoff}`, `roster[]` (dict của RosterEntry), `pins{code, policy, context, snapshot, inputs}`, `limits`, `admission_sha256`.
- P: `market` = None | `{entity, bundle_digest, k5_error, gate_status, gate_reasons, binding, declared_price, market_projection, k5_window{venue, ticker, start, end, as_of, selected_checkpoint_id}}`; `facts` = None | `[{consumer, name, key{…}, resolution, version_id, unit{dim, currency, scale_exp}, value_written, value_base, doc_sha256, available_at, recorded_at}]`. `pins.inputs = {bundle_digest, declaration_sha256, mapping_sha256, market_entity, roster_sha256}`.
- S: `reads[] = {consumer, name (None nếu không đăng ký), key{statement, row_code, basis, period_start, period_end, entity, scope, dim, currency}, decision_at, frame ("CANONICAL"|"OTHER"), resolution, candidates, version_id, unit{…}, value_written, value_base, doc_sha256, locator_sha256, available_at, recorded_at}`; `consumer_outputs{c: {status ("OK"|"REFUSED"|"ERROR"), refusal[], outputs{name: {version_id, value}}, derived{name: {inputs[], leaves[], value}}}}` (V3: `inputs` là fid, `leaves` là tên roster hoặc None; Q08: `inputs` là tên, `leaves` là tên FACT_SPECS đệ quy); `required_extra[] = {consumer, name, observation, resolution, version_id}`; `support{hypothesis_id, payload_sha256, issues[], fact_ids[]}`; `closure{leaves[], fact_ids[], anchors[], cross_report{links[[a, b]], trace[]}}`; `constraints{relevant, contradicted[], unknown[]}`; `coverage{considered, skipped, facts_with_unexamined_confusers, library}`; `confusers{relevant, refuted[{cid, dims, tainted}], unrefuted[{cid, family, dims, tainted, affected[], unverified[[fid, dim]]}]}`; `evidence{fid: {dim: status native}}` (đủ 9 chiều native, admission chỉ dùng 7). `pins.inputs = {roster_sha256, hypothesis_sha256, declared_reads_sha256}`; `pins.snapshot = {namespace, store_head_at_cutoff, registry_snapshot_sha256, frame_sha256}`.
- Mọi danh sách lấy từ tập được sắp xếp; mọi số là int hoặc chuỗi thập phân chính xác.

## 8. Khóa an toàn trong mọi bản ghi (`limits`, so khớp chính xác)

`economic_edge=NOT_VALIDATED`, `real_case_authorized=false`, `decision_authorized=false`, `execution_available=false`, `actual_executable_quantity=0`, `causal_attribution=NOT_IDENTIFIED`, `real_case=REAL_CASE_PIT_ADAPTER_NOT_READY`, `namespace=SYNTHETIC_ONLY`, `admission_is_not_authority=true`, `p_admission_implies_s=false`, `source_authentic=NOT_CERTIFIED`, `availability=NOT_CERTIFIED`, `nl09_acceptance=NOT_CERTIFIED`, `u_integration=NOT_IMPLEMENTED`, `u_reads=NOT_OBSERVED_SCHEMA_ONLY`, `v3_net_debt=CASH_ONLY_NO_DEBT_READ`, `b1=NOT_OPENED`, `money_or_api=CLOSED`. Không có khóa action/BUY/quantity nào khác.

## 9. Chính sách số

Không có float trong bản ghi hay phép so; không dung sai. Decimal ghi bằng `format(x, "f")`, Fraction của Q08 bằng `str()`. So khớp expected là so chuỗi/số nguyên chính xác.

## 10. Thế giới test công khai (unit, synthetic, không phải fixture B1)

- **W1**: issuer native `synth.issuer(3)` qua `_q05q07_fixtures.v3_store`, luận đề `F.hypothesis`, cutoff `F.DECISION_AT`; khi "verified": mọi fact của frame có artifact gắn locator + `VerificationEvent` PASS `INDEPENDENT_REEXTRACT` 7 chiều của `SYNTH_VERIFIER_OPENAI` (trust native, known_at 2025-01-01) ghi lúc 2026-04-01T00:00:00Z — **thời gian kịch bản test khai báo, không phải ngày công bố thật**. Thị trường: `F.entry_window(20000)`, `F.declaration`, `F.mapping`, `rules` của `examples/decision_case.synthetic.json`.
- **W2**: `q08q10_slice.steel_fixture()` + B03.20=12000, B03.30=−8000 (input V3), B02.61=3800, B02.62=200 (chữ ký hợp nhất), NOTE_RISK.DEBT_LIKE=0, NOTE_RISK.OTHER_CLAIMS=0 (khai báo tường minh, không suy từ thiếu); cùng doc, cùng thời điểm; trust như W1; cutoff `DEMO_CUTOFF`.
- **W3**: W1 + một báo cáo sửa đổi FY2025 (DocMeta ISSUER độc lập `amends` báo cáo gốc, ghi 2026-04-10T09:00+07:00) restate B03.20/30/40/50/60/70; verified lúc 2026-04-12T00:00:00Z. Biến thể âm: `amends=None`.
- **W0**: `q08q10_slice.demo_store()` nguyên bản.

Phát hiện native trước code (chỉ primitive gốc, ghi trong `explore/native_probe*.py` của hồ sơ): (a) W0 mâu thuẫn `SCOPE_SIGNATURE` vì bảng B02 hợp nhất thiếu dòng 61/62; (b) mọi tamper K5 (raw, checkpoint, calendar, context, pin context, catalog) và locator C đều thành `K5_REPLAY_ERROR` với thông điệp K5 riêng; (c) W3 không có `amends` cho trace `XREPORT_UNKNOWN:…:NO_B01_110_IN_COHORT`; (d) W1 rounding None ở B03.40 cho `B03_50` UNKNOWN, +5 cho `B03_50` CONTRADICTED.

## 11. Ca công khai và expected (khóa)

Ký hiệu: `==` tập lý do chính xác; `⊇` chứa; "quy thuộc X" = mọi lý do là evidence/confuser và chỉ nói về fact X (evidence nêu `X12`, mọi confuser chưa bác có cặp chưa xác minh chỉ thuộc X).

| ID | Ca | Expected |
|---|---|---|
| P1a | W1 verified + thị trường hợp lệ | P_ADMITTED, binding close = giá khai báo "20000", 4 dòng V3 RESOLVED |
| P1b | Locator C `market/price_source.json#observations/<ngày>` (5 phiên) | P_REFUSED `== {P_MARKET_GATE_BLOCKED:K5_REPLAY_ERROR}`, `k5_error == "ValueError:Non-synthetic provenance in target window"`, byte bundle không đổi, digest = `bundle_digest` native |
| P1c | So với native | lý do P = `P_MARKET_GATE_BLOCKED:` + mã của `market_gate` gọi trực tiếp |
| P2a | Giá kiểu int | ⊇ {…NUMBER_INVALID:price, …PRICE_INVALID} |
| P2b | Entity sai | == {…DECLARATION_ENTITY_MISMATCH, …MAPPING_ENTITY_MISMATCH} |
| P2c | Kỳ sai (2026-04-13) | ⊇ {…WINDOW_END_NOT_MARKET_PERIOD} |
| P2d | Đơn vị giá "VND"; ADV "SHARES_PER_DAY" | == {…PRICE_UNIT_INVALID}; == {…ADV_UNIT_NOT_MONEY} |
| P2e | Giá ×1000 | == {…PRICE_NOT_EQUAL_REVISION_CLOSE} |
| P2f | Mapping entity không synthetic; store REAL | ⊇ {…MAPPING_ENTITY_NOT_SYNTHETIC}; == {P_REAL_NAMESPACE_NOT_SUPPORTED} |
| P2g | purpose EXIT; declaration purpose EXIT | == {P_PURPOSE_NOT_SUPPORTED}; == {…DECLARATION_SCHEMA_INVALID} |
| P2h | cutoff sớm 2026-04-14T11:00Z; cutoff không múi giờ | ⊇ {…K5_REPORT_AFTER_DECISION, …RECEIPT_AFTER_DECISION}; == {P_CUTOFF_INVALID} |
| P2i | revision cũ | == {…PRICE_REVISION_NOT_SELECTED} |
| P2j | tamper raw/checkpoint/calendar/context/pin context/catalog; thiếu `calendar_bytes` | == {…K5_REPLAY_ERROR}, `k5_error` đúng thông điệp K5 native; `KeyError:'calendar_bytes'` |
| P2k | `market` thiếu khóa | == {P_MARKET_INPUT_INVALID:keys} |
| P2l | W2 capex_cash scale 6 / dấu + / thiếu cfo / cash USD | == {P_FACT_SCALE_NOT_CONTRACT:Q08_READ_Q06.capex_cash} / == {P_FACT_SIGN_DOMAIN:Q08_READ_Q06.capex_cash} / == {P_FACT_NOT_AVAILABLE:V3_DERIVE_INPUTS.cfo} / == {P_FACT_UNIT_MISMATCH:V3_DERIVE_INPUTS.cash, P_FACT_UNIT_MISMATCH:Q08_READ_Q06.cash} |
| P2m | Store tamper (log id) | == {P_STORE_INTEGRITY:CHAIN_BROKEN:3} |
| P2n | W1 **không** evidence | P_ADMITTED **và** S không ADMITTED |
| P2o | Thị trường W1 + roster W2 | == {P_ENTITY_INCONSISTENT} |
| S1a | W2 verified, V3+Q08+U | S_ADMITTED; read thực 4 V3 + 24 Q08 khớp roster và khớp version của reader native gọi trực tiếp; dẫn xuất khớp literal; U ghi `DIRECT_RESOLVE_NOT_CONSUMER_READ` |
| S1b | W1 verified, V3+luận đề | S_ADMITTED; số survivor liên quan được bác = số tính bằng native; tainted ghi rõ |
| S1c | FACT_SPECS bỏ `revenue_export_usd` | == {S_ROSTER_ENTRY_NOT_READ:Q08_READ_Q06.revenue_export_usd} |
| S1d | FACT_SPECS thêm B02.61 | == {S_READ_NOT_REGISTERED:Q08_READ_Q06:B02.61.FY} |
| S1e | derive_inputs đọc thêm B03.02 | == {S_READ_NOT_REGISTERED:V3_DERIVE_INPUTS:B03.02.FY} |
| S1f | derive_inputs trả fid không đọc | == {4× S_ROSTER_ENTRY_NOT_READ:V3…, S_OUTPUT_NOT_FROM_READ:V3_DERIVE_INPUTS.{fcff_proxy,net_debt,shares}} |
| S1g | read_q06 nuốt blocked (thiếu revenue_export_usd) | == {S_READ_NOT_RESOLVED:Q08_READ_Q06.revenue_export_usd} |
| S1h | read_q06 trả version_id giả cho revenue | == {S_OUTPUT_NOT_FROM_READ:Q08_READ_Q06.revenue} |
| S1i | `_derive` thêm `equity_bridge ← debt_like` | == {S_DERIVED_STRUCTURE_DRIFT:Q08_READ_Q06.equity_bridge} |
| S1j | Khai version cũ của cash (revision đã verified) | == {S_DECLARED_VERSION_MISMATCH:V3_DERIVE_INPUTS.cash}; tên lạ → S_DECLARED_READ_UNKNOWN |
| S1k | read_q06 dùng cutoff sớm hơn | == {S_READ_OUTSIDE_FRAME:Q08_READ_Q06:CUTOFF} |
| S1l | derive_inputs trên frame bị biến đổi | == {S_READ_OUTSIDE_FRAME:V3_DERIVE_INPUTS:FRAME} |
| S1m | W3 có `amends` / không `amends` | S_ADMITTED, closure gồm đối tác link / S_UNKNOWN == {S_CROSS_REPORT_LINK_MISSING:<doc12>:NO_B01_110_IN_COHORT} |
| S1n | `max_confusers=1` | S_UNKNOWN, đúng một lý do `S_CONFUSER_COVERAGE_INCOMPLETE:skipped=…` |
| S1o | U khai bắt buộc, thiếu DEBT_LIKE (W2) | S == {S_REQUIRED_FACT_MISSING:U_DECLARED.debt_like}; P == {P_FACT_NOT_AVAILABLE:U_DECLARED.debt_like} |
| S1p | U khai bắt buộc trên W1 | S == 5× S_REQUIRED_FACT_MISSING (debt_like, other_claims, debt_fixed, debt_floating, dilutive_potential); P tương ứng |
| S1q | Không giả định U | `limits.u_integration=NOT_IMPLEMENTED`; read V3 không có NOTE_DEBT/NOTE_RISK |
| S2a | W1 không evidence vs verified | S_BLOCKED (chỉ lớp evidence/confuser, ⊇ evidence 7 chiều cho 4 lá V3) vs S_ADMITTED |
| S2b | Dấu B03.09 = +1000, không evidence | P_ADMITTED; S_BLOCKED quy thuộc fact đó, ⊇ {S_EVIDENCE_NOT_VERIFIED:<X12>:7 chiều, S_CONFUSER_UNREFUTED:SIGN:SIGN} |
| S2c | B03.21 scale 6 (đã verified) | S == {S_READ_TYPE_NOT_CONTRACT:Q08_READ_Q06.capex_cash:scale_exp} |
| S2d | B03.21 giá trị ×1000, không evidence | P_ADMITTED; S_BLOCKED quy thuộc fact đó, ⊇ evidence 7 chiều |
| S2e | W1 thiếu LINE_ITEM trên một fact của survivor SWAP_TAINTED | quy thuộc X, ⊇ {S_EVIDENCE_NOT_VERIFIED:<X12>:LINE_ITEM, S_CONFUSER_UNREFUTED:SWAP_TAINTED:LINE_ITEM} |
| S2f | W1 thêm FAIL SIGN cho cash | quy thuộc cash, ⊇ {S_EVIDENCE_CONTRADICTED:<cash12>:SIGN} |
| S2g | W0 Q08 / W0 + V3 / W2 không 61-62 verified | ⊇ {S_CONSTRAINT_CONTRADICTED:SCOPE_SIGNATURE@…} / ⊇ thêm S_READ_REFUSED:V3_DERIVE_INPUTS:NOT_AVAILABLE_AT_DECISION:B03:20:2025-12-31:money / == {S_CONSTRAINT_CONTRADICTED:SCOPE_SIGNATURE@…} |
| S2h | W1 B03.40 +5 | == {S_CONSTRAINT_CONTRADICTED:B03_50@…} (cid tính bằng native) |
| S2i | W1 B03.40 rounding None | S_UNKNOWN == {S_CONSTRAINT_UNKNOWN:B03_50@…} |
| S3a | W1 verified | S_ADMITTED; evidence 7 chiều `VERIFIED:INDEPENDENT_REEXTRACT`; AVAILABILITY/SOURCE_AUTHENTIC giữ nguyên native |
| S3b | Artifact gắn fact khác (cash) | quy thuộc cash, ⊇ evidence 7 chiều |
| S3c | Self (extractor = verifier openai) / đối chứng verifier anthropic | quy thuộc fact, ⊇ evidence 7 chiều / S_ADMITTED |
| S3d | Evidence ghi sau cutoff | quy thuộc fact, ⊇ evidence 7 chiều |
| S3e | Thu hồi verifier trước / sau cutoff | S_BLOCKED (chỉ lớp evidence/confuser, ⊇ evidence 4 lá V3) / S_ADMITTED |
| S3f | Revision mới của cash chưa evidence | quy thuộc version mới; read V3 dùng version mới |
| S3g | Tamper event / version trong store | == {S_STORE_INTEGRITY:EVENT_NOT_LOGGED:<i>} / == {S_STORE_INTEGRITY:VERSION_ID_MISMATCH:<fid12>} |
| S0 | Cấu hình: purpose EXIT, cutoff không múi giờ, không consumer, v3 sai, entity lệch, REAL | == mã tương ứng, không gọi reader |
| R1 | Chạy hai lần | admission_sha256 và wire byte trùng (P và S) |
| R2 | Recheck cùng snapshot (cả bản từ chối C) | REPLAY_MATCH |
| R3 | Append sau cutoff (event + revision) | REPLAY_MATCH, bản ghi cũ không đổi |
| R4 | Ghi lùi | store native `ValueError`; REPLAY_MATCH |
| R5 | Ghi hợp lệ trước cutoff | INPUT_PIN_MISMATCH, fields ⊇ {snapshot.store_head_at_cutoff} |
| R6 | Dùng lại cho cutoff/purpose/roster/declared_reads/bundle khác | INPUT_PIN_MISMATCH với đúng field |
| R7 | Sửa bản ghi; giả mạo + tính lại digest; code khác; không phải bản ghi | RECORD_DIGEST_MISMATCH; RECOMPUTATION_DIFFERS; RUNNING_CODE_DIFFERS; NOT_A_RECORD |
| R8 | Wire | round-trip bằng nhau (cả bản từ chối); 9 mã lỗi wire đúng ca |
| G1 | Spy profiler | không gọi decision/valuation/valuation_constrained/macro_bridge/scenarios/experience, `PaperDesk.decide/_card`, `build_case`, `q08q10_slice.analyze`, `Slice.decide`; có gọi `resolve_key`, `run_k5`, `market_gate`, `analyze` constraints |
| G2 | No-write | log/versions/events/registry/heads của store, byte bundle, declaration, mapping không đổi; reader/hook profile được khôi phục |
| G3 | Limits/khóa | `limits` == §8 trong mọi bản ghi; không khóa chứa token cấm của Q08 ngoài `actual_executable_quantity`; không có giá trị BUY/SELL |
| N1–N5 | Đặc tả native (đúng cả trước và sau seam) | `read_q06` nhận đột biến dấu B03.09 và scale B03.21 không chặn; K5 chặn locator C; `derive_inputs.net_debt` chỉ đọc cash; W0 mâu thuẫn SCOPE_SIGNATURE |

RED trên baseline: N1–N5 đạt (mô tả khoảng trống native, **không** là bằng chứng sửa), mọi ca seam lỗi vì chưa có module. Không thay expected sau khi thấy actual; nếu một ca sai sau khi chạy, ghi FAIL, giữ log, không tự sửa vòng 2.

## 12. Không tuyên bố

Không chứng minh tích hợp U, B1, giá trị kinh tế, nguồn thật, AVAILABILITY/SOURCE_AUTHENTIC/NL09. Positive chỉ là P/S nhận dữ kiện trong phạm vi consumer native thật. Admission không phải quyền quyết định.
