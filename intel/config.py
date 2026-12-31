"""Cấu hình intel: kênh là dữ liệu. Đọc khối `"intel"` trong `library/channels/<kênh>.yaml` (JSON) qua đúng bộ nạp
`library/tools/channel_profile.py`, và `intel/data/*.json` (T2 thêm). Sai kiểu hay khoá lạ thì dừng rõ ràng.

Khối `intel` của một kênh:
    seeds          [str]   cụm hạt giống cho gợi ý tìm kiếm
    niche_regex    [str]   regex ngách (khớp tiêu đề = 1, chỉ mô tả = 0,5; plan 3.2)
    deny_groups    [str]   tên nhóm chặn cứng; định nghĩa từ khoá nằm ở dữ liệu deny (xem `deny_terms`)
    competitors    {"fixed": [{"channel_id" | "handle", "name", "nguon"?}], "auto_discover": bool, "discover_queries": [str]}
                   (`nguon` = file trong repo ghi nhận đối thủ đó; hồ sơ là JSON nên không có chú thích #)
    feeds          [str]   id nguồn trong creator_v2/factory/trend/sources.json (chỉ nguồn tos_status = ok)
    weights        {V,A,S,W,T,N,C}  tổng = 1 (giả thuyết khởi điểm, hiệu chỉnh ở T6)
    floors         {"ext_min_views", "hit_views", "stop_floor"}  sàn tuyệt đối
    discovery      (TUỲ CHỌN, #856 v3) {"expand": [str], "trends": [str], "scan": [str]}, mỗi khoá tuỳ chọn:
                   expand = cụm được bung thêm chữ cái cho gợi ý tìm kiếm ("tuổi 2027 a", "tuổi 2027 b"…);
                   trends = từ hạt giống hỏi "truy vấn liên quan — đang tăng" của Google Trends (<= 5/kênh);
                   scan   = truy vấn dò kênh/ngách mới mỗi tuần qua search.list (<= 4/kênh).
    brief          (TUỲ CHỌN, kênh có bản tin sáng) {"skip": [regex], "skip_phrases": [regex], "lanes": [{"ten", "regex", "cach_dung"}], "own_groups": [{"ten", "regex"}]}:
                   skip  = tiêu đề video hoặc cụm gõ khớp thì không phải đề của kênh (tên bài giảng…);
                   skip_phrases = chỉ áp cho cụm gõ ("remix", "lớp 12", "phim"…), vì trong tiêu đề video các chữ ấy có thể là đề thật;
                   own_groups = nhóm chủ đề của VIDEO KÊNH MÌNH (khớp nhóm đầu tiên) để tính trung vị view;
                   lanes = nhóm đề in gộp kèm luật dùng nhóm đó; đề khớp nhóm nào trước thì vào nhóm ấy.
"""
from __future__ import annotations

import json
import os
import re
import sys
from dataclasses import dataclass
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
DATA_DIR = Path(__file__).resolve().parent / "data"
SIGNALS = ("V", "A", "S", "W", "T", "N", "C")
FLOOR_KEYS = frozenset({"ext_min_views", "hit_views", "stop_floor"})
_BLOCK_KEYS = frozenset({"seeds", "niche_regex", "deny_groups", "competitors", "feeds", "weights", "floors"})
_OPTIONAL_KEYS = frozenset({"discovery", "brief"})
_COMPETITOR_KEYS = frozenset({"fixed", "auto_discover", "discover_queries"})
_DISCOVERY_KEYS = frozenset({"expand", "trends", "scan"})
DISCOVERY_LIMITS = {"expand": 8, "trends": 5, "scan": 4}       # trần mỗi kênh: giữ cả 6 kênh trong free tier (intel/budget.py)
_CHANNEL_ID = re.compile(r"^UC[A-Za-z0-9_-]{22}$")
_HANDLE = re.compile(r"^@[A-Za-z0-9._-]{3,30}$")
_NAME = re.compile(r"^[a-z0-9_]+$")


class ConfigError(ValueError):
    pass


def _channel_profile():
    if str(REPO) not in sys.path:
        sys.path.insert(0, str(REPO))
    from library.tools import channel_profile
    return channel_profile


