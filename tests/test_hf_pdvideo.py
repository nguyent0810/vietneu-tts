"""hf_pdvideo: tham chiếu, cửa giấy phép, đoạn cắt, dòng ghi công + nhánh media "pdvideo" của bridge. Không gọi mạng."""
import ast
import json
import re
import shutil
import sys
import types
from pathlib import Path

import pytest

import hf_pdvideo as P

ROOT = Path(__file__).resolve().parents[1]


def test_parse_ref_ba_nguon():
    assert P.parse_ref("commons:File:On_board_of_the_Tonkin.webm") == ("commons", "File:On board of the Tonkin.webm", None)
    assert P.parse_ref("commons:Scènes de rue - AI12911.webm") == ("commons", "File:Scènes de rue - AI12911.webm", None)
    assert P.parse_ref("ia:Tin-Minh-1918") == ("ia", "Tin-Minh-1918", None)
    assert P.parse_ref("ia:Tin-Minh-1918/01 Prologue 1918.mp4") == ("ia", "Tin-Minh-1918", "01 Prologue 1918.mp4")
    assert P.parse_ref("nasa:MAF_20230801_SupermoonTL") == ("nasa", "MAF_20230801_SupermoonTL", None)
    assert P.parse_ref("nasa:Artemis II at the pad Full Snow Moon 02012026")[0] == "nasa"


@pytest.mark.parametrize("bad", ["", "File:X.webm", "youtube:abc", "commons:File:Anh.jpg", "ia:bad id!", "commons:"])
def test_parse_ref_sai_dang_bi_chan(bad):
    with pytest.raises(ValueError):
        P.parse_ref(bad)


@pytest.mark.parametrize("url,label", [
    ("http://creativecommons.org/publicdomain/zero/1.0/", "CC0 1.0"),
    ("https://creativecommons.org/publicdomain/mark/1.0/", "Public Domain Mark 1.0"),
    ("http://creativecommons.org/licenses/by/3.0/", "CC BY 3.0"),
    ("https://creativecommons.org/licenses/by-sa/4.0/", "CC BY-SA 4.0"),
    ("http://creativecommons.org/licenses/by-nc/3.0/", ""),
    ("http://creativecommons.org/licenses/by-nd/4.0/", ""),
    ("http://creativecommons.org/licenses/by-nc-sa/2.0/", ""),
    ("", ""),
    ("https://example.org/terms", ""),
])
def test_licenseurl_ia_chi_nhan_pd_cc0_by_bysa(url, label):
    assert P.license_from_url(url) == label
    if label:
        assert P.ok_license(label)


def test_ok_license_dung_chung_cua_anh():
    for good in ("Public domain", "CC0", "CC BY-SA 4.0", "CC BY 3.0", "Public Domain Mark 1.0"):
        assert P.ok_license(good), good
    for bad in ("", "CC BY-NC 2.0", "CC BY-ND 4.0", "Fair use", "All rights reserved"):
        assert not P.ok_license(bad), bad


def test_ia_khong_tin_giay_phep_nguoi_tai_tu_khai():
    # "A Better Tomorrow" 1986 gắn CC BY 4.0 bởi người tải lên -> loại
    lic, why = P.ia_verdict({"identifier": "a-better-tomorrow", "licenseurl": "http://creativecommons.org/licenses/by/4.0/",
                             "collection": ["opensource_movies"], "year": "2026"})
    assert lic == "" and "tự khai" in why
    # PDM nhưng phim 1993 -> loại
    assert P.ia_verdict({"identifier": "x", "licenseurl": "http://creativecommons.org/publicdomain/mark/1.0/",
                         "collection": ["community"], "date": "1993"})[0] == ""
    # PDM + phát hành 1918 -> nhận (hết bảo hộ ở Mỹ)
    lic, why = P.ia_verdict({"identifier": "Tin-Minh-1918", "licenseurl": "https://creativecommons.org/publicdomain/mark/1.0/",
                             "collection": ["silent_films"], "date": "1918-12-30"})
    assert lic == "Public Domain Mark 1.0" and "1918" in why
    # Prelinger không licenseurl -> nhận; FedFlix/NARA -> nhận; NC -> loại kể cả trong bộ tin cậy
    assert P.ia_verdict({"identifier": "In_Siamese_Society", "collection": ["prelinger"]})[0].startswith("Public domain")
    assert P.ia_verdict({"identifier": "gov.archives.arc.12867", "collection": ["FedFlix", "usgovfilms"],
                         "licenseurl": "http://creativecommons.org/publicdomain/zero/1.0/"})[0] == "CC0 1.0"
    assert P.ia_verdict({"identifier": "p", "collection": ["prelinger"],
                         "licenseurl": "http://creativecommons.org/licenses/by-nc/3.0/"})[0] == ""
    assert P.ia_verdict({"identifier": "p", "collection": ["prelinger"], "rights": "All rights reserved"})[0] == ""


