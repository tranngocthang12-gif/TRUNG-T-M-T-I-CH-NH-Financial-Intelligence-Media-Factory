# ADR-0033: Phục hồi lát cắt tích hợp B1 hẹp trên nền đã nghiệm thu

- Ngày: 2026-12-05.
- Trạng thái: PROPOSED. Chỉ có hiệu lực khi L-09 đúng HEAD, CI bắt buộc và Owner merge.
- Người đề xuất: ChatGPT (OpenAI), Tổng kiến trúc sư trưởng.
- Người chấm: PENDING.
- Owner duyệt: PENDING cho ADR; chỉ đạo ưu tiên kết nối các năng lực đã có, phân công các AI trừ Grok ngày 05/12/2026.
- Base: `4d67676a23ba0b3debc0f2286e513058b8d76765`, tree `6ad516ec27d502c1c384f6fa7478b422f1b450ce`.
- Mức triển khai của phạm vi mới: DESIGN ONLY / NOT_IMPLEMENTED / NOT_VALIDATED.

## 1. Quyết định và lý do

Kế thừa ADR-0030, ADR-0031 và ADR-0032 R1 (đã merge #166, `fdf2a06fb15b00e54eaca10aa9c93343ba6adcfe`). Metadata PROPOSED cũ của ADR-0032 không phủ định lần merge đó. Bổ sung vào thứ tự slot tại §4 ADR-0032 đúng một phạm vi phục hồi nhỏ, thay cho việc tiếp tục sửa ứng viên full B1 đã hết ngân sách. Không sửa verdict, HEAD, expected, holdout hoặc hồ sơ thất bại của #167/#165/Q12/Q13/Q14. Không thay B-01/B-02/B-03 hoặc điều kiện mốc tích hợp toàn chu trình.

Căn cứ: #162 và #163 đã merge trong scope synthetic/diagnostic; #148/7422173069,7430365040 ghi lỗi/chặn và giới hạn của full B1; #148/7433674984,7434645552 chốt Q13/Q14 PARKED; #148/7434303423,7434349339 chọn tái sử dụng primitive/main và core phù hợp, sửa nhỏ ở ranh giới; #148/7434703045 chấp nhận công cụ Q16 v1.1.0 trong scope hỗ trợ và đề xuất subset B1. Không có phép đo chứng minh chi phí tích hợp thấp hơn hay economic edge. Mục đích là nối producer/consumer thực thay vì tạo lại các bộ tính.

## 2. Phạm vi thay thế có giới hạn

Một slot phát triển/tích hợp synthetic thuộc B1, không phải Q-ID mới: Q05/K5 → Q06 → Q08/Q09 → Q07. Một issuer phi tài chính được đăng ký trước, một bộ frame/state và các kịch bản bắt buộc có căn cứ tổng hợp khai báo trước; chỉ miền giao nhau của các producer #162/#163 và semantics Q07. Hạn chế bắt buộc: không nợ, không quyền đòi ưu tiên/debt-like claim, không pha loãng (basic shares = diluted shares); chỉ dùng proxy V3 nếu chứng minh các điều kiện về FCFF chuẩn hóa, cầu giá trị doanh nghiệp/vốn chủ sở hữu, cash và shares tương thích trên cùng frame, không chỉ dựa vào nhãn no-debt. Không hedge một kỳ hoặc feature tạo chênh nghĩa cầu tài chính, không multi-issuer/scan/portfolio allocation, không dùng Q10 advisory làm căn cứ cấp quyền. Giới hạn là predicate có kiểm tra, không loại ca theo outcome. Nếu thiếu bằng chứng về solvency/risk mà điều kiện hành động yêu cầu thì không tăng phơi nhiễm; không tự điền 0 hoặc waiver.

Đầu ra tối thiểu của slot là một quyết định có điều kiện synthetic và bản ghi/replay liên kết đầy đủ trên đầu vào hợp lệ; không có paper fill/settlement, Q11/Q12/Q13/Q14 hoặc Q15 run/Q16 release. Kiểm thêm checkpoint sau cutoff cho append/backfill mà không ghi đè kỳ trước. Không tuyên bố đạt mốc end-to-end nhiều kỳ tại §4 ADR-0032. Q11 coverage vẫn bắt buộc cho mọi lựa chọn/phân bổ giữa nhiều issuer; toàn bộ phạm vi bị hoãn vẫn chưa nghiệm thu.

Tái dùng `decision_support/q05q07_slice.py`, `q08q10_slice.py`, `valuation_constrained.py`, macro bridge, evaluator, typed facts và NL08 hiện hành trong đúng hợp đồng. Được lấy có chọn lọc hàm thuần từ ứng viên #167 đã pin nếu có byte thật, dependency closure và kiểm lại đúng miền; không cherry-pick nguyên PR, không nhập outer replay/authority chưa đạt như producer accepted. Không làm lại bộ định giá, engine hoặc registry; một adapter nhỏ trong làn hiện có, version seam mới khi cần. Không sửa hash/schema V3 lịch sử; nếu phải thay primitive đã ghim hoặc không tách được miền, dừng để phân xử thay vì mở rộng slot.

## 3. Hợp đồng và tiêu chí đạt/dừng

B-01: actual K5 đúng issuer/purpose/cutoff, actual Q06 kiểm nghĩa và confuser, cùng fact/market/portfolio frame và assumptions/pins. Tính lại forward, reverse eligibility và reconciliation theo tất cả kịch bản bắt buộc đăng ký trước; đối chiếu ý nghĩa kinh tế, đơn vị và giá trị với Q07, không tự khai range/gate/qualified. DCF không phải giá tương lai hay prior. UNKNOWN, ngoài miền, reverse/reconciliation không đạt hoặc risk veto chặn tăng phơi nhiễm; đường giảm rủi ro chỉ có intent/qualification theo cổng đúng purpose khi khả thi, không tạo giao dịch. Không tune witness để ép BUY.

B-02: typed recursive wire/reader/writer đồng nhất, domain bounds theo consumer và đơn vị, UTF-8/duplicate/cycle/depth, finite, thời điểm và hex pin theo schema; lỗi có mã đúng scope. Full parent-child binding (issuer, frame, input/trace, authority, cutoff, policy, dependency, limits). Policy pin từ cấu hình hiệu lực đã validate, không tin caller digest. Actual replay tái lập K5 và claim theo input/record lưu giữ (đường refusal khi đủ evidence), không dựng GATE_OK, không tin hash tự khai. Thiếu evidence/pin thì INCONCLUSIVE, mismatch/error đúng contract. Giữ nguyên quyền thực và canonical records cũ.

B-03: as-of từ FactStore, lineage và checkpoint ngoài tại từng cutoff, append/backfill sau lock không thay record trước kể cả timestamp khai lùi. Phân biệt status, intent và qualification; WAIT/NO_ACTION hợp lệ không là lỗi nhưng không coi luôn WAIT/BLOCKED là đạt.

Trước code khóa hợp đồng cụ thể, fixture tổng hợp, phạm vi đầu vào, public expected và comparator độc lập từ công thức/contract, không import candidate làm oracle. Một public đường dương có điều kiện tăng phơi nhiễm đủ các gate và đường không tăng do bất định/risk; negative/refusal đối với market/semantic/valuation/replay/wire/lineage/authority; kiểm cả giảm rủi ro nếu producer purpose thực có sẵn, nếu không chỉ refusal đúng nghĩa. Không đổi domain/expected sau kết quả để cứu điểm. Nếu không tìm được witness dương hợp lệ từ giả định được đăng ký trước, STOP hoặc chỉ báo diagnostic, không nhận scope tích hợp.

Sau public golden wire conformance trên shape thực và trước khi reviewer xem mã ứng viên, giữ phép kiểm mới khác hãng ngoài kho, fixture/expected/runner pin, positive/negative đúng miền, không trao expected kín cho writer. Kiểm thực chạy trên đúng source/runtime và retained checkpoint, log/exit/manifest, regression #162/#163/V3, rollback, CI và L-09 đúng HEAD; Owner merge. Không dùng điểm test làm bằng chứng đầu tư.

## 4. Thi công và điều kiện hoàn tác

Chỉ sau ADR này có hiệu lực, main/contract/source pin được xác minh và lệnh kích hoạt slot tại #148 có hiệu lực: một writer, một candidate, tối đa một lượt sửa lỗi chặn được điều phối cấp, không tự mở tiếp hoặc sửa #167. Chuẩn bị public fixture/oracle ngoài kho và đọc source/closure hiện có không phải mở slot triển khai trước merge. Tách người viết adapter khỏi người giữ đề. Công cụ Q16 v1.1.0 chỉ hỗ trợ intake/reproducibility theo scope đã kiểm; khi không hỗ trợ dùng kiểm thủ công tương đương, không là cổng nghiệp vụ. Không tự certify ancestry/official authority từ local ref.

Nếu không tương thích frame/units/economic semantics, không bảo toàn gate/replay hoặc không đạt kiểm độc lập trong ngân sách: dừng/thu hẹp diagnostic với verdict, hoàn tác riêng thay đổi mới trên baseline accepted đã pin, giữ mọi record/log/failure; không reset main, không mở lại holdout cũ hoặc gọi vòng sửa bằng tên mới. Nếu phạm vi mới chỉ lặp việc full B1 dưới tên khác hoặc cần thay core lớn, bác đề xuất. Đạt phạm vi nhỏ mới xem xét slot B2/B3 rồi B4 theo ADR-0032; không tự mở chúng.

Ảnh hưởng: ARCHITECTURE.md B.5 và chỉ mục ADR; không thay ADR lịch sử, luật, policy, SAFETY, ruleset, Ledger, legacy, media, dữ liệu, trạng thái năng lực hoặc engine. PR ADR chỉ tài liệu; CI và phản biện riêng, không phải nghiệm thu mã. Q03/Q04 hạn cũ; Q05 REAL BLOCKED; Q15 NOT_RUN/Q16 NO_RELEASE. Giữ `economic_edge=NOT_VALIDATED`, `real_case_authorized=false`, `decision_authorized=false`, `execution_available=false`, `actual_executable_quantity=0`, `causal_attribution=NOT_IDENTIFIED`, `REAL_CASE_PIT_ADAPTER_NOT_READY`. Không tiền/broker/API trả phí, dữ liệu riêng hoặc khuyến nghị công chúng. Owner merge only.
