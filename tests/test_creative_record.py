"""tools/ops/creative_record.py: hồ sơ dấu vết sáng tạo. Gắn vào đường đăng: tests/test_ypp_safety_uploads.py."""
import json
import os
from datetime import datetime, timezone

import pytest

from tools.long import cach_ledger as CL
from tools.ops import creative_record as CR

NOW = datetime(2026, 12, 7, 3, 0, tzinfo=timezone.utc)


def plan_dir(tmp_path, rid="L_fs_tv09"):
    d = tmp_path / "long"
    own = d / "research" / rid
    own.mkdir(parents=True)
    (d / "out").mkdir()
    (own / "plan.md").write_text("- **dạng**: tử vi năm\n- khuôn: hồ sơ H7\n- cụm cầu: tuổi mùi 2027\n- lăng kính: người sắp đổi việc\n"
                                 "- bằng chứng cầu: trends\n- cách triển khai: HAI_TUONG_LAI\n- **nguồn lời**: agy khuôn v3, Lead sửa\n",
                                 encoding="utf-8")
    (own / "brief.md").write_text("brief", encoding="utf-8")
    (own / f"source_notes_{rid}.md").write_text("nguồn", encoding="utf-8")
    (own / "anh.png").write_bytes(b"x")                                        # không phải bằng chứng chữ
    (d / "research" / "fs_pack").mkdir()
    (d / "research" / "fs_pack" / "prose_fs_tv09.md").write_text("nháp", encoding="utf-8")   # tên không có tiền tố L_
    (d / "research" / "fs_pack" / "prose_fs_tv10.md").write_text("bài khác", encoding="utf-8")
    (d / "brief_pilot_fs_tv09.md").write_text("brief gốc", encoding="utf-8")
    (d / "out" / f"{rid}.qa_gate.json").write_text(json.dumps({"status": "approved", "approved": True, "issues": [],
                                                               "mp4_sha256": "abc", "sheet": "x.jpg"}), encoding="utf-8")
    return d


def test_build_gom_plan_fields_cach_ke_nguon_loi_bang_chung(tmp_path):
    d = plan_dir(tmp_path)
    row = {"id": "L_fs_tv09", "title": "Tuổi Mùi 2027", "series": "fs", "lane": "long", "script": ["Câu **một**.", "Câu hai."],
           "plan_fields": {"khuon": "bảng tra H9"}}
    rec = CR.build(row, "VID123", channel="FS", publish_at="2026-12-10T12:00:00Z", plan_dir=d, now=NOW,
                   gates={"seo": {"issues": []}}, disclosure={"ai_faces": False, "ai_realistic": False})
    assert rec["schema"] == 1 and rec["id"] == "L_fs_tv09" and rec["video_id"] == "VID123" and rec["channel"] == "fs"
    assert rec["recorded_at"] == "2026-12-07T03:00:00+00:00" and rec["publish_at"] == "2026-12-10T12:00:00Z"
    assert rec["plan_fields"] == {"dạng": "tử vi năm", "khuôn": "bảng tra H9", "cụm cầu": "tuổi mùi 2027",
                                  "lăng kính": "người sắp đổi việc", "bằng chứng cầu": "trends"}        # khoá trong plan thắng plan.md
    assert rec["plan_fields_missing"] == [] and rec["experiment"] == "H9"
    assert rec["narrative_mode"] == {"cach": "HAI_TUONG_LAI", "from": "plan.md"}
    assert rec["script_source"] == "agy khuôn v3, Lead sửa"
    assert rec["script"]["lines"] == 2 and rec["script"]["words"] == 4
    assert rec["script"]["sha256"] == CR.script_digest({"script": ["Câu **một**.", "Câu hai."]})["sha256"]
    assert rec["script"]["sha256"] != CR.script_digest({"script": ["Câu một.", "Câu hai."]})["sha256"]
    ev = rec["evidence"]
    assert ev["plan_md"].endswith("research/L_fs_tv09/plan.md")
    assert [p.rsplit("/", 1)[1] for p in ev["brief"]] == ["brief.md", "brief_pilot_fs_tv09.md"]
    assert [p.rsplit("/", 1)[1] for p in ev["source_notes"]] == ["source_notes_L_fs_tv09.md"]
    assert [p.rsplit("/", 1)[1] for p in ev["draft"]] == ["prose_fs_tv09.md"]
    assert ev["qa"][0].endswith("L_fs_tv09.qa_gate.json")
    assert rec["gates"]["qa_gate_file"] == {"status": "approved", "approved": True, "issues": [], "mp4_sha256": "abc"}
    assert rec["gates"]["seo"] == {"issues": []} and rec["disclosure"] == {"ai_faces": False, "ai_realistic": False}
    json.dumps(rec)


