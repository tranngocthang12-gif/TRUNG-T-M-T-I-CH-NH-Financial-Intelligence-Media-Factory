# ADR-0065 — Cách ly các dòng giá quan sát sai, chưa tính bằng chúng

- Ngày 29/12/2026. Claude (Anthropic) đề xuất. Người chấm: PENDING, phải ngoài Anthropic. Chủ sở hữu gộp: PENDING.
- Bản 8, vòng sửa 3 trong tối đa 3, vòng cuối. **Thu hẹp phạm vi theo LAWS:** bản này chỉ ghi danh sách dòng sai, thu hồi và chặn các con số đang công bố từ chúng, và khóa bằng mã mọi cửa có thể dùng chúng để học hay giao dịch. **Không dựng đường đọc giá mới, không tính lại đặc trưng, nhãn, mô hình, sổ giấy hay FWD.** Lý do: bản 7 đòi sửa hơn mười tệp để phục vụ những nơi đang đóng, và mỗi vòng chấm lại lộ thêm một đường mà việc rút số làm lệch kết quả. Đóng cửa thì không còn đường nào. Lịch sử bảy bản trước nằm trong các commit của PR #233.
- Nền đo `365e6bbda028c03db7cc7a184ac1dddb2975b59c`, 77.022 dòng, 2.275 dòng sau 26/09/2026.
- PROPOSED / DESIGN ONLY / NOT IMPLEMENTED. Chỉ thi công khi ADR này có hiệu lực, có lệnh riêng, và **cổng ghi giá đã ở trên `main`**: PR #230 dừng tại `5b02cfd`, không gộp, và Chủ sở hữu đã cho mở gói hẹp thay nó. Chưa có cổng thì mỗi phiên robot còn ghi thêm dòng giữ chỗ nằm ngoài bảng, và ô coi là sạch ở §2.6 có thể vẫn là giá sai.

## 1. Vấn đề, đã đo

Kho giữ bản quan sát đầu tiên của mỗi cặp (ngày, mã) theo [ADR-0006](ADR-0006-kho-gia-ghi-tang-dan.md). Cổng ghi giá chặn các dòng mới vi phạm quy tắc của cổng. Dòng sai đã vào kho thì còn đó:

| Nhóm | Ngày | Số dòng | Điều kiện máy kiểm, chỉ áp cho ngày giao dịch sau 26/09/2026 |
|---|---|---|---|
| A. Giữ chỗ | 05/10 (30 mã); 23/11 (BSR, LPB, MCH, TCX, VPL); 30/11; 07, 09, 16, 17, 18, 21, 22, 23, 24, 25, 28/12 (35 mã mỗi ngày) | 455 | Khối lượng 0 và bốn giá bằng nhau |
| B. Giữa phiên | 01, 02, 08, 10/12 (35 mã mỗi ngày) | 140 | Thời điểm lấy, đổi sang giờ Việt Nam, trước 15:00 của chính ngày giao dịch |
| C. Bốn giá bất nhất | ACB 15/10; BCM 26/11 | 2 | Trái thấp nhất ≤ mở, đóng ≤ cao nhất |

Tổng 597 dòng, không dòng nào thuộc hai nhóm. Các dòng nạp theo lô lịch sử trước 26/09/2026 không thuộc ADR này.

**Đối chiếu nguồn thứ hai.** GPT2 (OpenAI) thu độc lập ba phiên 30/11, 08/12, 28/12 từ CafeF, soát chéo ba nơi khác, khóa dấu trước khi Claude so (`1857b83b…6cc5`, 105 dòng). Hai phiên nhóm A có giá trong kho bằng đúng giá đóng của phiên **trước** ở 35/35 mã. Phiên nhóm B 08/12 trùng 2/35, lệch nhiều nhất 4,06%.

