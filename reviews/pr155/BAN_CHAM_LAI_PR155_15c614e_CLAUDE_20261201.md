GỘP ĐƯỢC — commit 15c614e162e6b6a7b73142652cb89efd691b2983

# Bản chấm lại PR #155 — Q05-B1/K4

- Người chấm: Claude (Anthropic), khác nhà cung cấp với người viết ChatGPT (OpenAI) theo L-09. Ngày 01/12/2026.
- HEAD được chấm: `15c614e162e6b6a7b73142652cb89efd691b2983` (tree `0f7f13c448791dd29e64a0ff8d6e8c07dc16b993`). Commit cha là `6effe364394d45641a9fe3c62bac852b5d304b16`, HEAD đã chấm SỬA TRƯỚC ở vòng trước. Base PR `eaaa893`. Main `5628e750386d9a0f0bd2da9fe65c872992c40b5f`, không đổi.
- Kết luận này chỉ áp dụng cho đúng SHA trên. Mọi commit mới cần chấm lại.
- Tôi không sửa PR, không gộp main, không đụng Ledger, raw, policy, safety hay workflow.

## 1. Diff `6effe36` → `15c614e`

- Một commit, chỉ đổi `tests/test_decision_support.py`: **+61, −0**. Không xóa hay nới assert nào.
- Mọi đường dẫn khác giữ nguyên byte. Tree hash không đổi với `decision_support/` (`5e12925a…`), `governance/`, `examples/`, `tools/`, `.github/`.
- Nội dung thêm:
  - (a) assert trường mô phỏng cho ba test cũ đã thành hằng đúng (B1);
  - (b) `test_unbound_fact_entity_namespace_is_checked_independent_of_bindings`, có ca đối chứng sạch (B2);
  - (c) `test_exit_simulation_capacity_matches_independent_lot_boundaries`: 2 trạng thái giao dịch × 4 khối lượng × 5 mức ADV = 40 tổ hợp, so với oracle số nguyên.

## 2. Kiểm thử chạy lại

| Phép | Kết quả |
|---|---|
| Cục bộ trên HEAD, Python 3.12 với bản ghim: `test_decision_support`, `test_market_evidence`, `test_macro_scenarios`, `test_experience_audit` | 88 passed, 124 subtests |
| 5 test bị sửa hoặc thêm | 5 passed, 42 subtests (40 tổ hợp + 2 ca trích/không trích) |
| CI Tests 46605117287 trên ref gộp `8fda433` = HEAD + main `5628e75` | SUCCESS: 1115 passed, 915 subtests (vòng trước 1113/873, tức +2 test và +42 subtests), PIT-001 NOT_READY 18 phát hiện |
| Cây gộp thử cục bộ main + HEAD (tree `7044d680`), toàn bộ bước CI | Xem mục 7 |
| Bộ 6933 đầu vào đối kháng, chạy lại trên HEAD mới | **0/6933 phiếu khác** so với `6effe36`, so từng byte; 0 vi phạm bất biến I1–I10 |

## 3. M04 và M16 không còn sống sót

Chạy lại đủ 20 đột biến của vòng trước trên HEAD mới, đo bằng hai bộ test liên quan của PR:

| | `6effe36` | `15c614e` |
|---|---|---|
| Số đột biến bộ test PR diệt | 12/20 | **15/20** |
| M04 (bỏ namespace `entity`) | sống | **KILL** |
| M16 (trần ngày bỏ qua cờ không giao dịch được) | sống | **KILL** |
| M14 (gán `SYNTHETIC_ONLY` trước kiểm namespace) | sống | **KILL** |
| M15 (lượng mô phỏng bỏ qua trần ngày) | KILL | KILL |

Không đột biến nào bị diệt ở vòng trước mà nay sống lại. Năm đột biến còn sống:

- M02, M18, M20 tương đương về quyết định.
- M03 chỉ đổi nhãn status của một guard dư thừa; bộ bất biến diệt được.
- M17 chỉ lộ ở ca tràn số.

Không đột biến nào trong năm cái này là lỗi chặn.

## 4. Kiểm định 40 tổ hợp thanh khoản và lô

**Oracle của test.** `expected = min(q // lot, adv // (4·price·lot))·lot` khi giao dịch được, và 0 khi không, với price=5000, lot=100, tham gia=¼. Đây là phép tính số nguyên độc lập với đường float của mã: tham gia ¼ và giá 5000 làm phép chia trong mã chính xác. Cặp ADV 1 999 999 / 2 000 000 nằm đúng ranh giới một lô của trần ngày. Các khối lượng 50 và 250 phủ lô lẻ, 100 phủ đúng một lô, ADV=0 phủ trường hợp không thanh khoản.

**Năng lực phát hiện.** Tôi đo bằng các đột biến biên riêng cho tổ hợp này, chạy hai cột: test 40 tổ hợp đứng một mình, và phần còn lại của bộ test PR (bỏ test này ra).

| Đột biến | Test 40 tổ hợp | Phần còn lại |
|---|---|---|
| M15 bỏ trần ngày | KILL | KILL |
| M16 bỏ cờ không giao dịch được | KILL | KILL |
| B1 `round` thay `floor` ở trần ngày | KILL | **sống** |
| B2 `ceil` thay `floor` | KILL | **sống** |
| B3 lượng đủ điều kiện không làm tròn lô | KILL | KILL |
| B4 trần ngày bỏ tỷ lệ tham gia | KILL | **sống** |
| B5 `max` thay `min` | KILL | KILL |
| B6 trần ngày không làm tròn lô | sống | sống |
| B7 chặn khi lượng ≤ 1 lô thay vì = 0 | KILL | **sống** |

