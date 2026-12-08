"""Thư viện SFX chung (motion/sfxlib): catalog, tra cứu, opt-in sfx_long, ghi công. Không cần file âm thanh thật."""
import json
import sys
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "motion"))
sys.path.insert(0, str(ROOT / "motion" / "long"))
from sfxlib import layer, lookup, ytal_verify  # noqa: E402

SR = 48000


def _item(iid, kind, tags_en, tags_vi, dur, group=1, attr=False):
    return {"id": iid, "title": iid, "group": group, "group_name": lookup.GROUPS[group], "kind": kind, "bed": kind == "bed",
            "tags_en": tags_en, "tags_vi": tags_vi, "duration": dur, "loudness_lufs": -30.0, "peak_db": -6.0,
            "file": f"ytal/{iid}.wav", "sha256": "", "source": "YouTube Audio Library", "attribution_required": attr}


@pytest.fixture()
def lib(tmp_path):
    items = [_item("rain-a", "bed", ["rain"], ["mưa"], 12.0), _item("door-a", "hit", ["door"], ["cửa"], 2.0, 2),
             _item("door-b", "hit", ["door"], ["cửa"], 3.0, 2), _item("gun-a", "hit", ["gunfire"], ["súng"], 3.0, 3, attr=True)]
    root = tmp_path / "sfx_lib"
    (root / "ytal").mkdir(parents=True)
    for it in items:
        n = int(it["duration"] * SR)
        sf.write(str(root / it["file"]), (np.random.default_rng(1).standard_normal((n, 2)) * 0.1).astype("float32"), SR, subtype="PCM_16")
        it["sha256"] = ytal_verify.sha256(root / it["file"])
    cat = {"version": 1, "items": items}
    return root, cat


def test_real_catalog_schema():
    cat = lookup.load_catalog()
    ids = [e["id"] for e in cat["items"]]
    assert len(ids) == len(set(ids)) and len(ids) >= 60
    for e in cat["items"]:
        assert e["kind"] in ("bed", "hit") and e["bed"] == (e["kind"] == "bed")
        assert e["group"] in lookup.GROUPS and e["tags_en"] and e["tags_vi"] and e["duration"] > 0
        assert len(e["sha256"]) == 64 and e["file"] == f"ytal/{e['id']}.wav"
        assert e["remote_path"] == f"sfx/ytal/{e['id']}.wav"
        assert e["source"] == "YouTube Audio Library" and e["attribution_required"] is False
        if e["bed"]:
            assert e["loop_note"]
    assert not list((ROOT / "motion" / "sfxlib").glob("*.wav"))      # không có âm thanh trong repo


def test_find_by_tag_accent_insensitive_and_filters(lib):
    root, cat = lib
    assert [e["id"] for e in lookup.find(tags=["MUA"], catalog=cat, root=root)] == ["rain-a"]
    assert [e["id"] for e in lookup.find(tags=["cửa"], kind="hit", catalog=cat, root=root)] == ["door-a", "door-b"]
    assert [e["id"] for e in lookup.find(tags=["door"], min_len=2.5, catalog=cat, root=root)] == ["door-b"]
    assert [e["id"] for e in lookup.find(tags=["door"], exclude_recent=["door-a"], catalog=cat, root=root)] == ["door-b"]
    assert [e["id"] for e in lookup.find(group="war_history", catalog=cat, root=root)] == ["gun-a"]
    assert lookup.pick(tags=["door"], seed=1, catalog=cat, root=root)["id"] == "door-b"


def test_missing_file_is_skipped(lib):
    root, cat = lib
    (root / "ytal" / "door-a.wav").unlink()
    assert [e["id"] for e in lookup.find(tags=["door"], catalog=cat, root=root)] == ["door-b"]
    assert len(lookup.find(tags=["door"], available_only=False, catalog=cat, root=root)) == 2
    assert lookup.load_audio(cat["items"][1], root) is None
    r = ytal_verify.verify(root, cat)
    assert r["missing"] == ["door-a"] and not r["bad"]


def test_loop_fill_length_and_shape():
    a = np.ones((SR * 2, 2), dtype="float32")
    out = lookup.loop_fill(a, 7.0)
    assert out.shape == (7 * SR, 2) and abs(out).max() < 1.5


LINES = [{"text": "Đêm đó trời mưa, cửa bật mở", "start": 0, "end": 5,
          "words": [{"w": w, "t": 0.5 * i, "d": 0.4} for i, w in enumerate("Đêm đó trời mưa, cửa bật mở".split())]}]


def test_plan_keywords(lib):
    root, cat = lib
    ev = layer.plan(LINES, "ytal", catalog=cat, root=root)
    got = {(e["rule"], e["id"]) for e in ev}
    assert ("rain", "rain-a") in got and any(e["rule"] == "door" for e in ev)
    assert "night" not in {e["rule"] for e in ev}                 # không có file đêm -> bỏ qua êm
    assert layer.plan(LINES, "off", catalog=cat, root=root) == []
    assert layer.plan(LINES, "ytal", catalog=cat, root=root) == layer.plan(LINES, "ytal", catalog=cat, root=root)


def _case(**kw):
    return {"dur": 8.0, "seed": 3, "scenes": [], "lines": LINES, **kw}


def _wav(p):
    x, _ = sf.read(str(p), dtype="float32")
    return x


