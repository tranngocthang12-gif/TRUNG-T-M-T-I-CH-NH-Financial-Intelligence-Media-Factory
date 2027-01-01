"""Nhấp đúp trên máy có Python 3.12 và Tk. Phiếu riêng phải nằm ngoài kho."""
import copy
import hashlib
import json
from decimal import Decimal
from fractions import Fraction
from itertools import count
from pathlib import Path

from decision_support.real_card import MA_A1, MA_THU, card

ROOT = Path(__file__).resolve().parent
FIELDS = ("phieu", "gia", "luc")
QUOTE = ("dong", "phien", "nguon", "doc", "hang", "kiem_den")
RULES = ("a", "b", "c", "phi", "tham_do")
ACTIONS = {"CHO": "Chờ", "GIU": "Giữ", "MUA": "Mua", "MUA_THEM": "Mua thêm",
           "BAN_BOT": "Bán bớt", "MUA_THAM_DO": "Mua thăm dò", "BAN": "Bán vì luận điểm đã bị bác"}
WHY = {
    "NEW_REPORT": "Đã có báo cáo mới. Hãy lập lại phiếu.",
    "EXPIRED": "Phiếu hết hạn. Cần kiểm lại chứng cứ.",
    "REFUTE_UNPROVED": "Chưa chứng minh đủ căn cứ bác và điều kiện bán.",
    "REFUTE_BLOCKED": "Chưa đủ căn cứ để bán sau khi bác luận điểm.",
    "REFUTED": "Luận điểm đã bị bác và đủ điều kiện bán.",
    "GATE": "Chờ giải quyết các mục chưa đạt.", "RULE": "Kiểm lại hệ số mua, bán và phí.",
    "OVERLAP": "Các vùng giá chồng nhau hoặc sai thứ tự.",
    "BOUNDARY": "Giá đúng ngưỡng, chưa mua hoặc bán.",
    "BUY": "Giá thấp hơn cả hai giới hạn mua.", "SELL": "Giá đã vượt ngưỡng bán bớt.",
    "PROBE": "Chỉ người chưa có mới ở vùng thăm dò.", "MIDDLE": "Giá nằm trong vùng giữ.",
}
CHECKS = {
    "SOURCE": "Thiếu tài liệu gốc.", "PAGE": "Thiếu trang đối chiếu.",
    "REVIEW": "Cần một hãng khác kiểm lại số.", "PERIOD": "Có số sai kỳ báo cáo.",
    "UNIT": "Đơn vị chưa khớp.", "SCOPE": "Chưa cùng phạm vi hợp nhất.",
    "NET_DEBT": "Nợ ròng chưa khớp bảng cân đối.", "NO_BEAR": "Chưa có kịch bản xấu.",
    "MODEL": "Chưa đủ dữ liệu để định giá.", "NO_SLOPE": "Không giải được lãi gộp từ giá.",
    "SPREAD": "Chênh lệch lãi suất và tăng trưởng quá nhỏ.", "EV": "Giá trị doanh nghiệp không dương.",
    "TERMINAL": "Phần giá trị cuối vượt 99%.", "UNTESTED": "Chưa kiểm được độ ổn định.",
    "RIGHTS_UNCHECKED": "Chưa kiểm đủ quyền đến phiên giá.",
    "RIGHTS_OPEN": "Giá và giá trị mỗi cổ phần chưa cùng nền quyền.",
    "PRICE": "Kiểm nguồn giá, giờ đọc và xác nhận đã mở cùng nguồn.", "CALENDAR": "Thiếu lịch nghỉ để đếm phiên.",
    "NON_SESSION": "Ngày nhập không phải phiên giao dịch.", "STALE": "Giá đã quá năm phiên.", "OK": "Đạt.",
}


def private_path(name):
    path = Path(name).resolve(strict=True)
    if path.is_relative_to(ROOT) or not path.is_file() or path.suffix.lower() != ".json":
        raise ValueError("Hãy chọn phiếu JSON riêng ngoài thư mục dự án.")
    return path


def unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("Tệp JSON có khóa trùng.")
    return obj


def read_input(name):
    path = private_path(name)
    data = json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=unique)
    if type(data) is not dict or set(data) not in (set(FIELDS), {*FIELDS, "ket_qua", "hien_thi"}):
        raise ValueError("Sai cấu trúc phiếu.")
    return path, {k: data[k] for k in FIELDS}


def verify_original(path):
    """Dấu xác định tài liệu gốc. Vẫn cần kiểm riêng việc chép đúng từng số sang JSON."""
    source = Path(path).resolve(strict=True)
    if source.is_relative_to(ROOT) or not source.is_file():
        raise ValueError("Hãy chọn bản A1 gốc ở ngoài kho.")
    with source.open("rb") as f:
        digest = hashlib.file_digest(f, "sha256").hexdigest()
    if "A1_" + digest != MA_A1:
        raise ValueError("Tệp gốc không khớp dấu A1 đã nhận.")


def save_copy(original, output):
    original = private_path(original)
    payload = (json.dumps(output, indent=2, ensure_ascii=False, allow_nan=False) + "\n").encode("utf-8")
    for i in count(1):
        path = original.with_name(f"{original.stem}.A2.{i}.json")
        try:
            stream = path.open("xb")
        except FileExistsError:
            continue
        with stream:
            stream.write(payload)
        return path


def form_values(data):
    p = data["phieu"]
    return {**{k: data["gia"].get(k) or "" for k in QUOTE}, **p["quy_tac"],
            "luc": data["luc"], "bao_cao_moi": p["bao_cao_moi"] or ""}


def revise(data, edits, *, quote_checked=False, rights_checked=False):
    """Không chuyển xác nhận cũ sang dữ liệu đã đổi. Đổi phiên cần kiểm cả quyền."""
    new = copy.deepcopy(data)
    p, price = new["phieu"], new["gia"]
    new["luc"] = edits["luc"]
    known_report = p["bao_cao_moi"]
    report = edits["bao_cao_moi"] or None
    if new["luc"] < data["luc"]:
        raise ValueError("Không lùi trước mốc chứng cứ. Hãy mở bản gốc để phát lại.")
    if known_report and (not report or report > known_report):
        raise ValueError("Không được xóa hoặc lùi giờ công bố báo cáo đã biết.")
    p["bao_cao_moi"] = report
    p["quy_tac"] = {k: edits[k] for k in RULES}
    old = form_values(data)
    for key in QUOTE:
        if edits[key] != old[key]:
            price[key] = edits[key] or None
    if any(edits[k] != old[k] for k in QUOTE[:5]):
        if not quote_checked:
            price["hang"] = None
        price.pop("nguon_kiem", None)
    if quote_checked and p["ma"] == MA_A1 and price.get("hang"):
        price["nguon_kiem"] = price.get("nguon")
    if any(edits[k] != old[k] for k in ("phien", "kiem_den")) and not rights_checked:
        price["kiem_den"] = None
    if p["bac"] is not None and new != data:
        p["bac"]["du"] = False
    return new


def amount(value):
    """Hiển thị số đồng gần nhất. Các phép so và trị số lưu vẫn là phân số."""
    num, _, den = value.partition("/")
    n = round(Fraction(int(Decimal(num)), int(Decimal(den or "1"))))
    readable = format(Decimal(n), ",f").replace(",", ".")
    return readable if not den else f"≈ {readable}  ({value})"


