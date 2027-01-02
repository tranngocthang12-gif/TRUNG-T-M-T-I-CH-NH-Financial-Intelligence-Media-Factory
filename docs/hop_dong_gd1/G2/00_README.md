# G2 · Q07 · Hợp đồng kỹ thuật bản 3/3

**Chủ sở hữu · Lệnh 173 · 30/12/2026 · Chưa khóa · NO_BUILD**

**Dừng D8 do R02nullb.** Lệnh 173 yêu cầu giữ nguyên mọi đáp số cũ. Ca có profile.mode null đang trả MODE_MISMATCH. D8 đòi REGISTRATION_INVALID. Giữ nguyên ca và dừng riêng điều này. Xem 00_kiem_173.md trước khi xét khóa. Đây là lần giao bản 3, không tự mở thêm vòng.

Phạm vi là quyết định giấy của một doanh nghiệp giả và bảo toàn đường cũ. Nguồn quyết định là ADR-0069 §3, A–C trên main `d744c4b710ada358440addcc40d3e9e8db11a8b7`. Dự thảo ADR-0068 ở `41db50ad20f2fa1d758feb641503492aae697664` chỉ làm danh mục. Giao diện Q12/Q13 và phụ lục V lấy đúng #148/8179998568 và #148/8219438886. Không sử dụng giá hoặc đầu ra của ứng viên để đặt ca.

## Cách dùng

| Phần | Đọc tại |
|---|---|
| Phân xử và bằng chứng | 00_kiem_173.md ghi tình trạng D1–D12, cách giải quyết các chỗ dễ hiểu khác nhau và phạm vi kiểm. |
| Quy tắc | 01A.md và 01B.md gồm R01–86, D6 và D7. |
| Giao diện và thứ tự | 02A.md gồm D1–5 và D9–12. 02B.md gồm biên Q12 và Q13. 02_B4_rules.json, 02_common.json và B/ cung cấp tham số, mẫu và chính sách gốc. |
| Ca | 03_protocol.md quy định cách dựng, gọi và xuất. 03_inputs.json là bảng nguyên thủy, 03_fixtures.json là bản khai triển đường lịch. Các họ khác dùng chỉ dẫn ở 01B. |
| Đối chiếu | 03_pairs.json trỏ vào input bằng đường dẫn từ gốc. 03_answers.json theo ID. 03_cases.jsonl ghép nguyên dòng với expected. 03_required_paths.json giữ các lá đúng theo từng mã. 03_columns.json là từ điển chung. |
| Nối mã | 03_map.md và 03_map.json ghép M001–M030 và N001–N078 với mã gốc. M và N không thay decision_id. |
| Phép cắt | 04A.md, 04B.md, 04_extra.md và 04_index.json giữ các phép cắt R. 04_173.md và 04_173.json thêm hai phép cắt cho mỗi cặp mới. |
| Dẫn nguồn | 05A.md và 05B.md giữ đối chiếu dự thảo và lịch sử kiểm bản 1. 06_sources.md ghi nguồn, MANIFEST.json ghi byte và SHA-256 từng tệp trừ chính nó. |

## Phạm vi giao

Giữ nguyên 888 ca và 445 cặp trước Lệnh 173. Thêm 78 mã và 39 cặp. Tổng 966 ca, 484 cặp. Mỗi cặp đổi đúng một đầu vào nguyên thủy. Bộ dựng và dấu phát sinh phải được tính lại từ đầu vào từng vế. Có thể dùng chung đối chứng nhưng không hợp nhất ID. Chỉ chuyển ZIP tính riêng N cho ghế tính độc lập. Không chuyển bảng nối, đáp số hoặc danh sách đường dẫn theo ID.

Bản này chỉ là hợp đồng giấy của SYNTH_ISS3 và các biến thể SYNTH_. Không cấp quyền đầu tư thật, không mở BUILD, không nộp G4. So độc lập từng trường và xử lý điểm dừng theo ADR-0069 trước khóa. Các giới hạn tệp và mốc báo 12/01/2027, dừng 31/01/2027 của ADR-0069 giữ nguyên.
