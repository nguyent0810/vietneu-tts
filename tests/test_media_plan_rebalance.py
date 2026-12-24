"""media_plan khi shotlist đã cân lại (thiết kế 02/12 §4–§5): fill gắn nguồn thay, clip dự phòng, check chặn lách cổng.
Không mạng: Pexels chỉ là spec (tải lúc render), bảo tàng/Commons/pdvideo qua PUBLIC_RESOLVER giả, pano/tách lớp giả."""
import json
import random
from pathlib import Path

import pytest
from PIL import Image

import long_script_lint  # noqa: F401  (nạp bản repo trước khi đổi ROOT)
from tools.long import media_plan as M
from tools.long import shotlist as S

KEY = "fs_r"
PID = "L_fs_r"
REL = f"output/cl_staging/long/research/ai_media/{KEY}/"
WORDS = " ".join(["chữ"] * 20)


def noise(p: Path, seed, size=(48, 27)):
    rnd = random.Random(str(seed))
    im = Image.new("RGB", size)
    im.putdata([(rnd.randrange(256), rnd.randrange(256), rnd.randrange(256)) for _ in range(size[0] * size[1])])
    im.save(p)
    return p


@pytest.fixture
def repo(tmp_path, monkeypatch):
    data = tmp_path / "output/cl_staging/long"
    grok = tmp_path / "output/cl_staging/grokbot"
    (data / "research/ai_media" / KEY).mkdir(parents=True)
    (data / "shotlist").mkdir(parents=True)
    (grok / KEY).mkdir(parents=True)
    monkeypatch.setattr(M, "ROOT", tmp_path)
    monkeypatch.setattr(M, "DATA", data)
    monkeypatch.setattr(M, "GROK", grok)
    monkeypatch.setattr(M, "PUBLIC_RESOLVER", lambda *a, **k: None)
    monkeypatch.setattr(M, "DEPTH_READY", lambda p: False)
    monkeypatch.setattr(M, "FRAMES", lambda p: None)
    monkeypatch.setenv("SOURCE_CAPACITY", str(tmp_path / "source_capacity.json"))
    blk = tmp_path / "media_blocklist.json"   # cô lập khỏi library/media_blocklist.json thật (dữ liệu QA thêm dần)
    blk.write_text('{"entries": []}', encoding="utf-8")
    monkeypatch.setenv("MEDIA_BLOCKLIST", str(blk))
    return tmp_path


def script(n=30):
    return [f"Câu {i} {WORDS}." for i in range(1, n + 1)]


def beat(b, role="CHAR", src="ai", **kw):
    return {"b": b, "lines": [b], "role": role, "source": src, "hold_s": S.est_duration(f"Câu {b} {WORDS}."),
            "cast": [], "fact_terms": [], "transition_in": "cut", "role_reason": "", **kw}


def write(repo, beats, rebalanced=True, media=None, extra=None):
    scr = script()
    sl = {"id": PID, "version": 2 if rebalanced else 1, "script_sha1": S.sha1_lines(scr), "factpack_sha1": "0" * 40,
          "bible": {"world": "", "world_en": "", "cast": {}, "props": [], "palette": {}, "negative": [], "motifs": [], "llm_todo": []},
          "beats": beats, "warnings": []}
    sl["quota"] = S.quota(beats)
    if rebalanced:
        sl["rebalance"] = {"profile": "fs", "caps": S.REBALANCE_CAPS["fs"], "kept": [], "clip_fallback": {}}
    (repo / "output/cl_staging/long/shotlist" / f"{PID}.json").write_text(json.dumps(sl, ensure_ascii=False), encoding="utf-8")
    row = {"id": PID, "series": "fs", "script": scr, "media": media or {}, "visuals": {}, **(extra or {})}
    p = repo / f"output/cl_staging/long/plan_{PID}.json"
    p.write_text(json.dumps([row], ensure_ascii=False), encoding="utf-8")
    return p


def read(p):
    return json.loads(p.read_text(encoding="utf-8"))[0]


def imgs(repo, names):
    for n in names:
        noise(repo / REL / f"{n}.png", n)


