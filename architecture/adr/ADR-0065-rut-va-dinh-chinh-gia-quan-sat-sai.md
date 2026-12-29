# ADR-0065 — Cách ly các dòng giá quan sát sai, chưa tính bằng chúng

- Ngày 29/12/2026. Claude (Anthropic) đề xuất. Người chấm: PENDING, phải ngoài Anthropic. Chủ sở hữu gộp: PENDING.
- Bản 8, vòng sửa 3 trong tối đa 3, vòng cuối. **Thu hẹp phạm vi theo LAWS:** bản này chỉ ghi danh sách dòng sai, thu hồi và chặn các con số đang công bố từ chúng, và khóa bằng mã mọi cửa có thể dùng chúng để học hay giao dịch. **Không dựng đường đọc giá mới, không tính lại đặc trưng, nhãn, mô hình, sổ giấy hay FWD.** Lý do: bản 7 đòi sửa hơn mười tệp để phục vụ những nơi đang đóng, và mỗi vòng chấm lại lộ thêm một đường mà việc rút số làm lệch kết quả. Đóng cửa thì không còn đường nào. Lịch sử bảy bản trước nằm trong các commit của PR #233.
- Nền đo `365e6bbda028c03db7cc7a184ac1dddb2975b59c`, 77.022 dòng, 2.275 dòng sau 26/09/2026.
- PROPOSED / DESIGN ONLY / NOT IMPLEMENTED. Mã và dữ liệu chỉ làm sau khi PR #230 có kết quả, ADR này có hiệu lực và có lệnh riêng.

## 1. Vấn đề, đã đo