**Số sai đang được công bố.** `reports/attribution_latest.json` ghi chỉ số −11,24% dựng từ các dòng sai. Báo cáo ngày và `state/ENGINE_STATE.json` ghi nhãn chế độ thị trường tính trên cửa sổ 120 phiên chứa chúng; ghi mức tăng giảm của hai sự kiện quyền có giá tham chiếu sai (cổ tức tiền VNM 17/12, SAB 28/12); và cả ba dòng trong bảng ô biến động bất thường đều chạm khóa (SSB 01/12 +7,62%, VHM 03/12 −7,41%, BID 07/12 −15,23%). Hai sự kiện nữa cũng có giá tham chiếu sai nhưng chưa in mức nào: tách BID 08/12 đang ở trạng thái `KHONG_KHOP`, cổ tức tiền SHB 29/12 chưa đến hạn. Hai tệp trong `data/derived/` ghi cùng các mức ấy.

**Phần chưa bị hại.** Sổ giấy toàn tiền từ đầu, không vị thế, không lệnh chờ. `state/model_registry.json` rỗng. FWD chưa đăng ký. Nghiên cứu cũ khóa bằng `legacy_research: false`. Sổ dự báo không có câu hỏi nào chấm bằng kho giá này, và đường ghi, chấm dự báo của engine đang đóng (`ledger.engine_forecasts: closed`; `tools/validate.py` chỉ nhận giá trị ấy).

## 2. Quyết định

