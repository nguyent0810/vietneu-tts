"""07/12/2026: nhãn AI mở rộng (ai_realistic), cổng quảng cáo và hồ sơ sáng tạo trên ĐƯỜNG ĐĂNG THẬT của từng uploader.
Auth + HTTP giả, thư mục tạm; không mạng, không credential."""
import argparse
import io
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest

import seo_check
import short_upload
import youtube_upload as upload
from pipelines.vsd import pipeline as vsd
from tools.publish import upload_bud, upload_fs, upload_long

REPO = Path(__file__).resolve().parents[1]
NOTICE = upload.AI_FACES_NOTICE
AI_MEDIA = {"1": {"kind": "local", "path": "output/cl_staging/long/research/ai_media/x/ai_01.png"}}


@pytest.fixture
def bodies(monkeypatch, tmp_path):
    """Thân request thật gửi đi (đã tuần tự hoá)."""
    sent = []

    def urlopen(req, **kwargs):
        assert req.full_url.startswith((upload.UPLOAD_INIT_URL, upload.VIDEOS_URL))
        sent.append(json.loads(req.data))
        response = io.BytesIO(b'{"id": "fake-video"}')
        response.headers = {"Location": "https://fake.invalid/session"}
        return response

    monkeypatch.setattr(upload.urllib.request, "urlopen", urlopen)
    monkeypatch.setattr(upload, "_refresh_or_raise", lambda *_: "fake-token")
    monkeypatch.setattr(upload, "_upload_chunks", lambda *a, **k: {"id": "fake-video"})
    monkeypatch.setattr(upload, "UPLOAD_LOG", tmp_path / "fake-upload-log.json")
    from library.tools import lib
    monkeypatch.setattr(lib, "enforce_lane", lambda *a, **k: None)
    return sent


def run_plan_uploader(monkeypatch, tmp_path, module, series, extra, *, seo_ok=False, stub_seo=False):
    """Chạy main() thật của upload_bud / upload_fs / upload_long trên một plan một dòng trong thư mục tạm."""
    monkeypatch.chdir(REPO)
    here = tmp_path / "plans"
    out = here / "out"
    out.mkdir(parents=True)
    (here / "thumbs").mkdir()
    from PIL import Image
    Image.new("RGB", (1280, 720), (20, 20, 20)).save(here / "thumbs" / "thumb.jpg")     # check_row thật đo kích thước thumbnail
    (out / "sample.mp4").write_bytes(b"fake-video")
    day = (datetime.now(timezone.utc) + timedelta(days=1)).date().isoformat()
    row = {"id": "sample", "title": "Tiêu đề", "tags": ["tag"], "day": day, "slot": "12:00", "style": "studio",
           "series": series, "script": ["Lời kể một.", "Lời kể hai."], "thumbnail": "thumb.jpg",
           "lane": "jataka" if series == "bud" else "tuoi", **extra}
    (here / "plan_test.json").write_text(json.dumps([row]), encoding="utf-8")
    for name, value in (("HERE", here), ("OUT", out), ("LEDGER", here / "uploaded.json")):
        monkeypatch.setattr(module, name, value)
    if hasattr(module, "PREDICTIONS"):
        monkeypatch.setattr(module, "PREDICTIONS", tmp_path / "ops" / "predictions.jsonl")
    args = SimpleNamespace(confirm=True, day=None, only=None, playlist=False, seo_ok=seo_ok, show=False, qa_skip=None,
                           no_prediction="test, không xét cổng dự đoán")
    monkeypatch.setattr(argparse.ArgumentParser, "parse_args", lambda *a, **k: args)
    import hf_coverage
    monkeypatch.setattr(hf_coverage, "occupied_slots", lambda *a: set())
    sys.path.insert(0, str(REPO / "tools" / "publish"))
    import short_loudness
    monkeypatch.setattr(short_loudness, "assert_ok", lambda *a, **k: None)
    if module is upload_long:
        if stub_seo:        # chỉ bỏ phần SEO từ khoá; cổng quảng cáo vẫn chạy thật trong check_row ở các bài khác
            monkeypatch.setattr(seo_check, "check_row", lambda *a: [])
        from tools.long import qa_gate
        monkeypatch.setattr(qa_gate, "upload_block_reason", lambda *a: None)
        monkeypatch.setattr(module, "chapters", lambda *a: ["0:00 Mở đầu"])
        monkeypatch.setattr(module, "credits", lambda *a, **k: "")
        monkeypatch.setattr(module, "music_line", lambda *a: "Nhạc thử")
        monkeypatch.setattr(module, "upload_thumbnail", lambda *a: None)
        monkeypatch.setattr(module, "mark_library_used", lambda *a: None)
    else:
        monkeypatch.setattr(module, "credits_for", lambda *a: "")
        monkeypatch.setattr(module, "music_cc", lambda *a: "Nhạc thử")
        monkeypatch.setattr(module.time, "sleep", lambda *a: None)
    return module.main()


