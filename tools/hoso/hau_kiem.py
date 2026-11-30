"""V23/NL-08: hỗ trợ hậu kiểm chỉ đọc (ADR-0021 QĐ-K5, ADR-0024 QĐ-N4).

Không tự chấm điều kiện, không ghi sổ/đổi hồ sơ, không gọi mạng.
SHA hồ sơ và SHA danh sách phải lấy từ bản niêm phong độc lập ở Project.
Đầu ra chứa dữ liệu riêng: chỉ sử dụng ở Project/máy Owner, không commit.
"""
import argparse
import hashlib
import json
import pathlib
import re
import sys

STATES = ("ĐÃ CHẠM", "CHƯA CHẠM", "CHƯA CHẤM ĐƯỢC")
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
    return value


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
    lines = raw.decode("utf-8").splitlines(keepends=True)
    found, current = {}, None
    # Chỉ đọc tiêu đề Markdown cấp 2 của khuôn hồ sơ. Tệp có khối
    # mã/HTML hoặc khuôn khác cần người đọc xử lý, không đoán ranh giới.
    for i, line in enumerate(lines, 1):
        plain = line.rstrip("\r\n")
        if re.match(r"^[ \t]*(?:\x60{3,}|~{3,})", plain):
            raise ValueError("Khuôn có khối mã; cần đối chiếu thủ công")
        match = HEADING.fullmatch(plain)
        if match is None:
            continue
        if current is not None:
            found[current]["cuoi"] = i - 1
            current = None
        target = TARGET.match(match.group(1))
        if target is not None:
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
    return (muc, _text(row["ma"]), _text(row["ky"]))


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
    _fields(ds, "sha256_ho_so muc9 ly_do_muc9 dieu_kien")
    if ds["sha256_ho_so"] != _sha(raw):
        raise ValueError("Danh sách không thuộc bản hồ sơ này")
    if ds["muc9"] not in ("CO_DANH_SACH", "KHONG_AP_DUNG"):
        raise ValueError("Trạng thái Mục 9 không hợp lệ")
    if ds["muc9"] == "KHONG_AP_DUNG":
        _text(ds["ly_do_muc9"])
    elif ds["ly_do_muc9"] != "":
        raise ValueError("Mục 9 có danh sách thì lý do không áp dụng phải rỗng")
    conditions = {}
    for row in _list(ds["dieu_kien"]):
        _fields(row, "muc ma ky dong_dau dong_cuoi nguyen_van")
        key = _key(row)
        if key in conditions:
            raise ValueError("Khóa điều kiện/kỳ trùng")
        first, last = _positive(row["dong_dau"]), _positive(row["dong_cuoi"])
        s = sections[key[0]]
        if not s["dau"] < first <= last <= s["cuoi"]:
            raise ValueError("Dòng trích nằm ngoài thân mục đã niêm phong")
        context = "".join(lines[first - 1:last])
        quote = _text(row["nguyen_van"])
        if context.count(quote) != 1:
            raise ValueError("Điều kiện không khớp nguyên văn duy nhất tại dòng đã chỉ")
        conditions[key] = dict(row, ngu_canh_dong=context)
    if not any(key[0] == 11 for key in conditions):
        raise ValueError("Thiếu điều kiện Mục 11")
    if any(key[0] == 9 for key in conditions) != (ds["muc9"] == "CO_DANH_SACH"):
        raise ValueError("Danh sách Mục 9 mâu thuẫn trạng thái khai báo")

    results_raw = _read(ket_qua)
    results = _json(results_raw)
    _fields(results, "sha256_ho_so sha256_danh_sach ket_qua")
    if results["sha256_ho_so"] != _sha(raw) or results["sha256_danh_sach"] != _sha(ds_raw):
        raise ValueError("Kết quả không thuộc cặp hồ sơ/danh sách này")
    judgments = {}
    for row in _list(results["ket_qua"]):
        _fields(row, "muc ma ky trang_thai can_cu ly_do")
        key = _key(row)
        if key in judgments or key not in conditions:
            raise ValueError("Khóa kết quả trùng hoặc không có trong danh sách")
        state = row["trang_thai"]
        if state not in STATES:
            raise ValueError("Trạng thái chạm không hợp lệ")
        _text(row["ly_do"])
        refs = _list(row["can_cu"])
        if state != STATES[2] and not refs:
            raise ValueError("Đã/chưa chạm phải có căn cứ tệp và trang")
        for ref in refs:
            _fields(ref, "ma_tep trang")
            _text(ref["ma_tep"])
            _positive(ref["trang"])
        judgments[key] = row
    if set(judgments) != set(conditions):
        raise ValueError("Thiếu kết quả: mọi khóa phải có dòng, kể cả CHƯA CHẤM ĐƯỢC")

    groups = {state: [] for state in STATES}
    for key, cond in conditions.items():
        result = judgments[key]
        groups[result["trang_thai"]].append(dict(cond, **{
            "trang_thai": result["trang_thai"], "can_cu": result["can_cu"],
            "ly_do": result["ly_do"]}))
    return {
        "sha256_ho_so": _sha(raw), "sha256_danh_sach": _sha(ds_raw),
        "sha256_ket_qua": _sha(results_raw),
        "muc9_khai_bao": ds["muc9"], "ly_do_muc9": ds["ly_do_muc9"],
        "so_dong": len(conditions),
        "danh_sach": groups,
        "gioi_han": (
            "Khớp chữ và đủ khóa so với danh sách đầu vào; không xác nhận trích đủ mọi điều kiện, "
            "ý nghĩa, kỳ, nguồn mới hay phán quyết. Trạng thái do người chấm cung cấp. "
            "Không thay hậu kiểm B8, đối chiếu khác hãng, sổ kết quả hoặc cổng bằng chứng."
        )
    }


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
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except (OSError, UnicodeError, ValueError, TypeError, RecursionError) as exc:
        # Không in đường dẫn hoặc nội dung hồ sơ trong thông báo lỗi I/O/JSON.
        if isinstance(exc, (OSError, UnicodeError, json.JSONDecodeError)):
            print("DỪNG: không đọc được tệp UTF-8/JSON hợp lệ", file=sys.stderr)
        else:
            print("DỪNG: " + str(exc), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