def render(data, result):
    p, price = data["phieu"], data["gia"]
    n, rule, o7 = p["ghi_chu"], p["quy_tac"], result["o7"]
    mode = "MÔ PHỎNG · Số liệu giả" if p["ma"] == MA_THU else "PHIẾU RIÊNG · Phát lại A1"
    lines = [mode, p["ten"], f'Kỳ {p["ky"]}  ·  Giá {price["dong"]} đồng/cp  ·  Phiên {price["phien"]}',
             f'Xét lúc {data["luc"]}  ·  Hạn {p["han"]}', ""]
    if result["chua_co"] is not None:
        lines.append(f'Chưa có  →  {ACTIONS[result["chua_co"]]}      Đang có  →  {ACTIONS[result["dang_co"]]}')
    else:
        lines.append("Chỉ cảnh báo · Không có kết luận hành động")
    lines.extend([WHY[result["ly_do"]], "", "Kiểm tra trước khi dùng"])
    for i, gate in enumerate(result["cong"], 1):
        title = ("Nguồn và đối chiếu", "Mô hình", "Ổn định", "Quyền", "Phiên giá")[i - 1]
        lines.append(f'{i}. {title}  ·  {CHECKS[gate["ma"]]}')
        if i in result["mien"]:
            lines.append(f'    Miễn riêng khi bác luận điểm  ·  {p["bac"]["doc_lap"][str(i)]}')
    if result["phien"] is not None:
        lines.append(f'Đã đóng thêm {result["phien"]} phiên kể từ phiên giá.')
    lines.extend(["", "1   Số liệu và nguồn", f'Bảng cân đối ngày {p["ngay_bc"]}', n["chua_biet"]])
    for key, row in p["so"].items():
        lines.append(f'{key}  {row["v"]} {row.get("dv") or "?"}  ·  {row.get("ky") or "?"}  ·  '
                     f'{row.get("pv") or "?"}  ·  {row.get("nguon") or "?"}, tr. {row.get("trang") or "?"}'
                     f'  ·  {row.get("hang") or "chưa đối chiếu"}')
    lines += [f'Giá từ {price.get("nguon") or "?"}  ·  đọc {price.get("doc") or "?"}  ·  {price.get("hang") or "chưa đối chiếu"}',
              f'Kiểm quyền tới {price.get("kiem_den") or "chưa xác nhận"}']
    if p["ma"] == MA_A1:
        lines.append("Nguồn hãng đối chiếu đã mở  ·  " + (price.get("nguon_kiem") or "chưa xác nhận"))
    for e in p["quyen"]:
        lines.append(f'{e["ngay"]}  {e["loai"]}  ·  ' + ("cùng nền" if e["cung_nen"] else "chưa cùng nền"))
    lines += ["", "2   Truyền dẫn vĩ mô", *(n["truyen_dan"] or ["Chưa có biến được chọn."]),
              "", "3   Kinh doanh", n["kinh_doanh"], "", "4   Hai cách giải thích", n["phan_xu"],
              "", "5   Kinh nghiệm", *(n["kinh_nghiem"] or ["Chưa có bài học làm đổi giả định."]),
              "", "6   Giả thuyết và phép thử", n["dot_pha"], "", "7   Giá trị trong 5 năm · số chính xác"]
    if not o7:
        lines.append("Chưa định giá được.")
    else:
        lines.append(f'Chi phí {o7["chi_phi"]} đồng/tấn  ·  Doanh thu {o7["dt_tan"]} đồng/tấn')
        if "nen_vld" in p:
            w = p["nen_vld"]
            lines.append(f'Giả định vốn lưu động  ·  đầu kỳ {w["q"]} tấn  ·  {w["dt_tan"]} đồng/tấn')
        lines.append("Dấu ≈ chỉ số hiển thị gần nhất. Số trong ngoặc được dùng để so.")
        for key, title in (("xau", "Xấu"), ("co_so", "Cơ sở"), ("tot", "Tốt")):
            v, s = o7[key], p["kich_ban"][key]
            margin = "từng năm  " + " · ".join(v["lg"]) if isinstance(v["lg"], list) else v["lg"]
            lines += [f'{title}  ·  {amount(v["gtri"])} đồng/cp  ·  Lãi gộp {margin} đồng/tấn',
                      f'Chiết khấu {s["r"]}  ·  Tăng trưởng dài hạn {s["g"]}  ·  Thuế {s["thue"]}  ·  Vốn lưu động {s["vl"]}',
                      "Tấn từng năm  " + " · ".join(s["q"]), "Khấu hao (đồng)  " + " · ".join(s["kh"]),
                      "Đầu tư (đồng)  " + " · ".join(s["dt"]), "Dòng tiền (đồng)  " + " · ".join(v["fcff"])]
        lines.append("Chưa suy được từ giá này." if o7["ham_y"] is None else
                     f'Lãi gộp mà giá đòi hỏi  ·  {amount(o7["ham_y"])} đồng/tấn')
    lines += ["", "8   Điều kiện và giới hạn", WHY[result["ly_do"]],
              f'a = {rule["a"]}  ·  b = {rule["b"]}  ·  c = {rule["c"]}  ·  Phí = {rule["phi"]}']
    if result["ly_do"] in {"BUY", "BOUNDARY", "PROBE", "SELL", "MIDDLE"}:
        lim = result["nguong"]
        lines.append(f'Mua dưới {lim["mua"]} đồng/cp. Bán bớt trên {lim["ban"]} đồng/cp.')
        if lim["tham_do"] is not None:
            lines.append(f'Chỉ thăm dò khi chưa có và giá nằm giữa {lim["mua"]} và {lim["tham_do"]}.')
        lines.append("Đúng ngưỡng thì chưa mua, chưa bán.")
    if p["bac"]:
        b = p["bac"]
        lines += [b["su_kien"], b["yeu_cau"], f'{b.get("nguon") or "?"}  ·  tr. {b.get("trang") or "?"}  ·  '
                  f'{b.get("hang") or "?"}  ·  {b.get("luc") or "?"}']
    if p["bao_cao_moi"]:
        lines.append("Báo cáo thay thế công bố lúc " + p["bao_cao_moi"])
    lines += ["Bất lợi  ·  " + n["bat_loi"], "Dấu hiệu bác  ·  " + n["bac_bo"], n["muc"], "",
              "Nghiên cứu riêng trên giấy. Chưa kiểm chứng hiệu quả đầu tư. Chủ sở hữu tự quyết định."]
    return "\n".join(lines)