def queue_vsd(monkeypatch, tmp_path, extra=None, packaging=None):
    """Đưa một mục VSD tới trạng thái rendered trong hàng đợi tạm."""
    monkeypatch.setattr(vsd, "BASE", tmp_path)
    monkeypatch.setattr(vsd, "QUEUED", tmp_path / "queue")
    monkeypatch.setattr(vsd, "LOG", tmp_path / "pipeline.jsonl")
    monkeypatch.setattr(vsd, "LEDGER", tmp_path / "uploaded.json")
    monkeypatch.setattr(vsd, "PREDICTIONS", tmp_path / "ops" / "predictions.jsonl")
    monkeypatch.setenv("VSD_NO_PREDICTION", "test, không xét cổng dự đoán")
    monkeypatch.setenv("VSD_CREDS", "/fake/not-read.json")
    monkeypatch.delenv("VSD_SEO_OK", raising=False)
    monkeypatch.setattr(vsd, "_remote_uploads", lambda *a: [])
    monkeypatch.setattr(vsd, "resolve_occupied", lambda *a: set())
    publish = (datetime.now(timezone.utc) + timedelta(days=1)).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    video = tmp_path / "sample.mp4"
    video.write_bytes(b"fake-video")
    item = {"id": "sample", "channel": "vsd", "lane": "vsd_su", "lines": ["Câu một.", "Câu hai."], "scenes": [], "out": str(video),
            "packaging": {"title": "Vì sao Thăng Long đổi tên?", "description_first_line": "Mô tả", "hashtags": ["#vsd"],
                          "sources": ["Nguồn"], "publish_slot_utc": publish, **(packaging or {})}, **(extra or {})}
    vsd._atomic_json(vsd._state_dir("rendered") / "sample.json", item)


def vsd_events(tmp_path):
    return [json.loads(x) for x in (tmp_path / "pipeline.jsonl").read_text(encoding="utf-8").splitlines()]


# ---------------- 1. nhãn AI: ai_faces HOẶC ai_realistic ----------------
@pytest.mark.parametrize("faces,realistic,expect", [(False, False, False), (True, False, True), (False, True, True),
                                                    (True, True, True), (None, "true", False), (1, None, False)])
def test_needs_ai_disclosure_chi_nhan_true_dung_kieu(faces, realistic, expect):
    assert upload.needs_ai_disclosure({"ai_faces": faces, "ai_realistic": realistic}) is expect
    assert upload.needs_ai_disclosure(ai_faces=faces, ai_realistic=realistic) is expect
    assert upload.needs_ai_disclosure({}) is False and upload.needs_ai_disclosure(None) is False


def test_description_notice_cho_ai_realistic_khong_lap():
    assert upload.synthetic_media_description("Mô tả", False, True) == f"Mô tả\n{NOTICE}"
    assert upload.synthetic_media_description(f"Mô tả\n{NOTICE}", True, True).count(NOTICE) == 1
    assert upload.synthetic_media_description("Mô tả", False, False) == "Mô tả"