@dataclass(frozen=True)
class Competitors:
    fixed: tuple[dict, ...]
    auto_discover: bool
    discover_queries: tuple[str, ...]


@dataclass(frozen=True)
class Discovery:
    expand: tuple[str, ...] = ()
    trends: tuple[str, ...] = ()
    scan: tuple[str, ...] = ()


@dataclass(frozen=True)
class BriefLane:
    ten: str
    mau: re.Pattern
    cach_dung: str


@dataclass(frozen=True)
class OwnGroup:
    ten: str
    mau: re.Pattern


@dataclass(frozen=True)
class BriefRules:
    skip: tuple[re.Pattern, ...] = ()
    skip_phrases: tuple[re.Pattern, ...] = ()
    lanes: tuple[BriefLane, ...] = ()
    own_groups: tuple[OwnGroup, ...] = ()


@dataclass(frozen=True)
class IntelConfig:
    kenh: str
    seeds: tuple[str, ...]
    niche: tuple[re.Pattern, ...]
    deny_groups: tuple[str, ...]
    competitors: Competitors
    feeds: tuple[str, ...]
    weights: dict
    floors: dict
    discovery: Discovery = Discovery()
    brief: BriefRules = BriefRules()

    def niche_match(self, text: str) -> bool:
        return any(pattern.search(text or "") for pattern in self.niche)


def _strings(kenh: str, key: str, value: object, *, pattern: re.Pattern | None = None) -> tuple[str, ...]:
    if not isinstance(value, list) or not all(isinstance(item, str) and item.strip() for item in value):
        raise ConfigError(f"{kenh}: intel.{key} phải là danh sách chuỗi không rỗng")
    if len(set(value)) != len(value):
        raise ConfigError(f"{kenh}: intel.{key} có mục trùng")
    if pattern and not all(pattern.match(item) for item in value):
        raise ConfigError(f"{kenh}: intel.{key} có tên không hợp lệ")
    return tuple(value)


def _discovery(kenh: str, value: object) -> Discovery:
    """Khối tuỳ chọn `discovery`: cụm chữ thường, gọn khoảng trắng, không trùng, không vượt trần mỗi kênh."""
    if value is None:
        return Discovery()
    if not isinstance(value, dict) or not set(value) <= _DISCOVERY_KEYS:
        raise ConfigError(f"{kenh}: intel.discovery là object chỉ gồm {sorted(_DISCOVERY_KEYS)}")
    out = {}
    for key in sorted(_DISCOVERY_KEYS):
        items = _strings(kenh, f"discovery.{key}", value.get(key, []))
        if any(item != " ".join(item.lower().split()) for item in items):
            raise ConfigError(f"{kenh}: intel.discovery.{key} phải viết thường, một dấu cách giữa các chữ")
        if len(items) > DISCOVERY_LIMITS[key]:
            raise ConfigError(f"{kenh}: intel.discovery.{key} tối đa {DISCOVERY_LIMITS[key]} mục (giữ trong free tier)")
        out[key] = items
    return Discovery(**out)


def _regex(kenh: str, key: str, text: str) -> re.Pattern:
    try:
        return re.compile(text)
    except re.error as exc:
        raise ConfigError(f"{kenh}: intel.{key} không biên dịch được: {exc}") from exc


def _brief(kenh: str, value: object) -> BriefRules:
    if value is None:
        return BriefRules()
    if not isinstance(value, dict) or not set(value) <= {"skip", "skip_phrases", "lanes", "own_groups"} or not isinstance(value.get("lanes", []), list):
        raise ConfigError(f"{kenh}: intel.brief là object chỉ gồm skip, skip_phrases, lanes, own_groups (đều là list)")
    lanes = []
    for lane in value.get("lanes", []):
        if not isinstance(lane, dict) or set(lane) != {"ten", "regex", "cach_dung"} \
                or not all(isinstance(text, str) and text.strip() for text in lane.values()):
            raise ConfigError(f"{kenh}: mỗi intel.brief.lanes cần đúng ten, regex, cach_dung là chuỗi không rỗng")
        lanes.append(BriefLane(lane["ten"], _regex(kenh, "brief.lanes", lane["regex"]), lane["cach_dung"]))
    skips = [tuple(_regex(kenh, f"brief.{key}", text) for text in _strings(kenh, f"brief.{key}", value.get(key, [])))
             for key in ("skip", "skip_phrases")]
    groups = value.get("own_groups", [])
    if not isinstance(groups, list) or not all(isinstance(g, dict) and set(g) == {"ten", "regex"}
                                               and all(isinstance(t, str) and t.strip() for t in g.values()) for g in groups):
        raise ConfigError(f"{kenh}: mỗi intel.brief.own_groups cần đúng ten, regex là chuỗi không rỗng")
    return BriefRules(*skips, tuple(lanes), tuple(OwnGroup(g["ten"], _regex(kenh, "brief.own_groups", g["regex"])) for g in groups))


