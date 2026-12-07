"""Cổng 5 trường plan (render Long mới) + cổng dự đoán (upload) + bộ chấm dự đoán cho FS/BUD/VSD (#672).
Mọi số trong file này là số giả để thử, không phải số liệu kênh."""
import argparse
import importlib.util
import json
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import hf_batch_render as HBR  # noqa: E402
from tools.ops import make_long_legacy, plan_fields as PF, prediction_gate as PG, score_predictions as SP  # noqa: E402

PLAN_MD = "- **dạng:** kể chuyện\nkhuôn: hồ sơ nhân vật H23\n* cụm cầu: tử vi theo tuổi\n**lăng kính**: chuyện nhà ai cũng gặp\nbằng chứng cầu: không có\n"
ROW_FIELDS = {"dang": "tra cứu", "khuon": "bảng 12 tuổi", "cum_cau": "xem tuổi", "lang_kinh": "ai cũng có tuổi",
              "bang_chung_cau": "không có"}


def _line(key="L_new", **kw):
    d = {"topic": key, "channel": "FS", "made": "2026-12-01", "check": "2026-12-10", "pred": {"views_7d": [100, 200]},
         "why": "giả thuyết thử"}
    d.update(kw)
    return json.dumps(d, ensure_ascii=False)


# ---------- cổng dự đoán: lõi ----------

def test_prediction_problems_missing_invalid_valid(tmp_path):
    f = tmp_path / "predictions.jsonl"
    assert "chưa có dòng dự đoán" in PG.problems("L_new", f)[0]
    f.write_text("không phải json\n" + _line(pred={"views_7d": [200, 100]}) + "\n", encoding="utf-8")
    assert any("views_7d" in x for x in PG.problems("L_new", f))
    f.write_text(_line(check="sắp tới") + "\n", encoding="utf-8")
    assert any("check" in x for x in PG.problems("L_new", f))
    f.write_text(_line("long-L_new") + "\n" + _line("khac") + "\n", encoding="utf-8")
    assert PG.problems("L_new", f) == [] and PG.problems("L_other", f)


def test_prediction_block_reason_prints_template_and_skip(tmp_path, capsys):
    f = tmp_path / "predictions.jsonl"
    reason = PG.block_reason("L_new", f, channel="FS", check="2026-12-20")
    assert '"topic":"L_new"' in reason and '"channel":"FS"' in reason and '"check":"2026-12-20"' in reason
    assert "--no-prediction" in reason
    with pytest.raises(json.JSONDecodeError):   # dòng mẫu dán nguyên xi không qua được cổng
        json.loads(PG.template("L_new"))
    assert PG.block_reason("L_new", f, skip_reason="PO cho đăng gấp") is None
    assert "PO cho đăng gấp" in capsys.readouterr().out


def test_prediction_empty_reason_errors():
    assert PG.clean_reason(None) is None and PG.clean_reason(" vì thử ") == "vì thử"
    for bad in ("", "   "):
        with pytest.raises(ValueError):
            PG.clean_reason(bad)


def test_record_video_id_rewrites_only_matching_line(tmp_path):
    f = tmp_path / "predictions.jsonl"
    f.write_text(_line("khac") + "\n\n" + _line("L_new") + "\n", encoding="utf-8")
    assert PG.record_video_id("L_new", "vidAAA", f) is True
    rows = [d for _, d in PG.rows(f)]
    assert [d.get("video_id") for d in rows] == [None, "vidAAA"]
    assert f.read_text(encoding="utf-8").splitlines()[1] == ""           # dòng trống giữ nguyên vị trí
    assert PG.record_video_id("L_new", "vidBBB", f) is False            # đã có video_id thì không ghi đè
    assert not list(tmp_path.glob("*.tmp"))
    assert PG.record_video_id("L_new", "v", tmp_path / "không_có.jsonl") is False


# ---------- cổng dự đoán trong upload_long ----------

