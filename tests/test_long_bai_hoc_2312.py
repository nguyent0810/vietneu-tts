"""Lỗi máy không báo, lộ khi soát tay 5 Long FS 23/12/2026."""
import hashlib
import inspect
import json
import re
import shutil
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

import hf_batch_render as HBR
import hf_voice as V
import hyperframes_bridge as HB
from tools.long import media_plan as M
from tools.long.scene_warnings import ledger_clipped, warnings

ROOT = Path(__file__).resolve().parents[1]
COMP = ROOT / "hyperframes_short" / "compositions"
SCRIPT = ["Người sinh năm 1984 và 1996 xem ở đây.", "Trước hết là tuổi Dần, rồi tới tuổi Ngọ.", "Sau cùng là tuổi Tuất."]


# ---------------- 1. dùng lại wav ----------------
def _render(tmp_path, monkeypatch, row):
    """render_one tới hết bước giọng; trả số lần gọi hf_voice."""
    calls = []

    def run(cmd, **kw):
        calls.append(cmd)
        return SimpleNamespace(returncode=1, stdout="", stderr="dừng ở bước giọng")
    monkeypatch.setattr(HBR.subprocess, "run", run)
    monkeypatch.setattr(HBR, "pick_bgm", lambda *a: (_ for _ in ()).throw(RuntimeError("đã qua bước giọng")))
    monkeypatch.setattr(HBR, "render_tts", lambda *a, **k: calls.append("render_tts") or False)
    try:
        HBR.render_one(row, tmp_path, "draft")
    except RuntimeError as exc:
        assert "đã qua bước giọng" in str(exc)
    return calls


def _row(**kw):
    return {"id": "t", "series": "bud", "lane": "niem", "day": "2026-11-20", "insight": "x", "novelty_ok": "test", "style": "ink",
            "script": ["Tâm ở đâu thì đời ở đó nhé bạn.", "Bạn giữ tâm mình ở đâu mỗi sáng?"], **kw}


def test_wav_cu_cua_long_duoc_ghep_lai_khi_hf_voice_doi_cach_xu_ly(tmp_path, monkeypatch):
    """Bản sửa cut_tail (#1008) không có tác dụng: lời không đổi nên wav còn tiếng thừa vẫn được dùng lại."""
    row = _row(tts={"voice": "Binh", "pause": .4})
    raw = "\n".join(row["script"]) + json.dumps(row["tts"], sort_keys=True)
    wav, stamp = tmp_path / "t.wav", tmp_path / "t.script.sha1"
    wav.write_bytes(b"cu"), stamp.write_text(hashlib.sha1(raw.encode()).hexdigest())          # khoá kiểu cũ: chưa có phiên bản xử lý
    assert len(_render(tmp_path, monkeypatch, row)) == 1
    wav.write_bytes(b"moi"), stamp.write_text(HBR.tts_digest(row["script"], row["tts"], True))
    assert _render(tmp_path, monkeypatch, row) == [] and wav.exists()                          # khoá đúng: dùng lại
    monkeypatch.setattr(V, "PROCESS_VERSION", "999")
    assert len(_render(tmp_path, monkeypatch, row)) == 1


def test_short_doc_mot_mach_giu_khoa_cu(tmp_path, monkeypatch):
    row = _row()
    (tmp_path / "t.wav").write_bytes(b"cu")
    (tmp_path / "t.script.sha1").write_text(hashlib.sha1(("\n".join(row["script"]) + "{}").encode()).hexdigest())
    monkeypatch.setattr(V, "PROCESS_VERSION", "999")
    assert _render(tmp_path, monkeypatch, row) == []


def test_doi_xu_ly_sau_cache_thi_phai_tang_phien_ban():
    code = "".join(inspect.getsource(f) for f in (V.default_pause, V._syllables, V.cut_tail, V.fade, V.level, V.pace_syllables, V.pace_medians, V.pace_ratio, V.pace_too_short,
                                                  V._reread_slow, V.synth))
    consts = [V.FADE_S, V.LEVEL_TARGET_DB, V.LEVEL_MAX_DB, V.TAIL_GAP_S, V.TAIL_BLOB_S, V.SYL_MIN_S, V._BREAKS.pattern, V.CHAPTER_FRAME_SAMPLES,
              V.PACE_MAX, V.PACE_BASE_S, V.PACE_EXTRA_S, V.PACE_MIN_LINES, V.PACE_RETRIES, V.PACE_FLOOR]
    got = V.PROCESS_VERSION, hashlib.sha1((code + repr(consts)).encode()).hexdigest()[:12]
    assert got == ("3", "62b59dd5598b"), "phần xử lý sau cache câu đã đổi: nếu tiếng ra khác thì tăng hf_voice.PROCESS_VERSION, rồi cập nhật mã ở đây"


