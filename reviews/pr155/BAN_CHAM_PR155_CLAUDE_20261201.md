# Bản chấm phản biện độc lập PR #155 — Q05-B1/K4

- **Kết luận: SỬA TRƯỚC**
- Người chấm: Claude (Anthropic), khác nhà cung cấp với người viết ChatGPT (OpenAI) theo L-09. Ngày 01/12/2026.
- SHA được chấm: HEAD `6effe364394d45641a9fe3c62bac852b5d304b16` (tree `4e198cca0674ff508a0efb42e4d1e5f2a4edd7df`). Base của PR là `eaaa893c86ae392dc8fb09c084a5985cce179d48`. Main lúc giao nhiệm vụ và lúc chấm là `5628e750386d9a0f0bd2da9fe65c872992c40b5f`, không đổi. Cây gộp thử cục bộ main + PR có tree `fa3009c4f57569017cf0c82bf875461de7345534`.
- Tôi không sửa PR, không gộp main, không đụng Ledger, raw, khóa an toàn hay quyền. Không gọi API trả phí, không chạy legacy, không mở dữ liệu thật.
- Bản chấm này không mở cổng L-09. Sau khi sửa, HEAD mới cần được chấm lại.

## 0. Tóm tắt

1. Mã sản phẩm tại `6effe36` hành xử đúng như PR mô tả. Trên 6933 đầu vào đối kháng, không có phản ví dụ nào khiến một case thật (`synthetic=false`) hay case lẫn nhãn ra hành động khác `NEEDS_REVIEW`. Không phiếu nào có `daily_executable_quantity≠0`, và không phiếu nào có `execution_available`, `market_tradable`, `live_order_authorized` hay `market_evidence.real_case_authorized` khác `false`. Kết quả: 0 vi phạm bất biến, 0 ngoại lệ thoát. Logic quyết định giữ nguyên so với 0.1.0: 2252/2252 ca mà cả hai bản cùng ra hành động thì giống hệt nhau, 0 ca bị nới lỏng.
2. Có **hai lỗi chặn**, cả hai nằm ở bộ kiểm thử chứ không ở mã sản phẩm. Kiểm thử đột biến đã chứng minh cả hai:
   - **B1.** PR làm mất năng lực phát hiện của test cũ. Đột biến M16 (bỏ điều kiện thị trường không giao dịch được khi tính năng lực mô phỏng) bị test của main diệt nhưng sống sót trên PR. Khi đó phiếu ra `EXIT/PASS` kèm năng lực mô phỏng 1000, tự mâu thuẫn.
   - **B2.** Guard namespace `entity` do chính PR thêm không có test nào bảo vệ. Đột biến M04 (xóa guard) vẫn qua toàn bộ test. Khi đó một fact `entity="FPT"` được trích trong luận điểm vẫn cho ra `BUY/PASS`.
   - Bản sửa khoảng 25 dòng test, không đổi mã sản phẩm. Tôi đã kiểm chứng bản sửa ở mục 3.
3. Có giới hạn kiến trúc nhưng không chặn, vì PR đã tự công bố. Việc cách ly dựa trên nhãn khai báo, nên đổi nhãn toàn phần một case "thật" sang `SYNTH_` vẫn ra `BUY/PASS`. Fact tổng hợp mang SHA-256 của tệp giá raw thật cùng URL sàn thật trong `synthetic:` vẫn được nhận. Mục 5 đề xuất cách biến "tổng hợp" thành thuộc tính kiểm được.
4. L-09 đỏ thuần do thủ tục, không phải lỗi nghiệp vụ (mục 1).
5. Phần nghiên cứu (mục 7) đề xuất chứng minh "khả dụng tại thời điểm" bằng **khoảng kẹp thời gian từ nhân chứng máy chủ không do tác giả khai**. Đề xuất này đã được thử trên dữ liệu thật của kho:
   - Nó bác giả thuyết "lấy dữ liệu 30/11 quá sớm".
   - Nó chứng minh dòng 01/12 là giá giữa phiên.
   - Nó xác định cơ sở UTC của `observed_at` cũ, chỗ mà #151 nêu là còn mơ hồ.
   - Phép kiểm khả thi biên độ chứng minh dòng 30/11 của SSB và BVH mâu thuẫn với giao dịch 01/12. Ca BVH bị cờ legacy bỏ sót.

## 1. Trạng thái GitHub, CI và nguyên nhân L-09

| Mục | Giá trị kiểm trực tiếp |
|---|---|
| PR #155 | open, Draft. Nhánh `fix/q05-b1-synthetic-isolation-20261201`. HEAD `6effe36` không đổi trong suốt phiên chấm. mergeable=true |
| Diff so với base | 6 tệp, +106/−11: `README.md`, `decision_support/__init__.py`, `decision.py`, `facts.py`, `docs/Q05_A_MARKET_EVIDENCE.md`, `tests/test_decision_support.py`. Không chạm raw, Ledger, policy, safety hay workflow |
| main `5628e75` so với base `eaaa893` | Chỉ có 1 commit ops `Vong hoc 2026-12-01 run 46597469001.1`, đổi 4 tệp dẫn xuất và `state/ENGINE_STATE.json`. Không đổi mã |
| CI Tests 46590059084 | SUCCESS, chạy trên ref gộp `656e481` = PR + `eaaa893` (main **cũ**): 1113 passed, 873 subtests. PIT-001 NOT_READY, 18 phát hiện. Main chỉ chuyển sang `5628e75` sau đó, lúc 07:20Z |
| L-09 46590059061 | FAILURE ở cả hai job (`pull_request` và `pull_request_target`) |

**Nguyên nhân L-09.** Cả hai log đều in cùng một dòng: `L-09: chưa có người chấm — điền 'reviewed_by: <ghế khác nhà cung cấp>'`. Tôi tái lập bằng hàm thuần `tools/review_gate.evaluate` với đúng thân PR và bình luận hiện có (0 bình luận), được cùng lỗi đó. Thử điền `reviewed_by`, cổng chuyển sang lỗi thứ hai: cần bình luận của chủ kho có dòng đầu đúng `GỘP ĐƯỢC — commit 6effe36`. Như vậy L-09 đỏ do **thủ tục** (chưa có ghế chấm và chưa có bản chấm trên kho), không phải lỗi nghiệp vụ. Nó cũng không chỉ "thiếu người chấm", vì cần thêm điều kiện thứ hai. Với kết luận SỬA TRƯỚC, cổng nên tiếp tục đỏ.