def _upload_long_run(monkeypatch, tmp_path, no_prediction=None, lines=()):
    import hf_coverage
    import seo_check
    from tools.long import qa_gate as Q
    from tools.publish import upload_long as U
    here = tmp_path / "long"
    (here / "out").mkdir(parents=True)
    (here / "thumbs").mkdir()
    (here / "thumbs" / "t.jpg").write_bytes(b"x")
    (here / "out" / "L_new.mp4").write_bytes(b"v")
    row = {"id": "L_new", "day": (datetime.now(timezone.utc) + timedelta(days=2)).date().isoformat(), "slot": "12:00",
           "title": "Tiêu đề", "tags": ["t"], "thumbnail": "t.jpg", "series": "fs", "script": ["Lời."]}
    (here / "plan_x.json").write_text(json.dumps([row]), encoding="utf-8")
    pred = tmp_path / "ops" / "predictions.jsonl"
    if lines:
        pred.parent.mkdir(parents=True)
        pred.write_text("\n".join(lines) + "\n", encoding="utf-8")
    monkeypatch.setattr(U, "HERE", here)
    monkeypatch.setattr(U, "OUT", here / "out")
    monkeypatch.setattr(U, "LEDGER", here / "uploaded.json")
    monkeypatch.setattr(U, "PREDICTIONS", pred)
    monkeypatch.setattr(argparse.ArgumentParser, "parse_args", lambda *a, **k: SimpleNamespace(
        confirm=True, only=None, playlist=False, seo_ok=True, show=False, qa_skip=None, no_prediction=no_prediction))
    monkeypatch.setattr(hf_coverage, "occupied_slots", lambda *a: set())
    monkeypatch.setattr(seo_check, "check_row", lambda *a: [])
    monkeypatch.setattr(Q, "upload_block_reason", lambda *a: None)
    calls = []
    monkeypatch.setattr(U, "upload_video", lambda *a, **k: calls.append(a) or {"id": "vidLONG"})
    for name in ("upload_thumbnail", "add_playlists", "mark_library_used"):
        monkeypatch.setattr(U, name, lambda *a, **k: None)
    monkeypatch.setattr(U, "description", lambda r: "mô tả")
    monkeypatch.setattr(U, "chapters", lambda *a: ["0:00 Mở đầu"])
    U.main()
    return calls, pred, row


def test_upload_long_blocks_without_prediction(monkeypatch, tmp_path, capsys):
    calls, pred, row = _upload_long_run(monkeypatch, tmp_path)
    out = capsys.readouterr().out
    assert calls == [] and "(dừng) L_new" in out and "thiếu dự đoán" in out
    assert '{"topic":"L_new","channel":"FS"' in out
    assert str(date.fromisoformat(row["day"]) + timedelta(days=7)) in out      # ngày check gợi ý = ngày đăng + 7
    assert not pred.exists()


def test_upload_long_blocks_on_invalid_prediction(monkeypatch, tmp_path, capsys):
    calls, _, _ = _upload_long_run(monkeypatch, tmp_path, lines=[_line(pred={"views_7d": "nhiều"})])
    assert calls == [] and "views_7d" in capsys.readouterr().out


def test_upload_long_flag_passes_and_prints_reason(monkeypatch, tmp_path, capsys):
    calls, _, _ = _upload_long_run(monkeypatch, tmp_path, no_prediction="PO cho đăng gấp")
    assert len(calls) == 1 and "PO cho đăng gấp" in capsys.readouterr().out


def test_upload_long_empty_reason_errors(monkeypatch, tmp_path):
    with pytest.raises(SystemExit) as e:
        _upload_long_run(monkeypatch, tmp_path, no_prediction="  ")
    assert e.value.code == 2


def test_upload_long_writes_video_id(monkeypatch, tmp_path, capsys):
    calls, pred, _ = _upload_long_run(monkeypatch, tmp_path, lines=[_line("khac"), _line("L_new")])
    assert len(calls) == 1
    rows = [d for _, d in PG.rows(pred)]
    assert [d.get("video_id") for d in rows] == [None, "vidLONG"]
    assert "đã ghi video_id" in capsys.readouterr().out


# ---------- cổng dự đoán trong hàng đợi VSD ----------

