# ADR-0052 — Đo công khai sau khi khóa mã cho một đợt bảo trì ADR-0050

**2026-12-21 · PROPOSED / DESIGN_ONLY / NOT_IMPLEMENTED / NOT_VALIDATED / NO_BUILD**

ChatGPT (OpenAI) soạn theo yêu cầu của Chủ sở hữu, kế thừa ý tưởng sinh ca sau khóa mã của Claude Chat (Anthropic). L-09 và phê duyệt của Chủ sở hữu đang chờ tại thời điểm soạn. Đề xuất chỉ đổi cách kiểm kỹ thuật ba điểm R, N, V của [ADR-0050](ADR-0050-q08-q09-q10-bao-toan-the.md). Chưa cấp quyền viết mã, đo hoặc gộp. ADR-0050 giữ `WAIT_CUSTODIAN / NO_BUILD` cho tới khi đủ các điều kiện và lệnh tương ứng.

## 1. Quyết định và căn cứ

**Chỉ cho phép một đợt.** Khóa toàn bộ quy tắc và kỳ vọng trước khi viết mã. Khóa ứng viên cuối trước khi có thể biết giá trị chọn. Sau đó mới sinh mẫu công khai từ đúng một nguồn đã định trước. Hai nơi đo độc lập thực hiện một đợt, chỉ đối chiếu sau khi khóa riêng từng bước. Người bảo quản chứng cứ giữ bản gốc ngoài kho và không được lựa mẫu. Một máy cá nhân có thể dùng để điều phối. Việc giữ bản gốc và thực thi độc lập phải có chứng cứ riêng ở các môi trường đã được phép.

Với một máy dùng chung quyền quản trị, dấu tệp đúng chưa chứng minh cách ly. Giữ bí mật bản sao cũng không giải quyết việc bản gốc đã qua tài khoản chung. Ngược lại, người viết biết quy tắc công khai có thể tối ưu cho cả họ ca. Vì vậy phải kiểm toàn bộ nghĩa vụ bắt buộc, đo riêng phần mẫu mới và giới hạn kết luận ở đúng những gì quan sát được. Không gọi đây là đề kín, bằng chứng khái quát hóa, dự báo ngoài mẫu hay lợi thế đầu tư.