def parse_block(kenh: str, block: object) -> IntelConfig:
    """Kiểm và đóng băng một khối `intel`. Thiếu khoá hoặc khoá lạ đều là lỗi (bắt lỗi gõ nhầm sớm)."""
    if not isinstance(block, dict):
        raise ConfigError(f"{kenh}: khối intel phải là object")
    if not _BLOCK_KEYS <= set(block) <= _BLOCK_KEYS | _OPTIONAL_KEYS:
        raise ConfigError(f"{kenh}: khối intel sai khoá: thiếu {sorted(_BLOCK_KEYS - set(block))}, "
                          f"lạ {sorted(set(block) - _BLOCK_KEYS - _OPTIONAL_KEYS)}")
    seeds = _strings(kenh, "seeds", block["seeds"])
    if not seeds:
        raise ConfigError(f"{kenh}: intel.seeds rỗng")
    patterns = []
    for text in _strings(kenh, "niche_regex", block["niche_regex"]):
        try:
            patterns.append(re.compile(text))
        except re.error as exc:
            raise ConfigError(f"{kenh}: intel.niche_regex không biên dịch được: {exc}") from exc
    if not patterns:
        raise ConfigError(f"{kenh}: intel.niche_regex rỗng")

    comp = block["competitors"]
    if not isinstance(comp, dict) or set(comp) != _COMPETITOR_KEYS:
        raise ConfigError(f"{kenh}: intel.competitors cần đúng các khoá {sorted(_COMPETITOR_KEYS)}")
    if not isinstance(comp["auto_discover"], bool) or not isinstance(comp["fixed"], list):
        raise ConfigError(f"{kenh}: intel.competitors.auto_discover phải là bool, fixed phải là list")
    fixed, seen = [], set()
    for item in comp["fixed"]:
        if not isinstance(item, dict) or set(item) - {"channel_id", "handle", "name", "nguon"}:
            raise ConfigError(f"{kenh}: mỗi đối thủ là object chỉ gồm name, channel_id, handle, nguon")
        if "nguon" in item and (not isinstance(item["nguon"], str) or not item["nguon"].strip()):
            raise ConfigError(f"{kenh}: đối thủ {item.get('name')!r} có nguon phải là chuỗi không rỗng (file trong repo)")
        if not isinstance(item.get("name"), str) or not item["name"].strip():
            raise ConfigError(f"{kenh}: đối thủ phải có name là chuỗi không rỗng")
        idents = [(key, item[key]) for key in ("channel_id", "handle") if key in item]
        if not idents:
            raise ConfigError(f"{kenh}: đối thủ {item['name']!r} cần channel_id hoặc handle")
        for key, value in idents:               # định danh nào có mặt cũng phải đúng dạng và không trùng
            pattern = _CHANNEL_ID if key == "channel_id" else _HANDLE
            if not isinstance(value, str) or not pattern.match(value):
                raise ConfigError(f"{kenh}: đối thủ {item['name']!r} có {key} sai dạng (channel_id UC… 24 ký tự, handle @…)")
            if value.casefold() in seen:
                raise ConfigError(f"{kenh}: đối thủ {item['name']!r} trùng {key} với mục khác")
        seen.update(value.casefold() for _, value in idents)
        fixed.append(dict(item))
    queries = _strings(kenh, "competitors.discover_queries", comp["discover_queries"])
    if not fixed and not (comp["auto_discover"] and queries):
        raise ConfigError(f"{kenh}: chưa có đối thủ cố định thì phải bật auto_discover và có discover_queries")

    weights = block["weights"]
    if not isinstance(weights, dict) or tuple(sorted(weights)) != tuple(sorted(SIGNALS)):
        raise ConfigError(f"{kenh}: intel.weights cần đúng các khoá {SIGNALS}")
    if not all(isinstance(v, (int, float)) and not isinstance(v, bool) and 0 <= v <= 1 for v in weights.values()):
        raise ConfigError(f"{kenh}: intel.weights mỗi giá trị trong [0, 1]")
    if abs(sum(weights.values()) - 1.0) > 1e-9:
        raise ConfigError(f"{kenh}: intel.weights tổng phải bằng 1, đang {sum(weights.values())}")

    floors = block["floors"]
    if not isinstance(floors, dict) or set(floors) - FLOOR_KEYS or "ext_min_views" not in floors:
        raise ConfigError(f"{kenh}: intel.floors chỉ nhận {sorted(FLOOR_KEYS)} và bắt buộc có ext_min_views")
    if not all(isinstance(v, int) and not isinstance(v, bool) and v >= 0 for v in floors.values()):
        raise ConfigError(f"{kenh}: intel.floors phải là số nguyên không âm")

    return IntelConfig(
        kenh=kenh, seeds=seeds, niche=tuple(patterns), discovery=_discovery(kenh, block.get("discovery")),
        brief=_brief(kenh, block.get("brief")),
        deny_groups=_strings(kenh, "deny_groups", block["deny_groups"], pattern=_NAME),
        competitors=Competitors(tuple(fixed), comp["auto_discover"], queries),
        feeds=_strings(kenh, "feeds", block["feeds"], pattern=_NAME),
        weights={key: float(weights[key]) for key in SIGNALS}, floors=dict(floors),
    )