@pytest.fixture
def vsd(tmp_path, monkeypatch):
    from pipelines.vsd import pipeline as p
    monkeypatch.setattr(p, "BASE", tmp_path)
    monkeypatch.setattr(p, "QUEUED", tmp_path / "queue")
    monkeypatch.setattr(p, "LOG", tmp_path / "logs" / "vsd_pipeline.jsonl")
    monkeypatch.setattr(p, "LEDGER", tmp_path / "uploaded.json")
    monkeypatch.setattr(p, "PREDICTIONS", tmp_path / "ops" / "predictions.jsonl")
    monkeypatch.delenv("VSD_NO_PREDICTION", raising=False)
    monkeypatch.delenv("VSD_REQUIRE_PREDICTION", raising=False)
    monkeypatch.setenv("VSD_CREDS", "/fake/not-read.json")
    monkeypatch.setattr(p, "resolve_occupied", lambda _c: set())
    monkeypatch.setattr(p, "_remote_uploads", lambda _c: [])
    for state in p.STATES:
        (p.QUEUED / state).mkdir(parents=True)
    item = {"id": "s1", "channel": "vsd", "lane": "vsd_su", "out": "out/s1.mp4",
            "packaging": {"title": "title", "description_first_line": "desc", "hashtags": ["#vsd"], "sources": []}}
    (p.QUEUED / "rendered" / "s1.json").write_text(json.dumps(item), encoding="utf-8")
    calls = []
    monkeypatch.setattr(p, "upload_short", lambda *a, **k: calls.append(a) or "vidVSD")
    return p, calls


def test_vsd_missing_prediction_warns_by_default(vsd):
    p, calls = vsd
    assert p.next_upload() == p.EXIT_OK and len(calls) == 1      # mặc định chỉ cảnh báo, không ngắt lịch đăng tự động
    assert "prediction_missing_warn" in p.LOG.read_text(encoding="utf-8")


def test_vsd_upload_deferred_without_prediction(vsd, monkeypatch):
    p, calls = vsd
    monkeypatch.setenv("VSD_REQUIRE_PREDICTION", "1")
    assert p.next_upload() == p.EXIT_DEFERRED
    assert calls == [] and (p.QUEUED / "rendered" / "s1.json").exists() and not (p.QUEUED / "failed" / "s1.json").exists()
    log = p.LOG.read_text(encoding="utf-8")
    assert "thiếu dự đoán" in log and '\\"topic\\":\\"s1\\"' in log


def test_vsd_upload_with_prediction_writes_video_id(vsd):
    p, calls = vsd
    p.PREDICTIONS.parent.mkdir(parents=True)
    p.PREDICTIONS.write_text(_line("s1", channel="VSD") + "\n", encoding="utf-8")
    assert p.next_upload() == p.EXIT_OK and len(calls) == 1
    assert PG.rows(p.PREDICTIONS)[0][1]["video_id"] == "vidVSD"


def _vsd_events(p):
    return [json.loads(x) for x in p.LOG.read_text(encoding="utf-8").splitlines()]


def _vsd_put_s2(p):
    (p.QUEUED / "rendered" / "s2.json").write_text(json.dumps({"id": "s2", "channel": "vsd", "lane": "vsd_su",
                                                                "packaging": {"title": "t2"}}), encoding="utf-8")


def test_vsd_flag_and_env_bypass(vsd, monkeypatch, capsys):
    p, calls = vsd
    monkeypatch.setenv("VSD_REQUIRE_PREDICTION", "1")                    # chặn thật: cờ/biến phải thật sự vượt được cổng
    assert p.main(["next-upload", "--no-prediction", "lô thử"]) == 0
    assert len(calls) == 1 and any(e["result"] == "prediction_skipped" and e["id"] == "s1" and "lô thử" in e["reason"]
                                   for e in _vsd_events(p))
    assert json.loads(capsys.readouterr().out)["code"] == "ok"          # stdout vẫn là đúng một dòng JSON
    _vsd_put_s2(p)
    monkeypatch.setenv("VSD_NO_PREDICTION", "chạy tự động")
    assert p.next_upload() == p.EXIT_OK and len(calls) == 2
    assert any(e["result"] == "prediction_skipped" and e["id"] == "s2" and "chạy tự động" in e["reason"]
               for e in _vsd_events(p))


