# KHÓA hợp đồng G2 · Q07, quyết định có lịch tiền · bản 3/3

Claude (Anthropic) điều phối, 30/12/2026, theo ADR-0069 §3 và phụ lục A, C (`architecture/adr/ADR-0069-dich-giai-doan-1.md`, main `d744c4b`). Doanh nghiệp giả SYNTH_ISS3, không có số thật. Đây là khóa hợp đồng, **chưa phải lệnh viết mã**; lệnh BUILD ra riêng và dẫn bình luận này. Gói này không phụ thuộc G3a, G3b.

**Ai làm.** GPT5 (OpenAI) viết hợp đồng, ca và đáp số. GPT1 (OpenAI) tính riêng từ gói chỉ có đầu vào, không mở đáp số. Claude so bằng máy và phân xử câu chữ. Cả ba không viết mã sản phẩm của gói này.

| Phần | Ca | Kết quả so bằng máy GPT1 với GPT5 |
|---|---:|---|
| Ca có từ bản 1 | 858 | 164.795 trường có ở cả hai bài. 805 ca trùng mọi trường. 52 ca thiếu tiền khác 416 trường, đúng chỗ GPT1 nêu hai cách đọc và ghi cả hai đáp số; phân xử 19:43 ngày 30/12 chọn cách NEEDS_REVIEW, và bản 3 trùng đáp số thứ hai của GPT1 ở cả 52 ca. R65Mb khác một trường `audit.reason`; bản 3 đã ghi thứ tự ưu tiên, N031 và N065 dùng cùng quy tắc ấy so lệch 0 |
| Ca thêm ở bản 2 và lệnh 168 | 30 | 7.465 trường, lệch 0 |
| Ca thêm ở bản 3 cho 12 điểm phân xử | 78 | 13.692 trường, lệch 0 |
| Bốn hồ sơ đăng ký của câu D8 dưới đây | 4 | Hai ghế trả cùng `status`, `reason`, `delta`, `q07` |

Tổng 966 ca, 484 cặp chỉ khác một đầu vào, 86 quy tắc. Ở 858 ca đầu, bài của GPT1 dùng khuôn trường của bản 1, nên những trường chỉ có ở một bên (tên khóa đổi, trường thêm khi thống nhất khuôn) không nằm trong số 164.795, và mốc ngày của dòng tiền ghi theo hai kiểu nên không so. 884 đáp số của bản 2 giữ nguyên từng trường ở bản 3.

## Dấu

Gói `TTC_G2_Q07_V3_CHU_SO_HUU.zip`, 2.951.743 byte, SHA-256 `c4bc9d941c0b78120e78516cdc74f8f318eb79003c605fa659d35b4b251c852e`. `MANIFEST.json` ghi dấu của 29 tệp, đã kiểm khớp đủ.

| Tệp trong gói | Byte | SHA-256 |
|---|---:|---|
| MANIFEST.json | 4.339 | `0eeca2965cb93e8d0f1432b03916540dfa3512ca9c1bb9ce0198f88d792542bb` |
| 01A.md, quy tắc R01 tới R69 | 20.829 | `e3b530bb7255907066cc5d6d073497e8e821761e903dd0dbe1591d58ef6add12` |
| 01B.md, quy tắc R70 tới R86, đường cũ | 34.784 | `2a69edca8b099d89e187ee17c196f97acf9a688ee4d2d27529b323487b335800` |
| 02A.md, giao diện và thứ tự | 29.728 | `99dcc2be723301b5bf095111fda9af723faa34be4d6412e6225341a9a42c970e` |
| 02B.md, biên với Q12 và Q13 | 24.111 | `c19a50878eaab1f96e8bb3da487b180b4701aefc7695cfdd633a16b9da643587` |
| 03_protocol.md, cách dựng và so ca | 37.659 | `5ea2899adcf52f0f8fa9aaec8880ff2df5d3ffa1c1c1abad3cdf752377ceecea` |
| 03_inputs.json | 1.896.085 | `5efb1ca7335099e330b969a24aae5d7e236ee98b61b88649b4cd0b9bc3600323` |
| 03_fixtures.json | 28.432.142 | `21d3d5e28101581e999f61183480808bda4e5308b8e12d39edf9ce22a0edeb77` |
| 03_answers.json | 8.037.921 | `8ef3dbda4b93544c35ddab27c4cbfc7619d5981e161a731a31fcedde355880c5` |
| 03_required_paths.json | 9.790.882 | `12411e2a8d6d6bae4b6a88f944d1745a23fb9ef56888ba7332f104732a70df4e` |

