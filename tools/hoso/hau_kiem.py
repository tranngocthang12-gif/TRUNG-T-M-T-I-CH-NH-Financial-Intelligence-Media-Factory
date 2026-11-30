"""V23/NL-08: hỗ trợ hậu kiểm chỉ đọc (ADR-0021 QĐ-K5, ADR-0024 QĐ-N4).

Không tự chấm điều kiện, không ghi sổ/đổi hồ sơ, không gọi mạng.
SHA hồ sơ và SHA danh sách phải lấy từ bản niêm phong độc lập ở Project.
Đầu ra chứa dữ liệu riêng: chỉ sử dụng ở Project/máy Owner, không commit.
"""
import argparse
import datetime
import hashlib
import json
import pathlib
import re
import sys
import unicodedata

STATES = ("ĐÃ CHẠM", "CHƯA CHẠM", "CHƯA CHẤM ĐƯỢC")
VERDICTS = {
    9: ("ĐỔI", "ĐỔI MỘT PHẦN", "GIỮ NGUYÊN", "CHƯA CHẤM ĐƯỢC"),
    11: ("ĐÚNG", "SAI", "CHƯA RÕ"),
}
CAUSES = ("LỖI DỮ KIỆN", "GIẢ ĐỊNH SAI", "LỖI SUY LUẬN",
          "KHÔNG LỖI, ĐÃ NÊU", "KHÔNG LỖI, BIẾN CỐ MỚI", "CHƯA RÕ")
REVIEWS = ("ĐỒNG Ý", "KHÔNG ĐỒNG Ý", "CHƯA KIỂM")
PROVIDERS = ("OpenAI", "Google", "xAI")  # khai báo, không xác thực người chấm
LIMIT = 16 * 1024 * 1024
HEADING = re.compile(r"^##[ \t]+(.*)$")
TARGET = re.compile(r"^Mục[ \t]+(9|11)(?=[.:\s]|$)")


def _read(path):
    with pathlib.Path(path).open("rb") as stream:
        raw = stream.read(LIMIT + 1)
    if len(raw) > LIMIT:
        raise ValueError("Tệp vượt giới hạn 16 MiB")
    return raw


def _sha(raw):
    return hashlib.sha256(raw).hexdigest()


def _sealed(path, expected, label):
    if not isinstance(expected, str) or re.fullmatch(r"[0-9a-fA-F]{64}", expected) is None:
        raise ValueError(label + ": SHA-256 không hợp lệ")
    raw = _read(path)
    if _sha(raw) != expected.lower():
        raise ValueError(label + ": lệch SHA-256 bản niêm phong; dừng")
    return raw


def _unique_pairs(pairs):
    out = {}
    for key, value in pairs:
        if key in out:
            raise ValueError("JSON có khóa lặp")
        out[key] = value
    return out


def _json(raw):
    def invalid(_):
        raise ValueError("JSON có số không hữu hạn")
    return json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_pairs,
                      parse_constant=invalid)


def _fields(obj, names):
    if not isinstance(obj, dict) or set(obj) != set(names.split()):
        raise ValueError("Trường JSON thiếu/thừa; cần: " + names)


def _text(value):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("Thiếu trường chữ")
    # Giữ nguyên văn bản, kể cả CRLF; không chuẩn hóa chữ đã niêm phong.
    for ch in value.replace("\r\n", "\n"):
        if ch != "\n" and (unicodedata.category(ch).startswith("C")
                           or unicodedata.category(ch) in ("Zl", "Zp")):
            raise ValueError("Trường chữ có ký tự điều khiển/vô hình")
    return value


def _identifier(value):
    value = _text(value)
    if (value != unicodedata.normalize("NFC", value) or value != value.strip()
            or "  " in value
            or any(ch.isspace() and ch != " " for ch in value)):
        raise ValueError("Khóa/mã phải ở NFC, không có khoảng trắng mơ hồ")
    # The identifier alphabet excludes combining marks and blank/filler glyphs,
    # as in ADR-0022. Never normalize a sealed identifier into another key.
    if any(unicodedata.category(ch) in ("Mn", "Mc", "Me")
           or ch == "\u2800" or "FILLER" in unicodedata.name(ch, "")
           for ch in value):
        raise ValueError("Khóa/mã chứa dấu kết hợp hoặc ký tự trống/vô hình")
    return value