Test 40 tổ hợp diệt 8/8 đột biến không tương đương, trong đó 4 đột biến chỉ nó bắt được. B6 là đột biến **tương đương về toán học**: vì `floor(floor(x)/lot) = floor(x/lot)` với lô nguyên, kết quả cuối vẫn làm tròn lô nên không thể phân biệt. Kết luận: 40 tổ hợp là phép thử có năng lực phát hiện thật, không phải tăng số lượng.

Giới hạn, không chặn: chỉ một bộ (giá, lô, tỷ lệ tham gia), chưa đổi vùng bước giá hay lô 1.

## 5. Fact không gắn binding: ca sạch và ca sai namespace

**Test mới của PR** dùng cùng một fact thừa. Ca sạch với `entity=SYNTH_OTHER` ra `BUY/PASS`, status `SYNTHETIC_ONLY`. Đổi đúng một trường `entity=REALCO` thì ra `NEEDS_REVIEW/BLOCKED`, đúng lý do, status `UNVALIDATED`, lượng mô phỏng 0. Cả hai ca trích và không trích.

**Kiểm độc lập của tôi** gồm 7 trạng thái hạt giống (BUY, WAIT, HOLD, REDUCE, EXIT, NEEDS_REVIEW, EXIT không giao dịch được) × có/không trích × 10 biến thể của fact thừa:

| Biến thể fact thừa | Kết quả |
|---|---|
| Sạch | **Quyết định không đổi** so với không có fact thừa, trên mọi trạng thái (phép biến đổi giữ nguyên nghĩa) |
| `entity=REALCO`, `entity=SYNTH_`, `source_id=HOSE`, locator `https://…`, `review_status=REVIEWED`, toàn bộ thật, `value` kiểu chuỗi, `available_at` tương lai | NEEDS_REVIEW trên mọi trạng thái |
| `source_sha256` = SHA của tệp raw thật | Không đổi, tức vẫn được nhận. Đây là giới hạn N3 đã nêu, không chặn |

Mọi phiếu đều giữ `daily_executable_quantity=0`, `execution_available=false`, `real_case_authorized=false`.

## 6. Không đổi mã sản phẩm, không suy yếu cổng an toàn

- Không đổi mã sản phẩm, policy (`governance/DECISION_POLICY.yaml`, `SAFETY_STATE.yaml` cùng tree), workflow hay tools.
- Hành vi sản phẩm giống từng byte trên 6933 đầu vào.
- Thay đổi chỉ **thêm** assert. Không có `skip`, không nới dung sai, không đổi kỳ vọng cũ.

## 7. Tích hợp cục bộ

Cây gộp main `5628e75` + `15c614e` (tree `7044d680c9b674ff0a3cf741bdb74e7a7de1768d`), chạy đủ các bước của `tests.yml`:

| Bước | Kết quả |
|---|---|
| Mọi `tests/test_*.py` đều có trong CI | Đạt |
| PIT-001 replay hai lần | `cmp` trùng, NOT_READY, 18 phát hiện |
| pytest UNITTEST | **1115 passed, 915 subtests**, khớp CI GitHub |
| 6 script | OK cả 6 |
| Thứ tự adjustment/governance theo hai chiều | 37 passed × 2 |
| B1 price evidence | OK |
| `validate.py` | OK, 1 cảnh báo có sẵn |
| `ledger_audit --base 5628e75` | OK, sổ chỉ-ghi-thêm |
| `git status` sau test | Sạch |

## 8. Lỗi chặn

**Không có.** B1 và B2 của vòng trước đã được xử lý đúng như đề xuất, có ca đối chứng sạch và oracle độc lập.

## 9. Góp ý không chặn, giữ nguyên từ vòng trước

- **N1:** thêm `card_contract_version` tách khỏi `schema_version` của đầu vào.
- **N2:** một trường quyền duy nhất mà mọi consumer phải kiểm trước tiên.
- **N3:** sổ đăng ký fixture để "tổng hợp" thành thuộc tính kiểm được; hiện SHA tệp raw thật và URL sàn trong `synthetic:` vẫn được nhận.
- **N4:** test cho ca tràn số sau bước đọc cờ (M17) và ký tự vô hình trong locator.
- **N5:** quy ước `SYNTHETIC:fx` của demo macro.

Mức kiểm chứng giữ nguyên **IMPLEMENTED_NOT_VALIDATED**. Test xanh không là bằng chứng hiệu quả đầu tư.

## 10. L-09

Cổng vẫn đỏ vì `reviewed_by` trống. Để cổng xanh:

1. Owner dán bản chấm này thành bình luận PR. Dòng đầu phải đúng `GỘP ĐƯỢC — commit 15c614e162e6b6a7b73142652cb89efd691b2983`; tôi đã kiểm định dạng này bằng chính hàm `check_review_evidence` của kho.
2. Sau đó điền `reviewed_by: Claude (Anthropic)` vào thân PR.

Owner quyết định gộp.
