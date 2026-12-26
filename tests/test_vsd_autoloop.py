"""Vòng tự động VSD (#858): giả lập agy / Claude / Cloudflare / Commons / GitHub / check_layout, không gọi mạng thật."""
import base64
import fcntl
import io
import json
import shutil
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from PIL import Image

from pipelines.vsd.auto import agy, config, llm, loop, media, notify, rules, spec, topics

EX = Path(__file__).resolve().parents[1] / "pipelines/vsd/topics/examples/vidu_3_de.json"
TID = "su_bachdang_1288"


@pytest.fixture
def cfg(tmp_path, monkeypatch):
    tdir = tmp_path / "topics"
    tdir.mkdir()
    shutil.copy(EX, tdir / "dot_test.json")
    env = {"VSD_PIPELINE_HOME": tmp_path / "base", "VSD_TOPICS_DIR": tdir,
           "VSD_AUTOLOOP_IMG_DIR": tmp_path / "img", "VSD_CF_ENV_FILE": tmp_path / "cf.env",
           "VSD_GH_ENV_FILE": tmp_path / "gh.env", "VSD_PUBLISH_SLOTS_UTC": "23:30,04:30,08:00,11:00,13:30",
           "AGY_BIN": tmp_path / "no_agy", "CLAUDE_BIN": tmp_path / "no_claude",
           "VSD_CLAUDE_ENV_FILE": tmp_path / "claude.env", "VSD_GEMINI_ENV_FILE": tmp_path / "gemini.env"}
    for k, v in env.items():
        monkeypatch.setenv(k, str(v))
    for k in ("VSD_GH_TOKEN", "CLAUDE_CODE_OAUTH_TOKEN", "VSD_CHECK_LAYOUT_CMD", "VSD_REVIEW_REQUIRE_OTHER",
              "VSD_LLM_PROVIDERS", "VSD_CF_LLM_ROLE", "VSD_CF_LLM_VISION", "VSD_GEMINI_MODEL"):
        monkeypatch.delenv(k, raising=False)
    c = config.load()
    assert c.specs_dir == config.ROOT / "output/cl_staging/vsd/specs" and c.review_require_other   # mặc định
    c.specs_dir = tmp_path / "specs"                    # test không ghi vào repo
    return c


def good_draft():
    L = [("Đây là những đầu cọc gỗ đen trên bãi **Yên Giang**, dấu tích trận **Bạch Đằng**.", ["f6"], {"kind": "image"}),
         ("Năm **1288**, thủy quân Nguyên do **Ô Mã Nhi** chỉ huy rút về theo sông Bạch Đằng.", ["f1"],
          {"kind": "year", "items": [{"yr": "1288", "label": "NGUYÊN RÚT QUÂN"}]}),
         ("Hưng Đạo Vương cho đóng **cọc gỗ** dưới lòng sông để chặn đường rút.", ["f2"],
          {"kind": "image", "key": "tranquoctuan", "note": "HƯNG ĐẠO VƯƠNG"}),
         ("Quân Trần chờ lúc **nước triều rút** mới đánh.", ["f3"], {"kind": "stamp", "big": "TRIỀU", "text": "NƯỚC RÚT"}),
         ("Thuyền Nguyên **vướng cọc**, nhiều chiếc bị vỡ và đắm giữa dòng.", ["f3"], {"kind": "image", "key": "tide_ships"}),
         ("Sử chép quân Trần bắt được hơn **400** chiến thuyền.", ["f5"],
          {"kind": "number", "value": 400, "suffix": "THUYỀN", "label": "BẮT ĐƯỢC"}),
         ("Viên tướng cầm đầu thủy quân là **Ô Mã Nhi** bị bắt sống.", ["f4"], {"kind": "image", "key": "river_mouth"}),
         ("Hàng cọc ấy nay vẫn còn trên bãi **Yên Giang** ở Quảng Yên.", ["f6"],
          {"kind": "source", "source": "WIKIPEDIA", "snippet": "Ở [[Yên Giang]], thị xã Quảng Yên"}),
         ("Lần tới qua Quảng Yên, bạn có ghé xem **bãi cọc** ấy không?", [], {"kind": "close"})]
    return {"lines": [{"text": t, "facts": f, "visual": v} for t, f, v in L],
            "title": "Trận Bạch Đằng 1288: hàng cọc giữ cả đoàn thuyền",
            "description_first_line": "Trận Bạch Đằng 1288: Hưng Đạo Vương cho đóng cọc dưới lòng sông, chờ nước triều rút.",
            "hook_words": ["BÃI CỌC", "BẠCH ĐẰNG"], "foot": "Bạch Đằng · Quảng Yên",
            "close_text": "Bạn có ghé xem **bãi cọc** ấy không?"}


KHONG_CHI_TRO = "Bãi **Yên Giang** còn những đầu cọc gỗ, dấu tích trận **Bạch Đằng**."


class FakeLLM:
    """Một 'bộ não' giả dùng chung cho agy và claude; ghi (bên, loại) từng lượt gọi."""
    bo_chi_tro = True                    # bên viết nghe lời nhắc: câu 1 thôi chỉ vào hình

    def __init__(self, reviews=("pass",), draft=None, images_ok=True, down=()):
        self.reviews, self.calls, self.prompts = list(reviews), [], []
        self.draft, self.images_ok, self.down = draft or good_draft(), images_ok, set(down)

    def runner(self, name):
        def run(cfg, prompt, schema, cwd):
            if name in self.down:
                raise agy.AgyQuota("RESOURCE_EXHAUSTED")
            self.prompts.append(prompt)
            if schema is agy.WRITE_SCHEMA:
                self.calls.append((name, "write"))
                if self.bo_chi_tro and "khung 0 nay không có hình" in prompt:
                    self.draft["lines"][0]["text"] = KHONG_CHI_TRO
                return json.loads(json.dumps(self.draft)), {}
            if schema is agy.REVIEW_SCHEMA:
                self.calls.append((name, "review"))
                v = self.reviews.pop(0) if len(self.reviews) > 1 else self.reviews[0]
                issues = [] if v == "pass" else [{"where": "câu 3", "quote": "cọc gỗ", "problem": "thêm chi tiết ngoài đề"}]
                return {"verdict": v, "issues": issues}, {}
            self.calls.append((name, "image"))
            files = sorted(p.name for p in Path(cwd).iterdir())          # ảnh được chép vào thư mục tạm ngoài repo
            ok = self.images_ok if isinstance(self.images_ok, bool) else None
            return {"images": [{"file": f, "ok": ok if ok is not None else f not in self.images_ok,
                                "problem": "" if ok else "có chữ"} for f in files]}, {}
        return run

    def kinds(self):
        return [k for _, k in self.calls]


class FakeResolver:
    def __init__(self, cfg, tid):
        self.dir = cfg.img_dir / tid
        self.skips = []

    def get(self, key, vs, hook=False, skip=()):
        self.skips.append((key, tuple(skip)))
        if "commons" in vs and "commons:" + vs["commons"] not in skip:
            src = "commons"
        elif "library_tag" in vs and "library" not in skip:
            src = "library"
        elif "draw" in vs and "ai" not in skip:
            src = "ai"
        else:
            raise media.NoImage(f"{key}: hết nguồn")
        p = self.dir / f"{key}.jpg"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(b"x")
        return {"path": str(p), "abs": str(p), "credit": "c" if src == "commons" else "", "ai": src == "ai",
                "source": src, "file": vs.get("commons"), "qa": {"w": 1088, "h": 1920}}


def deps(fake, layout=("ok", ""), notes=None, ok=("agy", "claude"), resolver=FakeResolver):
    notes = notes if notes is not None else []
    return loop.Deps(llm_run={n: fake.runner(n) for n in ("agy", "claude")},
                     llm_ok={n: (lambda c, n=n: n in ok) for n in ("agy", "claude")},
                     resolver=resolver, layout=lambda c, q: layout,
                     notify=lambda c, todo, counts: notes.append(todo) or {"action": "opened", "number": 1},
                     insp=lambda: {"short": "S", "pack": "P", "profile": "VSD"},
                     browser_probe=lambda: (True, "/fake/chrome"),
                     alert=lambda c, n, d: {"action": "opened", "number": 9})


def row(cfg, tid=TID):
    return next(r for r in topics.Store(cfg.db).rows() if r["id"] == tid)


def ready(cfg, tid=TID):
    return json.loads((cfg.queue / "ready" / f"al_{tid}.json").read_text())


def topic(i=0):
    return topics.load_file(EX)[1][i]


# ---------------------------------------------------------------- file chủ đề
def test_vi_du_hop_le_va_de_vi_pham_bi_loai():
    batch, good, errs = topics.load_file(EX)
    assert len(good) == 3 and not errs
    bad = json.loads(json.dumps(good[0]))
    bad["era_year"] = 1885
    bad["facts"][0]["text"] = "Tranh chấp Hoàng Sa năm 1974 được nhắc tới ở đây."
    msg = " ".join(topics.validate_topic(bad))
    assert "1885" in msg and "hoang sa" in msg and "1974" in msg
    assert any("facts" in e for e in topics.validate_topic(dict(good[1], facts=good[1]["facts"][:3])))
    clash = json.loads(json.dumps(good[0]))
    clash["visuals"]["items"][0]["key"] = "__hook__"                    # trùng tên file ảnh khung 0
    assert any(".key" in e for e in topics.validate_topic(clash))


def test_khoa_trang_thai_lay_de_theo_thu_tu(cfg):
    st = topics.Store(cfg.db)
    assert st.sync_dir(cfg.topics_dir)["added"] == 3
    assert st.sync_dir(cfg.topics_dir)["added"] == 0
    a, b = st.claim(), st.claim()
    assert (a["id"], b["id"]) == (TID, "van_ngoctinhlien_mac_dinh_chi")
    assert st.counts() == {"todo": 1, "doing": 2, "done": 0, "failed": 0}


def test_khoa_buoc_chay_chong_tra_busy(cfg):
    cfg.state_dir.mkdir(parents=True)
    with (cfg.state_dir / ".step.lock").open("a+") as held:
        fcntl.flock(held, fcntl.LOCK_EX)
        fake = FakeLLM()
        assert loop.step(cfg, deps(fake))[0] == "busy" and fake.calls == []


# ---------------------------------------------------------------- một bước: lời + nhà cung cấp
def test_buoc_dat_vao_hang_doi_ben_soat_khac_ben_viet_roi_done(cfg):
    fake = FakeLLM()
    code, res = loop.step(cfg, deps(fake))
    assert code == "ok", res
    item = ready(cfg)
    pk = item["packaging"]
    assert item["channel"] == "vsd" and item["lane"] == "vsd_su" and len(item["lines"]) == 9
    assert rules.has_phrase(pk["description_first_line"][:150], "trận Bạch Đằng 1288")
    assert any("sử ký toàn thư" in s for s in pk["sources"]) and item["ai_realistic"] is True
    assert fake.calls[:2] == [("agy", "write"), ("claude", "review")]       # soát độc lập: bên khác bên viết
    r = row(cfg)
    assert (r["stage"], r["writer"], r["reviewer"]) == ("queued", "agy", "claude")
    assert (pk["writer"], pk["reviewer"]) == ("agy", "claude")
    cfg.ledger.write_text(json.dumps([{"id": f"al_{TID}", "video_id": "VID123", "publish_at": "2020-01-01T00:00:00+00:00"}]))
    loop.step(cfg, deps(FakeLLM()))
    assert (row(cfg)["status"], row(cfg)["video_id"]) == ("done", "VID123")


def test_agy_het_luot_claude_viet_thay_va_soat_cung_ben_khi_tat_bat_buoc(cfg):
    cfg.review_require_other = False
    fake = FakeLLM(down={"agy"})
    code, res = loop.step(cfg, deps(fake))
    assert code == "ok" and res["writer"] == "claude" and res["reviewer"] == "claude"
    assert topics.Store(cfg.db).get("cooldown:llm:agy")                    # agy nghỉ riêng, vòng không dừng
    log = (cfg.log).read_text()
    assert "same_provider" in log and "switch" in log


def test_agy_chua_dang_nhap_thi_claude_viet_agy_khong_soat(cfg):
    cfg.review_require_other = False
    fake = FakeLLM()
    code, res = loop.step(cfg, deps(fake, ok=("claude",)))
    assert code == "ok" and {n for n, _ in fake.calls} == {"claude"}


def test_bat_buoc_ben_soat_khac_chi_con_mot_ben_thi_hoan_khong_lay_de(cfg):
    fake = FakeLLM()
    code, res = loop.step(cfg, deps(fake, ok=("claude",)))
    assert code == "deferred" and "cần nhà cung cấp thứ hai" in res and fake.calls == []
    assert topics.Store(cfg.db).counts()["doing"] == 0
    assert "cần nhà cung cấp thứ hai (agy) để soát" in cfg.log.read_text()


def test_bat_buoc_ben_soat_khac_ben_kia_hong_giua_luot_thi_hoan_khong_tinh(cfg):
    fake = FakeLLM()
    d = deps(fake)
    real = d.llm_run["claude"]

    def claude_down_on_review(c, prompt, schema, cwd):
        if schema is agy.REVIEW_SCHEMA:
            raise agy.AgyQuota("usage limit")
        return real(c, prompt, schema, cwd)
    d.llm_run["claude"] = claude_down_on_review
    code, res = loop.step(cfg, d)
    assert code == "deferred" and "cần nhà cung cấp thứ hai (Claude) để soát" in res["reason"]
    assert fake.calls == [("agy", "write")]                              # agy KHÔNG tự soát bài mình viết
    r = row(cfg)
    assert (r["status"], r["defers"]) == ("todo", 0)
    assert not (cfg.queue / "ready" / f"al_{TID}.json").exists()
    assert "cần nhà cung cấp thứ hai (Claude) để soát" in cfg.log.read_text()