def test_vsd_blank_env_reason(vsd, monkeypatch, capsys):
    p, calls = vsd
    monkeypatch.setenv("VSD_NO_PREDICTION", "   ")                       # không bật chặn: coi như không đặt
    assert p.next_upload() == p.EXIT_OK and len(calls) == 1
    results = [e["result"] for e in _vsd_events(p)]
    assert "prediction_missing_warn" in results and "prediction_skipped" not in results
    _vsd_put_s2(p)
    monkeypatch.setenv("VSD_REQUIRE_PREDICTION", "1")                    # bật chặn: muốn bỏ qua mà thiếu lý do -> lỗi
    capsys.readouterr()
    assert p.main(["next-upload"]) == 1 and len(calls) == 1
    assert "cần lý do" in capsys.readouterr().out and (p.QUEUED / "rendered" / "s2.json").exists()
    monkeypatch.setenv("VSD_NO_PREDICTION", "")                          # rỗng = không đặt -> cổng chặn như thường
    assert p.next_upload() == p.EXIT_DEFERRED and len(calls) == 1


def test_vsd_empty_reason_errors(vsd, capsys):
    p, calls = vsd
    assert p.main(["next-upload", "--no-prediction", " "]) == 1
    assert calls == [] and "cần lý do" in capsys.readouterr().out
    assert (p.QUEUED / "rendered" / "s1.json").exists()


# ---------- bộ chấm ----------

def _metrics(tmp_path, **views):
    d = tmp_path / "brief"
    d.mkdir(exist_ok=True)
    (d / "metrics_fs.json").write_text(json.dumps({v: {"views": n, "day_pt": "2026-12-01"} for v, n in views.items()}),
                                       encoding="utf-8")
    return d


def _score(tmp_path, rows, today="2026-12-12", ledger=None, **views):
    return SP.score(rows, date.fromisoformat(today), _metrics(tmp_path, **views), ledger)


def test_scorer_in_range_high_low(tmp_path):
    rows = [json.loads(_line("a", video_id="va")), json.loads(_line("b", video_id="vb")), json.loads(_line("c", video_id="vc"))]
    res = _score(tmp_path, rows, va=150, vb=900, vc=5)
    assert [(x["key"], x["status"], x["actual"]) for x in res] == [("a", "trong khoảng", 150), ("b", "cao hơn", 900),
                                                                   ("c", "thấp hơn", 5)]
    assert _score(tmp_path, rows[:1], va=100)[0]["status"] == "trong khoảng"      # biên dưới tính là trong khoảng
    assert _score(tmp_path, rows[:1], va=200)[0]["status"] == "trong khoảng"


def test_scorer_not_due_until_check_plus_two_days(tmp_path):
    rows = [json.loads(_line("a", video_id="va"))]                                 # check 2026-12-10
    for today in ("2026-12-09", "2026-12-10", "2026-12-11"):
        x = _score(tmp_path, rows, today=today, va=150)[0]
        assert x["status"] == "chưa tới hạn" and "actual" not in x and "2026-12-12" in x["note"]
    assert _score(tmp_path, rows, today="2026-12-12", va=150)[0]["status"] == "trong khoảng"


def test_scorer_says_why_when_no_data(tmp_path):
    rows = [json.loads(_line("a")), json.loads(_line("b", video_id="chua_co_so")),
            json.loads(_line("c", video_id="vc", channel="VSD")), json.loads(_line("d", video_id="vd", check=None))]
    res = _score(tmp_path, rows, va=1)
    assert all(x["status"] == "không chấm được" and "actual" not in x for x in res)
    assert "video_id" in res[0]["note"] and "7 ngày" in res[1]["note"] and "metrics_vsd.json" in res[2]["note"]
    assert "check" in res[3]["note"]


