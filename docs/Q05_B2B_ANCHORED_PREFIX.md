# Q05-B2b — K3a: giới hạn chọn revision bằng prefix có receipt

Base 46a32bf1f010b83f4d608ee48b9ab292f603de12 (#156 merged).
Phạm vi #151/7305013633, ADR-0030. K3a là thuật toán chọn có điều kiện,
**chưa xác thực witness/thời gian độc lập thực tế (K3b)**. Không nâng PIT,
không thay dữ liệu, calendar, quyền, revision_id, API cũ hoặc evaluate_case.

## Lỗ hổng mô hình hiện có

revision_as_of đọc toàn bộ JSONL rồi lọc recorded_at tự khai. sealed_prefix
chỉ kiểm hash đoạn đầu, không giới hạn đoạn được chọn. Một suffix ghi lùi
nhưng vẫn tăng theo thứ tự log có thể thay kết quả quá khứ. API đó giữ nguyên
nghĩa ứng viên khai báo, không được coi là tái dựng lịch sử có chứng cứ.

## API mới

audit_anchored_revision_as_of(raw, *, log_id, receipt_catalog_bytes,
expected_catalog_sha256, venue, ticker, session, as_of) trong market_temporal.py.

- raw và catalog là byte nguyên gốc. Catalog UTF-8 JSON chính xác schema:
  schema_version=1, log_id, receipts (list). Receipt chính xác receipt_id,
  witness_id, witnessed_at (ISO offset), receipt_ref, log_id, byte_count
  (int không âm), prefix_sha256 (64 hex thường).
- Một catalog gắn một log_id. ID không rỗng, chữ/số ASCII và dấu . _ : -,
  dài tối đa 128. Trùng receipt_id, sai log, schema/JSON/offset/hash pin sai
  bị từ chối. Pin catalog phải được giữ ngoài log, lưu cùng chứng cứ gốc.
  Caller tự tạo catalog/pin, đặt witness_id là tên sở giao dịch hoặc Git
  timestamp KHÔNG làm chứng cứ độc lập.
- Chỉ xét receipt có witnessed_at <= as_of theo UTC. Không có receipt
  đủ thời điểm => NO_ELIGIBLE_PREFIX, không khẳng định không có revision.
- Tất cả receipt đủ thời điểm phải khớp byte prefix và ranh giới dòng,
  không fallback nếu một receipt lỗi. Chọn prefix lớn nhất; cùng độ dài
  chọn timestamp sớm nhất, rồi receipt_id để tất định.
- Chỉ parse JSONL tới prefix được chọn; dùng read_revisions để kiểm hash,
  ancestry, OHLCV, timestamp. recorded_at trong từng prefix không được
  muộn hơn witnessed_at của receipt tương ứng. Không kiểm hash, parse hoặc
  lấy ứng viên từ suffix. Schema catalog phải hợp lệ kể cả metadata tương lai;
  không kiểm byte của receipt sau cutoff. Prefix ngắn nhất không được tự
  coi là có dữ liệu cũ hơn nếu không có receipt.
- Chọn row cuối của đúng (venue,ticker,session) trong prefix; không có row
  => NO_CANDIDATE_IN_PREFIX. Volume 0 giữ bản cuối ZERO_VOLUME_CANDIDATE_ONLY,
  không hồi sinh bản volume dương. Các row còn lại PREFIX_BOUND_CANDIDATE_ONLY.
- Kết quả chứa receipt chọn, số receipt đủ thời điểm và SHA canonical danh sách
  receipt đủ thời điểm (sắp receipt_id); không chứa full-log hash hoặc pin
  toàn catalog để không đổi kết quả as-of khi thêm dữ kiện tương lai hợp lệ.
  Người gọi lưu pin/catalog thực tế riêng cho kiểm toán.
- Hash chỉ kiểm toàn vẹn. temporal_evidence=UNKNOWN, witness_verification và
  source_verification=NOT_PERFORMED, rights=UNKNOWN, semantic_review=NOT_PERFORMED,
  uses=blocked_uses(), real_case_authorized=false kể cả ca sạch.
  Không có cờ tự khai nào mở được. Không chứng minh giờ nguồn, quyền, giá giao dịch,
  phạm vi revision hoặc tính đúng đắn lịch/rổ.

## Phần còn mở K3b và K5

Cần cơ chế xác thực một witness/custodian độc lập với người ghi log, định danh
log được quản lý ngoài writer, kiểm dấu thời gian và nguồn receipt, bảo quản
pin trước cutoff, chống backdate/rollback của chính catalog. Chưa có trust root,
dịch vụ hoặc quyền nguồn được xác minh; không giả chứng thư, không tự mở API,
không coi K3a như bằng chứng thời điểm thật. K5 return/ADV vẫn cần đủ chuẩn từng
điểm và toàn cửa sổ, corporate actions, lịch, nguồn, quyền và nghĩa số liệu.

## Kiểm định

Bổ sung AnchoredRevisionTests vào tests/test_market_evidence.py trong CI hiện
hành. Fixture tổng hợp: ca sạch, suffix ghi lùi, suffix hỏng, future-only,
đúng cutoff/múi giờ, volume 0, sai hash/size/log/pin, mọi receipt được kiểm,
clock conflict, fork, JSON trùng khóa, empty/no-key, thứ tự, tự khai witness.
Không dùng giá thật làm phép đo đầu tư. Không đổi QĐ-B1 hoặc economic_edge.
Hoàn tác PR qua L-09/L-10, không sửa hoặc xóa raw/log/ledger.