def test_moi_ben_deu_het_luot_hoan_khong_dot_de(cfg):
    fake = FakeLLM(down={"agy", "claude"})
    code, _ = loop.step(cfg, deps(fake))
    assert code == "deferred"
    r = row(cfg)
    assert (r["status"], r["defers"]) == ("todo", 0)
    # agy hết lượt -> nghỉ; Claude KHÔNG được gọi viết vì không còn bên nào khác soát (không đốt hạn mức Claude)
    st = topics.Store(cfg.db)
    assert st.get("cooldown:llm:agy") and not st.get("cooldown:llm:claude")
    code, res = loop.step(cfg, deps(fake))                                  # agy đang nghỉ: không lấy đề
    assert code == "deferred" and "cần nhà cung cấp thứ hai (agy)" in res
    assert topics.Store(cfg.db).counts()["doing"] == 0
    cfg.review_require_other = False
    st.put("cooldown:llm:claude", (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat())
    code, res = loop.step(cfg, deps(fake))                                  # cả hai đang nghỉ
    assert code == "deferred" and "không nhà cung cấp" in res


def test_viet_lai_mot_lan_thi_dat(cfg):
    fake = FakeLLM(reviews=["fail", "pass"])
    code, res = loop.step(cfg, deps(fake))
    assert code == "ok" and res["draft"] == 2
    assert fake.kinds()[:4] == ["write", "review", "write", "review"]
    assert "BẢN TRƯỚC BỊ LOẠI" in fake.prompts[2] and "thêm chi tiết ngoài đề" in fake.prompts[2]


def test_truot_hai_lan_thi_failed_khong_vao_hang_doi(cfg):
    cfg.max_rewrites = 1                                                    # VSD_MAX_REWRITES=1: bản đầu + 1 lần
    fake = FakeLLM(reviews=["fail"])
    code, _ = loop.step(cfg, deps(fake))
    assert code == "item_failed" and fake.kinds() == ["write", "review"] * 3     # +1 lần vì bản cuối chỉ còn 1 lỗi
    r = row(cfg)
    assert r["status"] == "failed" and "thêm chi tiết ngoài đề" in r["reason"]
    assert not (cfg.queue / "ready" / f"al_{TID}.json").exists()


def test_luat_tat_dinh_chan_truoc_luot_soat(cfg):
    d = good_draft()
    d["lines"][5]["text"] = "Quân Trần bắt được hơn **500** chiến thuyền."
    fake = FakeLLM(draft=d)
    code, _ = loop.step(cfg, deps(fake))
    assert code == "item_failed" and fake.kinds() == ["write", "write", "write"]
    reason = row(cfg)["reason"]
    assert "500" in reason and "sử chép" in reason


def test_bo_cuc_loi_thi_viet_lai_roi_failed(cfg):
    fake = FakeLLM()
    code, _ = loop.step(cfg, deps(fake, layout=("err", "hook text overflow")))
    assert code == "item_failed" and fake.kinds().count("write") == 4
    assert "bố cục" in row(cfg)["reason"]


def test_hoan_du_max_defers_thi_failed(cfg):
    class Boom(FakeResolver):
        def get(self, *a, **k):
            raise RuntimeError("đĩa đầy")
    for _ in range(cfg.max_defers):
        loop.step(cfg, deps(FakeLLM(), resolver=Boom))
    r = row(cfg)
    assert r["status"] == "failed" and "hoãn" in r["reason"]


def test_luot_bi_ngat_duoc_tra_ve_todo(cfg):
    st = topics.Store(cfg.db)
    st.sync_dir(cfg.topics_dir)
    st.claim()
    loop.step(cfg, deps(FakeLLM(reviews=["fail"])))
    assert row(cfg)["defers"] == 0                          # bị giết (timeout/máy tắt) không phải lỗi đề: không tính


def test_luot_bi_ngat_sau_khi_da_xep_hang_thi_queued_hoac_done(cfg):
    st = topics.Store(cfg.db)
    st.sync_dir(cfg.topics_dir)
    a = st.claim()["id"]
    st.stage(a, "layout")
    (cfg.queue / "ready").mkdir(parents=True)
    (cfg.queue / "ready" / f"al_{a}.json").write_text("{}")             # đã ghi ready rồi mới bị giết
    loop.recover_stale(cfg, st)
    r = row(cfg, a)
    assert (r["status"], r["stage"], r["queue_id"], r["defers"]) == ("doing", "queued", f"al_{a}", 0)
    b = st.claim()["id"]
    st.stage(b, "layout")
    cfg.ledger.write_text(json.dumps([{"id": f"al_{b}", "video_id": "VB"}]))
    loop.recover_stale(cfg, st)
    assert (row(cfg, b)["status"], row(cfg, b)["video_id"]) == ("done", "VB")


# ---------------------------------------------------------------- ảnh: chuỗi dự phòng, không hoãn vì Cloudflare
def _jpeg(w=1088, h=1920, color=(150, 140, 120)):
    b = io.BytesIO()
    Image.new("RGB", (w, h), color).save(b, "JPEG")
    return b.getvalue()


def _real_resolver(commons_ok=(), search=None):
    """Resolver thật, nguồn giả: kho trống, Commons chỉ trả các file trong commons_ok, Cloudflare hết neuron."""
    def commons(f):
        if f not in commons_ok:
            raise media.MediaError(f"{f}: không PD")
        p = Path(f"/tmp/never/{f}")
        return p, f"{f} — PD"

    def mk(cfg, tid):
        r = media.Resolver(cfg, tid, library=lambda tag: None, commons=commons,
                           cloudflare=lambda c, p, dst: (_ for _ in ()).throw(media.CFQuota("đã dùng 8000/8000")),
                           search=search or (lambda q: []))

        def fetch(f):                                       # ghi ảnh thật để qua cổng qa_image
            if f not in commons_ok:
                raise media.MediaError(f"{f}: không PD")
            src = cfg.img_dir / "_src" / f.replace(":", "_")
            src.parent.mkdir(parents=True, exist_ok=True)
            src.write_bytes(_jpeg())
            return src, f"{f} — PD"
        r.commons = fetch
        return r
    return mk


def test_het_neuron_canh_roi_xuong_commons_va_hyperframes_de_van_vao_hang_doi(cfg):
    found = "File:Bach Dang stakes.jpg"
    fake = FakeLLM()
    code, res = loop.step(cfg, deps(fake, resolver=_real_resolver(
        commons_ok=("File:Hưng Đạo Vương Trần Quốc Tuấn.jpg", found),
        search=lambda q: [found] if "stakes" in q else [])))
    assert code == "ok", res
    item = ready(cfg)
    devs = [s["device"] for s in item["scenes"]]
    pk = item["packaging"]
    assert pk["images"].get("__hook__") == "commons_search"            # khung 0 tìm được trên Commons, đã soát
    assert set(res["fallback"]) == {"tide_ships", "river_mouth"}       # chỉ có prompt vẽ -> cảnh HyperFrames không ảnh
    assert devs.count("pan_tour") == 1 and item["ai_realistic"] is False
    assert not any("phỏng dựng bằng AI" in s for s in pk["sources"])
    assert ("claude", "image") in fake.calls or ("agy", "image") in fake.calls
    assert not topics.Store(cfg.db).get("cooldown:cloudflare")


def test_khong_anh_nao_khung_0_dung_nen_giay_van_qua_cong_3_giay(cfg):
    import studio
    code, res = loop.step(cfg, deps(FakeLLM(), resolver=_real_resolver()))
    assert code == "ok", res
    item = ready(cfg)
    s0 = item["scenes"][0]
    assert item["packaging"]["images"] == {"__hook__": "texture"} and s0.get("img", "").endswith("__hook__.jpg")
    assert [s["device"] for s in item["scenes"]].count("pan_tour") == (0 if s0["device"] == "hook_slam" else 1)
    assert not loop.spec.spec_variety(item)
    L = [{"start": i * 5.0, "end": i * 5.0 + 4.5, "text": t, "words": [{"w": w, "t": i * 5.0 + k * .3}
          for k, w in enumerate(t.replace("**", "").split())]} for i, t in enumerate(item["lines"])]
    s0 = dict(s0, img=str(Path(cfg.img_dir) / TID / "__hook__.jpg"))
    assert studio.hook_errors(dict(item, scenes=[s0] + item["scenes"][1:]), None, L) == []


def test_anh_ai_bi_soat_loai_thi_thay_nguon_hoac_canh_khong_anh(cfg):
    fake = FakeLLM(images_ok=("__hook__.jpg", "tide_ships.jpg"))   # tên file trong danh sách này bị loại
    rs = []

    def mk(c, tid):
        rs.append(FakeResolver(c, tid))
        return rs[-1]
    code, res = loop.step(cfg, deps(fake, resolver=mk))
    assert code == "ok", res
    assert "tide_ships" in res["fallback"]                              # ảnh thân bị loại -> cảnh không ảnh
    assert ("__hook__", ("library",)) not in rs[0].skips                # khung 0: thư viện được thử trước AI
    log = cfg.log.read_text()
    assert "image_rejected" in log


class RedrawLLM(FakeLLM):
    """Lượt soát ảnh loại `bad` (tên file) theo hàng lỗi `problems` (mỗi lần soát lấy một lỗi; hết hàng thì đạt)."""

    def __init__(self, bad, problems):
        super().__init__()
        self.bad, self.problems = bad, list(problems)

    def runner(self, name):
        base = super().runner(name)

        def run(cfg, prompt, schema, cwd):
            if schema in (agy.WRITE_SCHEMA, agy.REVIEW_SCHEMA):
                return base(cfg, prompt, schema, cwd)
            self.calls.append((name, "image"))
            out = []
            for f in sorted(p.name for p in Path(cwd).iterdir()):
                prob = self.problems.pop(0) if f == self.bad and self.problems else ""
                out.append({"file": f, "ok": not prob, "problem": prob})
            return {"images": out}, {}
        return run


def _draw_resolver(drawn):
    """Resolver thật: kho/Commons trống, Cloudflare giả ghi ảnh hợp lệ và ghi lại (key, prompt)."""
    def mk(cfg, tid):
        def cf(c, prompt, dst):
            drawn.append((dst.stem, prompt))
            dst.write_bytes(_jpeg())
            return dst
        return media.Resolver(cfg, tid, library=lambda tag: None,
                              commons=lambda f: (_ for _ in ()).throw(media.MediaError("không PD")),
                              cloudflare=cf, search=lambda q: [])
    return mk


def _log_rows(cfg):
    return [json.loads(x) for x in cfg.log.read_text().splitlines() if x.strip()]


def test_anh_ai_bi_loai_lan_1_ve_lai_co_ve_phu_dinh_dung_loai_roi_dung(cfg):
    drawn = []
    fake = RedrawLLM("tide_ships.jpg", ["có ký hiệu giống chữ trên câu đối"])
    code, res = loop.step(cfg, deps(fake, resolver=_draw_resolver(drawn)))
    assert code == "ok", res
    tide = [p for k, p in drawn if k == "tide_ships"]
    assert len(tide) == 2 and loop.NEGATIVE["text"] not in tide[0]
    assert tide[1].endswith(loop.NEGATIVE["text"]) and loop.NEGATIVE["anatomy"] not in tide[1]
    assert "tide_ships" not in res["fallback"]
    assert ready(cfg)["packaging"]["images"].get("tide_ships") == "ai"
    rd = [r for r in _log_rows(cfg) if r.get("result") == "image_redraw"]
    assert [(r["key"], r["attempt"], r["fault"]) for r in rd] == [("tide_ships", 2, "text")]


def test_anh_ai_bi_loai_3_lan_thi_canh_khong_anh(cfg):
    drawn = []
    fake = RedrawLLM("tide_ships.jpg", ["người có ba bàn tay", "có đồ hiện đại", "ảnh mờ", "thừa"])
    code, res = loop.step(cfg, deps(fake, resolver=_draw_resolver(drawn)))
    assert code == "ok", res
    tide = [p for k, p in drawn if k == "tide_ships"]
    assert len(tide) == 3                                                 # tổng 3 lần vẽ, không hơn
    assert tide[1].endswith(loop.NEGATIVE["anatomy"])
    assert loop.NEGATIVE["anatomy"] in tide[2] and loop.NEGATIVE["modern"] in tide[2]
    assert "tide_ships" in res["fallback"]
    rd = [(r["attempt"], r["fault"]) for r in _log_rows(cfg) if r.get("result") == "image_redraw"]
    assert rd == [(2, "anatomy"), (3, "modern")]
    assert loop.redraw_fault("ảnh mờ") == "other"
    assert all(c in loop.redraw_prompt("x", ["other"]) for c in loop.NEGATIVE.values())


def test_het_neuron_thi_khong_ve_lai(cfg):
    drawn = []
    from datetime import datetime as _dt, timezone as _tz
    cfg.state_dir.mkdir(parents=True, exist_ok=True)
    (cfg.state_dir / "cf_usage.json").write_text(json.dumps(
        {_dt.now(_tz.utc).date().isoformat(): {"neurons": cfg.cf_daily_neurons, "images": 40, "errors": 0}}))
    fake = RedrawLLM("tide_ships.jpg", ["có chữ"])
    code, res = loop.step(cfg, deps(fake, resolver=_draw_resolver(drawn)))
    assert code == "ok", res                                              # hết neuron không hoãn đề
    assert [k for k, _ in drawn].count("tide_ships") == 1
    assert "tide_ships" in res["fallback"]
    assert not any(r.get("result") == "image_redraw" for r in _log_rows(cfg))


# ---------------------------------------------------------------- đồng bộ pipeline + retry
def test_pipeline_failed_roi_retry_chay_lai_duoc(cfg):
    assert loop.step(cfg, deps(FakeLLM()))[0] == "ok"
    q = cfg.queue
    (q / "failed").mkdir(parents=True, exist_ok=True)
    (q / "ready" / f"al_{TID}.json").rename(q / "failed" / f"al_{TID}.json")
    (q / "failed" / f"al_{TID}.log.json").write_text(json.dumps({"step": "render", "reason": "QA đỏ"}))
    st = topics.Store(cfg.db)
    loop.sync_pipeline(cfg, st)
    assert row(cfg)["status"] == "failed" and "QA đỏ" in row(cfg)["reason"]
    assert loop.retry_topic(cfg, st, TID)
    assert not (q / "failed" / f"al_{TID}.json").exists() and list((q / "failed_retried").glob("*.json"))
    code, res = loop.step(cfg, deps(FakeLLM()))
    assert code == "ok" and res["topic"] == TID                        # không bị chặn trùng, không bị đánh failed lại
    loop.sync_pipeline(cfg, st)
    assert row(cfg)["status"] == "doing"


def test_retry_tu_choi_khi_pipeline_hong_o_buoc_upload_tru_khi_force(cfg):
    assert loop.step(cfg, deps(FakeLLM()))[0] == "ok"
    q = cfg.queue
    (q / "failed").mkdir(parents=True, exist_ok=True)
    (q / "ready" / f"al_{TID}.json").rename(q / "failed" / f"al_{TID}.json")
    (q / "failed" / f"al_{TID}.log.json").write_text(json.dumps({"step": "upload", "reason": "timeout sau khi gửi"}))
    st = topics.Store(cfg.db)
    loop.sync_pipeline(cfg, st)
    assert not loop.retry_topic(cfg, st, TID)
    assert row(cfg)["status"] == "failed" and (q / "failed" / f"al_{TID}.json").exists()
    assert "refused" in cfg.log.read_text()
    assert loop.retry_topic(cfg, st, TID, force=True) and row(cfg)["status"] == "todo"


def test_sync_doc_lai_truoc_khi_ket_luan_bien_mat(cfg, monkeypatch):
    st = topics.Store(cfg.db)
    st.sync_dir(cfg.topics_dir)
    st.claim()
    st.stage(TID, "queued", queue_id=f"al_{TID}")
    reads = {"n": 0}

    def ledger(c):                                          # lần đọc đầu sổ chưa có, lần sau pipeline đã ghi
        reads["n"] += 1
        return [] if reads["n"] == 1 else [{"id": f"al_{TID}", "video_id": "V9"}]
    monkeypatch.setattr(loop, "_ledger", ledger)
    loop.sync_pipeline(cfg, st)
    assert (row(cfg)["status"], row(cfg)["video_id"]) == ("done", "V9")


def test_gioi_han_hang_doi(cfg):
    r = cfg.queue / "ready"
    r.mkdir(parents=True)
    for i in range(cfg.max_days_ahead * cfg.slots_per_day - 1):
        (r / f"x{i}.json").write_text("{}")
    cfg.ledger.write_text(json.dumps([{"id": "old", "publish_at": (datetime.now(timezone.utc) + timedelta(days=2)).isoformat()}]))
    fake = FakeLLM()
    code, res = loop.step(cfg, deps(fake))
    assert code == "throttled" and res["cap"] == cfg.max_days_ahead * cfg.slots_per_day == 20 and fake.calls == []


# ---------------------------------------------------------------- luật tất định trên chữ trên hình
def test_chu_tren_hinh_qua_cung_luat_kenh():
    t = topic(0)
    d = good_draft()
    d["lines"][3]["visual"] = {"kind": "stamp", "big": "1900", "text": "HOÀNG SA"}
    d["lines"][7]["visual"] = {"kind": "source", "source": "SÁCH BỊA", "snippet": "hơn [[999]] thuyền"}
    d["foot"] = "Bạch Đằng · 400 thuyền"
    d["close_text"] = "Hơn **400** chiến thuyền"
    msg = " | ".join(rules.draft_issues(d, t))
    assert "chữ trên hình câu 4: nhắc năm 1900" in msg and "hoang sa" in msg
    assert "chữ trên hình câu 8: số 999" in msg
    assert "dòng chân: không đặt số liệu sử (400)" in msg
    assert "câu kết trên hình: nêu số liệu sử (400)" in msg


def test_so_lieu_va_tuong_truyen_doi_chieu_file_de_khong_tin_facts_tu_khai():
    t = topic(0)
    d = good_draft()
    d["lines"][5]["text"] = "Quân Trần bắt được hơn **400** con cá chép."    # "cá chép" không phải dẫn nguồn
    d["lines"][5]["facts"] = ["f3"]                                          # tự khai sai dữ kiện
    msg = " | ".join(rules.draft_issues(d, t))
    assert "câu 6: nêu số liệu sử (400)" in msg
    d["lines"][5]["facts"] = "f5"
    assert any("facts phải là danh sách" in x for x in rules.draft_issues(d, t))
    v = topic(1)
    lines = [{"text": "Ở triều Nguyên ông đối đáp giỏi nên được gọi là **Lưỡng quốc trạng nguyên**.", "facts": ["f4"]}]
    vd = {"lines": lines + [{"text": "Bạn nghĩ sao?", "facts": []}], "title": "", "description_first_line": ""}
    assert any("tương truyền" in x for x in rules.draft_issues(vd, v))
    lines[0]["text"] = "Tương truyền " + lines[0]["text"][0].lower() + lines[0]["text"][1:]
    assert not any("tương truyền" in x for x in rules.draft_issues(vd, v))


def _hoguom():
    t = json.loads(json.dumps(topic(0)))
    t["facts"] = [{"id": "f1", "text": "Lê Lợi đánh thắng quân Minh, lên ngôi năm 1428.", "source": "s1"},
                  {"id": "f2", "kind": "tuong_truyen", "source": "s2",
                   "text": "Tương truyền rùa vàng nổi lên đòi lại gươm thần, vua trả gươm, hồ được gọi là hồ Hoàn Kiếm."}]
    t["sources"] = [{"id": "s1", "name": "Đại Việt sử ký toàn thư", "where": "Bản kỷ"},
                    {"id": "s2", "name": "Lĩnh Nam chích quái", "where": "truyện Hồ Gươm"}]
    return t


def _quote_draft(text, source):
    lines = [{"text": "Lê Lợi lên ngôi năm **1428**.", "facts": ["f1"], "visual": {"kind": "image"}},
             {"text": "Tương truyền rùa vàng nổi lên đòi lại gươm thần.", "facts": ["f2"],
              "visual": {"kind": "quote", "text": text, "source": source}},
             {"text": "Bạn đã ghé hồ chưa?", "facts": []}]
    return {"lines": lines, "title": "Lê Lợi lên ngôi", "description_first_line": "Lê Lợi lên ngôi năm 1428.", "foot": "Hà Nội"}


def test_trich_dan_va_nguon_tren_the_phai_co_trong_de():
    t = _hoguom()
    msg = " | ".join(rules.draft_issues(_quote_draft("TRẢ GƯƠM CHO TA…", "Lĩnh Nam chích quái"), t))
    assert "trích dẫn" in msg and "không phải nguồn" not in msg               # trích bịa, nguồn thật
    msg = " | ".join(rules.draft_issues(_quote_draft("đòi lại gươm thần", "Sách cổ Hồ Gươm"), t))
    assert "nguồn “Sách cổ Hồ Gươm” không phải nguồn của đề" in msg and "trích dẫn" not in msg
    assert rules.draft_issues(_quote_draft("Rùa vàng nổi lên đòi lại **gươm thần**", "LĨNH NAM CHÍCH QUÁI"), t) == []
    src = _quote_draft("x", "y")
    src["lines"][1]["visual"] = {"kind": "source", "source": "Toàn thư giả", "snippet": "Lê Lợi"}
    assert any("không phải nguồn của đề" in x for x in rules.draft_issues(src, t))


def test_tieu_de_mo_ta_dong_chan_khong_duoc_mien_tuong_truyen():
    t = _hoguom()
    d = _quote_draft("đòi lại gươm thần", "Lĩnh Nam chích quái")
    d["title"] = "Rùa vàng nổi lên đòi lại gươm thần"
    msg = " | ".join(rules.draft_issues(d, t))
    assert "tiêu đề:" in msg and "không đặt giai thoại ở đây" in msg
    d["title"] = "Tương truyền rùa vàng nổi lên đòi lại gươm thần"
    d["foot"] = "Rùa vàng đòi lại gươm thần"
    d["description_first_line"] = "Rùa vàng nổi lên đòi lại gươm thần ở hồ."
    msg = " | ".join(rules.draft_issues(d, t))
    assert "tiêu đề:" not in msg and "dòng chân:" in msg and "mô tả:" in msg


def test_khung_0_nen_giay_hoac_anh_muon_thi_ep_the_chu():
    t, d = topic(0), good_draft()
    img = {"path": "a.jpg", "credit": "", "ai": False, "qa": {"w": 1088, "h": 1920}}
    for src in ("texture", "reuse:tranquoctuan"):
        sp = spec.build("al_x", t, d, {"__hook__": {**img, "source": src}}, False, "o.mp4")
        assert sp["scenes"][0]["device"] == "hook_slam" and "hook_card" not in sp
    sp = spec.build("al_x", t, d, {"__hook__": {**img, "source": "commons"}}, False, "o.mp4")
    assert sp["scenes"][0]["device"] == "pan_tour" and sp["hook_card"] is False


def test_lint_dem_khung_dung_day_thiet_bi_that():
    d = good_draft()
    for i, ln in enumerate(d["lines"][1:-1], start=1):
        ln["visual"] = ({"kind": "image", "key": ["tranquoctuan", "tide_ships", "river_mouth"][i % 3], "note": ""}
                        if i % 2 else {"kind": "stamp", "big": "CỌC", "text": "BẠCH ĐẰNG"})
    msg = " ".join(spec.draft_lint(d, topic(0), hook_card=True))
    assert "khung khác nhau" in msg


def test_review_prompt_co_du_chu_tren_hinh_khong_co_goc_ke():
    p = agy.review_prompt(topic(0), good_draft())
    assert "Dòng chân: Bạch Đằng · Quảng Yên" in p and "NGUYÊN RÚT QUÂN" in p and "Yên Giang]]" in p
    assert "Góc kể" not in p and "Tiêu đề gợi ý" not in p


# ---------------------------------------------------------------- báo hết đề
def test_bao_het_de_khong_mo_trung(cfg, monkeypatch):
    monkeypatch.setenv("VSD_GH_TOKEN", "t")
    issues = []

    def call(tok, method, path, body=None):
        if method == "GET":
            return [i for i in issues if i["state"] == "open"]
        if path.endswith("/labels"):
            return {}
        issues.append({"number": len(issues) + 1, "state": "open", **body})
        return issues[-1]
    a = notify.open_low_issue(cfg, 3, {"todo": 3}, call=call)
    b = notify.open_low_issue(cfg, 2, {"todo": 2}, call=call)
    assert a["action"] == "opened" and b == {"action": "exists", "number": 1} and len(issues) == 1
    monkeypatch.delenv("VSD_GH_TOKEN")
    assert notify.open_low_issue(cfg, 1, {}, call=call)["action"] == "no_token"


def test_bao_het_de_gian_cach_theo_gio(cfg):
    notes = []
    loop.step(cfg, deps(FakeLLM(), notes=notes))
    loop.step(cfg, deps(FakeLLM(), notes=notes))
    assert notes == [3]


# ---------------------------------------------------------------- agy / claude / Cloudflare / ảnh / check_layout
def _runner(out="", err="", code=0, seen=None):
    def run(*a, **k):
        if seen is not None:
            seen.update(k)
            seen["cmd"] = a[0]
        return subprocess.CompletedProcess(a, code, out, err)
    return run


def test_agy_phan_loai_loi(cfg, tmp_path):
    ok = json.dumps({"status": "SUCCESS", "structured_output": {"verdict": "pass", "issues": []}})
    assert agy.run(cfg, "p", agy.REVIEW_SCHEMA, tmp_path / "w", _runner(ok))[0]["verdict"] == "pass"
    with pytest.raises(agy.AgyQuota):
        agy.run(cfg, "p", {}, tmp_path / "w", _runner("", "RESOURCE_EXHAUSTED: Individual quota reached", 1))
    with pytest.raises(agy.AgyUnavailable):
        agy.run(cfg, "p", {}, tmp_path / "w", _runner(json.dumps({"status": "ERROR", "error": "authentication required"}), "", 1))
    with pytest.raises(agy.AgyError):
        agy.run(cfg, "p", {}, tmp_path / "w", _runner(json.dumps({"status": "SUCCESS", "response": "không phải json"})))
    with pytest.raises(agy.AgyUnavailable):
        agy.run(cfg, "p", {}, tmp_path / "w")
    assert agy.login_ok(cfg) is False


def test_agy_cam_cong_cu_va_bao_denied(cfg, tmp_path):
    seen = {}
    ok = json.dumps({"status": "SUCCESS", "structured_output": {"verdict": "pass", "issues": []}})
    agy.run(cfg, "lời giao", agy.REVIEW_SCHEMA, tmp_path / "w", _runner(ok, seen=seen))
    sent = seen["cmd"][seen["cmd"].index("-p") + 1]
    assert sent.startswith(agy.NO_TOOLS) and sent.endswith("lời giao")
    denied = json.dumps({"status": "SUCCESS", "response": "", "denied_actions": [{"action": "command", "display_name": "Bash"}]})
    with pytest.raises(agy.AgyError, match="Bash"):
        agy.run(cfg, "p", {}, tmp_path / "w", _runner(denied))


def test_claude_du_phong_doc_token_tu_file_va_phan_loai_loi(cfg, tmp_path):
    assert llm.claude_ok(cfg) is False                                   # không binary, không token
    cfg.claude_env_file.write_text("CLAUDE_CODE_OAUTH_TOKEN=sk-test\n")
    seen = {}
    out = json.dumps({"type": "result", "is_error": False, "result": "", "structured_output": {"verdict": "pass", "issues": []}})
    data, _ = llm.claude_run(cfg, "p", agy.REVIEW_SCHEMA, tmp_path, runner=_runner(out, seen=seen))
    assert data["verdict"] == "pass" and seen["env"]["CLAUDE_CODE_OAUTH_TOKEN"] == "sk-test"
    assert seen["stdin"] == subprocess.DEVNULL and seen["timeout"] == cfg.claude_timeout
    assert seen["cmd"][seen["cmd"].index("--model") + 1] == "sonnet" and "--json-schema" in seen["cmd"]
    with pytest.raises(agy.AgyQuota):
        llm.claude_run(cfg, "p", {}, tmp_path, runner=_runner(json.dumps({"is_error": True, "result": "Claude AI usage limit reached"}), "", 1))
    with pytest.raises(agy.AgyUnavailable):
        llm.claude_run(cfg, "p", {}, tmp_path, runner=_runner(json.dumps({"is_error": True, "result": "Invalid API key · Please run /login"}), "", 1))


def test_prompt_dung_goi_cam_hung_that():
    insp = agy.inspiration()
    assert "ĐỌC TRƯỚC KHI VIẾT" in insp["short"] and "ĐỌC TRƯỚC KHI ĐÓNG GÓI" in insp["pack"] and "VSD" in insp["profile"]
    p = agy.write_prompt(topic(0), insp)
    assert p.index("ĐỌC TRƯỚC KHI VIẾT") < p.index("DỮ KIỆN ĐỀ") and "[f5] (so_lieu" in p


def test_cloudflare_so_neuron_va_khoa(cfg):
    with pytest.raises(media.CFUnavailable):
        media.cf_generate(cfg, "a lotus", cfg.img_dir / "a.jpg")
    cfg.cf_env_file.write_text("CF_ACCOUNT_ID=" + "a" * 32 + "\nexport CF_AI_TOKEN='tok'\n")

    class Resp(io.BytesIO):
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    class Opener:
        req = None

        def open(self, req, timeout=0):
            self.req = req
            return Resp(json.dumps({"result": {"image": base64.b64encode(_jpeg()).decode()}}).encode())
    op = Opener()
    assert media.cf_generate(cfg, "a lotus", cfg.img_dir / "a.jpg", opener=op).exists()
    assert media.cf_used_today(cfg) == cfg.cf_neurons_per_image
    assert b"No text" in op.req.data and op.req.get_header("Authorization") == "Bearer tok"
    cfg.cf_daily_neurons = cfg.cf_neurons_per_image
    with pytest.raises(media.CFQuota):
        media.cf_generate(cfg, "a lotus", cfg.img_dir / "b.jpg", opener=op)


def test_cong_anh_dai_den_anh_toi_anh_den_hoan_toan(tmp_path):
    im = Image.new("RGB", (1080, 1920), (0, 0, 0))
    im.paste(Image.new("RGB", (1080, 1400), (160, 150, 130)), (0, 260))
    p = tmp_path / "bars.jpg"
    im.save(p)
    qa = media.qa_image(p)
    assert qa["cropped"] and abs(qa["h"] - 1400) < 12
    for name, size, color, pat in (("dark.jpg", (1080, 1920), (30, 30, 30), "tối"),
                                   ("tiny.jpg", (400, 300), (160, 150, 130), "nhỏ"),
                                   ("black.jpg", (1080, 1920), (0, 0, 0), "dải đen")):
        f = tmp_path / name
        Image.new("RGB", size, color).save(f)
        with pytest.raises(media.MediaError, match=pat):
            media.qa_image(f, hook=True)


def test_resolver_kho_truoc_cloudflare_sau_het_neuron_thi_noimage(cfg, tmp_path):
    lib = tmp_path / "lib.jpg"
    lib.write_bytes(_jpeg())
    drew = []
    r = media.Resolver(cfg, "t", library=lambda tag: (lib, "kho") if tag == "có" else None,
                       commons=lambda f: (_ for _ in ()).throw(media.MediaError("không PD")),
                       cloudflare=lambda c, p, dst: drew.append(p) or dst.write_bytes(_jpeg()) or dst)
    assert r.get("a", {"library_tag": "có", "draw": "x"})["source"] == "library" and not drew
    assert r.get("b", {"library_tag": "không", "commons": "File:X.jpg", "draw": "lotus"})["ai"] and drew == ["lotus"]
    r.cloudflare = lambda c, p, dst: (_ for _ in ()).throw(media.CFQuota("hết"))
    with pytest.raises(media.NoImage):
        r.get("c", {"draw": "lotus"})


def test_check_layout_doc_ket_qua_va_duong_dan_co_dau_cach(cfg):
    assert cfg.check_layout_cmd[0] == "bash" and cfg.check_layout_cmd[1].endswith("check_layout.sh")
    assert len(cfg.check_layout_cmd) == 2                                   # không tách đường dẫn "Local AI"
    cfg.check_layout_cmd = ["python3", "-c", "import sys;print(sys.argv[1]+' OK');print('CHECK_DONE')"]
    assert loop.layout_check(cfg, "al_x") == ("ok", "")
    cfg.check_layout_cmd = ["python3", "-c",
                            "import sys;print(sys.argv[1]+' ERR 1');print('    (\"layout\", 1.2)');print('CHECK_DONE')"]
    st, detail = loop.layout_check(cfg, "al_x")
    assert st == "err" and "layout" in detail
    cfg.check_layout_cmd = ["python3", "-c", "raise SystemExit(3)"]
    assert loop.layout_check(cfg, "al_x")[0] == "infra"
    cfg.check_layout_cmd = ["python3", "-c",
                            "import sys;print(sys.argv[1]+' RUNTIME_FAIL Failed to launch the browser');print('CHECK_DONE')"]
    st, detail = loop.layout_check(cfg, "al_x")
    assert st == "browser" and "browser" in detail                       # chưa đo được thì không phải OK
    cfg.check_layout_cmd = ["python3", "-c",
                            "import sys;print(sys.argv[1]+' LINT_FAIL 1');print(\"    ('lint', 'x')\");print('CHECK_DONE')"]
    assert loop.layout_check(cfg, "al_x")[0] == "err"                    # lint chặn = lỗi nội dung, cho viết lại


# Bản tóm tắt check của 3 đề 17/12: snap chromium chết dưới systemd -> findings rỗng, bản cũ in "OK".
_DEAD = {"runtime": {"ok": False, "findings": [{"code": "check_runtime_failure", "severity": "error",
                                                "message": "Failed to launch the browser process:  Code: 1\n\nsnap-confine"}]},
         "layout": {"ok": True, "findings": []}, "contrast": {"ok": True, "findings": []}}
_OVERLAP = {"runtime": {"ok": True, "findings": []},
            "layout": {"samples": [2.27, 7.39], "findings": [{"code": "content_overlap", "severity": "error", "time": 11.1, "text": "MẶT TRỐNG",
                                     "selector": "div.sp-a > div:nth-of-type(1)"},
                                    {"code": "container_overflow", "severity": "info", "time": 2.0, "selector": "x"}]},
            "contrast": {"findings": []}}


def test_layout_summary_khong_coi_trinh_duyet_chet_la_ok():
    from pipelines.vsd import layout_summary as ls
    assert ls.summarize("al_x", "npx noise\n" + json.dumps(_DEAD))[0].startswith("al_x RUNTIME_FAIL check_runtime_failure: Failed to launch")
    assert ls.summarize("al_x", "")[0].startswith("al_x RUNTIME_FAIL")                      # timeout 900 giết, file rỗng
    out = ls.summarize("al_x", json.dumps(_OVERLAP))
    assert out[0] == "al_x ERR 1" and out[1].startswith("    ") and "MẶT TRỐNG" in out[1]
    ok = {"runtime": {"ok": True, "findings": []}, "lint": {"errorCount": 0, "findings": []},
          "layout": {"samples": [2.27, 7.39], "findings": []}, "contrast": {"findings": []}}
    assert ls.summarize("al_x", json.dumps(ok)) == ["al_x OK"]
    assert ls.summarize("al_x", "no json here")[0].startswith("al_x RUNTIME_FAIL")


def test_layout_summary_chua_do_moc_nao_la_runtime_fail():
    from pipelines.vsd import layout_summary as ls
    empty = {"runtime": {"ok": True, "findings": []}, "lint": {"errorCount": 0, "findings": []},
             "layout": {"ok": True, "samples": [], "findings": []}, "contrast": {"findings": []}}
    assert ls.summarize("al_x", json.dumps(empty))[0].startswith("al_x RUNTIME_FAIL layout.samples")
    lint_dead = {**empty, "runtime": {"ok": False, "findings": [{"code": "check_lint_failure", "message": "boom"}]}}
    assert ls.summarize("al_x", json.dumps(lint_dead))[0].startswith("al_x RUNTIME_FAIL check_lint_failure")


def test_layout_summary_lint_chan_la_lint_fail_khong_phai_ok():
    from pipelines.vsd import layout_summary as ls
    blocked = {"runtime": {"ok": True, "findings": []},       # hyperframes trả emptyBrowserResult khi lint chặn
               "lint": {"ok": False, "errorCount": 1, "findings": [{"code": "missing_timeline", "severity": "error",
                                                                     "message": "no timeline"}]},
               "layout": {"ok": True, "samples": [], "findings": []}, "contrast": {"findings": []}}
    out = ls.summarize("al_x", json.dumps(blocked))
    assert out[0] == "al_x LINT_FAIL 1" and out[1].startswith("    ") and "missing_timeline" in out[1]


def test_browser_resolve_va_probe(tmp_path):
    from pipelines.vsd import browser as br
    assert br.resolve({"HYPERFRAMES_BROWSER_PATH": "/x/chrome"}) == "/x/chrome"
    exe = tmp_path / "chrome"
    exe.write_text("#!/bin/sh\n"); exe.chmod(0o755)
    assert br.resolve({}, pw_path=lambda: str(exe), home=str(tmp_path), snap="/nope") == str(exe)
    for v in ("1140", "1248"):
        d = tmp_path / ".cache" / "ms-playwright" / f"chromium-{v}" / "chrome-linux-arm64"
        d.mkdir(parents=True); (d / "chrome").write_text(""); (d / "chrome").chmod(0o755)
    assert "chromium-1248" in br.resolve({}, pw_path=lambda: "", home=str(tmp_path), snap="/nope")
    assert br.resolve({}, pw_path=lambda: "", home=str(tmp_path / "none"), snap="/nope") == ""
    ok = lambda *a, **k: subprocess.CompletedProcess(a, 0, "<p id=vsdprobe>vsd-ok</p>", "")   # noqa: E731
    dead = lambda *a, **k: subprocess.CompletedProcess(a, 1, "", "snap-confine is packaged without ...")  # noqa: E731
    assert br.probe("/c", run=ok) == (True, "/c")
    good, why = br.probe("/c", run=dead)
    assert not good and "snap-confine" in why
    assert not br.probe("")[0]


def test_preflight_hong_thi_khong_lay_de_khong_goi_llm_va_bao_mot_lan(cfg, monkeypatch):
    fake = FakeLLM()
    alerts = []
    d = deps(fake)
    d.browser_probe = lambda: (False, "snap-confine")
    d.alert = lambda c, n, det: alerts.append(n) or {"action": "opened", "number": 9}
    t = [datetime(2026, 12, 18, 3, 0, tzinfo=timezone.utc)]
    monkeypatch.setattr(loop, "now", lambda: t[0])
    for k in range(5):
        code, res = loop.step(cfg, d)
        assert code == "deferred" and "trình duyệt" in res
        t[0] += timedelta(minutes=loop.BROWSER_PREFLIGHT_TTL_MIN + 1)
    assert row(cfg)["status"] == "todo" and row(cfg)["defers"] == 0 and not fake.calls
    assert alerts == [loop.BROWSER_ALERT_AFTER]                           # chỉ báo một lần
    d.browser_probe = lambda: (True, "/pw/chrome")
    code, _ = loop.step(cfg, d)                                          # hồi: check_layout đo được -> xoá bộ đếm
    assert code == "ok"
    st = topics.Store(cfg.db)
    assert st.get("browser:fails") == 0 and not st.get("browser:alerted")


def test_preflight_cache_khong_thu_lai_trong_ttl(cfg, monkeypatch):
    n = []
    d = deps(FakeLLM())
    d.browser_probe = lambda: n.append(1) or (False, "x")
    t = datetime(2026, 12, 18, 3, 0, tzinfo=timezone.utc)
    monkeypatch.setattr(loop, "now", lambda: t)
    loop.step(cfg, d); loop.step(cfg, d)
    assert len(n) == 1


def test_runtime_fail_cua_check_hoan_khong_tinh_lan(cfg):
    d = deps(FakeLLM(), layout=("browser", "RUNTIME_FAIL check_runtime_failure: snap-confine"))
    code, _ = loop.step(cfg, d)
    assert code == "deferred" and row(cfg)["status"] == "todo" and row(cfg)["defers"] == 0
    assert topics.Store(cfg.db).get("browser:fails") == 1


def test_browser_issue_mo_hoac_binh_luan(monkeypatch):
    monkeypatch.setenv("VSD_GH_TOKEN", "t")
    calls, open_issues = [], [[{"number": 42}]]

    def call(tok, method, path, body=None):
        calls.append((method, path))
        return open_issues[0] if method == "GET" else {"number": 77}

    class C:
        gh_repo, gh_env_file = "o/r", Path("/nonexistent")
    assert notify.browser_issue(C, 3, "snap", call=call) == {"action": "commented", "number": 42}
    assert calls[-1] == ("POST", "/repos/o/r/issues/42/comments")
    calls.clear(); open_issues[0] = []
    assert notify.browser_issue(C, 3, "snap", call=call) == {"action": "opened", "number": 77}
    assert calls[-1] == ("POST", "/repos/o/r/issues")


def test_check_layout_sh_khong_ep_snap_chromium():
    sh = (Path(loop.ROOT) / "pipelines" / "vsd" / "check_layout.sh").read_text(encoding="utf-8")
    assert "export HYPERFRAMES_BROWSER_PATH=/usr/bin/chromium HF_HUB_OFFLINE" not in sh
    assert "browser.py path" in sh and "PRODUCER_PAGE_NAVIGATION_TIMEOUT_MS" in sh and "layout_summary.py" in sh


def test_ly_do_pipeline_dua_dong_loi_len_truoc():
    out = "\n".join([
        "RuntimeError: studio exited 1:   cine v3: {\"layers\": 2, \"depth\": 0, \"css\": 2, \"hud\": true}",
        "  job hyperframes_short/jobs/al_x | 36.58s | 11 cảnh | engine f5afbd4b1d",
        "  -> output/cl_staging/vsd/out/al_x.mp4",
        "  QA: {\"lint\": {\"ok\": true, \"errors\": [], \"warnings\": [" + ", ".join(['\"nested_structure\"'] * 30)
        + "]}, \"check\": {\"ok\": false, \"layout_errors\": 2, \"contrast_errors\": 0}}",
        "  !! chữ tràn khung khi đã đứng yên: [3.1]",
        "  bảng khung: /x/qa_sheet.jpg",
        "  LỖI (--strict): QA lint/check không đạt",
    ])
    r = loop.pipeline_reason(out)
    assert r.startswith("LỖI (--strict)") and "layout_errors\": 2" in r and "studio exited 1" in r
    assert loop.pipeline_reason("QA đỏ") == "QA đỏ"


def test_spec_chi_ghi_cong_anh_thuc_dung_va_hashtag():
    t = topic(0)
    imgs = {k: {"path": f"{k}.jpg", "credit": f"cr {k}", "ai": k == "kiepbac", "source": "commons",
                "qa": {"w": 1088, "h": 1920}} for k in ("__hook__", "tranquoctuan", "tide_ships", "river_mouth", "kiepbac")}
    sp = spec.build("al_x", t, good_draft(), imgs, False, "o.mp4")
    assert sp["hook_card"] is False and sp["scenes"][0]["device"] == "pan_tour"
    assert not any("kiepbac" in s for s in sp["packaging"]["sources"]) and sp["ai_realistic"] is False
    assert sp["packaging"]["hashtags"][:2] == ["#tranbachdang1288", "#tranhungdao"]
    assert spec.draft_lint(good_draft(), t) == [] and spec.draft_lint(good_draft(), t, hook_card=False) == []


# ---------------------------------------------------------------- xoay khuôn giữa các bài (theme / nhạc / mở bài)
def _imgs(hook_src="commons"):
    return {k: {"path": f"{k}.jpg", "credit": "", "ai": False, "source": hook_src if k == "__hook__" else "commons",
                "qa": {"w": 1088, "h": 1920}} for k in ("__hook__", "tranquoctuan", "tide_ships", "river_mouth")}


def _simulate(tmp_path, cards):
    """Dựng lần lượt các bài, mỗi bài ghi vào queue/<trạng thái>/ với mtime tăng dần, bài sau đọc các bài trước."""
    import os
    import hf_music
    q = tmp_path / "queue"
    out = []
    for i, card in enumerate(cards):
        qid = f"al_sim{i}"
        recent = spec.recent_specs(q, exclude=qid)
        sp = spec.build(qid, topic(0), good_draft(), _imgs("texture" if card else "commons"), card, "o.mp4",
                        recent=recent)
        d = q / spec.RECENT_STATES[i % len(spec.RECENT_STATES)]
        d.mkdir(parents=True, exist_ok=True)
        p = d / f"{qid}.json"
        p.write_text(json.dumps(sp, ensure_ascii=False))
        os.utime(p, (1_000_000 + i * 60, 1_000_000 + i * 60))
        (d / f"{qid}.log.json").write_text("{}")                       # file phụ không được tính
        out.append(sp)
        lk = sp["look_rotation"]
        assert lk["bgm"] in hf_music.SHORT_POOL["vsd"] and lk["bgm"] in hf_music.TITLES     # có tên gốc để ghi nguồn
        assert sp["audio"]["pool"] == "vsd" and sp["audio"]["bgm"] == lk["bgm"]
        assert f"Nhạc: {hf_music.title(lk['bgm'])} — Kevin MacLeod" in " ".join(sp["packaging"]["sources"])
        assert sp["theme"] in spec.THEMES[sp.get("hook_card") is not False]
        assert spec.spec_variety(sp) == []
    return out


def test_xoay_theme_nhac_sau_bai_lien_tiep_khong_lap_va_tat_dinh(tmp_path):
    cards = [True, True, False, True, False, False]
    a = _simulate(tmp_path / "a", cards)
    for x, y in zip(a, a[1:]):
        assert (x["theme"], x["audio"]["bgm"]) != (y["theme"], y["audio"]["bgm"])
        assert x["audio"]["bgm"] != y["audio"]["bgm"]
    assert len({s["audio"]["bgm"] for s in a}) >= 5 and len({s["theme"] for s in a}) == 4
    b = _simulate(tmp_path / "b", cards)                                   # chạy lại: cùng lựa chọn
    key = lambda s: (s["theme"], s["audio"]["bgm"], s["look_rotation"]["opening"]["sig"])  # noqa: E731
    assert [key(s) for s in a] == [key(s) for s in b]


def test_mo_bai_trung_3_bai_gan_nhat_thi_doi_canh_1(tmp_path):
    # Cùng một bản lời 4 lần: câu 1 chỉ có 3 kiểu cảnh hợp lệ (time_spine gốc, window, source_card).
    a = _simulate(tmp_path, [True, True, True, True])
    sigs = [tuple(s["look_rotation"]["opening"]["sig"]) for s in a]
    for i, s in enumerate(sigs[:3]):
        assert s not in sigs[max(0, i - spec.OPEN_WINDOW):i]
    # Từ 16/12 xoay kho thiết bị (rotation.gate) chạy trước: mở bài thường đã khác nhờ xoay, đổi cảnh 1 chỉ là lưới cuối.
    for x in a:
        op = x["look_rotation"]["opening"]
        assert op["swapped"] or "khác" in op["why"] or "không có ứng viên" in op["why"]
    assert len({tuple(s) for s in sigs}) >= 3


def test_produce_ghi_look_vao_spec_va_log(cfg):
    assert loop.step(cfg, deps(FakeLLM()))[0] == "ok"
    lk = ready(cfg)["look_rotation"]
    assert lk["theme"] and lk["bgm"] and lk["theme_why"] and "opening" in lk
    rows = [r for r in _log_rows(cfg) if r["step"] == "look"]
    assert rows and rows[-1]["theme"] == lk["theme"] and rows[-1]["bgm"] == lk["bgm"]


# ---------------------------------------------------------------- hạn mức theo giờ reset + bên soát thứ ba (sự cố 16/12)
ALL4 = ("agy", "claude", "gemini_api", "cf_llm")


def deps4(fake, ok=ALL4, **kw):
    d = deps(fake, **kw)
    d.llm_run = {n: fake.runner(n) for n in ALL4}
    d.llm_ok = {n: (lambda c, n=n: n in ok) for n in ALL4}
    return d


def _until(cfg, name):
    v = topics.Store(cfg.db).get(f"cooldown:llm:{name}")
    return datetime.fromisoformat(v) if v else None


def _later(**kw):
    return (datetime.now(timezone.utc) + timedelta(**kw)).isoformat()


def test_doc_gio_reset_cua_agy_claude_va_http():
    n = datetime(2026, 12, 16, 10, 0, tzinfo=timezone.utc)
    assert agy.parse_reset("Individual quota reached. Resets in 153h45m", n) == n + timedelta(hours=153, minutes=45)
    assert agy.parse_reset("resets in 2h3m10s", n) == n + timedelta(hours=2, minutes=3, seconds=10)
    assert agy.parse_reset("You've hit your limit · resets 3pm (UTC)", n) == n.replace(hour=15)
    assert agy.parse_reset("resets at 2026-12-17T05:00:00Z", n) == datetime(2026, 12, 17, 5, tzinfo=timezone.utc)
    assert agy.parse_reset('"retryDelay": "34s"', n) == n + timedelta(seconds=34)
    assert agy.parse_reset("Retry-After: 120", n) == n + timedelta(minutes=2)
    assert agy.parse_reset("RESOURCE_EXHAUSTED", n) is None
    assert agy.parse_reset("Resets in 9999h", n) == n + agy.MAX_RESET                      # đọc nhầm không thành vô hạn


def test_agy_het_luot_nghi_toi_gio_reset_roi_hoan_truoc_khi_lay_de(cfg):
    fake = FakeLLM()
    msg = "RESOURCE_EXHAUSTED: Individual quota reached. Resets in 153h45m"

    def d():
        x = deps(fake)
        x.llm_run["agy"] = lambda c, p, s, cwd: agy.run(c, p, s, cwd, _runner("", msg, 1))
        return x
    t0 = datetime.now(timezone.utc)
    code, res = loop.step(cfg, d())
    assert code == "deferred"
    until = _until(cfg, "agy")
    want = t0 + timedelta(hours=153, minutes=45) + llm.QUOTA_MARGIN
    assert abs((until - want).total_seconds()) < 60                                   # đúng giờ reset + 5 phút
    assert fake.calls == []                                                            # Claude KHÔNG viết vô ích
    assert (row(cfg)["status"], row(cfg)["defers"]) == ("todo", 0)
    for _ in range(3):                                                                 # các lượt sau: hoãn trước khi lấy đề
        code, res = loop.step(cfg, d())
        assert code == "deferred" and "cần nhà cung cấp thứ hai (agy)" in res
    assert fake.calls == [] and topics.Store(cfg.db).counts()["doing"] == 0
    assert loop.status(cfg)["cooldowns"]["llm:agy"] == until.isoformat()


def test_claude_het_luot_doc_resets_at(cfg, tmp_path):
    cfg.claude_env_file.write_text("CLAUDE_CODE_OAUTH_TOKEN=sk-test\n")
    _at = (datetime.now(timezone.utc) + timedelta(days=2)).replace(microsecond=0)
    out = json.dumps({"is_error": True, "result": "Claude usage limit reached · resets at " + _at.isoformat()})
    with pytest.raises(agy.AgyQuota) as ei:
        llm.claude_run(cfg, "p", {}, tmp_path, runner=_runner(out, "", 1))
    assert ei.value.retry_at == _at


def test_soat_chon_gemini_khi_agy_nghi_va_claude_viet(cfg):
    topics.Store(cfg.db).put("cooldown:llm:agy", _later(days=3))
    fake = FakeLLM()
    code, res = loop.step(cfg, deps4(fake))
    assert code == "ok", res
    assert (res["writer"], res["reviewer"]) == ("claude", "gemini_api")
    assert fake.calls[:2] == [("claude", "write"), ("gemini_api", "review")]
    assert not any(n == "cf_llm" for n, _ in fake.calls)                            # gemini trước cf_llm


def test_cf_llm_chi_soat_khong_viet(cfg):
    st = topics.Store(cfg.db)
    st.put("cooldown:llm:agy", _later(days=3))
    fake = FakeLLM()
    code, res = loop.step(cfg, deps4(fake, ok=("agy", "claude", "cf_llm")))
    assert code == "ok" and (res["writer"], res["reviewer"]) == ("claude", "cf_llm")
    assert ("cf_llm", "write") not in fake.calls and ("cf_llm", "image") not in fake.calls
    # chỉ còn cf_llm (claude cũng nghỉ): không bên nào viết được -> hoãn trước khi lấy đề, không gọi gì
    st.put("cooldown:llm:claude", _later(days=1))
    n = len(fake.calls)
    code, res = loop.step(cfg, deps4(fake, ok=("agy", "claude", "cf_llm")))
    assert code == "deferred" and "không nhà cung cấp" in res and len(fake.calls) == n
    # cf_llm (model chữ) không soát ảnh: không bên nhìn ảnh -> AllProvidersDown như cũ (ảnh không được dùng)
    st.put("cooldown:llm:gemini_api", _later(days=1))
    prov = llm.Providers(cfg, st, run={x: fake.runner(x) for x in ALL4}, ok={x: (lambda c: True) for x in ALL4})
    with pytest.raises(llm.AllProvidersDown):
        prov.call("p", agy.IMAGE_SCHEMA, files=[], role="image")
    cfg.cf_llm_vision = True                                                          # model vision mới được soát ảnh
    assert prov.call("p", agy.IMAGE_SCHEMA, files=[], role="image")[1] == "cf_llm"


def test_gemini_viet_cf_llm_soat_khi_agy_claude_cung_nghi(cfg):
    st = topics.Store(cfg.db)
    for n in ("agy", "claude"):
        st.put(f"cooldown:llm:{n}", _later(days=3))
    fake = FakeLLM()
    code, res = loop.step(cfg, deps4(fake))
    assert code == "ok" and (res["writer"], res["reviewer"]) == ("gemini_api", "cf_llm")
    assert [k for n, k in fake.calls if n == "cf_llm"] == ["review"]
    assert all(n == "gemini_api" for n, k in fake.calls if k == "image")             # gemini nhìn ảnh


class _Post:
    def __init__(self, code, body, headers=None):
        self.code, self.body, self.headers, self.seen = code, body, headers or {}, []

    def __call__(self, url, headers, body, timeout):
        self.seen.append((url, headers, body))
        return self.code, json.dumps(self.body).encode(), self.headers


SECRET = "AIzaSy-TEST-SECRET-KEY-123"


def test_gemini_api_khoa_khong_lo_va_429_nghi_theo_retry_delay(cfg, tmp_path):
    assert llm.gemini_ok(cfg) is False
    cfg.gemini_env_file.write_text(f"GEMINI_API_KEY={SECRET}\n")
    assert llm.gemini_ok(cfg) is True
    work = tmp_path / "w"
    work.mkdir()
    (work / "a.jpg").write_bytes(_jpeg(2000, 3000))
    ok = _Post(200, {"candidates": [{"content": {"parts": [{"text": json.dumps({"images": [
        {"file": "a.jpg", "ok": True, "problem": ""}]})}]}}], "usageMetadata": {"totalTokenCount": 9}})
    data, _ = llm.gemini_run(cfg, "soát ảnh", agy.IMAGE_SCHEMA, work, post=ok)
    assert data["images"][0]["ok"] is True
    url, headers, body = ok.seen[0]
    assert SECRET not in url and headers["x-goog-api-key"] == SECRET and "generativelanguage.googleapis.com" in url
    assert "gemini-2.5-flash" in url
    sent = json.loads(body)
    assert sent["generationConfig"]["responseSchema"]["type"] == "OBJECT"
    img = Image.open(io.BytesIO(base64.b64decode(sent["contents"][0]["parts"][2]["inline_data"]["data"])))
    assert max(img.size) <= 1024                                                       # thu nhỏ trước khi gửi
    err = {"error": {"code": 429, "message": f"quota key={SECRET}", "details": [
        {"@type": "type.googleapis.com/google.rpc.RetryInfo", "retryDelay": "40s"}]}}
    t0 = datetime.now(timezone.utc)
    with pytest.raises(agy.AgyQuota) as ei:
        llm.gemini_run(cfg, "p", agy.REVIEW_SCHEMA, work, post=_Post(429, err))
    assert str(ei.value) == "gemini HTTP 429"                                          # chỉ mã HTTP
    assert abs((ei.value.retry_at - (t0 + timedelta(seconds=40))).total_seconds()) < 5
    with pytest.raises(agy.AgyUnavailable, match="403"):
        llm.gemini_run(cfg, "p", agy.REVIEW_SCHEMA, work, post=_Post(403, {"error": {"message": SECRET}}))
    # qua bộ điều phối: log không có khoá, nghỉ tới retryDelay + 5 phút
    prov = llm.Providers(cfg, topics.Store(cfg.db),
                         run={"gemini_api": lambda c, p, s, cwd: llm.gemini_run(c, p, s, cwd, _Post(429, err))},
                         ok={"gemini_api": llm.gemini_ok}, log=lambda *a, **k: loop.log(cfg, *a, **k))
    with pytest.raises(llm.AllProvidersDown) as ei:
        prov.call("p", agy.REVIEW_SCHEMA, role="review")
    until = _until(cfg, "gemini_api")
    assert abs((until - (t0 + timedelta(seconds=40) + llm.QUOTA_MARGIN)).total_seconds()) < 10
    assert SECRET not in str(ei.value) and SECRET not in cfg.log.read_text() and "switch" in cfg.log.read_text()


def test_cf_llm_tinh_neuron_chung_tran_voi_anh(cfg, tmp_path):
    cfg.cf_env_file.write_text("CF_ACCOUNT_ID=" + "a" * 32 + "\nCF_AI_TOKEN=cf-secret-tok\n")
    assert llm.cf_llm_ok(cfg)
    post = _Post(200, {"success": True, "result": {"response": {"verdict": "pass", "issues": []},
                                                   "usage": {"prompt_tokens": 10000, "completion_tokens": 1000}}})
    data, _ = llm.cf_llm_run(cfg, "p", agy.REVIEW_SCHEMA, tmp_path, post=post)
    assert data["verdict"] == "pass" and "@cf/meta/llama-3.3-70b-instruct-fp8-fast" in post.seen[0][0]
    assert media.cf_used_today(cfg) == round(10000 * 26668 / 1e6 + 1000 * 204805 / 1e6)
    assert media.cf_usage(cfg)[media._today()]["llm"] == 1
    cfg.cf_daily_neurons = media.cf_used_today(cfg) + 10                          # trần chung với ảnh
    assert not llm.cf_llm_ok(cfg) and not media.cf_has_budget(cfg)
    with pytest.raises(agy.AgyQuota) as ei:
        llm.cf_llm_run(cfg, "p", agy.REVIEW_SCHEMA, tmp_path, post=post)
    assert ei.value.retry_at and "cf-secret-tok" not in str(ei.value)


def test_ben_soat_fail_khong_ghi_loi_thi_hoan_khong_dot_de(cfg):
    class EmptyFail(FakeLLM):
        def runner(self, name):
            base = super().runner(name)
            def run(c, prompt, schema, cwd):
                if schema is agy.REVIEW_SCHEMA:
                    self.calls.append((name, "review"))
                    return {"verdict": "fail", "issues": []}, {}
                return base(c, prompt, schema, cwd)
            return run
    fake = EmptyFail()
    code, _ = loop.step(cfg, deps(fake))
    r = row(cfg)
    assert code == "deferred" and r["status"] == "todo"                    # đề không bị đánh failed
    assert topics.Store(cfg.db).get("cooldown:llm:claude")                  # bên soát hỏng phải nghỉ


def test_claude_opus_soat_khi_agy_het_luot(cfg):
    from pipelines.vsd.auto import llm as L
    assert "claude_opus" in L.VISION and "claude_opus" not in L.WRITERS     # chỉ soát (lời + ảnh), không viết
    fake = FakeLLM(down={"agy"})
    d = deps(fake)
    names = ("agy", "claude", "claude_opus")
    d.llm_run = {n: fake.runner(n) for n in names}
    d.llm_ok = {n: (lambda c: True) for n in names}
    code, _ = loop.step(cfg, d)
    assert ("claude", "write") in fake.calls and ("claude_opus", "review") in fake.calls
    assert ("claude", "review") not in fake.calls                           # bên viết không tự soát


# ---------------------------------------------------------------- 17/12: lý do trượt A/B/C (13 đề failed / 24 giờ)
def _adjacent(devs_or_scenes):
    """Cảnh báo liền kề (khung / trục) của studio trên dãy thiết bị hoặc cảnh."""
    import studio
    scs = [s if isinstance(s, dict) else {"device": s} for s in devs_or_scenes]
    return [w for w in studio.variety(scs, "vsd", False) if "cùng khung" in w or "cùng trục" in w]


def _stamp_before_close():
    d = good_draft()
    d["lines"][7]["visual"] = {"kind": "stamp", "big": "CỌC", "text": "YÊN GIANG"}
    return d


def _all_imgs(drop=()):
    return {k: {"path": f"{k}.jpg", "credit": "", "ai": False, "source": "commons", "qa": {"w": 1088, "h": 1920}}
            for k in ("__hook__", "tranquoctuan", "tide_ships", "river_mouth") if k not in drop}


def test_A_stamp_truoc_close_khong_day_ve_nguoi_viet():
    # Đo trên Oracle: "cảnh 8->9 cùng khung 'edge-band' (stamp -> close)" đốt đề. Bộ dựng tự đổi thiết bị.
    msg = " ".join(spec.draft_lint(_stamp_before_close(), topic(0), hook_card=True))
    assert "cùng khung" not in msg and "đa dạng cảnh" not in msg


@pytest.mark.parametrize("hook_card", [True, False])
def test_A_spec_stamp_truoc_close_doi_thiet_bi(hook_card):
    sp = spec.build("al_x", topic(0), _stamp_before_close(), _all_imgs(), hook_card, "o.mp4")
    from pipelines.vsd.auto import rotation as RT
    assert sp["scenes"][-1]["device"] == "close" and sp["scenes"][-2]["device"] != "stamp"
    assert spec.spec_variety(sp) == [] and RT.warns(sp["scenes"], not hook_card) == []     # cả khung lẫn trục


def test_A_spec_khong_bao_gio_de_hai_canh_lien_ke_cung_khung():
    import random
    import studio
    base = good_draft()
    body = [ln["visual"] for ln in base["lines"][1:-1]]
    rng = random.Random(17)
    t = topic(0)
    tried = 0
    for _ in range(400):
        order = body[:]
        rng.shuffle(order)
        kinds = [v["kind"] for v in order]
        if any(a == b for a, b in zip(kinds, kinds[1:])):
            continue                                    # luật người viết (hai câu liền cùng kind): ngoài phạm vi
        d = json.loads(json.dumps(base))
        for ln, v in zip(d["lines"][1:-1], order):
            ln["visual"] = v
        for drop in ((), ("tide_ships",), ("tranquoctuan", "river_mouth")):     # cả khi ảnh hỏng -> cảnh không ảnh
            for hc in (True, False):
                sp = spec.build("al_" + "".join(kinds) + str(hc), t, d, _all_imgs(drop), hc, "o.mp4")
                fr = [studio.device_meta(s)["framing"] for s in sp["scenes"]]
                assert all(a != b for a, b in zip(fr, fr[1:])), ([s["device"] for s in sp["scenes"]], fr)
                assert not [w for w in spec.spec_variety(sp) if "cùng khung" in w]
                tried += 1
        if tried >= 60:
            break
    assert tried >= 60


def test_A_untangle_doi_canh_truoc_close_co_dinh():
    from pipelines.vsd.auto import rotation as RT
    devs = [{"device": d} for d in ("hook_slam", "pan_tour", "stamp", "close")]
    out, moves = RT.untangle(devs, lambda i, sc: [{"device": "window"}, {"device": "source_card"}],
                             no_card=False, fixed={0, 3})
    assert [s["device"] for s in out] == ["hook_slam", "pan_tour", "window", "close"] and moves == 1
    assert not _adjacent(out)


def test_B_prompt_neu_tran_lay_tu_rules(monkeypatch):
    insp = {"short": "S", "pack": "P", "profile": "VSD"}
    p = agy.write_prompt(topic(0), insp)
    assert f"≤ {rules.VISUAL_LIMITS['source']} ký tự" in p and f"≤ {rules.VISUAL_LIMITS['label']} ký tự" in p
    assert f"ít nhất {rules.MIN_IMAGE_LINES} câu" in p and "kể cả câu 1" in p
    # một nguồn sự thật: đổi hằng số trong rules thì prompt đổi theo, lint cũng đổi theo
    monkeypatch.setitem(rules.VISUAL_LIMITS, "source", 37)
    monkeypatch.setattr(rules, "MIN_IMAGE_LINES", 5)
    p = agy.write_prompt(topic(0), insp)
    assert "≤ 37 ký tự" in p and "ít nhất 5 câu" in p
    assert "cần ít nhất 5 câu dùng visual image" in spec.draft_lint(good_draft(), topic(0), True)


def _long_source_topic():
    t = json.loads(json.dumps(topic(0)))
    t["sources"][1]["name"] = "Wikipedia tiếng Việt, mục Bãi cọc Yên Giang ở thị xã Quảng Yên"
    return t


def test_B_tu_cat_source_qua_dai_o_ranh_gioi_tu():
    t, d = _long_source_topic(), good_draft()
    long_src = t["sources"][1]["name"].upper()
    assert len(long_src) > rules.VISUAL_LIMITS["source"]
    d["lines"][7]["visual"]["source"] = long_src
    texts = [ln["text"] for ln in d["lines"]]
    fixes = spec.autofix(d)
    v = d["lines"][7]["visual"]
    assert fixes and len(v["source"]) <= rules.VISUAL_LIMITS["source"]
    assert v["source"] == "WIKIPEDIA TIẾNG VIỆT"                       # bỏ đuôi từ dấu phẩy, không cắt giữa tên
    assert [ln["text"] for ln in d["lines"]] == texts                                    # không đụng lời đọc
    assert not [i for i in spec.draft_lint(d, t, True) if "source" in i]
    assert not [i for i in rules.draft_issues(d, t) if "nguồn" in i]
    assert spec.autofix(d) == []                                                         # chạy lại: không đổi gì


def test_B_tu_bo_nhan_moc_nam_qua_dai_khong_cat_nghia():
    d = good_draft()
    d["lines"][1]["visual"]["items"][0]["label"] = "THỦY QUÂN NGUYÊN RÚT VỀ BẠCH ĐẰNG"
    fixes = spec.autofix(d)
    assert fixes and d["lines"][1]["visual"]["items"][0]["label"] == ""
    assert d["lines"][1]["visual"]["items"][0]["yr"] == "1288"
    assert not [i for i in spec.draft_lint(d, topic(0), True) if "nhãn" in i]


def test_B_loop_tu_sua_truoc_lint_khong_ton_luot_viet_lai(cfg):
    d = good_draft()
    d["lines"][1]["visual"]["items"][0]["label"] = "THỦY QUÂN NGUYÊN RÚT VỀ BẠCH ĐẰNG"
    fake = FakeLLM(draft=d)
    code, res = loop.step(cfg, deps(fake))
    assert code == "ok" and res["draft"] == 1 and fake.kinds().count("write") == 1
    assert "autofix" in cfg.log.read_text()


def test_C_mac_dinh_hai_lan_viet_lai_va_doc_env(cfg, monkeypatch):
    assert cfg.max_rewrites == 2
    monkeypatch.setenv("VSD_MAX_REWRITES", "1")
    assert config.load().max_rewrites == 1


def test_C_ban_thu_ba_dat_khi_hai_ban_dau_truot(cfg):
    fake = FakeLLM(reviews=["fail", "fail", "pass"])
    code, res = loop.step(cfg, deps(fake))
    assert code == "ok" and res["draft"] == 3, res
    assert fake.kinds()[:6] == ["write", "review"] * 3
    assert "BẢN TRƯỚC BỊ LOẠI" in fake.prompts[4] and "thêm chi tiết ngoài đề" in fake.prompts[4]


@pytest.mark.parametrize("so_loi,ban,lan", [(1, 4, 3), (2, 4, 3), (3, 3, 2)])
def test_C_truot_het_ban_thi_failed_ghi_dung_so_lan(cfg, so_loi, ban, lan):
    """Bản cuối còn 1–2 lỗi: thêm đúng một lần; từ 3 lỗi thì dừng như cũ. Câu báo đếm số lần viết lại THẬT."""
    fake = FakeLLM()
    d = deps(fake)
    base = d.llm_run["claude"]

    def soat(c, prompt, schema, cwd):
        if schema is not agy.REVIEW_SCHEMA:
            return base(c, prompt, schema, cwd)
        fake.calls.append(("claude", "review"))
        return {"verdict": "fail", "issues": [{"where": f"câu {i}", "quote": "x", "problem": "sai"} for i in range(so_loi)]}, {}
    d.llm_run["claude"] = soat
    code, _ = loop.step(cfg, d)
    assert code == "item_failed" and fake.kinds() == ["write", "review"] * ban
    assert f"sau {lan} lần viết lại" in row(cfg)["reason"]


def test_C_suyt_dat_them_mot_lan_thi_dat(cfg):
    code, res = loop.step(cfg, deps(FakeLLM(reviews=["fail", "fail", "fail", "pass"])))
    assert code == "ok" and res["draft"] == 4, res



def test_A_spec_variety_xet_bien_the_khong_bao_nham():
    # hook_slam:fullbleed (full-bleed) -> stamp (edge-band) là hợp lệ; chỉ xét tên thiết bị thì báo nhầm "cùng khung".
    sp = {"scenes": [{"device": "hook_slam", "variant": "fullbleed"}, {"device": "stamp"}, {"device": "pan_tour"},
                     {"device": "source_card"}, {"device": "close"}]}
    assert spec.spec_variety(sp) == []
    sp["scenes"][0] = {"device": "hook_slam"}
    assert any("cùng khung" in w for w in spec.spec_variety(sp))


def test_B_source_khong_co_dau_ngat_thi_de_nguyen_cho_lint_bao():
    t, d = _long_source_topic(), good_draft()
    t["sources"][1]["name"] = "Wikipedia tiếng Việt mục Bãi cọc Yên Giang ở thị xã Quảng Yên"
    d["lines"][7]["visual"]["source"] = t["sources"][1]["name"].upper()
    assert spec.autofix(d) == [] and d["lines"][7]["visual"]["source"] == t["sources"][1]["name"].upper()
    assert any("visual.source" in i for i in spec.draft_lint(d, t, True))


def test_B_the_chu_tu_dung_theo_tran_rules_khong_cat_giua_tu():
    t = json.loads(json.dumps(topic(0)))
    t["sources"][0]["name"] = "Đại Việt sử ký toàn thư — bản in Chính Hòa năm Đinh Sửu quyển năm"
    line = {"text": "Quân Trần chờ lúc **nước triều rút** rồi mới đánh vào đoàn thuyền đang mắc cạn giữa dòng sông lớn.",
            "facts": ["f3"], "visual": {"kind": "image", "key": "tide_ships",
                                         "note": "NƯỚC TRIỀU RÚT, THUYỀN MẮC CẠN GIỮA DÒNG"}}
    cands = spec._text_cands(3, line, t)
    L = rules.VISUAL_LIMITS
    sc = next(c for c in cands if c["device"] == "source_card")
    assert sc["source"] == "ĐẠI VIỆT SỬ KÝ TOÀN THƯ" and len(sc["source"]) <= L["source"]
    assert len(sc["snippet"].replace("[[", "").replace("]]", "")) <= L["snippet"]
    for c in cands:
        if c["device"] == "window":
            assert c["lab"] in ("", "NƯỚC TRIỀU RÚT") and len(c["lab"]) <= L["note"]
        if c["device"] == "stamp":
            assert all(len(x["text"]) <= L["text"] for x in c["stamps"])


def test_C_tran_viet_lai_toi_da_4(cfg, monkeypatch):
    monkeypatch.setenv("VSD_MAX_REWRITES", "50")
    assert config.load().max_rewrites == 4


class _VaryLLM(FakeLLM):
    """Mỗi lượt soát trượt một lỗi KHÁC nhau, lượt thứ ba đạt."""

    def runner(self, name):
        base = super().runner(name)

        def run(cfg, prompt, schema, cwd):
            if schema is agy.REVIEW_SCHEMA:
                self.prompts.append(prompt)
                self.calls.append((name, "review"))
                k = sum(1 for _, x in self.calls if x == "review")
                if k >= 3:
                    return {"verdict": "pass", "issues": []}, {}
                return {"verdict": "fail", "issues": [{"where": "câu 3", "quote": "x", "problem": f"lỗi số {k}"}]}, {}
            return base(cfg, prompt, schema, cwd)
        return run


def test_C_viet_lai_nhan_loi_gop_moi_ban_truoc_khong_lap(cfg):
    fake = _VaryLLM()
    code, res = loop.step(cfg, deps(fake))
    assert code == "ok" and res["draft"] == 3
    third = fake.prompts[4]
    assert third.count("lỗi số 1") == 1 and third.count("lỗi số 2") == 1


def test_commons_ban_ghi_vao_log_cua_de(cfg, monkeypatch):
    """Commons báo bận phải hiện trong log thật của vòng, kèm mã đề (trước đây trông như "không có ảnh")."""
    import hf_commons
    monkeypatch.setattr(hf_commons, "search", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("Commons đang bận: x")))
    r = media.Resolver(cfg, "de_x")
    seen = []
    monkeypatch.setattr(loop, "log", lambda c, *a, **k: seen.append(a))
    d = deps(FakeLLM())
    d.resolver = lambda c, t: r
    r.library = lambda *a, **k: None
    r.commons = lambda *a, **k: (_ for _ in ()).throw(media.MediaError("x"))
    r.cloudflare = lambda *a, **k: (_ for _ in ()).throw(media.CFQuota("hết"))
    loop.step(cfg, d)
    hits = [a for a in seen if len(a) > 2 and a[2] == "commons_error"]
    assert hits and hits[0][0] == "media" and hits[0][1] and "đang bận" in hits[0][3]