Kho giữ bản quan sát đầu tiên của mỗi cặp (ngày, mã) theo [ADR-0006](ADR-0006-kho-gia-ghi-tang-dan.md). PR #230 chặn dòng sai mới. Dòng sai đã vào kho thì còn đó:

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
2. **Một bảng cách ly**, `data/price_withdrawals.csv`, mỗi (ngày, mã) một dòng: ngày, mã, lý do (`PLACEHOLDER`, `INTRADAY`, `OHLC_INCONSISTENT`), SHA-256 của dòng gốc, tức đúng chuỗi byte của dòng ấy trong tệp kho, không gồm ký tự xuống dòng. Không có cột giá hay khối lượng. Một công cụ trong `tools/` dựng lại đúng từng byte của bảng chỉ từ kho gốc và ba điều kiện ở §1. Ở nền đo phải ra đúng 597 khóa. Robot còn ghi thêm mỗi sáng, nên PR kích hoạt chạy lại công cụ trên đầu `main` lúc ấy; khóa mới có ngày từ 29/12/2026 thỏa đúng ba điều kiện thì vào bảng và được liệt kê trong thân PR cho người chấm chạy lại. Bảng có ngày chốt, là ngày khóa cuối; công cụ chỉ xét dòng tới ngày ấy. Dòng về sau thỏa điều kiện ở §1 thì báo cáo đếm và nêu tên, không tự vào bảng. Dòng nghi sai ngoài ba điều kiện phải có ADR mới. Công cụ có thêm một lệnh ghi hai tệp thu hồi ở mục 6, để người làm PR không sửa tay.
3. **Trạng thái ghim trong mã.** `engine/data.py` giữ một hằng số: `None` là chưa kích hoạt; một SHA-256 là đang cách ly đúng bảng ấy. Bảng đọc cạnh mã, không theo `TTC_HOME`. Đang cách ly mà thiếu tệp bảng hoặc sai dấu bảng thì lượt chạy dừng trước khi ghi đầu ra nào tính từ giá. Kho nằm cạnh mã, và mọi kho khác có ít nhất một dòng gốc đúng dấu trong bảng, phải có đủ mọi dòng của bảng; thiếu một dòng là dừng như trên. Kho ở nơi khác mà không có dòng nào của bảng, tức kho giả của kiểm thử, thì không có gì để cách ly, và mục 4 tới mục 8 không áp. Không có đường nào lặng lẽ quay về «không dùng bảng». Hoàn tác là một PR đặt lại hằng số. Mục 4, 5, 7 và 8 chỉ áp khi đang cách ly; `None` thì mã chạy như trước ADR này.
4. **Bốn cửa phải đóng khi đang cách ly:** nghiên cứu cũ (`legacy_research`), sổ mô hình khác rỗng, sổ FWD đã đăng ký, sổ giấy có vị thế hoặc lệnh chờ. Một hàm kiểm chung được gọi trong kiểm thử bắt buộc, trên trạng thái thật của kho, nên PR nào mở một cửa thì đỏ; và được gọi ở đầu `cycle` cùng trước mọi lời gọi `fwd.run`, thấy một cửa mở thì dừng bằng lỗi nêu tên cửa. Dữ liệu sai vì vậy không thể nâng mô hình, huấn luyện lại, khớp lệnh hay mở đo tiến. Muốn mở cửa nào phải có ADR riêng cho đường đọc bỏ dòng cách ly, và ADR ấy phải trả lời các điểm ở §6.
5. **Phân rã chỉ chạy trên cửa sổ sạch**, theo [ADR-0051 §5.1](ADR-0051-q05-quyen-tien-va-nav-so-giay.md). Phiên sạch là phiên có NAV, có lợi suất rổ đo được, và cả phiên ấy lẫn phiên liền trước không có khóa cách ly nào trong rổ. Cần ít nhất 20 mức NAV của các phiên sạch liên tiếp, kết thúc ở phiên cuối, tức 19 biến động khớp chuẩn từng phiên. Không bỏ phiên thiếu rồi nối hai đầu, không điền 0. Chưa đủ thì trả trạng thái `CHƯA ĐỦ DỮ LIỆU` đang có, kèm số phiên sạch, **không có** các trường lợi nhuận, chuẩn, beta, alpha, `skill_assessment`. Chuẩn không đổi trong cả cửa sổ, hoặc phương sai chỉ ở mức sai số dấu phẩy động, thì bỏ beta, alpha và câu kỹ năng. Khi đang cách ly, mọi lần chạy đều ghi `reports/attribution_latest.json`, kể cả khi trả sớm, kèm hằng số ở mục 3 làm danh tính.
6. **Thu hồi số cũ trong chính commit đổi trạng thái.** PR kích hoạt, cũng như PR hoàn tác, thay `reports/attribution_latest.json` bằng trạng thái `THU HỒI` kèm lý do và danh tính mới, không còn số nào. Cùng commit ấy đặt lại trong `state/ENGINE_STATE.json` nhãn chế độ về `UNKNOWN`, bỏ các dòng chạm khóa khỏi bảng ô biến động, số đếm lỗi và danh sách sự kiện, ghi danh tính, giữ nguyên `as_of`. `tools/validate.py` báo lỗi khi danh tính trong một trong hai tệp khác hằng số trong mã, xét cả tệp làm việc lẫn bản trong `HEAD`; hằng số đọc từ văn bản mã, không nạp `engine/data.py`. Không có tệp thì không có số cũ, không phải lỗi. Bản sao không phải kho git thì chỉ xét tệp làm việc. Trong kho git mà không đọc được `HEAD` là lỗi. `tools/validate.py` đã chạy ở CI của mọi PR và ở vòng lặp của robot sau mỗi lần rebase, trước mỗi lần đẩy, nên PR quên thu hồi thì đỏ, và lượt robot chạy mã cũ không đẩy được số cũ lên sau khi kích hoạt. Tệp trước khi kích hoạt không có danh tính thì được coi là `None`. Robot đổi hai tệp này mỗi phiên, nên PR kích hoạt được dựng và gộp giữa hai lượt robot.
7. **Báo cáo ngày và `ENGINE_STATE` không ghi số tính từ dòng cách ly.** Nhãn chế độ thị trường ghi `UNKNOWN` khi 120 phiên gần nhất còn phiên không sạch, theo nghĩa ở mục 5 trừ điều kiện NAV; độ biến động của các cửa sổ 20 phiên chạm phiên không sạch không đi vào trung vị dùng làm ngưỡng. Ô có ngày ấy hoặc phiên liền trước là khóa của chính mã ấy không vào bảng ô biến động, không vào số đếm lỗi và không vào cờ tạm dừng; báo cáo ghi số ô chạm khóa, đếm từ bảng cách ly. Sự kiện quyền chạm khóa theo cùng nghĩa thì ghi «giá đang cách ly», không ghi mức tăng giảm hay trạng thái khớp giá, và đếm riêng. Báo cáo có một dòng nêu số khóa đang cách ly và bốn cửa đang đóng. Báo cáo đã phát hành theo ngày giữ nguyên.
8. **Công cụ xem riêng.** `tools/fpt_readonly_report.py` dừng và nêu lý do khi cửa sổ nó dùng chạm khóa cách ly của bất kỳ mã nào nó so.

