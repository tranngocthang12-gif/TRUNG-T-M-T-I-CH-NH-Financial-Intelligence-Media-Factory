# Q05-A — dữ kiện giá, bản quan sát và vintage ứng viên

Phạm vi: Issue #151, ADR-0006 giữ kho gốc chỉ-ghi-thêm, ADR-0030 và L-02 cho làn mới. Đây là bước 1, không phải xác nhận PIT-001 đã READY. Không sửa engine legacy, lịch, raw, Ledger, thử nghiệm, quyền nguồn hoặc tiền. Không thêm nhà cung cấp.

## 1. Chẩn đoán đọc-only
Từ gốc kho:

```sh
python -B -m tools.market_evidence_audit --date 2026-11-30 --prices data/store/prices/2026-11.csv --calendar data/trading_calendar.csv
```

Kiểm CSV chính xác schema và khóa ngày/mã; ngày trước lấy từ **lịch khai báo**, không tự suy ngày nghỉ theo volume. Có thể truyền nhiều `--expected-ticker` nếu có rổ đúng thời điểm; đó vẫn chỉ là rổ khai báo. Không có rổ thì missing_tickers=null, không giả vờ đủ. OHLCV sai bị ghi riêng; toàn phiên có dòng nhưng mọi volume=0 là SUSPECT_ALL_OBSERVED_ZERO_VOLUME, phiên được khai mở nhưng thiếu dòng là MISSING_SESSION. Một mã zero volume khác với phiên hỏng toàn bộ; giá phẳng nhưng volume dương có thể có giao dịch. Ngày đóng theo lịch là NON_SESSION hoặc NON_SESSION_WITH_ROWS; không xác thực lịch HOSE từ Yahoo. Không tính lợi suất từ dữ liệu thiếu hoặc mặc định giao dịch không đổi. Mọi kết quả vẫn chưa đủ chuẩn giao dịch hoặc PIT. observed_at legacy không có offset, công cụ đọc hồi cứu, không dùng timestamp đó làm bằng chứng đã biết từ quá khứ.

Ca 30/11: prefix 32525 byte của data/store/prices/2026-11.csv tại e9c825d, SHA-256 f735ce371b3691894e398e74946a55b83c1f29161979f00b39c2a7a876a9a3e5, có 35/35 zero-volume, OHLC phẳng, close trùng ngày 27/11. Test đọc chính prefix gốc, không sao chép bộ dữ liệu mới; dùng hai nhãn phiên lịch đã ghi trong Issue #151. Không khôi phục giá từ bản tin tóm tắt. Nguồn VSDC/HOSE gốc đầy đủ vẫn cần quyền và đối chiếu.

## 2. Vintage ứng viên riêng, không sửa raw

`seal_revision(body)` nhận chính xác các trường (ví dụ tổng hợp):

```json
{
  "venue":"HOSE", "ticker":"AAA", "session":"2026-11-30",
  "session_end_at":"2026-11-30T08:00:00Z",
  "source_available_at":"2026-11-30T09:00:00Z",
  "received_at":"2026-12-01T01:00:00Z",
  "recorded_at":"2026-12-01T02:00:00Z",
  "source_id":"SYNTH_SOURCE", "source_locator":"fixture:row",
  "source_sha256":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
  "rights_ref":"synthetic fixture only", "reason":"synthetic correction",
  "parent_id":null,
  "ohlcv":{"open":100,"high":100,"low":100,"close":100,"volume":0}
}
```

Đầu ra thêm revision_id (SHA-256 JSON UTF-8 chuẩn tuần tự Python, sort_keys, separators compact, không NaN); source_sha256 là **khai báo** hash tài liệu nguồn, không phải hash record. Không tự xác minh quyền/source bytes hay sự thật của dữ kiện. Mỗi khóa venue/ticker/session là một chuỗi: parent_id phải bằng id gần nhất hoặc null nếu dòng đầu. `read_revisions(raw_bytes, sealed_prefix=(byte_count, sha256))` kiểm JSONL UTF-8, khóa trùng, hash, parent, thứ tự recorded_at toàn sổ và tăng nghiêm ngặt trên cùng khóa; prefix phải kết thúc tại ranh giới dòng, so byte hash neo trước. Không truyền prefix thì chỉ kiểm nhất quán nội bộ, không chứng minh bất biến. Đầu ra là ứng viên, không phải sổ giao dịch. Không có hàm ghi log hay sửa raw. Nếu có dùng log riêng, neo prefix và nhật ký nhận độc lập trước, không đưa dữ liệu riêng hoặc dữ liệu cấm lưu lên GitHub.

