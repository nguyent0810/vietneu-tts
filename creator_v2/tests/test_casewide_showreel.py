import json
from collections import Counter

from tools import casewide_showreel as sr


def _topic(root, name, channel, chapters):
    d = root / "data" / "long" / name
    d.mkdir(parents=True)
    (d / "spec.json").write_text(json.dumps({"channel": channel}), encoding="utf-8")
    for i, scenes in enumerate(chapters):
        (d / f"ch{i:02d}.json").write_text(json.dumps({"scenes": scenes}), encoding="utf-8")


def test_recent_usage_filters_channel_and_counts(tmp_path):
    _topic(tmp_path, "a", "CK", [[{"type": "myth"}, {"type": "photo"}], [{"type": "myth", "variant": "stamp"}]])
    _topic(tmp_path, "b", "CL", [[{"type": "slam"}]])
    topics, types, variants = sr.recent_usage("ck", root=tmp_path)
    assert topics == ["a"]
    assert types == Counter({"myth": 2, "photo": 1})
    assert variants == Counter({("myth", "stamp"): 1})


def test_recent_usage_limits_to_n_and_applies_variants(tmp_path):
    for i in range(3):
        _topic(tmp_path, f"t{i}", "MIM", [[{"type": "ledger"}]])
    topics, _, _ = sr.recent_usage("MIM", root=tmp_path, n=2)
    assert len(topics) == 2

    def fake(topic, spec, ci, scenes):
        scenes[0]["variant"] = "receipt"
    _, _, variants = sr.recent_usage("MIM", root=tmp_path, apply=fake)
    assert variants[("ledger", "receipt")] == 3


def test_underused_lists_unused_types_and_variants():
    sv = {"myth": (("split", "stamp"), "strike", "myth_variant")}
    miss_t, miss_v = sr.underused(Counter({"myth": 3}), Counter({("myth", "stamp"): 2}), ["myth", "pano", "photo"], sv)
    assert miss_t == ["pano"]            # photo/broll luôn bị bỏ qua, myth đã dùng
    assert miss_v == ["myth/split"]


def test_shift_adds_t0_only_to_time_keys():
    out = sr.shift({"at": 1.0, "x": 640, "items": [{"at": 2, "n": 5}], "flips": [1, 2]}, 10)
    assert out == {"at": 11.0, "x": 640, "items": [{"at": 12, "n": 5}], "flips": [11, 12]}
