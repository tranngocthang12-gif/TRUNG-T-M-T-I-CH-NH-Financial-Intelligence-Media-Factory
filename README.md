# TRUNG TÂM TÀI CHÍNH

**Financial Intelligence & Media Factory — mở rộng hỗ trợ quyết định theo ADR-0030 (30/11/2026).**

Mục tiêu: dùng năng lực sẵn có của AI cùng dữ liệu đúng thời điểm, công cụ tính, kinh nghiệm có điều kiện và hậu kiểm để cải thiện việc nghiên cứu và ra quyết định đầu tư. Ưu thế so với AI độc lập và hiệu quả đầu tư là hai giả thuyết cần đo; dự án chưa tuyên bố đã đạt.

Bản thay đổi ADR-0030 được Owner ủy quyền xây dựng, còn chờ review khác nhà cung cấp và gộp theo quy trình hiện hành. Một bản kiến trúc duy nhất ở [ARCHITECTURE.md](architecture/ARCHITECTURE.md). Mọi AI làm việc đọc [BOOT.md](BOOT.md).

## Trạng thái có thể kiểm

| Thành phần | Hiện trạng |
|---|---|
| Hồ sơ mã và phiếu máy | Quy trình cũ tiếp tục; kiểm nguồn/số và niêm phong; máy chưa bảo đảm mọi ý nghĩa kế toán |
| Làn `decision_support` | Có mã và kiểm thử trên ví dụ tổng hợp; **chưa kiểm chứng hiệu quả đầu tư** |
| Sổ kinh nghiệm | 56 bài học, toàn bộ NHỚ, 0 CÓ TRANG; 38 tên sách được nhắc không phải 38 sách đã đọc |
| Vĩ mô | Có bảng phơi nhiễm ADR-0023; mới thêm tính kịch bản tuyến tính với độ trễ/đơn vị; hệ số vẫn là giả định |
| Định giá | FCFF DCF phạm vi hẹp và mặt giả định tăng trưởng hàm ý từ giá; chưa có pipeline định giá doanh nghiệp thật tự động |
| Quyết định | Mua/chờ/giữ/giảm/thoát/cần kiểm tra có điều kiện, kiểm dữ liệu và một số giới hạn danh mục |
| Engine giá cũ | Không mở lượt thử mới; cấu hình 0, policy và điểm ghi registry chặn đường chạy tay |
| Lợi thế so AI độc lập | Có giao thức thiết kế; chưa có kết quả đối chứng mới |
| Lệnh thật, tự chi tiền, công bố khuyến nghị | Không có quyền hoặc tích hợp được mở trong gói này |

## Chạy bản thử ngoại tuyến

```bash
python -m decision_support --demo
python -m tools.experience_audit --summary
```

Demo dùng mã `SYNTH_DEMO` và số liệu giả định, in JSON ra stdout. Nó minh họa sáu trạng thái hành động, DCF, giá mua có điều kiện, độ nhạy kỳ vọng và truyền dẫn cú sốc có độ trễ. Không ghi vào Ledger, không khớp lệnh và không có kết quả đầu tư thật.

Trường hợp riêng dùng cùng cấu trúc [mẫu JSON](examples/decision_case.synthetic.json):

```bash
python -m decision_support --case /PRIVATE/case.json
```

Đầu vào thật không được mang namespace giả định. `REVIEWED` là xác nhận do người chuẩn bị dữ liệu khai; mã kiểm kiểu, kỳ, thời gian, đơn vị và liên kết, chưa tự mở tài liệu để xác minh ý nghĩa. Không đưa case/vị thế/vốn thật lên kho công khai. `--evaluated-at` dành cho replay có dấu thời gian rõ; kết quả replay không được dùng như lệnh hiện tại.

Định giá đang dùng FCFF hằng năm đã chuẩn hóa, số dư nợ và số cổ phiếu theo ngày riêng, WACC và các giả định nhất quán do người phân tích cung cấp. Chưa hỗ trợ tự động ngân hàng, doanh nghiệp có FCFF nền âm, định giá các tài sản ngoài hoạt động phức tạp hay toàn bộ cấu trúc quyền lợi cổ đông.

`proposed_quantity` là ý định thay đổi vị thế. `daily_executable_quantity` chỉ là lượng vượt được giới hạn lô/thanh khoản đang mô hình hóa, **không phải số lượng chắc chắn được khớp**. Không có broker/order API trong package.

## Kiểm tra

```bash
python tools/validate.py
python -m pytest -q tests/test_decision_support.py tests/test_macro_scenarios.py tests/test_experience_audit.py
```

Các test mới được liệt kê trong workflow Tests cùng bộ kiểm hiện hữu. `governance/DECISION_POLICY.yaml` là chính sách làn mới và khóa bổ sung trước khi engine cũ ghi lượt thử. Các giao thức Ledger, sổ đã niêm phong, `SAFETY_STATE.yaml` và review gate được giữ nguyên.

## Đọc thiết kế và bằng chứng

- [ADR-0030: phạm vi, luật thay thế và hoàn tác](architecture/adr/ADR-0030-nang-luc-quyet-dinh-dau-tu.md).
- [Kiểm toán kinh nghiệm từ sách](docs/KIEM_TOAN_KINH_NGHIEM_20261130.md).
- [Đối chứng AI và giả thuyết kiến trúc](docs/DOI_CHUNG_AI_VA_GIA_THUYET_KIEN_TRUC.md).
- [Hướng dẫn vận hành](docs/HUONG_DAN_VAN_HANH.md).
- [Trạng thái hiện tại](state/PROJECT_STATE.yaml), [năng lực làn mới](state/DECISION_CAPABILITIES.yaml).

Phần tiếp theo cần bằng chứng riêng: dữ liệu đúng thời điểm và quyền sử dụng; xác minh nghĩa tài liệu; hiệu chỉnh cơ chế vĩ mô; chuyển bài học phù hợp thành ca nghiên cứu; mô phỏng khớp và đối soát; benchmark cùng ngân sách; theo dõi quyết định trước khi sự kiện xảy ra. Không gán các phần đó trạng thái hoàn tất chỉ vì khung phần mềm chạy được.