def test_fill_gan_reuse_public_hf_va_lui_ve_reuse(repo, monkeypatch):
    names = [f"ai_b{i:03d}" for i in range(1, 31) if i not in (15, 20, 24, 28)]
    imgs(repo, names)
    beats = [beat(i, "ESTAB" if i == 1 else "CHAR") for i in range(1, 31)]
    beats[19] = beat(20, "CHAR", "reuse", source_plan="ai", via="crop", reuse_of="ai_b002", crop=[.5, .35, .62], cam="push_in", demoted="x")
    beats[23] = beat(24, "INSERT", "public", source_plan="ai", via="image", demoted="x")
    beats[27] = beat(28, "CHAR", "public", source_plan="ai", via="image", demoted="x")
    beats[14] = beat(15, "SYMBOL", "hf", source_plan="ai", via="scene", fact_terms=["kim lâu"], demoted="x")
    monkeypatch.setattr(M, "PUBLIC_RESOLVER", lambda b, text, prof, via, used: {"kind": "museum", "ref": "aic:1"} if b["b"] == 24 else None)
    p = write(repo, beats)
    assert M.cmd_fill(PID, write=True) == 0
    row = read(p)
    m = row["media"]
    assert m["20"]["path"].endswith("ai_b002.png") and m["20"]["crop"] == [.5, .35, .62] and m["20"]["cine"] == {"cam": "push_in"}
    assert m["24"]["kind"] == "museum" and m["24"]["rebalance"] == "public/image" and m["24"].get("cine")
    assert m["28"]["kind"] == "local" and m["28"]["rebalance"].startswith("reuse/") and m["28"].get("crop")   # công cộng hỏng -> reuse
    assert row["visuals"]["15"]["type"] == "illus" and row["visuals"]["15"]["scene"] == "house"
    sl = M.load_shotlist(PID)
    b28 = next(b for b in sl["beats"] if b["b"] == 28)
    assert b28["source"] == "reuse" and "public/image" in b28["fill_note"]
    assert b28["source_plan"] == "ai"   # không đổi ngược về ai
    assert M.problems(PID, row) == []
    for name, uses in M.plan_uses(row).items():   # mọi ảnh: ≤ 3 lần, cách ≥ 8 câu (kể cả ảnh beat phía sau)
        lines = sorted(ln for ln, _ in uses)
        assert len(lines) <= 3 and all(b - a >= 8 for a, b in zip(lines, lines[1:])), (name, lines)


def test_fill_khong_cau_lai_khong_doi_hanh_vi(repo):
    imgs(repo, ["ai_b001", "ai_b002"])
    beats = [beat(1, "ESTAB"), beat(2, "CHAR"), beat(3, "PLACE", "pexels")]
    p = write(repo, beats, rebalanced=False)
    M.cmd_fill(PID, write=True)
    sl = M.load_shotlist(PID)
    assert sl["version"] == 1 and "rebalance" not in sl


def test_reuse_trong_0_40s_bi_cam(repo):
    imgs(repo, ["ai_b001", "ai_b002"])
    beats = [beat(1, "ESTAB"), beat(2, "CHAR"),
             beat(3, "CHAR", "reuse", source_plan="ai", via="crop", reuse_of="ai_b001", crop=[.5, .35, .62], cam="push_in", demoted="x")]
    p = write(repo, beats)
    M.cmd_fill(PID, write=True)
    assert "3" not in read(p)["media"] or not read(p)["media"]["3"].get("rebalance", "").startswith("reuse")


def test_mix_dua_beat_ha_vao_pexels_ke_ca_mo_bai():
    from library.tools.plan_enrich import line_spans
    from tools.long_media_mix import enrich_stock
    scr = script(12)
    row = {"id": PID, "series": "fs", "script": scr, "media": {}, "visuals": {},
           "media_mix": {"enabled": True, "stock_video_share": .08, "stock_image_share": .07, "max_stock_run": 2}}
    beats = [beat(1, "ESTAB", "pexels", source_plan="ai", via="video"), beat(2, "PLACE", "pexels")] + [beat(i) for i in range(3, 13)]
    spans, _ = line_spans(row)
    enrich_stock(row, "fs", spans, beats=beats, bible={}, stock_beats=beats[:2], targets={"video": .3, "image": .1})
    assert row["media"]["1"]["provider"] == "pexels" and row["media"]["1"]["kind"] == "video"   # beat hạ: bỏ chặn mở bài
    assert "2" not in row["media"]                                                                # beat Pexels gốc: vẫn chặn 50 s đầu