def test_scorer_maps_plan_id_through_ledger_and_any_channel_file(tmp_path):
    rows = [json.loads(_line("L_new")), json.loads(_line("long-L_two", channel=None))]
    res = _score(tmp_path, rows, ledger={"L_new": "va", "L_two": "vb"}, va=150, vb=1)
    assert [(x["video_id"], x["status"]) for x in res] == [("va", "trong khoảng"), ("vb", "thấp hơn")]


def test_scorer_28d_is_unknown_and_write_keeps_only_scored(tmp_path):
    rows = [json.loads(_line("a", video_id="va", pred={"views_7d": [100, 200], "views_28d": [300, 400]})),
            json.loads(_line("b", video_id="vb", check="2027-01-01"))]
    res = _score(tmp_path, rows, va=150, vb=150)
    assert [(x["horizon"], x["status"]) for x in res] == [("views_7d", "trong khoảng"), ("views_28d", "không chấm được"),
                                                          ("views_7d", "chưa tới hạn")]
    assert "Đã chấm 1/3; trong khoảng 1 (100%)" in SP.render(res)
    out = tmp_path / "ops" / "scored.jsonl"
    assert SP.write_scored(out, res) == 1 and SP.write_scored(out, res) == 1
    assert [(d["key"], d["actual"]) for _, d in PG.rows(out)] == [("a", 150)]


def test_scorer_cli_reads_files_only(tmp_path, capsys):
    pred = tmp_path / "predictions.jsonl"
    pred.write_text(_line("L_new") + "\n", encoding="utf-8")
    led = tmp_path / "uploaded.json"
    led.write_text(json.dumps({"L_new": "va"}), encoding="utf-8")
    before = pred.read_text(encoding="utf-8")
    assert SP.main(["--today", "2026-12-12", "--predictions", str(pred), "--metrics-dir", str(_metrics(tmp_path, va=250)),
                    "--ledger", str(led), "--out", str(tmp_path / "scored.jsonl"), "--write"]) == 0
    assert "cao hơn" in capsys.readouterr().out and pred.read_text(encoding="utf-8") == before
    assert json.loads((tmp_path / "scored.jsonl").read_text(encoding="utf-8"))["status"] == "cao hơn"


# ---------- cổng 5 trường plan ----------

def _long_dir(tmp_path, rid="L_moi", **extra):
    d = tmp_path / "long"
    (d / "out").mkdir(parents=True)
    row = {"id": rid, "lane": "long", "series": "fs", "style": "laban_long", "script": [], **extra}
    (d / f"plan_{rid}.json").write_text(json.dumps([row]), encoding="utf-8")
    return row, d / "out"


def test_plan_fields_parse_matches_creator_v2():
    spec = importlib.util.spec_from_file_location("cv2_plan_fields", ROOT / "creator_v2/motion/long/plan_fields.py")
    cv2 = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(cv2)
    assert PF.FIELDS == cv2.FIELDS
    for text in (PLAN_MD, "dạng:\nkhuôn: x\n", "Dạng : A\n- __Cụm cầu:__ b\nlăng kính:   \n", ""):
        assert PF.parse(text) == cv2.parse(text) and PF.missing(text) == cv2.missing(text)
    assert PF.missing(PLAN_MD) == [] and PF.experiment_code(PF.parse(PLAN_MD)) == "H23"


def test_new_long_missing_fields_blocks_render(tmp_path):
    row, out = _long_dir(tmp_path)
    ok, note = HBR.render_one(row, out, "draft")
    assert ok is False and "#672" in note and "bằng chứng cầu" in note and "--skip-plan-fields" in note
    assert list(out.iterdir()) == []                                              # dừng trước khi ghi bất cứ gì


def test_partial_fields_lists_only_missing(tmp_path):
    row, out = _long_dir(tmp_path, plan_fields={"dang": "kể chuyện", "khuon": "  ", "cum_cau": 3})
    (out.parent / "research" / "L_moi").mkdir(parents=True)
    (out.parent / "research" / "L_moi" / "plan.md").write_text("lăng kính: gần gũi\n", encoding="utf-8")
    assert PF.problems(row, out) == ["khuôn", "cụm cầu", "bằng chứng cầu"]


