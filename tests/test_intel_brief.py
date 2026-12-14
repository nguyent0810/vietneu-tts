"""intel/report/brief.py (PO 14/12, #778): bản tin sáng TƯ VẤN qua Cloudflare Workers AI. Không mạng: Workers AI là
máy chủ giả trên 127.0.0.1; khoá chỉ đến từ biến môi trường giả."""
from __future__ import annotations

import json
import sys
import threading
from datetime import date
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from intel import cli  # noqa: E402
from intel.report import brief  # noqa: E402

DAY = date(2026, 12, 14)
ACCOUNT, TOKEN = "acc0123456789abcdef", "cf-test-token-0123456789abcdef"
BIG, SMALL = "@cf/meta/llama-3.3-70b-instruct-fp8-fast", "@cf/meta/llama-3.1-8b-instruct"


def cand(label, score, url, r, views, status="moi", links=()):
    return {"label": label, "score": score, "confidence": "vừa", "format_hint": "Long", "flags": [],
            "novelty_status": status, "own_links": list(links),
            "evidence": [{"kind": "V", "url": url, "r": r, "age_h": 72, "views": views}]}


REPORT = {
    "schema_version": 1, "date": DAY.isoformat(),
    "channels": {
        "fs": {"candidates": [
            cand("Tuổi xông nhà Tết 2027", 41.2, "https://youtu.be/AAAAAAAAAAA", 12.5, 169409),
            cand("Tử vi tuổi Kỷ Mùi 2027", 33.0, "https://youtu.be/BBBBBBBBBBB", 6.1, 25000, "nhan_khuon",
                 ["https://youtu.be/OWNOWNOWN01"]),
            cand("Ngày tốt cưới hỏi tháng Chạp", 20.5, "https://youtu.be/CCCCCCCCCCC", 3.2, 8000),
            cand("Hướng bàn thờ 2027", 12.0, "https://youtu.be/DDDDDDDDDDD", 2.0, 4000)],
            "already_on_channel": [{"label": "Lịch Rằm tháng Mười Một"}],
            "calendar": [{"event_date": "2026-12-23", "name": "Rằm tháng Mười Một âm lịch"}]},
        "bud": {"candidates": [cand("Vía Phật A Di Đà", 30.0, "https://youtu.be/EEEEEEEEEEE", 8.76, 90757)],
                "already_on_channel": [], "calendar": []},
        "vsd": {"candidates": [], "already_on_channel": [], "calendar": []},
        "cl": {"candidates": [cand("Không phải kênh của bản tin", 99.0, "https://youtu.be/FFFFFFFFFFF", 9, 9)],
               "already_on_channel": [], "calendar": []},
    },
}


class FakeWorkersAI:
    """POST /client/v4/accounts/<id>/ai/run/<model>. `answers[model]` = (mã, thân) hoặc hàm(prompt) -> chữ."""

    def __init__(self):
        self.requests, self.answers = [], {}
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)))
                outer.requests.append((self.path, {k.lower(): v for k, v in self.headers.items()}, body))
                model = self.path.split("/ai/run/", 1)[1]
                answer = outer.answers.get(model, (500, {"success": False}))
                if callable(answer):
                    answer = (200, {"success": True, "result": {"response": answer(body["messages"][1]["content"])}})
                data = json.dumps(answer[1]).encode()
                self.send_response(answer[0])
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def log_message(self, *args):
                pass

        self._server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.base = f"http://127.0.0.1:{self._server.server_address[1]}/client/v4"
        threading.Thread(target=self._server.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True).start()

    def close(self):
        self._server.shutdown()
        self._server.server_close()


@pytest.fixture
def ai():
    server = FakeWorkersAI()
    yield server
    server.close()


@pytest.fixture
def home(tmp_path):
    path = tmp_path / "home"
    daily = path / "outbox" / "public" / "daily" / "2026" / "12"
    daily.mkdir(parents=True)
    (daily / "2026-12-14.json").write_text(json.dumps(REPORT, ensure_ascii=False), encoding="utf-8")
    return path