@pytest.mark.parametrize("realistic,expect", [(True, True), (False, False), ("true", False)])
def test_upload_short_ai_realistic(bodies, tmp_path, realistic, expect):
    video = tmp_path / "v.mp4"
    video.write_bytes(b"x")
    short_upload.upload_short(str(video), "Tiêu đề", "Mô tả", ["tag"], None, "/fake/not-read.json", channel="bud",
                              lane="jataka", ai_realistic=realistic)
    assert bodies[0]["status"].get("containsSyntheticMedia") is (True if expect else None)
    assert (bodies[0]["snippet"]["description"].splitlines()[-1] == NOTICE) is expect


@pytest.mark.parametrize("module,series", [(upload_bud, "bud"), (upload_fs, "fs"), (upload_long, "bud"), (upload_long, "fs")])
@pytest.mark.parametrize("flags,expect", [({"ai_realistic": True}, True), ({"ai_faces": False, "ai_realistic": True}, True),
                                          ({"ai_faces": True, "ai_realistic": False}, True),
                                          ({"ai_faces": False, "ai_realistic": False}, False), ({}, False)])
def test_plan_uploaders_bat_nhan_khi_mot_trong_hai_co_true(bodies, monkeypatch, tmp_path, module, series, flags, expect):
    assert run_plan_uploader(monkeypatch, tmp_path, module, series, flags, stub_seo=True) == 0
    assert len(bodies) == 1
    assert bodies[0]["status"].get("containsSyntheticMedia") is (True if expect else None)
    assert (NOTICE in bodies[0]["snippet"]["description"]) is expect


@pytest.mark.parametrize("flags,missing", [({}, ["ai_faces", "ai_realistic"]), ({"ai_faces": True}, ["ai_realistic"]),
                                           ({"ai_faces": False, "ai_realistic": None}, ["ai_realistic"]),
                                           ({"ai_realistic": True}, ["ai_faces"])])
def test_upload_long_dung_khi_dung_anh_ai_ma_chua_khai_du(bodies, monkeypatch, tmp_path, capsys, flags, missing):
    assert run_plan_uploader(monkeypatch, tmp_path, upload_long, "fs", {"media": AI_MEDIA, **flags}, stub_seo=True) == 0
    out = capsys.readouterr().out
    assert bodies == [] and "(dừng) sample" in out
    for key in ("ai_faces", "ai_realistic"):
        assert (f'"{key}"' in out) is (key in missing)
    assert not (tmp_path / "plans" / "uploaded.json").exists()


def test_upload_long_dang_khi_da_khai_du_ca_hai(bodies, monkeypatch, tmp_path):
    row = {"media": AI_MEDIA, "ai_faces": False, "ai_realistic": True}
    assert run_plan_uploader(monkeypatch, tmp_path, upload_long, "fs", row, stub_seo=True) == 0
    assert bodies[0]["status"]["containsSyntheticMedia"] is True


@pytest.mark.parametrize("extra,flag,warned", [({}, True, True), ({"ai_realistic": None}, True, True),
                                               ({"ai_realistic": "false"}, True, True),
                                               ({"ai_realistic": False}, False, False), ({"ai_realistic": True}, True, False),
                                               ({"ai_realistic": False, "ai_faces": True}, True, False)])
def test_vsd_thieu_ai_realistic_thi_canh_bao_va_mac_dinh_true(bodies, monkeypatch, tmp_path, extra, flag, warned):
    queue_vsd(monkeypatch, tmp_path, extra)
    assert vsd.next_upload() == vsd.EXIT_OK          # thiếu khoá KHÔNG làm hỏng lượt đăng tự động
    assert bodies[0]["status"].get("containsSyntheticMedia") is (True if flag else None)
    assert (bodies[0]["snippet"]["description"].splitlines()[-1] == NOTICE) is flag
    assert any(e["result"] == "ai_realistic_missing_warn" for e in vsd_events(tmp_path)) is warned


