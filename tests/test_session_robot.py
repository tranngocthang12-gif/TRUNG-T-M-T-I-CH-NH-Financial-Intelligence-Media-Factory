"""F1a (QĐ-10, ADR-0016): robot chạy mỗi phiên HOSE; chế độ do DỮ LIỆU quyết định, không theo đồng hồ máy chạy.

- Workflow `daily_cycle.yml`: ba dòng lịch; bước chặn trước checkout (schedule → `effective_trials=auto`; dispatch chỉ `main`,
  `trials` chỉ 0 hoặc 1); bước chạy engine ánh xạ 0 → ops, 1 → research 1 lần thử, lịch → `--mode auto`; mọi `git commit`
  mang mã lượt chạy.
- `engine.run_cycle --mode auto|ops|research`: auto và ops đi lần lượt từng phiên sau ENGINE_STATE.as_of; ops không đăng ký,
  không chạy lần thử, không thăng hạng, không theo dõi suy giảm, không chuyên gia, không tải tin, không ghi bandit;
  research giữ nguyên đầu ra cũ, chỉ thêm hai khóa `mode` và `research_as_of` (và hậu tố chế độ ở dòng đầu báo cáo, mục 6).

Mọi lượt chạy engine diễn ra trong tiến trình con với TTC_HOME là thư mục tạm (kho giá tổng hợp), không đụng tệp của kho.
"""
import contextlib, datetime as _dt, gzip, hashlib, json, os, pathlib, shutil, subprocess, sys, tempfile, textwrap, time
import unittest
from unittest import mock

import pandas as pd
import yaml

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from engine import attribution, run_cycle  # noqa: E402  (chỉ dùng hằng số, select_mode và kiểm tra đầu vào; không ghi tệp)
from engine.config import CFG  # noqa: E402

WF = ROOT / ".github" / "workflows" / "daily_cycle.yml"
FRI, SAT, MON_BEFORE, MON_AFTER, TUE_AFTER = "2023-01-27", "2023-01-28", "2023-01-23", "2023-02-27", "2023-02-28"
# engine.synthetic.make_store: bdate_range từ 2020-01-01 (thứ Tư). 803 phiên → kết thúc thứ Sáu 2023-01-27;
# 799 phiên → thứ Hai 2023-01-23; 826 phiên → thứ Tư 2023-03-01 (dùng với --as-of cho chuỗi nhiều phiên: MON_AFTER cách
# FRI 21 phiên ≥ paper.rebalance_days = 20, nên sổ giấy tới kỳ ra quyết định trong lượt ops).
STORES = {"fri": 803, "mon": 799, "long": 826}
RESEARCH_FILES = ("research/trials.csv", "research/trial_registry.jsonl", "state/bandit.json")

# Tiến trình con: đếm lần gọi các bước nghiên cứu bằng mock, có thể đặt đồng hồ máy chạy sang ngày khác,
# cố định registered_at của sổ đăng ký (để so từng byte giữa hai lượt chạy).
DRIVER = textwrap.dedent('''
    import contextlib, datetime as _dt, json, sys, time
    from unittest import mock
    import pandas as pd
    from engine import run_cycle, research, knowledge, meta, llm_review, experts, facts, data, fwd
    from engine.config import ROOT as data_root
    from decision_support import policy as decision_policy
    spec = json.loads(sys.argv[1])
    calls = {}
    def counted(mod, name, stub=None, passthrough=True):
        orig = getattr(mod, name)
        def f(*a, **k):
            calls[name] = calls.get(name, 0) + 1
            return orig(*a, **k) if passthrough else stub
        return mock.patch.object(mod, name, f)
    class FixedDT(_dt.datetime):
        @classmethod
        def now(cls, tz=None):
            return cls(2026, 1, 2, 3, 4, 5, tzinfo=tz)
    with contextlib.ExitStack() as st:
        if (data_root / "governance/DECISION_POLICY.yaml").is_file():
            # Explicit policy and patched code root only in this synthetic test driver.
            st.enter_context(mock.patch.object(decision_policy, "ROOT", data_root))
        st.enter_context(mock.patch.object(research, "datetime", FixedDT))
        for mod, name in [(research, "register_trial"), (knowledge, "promote"), (knowledge, "decay"),
                          (knowledge, "write_candidate"), (knowledge, "live_predict"), (meta, "save")]:
            st.enter_context(counted(mod, name))
        st.enter_context(counted(llm_review, "review", None, False))
        st.enter_context(counted(experts, "run", {"ran": False, "reasons": ["stub test"]}, False))
        st.enter_context(counted(facts, "ingest_news", {"new_items": 0, "errors": []}, False))
        if "ingest" in spec:                       # --source live không gọi mạng: kho đã dựng sẵn, chỉ trả nhật ký tải
            st.enter_context(mock.patch.object(data, "ingest", lambda *a, **k: spec["ingest"]))
        fwd_run = fwd.run
        st.enter_context(mock.patch.object(fwd, "run", lambda d, *a, **k: (
            calls.setdefault("fwd_days", []).append(str(d)), fwd_run(d, *a, **k))[1]))
        if spec.get("clock"):
            t = pd.Timestamp(spec["clock"])
            st.enter_context(mock.patch.object(pd.Timestamp, "today", classmethod(lambda cls, *a, **k: t)))
            st.enter_context(mock.patch.object(pd.Timestamp, "now", classmethod(lambda cls, *a, **k: t)))
            t0, real = time.time(), time.time
            st.enter_context(mock.patch.object(time, "time", lambda: t.timestamp() + (real() - t0)))
        if spec.get("cut"):                        # lượt bị ngắt ngay sau khi ENGINE_STATE có as_of mới
            whole = run_cycle.report.write
            st.enter_context(mock.patch.object(run_cycle.report, "write", lambda *a, **k: (whole(*a, **k), sys.exit("cut"))))
        if spec.get("no_mark"):
            st.enter_context(mock.patch.object(run_cycle, "_mark_mode", lambda *a, **k: None))
        try:
            if "cycle" in spec:
                r = run_cycle.cycle(**spec["cycle"])
                print("RESULT=" + json.dumps({"mode": r["mode"], "trials": len(r["trials"]), "as_of": r["as_of"]}))
            else:
                sys.argv = ["engine.run_cycle", *spec["argv"]]
                run_cycle.main()
        finally:                                   # kể cả khi main() dừng bằng SystemExit
            print("CALLS=" + json.dumps(calls, sort_keys=True), flush=True)
''')


# Thêm giá vào kho tạm bằng chính data.save_store (nối thêm, không ghi đè).
ADD_PRICES = textwrap.dedent('''
    import json, sys
    import pandas as pd
    from engine import data
    days, tickers = json.loads(sys.argv[1])
    px = data.load_store().groupby("ticker").close.last()
    rows = [dict(date=d, ticker=t, open=p, high=p, low=p, close=p, volume=1_000_000, observed_at=d, source="synthetic")
            for d in days for t in tickers for p in [float(px.get(t, 20_000.0))]]
    data.save_store(pd.DataFrame(rows))
''')