1. **Kho gốc không đổi một byte.** Dòng sai vẫn nằm trong `data/store/`, làm bằng chứng hệ thống đã thấy gì.
2. **Một bảng cách ly**, `data/price_withdrawals.csv`, mỗi (ngày, mã) một dòng: ngày, mã, lý do (`PLACEHOLDER`, `INTRADAY`, `OHLC_INCONSISTENT`), SHA-256 của dòng gốc, tức đúng chuỗi byte của dòng ấy trong tệp kho, không gồm ký tự xuống dòng. Không có cột giá hay khối lượng. Một công cụ trong `tools/` dựng lại đúng từng byte của bảng chỉ từ kho gốc, ba điều kiện ở §1 và một **thời điểm chốt**: chỉ xét dòng có `observed_at` tới thời điểm ấy. Thời điểm chốt là `observed_at` lớn nhất trong kho ở nền của PR kích hoạt, giờ UTC như trong kho, ghi thành hằng số trong công cụ. Kho chỉ ghi thêm nên dòng nạp bù về sau không đổi được bảng. Ở nền đo phải ra đúng 597 khóa. PR kích hoạt chạy lại công cụ trên đầu `main` lúc ấy; khóa mới so với 597 được liệt kê trong thân PR cho người chấm chạy lại. Dòng về sau thỏa điều kiện ở §1 thì báo cáo đếm và nêu tên, không tự vào bảng. Dòng nghi sai ngoài ba điều kiện phải có ADR mới.
3. **Trạng thái ghim trong mã.** `engine/data.py` giữ một hằng số: `None` là chưa kích hoạt; một SHA-256 là đang cách ly đúng bảng ấy. Bảng và hằng số khác `None` vào cùng một commit, dựng trên một nền `main` đã có cổng ghi giá. Phép cách ly áp cho **kho nằm cạnh mã**, tức kho mà robot và CI dùng, nơi duy nhất sinh ra tệp được đẩy lên `main`. Đang cách ly mà thiếu tệp bảng, sai dấu bảng, hoặc kho ấy thiếu một dòng gốc nào của bảng thì lượt chạy dừng trước khi ghi đầu ra nào tính từ giá. Chạy với `TTC_HOME` trỏ nơi khác là chạy thử trên kho khác, ngoài phạm vi ADR này; ai chép tay đầu ra ấy vào đây thì mục 7 chỉ bắt được hai tệp JSON, không bắt được báo cáo ngày. Mục 4 tới mục 8 chỉ áp khi đang cách ly; `None` thì mã chạy như trước ADR này.
4. **Bốn cửa phải đóng khi đang cách ly:** nghiên cứu cũ (`legacy_research`), sổ mô hình khác rỗng, sổ FWD đã đăng ký, sổ giấy có vị thế hoặc lệnh chờ. Một hàm kiểm chung đọc trạng thái trên đĩa, gọi ở ba nơi: đầu `cycle` và trước mọi lời gọi `fwd.run` trong `engine/run_cycle.py`; trong `tools/validate.py`; trong kiểm thử bắt buộc. Thấy một cửa mở thì dừng bằng lỗi nêu tên cửa. `validate` chạy ở CI của mọi PR và ở vòng lặp robot trước mỗi lần đẩy, nên kết quả nào để lại một cửa mở trên đĩa thì không vào được `main`. ADR này chỉ hứa đến đó. Người gọi thẳng một hàm Python trong bộ nhớ không bị chặn tại hàm ấy, và tệp họ sinh ra không bị bắt chừng nào cả bốn cửa trên đĩa vẫn đóng; engine không dùng tệp mô hình hay dự báo nào khi sổ mô hình còn rỗng. Muốn mở cửa nào phải có ADR riêng cho đường đọc bỏ dòng cách ly, và ADR ấy phải trả lời các điểm ở §6.
5. **Phân rã và nhãn chế độ ngừng hẳn, không lọc.** Khi đang cách ly, `cycle` không tính hai thứ ấy. `reports/attribution_latest.json` có đúng một nội dung cố định: trạng thái `TẠM NGỪNG`, lý do, và hằng số ở mục 3 làm danh tính; không ngày, không số nào khác. Nhãn chế độ là `UNKNOWN`. Chỉ `cycle` và nhánh đã xử lý được ghi tệp phân rã, và chỉ ghi đúng nội dung ấy; nhánh chờ và `--scorecard-only` không ghi. Nếu phân rã đã ngừng từ gói cổng ghi giá thì ADR này chỉ thay nội dung cố định của gói ấy bằng nội dung trên. Hai thứ này trở lại cùng ADR đường đọc, không tự trở lại theo thời gian. Lý do không lọc: các vòng bác thử đã chạy được ba đường mà lọc vẫn để sót (§6), trong khi sổ giấy toàn tiền nên phân rã không nói gì về kỹ năng, và nhãn chế độ chỉ phục vụ những nơi đang đóng.
6. **Chất lượng dữ liệu và sự kiện quyền chỉ công bố cho vùng sạch.** Ô (ngày, mã) là sạch khi ngày ấy sau ngày khóa cuối của bảng, và giá gốc gần nhất trước nó của chính mã ấy không phải khóa. Xét từng mã, không xét cả phiên; ô không có giá trước thì không kiểm được nên không tính. Khi đang cách ly, `ENGINE_STATE` và báo cáo ngày chỉ ghi: số ô sạch đã kiểm, số ô lỗi, tỷ lệ lỗi và danh sách ô lỗi trong cửa sổ, đều chỉ tính trên ô sạch; các sự kiện quyền có ô ngày giao dịch là ô sạch, và sự kiện chưa đến hạn. Mỗi sự kiện công bố ghi ngày giao dịch của ô; `validate` xét ô ấy, không xét ngày không hưởng quyền. Các số toàn kỳ và theo năm, và mọi sự kiện khác, không công bố lại; bản cũ còn trong lịch sử Git. Cờ tạm dừng tính từ tỷ lệ trên ô sạch; chưa có ô sạch nào thì tạm dừng, tỷ lệ để trống chứ không ghi 0, và `ENGINE_STATE` cùng báo cáo ngày ghi «chưa có ô sạch»; câu lý do trong sổ giấy giữ như hiện hành. Danh sách ngày không phải phiên là chẩn đoán lịch, giữ như cũ. Báo cáo có một dòng nêu số khóa đang cách ly và bốn cửa đang đóng. Báo cáo đã phát hành theo ngày giữ nguyên.
7. **Thu hồi trong chính commit kích hoạt, và kiểm bằng nội dung.** Công cụ ở mục 2 có lệnh ghi hai tệp thu hồi: tệp phân rã theo đúng nội dung cố định ở mục 5; `state/ENGINE_STATE.json` với nhãn `UNKNOWN`, phần chất lượng rút về dạng ở mục 6, thêm danh tính, giữ nguyên `as_of` và các trường khác. Khi hằng số khác `None`, `tools/validate.py` báo lỗi nếu, ở tệp làm việc hoặc ở bản trong `HEAD`: tệp phân rã khác nội dung cố định; `ENGINE_STATE` sai danh tính, nhãn khác `UNKNOWN`, còn trường toàn kỳ hay theo năm; nêu một ô lỗi hay một sự kiện đã xảy ra mà ô ấy không sạch; hoặc các số không khớp nhau: số ô sạch lớn hơn tổng số ô sạch đếm được tới `as_of`, số ô lỗi lớn hơn số ô sạch, số ô lỗi phân biệt được nêu khác min(50, số ô lỗi), không có ô sạch mà tỷ lệ không để trống hoặc cờ không bật, có ô sạch mà tỷ lệ khác thương (ô lỗi / ô sạch) làm tròn như nơi ghi hoặc cờ khác kết quả so thương chưa làm tròn với ngưỡng ghi trong chính bản ghi. `validate` tự xác định ô sạch theo đúng mục 6, gồm cả vế giá gốc liền trước, từ kho gốc và bảng, với `as_of` riêng của từng bản. Dòng nạp bù về sau chỉ làm ô sạch nhiều thêm, nên không làm bản ghi đúng thành lỗi. Đúng danh tính mà còn số cũ vẫn là lỗi. Hằng số đọc từ văn bản mã, không nạp `engine/data.py`. Không có tệp thì không có số cũ, không phải lỗi. Bản sao không phải kho git thì chỉ xét tệp làm việc; trong kho git mà không đọc được `HEAD` là lỗi. Lượt robot chạy mã cũ vì vậy không đẩy được số cũ lên sau khi kích hoạt. PR kích hoạt được dựng và gộp giữa hai lượt robot, vì robot đổi hai tệp này mỗi phiên.
8. **Công cụ xem riêng.** `tools/fpt_readonly_report.py` dừng và nêu lý do khi đang cách ly.

