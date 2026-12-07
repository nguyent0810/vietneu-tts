"""Chặn render lại / sửa video đã đăng (mượn từ creator_v2 #652). Không gọi mạng: mọi fetch đều giả."""
from __future__ import annotations

import json
import sys
from unittest.mock import MagicMock

import pytest

import hf_batch_render as HBR
from tools.long_packaging import apply_meta as AM
from tools.long_packaging import reschedule as RS
from tools.long_packaging.published_guard import PublishedVideoError

# visual rỗng: qua được cổng "đã đăng" thì render_one dừng ngay ở cổng kế tiếp, không dựng gì
ROW = {"id": "L_fs_99", "visuals": {"7": {"type": "timeline"}}}


@pytest.fixture
def ledger(tmp_path, monkeypatch):
    f = tmp_path / "uploaded.json"
    f.write_text(json.dumps({"L_fs_99": "VID99"}), encoding="utf-8")
    monkeypatch.setattr(HBR, "LONG_UPLOADED", f)
    return f


def test_render_plan_da_dang_bi_chan(ledger, tmp_path):
    ok, note = HBR.render_one(dict(ROW), tmp_path, "draft")
    assert ok is False and note.startswith("đã đăng") and "VID99" in note and "--allow-published" in note


def test_render_plan_chua_dang_khong_bi_chan(ledger, tmp_path):
    ok, note = HBR.render_one({**ROW, "id": "L_fs_100"}, tmp_path, "draft")
    assert ok is False and note.startswith("visual_rong")


def test_render_co_ly_do_thi_qua_va_in_ly_do(ledger, tmp_path, capsys):
    ok, note = HBR.render_one(dict(ROW), tmp_path, "draft", allow_published="PO duyệt sửa lỗi chính tả 07/12")
    assert note.startswith("visual_rong")          # đã qua cổng đã đăng
    assert "PO duyệt sửa lỗi chính tả 07/12" in capsys.readouterr().out


def test_render_ly_do_rong_la_loi(ledger, tmp_path, monkeypatch):
    ok, note = HBR.render_one(dict(ROW), tmp_path, "draft", allow_published="  ")
    assert ok is False and "lý do không rỗng" in note
    monkeypatch.setattr(sys, "argv", ["hf_batch_render.py", str(tmp_path / "plans"), "--allow-published", ""])
    with pytest.raises(SystemExit) as exc:
        HBR.main()
    assert exc.value.code == 2 and not (tmp_path / "plans").exists()


def test_so_da_dang_hong_thi_chan(ledger, tmp_path):
    ledger.write_text("{ hỏng", encoding="utf-8")
    ok, note = HBR.render_one(dict(ROW), tmp_path, "draft")
    assert ok is False and "không đọc được sổ đã đăng" in note


def test_khong_co_so_thi_khong_chan(tmp_path, monkeypatch):
    monkeypatch.setattr(HBR, "LONG_UPLOADED", tmp_path / "khong_co.json")
    assert HBR.published_block("L_fs_99") is None


@pytest.mark.parametrize("body", ["[]", "null", '"L_fs_99"', "7"])
def test_so_da_dang_sai_kieu_json_thi_chan(ledger, tmp_path, body):
    ledger.write_text(body, encoding="utf-8")
    ok, note = HBR.render_one(dict(ROW), tmp_path, "draft")
    assert ok is False and "sai định dạng" in note
    assert "sai định dạng" in HBR.published_block("L_fs_100", "có lý do cũng không qua sổ hỏng")


@pytest.mark.parametrize("row", [dict(ROW), {**ROW, "chapters": [{"title": "c1"}]}])
def test_remix_audio_plan_da_dang_bi_chan(ledger, tmp_path, monkeypatch, row):
    remix_long = MagicMock(return_value=(True, "xong"))
    monkeypatch.setattr(HBR, "remix_long", remix_long)
    (tmp_path / "L_fs_99.mp4").write_bytes(b"video da dang")
    ok, note = HBR.remix_audio(row, tmp_path)
    assert ok is False and note.startswith("đã đăng") and remix_long.call_count == 0
    assert (tmp_path / "L_fs_99.mp4").read_bytes() == b"video da dang"
    ok, note = HBR.remix_audio(row, tmp_path, allow_published=" ")
    assert ok is False and "lý do không rỗng" in note and remix_long.call_count == 0