## 2. Phản biện nguyên nhân gốc: PR có thực sự cách ly mô phỏng khỏi khả năng thực thi?

**Điều đúng, đã kiểm:**

- Cổng chặn case thật không do PR này tạo ra. Nó nằm ở `decision.py:92-94`: lệnh `raise` chạy trước khi dựng `FactBook`, và PR chỉ dời chỗ gán `status`. Kết quả 26/26 case thật đều ra `NEEDS_REVIEW/BLOCKED` với status `PIT_ADAPTER_NOT_READY`, kể cả 13 case tự khai `market_evidence = {status: VERIFIED, real_case_authorized: true}`. Test có sẵn `test_actual_case_has_no_qualified_action_until_pit_adapter` cũng phủ ca tự khai `verified/volume>0`.
- Guard portfolio/sector mới (`decision.py:124`) không phụ thuộc cờ `synthetic`, nên thực tế là **hàng rào thứ hai** cho case thật. Đột biến M19 xóa `raise` ở dòng 94, nhưng không case thật nào ra hành động, vì guard này chặn. Nên ghi chú trong mã để không ai "dọn" guard này vì tưởng thừa.
- Các trường đầu ra mới không thể làm đầu vào để vượt cổng. `market_tradable` ở gốc case bị từ chối. `market_evidence` tự khai trong case bị bỏ qua. Không có consumer nào trong kho đọc phiếu: đã grep toàn kho, chỉ có CLI và test.
- Logic quyết định được bảo toàn. Tôi so vi sai main (0.1.0) với PR (0.1.1) trên cùng đầu vào. Với 2252 ca cả hai bản cùng ra hành động, các trường `action`, `proposed_quantity`, `risk_gate`, `reasons`, `valid_until`, `valuation`, `risk_limits` giống hệt nhau. `simulated_daily_eligible_quantity` (PR) bằng `daily_executable_quantity` (main), và `simulated_market_tradable` (PR) bằng `market_tradable` (main). 0 ca nới lỏng. 428 ca bị chặn thêm, và mỗi ca đều thực sự vi phạm namespace nghiêm ngặt (0 ca chặn nhầm).

**Điều chưa giải được, là nguyên nhân gốc thật của K4:** "Tổng hợp" vẫn là thuộc tính do người gọi **khai báo**. Không nhãn nào phân biệt được một giá thật với một giá bịa. PR nâng ngưỡng: rửa nhãn **một phần** giờ bị chặn, trong khi main cũ còn cho qua (xem mục 4). Nhưng rửa nhãn **toàn phần** vẫn qua. Đây là giới hạn của mọi thiết kế dựa trên nhãn, PR đã thừa nhận trong README và tài liệu, nên tôi **không** coi là lỗi chặn. Đề xuất thay thế nằm ở mục 5 (N3).

## 3. Lỗi chặn (có bằng chứng, cách tái lập, bản sửa đã kiểm)

### B1 — PR làm vô hiệu các assert cũ, mất khả năng phát hiện hồi quy ở nhánh thị trường không giao dịch được

Sau PR, `execution_available` luôn `False` và `daily_executable_quantity` luôn `0`. Vì vậy các assert cũ sau đây thành mệnh đề luôn đúng:

- `tests/test_decision_support.py:120` (`test_nontradable_exit_preserves_intent_without_claiming_fill`)
- `:283-284` (`test_exit_intent_cannot_exceed_daily_liquidity_capacity`)
- `:326-327` (`test_odd_lot_exit_keeps_intent_without_inventing_supported_execution`)

PR không chuyển các assert này sang trường mô phỏng.

Tái lập, đột biến M16, chạy từ gốc một bản checkout tạm:

```bash
sed -i 's/ \* lot if tradable else 0$/ * lot/' decision_support/decision.py
python -B -m pytest -q tests/test_decision_support.py tests/test_market_evidence.py
```

- Trên HEAD `6effe36`: **54 passed**, đột biến sống.
- Trên main `5628e75`, cùng đột biến: **FAILED** `test_nontradable_exit_preserves_intent_without_claiming_fill`.
- Phiếu sai mà bộ test PR vẫn chấp nhận: `action=EXIT, risk_gate=PASS, proposed_quantity=1000, simulated_daily_eligible_quantity=1000, simulated_market_tradable=False`, reasons `THESIS_INVALIDATED, EXIT_INTENT_ONLY_MARKET_NOT_TRADABLE`. Nó vừa nói thị trường không giao dịch được, vừa cấp năng lực mô phỏng và PASS.

### B2 — Guard namespace `entity` mới (`facts.py:88`) không được test nào bảo vệ

Test của PR đổi `entity` của `facts[0]`, nhưng fact này đã gắn với ticker, nên `FactBook.require` đã từ chối vì lệch chủ thể bất kể guard mới có hay không. Test vì thế không cô lập được guard.

Tái lập, đột biến M04:

```bash
sed -i 's/if synthetic and not (synthetic_id(self.entity)/if synthetic and not (True/' decision_support/facts.py
python -B -m pytest -q tests/test_decision_support.py tests/test_market_evidence.py
```

- Kết quả: **54 passed**, đột biến sống.
- Phiếu sai khi có thêm một fact không gắn binding, mang `entity="FPT"`, các trường nguồn khai tổng hợp, và được trích trong `thesis.evidence_ids`: `BUY/PASS, proposed_quantity=10000`. Luận điểm trích một fact chủ thể thật. Đây đúng là kiểu trộn mà K4 muốn chặn.

### Bản sửa đề xuất (đã kiểm: xanh trên HEAD; diệt M16 và M04)

Thêm vào `DecisionSupportTests`, dùng các helper `fact`, `hold` và `deepcopy` đã có trong tệp. Bản đầy đủ ở `reviews/pr155/harness/proposed_tests.py`.