def test_sfx_long_default_off_and_optin(lib, tmp_path, monkeypatch):
    root, cat = lib
    import sfx_long
    monkeypatch.setenv("SFX_LIB_DIR", str(root))
    monkeypatch.setattr(lookup, "load_catalog", lambda path=None: cat)
    a, b, c = tmp_path / "a" / "sfx.wav", tmp_path / "b" / "sfx.wav", tmp_path / "c" / "sfx.wav"
    for p in (a, b, c):
        p.parent.mkdir()
    sfx_long.build(_case(), a)
    sfx_long.build(_case(sfx_source="ytal"), b)
    sfx_long.build(_case(sfx_source="off"), c)
    assert not (a.parent / "sfx_used.json").exists()
    assert np.array_equal(_wav(a), _wav(c))                       # khoá lạ = như mặc định
    assert np.abs(_wav(b)).max() > np.abs(_wav(a)).max() * 0 and not np.array_equal(_wav(a), _wav(b))
    assert set(json.loads((b.parent / "sfx_used.json").read_text())) >= {"rain-a"}


def test_sfx_long_fallback_when_library_missing(lib, tmp_path, monkeypatch):
    root, cat = lib
    import sfx_long
    monkeypatch.setenv("SFX_LIB_DIR", str(tmp_path / "nowhere"))
    monkeypatch.setattr(lookup, "load_catalog", lambda path=None: cat)
    a, b = tmp_path / "a" / "sfx.wav", tmp_path / "b" / "sfx.wav"
    for p in (a, b):
        p.parent.mkdir()
    sfx_long.build(_case(), a)
    sfx_long.build(_case(sfx_source="mix"), b)
    assert np.array_equal(_wav(a), _wav(b))                       # thiếu file -> y hệt tiếng thủ tục


def test_credit_lines_only_when_required(lib):
    _, cat = lib
    assert lookup.credit_lines(["rain-a", "door-a"], cat) == []
    assert len(lookup.credit_lines(["gun-a"], cat)) == 1


def test_describe_sfx_credit(lib, tmp_path, monkeypatch):
    _, cat = lib
    import describe
    monkeypatch.setattr(lookup, "load_catalog", lambda path=None: cat)
    (tmp_path / "ch01").mkdir()
    (tmp_path / "ch01" / "sfx_used.json").write_text(json.dumps(["rain-a"]), encoding="utf-8")
    assert describe.sfx_credit(tmp_path) == []
    (tmp_path / "ch01" / "sfx_used.json").write_text(json.dumps(["gun-a"]), encoding="utf-8")
    out = describe.sfx_credit(tmp_path)
    assert out and "gun-a" in out[-1]


# ---- remote (rclone giả) ----
def _fake_rclone(monkeypatch, store):
    """store: {url: bytes} mô phỏng remote. copyto local<->remote, hashsum đọc từ store."""
    import hashlib
    import subprocess as sp
    import types

    def run(cmd, **kw):
        if cmd[1] == "copyto":
            src, dst = cmd[2], cmd[3]
            if ":" in src and not Path(src).exists():
                if src not in store:
                    raise sp.CalledProcessError(1, cmd)
                Path(dst).write_bytes(store[src])
            else:
                store[dst] = Path(src).read_bytes()
            return types.SimpleNamespace(stdout="", returncode=0)
        if cmd[1] == "hashsum":
            if cmd[3] not in store:
                raise sp.CalledProcessError(1, cmd)
            return types.SimpleNamespace(stdout=hashlib.sha256(store[cmd[3]]).hexdigest() + "  x\n", returncode=0)
        raise AssertionError(cmd)
    monkeypatch.setattr(sp, "run", run)


def test_remote_push_pull_roundtrip(lib, tmp_path, monkeypatch):
    root, cat = lib
    for e in cat["items"]:
        e["remote_path"] = f"sfx/ytal/{e['id']}.wav"
    monkeypatch.setenv("ASSET_REMOTE", "fake:")
    monkeypatch.setenv("ASSET_REMOTE_ROOT", "root")
    store = {}
    _fake_rclone(monkeypatch, store)
    from sfxlib import remote
    r = remote.push(root, catalog=cat)
    assert len(r["pushed"]) == 4 and len(store) == 4
    assert all(k.startswith("fake:/root/sfx/ytal/") or k.startswith("fake:root/sfx/ytal/") for k in store)
    assert remote.push(root, catalog=cat) == {"pushed": [], "already": [e["id"] for e in cat["items"]]}     # idempotent
    dest = tmp_path / "other"
    r = remote.pull(dest, group=2, catalog=cat)
    assert sorted(r["pulled"]) == ["door-a", "door-b"] and not list(dest.rglob("*.part"))
    assert remote.pull(dest, group=2, catalog=cat)["pulled"] == []
    # file hỏng trên remote -> báo lỗi, không để file dở
    k = next(k for k in store if k.endswith("gun-a.wav"))
    store[k] = b"corrupt"
    with pytest.raises(ValueError):
        remote.pull(dest, group=3, catalog=cat)
    assert not (dest / "ytal" / "gun-a.wav").exists() and not list(dest.rglob("*.part"))


def test_remote_requires_env(lib, monkeypatch):
    root, cat = lib
    monkeypatch.delenv("ASSET_REMOTE", raising=False)
    for e in cat["items"]:
        e["remote_path"] = "x"
    from sfxlib import remote
    with pytest.raises(ValueError):
        remote.push(root, catalog=cat)