def _day(value):
    if not isinstance(value, str) or re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value) is None:
        raise ValueError("Ngày phải có dạng YYYY-MM-DD")
    try:
        return datetime.date.fromisoformat(value)
    except ValueError:
        raise ValueError("Ngày không tồn tại") from None


def _refs(value):
    refs = _list(value)
    for ref in refs:
        _fields(ref, "ma_tep trang")
        _identifier(ref["ma_tep"])
        _positive(ref["trang"])
    return refs


def _review(row, verdict, checked):
    _fields(row, "trang_thai nha_cung_cap ghe ngay pham_vi y_phan_tich y_doi_chieu")
    state = row["trang_thai"]
    if state not in REVIEWS:
        raise ValueError("Trạng thái đối chiếu không hợp lệ")
    if state == "CHƯA KIỂM":
        if any(row[k] is not None for k in ("nha_cung_cap", "ghe", "ngay", "pham_vi",
                                           "y_phan_tich", "y_doi_chieu")):
            raise ValueError("CHƯA KIỂM không được ghi như đã đối chiếu")
    else:
        if row["nha_cung_cap"] not in PROVIDERS:
            raise ValueError("Đối chiếu phải khai nhà cung cấp khác Anthropic")
        _identifier(row["ghe"])
        if _day(row["ngay"]) < checked:
            raise ValueError("Ngày đối chiếu trước ngày chấm")
        if state == "KHÔNG ĐỒNG Ý":
            if row["pham_vi"] not in ("PHÁN QUYẾT", "NGUYÊN NHÂN", "CẢ HAI"):
                raise ValueError("Thiếu phạm vi bất đồng")
            if row["pham_vi"] != "PHÁN QUYẾT" and verdict != "SAI":
                raise ValueError("Bất đồng nguyên nhân chỉ áp dụng cho giả thuyết SAI")
            _text(row["y_phan_tich"])
            _text(row["y_doi_chieu"])
        elif any(row[k] is not None for k in ("pham_vi", "y_phan_tich", "y_doi_chieu")):
            raise ValueError("ĐỒNG Ý không mang trường bất đồng; giữ dòng cũ ở Project")
    return row


def _cause(value, verdict):
    if verdict != "SAI":
        if value is not None:
            raise ValueError("Chỉ giả thuyết SAI có loại nguyên nhân chính")
        return
    _fields(value, "loai nguon_truoc nguon_sau ly_do loi_phu thieu_nguon")
    if value["loai"] not in CAUSES:
        raise ValueError("Loại nguyên nhân chính không hợp lệ")
    before = _refs(value["nguon_truoc"])
    after = _refs(value["nguon_sau"])
    _text(value["ly_do"])
    for item in _list(value["loi_phu"]):
        _text(item)
    if not before or not after:
        # Không bịa trang nguồn để đi qua máy. Ghế đối chiếu quyết định
        # căn cứ còn thiếu có cho phép giữ loại nguyên nhân hay không.
        _text(value["thieu_nguon"])
    elif value["thieu_nguon"] != "":
        _text(value["thieu_nguon"])


def _event(value):
    _fields(value, "ma_bao_cao ky_bao_cao hinh_thuc ngay_cong_bo ngay_phat_hien ngay_gui")
    _identifier(value["ma_bao_cao"])
    _identifier(value["ky_bao_cao"])
    if value["hinh_thuc"] not in ("ĐỊNH KỲ", "THEO SỰ KIỆN"):
        raise ValueError("Hình thức hậu kiểm không hợp lệ")
    published = _day(value["ngay_cong_bo"])
    detected = _day(value["ngay_phat_hien"])
    sent = None if value["ngay_gui"] is None else _day(value["ngay_gui"])
    if published > detected or (sent is not None and detected > sent):
        raise ValueError("Thứ tự ngày công bố/phát hiện/gửi không hợp lệ")
    return detected, sent