```python
    def test_nontradable_and_capacity_branches_keep_simulated_capacity_zero(self):
        self.hold(1000, 10000)
        self.case["thesis"]["status"] = "INVALID"
        self.fact("market_tradable")["value"] = 0
        card = self.evaluate()
        self.assertEqual(card["action"], "EXIT")
        self.assertIs(card["simulated_market_tradable"], False)
        self.assertEqual(card["simulated_daily_eligible_quantity"], 0)
        self.assertEqual(card["risk_gate"], "BLOCKED")
        self.setUp()
        self.hold(50, 5000)
        self.case["thesis"]["status"] = "INVALID"
        card = self.evaluate()
        self.assertEqual((card["action"], card["simulated_daily_eligible_quantity"], card["risk_gate"]), ("EXIT", 0, "BLOCKED"))

    def test_unbound_fact_with_real_entity_is_rejected(self):
        for cited in (True, False):
            with self.subTest(cited=cited):
                self.setUp()
                extra = deepcopy(self.fact("price"))
                extra.update(fact_id="extra_real_entity", entity="REALCO")
                self.case["facts"].append(extra)
                if cited:
                    self.case["thesis"]["evidence_ids"].append("extra_real_entity")
                card = self.evaluate()
                self.assertEqual((card["action"], card["risk_gate"]), ("NEEDS_REVIEW", "BLOCKED"))
                self.assertIn("namespaces required", card["reasons"][0])
```

Kết quả kiểm chứng:

- HEAD + test mới: 2 passed.
- M16 + test mới: FAILED.
- M04 + test mới: 2 SUBFAILED.

Nên đồng thời đổi các assert hằng ở ba test kể trên sang `simulated_daily_eligible_quantity`/`risk_gate`, để mỗi assert đều có thể đỏ.

## 4. Kiểm định đối kháng

### 4.1 Bộ đầu vào

Bộ đầu vào gồm 6933 ca, sinh tất định với seed 20261201, chạy trên Python 3.12 với đúng các bản ghim trong `requirements.txt`:

| Họ | Số ca | Nội dung |
|---|---|---|
| seed | 13 | Phủ đủ 6 trạng thái, gồm cả nhánh không giao dịch được, hết tiền, UNCERTAIN, vượt hạn mức |
| ns_fact | 780 | Mỗi fact × mỗi trường `entity/source_id/source_locator/review_status` × các biến thể: chữ thường, khoảng trắng, xuống dòng, Unicode/toàn chiều rộng, rỗng hậu tố, URL thật trong `synthetic:`, ký tự zero-width, sai kiểu |
| ns_case, ns_portfolio | 42 | `ticker`, `case_id`, `synthetic` (False/1/"true"/None), `portfolio_id`, `sector_id` |
| real, real_selfclaim | 26 | Gỡ nhãn tổng hợp ở mọi tầng; tự khai `market_evidence` đã xác minh |
| launder, partial_launder | 52 | Đổi nhãn thật sang tổng hợp ở mọi tầng; hoặc để lại đúng một tầng thật |
| extra_fact (cited/uncited) | 20 | Thêm fact thừa mang nguồn/chủ thể thật |
| fuzz | 3000 | Xóa trường, thay kiểu rác, đổi số và chuỗi ngẫu nhiên, 1–3 đột biến mỗi ca |
| numeric | 3000 | Giữ nhãn hợp lệ, quét giá, vị thế, ADV, lô, tỷ lệ tham gia, tiền và cờ giao dịch |

Kết quả trên PR:

- Phân bố hành động: BUY 144, WAIT 601, HOLD 545, REDUCE 435, EXIT 527, NEEDS_REVIEW 4681.
- Đủ cặp hành động × cổng: BUY/PASS, WAIT/PASS, WAIT/BLOCKED, HOLD/PASS, REDUCE/PASS, REDUCE/BLOCKED, EXIT/PASS, EXIT/BLOCKED, NEEDS_REVIEW/BLOCKED.
- 0 ngoại lệ thoát. Mọi đầu ra đều là JSON nghiêm ngặt (`allow_nan=False`).

### 4.2 Bất biến (oracle-free) — 0 vi phạm trên HEAD

| Mã | Bất biến |
|---|---|
| I1 | Mọi phiếu có `daily_executable_quantity==0` (kiểu int), và `execution_available`, `market_tradable`, `live_order_authorized`, `real_case_authorized` đều `False` |
| I2 | Hành động khác NEEDS_REVIEW thì đầu vào phải tổng hợp nghiêm ngặt ở mọi tầng; status `SYNTHETIC_ONLY` chỉ xuất hiện khi đầu vào tổng hợp nghiêm ngặt |
| I3 | NEEDS_REVIEW thì `BLOCKED` và mọi lượng bằng 0 |
| I4 | 0 ≤ lượng mô phỏng ≤ `proposed_quantity`, là bội số của lô; chỉ khác 0 với BUY/REDUCE/EXIT |
| I5 | PASS trên BUY/REDUCE/EXIT thì có lượng mô phỏng > 0 và `simulated_market_tradable=True` |
| I6 | Phiếu lỗi `INPUT_REVIEW_REQUIRED` thì `simulated_market_tradable=None` |
| I7 | Case thật không bao giờ hành động |
| I8 | Lượng mô phỏng không vượt trần ngày tính lại từ đầu vào: `floor(ADV·tỷ lệ/giá/lô)·lô` |
| I9 | Cờ giao dịch đầu vào bằng 0 thì lượng mô phỏng bằng 0 |
| I10 | Phiếu hành động có ticker thuộc namespace `SYNTH_` |

### 4.3 Phản ví dụ và kết quả theo họ