def test_moc_cau_doi_thi_khoa_chuong_doi():
    row, seg = {"id": "t", "series": "bud", "style": "lacquer_long", "script": ["Một câu."]}, [{"start": 0.0, "end": 2.0, "s0": 0, "s1": 96000}]
    key = lambda s: HBR.chapter_key(row, 0, 1, 0.0, 3.0, "looks", segments=s, seg_total=3.0)  # noqa: E731
    assert key(seg) == key([dict(seg[0])]) != key([{**seg[0], "end": 1.5, "s1": 72000}])


# ---------------- 2–3. cảnh báo của media_plan check ----------------
def _warn(line, spec, media=None):
    return warnings({"script": SCRIPT, "visuals": {str(line): spec}, "media": media or {}}, dur=lambda s: 4.0)


@pytest.mark.parametrize("spec,giay", [
    ({"type": "compare", "left": {"at": 2, "title": "a"}, "right": {"at": 3, "title": "b"}}, None),
    ({"type": "compare", "left": {"at": 3, "title": "a"}, "right": {"at": 3, "title": "b"}}, 4.3),
    ({"type": "compare", "left": {"at": 2, "word": "Dần"}, "right": {"at": 3}}, 1.8),
    ({"type": "compare", "left": {"title": "a"}, "right": {"at": 3}}, None),                    # vế không có mốc hiện ngay
    ({"type": "list", "items": [{"text": "x", "at": 2, "word": "hết"}, {"text": "y", "at": 3}]}, None),
    ({"type": "list", "items": [{"text": "x", "at": 2, "word": "Ngọ"}, {"text": "y", "at": 3}]}, 3.6),
    ({"type": "list", "variant": "spotlight", "items": [{"text": "x", "at": 3}]}, None),
    ({"type": "studio", "device": "list_build", "items": [{"text": "x", "at": {"at": 3}}]}, 4.3),
    ({"type": "studio", "device": "list_build", "items": [{"text": "x", "at": 3}]}, 4.3),
    ({"type": "studio", "device": "list_build", "items": [{"text": "x", "at": "@Dần"}]}, 1.8),
    ({"type": "studio", "device": "list_build", "items": [{"text": "x"}, {"text": "y", "at": {"at": 3}}]}, None)])
def test_nen_trong_dau_canh(spec, giay):
    w = [x for x in _warn(2, spec) if x.startswith("NEN_TRONG")]
    assert ([re.search(r"~([\d.]+) giây", x)[1] for x in w] == [str(giay)]) if giay else not w


def test_years_timeline_tu_cho_theo_yr():
    for kind in ("years", "timeline"):
        w = _warn(1, {"type": kind, "items": [{"yr": 1984}, {"yr": "1996"}]})                  # `yr` là số vẫn phải chạy
        assert len(w) == 1 and "chờ từ “1984”" in w[0] and "tự chờ theo `yr`" in w[0]
        assert not _warn(1, {"type": kind, "items": [{"yr": "1984", "word": "người"}, {"yr": "1996"}]})
        assert not _warn(1, {"type": kind, "items": [{"yr": "2027"}]})                         # năm không có trong câu: hiện ngay đầu câu


def test_the_phu_len_anh_thi_khong_trong():
    spec = {"type": "list", "overlay": True, "items": [{"text": "x", "at": 3}]}
    assert _warn(2, spec) and not _warn(2, spec, {"2": {"path": "a.jpg"}})
    assert not _warn(2, spec, {"1": {"path": "a.jpg"}})                                        # ảnh câu 1 còn giữ dưới thẻ
    assert _warn(2, spec, {"1": {"path": "a.jpg", "hold": False}}) and not _warn(2, {**spec, "src": "a.jpg"})
    assert _warn(2, {"type": "years", "overlay": True, "items": [{"yr": "x", "at": 3}]}, {"1": {"path": "a.jpg"}})     # years không nhận overlay


def test_compare_kinetic_khong_doc_moc_hai_ve():
    spec = {"type": "compare", "left": {"at": 3}, "right": {"at": 3}}
    assert _warn(2, spec) and not _warn(2, {**spec, "preset": "contrast_split"})