def channel_ids() -> list[str]:
    """Các kênh có khối `intel` (hồ sơ không có khối này, vd `lich_su`, đứng ngoài)."""
    profiles = _channel_profile()
    return [kenh for kenh in profiles.ids() if "intel" in profiles.load(kenh)]


def load(kenh: str) -> IntelConfig:
    profile = _channel_profile().load(kenh)
    if "intel" not in profile:
        raise ConfigError(f"{kenh}: hồ sơ chưa có khối intel")
    return parse_block(profile["kenh"], profile["intel"])


def load_all() -> dict[str, IntelConfig]:
    return {kenh: load(kenh) for kenh in channel_ids()}


def deny_terms(config: IntelConfig, groups: dict) -> dict[str, list[str]]:
    """Nhóm chặn của kênh -> từ khoá. Nhóm khai trong hồ sơ mà dữ liệu deny chưa định nghĩa là LỖI (một nhóm chặn rỗng
    sẽ âm thầm không chặn gì). `groups` có dạng `{"ten_nhom": {"keywords": [...]}}` như creator_v2/factory/trend/deny.json."""
    out: dict[str, list[str]] = {}
    for name in config.deny_groups:
        words = (groups.get(name) or {}).get("keywords") if isinstance(groups.get(name), dict) else None
        if not isinstance(words, list) or not words or not all(isinstance(w, str) and w.strip() for w in words):
            raise ConfigError(f"{config.kenh}: nhóm chặn {name!r} chưa có từ khoá trong dữ liệu deny")
        out[name] = list(words)
    return out


def data_file(name: str) -> dict | list | None:
    """`intel/data/<name>.json`; chưa có file (T2 mới thêm) thì None."""
    if not _NAME.match(name):
        raise ConfigError(f"tên dữ liệu không hợp lệ: {name!r}")
    path = DATA_DIR / f"{name}.json"
    if not path.is_file():
        return None
    return json.loads(path.read_text(encoding="utf-8-sig"))


def home(env: dict | None = None) -> Path:
    """Thư mục dữ liệu của intel: $INTEL_HOME, mặc định ~/intel (nằm ngoài repo)."""
    env = os.environ if env is None else env
    return Path(env.get("INTEL_HOME") or "~/intel").expanduser()


def db_path(env: dict | None = None) -> Path:
    return home(env) / "db" / "intel.sqlite"


def raw_dir(env: dict | None = None) -> Path:
    return home(env) / "raw"