## 3. Cái giá và phần chưa sửa

Không có phân rã, nhãn chế độ và công cụ ở §2.8 cho tới khi có ADR đường đọc. Với 597 khóa hiện nay, phiên ngay sau 28/12 tạm dừng vì giá trước của mọi mã đều là khóa; bảng chốt có thêm khóa lẻ thì tính từng mã theo §2.6. Trong ba phiên đầu có ô sạch, mỗi phiên 30 mã, chỉ một ô lỗi cũng đủ tạm dừng vì mẫu còn nhỏ. Hai tệp dẫn xuất `data/derived/adjustment_factors.csv` và `data/derived/quality_flags.csv` vẫn dựng như cũ, có tính cả các dòng sai; không mã nào trong `engine/` hay `tools/` đọc lại hai tệp ấy để tính. Đây là nợ được ghi rõ, không phải đã sửa. Càng chờ, nợ càng nhỏ với đặc trưng ngắn: từ giữa năm 2027 không cửa sổ 120 phiên nào còn chạm khóa; riêng tập huấn luyện thì vẫn chạm.

## 4. Điều không làm

- Không ghi số thay, không nội suy, không hỏi lại nguồn, không thêm nguồn giá mới.
- Không sửa `paper/`, `ledger/`, `research/`, sổ NAV hay báo cáo đã phát hành theo ngày. Không khớp lùi lệnh nào. Không chạy lại lần thử đã ghi.
- Không mở cửa nào ở §2.4, không sửa `governance/`.

## 5. Nghiệm thu

