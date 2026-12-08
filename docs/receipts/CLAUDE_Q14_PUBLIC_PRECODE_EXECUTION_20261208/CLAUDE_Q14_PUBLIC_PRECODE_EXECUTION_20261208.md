# CLAUDE — Q14 public precode execution — 08/12/2026

**ORIGINAL49_VALIDATE_EXECUTED_ONCE_EXIT0 / 49_OF_49_FIXTURE_REACHABILITY_SEMANTICALLY_IDENTICAL_TO_AUTHOR / MEASURED_LINUX_RUNTIME_BYTE_COMPATIBLE_FOR_THIS_FIXTURE / NO_FIRST_FAILURE / NATIVE25_PRE_UPDATE_ARTIFACT_RETAINED_NO_SCORE_REPLACEMENT / NO_CANDIDATE / NO_BUILD / NO_L09.**

KHÁM PHÁ — ĐỘT PHÁ — KIỂM CHỨNG — SỬA SAI — TIẾN HÓA — THỰC THI.

## 0. Căn cứ, ghế, phơi nhiễm, thứ tự thời gian

- Lệnh gốc: [#148/7506713692](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/issues/148#issuecomment-7506713692) §2 (giao Claude cả native25 chưa chạy và validate49). Lệnh cập nhật: [#148/7506861008](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/issues/148#issuecomment-7506861008) §3 (Gemini native25 đã được nhận; Claude không chạy lại native25, chỉ hoàn tất validate49; giữ C1/C2, F01). Kế thừa #7506502531, #7504731895, #7494862103, ADR0037/0038, BOOT/LAWS L01–L10.
- Main thực tế đọc qua GitHub API: `6940a64b6e00b2eab96c5011314fecf800636e79` / tree `1d5b788088c1aba7936651a91b54142da59c6a6c`. Không sửa main/PR/source/CI/LAWS/SAFETY/Ledger/legacy. Bàn giao này nằm trên nhánh phát triển của phiên, không mở PR.
- Ghế: Claude Code (Anthropic), container đám mây Linux, Python thật. Không phải writer GPT2 (OpenAI) của gói B gốc hay khóa 49 ca. Một ghế Claude trước đó đã làm review thiết kế #176 (L09 design-only); phiên này không mang bộ nhớ của ghế đó. Không ghi candidate, không có quyền L09 ở đây. Không truy cập niêm phong riêng Q12/Q13, không dùng tệp candidate cũ.
- Phơi nhiễm trước khi chạy: đã đọc các bình luận công khai #7506713692, #7506502531, #7504731895, #7494862103 (có tóm tắt expected, C1/C2, R12/R13/R34, P02/Q02). Bình luận #7506861008 (kết quả Gemini, F01) đến **sau khi cả hai lần chạy đã xong**.
- Thứ tự thực tế (UTC): native25 bắt đầu 05:17:55 → validate49 bắt đầu 05:19:47 → kiểm toàn vẹn sau chạy 05:20:15 → nhận cập nhật #7506861008. Sau cập nhật không có lần thực thi nào thêm; chỉ đọc lại các tệp kết quả đã có.

## 1. Khóa đầu vào — đo độc lập, chỉ đọc

| Hiện vật | Byte | SHA256 thực đo |
|---|---:|---|
| Outer `GPT2_Q14_NATIVE_REVIEW_MINIMAL_BUILD_LOCK_20261208.zip` (tệp Owner đính kèm) | 342609 | `0c7a751e7b5a78efa290ffc2942f4b89116dfb4c18b67399097313d49c5416f4` |
| Nested `GPT2_Q14_NATIVE_REVIEW_PUBLIC_PRECODE_20261208.zip` | 244237 | `9e51124ccf13ee86d116f4c92a0e25477dbd146f6f0950a3dc10e80fc5c1965e` |
| CONTRACT.md | 14347 | `4cb5e51115399ff0c63d55241f20f250c9322695b15d0e1b56fddd4a6512c65b` |
| EXPECTED.json | 34918 | `8c7d828774718e3912cb71be2f7151c8f24ff78c725a487d0dea8568799acd2c` |
| CASE_INPUTS.json | 319449 | `36b155e18a58be6745f959e7326ecf18268279a1a13821211f7a0491663940fc` |
| REPORT.md | 11190 | `25eb6027475546186ff0fa181a3afd3f0b8c2cc6e2c8be09014360e962e35063` |
| LOCK.json | 1629 | `efabe70eb3407c4e77efb6f27ac1f9f09cf8c078275310e26a87e49a30211f7a` |
| MANIFEST.json / SHA256SUMS | 3831 / 2185 | `803963d5…3197` / `830499ea…a6a6` |
| run_precode.py / native_witness.py / materialize_cases.py | 3323 / 19935 / 13590 | `c3d0f732…a3ad` / `ae32ae00…6e7b` / `06e11f98…b717` |
| Original author `evidence/native_validate.stdout` | 40494 | `b10223fbf40fa9d8ec89525305e03987c2feeff15bbfe5bfaad18aacce90d2ae` |
| Inner `public/INPUTS.json` / `public/LOCK.json` | 196410 / 664 | `68b43419…ef1f` / `2632f27e…92ee` |
| Inner author `evidence/score.stdout` | 296116 | `63794d6bdb2c40f7784396ffdbd470adb47bee574d288e49318fe30f4168ac02` |

Kiểm tra (script riêng của Claude, không chạy mã trong gói — `claude_tools/zipcheck.py`, `claude_tools/verify_packets.py`; kết quả `evidence/pre_run_static_verification.json`, `evidence/pre_run_actual_source_pins_check.txt`):
- Outer: 24 mục duy nhất, CRC đúng, không đường dẫn tuyệt đối, `..` hay symlink. Nested: 46 mục, CRC đúng, an toàn.
- MANIFEST 22/22 (outer) và 44/44 (inner) khớp đường dẫn/byte/SHA256, không tệp ngoài danh mục; SHA256SUMS 23/23 và 45/45.
- Outer LOCK 15/15 (9 tệp + 6 protected), `candidate_exists=false`. Inner LOCK 5/5 + orchestrator `run_package.py` khớp, `PRE_SCORE_PUBLIC_FREEZE`.
- Inner SOURCE_PINS 28/28 (byte + Git blob), tập tệp khớp chính xác; cả 28 blob trùng đối tượng Git thật ở base `bf63c6b…` (tree `2f5ad972…`) và ở main `6940a64b…`.
- ACTUAL_SOURCE_PINS 34/34 (byte + blob + SHA256) khớp tệp trong gói và trùng blob tại main hiện tại; 6 protected sibling khớp main. `decision_support/__main__.py` chỉ là metadata, không có trong gói, không thực thi.
- Ba đường dẫn prospective (`decision_support/q14_native_review.py`, `tests/test_q14_native_review.py`, `docs/Q14_NATIVE_REVIEW_CONTRACT.md`) chưa có trên main.
- Không chạy `verify_packet.py` hay `materialize_cases.py` của gói, để giữ đúng một lần thực thi được phép (thay bằng script kiểm độc lập ở trên).

## 2. Runtime thực đo

- `/usr/bin/python3.12` = CPython **3.12.3** (bản Ubuntu, GCC 13.3.0), SHA256 tệp thực thi `e50d468e8b0adfb05733f5b87b3cff34829c4a8c1aea50c865aa8bdfe4bb150f`; Linux x86_64 kernel 6.18.44, Ubuntu 24.04.5 LTS, glibc 2.39.
- PyYAML **6.0.1** (system dist-packages); bản ghim 6.0.3 trong requirements **không** được cài và không cài thêm. Gói pip `tzdata` NOT_INSTALLED; `zoneinfo` dùng IANA tzdata hệ thống 2026e (`Asia/Ho_Chi_Minh` là +07 cố định trong kỳ fixture).
- Môi trường con: `PYTHONHASHSEED=0`, `PYTHONDONTWRITEBYTECODE=1`, `PYTHONNOUSERSITE=1`, `PYTHONIOENCODING=utf-8`, bỏ `PYTHONPATH`; container có sẵn `PYTHONUNBUFFERED`. `-s` không chặn `sitecustomize` hệ thống (móc apport) và các tệp `.pth` (`distutils-precedence`, `tarfile_data_filter_default`, `uno`); đây là mức môi trường, không thuộc gói.
- Đây **không** phải Windows CPython 3.12.10 / PyYAML 6.0.3 / tzdata 2026.6 của tác giả; không tuyên bố tương đương môi trường. Không có ghế Windows của tác giả trong phiên này; không quét máy, không cài đặt, không vượt bảo mật. Khả năng tương thích ở mục 4 là thực nghiệm theo byte, không phải tương đương runtime.

## 3. Original49 validate — kết quả chính

**Lệnh** (một lần, scratch mới riêng; runner không sửa):
1. Giải nén outer ZIP đính kèm vào thư mục trống mới; `diff -r` với bản tham chiếu chỉ đọc: giống hệt.
2. Theo REPORT §6: chỉ dời (không xóa) 3 tệp bản sao `evidence/native_validate.{stdout,stderr,process.json}` ra ngoài thư mục gói; hash của chúng giữ nguyên như bản gốc (`b10223fb…`, rỗng, `89997cc1…`). Bản gốc bất biến vẫn ở ZIP đính kèm và bản giải nén chỉ đọc.
3. `cd packet && /usr/bin/python3.12 -B -s -P run_precode.py validate`, ghi bởi `claude_tools/run_once.py` (khóa chạy-một-lần bằng tệp `.started` tạo độc quyền).

**Exit và tác động**
- Tiến trình cha `run_precode.py`: exit **0**, stderr 0 byte, stdout 1297 B `5ab50548…c8a`, 7.2 s.
- Tiến trình con `native_witness.py <disposable_original_fixture> validate`: exit **0**, stderr 0 B, stdout **40461 B `4cb0033ba1636367e578b87f5d69b949860c1f47428a983a2ef217d244125e92`**; `unchanged=true` (16 tệp khóa + LOCK trước = sau), `original_archive_unchanged=true`, `audit_denied=[]`.
- Snapshot toàn gói của Claude (21 tệp): chỉ thay đổi là 3 tệp evidence mới tạo bằng exclusive-create. Thư mục tạm `Q14_PUBLIC_NATIVE_ONLY_*` đã tự dọn. Sau chạy: outer LOCK 15/15, inner LOCK 5/5, source 28/28, ZIP đính kèm vẫn 342609 B / `0c7a751e…16f4`, bản tham chiếu chỉ đọc không đổi (`evidence/post_run_integrity.txt`).
- **Assertion thất bại đầu tiên: không có.** Không chạy native25 bên trong validate (`original_25_rerun=false`; `run_native_review.py` chỉ được nạp qua `runpy` với `run_name` khác `__main__`, nên `run()` không chạy).

**So ngữ nghĩa với bản tác giả** (`evidence/validate49/validate49_semantic_compare.json`)
- 49/49 kết quả, đúng thứ tự ID của EXPECTED (P01–P03, R01–R34, Q01–Q03, L01–L09), cả 49 `fixture_reachable=true`; `expected` trong log bằng đúng EXPECTED khóa.
- **49/49 bản ghi kết quả (id, expected, witness) giống hệt byte-chuẩn hóa** với bản tác giả. Mọi khóa ngoài `actual_runtime` giống hệt: `native_d2_review` (postmortem `74b80a93…c646`, grading true, replay VERIFIED), `native_conflict_review` (`300e9986…5daa`), `native_issues`, `same_value`, `late_numeric`, `old_early_review_ref` `1ec7127a…8356`, `typed_record_byte_reproductions=2`, `direct_native_review_count=2`, `independent_custody=false`, `candidate_executed=false`. SHA256 phần không-runtime: `c77833e0…6d85` ở cả hai.
- Khác biệt chỉ ở `actual_runtime`: chuỗi phiên bản Python và SHA256 tệp thực thi. Hash probe `-800839672349654011` trùng tác giả; 28 dòng source trùng.

**Phân bố expected đã khóa (không phải đầu ra candidate):** 35 NOT_ELIGIBLE, 12 SYNTHETIC_CONTROL (P01–P03, L01–L09), 2 UNKNOWN (R31 REPLAY_UNAVAILABLE, Q02 EVIDENCE_UNKNOWN); cả 49 `learning_eligible=false`, proposal NO_CHANGE, `promoted=false`, `probability_adjustment=NONE`, `decision_effect=NONE`. Chỉ P01/P02 có control PROPOSAL_ONLY; P03 NO_PROPOSAL_REQUEST; L01–L09 PROPOSAL_INVALID.

**Quan sát gắn C1/C2 và các điểm Grok** (`evidence/validate49/c1_c2_p02_q02_extract.json`; không lặp lại phản biện tĩnh)
- R12/R13: receipt có đúng một pin null (slice hoặc v3), pin còn lại count 2; expected khóa NOT_ELIGIBLE/PIN_MISSING, native EXACT_DIRECT_NATIVE + EXACT_NATIVE_ISSUES. Witness validate chỉ khẳng định pin null; nhất quán với C1. Ngữ nghĩa C1 (truyền `None` cho native, giữ pin còn lại) chỉ được thực thi ở chế độ candidate, chưa có ở đây.
- R34: `native_state=MISSING_HYPOTHESIS_SUPPORT`, cả hai pin có mặt; native requalification thực trả 9 issue gồm `SUPPORTING_FACT_NOT_FOUND:ffffffffffffffff` cùng 8 issue khác; witness xác nhận id giả thuyết có kiểu khác id trong bản ghi. Expected khóa NOT_ELIGIBLE/RECORD_BINDING_MISMATCH, giữ toàn bộ native review/issues: nhất quán với C2.
- P02: review_at `2027-05-01T00:00:00Z`, requalification_at `2026-04-15T04:00:00Z` (khác cutoff). Lineage thực: D1 tham chiếu `86d848cd…` → head `a985c4f3…`, `same_value=true`, `available_at_decision=true`, `recorded_at_decision=false`; native requalification có `SUPPORTING_FACT_NOT_CURRENT_AT_DECISION`. Validate **không** gọi direct native review cho P02; nhánh đó chỉ chạy ở chế độ candidate.
- Late numeric (D2): `a985c4f3…` → `304fcb50…`, `same_value=false`, có sẵn tại lúc quyết định nhưng ghi nhận muộn (2026-05-01).
- Q02: review xung đột native thực: grading_eligible **true**, replay VERIFIED, nhãn `DATA_AMBIGUOUS_AT_REVIEW`, `PNL_NOT_ATTRIBUTABLE`, `UNDETERMINED`; lineage AMBIGUOUS. Expected khóa UNKNOWN/EVIDENCE_UNKNOWN: giữ cờ lịch sử native, chặn học.

**Phạm vi validate chứng minh và không chứng minh:** chế độ này kiểm khả năng đạt tới của fixture, các witness đột biến tĩnh, 2 review native trực tiếp, 2 lần tái tạo byte bản ghi có kiểu và nhân chứng lineage. Expected được **echo**, không được tính bởi consumer. Không chứng minh 49 đầu ra admission, giai đoạn thất bại đầu tiên dự định của từng ca, PASS của candidate, quyền lưu giữ độc lập hay L09.

## 4. F01 — tương thích runtime với byte lịch sử

Native_witness đòi byte chính xác ngay từ đầu: L44 (wire INPUTS tái sinh = INPUTS Windows 196410 B), L46 (canon slice), L53/L56/L61 (bytes V3 có kiểu tái tạo = bytes lưu giữ), L58/L63 (pin prefix), L64/L70 (fact log), L218 (`S.canon` review D2 = review gốc). Exit 0 nghĩa là **mọi assertion byte-chính xác đều đạt** trên runtime này, trong mọi lần gọi `make_world` (base, P01, P02, Q02 và 6 ca trạng thái đối tượng).

Đối chiếu giá trị float mà #7506861008 nêu (`evidence/f01_value_check.txt`, chỉ grep tệp sẵn có): output native25 của Claude chứa giá trị Windows `6957.766979460806` (9 lần) và EV `1685998346741.9666` (3 lần), giống output của tác giả; **không** chứa giá trị Linux lệch 1-ULP mà Gemini báo (`…8055`, `…9663`).

Kết luận có giới hạn: runtime Linux CPython 3.12.3 / glibc 2.39 này **tương thích byte thực nghiệm** với input và bản ghi gốc của fixture này; Linux CPython 3.11.2 của Gemini thì không. Vậy tính tương thích phụ thuộc runtime và không đoán được từ hệ điều hành hay số phiên bản. Không cô lập nguyên nhân (libm, phiên bản Python, bản build hay phụ thuộc khác); không suy rộng sang input khác; chưa kiểm GitHub `ubuntu-latest` + `actions/setup-python` 3.12 (bản build khác).

**Xác nhận vị trí kiểm F01 tối thiểu** (không triển khai, không dựng lại fixture):
1. Original49 (validate hiện tại và chế độ candidate sau này) vẫn là kiểm tái lập lịch sử chính xác, tách riêng. Nó phải chạy trên runtime đã đo là tương thích; ghế loại này đã đạt bằng chứng cho fixture này. Các assertion byte sẵn có ở đầu `make_world` đã là bộ phân biệt: nếu chế độ candidate fail tại L44/L46/L53/L56/L58/L61/L63/L64/L70 trước khi gọi `review_native`, phân loại RUNTIME_INCOMPATIBLE/BLOCKED, không phải lỗi ngữ nghĩa của candidate. Không cần công cụ mới, không nới dung sai, không repin.
2. `tests/test_q14_native_review.py` tương lai trên CI Linux dùng bản ghi tổng hợp mới sinh tại runtime đang chạy, chụp pin/source/method/hypothesis trước kết cục tổng hợp; kiểm cùng vị từ hợp đồng C1/C2 và các đối chứng âm; không dùng hash float cố định theo máy; không thay thế original49 và không tuyên bố tái phát lịch sử chéo hệ điều hành. Bằng chứng ở đây ủng hộ cách tách này.

## 5. Native25 — hiện vật chạy trước cập nhật (giữ nguyên, không thay điểm)

Theo #7506861008 §3: native25 đã thực thi **một lần** lúc 05:17:55Z, trước khi cập nhật đến. Không chạy lại. Đây không thay thế biên nhận Gemini đã được nhận (24 PASS / 1 FAIL, A01); chỉ báo cáo nguyên trạng.
- Lệnh: scratch mới, giải nén nested ZIP; `diff -r` giống bản tham chiếu; `/usr/bin/python3.12 -B -s -P run_native_review.py score` (lệnh REPORT §5, stdout/stderr ghi ngoài gói vì `run_package.py` dùng exclusive-create lên evidence cũ). Exit **0**, stderr 0 B, stdout 295907 B `f687e8f05937c0982da402e6e784dde34ccd15830f46433f18a64663370bd27f`, 46/46 tệp trước = sau.
- Trên runtime này: 25/25 vị từ đạt, kể cả A01; **toàn bộ nội dung ngoài khối `runtime` giống hệt** score.stdout của tác giả (25 `actual`, `native`, `proposal`, `no_change`, `limitations`; SHA256 không-runtime `471fc8c1…3fc8` ở cả hai). Hash probe `-3595383313262336342` trùng. 24/24 module dự án cùng hash; 187 so với 190 tệp đã nạp (khác `tzdata`, `_socket`, …).
- Tự tính lại không import mã native (`claude_tools/independent_recompute.py`): 4/4 lock bản ghi (slice/v3 D1/D2) từ bytes lưu giữ, 4/4 chain prefix count1/count2, D2 mở rộng D1, slice→v3 binding 2/2.
- A21 (từ `paper.py` L234–246, `postmortem.py` L58–90): với log cục bộ và `retained_pin=None`, `retained_status` chỉ kiểm thành viên cục bộ → VERIFIED, replay VERIFIED → `grading_eligible=true`. Nhãn `NOT_ELIGIBLE_MISSING_INDEPENDENT_PIN` là hằng phân loại phía test (`ext_complete=False`), không phải phán quyết native được tính. A24: carrier đề xuất viết tay trong runner; các ref (D2 lock, review `74b80a93…`, method, rollback) khớp đối tượng native thật; PROPOSAL_ONLY, `promoted=false`, NONE/NONE; NO_CHANGE là hằng đối chứng âm. Không phải phương pháp học được.

## 6. Giới hạn và điều không tuyên bố

Một ghế, một nhà cung cấp, một lần thực thi cho mỗi chế độ; không CI. Runtime khác tác giả (Linux 3.12.3, PyYAML 6.0.1, tzdata hệ thống). Closure runtime một phần (danh sách module đã nạp, không phải toàn bộ môi trường). Không chạy chế độ candidate, không có candidate, không review_native, không tạo đề kín hay fixture mới, không sửa expected/contract/runner/archive. Fixture là SYNTHETIC_CONTROL: không có lưu giữ độc lập thật, không đủ điều kiện học, không L09, không tuyên bố kinh tế. Lợi suất giấy dương 0.189895479487849490462503266 trên D1/D2 đi cùng dự báo bị bác bỏ, không phải xác nhận luận điểm.

## 7. Chứng cứ thô (giữ nguyên, thư mục này)

| Tệp | Byte | SHA256 |
|---|---:|---|
| evidence/validate49/native_validate.stdout | 40461 | `4cb0033ba1636367e578b87f5d69b949860c1f47428a983a2ef217d244125e92` |
| evidence/validate49/native_validate.stderr | 0 | `e3b0c442…b855` |
| evidence/validate49/native_validate.process.json | 3905 | `9eddfd1db9adfb6b589d9a6259a00202bfd7705f0e2d87d4874218d4841b5cc6` |
| evidence/validate49/validate49_run_precode.{stdout,stderr,exit,process.json,started} | 1297/0/2/6141/33 | `5ab50548…c8a` / `e3b0c442…` / `9a271f2a…` / `8b72a296…5a64` / `f4ab7f31…974d` |
| evidence/validate49/validate49_semantic_compare.json | 2661 | `c47d45dc…4c60` |
| evidence/validate49/c1_c2_p02_q02_extract.json | 5622 | xem SHA256SUMS |
| evidence/native25/native25_score.stdout | 295907 | `f687e8f05937c0982da402e6e784dde34ccd15830f46433f18a64663370bd27f` |
| evidence/native25/native25_score.{stderr,exit,process.json,started} | 0/2/11225/33 | `e3b0c442…` / `9a271f2a…` / `a0d48aa0…a0a5` / `5fbadaac…cffa` |
| evidence/native25/native25_semantic_compare.json / native25_independent_recompute.json | 7950 / 4218 | `d6570c5d…b223` / `44fa08f9…8b63` |
| evidence/pre_run_static_verification.json / pre_run_actual_source_pins_check.txt / post_run_integrity.txt / f01_value_check.txt | | xem SHA256SUMS |
| claude_tools/*.py (zipcheck, verify_packets, run_once, compare_native25, independent_recompute) | | xem SHA256SUMS |

`SHA256SUMS` trong thư mục này phủ mọi tệp trừ chính nó. Không đưa vào kho ZIP của Owner hay các tệp gốc của GPT2; chúng được định danh bằng pin ở mục 1.

## 8. Disposition

Original49 validate trên khóa outer chính xác: **thực thi một lần, exit 0/0, 49/49 reachability, giống hệt bản tác giả về ngữ nghĩa, không có assertion thất bại, runtime đo được tương thích byte cho fixture này.** Native25 không chạy lại; hiện vật trước cập nhật được giữ để điều phối viên xem xét, không thay điểm. Sẵn sàng để điều phối viên phân xử khả thi runtime trước một BUILD hữu hạn riêng; tài liệu này không cấp quyền BUILD. STOP.

economic_edge=NOT_VALIDATED, B1_NARROW_PREACTIVATION_STOP, real_case_authorized=false, decision_authorized=false, execution_available=false, actual_executable_quantity=0, causal_attribution=NOT_IDENTIFIED, REAL_CASE_PIT_ADAPTER_NOT_READY, live_order_authorized=false. Owner merge only. Không tuyên bố ghế khác đã nhận/thực thi.