def env_for(home, ai=None, **extra) -> dict:
    env = {"INTEL_HOME": str(home)}
    if ai:
        env.update({"CF_ACCOUNT_ID": ACCOUNT, "CF_AI_TOKEN": TOKEN, "CF_AI_API_BASE": ai.base,
                    "INTEL_BRIEF_MODELS": f"{BIG},{SMALL}"})
    env.update(extra)
    return env


def good_answer(prompt: str) -> str:
    if "Kênh: FS" in prompt:
        return ("Đây là gợi ý:\n" + json.dumps({"goi_y": [
            {"so": 1, "goc_ke": "Kể theo từng tuổi hợp xông nhà, dẫn r = 12.5 của video đối thủ", "tieu_de": "Tuổi nào xông nhà Tết 2027 cho bạn?"},
            {"so": 3, "goc_ke": "Bảng ngày tốt có 500.000 người xem", "tieu_de": "Ngày cưới đẹp tháng Chạp"},
            {"so": 9, "goc_ke": "đề không có trong danh sách", "tieu_de": "x"},
            {"so": 2, "goc_ke": "Mời quý vị xem lại", "tieu_de": "Xem thêm https://evil.example/x"}]}, ensure_ascii=False))
    return json.dumps({"goi_y": [{"so": 1, "goc_ke": "Kể chuyện Vía Phật A Di Đà cho người mới", "tieu_de": "Vía Phật A Di Đà: bạn nên làm gì?"}]},
                      ensure_ascii=False)


def read(home) -> str:
    return (home / "outbox" / "public" / "brief" / "2026-12-14.md").read_text(encoding="utf-8")


def test_brief_with_model_validates_lines_and_copies_evidence(home, ai):
    ai.answers[BIG] = good_answer
    path = brief.run(DAY, env_for(home, ai), log=lambda text: None)
    text = read(home)
    assert path and text.startswith(brief.BANNER + "\n")
    assert "quý vị" not in text.lower() and "evil.example" not in text and "500.000" not in text
    assert "Góc kể: Kể theo từng tuổi hợp xông nhà, dẫn r = 12.5 của video đối thủ" in text
    assert "Tiêu đề gợi ý: Tuổi nào xông nhà Tết 2027 cho bạn?" in text
    assert "Tiêu đề gợi ý: Ngày cưới đẹp tháng Chạp" in text                 # dòng góc kể bịa số bị bỏ, tiêu đề giữ
    assert "[video đối thủ](https://youtu.be/AAAAAAAAAAA) r = 12.5 lúc 72 giờ (169.409 view)" in text   # chép từ dữ liệu
    assert "Đã có trên kênh? có bài cùng đề đã trúng (nhân khuôn): https://youtu.be/OWNOWNOWN01" in text
    assert "Đã có trên kênh? chưa" in text and "Máy bỏ" in text
    assert "## FS" in text and "## BUD" in text and "## VSD" in text and "## CL" not in text
    assert "Không phải kênh của bản tin" not in text
    path_seen, headers, body = ai.requests[0]
    assert path_seen.endswith(f"/accounts/{ACCOUNT}/ai/run/{BIG}") and headers["authorization"] == f"Bearer {TOKEN}"
    assert "quý vị" in body["messages"][0]["content"] and "Tuổi xông nhà Tết 2027" in body["messages"][1]["content"]
    assert len(ai.requests) == 2                                             # FS, BUD (VSD không có đề: không gọi)
    assert TOKEN not in text and ACCOUNT not in text


def test_brief_falls_back_to_smaller_model(home, ai):
    ai.answers[BIG] = (503, {"success": False, "errors": [{"message": "busy"}]})
    ai.answers[SMALL] = good_answer
    logs = []
    brief.run(DAY, env_for(home, ai), log=logs.append)
    text = read(home)
    assert f"Mô hình: {SMALL}" in text and "HTTP 503" in text
    assert [p.rsplit("/run/", 1)[1] for p, _, _ in ai.requests] == [BIG, SMALL, BIG, SMALL]
    assert not any(TOKEN in line for line in logs)