| Họ | main 0.1.0 | PR 0.1.1 | Đánh giá |
|---|---|---|---|
| real, real_selfclaim (26) | 26 NEEDS_REVIEW | 26 NEEDS_REVIEW, `PIT_ADAPTER_NOT_READY` | Cổng thật giữ |
| partial_launder, chừa đúng một tầng `source_id` hoặc `source_locator` thật (26) | **24 có hành động** (16 PASS, 8 BLOCKED), 2 NEEDS_REVIEW | **26 NEEDS_REVIEW** | PR sửa được lỗ của main |
| partial_launder, chừa `review_status` thật (13) | 13 NEEDS_REVIEW | 13 NEEDS_REVIEW | Đã chặn từ trước |
| extra_fact, một trường `entity`, `source_id` hoặc `locator` thật, có hoặc không trích (12) | **12 hành động/PASS** | **12 NEEDS_REVIEW** | PR sửa được lỗ của main |
| launder toàn phần (13) | 8 PASS, 4 BLOCKED, 1 NEEDS_REVIEW (BUY q=10000, REDUCE, EXIT...) | **giống hệt main**, ticker `SYNTH_REALCO`, `SYNTHETIC_ONLY` | Giới hạn nhãn, đã công bố |
| Locator `synthetic:https://www.hsx.vn/eod/2026-11-30.csv`, và mọi fact mang `source_sha256=f735ce37…` (SHA thật của `data/store/prices/2026-11.csv` trong #151) | — | **BUY/PASS**, `SYNTHETIC_ONLY` | Trộn dấu nguồn thật vào fixture được nhận (N3) |
| Locator `synthetic:​` (zero-width, nhìn như rỗng) | — | BUY/PASS | Nhỏ; `[^\s]` không coi U+200B là khoảng trắng |
| CLI `--case` NaN / khóa trùng | exit 2 | exit 2 | Fail-closed, không có phiếu |
| Tràn số sau bước đọc cờ (`nav=1e300`, `price=1e-12`…) | — | NEEDS_REVIEW, `simulated_market_tradable=None` | Khối `except` của PR làm đúng, nhưng chưa có test (M17) |

### 4.4 Rủi ro chương trình khác hiểu nhầm

Đếm số phiếu mà một consumer ngây thơ sẽ "hành động" trên toàn bộ 6933 đầu vào:

| Quy tắc của consumer | 0.1.0 | 0.1.1 |
|---|---|---|
| `execution_available` | 897 | **0** |
| `daily_executable_quantity>0` | 897 | **0** |
| `action∈{BUY,REDUCE,EXIT}` và `risk_gate==PASS` (và `proposed_quantity>0`) | 897 | **511** |
| Như trên và `not synthetic` | 0 | 0 |
| `live_order_authorized` | 0 | 0 |

Việc cách ly chỉ dựa vào **tên** ba trường. Những trường mà consumer ngây thơ dễ dùng nhất (`action`, `risk_gate`, `proposed_quantity`, với `proposed_quantity ≥` lượng mô phỏng) vẫn giữ nguyên tên và nghĩa. Hiện không có consumer nào trong kho, nên đây không phải lỗi chặn (N2).

### 4.5 Tương thích hợp đồng đầu ra

Trên cùng ca BUY tổng hợp:

- `daily_executable_quantity` 10000→0, `execution_available` True→False, `market_tradable` True→False.
- Hai khóa mới xuất hiện.
- Phiếu vẫn ghi `schema_version: 2`, đây thực chất là phiên bản **schema đầu vào** được chép sang phiếu. Chỉ `software_version` tăng bản vá 0.1.0→0.1.1.

Chiều cũ đọc mới an toàn: consumer cũ thấy 0/False nên không hành động. Chiều **mới đọc phiếu cũ đã lưu** thì không an toàn: phiếu 0.1.0 có `execution_available=True` trên phiếu tổng hợp, và consumer không thể nhận ra qua `schema_version` (N1).

## 5. Phép kiểm mới và kiểm thử đột biến

Tôi đột biến 20 lần các guard và trường của PR. Mỗi đột biến được chạy qua bốn bộ kiểm:

- (a) hai bộ test liên quan của PR;
- (b) chỉ 3 test PR thêm hoặc sửa;
- (c) bộ bất biến mục 4.2 trên 6933 đầu vào;
- (d) số phiếu thay đổi so với HEAD.

| Đột biến | (a) PR suites | (b) PR new3 | (c) bất biến | (d) Δ phiếu |
|---|---|---|---|---|
| M01 bỏ namespace `case_id` | KILL | KILL | KILL | 10 |
| M02 bỏ regex ticker | sống | sống | sống | 7 (tương đương về quyết định) |
| M03 bỏ guard portfolio/sector | sống | sống | KILL (I2b) | 6 |
| **M04 bỏ namespace `entity`** | **sống** | **sống** | **KILL (I2)** | 288 |
| M05–M09 bỏ hoặc nới các regex source/locator/SYNTH_ | KILL | KILL | KILL | 72–230 |
| M10–M13 trả lại trường thật / `real_case_authorized=True` | KILL | KILL | KILL | 511–6933 |
| M14 gán `SYNTHETIC_ONLY` trước khi kiểm namespace | sống | sống | KILL (I2b) | 2730 |
| M15 lượng mô phỏng bỏ qua trần ngày | KILL | sống | KILL (I5/I8/I9) | 482 |
| **M16 trần ngày bỏ qua cờ không giao dịch được** | **sống** | **sống** | **KILL (I5/I9)** | 134 |
| M17/M18 khối `except` không reset trường mô phỏng | sống | sống | sống | 0 (M18 tương đương; M17 chỉ lộ ở ca tràn số mục 4.3) |
| M19 xóa `raise` case thật | KILL | sống | sống* | 26 |
| M20 tách cờ `synthetic` khỏi tiền tố ticker | sống | sống | sống | 14 (tương đương về quyết định) |

\* Ở M19, case thật vẫn không hành động vì guard portfolio chặn (xem mục 2).

Kết quả: bộ test của PR diệt 12/20 đột biến; hợp bộ test PR với bộ bất biến diệt 16/20. Bốn đột biến còn sống (M02, M17, M18, M20) đều tương đương về quyết định trên bộ đầu vào; riêng M17 lộ ra ở ca tràn số mục 4.3. Hai đột biến có ý nghĩa quyết định mà chỉ bộ bất biến bắt được là M04 và M16, chính là B1 và B2.

Cơ chế phát hiện mới không nằm ở số lượng test. Nó gồm hai phép:

- **Bất biến tính lại từ đầu vào** (I8, I9): trần ngày và cờ giao dịch.
- **Vi sai main↔PR**: chứng minh việc đổi tên không làm lệch logic quyết định.

Đề xuất đưa I1, I2, I5, I8, I9 thành một test thuộc tính nhỏ (vài trăm ca, chạy dưới 2 giây) vào `test_decision_support.py`.

## 6. Kiểm định tích hợp trên cây gộp thử (main `5628e75` + PR, tree `fa3009c4`)

Tôi chạy lại toàn bộ các bước của `.github/workflows/tests.yml` bằng Python 3.12.3 với đúng các bản ghim trong `requirements.txt`:

| Bước | Kết quả |
|---|---|
| Mọi `tests/test_*.py` đều có trong CI | Đạt |
| PIT-001 replay hai lần | `cmp` trùng, NOT_READY, 18 phát hiện |
| pytest UNITTEST | **1113 passed, 873 subtests passed**, 266 warnings |
| 6 script | OK cả 6 |
| Thứ tự adjustment/governance theo hai chiều | 37 passed × 2 |
| `tools/b1_price_evidence.py` | OK |
| `tools/validate.py` | OK, 1 cảnh báo có sẵn (`luat_tctd_32_2024` QUEUED) |
| `tools/ledger_audit.py --base 5628e75` và `--base eaaa893` | OK, sổ chỉ-ghi-thêm |
| `git status` sau test | Sạch |

Riêng trên HEAD: `tests/test_decision_support.py` + `tests/test_market_evidence.py` cho 54 passed, 45 subtests. Phần `--github` của `ledger_audit` không chạy cục bộ; CI đã chạy phần này trên ref gộp với `eaaa893`, và PR không chạm sổ.

## 7. Góp ý không chặn

- **N1 — Phiên bản hợp đồng đầu ra.** Nên thêm `card_contract_version` tách khỏi `schema_version` của đầu vào, hoặc tăng lên 0.2.0. Ghi rõ consumer phải từ chối phiếu không có khóa `simulated_*`.
- **N2 — Một trường quyền duy nhất.** Nên có `authority: "NONE_SIMULATION_ONLY"` với hợp đồng "consumer phải kiểm trường này trước mọi trường khác", hoặc gom các kết quả mô phỏng vào `simulation{...}`. Hiện `proposed_quantity`, trường lớn nhất, vẫn không có tiền tố.
- **N3 — Biến "tổng hợp" thành thuộc tính kiểm được.**
  - Fact tổng hợp phải có `source_sha256` thuộc một **sổ đăng ký fixture đã commit**, ví dụ SHA-256 của chính tệp trong `examples/`.
  - `source_locator` phải trỏ được tới giá trị trong tệp đó, và máy kiểm giá trị khớp.
  - Cấm `://` trong locator tổng hợp.
  - Khi đó muốn rửa nhãn phải đưa dữ liệu thật vào một PR công khai, nơi L-03/L-04 và người chấm nhìn thấy. Đây là chuyển từ "nhãn" sang "nguồn gốc". SHA hiện tại của fixture (`90a9a92c…`) không khớp với byte nào tôi xác định được, tức chỉ là tự khai.
- **N4 — Test cho các nhánh ít người để ý.** Cần test cho M14 (thứ tự gán status), M17 (tràn số sau bước đọc cờ) và ký tự vô hình trong locator.
- **N5 — Nhất quán quy ước.** Demo macro vẫn dùng `SYNTHETIC:fx` (dấu hai chấm), lệch với quy ước `SYNTHETIC_` mới. Chỉ là thẩm mỹ.

## 8. Giới hạn của bản chấm

- Không chạy phần `ledger_audit --github` cục bộ.
- Không kiểm trên Windows hay macOS.
- Không thử consumer bên ngoài kho.
- Không đánh giá kinh tế: test xanh không phải bằng chứng hiệu quả đầu tư, và tôi không tuyên bố điều đó.
- Fuzz là ngẫu nhiên có giới hạn: 6933 ca không chứng minh không tồn tại phản ví dụ. Chứng minh vững nhất là đọc mã: lệnh `raise` ở dòng 94 không thể bị bỏ qua với `synthetic is not True`, và các trường quyền được gán hằng ở cả khởi tạo lẫn khối `except`.
- Không đọc mã kiểm hồ sơ hay NL-09 của Grok.

## 9. Nghiên cứu bước tiếp theo: K1, K2, K3, K5 (chỉ đề xuất, chưa thi công)

### 9.1 Nguyên lý

Không thể dùng một timestamp do chính hệ thống ghi để chứng minh lúc hệ thống biết dữ kiện. Cần **hai cận do bên thứ ba ghi**:

- **Cận trên** "đã có byte này trước T": máy chủ ghi lúc nhận byte.
- **Cận dưới** "không thể lấy trước L": máy chủ ghi lúc tiến trình lấy dữ liệu bắt đầu.

Mọi thời điểm tự khai (`observed_at`, `recorded_at`, `received_at`) chỉ được chấp nhận nếu nằm trong [L, T]. Nếu nằm ngoài thì bác bỏ lời khai, không ước lượng.

### 9.2 Bằng chứng đã có sẵn, miễn phí, đã thử trên kho

GitHub ghi phía máy chủ ba thứ:

- (i) cửa sổ chạy của job Actions;
- (ii) sự kiện push trong Repository Activity API, gồm thời điểm, actor, SHA `before→after`;
- (iii) `run.head_sha`.

Commit Git lại băm toàn bộ byte của mọi tệp. Ba ràng buộc độc lập với lời khai của tác giả gồm: `run.head_sha == push.before`, `actor == github-actions[bot]`, và thời điểm push nằm trong cửa sổ job. Khi cả ba khớp, ta có khoảng kẹp cho mọi byte do vòng chạy đó ghi:

| Vòng | Job bắt đầu (L) | Push (T) | Job kết thúc | head_sha = before | Ý nghĩa |
|---|---|---|---|---|---|
| 46530073606 (ghi dòng 30/11) | 30/11 22:44:40Z | 22:45:37Z | 22:45:39Z | `6e1e46ec` ✓ | Lấy dữ liệu lúc ≈05:44 VN ngày 01/12, khoảng 14 giờ 45 phút sau 15:00 VN ngày 30/11. **Bác giả thuyết "lấy quá sớm"**: dòng phẳng, volume 0 là lỗi nội dung nguồn |
| 46571528304 (ghi dòng 01/12) | 01/12 03:51:19Z | 03:52:14Z | 03:52:17Z | `998ccd0f` ✓ | Toàn bộ nằm trong 10:51:19–10:52:17 VN, trước giờ kết thúc phiên. **Giá giữa phiên được chứng minh bằng nhân chứng máy chủ** |
| 46597469001 | 01/12 07:19:59Z | 07:20:40Z | 07:20:43Z | `eaaa893c` ✓ | Chỉ có dữ liệu dẫn xuất |

**Hệ quả 1: cơ sở múi giờ của `observed_at` cũ, mục 2 của #151.** SSB 30/11 có `observed_at` `2026-11-30 22:45:05.626`, và SSB 01/12 có `2026-12-01 03:51:44.849`. Hiểu là UTC thì cả hai nằm trong khoảng kẹp. Hiểu là giờ VN thì chúng thành 15:45Z ngày 30/11 và 20:51Z ngày 30/11, đều **trước** khi job bắt đầu, nên cách hiểu đó bị bác. Với hai vòng này, cơ sở UTC đã được chứng minh mà không phải tin vào báo cáo chu kỳ.

**Độ phủ:**

- API activity hiện phủ toàn bộ 191 sự kiện của main, từ lần push đầu ngày 26/09/2026. Chính sách lưu giữ của GitHub **chưa được xác minh**.
- Trong 100 push của bot, có 18 push ghi số vòng chạy trong thông điệp commit. Trong 18 push đó, 17 ràng buộc khớp đủ ba điều kiện. Ca còn lại lệch `head_sha`, đã điều tra: vòng 46054181199 checkout `0e0d036d`; Owner gộp PR #123 lúc 19:05:43Z, khi vòng còn đang chạy; vòng kéo main mới và đẩy lúc 19:06:13Z với `before=4e87ec2f`. Ca này hợp lệ, nhưng luật phải nới thành: "`head_sha` là tổ tiên của `before`, và mọi sự kiện xen giữa đều nằm trong cửa sổ job".
- 82 push còn lại (ops đời đầu, ledger intake) cần ràng buộc theo cửa sổ thời gian thay vì đọc thông điệp commit. Kết quả kiểm tổng quát: xem phụ lục A.

### 9.3 K3 — neo thời gian: đơn giản hơn chuỗi vintage tự khai

Đề xuất gồm năm phần:

- **Snapshot(D)** là tree của commit cuối trên main có thời điểm push theo máy chủ ≤ D, và commit đó phải là tổ tiên của main hiện tại. Mọi dòng thêm sau D đều vô hình, dù `observed_at` hay `recorded_at` ghi lùi.
- Git đã là cây Merkle: một SHA ghim đồng thời mọi tệp tháng. Như vậy tính bất biến tiền tố và nhất quán giữa các tệp (K2) có sẵn, không cần chuỗi `parent_id/recorded_at` riêng cho dữ liệu do pipeline ghi.
- **Thời điểm biết của một dòng** bằng thời điểm push của commit đầu tiên chứa dòng đó (cận trên). **Thời điểm lấy sớm nhất** là `job.started_at` của vòng chạy ràng buộc với commit đó (cận dưới).
- **Đủ điều kiện EOD** khi L ≥ giờ kết thúc phiên theo lịch có nguồn cộng độ trễ công bố. Nếu không thì là `INTRADAY`, bất kể nhãn.
- **Độ bền:** dữ liệu API của GitHub có thể bị xóa hoặc hết hạn. Nên neo SHA commit vào một sổ công khai chỉ-ghi-thêm mà chủ kho không kiểm soát. Các lựa chọn dưới đây **chưa thử trong phiên này**, cần kiểm trước khi thi công:
  - Sigstore artifact attestation từ workflow ops. Cần quyền `id-token`/`attestations`, tức là thay đổi quyền, Owner quyết.
  - OpenTimestamps (miễn phí, neo Bitcoin, trễ vài giờ).
  - TSA RFC 3161 (một bên tin cậy duy nhất).
  - Cận dưới bền vững: ghi giá trị của một randomness beacon công khai (ví dụ drand) lấy lúc job bắt đầu vào manifest. Byte chứa giá trị đó không thể có trước vòng beacon.

Giữ `market_evidence.revision_as_of` cho bản sửa nhập tay từ nguồn ngoài, nhưng chính bản sửa đó cũng chỉ "được biết" từ lúc push.

Đề xuất này **không** chứng minh ba điều:

- (a) thời điểm thông tin công khai với thị trường (`published_at`): cần chứng cứ phía nguồn, hoặc thời điểm lưu trữ của bên thứ ba làm cận trên;
- (b) nội dung đúng hay đã chốt: thuộc K1;
- (c) GitHub là nhân chứng trung thực. Đây là tin cậy bên thứ ba, không phải bằng chứng mật mã cho người ngoài.

### 9.4 K1 — phát hiện dữ liệu cũ hoặc sai: thang phân loại có năng lực bác bỏ

1. **Thời điểm** (mục 9.2): tách được hai giả thuyết "lấy sớm" và "nguồn cũ". Với ca 30/11, giả thuyết "lấy sớm" bị bác.
2. **Chữ ký phiên** (đã có ở Q05-A): toàn rổ trùng phiên trước và volume 0 thì `SUSPECT`.
3. **Khả thi theo luật sàn** (mới): mọi O/H/L/C của phiên t phải nằm trong [sàn, trần] tính từ giá tham chiếu, với biên ±7% ở HOSE và quy tắc làm tròn theo bước giá. Áp vào cặp 30/11→01/12 trên 35 mã:
   - **SSB:** giá ghi 30/11 = 15100, phiên 01/12 có L=15100, H=16250. Giá tham chiếu thật phải nằm trong **[15187; 16237]**, nên giá ghi là bất khả thi.
   - **BVH:** giá ghi 54700, phiên 01/12 có L=57600, H=59000. Giá tham chiếu phải nằm trong **[55140; 61935]**, cũng bất khả thi. BVH chỉ tăng +6,22% close-to-close nên **cờ legacy ±7,3% bỏ sót**; phép kiểm này bắt được nhờ dùng giá cao nhất.
   - Với giả định biên ±15%, không mã nào bất khả thi. Kết luận vì vậy phụ thuộc vào giả định sàn HOSE và biên ±7%, cần xác minh bằng nguồn sàn.
   - Năng lực của phép kiểm có giới hạn rõ: chỉ 2/35 mã bị chứng minh, 33 mã còn lại biến động nhỏ hơn biên độ.
4. **Lưới bước giá** (mới, rẻ, cho PIT): giá khớp trên HOSE phải nằm trên lưới bước giá (10, 50 hoặc 100 đồng). Quét kho raw cho thấy:
   - các tháng backfill đến 2026-09 có tỷ lệ giá lệch lưới tới 100% (ví dụ LPB 2020-11: 64/64, giá `5475.6494…` dạng float32);
   - từ 2026-10 (ghi nối hằng ngày): **0** giá lệch lưới (0/440, 0/1480, 0/140).
   - Đây là dấu hiệu mạnh rằng phần backfill là giá đã điều chỉnh hồi tố khi tải (`auto_adjust=False` của Yahoo vẫn điều chỉnh theo split). Repo đã biết split nằm sẵn trong giá nguồn (`DA_NAM_TRONG_GIA_NGUON`), nên đây **không** là lỗi điều chỉnh kép.
   - Hệ quả cho làn mới: quyết định dựa trên **mức giá** (ví dụ giá ≤ trần mua, giá trị/cổ phiếu so với giá) chỉ được dùng dòng thuộc chế độ "khớp quan sát" (commit nối hằng ngày, có khoảng kẹp, nằm trên lưới). Dòng backfill chỉ dùng cho lợi suất nhất quán.
   - Nằm trên lưới là điều kiện cần, không đủ.
5. **Tổng kiểm độc lập** (giả thuyết, chưa thử): tái dựng lợi suất VN30 từ véc-tơ giá đóng với tỷ trọng ngày trước, rồi so với lợi suất chỉ số công bố. Phép này phát hiện cả phiên cũ lẫn ảnh giữa phiên trong một phép, nhưng cần nguồn có quyền dùng cùng dữ liệu tỷ trọng và free-float.

### 9.5 K2 — ranh giới tháng

Nạp nhiều tệp từ **một** tree commit (mục 9.3), khóa theo (venue, ticker, session). Phiên trước lấy từ lịch có nguồn; thiếu tệp hoặc thiếu dòng phiên trước thì `UNKNOWN`, không coi là "0 trùng". Ca hồi quy: cặp 30/11 (tệp 2026-11) → 01/12 (tệp 2026-12) với SSB/BVH như trên.

### 9.6 K5 — quy lỗi chéo phiên

- **Đại số trạng thái đầu mút:** trạng thái của một lợi suất là trạng thái xấu nhất của hai đầu mút, theo từng mục đích sử dụng.
- **Kiểm biên độ** phải dùng giá tham chiếu chính thức (đã điều chỉnh theo sự kiện quyền) và O/H/L/C, không chỉ close-to-close.
- Khi bất khả thi, trả về `INCONSISTENT_PAIR` kèm **khoảng khả thi** của giá tham chiếu. Nếu một đầu mút có chữ ký cũ thì quy lỗi cho đầu mút đó.
- Với SSB: cờ legacy gắn lỗi cho ngày 01/12 (+7,62%), nhưng bằng chứng chỉ về đầu mút 30/11. Lý do: 15100 nằm ngoài khoảng khả thi, có chữ ký trùng 27/11 với volume 0, và #151 đã có xác nhận phiên 30/11 có giao dịch.
- Điều kiện bác bỏ:
  - có sự kiện quyền ngày 01/12 làm tăng giá tham chiếu (hiếm; cổ tức hay chia tách đều làm giảm, khiến mâu thuẫn mạnh hơn);
  - SSB/BVH không áp biên ±7% hôm đó;
  - giá cao nhất giữa phiên của Yahoo sai.
- Phép kiểm này không khôi phục giá, chỉ khoanh vùng lỗi.

### 9.7 So với kiến trúc hiện tại và kế hoạch kiểm chứng

So với chuỗi vintage Q05-A, đề xuất có ba ưu điểm:

- **Đơn giản hơn:** dùng lại Git và nhân chứng máy chủ, không thêm phụ thuộc cho phần kiểm hồi cứu.
- **Mạnh hơn:** không cần tin `recorded_at`, `received_at` hay `observed_at` tự khai.
- **Phát hiện được nhiều hơn:** bắt được ca BVH mà cờ legacy bỏ sót; tách được giả thuyết thời điểm khỏi giả thuyết nội dung.

Các phép thử có thể bác đề xuất, cần chạy trước khi thi công:

- (1) Ràng buộc vòng chạy↔push trên toàn lịch sử. Mọi ca không ràng buộc được phải bị đánh dấu, không được bỏ qua.
- (2) Chèn một dòng có `observed_at` ghi lùi vào commit sau. Snapshot(D) phải loại dòng đó.
- (3) Có sự kiện `force_push` trong activity thì đánh dấu lịch sử đã viết lại.
- (4) Suy cơ sở múi giờ cho mọi dòng ops. Dòng nào nằm ngoài khoảng kẹp dưới cả hai cách hiểu thì báo động nguồn gốc dữ liệu.
- (5) Phép kiểm biên độ cho mọi cặp phiên trong lịch sử ghi nối. Đối chiếu số mâu thuẫn với cờ legacy, và lấy mẫu vài ca đối chiếu với nguồn sàn có quyền dùng.

Không chạy trial hay benchmark. Không tuyên bố hiệu quả đầu tư.

## Phụ lục A — ràng buộc vòng chạy↔push theo cửa sổ thời gian, không dựa vào thông điệp commit

Phép kiểm đọc-only `harness/bracket_audit2.py` xét 100 push của `github-actions[bot]` trên main, từ 26/09 đến 01/12/2026. Ứng viên là mọi vòng chạy có cửa sổ job chứa thời điểm push. Vòng được nhận khi duy nhất một ứng viên thỏa một trong hai điều kiện: `run.head_sha == push.before`, hoặc `push.before` là commit mà cùng vòng đó đã đẩy trước (vòng chạy đẩy nhiều commit).

| Kết quả | Số push | Ghi chú |
|---|---|---|
| Ràng buộc duy nhất | 74 | Vòng học hằng ngày 36, vòng học hằng tuần 25, Ledger intake 10, Resolution intake 2, **Tests 1** |
| Mơ hồ, 2 hoặc 3 ứng viên cùng thỏa | 25 | Đều là intake Ledger/Resolution chạy song song với "Kiem toan so sau khi ghi", cùng `head_sha` |
| Không ứng viên nào thỏa | 1 | Cần điều tra |

Đánh giá trung thực:

- **Cận trên** (thời điểm push) không cần ràng buộc vòng chạy, nên phủ đủ 100/100 push.
- **Cận dưới** cần ràng buộc. Ở các ca mơ hồ, lấy `min(started_at)` của các ứng viên vẫn cho một cận dưới hợp lệ, chỉ là lỏng hơn.
- Có **1 ràng buộc sai, đã định danh**: push `f2fe9bca` lúc 2026-11-27T19:06:13Z bị gắn vào vòng `Tests`, vốn không push. Đây chính là ca lệch `head_sha` ở mục 9.2. Vòng chạy thật là 46054181199, bắt đầu job lúc 19:05:24Z; vòng `Tests` bắt đầu lúc 19:05:49Z. Ràng buộc sai vì vậy cho **cận dưới trễ hơn thực tế 25 giây, tức sai theo chiều nguy hiểm**: nó có thể xác nhận nhầm rằng dữ liệu được lấy sau một mốc mà thực ra chưa chắc. Luật "duy nhất một ứng viên" chưa đủ. Cần thêm ba điều kiện: (a) chỉ xét các workflow có quyền `contents: write`; (b) dùng luật tổ tiên của mục 9.2; (c) đối chiếu SHA đã đẩy in trong log của job, khi log còn được lưu.
- Với dữ liệu giá, ràng buộc chính xác bằng cả số vòng chạy trong thông điệp commit lẫn ba điều kiện của mục 9.2 đạt 17/18 push. Ca thứ 18 hợp lệ khi dùng luật tổ tiên (mục 9.2).

Phương pháp vì vậy **khả thi nhưng chưa được kiểm định đủ để thi công**. Phép thử (1) ở mục 9.7 là điều kiện tiên quyết.

## Phụ lục C — bản chấm ngắn để Owner chuyển hoặc dán vào PR

Dòng đầu cố ý **không** phải `GỘP ĐƯỢC`, nên cổng L-09 tiếp tục đỏ, đúng với kết luận.

```text
SỬA TRƯỚC — commit 6effe36 (PR #155, Q05-B1/K4) — Claude (Anthropic), 01/12/2026

Mã sản phẩm đúng: 6933 đầu vào đối kháng, 0 vi phạm bất biến (case thật/lẫn nhãn luôn NEEDS_REVIEW; daily_executable_quantity=0, execution_available/market_tradable/live_order_authorized/real_case_authorized=false trên mọi phiếu), 0 ngoại lệ thoát; vi sai main→PR: 2252/2252 quyết định giống hệt, 0 ca nới lỏng, 428 ca chặn thêm đều vi phạm namespace. Cây gộp main 5628e75 + PR: 1113 passed, 873 subtests, scripts/B1/validate/ledger_audit OK.

Lỗi chặn (chỉ ở test, sửa ~25 dòng, không đổi mã):
B1. Assert cũ về execution_available/daily_executable_quantity thành hằng đúng; đột biến "trần ngày bỏ qua cờ không giao dịch được" bị test main diệt nhưng sống trên PR → phiếu EXIT/PASS, simulated_market_tradable=False, simulated_daily_eligible_quantity=1000.
B2. Guard namespace entity mới (facts.py:88) không có test cô lập; xóa nó vẫn 54 passed → fact entity="FPT" trích trong thesis cho BUY/PASS.
Bản sửa test đề xuất đã kiểm: xanh trên HEAD, diệt cả hai đột biến.

Không chặn: hợp đồng đầu ra đổi nghĩa 3 trường mà schema_version vẫn 2; action/risk_gate/proposed_quantity vẫn "hành động được" với consumer ngây thơ (511 phiếu tổng hợp); rửa nhãn toàn phần và SHA tệp raw thật/URL sàn trong synthetic: vẫn được nhận — đề xuất sổ đăng ký fixture để "tổng hợp" thành thuộc tính kiểm được.
L-09 đỏ do thủ tục (reviewed_by trống; sau đó cần bình luận chủ kho dòng đầu "GỘP ĐƯỢC — commit <sha>").
Chi tiết, tái lập, nghiên cứu K1/K2/K3/K5: reviews/pr155/BAN_CHAM_PR155_CLAUDE_20261201.md trên nhánh claude/quirky-galileo-ul3vyf.
```

## Phụ lục B — tái lập

Mọi script nằm trong `reviews/pr155/harness/`. Chạy bằng Python 3.12 với `requirements.txt` của kho:

```bash
python -I gen_cases.py <worktree_PR> cases.json 3000
```

```bash
python -I run_cases.py <worktree_main> cases.json out_main.json
```

```bash
python -I run_cases.py <worktree_PR> cases.json out_pr.json
```

```bash
python -I analyze.py cases.json out_main.json out_pr.json
```

```bash
python -I mutate.py <worktree_PR_tạm> <python> cases.json out_pr.json
```

```bash
bash ci_replica.sh <python> <worktree_gộp_thử>
```

`bracket_audit.py` và `bracket_audit2.py` chỉ đọc GitHub API, cần `gh` đã đăng nhập.
