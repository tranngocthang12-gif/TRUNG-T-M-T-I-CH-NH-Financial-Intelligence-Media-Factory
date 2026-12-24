# ADR-0058 · Từ câu hỏi Q10 đến hậu kiểm từng kết luận Q07

Ngày đề xuất 25/12/2026 · **PROPOSED · DESIGN ONLY · NO BUILD · NOT IMPLEMENTED · NOT VALIDATED**.

ChatGPT (OpenAI) soạn theo [ủy quyền và biên nhận #148](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/issues/148#issuecomment-8043725062). Khảo sát trên `0c9511fe6898569c35f0b21b65bb40d5fc931779`, cây `12e80e3acbb06ec49e4fb9fc76fc0f4f43547f23`. Chỉ Chủ sở hữu quyết định gộp sau L-09 khác nhà cung cấp đúng HEAD. Hiệu lực sau gộp chỉ ở mức thiết kế.

## 1. Mục tiêu và giới hạn

Một quyết định có thể phát lại đúng trong khi căn cứ chấm kỳ sau đã bị bác. Một dự đoán có thể đạt trong khi luận điểm rộng hơn không đứng vững. Đề xuất giữ riêng hồ sơ quyết định, tình trạng chứng cứ khi xét lại, từng dự đoán, luận điểm, hành động, khả năng khớp và kết quả sau chi phí. Mỗi kết luận phải chỉ ra điều kiện nào đã được đo và điều kiện nào còn thiếu.

Áp dụng [luật hiện hành](../../governance/LAWS.md), [kiến trúc A.1 và B.6–7](../ARCHITECTURE.md), [ADR-0032](ADR-0032-tich-hop-synthetic-theo-hop-dong.md), [ADR-0037 §3](ADR-0037-thi-cong-song-song-theo-hop-dong.md), [ADR-0039](ADR-0039-bao-tri-loi-native-co-chung-cu.md), [ADR-0055 §5–6](ADR-0055-hai-ai-danh-muc-gia-lap.md), [ADR-0056](ADR-0056-thoi-diem-q06.md) và [ADR-0057](ADR-0057-q06-vong-lap-va-quyen-dinh-chinh.md). Không đổi luật, không cấp quyền sử dụng nguồn mới. Những tên trạng thái đang có được dẫn như quan sát trên nền. Quy tắc dưới đây là yêu cầu cho lần triển khai riêng về sau.

## 2. Ba phản ví dụ giả lập

Bản sao công khai trên nền nêu trên và đối chứng tách riêng tại `d1fb31888e6f73aa80d71ab35d2dd3e7d9e76066` của #223. Dùng CPython 3.12.16, PyYAML 6.0.3. Đây là đo nội bộ OpenAI ngoài kho. Không cộng số lượt của các phép thử khác nhau. Chưa thấy đường sản phẩm tự ghi những kết quả này thành điểm học trong 149 tệp Python và 8 quy trình tự động đã rà. Không suy ra hành vi của bên dùng ngoài kho.

**Căn cứ bị bác nhưng dự đoán vẫn đạt.** Trên mỗi nền, trong 25 lượt đọc của 11 lịch sử, bốn lượt ở ba lịch sử có cùng hiện tượng. [Q06](../../decision_support/q0607/facts_v2.py#L466-L488) ghi VALUE_TOKEN của chính phiên bản lợi nhuận gộp FY2026 bị bác hoặc xung đột. [Phép chấm](../../decision_support/q0607/hypothesis.py#L94-L111) vẫn dùng phiên bản ấy để trả SUPPORTED cho F_MECH_GP. [Hậu kiểm](../../decision_support/q0607/postmortem.py#L139-L237) giữ cờ nhất quán. Có lần FAIL được ghi trước hạn 1 µs. Giảm số thực nhập từ 373.912 xuống 339.920 triệu đồng, dưới ngưỡng 356.916 triệu, thì kết quả chuyển sang REFUTED.

**Kho chấm tách khỏi kho phát lại.** Gọi trực tiếp [hậu kiểm V3](../../decision_support/q0607/postmortem.py#L93-L137) với bàn phát lại của A, trong đó dự đoán bị bác, và kho B chỉ chứa ba quan sát kỳ sau thuận lợi. B thiếu cả 32 phiên bản đã dùng. Phát lại vẫn VERIFIED, cờ nhất quán bật. Kho có đủ ID nhưng khác tiền tố cũng lọt. [Lớp ngoài](../../decision_support/q05q07_slice.py#L551-L578) dùng chung kho khi gọi bình thường. Phản ví dụ ở lớp ngoài cần chủ động đổi tham chiếu. Một lịch sử khác trùng tiền tố quyết định rồi rẽ nhánh có thể hợp lệ cho lần chạy khác. Thiếu bản giữ riêng tại giờ xét thì không thể dùng khóa cũ để phân biệt hai nhánh.

**Cùng điểm, ngược chiều kinh tế.** [Giả thuyết P1](../../tests/_q05q07_fixtures.py#L216-L234) của SYNTH_ISS3 nói lợi nhuận gộp tăng nhanh hơn doanh thu. Phép kiểm đòi lợi nhuận gộp tăng ít nhất 5% và xem doanh thu trong khoảng tăng 0–15%. Cùng quyết định ngày 15/04/2026, cùng giá thoát giả lập, lợi nhuận ròng và mọi đầu vào khác, chỉ thay doanh thu kỳ sau. Bảng dùng triệu đồng, các chênh lệch hiển thị được làm tròn.

| FY2025 → FY2026 | Doanh thu | Lợi nhuận gộp | Thay đổi biên gộp | Ngưỡng đã khai |
|---|---|---|---|---|
| M06 | 950.794 → 1.007.842 | 339.920 → 373.912 | +1,349 điểm % | Đạt |
| M14 | 950.794 → 1.083.905 | 339.920 → 373.912 | −1,254 điểm % | Đạt |

Tại 00 giờ UTC ngày 01/05/2027, hai kết quả hậu kiểm trùng từng byte trong mỗi nền. Trên main dấu ngoài là `1eba8dc54da3ed09b7ca6b8cb6508fc41b3cbd4c4e2744eec8a51fbdfba5b89a`. Doanh thu tăng khoảng 16% thì xuất hiện cảnh báo ngoài khoảng. Hàm đã chấm đúng các ngưỡng hẹp. Lỗi suy luận phát sinh nếu dùng chúng để xác nhận câu rộng hơn. Ngay cả tăng biên cũng chưa chứng minh nguyên nhân là quyền định giá.

## 3. Nối Q10 trước khi ra quyết định

1. Bắt đầu từ mã doanh nghiệp, loại báo cáo, kỳ, tiền tệ, đơn vị, mốc biết và lịch sử thực của ca. Đọc lại [sổ](../../library/kinh_nghiem/SO_KINH_NGHIEM.md) từ bản giữ riêng, kiểm dấu sổ, dòng, quy tắc, phạm vi, ngoại lệ, phản ví dụ, căn cứ bắt buộc và bài đối nghịch qua [cơ chế vận dụng](../../decision_support/experience.py). Lưu câu hỏi gốc tách khỏi câu cụ thể hóa. Chỉ dùng NHỚ để đặt câu hỏi nghiên cứu. Không xác minh nguồn, gán xác suất, đổi hạn mức hay sinh lệnh bằng bài học.
2. Với BH-26, hỏi ngưỡng đã kiểm đúng so sánh trong lời hay chưa. Nếu đưa điều kiện vào kỳ đo mới, phải khóa trước câu chữ, chỉ tiêu, đơn vị, hai kỳ so sánh, dấu bất đẳng thức, ngày hạn, quy tắc xử lý trễ, độ chính xác và kết luận phụ thuộc. Phân biệt B02.20 là căn cứ trực tiếp và B02.10 nằm trong nhóm đã khóa của P1. Tư cách thành viên nhóm không tự tạo quan hệ phụ thuộc. Khai riêng doanh thu khi dùng nó trong điều kiện mới.
3. Với lợi nhuận gộp và doanh thu kỳ gốc đều dương, doanh thu kỳ sau dương, dùng cùng phạm vi và đơn vị đã quy đổi. Gọi G và R là lãi gộp và doanh thu, chỉ số 0 và 1 chỉ kỳ. So chính xác G₁ × R₀ > G₀ × R₁. Bằng nhau không đạt tăng nhanh hơn. Số báo cáo làm tròn có thể tạo chênh lệch rất nhỏ. Tách so sánh số ghi nhận khỏi suy luận kinh tế. Nếu miền giá trị hợp lệ còn cho cả hai kết quả, để kết luận kinh tế chưa phân định. Không tự đặt dung sai. Ngoài miền hoặc thiếu căn cứ thì giữ phần độc lập và nêu rõ phần thiếu.
4. Lưu quan hệ từ câu hỏi đến điều kiện và phiên bản dữ kiện tại nơi dùng. Gắn với đúng hồ sơ, mốc quyết định, mã và đầu vào đã khóa. Khi đổi căn cứ, xét lại đúng kết luận phụ thuộc từ thời điểm có quyền. Nếu chỉ đổi phiên bản cùng trị thì đổi dấu căn cứ, không tự thêm một lần thành công. Không dùng tóm tắt đã bị rút để lấp chỗ trống. Không đưa phép kiểm mới vào điểm của P1 cũ.
5. [Thẻ v2](../../decision_support/q08q10_slice.py#L357-L426) của SYNTH_STEEL là ví dụ riêng. Giữ BH-21, BH-25 ở trạng thái thiếu căn cứ trong mẫu chuẩn, BH-48 chỉ hỏi về nhãn giả định. Đối chiếu lại doanh nghiệp, kỳ, giờ, đầu vào hiện hành, phiên bản, mã và sổ độc lập tại nơi dùng dù [phát lại](../../decision_support/q08q10_slice.py#L772-L794) khớp tại giờ cũ. Không chuyển thẻ này sang SYNTH_ISS3 hoặc ghép hai mẫu thành một chu trình.

## 4. Hậu kiểm phải ràng buộc cả hai đầu

- **Lúc quyết định.** Giữ bản ghi, giả thuyết, dấu mã, đầu vào, sổ giữ khóa và phép phát lại hiện hành. Đối chiếu kho dùng để chấm với tiền tố, bản chụp các sổ và toàn bộ phiên bản đã khóa ở đúng giờ quyết định. Thiếu ID hoặc khác tiền tố thì dừng chấm hồ sơ đó, giữ lý do. Giữ số thứ tự cuối của từng tiền tố và chứng minh tiền tố quyết định còn nguyên trong lịch sử xét. [Nhật ký](../../decision_support/q0607/facts_v2.py#L264-L298) có thể nối thêm dòng cùng giờ và dấu chuỗi không trực tiếp bao gồm giờ ghi. So cả nội dung và giờ từng dòng tới đúng số thứ tự đã giữ, không lấy riêng head_at ở lần đọc sau để bác oan tiền tố cũ. Hai bản sao đồng nhất phải cho kết quả như nhau. Không dựa vào địa chỉ đối tượng trong bộ nhớ.
- **Lúc xét lại.** Khóa trước khi biết kết quả cách chọn lịch sử, nguồn giữ độc lập và lịch xét để không thể chọn lại nhánh thuận lợi. Xác nhận đúng lịch sử được chỉ định bằng bản giữ độc lập của lần chạy, mốc xét không sớm hơn quyết định, tiền tố, bản chụp sổ, giờ ghi và thứ tự, các phiên bản quan sát, quyền và chứng cứ giá thoát. Chụp nhất quán trước khi đọc, kiểm lại trước khi công bố. Không lấy cùng một kho vừa truyền vào làm nguồn tự xác nhận. Thiếu bản giữ thì chỉ chẩn đoán. Giữ riêng mốc hạn dự đoán, giờ biết và giờ hậu kiểm. Một thay đổi sau mốc không được viết lại kết quả đã giữ.
- **Từng căn cứ.** Phân giải đúng khóa, phiên bản, đơn vị, thời gian và quyền. Xét bằng chứng của đúng ID tại từng mốc, cả ở đầu vào quyết định, dự đoán, giả định và phép so mới. Áp dụng cùng nguyên tắc cho số thuận và số bất lợi. Nếu chiều bằng chứng cần dùng bị bác, xung đột hoặc còn nhiều số chưa phân giải, chưa phân định phần phụ thuộc. Cấm dùng số đó để xác nhận hoặc bác dự đoán. Thiếu xác minh do rút quyền khác với có chứng cứ bác. Chỉ tính khi đáp ứng đúng mức bằng chứng đã khóa. Không nâng dữ liệu giả lập chưa kiểm thành dữ liệu thật đã xác minh.
- **Đính chính và phạm vi.** Phân biệt lỗi đã đủ điều kiện biết lúc quyết định với đính chính ghi sau, dựa cả giờ khả dụng, giờ ghi và quyền. Chỉ đổi kết luận hiện hành từ mốc đủ điều kiện. Dòng cùng số mới không kế thừa bằng chứng theo ID. Một dòng ngoài tập phụ thuộc không làm hỏng dự đoán độc lập. Khi chưa xác định được quan hệ phụ thuộc, giữ phần chắc chắn và không cộng thành tích cho phần chưa tách được.
- **Hiển thị và học.** Luôn chuyển nội dung cảnh báo liên quan từ lớp trong đến màn hình hoặc báo cáo ngoài cùng với kết luận bị ảnh hưởng và căn cứ còn dùng được. Không chỉ in cờ đủ điều kiện chấm. Giữ sự khác biệt giữa phát lại, nhất quán với ngưỡng, luận điểm, kết quả sau chi phí và nhân quả. Không cộng thành tích chung nếu thiếu một điều kiện bắt buộc. Không tự nâng bài học, sửa điểm quá khứ hoặc dùng lãi để suy nguyên nhân.

## 5. Phép kiểm bắt buộc trước nghiệm thu kỹ thuật sau này

| Thử thay một yếu tố | Kết quả phải quan sát tại nơi dùng |
|---|---|
| FAIL hợp lệ trước, đúng, sau giờ xét 1 µs, PASS cùng FAIL, người kiểm không được nhận, rút quyền, dòng độc lập | Không nhìn trước. Chặn đúng chiều và đúng ID. Giữ F_OUT_NP khi chỉ F_MECH_GP thiếu căn cứ. Chặn cả trường hợp số bị bác vốn làm dự đoán trượt. |
| Kho thiếu ID, khác tiền tố, cùng tiền tố rẽ nhánh, nối dòng cùng giờ sau khóa, bản sao sạch, thiếu bản giữ, dữ liệu đổi giữa lần đọc | Tách chẩn đoán khỏi chấm. Chỉ nhận đúng lịch sử được giữ, không chặn oan bản sao đồng nhất. |
| M06, M14, bằng nhau chính xác, ngoài khoảng, làm tròn sát biên, thiếu mẫu số, đính chính trước và sau hạn | Tách kết quả số học, tính đúng hạn và kết luận kinh tế. Không suy nguyên nhân. Giữ lại tất cả kết quả cũ. |
| Bỏ riêng câu hỏi BH-26 trong đối chứng, thay dòng sổ giữ nguyên dấu khai báo, dùng thẻ cũ, khác mã, cùng trị khác phiên bản, kèm và bỏ tóm tắt cũ | Đo phần thông tin thêm. Chỉ dùng bản có căn cứ tại mốc. Giữ nguyên kết quả Q07 đã khóa, không cộng lặp và không cho phép hành động. |
| Mâu thuẫn, đính chính, thu hồi, phát lại trước và sau sự kiện ở cả hai lớp | Người đọc thấy rõ phần nào chưa phân định. Mọi dự đoán độc lập đủ căn cứ vẫn được hiển thị. |

## 6. Trình tự và hoàn tác

Ưu tiên bảo trì quyền bằng chứng và khớp lịch sử Q07 trước khi dùng đầu ra để học. Sau đó mới kiểm ghép câu hỏi và điều kiện Q10 trên cùng một lịch sử. Trước lệnh sửa mã phải duyệt rõ phạm vi bảo trì theo ADR-0039, kể cả khi cần chạm hypothesis.py hoặc postmortem.py. Mỗi phạm vi cần lệnh riêng trên #148, khóa nền mới, người viết, tệp, hợp đồng phiên bản, kỳ vọng trước đo, kiểm hồi quy và hoàn tác, CI, L-09 và Chủ sở hữu gộp. Nếu thay mã đã ghim, phải kiểm ảnh hưởng tới phát lại Q07, thẻ v2, XREPORT và các báo cáo phụ thuộc. Giữ cả mã và dấu của bản lịch sử. Không sửa dấu cũ để ép khớp.

Chưa cấp BUILD hay thay lược đồ. Giữ #219, #220, #223 theo phạm vi cũ, các nhánh đóng băng, 161 và ADR-0050 theo trạng thái riêng. Chưa đạt chu trình hai kỳ ADR-0055 §6. Không REAL/PIT, giao dịch, chi phí, công bố khuyến nghị hoặc nâng năng lực. Nếu phải hoàn tác thiết kế, đảo cùng lúc phần thêm của ADR này, ghi chú A.1 và dòng chỉ mục qua PR có kiểm độc lập. Giữ biên nhận, kết quả đo, hồ sơ và lịch sử Git.