def test_brief_without_keys_writes_deterministic_fallback(home):
    logs = []
    assert brief.run(DAY, env_for(home), log=logs.append)
    text = read(home)
    assert text.startswith(brief.BANNER) and "Bản dự phòng tất định" in text and "thiếu CF_ACCOUNT_ID/CF_AI_TOKEN" in text
    fs = text.split("## FS", 1)[1].split("## BUD", 1)[0]
    assert fs.count("**Đề:**") == 3 and "Hướng bàn thờ" not in fs                # top 3 theo điểm
    assert "Góc kể" not in text and "Tiêu đề gợi ý" not in text
    assert "Chưa có đề nào đủ tín hiệu hôm nay." in text.split("## VSD", 1)[1]


def test_brief_garbage_from_every_model_falls_back(home, ai):
    ai.answers[BIG] = lambda prompt: "xin lỗi, tôi không trả JSON được"
    ai.answers[SMALL] = lambda prompt: json.dumps({"goi_y": [{"so": 42}]})
    brief.run(DAY, env_for(home, ai), log=lambda text: None)
    text = read(home)
    assert "Bản dự phòng tất định" in text and "mô hình không trả JSON" in text


def test_brief_keeps_existing_file_unless_forced(home, ai):
    ai.answers[BIG] = good_answer
    brief.run(DAY, env_for(home, ai), log=lambda text: None)
    before = len(ai.requests)
    brief.run(DAY, env_for(home, ai), log=lambda text: None)
    assert len(ai.requests) == before
    brief.run(DAY, env_for(home, ai), force=True, log=lambda text: None)
    assert len(ai.requests) == before * 2


def test_brief_never_crashes(home, tmp_path):
    assert brief.run_safe(date(2026, 12, 1), env_for(home), log=lambda text: None) is None      # chưa có báo cáo
    (home / "outbox" / "public" / "daily" / "2026" / "12" / "2026-12-14.json").write_text("{hỏng", encoding="utf-8")
    logs = []
    assert brief.run_safe(DAY, env_for(home, CF_AI_TOKEN=TOKEN), log=logs.append) is None
    assert any("brief hỏng" in line for line in logs) and not any(TOKEN in line for line in logs)


def test_brief_refuses_plain_http_to_remote_host(home):
    env = env_for(home, CF_ACCOUNT_ID=ACCOUNT, CF_AI_TOKEN=TOKEN, CF_AI_API_BASE="http://api.example.invalid/client/v4")
    brief.run(DAY, env, log=lambda text: None)
    assert "phải là https" in read(home)


def test_line_validation():
    source = "điểm 41.2 r = 12.5 https://youtu.be/AAAAAAAAAAA năm 2027"
    assert brief.line_ok("Tuổi nào hợp năm 2027?", source)
    assert brief.line_ok("Xem https://youtu.be/AAAAAAAAAAA.", source)
    assert not brief.line_ok("Có 3 triệu người xem", source)
    assert not brief.line_ok("Xem https://youtu.be/ZZZ", source)
    assert not brief.line_ok("Kính thưa Quý Vị", source)
    assert not brief.line_ok("liên hệ a@b.vn", "a@b.vn")
    # Số/link phải là token nguyên vẹn, không lọt nhờ chuỗi con của số/link thật.
    assert not brief.line_ok("Có 7 triệu người xem", source)             # "7" nằm trong "2027"
    assert not brief.line_ok("Top 20 tuổi", source)                       # "20" nằm trong "2027"
    assert not brief.line_ok("12 bước", source)                           # "12" nằm trong "12.5"
    assert not brief.line_ok("Xem https://youtu.be/AAA", source)          # link cắt cụt
    assert brief.line_ok("r = 12.5 năm 2027", source)