def test_doan_cat_toi_da_20_giay_va_khong_qua_cuoi_phim():
    assert P.clip_window(12, 15) == (12.0, 15.0)
    assert P.clip_window(-3, 60) == (0.0, P.MAX_DUR)
    assert P.clip_window(50, 15, total=55.2) == (50.0, 5.2)
    with pytest.raises(ValueError):
        P.clip_window(0, 0)
    with pytest.raises(ValueError):
        P.clip_window(60, 10, total=55)


def test_ghi_cong_va_ten_cache():
    m = {"src": "ia", "title": "Chang: A Drama of the Wilderness", "author": "Merian C. Cooper", "license": "Public Domain Mark 1.0"}
    assert P.credit_line(m) == "Chang: A Drama of the Wilderness — Merian C. Cooper, Public Domain Mark 1.0, Internet Archive"
    assert P.credit_line({"src": "nasa", "title": "Full Moon", "license": "Public domain (NASA)"}) == \
        "Full Moon — Public domain (NASA), NASA"
    mp4, js = P.cache_paths("commons:File:Scènes de rue - AI12911.webm", 12.0, 15.0, "cover")
    assert mp4.parent == P.CACHE and mp4.suffix == ".mp4" and js.suffix == ".json"
    assert "/" not in mp4.name and mp4.name.endswith("_12_15_cover.mp4")


def test_vf_dung_khung_1920x1080():
    for fit in P.FITS:
        vf = P.vf_for(fit)
        assert "1920" in vf and "1080" in vf and vf.endswith("format=yuv420p")
    with pytest.raises(ValueError, match="fit lạ"):
        P.fetch("commons:File:X.webm", fit="stretch")


# ---------------- bridge ----------------
def _bridge(tmp_path, fake_fetch):
    tree = ast.parse((ROOT / "hyperframes_bridge.py").read_text(encoding="utf-8"))
    names = {"resolve_media", "_short_credit", "HyperFramesError", "FORBIDDEN_TREATMENT"}
    keep = [n for n in tree.body
            if (isinstance(n, (ast.FunctionDef, ast.ClassDef)) and n.name in names)
            or (isinstance(n, ast.Assign) and any(getattr(t, "id", "") in names for t in n.targets))]
    ns: dict = {"__name__": "bridge", "Path": Path, "shutil": shutil, "HF_ASSETS": tmp_path / "assets"}
    exec(compile(ast.Module(body=keep, type_ignores=[]), "bridge", "exec"), ns)
    return ns


@pytest.fixture
def fake_pdvideo(tmp_path, monkeypatch):
    calls = []
    clip = tmp_path / "cache.mp4"
    clip.write_bytes(b"\x00" * 64)

    def fetch(ref, start=0, dur=15, fit="cover"):
        calls.append((ref, start, dur, fit))
        if "bad" in ref:
            raise ValueError(f"{ref}: giấy phép 'CC BY-NC 2.0' không dùng được")
        return clip, "Scènes de rue — Busy Léon, CC0, Wikimedia Commons"

    monkeypatch.setitem(sys.modules, "hf_pdvideo", types.SimpleNamespace(fetch=fetch))
    return calls


def test_bridge_pdvideo_tra_mp4_ref_ghi_cong(tmp_path, fake_pdvideo):
    ns = _bridge(tmp_path, None)
    spec = {"kind": "pdvideo", "ref": "commons:File:Scènes de rue - AI12911.webm", "start": 12, "dur": 15,
            "fit": "blur", "label": "TƯ LIỆU 1921"}
    local, q, credit, grade = ns["resolve_media"](spec, 7, "L_bud_1", "BUD", "landscape")
    assert local.name == "L_bud_1_s7.mp4" and local.is_file()
    assert q == spec["ref"] and credit.startswith("Scènes de rue") and grade == ""
    assert fake_pdvideo == [(spec["ref"], 12, 15, "blur")]
    assert ns["_short_credit"](credit, "pdvideo") == "Busy Léon, CC0 · Wikimedia Commons"


