"""intel/config.py: khối `intel` trong 6 hồ sơ kênh; channel_profile.py vẫn nạp được mọi hồ sơ (T1, #642)."""
from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from intel import config  # noqa: E402
from library.tools import channel_profile  # noqa: E402

SIX = ["bud", "ck", "cl", "fs", "mim", "vsd"]
V2_TREND = ROOT / "creator_v2" / "factory" / "trend"
# Trọng số khởi điểm, plan oracle_intel_plan_1204.md mục 3.2 (V, A, S, W, T, N, C).
PLAN_WEIGHTS = {
    "fs": (.30, .10, .25, .10, .00, .00, .25), "bud": (.30, .10, .25, .10, .00, .00, .25),
    "vsd": (.30, .10, .20, .20, .00, .00, .20), "cl": (.30, .10, .20, .20, .05, .15, .00),
    "mim": (.25, .10, .15, .15, .05, .30, .00), "ck": (.25, .10, .15, .15, .05, .30, .00),
}


def block(kenh: str = "fs") -> dict:
    return copy.deepcopy(channel_profile.load(kenh)["intel"])


def test_channel_profile_still_loads_every_profile_with_intel_block():
    """UNKNOWN của plan mục 1.5: bộ nạp có từ chối khoá lạ không -> không; mọi hồ sơ (kể cả lich_su) vẫn nạp được."""
    assert channel_profile.ids() == ["bud", "ck", "cl", "fs", "lich_su", "mim", "vsd"]
    for kenh in channel_profile.ids():
        profile = channel_profile.load(kenh)
        assert profile["kenh"] == kenh
        assert ("intel" in profile) == (kenh in SIX)
    assert channel_profile.resolve({"channel": "CK"}) == "ck" and channel_profile.resolve({"kenh": "Văn Sử Địa"}) == "vsd"


def test_six_channels_have_valid_intel_config():
    assert config.channel_ids() == SIX
    configs = config.load_all()
    assert sorted(configs) == SIX
    for kenh, cfg in configs.items():
        assert cfg.kenh == kenh and cfg.seeds and cfg.niche and cfg.deny_groups and cfg.feeds
        assert tuple(cfg.weights[s] for s in config.SIGNALS) == PLAN_WEIGHTS[kenh]
        assert cfg.floors["ext_min_views"] == 2000
        assert cfg.competitors.auto_discover and cfg.competitors.discover_queries
    assert configs["fs"].floors == {"ext_min_views": 2000, "hit_views": 10000, "stop_floor": 1000}   # hf_brief.py:197, :199
    assert configs["bud"].floors["hit_views"] == 10000 and "stop_floor" not in configs["bud"].floors
    with pytest.raises(config.ConfigError, match="chưa có khối intel"):
        config.load("lich_su")


def test_niche_regex_matches_own_niche_and_rejects_others():
    configs = config.load_all()
    yes = {"fs": "Tử vi 2027 tuổi Mùi", "bud": "Lời Phật dạy về buông bỏ", "vsd": "Vì sao nhà Trần ba lần thắng quân Nguyên",
           "cl": "Trùm ma tuý ngoài đời thật", "mim": "ChatGPT thay đổi cách ta học", "ck": "Lãi suất tiết kiệm tháng 12"}
    for kenh, title in yes.items():
        assert configs[kenh].niche_match(title), (kenh, title)
        assert not configs[kenh].niche_match("Kết quả bóng đá Ngoại hạng Anh đêm qua"), kenh
        assert not configs[kenh].niche_match("")
        assert any(configs[kenh].niche_match(seed) for seed in configs[kenh].seeds), kenh


def test_fs_bud_niche_regex_is_the_one_hf_brief_uses():
    hf_brief = pytest.importorskip("hf_brief")
    for kenh in ("fs", "bud"):
        assert [p.pattern for p in config.load(kenh).niche] == [hf_brief.NICHE[kenh].pattern]
        assert set(hf_brief.SEEDS[kenh]) | set(hf_brief.SEARCH[kenh]) <= set(config.load(kenh).seeds)


def test_feeds_are_known_sources_with_tos_ok():
    """Plan 2.3: bản đầu chỉ bật nguồn `ok`; nguồn pending/blocked/chưa soát không được nằm trong hồ sơ."""
    from intel.sources import registry
    v2 = {s["id"]: s for s in json.loads((V2_TREND / "sources.json").read_text(encoding="utf-8-sig"))}
    sources = registry.feeds()                  # T2: sổ nguồn = V2 + intel/data/sources.json
    assert set(v2) < set(sources) and all(sources[key] == value for key, value in v2.items())
    for kenh, cfg in config.load_all().items():
        for feed in cfg.feeds:
            assert feed in sources, (kenh, feed)
            assert sources[feed]["tos_status"] == "ok", (kenh, feed)