# ---------------- 2. cổng quảng cáo trên đường đăng ----------------
BAD_TITLE = "Uống nước này chữa khỏi mất ngủ"


def test_upload_long_chan_tieu_de_hua_chua_benh_va_seo_ok_cho_qua(bodies, monkeypatch, tmp_path, capsys):
    assert run_plan_uploader(monkeypatch, tmp_path, upload_long, "bud", {"title": BAD_TITLE}) == 0      # check_row THẬT
    out = capsys.readouterr().out
    assert bodies == [] and "seo ERROR AD_MEDICAL_CLAIM" in out and "seo_check báo ERROR" in out
    assert run_plan_uploader(monkeypatch, tmp_path / "b", upload_long, "bud", {"title": BAD_TITLE}, seo_ok=True) == 0
    assert len(bodies) == 1 and bodies[0]["snippet"]["title"] == BAD_TITLE


def test_upload_long_chu_thumbnail_cung_bi_soat(bodies, monkeypatch, tmp_path, capsys):
    assert run_plan_uploader(monkeypatch, tmp_path, upload_long, "fs", {"thumb_text": ["TRÚNG SỐ", "tuổi Mão"]}) == 0
    assert bodies == [] and "AD_LOTTERY" in capsys.readouterr().out


@pytest.mark.parametrize("module,series", [(upload_bud, "bud"), (upload_fs, "fs")])
def test_short_uploader_chan_va_seo_ok_cho_qua(bodies, monkeypatch, tmp_path, capsys, module, series):
    assert run_plan_uploader(monkeypatch, tmp_path, module, series, {"title": "Tuổi Mão đánh con gì hôm nay?"}) == 0
    out = capsys.readouterr().out
    assert bodies == [] and "AD_LOTTERY" in out and "CHẶN quảng cáo" in out
    assert run_plan_uploader(monkeypatch, tmp_path / "b", module, series, {"title": "Tuổi Mão đánh con gì hôm nay?"}, seo_ok=True) == 0
    assert len(bodies) == 1


@pytest.mark.parametrize("module,series,title", [(upload_bud, "bud", "Lời Phật dạy về buông bỏ"),
                                                 (upload_fs, "fs", "Tuổi Mão 2027: tài lộc và con số may mắn"),
                                                 (upload_long, "fs", "Tuổi Mão 2027: vận hạn, tài lộc, tình duyên"),
                                                 (upload_long, "bud", "Lời Phật dạy về sinh tử và cái chết")])
def test_tieu_de_binh_thuong_khong_bi_chan(bodies, monkeypatch, tmp_path, capsys, module, series, title):
    assert run_plan_uploader(monkeypatch, tmp_path, module, series, {"title": title}) == 0      # check_row / ad_lint THẬT
    assert " AD_" not in capsys.readouterr().out            # không có cảnh báo / lỗi quảng cáo nào
    assert len(bodies) == 1 and bodies[0]["snippet"]["title"] == title


def test_vsd_chan_muc_co_chu_khong_hop_quang_cao(bodies, monkeypatch, tmp_path):
    queue_vsd(monkeypatch, tmp_path, {"ai_realistic": False}, {"title": "Cảnh chặt đầu ở pháp trường"})
    assert vsd.next_upload() == vsd.EXIT_ITEM_FAIL
    assert bodies == [] and (tmp_path / "queue" / "failed" / "sample.json").exists()
    assert "AD_GORE" in json.loads((tmp_path / "queue" / "failed" / "sample.log.json").read_text(encoding="utf-8"))["reason"]
    assert not (tmp_path / "uploaded.json").exists()


