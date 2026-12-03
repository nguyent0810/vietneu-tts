"""media_plan + look (thiết kế 04/12 §2.1, §4.2, §4.5, test 15, 19, 20): đóng dấu tone, tone_mode (gentle / sepia / khối ký
ức), luật 0–40 s, lệnh `look --on/--off`, `fill` không look không đụng gì."""
import json
from pathlib import Path

import pytest
from PIL import Image

import long_script_lint  # noqa: F401  (nạp bản repo trước khi đổi ROOT)
from tools.long import media_plan as M
from tools.long import rebalance_config as RC
from tools.long import shotlist as S

WORDS = " ".join(["chữ"] * 20)   # ~7,6 s/câu: câu 1–6 nằm trong 0–40 s
PID, KEY = "L_fs_lk", "fs_lk"


@pytest.fixture
def env(tmp_path, monkeypatch):
    data = tmp_path / "output/cl_staging/long"
    (data / "shotlist").mkdir(parents=True)
    ai = data / "research/ai_media" / KEY
    ai.mkdir(parents=True)
    monkeypatch.setattr(M, "ROOT", tmp_path)
    monkeypatch.setattr(M, "DATA", data)
    monkeypatch.setattr(M, "GROK", tmp_path / "output/cl_staging/grokbot")
    monkeypatch.setattr(M, "ONLINE", False)
    monkeypatch.setattr(M, "PUBLIC_RESOLVER", None)
    monkeypatch.setattr(M, "VISUAL_LEDGER_REFS", lambda *a: set())
    mono: set[str] = set()
    files: dict[str, Path] = {}

    def fake_file(spec, fetch=False, **_kw):
        if spec.get("kind") == "local":
            p = tmp_path / spec["path"]
            return p if p.is_file() else None
        return files.get(M._spec_id(spec)) or files.get(str(spec.get("stock_path")))
    monkeypatch.setattr(M, "media_file", fake_file)
    monkeypatch.setattr(M, "MEASURE", lambda p: {"mono": Path(p).stem in mono})
    ensured = []
    monkeypatch.setattr(M, "TONE_ENSURE", lambda f, t, m, s: ensured.append((Path(f).name, t, m, s)) or f)

    class E:
        pass
    e = E()
    e.root, e.data, e.ai, e.mono, e.files, e.ensured = tmp_path, data, ai, mono, files, ensured

    def add(kind, ref, is_mono=False):
        p = tmp_path / "cache" / f"{ref.replace(':', '_')}.jpg"
        p.parent.mkdir(exist_ok=True)
        Image.new("RGB", (64, 36), (128, 128, 128)).save(p)
        spec = {"kind": kind, "ref": ref}
        files[M._spec_id(spec)] = p
        if is_mono:
            mono.add(p.stem)
        return spec
    e.add = add
    return e


def script(n=60):
    return [f"Câu {i} {WORDS}." for i in range(1, n + 1)]


def sl_for(row, profile="fs", tone="fs.1", roles=None):
    beats = [{"b": i, "lines": [i], "role": (roles or {}).get(i, "PLACE"), "source": "ai", "hold_s": 7.6}
             for i in range(1, len(row["script"]) + 1)]
    return {"id": PID, "beats": beats, "look": {"v": 1, "profile": profile, "tone": tone, "vibe": None, "memory": []}}


