"""Thư viện chặn nguồn cộng đồng (PO 02/12): QA thấy asset xấu -> thêm mẫu, không quay lại. Không mạng."""
import json
import shutil
from pathlib import Path

import pytest

from tools.long import media_blocklist as MB

REPO_FILE = Path(__file__).resolve().parents[1] / "library/media_blocklist.json"


@pytest.fixture
def bl(tmp_path, monkeypatch):
    p = tmp_path / "media_blocklist.json"
    shutil.copy(REPO_FILE, p)
    monkeypatch.setenv("MEDIA_BLOCKLIST", str(p))
    return p


def test_hat_giong_ba_ca_that_ngay_02_12():
    entries = json.loads(REPO_FILE.read_text(encoding="utf-8"))["entries"]
    vals = {e["value"] for e in entries}
    assert {"vietnam ocean waves", "paper notebook desk", "vietnam alley night lights"} <= vals


def test_chan_theo_kenh_va_the_gioi(bl):
    assert MB.query_blocked("vietnam ocean waves", "fs")
    assert not MB.query_blocked("vietnam ocean waves", "bud")
    assert MB.query_blocked("paper notebook desk", "bud")
    assert MB.query_blocked("vietnam alley night lights no people", "bud", "bud_ancient")
    assert not MB.query_blocked("vietnam alley night lights", "fs")
    assert MB.query_blocked("old street market", "bud_ancient")      # thế giới cổ: không phố hiện đại
    assert not MB.query_blocked("streetlight", "bud_ancient")          # khớp theo từ, không theo chuỗi con
    assert MB.caption_blocked("Man smoking a cigarette at desk", "fs")
    assert MB.caption_blocked("people-waving-vietnam-flag", "fs")


def test_cli_add_id_va_query(bl, capsys):
    from tools.long import media_plan as M
    bud_before = set(MB.ids("bud"))   # bản sao file thật có thể đã có id của bud
    assert M.main(["blocklist", "add", "fs", "pexels:123456", "--why", "có chữ giả"]) == 0
    assert M.main(["blocklist", "add", "bud_ancient", "neon sign", "--why", "đồ hiện đại"]) == 0
    assert M.main(["blocklist", "add", "fs", "pexels:123456", "--why", "lặp"]) == 0   # không ghi trùng
    assert "123456" in MB.ids("fs") and "pexels:123456" in MB.ids("fs") and set(MB.ids("bud")) == bud_before
    assert MB.query_blocked("neon sign night", "bud", "bud_ancient")
    data = json.loads(bl.read_text(encoding="utf-8"))
    assert sum(e["value"] == "pexels:123456" for e in data["entries"]) == 1
    assert M.main(["blocklist", "list"]) == 0 and "neon sign" in capsys.readouterr().out


def test_beat_query_va_enrich_bo_truy_van_bi_chan(bl):
    from tools.long_media_mix import beat_query
    beat = {"b": 4, "role": "PLACE", "source": "pexels"}
    assert beat_query("Ngoài phố đông người.", beat, {"props": []}, "fs") == "vietnam alley night lights"   # FS vẫn được
    assert beat_query("Ngoài phố.", beat, {"props": [], "world_en": "Ancient Magadha"}, "bud") != "vietnam alley night lights no people"
    MB.add("fs", "vietnam alley night lights", "QA thấy cờ")
    assert beat_query("Ngoài phố đông người.", beat, {"props": []}, "fs") is None   # học xong: không quay lại


def test_resolve_public_bo_id_va_tieu_de_bi_chan(bl, monkeypatch):
    from tools.long import media_plan as M
    MB.add("bud", "aic:1", "tranh có chữ")
    seen = {}
    def resolver(b, text, prof, via, used):
        seen["used"] = set(used)
        return {"kind": "museum", "ref": "aic:1"}
    monkeypatch.setattr(M, "PUBLIC_RESOLVER", resolver)
    assert M.resolve_public({"role": "CHAR"}, "", "bud_ancient", "image", set()) is None
    assert "aic:1" in seen["used"]
    monkeypatch.setattr(M, "PUBLIC_RESOLVER", lambda *a: {"kind": "commons", "file": "File:Flag of X.jpg", "title": "national flag"})
    assert M.resolve_public({"role": "SYMBOL"}, "", "fs", "image", set()) is None