def test_bridge_pdvideo_giay_phep_hong_thanh_loi_cau(tmp_path, fake_pdvideo):
    ns = _bridge(tmp_path, None)
    with pytest.raises(ns["HyperFramesError"], match="câu 3"):
        ns["resolve_media"]({"kind": "pdvideo", "ref": "ia:bad"}, 3, "x", "BUD")


# ---------------- PR 2 (03/12): universal_newsreels, bằng chứng, catalog Lumière ----------------
def test_universal_newsreels_la_pd_co_can_cu():
    lic, why = P.ia_verdict({"identifier": "1965-04-12_Saigon", "collection": ["universal_newsreels"], "year": "1965"})
    assert lic == "Public domain" and "universal_newsreels" in why and "1976" in why
    # NC trong rights vẫn bị chặn trước
    assert P.ia_verdict({"identifier": "x", "collection": ["universal_newsreels"], "rights": "non-commercial"})[0] == ""


def test_ia_tu_khai_van_bi_chan():
    assert P.ia_verdict({"identifier": "kungfu-1984", "licenseurl": "http://creativecommons.org/publicdomain/mark/1.0/",
                         "collection": ["feature_films"], "year": "1984"})[0] == ""


def test_fetch_cache_cu_tra_credit_khong_evidence(tmp_path, monkeypatch):
    import json
    monkeypatch.setattr(P, "CACHE", tmp_path)
    dst, meta = P.cache_paths("commons:File:A.webm", 4, 9, "blur")
    dst.write_bytes(b"\0" * 20000)
    meta.write_text(json.dumps({"license": "Public domain", "credit": "A — Public domain, Wikimedia Commons"}))
    path, credit = P.fetch("commons:File:A.webm", 4, 9, "blur")
    assert credit == "A — Public domain, Wikimedia Commons" and credit.evidence is None


def test_evidence_pdvideo_commons_va_ia(tmp_path, monkeypatch):
    import hf_evidence as E
    monkeypatch.setattr(E, "SNAP_DIR", tmp_path / "snap")
    src = tmp_path / "src.webm"
    src.write_bytes(b"s" * 5000)
    dst = tmp_path / "out.mp4"
    dst.write_bytes(b"o" * 5000)
    m = {"ref": "commons:File:A.webm", "ref_asked": "commons:File:A.webm", "src": "commons", "title": "A", "author": "Lumière",
         "license": "Public domain", "page": "https://commons.wikimedia.org/wiki/File:A.webm", "original_url": "https://u/a.webm",
         "start": 4, "dur": 9, "fit": "blur", "risk": True, "credit_note": "from the film X (2025)", "credit": "A — Public domain"}
    ev = P._evidence(dict(m), m, src, dst)
    assert E.validate(ev) == [] and ev["file"]["source_sha256"] and ev["flags"]["risk"] == "from the film X (2025)"
    assert ev["cut"]["dur"] == 9 and "cut" in ev["modifications"] and ev["source"] == "pdvideo"
    ia = dict(m, src="ia", ref="ia:x/y.mp4", ref_asked="ia:x", license="Public domain", risk=False)
    row = dict(ia, basis="bộ universal_newsreels: Universal hiến 1976", license_url="https://archive.org/details/universal_newsreels")
    ev = P._evidence(row, ia, "https://archive.org/download/x/y.mp4", dst)     # m (sidecar) không có basis/license_url
    assert ev["licence"]["basis"].startswith("bộ universal_newsreels")
    assert ev["licence"]["url"] == "https://archive.org/details/universal_newsreels"
    assert ev["file"]["source_sha256"] is None and ev["file"]["local_sha256"] and E.validate(ev) == []
    assert ev["asset_id"] == "ia:x" and ev["flags"]["risk"] == ""


def test_pd_films_indochine_hop_le():
    import json
    items = json.loads((ROOT / "library/public_catalog/pd_films_indochine.json").read_text(encoding="utf-8"))
    from tools.long import rebalance_config as RC
    assert "library/public_catalog/pd_films_indochine.json" in RC.PUBLIC_CATALOGS
    assert len(items) >= 4
    for it in items:
        assert it["kind"] == "pdvideo" and it["profiles"] == ["fs"] and it["dur"] <= 10 and it["max_dur"] <= RC.PDVIDEO_CURATED_MAX_S
        assert P.parse_ref(it["ref"])[0] == "commons"
        assert it["fit"] in P.FITS
    flagged = [it for it in items if it["risk"]]
    assert flagged and all("1440" in it["note"] for it in flagged)       # bản trích phim 2025: liệt kê nhưng không tự dùng
    assert not any(re.search(r"opium|sapèque|sapeque", it["ref"], re.I) for it in items)