## 3. Cái giá và phần chưa sửa

Nếu không có khóa nào sau 28/12/2026: phân rã có số lại sớm nhất ở phiên sạch thứ 20, tính từ 30/12/2026, khoảng cuối tháng 01/2027; nhãn chế độ khoảng cuối tháng 06/2027; công cụ ở §2.8 dừng tới khoảng đầu năm 2028 vì dùng cửa sổ 252 phiên. Hai tệp dẫn xuất `data/derived/adjustment_factors.csv` và `data/derived/quality_flags.csv` vẫn dựng như cũ, có tính cả các dòng sai. Không mã nào trong `engine/` hay `tools/` đọc lại hai tệp dẫn xuất để tính. Đây là nợ được ghi rõ, không phải đã sửa. Càng chờ, nợ càng nhỏ với đặc trưng ngắn: từ giữa năm 2027 không cửa sổ 120 phiên nào còn chạm khóa; riêng tập huấn luyện thì vẫn chạm.

## 4. Điều không làm

- Không ghi số thay, không nội suy, không hỏi lại nguồn, không thêm nguồn giá mới.
- Không sửa `paper/`, `ledger/`, `research/`, sổ NAV hay báo cáo đã phát hành theo ngày. Không khớp lùi lệnh nào. Không chạy lại lần thử đã ghi.
- Không mở cửa nào ở §2.4, không sửa `governance/`.

## 5. Nghiệm thu

1. Mọi tệp trong `data/store/` giữ nguyên từng byte; `tools/ledger_audit.py` xanh.
2. Công cụ chạy trên nền đo ra 455, 140 và 2 khóa, không trùng, dựng lại đúng từng byte.
3. Đang cách ly mà xóa bảng, sửa một ký tự của bảng, sửa một dòng gốc bị cách ly, hoặc sửa hết mọi dòng ấy: mỗi ca dừng, không ghi đầu ra tính từ giá. Hằng số `None`: đầu ra giống `main` từng byte. Kiểm thử dùng kho giả không đổi kết quả. Đã đo ngày 29/12/2026 bằng bản thử viết nhanh, không phải mã thi công, trên nền `f1dc645`: đòi bảng ở mọi kho thì riêng `test_fwd_books` đỏ 51 trên 60; theo quy tắc ở §2.3 thì cả 31 tệp kiểm thử có dùng giá đều đạt.
4. Mở riêng từng cửa ở §2.4 trên bản sao: kiểm thử bắt buộc đỏ và `cycle` dừng, nêu đúng tên cửa; mở cửa FWD thì nhánh «đã xử lý» của `main` cũng dừng. Trạng thái thật của kho: cả bốn đóng.
5. Phân rã: 20 mức NAV sạch thì có kết quả, 19 mức thì chưa; 17 cặp có khoảng hở thì chưa; chuẩn 100 suốt kỳ trong khi NAV xen kẽ 100 và 101 thì không có beta, alpha hay câu kỹ năng.
6. **Không rò.** Thay năm số của mọi dòng cách ly bằng số ngẫu nhiên vẫn thỏa đúng điều kiện của nhóm ấy ở §1 (nhóm A giữ khối lượng 0 và bốn giá bằng nhau, nhóm C giữ bốn giá bất nhất), dựng lại bảng và hằng số, chạy lại: phân rã, nhãn chế độ, các dòng sự kiện quyền và bảng ô biến động trong báo cáo và `ENGINE_STATE`, cùng số đếm lỗi và cờ tạm dừng, không đổi, trừ danh tính. Chạy cả trên kho giả nối thêm hơn 120 phiên sạch, vì trên kho hiện nay nhãn luôn là `UNKNOWN`.
7. Phát hành, thử trên kho git cục bộ: PR kích hoạt quên thu hồi thì `validate` đỏ; lượt robot chạy mã cũ rồi rebase lên cây đã kích hoạt không đẩy được −11,24%; `git show HEAD:` với cả hai tệp thu hồi, sau khi kích hoạt và sau khi hoàn tác, đều không còn số cũ.
8. Phép cắt, mỗi phép làm riêng phải làm kiểm thử hỏng: bỏ kiểm tồn tại bảng; bỏ từng cửa trong bốn cửa; bỏ điều kiện phiên liền trước ở §2.5; bỏ phép kiểm danh tính trong `validate`, từng tệp một; in lại nhãn chế độ khi cửa sổ chưa sạch; bỏ luật trung vị ở §2.7.