1. Mọi tệp trong `data/store/` giữ nguyên từng byte; `tools/ledger_audit.py` xanh.
2. Công cụ chạy trên nền đo ra 455, 140 và 2 khóa, không trùng, dựng lại đúng từng byte. Thêm vào kho một dòng có `observed_at` sau thời điểm chốt, dù ngày giao dịch cũ, bảng không đổi.
3. Trên bản sao cả cây, kho nằm cạnh mã, đang cách ly: xóa bảng, sửa một ký tự của bảng, sửa một dòng gốc bị cách ly, sửa hết mọi dòng ấy: mỗi ca dừng, không ghi đầu ra tính từ giá. Hằng số `None`: mọi đầu ra giống `main`, trừ các trường danh tính tính từ dấu của tệp mã. Kiểm thử dùng kho giả ở `TTC_HOME` không đổi kết quả.
4. Mở riêng từng cửa ở §2.4 trên bản sao: kiểm thử bắt buộc đỏ, `validate` đỏ và `cycle` dừng, nêu đúng tên cửa; mở cửa FWD thì mọi nhánh gọi `fwd.run` đều dừng. Trạng thái thật của kho: cả bốn đóng.
5. Vùng sạch, trên kho giả nối thêm phiên sạch. Mẫu 597 khóa: phiên ngay sau 28/12 không có ô sạch, lượt chạy tạm dừng, không hỏng vì tỷ lệ trống. Mẫu 598 khóa, thêm riêng ACB 29/12: ngày 30/12 chỉ ô ACB không sạch, các mã khác có giá 29/12 thì sạch. Mã vắng hai phiên rồi trở lại thì ô trở lại không sạch, vì giá gốc trước nó là khóa; phiên kế tiếp của mã ấy sạch. Một ô lỗi thật ở vùng sạch vẫn được đếm, nêu tên và kéo cờ tạm dừng.
6. **Không rò.** Thay năm số của mọi dòng cách ly bằng số ngẫu nhiên vẫn thỏa đúng điều kiện của nhóm ấy ở §1 và giữ khối lượng 0 hay khác 0 như cũ, dựng lại bảng và hằng số, chạy lại `cycle`: tệp phân rã, `ENGINE_STATE` và báo cáo ngày không đổi một byte, trừ danh tính. Chạy trên kho hiện nay và trên kho giả nối thêm phiên sạch, gồm ba phản ví dụ của GPT4: mã vắng rồi trở lại; VNM 15/12 với quyền ngày 17/12; chuỗi giá sát đường trung bình 120 phiên.
7. Phát hành, thử trên kho git cục bộ: PR kích hoạt quên thu hồi, hoặc chỉ thêm danh tính mà giữ số cũ, thì `validate` đỏ; bản ghi nêu sự kiện SHB 29/12 trong khi giá trước là khóa 28/12 thì `validate` đỏ; chép tỷ lệ cũ 0,005 vào một bản ghi đúng danh tính thì `validate` đỏ, cả khi có và khi chưa có ô sạch; nạp bù một dòng sau đó không làm bản ghi đúng thành đỏ; lượt robot chạy mã cũ rồi rebase lên cây đã kích hoạt không đẩy được −11,24%; `git show HEAD:` với cả hai tệp ở commit kích hoạt không còn số cũ. Vòng lặp đẩy của robot, có commit khác chen vào giữa, vẫn đẩy được giá mới; `--scorecard-only` không để lại tệp nào chưa đưa vào commit ngoài scorecard.
8. Phép cắt, mỗi phép làm riêng phải làm kiểm thử hỏng: bỏ kiểm tồn tại bảng; bỏ từng cửa trong bốn cửa; bỏ hàm kiểm cửa trong `validate`; thay «giá gốc gần nhất» bằng «phiên liền trước» ở §2.6; bỏ điều kiện «sau ngày khóa cuối»; bỏ phép kiểm nội dung trong `validate`, từng tệp một; để `validate` chỉ so ngày mà không xét giá gốc liền trước; tính lại phân rã hoặc nhãn chế độ khi đang cách ly; ghi tệp phân rã ở `--scorecard-only`.

**Trần tệp.** `engine/data.py`, `engine/attribution.py`, `engine/run_cycle.py`, `engine/report.py`, `tools/validate.py`, `tools/fpt_readonly_report.py`, một công cụ mới trong `tools/`, `data/price_withdrawals.csv`, `reports/attribution_latest.json`, `state/ENGINE_STATE.json`, một tệp kiểm thử mới và dòng khai của nó trong `.github/workflows/tests.yml`. Cần tệp khác thì dừng và phân xử. Kiểm thử đang có chỉ sửa ở khẳng định trái trực tiếp với §2, ghi rõ trong thân PR; không bỏ kiểm thử nào.