def test_deny_groups_resolve_or_fail_closed():
    groups = json.loads((V2_TREND / "deny.json").read_text(encoding="utf-8-sig"))["groups"]
    configs = config.load_all()
    # Nhóm đã có định nghĩa ở V2 (FS/BUD dùng đủ 9 nhóm); 11 nhóm còn lại T2 định nghĩa trong intel/data/deny.json.
    from intel import deny
    assert set(deny.groups()) == set(groups) | set(config.data_file("deny")["groups"])
    for cfg in configs.values():
        assert set(config.deny_terms(cfg, deny.groups())) == set(cfg.deny_groups)
    pending_t2 = {"chiem_tinh_tay", "drama_tu_si", "ton_giao_khac", "sau_1858", "tranh_chap_lanh_tho", "ky_thi_vung_mien",
                  "dang_xet_xu", "nan_nhan_con_song", "vi_thanh_nien", "ma_co_phieu", "khuyen_nghi_mua_ban"}
    used = {name for cfg in configs.values() for name in cfg.deny_groups}
    assert pending_t2 == set(config.data_file("deny")["groups"])
    assert used <= set(groups) | pending_t2 and set(groups) <= set(configs["fs"].deny_groups) and set(groups) <= set(configs["bud"].deny_groups)
    with pytest.raises(config.ConfigError, match="chưa có từ khoá"):
        config.deny_terms(configs["fs"], groups)                               # chiem_tinh_tay chưa định nghĩa -> dừng, không bỏ qua
    full = {**groups, **{name: {"keywords": ["x"]} for name in pending_t2}}
    assert set(config.deny_terms(configs["fs"], full)) == set(configs["fs"].deny_groups)
    with pytest.raises(config.ConfigError):
        config.deny_terms(configs["mim"], {"tin_don": {"keywords": []}})


def test_competitor_ids_are_well_formed():
    fs, vsd = config.load("fs"), config.load("vsd")
    assert fs.competitors.fixed[0] == {"channel_id": "UCVBK2unmq0eiHTDVFatqbdA", "name": "Tử Vi Việt Nam"}
    assert vsd.competitors.fixed[0]["handle"] == "@bandosuviet08"
    assert vsd.competitors.fixed[0]["channel_id"] == "UCh0yW3_8EFL9xjN1c0nXf7w"       # T2 xác minh trên trang kênh công khai 04/12
    # T6 (ticket 183): hạt giống cố định 5–10/ngách, chỉ handle (resolve_handles tự đổi ra id) và ghi file nguồn trong repo.
    for kenh, cfg in config.load_all().items():
        seeds = [item for item in cfg.competitors.fixed if "channel_id" not in item]
        assert 5 <= len(seeds) <= 10, kenh
        assert all(item["nguon"] and not item["nguon"].startswith("/") for item in seeds), kenh
    both = block("fs")
    both["competitors"]["fixed"] = [{"channel_id": "UCVBK2unmq0eiHTDVFatqbdA", "handle": "@tuvivietnam", "name": "Tử Vi Việt Nam"}]
    assert config.parse_block("fs", both).competitors.fixed[0]["handle"] == "@tuvivietnam"    # có cả hai định danh, đều đúng