def test_stamp_tone_dung_doi_tuong_va_idempotent(env):
    """Test 19."""
    media = {"1": {"kind": "local", "path": "a.png"}, "2": env.add("museum", "met:1"),
             "3": {"kind": "pdvideo", "ref": "commons:File:X.webm"}, "4": {"kind": "video", "provider": "pexels", "query": "q"},
             "5": {"kind": "asset", "path": "assets/symbol_library/x.png"},
             "6": {"kind": "image", "provider": "pexels", "query": "q", "treatment": "saturate(.8)"},
             "7": {"kind": "museum", "ref": "met:2", "tone": False},
             "8": {"kind": "local", "path": "b.png", "cuts": [{"at": "chữ", "kind": "commons", "file": "File:Y.jpg"}]},
             "9": {"kind": "video", "query": "cũ không provider"}}
    row = {"id": PID, "script": script(10), "media": media}
    sl = sl_for(row)
    assert M.stamp_tone(row, sl) is True
    got = {k: v.get("tone") for k, v in media.items()}
    assert got == {"1": "fs.1", "2": "fs.1", "3": "fs.1", "4": "fs.1", "5": None, "6": None, "7": False, "8": "fs.1", "9": None}
    assert media["8"]["cuts"][0]["tone"] == "fs.1"
    before = json.dumps(row, sort_keys=True)
    assert M.stamp_tone(row, sl) is False and json.dumps(row, sort_keys=True) == before
    assert M.stamp_tone(row, {"beats": []}) is False   # không look: không làm gì


def _modes(row):
    return {int(k): (v.get("tone_mode") or "std", (v.get("memory") or {}).get("pos")) for k, v in row["media"].items()}


def test_khoi_ky_uc_le_va_dai(env):
    """Test 20 a–c, e: 3 mono tư liệu liền nhau -> memory 0..2; 1 mono lẻ -> sepia; 4 liền -> 3 memory + 1 sepia;
    ảnh AI xám -> std."""
    media = {str(i): env.add("commons" if i % 2 else "museum", f"x:{i}", is_mono=True) for i in (10, 11, 12, 13)}
    media["30"] = env.add("museum", "x:30", is_mono=True)
    ai = env.ai / "ai_b040.png"
    Image.new("RGB", (64, 36), (90, 90, 90)).save(ai)
    env.mono.add("ai_b040")
    media["40"] = {"kind": "local", "path": f"output/cl_staging/long/research/ai_media/{KEY}/ai_b040.png"}
    media["41"] = env.add("museum", "x:41")   # có màu
    row = {"id": PID, "script": script(), "media": media}
    sl = sl_for(row)
    M.stamp_tone(row, sl)
    assert M.assign_tone_modes(row, sl) == (True, False)
    m = _modes(row)
    assert [m[i] for i in (10, 11, 12)] == [("memory", 0), ("memory", 1), ("memory", 2)]
    assert m[13] == ("sepia", None) and m[30] == ("sepia", None)
    assert m[40] == ("std", None) and m[41] == ("std", None)
    assert row["media"]["10"]["memory"] == {"id": 1, "pos": 0, "n": 3}
    assert M.assign_tone_modes(row, sl) == (False, False)   # idempotent


def test_mono_trong_mo_bai_va_khoi_vuot_tran(env, capsys):
    """Mono trong 0–40 s không thành memory/sepia; tập ngắn chỉ 1 khối; hai khối cách < 180 s -> khối sau thành sepia."""
    media = {str(i): env.add("museum", f"y:{i}", is_mono=True) for i in (2, 3, 10, 11, 20, 21)}
    media["15"] = env.add("museum", "y:15")   # có màu: cắt dãy
    row = {"id": PID, "script": script(), "media": media}
    sl = sl_for(row)
    M.stamp_tone(row, sl)
    M.assign_tone_modes(row, sl)
    m = _modes(row)
    assert m[2] == m[3] == ("std", None) and "0–40 s" in capsys.readouterr().out
    assert m[10] == ("memory", 0) and m[11] == ("memory", 1)
    assert m[20] == m[21] == ("sepia", None)


def test_bud_char_bao_tang_gentle_khong_bao_gio_memory(env):
    """Test 20 f: BUD vai CHAR nguồn bảo tàng -> gentle, kể cả khi đen trắng và nằm giữa dãy mono; ảnh Phật theo tên -> gentle."""
    media = {str(i): env.add("museum", f"z:{i}", is_mono=True) for i in (10, 11, 12)}
    media["20"] = {"kind": "image", "provider": "pexels", "query": "golden buddha statue temple"}
    row = {"id": "L_bud_lk", "series": "bud", "script": script(), "media": media}
    sl = sl_for(row, "bud", "bud.1", roles={11: "CHAR"})
    M.stamp_tone(row, sl)
    M.assign_tone_modes(row, sl)
    m = _modes(row)
    assert m[11] == ("gentle", None) and m[10] == m[12] == ("sepia", None)
    assert m[20] == ("gentle", None)


