# Q05-B2c — K3b-1: replay catalog theo checkpoint được lưu riêng

Base cdfb1b1bf63a69a1c58a341a89f1c4f589ac0cfd (#157 merged). Phạm vi
#151 và ADR-0030. **Chưa xác thực custodian, nguồn thời gian hoặc tính đầy đủ
của pin (K3b-2).** Không dùng hash như chữ ký, không dùng kết quả cho PIT thật.

## Phản ví dụ và lựa chọn

K3a nhận catalog C2 có receipt mới khai witnessed_at trước cutoff, dù bản C2
chỉ được lưu sau cutoff. Nếu C1 chỉ phủ A và C2 phủ A+B, API K3a với pin C2
có thể chọn B cho quá khứ. Bản review #157 đã chỉ ra đúng giới hạn này.
Thêm checkpoint của *catalog* (không chỉ raw log). C1 được quan sát ở T1;
C2 ở T2. Chọn C1 khi T1 <= cutoff < T2, kể cả receipt mới khai giờ cũ.
Không thêm engine, không thay API K3a, không thay các receipt đã có.

## Hợp đồng đọc-only

market_custody.seal_catalog_checkpoint(body) tạo content address, không ký.
Mỗi dòng JSONL: kind=TTC_CATALOG_CHECKPOINT_V1, log_id, custodian_id,
observed_at (ISO offset), catalog_sha256, parent_id (null ở genesis), evidence_ref,
checkpoint_id=SHA-256 của JSON canonical body. Chính xác trường; identity
theo _identifier của K3a. Một chain chỉ dùng một custodian (rotation chưa hỗ trợ).

audit_checkpointed_revision_as_of(raw, *, log_id, custodian_id,
checkpoint_journal_bytes, retained_tip_id, catalog_versions, venue, ticker,
session, as_of).

- retained_tip_id phải lấy từ bên lưu giữ độc lập, không chọn tip từ journal
  đang bị kiểm. Pin là checkpoint_id; không có fallback. Kiểm hash/parent/log/
  custodian và thời điểm observed_at tăng nghiêm ngặt đến đúng tip; tip thiếu
  bị từ chối. Suffix sau tip không đọc. Nếu chính pin bị cuộn về trước hoặc
  bị giả, replay không biết. Không coi chuỗi đúng là xác thực bên lưu giữ.
- catalog_versions là map SHA-256 -> byte gốc catalog K3a. Chỉ đọc các phiên
  bản của checkpoint observed_at <= cutoff. Kiểm mọi phiên bản đủ thời điểm,
  không fallback nếu một bản thiếu/sai. Receipt phải append-only theo mảng,
  không sửa/xóa/đổi thứ tự; receipt_id unique theo K3a; receipt mới không thể
  khai witnessed_at sau thời điểm checkpoint quan sát nó. Không kiểm catalog
  tương lai; schema chain trước tip vẫn phải hợp lệ.
- Chọn checkpoint đủ thời điểm cuối cùng. Nếu không có, NO_CHECKPOINT_BY_CUTOFF
  và candidate_report=null; không chứng minh không có revision. Nếu có,
  CHECKPOINT_BOUND_CANDIDATE_ONLY kèm candidate_report từ K3a (giữ các trạng
  thái NO_ELIGIBLE_PREFIX, NO_CANDIDATE_IN_PREFIX, ZERO_VOLUME... bên trong).
  Chọn đúng key; mọi receipt thuộc bản chọn vẫn qua K3a kiểm raw/hash/line/
  record time. Giữ selected_checkpoint, retained_tip_id và checkpoint đầu
  tiên chứa receipt được chọn. Cùng cutoff có thể có pin mới; chỉ bảo đảm
  candidate_report/selected_checkpoint không đổi với phần mở rộng hợp lệ
  sau cutoff, không cam kết audit envelope có pin khác sẽ trùng byte.
- Receipt mới khai witness trước checkpoint liền trước được ghi
  late_claim_receipt_ids: có thể đến muộn hoặc ghi lùi, không khẳng định gian
  lận. Không đánh đồng receipt prefix-existence với full log head.
- Giới hạn replay: 4096 checkpoint, 16384 byte/dòng, 8 MiB/catalog, 64 MiB
  cộng các bản catalog đủ thời điểm (tính mỗi lần replay). Từ chối vượt giới
  hạn, không cắt bớt rồi gọi đủ; RecursionError/UnicodeError ở boundary JSON
  được chuyển ValueError. Đây không phải bảo đảm chống mọi tài nguyên DoS.
- temporal_evidence=UNKNOWN, custodian_verification=NOT_PERFORMED,
  checkpoint_time_evidence=UNKNOWN, source_verification=NOT_PERFORMED,
  rights=UNKNOWN, semantic_review=NOT_PERFORMED, uses=blocked_uses(),
  real_case_authorized=false. Không có caller flag nâng quyền.

## K3b-2a — tín hiệu khoảng checkpoint khai báo (schema báo cáo 2)

Tiếp thu góp ý của Claude tại bản chấm #158/7323913517. Không đổi chữ ký API,
định dạng checkpoint V1, catalog, raw hoặc kết quả chọn ứng viên của K3b-1.
Báo cáo mới có schema_version=2; không diễn giải lại báo cáo schema 1.

`declared_checkpoint_span` có basis=DECLARED_OBSERVED_AT, các mốc đầu,
tip và checkpoint tiếp theo **đã nằm trong chain đến tip**, chuẩn hóa UTC.
next_retained_checkpoint_observed_at=null nếu không có checkpoint kế tiếp
trong chain được giữ. Status gồm bốn trường hợp loại trừ nhau:

- CUTOFF_BEFORE_RETAINED_GENESIS: chưa có checkpoint đủ thời điểm.
- CUTOFF_AFTER_RETAINED_TIP: cutoff nằm sau tip cung cấp, không biết các
  checkpoint sau tip. Không tự chọn tip mới, không đọc suffix.
- CUTOFF_AT_RETAINED_CHECKPOINT: trùng mốc observed_at khai báo (kể cả offset).
- CUTOFF_BETWEEN_RETAINED_CHECKPOINTS: nằm giữa hai mốc khai báo.

Mọi trường hợp coverage_evidence=UNKNOWN, kể cả trùng checkpoint. Đây là
quan hệ thứ tự theo đồng hồ khai báo, KHÔNG là proof of existence, freshness,
absence, completeness hoặc quyền sử dụng. Biết timestamp checkpoint tương
lai từ chain không có nghĩa được đọc catalog của nó. Khi pin mở rộng hợp lệ
sau cutoff, envelope có thể đổi trong khi candidate_report và
selected_checkpoint không đổi.

genesis_late_claim_assessment=NO_PRIOR_CHECKPOINT, genesis_receipt_count
là số receipt trong catalog genesis đủ thời điểm đã kiểm cấu trúc. Nếu
cutoff trước genesis: NOT_INSPECTED, count=null. Danh sách late claim rỗng
không chứng minh receipt genesis đến đúng giờ; ở các checkpoint sau, danh
sách chỉ ghi ca chạm điều kiện cũ, không kết tội hoặc chứng thực thời gian.

Bảy test bổ sung: pin cũ, giữa hai mốc, trước genesis, biên offset, suffix
kể cả hợp lệ, giới hạn genesis, custodian/thời gian tự xưng. Giữ tests
K3b-1. Không mở khóa temporal_evidence, uses hoặc real_case_authorized.

## K3b-2 còn mở

Tách chứng thực server time, quyền/nguồn byte, và custodian giữ checkpoint.
Có thể kế thừa kinh nghiệm ADR-0011 về timestamp máy chủ GitHub/dấu nhận
bot chưa sửa, nhưng chưa xác định identity độc lập, key/trust policy, chứng
cứ thời gian và pin retention thật cho log này. Không coi ngày commit, tên
witness, catalog tự khai hoặc test signature là chứng thực độc lập. Bên giữ
pin cần xác minh domain/log, dấu nhận gốc, thời gian, chống rollback/fork,
rotation/revocation và độ phủ checkpoint; không chứng minh absence từ prefix.
Không tự gửi hash dữ liệu riêng đến dịch vụ hoặc dùng API trả phí.
K5 còn mở; real case PIT adapter tiếp tục khóa.

## Kiểm thử và hoàn tác

Thêm CatalogCheckpointTests vào test_market_evidence.py (đã trong CI).
Ca ghi lùi receipt qua catalog, biên cutoff, suffix, missing tip, catalog
rewrite/rollback/reorder, thiếu phiên bản, chain identity/fork/time, late
claim, no checkpoint, forged name/time, duplicate JSON và resource bounds.
Fixture tổng hợp, không tạo journal thật hoặc viết raw/ledger. Không đổi
market_temporal, evaluate_case, legacy, policy, QĐ-B1 hay economic_edge.
Rollback qua PR có review; giữ toàn bộ lịch sử.