def test_mot_canh_ghi_sai_khong_lam_mat_canh_bao_cac_canh_khac():
    sai = [{"type": "list", "items": [{"text": "x", "at": {"at": 3}}]}, {"type": "years", "items": [{"yr": "1", "at": {"at": 3}}]},
           {"type": "compare", "left": {"at": True}, "right": {"at": "mai"}}, {"type": "ledger", "cols": ["A"], "widths": [0], "rows": [{"cells": ["x" * 99]}]},
           {"type": "ledger", "widths": ["a"], "rows": [{"cells": ["x"]}]}, {"type": "list", "items": [{"text": "x", "at": 2, "offset": "nhanh"}]}]
    for x in sai:
        w = warnings({"script": SCRIPT, "visuals": {"1": x, "2": {"type": "list", "items": [{"text": "x", "at": "3"}]}}}, dur=lambda s: 4.0)
        assert [y for y in w if y.startswith("NEN_TRONG: câu 2")], x


def test_qua_nhieu_the_muc_dai_va_so_tran():
    assert any("6 thẻ" in x for x in _warn(1, {"type": "years", "items": [{"yr": "x"}] * 6})) and not _warn(1, {"type": "years", "items": [{"yr": "x", "word": "Người"}] * 5})
    muc = lambda n: {"type": "list", "items": [{"text": "a" * n}]}  # noqa: E731
    assert any("DAI_MUC" in x for x in _warn(1, muc(39))) and not _warn(1, muc(38))
    assert "sealAt=2" in _warn(1, {"type": "studio", "device": "source_card", "sealAt": 2})[0]
    for so in (2.5, 2.0):
        assert f"items[0].at={so}" in _warn(1, {"type": "studio", "device": "time_spine", "items": [{"yr": "1", "at": so}]})[0]


def test_ledger_cut_chu():
    rows = [["Tý", "Tam hợp với Thân và Thìn, tránh Ngọ", "Không"]] * 12
    spec = {"cols": ["TUỔI", "GHI", "HẠN"], "widths": [1, 1, 1], "rows": [{"cells": r} for r in rows]}
    assert ledger_clipped(spec)
    assert not ledger_clipped({**spec, "rows": [{"cells": ["Tý", "Thìn · Thân", "không"]}] * 12})
    vua = {"cols": ["A", "B"], "widths": [1, 1], "rows": [{"cells": ["Tý", "Thìn · Thân · Dậu · Ngọ · Hợi"]}] * 12}      # chữ to hơn thì cùng ô ấy cụt
    assert not ledger_clipped(vua) and ledger_clipped({**vua, "big": True})
    assert ledger_clipped({**spec, "rows": [{"cells": r} for r in rows[:3]], "widths": [5, 1, 5]}) and not ledger_clipped({"rows": []})


def test_check_in_canh_bao_nhung_khong_chan(monkeypatch, capsys):
    row = {"id": "L", "script": SCRIPT, "media": {}, "visuals": {"1": {"type": "list", "items": [{"text": "x", "at": 3}]}}}
    monkeypatch.setattr(M, "load", lambda pid: (None, row))
    for name, val in (("dark_clip_problems", ([], [])), ("fill_mix_report", ([], [])), ("load_shotlist", None), ("problems", []), ("opening_repeat_problems", [])):
        monkeypatch.setattr(M, name, lambda *a, _v=val, **k: _v)
    assert M.cmd_check("L", False) == 0 and "?? NEN_TRONG: câu 1 (list)" in capsys.readouterr().out


# ---------------- 4. con dấu ----------------
def test_css_long_khong_de_len_con_dau_cua_source_card():
    css, js = (COMP / "longform.css").read_text(encoding="utf-8"), (COMP / "longform.js").read_text(encoding="utf-8")
    own = {c for f in (ROOT / "hyperframes_short/studio/devices").glob("*.js") for c in re.findall(r"\.(sc-[a-z]+)\s*\{", f.read_text(encoding="utf-8"))}
    assert "sc-seal" in own
    assert not own & set(re.findall(r"^\.(sc-[a-z]+)\b", css, re.M)) - {"sc-src"}                # sc-src: chỉ cỡ chữ, xem dưới
    assert ".sc-chop {" in css and '"sc-chop"' in js and '"sc-seal"' not in js