def _effective(muc, row):
    """Chỉ áp dụng quy tắc bất đồng QĐ-B4. Không suy đoán phán quyết."""
    review = row["doi_chieu"]
    verdict = row["phan_quyet"]
    cause = None if row["nguyen_nhan"] is None else row["nguyen_nhan"]["loai"]
    touched = row["trang_thai"]
    note = None
    if review["trang_thai"] == "KHÔNG ĐỒNG Ý":
        note = "bất đồng giữa hai ghế"
        if review["pham_vi"] in ("PHÁN QUYẾT", "CẢ HAI"):
            verdict = VERDICTS[muc][-1]
            cause = None
            touched = STATES[2]
        else:
            cause = "CHƯA RÕ"
    return {"phan_quyet": verdict, "loai_nguyen_nhan": cause,
            "trang_thai_cham": touched, "ghi_chu": note}


def _positive(value):
    if type(value) is not int or value < 1:
        raise ValueError("Số dòng/trang phải là số nguyên dương")
    return value


def _list(value):
    if not isinstance(value, list):
        raise ValueError("Cần một danh sách JSON")
    return value


def _sections(raw):
    # Giữ nguyên từng ký tự, dấu và xuống dòng. Không NFC/strip nội dung trích.
    body = raw.decode("utf-8")
    # Chỉ LF/CRLF là xuống dòng; không để Unicode tạo tiêu đề giả.
    for ch in body.replace("\r\n", "\n"):
        if ch not in ("\n", "\t") and (unicodedata.category(ch).startswith("C")
                                      or unicodedata.category(ch) in ("Zl", "Zp")):
            raise ValueError("Hồ sơ có ký tự điều khiển hoặc xuống dòng không hỗ trợ")
    if "<!--" in body or "-->" in body:
        raise ValueError("Khuôn có chú thích HTML; cần đối chiếu thủ công")
    lines = body.splitlines(keepends=True)
    found, current = {}, None
    # Chỉ đọc tiêu đề Markdown cấp 2 của khuôn hồ sơ. Tệp có khối
    # mã/HTML hoặc khuôn khác cần người đọc xử lý, không đoán ranh giới.
    for i, line in enumerate(lines, 1):
        plain = line.rstrip("\r\n")
        if re.match(r"^[ \t]*(?:\x60{3,}|~{3,})", plain):
            raise ValueError("Khuôn có khối mã; cần đối chiếu thủ công")
        if re.match(r"^[ \t]+##(?:[ \t]|$)", plain):
            raise ValueError("Tiêu đề cấp hai thụt đầu dòng; cần đối chiếu thủ công")
        match = HEADING.fullmatch(plain)
        if match is None:
            continue
        if current is not None:
            found[current]["cuoi"] = i - 1
            current = None
        target = TARGET.match(match.group(1))
        if target is not None:
            if re.fullmatch(r"Mục (9|11)\. \S.*", match.group(1)) is None:
                raise ValueError("Tiêu đề Mục 9/11 không đúng khuôn")
            current = int(target.group(1))
            if current in found:
                raise ValueError("Mục 9/11 xuất hiện nhiều lần")
            found[current] = {"dau": i, "cuoi": len(lines)}
    if set(found) != {9, 11} or found[9]["dau"] >= found[11]["dau"]:
        raise ValueError("Không nhận diện duy nhất Mục 9 rồi Mục 11; dừng")
    return lines, found


def trich(ho_so, sha256):
    """Trả cả hai mục của bản khớp SHA, để ghế phân tích lập danh sách đủ."""
    raw = _sealed(ho_so, sha256, "Hồ sơ")
    lines, sections = _sections(raw)
    return {
        "sha256_ho_so": _sha(raw),
        "muc": [
            {"muc": muc, "dong_dau": s["dau"], "dong_cuoi": s["cuoi"],
             "nguyen_van": "".join(lines[s["dau"] - 1:s["cuoi"]])}
            for muc, s in sorted(sections.items())
        ],
        "gioi_han": "Trích nguyên văn cả mục; người đọc phải lập và kiểm đủ điều kiện."
    }


def _key(row):
    muc = row["muc"]
    if type(muc) is not int or muc not in (9, 11):
        raise ValueError("Mục chỉ nhận 9 hoặc 11")
    return (muc, _identifier(row["ma"]), _identifier(row["ky"]))