@pytest.mark.parametrize("mutate, message", [
    (lambda b: b.pop("seeds"), "sai khoá"),
    (lambda b: b.update(sedes=[]), "sai khoá"),
    (lambda b: b.update(seeds=[]), "seeds rỗng"),
    (lambda b: b.update(seeds="tử vi"), "danh sách chuỗi"),
    (lambda b: b.update(seeds=["a", "a"]), "trùng"),
    (lambda b: b.update(niche_regex=["("]), "biên dịch"),
    (lambda b: b.update(niche_regex=[]), "niche_regex rỗng"),
    (lambda b: b.update(deny_groups=["Thiên Tai"]), "không hợp lệ"),
    (lambda b: b["weights"].update(V=0.5), "tổng phải bằng 1"),
    (lambda b: b["weights"].pop("C"), "đúng các khoá"),
    (lambda b: b["weights"].update(V=1.3, A=-0.2), r"\[0, 1\]"),
    (lambda b: b["weights"].update(T=True), r"\[0, 1\]"),
    (lambda b: b["floors"].update(san_la=1), "floors"),
    (lambda b: b["floors"].update(ext_min_views=-1), "không âm"),
    (lambda b: b["floors"].pop("ext_min_views"), "ext_min_views"),
    (lambda b: b["competitors"].update(fixed=[{"channel_id": "UC-ngan", "name": "x"}]), "channel_id sai dạng"),
    (lambda b: b["competitors"].update(fixed=[{"name": "thiếu id"}]), "cần channel_id hoặc handle"),
    (lambda b: b["competitors"].update(fixed=[{"handle": "@ok_handle", "name": "x", "token": "y"}]), "chỉ gồm"),
    (lambda b: b["competitors"].update(fixed=b["competitors"]["fixed"] * 2), "trùng channel_id"),
    # vòng sửa (review mục 6): name rỗng/trắng; có channel_id đúng vẫn phải kiểm handle; trùng trên MỌI định danh
    (lambda b: b["competitors"].update(fixed=[{"handle": "@ok_handle", "name": ""}]), "name là chuỗi không rỗng"),
    (lambda b: b["competitors"].update(fixed=[{"handle": "@ok_handle", "name": "   "}]), "name là chuỗi không rỗng"),
    (lambda b: b["competitors"].update(fixed=[{"handle": "@ok_handle", "name": 5}]), "name là chuỗi không rỗng"),
    (lambda b: b["competitors"].update(fixed=[{"channel_id": "UCVBK2unmq0eiHTDVFatqbdA", "handle": "rac", "name": "A"}]), "handle sai dạng"),
    (lambda b: b["competitors"].update(fixed=[{"channel_id": "UCVBK2unmq0eiHTDVFatqbdA", "handle": None, "name": "A"}]), "handle sai dạng"),
    (lambda b: b["competitors"].update(fixed=[{"channel_id": None, "handle": "@ok_handle", "name": "A"}]), "channel_id sai dạng"),
    (lambda b: b["competitors"].update(fixed=[{"channel_id": "UCVBK2unmq0eiHTDVFatqbdA", "handle": "@cung_ten", "name": "A"},
                                              {"channel_id": "UCzhBCBT_DFuxmL3GtB4A31g", "handle": "@Cung_Ten", "name": "B"}]), "trùng handle"),
    (lambda b: b["competitors"].update(fixed=[], auto_discover=False), "auto_discover"),
    (lambda b: b["competitors"].update(auto_discover="yes"), "bool"),
    (lambda b: b["competitors"].pop("discover_queries"), "competitors"),
])
def test_bad_blocks_fail_closed(mutate, message):
    data = block("fs")
    mutate(data)
    with pytest.raises(config.ConfigError, match=message):
        config.parse_block("fs", data)
    with pytest.raises(config.ConfigError):
        config.parse_block("fs", None)


def test_intel_block_survives_library_sync(tmp_path, monkeypatch):
    """`lib.py sync` sinh lại hồ sơ FS/BUD từ brief: khối intel (khoá người điền) phải còn nguyên."""
    from library.tools import lib
    channels = tmp_path / "channels"
    channels.mkdir()
    for kenh in ("fs", "bud"):
        (channels / f"{kenh}.yaml").write_text((ROOT / "library" / "channels" / f"{kenh}.yaml").read_text(encoding="utf-8"), encoding="utf-8")
    usage = tmp_path / "usage"
    briefs = usage / "output" / "cl_staging" / "briefs"
    briefs.mkdir(parents=True)
    for kenh in ("fs", "bud"):
        (briefs / f"{kenh}.md").write_text("# brief\n", encoding="utf-8")
    monkeypatch.setattr(lib, "CHANNELS", channels)
    lib.sync_channels(usage)
    for kenh in ("fs", "bud"):
        synced = json.loads((channels / f"{kenh}.yaml").read_text(encoding="utf-8"))
        assert synced["intel"] == block(kenh)


def test_paths_come_from_intel_home_and_stay_outside_repo(tmp_path):
    env = {"INTEL_HOME": str(tmp_path / "kho")}
    assert config.db_path(env) == tmp_path / "kho" / "db" / "intel.sqlite" and config.raw_dir(env) == tmp_path / "kho" / "raw"
    assert config.home({}) == Path("~/intel").expanduser()
    assert ROOT not in config.home({}).parents and config.home({}) != ROOT
    assert config.data_file("chua_co_file_nay") is None
    with pytest.raises(config.ConfigError):
        config.data_file("../bi_mat")


def test_profiles_hold_no_secrets_or_private_numbers():
    for kenh in SIX:
        text = json.dumps(channel_profile.load(kenh)["intel"], ensure_ascii=False).casefold()
        for word in ("token", "secret", "api_key", "password", "client_id", "refresh", ".youtube_channels", "138.2."):
            assert word not in text, (kenh, word)