# ---------------------------------------------------------------- hết neuron: chờ sang ngày sau (22/12)
def _het_neuron(cfg, ngay_lich):
    """Sổ neuron đã cạn + `ngay_lich` ngày lịch đã hẹn sẵn (5 khung/ngày)."""
    cfg.state_dir.mkdir(parents=True, exist_ok=True)
    (cfg.state_dir / "cf_usage.json").write_text(json.dumps({media._today(): {"neurons": cfg.cf_daily_neurons, "images": 40, "errors": 0}}))
    at = (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()
    cfg.ledger.parent.mkdir(parents=True, exist_ok=True)
    cfg.ledger.write_text(json.dumps([{"id": f"x{i}", "publish_at": at} for i in range(int(ngay_lich * cfg.slots_per_day))]))


def test_het_neuron_de_thieu_anh_thi_cho_khong_tinh_truot(cfg):
    """22/12: hết neuron từ 10:12 UTC, 8 bài ra liền không ảnh nào. Nay đề chờ, không failed, không đếm hoãn."""
    _het_neuron(cfg, 2)
    fake, seen = FakeLLM(), []
    for _ in range(6):
        code, res = loop.step(cfg, deps(fake, resolver=_real_resolver()))
        seen.append(code)
    st = topics.Store(cfg.db)
    assert st.counts() == {"todo": 3, "doing": 0, "done": 0, "failed": 0}
    assert all(r["defers"] == 0 for r in st.rows()) and seen[-1] == "throttled" and "00:00 UTC" in res["why"]
    n = len(fake.calls)
    loop.step(cfg, deps(fake, resolver=_real_resolver()))
    assert len(fake.calls) == n                                         # đề đang chờ không đốt thêm lượt viết
    assert not list((cfg.queue).glob("ready/*.json")) and loop.status(cfg)["waiting_images"] == 3
    (cfg.state_dir / "cf_usage.json").write_text(json.dumps({"2020-01-01": {"neurons": 8000}}))      # sang ngày mới
    code, res = loop.step(cfg, deps(fake, resolver=_draw_resolver([])))
    assert code == "ok" and res["topic"] == TID and "tide_ships" not in res["fallback"]


def test_het_neuron_lich_duoi_hai_ngay_thi_van_ra_bai(cfg):
    _het_neuron(cfg, 1.8)
    _de_chi_ve(cfg, 0, 1, 2)
    topics.Store(cfg.db).sync_dir(cfg.topics_dir)
    assert loop.status(cfg)["waiting_images"] == 0                      # lịch sắp trống: không đề nào thật sự phải chờ
    code, res = loop.step(cfg, deps(FakeLLM(), resolver=_real_resolver()))
    assert code == "ok" and ready(cfg)["packaging"]["images"] == {"__hook__": "texture"}


def test_het_neuron_de_chi_co_hinh_ve_khong_duoc_lay_va_lead_them_anh_thi_xet_lai(cfg):
    _het_neuron(cfg, 3)
    f = cfg.topics_dir / "dot_test.json"
    data = json.loads(f.read_text())
    data["topics"] = data["topics"][:1]
    vis = data["topics"][0]["visuals"]
    goc = json.loads(json.dumps(vis))
    for v in (vis["hook"], *vis["items"]):
        for k in ("library_tag", "commons", "commons_query"):
            v.pop(k, None)
        v["draw"] = "a wooden boat on a river"
    f.write_text(json.dumps(data))
    fake = FakeLLM()
    assert loop.step(cfg, deps(fake))[0] == "throttled" and fake.calls == []   # biết trước là thiếu: không gọi LLM
    for v, g in zip((vis["hook"], *vis["items"]), (goc["hook"], *goc["items"])):
        v["commons"] = g.get("commons") or "File:Thuyền.jpg"
    f.write_text(json.dumps(data))
    code, res = loop.step(cfg, deps(fake))
    assert code == "ok", res


# ---------------------------------------------------------------- khung 0 mượn ảnh: câu 1 phải theo ảnh thật
class _HookHong(FakeResolver):
    def get(self, key, vs, hook=False, skip=()):
        if hook:
            raise media.NoImage("__hook__: hết nguồn")
        return super().get(key, vs, hook, skip)


def test_khung_0_muon_anh_thi_viet_lai_cau_1_theo_anh_muon(cfg):
    """al_su_ngoquyen_coloa_939: câu 1 tả thành Cổ Loa trên ảnh cọc Bạch Đằng, không cổng nào bắt được."""
    fake = FakeLLM()
    code, res = loop.step(cfg, deps(fake, resolver=_HookHong))
    assert code == "ok" and res["draft"] == 2, res
    t = topic(0)
    src = ready(cfg)["packaging"]["images"]["__hook__"]
    what = next(v["what"] for v in t["visuals"]["items"] if v["key"] == src.removeprefix("reuse:"))
    viet, soat = [p for p in fake.prompts if "BẢN TRƯỚC BỊ LOẠI" in p], [p for p in fake.prompts if "BẢN CẦN SOÁT" in p]
    khung0 = f"HÌNH KHUNG 0 (câu đầu phải chỉ vào hình này): {what}"
    assert len(viet) == 1 and "khung 0 nay là hình khác" in viet[0] and khung0 in viet[0]
    assert len(soat) == 2 and khung0 not in soat[0] and khung0 in soat[1]      # bản mới soát lại theo ảnh thật


def test_khung_0_muon_anh_khong_tru_vao_so_lan_viet_lai(cfg):
    cfg.max_rewrites = 0
    code, res = loop.step(cfg, deps(FakeLLM(), resolver=_HookHong))
    assert code == "ok" and res["draft"] == 2


def test_khung_0_nen_giay_chi_viet_lai_khi_cau_1_chi_tro(cfg):
    d = good_draft()
    d["lines"][0]["text"] = KHONG_CHI_TRO
    code, res = loop.step(cfg, deps(FakeLLM(draft=d), resolver=_real_resolver()))
    assert code == "ok" and res["draft"] == 1


def _prompts(fake, khoa):
    return [p for p in fake.prompts if khoa in p]


def test_khung_0_nen_giay_cau_1_chi_tro_thi_viet_lai_va_soat_lai(cfg):
    fake = FakeLLM()                                                    # câu 1: "Đây là những đầu cọc…"
    code, res = loop.step(cfg, deps(fake, resolver=_real_resolver()))
    assert code == "ok" and res["draft"] == 2, res
    viet, soat = _prompts(fake, "BẢN TRƯỚC BỊ LOẠI"), _prompts(fake, "BẢN CẦN SOÁT")
    assert "khung 0 nay không có hình" in viet[0] and "nền giấy trơn, KHÔNG có hình" in viet[0]
    assert len(soat) == 2 and "nền giấy trơn" not in soat[0] and "nền giấy trơn, KHÔNG có hình" in soat[1]


def test_khung_0_nen_giay_ban_1_truot_bo_cuc_thi_ban_2_van_biet_khong_co_hinh(cfg):
    """Bản 1 không chỉ trỏ nên khỏi viết lại, rồi trượt bố cục; bản 2 lại viết "Đây là…": không được lọt."""
    d = good_draft()
    chi_tro = d["lines"][0]["text"]
    d["lines"][0]["text"] = KHONG_CHI_TRO
    fake, lan = FakeLLM(draft=d), []

    def layout(c, q):
        lan.append(q)
        fake.draft["lines"][0]["text"] = chi_tro
        return ("err", "tràn") if len(lan) == 1 else ("ok", "")
    dp = deps(fake, resolver=_real_resolver())
    dp.layout = layout
    code, res = loop.step(cfg, dp)
    viet, soat = _prompts(fake, "BẢN TRƯỚC BỊ LOẠI"), _prompts(fake, "BẢN CẦN SOÁT")
    assert "nền giấy trơn, KHÔNG có hình" in viet[0] and "nền giấy trơn, KHÔNG có hình" in soat[1]
    assert "khung 0 nay không có hình" in viet[1] and code == "ok" and res["draft"] == 3


def test_khung_0_nen_giay_viet_lai_van_chi_tro_thi_truot(cfg):
    """Bên soát bỏ sót thì cổng tất định vẫn chặn, bài không vào ready."""
    fake = FakeLLM()
    fake.bo_chi_tro = False
    code, res = loop.step(cfg, deps(fake, resolver=_real_resolver()))
    assert code == "item_failed" and "khung 0 nay không có hình" in str(res), (code, res)
    assert not list((cfg.queue / "ready").glob("*.json"))


@pytest.mark.parametrize("cau,bat", [
    ("Đây là hai chữ khắc trên đá.", True), ("Chiếc kiệu sơn son này rước vua.", True), ("Ngọn núi kia từng có tên khác.", True),
    ("Bức ảnh chụp cổng thành.", True), ("Cổng thành trong hình có ba vòm.", True), ("Người trên tranh là Nguyễn Trãi.", True),
    ("Năm ấy, quân Nguyên rút về.", False), ("Từ đó, dân gọi là hồ Gươm.", False), ("Một hôm nọ, vua đi săn.", False),
    ("Trước đây, sông chảy sát chân thành.", False), ("Ngày này năm 1288, thủy triều rút.", False), ("Người sau này gọi ông là Thầy.", False),
    ("Xưa kia, đất này", True), ("Xưa kia, Cổ Loa có ba vòng thành.", False), ("Bên kia sông là quân Nguyên.", False),
    ("Hai họ trong tranh chấp ngôi báu.", False), ("Thành xây trên hình dáng con rùa.", False)])
def test_tu_chi_tro_vao_hinh(cau, bat):
    d = good_draft()
    d["lines"][0]["text"] = cau
    t, ask = loop._refit_hook(topic(0), d, "texture")
    assert bool(ask) is bat and "KHÔNG có hình" in t["visuals"]["hook"]["what"]
    assert loop._refit_hook(topic(0), d, "commons") == (topic(0), None)


def test_khung_0_thanh_the_chu_thi_lint_vong_sau_tinh_the_chu(cfg, monkeypatch):
    """spec.build ép hook_slam khi khung 0 là nền giấy/ảnh mượn; lint bản viết lại phải tính đúng thiết bị ấy."""
    cfg.hook_card, seen, that = "nocard", [], spec.draft_lint
    monkeypatch.setattr(spec, "draft_lint", lambda d, t, hook_card=True: seen.append(hook_card) or that(d, t, hook_card))
    code, _ = loop.step(cfg, deps(FakeLLM(), resolver=_HookHong))
    assert code == "ok" and seen == [False, True]


def _de_chi_ve(cfg, *vitri):
    """Các đề ở `vitri` chỉ còn nguồn vẽ."""
    f = cfg.topics_dir / "dot_test.json"
    data = json.loads(f.read_text())
    for i, t in enumerate(data["topics"]):
        for v in (t["visuals"]["hook"], *t["visuals"]["items"]):
            for k in ("library_tag", "commons", "commons_query", "draw"):
                v.pop(k, None)
            v.update({"draw": "a wooden boat"} if i in vitri else {"commons": "File:Thuyen.jpg"})
    f.write_text(json.dumps(data))


def _ve_ton_neuron(drawn):
    """Resolver thật, Cloudflare giả trừ neuron thật như cf_generate."""
    mk = _draw_resolver(drawn)

    def mk2(cfg, tid):
        r = mk(cfg, tid)
        ve = r.cloudflare

        def cf(c, prompt, dst):
            if not media.cf_has_budget(c):
                raise media.CFQuota("hết")
            media._cf_record(c, c.cf_neurons_per_image, True)
            return ve(c, prompt, dst)
        r.cloudflare = cf
        return r
    return mk2


def test_het_neuron_giua_bai_thi_cho_va_khong_goi_lai(cfg):
    _de_chi_ve(cfg, 0, 1, 2)
    _het_neuron(cfg, 2)
    media._cf_record(cfg, -cfg.cf_neurons_per_image, True)              # còn đúng một ảnh
    fake, drawn = FakeLLM(), []
    code, res = loop.step(cfg, deps(fake, resolver=_ve_ton_neuron(drawn)))
    assert code == "deferred" and res["topic"] == TID and [k for k, _ in drawn] == ["__hook__"]
    r = row(cfg)
    assert (r["status"], r["defers"]) == ("todo", 0) and topics.Store(cfg.db).get(f"wait_images:{TID}")[0] == media._today()
    n = len(fake.calls)
    assert loop.step(cfg, deps(fake, resolver=_ve_ton_neuron(drawn)))[0] == "throttled" and len(fake.calls) == n


def test_het_neuron_lay_de_du_anh_truoc_de_chi_co_hinh_ve(cfg):
    _de_chi_ve(cfg, 0)
    for ngay in (3, 1):                                                 # cả khi lịch sắp trống: đề có ảnh vẫn đi trước
        _het_neuron(cfg, ngay)
        code, res = loop.step(cfg, deps(FakeLLM()))
        assert code in ("ok", "item_failed") and res["topic"] != TID
    assert row(cfg)["status"] == "todo" and row(cfg)["attempts"] == 0


@pytest.mark.parametrize("con_ve,cho", [(2, True), (3, False)])
def test_het_neuron_truoc_luot_ve_cuoi_thi_cho_bi_loai_du_luot_thi_khong(cfg, con_ve, cho):
    """Bị loại 2 lần rồi mới hết neuron: lượt vẽ thứ 3 chưa chạy nên vẫn phải chờ. Bị loại cả 3 lần thì chờ cũng vô ích."""
    _de_chi_ve(cfg, 0, 1, 2)
    f = cfg.topics_dir / "dot_test.json"
    data = json.loads(f.read_text())
    for v in data["topics"][0]["visuals"]["items"]:                      # chỉ khung 0 phải vẽ
        v.pop("draw")
        v["commons"] = "File:Thuyen.jpg"
    f.write_text(json.dumps(data))
    _het_neuron(cfg, 2)
    media._cf_record(cfg, -3 * cfg.cf_neurons_per_image, True)
    drawn = []

    def mk(c, tid):
        r, src = _ve_ton_neuron(drawn)(c, tid), c.img_dir / "nguon.jpg"
        src.parent.mkdir(parents=True, exist_ok=True)
        src.write_bytes(_jpeg())
        r.commons = lambda name: (src, "PD")
        ve = r.cloudflare

        def cf(c, prompt, dst):
            if len(drawn) == con_ve:                                    # sổ còn neuron nhưng Cloudflare báo hết ngày
                media._cf_record(c, 0, False, "quota")
                raise media.CFQuota("Cloudflare HTTP 429")
            return ve(c, prompt, dst)
        r.cloudflare = cf
        return r
    code, res = loop.step(cfg, deps(RedrawLLM("__hook__.jpg", ["có chữ"] * 3), resolver=mk))
    assert len(drawn) == con_ve
    assert code == ("deferred" if cho else "ok"), res


# ---------------------------------------------------------------- thẻ mở
def test_the_mo_khong_in_nam_hai_lan_va_khong_che_anh_that():
    """al_dia_cotco_hanoi_1812: hook_poster in "1812" to rồi lại "1812" ở cụm 2, ảnh Cột cờ còn dải 270 px."""
    from pipelines.vsd.auto import rotation
    s = {"device": "hook_slam", "line": 0, "img": "a.jpg", "groups": [{"text": "CỘT CỜ HÀ NỘI"}, {"text": "1812", "big": True}]}
    assert "hook_poster" not in [c["device"] for c in rotation.alternatives(s, {"year": "1812"})]
    s["groups"][1]["text"] = "HAI TRĂM NĂM"
    assert "hook_poster" in [c["device"] for c in rotation.alternatives(s, {"year": "1812"})]
    img = {"path": "a.jpg", "credit": "", "ai": False, "source": "commons", "qa": {"w": 1088, "h": 1920}}
    for i in range(12):
        sp = spec.build(f"al_x{i}", topic(0), good_draft(), {"__hook__": img}, True, "o.mp4")
        assert sp["scenes"][0]["device"] == "hook_slam" and not sp["scenes"][0]["kick"]     # kicker chung đã in năm


# ---------------------------------------------------------------- chú thích phải là tên của đúng thứ trong ảnh (23/12)
def test_ben_soat_biet_anh_dang_chieu_duoi_moi_chu_thich():
    """al_dia_langminhmang_1840: nhãn "ĐẠI HỒNG MÔN" trên ảnh bia đá, tên có trong dữ kiện nên bên soát cho qua."""
    p, t = agy.review_prompt(topic(0), good_draft()), topic(0)
    what = next(v["what"] for v in t["visuals"]["items"] if v["key"] == "tranquoctuan")
    dong = next(x for x in p.splitlines() if x.startswith("3. Hưng Đạo Vương cho đóng"))
    assert f"ẢNH ĐANG CHIẾU: {what}" in dong and "HƯNG ĐẠO VƯƠNG" in dong
    assert "tên của thứ khác là lỗi dù tên có trong dữ kiện" in p
    assert not any("ẢNH ĐANG CHIẾU" in x for x in p.splitlines() if not x.startswith(("3.", "ẢNH")))
    # câu 5, 7 là ảnh không chú thích: không đưa mô tả ảnh vào, kẻo bên soát bắt cả thứ không có chữ nào trên hình
    assert "là TÊN của đúng thứ trong hình ấy" in agy.line_visuals()


def _notes(sp):
    return {s["line"]: [x["note"] for x in s["stops"] if x.get("note")] for s in sp["scenes"] if s["device"] == "pan_tour" and s["line"]}


@pytest.mark.parametrize("nguon,item,giu", [
    ("commons_search", {"commons_query": "Minh Mang tomb", "_file": "File:03_Map_of_the_Mausoleum.png"}, False),   # tìm ra bản đồ
    ("commons_search", {"commons_query": "Minh Mang tomb", "_file": "File:Lang Minh Mang.jpg"}, True),
    ("commons", {"commons": "File:Tượng.jpg", "draw": "statue"}, True),
    ("commons_search", {"commons": "File:Tượng.jpg", "commons_query": "tuong"}, False),     # file chỉ định hỏng, lấy ảnh tìm được
    ("ai", {"commons_query": "tuong", "draw": "statue"}, False),
    ("ai", {"draw": "statue"}, True), ("commons_search", {"commons_query": "tuong", "draw": "statue"}, True),
    ("commons", {"commons": "File:03_Map_of_the_Mausoleum.png"}, False),
    ("commons", {"commons": "File:Codohoalu1.jpg", "what": "Sơ đồ kinh đô Hoa Lư thế kỷ 10"}, False)])
def test_anh_thay_nguon_hoac_ban_do_thi_bo_chu_thich(nguon, item, giu):
    t = json.loads(json.dumps(topic(0)))
    it = next(v for v in t["visuals"]["items"] if v["key"] == "tranquoctuan")
    for k in ("library_tag", "commons", "commons_query", "draw"):
        it.pop(k, None)
    it.update({"what": "Tượng Trần Quốc Tuấn", **{k: v for k, v in item.items() if k != "_file"}})
    imgs = _all_imgs()
    imgs["tranquoctuan"] = {**imgs["tranquoctuan"], "source": nguon, "file": item.get("_file")}
    d = good_draft()
    for i in range(6):
        sp = spec.build(f"al_n{i}", t, d, imgs, True, "o.mp4")
        assert _notes(sp)[2] == (["HƯNG ĐẠO VƯƠNG"] if giu else [])
    assert d["lines"][2]["visual"]["note"] == "HƯNG ĐẠO VƯƠNG"            # không sửa bản lời


def test_tat_tim_commons_thi_anh_ve_la_nguon_dau():
    it, ve = {"what": "Tượng", "commons_query": "tuong", "draw": "statue"}, {"source": "ai"}
    assert spec.note_fits(it, ve, commons_search=False) and not spec.note_fits(it, ve)


def test_mo_khong_the_ma_cau_2_la_anh_thi_tu_mo_bang_the():
    """van_haithuonglanong_1782 trượt 6 bản vì "cảnh 0->1 cùng trục chuyển động 'camera'"."""
    d = good_draft()
    d["lines"][1]["visual"], d["lines"][2]["visual"] = d["lines"][2]["visual"], d["lines"][1]["visual"]
    assert not [x for x in spec.draft_lint(d, topic(0), hook_card=False) if "cảnh 0->1" in x]
    sp = spec.build("al_x", topic(0), d, _all_imgs(), False, "o.mp4")
    assert sp["scenes"][0]["device"].startswith("hook_") and sp["scenes"][1]["device"] == "pan_tour" and "hook_card" not in sp
    assert spec.spec_variety(sp) == [] and sp["packaging"]["ab"] == "VSD-AL-card"
    assert spec.build("al_x", topic(0), good_draft(), _all_imgs(), False, "o.mp4")["scenes"][0]["device"] == "pan_tour"


# ---------------------------------------------------------------- agent rút đề tự nạp
@pytest.fixture
def lead(cfg):
    """Sổ có 3 đề nằm trong file agent nạp."""
    f = cfg.topics_dir / "lead_20261223.json"
    (cfg.topics_dir / "dot_test.json").rename(f)
    st = topics.Store(cfg.db)
    assert st.sync_dir(cfg.topics_dir)["added"] == 3
    return st, f


def _rut(cfg, st, tid=TID):
    return loop.withdraw_topic(cfg, st, tid, "trùng đề cũ")


def test_rut_de_thi_failed_go_khoi_file_va_khong_nap_lai(cfg, lead):
    st, f = lead
    old = f.read_bytes()
    res = _rut(cfg, st)
    left = json.loads(f.read_text(encoding="utf-8"))
    assert TID not in [t["id"] for t in left["topics"]] and len(left["topics"]) == 2 and left["batch"] == json.loads(old)["batch"]
    assert (cfg.state_dir / "topics_withdrawn" / res["sao_luu"]).read_bytes() == old
    assert (row(cfg)["status"], row(cfg)["reason"]) == ("failed", "agent rút đề: trùng đề cũ")
    assert st.sync_dir(cfg.topics_dir) == {"added": 0, "updated": 0, "errors": []}
    f.write_bytes(old)                                       # vòng lỡ đọc file cũ ngay trước khi rút
    st.sync_dir(cfg.topics_dir)
    assert row(cfg)["status"] == "failed" and st.claim()["id"] != TID and "withdraw" in cfg.log.read_text(encoding="utf-8")


@pytest.mark.parametrize("status", ["doing", "done", "failed"])
def test_rut_chi_khi_todo(cfg, lead, status):
    st, f = lead
    st.finish(TID, status, "cũ")
    old = f.read_bytes()
    with pytest.raises(topics.Refused, match=status):
        _rut(cfg, st)
    assert f.read_bytes() == old and row(cfg)["reason"] == "cũ"


def test_khong_rut_de_cua_lead_tren_mac_hay_id_la(cfg):
    st = topics.Store(cfg.db)
    st.sync_dir(cfg.topics_dir)
    for tid, why in ((TID, "không phải đề agent nạp"), ("su_khong_co", "không có trong sổ")):
        with pytest.raises(topics.Refused, match=why):
            _rut(cfg, st, tid)
    assert row(cfg)["status"] == "todo"


def test_rut_ghi_file_hong_thi_so_tro_lai(cfg, lead, monkeypatch):
    st, f = lead
    old = f.read_bytes()

    def boom(*a):
        raise OSError("đĩa đầy")
    monkeypatch.setattr(topics.os, "replace", boom)
    with pytest.raises(OSError):
        _rut(cfg, st)
    assert row(cfg)["status"] == "todo" and f.read_bytes() == old


def test_rut_co_tran_moi_ngay(cfg, lead, monkeypatch):
    st, _ = lead
    monkeypatch.setattr(topics, "WITHDRAW_MAX_DAY", 1)
    ids = [r["id"] for r in st.rows()]
    st.finish(ids[2], "failed", "lỗi máy")                   # trượt thường không tính vào trần
    _rut(cfg, st, ids[0])
    with pytest.raises(topics.Refused, match="trần 1"):
        _rut(cfg, st, ids[1])
    with st._tx() as c:
        c.execute("UPDATE topics SET updated_at='2026-01-01T00:00:00+00:00' WHERE id=?", (ids[0],))
    assert _rut(cfg, st, ids[1])["con_lai"] == 1


def test_lenh_rut_bao_ma_thoat(cfg, lead, monkeypatch, capsys):
    monkeypatch.setattr(loop.config_mod, "load", lambda: cfg)
    assert loop.main(["autoloop-withdraw", TID, "trùng đề cũ"]) == 0
    assert loop.main(["autoloop-withdraw", TID, "trùng đề cũ"]) == 1
    assert json.loads(capsys.readouterr().out.splitlines()[-1])["code"] == "refused"


def test_de_da_rut_thi_retry_tu_choi_va_tran_khong_giam(cfg, lead, monkeypatch, capsys):
    st, _ = lead
    monkeypatch.setattr(topics, "WITHDRAW_MAX_DAY", 1)
    ids = [r["id"] for r in st.rows()]
    _rut(cfg, st, ids[0])
    st.finish(ids[1], "failed", "Lead rút 23/12: trùng")
    for i in ids[:2]:
        assert not st.retry(i) and not loop.retry_topic(cfg, st, i) and not loop.retry_topic(cfg, st, i, force=True)
        assert row(cfg, i)["status"] == "failed" and "rút" in row(cfg, i)["reason"]
    assert "id khác" in capsys.readouterr().err and "refused" in cfg.log.read_text(encoding="utf-8")
    with pytest.raises(topics.Refused, match="trần 1"):
        _rut(cfg, st, ids[2])
    st.finish(ids[2], "failed", None)                        # trượt không ghi lý do vẫn retry được
    assert st.retry(ids[2])