def test_mo_bai_loai_ung_vien_den_trang(env, monkeypatch):
    """Test 20 d: 0–40 s, tập bật look: ứng viên đen trắng bị loại, nhận ứng viên kế (có màu)."""
    bw, color = env.add("pdvideo", "commons:File:BW.webm", is_mono=True), env.add("pdvideo", "commons:File:C.webm")
    asked = []

    def resolver(beat, text, profile, via, avoid):
        asked.append(set(avoid))
        return next((dict(s) for s in (bw, color) if s["ref"] not in avoid), None)
    monkeypatch.setattr(M, "PUBLIC_RESOLVER", resolver)
    row = {"id": PID, "series": "fs", "script": script(10), "media": {}}
    sl = sl_for(row)
    sl["rebalance"] = {"profile": "fs"}
    R = M.Realiser(PID, row, sl)
    spec = R._public(sl["beats"][1], 2, "pdvideo")
    assert spec["ref"] == color["ref"] and "commons:File:BW.webm" in asked[-1]
    assert any("đen trắng" in n for n in R.notes)
    sl.pop("look")   # không look: nhận ứng viên đầu như cũ
    assert M.Realiser(PID, row, sl)._public(sl["beats"][1], 2, "pdvideo")["ref"] == bw["ref"]


def test_pdvideo_mo_bai_duoi_720_dong(env, tmp_path, monkeypatch):
    assert M._opening_reject({"kind": "pdvideo", "ref": "x", "source_h": 576}).startswith("phim gốc 576")
    assert M._opening_reject({"kind": "pdvideo", "ref": "x", "source_h": 1080}) is None


def _write(env, row, sl):
    (env.data / f"plan_{PID}.json").write_text(json.dumps([row], ensure_ascii=False), encoding="utf-8")
    (env.data / "shotlist" / f"{PID}.json").write_text(json.dumps(sl, ensure_ascii=False), encoding="utf-8")


def test_lenh_look_on_off(env):
    media = {"8": env.add("museum", "met:8"), "9": {"kind": "asset", "path": "x.png"}}
    row = {"id": PID, "series": "fs", "script": script(10), "media": media}
    sl = sl_for(row)
    sl.pop("look")
    _write(env, row, sl)
    assert M.main(["look", PID, "--on", "--write"]) == 0
    sl2 = json.loads((env.data / "shotlist" / f"{PID}.json").read_text(encoding="utf-8"))
    assert sl2["look"] == {"v": 1, "profile": "fs", "tone": "fs.2", "vibe": "fs.1", "vibe_mode": "shadow", "memory": []}
    assert set(S._schema()["properties"]["look"]["required"]) <= set(sl2["look"])
    row2 = json.loads((env.data / f"plan_{PID}.json").read_text(encoding="utf-8"))[0]
    assert row2["media"]["8"]["tone"] == "fs.2" and "tone" not in row2["media"]["9"]
    assert env.ensured and env.ensured[0][1:] == ("fs.2", "std", "museum")
    assert M.main(["look", PID, "--off", "--write"]) == 0
    sl3 = json.loads((env.data / "shotlist" / f"{PID}.json").read_text(encoding="utf-8"))
    row3 = json.loads((env.data / f"plan_{PID}.json").read_text(encoding="utf-8"))[0]
    assert "look" not in sl3 and row3["media"] == {"8": {"kind": "museum", "ref": "met:8"}, "9": {"kind": "asset", "path": "x.png"}}
    with pytest.raises(ValueError):
        M.main(["look", PID, "--on", "--tone", "khong_co"])


