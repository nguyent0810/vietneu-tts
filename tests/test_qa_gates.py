"""PO 28/11: cổng phải CHẶN thật — lỗi mở đầu O1–O5, khung trống, đăng khi chưa duyệt QA."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

import hf_batch_render as HBR
from tools.long import qa_gate as Q


def test_pacing_blockers_include_opening_gate_errors():
    bad = ["O1: câu 1 (giây 0) không có hình", "O3: 0–40s chỉ có 4 hình khác nhau",
           "cảnh đứng 30s từ câu 9 (> 25s)", "120s đầu: câu 3 tĩnh 9s", "visual_mix: quá nhiều chữ",
           "O2: 0–40s có chữ trên nền trống 3.0s", "O5: media câu 2 dùng ảnh ref"]
    got = HBR.pacing_blockers({}, bad)
    assert got == [bad[0], bad[1], bad[3], bad[4], bad[5], bad[6]]
    assert HBR.pacing_blockers({"pacing": "strict"}, bad) == bad
    assert HBR.pacing_blockers({}, ["O4: từ khoá (cảnh báo)", "O6: lời meta"]) == []


def test_blank_runs_ignore_single_frames_and_edges():
    fps = 2
    stds = [40.0] * 40
    stds[10] = 1.0                      # một mẫu lẻ (chuyển cảnh) -> bỏ qua
    stds[20:24] = [0.5] * 4             # 2 s khung đặc -> lỗi
    stds[0] = stds[39] = 0.0            # fade mép
    runs = Q.blank_runs(stds, fps=fps, total=20.0)
    assert runs == [{"start": 10.0, "end": 12.0}]


def _make_mp4(path: Path, black_mid: bool) -> None:
    src = "testsrc=size=320x180:rate=10:duration=2"
    mid = "color=c=black:size=320x180:rate=10:duration=2" if black_mid else src
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", src, "-f", "lavfi", "-i", mid,
                    "-f", "lavfi", "-i", src, "-filter_complex", "[0:v][1:v][2:v]concat=n=3:v=1:a=0",
                    "-pix_fmt", "yuv420p", str(path)], check=True)


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="cần ffmpeg")
def test_run_approve_and_upload_gate(tmp_path, monkeypatch):
    data = tmp_path / "long"
    (data / "out").mkdir(parents=True)
    monkeypatch.setattr(Q, "DATA", data)
    monkeypatch.setattr(Q, "ROOT", tmp_path)
    monkeypatch.setattr(Q, "plan_issues", lambda pid: [])
    mp4 = data / "out" / "L_x.mp4"
    # 17/12: cổng tràn chữ bắt buộc đọc render.json (bridge đo trước render)
    (data / "out" / "L_x.render.json").write_text(
        json.dumps({"ok": True, "overflow": {"ok": True, "checked": True, "samples": 4, "errors": [], "fit": []}}), encoding="utf-8")

    _make_mp4(mp4, black_mid=True)
    rep = Q.run("L_x")
    assert rep["status"] == "fail" and rep["blank"], rep
    with pytest.raises(SystemExit):
        Q.approve("L_x")
    assert "chưa duyệt" in Q.upload_block_reason("L_x", mp4)

    _make_mp4(mp4, black_mid=False)
    assert "khác bản" in Q.upload_block_reason("L_x", mp4) or "chưa duyệt" in Q.upload_block_reason("L_x", mp4)
    rep = Q.run("L_x")
    assert rep["status"] == "pending_review" and (data / "out" / "L_x.qa_sheet.jpg").exists()
    assert "chưa duyệt" in Q.upload_block_reason("L_x", mp4)
    Q.approve("L_x")
    assert Q.upload_block_reason("L_x", mp4) is None

    mp4.write_bytes(mp4.read_bytes() + b"\0")     # render lại -> phải duyệt lại
    assert "khác bản" in Q.upload_block_reason("L_x", mp4)


def test_upload_gate_without_qa_file(tmp_path, monkeypatch):
    monkeypatch.setattr(Q, "DATA", tmp_path)
    (tmp_path / "out").mkdir()
    assert "chưa có cổng QA" in Q.upload_block_reason("L_none", tmp_path / "out" / "L_none.mp4")


def test_plan_issues_flags_junk(tmp_path, monkeypatch):
    monkeypatch.setattr(Q, "DATA", tmp_path)
    row = {"id": "L_j", "script": ["**Chương một**", "Câu thường."], "visuals": {"1": {"type": "ask"}}}
    (tmp_path / "plan_L_j.json").write_text(json.dumps([row]), encoding="utf-8")
    assert any("visual_vun" in x for x in Q.plan_issues("L_j"))


def _upload_long_run(monkeypatch, tmp_path, row, qa_reason, qa_skip=None):
    import argparse
    from datetime import datetime, timedelta, timezone
    from types import SimpleNamespace
    import hf_coverage
    import seo_check
    from tools.publish import upload_long as U
    here = tmp_path / "plans"
    (here / "out").mkdir(parents=True)
    (here / "thumbs").mkdir()
    (here / "thumbs" / "t.jpg").write_bytes(b"x")
    (here / "out" / f"{row['id']}.mp4").write_bytes(b"v")
    row = dict(row, day=(datetime.now(timezone.utc) + timedelta(days=2)).date().isoformat(), slot="12:00",
               title="Tiêu đề", tags=["t"], thumbnail="t.jpg", series="fs", script=["Lời."])
    (here / "plan_x.json").write_text(json.dumps([row]), encoding="utf-8")
    monkeypatch.setattr(U, "HERE", here)
    monkeypatch.setattr(U, "OUT", here / "out")
    monkeypatch.setattr(U, "LEDGER", here / "uploaded.json")
    monkeypatch.setattr(U, "PREDICTIONS", here / "ops" / "predictions.jsonl")
    monkeypatch.setattr(argparse.ArgumentParser, "parse_args", lambda *a, **k: SimpleNamespace(
        confirm=True, only=None, playlist=False, seo_ok=True, show=False, qa_skip=qa_skip,
        no_prediction="test cổng QA, không xét cổng dự đoán"))
    monkeypatch.setattr(hf_coverage, "occupied_slots", lambda *a: set())
    monkeypatch.setattr(seo_check, "check_row", lambda *a: [])
    monkeypatch.setattr(Q, "upload_block_reason", lambda *a: qa_reason)
    calls = []
    monkeypatch.setattr(U, "upload_video", lambda *a, **k: calls.append(a) or {"id": "vid"})
    for name in ("upload_thumbnail", "add_playlists"):
        if hasattr(U, name):
            monkeypatch.setattr(U, name, lambda *a, **k: None)
    monkeypatch.setattr(U, "description", lambda r: "mô tả")
    monkeypatch.setattr(U, "chapters", lambda *a: ["0:00 Mở đầu"])
    monkeypatch.setattr(U, "credits", lambda *a, **k: "")
    monkeypatch.setattr(U, "music_line", lambda *a: "")
    U.main()
    return calls


def test_upload_long_stops_without_qa(monkeypatch, tmp_path, capsys):
    calls = _upload_long_run(monkeypatch, tmp_path, {"id": "L_q"}, "cổng QA chưa duyệt")
    assert calls == [] and "cổng QA chưa duyệt" in capsys.readouterr().out


def test_upload_long_stops_on_ai_media_without_flag(monkeypatch, tmp_path, capsys):
    row = {"id": "L_ai", "media": {"1": {"kind": "local", "path": "output/cl_staging/long/research/ai_media/x/ai_01.png"}}}
    calls = _upload_long_run(monkeypatch, tmp_path, row, None)
    assert calls == [] and "ai_faces" in capsys.readouterr().out


def test_upload_long_qa_skip_allows_upload(monkeypatch, tmp_path, capsys):
    calls = _upload_long_run(monkeypatch, tmp_path, {"id": "L_s"}, "cổng QA chưa duyệt", qa_skip="PO cho đăng gấp")
    assert len(calls) == 1 and "BỎ QUA cổng QA" in capsys.readouterr().out


def test_blank_runs_end_edge_excluded():
    assert Q.blank_runs([40.0] * 38 + [0.0] * 2, fps=2, total=20.0) == []   # 1 s fade cuối: bỏ
    # mẫu t=19.0 thuộc giây mép cuối -> không tính; 18.0–19.0 vẫn là khung đặc trong thân video
    assert Q.blank_runs([40.0] * 36 + [0.0] * 4, fps=2, total=20.0) == [{"start": 18.0, "end": 19.0}]


def test_find_row_in_grouped_plan(tmp_path, monkeypatch):
    monkeypatch.setattr(Q, "DATA", tmp_path)
    (tmp_path / "plan_long_w40.json").write_text(json.dumps([{"id": "L_a"}, {"id": "L_b", "x": 1}]), encoding="utf-8")
    assert Q.find_row("L_b") == {"id": "L_b", "x": 1}
    (tmp_path / "plan_L_b.json").write_text(json.dumps([{"id": "L_khac"}]), encoding="utf-8")
    assert Q.find_row("L_b") == {"id": "L_b", "x": 1}      # file trực tiếp không chứa id -> vẫn quét plan gom
    assert any("plan_khong_thay" in x for x in Q.plan_issues("L_zz"))


def test_upload_gate_missing_mp4(tmp_path, monkeypatch):
    monkeypatch.setattr(Q, "DATA", tmp_path)
    (tmp_path / "out").mkdir()
    (tmp_path / "out" / "L_m.qa_gate.json").write_text(json.dumps({"approved": True, "mp4_sha256": "x"}), encoding="utf-8")
    assert "không thấy file mp4" in Q.upload_block_reason("L_m", tmp_path / "out" / "L_m.mp4")


def test_blank_allowance_needs_reason_and_is_capped():
    assert Q.blank_allowance(None) == 0.0
    assert Q.blank_allowance({"qa_blank_ok": {"max_s": 2.5}}) == 0.0            # thiếu lý do -> chặn như cũ
    assert Q.blank_allowance({"qa_blank_ok": {"max_s": "x", "why": "nghỉ"}}) == 0.0
    assert Q.blank_allowance({"qa_blank_ok": {"max_s": 2.5, "why": "nghỉ giữa chương"}}) == 2.5
    assert Q.blank_allowance({"qa_blank_ok": {"max_s": 30, "why": "nghỉ"}}) == Q.BLANK_OK_MAX_S
    for bad in ({"max_s": 2, "why": "   "}, {"max_s": 2, "why": 5}, {"max_s": True, "why": "nghỉ"},
                {"max_s": "2.5", "why": "nghỉ"}, {"max_s": float("nan"), "why": "nghỉ"}, {"max_s": -1, "why": "nghỉ"},
                {"max_s": 0, "why": "nghỉ"}, "x"):
        assert Q.blank_allowance({"qa_blank_ok": bad}) == 0.0, bad
    assert Q.blank_allowance({"qa_blank_ok": {"max_s": float("inf"), "why": "nghỉ"}}) == Q.BLANK_OK_MAX_S


def test_plan_digest_unchanged_without_blank_ok_and_tracks_it(monkeypatch):
    row = {"id": "L_x", "script": ["a"], "title": "t"}
    monkeypatch.setattr(Q, "find_row", lambda pid: row)
    base = Q.plan_digest("L_x")
    row["qa_blank_ok"] = {"max_s": 2, "why": "nghỉ"}
    with_ok = Q.plan_digest("L_x")
    row["qa_blank_ok"] = {"max_s": 3, "why": "nghỉ"}
    assert len({base, with_ok, Q.plan_digest("L_x")}) == 3
    row.pop("qa_blank_ok")
    assert Q.plan_digest("L_x") == base


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="cần ffmpeg")
def test_run_short_blank_allowed_only_when_plan_declares(tmp_path, monkeypatch):
    data = tmp_path / "long"
    (data / "out").mkdir(parents=True)
    monkeypatch.setattr(Q, "DATA", data)
    monkeypatch.setattr(Q, "ROOT", tmp_path)
    monkeypatch.setattr(Q, "plan_issues", lambda pid: [])
    mp4 = data / "out" / "L_x.mp4"
    (data / "out" / "L_x.render.json").write_text(   # cổng tràn chữ (17/12) đạt -> chỉ còn khoảng đen quyết định
        json.dumps({"ok": True, "overflow": {"ok": True, "checked": True, "samples": 4, "errors": [], "fit": []}}), encoding="utf-8")
    _make_mp4(mp4, black_mid=True)          # khoảng đen ~2 s giữa video
    monkeypatch.setattr(Q, "find_row", lambda pid: {"id": pid})
    assert Q.run("L_x")["status"] == "fail"
    monkeypatch.setattr(Q, "find_row", lambda pid: {"id": pid, "qa_blank_ok": {"max_s": 1.0, "why": "nghỉ"}})
    assert Q.run("L_x")["status"] == "fail"                     # đen dài hơn max_s vẫn chặn
    monkeypatch.setattr(Q, "find_row", lambda pid: {"id": pid, "qa_blank_ok": {"max_s": 3, "why": "nghỉ giữa chương"}})
    monkeypatch.setattr(Q, "find_row", lambda pid: {"id": pid, "qa_blank_ok": {"max_s": 3, "why": "  "}})
    assert Q.run("L_x")["status"] == "fail"                     # lý do rỗng -> chặn
    row = {"id": "L_x", "qa_blank_ok": {"max_s": 3, "why": "nghỉ giữa chương"}}
    monkeypatch.setattr(Q, "find_row", lambda pid: row)
    rep = Q.run("L_x")
    assert rep["status"] == "pending_review" and rep["blank_ok"] and not rep["issues"]
    assert rep["blank_allow"] == {"max_s": 3.0, "why": "nghỉ giữa chương"}
    assert "chưa duyệt" in Q.upload_block_reason("L_x", mp4)
    Q.approve("L_x")
    assert Q.upload_block_reason("L_x", mp4) is None
    row["qa_blank_ok"] = {"max_s": 3, "why": "đổi lý do"}      # sửa khai báo sau QA -> phải chạy lại
    assert "plan" in (Q.upload_block_reason("L_x", mp4) or "")