def _clip_setup(repo, hold_short=True, line=1):
    imgs(repo, [f"ai_b{i:03d}" for i in range(1, 31)])
    beats = [beat(i, "ESTAB" if i in (1, 20) else "CHAR") for i in range(1, 31)]
    if hold_short:
        beats[19]["hold_s"] = 6.0
    sl_fb = {"clip_01": ["pano", "parallax"], "clip_02": ["pexels_video", "pdvideo", "pano", "parallax"]}
    p = write(repo, beats, extra={"clip_todo": {"1": "clip_01", "20": "clip_02"}})
    slp = repo / "output/cl_staging/long/shotlist" / f"{PID}.json"
    sl = json.loads(slp.read_text())
    sl["rebalance"]["clip_fallback"] = sl_fb
    slp.write_text(json.dumps(sl, ensure_ascii=False))
    return p


def test_clips_du_phong_pano_cau_1_va_pexels_video(repo, monkeypatch):
    p = _clip_setup(repo)
    made = []
    def pano(left, right, out):
        made.append((left.name, right.name)); noise(out, out.name, (96, 27)); return True
    monkeypatch.setattr(M, "PANO_MAKER", pano)
    assert M.cmd_clips(PID, write=True) == 0
    m = read(p)["media"]
    assert m["1"]["path"].endswith("pano_b001.jpg") and m["1"]["pan"]["stops"][0]["line"] == 1 and m["1"]["rebalance"] == "clip/pano"
    assert made[0][0] == "ai_b001.png"
    assert m["20"]["kind"] == "video" and m["20"]["provider"] == "pexels" and m["20"]["query"]
    assert read(p)["clip_fallback"] == {"clip_01": "pano", "clip_02": "pexels_video"}
    assert M.cmd_clips(PID, write=True) == 0   # chạy lại: không gắn hai lần


def test_clips_pano_hong_thi_parallax_khi_tach_lop_duoc(repo, monkeypatch):
    p = _clip_setup(repo, hold_short=False)
    monkeypatch.setattr(M, "PANO_MAKER", lambda *a: False)
    monkeypatch.setattr(M, "DEPTH_READY", lambda path: path.name == "ai_b001.png")
    rc = M.cmd_clips(PID, write=True)
    m = read(p)["media"]
    assert m["1"]["layout"] == "depth" and m["1"]["cine"]["cam"] == "dolly_parallax"
    assert rc == 1 and ("20" not in m or not m["20"].get("rebalance"))   # câu 20: beat dài, không pano, không tách lớp -> chờ


def test_clip_chua_cau_lai_van_cho_nhu_cu(repo):
    imgs(repo, ["ai_b001"])
    p = write(repo, [beat(1, "ESTAB")], rebalanced=False, extra={"clip_todo": {"1": "clip_01"}})
    assert M.cmd_clips(PID, write=True) == 1 and "rebalance" not in read(p)["media"].get("1", {})


def _mp4(repo, name="clip_01"):
    f = repo / REL / f"{name}.mp4"
    f.write_bytes(b"\x00" * 64)
    return f


def _sidecar(f, ref, **kw):
    import hashlib
    meta = {"engine": "gemini", "tool": "flow_clips.sh", "ref": ref.name,
            "ref_sha256": hashlib.sha256(ref.read_bytes()).hexdigest(), "sha256": hashlib.sha256(f.read_bytes()).hexdigest(), **kw}
    f.with_suffix(".src.json").write_text(json.dumps(meta))


def _shapes(seed=3):
    from PIL import ImageDraw, ImageFilter
    img = Image.new("L", (960, 540), 90); dr = ImageDraw.Draw(img); r = random.Random(seed)
    for _ in range(40):
        x, y, w, h = r.randrange(960), r.randrange(540), r.randrange(30, 200), r.randrange(30, 200)
        (dr.ellipse if r.random() < .5 else dr.rectangle)((x, y, x + w, y + h), fill=r.randrange(256))
    return img.filter(ImageFilter.GaussianBlur(3))


