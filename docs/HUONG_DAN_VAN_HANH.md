# Hướng dẫn vận hành

## 1. Phạm vi hiện tại và trạng thái đề xuất

Đọc `BOOT.md` và ADR-0030 trước khi chạy. Làn mới `decision_support` đang ở mức **IMPLEMENTED_NOT_VALIDATED**; sửa đổi quản trị đã ACCEPTED qua PR #147 ngày 30/11/2026 (Gemini chấm đúng HEAD, CI/L-09 đạt, Owner gộp). Được phát triển và kiểm thử theo ủy quyền đã giao, nhưng không tự chứng nhận hiệu quả hoặc reviewer khác nhà cung cấp.

`governance/DECISION_POLICY.yaml` chỉ mở phân tích, áp dụng kinh nghiệm và quyết định giấy. Giao dịch thật, tự chi tiền/API, khuyến nghị công khai và nghiên cứu giá legacy vẫn đóng. Không thêm khóa API trả phí để chạy gói này; không bật quyền ghi Actions hoặc thay ruleset cho nhu cầu của CLI giấy. Các quyền robot sổ hiện có giữ theo giao thức đã gộp.

## 2. Chạy ví dụ giấy

Từ thư mục gốc repo:

```bash
python -m decision_support --demo
```

Đây là dữ liệu tổng hợp, không phải nhận định về mã thật và không phải kết quả đầu tư. CLI trả kết quả ra stdout; không đặt lệnh, không gọi model API, không ghi Ledger.

Mẫu đầu vào: `examples/decision_case.synthetic.json`. Với một trường hợp riêng đã chuẩn bị đúng quyền và nguồn:

```bash
python -m decision_support --case /PRIVATE/case.json
```

Có thể thêm `--evaluated-at` với dấu thời gian có múi giờ để tái hiện kiểm thời hạn. Khi kiểm một quyết định tại thời điểm thật, phải dùng đúng thời điểm đánh giá; không lùi đồng hồ để làm dữ liệu cũ trông còn hạn. Không chuyển đầu ra của mã thật vào thư mục công khai hoặc commit dữ liệu riêng.

### 2.1. Hai đường native đã gộp — bàn giao kiến trúc cơ bản

Bàn giao theo #148/7508709643 và ADR-0038 đã merge #176. Base tham chiếu `a58c2d1ed0d6139fb7bafb3034523c9009d65353`; chạy từ checkout sạch được phép, với phụ thuộc đã có theo `requirements.txt`, ưu tiên Python 3.12 như workflow Tests. Ghi commit, phiên bản Python/phụ thuộc, đầu vào, cutoff, pin và kết quả thực tế; không tự sửa pin nếu replay sai. Các lệnh dưới dùng API/fixture hiện có, không cần candidate ngoài kho.

**Phân tích (Q06→Q08→Q09→Q10, SYNTH_STEEL).**

```bash
python -B -m decision_support.q08q10_slice --demo
```

CLI native in thẻ JSON; `DIAGNOSTIC_ONLY` khi hợp lệ, `BLOCKED` khi thiếu điều kiện. Đọc facts/lineage/as-of, cơ chế cạnh tranh, giả định truyền dẫn, cầu định giá, miền nghiệm ngược và lý do; Q10 NHỚ chỉ gợi ý nghiên cứu. Tái hiện bằng API native, giữ cùng store/assumptions/price/ledger và cutoff:

```python
from decision_support import q08q10_slice as S
store = S.demo_store()
args = dict(assumptions=S.demo_assumptions(), price=S.demo_price(), ledger=S.load_ledger())
card = S.analyze(store, cutoff=S.DEMO_CUTOFF, **args)
replay = S.replay(card, store, **args)
print(card['status'], card['card_sha256'], replay)
```