def test_remix_audio_co_ly_do_thi_qua(ledger, tmp_path, monkeypatch, capsys):
    remix_long = MagicMock(return_value=(True, "xong"))
    monkeypatch.setattr(HBR, "remix_long", remix_long)
    ok, note = HBR.remix_audio({**ROW, "chapters": [{"title": "c1"}]}, tmp_path, allow_published="PO duyệt đổi nhạc")
    assert (ok, note) == (True, "xong") and remix_long.call_count == 1
    assert "PO duyệt đổi nhạc" in capsys.readouterr().out
    assert HBR.remix_audio({**ROW, "id": "L_fs_100"}, tmp_path) == (True, "bỏ qua (chưa render)")   # chưa đăng: như cũ


def test_main_remix_audio_truyen_allow_published(ledger, tmp_path, monkeypatch):
    seen = []
    monkeypatch.setattr(HBR, "load_rows", lambda d: [dict(ROW)])
    monkeypatch.setattr(HBR, "remix_audio", lambda row, out, allow=None: (seen.append(allow), (True, "xong"))[1])
    monkeypatch.setattr(sys, "argv", ["hf_batch_render.py", str(tmp_path), "--remix-audio",
                                      "--allow-published", "PO duyệt"])
    HBR.main()
    assert seen == ["PO duyệt"]


# ---------------- apply_meta ----------------
ITEMS = [
    {"key": "L_fs_18", "video_id": "v_private", "title": "Tiêu đề mới A", "desc_head": "Mở đầu A.", "tags": ["a"]},
    {"key": "L_fs_19", "video_id": "v_public", "title": "Tiêu đề mới B", "desc_head": "Mở đầu B.", "tags": ["b"]},
]


def _fetch(video_id, _token):
    return {"snippet": {"title": "cũ", "description": "Mô tả cũ.\n\n00:00 Mở", "tags": []},
            "status": {"privacyStatus": "public" if video_id == "v_public" else "private"}}


def test_apply_meta_tu_choi_video_cong_khai_truoc_khi_sua_cai_nao(tmp_path):
    update = MagicMock()
    with pytest.raises(PublishedVideoError, match="v_public"):
        AM.apply_metadata(ITEMS, confirm=True, backup_file=tmp_path / "b.json", fetch_fn=_fetch,
                          update_fn=update, refresh_fn=lambda c: "tok")
    assert update.call_count == 0 and not (tmp_path / "b.json").exists()


def test_apply_meta_video_private_qua(tmp_path):
    update = MagicMock()
    AM.apply_metadata(ITEMS[:1], confirm=True, backup_file=tmp_path / "b.json", fetch_fn=_fetch,
                      update_fn=update, refresh_fn=lambda c: "tok")
    assert update.call_count == 1 and update.call_args.args[0] == "v_private"


def test_apply_meta_co_ly_do_thi_qua_ly_do_rong_la_loi(tmp_path, capsys):
    update = MagicMock()
    AM.apply_metadata(ITEMS, confirm=True, backup_file=tmp_path / "b.json", fetch_fn=_fetch, update_fn=update,
                      refresh_fn=lambda c: "tok", allow_edit_published="PO duyệt đổi tiêu đề")
    assert update.call_count == 2 and "PO duyệt đổi tiêu đề" in capsys.readouterr().out
    with pytest.raises(ValueError, match="lý do không rỗng"):
        AM.apply_metadata(ITEMS, fetch_fn=_fetch, update_fn=update, refresh_fn=lambda c: "tok",
                          allow_edit_published=" ")
    assert update.call_count == 2
    with pytest.raises(SystemExit):
        AM.main(["--meta", str(tmp_path / "khong_doc.json"), "--allow-edit-published", ""])