**Trần tệp.** `engine/data.py`, `engine/attribution.py`, `engine/regime.py`, `engine/run_cycle.py`, `engine/report.py`, `tools/validate.py`, `tools/fpt_readonly_report.py`, một công cụ mới trong `tools/`, `data/price_withdrawals.csv`, `reports/attribution_latest.json`, `state/ENGINE_STATE.json`, một tệp kiểm thử mới và dòng khai của nó trong `.github/workflows/tests.yml`. Cần tệp khác thì dừng và phân xử. Kiểm thử đang có chỉ sửa ở khẳng định trái trực tiếp với §2, ghi rõ trong thân PR; không bỏ kiểm thử nào.

## 6. Điều ADR đường đọc sau này phải giải

Các vòng chấm trước đã đo, giữ lại để không học lại từ đầu: bỏ số sai làm đổi dấu mô hình huấn luyện lại và nâng `DEGRADING` lên `WATCH` dù không ngày dự báo nào chạm khóa (GPT5, bản 7); phép lấp `ffill`, `fillna(0)` và cửa sổ chế độ làm ô trống lan ra 60 trên 65 phiên; sự kiện quyền thiếu giá tham chiếu vẫn được áp hệ số (GPT3, VNM 17/12: 0,97212 thành 0,97258); thiếu giá phiên trước làm mất khóa biên độ và lệnh bán được khớp (GPT3); số hỏi lại từ nguồn đã chia theo lần tách về sau, dính bảy ô. Thiết kế đầy đủ của bản 7 nằm ở commit `ef87249f35efa3d3181f4e20f8a1e37e330babee`.

## 7. Điều kiện hoàn tác

Xét lại sau 20 phiên kể từ ngày gộp mã. Hoàn tác nếu xảy ra một trong ba điều:

1. Đối chiếu nguồn thứ hai do ghế khác hãng tự chọn cho thấy hơn 10% số ô nhóm A và B có giá đóng trong kho bằng đúng giá đóng của chính phiên ấy, danh sách ô khóa trước khi so, tối thiểu 100 ô.
2. Hai lần dựng bảng trên cùng một kho ra hai dấu khác nhau.
3. Một đầu ra công bố, ngoài phần nợ đã ghi ở §3 và báo cáo ngày đã phát hành, vẫn chứa số tính từ dòng cách ly mà kiểm thử không bắt được.

Hoàn tác không mở cửa nào ở §2.4: bốn cửa ấy có khóa riêng của mình từ trước.

## 8. Phương án đã bỏ

- **Rút khỏi đường tính ở mọi nơi** (bản 7). Đúng hướng về lâu dài, nhưng phục vụ những nơi đang đóng và còn đường huấn luyện lại chưa giải. Hoãn sang ADR riêng, làm khi có nhu cầu mở cửa.
- **Rút rồi thay bằng số hỏi lại** (bản 1 tới 6). Kéo theo bốn rủi ro ở §6.
- **Ghi đè dòng sai.** Trái ADR-0006 và xóa mất bằng chứng.
- **Để nguyên, chỉ chờ.** Số sai tiếp tục được công bố và không có gì chặn người sau mở cửa trên nền dữ liệu ấy.