def test_plan_md_or_row_fields_pass(tmp_path):
    row, out = _long_dir(tmp_path)
    md = out.parent / "research" / "L_moi" / "plan.md"
    md.parent.mkdir(parents=True)
    md.write_text(PLAN_MD, encoding="utf-8")
    assert PF.block_reason(row, out) is None
    row2, out2 = _long_dir(tmp_path / "b", plan_fields=ROW_FIELDS)
    assert PF.block_reason(row2, out2) is None
    ok, note = HBR.render_one(row2, out2, "draft", allow_lint_fail=True)
    assert "#672" not in note


def test_skip_reason_passes_and_empty_reason_errors(tmp_path, capsys):
    row, out = _long_dir(tmp_path)
    assert PF.block_reason(row, out, skip_reason="PO cho thử") is None
    assert "PO cho thử" in capsys.readouterr().out
    ok, note = HBR.render_one(row, out, "draft", allow_lint_fail=True, skip_plan_fields="PO cho thử")
    assert "#672" not in note
    with pytest.raises(ValueError):
        PF.clean_reason(" ")


def test_cli_empty_skip_reason_errors(tmp_path, monkeypatch):
    monkeypatch.setattr(sys, "argv", ["hf_batch_render.py", str(tmp_path), "--skip-plan-fields", ""])
    with pytest.raises(SystemExit) as e:
        HBR.main()
    assert e.value.code == 2


def test_legacy_a3_c3_exempt(tmp_path):
    legacy = PF.legacy_ids()
    assert {"L_bw_c3_capcodoc", "L_bw_a3_giadinh"} <= legacy
    assert all(isinstance(x, str) for x in json.loads(PF.LEGACY.read_text(encoding="utf-8")))   # chỉ id, không số liệu
    for rid in ("L_bw_c3_capcodoc", "L_bw_a3_giadinh"):
        row, out = _long_dir(tmp_path / rid, rid=rid)
        assert PF.problems(row, out) == [] and "legacy" in PF.exempt_reason(row, out)
        ok, note = HBR.render_one(row, out, "draft", allow_lint_fail=True)
        assert "#672" not in note


def test_rendered_or_uploaded_exempt(tmp_path):
    row, out = _long_dir(tmp_path / "a")
    (out / "L_moi.mp4").write_bytes(b"v")
    assert "mp4" in PF.exempt_reason(row, out)
    row, out = _long_dir(tmp_path / "b")
    (out.parent / "uploaded.json").write_text(json.dumps({"L_moi": "vid"}), encoding="utf-8")
    assert "uploaded.json" in PF.exempt_reason(row, out)
    (out.parent / "uploaded.json").write_text("{hỏng", encoding="utf-8")
    assert PF.exempt_reason(row, out) is None


def test_gate_only_for_fs_bud_long_from_a_plan_dir(tmp_path):
    row, out = _long_dir(tmp_path)
    assert PF.problems(dict(row, lane="tuoi"), out) == []                          # Short
    assert PF.problems(dict(row, series="vsd"), out) == []
    assert PF.problems(row, tmp_path / "khong_co_plan" / "out") == []               # row lẻ, không thuộc thư mục plan
    assert PF.problems(dict(row, series="bud"), out) == list(PF.FIELDS)


def test_plan_fields_do_not_change_render_keys(tmp_path):
    row = {"id": "L_moi", "lane": "long", "series": "fs",
           "script": ["**Chương 1**", "Câu một.", "**Chương 2**", "Câu hai.", "Câu ba."], "style": "inkwash_long",
           "media": {"4": {"kind": "image", "query": "cảnh núi"}}, "visuals": {}}
    segs = [{"start": 0, "end": 1}, {"start": 1, "end": 4}, {"start": 5, "end": 6}, {"start": 6, "end": 8}, {"start": 8, "end": 10}]
    key = lambda r: HBR.chapter_key(r, 2, 5, 5, 10, "looks", segments=segs, chapter_base=1)  # noqa: E731
    sig = HBR._engine_sig()
    base = key(row)
    with_fields = dict(row, plan_fields=ROW_FIELDS)
    frozen = json.dumps(with_fields, sort_keys=True, ensure_ascii=False)
    (tmp_path / "long" / "out").mkdir(parents=True)
    (tmp_path / "long" / "plan_x.json").write_text(json.dumps([row]), encoding="utf-8")
    assert PF.block_reason(with_fields, tmp_path / "long" / "out") is None
    assert PF.block_reason(row, tmp_path / "long" / "out")
    assert key(with_fields) == base == key(row) and HBR._engine_sig() == sig
    assert json.dumps(with_fields, sort_keys=True, ensure_ascii=False) == frozen     # cổng không sửa row


