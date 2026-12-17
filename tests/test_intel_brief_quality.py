"""#897: bản tin sáng 17/12 có (1) chữ Hán/Pháp trong lời Llama, (2) đề rác là truyện mạng nối tiếp ("Phong Thủy Chi
Vương ... Tập 668"), (3) "Điều có thể học" rút từ n=1. Không mạng: Workers AI là máy chủ giả trên 127.0.0.1."""
from __future__ import annotations

import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT, Path(__file__).resolve().parent):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from intel import config, noise, store  # noqa: E402
from intel.report import brief  # noqa: E402
from intel.report.vi_lang import foreign  # noqa: E402
from intel.score import rising, topics  # noqa: E402
from intel.store import iso  # noqa: E402
from test_intel_brief import BIG, DAY, FakeWorkersAI, env_for, good_answer, home, read  # noqa: E402,F401
from test_intel_brief_hot import flat, put, section, summary  # noqa: E402


@pytest.fixture
def ai():
    server = FakeWorkersAI()
    yield server
    server.close()


# ---------------- (1) lẫn tiếng ----------------
@pytest.mark.parametrize("text", [
    "bạn có thể tìm hiểu về ý nghĩa và cách庆祝 của ngày này",          # nguyên văn bản tin 17/12
    "Rằm Tháng Mười Một Âm Lịch 2026: Ý Nghĩa Và Cách Célébration",     # nguyên văn bản tin 17/12
    "Lễ hội façade của năm", "Tết über vui", "운세 năm mới", "おみくじ đầu năm",
    "The secret of phong thủy", "Bí quyết pour bạn"])
def test_foreign_text_is_caught(text):
    assert foreign(text)


@pytest.mark.parametrize("text", [
    "Tuổi nào xông nhà Tết 2027 cho bạn?", "Vía Phật A Di Đà: bạn nên làm gì?",
    "Kênh có thể thử giữ 100% khung có chữ trên hình trong 60 s đầu", "Short 30–45 s trên YouTube và TikTok",
    "Nghiêng mình trước những người khuyết danh", "Quỷ Cốc Tử, giường, quốc, nghĩa, khuya, ngoằn ngoèo",
    "Thứ Năm ngày 17 tháng 12: Đức Phật thành đạo", "Độ to -18,3 LUFS"])
def test_vietnamese_text_passes(text):
    assert not foreign(text)


def test_mixed_language_lines_are_rewritten_once_then_dropped(home, ai):
    def answer(prompt: str) -> str:
        if prompt.startswith("Viết lại chỉ bằng tiếng Việt"):
            if "庆祝" in prompt:                                     # lần viết lại sạch: dùng
                return json.dumps({"goc_ke": "Kể theo từng tuổi hợp xông nhà cho bạn",
                                   "tieu_de": "Tuổi nào xông nhà Tết cho bạn?"}, ensure_ascii=False)
            return json.dumps({"goc_ke": "Bảng ngày cưới đẹp", "tieu_de": "Ngày Cưới Và Cách Célébration"},
                              ensure_ascii=False)                     # vẫn lẫn tiếng: bỏ cả hai dòng của đề
        if "Kênh: FS" in prompt:
            return json.dumps({"goi_y": [
                {"so": 1, "goc_ke": "Bạn có thể tìm hiểu cách庆祝 xông nhà", "tieu_de": "Tuổi xông nhà Tết"},
                {"so": 3, "goc_ke": "Bảng ngày cưới đẹp", "tieu_de": "Ngày Cưới Tháng Chạp: Ý Nghĩa Và Cách Célébration"},
                {"so": 2, "goc_ke": "Kể tử vi Kỷ Mùi cho bạn", "tieu_de": "Tử vi Kỷ Mùi cho bạn"}]}, ensure_ascii=False)
        return good_answer(prompt)

    ai.answers[BIG] = answer
    brief.run(DAY, env_for(home, ai), log=lambda text: None)
    fs = section(read(home), "FS", "BUD")
    assert "庆祝" not in fs and "Célébration" not in fs
    assert "Góc kể: Kể theo từng tuổi hợp xông nhà cho bạn" in fs and "Tiêu đề gợi ý: Tuổi nào xông nhà Tết cho bạn?" in fs
    block = fs.split("**Đề:** Ngày tốt cưới hỏi tháng Chạp", 1)[1].split("**Đề:**", 1)[0]
    assert "Góc kể" not in block and "Tiêu đề gợi ý" not in block          # cả hai dòng của đề hỏng đều bỏ
    assert "Bằng chứng: [video đối thủ](https://youtu.be/CCCCCCCCCCC)" in block   # đề + bằng chứng vẫn giữ
    assert "Góc kể: Kể tử vi Kỷ Mùi cho bạn" in fs                           # đề sạch không bị hỏi lại
    assert "_Máy bỏ góc kể và tiêu đề của 1 đề vì mô hình viết lẫn tiếng nước ngoài" in fs
    rewrites = [b for _, _, b in ai.requests if b["messages"][1]["content"].startswith("Viết lại chỉ bằng tiếng Việt")]
    assert len(rewrites) == 2 and rewrites[0]["messages"][0]["content"] == brief.REWRITE_SYSTEM


def test_rewrite_failure_drops_lines_without_crashing(home, ai):
    def answer(prompt: str) -> str:
        if prompt.startswith("Viết lại"):
            return "không có JSON"
        if "Kênh: FS" in prompt:
            return json.dumps({"goi_y": [{"so": 1, "goc_ke": "cách庆祝 Tết", "tieu_de": "Tuổi xông nhà Tết"}]},
                              ensure_ascii=False)
        return good_answer(prompt)

    ai.answers[BIG] = answer
    brief.run(DAY, env_for(home, ai), log=lambda text: None)
    fs = section(read(home), "FS", "BUD")
    assert "**Đề:** Tuổi xông nhà Tết 2027" in fs and "- Góc kể:" not in fs and "- Tiêu đề gợi ý:" not in fs