@pytest.mark.parametrize("how", ["flag", "env", "packaging"])
def test_vsd_vuot_cong_quang_cao(bodies, monkeypatch, tmp_path, how):
    queue_vsd(monkeypatch, tmp_path, {"ai_realistic": False},
              {"title": "Cảnh chặt đầu ở pháp trường", **({"seo_ok": True} if how == "packaging" else {})})
    if how == "env":
        monkeypatch.setenv("VSD_SEO_OK", "1")
    assert vsd.next_upload(seo_ok=how == "flag") == vsd.EXIT_OK
    assert len(bodies) == 1 and any(e["result"] == "ad_lint_skipped" for e in vsd_events(tmp_path))


def test_vsd_cli_co_co_seo_ok(monkeypatch):
    seen = {}
    monkeypatch.setattr(vsd, "next_upload", lambda *a: seen.setdefault("args", a) and vsd.EXIT_EMPTY)
    assert vsd.main(["next-upload", "--seo-ok"]) == 0
    assert seen["args"][3] is True


# ---------------- 3. hồ sơ sáng tạo ghi lúc đăng thành công ----------------
def test_upload_long_ghi_ho_so_sang_tao(bodies, monkeypatch, tmp_path, capsys):
    row = {"media": AI_MEDIA, "ai_faces": False, "ai_realistic": True, "cach": "NGHICH_LY", "script_source": "agy v3 + Lead biên tập",
           "plan_fields": {"dang": "tra cứu", "khuon": "bảng H12", "cum_cau": "tuổi mão 2027", "lang_kinh": "người đi làm",
                           "bang_chung_cau": "autocomplete"}}
    assert run_plan_uploader(monkeypatch, tmp_path, upload_long, "fs", row) == 0
    rec = json.loads((tmp_path / "ops" / "creative" / "sample.json").read_text(encoding="utf-8"))
    assert rec["video_id"] == "fake-video" and rec["channel"] == "fs" and rec["id"] == "sample"
    assert rec["plan_fields"]["khuôn"] == "bảng H12" and rec["experiment"] == "H12" and rec["plan_fields_missing"] == []
    assert rec["narrative_mode"] == {"cach": "NGHICH_LY", "from": "plan.cach"}
    assert rec["script_source"] == "agy v3 + Lead biên tập"
    assert rec["script"]["lines"] == 2 and len(rec["script"]["sha256"]) == 64
    assert rec["disclosure"] == {"ai_faces": False, "ai_realistic": True, "contains_synthetic_media": True}
    assert {i["code"] for i in rec["gates"]["seo"]["issues"]} >= {"KEYWORD_MISSING"}        # tóm tắt lint đã tính lúc đăng
    assert rec["gates"]["qa"] == {"blocked_reason": None, "skipped_with": None}
    assert rec["publish_at"].endswith("T12:00:00Z") and rec["recorded_at"]
    assert "hồ sơ sáng tạo" in capsys.readouterr().out


def test_upload_long_ghi_ho_so_loi_van_dang_xong(bodies, monkeypatch, tmp_path, capsys):
    from tools.ops import creative_record
    monkeypatch.setattr(creative_record, "build", lambda *a, **k: 1 / 0)
    assert run_plan_uploader(monkeypatch, tmp_path, upload_long, "fs", {}) == 0
    assert len(bodies) == 1
    assert json.loads((tmp_path / "plans" / "uploaded.json").read_text(encoding="utf-8")) == {"sample": "fake-video"}
    assert "ghi hồ sơ sáng tạo lỗi: ZeroDivisionError" in capsys.readouterr().out


def test_vsd_ghi_ho_so_sang_tao(bodies, monkeypatch, tmp_path):
    queue_vsd(monkeypatch, tmp_path, {"ai_faces": True})
    assert vsd.next_upload() == vsd.EXIT_OK
    rec = json.loads((tmp_path / "ops" / "creative" / "sample.json").read_text(encoding="utf-8"))
    assert rec["video_id"] == "fake-video" and rec["channel"] == "vsd" and rec["title"] == "Vì sao Thăng Long đổi tên?"
    assert rec["script"]["field"] == "lines" and rec["script"]["lines"] == 2
    assert rec["disclosure"] == {"ai_faces": True, "ai_realistic": None, "contains_synthetic_media": True}
    assert rec["plan_fields_missing"] is None and "lease" not in json.dumps(rec)
    assert rec["gates"]["prediction"]["skipped_with"] == "test, không xét cổng dự đoán"