`revision_as_of(raw_bytes, venue=..., ticker=..., session=..., as_of=..., sealed_prefix=...)` chọn bản cuối có recorded_at <= as_of. Thứ tự end <= available <= received <= recorded; ngày end theo Asia/Ho_Chi_Minh khớp session. Không chấp nhận timestamp không offset. Giờ đóng, giờ nguồn, giờ nhận và giờ ghi vẫn tự khai; cấu trúc không chứng minh chúng đúng. Không hồi tố bản sửa ghi sau cutoff; không quay về bản volume dương cũ nếu bản mới có volume=0. Log sai hash/chain bị từ chối, không tự dùng bản cũ.

## 3. Ma trận đủ điều kiện hiện tại

| Đầu vào | Chẩn đoán | Tham khảo định giá | Giá/khối lượng khớp, lợi suất | Quyết định PIT |
|---|---|---|---|---|
| Raw thiếu/zero-volume/không rõ lịch | Chỉ chẩn đoán, gắn trạng thái | Cần đối chiếu | Chặn | Chặn |
| Raw hoặc vintage có volume dương | Chỉ chẩn đoán, ứng viên | Cần đối chiếu | Chặn | Chặn |
| Revision đến sau cutoff | Không có trong snapshot đó | Không dùng như đã biết trước | Chặn | Chặn |
| Ví dụ tổng hợp | Kiểm công thức, không chứng cứ thị trường | Giả định minh họa | Không khớp thật | Chỉ phiếu tổng hợp |

Chọn thận trọng: `evaluate_case` chặn mọi case không tổng hợp cho đến khi có adapter xác minh thực sự, kể cả Fact REVIEWED tự khai, market_evidence tự gắn hoặc giá trị volume dương. Không thêm cờ YAML để lách. Hàm DCF/mô phỏng thuần vẫn được dùng chẩn đoán điều kiện giả định; không biến thành hành động đủ điều kiện cho mã thật. Q05-B/Q06 cần nguồn được phép lưu, byte/hash/định vị, lịch và rổ đúng thời điểm, bằng chứng nhận và sửa, kiểm toàn bộ cửa sổ ADV, quyền/cổ tức, liên kết đúng Fact và danh mục, sau đó mới xem xét mở phiếu thật có điều kiện qua PR và kiểm chứng riêng.

### Bổ sung Q05-B1/K4 — cách ly phiếu tổng hợp

Không đổi dữ liệu, schema đầu vào v2 hay điều kiện chặn case thật. Từ phiên bản phần mềm 0.1.1, case_id, ticker, portfolio_id, sector_id và entity của mọi Fact tổng hợp phải thuộc namespace SYNTH_ (hậu tố ASCII không rỗng); source_id thuộc SYNTHETIC_, source_locator bắt đầu synthetic: và có hậu tố không rỗng/không khoảng trắng; review_status là SYNTHETIC. Thiếu hoặc lẫn namespace thì NEEDS_REVIEW/BLOCKED. Đây là kiểm cấu trúc, không chứng minh dữ liệu gốc là giả lập; người gọi vẫn phải chỉ cung cấp số liệu tổng hợp hợp lệ.

Phiếu giữ phép tính ý định và giới hạn lô/thanh khoản giả định trong proposed_quantity, simulated_daily_eligible_quantity và simulated_market_tradable. Không dùng chúng làm khả năng khớp thật. Các trường daily_executable_quantity=0, market_tradable=false, execution_available=false, live_order_authorized=false và market_evidence.real_case_authorized=false trên mọi phiếu, kể cả lỗi trước bước xác minh. Không mở adapter PIT. risk_gate PASS chỉ là kết quả giả định trên fixture; không đổi phiếu cũ. Kiểm các namespace, relabel, CLI JSON, ca sạch và ca lỗi. Q05-B phần K1/K2/K3/K5 và Q06 tiếp tục mở; không kết luận đã khôi phục giá hoặc quyền dữ liệu thật.

## 4. Kiểm thử, giới hạn và hoàn tác

`python -B -m pytest -q tests/test_market_evidence.py tests/test_decision_support.py`. Ca tổng hợp: ngày nghỉ, phiên thiếu, 30/11 lặp đồng loạt, 23/11 kiểu một vài mã zero-volume, OHLC phẳng giao dịch dương, rổ thiếu, dữ liệu sai, hash/prefix, fork, cutoff/offset, bản sửa volume 0, không thay byte đầu vào, case thật tự khai. Test prefix kho thật là phép kiểm dữ liệu/kiến trúc, không phải backtest LLM. Không chứng minh nguồn đã kiểm hoặc lợi thế đầu tư; PIT-001 lịch sử vẫn NOT_READY. Hoàn tác module và gate qua PR có review; không xóa raw, không sửa ledger. Không được mở quyền chỉ vì rollback.

Cần tiếp: Q05-B xác minh nguồn/calendar/universe/corporate action, Q06 typed adapter và semantic review, không dùng chi phí/API chưa được cấp quyền. Issue #151 chưa đóng khi chưa có CI, phản biện, merge và đối chiếu nguồn thực tế.