def _zoom_frames(img):   # mp4 dựng từ ảnh tĩnh (zoompan): phóng + lia cứng
    import numpy as np
    out = []
    for z, ox in ((1.0, 0), (1.06, 12), (1.12, 24)):
        w, h = img.size; cw, ch = w / z, h / z; x0 = (w - cw) / 2 + ox; y0 = (h - ch) / 2
        out.append(np.asarray(img.crop((int(x0), int(y0), int(x0 + cw), int(y0 + ch))).resize((96, 54)), dtype=np.float32))
    return out


def _real_frames(img):   # chuyển động thật: hai nửa trôi ngược nhau + vật chạy ngang
    import numpy as np
    base = np.asarray(img, dtype=np.float32)
    out = []
    for t in (0, .5, 1):
        a = base.copy()
        a[:, :480] = np.roll(a[:, :480], int(40 * t), axis=0); a[:, 480:] = np.roll(a[:, 480:], -int(40 * t), axis=0)
        a[200:340, 300 + int(200 * t):440 + int(200 * t)] = 250
        out.append(np.asarray(Image.fromarray(a.astype("uint8")).resize((96, 54)), dtype=np.float32))
    return out


def test_check_sidecar_phai_xac_minh_duoc(repo, monkeypatch):
    imgs(repo, ["ai_b001", "ai_b002"])
    f = _mp4(repo)
    ref = repo / REL / "ai_b001.png"
    write(repo, [beat(1, "ESTAB"), beat(2)], media={"1": {"kind": "local", "path": REL + "clip_01.mp4"},
                                                    "2": {"kind": "local", "path": REL + "ai_b002.png"}})
    _, row = M.load(PID)
    msg = lambda: [x for x in M.problems(PID, row) if "clip_01" in x]
    assert any("thiếu clip_01.src.json" in x for x in msg())
    _sidecar(f, ref)
    assert msg() == []
    _sidecar(f, ref, engine="ffmpeg")                                   # tự khai engine
    assert any("không phải nguồn tạo clip thật" in x for x in msg())
    _sidecar(f, ref); f.write_bytes(b"\x01" * 64)                     # đổi file sau khi tạo (zoompan đè lên)
    assert any("sha256 không khớp" in x for x in msg())
    _sidecar(f, ref, ref_sha256="0" * 64)
    assert any("ref_sha256" in x for x in msg())


def test_check_chan_dung_hinh_va_zoompan_tu_anh_tinh(repo, monkeypatch):
    imgs(repo, ["ai_b001"])
    f = _mp4(repo)
    _sidecar(f, repo / REL / "ai_b001.png")
    write(repo, [beat(1, "ESTAB")], media={"1": {"kind": "local", "path": REL + "clip_01.mp4"}})
    _, row = M.load(PID)
    img = _shapes()
    import numpy as np
    still = np.asarray(img.resize((96, 54)), dtype=np.float32)
    monkeypatch.setattr(M, "FRAMES", lambda p: [still, still + .2, still])
    assert any("đứng hình" in x for x in M.problems(PID, row))
    monkeypatch.setattr(M, "FRAMES", lambda p: _zoom_frames(img))
    assert any("phóng/lia cứng" in x for x in M.problems(PID, row))
    monkeypatch.setattr(M, "FRAMES", lambda p: _real_frames(img))
    assert not any("clip_01" in x for x in M.problems(PID, row))


def test_check_plan_chua_can_lai_khong_chan_mp4_cu(repo):
    _mp4(repo)
    write(repo, [beat(1, "ESTAB")], rebalanced=False, media={"1": {"kind": "local", "path": REL + "clip_01.mp4"}})
    _, row = M.load(PID)
    assert not any("src.json" in x for x in M.problems(PID, row))