def _add_prices(home, days, tickers=tuple(f"S{i:02d}" for i in range(30))):
    """Nối giá phẳng (giá cuối của mã) cho `tickers`, mặc định cả rổ của kho tổng hợp; dòng đã có thì giữ nguyên."""
    r = subprocess.run([sys.executable, "-c", ADD_PRICES, json.dumps([list(days), list(tickers)])], cwd=str(ROOT),
                       env=_env(home), capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr


def _env(home):
    drop = ("TTC_HOME", "TTC_REGISTRY_PUSH", "TTC_PROVENANCE_ONLINE", "GITHUB_TOKEN", "ANTHROPIC_API_KEY",
            "GITHUB_REPOSITORY", "GIT_DIR", "GIT_WORK_TREE")
    e = {k: v for k, v in os.environ.items() if k not in drop}
    e.update({"TTC_HOME": str(home), "PYTHONHASHSEED": "0"})   # thứ tự tập hợp cố định → số thực khớp từng byte
    return e


def _drive(home, spec):
    r = subprocess.run([sys.executable, "-c", DRIVER, json.dumps(spec)], cwd=str(ROOT), env=_env(home),
                       capture_output=True, text=True)
    out = r.stdout + r.stderr
    calls = {}
    for line in r.stdout.splitlines():
        if line.startswith("CALLS="):
            calls = json.loads(line[len("CALLS="):])
    return r.returncode, out, calls


def _cli(home, *args):
    r = subprocess.run([sys.executable, "-m", "engine.run_cycle", *args], cwd=str(ROOT), env=_env(home),
                       capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr


def _sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest() if p.is_file() else None


def _research_snapshot(home):
    snap = {rel: _sha(home / rel) for rel in RESEARCH_FILES}
    cand = home / "knowledge" / "candidates"
    snap["knowledge/candidates/"] = sorted((p.name, _sha(p)) for p in cand.glob("*")) if cand.is_dir() else None
    return snap


def _state(home):
    return json.loads((home / "state" / "ENGINE_STATE.json").read_text(encoding="utf-8"))


def _set_trials_per_cycle(home, n):
    """Fixture: đặt research.trials_per_cycle trong config.yaml của kho tạm. ADR-0019 QĐ-P11 đặt số này về 0 ở kho thật;
    các test về cơ chế ops/research (ops không đụng tệp nghiên cứu, auto không xử lý lại) cần một lượt thứ Sáu có lần thử
    để có tệp nghiên cứu mà so."""
    p = home / "config.yaml"
    lines = p.read_text(encoding="utf-8").split("\n")
    hit = [i for i, ln in enumerate(lines) if ln.startswith("  trials_per_cycle:")]
    assert len(hit) == 1, hit
    lines[hit[0]] = f"  trials_per_cycle: {n}"
    p.write_text("\n".join(lines), encoding="utf-8")
    policy_obj = yaml.safe_load((ROOT / "governance/DECISION_POLICY.yaml").read_text(encoding="utf-8"))
    policy_obj["capabilities"]["legacy_research"] = n > 0
    (home / "governance").mkdir(exist_ok=True)
    (home / "governance/DECISION_POLICY.yaml").write_text(yaml.safe_dump(policy_obj), encoding="utf-8")


def _csv_dates(home, rel):
    p = home / rel
    return pd.read_csv(p)["date"].astype(str).tolist() if p.is_file() else []


def _drop_key(x, key):
    if isinstance(x, dict):
        return {k: _drop_key(v, key) for k, v in x.items() if k != key}
    if isinstance(x, list):
        return [_drop_key(v, key) for v in x]
    return x


def _normalized_files(home):
    """{đường dẫn: nội dung} của mọi tệp đầu ra. Bỏ hai thứ theo đồng hồ, không phải đầu ra của vòng học: dấu thời gian
    trong đầu gzip (so nội dung đã giải nén) và mọi khóa `generated_at` của reports/scorecard.json (giờ sinh tệp)."""
    out = {}
    for p in sorted(home.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(home).as_posix()
        b = p.read_bytes()
        if rel.endswith(".gz"):
            b = gzip.decompress(b)
        if rel == "reports/scorecard.json":
            b = json.dumps(_drop_key(json.loads(b), "generated_at"), sort_keys=True, ensure_ascii=False).encode()
        out[rel] = b
    return out


@contextlib.contextmanager
def machine_clock(ts):
    """Đặt đồng hồ máy chạy (pandas, datetime, date, time) sang `ts` trong tiến trình này."""
    t = pd.Timestamp(ts)
    real_time, t0 = time.time, time.time()

    class FakeDateTime(_dt.datetime):
        @classmethod
        def now(cls, tz=None):
            return cls(t.year, t.month, t.day, t.hour, t.minute, tzinfo=tz)

        @classmethod
        def today(cls):
            return cls(t.year, t.month, t.day, t.hour, t.minute)

    class FakeDate(_dt.date):
        @classmethod
        def today(cls):
            return cls(t.year, t.month, t.day)

    with mock.patch.object(pd.Timestamp, "today", classmethod(lambda cls, *a, **k: t)), \
            mock.patch.object(pd.Timestamp, "now", classmethod(lambda cls, *a, **k: t)), \
            mock.patch.object(_dt, "datetime", FakeDateTime), mock.patch.object(_dt, "date", FakeDate), \
            mock.patch.object(time, "time", lambda: t.timestamp() + (real_time() - t0)):
        yield


class SelectModeTests(unittest.TestCase):
    """Chọn chế độ chỉ từ dữ liệu: phiên mới nhất có giá (`newest`) và ENGINE_STATE.as_of (`last`)."""

    def test_trials_per_cycle_is_zero_adr_0019(self):
        """ADR-0019 QĐ-P11: lượt thử hằng tuần ngừng (trước đây 6)."""
        self.assertEqual(int(CFG["research"]["trials_per_cycle"]), 0)

    def test_auto_monday_unprocessed_is_ops_even_when_machine_clock_says_friday(self):
        with machine_clock(f"{FRI} 16:30"):
            self.assertEqual(run_cycle.select_mode("auto", MON_BEFORE, "2023-01-20"), ("ops", 0))

    def test_auto_friday_unprocessed_is_research_zero_trials_even_on_saturday_clock(self):
        for clock in (f"{SAT} 00:47", f"{SAT} 10:00", f"{MON_AFTER} 09:00", f"{FRI} 16:30"):
            with self.subTest(clock=clock), machine_clock(clock):
                self.assertEqual(run_cycle.select_mode("auto", FRI, "2023-01-26"), ("research", 0))
                self.assertEqual(run_cycle.select_mode("auto", FRI, None), ("research", 0))

    def test_auto_already_processed_does_nothing(self):
        with machine_clock(f"{SAT} 10:00"):
            self.assertIsNone(run_cycle.select_mode("auto", FRI, FRI))
            self.assertIsNone(run_cycle.select_mode("auto", MON_BEFORE, MON_BEFORE))
        with self.assertRaises(ValueError):                 # bản chấm vòng 1: auto không nhận --force
            run_cycle.select_mode("auto", FRI, FRI, force=True)

    def test_auto_never_goes_back_and_never_forces(self):
        """Bản chấm L-09 PR #88 vòng 1: phiên xử lý của auto chỉ tiến lên theo thời gian."""
        with self.assertRaises(ValueError):                 # giá lùi / --as-of về một thứ Sáu cũ
            run_cycle.select_mode("auto", "2023-01-20", FRI)
        with self.assertRaises(ValueError):
            run_cycle.select_mode("auto", MON_BEFORE, FRI)
        for last in (FRI, "2023-01-26", None):
            with self.subTest(last=last), self.assertRaises(ValueError):
                run_cycle.select_mode("auto", FRI, last, force=True)
        self.assertIsNone(run_cycle.select_mode("auto", FRI, "2023-01-27"))      # cùng phiên, khác cách viết vẫn bằng
        self.assertEqual(run_cycle.select_mode("auto", MON_AFTER, FRI), ("ops", 0))
        # chạy tay giữ chính sách hiện hành (Owner tự chịu: --force chỉ có ở chạy tay, workflow không truyền)
        self.assertEqual(run_cycle.select_mode("research", FRI, FRI, 1, force=True), ("research", 1))

    def test_manual_modes(self):
        self.assertEqual(run_cycle.select_mode("research", FRI, "2023-01-26", 1), ("research", 1))
        self.assertEqual(run_cycle.select_mode("research", MON_BEFORE, None, None), ("research", None))
        self.assertEqual(run_cycle.select_mode("ops", FRI, "2023-01-26", 0), ("ops", 0))
        self.assertEqual(run_cycle.select_mode("ops", FRI, "2023-01-26", None), ("ops", 0))
        self.assertIsNone(run_cycle.select_mode("research", FRI, FRI, 1))
        self.assertIsNone(run_cycle.select_mode("ops", FRI, FRI, 0))

    def test_rejects(self):
        with self.assertRaises(ValueError):
            run_cycle.select_mode("ops", FRI, None, 1)
        with self.assertRaises(ValueError):
            run_cycle.select_mode("auto", FRI, None, 6)
        with self.assertRaises(ValueError):
            run_cycle.select_mode("weekly", FRI, None)
        # cycle() chặn trước mọi lần đọc/ghi tệp. Tiến trình này có ROOT là kho thật: nếu chặn bị bỏ, lần đọc tệp đầu
        # tiên ném RuntimeError (test đỏ) thay vì chạy vòng học ghi vào kho.
        stop = RuntimeError("cycle() đọc tệp trước khi chặn chế độ/số lần thử")
        with mock.patch.object(run_cycle, "load_json", side_effect=stop), \
                mock.patch.object(run_cycle.data, "load_market", side_effect=stop):
            with self.assertRaises(ValueError):
                run_cycle.cycle(FRI, trials=1, mode="ops")
            with self.assertRaises(ValueError):
                run_cycle.cycle(FRI, mode="auto")


class WorkflowTests(unittest.TestCase):
    """Trích đúng script từ YAML và chạy với env giả lập; không cần GitHub."""

    @classmethod
    def setUpClass(cls):
        cls.text = WF.read_text(encoding="utf-8")
        cls.wf = yaml.safe_load(cls.text)
        cls.steps = cls.wf["jobs"]["cycle"]["steps"]

    def _step(self, prefix):
        hit = [s for s in self.steps if str(s.get("name", "")).startswith(prefix)]
        self.assertEqual(len(hit), 1, prefix)
        return hit[0]

    def test_three_schedules_and_name_kept(self):
        on = self.wf.get("on", self.wf.get(True))
        self.assertEqual([c["cron"] for c in on["schedule"]], ["30 18 * * 1-5", "17 20 * * 1-5", "47 22 * * 1-5"])
        self.assertEqual(self.wf["name"], "Vong hoc hang tuan")        # ledger_audit.yml bám theo tên này

    def test_guard_before_checkout(self):
        guard = self._step("Xac nhan so lan thu")
        self.assertIs(self.steps[0], guard)
        self.assertEqual(self.steps[1]["uses"], "actions/checkout@v4")
        cases = [
            ("schedule", "refs/heads/main", "", "effective_trials=auto"),
            ("workflow_dispatch", "refs/heads/main", "0", "effective_trials=0"),
            ("workflow_dispatch", "refs/heads/main", "1", None),
            ("workflow_dispatch", "refs/heads/main", "6", None),
            ("workflow_dispatch", "refs/heads/main", "", None),
            ("workflow_dispatch", "refs/heads/main", "01", None),
            ("workflow_dispatch", "refs/heads/feature", "0", None),
            ("workflow_dispatch", "refs/heads/feature", "1", None),
            ("push", "refs/heads/main", "1", None),
            ("pull_request", "refs/heads/main", "0", None),
        ]
        for event, ref, trials, expect in cases:
            with self.subTest(event=event, ref=ref, trials=trials):
                env = {**os.environ, "EVENT_NAME": event, "EVENT_REF": ref, "REQUESTED_TRIALS": trials}
                r = subprocess.run(["bash", "-e", "-c", guard["run"]], env=env, capture_output=True, text=True)
                if expect is None:
                    self.assertNotEqual(r.returncode, 0, r.stdout + r.stderr)
                    self.assertNotIn("effective_trials=", r.stdout)
                else:
                    self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                    self.assertIn(expect, r.stdout)

    def test_engine_step_maps_events_to_modes(self):
        step = self._step("Chay vong hoc")
        self.assertEqual(step["env"]["TTC_REGISTRY_PUSH"], "1")
        cases = [
            ("schedule", "", "-m engine.run_cycle --source live --mode auto"),
            ("workflow_dispatch", "0", "-m engine.run_cycle --source live --mode ops --trials 0"),
            ("workflow_dispatch", "1", None),
            ("workflow_dispatch", "6", None),
            ("workflow_dispatch", "", None),
        ]
        with tempfile.TemporaryDirectory() as tmp:
            fake = pathlib.Path(tmp) / "python"
            fake.write_text('#!/bin/sh\necho "$@" >> "$ARGS_LOG"\n', encoding="utf-8")
            fake.chmod(0o755)
            for event, trials, expect in cases:
                with self.subTest(event=event, trials=trials):
                    log = pathlib.Path(tmp) / f"args_{event}_{trials or 'empty'}.log"
                    env = {**os.environ, "PATH": f"{tmp}:{os.environ['PATH']}", "ARGS_LOG": str(log),
                           "EVENT_NAME": event, "TRIALS": trials}
                    r = subprocess.run(["bash", "-e", "-c", step["run"]], env=env, capture_output=True, text=True)
                    calls = log.read_text(encoding="utf-8").splitlines() if log.exists() else []
                    if expect is None:
                        self.assertNotEqual(r.returncode, 0)
                        self.assertEqual(calls, [])
                    else:
                        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                        self.assertEqual(calls, [expect])

    def test_every_commit_carries_run_id(self):
        commits = [l for s in self.steps for l in str(s.get("run", "")).splitlines() if "git commit" in l]
        self.assertEqual(len(commits), 2)
        for line in commits:
            self.assertTrue(line.rstrip().endswith('run ${GITHUB_RUN_ID}.${GITHUB_RUN_ATTEMPT}"'), line)
            self.assertNotIn("${{", line)


class SessionRobotEngineTests(unittest.TestCase):
    """Chạy engine thật trên kho giá tổng hợp trong TTC_HOME tạm."""

    @classmethod
    def setUpClass(cls):
        cls.base = pathlib.Path(tempfile.mkdtemp(prefix="ttc_f1a_"))
        for name, n in STORES.items():
            home = cls.base / f"store_{name}"
            home.mkdir()
            shutil.copy(ROOT / "config.yaml", home / "config.yaml")
            r = subprocess.run([sys.executable, "-c", f"from engine.synthetic import make_store; make_store(n_days={n})"],
                               cwd=str(ROOT), env=_env(home), capture_output=True, text=True)
            assert r.returncode == 0, r.stdout + r.stderr

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.base, ignore_errors=True)

    def _home(self, store):
        home = pathlib.Path(tempfile.mkdtemp(prefix="run_", dir=self.base))
        shutil.rmtree(home)
        shutil.copytree(self.base / f"store_{store}", home)
        return home

    def _first_line(self, home, as_of):
        return (home / "reports" / f"cycle_{as_of}.md").read_text(encoding="utf-8").split("\n")[0]

    def test_auto_monday_runs_ops_even_when_machine_clock_says_friday(self):
        home = self._home("mon")
        code, out, calls = _drive(home, {"argv": ["--source", "store", "--mode", "auto", "--no-llm"],
                                         "clock": f"{FRI} 16:30"})
        self.assertEqual(code, 0, out)
        st = _state(home)
        self.assertEqual((st["as_of"], st["mode"]), (MON_BEFORE, "ops"))
        self.assertNotIn("research_as_of", st)
        self.assertEqual(calls.get("register_trial", 0), 0)
        self.assertEqual(calls.get("live_predict"), 1)
        self.assertEqual(_research_snapshot(home), {**{rel: None for rel in RESEARCH_FILES}, "knowledge/candidates/": None})
        self.assertEqual(_csv_dates(home, "paper/nav.csv")[-1], MON_BEFORE)
        self.assertEqual(_csv_dates(home, "paper/decisions.csv")[-1], MON_BEFORE)
        self.assertTrue(self._first_line(home, MON_BEFORE).endswith(" — chế độ ops"))

    def test_auto_friday_unprocessed_runs_research_with_zero_trials_on_saturday_clock_then_not_again(self):
        """ADR-0019 QĐ-P11: lượt thứ Sáu theo lịch vẫn chọn chế độ research từ dữ liệu (đồng hồ máy là thứ Bảy) nhưng với 0
        lần thử: không gọi register_trial, không thêm dòng nào vào research/trials.csv hay research/trial_registry.jsonl.
        Kho tạm mang sẵn bản sao hai sổ thử của kho thật, để «không thêm dòng» được kiểm từng byte."""
        home = self._home("fri")
        books = ("research/trials.csv", "research/trial_registry.jsonl")
        for rel in books:
            (home / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(ROOT / rel, home / rel)
        seeded = {rel: (home / rel).read_bytes() for rel in books}
        self.assertTrue(all(seeded.values()))
        code, out, calls = _drive(home, {"argv": ["--source", "store", "--mode", "auto", "--no-llm"],
                                         "clock": f"{SAT} 10:00"})
        self.assertEqual(code, 0, out)
        st = _state(home)
        self.assertEqual((st["as_of"], st["mode"], st["research_as_of"]), (FRI, "research", FRI))
        self.assertEqual(calls.get("register_trial", 0), 0)
        self.assertEqual({rel: (home / rel).read_bytes() for rel in books}, seeded)
        self.assertTrue(self._first_line(home, FRI).endswith(" — chế độ research"))
        # Lượt dự phòng (20:17, 23:47 hay sau nửa đêm) gặp phiên thứ Sáu đã xử lý: không nghiên cứu lại.
        before, state_before = _research_snapshot(home), _state(home)
        code, out, calls = _drive(home, {"argv": ["--source", "store", "--mode", "auto", "--no-llm"],
                                         "clock": f"{SAT} 00:47"})
        self.assertEqual(code, 0, out)
        self.assertIn("đã xử lý", out)
        self.assertEqual(calls.get("register_trial", 0), 0)
        self.assertEqual(_research_snapshot(home), before)
        self.assertEqual((_state(home)["mode"], _state(home)["research_as_of"]),
                         (state_before["mode"], state_before["research_as_of"]))

    def test_friday_processed_by_manual_ops_means_no_research_that_week(self):
        home = self._home("fri")
        code, out = _cli(home, "--source", "store", "--mode", "ops", "--trials", "0", "--no-llm")
        self.assertEqual(code, 0, out)
        self.assertEqual((_state(home)["as_of"], _state(home)["mode"]), (FRI, "ops"))
        code, out, calls = _drive(home, {"argv": ["--source", "store", "--mode", "auto", "--no-llm"]})
        self.assertEqual(code, 0, out)
        self.assertIn("đã xử lý", out)
        self.assertEqual(calls.get("register_trial", 0), 0)
        self.assertFalse((home / "research" / "trials.csv").exists())

    def test_ops_leaves_research_files_byte_identical_and_still_runs_paper_book(self):
        home = self._home("long")
        _set_trials_per_cycle(home, 6)          # ADR-0019 đặt kho thật về 0; cần tệp nghiên cứu để so (fixture)
        code, out, calls = _drive(home, {"argv": ["--source", "store", "--mode", "auto", "--as-of", FRI, "--no-llm"]})
        self.assertEqual(code, 0, out)
        self.assertEqual(calls.get("register_trial"), 6)
        before = _research_snapshot(home)
        self.assertIsNotNone(before["research/trials.csv"])
        self.assertTrue(before["knowledge/candidates/"])
        # Gọi thư viện với trials mặc định (None), live=True, use_llm=True: chế độ ops vẫn không được nghiên cứu,
        # không gọi chuyên gia, không tải tin.
        code, out, calls = _drive(home, {"cycle": {"as_of": MON_AFTER, "mode": "ops", "live": True, "use_llm": True}})
        self.assertEqual(code, 0, out)
        for name in ("register_trial", "promote", "decay", "write_candidate", "save", "review", "run", "ingest_news"):
            self.assertEqual(calls.get(name, 0), 0, (name, calls))
        self.assertEqual(calls.get("live_predict"), 1)
        self.assertIn('RESULT=' + json.dumps({"mode": "ops", "trials": 0, "as_of": MON_AFTER}), out)
        self.assertEqual(_research_snapshot(home), before)
        st = _state(home)
        self.assertEqual((st["as_of"], st["mode"], st["research_as_of"]), (MON_AFTER, "ops", FRI))
        self.assertEqual(_csv_dates(home, "paper/nav.csv")[-2:], [FRI, MON_AFTER])
        self.assertEqual(_csv_dates(home, "paper/decisions.csv")[-2:], [FRI, MON_AFTER])   # tới kỳ tái cơ cấu
        self.assertTrue(self._first_line(home, MON_AFTER).endswith(" — chế độ ops"))
        # Đường dòng lệnh (lượt chạy tay trials=0).
        code, out, calls = _drive(home, {"argv": ["--source", "store", "--mode", "ops", "--trials", "0",
                                                  "--as-of", TUE_AFTER]})
        self.assertEqual(code, 0, out)
        self.assertEqual(calls.get("register_trial", 0), 0)
        self.assertEqual(_research_snapshot(home), before)
        self.assertEqual((_state(home)["as_of"], _state(home)["research_as_of"]), (TUE_AFTER, FRI))
        self.assertEqual(_csv_dates(home, "paper/nav.csv")[-1], TUE_AFTER)

    def test_research_output_unchanged_except_mode_keys_and_report_suffix(self):
        args = ["--source", "store", "--trials", "2", "--no-llm"]
        default, explicit, unmarked = self._home("fri"), self._home("fri"), self._home("fri")
        for home, spec in ((default, {"argv": args}), (explicit, {"argv": [*args, "--mode", "research"]}),
                           (unmarked, {"argv": args, "no_mark": True})):
            _set_trials_per_cycle(home, 2)  # explicit permission in this isolated synthetic fixture only
            code, out, calls = _drive(home, spec)
            self.assertEqual(code, 0, out)
            self.assertEqual(calls.get("register_trial"), 2)
        a, b, c = _normalized_files(default), _normalized_files(explicit), _normalized_files(unmarked)
        self.assertEqual(a, b)                       # gọi mặc định = --mode research, từng byte
        self.assertEqual(set(a), set(c))
        differ = sorted(k for k in a if a[k] != c[k])
        self.assertEqual(differ, [f"reports/cycle_{FRI}.md", "state/ENGINE_STATE.json"])
        sa, sc = json.loads(a["state/ENGINE_STATE.json"]), json.loads(c["state/ENGINE_STATE.json"])
        self.assertEqual({k: sa.pop(k) for k in ("mode", "research_as_of")}, {"mode": "research", "research_as_of": FRI})
        self.assertEqual(sa, sc)
        ra, rc = a[f"reports/cycle_{FRI}.md"].decode().split("\n"), c[f"reports/cycle_{FRI}.md"].decode().split("\n")
        self.assertEqual(ra[0], rc[0] + " — chế độ research")
        self.assertEqual(ra[1:], rc[1:])

    def _all_files(self, home):
        return {p.relative_to(home).as_posix(): _sha(p) for p in sorted(home.rglob("*")) if p.is_file()}

    def test_auto_never_reprocesses_an_older_or_processed_session(self):
        """Bản chấm L-09 PR #88 vòng 1: sau lượt research phiên FRI, auto với --as-of về thứ Sáu cũ hơn, hay auto --force
        cùng phiên hoặc phiên sau, đều dừng: register_trial không được gọi và không tệp nào trong kho bị ghi."""
        home = self._home("long")
        _set_trials_per_cycle(home, 6)          # ADR-0019 đặt kho thật về 0; cần một lượt research có lần thử (fixture)
        code, out, calls = _drive(home, {"argv": ["--source", "store", "--mode", "auto", "--as-of", FRI, "--no-llm"]})
        self.assertEqual((code, calls.get("register_trial")), (0, 6), out)
        before = self._all_files(home)
        older = (pd.Timestamp(FRI) - pd.offsets.BDay(5)).strftime("%Y-%m-%d")          # thứ Sáu tuần trước
        self.assertEqual(pd.Timestamp(older).weekday(), 4)
        code, out, calls = _drive(home, {"argv": ["--source", "store", "--mode", "auto", "--as-of", older, "--no-llm"]})
        self.assertNotEqual(code, 0, out)
        self.assertIn("cũ hơn phiên đã xử lý", out)
        self.assertEqual(calls.get("register_trial", 0), 0)
        self.assertEqual(self._all_files(home), before)
        later = (pd.Timestamp(FRI) + pd.offsets.BDay(5)).strftime("%Y-%m-%d")           # thứ Sáu kế, chưa xử lý
        for as_of in (FRI, later):
            with self.subTest(as_of=as_of):
                code, out, calls = _drive(home, {"argv": ["--source", "store", "--mode", "auto", "--as-of", as_of,
                                                          "--force", "--no-llm"]})
                self.assertEqual(code, 2, out)
                self.assertEqual(calls.get("register_trial", 0), 0)
                self.assertEqual(self._all_files(home), before)

    # ---------- C01 (TTC-Q05-PR-A): đi lần lượt từng phiên, phiên chưa đủ giá của rổ thì chờ ----------

    AUTO = {"argv": ["--source", "store", "--mode", "auto", "--no-llm"]}
    OPS = {"argv": ["--source", "store", "--mode", "ops", "--no-llm"]}
    LIVE = {"argv": ["--source", "live", "--mode", "auto", "--no-llm"],
            "ingest": {"at": "2023-01-24T18:30:00", "sources": ["yahoo"], "new_rows": 0, "rows_by_source": {},
                       "tickers_no_new_data": [], "errors": [{"ticker": "S07", "source": "yahoo", "error": "rate limited"}]}}
    BASKET = [f"S{i:02d}" for i in range(30)]
    TUE, WED, THU = "2023-01-24", "2023-01-25", "2023-01-26"           # ba phiên sau MON_BEFORE; FRI là phiên thứ tư

    def _done(self):
        """Kho «mon» đã xử lý tới MON_BEFORE (dựng một lần, mỗi kiểm thử nhận một bản sao)."""
        if not (self.base / "store_done").exists():
            home = self._home("mon")
            code, out, _ = _drive(home, self.AUTO)
            self.assertEqual((code, _state(home)["as_of"]), (0, MON_BEFORE), out)
            home.rename(self.base / "store_done")
        return self._home("done")

    def _calendar(self, home, off=()):
        """Lịch phiên giả từ 2015 tới 02/2023: thứ Hai–thứ Sáu là phiên, trừ các ngày trong `off`."""
        days = pd.date_range("2015-01-01", "2023-02-28")
        rows = "".join(f"{d.date()},{int(d.weekday() < 5 and str(d.date()) not in off)},TEST\n" for d in days)
        (home / "data").mkdir(exist_ok=True)
        (home / "data" / "trading_calendar.csv").write_text("date,is_session,source_id\n" + rows, encoding="utf-8")

    def _run(self, home, spec, as_of, predicted, newest):
        """Một lượt chạy thoát 0 → stdout; kiểm phiên đã chốt, số phiên được xử lý; FWD được gọi đúng một lần và scorecard được
        làm mới, đều theo ngày cuối của kho."""
        code, out, calls = _drive(home, spec)
        self.assertEqual(code, 0, out)
        self.assertEqual((_state(home).get("as_of"), calls.get("live_predict", 0), calls["fwd_days"]), (as_of, predicted, [newest]), out)
        self.assertEqual(json.loads((home / "reports/scorecard.json").read_text(encoding="utf-8"))["as_of"], newest)
        return out

    def _refused(self, home, spec, *words):
        """Một lượt phải dừng bằng lỗi: thoát 1, không gọi cycle hay FWD, không tệp nào đổi."""
        files = self._all_files(home)
        code, out, calls = _drive(home, spec)
        self.assertEqual((code, calls), (1, {}), out)
        for w in words:
            self.assertIn(w, out)
        self.assertEqual(self._all_files(home), files)

    def _put(self, home, rel, **kv):
        p = home / rel
        p.write_text(json.dumps({**json.loads(p.read_text(encoding="utf-8")), **kv}), encoding="utf-8")

    def _outputs(self, home):
        return {k: v for k, v in _normalized_files(home).items() if k.startswith(("paper/", "reports/cycle_", "research/"))}

    def test_auto_waits_for_the_whole_basket_and_does_not_lose_the_session(self):
        """Mã ngoài rổ về trước, rồi 29 trên 30 mã, rồi đủ. Lúc chờ: không chạy vòng học, không đụng sổ, vẫn lưu nhật ký tải, nêu
        mã thiếu; FWD vẫn nhận ngày cuối của kho (rổ của nó khác). Lượt lặp lại không ghi byte nào."""
        self.assertIn("BSR", CFG["data"]["ingest_extra"])
        self.assertNotIn("BSR", CFG["universe"])
        home, d = self._done(), self.TUE
        before = self._outputs(home)
        for tickers, missing in ((["BSR"], self.BASKET), ([t for t in self.BASKET if t != "S07"], ["S07"])):
            with self.subTest(missing=len(missing)):
                _add_prices(home, [d], tickers)
                out = self._run(home, self.LIVE, MON_BEFORE, 0, d)
                self.assertIn(f"Phiên {d} chờ đủ giá, còn thiếu {len(missing)} mã trong rổ: {', '.join(missing)}.", out)
                st = _state(home)
                self.assertEqual((st["data_ingest"], st["session_waiting"]["date"], st["session_waiting"]["missing"]),
                                 (self.LIVE["ingest"], d, missing))
                self.assertEqual(self._outputs(home), before)
        files = self._all_files(home)
        self._run(home, self.AUTO, MON_BEFORE, 0, d)
        self.assertEqual(self._all_files(home), files)
        _add_prices(home, [d], ["S07"])
        self._run(home, self.AUTO, d, 1, d)
        self.assertEqual(_csv_dates(home, "paper/nav.csv"), [MON_BEFORE, d])
        self.assertFalse({"session_waiting", "session_missing"} & set(_state(home)))
        files = self._all_files(home)
        self.assertIn("đã xử lý", self._run(home, self.AUTO, d, 0, d))
        self.assertEqual(self._all_files(home), files)

    def test_waiting_leaves_the_attribution_file_alone_and_an_idle_run_replaces_it(self):
        """ADR-0065 §2.5: chỉ cycle và nhánh đã xử lý ghi tệp phân rã (nội dung cố định); nhánh chờ và --scorecard-only thì không."""
        home = self._done()
        p, old = home / "reports/attribution_latest.json", '{"counterfactuals": {"index": -0.1124}}'
        paused = p.read_bytes()
        self.assertEqual(json.loads(paused), attribution.PAUSED)
        p.write_text(old, encoding="utf-8")
        self._run(home, self.AUTO, MON_BEFORE, 0, MON_BEFORE)
        self.assertEqual(p.read_bytes(), paused)
        p.write_text(old, encoding="utf-8")
        _add_prices(home, [self.TUE], ["S00"])
        self._run(home, self.LIVE, MON_BEFORE, 0, self.TUE)
        self.assertEqual(p.read_text(encoding="utf-8"), old)
        code, out, _ = _drive(home, {"argv": ["--source", "store", "--scorecard-only"]})
        self.assertEqual((code, p.read_text(encoding="utf-8")), (0, old), out)

    def test_auto_and_ops_walk_every_session_once_like_one_run_per_session(self):
        """Bốn phiên về cùng lúc: mỗi phiên một dòng NAV, một báo cáo, trùng từng byte với chạy bốn lượt; thứ Sáu là research.
        Mã S30 niêm yết ở phiên cuối: các phiên trước nó không bị coi là thiếu mã ấy."""
        days = [self.TUE, self.WED, self.THU, FRI]
        daily = self._done()
        for d in days:
            _add_prices(daily, [d], [*self.BASKET, *(["S30"] if d == FRI else [])])
            self._run(daily, self.AUTO, d, 1, d)
        for spec, friday in ((self.AUTO, "research"), (self.OPS, "ops")):
            with self.subTest(spec=spec["argv"][3]):
                home = self._done()
                _add_prices(home, [self.TUE], ["BSR"])                 # lượt trước chỉ thấy mã ngoài rổ
                self._run(home, spec, MON_BEFORE, 0, self.TUE)
                _add_prices(home, days)
                _add_prices(home, [FRI], ["S30"])
                self._run(home, spec, FRI, 4, FRI)
                self.assertEqual(_csv_dates(home, "paper/nav.csv"), [MON_BEFORE, *days])
                self.assertEqual(sorted(p.name[6:16] for p in (home / "reports").glob("cycle_*.md")), [MON_BEFORE, *days])
                self.assertEqual([self._first_line(home, d).rsplit(" ", 1)[1] for d in days], ["ops"] * 3 + [friday])
                if spec is self.AUTO:
                    self.assertEqual(self._outputs(home), self._outputs(daily))

    def test_a_missing_ticker_delays_a_session_until_the_next_one_has_prices(self):
        """Một mã ngừng giao dịch: phiên D chờ tới khi rổ có giá phiên sau, rồi được xử lý với số mã đang có và nêu tên mã thiếu."""
        home, rest = self._done(), [t for t in self.BASKET if t != "S07"]
        _add_prices(home, [self.TUE], rest)
        self._run(home, self.AUTO, MON_BEFORE, 0, self.TUE)
        _add_prices(home, [self.WED], ["BSR"])                          # phiên sau của mã ngoài rổ không làm hết chờ
        self._run(home, self.AUTO, MON_BEFORE, 0, self.WED)
        _add_prices(home, [self.WED], rest)
        out = self._run(home, self.AUTO, self.TUE, 1, self.WED)
        self.assertIn("thiếu giá: S07", out)
        st = _state(home)
        self.assertEqual(st["session_missing"], {self.TUE: ["S07"]})
        self.assertEqual((st["session_waiting"]["date"], st["session_waiting"]["missing"]), (self.WED, ["S07"]))
        self.assertIn("thiếu giá 1 mã trong rổ: S07", (home / f"reports/cycle_{self.TUE}.md").read_text(encoding="utf-8"))
        self.assertEqual(_csv_dates(home, "paper/nav.csv"), [MON_BEFORE, self.TUE])
        _add_prices(home, [self.WED], ["S07"])                          # mã giao dịch lại: phiên đang chờ đủ và chạy như thường
        self._run(home, self.AUTO, self.WED, 1, self.WED)
        self.assertEqual((_state(home).get("session_waiting"), _state(home)["session_missing"]), (None, {self.TUE: ["S07"]}))

    def test_a_ticker_dropped_by_load_market_for_short_history_still_counts(self):
        """load_market bỏ mã có không quá 250 dòng; rổ để xét đủ giá đọc thẳng từ kho nên vẫn tính mã ấy, và dòng duy nhất của phiên
        là của nó thì phiên ấy không phải phiên trắng."""
        home = self._done()
        _add_prices(home, [str(d.date()) for d in pd.bdate_range(end=MON_BEFORE, periods=100)] + [self.TUE], ["S30"])
        self._run(home, self.AUTO, MON_BEFORE, 0, self.TUE)
        self.assertEqual(_state(home)["session_waiting"]["missing"], self.BASKET)
        _add_prices(home, [self.WED], self.BASKET[1:])
        self._run(home, self.AUTO, self.TUE, 1, self.WED)
        self.assertEqual((_state(home)["session_missing"], _state(home)["session_waiting"]["missing"]),
                         ({self.TUE: self.BASKET}, ["S00", "S30"]))

    def test_sessions_come_from_the_calendar_not_from_the_days_in_the_store(self):
        """Dòng giá ở thứ Bảy và ở ngày lịch ghi nghỉ không thành phiên; phiên kế tiếp theo lịch vẫn được xử lý."""
        home, mon, tue, wed = self._home("fri"), "2023-01-30", "2023-01-31", "2023-02-01"
        at = lambda day: {**self.AUTO, "clock": f"{day}T18:30:00"}       # 01:30 giờ VN hôm sau
        self._calendar(home, off=[mon])
        self._run(home, at(FRI), FRI, 1, FRI)
        _add_prices(home, [SAT, mon], ["S30"])
        self.assertIn("đã xử lý (", self._run(home, at(mon), FRI, 0, mon))
        _add_prices(home, [tue], [*self.BASKET, "S30"])
        self._run(home, at(tue), tue, 1, tue)
        self.assertEqual(_csv_dates(home, "paper/nav.csv"), [FRI, tue])
        _add_prices(home, ["2023-02-02"], [*self.BASKET, "S30"])        # phiên wed không mã nào có dòng: nêu ra rồi đi tiếp
        self._run(home, at("2023-02-02"), "2023-02-02", 1, "2023-02-02")
        self.assertEqual(_csv_dates(home, "paper/nav.csv"), [FRI, tue, "2023-02-02"])
        self.assertEqual(_state(home)["sessions_without_data"], [wed])
        self.assertIn(f"Phiên thiếu dữ liệu, không mã nào trong rổ có giá, không xử lý: {wed}",
                      (home / "reports/cycle_2023-02-02.md").read_text(encoding="utf-8"))
        self.assertFalse((home / f"reports/cycle_{wed}.md").exists())

    def test_a_past_session_without_any_price_waits_instead_of_looking_processed(self):
        """Nguồn trả rỗng, hay cổng nạp giá chặn cả bảng: phiên đã qua theo lịch mà kho chưa có dòng nào thì chờ, nêu đủ mã thiếu, kể
        cả ngay trong lượt vừa xử lý phiên cuối của kho. Ngày nghỉ, phiên chưa qua, kho không có tệp lịch: vẫn là «đã xử lý»."""
        home, night, idle = self._done(), "2023-01-24T18:30:00", "đã xử lý (có thể hôm nay nghỉ giao dịch)"
        self.assertIn(idle, self._run(home, {**self.AUTO, "clock": night}, MON_BEFORE, 0, MON_BEFORE))            # không có lịch
        self._calendar(home)
        self.assertIn(idle, self._run(home, {**self.AUTO, "clock": "2023-01-24T16:59:00"}, MON_BEFORE, 0, MON_BEFORE))    # 23:59 VN
        before, attr = self._outputs(home), home / "reports/attribution_latest.json"
        attr.write_text("{}", encoding="utf-8")
        for spec, clock in ((self.LIVE, night), (self.OPS, "2023-01-25T18:30:00")):                              # đêm đầu, đêm sau
            with self.subTest(mode=spec["argv"][3]):
                out = self._run(home, {**spec, "clock": clock}, MON_BEFORE, 0, MON_BEFORE)
                self.assertIn(f"Phiên {self.TUE} chờ đủ giá, còn thiếu 30 mã trong rổ: {', '.join(self.BASKET)}.", out)
                self.assertNotIn("nghỉ giao dịch", out)
                wait = _state(home)["session_waiting"]
                self.assertEqual((wait["date"], wait["missing"]), (self.TUE, self.BASKET))
                self.assertEqual((self._outputs(home), attr.read_text(encoding="utf-8")), (before, "{}"))
        _add_prices(home, [self.TUE])
        self._run(home, {**self.AUTO, "clock": "2023-01-25T18:30:00"}, self.TUE, 1, self.TUE)
        self.assertEqual(_csv_dates(home, "paper/nav.csv"), [MON_BEFORE, self.TUE])
        self.assertEqual(_state(home)["session_waiting"]["date"], self.WED)
        self._calendar(home, off=[self.WED])
        self.assertIn(idle, self._run(home, {**self.AUTO, "clock": "2023-01-25T18:30:00"}, self.TUE, 0, self.TUE))
        self.assertNotIn("session_waiting", _state(home))

    def test_lists_of_incomplete_sessions_survive_later_runs_and_an_interrupted_one(self):
        """Phiên trắng và mã thiếu giá phải còn dấu trong ENGINE_STATE sau các lượt sau, kể cả khi lượt bỏ qua phiên trắng bị ngắt
        đúng lúc as_of vừa đi qua nó. Lượt bị ngắt trước đó thì phần chưa đi qua được tính lại, không giữ dấu sai."""
        home, at = self._done(), lambda day: {**self.AUTO, "clock": f"{day}T18:30:00"}
        self._calendar(home)
        _add_prices(home, [self.WED], self.BASKET[1:])
        _add_prices(home, [self.THU])
        code, out, _ = _drive(home, {**at(self.THU), "cut": 1})
        self.assertEqual((code, _state(home)["as_of"]), (1, self.WED), out)
        lists = ([self.TUE], {self.WED: ["S00"]})
        kept = lambda: tuple(_state(home).get(k) for k in ("sessions_without_data", "session_missing"))
        self.assertEqual(kept(), lists)
        self._run(home, at(self.THU), self.THU, 1, self.THU)
        _add_prices(home, [FRI])
        self._run(home, at(FRI), FRI, 1, FRI)
        self._run(home, at(FRI), FRI, 0, FRI)
        self.assertEqual(kept(), lists)
        self.assertEqual(_csv_dates(home, "paper/nav.csv"), [MON_BEFORE, self.WED, self.THU, FRI])
        home = self._done()                                            # dấu của lượt bị ngắt trước khi as_of đi tới; giá đã về đủ
        self._calendar(home)
        self._put(home, "state/ENGINE_STATE.json", sessions_without_data=[self.TUE], session_missing={self.WED: ["S00"]})
        _add_prices(home, [self.TUE, self.WED])
        self._run(home, at(self.WED), self.WED, 2, self.WED)
        self.assertEqual(kept(), (None, None))
        self._put(home, "state/ENGINE_STATE.json", sessions_without_data=[self.TUE], session_waiting={"date": self.THU})
        _add_prices(home, [self.THU])                                  # chạy tay --as-of: giữ danh sách, phiên vừa xử lý thì hết chờ
        code, out, _ = _drive(home, {"argv": [*self.OPS["argv"], "--as-of", self.THU]})
        self.assertEqual((code, kept(), _state(home).get("session_waiting")), (0, ([self.TUE], None), None), out)

    def test_open_books_only_allow_the_last_complete_session(self):
        """Có vị thế, lệnh chờ (kể cả danh sách rỗng: bán hết) hay sổ mô hình khác rỗng: chưa đủ giá thì vẫn chờ; đủ giá và là phiên
        cuối đã qua thì xử lý; bù phiên, phiên thiếu mã, phiên trắng thì dừng bằng lỗi, không ghi gì."""
        stop, rest = "bù phiên khi có vị thế chưa được phép", self.BASKET[1:]
        books = {"vị thế": ("paper/state.json", {"positions": {"S00": 100}}), "lệnh chờ": ("paper/state.json", {"pending": []}),
                 "sổ mô hình khác rỗng": ("state/model_registry.json", {"M": {"state": "PAUSED"}})}
        for name, (rel, kv) in books.items():
            with self.subTest(book=name):
                home = self._done()
                self._put(home, rel, **kv)
                _add_prices(home, [self.TUE], rest)
                self._run(home, self.AUTO, MON_BEFORE, 0, self.TUE)
                late = self.base / "late"
                shutil.rmtree(late, ignore_errors=True)
                shutil.copytree(home, late)
                _add_prices(late, [self.WED], rest)                    # thiếu mã, đã có phiên sau
                self._refused(late, self.OPS, stop, name, "thiếu giá S00")
                _add_prices(late, [self.TUE, self.WED])                 # đủ mã nhưng không phải phiên cuối
                self._refused(late, self.AUTO, stop, name)
        self._calendar(home)                                          # sổ mô hình khác rỗng; phiên cuối đã qua lấy từ lịch
        _add_prices(home, [self.TUE])
        self._refused(home, {**self.AUTO, "clock": "2023-01-25T18:30:00"}, stop, f"phiên cuối đã qua là {self.WED}")
        self._run(home, {**self.AUTO, "clock": "2023-01-24T18:30:00"}, self.TUE, 1, self.TUE)
        _add_prices(home, [self.THU])                                  # phiên WED trắng
        self._refused(home, {**self.AUTO, "clock": "2023-01-26T18:30:00"}, stop, f"dừng ở phiên {self.WED}")

    def test_paper_book_ahead_of_the_state_stops_before_any_write(self):
        """Lượt trước hỏng sau khi ghi sổ giấy, trước khi ghi ENGINE_STATE: chạy lại phải dừng, không ghi NAV lần nữa."""
        home = self._done()
        _add_prices(home, [self.TUE])
        nav, st = home / "paper/nav.csv", home / "state/ENGINE_STATE.json"
        old = nav.read_text(encoding="utf-8"), st.read_text(encoding="utf-8")
        nav.write_text(old[0] + f"{self.TUE},1000000000,1000000000,0\n", encoding="utf-8")
        self._refused(home, self.LIVE, f"sổ giấy đã có phiên {self.TUE} (paper/nav.csv)")
        nav.write_text(old[0], encoding="utf-8")
        for name in ("drawdown", "trades", "decisions"):               # các sổ khác ghi trước hoặc sau NAV trong cùng lượt
            with self.subTest(book=name):
                p = home / f"paper/{name}.csv"
                before = p.read_text(encoding="utf-8") if p.exists() else None
                p.write_text((before or "date\n") + f"{self.TUE}\n", encoding="utf-8")
                self._refused(home, self.AUTO, f"sổ giấy đã có phiên {self.TUE} (paper/{name}.csv)")
                p.unlink() if before is None else p.write_text(before, encoding="utf-8")
        self._put(home, "paper/state.json", last_date=self.TUE)
        self._refused(home, self.OPS, f"sổ giấy đã có phiên {self.TUE} (paper/state.json)")
        st.unlink()
        self._refused(home, self.AUTO, "ENGINE_STATE chưa có as_of nhưng sổ giấy không trống")

    def test_a_used_paper_book_without_last_date_stops_before_any_write(self):
        """Sổ còn dấu vết (dòng trong một CSV, vị thế, lệnh chờ) mà state.json mất, thiếu last_date hay để null: không biết sổ dừng ở
        phiên nào, đi tiếp có thể mất phiên. Sổ trống hẳn thì chạy tiếp: không có NAV nào để mất."""
        home, stop = self._done(), "paper/state.json thiếu last_date"
        self._put(home, "state/ENGINE_STATE.json", as_of=self.TUE)      # sổ giấy mới tới MON_BEFORE: đi tiếp là mất phiên TUE
        _add_prices(home, [self.TUE, self.WED])
        book, csv = home / "paper/state.json", {n: home / f"paper/{n}.csv" for n in ("nav", "drawdown", "trades", "decisions")}
        blank = {k: v for k, v in json.loads(book.read_text(encoding="utf-8")).items() if k != "last_date"}
        for text in (json.dumps({**blank, "last_date": None}), json.dumps(blank), None):
            with self.subTest(state=text and text[-20:]):
                book.unlink() if text is None else book.write_text(text, encoding="utf-8")
                self._refused(home, self.LIVE, stop)
        for name in csv:                                               # chỉ còn một dòng ở một sổ, kể cả dòng không có ngày
            for p in csv.values():
                p.unlink(missing_ok=True)
            with self.subTest(only=name):
                csv[name].write_text("date,x\n,1\n", encoding="utf-8")
                self._refused(home, self.AUTO, stop)
                csv[name].unlink()
        for kv in ({"positions": {"S00": 100}}, {"pending": []}):
            with self.subTest(**kv):
                book.write_text(json.dumps({**blank, **kv}), encoding="utf-8")
                self._refused(home, self.OPS, stop)
        book.unlink()
        self._run(home, self.AUTO, self.WED, 1, self.WED)

    def test_a_broken_as_of_stops_before_any_write(self):
        """as_of là chỗ robot đi tiếp: sai dạng thì chờ nhầm mãi, là ngày nghỉ hay lệch sổ giấy thì mất phiên. Dừng, nêu giá trị."""
        home = self._done()
        self._calendar(home, off=[MON_BEFORE])
        _add_prices(home, [self.TUE])
        self._refused(home, self.LIVE, f"ENGINE_STATE.as_of là {MON_BEFORE}, lịch ghi không phải phiên")
        self._calendar(home)
        for bad in (f"{MON_BEFORE}T12:00:00", MON_BEFORE.replace("-", ""), "", 20230123):
            with self.subTest(as_of=bad):
                self._put(home, "state/ENGINE_STATE.json", as_of=bad)
                self._refused(home, self.LIVE, f"ENGINE_STATE.as_of là {bad!r}, không đúng dạng")
        self._put(home, "state/ENGINE_STATE.json", as_of=self.TUE)
        self._refused(home, self.OPS, f"sổ giấy dừng ở phiên {MON_BEFORE}, trước ENGINE_STATE.as_of {self.TUE}")

    def test_first_run_takes_only_the_last_complete_session(self):
        """Chưa có as_of, sổ trống: chỉ xử lý một phiên, là phiên cuối đủ giá; chưa có phiên nào đủ thì chờ, thoát 0."""
        home = self._home("mon")
        _add_prices(home, [self.TUE])
        _add_prices(home, [self.WED], ["S00"])
        self._run(home, self.AUTO, self.TUE, 1, self.WED)
        self.assertEqual(_csv_dates(home, "paper/nav.csv"), [self.TUE])
        home = self._home("mon")                                       # lịch ghi nghỉ mọi ngày trước TUE, TUE mới có một mã
        self._calendar(home, off={str(d.date()) for d in pd.date_range("2015-01-01", MON_BEFORE)})
        _add_prices(home, [self.TUE], ["S00"])
        self.assertIn(f"Phiên {self.TUE} chờ đủ giá", self._run(home, self.LIVE, None, 0, self.TUE))
        self.assertFalse((home / "paper/nav.csv").exists())

    def test_store_older_than_the_processed_session_stops_auto_and_ops(self):
        home = self._done()
        self._put(home, "state/ENGINE_STATE.json", as_of=self.TUE)
        self._put(home, "paper/state.json", last_date=self.TUE)
        for spec in (self.AUTO, self.OPS):
            with self.subTest(spec=spec["argv"][3]):
                self._refused(home, spec, "cũ hơn phiên đã xử lý")

    def test_cli_rejects_bad_mode_and_trials_before_writing(self):
        for args in (["--mode", "ops", "--trials", "1"], ["--mode", "ops", "--trials", "6"],
                     ["--mode", "auto", "--trials", "6"], ["--mode", "auto", "--trials", "0"], ["--mode", "weekly"],
                     ["--mode", "auto", "--force"]):
            with self.subTest(args=args):
                home = self._home("fri")
                before = sorted(p.relative_to(home).as_posix() for p in home.rglob("*"))
                code, out = _cli(home, "--source", "store", "--no-llm", *args)
                self.assertEqual(code, 2, out)
                self.assertEqual(sorted(p.relative_to(home).as_posix() for p in home.rglob("*")), before)


if __name__ == "__main__":
    unittest.main()