def test_look_on_giu_tone_cu_cua_shotlist(env):
    """Strength 04/12: shotlist đã ghi look.tone = fs.1 -> `look --on` giữ fs.1 (không đổi sang mặc định fs.2/bud.2)."""
    media = {"8": env.add("museum", "met:8")}
    row = {"id": PID, "series": "fs", "script": script(10), "media": media}
    _write(env, row, sl_for(row, "fs", "fs.1"))
    assert M.main(["look", PID, "--on", "--write"]) == 0
    sl2 = json.loads((env.data / "shotlist" / f"{PID}.json").read_text(encoding="utf-8"))
    row2 = json.loads((env.data / f"plan_{PID}.json").read_text(encoding="utf-8"))[0]
    assert sl2["look"]["tone"] == "fs.1" and row2["media"]["8"]["tone"] == "fs.1"
    assert RC.LOOK_DEFAULT["fs"]["tone"] == "fs.2" and RC.LOOK_DEFAULT["bud"]["tone"] == "bud.2"
    assert RC.LOOK_DEFAULT["bud_ancient"]["tone"] == "bud.2" and RC.LOOK_NEW_SHOTLISTS is False


def test_fill_khong_look_khong_do_khong_tone(env, monkeypatch):
    """Test 15 (bổ sung golden backcompat): shotlist không `look` -> fill không đo, không đóng dấu, không tính tone."""
    monkeypatch.setattr(M, "MEASURE", lambda p: pytest.fail("không look thì không đo"))
    monkeypatch.setattr(M, "TONE_ENSURE", lambda *a: pytest.fail("không look thì không tính tone"))
    for i in (1, 2, 3):
        Image.new("RGB", (64, 36), (i * 40, 50, 60)).save(env.ai / f"ai_b{i:03d}.png")
    row = {"id": PID, "series": "fs", "script": script(3), "media": {}, "visuals": {}}
    sl = {"id": PID, "beats": [{"b": i, "lines": [i], "role": "PLACE", "source": "ai", "hold_s": 7.6} for i in (1, 2, 3)]}
    _write(env, row, sl)
    M.cmd_fill(PID, write=True)
    row2 = json.loads((env.data / f"plan_{PID}.json").read_text(encoding="utf-8"))[0]
    assert row2["media"] and not any("tone" in json.dumps(v) for v in row2["media"].values())


def test_fill_co_look_dong_dau_va_tinh_san(env):
    for i in (1, 2, 3):
        Image.new("RGB", (64, 36), (i * 40, 50, 60)).save(env.ai / f"ai_b{i:03d}.png")
    row = {"id": PID, "series": "fs", "script": script(3), "media": {}, "visuals": {}}
    sl = {"id": PID, "beats": [{"b": i, "lines": [i], "role": "PLACE", "source": "ai", "hold_s": 7.6} for i in (1, 2, 3)],
          "look": {"v": 1, "profile": "fs", "tone": "fs.1", "vibe": None, "memory": []}}
    _write(env, row, sl)
    M.cmd_fill(PID, write=True)
    row2 = json.loads((env.data / f"plan_{PID}.json").read_text(encoding="utf-8"))[0]
    assert {v.get("tone") for v in row2["media"].values()} == {"fs.1"}
    assert sorted(x[0] for x in env.ensured) == ["ai_b001.png", "ai_b002.png", "ai_b003.png"]


@pytest.mark.parametrize("text", [
    "Seated_luohan_holding_a_rosary_MET_DP164000.jpg", "Gandhara Buddha", "Buddhist painting", "Boeddhabeeld Borobudur",
    "La pagode du grand bouddha", "Bodhisattva Guanyin", "Kwan Yin", "kannon", "Avalokiteshvara", "Shakyamuni", "Sakyamuni",
    "Maitreya", "Amida", "daibutsu", "Jizo", "green Tara", "Vairocana", "Bhaisajyaguru", "arhat", "tượng Phật bằng gỗ",
    "Đức Phật", "Bồ Tát Quán Âm", "Thế Tôn dạy", "phật_a_di_đà", "釈迦如来", "阿弥陀仏", "观音菩萨", "十八羅漢", "罗汉"])