def test_build_thieu_du_lieu_ghi_unknown_khong_doan(tmp_path, monkeypatch):
    monkeypatch.setattr(CL, "lookup", lambda *a, **k: {"cach": None, "date": None, "recent": ["NGHICH_LY"]})
    rec = CR.build({"id": "L_x", "title": "T"}, "V", channel="bud", plan_dir=tmp_path / "khong_co", now=NOW)
    assert rec["plan_fields"] == {} and len(rec["plan_fields_missing"]) == 5
    assert rec["narrative_mode"]["cach"] == "UNKNOWN" and rec["narrative_mode"]["recent_of_channel"] == ["NGHICH_LY"]
    assert rec["script_source"] == "UNKNOWN" and rec["script"] == {"field": None, "lines": 0, "words": 0, "sha256": None}
    assert rec["evidence"] == {"plan_md": None, "brief": [], "source_notes": [], "draft": [], "qa": []}
    assert rec["gates"] == {"qa_gate_file": None}


def test_cach_ke_lay_tu_so_xoay_khi_plan_khong_ghi(tmp_path, monkeypatch):
    rot = tmp_path / "rot.json"
    V = CL._v3()
    a, b = V.CACH_KENH["FS"][:2]
    CL.record("FS", "L_fs_cu", a, rot)
    CL.record("FS", "L_fs_moi", b, rot)
    assert CL.lookup("FS", "L_fs_cu", rot)["cach"] == a           # tập cũ vẫn tra được nhờ "_by_id"
    assert CL.lookup("fs", "L_fs_moi", rot)["cach"] == b
    assert CL.lookup("FS", "L_fs_la", rot) == {"cach": None, "date": None, "recent": [b, a]}
    assert CL.pick("FS", rot) not in (a, b)                       # khoá "_by_id" không làm hỏng vòng xoay
    V.save_json(rot, {"BUD": {"last": "NGHICH_LY", "recent": ["NGHICH_LY"], "slug": "bud-kisa", "date": "2026-12-01"}})
    assert CL.lookup("BUD", "L_bud_kisa", rot)["cach"] == "NGHICH_LY"      # sổ do viet_loi_v3 ghi: slug kiểu bud-kisa
    assert CL.lookup("BUD", "L_bud_khac", rot)["cach"] is None
    real = CL.lookup
    monkeypatch.setattr(CL, "lookup", lambda ch, pid: real(ch, pid, rot))      # hồ sơ đọc đúng hàm của sổ xoay
    assert CR.narrative_mode({"id": "L_bud_kisa"}, "bud", "") == {"cach": "NGHICH_LY", "from": "sổ xoay cách kể", "date": "2026-12-01"}


def test_so_xoay_hong_khong_lam_hong_ho_so(monkeypatch):
    def boom(*a, **k):
        raise SystemExit("kênh lạ")
    monkeypatch.setattr(CL, "lookup", boom)
    got = CR.narrative_mode({"id": "x"}, "vsd", "")
    assert got["cach"] == "UNKNOWN" and "SystemExit" in got["note"]


def test_write_nguyen_tu_va_giu_lich_su_khi_dang_lai(tmp_path):
    out = tmp_path / "ops" / "creative"
    p = CR.write(out, {"id": "L_a/b", "video_id": "V1", "x": 1})
    assert p == out / "L_a_b.json" and json.loads(p.read_text(encoding="utf-8"))["video_id"] == "V1"
    assert p.read_text(encoding="utf-8").endswith("\n") and [f.name for f in out.iterdir()] == ["L_a_b.json"]   # không sót file tạm
    CR.write(out, {"id": "L_a/b", "video_id": "V1", "x": 2})                 # cùng video: ghi đè, không thêm lịch sử
    assert "history" not in json.loads(p.read_text(encoding="utf-8"))
    CR.write(out, {"id": "L_a/b", "video_id": "V2", "x": 3})                 # đăng lại thành video khác: giữ bản cũ
    rec = json.loads(p.read_text(encoding="utf-8"))
    assert rec["video_id"] == "V2" and [h["video_id"] for h in rec["history"]] == ["V1"] and rec["history"][0]["x"] == 2


def test_write_loi_giua_chung_khong_de_lai_file_do_va_giu_ban_cu(tmp_path, monkeypatch):
    out = tmp_path / "c"
    p = CR.write(out, {"id": "a", "video_id": "V1"})
    monkeypatch.setattr(os, "replace", lambda *a: (_ for _ in ()).throw(OSError("đĩa đầy")))
    with pytest.raises(OSError):
        CR.write(out, {"id": "a", "video_id": "V1", "moi": True})
    assert json.loads(p.read_text(encoding="utf-8")) == {"id": "a", "video_id": "V1"}
    assert [f.name for f in out.iterdir()] == ["a.json"]