def test_make_long_legacy_unions_and_pins(tmp_path):
    d = tmp_path / "long"
    d.mkdir()
    (d / "plan_a.json").write_text(json.dumps([{"id": "L_a"}, {"id": ""}, "rác", {"title": "không id"}]), encoding="utf-8")
    (d / "plan_hong.json").write_text("{", encoding="utf-8")
    out = tmp_path / "legacy.json"
    out.write_text(json.dumps(["L_cu"]), encoding="utf-8")
    assert make_long_legacy.main(["--long-dir", str(d), "--out", str(out)]) == 0
    assert json.loads(out.read_text(encoding="utf-8")) == ["L_a", "L_bw_a3_giadinh", "L_bw_c3_capcodoc", "L_cu"]
    assert make_long_legacy.main(["--long-dir", str(tmp_path / "trống"), "--out", str(out)]) == 0   # không làm rớt id cũ
    assert "L_a" in PF.legacy_ids(out)


# ---------- sửa sau review ----------

def test_record_video_id_goes_to_newest_matching_line(tmp_path):
    f = tmp_path / "predictions.jsonl"
    f.write_text("\n".join([_line("L_new", why="cũ"), _line("khac"), _line("L_new", why="mới"),
                            _line("L_new", pred={"views_7d": "hỏng"})]) + "\n", encoding="utf-8")
    assert PG.record_video_id("L_new", "vidAAA", f) is True
    rows = [d for _, d in PG.rows(f)]
    assert [(d["why"], d.get("video_id")) for d in rows[:3]] == [("cũ", None), ("giả thuyết thử", None), ("mới", "vidAAA")]
    assert "video_id" not in rows[3]                                     # dòng không hợp lệ không nhận video_id
    assert PG.record_video_id("L_new", "vidBBB", f) is False            # dòng mới nhất đã có -> không gắn vào dòng cũ
    assert [d.get("video_id") for _, d in PG.rows(f)][0] is None


def test_record_video_id_reads_once_under_lock(tmp_path, monkeypatch):
    import fcntl
    f = tmp_path / "predictions.jsonl"
    f.write_text(_line("L_new") + "\n", encoding="utf-8")
    reads, locks = [], []
    real_read, real_flock = Path.read_text, fcntl.flock
    monkeypatch.setattr(Path, "read_text", lambda self, *a, **k: (reads.append(self.name), real_read(self, *a, **k))[1])
    monkeypatch.setattr(PG.fcntl, "flock", lambda fh, op: (locks.append(op), real_flock(fh, op))[1])
    assert PG.record_video_id("L_new", "vid", f) is True
    assert reads.count("predictions.jsonl") == 1
    assert locks == [fcntl.LOCK_EX, fcntl.LOCK_UN] and (tmp_path / "predictions.jsonl.lock").exists()


def test_non_string_keys_are_ignored_not_fatal(tmp_path):
    f = tmp_path / "predictions.jsonl"
    f.write_text(json.dumps({"topic": ["L_new"], "video": {"a": 1}, "slug": 7, "check": "2026-12-10",
                             "pred": {"views_7d": [1, 2]}}) + "\n" + _line("L_new") + "\n", encoding="utf-8")
    assert PG.problems("L_new", f) == [] and PG.problems("L_x", f)
    assert PG.record_video_id("L_new", "vid", f) is True
    rows = [d for _, d in PG.rows(f)]
    assert PG.row_key(rows[0]) is None and "video_id" not in rows[0]
    res = SP.score([dict(rows[0], video_id=["x"]), rows[1]], date(2026, 12, 12), _metrics(tmp_path, vid=150), {})
    assert [(x["key"], x["status"]) for x in res] == [("?", "không chấm được"), ("L_new", "trong khoảng")]
    out = tmp_path / "scored.jsonl"
    out.write_text(json.dumps({"key": ["x"], "horizon": "views_7d"}) + "\n", encoding="utf-8")
    assert SP.write_scored(out, res) == 1 and [d["key"] for _, d in PG.rows(out)] == ["L_new"]