def test_nhan_anh_phat(text):
    assert M.buddha_match(text)


@pytest.mark.parametrize("text", ["phát triển kinh tế", "phát tài phát lộc", "hình phạt", "có thể tổng kết", "có thể tồn tại",
                                  "đi lạc giữa rừng", "là hạn chế", "Hanoi Temple of Literature", "phosphate mine",
                                  "Five tigers Hang Trong painting", "Tarantula", "startarabic"])
def test_khong_nhan_nham(text):
    assert not M.buddha_match(text)


def test_anh_phat_gentle_moi_kenh_va_theo_sidecar(env):
    """FS (không chỉ BUD): ảnh Phật -> gentle, không thành memory dù đen trắng; tiêu đề lấy từ sidecar fetcher; ảnh AI theo
    lời beat (vai CHAR/INSERT/SYMBOL/ESTAB) (không dùng prompt)."""
    media = {str(i): env.add("museum", f"w:{i}", is_mono=True) for i in (10, 11, 12)}
    side = env.files[M._spec_id(media["11"])].with_suffix(".json")
    side.write_text(json.dumps({"title": "Standing Buddha, Gandhara", "credit": "The Met, CC0"}), encoding="utf-8")
    media["20"] = {"kind": "commons", "file": "File:MET DP138051.jpg", "look_hint": "MET DP138051.jpg | buddha statue"}
    env.files["commons:File:MET DP138051.jpg"] = env.files[M._spec_id(media["10"])]
    for n in (30, 31):
        Image.new("RGB", (64, 36), (60, 50, 40)).save(env.ai / f"ai_b{n:03d}.png")
        media[str(n)] = {"kind": "local", "path": f"output/cl_staging/long/research/ai_media/{KEY}/ai_b{n:03d}.png"}
    row = {"id": PID, "series": "fs", "script": script(), "media": media}
    row["script"][29] = "Đức Phật ngồi dưới cội bồ đề."
    row["script"][30] = "Đức Phật nhìn ra cánh đồng."
    sl = sl_for(row, roles={30: "CHAR", 31: "PLACE"})
    M.stamp_tone(row, sl)
    M.assign_tone_modes(row, sl)
    m = _modes(row)
    assert m[11] == ("gentle", None) and m[20] == ("gentle", None) and m[30] == ("gentle", None)
    assert m[10] == m[12] == ("sepia", None)   # dãy mono bị ảnh Phật cắt: không thành khối
    assert m[31] == ("std", None)              # vai PLACE: lời nhắc Phật không đủ
    from tools.long import visual_gates as G
    assert not [c for _, c, _ in G.look_gates(row, sl) if c == "look_gentle"]
    row["media"]["20"]["tone_mode"] = "memory"
    assert ("block", "look_gentle") in [(lvl, c) for lvl, c, _ in G.look_gates(row, sl)]


def test_memory_id_0_khong_trung(env):
    media = {str(i): env.add("museum", f"v:{i}", is_mono=True) for i in (10, 11, 40, 41)}
    row = {"id": PID, "script": script(200), "media": media}
    sl = sl_for(row)
    sl["look"]["memory"] = [{"id": 0, "beats": [10, 11]}]
    M.stamp_tone(row, sl)
    M.assign_tone_modes(row, sl)
    ids = {k: (v.get("memory") or {}).get("id") for k, v in row["media"].items()}
    assert ids["10"] == ids["11"] == 0 and ids["40"] == ids["41"] == 1


def test_phat_dang_nfd_van_nhan_gentle(env):
    """Lead 04/12: lời kịch bản ở dạng Unicode NFD ("Phật" tách dấu) vẫn phải nhận ra ảnh Phật."""
    import unicodedata
    spec = {"kind": "local", "path": "output/cl_staging/long/research/ai_media/x/ai_b001.png"}
    nfd = unicodedata.normalize("NFD", "Ngài nhìn tượng Phật trong chùa")
    assert M._gentle(spec, "INSERT", "fs", nfd)