def test_cmd_rebalance_doc_so_va_ghi_v2(repo, capsys):
    imgs(repo, [f"ai_b{i:03d}" for i in range(1, 31) if i % 3])
    beats = [beat(i, "ESTAB" if i == 1 else ("SYMBOL" if i % 5 == 0 else "CHAR")) for i in range(1, 31)]
    write(repo, beats, rebalanced=False)
    assert M.main(["rebalance", PID, "--ai-images", "2", "--clips", "0"]) == 0
    assert M.load_shotlist(PID)["version"] == 1                     # không --write: chỉ in
    assert M.main(["rebalance", PID, "--ai-images", "2", "--clips", "0", "--write"]) == 0
    sl = M.load_shotlist(PID)
    assert sl["version"] == 2 and sl["rebalance"]["capacity"] == {"images": 2, "clips": 0}
    assert "cân lại" in capsys.readouterr().out
    assert M.main(["rebalance", PID, "--ai-images", "999", "--clips", "9"]) == 0   # đủ lượt: tính lại từ source_plan


def test_todo_theo_thu_tu_giu_ai(repo):
    beats = [beat(i, "ESTAB" if i == 1 else "CHAR") for i in range(1, 6)]
    write(repo, beats)
    slp = repo / "output/cl_staging/long/shotlist" / f"{PID}.json"
    sl = json.loads(slp.read_text()); sl["rebalance"]["kept"] = [4, 1, 3]
    slp.write_text(json.dumps(sl, ensure_ascii=False))
    _, row = M.load(PID)
    names = [x.split(" | ")[0].split("/")[1] for x in M.todo_lines(PID, row)]
    assert names[:3] == ["ai_b004", "ai_b001", "ai_b003"]


def _community_setup(repo, slack):
    imgs(repo, [f"ai_b{i:03d}" for i in range(1, 31) if i not in (20, 24)])
    beats = [beat(i, "ESTAB" if i == 1 else "CHAR") for i in range(1, 31)]
    beats[19] = beat(20, "CHAR", "public", source_plan="ai", via="image", community=True, demoted="cộng đồng trước")
    beats[23] = beat(24, "INSERT", "public", source_plan="ai", via="image", community=True, demoted="cộng đồng trước")
    p = write(repo, beats)
    slp = repo / "output/cl_staging/long/shotlist" / f"{PID}.json"
    sl = json.loads(slp.read_text()); sl["rebalance"]["ai_slack"] = slack
    slp.write_text(json.dumps(sl, ensure_ascii=False))
    return p


def test_cong_dong_khong_co_asset_thi_ve_ai_khi_con_luot(repo, monkeypatch):
    p = _community_setup(repo, slack=1)
    monkeypatch.setattr(M, "PUBLIC_RESOLVER", lambda b, *a: {"kind": "museum", "ref": "aic:7"} if b["b"] == 24 else None)
    assert M.cmd_fill(PID, write=True) == 1          # còn 1 ảnh AI phải tạo
    sl = M.load_shotlist(PID)
    b20 = next(b for b in sl["beats"] if b["b"] == 20)
    assert b20["source"] == "ai" and b20["community_miss"] and "community" not in b20
    assert read(p)["media"]["24"]["ref"] == "aic:7"
    _, row = M.load(PID)
    assert [x.split(" | ")[0] for x in M.todo_lines(PID, row)] == [f"{KEY}/ai_b020"]


def test_cong_dong_khong_co_asset_het_luot_ai_thi_reuse(repo):
    p = _community_setup(repo, slack=0)
    assert M.cmd_fill(PID, write=True) == 0
    m = read(p)["media"]
    assert m["20"]["rebalance"].startswith("reuse/") and m["24"]["rebalance"].startswith("reuse/")
    assert all(b.get("community_miss") for b in M.load_shotlist(PID)["beats"] if b["b"] in (20, 24))


def test_dhash_clear_cung_file_trong_3_cau_la_khong_dat(repo):
    imgs(repo, ["ai_b001", "ai_b002"])
    p = write(repo, [beat(1), beat(2)], media={"2": {"kind": "local", "path": REL + "ai_b001.png"}})
    _, row = M.load(PID)
    assert not M.dhash_clear(row, 4, repo / REL / "ai_b001.png", {})
    assert M.dhash_clear(row, 4, repo / REL / "ai_b002.png", {})