def test_vsd_ghi_ho_so_loi_khong_lam_hong_luot_dang(bodies, monkeypatch, tmp_path):
    queue_vsd(monkeypatch, tmp_path, {"ai_realistic": False})
    monkeypatch.setattr(vsd, "_creative_record", lambda: 1 / 0)
    assert vsd.next_upload() == vsd.EXIT_OK
    assert (tmp_path / "queue" / "uploaded" / "sample.json").exists()
    assert json.loads((tmp_path / "uploaded.json").read_text(encoding="utf-8"))[0]["video_id"] == "fake-video"
    assert any(e["result"] == "creative_record_failed" for e in vsd_events(tmp_path))


@pytest.mark.parametrize("module,series", [(upload_bud, "bud"), (upload_fs, "fs")])
def test_short_uploader_ghi_ho_so_sang_tao(bodies, monkeypatch, tmp_path, capsys, module, series):
    row = {"ai_faces": True, "narrative_structure": "hoi_dap", "title": "3 con giáp coi chừng đột tử"}     # WARN, không chặn
    assert run_plan_uploader(monkeypatch, tmp_path, module, series, row) == 0
    rec = json.loads((tmp_path / "ops" / "creative" / "sample.json").read_text(encoding="utf-8"))
    assert rec["video_id"] == "fake-video" and rec["channel"] == series and rec["kind"] == "short"
    assert rec["plan_fields_missing"] is None                   # Short không bị coi là thiếu 5 trường plan của Long
    assert rec["narrative_mode"] == {"cach": "hoi_dap", "from": "plan.narrative_structure"}
    assert rec["script"]["lines"] == 2 and len(rec["script"]["sha256"]) == 64
    assert rec["disclosure"] == {"ai_faces": True, "ai_realistic": None, "contains_synthetic_media": True}
    assert [i["code"] for i in rec["gates"]["seo"]["issues"]] == ["AD_FEAR_BAIT"] and rec["gates"]["seo"]["seo_ok_flag"] is False
    assert rec["gates"]["loudness"] == {"blocked_reason": None} and rec["publish_at"].endswith("T12:00:00Z")
    assert "hồ sơ sáng tạo" in capsys.readouterr().out


@pytest.mark.parametrize("module,series", [(upload_bud, "bud"), (upload_fs, "fs")])
def test_short_uploader_ghi_ho_so_loi_van_dang_xong(bodies, monkeypatch, tmp_path, capsys, module, series):
    from tools.ops import creative_record
    monkeypatch.setattr(creative_record, "write_safe", lambda *a, **k: 1 / 0)
    assert run_plan_uploader(monkeypatch, tmp_path, module, series, {}) == 0
    assert len(bodies) == 1
    assert json.loads((tmp_path / "plans" / "uploaded.json").read_text(encoding="utf-8")) == {"sample": "fake-video"}
    assert "ghi hồ sơ sáng tạo lỗi" in capsys.readouterr().out


def test_vsd_muc_khong_co_khoa_id_van_ghi_ho_so_theo_ten_file(bodies, monkeypatch, tmp_path):
    queue_vsd(monkeypatch, tmp_path, {"ai_realistic": False})
    p = tmp_path / "queue" / "rendered" / "sample.json"
    item = json.loads(p.read_text(encoding="utf-8"))
    del item["id"]
    vsd._atomic_json(p, item)
    assert vsd.next_upload() == vsd.EXIT_OK
    out = tmp_path / "ops" / "creative"
    assert [f.name for f in out.iterdir()] == ["sample.json"]              # không rơi vào unknown.json
    rec = json.loads((out / "sample.json").read_text(encoding="utf-8"))
    assert rec["id"] == "sample" and rec["kind"] == "short"