def lap(ho_so, sha256, danh_sach, sha256_danh_sach, ket_qua):
    """Đối chiếu danh sách niêm phong và kết quả do người chấm cung cấp.

    Kiểm đủ khóa SO VỚI DANH SÁCH, không chứng nhận danh sách đủ theo hồ sơ.
    Mỗi khóa (mục, mã điều kiện, kỳ) giữ nguyên trích dẫn và ngữ cảnh dòng.
    Điều kiện nhiều kỳ phải tách khóa; máy không suy ra kỳ/ý nghĩa.
    """
    raw = _sealed(ho_so, sha256, "Hồ sơ")
    lines, sections = _sections(raw)
    ds_raw = _sealed(danh_sach, sha256_danh_sach, "Danh sách")
    ds = _json(ds_raw)
    _fields(ds, "ma_ck ban sha256_ho_so muc9 ly_do_muc9 dieu_kien")
    _identifier(ds["ma_ck"])
    _identifier(ds["ban"])
    if ds["sha256_ho_so"] != _sha(raw):
        raise ValueError("Danh sách không thuộc bản hồ sơ này")
    if ds["muc9"] not in ("CO_DANH_SACH", "KHONG_AP_DUNG"):
        raise ValueError("Trạng thái Mục 9 không hợp lệ")
    if ds["muc9"] == "KHONG_AP_DUNG":
        _text(ds["ly_do_muc9"])
    elif ds["ly_do_muc9"] != "":
        raise ValueError("Mục 9 có danh sách thì lý do không áp dụng phải rỗng")
    conditions = {}
    ledger_keys, anchors = set(), set()
    for row in _list(ds["dieu_kien"]):
        _fields(row, "muc ma ky dong_dau dong_cuoi nguyen_van")
        key = _key(row)
        if key in conditions or key[1:] in ledger_keys:
            raise ValueError("Khóa điều kiện/kỳ trùng")
        ledger_keys.add(key[1:])
        first, last = _positive(row["dong_dau"]), _positive(row["dong_cuoi"])
        s = sections[key[0]]
        if not s["dau"] < first <= last <= s["cuoi"]:
            raise ValueError("Dòng trích nằm ngoài thân mục đã niêm phong")
        context = "".join(lines[first - 1:last])
        quote = _text(row["nguyen_van"])
        pos = context.find(quote)
        if context.count(quote) != 1 or context.find(quote, pos + 1) != -1:
            raise ValueError("Điều kiện không khớp nguyên văn duy nhất tại dòng đã chỉ")
        anchor = (key[0], first, last, quote, key[2])
        if anchor in anchors:
            raise ValueError("Cùng đoạn điều kiện/kỳ được khai dưới nhiều mã")
        anchors.add(anchor)
        conditions[key] = dict(row, ngu_canh_dong=context)
    if not any(key[0] == 11 for key in conditions):
        raise ValueError("Thiếu điều kiện Mục 11")
    if any(key[0] == 9 for key in conditions) != (ds["muc9"] == "CO_DANH_SACH"):
        raise ValueError("Danh sách Mục 9 mâu thuẫn trạng thái khai báo")

    results_raw = _read(ket_qua)
    results = _json(results_raw)
    _fields(results, "sha256_ho_so sha256_danh_sach lan_hau_kiem ket_qua")
    if results["sha256_ho_so"] != _sha(raw) or results["sha256_danh_sach"] != _sha(ds_raw):
        raise ValueError("Kết quả không thuộc cặp hồ sơ/danh sách này")
    detected, sent = _event(results["lan_hau_kiem"])
    judgments = {}
    for row in _list(results["ket_qua"]):
        _fields(row, "muc ma ky trang_thai can_cu ly_do ngay_cham phan_quyet nguyen_nhan doi_chieu tai_lieu_con_thieu")
        key = _key(row)
        if key in judgments or key not in conditions:
            raise ValueError("Khóa kết quả trùng hoặc không có trong danh sách")
        state = row["trang_thai"]
        if state not in STATES:
            raise ValueError("Trạng thái chạm không hợp lệ")
        _text(row["ly_do"])
        refs = _refs(row["can_cu"])
        if state != STATES[2] and not refs:
            raise ValueError("Đã/chưa chạm phải có căn cứ tệp và trang")
        checked = _day(row["ngay_cham"])
        if checked < detected:
            raise ValueError("Ngày chấm trước ngày phát hiện")
        verdict = row["phan_quyet"]
        if verdict not in VERDICTS[key[0]]:
            raise ValueError("Phán quyết không thuộc Mục 9/11 tương ứng")
        if verdict != VERDICTS[key[0]][-1] and not refs:
            raise ValueError("Phán quyết đã rõ phải có căn cứ tệp và trang")
        missing = _list(row["tai_lieu_con_thieu"])
        for item in missing:
            _text(item)
        if (state == STATES[2] or verdict == VERDICTS[key[0]][-1]) and not missing:
            raise ValueError("Chưa chấm được/chưa rõ phải ghi tài liệu còn thiếu hoặc lý do không có")
        _cause(row["nguyen_nhan"], verdict)
        _review(row["doi_chieu"], verdict, checked)
        judgments[key] = row
    if set(judgments) != set(conditions):
        raise ValueError("Thiếu kết quả: mọi khóa phải có dòng, kể cả CHƯA CHẤM ĐƯỢC")

    groups = {state: [] for state in STATES}
    for key, cond in conditions.items():
        result = judgments[key]
        effective = _effective(key[0], result)
        groups[effective["trang_thai_cham"]].append(dict(
            cond, **{k: v for k, v in result.items() if k not in ("muc", "ma", "ky")},
            khoa_so=[ds["ma_ck"], _sha(raw), key[1], key[2]],
            lan_hau_kiem_id=[ds["ma_ck"], _sha(raw), results["lan_hau_kiem"]["ma_bao_cao"],
                             results["lan_hau_kiem"]["ky_bao_cao"]],
            trang_thai_theo_doi_chieu=effective))
    return {
        "ma_ck": ds["ma_ck"], "ban": ds["ban"],
        "lan_hau_kiem": results["lan_hau_kiem"],
        "phat_hien_muon": (detected - _day(results["lan_hau_kiem"]["ngay_cong_bo"])).days > 14,
        "gui_qua_7_ngay": None if sent is None else (sent - detected).days > 7,
        "sha256_ho_so": _sha(raw), "sha256_danh_sach": _sha(ds_raw),
        "sha256_ket_qua": _sha(results_raw),
        "muc9_khai_bao": ds["muc9"], "ly_do_muc9": ds["ly_do_muc9"],
        "so_dong": len(conditions),
        "danh_sach": groups,
        "gioi_han": (
            "Khớp chữ và đủ khóa so với danh sách đầu vào; không xác nhận trích đủ mọi điều kiện, "
            "ý nghĩa, kỳ, nguồn mới, danh tính ghế hay phán quyết. Trạng thái do người chấm cung cấp. "
            "Chỉ áp quy tắc bất đồng QĐ-B4 cho dòng này; không đọc lịch sử để chọn trạng thái hiện hành. "
            "Không thay hậu kiểm B8, đối chiếu khác hãng, sổ kết quả hoặc cổng bằng chứng."
        )
    }


