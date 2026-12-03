"""shotlist.rebalance(look=...) chọn khối ký ức theo lời (look PR 2, thiết kế 04/12 §4.5 bước A, test 21–22). Hàm thuần."""
import copy

from tools.long import rebalance_config as RC
from tools.long import shotlist as S

LOOK = {"v": 1, "profile": "fs", "tone": "fs.2", "vibe": "fs.1", "vibe_mode": "shadow", "memory": []}


def mk(n=60, roles=None, texts=None, hold=6.0):
    """n beat một câu, 6 s; vai mặc định xoay ESTAB/INSERT/SYMBOL (nguồn AI); `roles`/`texts` ghi đè theo số beat."""
    cyc = ["ESTAB", "INSERT", "SYMBOL"]
    beats, script = [], []
    for i in range(1, n + 1):
        role = (roles or {}).get(i, cyc[i % 3])
        src = "chapter" if role == "CHAPTER" else S.ROLE_SOURCE[role]
        beats.append({"b": i, "lines": [i], "role": role, "source": src, "hold_s": hold, "cast": [], "fact_terms": [],
                      "transition_in": "cut", "role_reason": ""})
        script.append((texts or {}).get(i, f"Câu số {i} kể chuyện hôm nay."))
    sl = {"id": "L_fs_mem", "version": 1, "script_sha1": "0" * 40, "factpack_sha1": "0" * 40,
          "bible": {"world": "", "world_en": "", "cast": {}, "props": [], "palette": {}, "negative": [], "motifs": [], "llm_todo": []},
          "beats": beats, "warnings": [], "look": copy.deepcopy(LOOK)}
    sl["quota"] = S.quota(beats)
    return sl, script


def run(sl, script, look=LOOK, **kw):
    return S.rebalance(sl, have=set(), capacity={"images": 0, "clips": 0}, profile="fs", script=script, look=look, **kw)


def groups(out):
    return [(g["id"], g["beats"]) for g in out["look"]["memory"]]


def test_look_none_y_nhu_cu():
    """Test 21: look=None -> đầu ra y hệt khi không truyền look; không beat nào có `memory`."""
    sl, script = mk(texts={20: "Ngày xưa ông bà ta dựng nhà."})
    a = S.rebalance(sl, have=set(), capacity={"images": 0, "clips": 0}, profile="fs", script=script)
    b = run(sl, script, look=None)
    assert a == b and not any("memory" in x for x in b["beats"]) and b["look"]["memory"] == []


def test_mot_nhom_ba_beat():
    """Test 22a: hạt giống PLACE + 2 beat BREATH/ESTAB sau -> một nhóm 3 beat public, ghi look.memory."""
    sl, script = mk(roles={20: "PLACE", 21: "BREATH", 22: "ESTAB"}, texts={20: "Ngày xưa ông bà ta dựng nhà."})
    out = run(sl, script)
    assert groups(out) == [(1, [20, 21, 22])]
    bs = {b["b"]: b for b in out["beats"]}
    assert all(bs[k]["source"] == "public" and bs[k]["memory"] == 1 and bs[k]["community"] for k in (20, 21, 22))
    assert {bs[k]["via"] for k in (20, 21, 22)} <= {"pdvideo", "image"}
    assert not S.validate(out)
    assert run(sl, script) == out   # thuần, tất định


def test_data_chen_thi_nhom_hai():
    sl, script = mk(roles={20: "PLACE", 22: "DATA"}, texts={20: "Thuở ấy làng còn nghèo."})
    assert groups(run(sl, script)) == [(1, [20, 21])]


def test_hat_giong_trong_mo_bai_khong_nhom():
    sl, script = mk(roles={3: "PLACE"}, texts={3: "Ngày xưa ông bà ta dựng nhà."})
    assert groups(run(sl, script)) == []


def test_tap_12_phut_ba_hat_giong_chi_mot_nhom():
    sl, script = mk(n=120, texts={20: "Ngày xưa có một ngôi làng.", 50: "Hồi ấy ai cũng nghèo.", 90: "Những năm 1940 làng đói lắm."})
    out = run(sl, script)
    assert len(groups(out)) == 1 and groups(out)[0][1][0] == 20


def test_hai_nhom_cach_nhau_du_xa(monkeypatch):
    monkeypatch.setattr(RC, "MEMORY_SECONDS_PER_BLOCK", 300)
    sl, script = mk(n=120, texts={20: "Ngày xưa có một ngôi làng.", 30: "Hồi ấy ai cũng nghèo.", 90: "Những năm 1940 làng đói lắm."})
    got = groups(run(sl, script))
    assert [g[1][0] for g in got] == [20, 90]   # beat 30 cách nhóm đầu < 180 s