## 6. Điều ADR đường đọc sau này phải giải

Các vòng chấm và bác thử đã đo, giữ lại để không học lại từ đầu:

- Bỏ số sai làm đổi dấu mô hình huấn luyện lại và nâng `DEGRADING` lên `WATCH` dù không ngày dự báo nào chạm khóa (GPT5, bản 7).
- Phép lấp `ffill`, `fillna(0)` và cửa sổ chế độ làm ô trống lan ra 60 trên 65 phiên. Mã vắng vài phiên rồi trở lại thì lợi suất của nó vẫn so với dòng cách ly (GPT4, bản 8).
- Hệ số quyền nhân ngược làm số ở **trước** ngày khóa đổi ở mức sai số dấu phẩy động, đủ lật một cờ lỗi nằm đúng ngưỡng (GPT4, VNM 15/12). Chỉ số cộng dồn và độ lệch chuẩn trượt mang sai số ấy qua cả vùng sạch, đủ lật nhãn chế độ (GPT4).
- Sự kiện quyền thiếu giá tham chiếu vẫn được áp hệ số (GPT3, VNM 17/12: 0,97212 thành 0,97258). Thiếu giá phiên trước làm mất khóa biên độ và lệnh bán được khớp (GPT3).
- Gọi thẳng hàm trong bộ nhớ không đi qua hàm kiểm bốn cửa: huấn luyện, dự báo, khớp giấy, FWD (GPT1, bản 8). Mở cửa nào thì chốt phải nằm trong chính hàm ấy.
- Số hỏi lại từ nguồn đã chia theo lần tách về sau, dính bảy ô.

Thiết kế đầy đủ của bản 7 nằm ở commit `ef87249f35efa3d3181f4e20f8a1e37e330babee`.

## 7. Điều kiện hoàn tác

Xét lại sau 20 phiên kể từ ngày gộp mã.

1. **Hoàn tác** khi đối chiếu nguồn thứ hai do ghế khác hãng tự chọn cho thấy hơn 10% số ô nhóm A và B có giá đóng trong kho bằng đúng giá đóng của chính phiên ấy, danh sách ô khóa trước khi so, tối thiểu 100 ô. Hoàn tác bằng một ADR mới và một PR đưa hằng số về `None`, bỏ bảng. Khi ấy các dòng được coi là dùng được trở lại, nên số tính từ chúng cũng được công bố trở lại.
2. **Sửa, vẫn giữ cách ly** khi hai lần dựng bảng trên cùng một kho và cùng thời điểm chốt ra hai dấu khác nhau, hoặc khi một đầu ra công bố, ngoài phần nợ ở §3 và báo cáo ngày đã phát hành, vẫn chứa số tính từ dòng cách ly.

Hoàn tác không mở cửa nào ở §2.4: bốn cửa ấy có khóa riêng của mình từ trước.

## 8. Phương án đã bỏ

- **Rút khỏi đường tính ở mọi nơi** (bản 7). Đúng hướng về lâu dài, nhưng phục vụ những nơi đang đóng và còn đường huấn luyện lại chưa giải. Hoãn sang ADR riêng, làm khi có nhu cầu mở cửa.
- **Rút rồi thay bằng số hỏi lại** (bản 1 tới 6). Kéo theo bốn rủi ro ở §6.
- **Lọc rồi tính tiếp** phân rã, nhãn chế độ và số đếm lỗi trên các cửa sổ sạch (bản nháp đầu của bản 8). GPT4 chạy được sáu cặp phản ví dụ mà số vẫn đổi theo dòng cách ly. Ngừng hẳn thì không còn đường nào để rò.
- **Ghi đè dòng sai.** Trái ADR-0006 và xóa mất bằng chứng.
- **Để nguyên, chỉ chờ.** Số sai tiếp tục được công bố và không có gì chặn người sau mở cửa trên nền dữ liệu ấy.
