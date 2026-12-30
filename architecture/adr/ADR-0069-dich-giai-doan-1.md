# ADR-0069 — Đích, phạm vi và hạn dừng của Giai đoạn 1

- Ngày 30/12/2026. Claude (Anthropic) đề xuất. Viết gọn lại từ dự thảo ADR-0068 ở [PR #236](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/pull/236), đã đóng không gộp sau bốn lần chấm L-09 không đạt. Lúc 17:10 cùng ngày, Chủ sở hữu chọn mở PR mới cho cùng đích, tối đa ba vòng chấm. Người chấm: PENDING, phải ngoài Anthropic. Chủ sở hữu gộp: PENDING.
- Nền `600c19e58d7e8f87d690f54405bbdb4d38abf15f`, cây `3018a91ec80c7c7ee346117f7028b4a46eab4219`.
- PROPOSED / DESIGN ONLY / NOT IMPLEMENTED / NOT VALIDATED / NO BUILD. Có hiệu lực sau CI, L-09 khác nhà cung cấp đúng HEAD và Chủ sở hữu gộp cùng đoạn LAWS ở phụ lục B.

## 1. Đích

Giai đoạn 1 xong khi nghiệm thu ở phụ lục C đạt: một lịch sử trên doanh nghiệp giả `SYNTH_ISS3` đi trọn Q05 → Q06 → Q07 → Q12 → Q13 → chứng từ và báo cáo mới → Q07 → Q12 → Q13 → Q14, trên một commit, một môi trường. Không điều kiện nào khác. Nhãn tối đa `ACCEPTED_SYNTHETIC_ENGINEERING / NOT_VALIDATED`.

Đây là MỞ LẠI phạm vi mà [ADR-0064](ADR-0064-mot-lich-su-quyet-dinh-ke-hoach-tai-san.md) đã đóng, bỏ bộ giải U và bỏ doanh nghiệp giả mới. B5 vẫn KHÔNG ĐẠT, đề L0 cũ vẫn hỏng, không kết quả nào đổi thành đạt. Ba hồ sơ từ đủ VN30 là mốc riêng về sau, chưa được nghiệm thu.

ADR này chỉ chốt đích, phạm vi, quyền và hạn dừng. Công thức, tên trường, thứ tự kiểm và đáp số nằm trong hợp đồng kỹ thuật của từng gói, khóa trên [#148](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/issues/148) trước mã theo phụ lục A. Lý do: lỗi chặn ở PR #236 chủ yếu là công thức và ca thử viết bằng văn xuôi, và điều khoản cũ nêu sót.

## 2. Bốn gói

| Gói | Việc | Thứ tự |
|---|---|---|
| **G2** Q07 | Đọc lịch thu một khoản phải thu, xuất khối giảm riêng, kiểm xong mới ghi, cắt lịch sử theo vị trí khóa. [PR #232](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/pull/232) đóng, không gộp, việc của nó nằm ở đây | Đầu tiên |
| **G3a** Q13 | Ghi tài sản | Song song G2, gộp trước G3b |
| **G3b** Q12 | Lập kế hoạch | Song song G2 |
| **G4** ghép, Q14 | Chạy trọn một lịch sử và xét lại | Sau khi G2, G3a, G3b đã gộp |

**Ghế.** Claude Code viết mã. GPT5 viết hợp đồng G2, G4. GPT1 bổ sung ca Q12, GPT2 bổ sung ca Q13, hai ghế này tính riêng đáp số của mọi hợp đồng. GPT4 giữ đề nghiệm thu. GPT3 chấm L-09. Thay ghế thì ghi trên #148. Trong một gói, người viết mã, người viết hợp đồng hay giữ đề, và người chấm luôn là ba ghế khác nhau.

## 3. Mười điều chốt

Hợp đồng kỹ thuật chi tiết hóa mười điều này, không được nới.

1. **Miền không nợ vay.** Có nợ vay ở bất kỳ lúc nào từ cuối kỳ báo cáo gần nhất tới lúc quyết định, kể cả đã trả hết, thì cấm tăng.
2. **Khoản phải thu tính đúng một lần**, ở năm của ngày thu đang có hiệu lực, theo cùng một cách cho định giá thuận, ngược, mọi kịch bản và mọi khung thay thế.
3. **Đủ tiền từng ngày.** Theo chứng từ đã khóa và trong từng kịch bản, doanh nghiệp thiếu tiền ở bất kỳ ngày nào từ sau quyết định tới hết kỳ dự báo thì cấm tăng, dù khoản phải thu đã dời hay chưa. Khoản thu tới sau không che được ngày đã thiếu.
4. **Chứng cứ hỏng thì cấm tăng.** Chứng từ về khoản phải thu, tiền hoặc nợ bị thiếu, bị rút, mâu thuẫn hay sai liên kết thì cấm tăng. Khi ấy giá trị không còn căn cứ nên cũng không sinh bán tự nguyện. Việc ấy không đổi tài sản, không hoãn tất toán nghĩa vụ cũ, không chặn giảm rủi ro có căn cứ riêng.
5. **Nghiệm ngược chỉ để ghi.** Vẫn tính và ghi đúng trạng thái, không là điều kiện mua hay bán.
6. **Hai loại giảm.** Vượt hạn mức hoặc luận điểm bị bác là giảm bắt buộc, có trần và hạn khóa trước. Hết dư địa giá trị là bán tự nguyện, không có hạn. Mỗi quyết định được đăng ký đúng một hạn giảm, chỉ dùng khi có căn cứ bắt buộc và chung cho mọi căn cứ ấy, khóa trước quyết định đầu tiên. Bản đăng ký mang hai hạn cho một quyết định thì bị bác lúc khóa. Q07 gửi trần nhỏ nhất cùng hạn ấy và ghi đủ từng căn cứ kèm trần của nó. Q14 chấm riêng từng căn cứ.
7. **Một nơi ghi tài sản, một lần dùng.** Chỉ Q13 đổi tài sản. Vị thế, tiền và tổng tài sản gửi Q07 lấy từ Q13, không nhập tay. Mỗi quyết định dùng tối đa một lần, mỗi nghĩa vụ tất toán đúng một lần.
8. **Kiểm xong mới ghi.** Lượt bị từ chối ở bước kiểm tra không để lại bản ghi dở. Bản ghi từ chối hợp lệ vẫn được ghi như hiện nay.
9. **Chấm đúng hạn.** Q14 chỉ đọc lịch sử tới vị trí đã khóa và chấm mọi yêu cầu giảm bắt buộc tại đúng hạn. Giảm trễ là quá hạn, dù cuối kỳ cùng vị thế.
10. **Đường cũ giữ nguyên.** Hồ sơ không khai lịch thu cho kết quả như trước ở từng trường, trừ dấu mã và việc không còn ghi dở theo điều 8. Điều 1 tới 6 chỉ áp cho hồ sơ có khai. Loại hồ sơ khóa trước quyết định đầu tiên. Lịch sử nghiệm thu phải dùng đường có lịch thu, và mất lịch thu sau khi khóa thì theo điều 4.

## 4. Ngân sách, dừng, hoàn tác

- Mỗi gói tối đa ba vòng chấm L-09, tính cả sửa sau nghiệm thu, cộng dồn qua mọi PR, nhánh, tác giả và cách chia việc. Hết vòng mà chưa đạt thì gói dừng, và một gói dừng thì cả bốn gói dừng, báo Chủ sở hữu.
- Hết ngày 12/01/2027 mà G2 chưa gộp thì báo Chủ sở hữu nguyên nhân và ngày dự kiến mới.
- Hết ngày 31/01/2027 giờ Việt Nam mà chưa công bố đủ kết quả đạt và nhật ký thì dừng, trình Chủ sở hữu một trang: đã có gì, vướng đâu, nên tiếp tục hay không.
- Trong thời gian này không mở ADR hay gói khác, trừ lỗi làm hỏng `main` và nghĩa vụ có hạn ([ADR-0026](ADR-0026-cong-bang-chung-va-thu-gon.md), NL07).
- Hoàn tác từng gói bằng PR đảo riêng. Không sửa dấu hay bản ghi cũ. Đảo ADR này thì đảo cùng đoạn LAWS, ARCHITECTURE A.0, đoạn trỏ ở BOOT và dòng ADR-0069 ở chỉ mục.

## 5. Không chứng minh điều gì

Đạt phụ lục C chỉ nói phần mềm chạy đúng trên một doanh nghiệp giả không vay nợ. Không nói phần mềm chọn cổ phiếu giỏi, không mở hồ sơ thật, không mở Giai đoạn 2. Dòng tiền nền là lưu chuyển kinh doanh cộng đầu tư, một đại diện thô, và nợ ròng lấy theo tiền cuối kỳ báo cáo. Doanh nghiệp có nợ vay sẽ bị định giá quá cao nếu dùng đường này.

Kho giá trên `main` còn dòng sai và chưa có cổng ghi giá. Việc ấy không chặn Giai đoạn 1 vì `decision_support/` không đọc `data/store`, nhưng chặn vận hành: chưa có cổng thì không bật lại robot giá đêm, số báo cáo tính trên dòng giá sai không được dùng làm chứng cứ, robot chưa đi lần lượt từng phiên hoặc chưa xử lý cổ tức và chia tách đến muộn thì không duyệt mô hình ACTIVE và không mở đường sinh lệnh mua.

Giữ `real_case_authorized=false`, `execution_available=false`, `actual_executable_quantity=0`.

## Phụ lục A. Hợp đồng kỹ thuật và trần tệp

Chưa khóa hợp đồng của gói nào thì chưa có lệnh BUILD cho gói ấy. *Quy tắc* là một công thức, một ngưỡng hoặc một lý do từ chối làm đổi hành động, lượng, tiền, quyền hay trạng thái. Hợp đồng được khóa khi đủ sáu điều.

1. Mỗi quy tắc có công thức, đơn vị, thứ tự kiểm và lý do trả về.
2. Mỗi quy tắc có một cặp ca chỉ khác một đầu vào, sát hai bên chỗ kết quả phải đổi, không cổng nào khác che kết quả. Nếu có đầu vào hợp lệ làm các cổng trước thông thì cặp ca phải đi qua điểm vào thật của gói, kiểm kết quả tại nơi sử dụng, và làm trượt cả bản giữ hàm đúng nhưng bỏ lời gọi, bỏ qua kết quả hoặc truyền thiếu dữ liệu quyết định. Chỉ khi chứng minh được không đầu vào nào đưa ca tới quy tắc qua các cổng trước thì mới thử riêng hàm thay thế, và vẫn kiểm hành vi tại cổng chặn. Quy tắc áp trên một khoảng thời gian hay một danh sách thì có ca vi phạm chỉ ở phần tử đầu, chỉ ở phần tử giữa và chỉ ở phần tử cuối. Miền chỉ cho dưới ba phần tử thì thử riêng từng vị trí có thể có và dẫn căn cứ của giới hạn ấy, không tạo phần tử ngoài hợp đồng.
3. Mỗi quy tắc có một bản sai bỏ đúng quy tắc ấy, và bộ ca làm bản sai trượt.
4. Mọi phản ví dụ bằng số trong các bản chấm ở PR #236 và ở PR của ADR này là ca bắt buộc của gói liên quan. Mọi quy tắc, ví dụ và bản sai ở §2 và §5 của [dự thảo ADR-0068 bản cuối](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/blob/41db50a/architecture/adr/ADR-0068-hoan-thanh-giai-doan-1.md) là danh mục phải xét hết. Hợp đồng bỏ hay đổi mục nào thì ghi tên mục ấy và lý do. Mục nào khác ADR này thì theo ADR này. Dự thảo ấy tự nó không có hiệu lực.
5. Người viết hợp đồng và ít nhất một ghế khác tính riêng mọi đáp số. So bằng máy, lệch 0. Cả hai không viết mã.
6. Không điều nào trái §3, §4, phụ lục B, phụ lục C. Người chấm L-09 của gói kiểm cả điều này.

Q12, Q13 lấy nền là giao diện đã khóa ([#148/8179998568](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/issues/148#issuecomment-8179998568), biên nhận [#148/8182941913](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/issues/148#issuecomment-8182941913)) và phụ lục bán tự nguyện, phụ lục này phải khóa trên #148 và được dẫn đúng bản trước lệnh BUILD của G3a, G3b. Không đổi chữ đã khóa, trừ trường hợp ở đoạn sau, chỉ bổ sung ca cho đủ điều 2, 3 và 4.

Mỗi hợp đồng tối đa ba bản, tính từ khi ADR này có hiệu lực. Sau khi khóa chỉ sửa khi có lỗi số học hoặc hai cách hiểu, sửa thì tính lại mọi ca và tính vào ba bản ấy. Hết ba bản mà chưa khóa được hoặc còn phải sửa thì gói dừng, báo Chủ sở hữu. Đề nghiệm thu đã khóa thì hợp đồng không sửa nữa, lỗi hợp đồng lộ ra sau đó xử như đề hỏng.

| Gói | Trần tệp trong `decision_support/` và `tests/` |
|---|---|
| G2 | `decision.py`, `valuation.py`, `q05q07_slice.py`, `q0607/paper.py`, `q0607/postmortem.py`, `test_decision_support.py`, `test_q05q07_slice.py`, `test_q0607_v3.py`, `test_q08q10_slice.py` (chỉ thêm bảng dấu mới, giữ bảng cũ). Không đổi CI |
| G3a, G3b, G4 | Lần lượt `state_paper.py`, `plan_paper.py`, `cycle_paper.py`, mỗi gói thêm một tệp kiểm thử `test_` cùng tên và đúng tên ấy vào dòng `UNITTEST` |

Cần tệp ngoài trần thì dừng và phân xử.

## Phụ lục B. Điều khoản thay thế và đoạn LAWS

Ngoại lệ của [ADR-0064](ADR-0064-mot-lich-su-quyet-dinh-ke-hoach-tai-san.md) đã hết hiệu lực và không được kế thừa. Mọi thay thế dưới đây chỉ cho G2, G3a, G3b, G4, hết hiệu lực theo §4.

| Điều khoản cũ | Thay bằng | Giữ nguyên |
|---|---|---|
| [ADR-0064 §§4–7](ADR-0064-mot-lich-su-quyet-dinh-ke-hoach-tai-san.md), [ADR-0061 §2 và hàng đầu bảng §5](ADR-0061-q07-su-dung-phan-tich.md), [ADR-0060 §1 mục 1](ADR-0060-vn30-ba-ho-so-dai-han.md), [ADR-0044 §2](ADR-0044-mot-issuer-nen-kinh-te-va-bien-luu-giu.md) kể cả O1, O2, O3: doanh nghiệp giả mới, U, cổng nghiệm dương, thứ tự L0–L4, phạm vi đóng | `SYNTH_ISS3`, đường dòng tiền hiện có kèm lịch thu, thứ tự ở §2 | Hợp đồng Q12, Q13, Q14 và các phép cắt B2–B4 ở ADR-0064 §4. Khóa dấu mọi mô-đun quyết định nạp, ADR-0064 §5. Không nhận là đã đạt O1, O2, O3 |
| [ADR-0032 §3](ADR-0032-tich-hop-synthetic-theo-hop-dong.md) B-01, kể cả chỗ nhắc lại ở [ADR-0033](ADR-0033-phuc-hoi-b1-lat-cat-hep.md), [ADR-0034 §3](ADR-0034-b1-hop-dong-kinh-te-nhat-quan.md) và hàng B2 của ADR-0064 §4: hành động tăng cần Q08, Q09 thuận, ngược và đối soát hợp lệ | Chỉ trong lịch sử giả lập này, miễn các điều kiện ấy cho quyết định `BUY`, kế hoạch tăng và khớp giấy tăng. `BUY` cần K5 đúng mục đích, Q06 PASS cả khung thay thế, thẻ Q07 đủ điều kiện. Khớp tăng cần thêm kế hoạch Q12 và quyền Q13. Mỗi khớp tăng truy được cả năm chứng cứ trên cùng lịch sử, nhánh và mốc. Nhãn `ENGINEERING_FILL` | Phủ quyết rủi ro. Cấm dùng `ELIGIBLE` của Q11 hay thẻ tự khai. B-01 nguyên vẹn ở mọi nơi khác |
| [ADR-0033 §4](ADR-0033-phuc-hoi-b1-lat-cat-hep.md), [ADR-0034 §4](ADR-0034-b1-hop-dong-kinh-te-nhat-quan.md), [ADR-0044 §3](ADR-0044-mot-issuer-nen-kinh-te-va-bien-luu-giu.md), [ADR-0061 §6](ADR-0061-q07-su-dung-phan-tich.md), [ADR-0035 §§1, 2, 4](ADR-0035-kiem-nhan-dau-vao-va-khep-kin-ngu-nghia.md), [ADR-0036 §§1, 4](ADR-0036-bien-dau-vao-bao-toan-chung-cu.md), [ADR-0037 §§1–4](ADR-0037-thi-cong-song-song-theo-hop-dong.md), [ADR-0038 §1](ADR-0038-hoan-thien-kien-truc-phan-kha-dung.md), ADR-0064 §§6, 7: đạt P, S rồi B1 rồi mới B2–B4, P3 chờ P2-B, GPT1 viết Q12, GPT2 viết Q13 và Q14, một lượt sửa, đề kín đạt trong một lần chấm, dừng khi đề không phân định được, tệp không giao nhau | Bốn gói trong một phạm vi, ghế ở §2, ngân sách ở §4, cách chạy đề ở phụ lục C, dòng `UNITTEST` dùng chung | P, S cũ không được công nhận là đạt. Không mở P2-B, P3 hay nhiều mã. Thứ tự ghép thật B1 → B4. B-02, B-03. Một người viết mỗi biên |
| [ADR-0039 §§1–4](ADR-0039-bao-tri-loi-native-co-chung-cu.md), [ADR-0062 §§2–4](ADR-0062-q07-kiem-tra-truoc-khi-ghi.md), ARCHITECTURE A.1 và B.5, lệnh [#148/8183559653](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/issues/148#issuecomment-8183559653): danh mục lỗi và trần tệp bảo trì, không đổi dấu `q0607`, một lần sửa, đề độc lập khóa trước mã, L0 đã dừng | Trần tệp G2 ở phụ lục A, ngân sách ở §4. Dấu các tệp thực đổi và dấu phụ thuộc đổi theo byte thật. Nghĩa vụ đề độc lập chuyển cho phần kín ở phụ lục C | Hai biên nhận L0. Phép kiểm công khai ADR-0062 §3 trên đường cũ. Dấu lịch sử và phát lại chéo. Trước khi đạt phụ lục C, không ai nói thứ tự ghi đã qua đề độc lập |
| [ADR-0058 §§4, 6](ADR-0058-q10-cau-hoi-va-hau-kiem-q07.md), [ADR-0059 §§5, 7](ADR-0059-q07-giu-lich-su-hai-dau.md), [ADR-0061 §5](ADR-0061-q07-su-dung-phan-tich.md), [ADR-0062 §4](ADR-0062-q07-kiem-tra-truoc-khi-ghi.md): có bên giữ lịch sử độc lập trước mã | Hoãn cho phần kiểm kỹ thuật | Không gọi lịch sử là đã giữ độc lập |
| ARCHITECTURE A.1, [ADR-0055 §§1, 2](ADR-0055-hai-ai-danh-muc-gia-lap.md), [ADR-0060 §1 mục 2 và §6](ADR-0060-vn30-ba-ho-so-dai-han.md): không thi công mới, ba hồ sơ từ đủ VN30 trong Giai đoạn 1, phân công và ngân sách cũ | Từng gói được thi công khi có lệnh BUILD riêng trên #148. VN30 thành mốc riêng | Lệnh cấm với mọi mã khác. Yêu cầu VN30 còn nguyên |

Điều khoản cũ không trái với ADR này thì vẫn áp dụng đủ. Còn chỗ trái mà bảng chưa nêu thì, chỉ trong bốn gói và trên lịch sử giả lập này, ADR này được áp dụng ở đúng chỗ trái. Chỗ ấy phải nêu trong lệnh BUILD, phát hiện sau thì nêu trong PR, và người chấm L-09 phải kiểm. Ở những điều sau, điều khoản cũ luôn thắng: LAWS ngoài đoạn dưới đây, B-02, B-03, phủ quyết rủi ro, tách ba vai ở §2, mọi kết quả và dấu lịch sử, lệnh cấm hồ sơ thật và thực thi thật.

**Đoạn thêm vào LAWS, chỉ Chủ sở hữu gộp.**

> **Ngoại lệ hữu hạn theo ADR-0069.** Chủ sở hữu mở lại đúng một việc đã dừng: đường Q07, Q12, Q13, Q14 của [ADR-0064](ADR-0064-mot-lich-su-quyet-dinh-ke-hoach-tai-san.md), kể cả thứ tự ghi của Q07 ở gói L0, theo phạm vi viết lại trong [ADR-0069](ADR-0069-dich-giai-doan-1.md). Riêng việc ấy, chia thành bốn gói G2, G3a, G3b, G4, thay các quy tắc tương ứng ở phần mệnh lệnh thường trực (đóng gói khi hết giới hạn, không giao lại việc đã đóng, không cứu suất đã đóng), ở L-07 (tên mới) và ở mục Giai đoạn 1 của phần Phân vai xây dựng và vận hành (không giao lại việc có biên nhận), chỉ trong phạm vi cần để giao lại, thi công theo lệnh riêng, nộp, chấm và nghiệm thu kỹ thuật. Giữ nguyên L-09, L-10 và mọi kết quả lịch sử, không kết quả nào đổi thành đạt. Ngoại lệ chỉ cấp kết luận kỹ thuật. Loại công việc khóa trước khi thấy đáp án. Phép thử nào dùng kết quả kinh tế để chọn phương pháp, tham số, mẫu hay quyền vận hành thì theo L-05, L-06 và không được chuyển loại về sau. Mỗi gói tối đa ba vòng chấm, tính cả lần sửa sau nghiệm thu, cộng dồn qua mọi PR, nhánh, tác giả và cách chia việc. Nghiệm thu cuối tối đa hai lượt, bằng các đề đã khóa cùng lúc trước khi viết gói ghép. Hết lượt, hoặc hết ngày 31/01/2027 giờ Việt Nam mà chưa công bố đủ kết quả đạt và nhật ký, thì ngoại lệ tự hết. Không là tiền lệ cho gói khác.

## Phụ lục C. Nghiệm thu

Chạy ở tiến trình mới, trên một commit, một môi trường, một bộ dấu, sau khi cả bốn gói đã gộp. Đạt khi cả phần công khai và phần kín đạt.

1. **Phần công khai.** Mọi ca của bốn hợp đồng đạt, mọi bản sai của chúng trượt.
2. **Phần kín.** Sau khi bốn hợp đồng đã khóa và G2, G3a, G3b đã gộp, trước khi viết mã G4, GPT4 khóa cùng lúc: đề 1, đề 2 tương đương, một đề dự phòng, đáp số từng trường, máy chấm. Công bố dấu băm và thứ tự dùng. Không đổi sau đó. Đáp số tính từ hợp đồng. Người giữ đề không dùng mã, đầu ra hay nhật ký của ứng viên để tính đáp số, chọn ca hay loại ca. Hai mức giá 6.309 và 11.480 đồng do người viết dò ra nên không được dùng làm đề. Đề và đáp số không gửi cho người viết mã hay điều phối trước khi chạy.
3. Mỗi đề có bốn cặp lịch sử, hai nhánh chỉ khác một đầu vào: ngày thu làm đổi mua hay giữ; ngày thu làm đổi giữ hay bán tự nguyện; ngày thu khác nhau mà một cổng khác chặn nên hành động như nhau; bán nốt trước hay sau hạn. Ở hai cặp đầu, mọi cổng khác thông ở cả hai nhánh, kể cả phép kiểm đủ tiền. Ở cặp đầu, nhánh mua phải có ít nhất một lần khớp tăng, nên vị thế hai nhánh khác nhau.
4. Mỗi đề có, cho từng điều ở §3, ít nhất một cặp ca theo điều 2 của phụ lục A với số khác ca công khai, kể cả vi phạm theo từng vị trí như điều 2 ấy quy định. Cặp ca được dừng sớm hơn một lịch sử trọn, nhưng phải chạy qua điểm vào của bản ghép G4, trừ ngoại lệ đã nêu ở điều 2 ấy, để lộ cả lỗi truyền thiếu dữ liệu giữa các gói. Riêng điều 5 cần cặp có trạng thái nghiệm ngược khác nhau mà hành động như nhau. Riêng điều 10 chạy qua điểm vào của G2 và so với kết quả của nền `600c19e`. Trước khi khóa, máy chấm phải cho một bản đúng đạt, làm trượt ít nhất một bản sai bỏ đúng từng điều, và làm trượt các bản sai ở nơi gọi như điều 2 ấy quy định.
5. Đề 1 chạy một lần. Trượt thật thì sửa một lần qua L-09, rồi chạy đề 2 một lần. Trượt nữa thì dừng. Mọi ca hợp lệ đã lộ, kể cả từ đề hỏng, thành hồi quy bắt buộc và phải đạt trước khi mở đề kế.
6. Đề hỏng khi ghế không viết mã, không giữ đề, không điều phối chứng minh không hành vi nào thỏa đề ấy. Đề dự phòng thay đúng vị trí đề hỏng, tối đa một lần. Không còn đề dùng được thì dừng. Ứng viên sai ở chỗ không liên quan lỗi đề thì vẫn là trượt thật và mất lượt. Biên nhận ghi mọi lần chạy.