def test_prompt_scaffolding_numbers_are_not_allowed(home):
    data = brief.channel_input(REPORT, "fs")
    source = brief.facts(data, data["candidates"][0])
    assert "Lịch 21 ngày" in brief.prompt(data) and "#1" in brief.prompt(data)
    assert not brief.line_ok("Lịch 21 ngày tới", source)                 # "21" chỉ có trong khung prompt
    assert not brief.line_ok("Đề số 8 hay nhất", source)                 # số thứ tự #8 cũng vậy
    assert brief.line_ok("Rằm ngày 23 tháng Mười Một", source)           # 23 có trong lịch (2026-12-23)
    assert brief.line_ok("r = 12.5 với 169.409 view", source)


def test_pr_dry_run_brief_calls_nothing_and_writes_nothing(home, ai, monkeypatch):
    ai.answers[BIG] = good_answer
    for key, value in env_for(home, ai).items():
        monkeypatch.setenv(key, value)
    from intel.report import pr
    monkeypatch.setenv("INTEL_GH_TOKEN", "x")
    monkeypatch.setattr(pr, "run", lambda settings: 0)
    assert cli.main(["pr", "--today", "2026-12-14", "--brief", "--dry-run"]) == 0
    assert ai.requests == [] and not (home / "outbox" / "public" / "brief").exists()


def test_cli_brief_and_pr_hook(home, ai, monkeypatch):
    ai.answers[BIG] = good_answer
    for key, value in env_for(home, ai).items():
        monkeypatch.setenv(key, value)
    assert cli.main(["brief", "--date", "2026-12-14"]) == 0
    assert read(home).startswith(brief.BANNER)
    from intel.report import pr
    seen = {}
    monkeypatch.setenv("INTEL_GH_TOKEN", "x")
    monkeypatch.setattr(pr, "run", lambda settings: seen.setdefault("box", pr.scan_outbox(settings.home)) and 0)
    (home / "outbox" / "public" / "brief" / "2026-12-14.md").unlink()
    assert cli.main(["pr", "--today", "2026-12-14", "--brief"]) == 0
    assert ("docs/intel/brief/2026-12-14.md") in [dst for _, dst in seen["box"].days["2026-12-14"]]


def test_bare_domains_and_links_must_be_verbatim_in_source():
    source = "đề 2027 https://youtu.be/AAAAAAAAAAA"
    for line in ("Xem youtu.be/FAKEVIDEOID", "Vào www.example.com nhé", "Link bit.ly/abc", "Trang example.com",
                 "ftp://kho.example/x", "Xem youtu.be/AAAAAAAAAAB", "Xem youtu.be/aaaaaaaaaaa"):
        assert not brief.line_ok(line, source), line
    assert brief.line_ok("Xem youtu.be/AAAAAAAAAAA.", source)       # đúng link trong dữ liệu (bỏ scheme) vẫn được
    assert brief.line_ok("Người ở TP.HCM, v.v. hỏi năm 2027", source)   # chữ thường có dấu chấm không bị coi là link


def test_numbers_and_links_cannot_cross_between_candidates():
    data = brief.channel_input(REPORT, "fs")
    picks = [{"so": 1, "goc_ke": "Video đối thủ 169.409 view", "tieu_de": "Xem https://youtu.be/AAAAAAAAAAA"},
             {"so": 3, "goc_ke": "Video đối thủ 169.409 view", "tieu_de": "Xem https://youtu.be/AAAAAAAAAAA"},
             {"so": 4, "goc_ke": "Như đề Lịch Rằm, xem youtu.be/OWNOWNOWN01", "tieu_de": "Hướng bàn thờ 2027"}]
    text = "\n".join(brief.model_section(data, picks, BIG))
    first, third = text.split("1. **Đề:**", 1)[1].split("3. **Đề:**", 1)
    third, fourth = third.split("4. **Đề:**", 1)
    assert "Góc kể: Video đối thủ 169.409 view" in first and "Tiêu đề gợi ý: Xem https://youtu.be/AAAAAAAAAAA" in first
    assert "Góc kể" not in third and "Tiêu đề gợi ý" not in third        # số/link của đề #1 không gán sang đề #3
    assert "Góc kể" not in fourth and "Tiêu đề gợi ý: Hướng bàn thờ 2027" in fourth   # link của đề #2 cũng vậy
    assert "Máy bỏ 3 dòng" in text