# ---------------- (2) truyện / phim nối tiếp ----------------
REAL = ("Phong Thủy Chi Vương - Tôi Là Tái Sinh Của Nàng Tiên Cáo | Ca Tang Đòi Mạng Lưu Hạo | Tập 668")


@pytest.mark.parametrize("text", [REAL, "phong thủy chi vương tập 694", "Truyện ma phần 2", "Kiếm Lai chap 120",
                                  "Thần y ep 12", "Đấu Phá Thương Khung Tập  45"])
def test_episode_markers_are_serial(text):
    assert noise.serial(text)


@pytest.mark.parametrize("text", ["tử vi ngày 17 tháng 12", "Tử vi tuổi Kỷ Mùi 2027", "4 Con Giáp May Mắn Nhất Tháng 11",
                                  "Rằm tháng Mười Một âm lịch 2026", "top 5 con giáp", "phần mộ tổ tiên", "tập khí công"])
def test_normal_topics_are_not_serial(text):
    assert not noise.serial(text, noise.serial_stems([text]))


def test_three_variants_differing_only_by_number_make_a_series():
    phrases = ["phong thủy chi vương 712", "phong thủy chi vương tập 694", "phong thủy chi vương tập 695",
               "tử vi ngày 17 tháng 12", "tử vi ngày 18 tháng 12", "tử vi ngày 19 tháng 12",
               "tử vi tuổi Tý 2025", "tử vi tuổi Tý 2026", "tử vi tuổi Tý 2027", "hướng bếp 2 lớp", "phong thủy 2"]
    stems = noise.serial_stems(phrases)
    assert stems == frozenset({"phong thủy chi vương"})
    assert noise.serial("phong thủy chi vương", stems) and noise.serial("Phong Thủy Chi Vương - Tôi Là Tái Sinh", stems)
    assert not noise.serial("phong thủy chi vương giả", stems) and not noise.serial("tử vi ngày 20 tháng 12", stems)
    assert noise.serial_stems(phrases[:2]) == frozenset()                      # 2 biến thể: chưa đủ gọi là nối tiếp


NOW = datetime(2026, 12, 17, 0, 30, tzinfo=timezone.utc)


def test_scoring_drops_serial_story_topics(tmp_path):
    conn = store.open_db(tmp_path / "intel.sqlite", NOW)
    cfg = config.load("fs")
    for rank, phrase in enumerate(["phong thủy chi vương", "phong thủy chi vương 712", "phong thủy chi vương tập 694",
                                   "phong thủy chi vương tập 695", "phong thủy nhà bếp tuổi mão"], start=1):
        conn.execute("INSERT INTO suggest_obs (kenh, seed, phrase, rank, observed_at) VALUES ('fs', 'phong thủy c', ?, ?, ?)",
                     (phrase, rank, iso(NOW - timedelta(hours=2))))
    result = topics.score_channel(conn, cfg, NOW, ratios={}, env={}, persist=False)
    labels = [c.label.lower() for c in result.candidates]
    assert not any("chi vương" in label for label in labels)
    assert labels == ["phong thủy nhà bếp tuổi mão"] and result.dropped_noise == 4
    phrases = [item["phrase"] for item in rising.channel(conn, cfg, NOW, env={})["items"]]
    assert not any("chi vương" in phrase for phrase in phrases)
    conn.close()


# ---------------- (3) "Điều có thể học" cần n >= 5 ----------------
def learn_answer(prompt: str) -> str:
    if "Số đo video đối thủ" in prompt:
        return json.dumps({"hoc": ["Thử để chữ trên hình như 50% khung của đối thủ.", "Thử cách庆祝 50% khung."]},
                          ensure_ascii=False)
    return good_answer(prompt)


def test_learn_needs_five_measured_videos(home, ai):
    put(home, summary())                                   # FS 3 video, BUD 1 video
    ai.answers[BIG] = learn_answer
    brief.run(DAY, env_for(home, ai), log=lambda text: None)
    text = read(home)
    fs, bud = section(text, "FS", "BUD"), section(text, "BUD", "VSD")
    assert "Điều có thể học: chưa đủ mẫu (đo 3 video, cần ít nhất 5)." in fs
    assert "Điều có thể học: chưa đủ mẫu (đo 1 video, cần ít nhất 5)." in bud
    assert "| Chữ / phút |" in fs                                               # bảng số vẫn chép
    assert not any("Số đo video đối thủ" in b["messages"][1]["content"] for _, _, b in ai.requests)


def test_learn_written_at_five_videos_and_foreign_lines_dropped(home, ai):
    data = summary()
    data["videos"] += [{"video_id": f"{c * 11}", "kenh": "fs", "format": "short", "r": 2.0, "views": 500, "flat": flat()}
                       for c in "EF"]
    put(home, data)
    ai.answers[BIG] = learn_answer
    brief.run(DAY, env_for(home, ai), log=lambda text: None)
    fs = section(read(home), "FS", "BUD")
    assert "đo trên 5 video" in fs and f"Điều có thể học (mô hình {BIG} viết từ bảng trên):" in fs
    assert "- Thử để chữ trên hình như 50% khung của đối thủ." in fs and "庆祝" not in fs and "Máy bỏ 1 dòng" in fs