def test_commons_ten_file_gach_duoi_va_slug(bl):
    assert MB.caption_blocked("File:Vietnam_flag_1900.jpg", "fs")
    assert MB.caption_blocked("https://www.pexels.com/photo/man-smoking-cigarette-123/", "bud")


def _pexels_cache(tmp_path, monkeypatch, query):
    import hashlib as H
    import stock_image
    import asset_safety
    from tools import pexels_long as P
    monkeypatch.setattr(stock_image, "CACHE_DIR", tmp_path / "cache")
    monkeypatch.setattr(asset_safety, "assert_asset_safe_for_assembly", lambda p: None)
    monkeypatch.setattr(P, "has_visible_text", lambda p: False)
    monkeypatch.setattr(stock_image, "load_keys", lambda: (_ for _ in ()).throw(AssertionError("không được gọi mạng")))
    folder = tmp_path / "cache/pexels_long"; folder.mkdir(parents=True)
    key = H.sha256(f"pexels|image|{query}".encode()).hexdigest()[:20]
    for i, (aid, page) in enumerate((("111", "https://pexels.com/photo/temple-111/"),
                                      ("222", "https://pexels.com/photo/street-with-flag-222/"),
                                      ("333", "https://pexels.com/photo/misty-forest-333/"))):
        f = folder / f"{key}_{aid}.jpg"; f.write_bytes(bytes([i]) * 5000)
        f.with_suffix(".source.json").write_text(json.dumps({"provider": "pexels", "id": aid, "page": page, "filename": f.name}))
    return P


def test_pexels_long_bo_id_va_caption_bi_chan_ca_scope_bud_ancient(bl, tmp_path, monkeypatch):
    P = _pexels_cache(tmp_path, monkeypatch, "misty mountain forest")
    MB.add("bud_ancient", "pexels:111", "đồ hiện đại trong truyện cổ")
    path, meta = P.fetch("image", "misty mountain forest", set(), channel="bud", world="bud_ancient")
    assert meta["id"] == "333"                       # 111 bị chặn theo id (scope bud_ancient), 222 theo caption "flag"
    path, meta = P.fetch("image", "misty mountain forest", set(), channel="bud")
    assert meta["id"] == "111"                       # ngoài truyện cổ: id đó vẫn dùng được


def test_pexels_long_suy_the_gioi_co_tu_shotlist(bl):
    from tools import pexels_long as P
    assert P.blocklist_world({"series": "bud", "world_en": "Ancient Magadha in the Buddha's time"}) == "bud_ancient"
    assert P.blocklist_world({"series": "fs", "world_en": "ancient"}) is None


def test_caption_chu_nhat_so_chuoi_con(bl):
    MB.add("fs", "春画", "tranh nhạy cảm", kind="caption")
    assert MB.caption_blocked("浮世絵春画図", "fs")              # CJK: không có ranh giới \w -> so chuỗi con
    assert not MB.caption_blocked("浮世絵美人図", "fs")
    MB.add("fs", "chùa", "thử", kind="caption")
    assert not MB.caption_blocked("chùakhác", "fs")            # chữ Việt có dấu: vẫn so theo từ như cũ


def test_add_doan_kind_id_cho_nguon_moi(bl):
    for v in ("si:ld1-1", "jps:cobas-1", "rijks:200", "ov:abc", "wellcome:x", "europeana:/1/a", "artic:1",
              "pixabay:1", "coverr:1"):
        assert MB.add("all", v, "thử")["kind"] == "id"
    assert MB.add("all", "simple query", "thử")["kind"] == "query"