@pytest.mark.parametrize("raw", [True, False, 1.9, "1.9", None, [1]])
def test_parse_suggestions_rejects_bool_and_non_integer_numbers(raw):
    with pytest.raises(brief.BriefError):
        brief.parse_suggestions(json.dumps({"goi_y": [{"so": raw, "goc_ke": "a", "tieu_de": "b"}]}), 4)


def test_parse_suggestions_reads_first_object_and_ignores_trailing_braces():
    text = ('Ghi chú {nháp}: ' + json.dumps({"goi_y": [{"so": 2.0, "goc_ke": "a", "tieu_de": "b"}, {"so": 3}]})
            + "\nLưu ý: dạng {\"so\": 1} chỉ là ví dụ {}.")
    assert [p["so"] for p in brief.parse_suggestions(text, 4)] == [2, 3]
    with pytest.raises(brief.BriefError):
        brief.parse_suggestions("[1, 2] {hỏng", 4)


class RedirectServer:
    """Trả 302 sang /dich; ghi lại mọi header Authorization nhận ở /dich."""

    def __init__(self):
        self.leaked = []
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                self.rfile.read(int(self.headers.get("Content-Length") or 0))
                if self.path.startswith("/dich"):
                    outer.leaked.append(self.headers.get("Authorization"))
                    data = json.dumps({"success": True, "result": {"response": "{}"}}).encode()
                    self.send_response(200)
                    self.send_header("Content-Length", str(len(data)))
                    self.end_headers()
                    self.wfile.write(data)
                    return
                self.send_response(302)
                self.send_header("Location", f"http://127.0.0.1:{self.server.server_address[1]}/dich")
                self.send_header("Content-Length", "0")
                self.end_headers()

            do_GET = do_POST

            def log_message(self, *args):
                pass

        self._server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.base = f"http://127.0.0.1:{self._server.server_address[1]}/client/v4"
        threading.Thread(target=self._server.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True).start()

    def close(self):
        self._server.shutdown()
        self._server.server_close()


def test_call_model_does_not_follow_redirects():
    server = RedirectServer()
    try:
        cfg = {"api": server.base, "account": ACCOUNT, "token": TOKEN, "models": (BIG,)}
        with pytest.raises(brief.BriefError) as err:
            brief.call_model(cfg, BIG, "xin chào")
        assert "HTTP 302" in str(err.value) and TOKEN not in str(err.value)
        assert server.leaked == []                                       # header khoá không đi theo redirect
    finally:
        server.close()


@pytest.mark.parametrize("model", ["@cf/meta/../../accounts/x", "@cf/meta//llama", "@cf/meta/llama\n", "@cf/a b"])
def test_model_path_traversal_is_refused(model):
    with pytest.raises(brief.BriefError, match="tên mô hình sai dạng"):
        brief._check_target("https://api.cloudflare.com/client/v4", ACCOUNT, model)


def test_cli_pr_brief_without_today_uses_vietnam_today(home, monkeypatch):
    from datetime import datetime
    from intel.report import pr
    seen = {}
    monkeypatch.setenv("INTEL_HOME", str(home))
    monkeypatch.setenv("INTEL_GH_TOKEN", "x")
    monkeypatch.setattr(brief, "run_safe", lambda day, env=None, **kw: seen.setdefault("day", day))
    monkeypatch.setattr(pr, "run", lambda settings: seen.setdefault("today", settings.today) and 0)
    assert cli.main(["pr", "--brief"]) == 0
    assert seen["day"] == seen["today"] == datetime.now(pr.VN).date()


@pytest.mark.parametrize("line", ["Video đạt 1.000.000.view", "Có 500.trieu người xem", "Top 10.cach hay", "123.shop mới"])
def test_numbers_glued_to_dot_words_are_still_checked(line):
    """Vòng review cuối 14/12: _BARE.sub từng xoá cả chuỗi không phải link -> số bịa lọt."""
    assert not brief.line_ok(line, "đề 2027 https://youtu.be/AAAAAAAAAAA")