def test_tran_public_day_thi_khong_nhom(monkeypatch):
    caps = {k: dict(v) for k, v in S.REBALANCE_CAPS.items()}
    caps["fs"]["public"] = 0.0
    monkeypatch.setattr(S, "REBALANCE_CAPS", caps)
    sl, script = mk(texts={20: "Ngày xưa ông bà ta dựng nhà."})
    out = run(sl, script)
    assert groups(out) == [] and not any(b.get("memory") for b in out["beats"])


# Câu thật trong plan_L_*.json (review 04/12): bản bỏ dấu cũ khớp nhầm tất cả các câu này.
FALSE_CUES = [
    "Nữ sinh năm 1994 thì có điểm sáng hơn khi gặp sao Thái Dương.",
    "Năm 1994 có Tết âm lịch đến muộn hơn Tết dương lịch khá lâu.",
    "Theo quy ước lịch Tết Việt Nam, ngày Tết của năm Giáp Dần rơi vào ngày 23 tháng 1 năm 1974.",
    "Không có nhãn truyền thống nào cản bước được một kế hoạch đã được bàn bạc thẳng thắn và chia việc vừa tay.",
    "Để trả lời câu hỏi ấy, ta không cần tìm đến một triết lý xa xôi nào cả.",
    "Rồi Ngài nói về điều làm nên sự sám hối ấy.",
    "Ai chào đời trước ngày hai mươi lăm tháng một dương lịch đều mang tuổi Tân Dậu.",
    "Người thợ xây nào cũng căng dây dọi trước khi đặt viên gạch đầu tiên.",
    "Người sinh những năm 1960 cần xem kỹ bảng này.",
]
TRUE_CUES = [
    "Thuở xưa, vua nước Kiều Tát La trị vì ở thành Sa Kê Ta.",
    "Tương truyền rằng Đề Bà Đạt Đa đã tìm cách tiếp cận thái tử.",
    "Những năm 1930, chợ quê còn họp dưới gốc đa.",
    "Hồi ấy cả làng chỉ có một cái giếng.",
    "Bạn lưu ý rằng cổ nhân không dùng lẻ để phán thịnh suy.",
]


def test_cue_khong_khop_nham_cau_that():
    assert [t for t in FALSE_CUES if S.memory_cue(t)] == []
    assert all(S.memory_cue(t) for t in TRUE_CUES)


def test_bud_ancient_khong_khoi_ky_uc():
    sl, script = mk(roles={20: "PLACE", 21: "BREATH", 22: "ESTAB"}, texts={20: "Ngày xưa ông bà ta dựng nhà."})
    out = S.rebalance(sl, have=set(), capacity={"images": 0, "clips": 0}, profile="bud_ancient", script=script, look=LOOK)
    assert out["look"]["memory"] == [] and not any(b.get("memory") for b in out["beats"])


def test_community_miss_va_cau_dong_bang_khong_vao_khoi():
    """agy #1: beat đã community_miss không bị kéo lại; câu có Pexels/clip/lock (frozen_lines) không vào khối."""
    sl, script = mk(roles={20: "PLACE", 21: "BREATH", 22: "ESTAB"}, texts={20: "Ngày xưa ông bà ta dựng nhà."})
    sl["beats"][19]["community_miss"] = True
    assert groups(run(sl, script)) == []
    sl, script = mk(roles={20: "PLACE", 21: "BREATH", 22: "ESTAB"}, texts={20: "Ngày xưa ông bà ta dựng nhà."})
    assert groups(run(sl, script, frozen_lines={21})) == []
    assert groups(run(sl, script, frozen_lines={22})) == [(1, [20, 21])]


def test_du_anh_ai_van_xet_khoi_khi_co_look():
    """Không trả sớm khi có look: đủ ảnh AI vẫn chạy lượt ký ức (beat Pexels theo kế hoạch được đổi sang tư liệu)."""
    sl, script = mk(roles={20: "PLACE", 21: "BREATH", 22: "PLACE"}, texts={20: "Ngày xưa ông bà ta dựng nhà."})
    have = {S.beat_image(b) for b in sl["beats"] if b["source"] == "ai"}
    out = S.rebalance(sl, have=have, capacity={"images": 99, "clips": 9}, profile="fs", script=script, look=LOOK)
    assert groups(out) == [(1, [20, 21, 22])]
    assert S.rebalance(sl, have=have, capacity={"images": 99, "clips": 9}, profile="fs", script=script) == sl