# ---------------- 5. số trần trong mục của thiết bị studio ----------------
@pytest.mark.skipif(not shutil.which("node"), reason="cần node")
def test_at_so_nguyen_trong_muc_la_so_cau():
    js = (COMP / "longform.js").read_text(encoding="utf-8")
    cut = lambda a, b: js[js.index(a):js.index(b, js.index(a))]  # noqa: E731
    code = (cut("  const clean =", "\n") + "\n" + cut("  function when(", "  function drawOn(") + cut("  function hfsResolve(", "  visuals.studio =") + """
    const L = [1, 2, 3].map((i) => ({ sentence_id: i, start: i * 100, words: [{ w: "Tuổi", t: i * 100 }, { w: "**Dần,**", t: i * 100 + 5 }] }));
    const r = (n) => hfsResolve(n, { LINES: L }, L[0]);
    console.log(JSON.stringify([r({ items: [{ text: "a", at: 2 }, { text: "b", at: 3, word: "dần" }, { text: "c", at: 2, offset: 0 }] }).items.map((x) => x.at),
      r({ items: [{ text: "a", at: { at: 2, word: "Dần" } }, { text: "b", at: "@Dần" }, { text: "c", at: 1.5 }, { text: "d" }] }).items.map((x) => x.at)]));""")
    out = json.loads(subprocess.run(["node", "-e", code], capture_output=True, text=True, check=True).stdout)
    assert out == [[200.3, 305, 200], [205, 105, 1.5, None]]                                     # hàng hai: các cách ghi cũ, không đổi


def test_bridge_giu_canh_toi_cau_cua_muc_cuoi():
    spec = {"type": "studio", "device": "list_build", "items": [{"text": "a", "at": 1}, {"text": "b", "at": 3}]}
    lines = [{"sentence_id": i} for i in (1, 2, 3, 4)]
    HB.apply_visuals(lines, {"1": spec}, {})
    assert [bool(x.get("visual") or x.get("visual_cont")) for x in lines] == [True, True, True, False]
    assert HB._studio_ats({"items": [{"at": {"at": 2, "word": "x"}}, {"at": 2.5}, {"at": True}, {"at": {"at": True}}], "sealAt": 9}) == [2]


def test_bang_xl_nhac_o_dai_dau_cot_dai_va_qua_nhieu_dong():
    from tools.long.scene_warnings import ledger_clipped
    b = lambda rows, cols=("TUỔI", "KIM LÂU", "HOANG ỐC"), w=(1.5, 1.2, 1.4): {"type": "ledger", "size": "xl", "cols": list(cols), "widths": list(w), "rows": [{"at": 1, "cells": list(r)} for r in rows]}  # noqa: E731
    ngan = ("Bính Thân 1956 · 72", "không phạm", "Tam Địa Sát · xấu")
    dai = "một câu rất dài không ai đọc kịp trên điện thoại"
    assert ledger_clipped(b([ngan])) == [] == ledger_clipped(b([ngan], w=())) == ledger_clipped({"type": "ledger", "size": "xl", "rows": [{"cells": ["a", "b"]}]})
    assert ledger_clipped(b([ngan, ("Đinh Dậu", dai, "tốt")])) == [dai]
    assert ledger_clipped(b([("a", "b", "c", "d")], w=(1, 1, 0))) == []                                 # thừa ô, độ rộng 0: không vỡ
    assert ledger_clipped(b([("1", "–", "–", "–")] * 12, ("THÁNG VÀ MÙNG MỘT ÂM LỊCH", "A", "B", "C"), (1, 1, 1, 1))) == ["THÁNG VÀ MÙNG MỘT ÂM LỊCH"]
    assert "24 dòng" in ledger_clipped(b([ngan] * 24))


def test_bang_xl_hai_ben_dung_cung_bang_be_rong_chu():
    """longform.js và scene_warnings cùng ước bề rộng: lệch nhau thì cảnh báo nói một đằng, hình cắt một nẻo."""
    import re
    js = (Path(__file__).resolve().parents[1] / "hyperframes_short/compositions/longform.js").read_text(encoding="utf-8")
    so = lambda s: sorted(re.findall(r"\d?\.\d+", s))  # noqa: E731
    py = (Path(__file__).resolve().parents[1] / "tools/long/scene_warnings.py").read_text(encoding="utf-8")
    assert so(re.search(r"const xlEm = .*", js).group(0)) == so(re.search(r"return sum\(\.27.*?in text\)", py, re.S).group(0)) != []