def _write_utf8(stream, message):
    raw = (message + "\n").encode("utf-8")
    if hasattr(stream, "buffer"):
        stream.buffer.write(raw)
        stream.buffer.flush()
    else:
        stream.write(raw.decode("utf-8"))
        stream.flush()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="lenh", required=True)
    for name in ("trich", "lap"):
        command = sub.add_parser(name)
        command.add_argument("--ho-so", required=True)
        command.add_argument("--sha256", required=True)
        if name == "lap":
            command.add_argument("--danh-sach", required=True)
            command.add_argument("--sha256-danh-sach", required=True)
            command.add_argument("--ket-qua", required=True)
    args = parser.parse_args(argv)
    try:
        if args.lenh == "trich":
            result = trich(args.ho_so, args.sha256)
        else:
            result = lap(args.ho_so, args.sha256, args.danh_sach,
                         args.sha256_danh_sach, args.ket_qua)
    except (OSError, UnicodeError, ValueError, TypeError, RecursionError) as exc:
        message = ("DỪNG: không đọc được tệp UTF-8/JSON hợp lệ"
                   if isinstance(exc, (OSError, UnicodeError, json.JSONDecodeError))
                   else "DỪNG: " + str(exc))
        _write_utf8(sys.stderr, message)
        return 1
    try:
        _write_utf8(sys.stdout, json.dumps(result, ensure_ascii=False, indent=2))
    except (OSError, UnicodeError, ValueError):
        _write_utf8(sys.stderr, "DỪNG: không ghi được đầu ra UTF-8; bỏ đầu ra dở")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