def test_write_safe_khong_bao_gio_nem_loi(tmp_path, monkeypatch):
    logs = []
    blocker = tmp_path / "file"
    blocker.write_text("x", encoding="utf-8")
    assert CR.write_safe(blocker / "creative", {"id": "a"}, "V", channel="fs", log=logs.append) is None      # không tạo được thư mục
    assert len(logs) == 1 and logs[0].startswith("ghi hồ sơ sáng tạo lỗi:")
    assert CR.write_safe(tmp_path / "ok", {"id": "a"}, "V", channel="fs", log=lambda m: 1 / 0, khong_co_tham_so=1) is None   # log cũng hỏng
    p = CR.write_safe(tmp_path / "ok", {"id": "a", "script": ["x"]}, "V", channel="fs", log=logs.append)
    assert p and json.loads(p.read_text(encoding="utf-8"))["video_id"] == "V" and len(logs) == 1


def test_write_giu_history_khi_ghi_lai_cung_video_va_chiu_history_sai_kieu(tmp_path):
    out = tmp_path / "c"
    CR.write(out, {"id": "a", "video_id": "V1"})
    CR.write(out, {"id": "a", "video_id": "V2"})
    p = CR.write(out, {"id": "a", "video_id": "V2", "moi": True})          # ghi lại V2: lịch sử V1 phải còn
    rec = json.loads(p.read_text(encoding="utf-8"))
    assert rec["moi"] is True and [h["video_id"] for h in rec["history"]] == ["V1"]
    CR.write(out, {"id": "a", "video_id": "V3"})
    assert [h["video_id"] for h in json.loads(p.read_text(encoding="utf-8"))["history"]] == ["V1", "V2"]
    for bad in ("chuỗi", {"x": 1}, 5):                                     # history bị sửa tay sai kiểu: coi như rỗng
        p.write_text(json.dumps({"id": "a", "video_id": "V8", "history": bad}), encoding="utf-8")
        assert "history" not in json.loads(CR.write(out, {"id": "a", "video_id": "V8"}).read_text(encoding="utf-8"))
        p.write_text(json.dumps({"id": "a", "video_id": "V8", "history": bad}), encoding="utf-8")
        got = json.loads(CR.write(out, {"id": "a", "video_id": "V9"}).read_text(encoding="utf-8"))
        assert got["history"] == [{"id": "a", "video_id": "V8"}]


def test_bang_chung_khop_theo_ranh_gioi_chu_so_va_bo_ma_ngan(tmp_path):
    d = tmp_path / "long"
    pack = d / "research" / "pack"
    pack.mkdir(parents=True)
    for name in ("prose_fs_tv1.md", "prose_fs_tv10.md", "brief_fs_tv12.md", "nhap_L_fs_tv1.txt", "source_notes_xfs_tv1.md"):
        (pack / name).write_text("x", encoding="utf-8")
    for name in ("brief_fs_tv1.md", "brief_fs_tv10.md", "brief_pilot_b1.md", "brief_ab.md"):
        (d / name).write_text("x", encoding="utf-8")
    ev = CR.evidence({"id": "L_fs_tv1"}, d)
    assert [p.rsplit("/", 1)[1] for p in ev["draft"]] == ["nhap_L_fs_tv1.txt", "prose_fs_tv1.md"]
    assert [p.rsplit("/", 1)[1] for p in ev["brief"]] == ["brief_fs_tv1.md"] and ev["source_notes"] == []
    assert CR.evidence({"id": "b1"}, d)["brief"] == [] and CR.evidence({"id": "L_ab"}, d)["brief"] == []     # mã < 4 ký tự: không dò
    (d / "brief_a[b]c.md").write_text("x", encoding="utf-8")
    assert [p.rsplit("/", 1)[1] for p in CR.evidence({"id": "a[b]c"}, d)["brief"]] == ["brief_a[b]c.md"]     # ký tự đặc biệt được escape


def test_lookup_so_xoay_khop_tron_slug_chi_bo_tien_to_L(tmp_path):
    rot = tmp_path / "rot.json"
    V = CL._v3()
    V.save_json(rot, {"FS": {"last": "NGHICH_LY", "recent": ["NGHICH_LY"], "slug": "mao", "date": "2026-12-01"}})
    assert CL.lookup("FS", "L_fs_tuong_mao", rot)["cach"] is None          # hậu tố trùng không phải cùng tập
    assert CL.lookup("FS", "L_mao", rot)["cach"] == "NGHICH_LY" and CL.lookup("FS", "mao", rot)["cach"] == "NGHICH_LY"
    for slug in ("---", "", None):
        V.save_json(rot, {"FS": {"last": "NGHICH_LY", "recent": [], "slug": slug}})
        assert CL.lookup("FS", "L_fs_bat_ky", rot)["cach"] is None         # slug rỗng sau khi bỏ dấu: không khớp mọi id
        assert CL.lookup("FS", "L_", rot)["cach"] is None
