# TRUNG TÂM TÀI CHÍNH

**Financial Intelligence & Media Factory — mở rộng hỗ trợ quyết định theo ADR-0030 (30/11/2026).**

Mục tiêu: dùng năng lực sẵn có của AI cùng dữ liệu đúng thời điểm, công cụ tính, kinh nghiệm có điều kiện và hậu kiểm để cải thiện việc nghiên cứu và ra quyết định đầu tư. Ưu thế so với AI độc lập và hiệu quả đầu tư là hai giả thuyết cần đo; dự án chưa tuyên bố đã đạt.

ADR-0030 **ACCEPTED** theo [PR #147](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/pull/147), Gemini (Google) GỘP ĐƯỢC đúng `5f7597acbba12c269ee2376b303ebe1772cbadb7`, [CI 46453369633](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/actions/runs/46453369633), [L-09 46458327205](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/actions/runs/46458327205), Owner gộp 23:08 VN 30/11/2026, main `6e1e46eccb180e296d9c85c6d19ddade00b790ef`. Một bản kiến trúc duy nhất ở [ARCHITECTURE.md](architecture/ARCHITECTURE.md). Mọi AI làm việc đọc [BOOT.md](BOOT.md).

ADR-0031 **ACCEPTED** qua #164 (HEAD 8d231d94, merge 3cfbac8b); ADR-0032–0038 đã ACCEPTED về thiết kế theo [chỉ mục ADR](architecture/adr/README.md), không phải nghiệm thu Q11–Q14/B1–B4. **Bàn giao kiến trúc cơ bản theo phần khả dụng (08/12/2026):** ADR-0032–0038 đã có hiệu lực qua các PR #166/#168/#169/#170/#173/#174/#176; chỉ chấp thuận thiết kế/phạm vi, không đồng nghĩa tích hợp hay hiệu quả đầu tư. Chỉ đạo Owner và phạm vi bàn giao: [#148/7508709643](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/issues/148#issuecomment-7508709643). Dùng trực tiếp hai lát cắt native đã gộp #162/#163, không ghép miền `SYNTH_ISS3` với `SYNTH_STEEL`, không coi chúng là B1–B4 E2E. Hướng dẫn chạy và lưu chứng cứ: `docs/HUONG_DAN_VAN_HANH.md` mục 2.1. Q14 native V0 giữ nguyên 10 PASS / 2 FAIL / 0 NOT_RUN, PARKED_FROZEN, original gate CLOSED theo #148/7508572939; không mở lại ứng viên hoặc hạ cổng. Các phần chưa đạt giữ trạng thái/chờ điều kiện. Giữ mọi khóa REAL, execution, kinh tế, Ledger và legacy.

**Đồng bộ Q02 — 10/12/2026:** ADR-0039 (#180, `0a2b0dc5`), ADR-0040 (#179, `492b9137`) và ADR-0041 (#184, `3af443f7`) đã được Owner gộp về thiết kế/phạm vi. #183 DATE-Q05 (`0c00b714`) đã gộp đúng phạm vi kỹ thuật synthetic. Q07 V4 `d72ca2a2`: SLOT_CLOSED / PARKED_NOT_ACCEPTED, kết quả public gốc 20/21, N03 FAIL do lỗi công cụ đo; N10/N17 có giới hạn đo, holdout chưa chạy. Không sửa runner hoặc mở lại slot; V3 main còn nguyên. Q06 SR1 chỉ chuẩn bị public precode trên V3, reader adoption chưa được cấp. Q12 typed handoff STOP_EVIDENCE_INSUFFICIENT, Q13 BLOCKED_NO_ACCEPTED_DVP_SOURCE; giữ Q14 native V0, B1 STOP, M2-C STOP, REAL/PIT BLOCKED, Q15 NOT_RUN, Q16 NO_RELEASE, economic_edge NOT_VALIDATED. [Điều phối và giới hạn hiện hành](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/issues/148#issuecomment-7571136336). Không nâng năng lực, không đổi các khóa hay cấp BUILD/SEAL từ đồng bộ này.

**Đồng bộ 11/12/2026:** ADR-0042 đã gộp thiết kế qua #186 (merge `6efd3c052a347af3af8d3750943c8985c196f59c`); ứng viên SR1 #187 HEAD `481067b223a14668761a63af7ef49f99c793bb7c` L-09 BLOCKED, slot STOP/FROZEN_UNACCEPTED, không reader adoption, không rerun/reseal ([phân xử](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/issues/148#issuecomment-7595883523)). Lỗi CASH_LINK cùng tài liệu có tác động eligibility synthetic trên main đã được thực thi xác nhận ([chứng cứ](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/issues/148#issuecomment-7595972473)); NCI omission có tác động định giá diagnostic, chưa thử PaperDesk ([chứng cứ](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/issues/148#issuecomment-7596967699)). Owner chốt hướng một kiến trúc tinh giản, AI trực tiếp + native đúng phạm vi, ưu tiên bảo trì lỗi thực nghiệm, một issuer đầu cuối rồi thích nghi/hậu kiểm ([hàng đợi](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/issues/148#issuecomment-7596765800)). Không tự mở các slot/engine chưa đạt; không thay quyền/gate. [ADR-0043](architecture/adr/ADR-0043-bao-tri-cash-link-native.md) đã triển khai đúng phạm vi #189.

**Cập nhật sau #189 (11/12/2026, lịch sử — trạng thái hiện hành ở đoạn kế tiếp):** ADR-0043 CASH_LINK cùng tài liệu đã gộp đúng tree nghiệm thu (`9ea560f6`), public28/28, holdout16/16, rollback10/10, CI/L-09 premerge xanh; CI main job149922043631 PENDING tại thời điểm soạn; chưa cấp BUILD cho tới SUCCESS. P1-C REOPEN_FEASIBILITY_CONFIRMED_SCOPED trên bản capture mới, không phải production durability. Giữ XREPORT/NCI/B03/reader ngoài scope, mọi STOP cũ và quyền an toàn. [Phân xử #148/7618077072](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/issues/148#issuecomment-7618077072). [ADR-0044](architecture/adr/ADR-0044-mot-issuer-nen-kinh-te-va-bien-luu-giu.md) PROPOSED DESIGN ONLY: một producer U nhất quán → Q07 + typed custody/fresh-process replay; O1/O2/O3, một issuer synthetic mới preregistered, không mở slot cũ, chưa PRECODE/SEAL/BUILD.

**Bản đồ vận hành ngày 21/12/2026** · Đọc [A.1 CURRENT Q01–Q18](architecture/ARCHITECTURE.md), [chỉ mục ADR](architecture/adr/README.md), [luật](governance/LAWS.md) và [hàng đợi #148](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/issues/148). Mốc đối chiếu là [9ba9fa1e](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/commit/9ba9fa1e477d74a697ae75ce01c97d382b11d09f). Hai miền giả lập #162 và #163 vẫn độc lập. Các thiết kế bảo trì đã gộp đến #211 chưa cấp lệnh thi công. Quyết định riêng ở [#210/7902547249](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/pull/210#issuecomment-7902547249) và [#211/7913535983](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/pull/211#issuecomment-7913535983) chỉ có hiệu lực trong phạm vi đã ghi. Q05 REAL/PIT BLOCKED, Q15 NOT_RUN, Q16 NO_RELEASE, economic_edge NOT_VALIDATED. Các mốc cũ chỉ để truy lịch sử.

**Snapshot lịch sử — đồng bộ Q02 12/12/2026 (main `a2a40a64`, tree `622012e6`, Tests run48851259599 SUCCESS):** đoạn này thay các chỉ dẫn cũ “CI main #189 PENDING”, “ADR-0044 PROPOSED” và hướng P2 ở các đoạn lịch sử phía trên. Dòng trạng thái PROPOSED trong tệp ADR-0044/0045, chỉ mục ADR và ARCHITECTURE là văn bản soạn trước merge; nội dung thiết kế không đổi. (1) **Baseline dùng được trong phạm vi đã nghiệm thu:** hai miền native độc lập #162/#163 (không ghép), M1 #178, DATE-Q05 #183, CASH_LINK #189 (CI main job149922043631 SUCCESS), L-03 ingest #191; AI suy luận trực tiếp + native đúng hợp đồng. Không phải B1–B4 đầy đủ hay đường kinh tế một issuer. (2) **ADR-0044** gộp thiết kế qua #190 (`aad93fd0`): P2-A STOP_BEFORE_BUILD, slot đã đóng, không retry/cứu ([#148/7621902965](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/issues/148#issuecomment-7621902965)); P2-B/P3 WAIT tiền đề được chấp nhận; U độc lập NO_NEW_CODE, chỉ dùng chẩn đoán điểm ([#7629609532](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/issues/148#issuecomment-7629609532)); D1 chưa sẵn sàng, Hội đồng 01 đã đóng ([#7630338651](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/issues/148#issuecomment-7630338651)). (3) **#191** gộp scoped (`2fa04795`): sửa cơ chế chặn tại biên ghi RSS, lịch `daily_cycle` tự nhiên đầu tiên sau #191 (run48920457956, schedule trên `a2a40a64`) SUCCESS và ghi `b0d59e9`, sau ba lần FAILURE trên base cũ `c7bcb3de`; một lần quan sát, chưa được điều phối kiểm nhận, không bảo đảm các chu kỳ sau; tiếp tục chỉ quan sát lịch tự nhiên, không dispatch/rerun ([#7628247658](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/issues/148#issuecomment-7628247658)). (4) **ADR-0045** gộp thiết kế qua #192 (`a2a40a64`, L-06 sửa hữu hạn): thiết kế có hiệu lực, chưa có `research/prospective_q4_2026_registration.md`, chưa đăng ký, kích hoạt hay gọi ghế dự báo. R1 chỉ ACCEPTED_SCOPED synthetic ([#7632422245](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/issues/148#issuecomment-7632422245)); thu nguồn theo báo cáo của custodian ([#7642221512](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/issues/148#issuecomment-7642221512)) chưa phải admitted/registered/activated. Cutoff C 23/12/2026 23:59:59+07, hạn cứng trước 31/12/2026 00:00+07; không đủ khóa thì STOP mùa, không gia hạn. Đây không phải Q15, M4/M5 hay lợi thế đầu tư. (5) **Giữ nguyên:** Q07 V4/SR1/B1/M2-C STOP, Q12 STOP, Q13 BLOCKED, Q14 V0 CLOSED, NL09 #153 PARKED; năm draft frozen #165/#167/#172/#175/#187 không phải dependency; Q05 REAL/PIT BLOCKED (yêu cầu nhà cung cấp chờ Owner quyết, [#7461122023](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/issues/148#issuecomment-7461122023)); Q04 F37–42 20/12 và NL07 trước 31/12; Q02 scorecard STALE; Q15 NOT_RUN, Q16 NO_RELEASE, economic_edge NOT_VALIDATED, deployment_level 0, số lượng thực thi 0, mọi cờ quyền false. Phân công hiện hành đọc tại [#148/7642293827](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/issues/148#issuecomment-7642293827); không sao chép hàng đợi, không mở engine/Q-ID mới. Đồng bộ này không nâng năng lực, không đổi gate hay quyền.

**Hai giai đoạn theo [ADR-0055](architecture/adr/ADR-0055-hai-ai-danh-muc-gia-lap.md).** Giai đoạn 1 tập trung hoàn thiện kiến trúc và chứng minh phần mềm phân tích được từ dữ kiện đến quyết định. Nhiều AI có thể tham gia xây dựng. Giai đoạn 2 chỉ mở sau nghiệm thu kỹ thuật và đủ quyền riêng. Chỉ GPT và Claude vận hành một danh mục 1.000.000.000 đồng giả lập trên cổ phiếu thật theo thời gian thực. Phần mềm kiểm và ghi sổ. Chủ sở hữu nhận phiếu riêng. [Phạm vi và giới hạn](architecture/ARCHITECTURE.md#b7-hai-ai-vận-hành-danh-mục-giả-lập). Chưa mở dữ liệu thật, vận hành danh mục mới, đo hiệu quả hoặc lệnh thật.

## Trạng thái có thể kiểm

| Thành phần | Hiện trạng |
|---|---|
| Hồ sơ mã và phiếu máy | Quy trình cũ tiếp tục; kiểm nguồn/số và niêm phong; máy chưa bảo đảm mọi ý nghĩa kế toán |
| Làn `decision_support` | Có mã và kiểm thử trên ví dụ tổng hợp; **chưa kiểm chứng hiệu quả đầu tư** |
| Q05→Q07 | #162 synthetic có phạm vi, bảo trì #183/#189/#199 scoped, không có adapter REAL đã xác minh |
| Q08→Q10 | #163 synthetic diagnostic, chưa tích hợp toàn chuỗi |
| Q11/Q12/Q13/Q14/full Q05–Q10 | Draft hoặc nguyên mẫu PARKED/NOT_ACCEPTED; Q14 native V0 10/12, giữ nguyên gate CLOSED; không phải release |
| Sổ kinh nghiệm | 56 bài học, toàn bộ NHỚ, 0 CÓ TRANG; 38 tên sách được nhắc không phải 38 sách đã đọc |
| Vĩ mô | Có bảng phơi nhiễm ADR-0023; mới thêm tính kịch bản tuyến tính với độ trễ/đơn vị; hệ số vẫn là giả định |
| Định giá | FCFF DCF phạm vi hẹp và mặt giả định tăng trưởng hàm ý từ giá; chưa có pipeline định giá doanh nghiệp thật tự động |
| Quyết định | Mua/chờ/giữ/giảm/thoát/cần kiểm tra có điều kiện, kiểm dữ liệu và một số giới hạn danh mục |
| Engine giá cũ | Không mở lượt thử mới; cấu hình 0, policy và điểm ghi registry chặn đường chạy tay |
| Lợi thế so AI độc lập | Có giao thức thiết kế; chưa có kết quả đối chứng mới |
| Lệnh thật, tự chi tiền, công bố khuyến nghị | Không có quyền hoặc tích hợp được mở trong gói này |

## Chạy bản thử ngoại tuyến

**Đường phân tích native đã gộp #163 (SYNTH_STEEL, chỉ chẩn đoán):**

```bash
python -B -m decision_support.q08q10_slice --demo
```

Thẻ `DIAGNOSTIC_ONLY` hoặc `BLOCKED` có pin/giới hạn, không có quyền hành động. Đường Q05/Q07 #162 (`SYNTH_ISS3`) và cách replay/hậu kiểm được mô tả riêng tại [hướng dẫn vận hành mục 2.1](docs/HUONG_DAN_VAN_HANH.md). Không nối hai fixture hay dùng output Q09 cấp BUY. CLI dưới đây là demo ADR-0030 riêng, không thay native slices.

```bash
python -m decision_support --demo
python -m tools.experience_audit --summary
```

Demo dùng mã `SYNTH_DEMO` và số liệu giả định, in JSON ra stdout. Nó minh họa sáu trạng thái hành động, DCF, giá mua có điều kiện, độ nhạy kỳ vọng và truyền dẫn cú sốc có độ trễ. Không ghi vào Ledger, không khớp lệnh và không có kết quả đầu tư thật.

Trường hợp riêng dùng cùng cấu trúc [mẫu JSON](examples/decision_case.synthetic.json):

```bash
python -m decision_support --case /PRIVATE/case.json
```

Đầu vào thật không được mang namespace giả định. `REVIEWED` là xác nhận do người chuẩn bị dữ liệu khai; mã kiểm kiểu, kỳ, thời gian, đơn vị và liên kết, chưa tự mở tài liệu để xác minh ý nghĩa. Không đưa case/vị thế/vốn thật lên kho công khai. `--evaluated-at` dành cho replay có dấu thời gian rõ; kết quả replay không được dùng như lệnh hiện tại.

Q05-A: cổng chẩn đoán giá chỉ đọc và vintage ứng viên được xây ở `decision_support/market_evidence.py`, xem [hướng dẫn Q05-A](docs/Q05_A_MARKET_EVIDENCE.md). Trong khi chưa có adapter PIT xác minh nguồn, phiếu mã thật trả NEEDS_REVIEW/BLOCKED; ví dụ tổng hợp và hàm tính giá trị thuần vẫn hoạt động. Không chấp nhận REVIEWED tự khai hoặc volume dương thay chứng cứ.

Schema case v2 (thay bản draft v1): mọi dữ kiện định giá, NAV, tiền khả dụng, số cổ phiếu đang giữ, phơi nhiễm ngành, thanh khoản và cờ giao dịch phải là Fact có khóa chủ thể/phạm vi/nguồn/thời điểm. `portfolio` chỉ chứa `portfolio_id`, `sector_id`; `market_tradable` là Fact số nguyên 0/1. `thesis.evidence_ids` phải phủ toàn bộ Fact được dùng. Độ đúng nghĩa, tính đầy đủ danh mục/sector mapping và thời điểm công bố vẫn do nguồn và người đối chiếu xác nhận; pipeline PIT chưa hoàn thành. Hạn dùng thực tế là min của hạn khai, hạn tuổi quan sát tài chính/thị trường theo lịch địa phương và tuổi mọi snapshot giá/rủi ro theo timestamp khả dụng. Không dùng phiếu BLOCKED làm hành động; số định giá còn in là diagnostic_only.

Định giá đang dùng FCFF hằng năm đã chuẩn hóa, số dư nợ và số cổ phiếu theo ngày riêng, WACC và các giả định nhất quán do người phân tích cung cấp. Cổng quyết định giấy tạm dùng khoảng WACC − tăng trưởng cuối tối thiểu 1 điểm phần trăm và PV terminal tối đa 99% EV; đây là rào chắn kỹ thuật thận trọng, không phải quy luật kinh tế hay tham số đã kiểm định. DCF thuần vẫn tính công thức hợp lệ; kịch bản không ổn định không sinh BUY/HOLD/REDUCE từ giá trị. Equity không dương được ghi riêng dù giá/cổ phần sàn 0. Chưa hỗ trợ tự động ngân hàng, doanh nghiệp có FCFF nền âm, định giá các tài sản ngoài hoạt động phức tạp hay toàn bộ cấu trúc quyền lợi cổ đông.

`proposed_quantity` là ý định mô phỏng thay đổi vị thế. Từ decision_support 0.1.1 (Q05-B1/K4), `simulated_daily_eligible_quantity` là số lượng vượt giới hạn lô/thanh khoản **giả định**; `simulated_market_tradable` là giả định khả năng giao dịch. `daily_executable_quantity=0`, `market_tradable=false`, `execution_available=false`, `live_order_authorized=false` cho mọi phiếu hiện hành; `market_evidence.real_case_authorized=false`. `risk_gate=PASS` trên phiếu tổng hợp không phải quyền giao dịch. Case và định danh tổng hợp phải có namespace `SYNTH_`, nguồn `SYNTHETIC_`, địa chỉ `synthetic:` và review `SYNTHETIC`; đây là kiểm khai báo, không xác minh rằng dữ kiện thực sự giả lập. Không có broker/order API trong package. Không đọc lại phiếu đã xuất với nghĩa mới; trường mới chỉ xuất hiện ở phiên bản này.

## Kiểm tra

```bash
python tools/validate.py
python -m pytest -q tests/test_decision_support.py tests/test_macro_scenarios.py tests/test_experience_audit.py
```

Các test mới được liệt kê trong workflow Tests cùng bộ kiểm hiện hữu. `governance/DECISION_POLICY.yaml` là chính sách làn mới và khóa bổ sung trước khi engine cũ ghi lượt thử. Lượt thử dương cần chính sách hợp lệ cho phép tại gốc mã và, nếu khác, gốc dữ liệu; thiếu một tệp hoặc config dương không mở khóa. Fixture tổng hợp chỉ mở bằng policy tường minh và mock gốc mã trong tiến trình test. Các giao thức Ledger, sổ đã niêm phong, `SAFETY_STATE.yaml` và review gate được giữ nguyên.

## Đọc thiết kế và bằng chứng

- [ADR-0030: phạm vi, luật thay thế và hoàn tác](architecture/adr/ADR-0030-nang-luc-quyet-dinh-dau-tu.md).
- [Kiểm toán kinh nghiệm từ sách](docs/KIEM_TOAN_KINH_NGHIEM_20261130.md).
- [Đối chứng AI và giả thuyết kiến trúc](docs/DOI_CHUNG_AI_VA_GIA_THUYET_KIEN_TRUC.md).
- [Hướng dẫn vận hành](docs/HUONG_DAN_VAN_HANH.md).
- [Trạng thái hiện tại](state/PROJECT_STATE.yaml), [năng lực làn mới](state/DECISION_CAPABILITIES.yaml).

Phần tiếp theo cần bằng chứng riêng: dữ liệu đúng thời điểm và quyền sử dụng; xác minh nghĩa tài liệu; hiệu chỉnh cơ chế vĩ mô; chuyển bài học phù hợp thành ca nghiên cứu; mô phỏng khớp và đối soát; benchmark cùng ngân sách; theo dõi quyết định trước khi sự kiện xảy ra. Không gán các phần đó trạng thái hoàn tất chỉ vì khung phần mềm chạy được.
