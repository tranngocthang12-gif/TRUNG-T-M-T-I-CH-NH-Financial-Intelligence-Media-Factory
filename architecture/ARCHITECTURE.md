# TRUNG TÂM TÀI CHÍNH — ARCHITECTURE (bản hợp nhất duy nhất)

## A. Trạng thái và thứ tự áp dụng

**Sửa đổi 30/11/2026 theo ADR-0030:** Owner đã ủy quyền xây năng lực hỗ trợ quyết định đầu tư và soạn sửa luật liên quan. Phần sửa này **ACCEPTED**, có hiệu lực quản trị trên `main` theo [PR #147](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/pull/147), Gemini (Google) GỘP ĐƯỢC đúng `5f7597acbba12c269ee2376b303ebe1772cbadb7`, [CI 46453369633](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/actions/runs/46453369633), [L-09 46458327205](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/actions/runs/46458327205), Owner gộp 23:08 VN 30/11/2026, main `6e1e46eccb180e296d9c85c6d19ddade00b790ef`. Chưa có reviewer khác nhà cung cấp cho commit mới thì phải ghi PENDING, không nhận là đã chấm. Phần đã triển khai của làn mới có mức **IMPLEMENTED_NOT_VALIDATED**.

Tệp này là bản kiến trúc hợp nhất duy nhất. Phần B mô tả làn mới và ranh giới triển khai; phần C giữ lịch sử v3.0 và phạm vi ADR-0019–0029. Phạm vi thay thế ghi ở ADR-0030 §3 đã có hiệu lực và có ưu tiên **chỉ đối với làn `decision_support`**. Phần lịch sử không tự mở lại engine, vốn, Media hay quyền API. Hồ sơ đã niêm phong và giao thức/sổ đo lường đã khóa tiếp tục theo quy tắc cũ.

Mục tiêu là kiểm chứng liệu hệ thống giúp quyết định tốt hơn một AI độc lập có ngân sách và dữ kiện tương xứng. Chưa có kết quả chứng minh ưu thế đầu tư, chưa có quyền gọi hệ thống là vượt mọi con người, không có tuyên bố lợi nhuận bảo đảm hoặc tính mới toàn cầu. Phản biện đa tác tử là công cụ tìm lỗi; số tác tử và khác biệt thương hiệu không đo được kỹ năng đầu tư.

## B. Làn hỗ trợ quyết định theo ADR-0030

### B.1. Thành phần và mức hoàn thành

| Thành phần | Vị trí | Có thể kiểm trong lần triển khai này | Chưa được suy ra |
|---|---|---|---|
| Chính sách paper | `governance/DECISION_POLICY.yaml`, `decision_support/policy.py` | Quyền phân tích/áp dụng sách/quyết định giấy; các quyền giao dịch thật, chi tiền, công khai khuyến nghị, nghiên cứu legacy đóng | Không thay `SAFETY_STATE.yaml`, ruleset hay sự chấp thuận của người chấm |
| Dữ kiện có kiểu | `decision_support/facts.py` | Ràng buộc chủ thể, chỉ tiêu, kỳ, đơn vị, tiền tệ, phạm vi, nguồn và thời điểm trong đầu vào | Chưa có kho dữ liệu thị trường theo thời điểm được kiểm định; nhãn nguồn do người khai không tự xác minh ý nghĩa trong tài liệu gốc |
| Giá trị/kỳ vọng hàm ý | `decision_support/valuation.py` | DCF FCFF, tăng trưởng hàm ý và độ nhạy dưới bộ giả định cho trước | Chưa biết mô hình phù hợp mọi ngành; giá hàm ý không có một lời giải kinh tế duy nhất; không là dự báo giá chắc chắn |
| Truyền dẫn kinh tế | `decision_support/scenarios.py` | Mô phỏng tuyến tính có điều kiện với hệ số, đơn vị, độ trễ và nguồn/giả định khai báo | Không tự nhận dạng nhân quả hay ước lượng hệ số từ dữ liệu; chưa là mô hình vĩ mô thị trường đã kiểm định |
| Áp dụng bài học | `decision_support/experience.py` và sổ kinh nghiệm | Kiểm cấu trúc nguồn, điều kiện áp dụng, ngoại lệ, xung đột và liên hệ dữ kiện | Chưa đọc/xác nhận toàn văn mọi sách; kiểm khai báo không tự xác thực trang sách hay chứng minh hiệu quả |
| Quyết định giấy | `decision_support/decision.py`, `decision_support/__main__.py` | Tính kịch bản từ đầu vào có kiểu, ngưỡng có điều kiện, thời hạn và phủ quyết rủi ro; CLI offline | Chưa có broker, vốn thật, đối chứng tiến hoặc track record đầu tư; các mô-đun riêng không mặc nhiên tạo một hệ thống tự thu thập và quyết định đầu cuối |
| Market/facts/decision synthetic | `market_window.py`, `q0607/`, `q05q07_slice.py` trong `decision_support/` | #161/#162, K5 và Q05→Q07 theo hợp đồng synthetic | P1/P2/P3, nguồn/quyền/PIT thật chưa chứng minh; không phải full Q05–Q10 |
| Cầu macro/định giá/kinh nghiệm | `decision_support/q08q10_slice.py`, `macro_bridge.py`, `valuation_constrained.py` | #163 synthetic thu hẹp, diagnostic only | Chưa nối gate Q07 toàn chuỗi; không xác nhận causal/giá tương lai/hiệu quả |
| Phép đo công bằng | ADR-0030 §6 | Đặc tả nhóm đối chứng, khóa trước và phép bỏ từng thành phần | **Chưa chạy/chưa kiểm chứng**; phép so A/B cũ không bị thay để tạo thành tích mới |

Các dòng có mã mang nhãn IMPLEMENTED_NOT_VALIDATED. Phải dẫn log kiểm thử đúng commit khi báo kỹ thuật đã qua; tên module hay một ví dụ chạy được không chứng minh toàn bộ hợp đồng nguồn và vận hành đã được kiểm. Số tính bằng mã, giả định kinh tế do người/model khai phải xuất rõ và có thể bị bác bỏ.

### B.2. Dữ liệu và đầu ra

Đầu vào là trường hợp có dữ kiện định danh, thời điểm dữ liệu, giả định và giới hạn danh nghĩa. Không nhận vốn thật/vị thế riêng vào kho công khai. Trường hợp thực nằm ngoài repo; ví dụ công khai phải ghi rõ tổng hợp. Dữ liệu trễ, sai kỳ/đơn vị hoặc thiếu nguồn trọng yếu không được ngầm thay bằng kiến thức mô hình rồi phát hành kết luận đủ điều kiện.

Đầu ra là thẻ quyết định nghiên cứu trên giấy: có hành động có điều kiện hoặc lý do không hành động, khoảng giá trị theo giả định, dữ liệu dùng, hạn dùng và kết quả kiểm rủi ro. Mua/bán/chờ không phải ba kết luận phải ép ra cho mọi đầu vào. Cổng rủi ro có thể phủ quyết dù mô hình định giá cho kết quả hấp dẫn. Không xuất lệnh thật, không tự gửi cho người khác, không công khai khuyến nghị cho mã thật.

`python -m decision_support --demo` chạy ví dụ tổng hợp; `python -m decision_support --case /PRIVATE/case.json` đọc trường hợp riêng và trả stdout. Có thể cố định thời điểm kiểm bằng `--evaluated-at` với múi giờ. Mẫu: `examples/decision_case.synthetic.json`. Các lệnh này không ghi Ledger hoặc đặt lệnh. Kết quả demo chỉ có nghĩa kiểm tra phần mềm trên giả định của demo.

### B.3. Tiến bộ cần chứng minh

Bốn hướng được triển khai/thiết kế là: truyền dẫn kinh tế có cơ chế; đối chiếu giả định với kỳ vọng hàm ý từ giá; dùng kinh nghiệm sách theo bối cảnh và phản ví dụ; đối chứng AI cùng dữ kiện/ngân sách. Đây là các hướng cải thiện có thể kiểm, không phải lời tuyên bố mới toàn cầu.

Không huấn luyện lại mô hình nền để học các khái niệm đầu tư đã biết trong gói này. Giá trị bổ sung phải đến từ dữ kiện riêng đã kiểm, công cụ tính, bộ nhớ quyết định đúng thời điểm, kỷ luật từ chối và học từ sai lầm có bằng chứng. Khi tăng số tác tử, phải so với một AI được cấp cùng tổng ngân sách tự kiểm nhiều lượt; nếu không, chưa biết cải thiện đến từ kiến trúc hay chỉ từ thêm tài nguyên.

### B.4. Quyền, kiểm chứng và hoàn tác

L-02 cho phép quyết định nghiên cứu có điều kiện trong làn mới; L-05 tách kiểm thử quá khứ khỏi bằng chứng dự báo tiến; L-07 bỏ đóng băng phát triển theo số ngày; L-09 cho phép review nội bộ nhưng giữ gate khác nhà cung cấp trước merge; L-10 ghi quyền phát triển đã được giao. Toàn bộ sửa đổi, ranh giới ADR cũ, cổng và điều kiện hoàn tác ở ADR-0030.

Không sửa `SAFETY_STATE.yaml`, gate review, ruleset, schema/niêm phong hồ sơ cũ hoặc các sổ đã ghi để làm làn mới chạy. `research.trials_per_cycle = 0`, `ledger.engine_forecasts = closed`; không gọi engine cũ bằng tham số thủ công để vượt khóa. Nếu chính sách không đọc được hoặc không hợp lệ, phải đóng quyền. Lượt thử dương cần chính sách tường minh tại gốc mã và gốc dữ liệu nếu khác; config không cấp quyền. Cổng ADR-0026 cho các hồ sơ cũ giữ nguyên; nó không là lệnh cấm phát triển làn mới.

Nếu lộ đường đặt lệnh/chi tiền/công bố trái chính sách, dừng đường gọi và khóa/hoàn tác triển khai, giữ lịch sử. Nếu benchmark không hơn đối chứng, báo không có ưu thế trong phạm vi đã đo. Không sửa đề, câu trả lời hoặc ngưỡng sau khi thấy kết quả.

### B.5. Hoạch định chiến lược thích nghi — ADR-0031 (ACCEPTED)

**ACCEPTED theo PR #164**, HEAD `8d231d94`, merge `3cfbac8b`, #148/7384117989. Kế thừa ADR-0030; không thay phần A–B.4, luật hay các khóa. Đích của làn mới là một vòng lặp dữ kiện as-of → cơ chế/định giá → khám phá cơ hội → kế hoạch đầu tư có điều kiện → quyết định giấy → tái tối ưu khi có bằng chứng mới → hậu kiểm và tiến hóa có kiểm chứng. Không xây engine ASEI/EMR riêng hoặc thêm Q-ID. Ý tưởng cờ kinh tế đã ghi ở ADR-0005; không mở lại legacy.

| Hợp đồng bổ sung | Q-ID hiện hành | Điều kiện nghiệm thu |
|---|---|---|
| Khám phá cơ hội và đo tranh tiên | Q11 | Universe khóa trước, coverage và bằng chứng as-of, giá phản ánh/chi phí/trễ/rủi ro; không coi phát hiện sớm là lợi thế đã đạt |
| Hoạch định hành động vốn có điều kiện và quyền nghiên cứu | Q12 | Chính sách không nhìn trước, exact oracle miền nhỏ, risk gate, so một/nhiều bước và có/không nghiên cứu, kiểm sai mô hình |
| Tái tối ưu và siêu suy luận | Q12, Q14 | Trigger trọng yếu, giữ/đổi/chờ có lý do; VOI/VOC và ngân sách, không phạt chi phí chìm hai lần; chọn phương pháp/độ sâu bằng bằng chứng, không mặc định MPC/MCTS |
| Khả thi và hậu kiểm | Q13–Q14 | Cash/khớp/chi phí/rủi ro/replay, phiên bản giả thuyết, kết quả, lỗi/UNKNOWN và rollback; không tự thay luật |
| Đối chứng và nghiệm thu | Q15–Q18 | Cùng dữ liệu/quyền/ngân sách/điều kiện rủi ro, AI mạnh, phép loại bỏ, kiểm tiến sau quyền/PIT; chấp nhận không có lợi thế hoặc chưa đủ bằng chứng |

PR #163 đã gộp trong phạm vi synthetic thu hẹp. Q11 draft PARKED, Q12 nguyên mẫu ngoài repo NOT_ACCEPTED_FULL_GATE/REVIEW_CLOSED, full Q05–Q10 PARKED; chưa có nghiệm thu tích hợp toàn hệ thống. Chi tiết phép thử và điều kiện hoàn tác: [ADR-0031](adr/ADR-0031-hoach-dinh-chien-luoc-thich-nghi.md). Q05 REAL vẫn BLOCKED.

**Sửa thứ tự phát triển — [ADR-0032](adr/ADR-0032-tich-hop-synthetic-theo-hop-dong.md), PROPOSED, chỉ áp dụng khi được L-09/CI và Owner merge:** thay câu Q11 synthetic trước Q12/không mở Q13–Q14 sớm của §3 ADR-0031 bằng phân tách BUILD synthetic, INTEGRATE synthetic, RELEASE paper có quyền và ECONOMIC_VALIDATION. Sau hiệu lực và slot #148, Q12/Q13/Q14 được phát triển độc lập trên hợp đồng typed synthetic, không đợi Q11 full accepted hoặc quyền nguồn REAL; tích hợp thực phải đủ producer/consumer, Q11 coverage cho multi-issuer, risk/lineage/replay, kỹ thuật/holdout đúng scope. Không bypass Q05/PIT hoặc bất kỳ cổng release/kinh tế nào.

Hợp đồng ghép nối tối thiểu và ma trận 12 năng lực nằm trong ADR-0032 §2–4; dùng đúng các Q-ID, không thêm engine hay kiến trúc song song. Tích hợp một ngành tổng hợp, một issuer trước rồi universe tối đa bốn, ít nhất hai kỳ quyết định và một sự kiện đổi thông tin. Cần một chu trình thực thi thật từ snapshot tới simulated state transition, replan, hậu kiểm và replay. Không gọi kết quả synthetic là đầu tư thật. Trạng thái phần thay đổi: DESIGN ONLY / NOT_IMPLEMENTED / NOT_VALIDATED.

**Đề xuất phục hồi B1 hẹp — [ADR-0033](adr/ADR-0033-phuc-hoi-b1-lat-cat-hep.md), PROPOSED:** ADR-0032 R1 đã có hiệu lực qua #166 (merge `fdf2a06fb15b00e54eaca10aa9c93343ba6adcfe`); metadata PROPOSED trước đây là lịch sử. Chỉ sau ADR-0033 qua L-09/CI/Owner merge và slot #148 được kích hoạt, nối Q05/K5–Q06–Q08/Q09–Q07 trên miền giao nhau một issuer phi tài chính synthetic no-debt/basic-share có kiểm tương thích nghĩa kinh tế; không hedge một kỳ, không Q10 advisory cấp quyền, không multi-issuer/fill/Q12–Q14. Kế thừa main và core có chứng cứ, B-01–B-03 nguyên vẹn; giữ #165/#167/Q12/Q13/Q14 PARKED, không gọi lát cắt này là E2E toàn hệ thống. Một candidate, tối đa một lượt sửa được cấp, kiểm khác hãng và rollback riêng slot; nếu không đạt thì STOP/diagnostic. DESIGN ONLY / NOT_IMPLEMENTED / NOT_VALIDATED.

**Phân xử kinh tế B1 — [ADR-0034](adr/ADR-0034-b1-hop-dong-kinh-te-nhat-quan.md), PROPOSED:** ADR-0033 đã có hiệu lực qua #168 nhưng fixture cũ STOP trước slot. Đề xuất một đường hai kỳ tường minh Q08–Q09 có cấp vốn tại điểm nối t2→t3, với continuation và vốn nối được đăng ký/kiểm nghĩa trước, tách chứng chỉ bất đẳng thức reverse toàn miền khỏi nghiệm bằng giá, bảo toàn Q07 và B-01–B-03. Không mặc định HELD_LEVEL, không sửa fixture lịch sử, không nới gate hoặc cấp quyền. Chỉ sau L-09/CI/Owner merge mới cho phép một public fixture prospective khóa trước; thiếu witness hợp lệ thì STOP, chỉ kích hoạt slot qua #148 khi đủ điều kiện. DESIGN ONLY / NOT_IMPLEMENTED / NOT_VALIDATED.

**Hoàn thành nền trước tích hợp — [ADR-0035](adr/ADR-0035-kiem-nhan-dau-vao-va-khep-kin-ngu-nghia.md), PROPOSED:** ADR-0034 đã có hiệu lực qua #169; một lượt prospective kết thúc C STOP (#148/7442122977), không retry. Owner chốt hoàn thành kiến trúc hiện hành trước bổ sung năng lực (#148/7442298035). Sau L-09/CI/Owner merge và lệnh #148, chỉ một slot nền Q05/Q06: kiểm nhận cấu trúc native trước khóa (không xem outcome), khép kín ngữ nghĩa theo actual consumer reads, evidence/cutoff/coverage/confusers/lineage/replay; không thay diagnostic lịch sử, U, K5/risk hay quyền. Không fixture B1 thứ hai, không cấp BUY hoặc mở B1/B2/B3/B4 từ PASS cổng nền. Một candidate, tối đa một sửa blocker, kiểm độc lập và rollback riêng; DESIGN ONLY / NOT_IMPLEMENTED / NOT_VALIDATED. Giữ các nghĩa vụ Q03/Q04 và mọi khóa.

**Bảo toàn thông tin biên đầu vào — [ADR-0036](adr/ADR-0036-bien-dau-vao-bao-toan-chung-cu.md), PROPOSED:** ADR-0035 đã có hiệu lực qua #170 nhưng ứng viên #172 STOP, không repair (#148/7444051503). Đề xuất thay đúng biên hợp đồng Q05/Q06 bằng một hiện vật input bất biến giữ byte nguồn/chứng cứ, typed binding/authority prefix, scope/obligations độc lập với hàng hiện hữu; giữ native core/digest, actual reads/constraints và full affected-set. Không thêm engine/năng lực, không hồi sinh verdict/expected/holdout cũ. Chỉ khi L-09/CI/Owner merge và lệnh #148 riêng mới có slot hữu hạn; không mở B1 hoặc quyền thật. DESIGN ONLY / NOT_IMPLEMENTED / NOT_VALIDATED.

**Đề xuất điều phối BUILD song song — [ADR-0037](adr/ADR-0037-thi-cong-song-song-theo-hop-dong.md), PROPOSED:** ba tuyến writer Claude Q05–Q10, GPT1 Q11/Q12 (Q12 trước), GPT2 Q13/Q14 (Q13 trước); một kiến trúc, hợp đồng ghép nối chung, nhánh/touch-set riêng. Chỉ thay thứ tự BUILD synthetic cô lập sau L-09/CI/Owner merge, kiểm nhận pre-code lock và lệnh #148 riêng; không mở lại ứng viên PARKED/STOP hoặc hạ gate, không tự mở Q11/Q14 hay B/C. INTEGRATE vẫn tuần tự theo ADR-0032–0036 và actual producer/consumer; giữ A-R1 exact pins và không merge proposal nếu làm sai pin đang khóa. DESIGN ONLY / NOT_IMPLEMENTED / NOT_VALIDATED.

**Đề xuất hoàn thiện phần khả dụng — [ADR-0038](adr/ADR-0038-hoan-thien-kien-truc-phan-kha-dung.md), PROPOSED:** theo chỉ đạo Owner 08/12/2026, ưu tiên một đường phân tích chẩn đoán Q05–Q10 tái hiện được trên native đã gộp và hậu kiểm/đề xuất tiến hóa Q14 độc lập trên record Q07/NL08 thật. Phần Q14 này không cần Q13 transition nhưng không là lifecycle B4 tích hợp. Chỉ sau L-09/CI/Owner merge, exact pre-code lock và slot riêng mới BUILD; không nối Q09→Q07 cấp quyền, không tạo plan/fill giả, không thay thứ tự INTEGRATE B1–B4, không cứu ứng viên STOP/PARKED hoặc đo kinh tế khi thiếu điều kiện. Giữ rõ phần chưa khả dụng để bổ sung sau, không thêm engine/Q-ID hoặc kiến trúc song song. DESIGN ONLY / NOT_IMPLEMENTED / NOT_VALIDATED.

**Trạng thái hiệu lực và bàn giao 08/12/2026 (Q02):** các đoạn đề xuất ADR-0032–0038 phía trên là lịch sử điều kiện trước merge; cả bảy ADR đã được Owner gộp, bằng chứng tại [chỉ mục ADR](adr/README.md). Không hiểu `PROPOSED` trong đoạn lịch sử là chặn hiệu lực của thiết kế hiện tại; mọi slot, phạm vi và gate thực thi vẫn theo ADR và #148. **Bàn giao kiến trúc cơ bản theo phần khả dụng (08/12/2026):** ADR-0032–0038 đã có hiệu lực qua các PR #166/#168/#169/#170/#173/#174/#176; chỉ chấp thuận thiết kế/phạm vi, không đồng nghĩa tích hợp hay hiệu quả đầu tư. Chỉ đạo Owner và phạm vi bàn giao: [#148/7508709643](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/issues/148#issuecomment-7508709643). Dùng trực tiếp hai lát cắt native đã gộp #162/#163, không ghép miền `SYNTH_ISS3` với `SYNTH_STEEL`, không coi chúng là B1–B4 E2E. Hướng dẫn chạy và lưu chứng cứ: `docs/HUONG_DAN_VAN_HANH.md` mục 2.1. Q14 native V0 giữ nguyên 10 PASS / 2 FAIL / 0 NOT_RUN, PARKED_FROZEN, original gate CLOSED theo #148/7508572939; không mở lại ứng viên hoặc hạ cổng. Các phần chưa đạt giữ trạng thái/chờ điều kiện. Giữ mọi khóa REAL, execution, kinh tế, Ledger và legacy.

| Phần kiến trúc | Có thể sử dụng ở baseline | Phần còn thiếu, không gọi |
|---|---|---|
| Q05–Q07 | #162 native `SYNTH_ISS3`, cổng K5 và quyết định giấy, replay/postmortem trong miền synthetic | REAL/PIT, quyền và semantic closure; B1_NARROW_PREACTIVATION_STOP |
| Q06–Q10 | #163 native `SYNTH_STEEL`, Q06 as-of, truyền dẫn giả định, forward/reverse, Q10 nghiên cứu; A direct handoff #7504851335 | Không ghép sang Q07 cấp BUY, chưa B1; không chứng minh kinh tế |
| Q11–Q14 | Giữ bằng chứng các nguyên mẫu và hồi quy; dùng Q07/NL08 đã gộp đúng scope | Q11 #165 PARKED; Q12 V0 và Q13 R1 PARKED_FROZEN; Q14 native V0 PARKED_FROZEN 10/12; không dùng các candidate như dependency |
| Q15–Q18 | Q15 phương pháp đã chọn, Q16 helper v1.1.0 accepted scoped ngoài repo | PARAMETER_LOCK_BLOCKED/NOT_RUN, NO_RELEASE, Q17–18 chờ điều kiện; economic_edge=NOT_VALIDATED |

Đây là bản bàn giao sử dụng kiến trúc hiện có, không phải kiến trúc thứ hai hoặc tiêu chuẩn nghiệm thu mới. Q03/Q04 giữ nghĩa vụ lịch sử theo thời điểm. Các kết luận bị STOP phải giữ nguyên; nếu sau này có điều kiện thực sự mới, mở đúng phạm vi theo lệnh riêng, không hồi tố.

**Đề xuất bảo trì native M2-C — [ADR-0039](adr/ADR-0039-bao-tri-loi-native-co-chung-cu.md), PROPOSED:** M1 #178 đã hoàn thành; chỉ một phạm vi prospective DATE-Q05/NAD-D1/ID-1 trên lõi native tối thiểu, bảo toàn V3/pin/replay, không cứu candidate STOP/PARKED. L-09/CI/Owner merge và exact precode/runtime/expected/holdout/slot riêng trước BUILD. Không wrapper/engine/Q-ID, không tự mở schema/REAL, B1–B4/Q15 hay sửa M1. DESIGN ONLY / NOT_IMPLEMENTED / NOT_VALIDATED. ADR-0040 #179 đã gộp về thiết kế riêng; đoạn PROPOSED kế tiếp giữ lịch sử điều kiện trước merge.

**Đề xuất chẩn đoán BCTC hồi cứu và đối chiếu hai đầu — [ADR-0040](adr/ADR-0040-chan-doan-hoi-cuu-bctc-va-doi-chieu-hai-dau.md), PROPOSED:** lệnh Owner 08/12/2026, một đợt nghiên cứu hữu hạn ngoài kho, chẩn đoán thành phần cạnh Q15 và nghiên cứu Q06/Q08/Q11; không dùng cổng legacy để gọi chấm LLM là phép thử tay. Chuẩn bị giao thức/công cụ/kiểm kê nguồn trước; chỉ chạy dự báo/chấm sau ADR hiệu lực và khóa riêng đã phản biện, không thay Q15 R0, L-05/L-06, Q17, Ledger, REAL/PIT hoặc trạng thái năng lực. Không giá, hành động, engine/Q-ID mới; chỉ bằng chứng chẩn đoán, NOT_RUN / NOT_VALIDATED. Giữ M1 và các nghĩa vụ đến hạn.

**Trạng thái sau M1 và M2-C (09/12/2026):** #178 đã gộp M1 trong phạm vi nghiệm thu kỹ thuật; #179 (ADR-0040) và #180 (ADR-0039) đã gộp, có hiệu lực về thiết kế, không tự cấp BUILD/activation. M2-C đã kết thúc precode ở WHOLE_SLOT_STOP, cả full và narrow đã đề xuất đều không được thi công; giữ nguyên hiện vật và lỗi chưa sửa ([#148/7540921536](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/issues/148#issuecomment-7540921536)). Các đoạn PROPOSED trên đây là lịch sử trước merge. A FULL12 bị chặn, pilot chưa kích hoạt; B chỉ hoàn thành đối chiếu nguyên mẫu và phản biện khung thiết kế, chưa khóa/chạy B2/B3. Không nâng năng lực, không mở REAL/INTEGRATE/RELEASE.

**Chốt từng phiên bản kiến trúc, mở đường tiến hóa có kiểm soát (chỉ đạo Owner 09/12/2026):** [#148/7541027465](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/issues/148#issuecomment-7541027465). Kế thừa L-05/L-06/L-07/L-09/L-10, ADR-0030/0031/0037/0038; không thêm cổng, luật hoặc kiến trúc song song.

- **Hoàn thành hữu hạn:** chốt phiên bản khả dụng theo hợp đồng và bằng chứng từng phần; dùng trực tiếp phần đã đạt, ghi rõ phần BLOCKED/PARKED/NOT_IMPLEMENTED. Bàn giao baseline #177 không đồng nghĩa toàn bộ Q01–Q18/B1–B4 đã hoàn thành hay được phép sử dụng thật. Không trì hoãn phần đủ điều kiện để xây mọi ý tưởng mới; lỗi trọng yếu hoặc phụ thuộc mới phải được xử lý minh bạch, không che giấu.
- **Mở ở năng lực và tri thức:** bảo toàn bất biến dữ kiện/định danh/nghĩa kinh tế/as-of/cutoff, nguồn và quyền, hợp đồng biên, risk/authority, replay và chứng cứ; không coi mã hiện có bất biến vĩnh viễn. Có thể bổ sung/thay thế phương pháp, mô hình AI, dữ liệu và tri thức bằng phiên bản hợp đồng tương thích hoặc migration được phản biện trước, có đường hoàn tác. Tận dụng module và Q-ID hiện hành; thay đổi phạm vi đi qua ADR theo L-07, không tạo plugin framework, registry, engine hay Q-ID chỉ vì muốn mở.
- **Tiến hóa từ bằng chứng:** ghi ý tưởng vào Q-ID liên quan với vấn đề, cơ chế, điều kiện áp dụng, phản ví dụ/falsifier, phương pháp hiện tại để đối chứng, dự kiến giá trị/chi phí, tiêu chí đạt/dừng và rollback. Phân biệt NHỚ, đối chiếu nguồn, ứng dụng có điều kiện và kết quả ngoài mẫu; không tự nâng tin cậy, xác suất, mapping, policy hay quyền. Giữ cả kết quả âm. Chuẩn bị/thử trong phạm vi được phép, không sửa đề, cutoff hoặc kết quả đã khóa.
- **Chỉ nâng cấp khi đủ điều kiện:** theo slot hữu hạn, expected khóa trước code, producer/consumer thực, kiểm thử hồi quy, replay/rollback, kiểm độc lập và CI/L-09 đúng HEAD, Owner merge; L-05/L-06 vẫn áp dụng cho phép đo thực nghiệm. So với AI độc lập mạnh cùng thông tin/ngân sách khi tuyên bố giá trị bổ sung; nghiệm thu kỹ thuật riêng với kinh tế. Chưa đủ thì giữ proposal/UNKNOWN/BLOCKED, không đổi tên để mở lại slot đã dừng. Phát hiện mới không tự trở thành bản phát hành.

Không đổi quyền Owner, mọi khóa an toàn, giao thức Ledger/legacy, QĐ-B1 hoặc thứ tự INTEGRATE. Không coi mô tả này là quyền BUILD hoặc kết quả đã triển khai.

**Đề xuất bảo trì Q07 direct-only V4 — [ADR-0041](adr/ADR-0041-q07-direct-v4-replay-ben-vung.md), PROPOSED:** opt-in bản ghi synthetic trực tiếp, ingress/replay cấu trúc tách custody độc lập, hậu kiểm bền vững, giữ V3 và pin lịch sử; đúng năm đường tối đa, 21 nghĩa vụ active/3 outer excluded, không sửa DATE/Q08/outer Slice hoặc hồi sinh M2-C/Q12. Chỉ xét Owner merge sau kiểm nhận actual Claude source/caller/custody và CI/L-09; sau hiệu lực vẫn cần exact lock, seal và lệnh BUILD riêng. DESIGN_ONLY / NOT_IMPLEMENTED / NOT_VALIDATED.

**Đồng bộ Q02 — 10/12/2026:** ADR-0039 (#180, `0a2b0dc5`), ADR-0040 (#179, `492b9137`) và ADR-0041 (#184, `3af443f7`) đã được Owner gộp về thiết kế/phạm vi. #183 DATE-Q05 (`0c00b714`) đã gộp đúng phạm vi kỹ thuật synthetic. Q07 V4 `d72ca2a2`: SLOT_CLOSED / PARKED_NOT_ACCEPTED, kết quả public gốc 20/21, N03 FAIL do lỗi công cụ đo; N10/N17 có giới hạn đo, holdout chưa chạy. Không sửa runner hoặc mở lại slot; V3 main còn nguyên. Q06 SR1 chỉ chuẩn bị public precode trên V3, reader adoption chưa được cấp. Q12 typed handoff STOP_EVIDENCE_INSUFFICIENT, Q13 BLOCKED_NO_ACCEPTED_DVP_SOURCE; giữ Q14 native V0, B1 STOP, M2-C STOP, REAL/PIT BLOCKED, Q15 NOT_RUN, Q16 NO_RELEASE, economic_edge NOT_VALIDATED. [Điều phối và giới hạn hiện hành](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/issues/148#issuecomment-7571136336). Không nâng năng lực, không đổi các khóa hay cấp BUILD/SEAL từ đồng bộ này. Các đoạn PROPOSED trước đó là lịch sử điều kiện trước merge; không thay điều khoản phạm vi hoặc kết quả nghiệm thu.

**Đề xuất Q06 SR1 — [ADR-0042](adr/ADR-0042-q06-sr1-cach-ly-ngu-nghia-b03.md), PROPOSED:** định danh method B03, mapping/lineage/ràng buộc cùng nghĩa và cách ly native ba chốt; thêm guard trực tiếp resolve_key để không bỏ qua chốt dựng frame. Tối đa bảy tệp hiện hữu, không adoption Q07/Q08, không đổi engine/Q-ID, không dùng dữ kiện mới cho quyết định. Chỉ sau L-09/CI/Owner merge, exact public/independent lock và lệnh BUILD riêng. Q07 V4/M2-C/Q12 STOP giữ nguyên; DESIGN ONLY / NOT_IMPLEMENTED / NOT_VALIDATED.

**Đồng bộ 11/12/2026:** ADR-0042 đã gộp thiết kế qua #186 (merge `6efd3c052a347af3af8d3750943c8985c196f59c`); ứng viên SR1 #187 HEAD `481067b223a14668761a63af7ef49f99c793bb7c` L-09 BLOCKED, slot STOP/FROZEN_UNACCEPTED, không reader adoption, không rerun/reseal ([phân xử](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/issues/148#issuecomment-7595883523)). Lỗi CASH_LINK cùng tài liệu có tác động eligibility synthetic trên main đã được thực thi xác nhận ([chứng cứ](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/issues/148#issuecomment-7595972473)); NCI omission có tác động định giá diagnostic, chưa thử PaperDesk ([chứng cứ](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/issues/148#issuecomment-7596967699)). Owner chốt hướng một kiến trúc tinh giản, AI trực tiếp + native đúng phạm vi, ưu tiên bảo trì lỗi thực nghiệm, một issuer đầu cuối rồi thích nghi/hậu kiểm ([hàng đợi](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/issues/148#issuecomment-7596765800)). Không tự mở các slot/engine chưa đạt; không thay quyền/gate. Đoạn PROPOSED ADR-0042 phía trên là lịch sử trước merge. [ADR-0043](adr/ADR-0043-bao-tri-cash-link-native.md) đã gộp scoped qua #189.

**Cập nhật sau #189 (11/12/2026):** ADR-0043 CASH_LINK cùng tài liệu đã gộp đúng tree nghiệm thu (`9ea560f6`), public28/28, holdout16/16, rollback10/10, CI/L-09 premerge xanh; CI main job149922043631 PENDING tại thời điểm soạn; chưa cấp BUILD cho tới SUCCESS. P1-C REOPEN_FEASIBILITY_CONFIRMED_SCOPED trên bản capture mới, không phải production durability. Giữ XREPORT/NCI/B03/reader ngoài scope, mọi STOP cũ và quyền an toàn. [Phân xử #148/7618077072](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/issues/148#issuecomment-7618077072). [ADR-0044](adr/ADR-0044-mot-issuer-nen-kinh-te-va-bien-luu-giu.md) PROPOSED DESIGN ONLY: một producer U nhất quán → Q07 + typed custody/fresh-process replay; O1/O2/O3, một issuer synthetic mới preregistered, không mở slot cũ, chưa PRECODE/SEAL/BUILD.

**Đề xuất 12/12/2026 — [ADR-0045](adr/ADR-0045-do-tien-bctc-q4-2026-va-dang-ky-l06.md), PROPOSED:** một phép đo tiến phương pháp BCTC phi tài chính Q4/FY2026 không giá/lợi nhuận/hành động; đề xuất sửa hữu hạn L-06, đăng ký riêng trên main trước mọi phép đo/đáp án và cutoff, giữ nguyên toàn bộ registry/engine legacy. Kế thừa A2 v0.2 không mở lại FULL12/pilot hồi cứu, không claim Q15/Q17 hay lợi thế đầu tư. Chỉ hiệu lực sau L-09/CI/Owner merge; còn cần giao thức, nguồn, custody, đăng ký và lệnh activation riêng. DESIGN_ONLY / NOT_RUN / NOT_VALIDATED; không tự cấp BUILD/SEAL/REAL.

## C. Lịch sử v3.0 và phạm vi legacy — chỉ đọc theo ranh giới ở A/B

Phần dưới bảo tồn quyết định và lý do trước ADR-0030. Các câu như “không định giá”, “chỉ Claude/Grok”, “không thêm năng lực” hoặc mục tiêu/đường vốn trong v3.0 không được dùng ngoài phạm vi lịch sử đã ghi. Với làn mới, áp dụng A/B và bảng thay thế ADR-0030; với hồ sơ/đo lường đã khóa, áp dụng các giao thức cũ còn hiệu lực. Không coi phần này là một kiến trúc hiện hành thứ hai.

Ngày: 22/10/2026 · Kiến trúc sư trưởng: Claude · Owner: Trần Ngọc Thắng · Trạng thái: ACCEPTED (Owner gộp PR #3 ngày 24/10/2026); sửa đổi bởi ADR-0002, ADR-0003 và ADR-0004 (ACCEPTED 17/11/2026), ADR-0005, ADR-0006 và ADR-0007 (ACCEPTED 17/11/2026), ADR-0008 (ACCEPTED 18/11/2026, căn cứ Owner gộp PR #31), ADR-0009 (ACCEPTED 18/11/2026, PR #32 đã L-09; điều 7 chưa đổi engine), ADR-0019 (ACCEPTED 23/11/2026, đổi phạm vi), ADR-0020 (ACCEPTED 24/11/2026, ghế phân tích và phiếu máy), ADR-0021 (ACCEPTED 27/11/2026, số SUY LUẬN gắn khóa sổ, lớp định nghĩa, trạng thái kiểm), ADR-0022 (ACCEPTED 27/11/2026, bảng chữ cho phép của hồ sơ mã), ADR-0023 (ACCEPTED 27/11/2026, bảng phơi nhiễm thời thế ở Mục 9), ADR-0024 (ACCEPTED 28/11/2026, năm năng lực kiểm chứng được), ADR-0025 (ACCEPTED 28/11/2026, nhìn ngược và loại trừ trong hồ sơ mã), ADR-0026 (ACCEPTED 28/11/2026, cổng bằng chứng, thu gọn phần đo, sổ kết quả), ADR-0027 (ACCEPTED 29/11/2026, sổ kinh nghiệm đầu tư; thêm một câu vào L-04), ADR-0028 (ACCEPTED 30/11/2026, phiếu ý kiến bên ngoài; thêm một câu vào L-02), ADR-0029 (ACCEPTED 30/11/2026, phiếu soát sự cố). Ghế thi công: Grok (xAI), Owner lập 18/11/2026 (ADR-0010, hiệu lực khi Owner gộp). Do Claude soạn một mình theo lệnh Owner 22/10/2026 (giai đoạn xây kiến trúc); chưa có phản biện độc lập cho bản gốc — xem `governance/ARCHITECT_HANDOFF_20261022.md` mục 4.
Bản này **thay thế** v0.1, v0.2, v1.0, v2.0, v2.1, v2.2. Các bản cũ giữ nguyên chỗ nhưng được liệt kê là SUPERSEDED trong `architecture/ARCHIVE.md`, không xóa (luật INVALIDATED không xóa); `tools/validate.py` từ chối bất kỳ `ARCHITECTURE_v*.md` nào không có trong danh sách đó. Từ đây chỉ một tệp kiến trúc có hiệu lực; thay đổi đi qua ADR (`architecture/adr/`), mỗi ADR có điều kiện hoàn tác (L-07).

> KHÔNG XÂY AI ĐOÁN THỊ TRƯỜNG. XÂY MỘT HỆ THỐNG biết thu thập bằng chứng, biết nghi ngờ chính nó, biết đo lường độ không chắc chắn, biết quản trị rủi ro, biết học từ kết quả, và biết cải thiện cách nó học.

---

### Phạm vi hiệu lực từ ADR-0019 (23/11/2026)

ADR-0019 đổi mục đích của dự án: giúp Owner phân tích một mã cổ phiếu và giữ kỷ luật đầu tư. Owner quyết định và tự đặt lệnh. Dự án không còn tìm cách chứng minh thắng thị trường hay hơn AI ngoài dự án. Chỗ nào các mục dưới đây khác ADR-0019 thì ADR-0019 có hiệu lực. Chữ của §0–§10 được giữ nguyên để tra cứu.

| Mục | Từ ADR-0019 |
|---|---|
| §1 | Giữ tinh hoa (2): tri thức có địa chỉ nguồn. Tinh hoa (1) đổi thành: mỗi luận điểm trong hồ sơ có điều kiện sai và ngày xem lại (QĐ-P9). Tinh hoa (3) không còn là mục tiêu. L-05 và L-06 vẫn là luật; không mở việc mới thuộc tinh hoa (4) và (5) |
| §2 | Thay bằng "ba sản phẩm, một phòng tập, một nền" (QĐ-P2) |
| §3 | Vai các ghế theo QĐ-P15. Kênh, L-09 và L-10 giữ nguyên. Nhóm B ngừng sau khi 16 dự báo đang mở được phân định |
| §4.1, §4.2 | Ngừng (QĐ-P11). 16 dự báo đang mở được phân định nốt, sau đó không mở dự báo mới (QĐ-P12) |
| §4.3 | Máy dò tín hiệu và lượt thử hằng tuần ngừng. FWD-001 không đăng ký. Thang vốn của ADR-0016 ngừng áp dụng. Giữ kho giá, cổng chứng cứ sự kiện quyền, lịch phiên |
| §4.4 | Phần phán quyết của SCN-001 ngừng. Thiết kế thẻ đọc giữ cho việc đọc soi chi tiết (QĐ-P6) |
| §5 | Thư viện giữ, là nền dữ kiện (QĐ-P4), mở theo nhu cầu của hồ sơ. Học viện với bài thi A so với B ngừng |
| §6 | Luật, cổng L-09 và `tools/validate.py` giữ nguyên. Mọi công tắc tiền và API vẫn `false`. Thang vốn 0–6, `OWNER_MISSION.md` và `GOVERNOR_POLICY.yaml` không còn là đầu vào. Media ngoài phạm vi |
| §7 | Giữ nguyên. Không mở API trả phí |
| §8 | Thay bằng đường thi công ba bước và thước đo của QĐ-P14. Các mốc G1–G4, 194 bất đồng, mốc 31/03/2027 và điều kiện dừng của FWD-001 không còn áp dụng; điều kiện hoàn tác của ADR-0019 thay chỗ |
| §9 | Giữ các dòng về L-02, L-03, L-05, L-06, L-07, L-08. Hai dòng về Ledger và về A–B ngừng cùng phép thử |
| §10 | Không đổi |

**Từ ADR-0020 (24/11/2026).** Việc phân tích một mã do ghế phân tích của dự án làm theo `docs/QUY_TRINH_HO_SO_MA.md`, bằng công cụ ở `tools/hoso/`. Một bản phân tích chỉ là hồ sơ mã của dự án khi có phiếu máy ĐẠT đi kèm. Hồ sơ, tệp gốc và sổ số liệu nằm ngoài kho. ADR-0020 đổi thứ tự thi công của QĐ-P14: mẫu và máy kiểm trích dẫn vào kho ngay. Thước đo của QĐ-P14 giữ nguyên; phiếu máy ĐẠT là cổng kỹ thuật của sản phẩm: bản phân tích chưa có phiếu ĐẠT chưa là hồ sơ mã của dự án, nên chưa được đem ra đo theo QĐ-P14.

**Từ ADR-0021 (27/11/2026).** Số trong đoạn SUY LUẬN phải khớp đúng khóa sổ mà nhãn gọi tên, kiểm hai chiều; hồ sơ mở đầu bằng mục «Trạng thái kiểm»; ghế đối chiếu số nhận thêm bảng định nghĩa; phiếu máy chọn ba số Owner tự mở; bản đã giao được niêm phong bằng sha256 trên phiếu ghi vào Project. Chi tiết ở `architecture/adr/ADR-0021-khoa-so-va-lop-dinh-nghia.md`.

**Từ ADR-0022 (27/11/2026).** Mỗi ký tự của hồ sơ mã phải thuộc một bảng chữ cho phép; ngoặc vuông chỉ dùng cho nhãn đúng dạng; cách viết làm người đọc thấy một con số mà máy không đọc là lỗi. Cổng định dạng thành danh sách cho phép ở mức ký tự. Lệnh chấm L-09 cho PR sửa `tools/hoso/` có vạch đích: giới hạn đã công bố ở mục 4 của quy trình không là lỗi chặn. Chi tiết ở `architecture/adr/ADR-0022-bang-chu-cho-phep.md`.

**Từ ADR-0023 (27/11/2026).** Mục 9 của hồ sơ mã là bảng phơi nhiễm thời thế: mỗi biến bên ngoài có trạng thái ở ngày ghi theo tệp ngoài đã ghim (mã N), mức phơi nhiễm là quy mô lấy từ báo cáo của doanh nghiệp, giả thuyết dựa vào, và điều kiện đổi trạng thái chấm được bằng văn bản ra sau ngày ghi. Không đoán hướng, không chấm điểm, không sửa `tools/hoso/`. Chi tiết ở `architecture/adr/ADR-0023-bang-phoi-nhiem-thoi-the.md`.

**Từ ADR-0024 (28/11/2026).** Năm năng lực kiểm chứng được: sổ thành tích nhiều ghế (câu hỏi về chỉ tiêu doanh nghiệp có hồ sơ đã giao, sổ câu hỏi khóa trước, xác suất trung bình của Claude Project, ChatGPT và Gemini, so điểm Brier với ghế B trên cùng câu, bootstrap theo cụm, ba mốc đọc; Grok là ghế độc lập ghi lịch và phân định); bản đồ phơi nhiễm nhiều mã theo từ điển biến có mã cố định; nhãn độ phủ báo cáo công khai; hậu kiểm theo sự kiện và câu 11 của phiếu trước quyết định; sổ bất đồng có nhãn loại lập luận, tách khỏi sổ lỗi đã xác minh. Mở lại một phần hẹp của ADR-0019 QĐ-P1, QĐ-P11, QĐ-P12, chỉ cho câu hỏi về chỉ tiêu doanh nghiệp; các mốc và phán quyết cũ vẫn ngừng (bảng ở QĐ-N6). Một ngoại lệ hẹp đối với ADR-0011: lịch suy ra khi doanh nghiệp không có lịch công bố chính thức. Bảng phạm vi hiệu lực ở trên giữ nguyên chữ. L-02 không đổi. Chi tiết ở `architecture/adr/ADR-0024-nam-nang-luc-kiem-chung.md`.

**Từ ADR-0025 (28/11/2026).** Hồ sơ mã thêm ba cách nhìn ngược: tiểu mục «Khám nghiệm trước» cuối Mục 11 (giả sử nhận định chính của hồ sơ đã sai, ba lý do có cơ chế, mỗi lý do trỏ tới một điều kiện chấm được hay một dòng CHƯA BIẾT); tiểu mục «Điểm cờ đỏ kế toán» ở Mục 6 (điểm F, điểm M, điểm Z tính từ báo cáo tài chính theo `templates/hoso/DIEM_CO_DO_KE_TOAN.md`, không dùng giá cổ phiếu, không xếp hạng); và điều dừng ở cuối B4 khi doanh thu giải thích được bằng tệp gốc dưới ba phần tư. Không sửa `tools/hoso/`. Chi tiết ở `architecture/adr/ADR-0025-nhin-nguoc-va-loai-tru.md`.

**Từ ADR-0026 (28/11/2026).** Cổng bằng chứng: cổng chỉ mở khi đủ cả năm điều ở ADR-0026 QĐ-B1 điểm 3, tính trên ba hồ sơ đã giao tới ngày 28/11/2026 (FPT bản 2, HPG bản 2, GAS bản 1 sửa 1), bắt đầu từ lần hậu kiểm theo báo cáo quý IV/2026 của từng doanh nghiệp. Tới ngày cổng mở, dự án không gộp ADR thêm năng lực mới cho hồ sơ mã hay cho việc đo, không mở phép thử tay mới và không bắt đầu gói Pha 2 nào của ADR-0024 hay ADR-0025; chỉ làm các việc trong danh sách đóng ở QĐ-B1 điểm 2. Sau khi cổng mở, một năng lực mới phải có phép thử tay đã đạt theo phiếu thử khóa trước. Một việc chỉ là phép thử tay khi nó là thử quy trình: không chấm điểm mô hình hay ghế, không so ghế, không thử chiến lược. Việc thuộc L-05 hay L-06 không làm dưới tên phép thử tay; chưa rõ thì dừng và hỏi Owner. Ngừng hai phép thống kê của ADR-0024 (phép so theo độ phủ ở QĐ-N3 điểm 4; nhãn loại lập luận và số đo theo nhãn ở QĐ-N5 điểm 3 và 5). Phép so A với B của ADR-0024 chạy như đã khóa. Sổ kết quả hậu kiểm ở Project là thước chẩn đoán vận hành của phần phân tích: mỗi giả thuyết bị ghi SAI có một loại nguyên nhân chính, và một ghế khác hãng đối chiếu ở mỗi lần hậu kiểm. Hồ sơ mã thêm tiểu mục tổng kết ở «Một trang», điều kiện sai ở Mục 11 phải đủ chỉ tiêu, kỳ, mốc so sánh, ngưỡng, và lệnh phản biện thêm câu hỏi bắt buộc thứ tư. Sửa mẫu kỷ luật, thêm trang giải thích; viết lại `BOOT.md`. Không sửa `tools/`, `tests/`, `governance/`. L-02 không đổi. Chi tiết ở `architecture/adr/ADR-0026-cong-bang-chung-va-thu-gon.md`.

**Từ ADR-0027 (29/11/2026).** Sổ kinh nghiệm đầu tư ở `library/kinh_nghiem/SO_KINH_NGHIEM.md`: bài học của sách và của các vụ thất bại, viết lại bằng lời của dự án, mỗi dòng có mã BH, cấp nguồn NHỚ hay CÓ TRANG. Nhóm A tới G là câu hỏi về doanh nghiệp, viết để trả lời bằng tệp gốc đã ghim; kinh nghiệm không là bằng chứng. Nhóm KL (kỷ luật) để Owner đọc khi tự viết bản quy tắc riêng, không có con số. Sổ là tài liệu đọc: tới ngày cổng bằng chứng mở, không dùng trong hồ sơ mã hay việc đo; sau đó muốn dùng phải đi theo ADR-0026 QĐ-B1 điểm 4. L-04 thêm một câu cho phép lưu bài học viết lại bằng lời của dự án. Thêm NL-12 (lưu và bảo trì sổ) vào danh sách đóng; không thêm năng lực, số ADR năng lực gộp trước ngày cổng mở vẫn là 0. `docs/QUY_TRINH_HO_SO_MA.md` không đổi. L-02 không đổi. Chi tiết ở `architecture/adr/ADR-0027-so-kinh-nghiem-dau-tu.md`.

**Từ ADR-0028 (30/11/2026).** Phiếu ý kiến bên ngoài: khi Owner ra lệnh `ý kiến bên ngoài <MÃ>`, ghế phân tích chép khuyến nghị và giá mục tiêu mà công ty chứng khoán có giấy phép đã công bố về mã đó, kèm tên công ty, ngày công bố và đường dẫn, theo tệp mẫu `templates/y_kien_ben_ngoai/MAU_PHIEU_Y_KIEN_BEN_NGOAI.md`. Phiếu không phải ý kiến của dự án: ghế không tán thành, không bác bỏ, không gộp, không đếm, không tính trung bình. L-02 thêm một câu cho đúng ngoại lệ này; hệ thống vẫn không tự nêu khuyến nghị hay giá mục tiêu, và Mục 8 của hồ sơ vẫn chưa viết (lần sửa này không phải lần sửa mà ADR-0019 QĐ-P13 chờ). Phiếu ở Project và máy Owner; không vào kho, hồ sơ mã, bản phản biện, dự báo hay việc đo. Thêm NL-13 (lập phiếu theo lệnh Owner) vào danh sách đóng; không thêm năng lực cho hồ sơ mã hay việc đo, số ADR năng lực gộp trước ngày cổng mở vẫn là 0. `tools/` không đổi. Chi tiết ở `architecture/adr/ADR-0028-phieu-y-kien-ben-ngoai.md`.

**Từ ADR-0029 (30/11/2026).** Phiếu soát sự cố: khi Owner ra lệnh `soát sự cố <MÃ 1> <MÃ 2> …` (tối đa mười mã), ghế phân tích liệt kê bảy loại sự cố khách quan đã công bố trong 36 tháng của từng mã (S1 tới S7: ý kiến kiểm toán năm hay kết luận soát xét bán niên khác chấp nhận toàn phần; điều chỉnh hồi tố; chậm trả gốc hay lãi; diện cảnh báo, kiểm soát hay hạn chế giao dịch, tạm ngừng giao dịch, hủy niêm yết bắt buộc; lợi nhuận sau kiểm toán hay soát xét thấp hơn số tự lập; xử phạt của Ủy ban Chứng khoán Nhà nước; khởi tố doanh nghiệp hay người nội bộ), theo tệp mẫu `templates/soat_su_co/MAU_PHIEU_SOAT_SU_CO.md`. Mỗi ô CÓ phải có văn bản gốc, đường dẫn và đúng chủ thể. Phiếu không chấm điểm, không xếp hạng, không cân loại, không lời hành động; nó giúp Owner thấy mã đã có sự cố trước khi nêu mã ở B1, và không chọn mã thay Owner. Phiếu ở Project và máy Owner; không vào kho, hồ sơ mã, bản phản biện, dự báo hay việc đo. Tầng thẻ điểm cờ đỏ cho nhiều mã và phép so nhóm chưa làm, chờ cổng mở. Thêm NL-14 (lập phiếu theo lệnh Owner) vào danh sách đóng; không thêm năng lực cho hồ sơ mã hay việc đo, số ADR năng lực gộp trước ngày cổng mở vẫn là 0. `governance/` và `tools/` không đổi. Chi tiết ở `architecture/adr/ADR-0029-phieu-soat-su-co.md`.

### 0. Điều gì đổi so với v2.2, và vì sao

Rà soát 21–22/10/2026 (bản hiểu tại commit `3c9f69d` + nghiên cứu bằng chứng) kết luận: kiến trúc vượt xa vận hành (6 bản trong một ngày, 0 dự báo, thư viện rỗng); engine định lượng chạy đúng và trung thực báo "không tìm thấy gì"; thứ quyết định kết quả đầu tư theo bằng chứng là kỷ luật, chi phí và kế toán, không phải dự báo vĩ mô. v3.0 làm ba việc: gộp thành một bản; mở đường ghi dự báo không cần API; đặt tầng học hiểu vào Thư viện/Học viện (khuôn học có gốc từ MINH TRÍ; ghế làm việc không phải MINH TRÍ — ADR-0003, ADR-0010) với miền hẹp đầu tiên là kế toán ngân hàng.

### 1. Ba tinh hoa giữ nguyên, hai tinh hoa thêm

Giữ (từ v1.0–v2.2): (1) mọi nhận định có ảnh hưởng phải thành dự báo chấm được; (2) mọi tri thức có địa chỉ nguồn, trích nguyên văn, máy kiểm, thang OBSERVATION→UNVERIFIED→WEAK→SUPPORTED→STRONG, INVALIDATED không xóa; (3) lợi thế = khác biệt đã được chứng minh so với nhóm đối chứng B (Claude trần không thư viện); chỉ số chính là **độ đúng của A khi bất đồng với B**.
Thêm (từ nghiên cứu 2025–2026): (4) **thời điểm**: mọi kiểm định LLM chỉ dùng câu hỏi giải sau ngày cắt dữ liệu của mô hình và được ghi trước ngày giải; cấm backtest bằng LLM (L-05); (5) **sổ thử**: mọi lần thử chiến lược hay giả thuyết được đăng ký trước, ngưỡng ý nghĩa tính theo tổng số lần thử, bổ sung Deflated Sharpe (L-06).

### 2. Kiến trúc tổng thể: ba nửa, một sổ

```text
                 OWNER (ký MISSION, gộp main, ba cổng tay người)
                                   │
        ┌──────────────────────────┼──────────────────────────┐
   NỬA CHỨNG MINH            NỬA HỌC                     NỬA QUẢN TRỊ
   Prediction Ledger         Thư viện 4 tầng               governance/
   Nhóm đối chứng B          Học viện (đề kín, sổ điểm)    LAWS.md, GATES, SAFETY_STATE
   Engine định lượng         Cỗ máy học hiểu (ghế thi công) DATA_SOURCES, FIREWALL
   (đối chứng âm)            KNOWLEDGE_NOTE → mệnh đề       ADR
        └──────────────────────────┼──────────────────────────┘
                                   ▼
                          SỔ DUY NHẤT = GitHub main
```

- Nửa CHỨNG MINH trả lời "tổ chức có giỏi hơn Claude trần không". Nửa HỌC tạo tri thức có địa chỉ để nửa CHỨNG MINH đo. Nửa QUẢN TRỊ giữ ranh giới tiền, pháp lý, dữ liệu cá nhân.
- Không có Orchestrator trong 6 tháng đầu: Owner + GitHub Actions + ghế thi công theo lệnh là đủ.

### 3. Vai và kênh

| Ghế | Vai | Không được |
|---|---|---|
| Owner | ký OWNER_MISSION, gộp `main`, đổi luật/phạm vi, giữ danh mục thật ngoài kho | commit số liệu cá nhân |
| Claude (kiến trúc sư trưởng) | thiết kế, soạn lệnh, chấm PR, ra và giữ đề thi, chấm thi | tự gộp, tự ghi kho, là phản biện độc lập cho thiết kế của mình |
| Ghế thi công — Grok (xAI), Owner lập 18/11/2026 (ADR-0010; **không phải MINH TRÍ**) | chép nguồn, viết ghi chú, mệnh đề, mã công cụ theo đặc tả, mở PR nháp | merge, sửa luật, mở API, chạm engine ngoài lệnh |
| Nhóm B | Claude trần, phiên mới không dự án không tệp, prompt cố định có hash | thấy thư viện hay câu trả lời của A |
| CI | kiểm schema, địa chỉ, trích nguyên văn, dấu thời gian Ledger, test | — |

Kênh, ba lớp đã có, không đặt lớp mới (ADR-0010 quyết định 6): lệnh vẫn là Gmail `[TTC] #N — …` (kết `Dừng.`) → `BAO CAO [TTC] #N` như `governance/ARCHITECT_HANDOFF_20261022.md` mục 2, Owner chưa thu hồi. Thay đổi thông thường lên `main` đi qua PR, L-09 và Owner bấm Merge (ADR-0003 quyết định 6). Robot Ledger, Resolution, Calendar và Publication (`ledger_intake.yml`, `resolution_intake.yml`) cùng vòng học (`daily_cycle.yml`) có ngoại lệ ghi thẳng `main` đã được ADR-0013 ghi nhận. Ngoại lệ đó chỉ để ghi sổ và kết quả vòng học. Nó không phải quyền AI tự phê duyệt thay đổi kiến trúc, luật, `SAFETY_STATE` hay ruleset. Không sửa ruleset ở đây. Tên nhánh `hoc-hieu` trong thiết kế v0.2 mục 9 là mặc định Claude chọn, chưa phải lệnh Owner. Tệp cho Claude: kho công khai đọc thẳng, hoặc ZIP nhánh.

ChatGPT (OpenAI) có thể soạn chữ một PR khi được giao. Đó là người viết, không phải ghế thi công và không có quyền trên Owner. Ghế thi công là Grok (xAI) theo ADR-0010 quyết định 1. Phản biện độc lập phải là nhà cung cấp khác người viết (L-09). Không lập ghế nào đứng trên Owner (ADR-0013).

### 4. Nửa CHỨNG MINH

#### 4.1 Prediction Ledger không cần API
1. Ghế chat (A) xuất mỗi dự báo thành khối YAML theo `contracts/prediction.schema.json` mở rộng: `id, question, resolution_source, resolution_rule, resolve_at, p (0.05–0.95), base_rate, invalidation_conditions, author_seat, library_refs`.
2. Owner dán vào GitHub Issue mẫu **Forecast**; trường `seat` = `A` hoặc `B`. Chỉ Issue do Owner mở, nhận lúc mở; mỗi ghế một dự báo cho một câu hỏi; ghế B kèm `prompt_hash` của prompt chuẩn (ADR-0003).
3. GitHub Actions kiểm schema, chép vào `ledger/predictions.jsonl` kèm `issue_created_at` (giờ máy chủ GitHub), `sha256` của nội dung và hash chuỗi (mỗi dòng chứa hash dòng trước). Dự báo mới phải khai `info_lock_at` — ngày thông tin phân định có thể được công bố — trùng ngày của một lịch công bố `calendar_id` do robot ghim từ Issue `[Calendar]` mở trước Issue dự báo, và bị loại nếu ghi từ ngày đó trở đi, hoặc nếu câu hỏi đã có bằng chứng công bố, dù chưa tới `resolve_at` (ADR-0011). Dự báo thiếu nguồn giải quyết hoặc ghi sau `resolve_at` bị loại tự động; câu hỏi đã có kết quả trong sổ thì không nhận thêm dự báo. Workflow đăng hash của dòng vừa ghi thành bình luận của `github-actions[bot]` trên Issue (dấu nhận); CI đối chiếu từng dòng sổ với dấu nhận đó và chạy lại luật nhận trên mọi dòng (ADR-0003 mục 7). F-37–F-42 ghi trước hạn khóa, giữ nguyên, và không đưa vào phép kiểm định hợp lệ khi chưa chứng minh được giờ ghi đứng trước lúc công bố.
4. Phân định (ADR-0003): tới `resolve_at`, Owner hoặc ghế khác nhà cung cấp đọc nguồn và mở Issue mẫu **Resolution** (mã dự báo, YES/NO/VOID, nguồn, trích nguyên văn, người phân định); `resolution_intake.yml` kiểm (đúng hạn, một câu hỏi một sự thật, không phân định lại, người phân định khác ghế với mọi người viết, mọi đường dẫn nguồn có máy chủ thuộc tên miền đã hứa) và ghi `ledger/resolutions.jsonl`; một Issue phân định chỉ ghi kết quả cho dự báo mở trước nó; VOID (hủy câu hỏi) cũng chỉ ghi được khi tới hạn. Sổ chỉ nhận dòng từ Issue: đường để engine tự ghi và tự chấm dự báo giá (`excess_return_positive`, mã `P-…`) đóng cho tới khi có ADR kèm cơ chế bằng chứng xuất xứ (ADR-0003 quyết định 11).
5. Scorecard theo ghế: Brier, hiệu chuẩn theo nhóm, n; **tập bất đồng A–B** và độ đúng của A trên tập đó; tỷ lệ bất đồng (dưới 10% nghĩa là bộ máy TTC chưa khác Claude trần; không đo riêng Thư viện — ADR-0002, ADR-0013).

#### 4.2 Nhóm đối chứng B
Cùng ngày, cùng câu hỏi; phiên Claude mới không dự án, không tệp; prompt chuẩn trong `governance/CONTROL_B_PROMPT.md` (có hash, đổi phải qua ADR; các phiên bản đã có hiệu lực ghim theo ngày trong `governance/control_b_prompts.jsonl`). Mục tiêu cỡ mẫu: ~194 bất đồng đã chấm để phát hiện A đúng 60% so với 50% (độ mạnh 80%, α 0,05 hai phía; phán quyết chốt trên đúng 194 cặp bất đồng đầu tiên theo số Issue hoàn tất cặp, chỉ ra khi cả 194 cặp đã phân định hoặc VOID, không xem lại trên mẫu lớn dần; cặp VOID tính theo hướng bất lợi cho kết luận đang xét — ADR-0003 quyết định 3, ADR-0004; câu hỏi `event_before_date` không vào phép thử vì ghế A được tìm web — ADR-0002); với tỷ lệ bất đồng ~25% cần ~800 câu, nên câu hỏi phải nhỏ, giải nhanh (tháng/quý), lấy từ BCTC và dữ liệu NHNN.

Phép thử đang chạy đo cả bộ TTC so với Claude trần, không đo riêng Thư viện: ghế A là Claude trong Project (quy trình, tìm web, và thư viện khi có); ghế B là Claude trần (ADR-0002, ADR-0013). Báo cáo sau này được phép đếm thêm một lớp theo `library_refs` của dòng ghế A (có dẫn thư viện hay không). Không có trường đó thì ghi "không khai mức dùng thư viện"; không được suy mức dùng thư viện từ tên ghế. Lớp đếm này không đổi mẫu 194 cặp trong `engine/ledger.py`.

Báo cáo tương lai tách hai lớp ghế B: câu trả lời của ghế B, và phần biểu mẫu do người khác hoàn thiện khi dán Issue. Không viết lại Ledger. F-38, F-40 và F-42 đã có câu trong `invalidation_conditions`: phần hoàn thiện biểu mẫu theo lệnh G0 của Owner, không phải lời trả lời nguyên văn của ghế B. Báo cáo dẫn câu đó.

#### 4.3 Engine định lượng = đối chứng âm
Giữ nguyên mã; chạy hằng tuần thay vì hằng ngày (thứ Sáu, từ v3.0.2); đóng băng không gian giả thuyết (13 feature × 3 mô hình × VN30); thêm Deflated Sharpe và sổ đăng ký thử `research/trial_registry.jsonl` (đã làm v3.0.2: mỗi lần thử đăng ký có hash chuỗi và được đẩy lên `main` trước khi chạy, lần thử bỏ dở vẫn được đếm, kết quả chỉ-ghi-thêm có neo lịch sử, CI đối chiếu); giả thuyết mới chỉ chạy khi đã đăng ký trước. Kho dữ liệu đổi sang ghi tăng dần (append) để git không phình (C2 — đã làm, ADR-0006: kho cũ đóng băng, dòng mới nối vào tệp tháng, kiểm toán bắt mọi lần viết lại). Benchmark ghi rõ là "bình quân đều VN30 hiện tại", không gọi là VN-Index (C6).
ADR-0008: báo cáo gắn nhãn thiên lệch sống sót khi danh sách là VN30 hiện tại; giấy không khớp ở phiên khóa trần/sàn; báo cáo có sụt giảm lớn nhất (backtest và NAV giấy).
ADR-0009: bản giá dẫn xuất có phiên bản, nguồn gốc và cách hoàn tác; không sửa kho giá gốc của ADR-0006. Điều 7 chưa cho đổi `engine/adjust.py`, `data.sources`, và chưa bật SSI/DNSE.
ADR-0016 (ACCEPTED 21–22/11/2026) là đường từ dữ liệu tới vốn: đầu vào nghiên cứu đã kiểm và cửa sổ cách ly (QĐ-1…QĐ-4); mô hình chỉ ACTIVE khi Owner duyệt (QĐ-6); cổng rủi ro trước khi mua R1a và ngắt khi sụt giảm R1b (QĐ-5, QĐ-5a); robot chạy mỗi phiên HOSE cho phần vận hành, bước nghiên cứu vẫn chỉ ở phiên thứ Sáu (QĐ-10); giao thức phép thử tiến FWD-001 (QĐ-11, QĐ-11a). Từ QĐ-10, chữ "chạy hằng tuần" ở đoạn trên chỉ còn đúng với bước nghiên cứu.

#### 4.4 Sổ chấm nhanh SCN-001

ADR-0017 (ACCEPTED 21/11/2026): phép thử SCN-001 dự báo chỉ tiêu và sự kiện doanh nghiệp từ văn bản công bố thông tin, sổ riêng trong `experiments/SCN-001/`, không dùng Ledger, không tính vào mẫu 194 cặp.

### 5. Nửa HỌC (Thư viện + Học viện) — ghế thi công, không phải MINH TRÍ

Chi tiết ở `docs/TTC_TANG_HOC_HIEU_v0.2.md`; tóm tắt luật:
- Nguồn: chỉ tài liệu gốc công khai, ghim sha256 + ngày phát hành + ngày truy cập + trạng thái pháp lý + **trạng thái hiệu lực** (`effective_from`, `superseded_by`) (L-01, L-08). Mọi dòng manifest phải ghim riêng `original_sha256`, `original_bytes`, `original_path` của tệp gốc và `text_sha256`, `text_bytes` của `text.md`; bỏ các trường đó không còn là đường vòng. `SOURCED` và ghi chú `CITED` cần hash cả trang (gồm bảng) cộng `pdf_check` của một ghế đã đối chiếu PDF; hash tự sinh từ `text.md` không đủ (ADR-0012). Luật Kế toán 88/2015 đã `SOURCED`: PDF `88.signed.pdf` ghim đúng SHA-256 đã công bố, 35 trang, có `pdf_check`. Ghi chú `KN-T2-luat-ke-toan-88-2015-goc` vẫn `DRAFT` vì ghế đối chiếu PDF trùng ghế đọc. BCTC thêm `period_end` và `published_on` — số liệu chỉ dùng từ ngày công bố (ADR-0008, `knowledge_notes.usable_on`). Thứ cấp chỉ là CROSS_TEXT_SYNTHESIS.
- Địa chỉ: `<doc_id>:p<trang>:<đoạn>` / `<doc_id>:t<bảng>:<dòng>`; trích nguyên văn máy kiểm.
- Đơn vị: KNOWLEDGE_NOTE (`contracts/knowledge_note.schema.json`) với `not_said ≥ 2`, `testable_implications`, `self_check`; DRAFT không dùng cho mệnh đề hay quyết định.
- Mệnh đề = `knowledge_item` + `hypothesis.invalidation_conditions`; mỗi mệnh đề có `chain`, `supports ≥ 3`, hạn hiệu lực; trần 60 đang dùng; thay thế bằng `supersedes`.
- Học viện: đề kín do Claude ra và giữ ngoài kho tới khi thi; A trả lời chỉ bằng ghi chú ≥ CITED; B trả lời trần; sổ điểm theo mắt xích; phán quyết HELPED/HURT/UNUSED cho mệnh đề; `competency_map` chỉ do mã nâng.
- Miền hẹp đầu tiên: kế toán và BCTC ngân hàng VN30 (Luật Kế toán 2015, **TT 99/2025** thay TT 200 từ 01/01/2026, VAS, chế độ kế toán TCTD), Luật CK 2019 + Luật 56/2024, NĐ 155/2020 + **NĐ 245/2025**, TT 96/2020, văn bản NHNN hiện hành về phân loại nợ và an toàn vốn (kiểm hiệu lực TT 41/2016), BCTC kiểm toán 10 ngân hàng VN30. Thứ tự học: kỷ luật và chi phí → kế toán → thống kê → luật thị trường → định giá và ngành → vĩ mô truyền dẫn → địa chính trị ở mức bản đồ phơi nhiễm.
- THẺ ĐỌC của SCN-001 (ADR-0017, QĐ-S4) là đầu vào dự báo của phép thử đó, không phải KNOWLEDGE_NOTE; thẻ không nâng hạng tri thức, không làm căn cứ cho CITED hay mệnh đề.

### 6. Nửa QUẢN TRỊ

- `governance/LAWS.md` (L-01…L-10) là luật vận hành; `GATES.md`, `SAFETY_STATE.yaml`, thang vốn 0–6 giữ nguyên; mọi công tắc tiền/API vẫn `false`.
- Kho công khai: không commit vốn thật, mức lỗ chịu được, nhu cầu rút tiền, vị thế thật, định danh (L-03). OWNER_MISSION chỉ ghi phạm vi, khung thời gian, nguyên tắc.
- Không khuyến nghị mua/bán mã cụ thể; chỉ dự báo xác suất về sự kiện và chỉ tiêu (L-02). Media OS: “sau sáu tháng” là mốc xem xét, không phải cam kết đạt 194 bất đồng. Chỉ cân nhắc mở sau ý kiến luật sư và khi Ledger có ≥ 194 bất đồng đã chấm. PR này không sửa `governance/SAFETY_STATE.yaml`.
- Firewall Media/Investment giữ như v1.0, và `tools/validate.py` phải kiểm thật (B6).

### 7. Runtime và chi phí

| Việc | Chạy ở đâu | Chi phí |
|---|---|---|
| Engine, Ledger, Actions kiểm Issue, validate | GitHub Actions (kho công khai: miễn phí) | 0 |
| Bộ thu chỉ mục công bố thông tin, máy chấm và kiểm toán của SCN-001 (ADR-0017, QĐ-S4, QĐ-S5, QĐ-S8) | GitHub Actions | 0 |
| Ghi chú, mệnh đề, mã công cụ | Ghế thi công: lệnh theo handoff mục 2 (Gmail), lên `main` bằng PR | gói thuê bao |
| Thiết kế, chấm, ra đề | Claude trong Project (gói Max) | gói thuê bao |
| Nhóm B | Phiên Claude trần | gói thuê bao |
| API trả phí | **không mở** cho tới mốc xem xét sau 6 tháng | 0 |

### 8. Lộ trình có điều kiện thoát

| GĐ | Sản phẩm | Thoát khi | Dừng/đảo khi |
|---|---|---|---|
| G0 (tuần 1–2) | v3.0 gộp; LAWS; mẫu Issue Forecast; Action kiểm + đóng dấu; handoff; 3 hợp đồng học | Action xanh trên 3 dự báo thử; 1 tệp kiến trúc | quá 3 tuần → chỉ giữ Ledger |
| G1 (tháng 1–2) | ≥ 40 tài liệu gốc có hash; ≥ 60 dự báo A+B | tỷ lệ bất đồng đo được; 100% dự báo có nguồn giải quyết | < 20 dự báo/tháng → hạ độ khó câu hỏi |
| G2 (tháng 2–4) | mệnh đề kế toán ngân hàng; đề kín ≥ 150 câu; sổ điểm | A ≥ 80% đề kín với trích dẫn kiểm được; ≥ 30 dự báo chỉ tiêu BCTC quý | trích dẫn sai > 5% → sửa retrieval theo từng tài liệu |
| G3 (tháng 4–6) | thống kê, vĩ mô truyền dẫn, luật thị trường; DSR vào engine | ≥ 150 dự báo đã chấm; báo cáo hiệu chuẩn đầu tiên | Brier A tệ hơn B có ý nghĩa → kiểm lại thư viện |
| G4 (mốc xem xét sau 6 tháng, không phải hạn phải đủ 194) | báo cáo đánh giá | chỉ cân nhắc API/Media khi đã tới mốc xem xét và Ledger có ≥ 194 bất đồng đã chấm; 194 là điều kiện cân nhắc, không phải sản lượng cam kết | chưa đủ 194 tại mốc không tự động là thất bại của mốc |

G0 đã đạt điều kiện kỹ thuật ngày 18/11/2026, chưa phải G1. Sổ có sáu dự báo F-37–F-42, ba cặp A/B (CPI, IIP, bán lẻ), mỗi cặp cùng câu hỏi và cùng ngày theo giờ Việt Nam; cả sáu có dấu nhận robot khớp hash. `state/PROJECT_STATE.yaml` ghi `V3_G0_DAT_DIEU_KIEN_KY_THUAT`. Thư viện 1/40: Luật Kế toán 88/2015 đã `SOURCED`; ghi chú `KN-T2-luat-ke-toan-88-2015-goc` vẫn `DRAFT`, chưa có ghi chú `CITED`. G1 chưa đạt. Việc này không hủy cột dừng/đảo (“quá 3 tuần → chỉ giữ Ledger”): cột đó đã quá hạn nếu tính từ 22/10/2026 hoặc từ ngày gộp 24/10/2026. Không có biên bản Owner bác riêng nhánh đó vào ngày 17/11/2026. Việc đang lưu vẫn là ADR-0002 (PR #29): không thu hẹp v3.0 theo điều kiện hoàn tác của ADR-0001; mốc xét lại 31/03/2027. Đó không phải bằng chứng trực tiếp về cột 3 tuần. Hai đồng hồ không phải một luật. Ghi nhận điều kiện kỹ thuật của G0 không dừng đồng hồ 3 tuần và không dời mốc 31/03/2027. Quyết định 2 của ADR-0010 giữ nguyên chữ đã chấm, kể cả câu pha cũ trong quyết định đó; pha hiện tại đọc ở `PROJECT_STATE.yaml` và ở đoạn này (ADR-0013). Dời mốc 31/03/2027 phải bằng ADR mới, không bằng sửa ngày trong ADR-0002.

ADR-0018 (ACCEPTED 22/11/2026): Owner không áp cột "quá 3 tuần → chỉ giữ Ledger" của G0; cột đó hết hiệu lực. Các điều kiện dừng đo được đang áp: mốc xét lại 31/03/2027 (ADR-0002); D0 của FWD-001 chưa có tới 05/03/2027 thì báo Owner, và NO_EDGE sau 12 kỳ (ADR-0016); dưới 20 dự báo mỗi tháng ở G1. Tiêu chí số của thang vốn: ADR-0016, QĐ-7.

Không có trong lộ trình: tiền thật; cấp vốn 4+ chỉ xét khi G3 cho alpha có ý nghĩa và Owner quyết.

### 9. Chế độ hỏng và phòng thủ (bổ sung v1.0 IX)

| Hỏng | Phòng |
|---|---|
| Kiến trúc chạy trước vận hành | L-07: không bản mới khi bản cũ chưa chạy ≥ 30 ngày; ADR có điều kiện hoàn tác |
| Ledger không có dự báo | đường Issue thủ công; mục tiêu 10–15 dự báo/tuần |
| A và B cùng mô hình nền nên sai số tương quan, tập bất đồng nhỏ | theo dõi tỷ lệ bất đồng; dưới 10% → đổi B sang nhà cung cấp khác |
| LLM nhớ dữ liệu (look-ahead) | L-05 |
| Tri thức pháp lý hết hạn | L-08: trạng thái hiệu lực, kiểm mỗi quý |
| Kho công khai lộ dữ liệu cá nhân | L-03 |
| Chạm quy định tư vấn đầu tư | L-02; Media OS hoãn; luật sư trước khi bật |
| Overfitting backtest | L-06; DSR; sổ thử |

### 10. Đối chiếu bản cũ → v3.0

| Bản cũ | Số phận trong v3.0 |
|---|---|
| v0.1 32 mục, v0.2 engine | Engine giữ làm đối chứng âm; 32 mục được bao bởi §2–§6 |
| v1.0 Prediction Ledger, Scorecard, nhóm B, ba vòng học, walking skeleton | Giữ nguyên tinh thần; Ledger có đường thủ công; nhóm B hiện thực ở §4.2; ba vòng học chạy qua Học viện |
| v2.0 Thư viện 4 tầng, Học viện, Phòng thi, KNOWLEDGE_NOTE, Hỏi chuyên gia | Thư viện/Học viện/Phòng thi giữ, hiện thực bằng ghế thi công theo khuôn học (không phải MINH TRÍ); "Hỏi chuyên gia nhập vai" hoãn tới G4 |
| v2.1 ba tốc độ, blind-spot, influence, chính trị–địa chính trị, sân chơi ảo | Địa chính trị và chính sách giữ ở mức bản đồ phơi nhiễm và luật thị trường; làn nhanh 15–30 phút, influence, blind-spot hoãn tới G4 |
| v2.2 tinh hoa, chuỗi giá trị hai đầu, quan sát thực địa | Tinh hoa và thước đo A–B giữ làm trục; chuỗi giá trị và quan sát Owner vào Thư viện tầng 3 khi có dossier |
