# ADR-0062 — Q07 hoàn tất kiểm tra trước khi ghi kết quả của một lượt

- Ngày 26/12/2026. Đề xuất của ChatGPT (OpenAI). Nền `c89351a35e1930aa58cb94e0adf2a6a02703100e`. [Phạm vi #148/8085687740](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/issues/148#issuecomment-8085687740).
- PROPOSED / DESIGN ONLY / NOT IMPLEMENTED / NOT VALIDATED / NO BUILD. Chỉ có hiệu lực thiết kế sau CI, L-09 khác nhà cung cấp đúng HEAD và Chủ sở hữu gộp. Mọi quyền triển khai cần lệnh riêng.

## 1. Lý do và phạm vi thay đổi

[ADR-0039 §§1–3](ADR-0039-bao-tri-loi-native-co-chung-cu.md) có trần tệp và danh mục lỗi đóng. Bổ sung đúng một ngoại lệ cho giới hạn loại lỗi tại §§1–2, giữ các điều kiện §§3–4. Ngoại lệ chỉ xét việc [Slice.decide](../../decision_support/q05q07_slice.py#L466-L504) ghi dấu trước khi hoàn tất các bước có thể từ chối đầu vào hoặc khóa giả thuyết. Không mở lại các lượt bảo trì đã đóng. Đây là một phần nhỏ trong yêu cầu nhận diện lượt dở của [ADR-0061 §5](ADR-0061-q07-su-dung-phan-tich.md).

[Phạm vi chẩn đoán #148/8075296560](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/issues/148#issuecomment-8075296560) đã dùng. Kết quả sau đây lấy từ biên nhận nội bộ OpenAI ngoài kho trên `72de2f2b430307c6d5ad75899dee96ec73463d68`, CPython 3.12.16 và PyYAML 6.0.3. SHA-256 danh mục 27 tệp `472bbafab013172271175f64f37b2d99e7c90b18f4423dc567526ad90864bda0`, nhật ký `274bce546677cb983449d420be9a72e038efe793d14e6ed32df64e45d427566f`. Cả 27 Git blob còn trùng nền đề xuất. Đây là chẩn đoán công khai đã biết giả thuyết. Chưa chạy bản sửa.

Mỗi bộ ba là mức tăng tại sổ V3, sổ Slice và danh sách khóa của đúng giả thuyết trong một lần gọi. Mọi thay đổi sau đây chỉ áp dụng cho lượt mới.

| Đầu vào | Bên gọi nhận, phải giữ nguyên | Đã đo trên nền chẩn đoán | Yêu cầu sau bảo trì |
|---|---|---|---|
| P1 đăng ký đúng | Cặp đủ điều kiện giả lập | 1/1/1 | 1/1/1 |
| A giữ đầu vào P1 nhưng chưa đăng ký tại chính Slice | Ngoại lệ `ValueError("unknown hypothesis")`, không trả cặp | 1/1/0 | 0/0/0 |
| B thêm khóa số nguyên, giá trị byte rỗng, vào `catalog_versions` có khóa chuỗi | Ngoại lệ `TypeError` khi sắp xếp, không trả cặp. Đầu vào ngoài định dạng | 1/0/0 | 0/0/0 |
| N08 năm 2024 | Cặp có V3 bị từ chối, `V3_NOT_QUALIFIED` | 1/1/0 | 1/1/0 |
| N01 thiếu phiên | Slice chặn tại `MARKET_GATE_BLOCKED`, không có bản V3 | 0/1/0 | 0/1/0 |

A và N08 cùng số tăng trên nền nhưng khác cách kết thúc. Sau A, hậu kiểm nhận cặp do P1 đã đăng ký trả về, có hai dấu trùng với A, và vẫn cho `grading_eligible=True`. A không trả cặp. Không dùng cặp của lượt khác để chấm A. Ngăn ghi sớm không chứng minh hai bản thuộc cùng một lần gọi, nhất là khi sổ đã có sẵn các dấu trùng.

## 2. Quyết định cho lần bảo trì có thể được cấp sau

Trần chỉ gồm thân [Slice.decide](../../decision_support/q05q07_slice.py#L466-L504) trong `decision_support/q05q07_slice.py` và thêm một lớp hồi quy trong [tests/test_q05q07_slice.py](../../tests/test_q05q07_slice.py) trước điểm chạy trực tiếp. Dùng đúng mẫu công khai hiện có. Không sửa hàm khác, kiểm thử cũ, cấu trúc bản ghi, phiên bản giao diện, dữ liệu, quy tắc K5, mã đánh giá, chính sách, q0607, Q08–Q10, tài liệu hay CI trong PR mã.

1. Giữ kiểm chuẩn đầu vào, K5 và cổng thị trường theo thứ tự hiện hành. Nếu cổng cho qua, gọi [PaperDesk.decide](../../decision_support/q0607/paper.py#L406-L406) đúng một lần với `log=False`. [Cờ log](../../decision_support/q0607/paper.py#L546-L549) chỉ điều khiển lần nối sổ. Không gọi lại để ghi.
2. Dựng xong bản Slice từ kết quả đó, kể cả [dấu danh mục](../../decision_support/q05q07_slice.py#L155-L165), lý do, định danh mã và dấu toàn bản. Lỗi ở đây phải giữ nguyên cả ba sổ. Không di chuyển kiểm khóa danh mục lên trước cổng hoặc bỏ qua mục không chuẩn.
3. Chỉ khi trạng thái Slice đủ điều kiện mới gọi [HypothesisLedger.lock](../../decision_support/q0607/hypothesis.py#L238-L244) với ID đã cấp và dấu V3 của chính lượt này. Hàm kiểm đăng ký và đơn vị trước khi ghi. Nếu kiểm bị từ chối, giữ nguyên ngoại lệ và cả ba sổ. Không đăng ký hộ hay khóa bù. Khi trạng thái không đủ điều kiện, không đòi đăng ký để ghi nhận từ chối.
4. Nối đúng bản V3 đã tính nếu có vào sổ [dùng chung với bàn quyết định](../../decision_support/q05q07_slice.py#L449-L456), rồi nối bản Slice. Trả đúng cặp theo nhánh hiện có. Không bắt lỗi rộng, xóa dòng, chạy lại hay viết ngược lịch sử.

Phạm vi là một lời gọi tuần tự, dữ liệu và sổ trong bộ nhớ hoạt động bình thường, không đột biến đồng thời hoặc tác dụng phụ ngoài hợp đồng. Chỉ cam kết ngăn ghi sớm đối với các lỗi kiểm tra đã nêu. [Ghi sổ](../../decision_support/q0607/paper.py#L306-L316) có nhiều thao tác. Ngắt sau khi khóa có thể để lại 0/0/1 hoặc 1/0/1, thậm chí đầu chuỗi lệch danh sách. Không hứa tính nguyên tử, chống lặp, khôi phục hay nhận diện toàn bộ lần thử. Khi có nghi vấn phải giữ vết lỗi riêng và treo công nhận lượt phụ thuộc. Không suy từ 0/0/0 rằng chưa hề có lần gọi. Không thay hậu kiểm, lưu giữ T0/T1, giá thoát, nguồn chuyển trạng thái hay quyền chấm.

## 3. Tiêu chí phân biệt và dừng

Trước mã, khóa riêng đầu vào, kết quả và cách đo. Các yêu cầu công khai này không thay đề độc lập.

- Đối chiếu đủ 24 tổ hợp của ba đường P1, N08, N01 với ba bit D, B, H. D là số thực NaN trong khai báo giá. B như §1. H là thiếu đăng ký đúng giả thuyết tại chính Slice. Trừ các bit đó, giữ nguyên đầu vào từng đường. D luôn trả chẩn đoán `INPUT_NOT_CANONICAL` kèm `None`, không vào K5, V3 hay evaluator và không ghi.
- Khi D tắt, giữ việc chạy K5 và cổng. N01 không vào V3. N08 vào V3 nhưng dừng trước evaluator. P1 vào V3 và gọi evaluator. Phải giữ các đường đó cả khi B bật. B ném trước bước khóa. Khi D và B tắt, H chỉ làm P1 ném như A. N08 và N01 vẫn trả từ chối hợp lệ. Đo bên trong lần gọi, loại bước chuẩn bị và hiệu chỉnh giá. So số lần gọi thực với nền từng hàng, không dùng sự có mặt của `evaluator_pin` để suy.
- Dự kiến 17 lần trả, 7 lần ném. Tám hàng vào V3, bốn hàng có gọi evaluator. Chỉ năm hàng thay đổi mức tăng, gồm A đơn lẻ và B có hoặc không H trên hai đường P1, N08 khi D tắt. So từng hàng, không duyệt bằng tổng. Kiểm cả sổ trống và sổ có tiền tố, bao gồm dấu trùng. So nguyên danh sách, đầu chuỗi, sổ đăng ký, bản đồ khóa, thứ tự, liên kết và việc có trả cặp. Mọi lượt lỗi trước ghi phải giữ nguyên tiền tố.
- Thử thêm khóa chuỗi chứa một mã surrogate đơn lẻ U+D800 trong danh mục của P1. Dự đoán qua sắp xếp nhưng lỗi `UnicodeEncodeError` khi [mã hóa toàn bản](../../decision_support/q05q07_slice.py#L94-L100). Phải thấy lỗi cùng 1/0/0 trên nền, rồi cùng lỗi và 0/0/0 trên ứng viên. A và B cũng phải chứng minh kiểm bắt lỗi trên nền trước khi nhận bản sửa. Không thấy lỗi dự đoán thì dừng phân xử, không đổi đáp án để đạt.
- Kiểm riêng giả thuyết thiếu đơn vị trên đường công khai, giữ từ chối của V3 nếu cổng thị trường qua. Phân biệt với tình huống giả tạo do sửa nội bộ sổ. Kiểm trực tiếp bàn quyết định với cả hai giá trị `log`, phát lại không ghi, hậu kiểm và quy tắc không hồi tố. Không cho sửa sổ thật để tạo ca.
- Giữ nguyên ý định, lượng, quyền, giá trị, lý do, nguồn và thứ tự từ chối. Ngoài thay đổi số ghi đã định, chỉ cho phép dấu tệp adapter và định danh mã của nó thay theo byte thực, cùng các dấu và chuỗi phụ thuộc đã kiểm lại. Không sửa ghim lịch sử. Phải thử bản cũ với đúng mã cũ và dưới mã mới. [Slice](../../decision_support/q05q07_slice.py#L511-L518) phải phát hiện `RUNNING_CODE_DIFFERS` và không cho chấm khi adapter đổi, kể cả nếu phát lại V3 riêng vẫn xác minh được. Làm chiều ngược lại khi hoàn tác.

## 4. Điều kiện trước mã và hoàn tác

Theo [ADR-0037 §3](ADR-0037-thi-cong-song-song-theo-hop-dong.md), ADR-0039 §§3–4, [ADR-0058 §6](ADR-0058-q10-cau-hoi-va-hau-kiem-q07.md) và [ADR-0059 §7](ADR-0059-q07-giu-lich-su-hai-dau.md), cần lệnh mới trên #148 sau hiệu lực thiết kế. Xác minh đúng main, cây, CI, bản gốc công khai, môi trường và phụ thuộc được duyệt, quyền, bên giữ và chứng cứ tách quyền, một người viết, ghế giữ đề độc lập, giao diện, phép đối chiếu, ngân sách và điều kiện dừng trước khi viết mã. Không lấy môi trường chẩn đoán thay môi trường yêu cầu. Không kế thừa quyền, lượt thử hay đề cũ. Chưa xác lập lưu giữ độc lập. L-09 không thay bên giữ.

Kiểm hồi quy trực tiếp và nơi dùng theo ADR-0039 §4, gồm V3, Q05–Q07, D1/D2, K5, Q08–Q10, Q09, phát lại và CI. Dừng nếu thiếu điều kiện, cần tệp thứ ba, thay dấu q0607, lệch kết quả ngoài phạm vi hoặc làm yếu kiểm cũ. Hoàn tác mã bằng đảo riêng thay đổi hai tệp, kiểm lại đúng byte, ghim và phát lại, giữ bằng chứng mọi lượt. Không sửa lịch sử.

Nếu rút thiết kế, đảo cùng lúc ADR này, tham chiếu A.1 và dòng chỉ mục qua PR riêng, CI, L-09 khác nhà cung cấp đúng HEAD và Chủ sở hữu gộp. Giữ P2-A đóng, P2-B/P3 chờ, B1–B4, K2, XREPORT #199, 161, năm PR đóng băng, ADR-0050 WAIT_CUSTODIAN / NO_BUILD, G5, REAL/PIT đóng, Q03/Q04 và NL07 đúng lịch. Không cấp PRECODE, SEAL, BUILD, INTEGRATE, RELEASE, chi phí, API trả phí hay giao dịch.