@pytest.mark.parametrize("bad", ["[-100, -10]", "[-1, 5]", "[-Infinity, Infinity]", "[1, Infinity]", "[NaN, NaN]",
                                 "[true, 2]", "[5, 1]", "[1]", '"1-2"'])
def test_view_range_must_be_finite_non_negative(tmp_path, bad):
    f = tmp_path / "predictions.jsonl"
    f.write_text('{"topic":"L_new","check":"2026-12-10","pred":{"views_7d":%s}}\n' % bad, encoding="utf-8")
    assert any("views_7d" in x for x in PG.problems("L_new", f))
    assert PG.view_range({"views_7d": [0, 0]}) == (0.0, 0.0) and PG.view_range({"views_7d": [1.5, 20]}) == (1.5, 20.0)


def test_blank_channel_falls_back_to_any_metrics_file(tmp_path):
    for ch in ("   ", "", None, 7):
        x = _score(tmp_path, [json.loads(_line("a", video_id="va", channel=ch))], va=150)[0]
        assert x["status"] == "trong khoảng", ch
    assert _score(tmp_path, [json.loads(_line("a", video_id="va", channel=" fs "))], va=150)[0]["status"] == "trong khoảng"


def test_write_scored_and_legacy_are_atomic(tmp_path, monkeypatch):
    out = tmp_path / "ops" / "scored.jsonl"
    res = _score(tmp_path, [json.loads(_line("a", video_id="va"))], va=150)
    assert SP.write_scored(out, res) == 1
    good = out.read_text(encoding="utf-8")
    legacy = tmp_path / "legacy.json"
    legacy.write_text(json.dumps(["L_cu"]), encoding="utf-8")
    res_b = _score(tmp_path, [json.loads(_line("b", video_id="va"))], va=150)

    def boom(src, dst):
        raise OSError("ngắt giữa chừng")
    monkeypatch.setattr(PG.os, "replace", boom)
    with pytest.raises(OSError):
        SP.write_scored(out, res_b)
    with pytest.raises(OSError):
        make_long_legacy.main(["--long-dir", str(tmp_path / "trống"), "--out", str(legacy)])
    assert out.read_text(encoding="utf-8") == good and json.loads(legacy.read_text(encoding="utf-8")) == ["L_cu"]
    assert not list(out.parent.glob("*.tmp")) and not list(tmp_path.glob("*.tmp"))


def test_plan_fields_main(tmp_path, capsys):
    assert PF.main([]) == 2
    row, out = _long_dir(tmp_path)
    d = out.parent
    (d / "plan_0_hong.json").write_text("{hỏng", encoding="utf-8")       # file hỏng / không phải list không chặn CLI
    (d / "plan_1_dict.json").write_text(json.dumps({"id": "L_moi"}), encoding="utf-8")
    capsys.readouterr()
    assert PF.main(["L_moi", str(d)]) == 1
    io = capsys.readouterr()
    assert "thiếu dạng" in io.out and "plan_0_hong.json" in io.err
    assert PF.main(["khong_co", str(d)]) == 1 and "không thấy" in capsys.readouterr().out
    (d / "research" / "L_moi").mkdir(parents=True)
    (d / "research" / "L_moi" / "plan.md").write_text(PLAN_MD, encoding="utf-8")
    assert PF.main(["L_moi", str(d)]) == 0 and "plan đủ trường" in capsys.readouterr().out
    (d / "out" / "L_moi.mp4").write_bytes(b"v")
    (d / "research" / "L_moi" / "plan.md").write_text("", encoding="utf-8")
    assert PF.main(["L_moi", str(d)]) == 0 and "được miễn" in capsys.readouterr().out