Các tệp này sẽ nằm trong PR của gói, ở `docs/hop_dong_gd1/G2/`, nén tất định, kèm dấu của byte gốc.

## Bảy câu chốt lúc khóa

Bản 3 ghi điều D8 là «dừng» vì câu đầu trái ca R02nullb. P1 dưới đây thay câu ấy. Các câu còn lại dành cho đầu vào ngoài bộ ca. Không câu nào đổi ca hay đáp số của bản 3. Claude chạy P1, P2 trên 804 hồ sơ đăng ký của bộ ca: khớp đáp số, trừ D03_01b là lần đăng ký thứ hai, thuộc P3.

- **P1, thứ tự đăng ký (D8).** Dừng ở lỗi đầu tiên.
  1. Hồ sơ là object có đủ `schema`, `history_id`, `branch_id`, `entity`, `mode`, `locked_at`; năm khóa ngoài `mode` là chuỗi khác rỗng. Sai: `REGISTRATION_INVALID`.
  2. `mode` đúng một trong hai tên. Giá trị khác, kể cả null, số, chuỗi rỗng: `MODE_MISMATCH`.
  3. Tập khóa và kiểu JSON của phần còn lại theo `mode`, kể cả từng phần tử `decisions`, `deadlines`, `info`, `refutation`. LEGACY có khóa ngoài sáu khóa chung là sai. Sai: `REGISTRATION_INVALID`.
  4. Giờ đăng ký và lịch. Sai: `REGISTRATION_INVALID`.
  5. Số lượng, ngày có thật và thứ tự của hạn. Sai: `DEADLINE_INVALID`.
- **P2, giá trị xét sau P1.** Qua đủ năm bước mới xét `schema` bằng `G2_PROFILE_1`, giá trị cố định của `refutation`, điểm `info` không âm và cỡ lô theo D10. Sai: `REGISTRATION_INVALID`. Bước 3 chỉ xét `policy` là object và `valuation_scenarios` là mảng, không xét bên trong: cỡ lô thuộc D10, kịch bản thiếu, null hay sai miền thuộc R10 và D12 lúc quyết định, phần khác của `policy` giữ hành vi của nền.
- **P3, đã khóa thì D3 trước.** Slice đã khóa hồ sơ thì mọi lần đăng ký sau chỉ so dấu: cùng dấu trả biên nhận gốc, khác dấu trả `REGISTRATION_INVALID`, không chạy P1.
- **P4, D1 trước `used`.** Chưa có lần cấp cục bộ thì làm xong D1, gồm R47 tới R49, rồi mới xét `used=true`. Đã có lần cấp cục bộ thì D2 đứng trước.
- **P5, tuổi nguồn ở D4.** D4 so hạn ý định với hạn của thẻ theo ảnh chung. Tuổi riêng của từng nguồn được kiểm ở giờ quyết định, không tính lại trong D4.
- **P6, đưa sang Q13.** 02B §5 dẫn K6; nay theo K7 ở #148/8224014618: G4 gọi `register(decision, at)` cho mọi quyết định có `q07` khác null, kể cả `route=STOP`, để Q14 chấm hạn. Đăng ký không phải gửi lệnh: `route=STOP` thì không gọi Q12, không có thông điệp. G2 không gọi Q13, nên câu này không đổi việc của người viết G2.
- **P7, biên Q12.** 02B §5 dẫn M1 tới M3; thêm M4 ở #148/8224277242.

P2 (phần cỡ lô), P3 và P4 do GPT1 nêu kèm phản ví dụ có số, Claude chọn đúng cách GPT1 đề nghị.

## Sau khi khóa

Đây là bản thứ ba, nên theo ADR-0069 không còn lần sửa nào. Gói có tối đa ba vòng chấm L-09, người chấm GPT3 (OpenAI). Giữ `real_case_authorized=false`, `execution_available=false`, `actual_executable_quantity=0`.

---
_Generated by [Claude Code](https://claude.ai/code)_