# ---------------- reschedule ----------------
CURRENT = {"fs": [
    {"key": "V1", "id": "v_private", "when": "2026-12-10T13:00:00Z", "title": "Vid 1"},
    {"key": "V2", "id": "v_public", "when": "2026-12-12T13:00:00Z", "title": "Vid 2"},
]}
SCHEDULE = {"fs": {"V1": "12-14", "V2": "12-16"}}


def test_reschedule_tu_choi_video_cong_khai_truoc_khi_doi_cai_nao(tmp_path):
    update = MagicMock()
    with pytest.raises(PublishedVideoError, match="v_public"):
        RS.reschedule_videos(SCHEDULE, CURRENT, confirm=True, recovery_file=tmp_path / "r.json", update_fn=update,
                             fetch_fn=_fetch, refresh_fn=lambda c: "tok")
    assert update.call_count == 0 and not (tmp_path / "r.json").exists()


def test_reschedule_video_private_qua_va_khong_hoi_video_khong_doi(tmp_path):
    update, fetch = MagicMock(), MagicMock(side_effect=_fetch)
    RS.reschedule_videos({"fs": {"V1": "12-14"}}, CURRENT, confirm=True, recovery_file=tmp_path / "r.json",
                         update_fn=update, fetch_fn=fetch, refresh_fn=lambda c: "tok")
    assert update.call_count == 1 and [c.args[0] for c in fetch.call_args_list] == ["v_private"]


def test_reschedule_co_ly_do_thi_qua_ly_do_rong_la_loi(tmp_path, capsys):
    update = MagicMock()
    RS.reschedule_videos(SCHEDULE, CURRENT, confirm=True, recovery_file=tmp_path / "r.json", update_fn=update,
                         fetch_fn=_fetch, refresh_fn=lambda c: "tok", allow_edit_published="PO duyệt dời")
    assert update.call_count == 2 and "PO duyệt dời" in capsys.readouterr().out
    with pytest.raises(ValueError, match="lý do không rỗng"):
        RS.reschedule_videos(SCHEDULE, CURRENT, update_fn=update, allow_edit_published="")
    with pytest.raises(SystemExit):
        RS.main([str(tmp_path / "khong_doc.json"), "--allow-edit-published", ""])


def test_reschedule_doc_trang_thai_tu_dong_lich_khi_khong_fetch():
    rows = {"V2": {"id": "v_public", "when": "2026-12-12T13:00:00Z", "privacyStatus": "public"}}
    with pytest.raises(PublishedVideoError):
        RS.reschedule_channel("fs", {"V2": "12-16"}, rows, "cred")


def test_reschedule_nhieu_kenh_chan_truoc_khi_doi_kenh_nao(tmp_path):
    """fs toàn private đứng trước, bud có video công khai: không dời video nào, không ghi sổ khôi phục."""
    current = {
        "fs": [{"key": "F1", "id": "v_private", "when": "2026-12-10T13:00:00Z", "title": "FS 1"}],
        "bud": [{"key": "B1", "id": "v_public", "when": "2026-12-12T13:00:00Z", "title": "BUD 1"}],
    }
    schedule = {"fs": {"F1": "12-14"}, "bud": {"B1": "12-16"}}
    update, fetch = MagicMock(), MagicMock(side_effect=_fetch)
    with pytest.raises(PublishedVideoError, match="v_public"):
        RS.reschedule_videos(schedule, current, confirm=True, recovery_file=tmp_path / "r.json", update_fn=update,
                             fetch_fn=fetch, refresh_fn=lambda c: "tok")
    assert update.call_count == 0 and not (tmp_path / "r.json").exists()
    # có lý do: dời cả hai, mỗi video chỉ hỏi YouTube một lần (không kiểm lặp trong reschedule_channel)
    fetch.reset_mock()
    RS.reschedule_videos(schedule, current, confirm=True, recovery_file=tmp_path / "r.json", update_fn=update,
                         fetch_fn=fetch, refresh_fn=lambda c: "tok", allow_edit_published="PO duyệt")
    assert update.call_count == 2 and fetch.call_count == 2 and (tmp_path / "r.json").exists()