`REPLAY_MATCH` là tính lại trùng SHA của đúng input/mã; CARD_HASH_MISMATCH, INPUT_PIN_MISMATCH, RUNNING_CODE_DIFFERS hoặc RECOMPUTATION_DIFFERS không được làm tròn hoặc re-pin để ép match. Giữ bản ghi gốc ngoài kho nếu lưu phiên nghiên cứu. Hợp đồng và giới hạn: [Q08Q10_INTEGRATION.md](Q08Q10_INTEGRATION.md), kể cả §12 thu hẹp scope B2. Bằng chứng sử dụng trực tiếp A đã kiểm nhận tại [#148/7504851335](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/issues/148#issuecomment-7504851335), không mở A code slot mới.

**Quyết định giấy và hậu kiểm (Q05→Q07, SYNTH_ISS3).** Dùng native `q05q07_slice.Slice.decide/postmortem`, K5, V3 và public fixtures đã gộp #162. Xem một kết quả native tổng hợp thực thi trực tiếp từ public fixture có sẵn (từ gốc repo, cùng runtime):

```python
import sys
from pathlib import Path
sys.path.insert(0, str(Path('tests').resolve()))
from test_q05q07_slice import World
w = World()
slice_pin = w.slice.slice_log.export_pin()
v3_pin = w.slice.v3_log.export_pin()
review = w.pm(slice_pin=slice_pin, v3_pin=v3_pin)
print(w.rec['status'], w.v3rec['intent'])
print(review['grading_eligible'], review['v3_postmortem']['evidence']['OUTCOME_STATUS'])
print(review['postmortem_sha256'], review['causal_attribution'])
```

Đoạn minh họa tạo bản ghi/luận đề synthetic mới, chụp cả hai pin trước khi `pm` thêm outcome, rồi gọi native postmortem. Đây là pin fixture trong cùng tiến trình, **không** phải lưu giữ độc lập ngoài hệ thống. Chạy trong Python (`python -B`), không sao chép kết quả làm bằng chứng REAL. Không giả định mọi runtime cho cùng hash. Đây là hướng dẫn từ code hiện có, chưa phải receipt thực thi riêng. Kiểm hồi quy public fixture (không phải giao dịch):

```bash
python -B -m unittest discover -s tests -p test_q05q07_slice.py
python -B -m unittest discover -s tests -p test_q05q07_d1d2.py
python -B -m unittest discover -s tests -p test_q0607_v3.py
```

`World` và `P_Duong.test_P1_xuyen_suot_mua_giay_co_dieu_kien_va_hau_kiem_cham_duoc` trong `tests/test_q05q07_slice.py` là fixture minh họa actual native, không phải API nhận mã thật. Khi dùng trực tiếp native, giữ hai bản ghi và các pin, payload K5/khai báo/mapping/luận đề, policy, lịch sử và exit observation; đọc [Q05Q07_INTEGRATION.md](Q05Q07_INTEGRATION.md) §2.4. `grading_eligible` về xác thực không tự chứng minh kết quả kinh tế: với BUY phải có `OUTCOME_STATUS=OBSERVED`, horizon_end <= exit_observed_for <= price_known_at <= review_at và không có nhãn UNDETERMINED để diễn giải kết quả quan sát; thiếu điều kiện thì không suy kết luận học/causal. Giá thoát sớm hoặc replay không tương thích không phải bằng chứng dương. Giữ historical native record/replay nguyên vẹn; khác runtime có thể khác byte, không normalize lịch sử. Q14 native V0 không được gọi (PARKED_FROZEN, 10/12, #7508572939); không có chức năng tự promote/phương pháp mới được nghiệm thu.

**Giới hạn và kiểm hồi quy.** Hai miền issuer/fixture độc lập, không ghép Q09 thành Q07 BUY hoặc tạo B1/B2/B3/B4 giả. Không gọi Q11 scanner, Q12 planner, Q13 settlement hay Q14 consumer chưa đạt. Không có pipeline REAL/PIT đã xác minh, không có actual execution, không tuyên bố đầu tư hoặc edge. Kiểm phần chẩn đoán đã gộp:

```bash
python -B -m unittest discover -s tests -p test_q08q10_slice.py
python -B -m unittest discover -s tests -p test_q08q10_repair.py
```

Đây là các entrypoint từ mã và test đã gộp, không phải lượt test mới được xác nhận khi viết hướng dẫn. Kết quả phải lấy từ lần chạy thực, không cộng mẫu số với holdout hay tự gọi CI xanh. Q03/Q04 và legacy tiếp tục theo giao thức riêng. Handoff này không phải RELEASE paper có quyền/REAL, Q15 run hay economic validation; tất cả safety locks giữ nguyên.

## 3. Đọc kết quả và giới hạn

Đọc trạng thái/mức kiểm chứng, ngày dữ liệu và hạn dùng trước hành động có điều kiện. Kiểm nguồn, chủ thể, chỉ tiêu, kỳ, đơn vị và phạm vi báo cáo. Giá trị tính từ giả định không phải giá chắc chắn. Nếu cổng rủi ro chặn, điều kiện chưa đủ hoặc dữ liệu lỗi thì giải quyết lý do đó, không dùng kịch bản đẹp để bỏ qua cổng.

Mã kiểm cấu trúc đầu vào và tính toán; người khai dữ kiện vẫn có thể khai sai nội dung nguồn. Mô-đun truyền dẫn và kinh nghiệm là công cụ nghiên cứu có điều kiện, chưa có kho dữ liệu theo thời điểm được kiểm định, bộ sách đã kiểm toàn văn hay benchmark tiến chứng minh khả năng đầu tư. Chạy demo hoặc unit test không tạo thành tích.

## 4. Kiểm thử và báo lỗi

Ví dụ kiểm thử cho phần quyết định mới:

```bash
python -m unittest tests.test_decision_support
python tools/validate.py
```

Chạy thêm các test liên quan đúng phạm vi PR theo CI; báo rõ commit, lệnh đã chạy và phần chưa chạy. `validate.py` vẫn kiểm các hợp đồng legacy và có thể cảnh báo scorecard cũ. Nó không xác nhận nội dung mọi hồ sơ riêng hay hiệu quả đầu tư của làn mới.

Không chạy `engine.run_cycle` chế độ research để thử làn mới. Hướng dẫn cũ bật `ANTHROPIC_API_KEY` và chạy workflow với `trials = 16` đã bị thay bởi mục 1–4 này. Nghiên cứu legacy phải giữ `trials_per_cycle = 0`; tham số tay 1 hay 16 không phải quyền vượt khóa. Robot ops giữ kho giá theo scope đã có, không tạo quyền đưa dự báo engine vào Ledger.

## 5. Giữ nguyên hồ sơ và phép đo cũ

Hồ sơ theo `tools/hoso/` vẫn phải qua `docs/QUY_TRINH_HO_SO_MA.md`, giữ Mục 8 cũ và niêm phong. Phiếu ý kiến bên ngoài/soát sự cố tiếp tục theo ADR-0028/0029; chúng không tự trở thành quyết định của làn mới.

Mục 6–10 dưới đây giữ hướng dẫn thao tác Ledger/review theo giao thức đã gộp. Chỉ mở câu hỏi trong phạm vi hiện được ADR-0024 cho phép, với các ghế, lịch và cách chấm đã khóa; không dùng hướng dẫn thao tác chung để mở một benchmark đầu tư khác. Benchmark mới phải có giao thức riêng khóa trước theo ADR-0030/L-05/L-06. L-09 vẫn cần review thật khác nhà cung cấp đúng SHA; review nội bộ cùng hãng không thay cổng.

## 6. Ghi một cặp dự báo A/B (giao thức Ledger hiện có)
1. Ghế A (Claude trong Project) soạn câu hỏi có/không, nguồn phân định, ngày phân định, xác suất.
2. Ghế B: mở một chat Claude **mới**, không Project, không tệp, tắt tìm web; dán nguyên khối prompt trong `governance/CONTROL_B_PROMPT.md` rồi dán câu hỏi; chép ba dòng trả lời.
0. **Trước** khi mở Issue dự báo, ghim lịch công bố: Tab **Issues** → **New issue** → mẫu **Calendar**. Điền `calendar_id` mới (ví dụ `CAL-NSO-CPI-2026-12`), tên miền nguồn (`nso.gov.vn`), `info_lock_at` = ngày lịch chính thức nói số liệu ra, đường dẫn trang lịch, câu trích nguyên văn, và `recorder` = **Owner** hoặc một nhà cung cấp khác người viết dự báo. Chờ robot bình luận ✅ (kèm dòng `ledger-attest: calendars …`) **rồi mới** mở Issue dự báo — dự báo mở trước dấu nhận của lịch sẽ không bao giờ được tính là năng lực. Không sửa, không xóa bình luận ✅ đó. Lịch sai ngày thì ghim mã mới, không sửa mã cũ.
3. Tab **Issues** → **New issue** → mẫu **Forecast**. Mở hai Issue **trong cùng một ngày**: một cho ghế A, một cho ghế B, **cùng một câu chữ** ở ô question, cùng nguồn, cùng luật, cùng ngày phân định.
   - `p`, `base_rate`: chỉ ghi con số (0.35 hoặc 0,35 đều được); không ghi %, không ghi chữ.
   - `resolve_at`: đúng dạng `2026-12-10`. Đây là ngày phân định, không phải ngày số liệu ra.
   - `info_lock_at`: ngày đầu tiên thông tin **có thể** được công bố, dạng `2026-12-06`, sau hôm nay và không sau `resolve_at`. Phải **trùng đúng** ngày của lịch ở `calendar_id`. Hai ghế cùng một ngày. Không sửa được sau khi ghi. Bỏ trống thì robot từ chối.
   - `calendar_id`: **bắt buộc** — mã lịch đã ghim ở bước 0. Thiếu, sai mã, lịch khác tên miền với `resolution_source`, lịch do cùng nhà cung cấp với ghế viết ghi, hoặc lịch ghim sau Issue này: robot từ chối.
   - `resolution_source`: phải có **tên miền** của nguồn, ví dụ `nso.gov.vn` hoặc `https://www.sbv.gov.vn`. Lúc phân định máy chỉ nhận đường dẫn thuộc tên miền ghi ở đây.
   - `model_cutoff`: dạng `2026-06`.
   - `author_seat`: bắt đầu bằng tên mô hình ("Claude Project TTC", "Claude trần").
   - `prompt_hash`: ghế B dán mã `sha256` ở **dòng cuối** của `governance/control_b_prompts.jsonl` (mã của prompt chuẩn đang có hiệu lực); ghế A để trống.
4. Trong 1–2 phút robot `github-actions` bình luận ✅ (đã ghi, kèm mã `F-<số Issue>` và dòng **dấu nhận** `ledger-attest: …`) hoặc ❌ kèm lý do. Bị ❌ thì mở Issue mới đã sửa; không sửa Issue cũ (sửa không có tác dụng).
   - **Không sửa, không xóa bình luận ✅ của robot.** Dòng dấu nhận là bằng chứng dự báo đã có từ lúc Issue mở; mất nó thì kiểm toán sổ báo đỏ.
   - Nếu việc "Ledger intake" đỏ mà dự báo đã vào sổ nhưng chưa có bình luận ✅: vào tab **Actions**, mở lần chạy đó, bấm **Re-run all jobs** trong vòng 6 giờ kể từ lúc mở Issue (và trước ngày `resolve_at`). Robot sẽ đăng bổ sung dấu nhận, không ghi trùng.
   - Quá 6 giờ mà dự báo đã nằm trong sổ nhưng chưa có dấu nhận: vẫn bấm **Re-run all jobs** để robot đăng dấu nhận muộn. Việc "Kiem toan so" sẽ còn đỏ ở dòng đó; tới ngày `resolve_at` thì **hủy câu hỏi đó** — mở Issue mẫu **Resolution**, chọn `VOID`, ghi lý do ở `void_reason` (ví dụ "F-123 không có dấu nhận đúng hạn do sự cố ngày …") — kiểm toán xanh lại. VOID không ghi được trước `resolve_at`. Vì vậy **khi thấy "Ledger intake" đỏ, bấm chạy lại ngay trong ngày**.
   - Mở Issue dự báo **ít nhất 30 phút trước nửa đêm** của ngày liền trước `info_lock_at` và của ngày liền trước `resolve_at`; sát hơn thì robot từ chối.
5. Mỗi ghế chỉ một dự báo cho một câu hỏi. Ghi nhầm thì không xóa được: sổ chỉ ghi thêm. Câu hỏi viết sai thì tới `resolve_at` chọn `VOID` trong Issue **Resolution** (cả hai ghế của câu hỏi cùng bị hủy). VOID không làm đẹp được kết quả: phép kiểm định A–B dùng đúng 194 cặp bất đồng đầu tiên theo số Issue hoàn tất cặp; một cặp bị VOID vẫn giữ chỗ của nó và bị tính theo hướng bất lợi cho kết luận đang xét; một cặp bị bỏ mặc không phân định thì phép kiểm định chưa ra kết luận.
6. Phép thử này đo cả bộ TTC so với Claude trần, không đo riêng Thư viện. Khi báo cáo, tách câu trả lời của ghế B khỏi phần biểu mẫu do người khác điền. Không sửa dòng đã ghi. F-38, F-40, F-42 đã ghi trong sổ rằng phần hoàn thiện biểu mẫu là theo lệnh G0 của Owner, không phải lời nguyên văn của ghế B.

## 7. Phân định khi tới hạn
1. Tới ngày `resolve_at` (giờ Việt Nam), **Owner hoặc một ghế AI khác nhà cung cấp với ghế viết** (ví dụ ChatGPT) mở nguồn đã ghi trong dự báo, tìm con số hoặc sự kiện.
2. **Issues** → **New issue** → mẫu **Resolution**: mã dự báo (`F-101`), YES/NO/VOID, đường dẫn nguồn, đoạn trích nguyên văn, `resolver` = người đã đọc nguồn ("Owner" hoặc "ChatGPT (OpenAI)"; không được là Claude).
   - Đường dẫn nguồn: dán **đường dẫn đầy đủ bắt đầu bằng `https://`** tới đúng trang đã đọc (`http://` bị từ chối). Mọi đường dẫn ghi trong ô này phải thuộc tên miền đã ghi trong dự báo (tên miền con như `data.nso.gov.vn` được nhận); không dán kèm đường dẫn của trang khác.
   - Robot bình luận ✅ kèm dấu nhận như ở mục 6; cũng không sửa, không xóa bình luận đó.
   - Việc "Resolution intake" đỏ mà kết quả đã vào sổ nhưng chưa có bình luận ✅: bấm **Re-run all jobs** (lúc nào cũng được; phân định không có hạn 6 giờ).
3. Một Issue phân định một câu hỏi; ghế A và ghế B của câu hỏi nhận cùng kết quả. Đã phân định thì không sửa được. Nguồn đã hứa không công bố → chọn VOID và ghi lý do.
   - **Chỉ mở Issue phân định khi mọi dự báo của câu hỏi đã có bình luận ✅.** Robot nhận dự báo và robot phân định chạy riêng. Nếu một dự báo của câu hỏi được mở sau (hoặc cùng lúc với) Issue phân định, robot phân định trả ❌ và không ghi gì: mở Issue Resolution mới. Nếu Issue phân định đã được ghi trước khi robot kịp ghi một dự báo mở trước đó, dự báo ấy bị ❌ (câu hỏi đã có kết quả). Cả hai trường hợp sổ đều không hỏng và không phải sửa gì.
4. Điểm số cập nhật ở vòng học kế tiếp: `reports/scorecard.json` mục `issue_forecasts`, và cuối tệp `reports/cycle_<ngày>.md`.
   - Sổ đổi sau vòng học (dự báo hay phân định mới) thì `reports/scorecard.json` là **STALE**: `python tools/validate.py` in CẢNH BÁO kèm số dòng/sha256 lệch. Bản STALE không dùng để nói về năng lực; chờ vòng học kế tiếp. Điểm năng lực chỉ nằm ở `issue_forecasts.scores` và chỉ có khi xuất xứ do GitHub xác nhận; `raw_audit` không phải điểm năng lực.

## 8. Chấm và gộp một PR (L-09, L-10)
1. PR phải có hai dòng trong mô tả: `authored_by: <ghế viết>` và `reviewed_by:` (để trống lúc mở).
2. Đưa PR cho một ghế **khác nhà cung cấp** với ghế viết để chấm, ghi rõ commit cần chấm (7 ký tự đầu SHA). Yêu cầu ghế chấm viết **dòng đầu tiên** của câu trả lời là đúng `GỘP ĐƯỢC — commit <7 ký tự>` hoặc `SỬA TRƯỚC — commit <7 ký tự>`, không thêm chữ nào khác trên dòng đó. Máy chỉ nhận dòng đầu đúng dạng này: "GỘP ĐƯỢC nếu sửa…" không được tính.
3. Kết luận GỘP ĐƯỢC: (a) dán nguyên bản chấm thành một **bình luận** của PR; (b) rồi sửa mô tả PR, điền `reviewed_by: <ghế chấm>`. Việc "L-09 nguoi cham" chuyển xanh.
4. Có commit mới sau khi chấm → việc đó đỏ lại → chấm lại bản mới.
5. Owner bấm **Merge pull request**. Không ghế AI nào bấm thay.

## 9. Bảo vệ nhánh main (L-10) — trạng thái đã đo 18/11/2026
Ruleset `Protect main history` (id 27474018) đã active trên nhánh mặc định. Bypass rỗng. Chỉ có hai rule: cấm xóa nhánh và cấm force-push. API branch protection cổ điển của `main` trả 404. Hai rule này không cản vòng học và robot ghi dự báo.

GitHub **chưa** bắt check phải xanh trước khi merge. L-09 đỏ không tự chặn nút Merge. PR #43 không phải một vụ vi phạm L-09: trước lúc gộp, lượt L-09 sau đã success trên cả `pull_request` và `pull_request_target`.

Không bật required status checks trong hướng dẫn này. `ledger_intake.yml` và `resolution_intake.yml` đều `contents: write` và `git push origin HEAD:main` thẳng vào `main`, không qua PR. `daily_cycle.yml` cũng đẩy `main`. Chưa chứng minh robot vẫn đẩy được nếu bật rule đó. Việc này chờ quyết định hoặc thiết kế riêng. Không yêu cầu Owner bật ngay. Không bật “Require a pull request before merging”.

“Sau sáu tháng” ở G4 và Media là mốc xem xét, không phải hạn phải có 194 bất đồng. Không tự sửa `governance/SAFETY_STATE.yaml`.

## 10. Khi CI đỏ
- "Test bat buoc (chan merge)" đỏ: không gộp; đọc dòng `LỖI:` trong log và giao ghế viết sửa.
- "L-09 nguoi cham" đỏ: thiếu người chấm hoặc thiếu bình luận bản chấm đúng commit — xem mục 8.
- Vòng học đỏ ở bước "Kiem lai sau khi chay": kết quả vòng đó trái luật nên không được ghi; chụp log gửi kiến trúc sư.
- Vòng legacy đỏ với dòng `LỖI L-06`: không tự chạy lại nghiên cứu. Giữ log, kiểm đường gọi có vi phạm khóa nghiên cứu hay không và sửa lỗi qua PR. Lần thử đã đăng ký vẫn được giữ trong sổ; không xóa để làm đẹp kết quả.
- "Kiem toan so sau khi ghi" đỏ: đây là việc kiểm tự chạy sau mỗi lần robot ghi sổ, sau vòng học và mỗi sáng. Nó đã tự chờ và đọc lại dấu nhận khoảng 2,5 phút trước khi báo đỏ, nên đỏ là có việc phải làm: đọc dòng `LỖI:` trong log và xem các mục dưới đây.
- Bình luận ❌ ghi "Lỗi hệ thống: ghi … sẽ làm sổ không qua kiểm lại luật … nên KHÔNG ghi": robot tự phát hiện luật ghi và luật kiểm lệch nhau và đã dừng trước khi ghi. Sổ không bị đụng tới. Chụp bình luận gửi kiến trúc sư; sau khi sửa mã, mở Issue mới.
- Log có `L-06: Pull Request thêm … kết quả` hoặc `kết quả … đã bị sửa`: có người đưa kết quả thử vào kho không qua vòng học, hoặc sửa kết quả cũ. Không gộp PR đó.
- Log có `L-05: … không có bình luận dấu nhận` hoặc `… quá 6 giờ`: một dòng trong sổ không có dấu nhận hợp lệ của robot. Dòng phân định: chạy lại job "Resolution intake" của Issue đó. Dòng dự báo: làm theo mục 6 bước 4 (chạy lại job; quá 6 giờ thì chạy lại job, và tới `resolve_at` hủy câu hỏi bằng VOID). Không tự sửa sổ. Nếu dòng đó không do robot ghi (không ai mở Issue ấy cho dự báo ấy): chụp log gửi kiến trúc sư.
- Log có `L-05: dòng … trong sổ không qua luật nhận`, `không có issue_number` hoặc `không có resolution_issue`: một dòng trong sổ không đến từ Issue hoặc trái luật nhận (ghi không qua robot). Không gộp PR chứa dòng đó; chụp log gửi kiến trúc sư.
- Log có `L-06: tiêu đề research/trials.csv…` hoặc `…không ở dạng chuẩn`: tệp kết quả thử bị sửa tay hoặc ghi lại bằng công cụ khác. Không gộp PR đó.
- Log có `ledger.engine_forecasts`: ai đó đổi công tắc đường ghi dự báo của engine trong `config.yaml`. Giá trị duy nhất được nhận là `closed` (ADR-0003 quyết định 11).
- Log có `control_b_prompts.jsonl`: khối prompt trong `governance/CONTROL_B_PROMPT.md` bị đổi mà chưa thêm dòng phiên bản, hoặc tệp phiên bản bị sửa. Đổi prompt của ghế B phải qua ADR và **thêm một dòng** vào cuối `governance/control_b_prompts.jsonl` (không sửa, không xóa dòng cũ), với `valid_from` là một ngày SAU ngày gộp PR đó (ADR-0003 quyết định 12). Trong lúc hai tệp chưa khớp, robot không nhận dự báo ghế B.
