# Q05-B2a — K1/K2: chẩn đoán snapshot đa tháng và pha quan sát

Phạm vi #151, theo 7305013633, ADR-0030; base 4d092f5faf50e7fa8d12a770c8dc70f0bfe70d21.
Đây là lớp chẩn đoán đọc-only, chưa phải PIT adapter. Không thay Q05-A,
revision_id/CLI cũ, raw, lịch legacy, engine, sổ, policy hay quyền thật.

## Hợp đồng v1

`decision_support.market_snapshot.audit_market_snapshot(manifest_bytes, price_files, calendar_bytes, session)`.
API thuần byte, không tự đọc đường dẫn, không mạng hoặc ghi dữ liệu.
Manifest JSON UTF-8 chính xác sáu trường: schema_version=1, venue (HOSE/HNX/UPCOM),
calendar={sha256,byte_count}, files=[{path,month,sha256,byte_count}],
universe_by_session={YYYY-MM-DD:[ticker,...]}, observation_claims=[...].
price_files là dict path->bytes đúng danh mục, CSV đúng RAW_FIELDS của Q05-A.
Mỗi manifest chỉ chứa **một venue khai báo**; khóa (venue,ticker,session).
CSV cũ không có venue; không dùng file trộn sàn để khẳng định venue.
Adapter mapping venue theo nguồn và thời điểm chưa có. Month là YYYY-MM,
mỗi dòng phải đúng tháng; nhiều file cùng tháng được phép nếu không trùng khóa.
Đường dẫn tương đối chỉ là định danh, không truy cập FS. Không chấp nhận file
thừa/thiếu, hash/size sai, JSON/CSV schema sai, khóa trùng kể cả trùng nguyên giá.
Không ghi lại hash của raw hay thay file gốc. Manifest hash chỉ định danh gói.

Lịch khai báo mới: date,is_session,source_id,session_end_at (0/1, giờ có offset
hoặc rỗng khi chưa biết; ngày địa phương VN phải đúng phiên, ngày đóng không có
giờ đóng). Một lịch/venue; không tự đặt 15h, không mặc định ngày thiếu là nghỉ.
Chỉ xác định phiên trước nếu có lịch liên tục từng ngày giữa hai phiên.
Lịch legacy data/trading_calendar.csv không có giờ đóng và không được tự nâng
chuẩn. Không công nhận lịch/venue/universe là đã kiểm chứng chỉ vì hash khớp.

K1: so OHLCV Decimal cả năm trường, tách lặp close khỏi lặp toàn payload số.
Không so observed_at/source như giá; không suy corporate action, không suy
nguồn giả hoặc không giao dịch từ giá trùng. So từng cặp hợp lệ, báo coverage
mỗi phiên, rổ thay đổi và tập chung; thiếu phiên trước/thiếu file tháng trước/
không cặp hợp lệ => count null, không zero sạch. Nếu có một số cặp nhưng rổ
thiếu/không biết thì số đếm chỉ là phần quan sát; status PARTIAL_OR_UNDECLARED_COVERAGE.
ALL_COMMON_OHLCV_IDENTICAL_SUSPECT chỉ là tín hiệu kể cả volume dương và
rổ thay đổi. Không có lợi suất, không forward-fill, không quy kết giá sai.

K2: observation_claims có đúng path,session,ticker,source_phase (UNKNOWN,
INTRADAY,PROVISIONAL,FINAL), payload_as_of,source_available_at,received_at,
recorded_at (từng giờ ISO offset hoặc null). Claim phải gắn dòng trong file
đã ghim; schema không chứng minh nội dung metadata thực sự do nguồn phát.
payload_as_of là mốc quan sát dữ liệu trong ngày phiên, **khác** giờ tải/ghi.
Các mốc đã có phải theo thứ tự, mâu thuẫn bị từ chối. Không có payload time
thì UNKNOWN dù raw observed_at hoặc recorded_at muộn. Trước giờ đóng khai báo
là INTRADAY_CANDIDATE (FINAL tự khai mâu thuẫn thì CONFLICTING_FINAL_CLAIM);
explicit INTRADAY và PROVISIONAL không thành final vì ghi muộn. Tại/sau close
chỉ có CLOSE_CANDIDATE_UNVERIFIED nếu FINAL và đủ bốn giờ có thứ tự; không
có lịch/giờ/pha/chuỗi giờ => UNKNOWN. Không xác nhận cache/độ trễ/nguồn.
Không đưa intraday vào ancestry close; PR này không ghi/chọn revision.

Ma trận: integrity chỉ SUPPLIED_BYTES_MATCH_MANIFEST; phase per row; temporal
evidence UNKNOWN; coverage theo rổ khai; rights UNKNOWN; semantic review
NOT_PERFORMED. uses luôn kế thừa blocked_uses, real_case_authorized=false.
Không đổi evaluate_case, không suy quyết định thật. Exception integrity/schema
không có kết quả đủ chuẩn. Chưa có K3 anchor độc lập/anti-backdate, K5 return/
ADV attribution, adapter nguồn chính thức, lịch/venue/universe có quyền,
corporate actions hoặc semantic review. Không sửa PIT-001/economic_edge.

## Kiểm thử và hoàn tác

Bổ sung MarketSnapshotTests vào tests/test_market_evidence.py (đã nằm trong
CI). Ca sạch và âm đa tháng, thiếu tháng/row/lịch, ngày nghỉ, đổi rổ,
NaN, duplicate/conflict, byte/hash/size/path/month, giá phẳng dương, giờ trước/
sát/sau, phiên rút ngắn, cache nhận/ghi muộn, provisional, thiếu giờ,
claim sai binding và determinism. Tất cả fixture số bịa. Chạy
`python -B -m pytest -q tests/test_market_evidence.py`.
Rollback bằng revert PR qua L-09/L-10, không xóa raw hoặc mở quyền.
CI và review khác hãng đúng HEAD bắt buộc; chưa xác nhận lợi thế kinh tế.