def calculate(data):
    result = card(**data)
    return {**data, "ket_qua": result, "hien_thi": render(data, result)}

LABELS = {"dong": "Giá đóng cửa (đồng/cp)", "phien": "Phiên giá", "nguon": "Nguồn giá",
          "doc": "Giờ đọc giá", "hang": "Hãng đối chiếu", "kiem_den": "Kiểm quyền đến",
          "luc": "Mốc xét", "bao_cao_moi": "Báo cáo mới lúc", "a": "a  ·  Tỷ lệ trên giá trị xấu",
          "b": "b  ·  Biên mua", "c": "c  ·  Biên bán", "phi": "Phí khứ hồi"}


class Window:
    def __init__(self, root):
        import tkinter as tk
        from tkinter import filedialog, messagebox, ttk
        from tkinter.scrolledtext import ScrolledText

        self.dialog, self.msg = filedialog, messagebox
        self.data = self.path = None
        self.busy = False
        root.title("Trung tâm Tài chính    /    Phiếu nghiên cứu")
        root.geometry(f"{min(1180, root.winfo_screenwidth()-32)}x{min(825, root.winfo_screenheight()-90)}")
        root.minsize(820, 540)
        root.configure(bg="#eef2f3")
        header = tk.Frame(root, bg="#123544", padx=20, pady=12)
        header.pack(fill="x")
        tk.Label(header, text="Phiếu nghiên cứu", font=("Segoe UI", 16, "bold"),
                 bg="#123544", fg="white").pack(side="left")
        ttk.Button(header, text="Mở phiếu JSON…", command=self.open_file).pack(side="right")
        self.status = tk.StringVar(value="Chọn phiếu riêng ở ngoài thư mục dự án.")
        tk.Label(root, textvariable=self.status, bg="#d9ece6", fg="#164b40", padx=18,
                 pady=9, anchor="w").pack(side="bottom", fill="x")
        shell = tk.Frame(root, bg="#eef2f3", padx=14, pady=14)
        shell.pack(fill="both", expand=True)
        left = ttk.Frame(shell, padding=12)
        left.pack(side="left", fill="y", padx=(0, 12))
        self.preview = ScrolledText(shell, wrap="word", font=("Segoe UI", 11), bg="white",
                                    fg="#173748", padx=20, pady=14, spacing3=4, relief="flat", width=40)
        self.preview.pack(side="left", fill="both", expand=True)
        self.preview.tag_configure("title", font=("Segoe UI", 13, "bold"), foreground="#096953", spacing1=7)
        self.show("Mở một phiếu để bắt đầu.\n\n"
                  "1   Chọn tệp JSON đã được đối chiếu.\n"
                  "2   Thử lại mức giá hoặc quy tắc.\n"
                  "3   Tính và lưu bản mới ngay cạnh tệp đầu vào.\n\n"
                  "Dữ liệu chỉ được xử lý trên máy này. Với phiếu riêng, hãy chuẩn bị thêm tệp A1 gốc để so dấu.")
        self.submit = ttk.Button(left, text="Tính và lưu phiếu mới", command=self.save, state="disabled")
        self.submit.pack(side="bottom", fill="x", ipady=6, pady=(10, 0))
        notebook = ttk.Notebook(left)
        notebook.pack(fill="both", expand=True)
        self.values = {k: tk.StringVar() for k in LABELS}
        self.values["tham_do"] = tk.BooleanVar()
        self.quote, self.rights = tk.BooleanVar(), tk.BooleanVar()
        self.entries = {}
        for title, keys in (("Giá và thời điểm", (*QUOTE, "luc", "bao_cao_moi")), ("Quy tắc", RULES[:-1])):
            panel = ttk.Frame(notebook, padding=9)
            notebook.add(panel, text=title)
            for i, key in enumerate(keys):
                ttk.Label(panel, text=LABELS[key]).grid(row=i, column=0, sticky="w", pady=4)
                self.entries[key] = ttk.Entry(panel, width=27, textvariable=self.values[key])
                self.entries[key].grid(row=i, column=1, sticky="ew", padx=(6, 0))
            if "phien" in keys:
                hint = ("Ngày  YYYY-MM-DD\nGiờ  YYYY-MM-DDTHH:MM:SS+07:00\n"
                        "Phiếu riêng nhận OpenAI, Google hoặc xAI.\n"
                        "Phiếu giả dùng SYNTH_KIEM.\nĐổi phiên cần kiểm lại quyền và sự kiện.")
                ttk.Checkbutton(panel, text="Hãng đối chiếu đã mở đúng nguồn và kiểm giá", variable=self.quote,
                                command=self.changed).grid(row=9, columnspan=2, sticky="w")
                ttk.Checkbutton(panel, text="Đã kiểm lại quyền đến phiên mới", variable=self.rights,
                                command=self.changed).grid(row=10, columnspan=2, sticky="w")
            else:
                ttk.Checkbutton(panel, text="Bật mua thăm dò khi chưa có", variable=self.values["tham_do"]
                                ).grid(row=5, columnspan=2, sticky="w")
                hint = ("Dùng dấu chấm thập phân hoặc phân số.\n0.02 = 2%   ·   9/10 = 90%\n\n"
                        "Mua dưới số nhỏ hơn trong hai mức\n"
                        "a × giá trị xấu và cơ sở / (1 + b + phí).\n"
                        "Bán bớt trên cơ sở / (1 + c + phí).\n"
                        "Đúng ngưỡng thì chưa mua, chưa bán.\n\n"
                        "Đổi dữ liệu của phiếu có căn cứ bác sẽ hủy\nxác nhận bán để chờ đối chiếu mới.")
            ttk.Label(panel, text=hint, foreground="#375869", justify="left").grid(
                row=11, columnspan=2, sticky="w", pady=(10, 0))
        for key, variable in self.values.items():
            variable.trace_add("write", lambda *_, k=key: self.changed(k))

    def show(self, text):
        box = self.preview
        box.configure(state="normal")
        box.delete("1.0", "end")
        for i, line in enumerate(text.splitlines()):
            heading = i == 1 or line.startswith(("Chưa có  →", "Chỉ cảnh báo", "Kiểm tra trước")) or line[1:4] == "   "
            box.insert("end", line + "\n", "title" if heading else "")
        box.configure(state="disabled")
        box.yview_moveto(0)

    def changed(self, key=None):
        if self.busy or self.data is None:
            return
        if key in QUOTE[:5]:
            self.quote.set(False)
        if key in ("phien", "kiem_den"):
            self.rights.set(False)
        if key in ("dong", "phien", "nguon", "doc"):
            self.values["hang"].set("")
        if key == "phien":
            self.values["kiem_den"].set("")
        self.status.set("Đầu vào đã đổi. Hãy tính lại để xem kết quả.")
        self.show("Đang chỉnh phiếu. Kết luận cũ đã ẩn cho tới lần tính tiếp theo.")

    def display(self, path, output):
        self.busy = True
        try:
            self.path = path
            self.data = {k: output[k] for k in FIELDS}
            for k, v in form_values(self.data).items():
                self.values[k].set(v)
            self.quote.set(False)
            self.rights.set(False)
            self.show(output["hien_thi"])
            self.submit.configure(state="normal")
        finally:
            self.busy = False

    def open_file(self):
        name = self.dialog.askopenfilename(title="Chọn phiếu riêng ngoài kho", filetypes=[("Phiếu JSON", "*.json")])
        if not name:
            return
        self.submit.configure(state="disabled")
        self.path = self.data = None
        self.show("Đang kiểm phiếu…")
        self.status.set("Chưa nạp phiếu mới.")
        try:
            path, data = read_input(name)
            if data["phieu"]["ma"] == MA_A1:
                original = self.dialog.askopenfilename(title="Chọn tài liệu A1 gốc đã được chấp thuận để kiểm dấu")
                if not original:
                    self.show("Chưa chọn bản A1 gốc.")
                    return
                verify_original(original)
                if not self.msg.askyesno("Kiểm tra bản chép", "Bản gốc khớp dấu. Anh đã đối chiếu sổ số liệu, "
                                         "quy tắc và mốc thời gian của tệp JSON với phiếu này chưa?"):
                    self.show("Cần đối chiếu bản chép với A1 trước khi dùng.")
                    return
            self.display(path, calculate(data))
            self.status.set("Đã tính lại từ dữ liệu đầu vào  ·  " + path.name)
        except (OSError, ValueError, TypeError, KeyError, RecursionError, OverflowError) as exc:
            self.show("Chưa mở được phiếu. Không có kết luận.")
            self.msg.showerror("Chưa mở được phiếu", str(exc) if type(exc) is ValueError and str(exc) != "SCHEMA"
                               else "Kiểm tra định dạng, dữ liệu và nơi lưu tệp JSON.")

    def save(self):
        if self.data is None:
            return
        edits = {k: v.get() for k, v in self.values.items()}
        try:
            new = revise(self.data, edits, quote_checked=self.quote.get(), rights_checked=self.rights.get())
            output = calculate(new)
            path = save_copy(self.path, output)
        except (OSError, ValueError, RecursionError, OverflowError) as exc:
            self.status.set("Chưa lưu được phiếu mới.")
            if str(exc) == "SCHEMA":
                for k, entry in self.entries.items():
                    if edits[k] != form_values(self.data)[k]:
                        entry.selection_range(0, "end")
                reason = "Sai định dạng, hãy kiểm lại trường được đánh dấu."
            else:
                reason = str(exc)
            self.msg.showerror("Chưa lưu được phiếu mới", reason)
            return
        self.display(self.path, output)
        self.status.set("Đã lưu bản mới  ·  " + str(path))


if __name__ == "__main__":
    import tkinter as tk

    app = tk.Tk()
    Window(app)
    app.mainloop()
