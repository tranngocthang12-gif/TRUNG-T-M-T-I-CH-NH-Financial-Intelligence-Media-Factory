"""Phân rã lợi nhuận: TẠM NGỪNG. Không tính số nào, không đọc sổ giấy hay bảng giá. Mở lại phải có ADR riêng."""
from .config import save_json

PAUSED = {"status": "TẠM NGỪNG",
          "reason": "Khi tạm ngừng, sổ giấy toàn tiền nên phân rã không nói gì về kỹ năng, và hai vòng chấm liền tìm ra alpha giả "
                    "ở khoảng nhiều phiên; mở lại phải có ADR riêng."}

def run():
    save_json("reports/attribution_latest.json", PAUSED)
    return dict(PAUSED)
