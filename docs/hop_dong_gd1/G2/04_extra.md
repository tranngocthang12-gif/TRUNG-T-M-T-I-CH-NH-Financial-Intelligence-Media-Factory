# Bản 2 · 14 cặp bổ sung và phép cắt

Tên cặp tra ở 03_pairs. Mỗi hàng là hai sửa đổi riêng, giữ phần còn lại. Dùng hậu tố a, b ở cặp đôi và Below, At, Above ở bộ ba. Không coi thay đổi riêng về độ lớn là đổi hành động.

| Cặp | Bỏ quy tắc | Bỏ gọi hoặc dữ kiện | Quan sát tại nơi dùng |
|---|---|---|---|
| V2CashHold, V2CashFlatBuy, V2CashFlatWait | Chỉ phủ quyết thiếu tiền sau khi định mua | Bỏ kết quả kiểm ngày khi Q=0 hoặc giá vượt cận | Thẻ, trạng thái, q07, route, delta |
| V2UncertainHold, V2UncertainFlatBuy, V2UncertainFlatWait | Cho HOLD hoặc WAIT lúc UNCERTAIN | Không đưa thesis khi Q=0 hoặc ở vùng giữ | intent, risk_gate, audit.reason, q07 |
| V2DebtFlatBuy, V2DebtFlatWait | Chỉ so dư nợ cuối | Bỏ sổ biến động khi chưa giữ cổ phần | Lý do và quyền phát hành |
| V2ProofFlatBuy, V2ProofFlatWait | Dùng bản A cũ khi rút | Bỏ trạng thái rút khi Q=0 | Q06, frames, q07 |
| V2Gap15L, V2Gap15R | Thay ≥ bằng > | Bỏ phí hoặc làm tròn trước so | gap và buy tại cận còn thông |
| V2Gap05L, V2Gap05R | Thay ≤ bằng < | Đọc dư địa trước phí hoặc làm tròn | gap, V và limit_price |
| R65M, R262032n, R63 | Dùng thẳng card.reasons[0] cho audit.reason | Làm mất phủ quyết khi còn N hoặc V | So audit và thẻ riêng, giữ quyền giảm hợp lệ |

Bộ ba 0,15 dùng v=21000, p=17500 và mos=0,15, cận 17850. Chi phí 0,050001 / 0,05 / 0,049999. Bộ 0,05 dùng p=18750 và chi phí 0,070001 / 0,07 / 0,069999. Mỗi bộ có hai cặp chung điểm giữa, sai khác đúng 1/1000000. Tại vùng giữ, p=18750 và chi phí 0,01 cho 11/100. Vị thế 0 ở vùng mua dùng p=10000. Đây là tham số kiểm kỹ thuật. Phí Q13 không đổi.

## Lệnh 164 C · Vị thế 0 và luận điểm bị bác

Cả bốn cặp lấy R53b làm vế đầu. Bản sai thứ nhất trả WAIT sớm khi finding âm, bỏ qua phủ quyết. Bản sai thứ hai giữ hàm kiểm đúng nhưng phía gọi ghi đè lý do bằng THESIS_INVALIDATED hoặc cấp cap=0 giả khi Q=0. R53ZeroCash, R53ZeroDebt, R53ZeroProof và R53ZeroUncertain phải làm trượt cả hai tại card, audit.reason, audit.reduction, q07, route và delta. Nếu đang kiểm một phủ quyết riêng, làm rơi đúng trường ở path của cặp ấy.