def test_clip_anh_phat_chi_them_gentle(env, monkeypatch):
    """PR 2: tập bật vibe -> CLIP nhận ảnh Phật THÊM gentle (mọi kênh); không bao giờ bỏ gentle mà luật chữ đã cho; vibe null
    -> không gọi CLIP."""
    calls = []
    monkeypatch.setattr(M, "BUDDHA", lambda p: calls.append(p.stem) or p.stem.endswith("_10"))
    media = {"10": env.add("museum", "x:10"), "11": env.add("museum", "x:11"),
             "12": {**env.add("museum", "x:12"), "title": "Gandhara Buddha"}}
    row = {"id": PID, "script": script(), "media": media}
    sl = sl_for(row)
    M.stamp_tone(row, sl)
    M.assign_tone_modes(row, sl)
    assert calls == [] and [row["media"][k].get("tone_mode") for k in ("10", "11", "12")] == [None, None, "gentle"]
    sl["look"]["vibe"], sl["look"]["vibe_mode"] = "fs.1", "shadow"
    M.assign_tone_modes(row, sl)
    assert [row["media"][k].get("tone_mode") for k in ("10", "11", "12")] == ["gentle", None, "gentle"]
    assert "x_12" not in calls   # luật chữ đã đủ: CLIP không được hỏi (không thể bỏ gentle)


def test_look_on_ghi_vibe_mac_dinh(env):
    media = {"8": env.add("museum", "met:8")}
    row = {"id": PID, "series": "fs", "script": script(10), "media": media}
    sl = sl_for(row)
    sl.pop("look")
    _write(env, row, sl)
    assert M.main(["look", PID, "--on", "--write"]) == 0
    lk = json.loads((env.data / "shotlist" / f"{PID}.json").read_text(encoding="utf-8"))["look"]
    assert lk["vibe"] == "fs.1" and lk["vibe_mode"] == "shadow"


def test_clip_anh_phat_dinh_vinh_vien(env, monkeypatch):
    """Review 04/12: lần 1 CLIP nhận ảnh Phật -> spec `buddha_clip: true`; lần 2 CLIP vắng (không torch/trọng số, vibe tắt)
    vẫn gentle, không bao giờ memory/sepia dù đo ra đen trắng; cổng look_gentle tôn trọng."""
    from tools.long import visual_gates as G
    monkeypatch.setattr(M, "BUDDHA", lambda p: True)
    media = {str(i): env.add("museum", f"z:{i}", is_mono=True) for i in (10, 11, 12)}
    row = {"id": PID, "script": script(), "media": media}
    sl = sl_for(row)
    sl["look"].update(vibe="fs.1", vibe_mode="shadow")
    M.stamp_tone(row, sl)
    assert M.assign_tone_modes(row, sl)[0] is True
    assert all(row["media"][k]["buddha_clip"] is True and row["media"][k]["tone_mode"] == "gentle" for k in media)
    monkeypatch.setattr(M, "BUDDHA", lambda p: pytest.fail("đã dính thì không cần hỏi lại"))
    sl["look"].update(vibe=None, vibe_mode=None)
    assert M.assign_tone_modes(row, sl) == (False, False)
    assert {row["media"][k]["tone_mode"] for k in media} == {"gentle"}
    row["media"]["11"]["tone_mode"] = "memory"
    assert any(c == "look_gentle" for _, c, _ in G.look_gates(row, sl))


def test_look_vibe_go_nham_dung_to_va_off(env):
    media = {"8": env.add("museum", "met:8")}
    row = {"id": PID, "series": "fs", "script": script(10), "media": media}
    sl = sl_for(row)
    sl.pop("look")
    _write(env, row, sl)
    with pytest.raises(ValueError):
        M.main(["look", PID, "--on", "--vibe", "fs.99"])
    assert M.main(["look", PID, "--on", "--vibe", "off", "--write"]) == 0
    lk = json.loads((env.data / "shotlist" / f"{PID}.json").read_text(encoding="utf-8"))["look"]
    assert lk["vibe"] is None and lk["vibe_mode"] is None