Nền thiết kế là [e3e63486](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/tree/e3e634863b79edf6622698838ea2809cc081204c), cây `602e5cc263171f4475674684e59ef5bce73e8661`. Thiết kế ADR-0050 đã được gộp qua [#208](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/pull/208). [Lệnh A1](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/issues/148#issuecomment-7885478260) chỉ đo nền công khai và đã hết quyền. Giữ `WAIT_CUSTODIAN` theo đường cũ. Không mở lại A1, W0, Phiếu 123 ở bước 0 hay Phiếu 124–125 đã khép.

### Hiệu lực của đề xuất sửa L-10

**DRAFT / PENDING_OWNER_LAW_CHANGE.** Bốn tệp cùng trình để chấm một nội dung nhất quán. Gộp tài liệu chỉ đưa thiết kế và điều khoản có điều kiện vào kho. Việc Owner chấp thuận nội dung sửa L-10 phải minh thị, gắn đúng HEAD được chấm và được lưu cùng bằng chứng gộp. Không suy chấp thuận riêng từ thao tác gộp. Quy tắc mặc định vẫn áp dụng cả sau gộp cho đến khi đủ toàn bộ điều kiện trước T0 và có lệnh T0 hợp lệ dẫn đúng quyết định này. Nếu thiếu chấp thuận, chứng cứ hoặc lệnh thì ngoại lệ không có hiệu lực. Khi đợt khép, chỉ còn quy tắc mặc định.

### Ngoại lệ tạm thời chỉ cho một đợt R, N, V của ADR-0050

| Điều kiện gốc giữ nguyên ngoài đợt R, N, V | Ngoại lệ sau khi kích hoạt đúng §2, chỉ cho đợt này |
| --- | --- |
| Riêng nghĩa vụ giữ đề kín có sẵn của R, N, V theo [L-10](../../governance/LAWS.md) và [chỉ thị 06/12](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/issues/148#issuecomment-7442999832), [09/12](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/issues/148#issuecomment-7545382851) | Chỉ với ba điểm này, khóa quy tắc, chọn sau khóa và bảo quản chứng cứ độc lập. Không thay chuẩn giữ đề chung hay L-09. Vẫn giữ riêng đáp án, bộ chấm và bản gốc khỏi người viết và tiến trình ứng viên. |
| ADR-0050 §5 khoản 2 và 4, điều kiện tương lai cuối lệnh A1 | Khóa trước mã hàm kỳ vọng xác định duy nhất đáp án cho mọi đầu vào hợp lệ. Sau khóa mới tính đáp án cụ thể cho mẫu mới. Lệnh mới phải thay minh thị đúng điều kiện giữ và khóa đề này. |
| ADR-0050 §5 khoản 5 | Hạn cuối của một lần sửa lỗi chặn có lệnh riêng sau rà soát là **trước khóa HEAD cuối**. Không sửa sau khóa hoặc sau khi biết mẫu. |

Đối chiếu từng điều kiện ở đoạn kết A1. Chỉ lệnh T0 hợp lệ mới thay phần tương lai sau đây.

| Điều kiện cuối A1 | Xử lý trong đợt duy nhất |
| --- | --- |
| Sau A phải dừng, ghế giữ đề chưa xác nhận | Giữ kết luận lịch sử. Không khởi động lại A, không xác nhận hồi tố. |
| Người giữ độc lập đủ điều kiện | Thay đối tượng giữ bằng hồ sơ quy tắc, kỳ vọng, bộ kiểm và chứng cứ gốc. Vẫn phải độc lập trước khi viết mã. |
| Đề mới khóa trước mã | Chỉ thay thời điểm có mẫu cụ thể. Khóa trước mã toàn bộ §3. Chọn và sinh sau khi đủ §4. |
| Lệnh riêng đúng phạm vi trên #148 | Giữ nguyên. Lệnh chuẩn bị, lệnh viết và lệnh đo là ba lệnh khác nhau. |
| Một người viết, một ứng viên | Giữ nguyên, kể cả giới hạn sửa của ADR-0050 §5 đã nêu trên. |
| STOP, L-09 khác hãng đúng HEAD, CI mã, Chủ sở hữu gộp | Giữ đủ, tách khỏi cổng tài liệu. Không cấp quyền bằng kết quả đo. |

Mọi phần còn lại tiếp tục áp dụng, kể cả L-05, L-07, L-09, trần tệp và hồi quy. Nếu cần kết luận chấm kín thì dừng. Khi các chỉ thị trên #148 xung đột, dừng có ưu tiên cao nhất. Không tự chọn lệnh mới hơn. Trước khi ghi ý định thì giữ chặn theo §2.1. Từ lúc ghi ý định thì khóa vĩnh viễn vị trí, vô hiệu hóa quyền của mọi biên nhận T0/T1 kể cả đang chờ, xử lý toàn đợt theo §5. Gộp tài liệu không tự sửa lệnh cũ.

## 2. Một mã đợt từ lúc cho phép chuẩn bị đến lúc khép

| Mốc | Điều kiện và quyền tối đa |
| --- | --- |
| Trước đợt | Cùng một PR gồm ADR này, một đoạn [B.5](../ARCHITECTURE.md), một dòng [chỉ mục](README.md) và hàng L-10. Cần CI, L-09 thật khác nhà cung cấp trên HEAD tài liệu cuối, Chủ sở hữu chấp thuận và gộp. Trước khi dùng quyền một lần, chỉ xem chứng cứ sẵn có hoặc phép thử vô hại có thẩm quyền riêng, không chọn xung cho đợt thật. |
| T0 · Chuẩn bị | Lệnh chuẩn bị hợp lệ đầu tiên trên [#148](https://github.com/tranngocthang12-gif/TRUNG-T-M-T-I-CH-NH-Financial-Intelligence-Media-Factory/issues/148) ghi rõ phần thay thế ở §1, bản đã gộp, mã đợt duy nhất, nguồn và bộ ba tương lai, ngân sách, người chịu trách nhiệm, hạn chót từng bước và phạm vi được phép. **Từ đây đã dùng quyền một lần.** Chỉ chuẩn bị và kiểm dụng cụ trong giới hạn lệnh. Cấp lệnh sau khi xác minh đủ thời gian cho từng mốc, kể cả CI và hạn sửa. |
| Trước khi viết mã | Hoàn tất §3, khóa hồ sơ, có biên nhận độc lập. Cần lệnh BUILD riêng trên #148 cùng mã đợt dẫn đúng dấu hồ sơ. Một người viết, một ứng viên. Mọi lần chạy trên nền đều phải được cấp quyền và dự toán rõ, không chạy lại A1. |
| T1 · Khóa cuối | Chốt HEAD, cây, byte nguồn, môi trường thực, kết quả rà soát và CI sau lần sửa được phép nếu có. Cần lệnh đo riêng cùng mã trên #148, xác nhận đúng khóa trước hạn §4. Quyền đo chỉ có hiệu lực khi toàn bộ điều kiện đủ. Không sửa tiếp hoặc đổi lịch. |
| T2 · Nhận nguồn | Chỉ bên thu nhận đã được phép mới truy cập nguồn công khai ngoài vùng chạy. Khóa biên nhận riêng rồi đối chiếu theo §4. Đủ mới sinh mẫu và kỳ vọng theo quy tắc đã khóa. |
| T3 · Đo và khép | Thực hiện §5 theo lịch cố định. Sau khi khóa chứng cứ, đối chiếu và ra kết luận thì hết quyền thực thi. Khép sớm khi STOP, hết hạn, thu hồi hoặc bỏ dở. Không cấp lại bằng mã, lệnh, nhánh, PR hay vòng khác. |

**Trước T0**, kiểm đủ hai nơi thực thi, bên bảo quản, lịch sử quyền, đường lấy nguồn và giờ đáng tin bằng chứng cứ vô hại có sẵn hoặc được phép riêng. Cần thử thành công việc lưu, truy lại bản gốc và nhận diện bản bị thay đổi. Không có bằng chứng thì chưa tiêu quyền. Những kiểm tra này không được dùng mã dự án, lập đề, chọn bộ ba thật hoặc cấp quyền bằng chính ADR này.

Từ T0, mỗi lệnh và biên nhận phải gắn với mã đợt, mốc, người có thẩm quyền, nhà cung cấp, phiên bản, ID, giờ UTC do máy chủ xác nhận, dấu nội dung nguyên byte và dấu bản trước. Lưu độc lập lịch sử quyền, thay đổi và truy cập từ khi lập vị trí duy nhất tại §2.1, trước khi ghi ý định phát T0, cho đến hết phân xử. Kiểm lại ở từng mốc. Thay lệnh đã khóa, mất quyền giữa chừng, dùng chung thông tin đăng nhập, thiếu một đoạn lịch sử, hai lệnh cạnh tranh hoặc không chứng minh được thứ tự đều buộc dừng. Không hợp thức hóa bằng dấu thời gian cục bộ, giờ tác giả commit hoặc xác nhận hồi tố.

**Tách vai.** Người bảo quản chứng cứ độc lập với người viết, không có quyền sửa mẫu, mã hoặc kết quả. Máy điều phối chỉ cần nhận bản sao có thể kiểm lại, không giữ quyền duy nhất đối với bản gốc. Có thể dùng nơi lưu độc lập đã được phép nếu chứng minh được chủ thể chịu trách nhiệm, quyền truy cập liên tục, khả năng đọc lại và phát hiện sửa đổi. Người viết không quản trị nơi lưu. Ghế lập kỳ vọng khác hãng người viết. Hai nơi đo thuộc hai nhà cung cấp khác nhau, độc lập với người viết và với nhau, không dùng chung phiên, vùng ghi hoặc đầu ra. Xác minh bằng chứng thực thi thực tế. Hai trình thông dịch trên một máy và hai lời tự khai chưa đủ. Người tạo hoặc đóng góp vào đối tượng được chấm không tự chấm đối tượng đó. L-09 tài liệu và L-09 mã là hai việc riêng.

### 2.1. Bảo quản khi chỉ có một máy cá nhân

Máy cá nhân chỉ điều phối và kiểm bản sao. Hai nơi đo gửi thẳng bản gốc tới kho ngoài GitHub do bên bảo quản độc lập quản trị. Mỗi nơi chỉ nộp bản của mình, không có quyền đọc kho của bên kia. Bên đối chiếu chỉ nhận bản sao đúng phạm vi sau khi cả hai đã khóa riêng bước tương ứng. Chỉ chuyển tiếp kết luận và bằng chứng đã duyệt cho bước sau. Người viết và tài khoản quản trị máy cá nhân không được thay chính sách, khôi phục tài khoản giữ kho, sửa hoặc xóa bản gốc, rút hạn giữ hay vô hiệu hóa khóa giải mã. Kiểm cả quyền kế thừa và quyền quản trị nhà cung cấp. Nếu không tách được các quyền này thì dừng. Không đòi máy cá nhân thứ hai, không tự mở tài khoản hay dịch vụ trả phí.

**Chứng cứ phải dẫn trong T0.** Trước lệnh, bên kiểm ký và giữ riêng bảng đối chiếu ID bên giữ, bên kiểm, hai nơi đo và từng miền quản trị. Đính kèm ngoài kho bản xuất chính sách và quyền thực có xác thực của nhà cung cấp, gồm tài khoản gốc, vai trò kế thừa, ủy quyền khẩn cấp, khôi phục tài khoản, quản trị khóa, bản sao lưu và quyền phục hồi ảnh chụp. Kèm cấu hình khóa phiên bản, hạn giữ, nhật ký quản trị và biên nhận phép thử khoản 4. T0 chỉ dẫn ID và dấu hồ sơ đã xác minh, không đăng dữ liệu quản trị riêng. Nếu người viết, Chủ sở hữu hoặc quản trị viên chung có thể sửa hoặc thay cả bản gốc lẫn bằng chứng đối chiếu, khôi phục quyền truy cập chéo, đổi chính sách giữ hoặc ngắt khả năng đọc thì dừng. Khác tài khoản cùng đám mây không tự chứng minh độc lập.

1. **Chống chọn lại đợt.** Trước T0 chốt một kênh phát lệnh có thẩm quyền và một vị trí ghi duy nhất theo kho và ADR-0052, độc lập với tên đợt. Trước khi kênh này đăng một lần, bên giữ ghi ý định phát cùng nguyên byte nội dung và đích bằng một thao tác nguyên tử chỉ thành công khi vị trí còn trống. Bản ghi đầu gắn với định danh kho và ADR, bản ghi sau phải dẫn dấu bản trước. Ý định không cấp quyền. Đối chiếu ID, tác giả, giờ và thân phản hồi với lần đọc độc lập trên #148. Chỉ lệnh hợp lệ đầu tiên tiêu quyền. Đăng mà không xác định được kết quả, lệnh cạnh tranh, sửa, xóa hoặc lịch sử khuyết thì khóa vị trí, không phát lại. Các lệnh tiếp theo có vị trí riêng theo từng bước, cùng gắn vào đúng lệnh đầu.
   Trước khi ghi ý định, nếu hai nơi bất đồng thì không phát T0. Bên kiểm độc lập đối chiếu bản gốc và ký kết luận kèm căn cứ. Chỉ người có thẩm quyền phát lệnh đã định mới được xem xét tiếp khi chứng cứ đầy đủ, cả hai nơi xác nhận cùng kết luận và sổ chứng minh chưa từng ghi ý định hay phát lệnh. Không xử lý bằng bỏ phiếu.

   Từ khi ghi ý định, giữ bản đã ký ngoài kho trước khi gửi. Lưu độc lập nội dung yêu cầu, phản hồi, sự kiện máy chủ và kết quả đọc lại. Không lưu thông tin đăng nhập. Nếu lệnh mất trước khi xác minh xong, chỉ phục dựng lịch sử bằng các bản này để phân xử. Ghi rõ phần không thể xác minh, kể cả khi chưa biết lệnh đã đăng thành công hay chưa. Khóa vĩnh viễn vị trí của ngoại lệ, không ai được giải khóa, đăng lại, cấp bù hoặc đổi mã đợt. Áp dụng cả khi mất lệnh sau xác minh. Bản phục dựng không có hiệu lực thay lệnh.

2. **Chống thay bản.** Ghim danh mục phải nộp và hạn từng bản trước bước tương ứng. Dùng một vị trí cho mỗi đợt, mốc, nơi, loại và số thứ tự. Chỉ nhận lần tạo đầu tiên, giữ riêng mọi nỗ lực khác và dừng khi tranh ghi. Khóa ghi một lần, đọc nhiều lần cho đúng phiên bản tới hết phân xử. Ghim kho, ID phiên bản, số byte, SHA-256, người gửi, giờ và biên sai số, hạn giữ, số thứ tự và dấu biên nhận trước. Bên giữ đọc lại đúng phiên bản, đối chiếu byte rồi ký biên nhận. Không tra bản mới nhất để chấm. [Khóa đối tượng theo phiên bản](https://docs.aws.amazon.com/AmazonS3/latest/userguide/object-lock.html) vẫn có thể cho thêm phiên bản hay dấu xóa. Phải kiểm lịch sử đầy đủ và dừng nếu xuất hiện một trong hai.
3. **Chống mất lịch sử.** Lưu nhật ký liên tục có ký xác thực cho cả sửa quyền, truy cập, lần bị từ chối và sự kiện quản trị. Trước mỗi lần trao đổi và khi khép hồ sơ, bên kiểm độc lập với quản trị kho nhận và giữ riêng biên nhận đã ký kèm số bản và dấu cuối nhật ký. Đối chiếu chuỗi từ mốc trước với danh mục phải nộp và nhật ký gốc của nhà cung cấp đến hết phân xử. Thiếu dấu cuối, bị cắt đuôi, không chứng minh được tính liên tục hoặc không còn đọc được thì dừng. Hai ảnh quyền đầu và cuối giống nhau không đủ.
4. **Thử trước T0.** Dùng dữ liệu vô hại ở vùng thử riêng có cùng chính sách. Đối chiếu chủ thể và quyền thực, thử hai lần ghi đồng thời, ghi đè, xóa, đọc chéo, đọc lại đúng phiên bản, phát hiện đổi một byte, thay quyền rồi trả lại, thiếu bản giữa và cắt bản cuối. Phải có chứng cứ từ cả hai nơi và bên giữ. Nhật ký tự lập trên máy cá nhân chỉ dùng kiểm logic. Thử không được chiếm vị trí thật.

## 3. Khóa trước mã và tiêu chí có thể bác bỏ

Ghim commit và cây nền thực tế sau gộp, từng tệp và phụ thuộc, phiên bản môi trường, quyền dữ liệu, người thực hiện, hạn, dự toán số lần gọi kể cả tiến trình con, lỗi và đường hoàn nguyên. Khóa nguyên byte bộ sinh, miền hợp lệ, bộ kiểm, hàm kỳ vọng, cách ánh xạ từ nguồn, thứ tự, cỡ mẫu, kiểm trùng, chuẩn đầu ra, sai khác duy nhất cho phép và cách xử lý ngoại lệ. Lưu ngoài kho bản gốc cùng bảng SHA-256 và biên nhận trước khi giao người viết. Không lấy kết quả ứng viên làm đáp án.

**Ba phần có kết luận riêng.** Ca đã công bố chỉ dùng hồi quy. Liệt kê và kiểm đủ mọi lớp bắt buộc của ADR-0050 §§2–4, cả đường đi được phép và phải chặn. Mẫu sinh sau khóa chỉ bổ sung biến thiên trong miền đã định. Khóa cách nhận biết trùng về hành vi và mức phủ trước mã. Chứng minh còn đủ tổ hợp hợp lệ sau khi loại ca cũ khỏi miền sinh. Cùng nhánh R, N hoặc V vẫn có thể khác về quan hệ dữ kiện, thời điểm, tập lý do hoặc bất biến được kiểm. Mẫu trùng ca cũ, chỉ đổi nhãn, không tới được nhánh cần xét, thiếu hoặc vượt số lượng đều làm phép đo không hợp lệ. Không loại hàng khó, đổi mẫu số hay bốc lại.

| Nghĩa vụ | Đối chứng tối thiểu phải phân biệt |
| --- | --- |
| R · Mẫu số | Q06 chưa đủ phải giữ chặn sớm. Q06 đủ và tổng bằng 0 phải giữ mọi lý do độc lập, thêm đúng một `UNDEFINED_DENOMINATOR:revenue`, kết thúc một lần. Không đánh đồng với riêng nội địa bằng 0. |
| N · Giờ N1 | BASELINE giữ giờ cầu. S1/S2 lấy giờ muộn nhất của cầu và bảy nguồn được chọn, xử lý bằng giờ theo thứ tự đã khóa. Kiểm tại đầu vào định giá và từng ô, kể cả cú sốc 0. Đổi nhãn sau tính phải bị phát hiện. |
| V · Tỷ trọng | Phân biệt số 0, `null` đủ mọi điều kiện §2, vắng khối đọc, vi phạm hợp đồng và EV dương bị làm tròn về 0. Giữ thứ tự lý do và phép đối soát riêng. Dừng nếu nơi nhận không tương thích. |

Bên độc lập kiểm bằng phép tính hoặc bất biến tách khỏi thuật toán đang sửa. Trước BUILD phải chứng minh dụng cụ bắt được sai lệch có chủ đích cho từng nghĩa vụ, kể cả lỗi này che lỗi khác. Đối chiếu đường đúng, đường bị chặn và đường không liên quan. Ghi rõ phần chưa kiểm. Không dùng A1 thay phép hoàn nguyên hoặc thay dữ liệu của đầu vào mới. Chỉ dẫn lại chứng cứ A1 đúng dấu khi có lệnh cho phép và chứng minh so sánh được từng phần.

Giữ trần ADR-0050 §5 khoản 3. Chỉ xét ba vị trí trong adapter, kiểm thử bổ sung đúng tệp cũ và phụ lục tích hợp nếu cần. Không đổi CI, lõi, bảng ghim hoặc fixture lịch sử. Tuần tự hóa khi đụng nguồn chung ADR-0048/0049. Nếu cần vượt phạm vi thì dừng trước khi viết.

## 4. Nguồn chọn duy nhất và điều kiện thời gian

**Chọn mạng [drand default](https://docs.drand.love/developer/), do League of Entropy vận hành.** Mạng này có khóa công khai nhóm và liên kết giữa các vòng. Dùng khóa nhóm để xác minh bản tin, TLS để xác thực kênh tải. Hai cổng chuyển tiếp và hai thư viện kiểm cùng một mạng không tạo thành hai nguồn ngẫu nhiên độc lập. Vẫn cần hai nơi thực thi khác hãng theo §2.

[Quicknet](https://docs.drand.love/docs/cryptography/) có vòng độc lập, thiếu liên kết mà phép đo này chọn kiểm. [NIST Beacon 2.0](https://csrc.nist.gov/Projects/interoperable-randomness-beacons/beacon-20) đã cho kết quả kiểm chữ ký lịch sử phù hợp. Chứng thư trong mẫu chỉ có EKU xác thực máy chủ TLS, chưa đạt yêu cầu về vai trò ký xung theo chính sách đã xét và [RFC 5280 §4.2.1.12](https://www.rfc-editor.org/rfc/rfc5280.html#section-4.2.1.12). Không dùng hai nguồn này làm dự phòng. Không chuyển mạng nếu đợt đã bắt đầu. Các quan sát kỹ thuật chỉ dùng xét khả năng tương thích.

### 4.1. Danh tính mạng và bộ ba vòng

| Thành phần phải ghim | Giá trị |
| --- | --- |
| Mã mạng và chế độ | `default`, `pedersen-bls-chained`, BLS12-381 |
| Dấu chuỗi | `8990e7a9aaed2ffed73dbd7092123d6f289930540d7651336225dc172e51b2ce` |
| Khóa công khai nhóm | `868f005eb8e6e4ca0a47c8a77ceaa5309a47978a7c71bc5cce96366b5d7a569937c529eeda66c7293784a9402801af31` |
| Giá trị khởi đầu của mạng | `176f93498eac9ca337150b46d21dd58673ea4e3581185f869672e59fa4cb390a` |
| Thời gian UNIX theo UTC | Vòng 1 bắt đầu tại `G = 1595431050` giây. Chu kỳ `P = 30` giây. Giờ danh định `U(r) = G + (r − 1)P`. |

Trước T0, đối chiếu [thông tin mạng công bố](https://docs.drand.love/developer/API-v2/drand-http-api/), cấu hình ghim trong [thư viện drand](https://github.com/drand/drand-client/blob/v1.4.2/lib/defaults.ts) và thông tin nhận ở hai cổng. Tính lại dấu chuỗi theo [cách mã hóa của drand](https://github.com/drand/drand/blob/v2.1.9/common/chain/info.go). Kiểm riêng tên mạng và chế độ. Không tự tin khóa do chính bản tin cung cấp. Ghim nguồn thư viện, phiên bản, mã băm bộ kiểm và môi trường trước khi sử dụng. Nếu khác cấu hình, có thông báo ngừng, sự cố khóa chưa phân xử hoặc chưa đủ quyền nguồn thì dừng.

T0 ghi duy nhất ba vòng tương lai liên tiếp `j−1, j, j+1` và ba giờ danh định. Cả ba phải sau thời điểm khóa. Không chọn vòng đã khảo sát. Chỉ vòng giữa cung cấp giá trị chọn sau khi hai vòng kề đã xác minh. Liên kết chữ ký trước không phải cam kết trước của NIST. Không dùng số lượt GitHub, SHA Git, giờ máy, vòng mới nhất, vòng gần nhất hoặc ca đã biết.

### 4.2. Chứng minh thứ tự bằng hai cận thời gian

**Cận trên của khóa.** Bên giữ nhận đúng một hồ sơ T1 đã chốt. Hồ sơ gắn mã đợt, ba vòng, dấu quy tắc và kỳ vọng trước mã, nền, HEAD, cây, bảng dấu nguồn và môi trường, CI, rà soát, lệnh đo đã đăng cùng các biên nhận §2.1. Lệnh đo tham chiếu dấu ứng viên. Hồ sơ cuối mới bao gồm lệnh đo, không tự băm chính nó. Sau khi ghi nhận duy nhất và đọc lại, bên giữ lấy dấu giờ độc lập trên dấu byte hồ sơ cùng biên nhận ghi. Lưu bản gốc yêu cầu, phản hồi và căn cứ xác thực. Dấu giờ chứng minh sự tồn tại của nội dung. Sổ độc lập mới xác định bản nào có hiệu lực.

Ghim trước T0 đúng một dịch vụ cấp dấu (TSA), định danh chứng thư, chính sách, định dạng hồ sơ và danh mục chữ ký bắt buộc cho vị trí dấu T1. Chỉ nhận một yêu cầu và một phản hồi đúng vị trí. Nếu có hai bản tranh cùng vị trí thì giữ cả hai để phân xử và dừng, kể cả trùng `genTime`, trùng dấu nội dung nhưng khác TSA, chính sách, vai trò hay chữ ký phụ. Từ chối trường trùng, chữ ký ngoài danh mục hoặc bất kỳ cách hiểu không duy nhất nào. Không chọn bản thuận lợi, không lấy giờ bằng nhau làm bằng chứng đồng nhất.

Với [RFC 3161 §2.4.2](https://www.rfc-editor.org/rfc/rfc3161.html#section-2.4.2) và [RFC 5816](https://www.rfc-editor.org/rfc/rfc5816.html), kiểm chữ ký, đúng vai trò ký dấu giờ, chuỗi tin cậy và trạng thái thu hồi tại thời điểm liên quan, chính sách, dấu dữ liệu và số dùng một lần của yêu cầu. Cận trên là `genTime + accuracy`. Nếu thiếu trường độ chính xác thì cần cận theo chính sách được xác thực. Không mặc định bằng 0. Dịch vụ tương đương phải chứng minh cùng thuộc tính. Không dùng chứng thư tự cấp tại máy cá nhân làm căn cứ giờ thực.

Ghim trước T0 danh sách mốc cần kiểm, nguồn giờ, chính sách, nơi giữ độc lập, đơn vị và hạn. Với từng mốc bắt buộc đến hết T1, dùng cận trên UTC đã kiểm `kᵢ + δᵢ`, gồm cả sai số và độ phân giải. Có thể dùng dấu giờ chung nói trên để chặn trên các sự kiện đã chứng minh hoàn tất và ràng buộc trong hồ sơ trước khi đóng dấu. Không áp cho sự kiện xảy ra sau đó. Gọi `L` là giá trị lớn nhất của các cận, kể cả dấu giờ cuối và xác nhận bắt buộc của bên kiểm. Bên kiểm ký xác nhận cuối trên dấu hồ sơ đã ghi duy nhất, dấu giờ đã nhận và dấu cuối nhật ký tương ứng, với giờ UTC và sai số có căn cứ riêng. Đây là mốc cuối tính vào L. Không đòi dấu giờ tự bao gồm chính nó. Chưa đủ căn cứ cho bất kỳ mốc nào thì dừng.

Mỗi mốc i phải có cận trên UTC đã xác thực. Với phép đo hai phía, ghi miền [lᵢ, uᵢ]. Khi dùng tâm kᵢ và biên δᵢ, yêu cầu `δᵢ ≥ 0` hữu hạn, đủ bao cả sai số và độ phân giải, `lᵢ = kᵢ − δᵢ`, `uᵢ = kᵢ + δᵢ`. Với nhiều ràng buộc bắt buộc trên cùng mốc, quy ước lᵢ = −∞ riêng với chứng cứ chỉ chặn trên và kiểm `max(lᵢ) ≤ min(uᵢ)` trong nhóm trước khi dùng. Nếu giao rỗng, thiếu biên, vượt trần sai số đã duyệt hoặc trái thứ tự nhân quả thì dừng. Dùng cận trên bảo thủ lớn nhất của toàn bộ hồ sơ cho L, không chọn cận nhỏ để cứu hạn.

**Cận dưới của nguồn.** Với mỗi vòng r, cần bằng chứng độc lập theo mô hình tin cậy đã duyệt rằng chưa thể biết giá trị trước `B(r) = U(r) − E(r)`. E(r) là cận không âm của độ sớm tối đa. Ví dụ về điều kiện đủ theo [mô hình drand](https://docs.drand.love/docs/security-model/), với từng cấu hình còn có thể ký, trong n bên giữ phần khóa, ít nhất `n − t + 1` bên giữ an toàn phần khóa và không tạo phần ký trước B(r), kể cả khi [sinh bù](https://docs.drand.love/docs/specification/). Khi đó chỉ còn tối đa `t − 1` bên có thể ký sớm, chưa đủ ngưỡng t. Phải kiểm bằng chứng độc lập như hồ sơ vận hành ký xác thực, có đủ phạm vi và thời hạn cho cấu hình, việc chuyển nhóm và khóa cũ, giới hạn đồng hồ so với UTC và quy tắc thực thi trong cả khoảng liên quan. Giả định an toàn của mạng phải còn hiệu lực. Không thu phần khóa riêng.

Đồng bộ tương đối giữa các nút không cho cận tuyệt đối theo UTC. Chữ ký xác nhận vòng và nội dung. Giờ tải, lần đầu nhìn thấy, chu kỳ 30 giây, khoảng đệm 120 giây và các bản tin lịch sử đều không xác lập E(r). **Khi soạn chưa có cận E(r) đã kiểm cho mạng default.** Trước T0 phải có căn cứ bao phủ thời gian dự kiến và cách kiểm liên tục đã chấp thuận. Tại T1 và trước khi sinh mẫu phải xác minh lại theo chứng cứ thực tế. Thiếu cận, có dấu hiệu lộ sớm, sự cố khóa hoặc sai thứ tự thì dừng.

**Điều kiện tối thiểu trước T0.** Bên kiểm phải xác thực chủ thể, chữ ký, cấu hình và thời hạn của hồ sơ nguồn, nêu cận số cho từng khoảng có thể chọn cùng phép suy ra E(r), phạm vi phủ của từng cấu hình và cách phát hiện mất giả định. Phải có hồ sơ thời gian độc lập, dịch vụ đóng dấu và chính sách cụ thể, chứng cứ thử neo UTC và sai số ở cả hai nơi theo §4.3. Ghim dấu các hồ sơ này trước lệnh. Hai nơi kiểm riêng và ký cùng kết luận. Không ấn định vòng trong thử nghiệm trước T0. Chỉ điền ba vòng một lần trong thủ tục phát T0 khi chốt ý định bất biến theo §2.1, kiểm các cận thực sự phủ trọn ba vòng này trước khi đăng. Thiếu một mục thì không phát lệnh, không tự đặt cận.

**Điều kiện đồng thời.** Gọi `T = U(j)`. Quy về cùng đơn vị thời gian nguyên, làm tròn cận trên lên và cận dưới xuống. Chỉ nhận khi

```text
L < min(T − 120 s, B(j−1), B(j), B(j+1))
```

Khi đó thời điểm khóa thực không muộn hơn L và L sớm hơn mọi thời điểm có thể biết theo giả định đã kiểm. Dấu bằng cũng dừng. Nếu cả ba vòng có cùng E, hạn là `min(T − 120 s, T − 30 s − E)`. Ví dụ số học giả định E bằng 100 giây và L bằng T trừ 125 giây. Chỉ xét vòng giữa sẽ cho qua, nhưng vòng đầu có thể đã lộ từ T trừ 130 giây nên phải dừng. Không chọn lại vòng để bù.

### 4.3. Thu, lưu và kiểm tra

1. Tại mỗi nơi, dùng [API v1](https://docs.drand.love/developer/API-v1/drand-http-api/) qua HTTPS đến đúng `api.drand.sh` và `drand.cloudflare.com`. Đường dẫn `/{dấu_chuỗi}/public/{r}` dùng số vòng thập phân. Với mỗi vòng giờ U, đọc cả hai cổng tại cả `D = U + 90 s` và `D = U + 145 s`. Mỗi tổ hợp đúng một lần. Không chuyển hướng, tải bù, đổi phiên bản hay đổi cổng. Tổng mỗi nơi là **3 vòng × 2 cổng × 2 mốc mỗi vòng = 12 lượt**. Sáu giờ hẹn của cả ba vòng so với T lần lượt là +60, +90, +115, +120, +145 và +175 giây, mỗi mốc hai cổng. Trước T0 chỉ thử năng lực xử lý bốn yêu cầu chồng lấn bằng dữ liệu vô hại ở vùng thử. Trong đợt thật, hai cặp gần nhau có thể còn chạy đồng thời. Không phát thêm yêu cầu để thử tải, không nhân bốn số lượt.
2. Phải có HTTP 200, kết thúc thành công và đủ thân phản hồi. Ở mỗi nơi, ghi các số đọc đồng hồ đơn điệu khi bắt đầu, nhận byte cuối và hoàn tất trên cùng máy, cùng phiên khởi động. Lấy kết thúc muộn hơn. Trước và sau khoảng thu, ghép số đọc m₀ với khoảng UTC đã xác thực [a, b] của chính số đọc đó, gồm độ trễ và độ phân giải. Với số đọc m, đặt Δ = m − m₀. Khoảng UTC suy ra là `[a + Δ − ε, b + Δ + ε]`, với `ε = q + ceil(ρ × abs(Δ) / 1 000 000)` theo đơn vị nguyên đã ghim. q là cận sai số đọc chênh lệch, ρ là cận trôi tính bằng phần triệu trên mỗi đơn vị chênh lệch đo được. Cả hai không âm, hữu hạn, có chứng cứ độc lập. Dùng cùng công thức cho biên thời lượng. Ghim trước T0 trần q, ρ, độ rộng neo và chênh lệch cho phép giữa hai tâm dự phóng về cùng m theo hồ sơ hiệu chuẩn. Thiếu trần hoặc bất kỳ số đo nào vượt trần thì dừng trước khi giao. Với hai khoảng dự phóng [l₁, u₁], [l₂, u₂], chỉ nhận nếu `max(l₁, l₂) ≤ min(u₁, u₂)`. Không dùng trực tiếp số đọc đơn điệu làm giờ UTC. Đổi phiên, ngủ máy, mất liên tục hoặc thiếu biên thì dừng. Chứng minh theo thứ tự số đọc đơn điệu và toàn bộ khoảng UTC sau giao rằng bắt đầu nằm trong [D, D + 3 s], kết thúc không trước bắt đầu và muộn nhất D + 30 s. Chênh lệch đơn điệu cộng biên sai số phải không quá 25 giây. Bảo toàn từng bản thô, dấu SHA-256, đường dẫn, tình trạng kênh, nhật ký và mọi lỗi, kể cả kết quả bất lợi.
3. Chỉ nhận đối tượng JSON gồm đúng bốn trường duy nhất. `round` là số nguyên dương đúng vòng, biểu diễn thập phân chính xác. `previous_signature` và `signature` là hai chuỗi hex thường, mỗi chuỗi giải ra 96 byte. `randomness` giải ra 32 byte hex thường. Bác trường trùng, lạ, thiếu, sai kiểu hoặc mã hóa mơ hồ. Không tự suy trường thiếu từ API khác.
4. Kiểm chữ ký BLS của từng bản tin bằng thư viện đã ghim theo chế độ có liên kết với đúng khóa, vòng và chữ ký trước. Tính lại `randomness` bằng SHA-256 của 96 byte chữ ký thô. So đủ hai cạnh trong bộ ba, chữ ký trước phải trùng chữ ký của vòng liền trước. Không suy rằng đã xác minh cả chuỗi từ khởi đầu.
5. Phải đủ 12/12 tại mỗi nơi theo tích ở khoản 1 và **2 nơi × 12 lượt = 24/24** toàn đợt. Nhóm theo từng cặp (vòng, cổng) cho 6 nhóm, mỗi nhóm có 2 nơi × 2 mốc = 4 bản. Mỗi nơi chốt dấu bản gốc và biên nhận máy chủ trước hạn, trước khi xem dữ liệu nơi kia. Với cùng cổng và cùng vòng, yêu cầu bốn thân phản hồi trùng byte. Giữa hai cổng, giữ riêng byte gốc, so đủ bốn trường đã kiểm. Chỉ cho phép khác thứ tự trường và khoảng trắng JSON ngoài giá trị. Dùng một biểu diễn đối chiếu duy nhất theo thứ tự `round, previous_signature, signature, randomness`, UTF-8 không BOM, không khoảng trắng hay xuống dòng. Không chuẩn hóa để cứu lỗi định dạng. Khác giá trị, thiếu bản, nộp muộn, không nộp hoặc sai chứng cứ đều dừng cả đợt.
6. Trước khi gọi bộ sinh, máy phải đối chiếu đủ bằng chứng §2.1 và §4.2, xác nhận các tiến trình kiểm đã kết thúc thành công và hai biên nhận đã khóa đều hợp lệ. Đối chiếu đúng mã đợt, HEAD, bộ kiểm, cấu hình ghim và dấu từng bản gốc. Phải có đúng một kết quả cho mỗi phép kiểm bắt buộc trên từng đối tượng tương ứng, đủ mọi đối chiếu giữa hai nơi và tất cả đều đạt. Thiếu, trùng, sai, lỗi, chưa rõ hoặc mâu thuẫn đều tự động chặn. Mã thoát 0 hay một dòng báo đạt không đủ. Trong kiểm tra vô hại trước T0 theo §2, phải chứng minh một kết quả sai vẫn ngăn được lời gọi tiếp theo dù tiến trình trả 0. Dùng bộ đếm thay bộ sinh, không tạo mẫu.
7. Sau khi khớp đầy đủ, chỉ dùng 32 byte giải mã từ `randomness` vòng j. Không dùng chuỗi văn bản hex, thân JSON, hai vòng kề hay giá trị này làm khóa bí mật. Hai nơi sinh độc lập theo quy tắc đã khóa trước mã gồm mã hóa, thứ tự, ánh xạ không thiên lệch do phép chia dư, giới hạn tiêu thụ và kiểm trùng. Phân biệt bỏ byte theo quy tắc toán học đã khóa với loại ca đã sinh. Hết giới hạn hay vi phạm ràng buộc đều dừng. Chốt riêng dấu mẫu, kỳ vọng rồi đối chiếu trước khi chạy. Không đưa hạt, đáp án, bộ chấm hay đầu ra nơi kia vào tiến trình ứng viên.

## 5. Phép đo duy nhất, kết luận và hoàn tác

Hai nơi thực hiện theo cùng lịch, không chờ kết quả bên kia để điều chỉnh. Mỗi nơi có ba cây cách ly gồm nền, ứng viên và bản hoàn nguyên. Mỗi cây dùng tiến trình sạch, cùng đầu vào, không mạng, không ghi vào nguồn hay sổ. Kiểm quyền, đường dẫn, dấu byte trên đĩa và thực nạp, cả tiến trình con. Khóa từng lần gọi, tập hồi quy thực thu và các phép phát lại riêng trong ngân sách. Giữ lỗi đầu kể cả lỗi muộn, stdout, stderr, mã thoát, thẻ thật và bản ghi phần chưa chạy. Không dựng thẻ cho nền đã ném lỗi.

Ở mỗi nơi, tái hiện lỗi nền, kiểm đúng phần được sửa, so phần phải giữ và khôi phục byte, quyền, dấu và hành vi nền kể cả lỗi. Áp dụng trọn [ADR-0050 §3](ADR-0050-q08-q09-q10-bao-toan-the.md) đến Q10, CLI, bên đọc trực tiếp, gián tiếp và phát lại hai chiều trên thẻ thật. Khóa riêng kết quả thô và biên nhận trước khi trao đổi. So từng nơi với chuẩn độc lập rồi đối chiếu hai nơi nguyên byte sau chuẩn hóa đã định. Chỉ loại siêu dữ liệu môi trường đã liệt kê trước. Hai nơi cùng sai vẫn trượt.

Ưu tiên vô hiệu toàn đợt khi có căn cứ `INVALID`. Nếu trùng nhiều điều kiện dừng, áp dụng tất cả giới hạn liên quan. Chỉ xét đạt sau khi loại trừ mọi điều kiện dừng.

| Tình huống | Phán quyết và xử lý |
| --- | --- |
| Thiếu quyền hoặc chưa đủ điều kiện trước T0 | Giữ `WAIT_CUSTODIAN`. Không có quyền sinh ca hay sửa mã. |
| Lộ đầu ra, kỳ vọng hoặc bản thu của nơi kia trước khi khóa riêng, trao đổi hạt hoặc mẫu trước mốc được phép, tranh lệnh sau ghi ý định hoặc mất lịch sử kể cả sau xác minh | Đánh dấu toàn đợt `INVALID` ngay, kể cả ở T2. Ngắt mọi bước còn lại. Cách ly hạt, mẫu, kết quả và báo cáo phụ thuộc. Giữ nguyên bản gốc để điều tra, cấm dùng lại hoặc công bố như kết quả hợp lệ. Không coi việc bản tin drand công khai đúng lịch tự nó là rò rỉ. |
| Nơi nhận trực tiếp hoặc gián tiếp không chấp nhận JSON `null` theo ADR-0050 §3, hoặc chưa chứng minh tương thích | Dừng V trước ghép. Không ép kiểu, đổi schema hay bỏ V để nghiệm thu phần còn lại. Nếu đã dùng quyền thì khép đợt. |
| Sau T0 thiếu chứng cứ, nguồn lỗi, mẫu không hợp lệ, dụng cụ sai hoặc hai nơi lệch nhau | Dừng đợt, báo không đủ căn cứ nghiệm thu. Ghi riêng lỗi ứng viên thực quan sát được. Không suy lỗi ứng viên từ lỗi phép đo. |
| Nguồn và phép đo hợp lệ nhưng vi phạm một nghĩa vụ | Bác ứng viên trong phạm vi đó. Không lấy tỷ lệ đạt chung bù lỗi. |
| Đủ mọi nghĩa vụ, khớp hai nơi và hoàn nguyên đúng | Chỉ đủ trình kết quả kiểm kỹ thuật công khai trên miền đã đo. Mã vẫn cần CI và L-09 khác nhà cung cấp trên đúng HEAD cuối, sau đó Chủ sở hữu mới có thể gộp. |

Mọi bất đồng chỉ được phân xử trên bản gốc đã lưu. Giữ cả dấu thất bại và lịch sử đến hết phân xử. Không chạy bù, sửa kỳ vọng, thay ứng viên, khôi phục quyền đã tiêu hoặc chuyển ứng viên đã lộ sang đề kín. Nếu HEAD, nền liên quan hoặc điều kiện tin cậy thay đổi sau khóa, dừng sử dụng kết luận và truy tác động. Không coi CI xanh là xác nhận thời gian, cách ly hoặc tính mới.

Theo [kiểm soát tác động toàn hệ thống](../../governance/LAWS.md#kiểm-soát-tác-động-toàn-hệ-thống), cách ly ngay đầu ra sai, truy tới báo cáo, tự động hóa, quyết định và hậu kiểm. Đính chính phần phụ thuộc trong thẩm quyền. Nếu đã gộp, gỡ đúng mã phụ thuộc trước rồi hoàn tác đồng bộ cả bốn thay đổi tài liệu bằng PR riêng qua cùng cổng. Không đặt lại main, xóa hồ sơ hoặc mở lại đợt.

[B.5](../ARCHITECTURE.md) chỉ thêm liên kết và giới hạn này. Giữ [trạng thái năng lực](../../state/DECISION_CAPABILITIES.yaml), ưu tiên Q05, nghĩa vụ Q03/Q04, các nhánh đóng băng, sổ và quyền nguồn hiện hành. Không nối Q07 với Q08, mở REAL/PIT, nâng năng lực hay đổi `decision_authorized=false`, `economic_edge=NOT_VALIDATED`, `money_or_api=CLOSED`.
