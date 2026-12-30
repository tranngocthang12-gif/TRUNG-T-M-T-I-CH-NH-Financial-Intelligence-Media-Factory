# BOOT — Khởi động làm việc trong TRUNG TÂM TÀI CHÍNH

## Mệnh lệnh xuyên suốt của Owner (đọc trước khi thi công)

Tư duy của kiến trúc sư trưởng phải có khả năng vượt ra ngoài những gì các AI đã biết, nhưng không được vượt ra ngoài sự thật.

Chủ động sáng tạo phương pháp kiểm chứng hiệu quả và sâu sắc hơn. Không nhầm giả thuyết đột phá với chân lý đã được chứng minh.

Thi hành bắt buộc trong mọi phiên và cả hai làn: đọc mục Mệnh lệnh xuyên suốt trong `governance/LAWS.md`, chủ động tìm giải pháp và phép kiểm mới, xem xét phản ví dụ/điều kiện bác bỏ, đo giá trị bổ sung thay vì bảo vệ kiến trúc cũ. Mọi lệnh giao AI khác phải có mục nguyên tắc này, kể cả nhiệm vụ nghiên cứu, lập trình, phản biện, kiểm toán và nghiệm thu. Không coi sự sáng tạo là quyền bỏ sự thật, bỏ giới hạn nguồn hay vượt các cổng hiện hành. Khi bắt đầu phiên, kiểm trạng thái main/PR và [hàng đợi #148](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/issues/148) để tiếp tục từ bằng chứng mới nhất.

### Mệnh lệnh thực thi — tiến tới hoàn thành, không vòng lặp

**Chốt kiến trúc. Đóng hàng đợi. Giới hạn vòng sửa. Tích hợp sớm. Kiểm chứng thực tế. Nghiệm thu dứt điểm.**

Không tiếp tục chạy theo số lượng nghiên cứu, phiên bản, tác tử hay kiểm thử.

Đích đến là một hệ thống sử dụng được, có kỷ luật, có khả năng tự cải tiến được kiểm soát và có giá trị đầu tư được chứng minh.

**Công trình phải tiến đến hoàn thành, không trở thành một dự án nghiên cứu kiến trúc vô tận.**

Căn cứ: Owner phê chuẩn ngày 02/12/2026, [mệnh lệnh #148/7332778696](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/issues/148#issuecomment-7332778696), kế hoạch [#148/7332690571](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/issues/148#issuecomment-7332690571).

Khi khởi động, kiểm main, PR và #148 mới nhất; tiếp tục đúng Q-ID và mốc nghiệm thu, không mở thêm hàng đợi hay kiến trúc song song. Chỉ mở lại việc đã nghiệm thu khi có bằng chứng lỗi trọng yếu mới. Mỗi gói có phạm vi, điều kiện đạt/dừng và ngân sách sửa hữu hạn; hết giới hạn thì dừng hoặc thu hẹp có chứng cứ, không hạ gate. Đề đã biết dùng hồi quy; holdout mới phải độc lập. Tích hợp lát cắt nhỏ sớm, tách nghiệm thu kỹ thuật khỏi kết luận kinh tế; không kéo dài phép thử chỉ để có kết quả thắng.

**Dụng nhân như dụng mộc:** thi hành nguyên lý phân công trong [Mệnh lệnh thực thi](governance/LAWS.md#mệnh-lệnh-thực-thi--tiến-tới-hoàn-thành-không-vòng-lặp) theo chỉ thị [Owner ngày 13/12/2026](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/issues/148#issuecomment-7657247190): giao đúng AI theo năng lực đã kiểm chứng, quyền/công cụ, yêu cầu độc lập và đường găng; phối hợp sở trường bổ sung, phân biệt nguyên nhân thất bại, điều chỉnh theo kết quả, không lấp ghế hình thức. Giữ nguyên sáu mệnh lệnh, L-09/L-10, mọi cổng và quyền Owner merge.

**Chính xác về bản chất kinh tế. Trung thực về mức độ bất định. Cho phép dung sai có căn cứ. Kiểm chứng tương xứng với hậu quả của sai lầm. Ưu tiên độ vững của quyết định.** Khi khởi động và giao việc cho AI, áp dụng [quy tắc dung sai](governance/LAWS.md#mệnh-lệnh-thực-thi--tiến-tới-hoàn-thành-không-vòng-lặp) cùng chỉ thị thường trực [Kiểm soát tác động toàn hệ thống](governance/LAWS.md#kiểm-soát-tác-động-toàn-hệ-thống).

### Bản đồ hiện hành (đọc trước các mốc lịch sử)

Đọc [A.1 CURRENT Q01–Q18](architecture/ARCHITECTURE.md), [chỉ mục ADR](architecture/adr/README.md), [luật và biên nhận L-10](governance/LAWS.md) và [hàng đợi #148](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/issues/148). Tại nền `9ba9fa1e` ngày 21/12/2026, đối chiếu [#210/7902547249](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/pull/210#issuecomment-7902547249) và [#211/7913535983](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/pull/211#issuecomment-7913535983) trước khi giao việc. Điều khoản có điều kiện đã được duyệt, chưa có lệnh kích hoạt trên #148 tại mốc này. Giữ ADR-0050 `WAIT_CUSTODIAN / NO_BUILD`. Hai quyết định cho 161 chưa cấp quyền sửa hay thử. Giữ nghĩa vụ Q03/Q04, Q4 chỉ bảo quản, giới hạn nguồn Q05 và mọi STOP. Kiểm tra thay đổi sau mốc này trên main, PR và #148. Không suy quyền thực thi từ việc gộp thiết kế hoặc các mốc lịch sử bên dưới.

**Đích Giai đoạn 1.** Đọc [ARCHITECTURE A.0](architecture/ARCHITECTURE.md#a0-đích-giai-đoạn-1), [ADR-0070](architecture/adr/ADR-0070-mot-ma-that-len-truoc.md) và [ADR-0069](architecture/adr/ADR-0069-dich-giai-doan-1.md) trước khi nhận hay giao việc. Phiếu mã thật (A1, A2, A3) được ưu tiên, bốn gói G2, G3a, G3b, G4 làm song song. Cho tới khi cả hai phần xong hoặc hết hạn riêng của từng phần, việc khác thì chưa làm, trừ lỗi làm hỏng `main` và nghĩa vụ có hạn.

**Phân vai trước khi giao việc.** Đọc [quy tắc xây dựng và vận hành](governance/LAWS.md#phân-vai-xây-dựng-và-vận-hành) và [ADR-0055](architecture/adr/ADR-0055-hai-ai-danh-muc-gia-lap.md). Giai đoạn 1 hiện tại ưu tiên hoàn thiện kiến trúc và phần mềm phân tích với nhiều AI. Chỉ sau khi nghiệm thu năng lực phân tích và đủ điều kiện riêng mới chuyển sang giai đoạn 2. Khi đó chỉ GPT và Claude vận hành danh mục một tỷ đồng giả lập trên cổ phiếu thật theo thời gian thực. Chưa kích hoạt. Không dùng sổ robot cũ hoặc giao AI thứ ba phân xử. Giữ mọi khóa tại A.1 và kiểm lệnh hiện hành trên #148.

### Lịch sử bàn giao — các snapshot theo thời điểm (không phải chỉ mục hiện hành)

<details>
<summary>Hiện mốc 03–12/12/2026 (giữ nguyên văn)</summary>

ADR-0031 đã ACCEPTED theo PR #164 ngày 03/12/2026 (HEAD 8d231d94, merge 3cfbac8b, #148/7384117989). Chiến lược mới được Owner đồng ý tại [#148/7417876909](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/issues/148#issuecomment-7417876909). [ADR-0032](architecture/adr/ADR-0032-tich-hop-synthetic-theo-hop-dong.md) **ACCEPTED về thiết kế** qua #166; giữ tách BUILD/INTEGRATE/RELEASE/ECONOMIC_VALIDATION và lệnh slot #148 riêng. Giữ Q11 PARKED, Q12 REVIEW_CLOSED và full Q05–Q10 PARKED. Không mở REAL/tiền/API hoặc kiến trúc song song. Ưu tiên chu trình đầu cuối, đối chứng đơn giản, giữ failure và bài học; không nâng trạng thái chỉ vì có thiết kế.

**Bàn giao kiến trúc cơ bản theo phần khả dụng (08/12/2026):** ADR-0032–0038 đã có hiệu lực qua các PR #166/#168/#169/#170/#173/#174/#176; chỉ chấp thuận thiết kế/phạm vi, không đồng nghĩa tích hợp hay hiệu quả đầu tư. Chỉ đạo Owner và phạm vi bàn giao: [#148/7508709643](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/issues/148#issuecomment-7508709643). Dùng trực tiếp hai lát cắt native đã gộp #162/#163, không ghép miền `SYNTH_ISS3` với `SYNTH_STEEL`, không coi chúng là B1–B4 E2E. Hướng dẫn chạy và lưu chứng cứ: `docs/HUONG_DAN_VAN_HANH.md` mục 2.1. Q14 native V0 giữ nguyên 10 PASS / 2 FAIL / 0 NOT_RUN, PARKED_FROZEN, original gate CLOSED theo #148/7508572939; không mở lại ứng viên hoặc hạ cổng. Các phần chưa đạt giữ trạng thái/chờ điều kiện. Giữ mọi khóa REAL, execution, kinh tế, Ledger và legacy.

**Kiến trúc mở, hoàn thành theo phiên bản (09/12/2026):** áp dụng mục “Chốt từng phiên bản kiến trúc, mở đường tiến hóa có kiểm soát” trong `architecture/ARCHITECTURE.md` và [#148/7541027465](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/issues/148#issuecomment-7541027465). Kế thừa baseline đã đạt, giữ phần chưa đạt có điều kiện mở rõ; ý tưởng mới ghi vào Q-ID phù hợp, không biến thành công việc vô hạn hoặc quyền tự nâng cấp. Thay đổi qua hợp đồng có phiên bản, bằng chứng, ADR nếu đổi phạm vi, kiểm độc lập/rollback/Owner merge hiện hành. #178 M1 đã gộp scoped, #179/#180 có hiệu lực thiết kế, M2-C WHOLE_SLOT_STOP ([#148/7540921536](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/issues/148#issuecomment-7540921536)); không cứu slot hoặc mở REAL. Không coi phần bàn giao hiện tại là kiến trúc đầy đủ đã nghiệm thu.

**Đồng bộ Q02 — 10/12/2026:** ADR-0039 (#180, `0a2b0dc5`), ADR-0040 (#179, `492b9137`) và ADR-0041 (#184, `3af443f7`) đã được Owner gộp về thiết kế/phạm vi. #183 DATE-Q05 (`0c00b714`) đã gộp đúng phạm vi kỹ thuật synthetic. Q07 V4 `d72ca2a2`: SLOT_CLOSED / PARKED_NOT_ACCEPTED, kết quả public gốc 20/21, N03 FAIL do lỗi công cụ đo; N10/N17 có giới hạn đo, holdout chưa chạy. Không sửa runner hoặc mở lại slot; V3 main còn nguyên. Q06 SR1 chỉ chuẩn bị public precode trên V3, reader adoption chưa được cấp. Q12 typed handoff STOP_EVIDENCE_INSUFFICIENT, Q13 BLOCKED_NO_ACCEPTED_DVP_SOURCE; giữ Q14 native V0, B1 STOP, M2-C STOP, REAL/PIT BLOCKED, Q15 NOT_RUN, Q16 NO_RELEASE, economic_edge NOT_VALIDATED. [Điều phối và giới hạn hiện hành](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/issues/148#issuecomment-7571136336). Không nâng năng lực, không đổi các khóa hay cấp BUILD/SEAL từ đồng bộ này.

**Q06 SR1 (lịch sử trước merge):** ADR-0042 từng là đề xuất; trạng thái thực tế dưới đây thay mô tả precode cũ.

**Đồng bộ 11/12/2026:** ADR-0042 đã gộp thiết kế qua #186 (merge `6efd3c052a347af3af8d3750943c8985c196f59c`); ứng viên SR1 #187 HEAD `481067b223a14668761a63af7ef49f99c793bb7c` L-09 BLOCKED, slot STOP/FROZEN_UNACCEPTED, không reader adoption, không rerun/reseal ([phân xử](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/issues/148#issuecomment-7595883523)). Lỗi CASH_LINK cùng tài liệu có tác động eligibility synthetic trên main đã được thực thi xác nhận ([chứng cứ](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/issues/148#issuecomment-7595972473)); NCI omission có tác động định giá diagnostic, chưa thử PaperDesk ([chứng cứ](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/issues/148#issuecomment-7596967699)). Owner chốt hướng một kiến trúc tinh giản, AI trực tiếp + native đúng phạm vi, ưu tiên bảo trì lỗi thực nghiệm, một issuer đầu cuối rồi thích nghi/hậu kiểm ([hàng đợi](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/issues/148#issuecomment-7596765800)). Không tự mở các slot/engine chưa đạt; không thay quyền/gate. [ADR-0043](architecture/adr/ADR-0043-bao-tri-cash-link-native.md) đã triển khai đúng phạm vi #189.

**Cập nhật sau #189 (11/12/2026, lịch sử — trạng thái hiện hành ở đoạn kế tiếp):** ADR-0043 CASH_LINK cùng tài liệu đã gộp đúng tree nghiệm thu (`9ea560f6`), public28/28, holdout16/16, rollback10/10, CI/L-09 premerge xanh; CI main job149922043631 PENDING tại thời điểm soạn; chưa cấp BUILD cho tới SUCCESS. P1-C REOPEN_FEASIBILITY_CONFIRMED_SCOPED trên bản capture mới, không phải production durability. Giữ XREPORT/NCI/B03/reader ngoài scope, mọi STOP cũ và quyền an toàn. [Phân xử #148/7618077072](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/issues/148#issuecomment-7618077072). [ADR-0044](architecture/adr/ADR-0044-mot-issuer-nen-kinh-te-va-bien-luu-giu.md) PROPOSED DESIGN ONLY: một producer U nhất quán → Q07 + typed custody/fresh-process replay; O1/O2/O3, một issuer synthetic mới preregistered, không mở slot cũ, chưa PRECODE/SEAL/BUILD.

**Bản đồ vận hành hiện hành — đồng bộ Q02 12/12/2026 (main `a2a40a64`, tree `622012e6`, Tests run48851259599 SUCCESS):** đoạn này thay các chỉ dẫn cũ “CI main #189 PENDING”, “ADR-0044 PROPOSED” và hướng P2 ở các đoạn lịch sử phía trên. Dòng trạng thái PROPOSED trong tệp ADR-0044/0045, chỉ mục ADR và ARCHITECTURE là văn bản soạn trước merge; nội dung thiết kế không đổi. (1) **Baseline dùng được trong phạm vi đã nghiệm thu:** hai miền native độc lập #162/#163 (không ghép), M1 #178, DATE-Q05 #183, CASH_LINK #189 (CI main job149922043631 SUCCESS), L-03 ingest #191; AI suy luận trực tiếp + native đúng hợp đồng. Không phải B1–B4 đầy đủ hay đường kinh tế một issuer. (2) **ADR-0044** gộp thiết kế qua #190 (`aad93fd0`): P2-A STOP_BEFORE_BUILD, slot đã đóng, không retry/cứu ([#148/7621902965](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/issues/148#issuecomment-7621902965)); P2-B/P3 WAIT tiền đề được chấp nhận; U độc lập NO_NEW_CODE, chỉ dùng chẩn đoán điểm ([#7629609532](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/issues/148#issuecomment-7629609532)); D1 chưa sẵn sàng, Hội đồng 01 đã đóng ([#7630338651](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/issues/148#issuecomment-7630338651)). (3) **#191** gộp scoped (`2fa04795`): sửa cơ chế chặn tại biên ghi RSS, lịch `daily_cycle` tự nhiên đầu tiên sau #191 (run48920457956, schedule trên `a2a40a64`) SUCCESS và ghi `b0d59e9`, sau ba lần FAILURE trên base cũ `c7bcb3de`; một lần quan sát, chưa được điều phối kiểm nhận, không bảo đảm các chu kỳ sau; tiếp tục chỉ quan sát lịch tự nhiên, không dispatch/rerun ([#7628247658](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/issues/148#issuecomment-7628247658)). (4) **ADR-0045** gộp thiết kế qua #192 (`a2a40a64`, L-06 sửa hữu hạn): thiết kế có hiệu lực, chưa có `research/prospective_q4_2026_registration.md`, chưa đăng ký, kích hoạt hay gọi ghế dự báo. R1 chỉ ACCEPTED_SCOPED synthetic ([#7632422245](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/issues/148#issuecomment-7632422245)); thu nguồn theo báo cáo của custodian ([#7642221512](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/issues/148#issuecomment-7642221512)) chưa phải admitted/registered/activated. Cutoff C 23/12/2026 23:59:59+07, hạn cứng trước 31/12/2026 00:00+07; không đủ khóa thì STOP mùa, không gia hạn. Đây không phải Q15, M4/M5 hay lợi thế đầu tư. (5) **Giữ nguyên:** Q07 V4/SR1/B1/M2-C STOP, Q12 STOP, Q13 BLOCKED, Q14 V0 CLOSED, NL09 #153 PARKED; năm draft frozen #165/#167/#172/#175/#187 không phải dependency; Q05 REAL/PIT BLOCKED (yêu cầu nhà cung cấp chờ Owner quyết, [#7461122023](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/issues/148#issuecomment-7461122023)); Q04 F37–42 20/12 và NL07 trước 31/12; Q02 scorecard STALE; Q15 NOT_RUN, Q16 NO_RELEASE, economic_edge NOT_VALIDATED, deployment_level 0, số lượng thực thi 0, mọi cờ quyền false. Phân công hiện hành đọc tại [#148/7642293827](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/issues/148#issuecomment-7642293827); không sao chép hàng đợi, không mở engine/Q-ID mới. Đồng bộ này không nâng năng lực, không đổi gate hay quyền.

</details>

### Mệnh lệnh tổ chức còn hiệu lực

**Điều phối song song GPT1/GPT2:** áp dụng mệnh lệnh thường trực trong mục Mệnh lệnh thực thi của `governance/LAWS.md` ([#148/7442999832](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/issues/148#issuecomment-7442999832)). Mỗi lần khởi động, bàn giao hoặc đường găng bận/chờ, rà việc đủ điều kiện và chủ động phân công hai ghế GPT-6.2 các đầu ra độc lập có ích; không làm lại việc đã đóng, không lấp ghế, không trùng writer hoặc thay L-09/holdout, không mở năng lực ngoài kế hoạch. Khi không có việc có ích, standby có lý do. Giữ nguyên pin, cổng, ngân sách và quyền Owner.

**Tổ chức đa đội chuyên môn, thi công đồng thời:** thực hiện mệnh lệnh thường trực ngày 09/12/2026 trong `governance/LAWS.md` ([#148/7545382851](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/issues/148#issuecomment-7545382851)). Tổng kiến trúc sư khai thác các ghế AI hiện có theo chuyên môn, chủ động giao nhiều phần độc lập cùng lúc theo ADR-0032/0037/0038; mỗi đội chịu trách nhiệm đầu ra hữu hạn và hợp đồng biên đã khóa, không chờ các phần không phải phụ thuộc thật. Kiểm tương thích sớm, tích hợp tăng dần thành một hệ thống duy nhất; giữ một writer mỗi phạm vi, mọi cổng, pin, quyền và kiểm định độc lập hiện hành.

Áp dụng cho Tổng kiến trúc sư trưởng, mọi ghế AI, mọi phiên và mọi lệnh giao việc. Kế thừa sáu mệnh lệnh Khám phá, Đột phá, Kiểm chứng, Sửa sai, Tiến hóa, Thực thi và nguyên tắc sáng tạo trung thành với sự thật. Không thay L-01–L-10, ADR hiện hành, các nghĩa vụ lịch sử, quyền Owner merge hoặc bất kỳ khóa an toàn nào.

## 1. Mục tiêu, quyền làm việc và trạng thái

Dự án xây khả năng hỗ trợ lựa chọn cổ phiếu, tính giá trị theo kịch bản và đưa ra quyết định mua, bán hoặc chờ có điều kiện. Mục tiêu tốt hơn việc dùng một AI độc lập phải được đo bằng đối chứng có dữ kiện và ngân sách tương xứng; chưa có bằng chứng để tuyên bố đạt mục tiêu, lợi nhuận vượt thị trường hay tính mới toàn cầu.

**Sửa đổi ADR-0030, 30/11/2026:** Owner đã ủy quyền thiết kế, thi công và sửa luật để thực hiện mục tiêu này. Được làm các việc thuận nghịch trong phạm vi trên nhánh phát triển, không hỏi lại từng bước đã được giao. Bản sửa quản trị **ACCEPTED** theo [PR #147](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/pull/147), Gemini (Google) GỘP ĐƯỢC đúng `5f7597acbba12c269ee2376b303ebe1772cbadb7`, [CI 46453369633](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/actions/runs/46453369633), [L-09 46458327205](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/actions/runs/46458327205), Owner gộp 23:08 VN 30/11/2026, main `6e1e46eccb180e296d9c85c6d19ddade00b790ef`. Mỗi PR mới vẫn cần review đúng HEAD và Owner gộp.

Làn mới `decision_support` có nhãn **IMPLEMENTED_NOT_VALIDATED**: mã và kiểm thử cơ bản không chứng minh kỹ năng đầu tư. Mọi công tắc giao dịch thật, tự chi tiền/API và khuyến nghị công khai tiếp tục đóng. Owner quyết định việc sử dụng vốn thật và tự đặt lệnh; dữ liệu riêng không vào kho.

## 2. Chọn đúng làn trước khi làm

| Làn | Làm gì | Quy tắc bắt buộc |
|---|---|---|
| `decision_support` — ADR-0030 | Dữ kiện có kiểu, kịch bản giá trị, truyền dẫn kinh tế, rà soát/áp dụng bài học sách và quyết định giấy có cổng rủi ro | `governance/DECISION_POLICY.yaml`, L-02 sửa đổi, đầu ra riêng có phiên bản, nguồn, giả định và mức kiểm chứng; chưa có benchmark tiến chứng minh ưu thế |
| Hồ sơ cũ — ADR-0020–0029 | Hồ sơ mã, phiếu máy, niêm phong, hậu kiểm; phiếu ý kiến bên ngoài và phiếu sự cố đúng mẫu | `docs/QUY_TRINH_HO_SO_MA.md`, `tools/hoso/` và các ADR tương ứng giữ nguyên; Mục 8 cũ vẫn chưa có định giá/hành động |
| Ledger/A–B đã khóa | Nhận, phân định và chấm các câu hỏi theo giao thức hiện có | Không sửa sổ, câu hỏi, prompt B, thời điểm, dấu nhận, ngưỡng hay cách chấm để phục vụ làn mới |

Cổng năm điều kiện của ADR-0026 tiếp tục áp dụng cho các hồ sơ đã khóa. Nó không được coi là đã mở, cũng không còn là lệnh cấm xây làn mới đã được Owner giao. Đầu ra của `decision_support` không tự có phiếu ĐẠT của hồ sơ cũ và không tự được ghi vào Ledger.

Hồ sơ thật, tài liệu có giới hạn quyền sử dụng, số liệu/vị thế riêng và kết quả cho mã thật ở nơi riêng được phép. Kho công khai dùng ví dụ tổng hợp đã ghi rõ, không phát hành khuyến nghị thật dưới nhãn demo.

## Thứ tự đọc bắt buộc

1. `governance/LAWS.md`; `architecture/adr/ADR-0030-nang-luc-quyet-dinh-dau-tu.md` để biết ủy quyền, phần thay thế đã có hiệu lực và các giới hạn giữ nguyên.
2. `architecture/ARCHITECTURE.md` — bản hợp nhất duy nhất. Đọc A.1 CURRENT cho bảng Q01–Q18 và điều kiện tiếp tục; phần lịch sử không phải lệnh mới. Không tạo bản kiến trúc song song.
3. `governance/DECISION_POLICY.yaml`, `governance/SAFETY_STATE.yaml`, `governance/GATES.md`, `governance/DATA_SOURCES.yaml`. Không tự mở tiền/API, bỏ gate hay đổi nguồn có quyền hạn chế.
4. Việc chạm hồ sơ cũ: ADR-0019/0020, `docs/QUY_TRINH_HO_SO_MA.md`, rồi ADR-0021–0029 liên quan. Không chỉnh mẫu hoặc công cụ để đổi nghĩa một bản đã niêm phong.
5. Việc chạm dự báo/đo lường cũ: giao thức và Ledger là nguồn có thẩm quyền. `reports/scorecard.json` chỉ là dẫn xuất; kiểm `freshness` hoặc chạy `python tools/validate.py`. STALE/ABSENT không được dùng kết luận; INVALID phải dừng. Không tự điền số scorecard.
6. `state/PROJECT_STATE.yaml` và log kiểm thử để biết trạng thái triển khai thực tế; không suy năng lực từ tên tệp hay bản mô tả. Khi khác mã/sổ có nguồn, báo rõ sự lệch.
7. `docs/HUONG_DAN_VAN_HANH.md`, `docs/CHI_DAN_PROJECT.md`; `architecture/adr/README.md` để tra đúng phạm vi ADR.

## 4. Quy tắc cho làn quyết định

- Dùng kiến thức nền để đặt giả thuyết; không xây lại bài học phổ thông chỉ nhằm tăng số ghi chú. Bài học sách phải có cấp nguồn, điều kiện dùng, phản ví dụ và liên hệ tới dữ kiện cụ thể. NHỚ không tự thành CÓ TRANG hay bằng chứng hiệu quả.
- Số tính bằng mã. Phân biệt dữ kiện đã kiểm, suy luận, giả định và chưa biết. Dữ kiện cần đúng chủ thể, chỉ tiêu, kỳ, đơn vị, phạm vi, nguồn và thời điểm. Kiểm cấu trúc không thay kiểm nghĩa.
- Mô hình truyền dẫn là kịch bản kinh tế có giả định; không gọi là quan hệ nhân quả đã chứng minh. Giá trị theo kịch bản không phải giá chắc chắn. Kỳ vọng hàm ý từ giá có thể có nhiều lời giải.
- Mỗi quyết định giấy phải có thời điểm, kỳ hạn/hạn dùng, điều kiện áp dụng, lý do, điều kiện bác bỏ và kết quả cổng rủi ro. Dữ liệu thiếu/sai/lỗi thời hoặc rủi ro chặn phải ưu tiên hơn đề xuất hấp dẫn.
- Phân biệt bản demo tổng hợp, kiểm thử kỹ thuật, nghiên cứu quá khứ và phép thử tiến. Không gọi bất kỳ loại nào là lợi thế đầu tư khi chưa có phép đo phù hợp.
- Tác tử cùng nhà cung cấp được chia việc và review nội bộ, không được gọi là reviewer khác hãng. Nhiều ghế cùng ý không phải nhiều chứng cứ độc lập. Review L-09 trước merge vẫn cần người chấm khác nhà cung cấp thực sự tham gia, gắn đúng SHA.

## 5. Các thứ tiếp tục bị khóa

| Thứ | Giới hạn |
|---|---|
| `engine/`, `research/` — máy nghiên cứu giá cũ | `research.trials_per_cycle = 0`; không chạy tay để vượt khóa; không sửa sổ thử |
| Đường engine ghi dự báo | `ledger.engine_forecasts = closed`; làn mới không được dùng làm đường vòng ghi Ledger |
| FWD-001, thang vốn, `paper/` của robot cũ | Không hồi sinh; không dùng kết quả cũ làm bằng chứng làn mới; không sửa lịch sử |
| Media, lệnh thật, API trả phí | Đóng; ADR-0030 không mở quyền này |
| Kiến trúc lưu trữ, hội đồng tác tử cũ, học viện tự nâng cấp | Chỉ tra cứu; không tự hồi sinh hoặc nâng `competency_map` |
| Bản quy tắc/vốn/vị thế thật của Owner | Ngoài kho; không lấy nội dung riêng để tạo ví dụ công khai |

Robot ops giữ kho giá theo phạm vi hiện có; giá vẫn có yêu cầu quyền sử dụng, nguồn gốc và thời điểm khi đưa vào phân tích. Sàn Zero giữ phạm vi tách biệt theo ADR-0019; không coi thành tích mô phỏng của nó là bằng chứng cho mã thật.

## 6. Làm việc và giao sản phẩm

Thực hiện việc đã được giao, kiểm trực tiếp và báo rõ phần đã làm, lỗi còn mở, kiểm thử đã chạy và mức bằng chứng. Có quyền soạn sửa luật theo ủy quyền hiện tại; không có quyền bịa chấp thuận, ký thay reviewer, sửa `SAFETY_STATE.yaml`, thay ruleset hoặc sửa tay lịch sử các sổ.

Thay đổi repo đi qua PR và các cổng hiện có; Owner gộp `main`. Bộ quét khuyến nghị trong `reports/`, `media/`, `ledger/` vẫn áp dụng cho các làn đó. Không tắt test/đổi nhãn để né phạm vi. Hỏng công cụ thì sửa trong thay đổi có kiểm thử; không sửa công cụ trong lúc chấm lại một hồ sơ đã khóa để có kết quả thuận lợi.

**CLI giấy:** `python -m decision_support --demo` chạy ví dụ tổng hợp. `python -m decision_support --case /PRIVATE/case.json` nhận trường hợp riêng; có thể dùng `--evaluated-at` với dấu thời gian có múi giờ. Kết quả ra stdout; không ghi Ledger, không đặt lệnh. Mẫu đầu vào ở `examples/decision_case.synthetic.json`. Chưa có bộ dữ liệu thị trường theo thời điểm, kho sách kiểm toàn văn hay phép so tiến được kiểm chứng chỉ từ việc CLI chạy được.

**Gói review khác nhà cung cấp:** ghim HEAD và chứng cứ theo `docs/GEMINI_REVIEW_PACKET.md`. Nếu yêu cầu review PDF, người chấm phải thật sự mở bản PDF trước khi ký `pdf_check`; chỉ đọc Markdown không đủ. Chưa có review thì ghi PENDING và chuẩn bị gói cụ thể, không tự nhận đã được chấm.

Các lệnh hồ sơ cũ (`hậu kiểm theo sự kiện`, `đã đọc`, `ý kiến bên ngoài`, `soát sự cố`) tiếp tục làm theo ADR-0024/0026/0028/0029 tương ứng. Lệnh xây năng lực mới theo ADR-0030 không tự sửa nội dung hoặc thành tích đã khóa của chúng.