# ---------------- #278: fit "crop" cắt viền đen 4:3 nướng sẵn ----------------
def test_parse_cropdetect_takes_last_box():
    log = "[Parsed_cropdetect_0 @ 0x1] x1:240 crop=1440:1080:240:0\n...\n[Parsed_cropdetect_0 @ 0x1] crop=1436:1076:242:2\n"
    assert P.parse_cropdetect(log) == (1436, 1076, 242, 2)
    assert P.parse_cropdetect("nothing") is None


def test_choose_crop_pillarbox_union_and_noops():
    # 1920x1080 nguồn có hai dải đen bên (hình 4:3 ở giữa): lấy HỢP các mốc, không bao giờ cắt vào hình
    boxes = [(1440, 1080, 240, 0), (1436, 1080, 242, 0), None, (1440, 1076, 240, 2)]
    assert P.choose_crop(boxes, 1920, 1080) == (1440, 1080, 240, 0)
    assert P.choose_crop([(1920, 1080, 0, 0)], 1920, 1080) is None            # không có viền
    assert P.choose_crop([(1900, 1070, 10, 5)], 1920, 1080) is None            # viền < 2%: bỏ
    assert P.choose_crop([(300, 200, 100, 100)], 1920, 1080) is None          # còn < 40% diện tích: cảnh tối bị nhầm
    assert P.choose_crop([], 1920, 1080) is None and P.choose_crop([None], 0, 0) is None
    # letterbox: dải đen trên + dưới
    assert P.choose_crop([(1920, 800, 0, 140)], 1920, 1080) == (1920, 800, 0, 140)


def test_vf_for_crop_prefix_and_defaults_unchanged():
    assert P.vf_for("cover") == P.vf_for("crop") == P.vf_for("crop", None)    # không có viền: đúng như cover
    assert P.vf_for("blur") == P.vf_for("blur", None) and P.vf_for("pad").startswith("scale=")
    wide = P.vf_for("crop", (1920, 800, 0, 140))                              # còn ~2.4:1: phủ kín
    assert wide.startswith("crop=1920:800:0:140,scale=1920:1080:force_original_aspect_ratio=increase")
    boxy = P.vf_for("crop", (1440, 1080, 240, 0))                             # còn 4:3: đặt trọn hình trên nền mờ
    assert boxy.startswith("crop=1440:1080:240:0,split[a][b]") and boxy.endswith("format=yuv420p")


def test_fetch_crop_detects_once_and_records_box(tmp_path, monkeypatch):
    monkeypatch.setattr(P, "CACHE", tmp_path)
    row = {"ref": "commons:File:X.webm", "src": "commons", "license": "Public domain", "title": "T", "w": 1920, "h": 1080,
           "dur": 600, "media_url": "http://x/y.webm", "media_urls": ["http://x/y.webm"], "page": "p", "date": "1937"}
    monkeypatch.setattr(P, "info", lambda ref: dict(row))
    monkeypatch.setattr(P, "_download", lambda url, ref: tmp_path / "src.webm")
    seen = {}
    monkeypatch.setattr(P, "detect_borders", lambda src, s, d, sw, sh, net=(): seen.setdefault("box", (1440, 1080, 240, 0)))
    cmds = []

    def run(cmd, **kw):
        cmds.append(cmd)
        out = Path(cmd[-1])
        out.write_bytes(b"x" * 20_000)
        return type("R", (), {"returncode": 0, "stderr": ""})()
    monkeypatch.setattr(P.subprocess, "run", run)
    monkeypatch.setattr(P, "_evidence", lambda *a, **k: None)
    dst, _ = P.fetch("commons:File:X.webm", 0, 5, "crop")
    assert dst.name.endswith("_0_5_crop.mp4")
    vf = cmds[0][cmds[0].index("-vf") + 1]
    assert vf.startswith("crop=1440:1080:240:0,")
    meta = json.loads(dst.with_suffix(".json").read_text(encoding="utf-8"))
    assert meta["crop"] == [1440, 1080, 240, 0] and meta["fit"] == "crop"
    P.fetch("commons:File:X.webm", 0, 5, "crop")                               # cache: không chạy ffmpeg lần nữa
    assert len(cmds) == 1
