# ADR-0059 · Q07 giữ đúng lịch sử quyết định T0 và hậu kiểm T1

Ngày đề xuất 25/12/2026 · **PROPOSED · DESIGN ONLY · NO BUILD · NOT IMPLEMENTED · NOT VALIDATED**.

ChatGPT (OpenAI) soạn theo [ủy quyền và biên nhận #148](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/issues/148#issuecomment-8057487146). Nền `b8f9103ff69b8238063652b284950c83bff9c163`, cây `f7d3d4f0f5e3b7a645a5125317f14a735cbf97d9`. Cụ thể hóa [ADR-0058 §4](ADR-0058-q10-cau-hoi-va-hau-kiem-q07.md). Bổ sung cách giữ và kiểm hai bản, không thay thế ADR hoặc hợp đồng hiện hành. Nếu được gộp, chỉ có hiệu lực thiết kế.

## 1. Vì sao phải giữ hai bản

Quyết định có thể được phát lại đúng dù người chấm nhận nhầm nhánh hậu kiểm. Ngược lại, đọc lại kho hiện tại ở giờ quyết định có thể làm sai một quyết định đã khóa đúng. Cần trả lời riêng ba câu hỏi. Đã quyết định gì trên bản nào? Đến hạn xét, từng căn cứ còn dùng được không? Bên nào có thể chọn hoặc thay bản dùng để chấm?

Đối chứng nội bộ trên [mẫu P1 giả lập](../../tests/test_q05q07_slice.py#L53-L86), xem dấu kết quả tại #148. Đây là quan sát về mã hiện hành sau #225. Các bản sao trong phép đo không chứng minh việc giữ độc lập.

| Chỉ đổi một điều | Kết quả quan sát | Yêu cầu rút ra |
|---|---|---|
| T0 đã khóa 152 dòng. Nối thu hồi quyền người xác minh cùng giờ hoặc muộn 1 µs | Đồng giờ làm phát lại lệch 9 trường và mất cả 3 cảnh báo mất xác minh. Muộn 1 µs thì phát lại khớp và hiện đủ 3. Cả hai bị chặn chấm. Đầu chuỗi cuối giống nhau | Phát lại trên bản cũ. So trạng thái cũ với trạng thái mới. Chỉ sửa phát lại có thể làm mất lý do chặn còn lại |
| T1 đã giữ 156 dòng, trong đó 155 có mốc biết. Nối lời khai FAIL ở dòng 157 đúng giờ xét | Đọc mới khiến hiện vật chưa có giờ ở cuối sổ có mốc. F_MECH_GP chuyển từ SUPPORTED sang chưa phân định. Bản giữ không đổi. Muộn 1 µs chỉ tác động khi đến giờ mới | Giữ cả phần chưa đủ điều kiện dùng. Khóa vị trí trước khi tra mốc |
| Cùng quyết định, cùng lịch sử Q06, thay cả bộ giá thoát K5 bằng bộ khác tự khớp | Trên nền 776aeef3, giá vào 3.827 đồng, phí hai chiều 1%, giá thoát 3.750 hoặc 3.904 đồng cho hai dấu lãi lỗ khác nhau | Chỉ định trước nguồn và cách chọn. Giữ cả bộ thoát và bằng chứng áp dụng quy tắc |

[Nhật ký Q06](../../decision_support/q0607/facts_v2.py#L264-L298) nối dấu trước, loại và định danh, không trực tiếp đưa giờ ghi vào dấu chuỗi. [Phát lại](../../decision_support/q0607/paper.py#L525-L578) và [đối chiếu hai kho](../../decision_support/q0607/postmortem.py#L93-L140) có giá trị trong phạm vi hiện tại. Cùng truyền một nhánh cho cả hai bên có thể cho VERIFIED và MATCH với `independent_review_custody = NOT_ESTABLISHED`. [Lớp ngoài](../../decision_support/q05q07_slice.py#L506-L586) còn phụ thuộc dữ liệu thị trường. Không suy quyền chấm độc lập từ các cờ cũ.

## 2. Chỉ định trước và tách quyền

Trước khi có thể biết kết quả và trước lần chạy đầu, bên giữ độc lập nhận danh sách lượt phải có, mã từng lượt, hạn, đồng hồ và cách xử lý trễ, hỏng, thử lại. Gắn mỗi lượt với đúng đối tượng, kỳ, vai trò, phương pháp, nguồn, danh sách sổ bắt buộc, quy tắc xác định duy nhất vị trí chốt theo lịch ở cả hai đầu kể cả khi trùng giờ, quy tắc lấy phiên bản, cửa sổ giá, điều kiện từ chối và quy tắc tập hợp kết quả. Giữ cả lịch dự kiến lẫn thời điểm thực nhận. Khóa cách chọn dữ liệu tương lai, không điền trước trị số tương lai.

- Sổ của bên giữ ghi mọi lần bắt đầu trước khi cấp dữ liệu cho lượt, cả lần lỗi, từ chối, chạy lại, bỏ dở và nộp muộn. Không để người nộp tự đánh số lần chạy. Một mã chỉ đóng góp tối đa một lần theo quy tắc định trước. Truyền lại cùng lần, cùng nội dung chỉ trả biên nhận cũ. Cùng lần khác nội dung hoặc hai bản tự nhận chính thức thì cách ly và giữ cả hai. Cấm chọn lần có lợi. Lượt mới không thay lượt đã chốt.
- Mất biên nhận thì tra trực tiếp theo mã lần đã cấp. Chưa phân biệt được chưa ghi với đã ghi nhưng mất phản hồi thì giữ trạng thái chưa rõ. Không cấp lượt thay thế để né hạn. Đối chiếu sổ bắt đầu với sổ kết thúc và mẫu đã đăng ký theo cả hai chiều. Báo riêng tử số, mẫu số, lượt thiếu, trễ, ngoài mẫu, từ chối và xung đột. Không bỏ lượt thiếu khỏi mẫu hoặc gán lãi lỗ bằng 0. Thiếu dấu vết bao phủ các lần chạy thì không kết luận thành tích toàn mẫu.
- Bên giữ có thể dùng chung cho hai mốc nếu chứng minh được tách quyền ở cả hai. Người lập, người chọn kết quả và người chấm không được tự đổi nguồn, chỉ định, giờ nhận, bản giữ, con trỏ hay đường đọc. Kiểm quyền thực tế suốt khoảng liên quan, kể cả nhóm, quản trị, ủy quyền, khôi phục, xóa và tự cấp lại. Bên kiểm đọc trực tiếp phiên bản đã chốt qua quyền chỉ đọc. Hai tài khoản, hai AI, hai thư mục hoặc hai dấu giống nhau chưa chứng minh sự tách quyền.
- Phải có bằng chứng chính sách, quyền hiệu lực, lịch sử thay đổi và biên nhận từ đầu quản lý độc lập. Phân biệt có bằng chứng đạt, có phản chứng và thiếu bằng chứng. Hai trường hợp sau đều dừng chấm độc lập, ghi đúng lý do. Không giả định đã có bên giữ đáp ứng yêu cầu. L-09 kiểm thay đổi kỹ thuật, không kiêm chứng nhận lưu giữ.

## 3. Đóng từng mốc mà không tham chiếu vòng

Đề xuất hồ sơ bằng chứng có phiên bản riêng, lưu ngoài bản ghi V3 và Slice cũ. Mỗi bản giữ mang định danh lượt, lần, nguồn, sổ, phiên bản, giờ chốt, giờ nhận, vị trí, nội dung gốc và dấu đối chiếu. Giữ đủ byte được phép lưu để tái dựng, cả thứ tự, quy ước giải mã và bằng chứng quyền. Thiếu quyền lưu hoặc đọc lại thì ghi giới hạn, dừng kết luận cần bản đó. Danh sách dấu không thay thế nội dung.

1. **T0, trước tính.** Bên giữ chốt đầu vào K0 tại ranh giới đã định. Giữ riêng tiền tố từng sổ, giả thuyết đã đăng ký, điều kiện bác, hạn, khóa dữ kiện, lịch sử và chứng cứ Q06, giá vào K5, ánh xạ, khai báo, chính sách, cấu hình, mã, môi trường và bộ đánh giá. Mỗi phép tính chỉ đọc K0. Ghi rõ phần nào được phép biết tại T0.
2. **Sau tính, trước kết quả cần dự đoán.** Nối biên nhận riêng trỏ về K0 và lần đã cấp. Giữ nguyên đầu ra V3, Slice, sổ khóa tương ứng, quyết định hoặc từ chối, điều khoản kết quả, chi phí, vai và bất đồng theo phạm vi áp dụng. Phân biệt giờ dữ liệu, giờ chạy và giờ bên giữ nhận quyết định. Không dùng bản quyết định để tự xác nhận đầu vào của nó. Không chứng minh khóa kịp thì không tính như dự đoán trước.
3. **T1 ≥ T0, trước khi cho người chấm chọn hoặc xem đầu ra.** Bên giữ lấy K1 theo lịch và nguồn đã chỉ định, gắn đúng biên nhận quyết định. Giữ lịch sử đến ranh giới xét, quan sát, đính chính, quyền, thu hồi, hiện vật và cả bộ thoát. Tách hạn dự đoán, thời điểm dữ kiện đủ điều kiện biết, giờ xét và giờ nhận. Không lùi mốc để chữa thu nhận trễ. Kết quả xét là bản nối tiếp tham chiếu cả hai đầu, kèm phiên bản cách chấm và lý do cho từng kết luận.
4. **Riêng K5.** Giữ hai cửa sổ vào và thoát đúng mục đích. Với mỗi cửa sổ giữ dữ liệu thô, tập phiên và bản sửa có thể chọn, mốc nhận và giờ biết, nguồn, mã, ánh xạ, đơn vị, cách điều chỉnh, khai báo, điều kiện sử dụng, quy tắc và vết chọn giá. Đối chiếu với kỳ, điều khoản đã khóa và quyền từng đầu. Dựng lại việc chọn từ tập đủ theo chỉ định. Thiếu căn cứ tập này đầy đủ thì dừng kết luận lãi lỗ. Giá đối chiếu, khả năng khớp và khớp lệnh giả lập là các kết luận riêng.

## 4. Quy tắc dựng lại và so sánh

**Cắt theo vị trí rồi mới xét thời gian.** Với mỗi sổ chỉ nối thêm dùng chung, n và m là số dòng vật lý đã giữ ở K0 và K1. Vị trí tính từ 0, khoảng tương ứng là [0,n) và [0,m). Sổ rỗng có 0 dòng. Kiểm trước danh sách và định danh đã chỉ định, gồm nhật ký Q06, lịch sử và từng sổ đăng ký dùng chung. Thiếu sổ bắt buộc hoặc tráo định danh thì dừng. Với sổ đầu ra ghi sau khi tính, so từ vị trí đã giữ trong biên nhận quyết định. Phải có m ≥ n và toàn bộ n dòng đầu K1 khớp K0 đúng sổ, thứ tự, lần xuất hiện, giờ gốc kể cả vắng giờ, loại, định danh, nội dung và liên kết tới đối tượng gốc. Kiểm cả dữ liệu ngoài dòng nhật ký như phiên bản, hiện vật, từng lần đăng ký và toàn bộ ràng buộc của hiện vật. Không gộp hai lần đăng ký giống byte. Không lấy dấu cuối, địa chỉ bộ nhớ hoặc riêng kết quả truy vấn làm bằng chứng đủ. Không ép hai cửa sổ K5 khác mục đích hay hai sổ khác định danh thỏa quan hệ tiền tố.

**Đúng mốc.** Dựng lại chỉ mục và trạng thái từ phần đã giữ ở từng đầu. Không lọc một kho đang thay đổi bằng giờ T0 hoặc T1. Áp dụng [ADR-0056](ADR-0056-thoi-diem-q06.md) tại biên Q06, giữ chuỗi giờ gốc và múi giờ, không làm tròn phần dư. Giờ công bố, khả dụng, tiếp nhận và ghi khác nhau. Không suy đã biết ở T0 từ ngày công bố. Mốc không xác định ở bên nào của ranh giới thì chưa phân định. Với loại dòng được phép dùng cận trên, chỉ tìm dòng có giờ đầu tiên kế sau trong phần đang xét. Đuôi chưa có cận vẫn được giữ, chưa cấp quyền dùng. Không dùng dòng ở chỉ số m để đổi bản [0,m).

**Tách kiểm Q06.** [ADR-0048 §2](ADR-0048-bao-tri-thu-tu-ghi-q06.md) còn đòi đăng ký đứng trước lời khai, cận biết không muộn hơn giờ khai trong phần tới hết lời khai. Chính lời khai có thể đóng cận cho đăng ký đứng trước. NL09 thiếu giờ không được tính. Thu hồi xét đến mốc đang xét. Việc giữ đúng bản không tự chứng minh các điều kiện này đã được thực thi. Nếu thứ tự hoặc quyền chưa được chứng minh thì giữ chặn phụ thuộc. Không thay quy tắc Q06 qua ADR này.

**Cùng một lịch sử.** Mỗi đầu phải có bằng chứng các phần thuộc cùng lần chốt nhất quán. Mọi tham chiếu bắt buộc từ một phần sang phần khác phải trỏ đúng phiên bản đã có hiệu lực trong cùng bản hoặc bản trước đã giữ. Ví dụ, sổ quyết định có thể chứa khóa còn sổ dữ kiện bị cắt trước dòng được khóa. Hai tiền tố riêng lẻ hợp lệ vẫn phải dừng. Dùng bản bất biến nhất quán cho toàn lượt, kể cả hàm gọi lại, bộ nhớ đệm và lớp ngoài. Không đọc lại kho sống để bổ khuyết. Nếu không chứng minh được tính nhất quán thì từ chối, không tự lùi một sổ tìm tổ hợp khớp.

**So hai đầu.** Phát lại đúng mã và đầu vào K0 rồi đối chiếu đầu ra đã giữ. Dựng riêng K1 để chấm. So quyền của từng ID và từng chiều ở K0 với quyền tại K1, kể cả khi thu hồi đứng sau vị trí chốt nhưng mang đúng giờ T0. Không tính lại trạng thái ban đầu từ K1. Dòng thay thế không kế thừa PASS hay FAIL. Một phản chứng chưa giải đáp cho cùng kết luận có thể buộc tạm dừng kết luận theo điều kiện đã khóa, không tự gắn FAIL cho ID mới. Giữ khác biệt giữa mất xác minh, bị bác, xung đột, thiếu dữ kiện và trễ hạn.

## 5. Kiểm trước khi xuất và giới hạn kết luận

- Dẫn mỗi kết luận tới đúng căn cứ, quyền và bản đã dùng. Tách trạng thái phát lại, khớp lịch sử, giữ độc lập, đủ mẫu, dự đoán, giả định, kết quả sau phí và quyền công bố. Thiếu một trong hai bản hoặc thiếu bằng chứng giữ độc lập thì chỉ chẩn đoán trong phạm vi được phép. Sai bản, dữ liệu biến động trong khi đọc hoặc không xác định được phần bị ảnh hưởng thì dừng chấm cả hồ sơ. Không dùng số hay ID bị bác trong báo cáo. Giữ lý do và vị trí cục bộ gắn đúng lịch sử cho kiểm toán có quyền.
- Với hai bản hợp lệ, bằng chứng hỏng cục bộ chỉ dừng phần phụ thuộc. Giữ dự đoán độc lập còn đủ căn cứ. Thiếu giá thoát thì không chấm lợi nhuận. Thiếu điều kiện bắt buộc thì không cộng thành tích chung. Phải chuyển cảnh báo qua V3, Slice đến báo cáo cuối. Không dùng lãi để chứng minh cơ chế kinh tế, không hồi tố BH-26 vào P1, không tự ghi điểm học.
- Trước khi xuất, kiểm lại chỉ định, biên nhận, phiên bản các bản giữ, tính toàn vẹn kết quả cùng quyền sử dụng và công bố hiện hành. Ràng buộc phép xuất với chính phiên bản và quyền đã kiểm đến lúc xuất. Nếu có khoảng trống không kiểm soát, thay đổi trong lần đọc kể cả đổi rồi trả lại, hoặc không chứng minh được đường đọc cố định, giữ lại đầu ra và ghi lỗi. So dấu đầu và cuối đơn thuần chưa đủ.
- Một dòng mới hợp lệ ngoài ranh giới trên sổ nguồn không làm hỏng bản đã giữ. Nếu có thu hồi hoặc phản chứng mới ảnh hưởng kết luận đang định dùng, dừng phần đó ở hiện tại và nối bản đánh giá mới theo quy tắc đã định. Không sửa bản lịch sử, không công bố lại nội dung đã mất quyền. Phân biệt đọc lại lịch sử với dùng lại kết luận hôm nay.

## 6. Phép kiểm bắt buộc trước khi nghiệm thu một triển khai sau này

| Thử độc lập | Kết quả phải thấy tại nơi dùng |
|---|---|
| Bản sao nguyên vẹn, sổ rỗng hợp lệ, nối dòng ngoài phụ thuộc, hai múi cùng thời điểm | Cùng bản cho cùng kết quả. Không bác oan phần độc lập. Giữ được chuỗi giờ gốc |
| Đối chứng đủ quyền, đủ bản giữ, chỉ thêm ba dữ kiện FY2026 vào 152 dòng ban đầu | Phát lại khớp và chấm được phần hợp lệ tại T1. Không đòi K0 chứa cả ba dòng tương lai hoặc đòi hai đầu giống hệt nhau |
| Thu hồi sau khóa đúng T0 và T0 + 1 µs ở §1 | Phát lại từ K0 đều khớp. Tại K1 cả hai phải báo mất đủ ba xác minh và chặn chấm. Không đổi mất quyền thành sai trị số |
| FAIL ở T1 − 1 µs, đúng T1 trước và sau chốt, T1 + 1 µs, đuôi hiện vật thiếu giờ | Xét cả vị trí lẫn giờ. Không dùng hậu tố để đóng cận bản cũ. Khi FAIL đã đủ điều kiện trong bản xét, chặn F_MECH_GP dù trị số thuận hay nghịch, giữ F_OUT_NP độc lập |
| Chỉ nối NL09 thiếu giờ rồi một dòng có giờ độc lập | Giữ dòng NL09 nhưng không tính. Không tự cấp quyền hay chặn dự đoán đã đủ căn cứ khác |
| Đổi giờ nhưng giữ đầu chuỗi, đổi ràng buộc cùng byte, tráo thứ tự, thiếu hàng, m nhỏ hơn n, ghép lệch sổ, thay cả hai kho bằng một nhánh thuận lợi | Bắt sai khác hoặc thiếu chỉ định độc lập, không chấm theo bản tự khớp |
| Hai bộ thoát tự khớp, đổi riêng giờ biết, thiếu bản sửa, tráo vào và thoát, không xác định được bản chính thức | Chỉ dùng đúng bộ và giờ đã ràng buộc. Thiếu chứng minh thì giữ chặn, không chọn theo dấu lợi nhuận |
| Đổi rồi trả lại giữa hai lần đọc, đổi quyền trước xuất, bản giữ mất sau khi tính, người nộp còn quyền khôi phục | Không xuất phần thiếu quyền hoặc mất bảo đảm. Giữ lý do, không thay bản trước |
| Đủ ID nhưng thiếu lần chạy thua, mất biên nhận, truyền lại, trùng khác nội dung, từ chối, trễ, ngoài mẫu | Không xác nhận đủ mẫu khi thiếu nhật ký độc lập. Không đếm đôi hoặc đổi mẫu số |
| Mã cũ và mới, phát lại chéo, hoàn tác, thẻ v2 và XREPORT | Giữ thứ tự kiểm dấu và kết quả bất tương thích đã khóa. Không ghim lại để biến khác mã thành khớp |

## 7. Điều kiện mở việc riêng và hoàn tác

Chưa cấp quyền đổi mã, lược đồ, luật, dịch vụ lưu giữ, quyền truy cập hay quy trình CI. Không biến bản cũ thiếu biên nhận thành bản đã giữ độc lập. Giữ nguyên kết quả đo và mẫu số cũ, kể cả IQ24. Không công nhận chu trình hai kỳ [ADR-0055 §6](ADR-0055-hai-ai-danh-muc-gia-lap.md) hoặc năng lực đầu tư từ các phép thử này.

Trước triển khai phải có lệnh riêng trên #148 theo [ADR-0039](ADR-0039-bao-tri-loi-native-co-chung-cu.md) và ADR-0058 §6. Duyệt trước mọi ngoại lệ ngoài trần, tách phạm vi thứ tự Q06 theo ADR-0048. Khóa nền và môi trường thực, bên giữ và bằng chứng tách quyền, người viết duy nhất, tệp, phiên bản hợp đồng, nơi dùng, kỳ vọng và đề độc lập trước mã, hồi quy, điều kiện dừng và hoàn tác. Không kế thừa quyền hay ngân sách lần trước. Giữ năm PR đóng băng, 161, ADR-0050 WAIT_CUSTODIAN / NO_BUILD và lịch hiện hành. Không mở REAL/PIT, chi phí hay vận hành.

CI và L-09 độc lập khác nhà cung cấp phải kiểm đúng HEAD. Chỉ Chủ sở hữu quyết định gộp. Nếu rút thiết kế, đảo cùng lúc ADR này, ghi chú A.1 và dòng chỉ mục qua PR có kiểm độc lập. Bảo toàn biên nhận, dữ liệu đo và lịch sử Git.