def test_beat_cong_dong_mo_bai_hong_video_khong_roi_ve_anh_tinh(repo, monkeypatch):
    imgs(repo, [f"ai_b{i:03d}" for i in range(2, 31)])
    beats = [beat(i, "CHAR") for i in range(1, 31)]
    beats[0] = beat(1, "ESTAB", "public", source_plan="ai", via="pdvideo", community=True, demoted="x")
    p = write(repo, beats)
    monkeypatch.setattr(M, "PUBLIC_RESOLVER", lambda b, t, prof, via, used: {"kind": "museum", "ref": "aic:9"})  # chỉ có ảnh tĩnh
    M.cmd_fill(PID, write=True)
    m = read(p)["media"].get("1", {})
    assert m.get("kind") != "museum" and not str(m.get("rebalance", "")).startswith("public/image")


def test_fill_tra_1_khi_beat_ha_khong_nguon_nao_vua_va_ve_ai(repo):
    beats = [beat(1, "ESTAB")] + [beat(i, "CHAR") for i in range(2, 30)]
    beats.append(beat(30, "REACT", "reuse", source_plan="ai", via="face", demoted="x"))   # không còn ảnh nào để dùng lại
    p = write(repo, beats)
    assert M.cmd_fill(PID, write=True) == 1
    sl = M.load_shotlist(PID)
    b30 = next(b for b in sl["beats"] if b["b"] == 30)
    assert b30["source"] == "ai" and "degraded" in b30["fill_note"] and sl["rebalance"]["degraded"]
    _, row = M.load(PID)
    assert f"{KEY}/ai_b030" in [x.split(" | ")[0] for x in M.todo_lines(PID, row)]


def test_ai_slack_da_tieu_duoc_ghi_lai(repo):
    p = _community_setup(repo, slack=1)
    M.cmd_fill(PID, write=True)
    assert M.load_shotlist(PID)["rebalance"]["ai_slack"] == 0
    M.cmd_fill(PID, write=True)
    sl = M.load_shotlist(PID)
    assert sum(1 for b in sl["beats"] if b.get("fill_note") == "cộng đồng không có asset hợp -> AI") == 1


def test_clip_du_phong_khong_ghi_de_cau_trong_so_do(repo, monkeypatch):
    p = _clip_setup(repo)
    monkeypatch.setattr(M, "PANO_MAKER", lambda l, r, out: (noise(out, out.name, (96, 27)), True)[1])
    row = read(p)
    row["visuals"] = {"19": {"type": "years", "items": [{"yr": "2027", "at": 19}, {"yr": "2028", "at": 20}]}}
    p.write_text(json.dumps([row], ensure_ascii=False), encoding="utf-8")
    M.cmd_clips(PID, write=True)
    assert "20" not in read(p)["media"] or not read(p)["media"]["20"].get("rebalance")


def test_mix_beat_ha_mo_bai_het_cho_video_thi_khong_tut_ve_anh():
    from library.tools.plan_enrich import line_spans
    from tools.long_media_mix import enrich_stock
    row = {"id": PID, "series": "fs", "script": script(12), "media": {}, "visuals": {},
           "media_mix": {"enabled": True, "stock_video_share": .08, "stock_image_share": .07, "max_stock_run": 2}}
    beats = [beat(1, "ESTAB", "pexels", source_plan="ai", via="video")] + [beat(i) for i in range(2, 13)]
    spans, _ = line_spans(row)
    enrich_stock(row, "fs", spans, beats=beats, bible={}, stock_beats=beats[:1], targets={"video": 0.0, "image": .3})
    assert "1" not in row["media"]


def test_check_bao_ten_cine_cam_sai():
    row = {"media": {"3": {"kind": "local", "cine": {"cam": "pan_r"}}, "4": [{"cine": {"cam": "push_in"}}, {"cine": {"cam": "zoom"}}], "5": {"kind": "video"}},
           "visuals": {"9": {"type": "photo", "cine": {"cam": None}}, "10": "chữ"}}
    out = M.cine_cam_problems(row)
    assert [x.split(":")[0] for x in out] == ["media câu 3", "media câu 4", "visuals câu 9"] and "'pan_r'" in out[0]
    assert len(M.cine_cam_problems({"media": {"1": {"kind": "local", "cuts": [{"cine": {"cam": "pan_r"}}, {"cine": {"cam": "tilt_up"}}]}}})) == 1
    assert M.cine_cam_problems({}) == []
