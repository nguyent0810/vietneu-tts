"""Bộ hàm dựng cảnh dùng chung cho data/long/<topic>/gen_scenes.py của Long CL / MIM / CK (#876 đợt B).

Trước đây mỗi gen_scenes chép lại khung ~18 hàm (PH, BR, KN, LED, CT, DT, MYTH, TL...) từ Long trước, nên cả ba kênh chỉ
dùng những loại cảnh có trong khung chép. Module này gom các hàm ấy thành API ổn định và thêm hàm cho mọi loại cảnh
casewide.js đã có mà khung chép chưa có (pano, escape, glass, zoom, candles, race, waterfall, calendar, 6 style #258,
compare, doc, stat, list, transition_in).

Mỗi hàm trả MỘT dict cảnh đúng khoá engine đọc (scene_params.SCENE_KEYS), KHÔNG giữ trạng thái: mốc `at` do người viết
truyền vào (số giây, hoặc mốc [dòng, từ] như gen_scenes đang dùng). Gen_scenes cũ vẫn chạy y như cũ; Long mới viết:

    import sys; sys.path.insert(0, "motion/long")
    from scene_kit import photo, broll, ledger, counter, glass, pano, compare, check
    scenes = [photo("File:A.jpg", cam="push_in"), ledger("GIÁ", [("Vé", "50k"), ("Phí", "10k")], total=("Tổng", "60k")), ...]
    assert not check(scenes)          # soát khoá bằng scene_params (không cần render)

Ghi chú: candles / race / waterfall chỉ vẽ khi theme "chart" (chart.js); `table` chỉ có ở bảng tra Short/case nên không có ở đây.
"""
from __future__ import annotations

import sys
import warnings
from pathlib import Path
from typing import Any, Iterable, Sequence

sys.path.insert(0, str(Path(__file__).resolve().parent))
from scenekit import FILMV, PD, kin as _kin, write  # noqa: E402,F401  (dùng lại cho gen_scenes mới)

STYLES = ("woodcut", "papercut", "oneline", "film16", "blueprint", "pencil")


def _put(d: dict, **opt: Any) -> dict:
    """Ghi các khoá có giá trị (None = bỏ qua) vào d, trả lại d."""
    for k, v in opt.items():
        if v is not None:
            d[k] = v
    return d


def _kin(items):  # noqa: F811  (bản của kit: nhận cả dict đã dựng sẵn)
    out = []
    for it in items or []:
        if isinstance(it, dict):
            out.append(dict(it))
            continue
        text, at, *flags = it
        e = {"text": text, "at": at}
        e.update({f: True for f in flags})
        out.append(e)
    return out


def _pool(pool: str | None):
    return ("POOL", pool) if pool else None


def _rows(rows: Iterable[Sequence], kk="k", vk="v") -> list[dict]:
    """[(nhãn, giá trị)] hoặc [(nhãn, giá trị, at)] -> [{k, v, at?}]."""
    out = []
    for r in rows:
        e = {kk: r[0], vk: r[1]}
        if len(r) > 2 and r[2] is not None:
            e["at"] = r[2]
        out.append(e)
    return out


# ---------------------------------------------------------------- ảnh, clip
def photo(img, at=None, cam=None, move="in", focus=(0.5, 0.45), tone="color", frame=None, veil=None, kin=None,
          layout=None, fx=None, transition_in=None, illus=None, credit=False, **k) -> dict:
    """Cảnh ảnh tĩnh có máy chạy: dùng cho mọi cảnh có tư liệu ảnh (phần lớn Long). `cam` (push_in/pull_out/dolly/pan/tilt_up)
    thắng `move`; `kin` = chữ đè dạng [(chữ, mốc, cờ...)] (tự phủ tối 0,5); `frame=True` cho ảnh dọc cần khung."""
    d: dict = {"type": "photo", "img": img, "focus": list(focus), "tone": tone, "credit": credit}
    _put(d, at=at)
    if cam:
        d["cam"] = cam
    else:
        d["move"] = move
    _put(d, frame=frame, layout=layout, fx=fx, transition_in=transition_in, illus=illus)
    if kin:
        d["kin"] = _kin(kin)
        d["veil"] = 0.5 if veil is None else veil
    elif veil is not None:
        d["veil"] = veil
    d.update(k)
    return d


def broll(pool, at=None, kin=None, veil=0.35, illus=None, **k) -> dict:
    """Clip nền (b-roll) từ kho `pool`: nhịp thở giữa các cảnh ảnh; `kin` cho chữ khoá đè lên clip."""
    d: dict = {"type": "broll", "vid": _pool(pool), "veil": veil}
    _put(d, at=at, illus=illus)
    if kin:
        d["kin"] = _kin(kin)
    d.update(k)
    return d


def pano(img, stops, at=None, cam=None, fx=None, **k) -> dict:
    """Ảnh rộng lia ngang theo lời: `stops` = [(x 0..1, at), ...] ít nhất hai điểm dừng; cảnh dài 8-20 s, máy tối đa ~180 px/s."""
    if len(stops) < 2:
        raise ValueError("pano cần ít nhất 2 điểm dừng")
    d: dict = {"type": "pano", "img": img, "stops": [{"x": x, "at": a} for x, a in stops]}
    _put(d, at=at, cam=cam, fx=fx)
    d.update(k)
    return d


def escape(img, at=None, head=None, bg=None, push=None, push_at=None, anchor=None, focus=None, **k) -> dict:
    """Chủ thể bước ra khỏi khung ảnh (cần img/<khoá>_cut.png, motion/long/cutout.py): cảnh nhấn mạnh một người/vật."""
    d: dict = {"type": "escape", "img": img}
    _put(d, at=at, head=head, bg=bg, push=push, pushAt=push_at, anchor=anchor, focus=focus)
    d.update(k)
    return d


def zoom(img, at=None, dive=None, to=None, over=None, focus=None, tone=None, **k) -> dict:
    """Lao xuyên vào một điểm ảnh rồi mờ sang cảnh sau: chỉ dùng ở chỗ sang chương."""
    d: dict = {"type": "zoom", "img": img}
    _put(d, at=at, dive=dive, to=to, over=over, focus=focus, tone=tone)
    d.update(k)
    return d


def doc(img, moves, at=None, marks=None, tone=None, **k) -> dict:
    """Trang tư liệu (văn bản, báo, sách) phủ kín khung, máy lia tới dòng đang kể: `moves` = [(x, y, z, at)] theo tỉ lệ ảnh,
    `marks` = [(x, y, w, h, at)] vạch dạ quang. Thay cho photo với ảnh trang dọc."""
    d: dict = {"type": "doc", "img": img, "moves": [{"x": x, "y": y, "z": z, "at": a} for x, y, z, a in moves]}
    if marks:
        d["marks"] = [{"x": x, "y": y, "w": w, "h": h, "at": a} for x, y, w, h, a in marks]
    _put(d, at=at, tone=tone)
    d.update(k)
    return d


def split(title, a, b, at=None, **k) -> dict:
    """Hai ảnh đối chiếu: a, b = (ảnh, nhãn, at)."""
    d: dict = {"type": "split", "title": title,
               "a": _put({"img": a[0], "label": a[1], "tone": "color"}, at=a[2] if len(a) > 2 else None),
               "b": _put({"img": b[0], "label": b[1], "tone": "color"}, at=b[2] if len(b) > 2 else None)}
    _put(d, at=at)
    d.update(k)
    return d


def sequence(items, at_list, *, cams=None, focuses=None, illus="PHỎNG DỰNG", fx=None, transition_first="dip_black",
             transition_rest="match_dissolve", tone=None, identity=None, seq=None, max_per_identity=3) -> list[dict]:
    """Chuỗi phân cảnh (#923): N cảnh `photo` liền nhau, mỗi cảnh một khung và một máy chạy chậm; trả LIST cảnh (`scenes += sequence(...)`).

    `items`: mỗi phần tử là khoá ảnh `"ai02a"`, hoặc `("ai02a", (x, y))` = ảnh + focus của khung cận, hoặc dict
    `{"img", "focus", "cam", "zmax", "src", "kin"}`. Một ảnh gốc có thể xuất hiện nhiều lần với focus khác nhau (nhiều cận từ một gốc)
    hoặc đã lưu thành file cận riêng kèm `src` = khoá gốc. `at_list`: mốc `at` của từng cảnh (cùng độ dài `items`).
    `cams`/`focuses`: ghi đè theo vị trí (None = để vòng tự xen). Máy tự xen theo `push_in, dolly, pull_out, pan, tilt_up`, không lặp liền nhau.
    `illus`: nhãn chip ở MỌI cảnh (ảnh AI: "PHỎNG DỰNG", đồng thời bật letterbox 2.39:1 đều); đặt None cho ảnh tư liệu thật.
    `fx`: chung cả chuỗi. `transition_first` chỉ ở cảnh đầu (đổi không gian/thời gian), `transition_rest` (mặc định hoà tan khớp bố cục) ở các cảnh sau; None = bỏ.
    Mỗi cảnh ghi `seq` (tên chuỗi) và `identity` (khoá ảnh gốc; `identity=` ép một gốc cho cả chuỗi): cổng `visual_mix` đếm lặp theo gốc.
    Một gốc dùng quá `max_per_identity` lượt trong chuỗi thì cảnh báo (không chặn)."""
    items, at_list = list(items), list(at_list)
    if not items or len(items) != len(at_list):
        raise ValueError("sequence cần items và at_list cùng độ dài, khác rỗng")
    cycle = ["push_in", "dolly", "pull_out", "pan", "tilt_up"]
    name = seq or f"seq_{items[0] if isinstance(items[0], str) else (items[0].get('img') if isinstance(items[0], dict) else items[0][0])}"
    out: list[dict] = []
    last_cam, turn = None, 0
    for i, (it, at) in enumerate(zip(items, at_list)):
        spec = dict(it) if isinstance(it, dict) else {"img": it[0], "focus": it[1]} if isinstance(it, (tuple, list)) else {"img": it}
        img = spec.pop("img")
        src = spec.pop("src", None) or identity or img
        cam = spec.pop("cam", None) or (cams[i] if cams and i < len(cams) and cams[i] else None)
        if not cam:
            cam = cycle[turn % len(cycle)]
            if cam == last_cam:
                turn += 1
                cam = cycle[turn % len(cycle)]
            turn += 1
        last_cam = cam
        focus = spec.pop("focus", None) or (focuses[i] if focuses and i < len(focuses) and focuses[i] else (0.5, 0.45))
        extra: dict = {"seq": name, "identity": src}
        if tone is None:
            tone = "color"
        trans = transition_first if i == 0 else transition_rest
        s = photo(img, at=at, cam=cam, focus=focus, tone=tone, fx=fx, transition_in=trans, illus=illus, **extra, **spec)
        out.append(s)
    uses: dict = {}
    for s in out:
        uses[s["identity"]] = uses.get(s["identity"], 0) + 1
    for k, n in uses.items():
        if n > max_per_identity:
            warnings.warn(f"sequence {name!r}: ảnh gốc {k!r} dùng {n} lượt (> {max_per_identity}); thêm ảnh gốc khác hoặc bớt cận", stacklevel=2)
    return out


def transition_in(scene: dict, name: str = "dip_black") -> dict:
    """Gắn chuyển cảnh vào CHÍNH cảnh này (dip_black, flash_white, whip, light_leak, match_dissolve); trả lại cảnh để nối chuỗi.
    Dùng ở chỗ đổi không gian/thời gian, không rải khắp."""
    scene["transition_in"] = name
    return scene


# ---------------------------------------------------------------- chữ
def kinetic(items, at=None, **k) -> dict:
    """Chữ nhịp lớn trên nền (có `vid`/`bg` thì nền thật): items = [(chữ, mốc, cờ...)], cờ "acc" / "sm" / "serif"."""
    d: dict = {"type": "kinetic", "items": _kin(items)}
    _put(d, at=at)
    d.update(k)
    return d


def slam(text, at=None, sub=None, pool="noise", fx=None, variant=None, **k) -> dict:
    """Câu chốt nện vào màn hình (tối đa vài lần mỗi Long)."""
    d: dict = {"type": "slam", "text": text, "vid": _pool(pool)}
    _put(d, at=at, sub=sub, fx=fx, variant=variant)
    d.update(k)
    return d


def question(text, at=None, pool="night", variant=None, **k) -> dict:
    """Câu hỏi lớn có dấu "?" (cắt phụ đề trong lúc hiện); không đặt liên tục."""
    d: dict = {"type": "question", "text": text, "vid": _pool(pool)}
    _put(d, at=at, variant=variant)
    d.update(k)
    return d


def chapter(no, k, title, sub, pool=None, at=0, title_at=0, **kw) -> dict:
    """Thẻ chương: số, nhãn (k), tiêu đề, dòng phụ; nền clip nếu có `pool`."""
    d: dict = {"type": "chapter", "no": str(no), "k": k, "title": title, "sub": sub, "titleAt": title_at}
    _put(d, vid=_pool(pool), at=at)
    d.update(kw)
    return d


def quote(text, by=None, at=None, lbl=None, **k) -> dict:
    """Câu trích dẫn (lời nhân chứng, văn bản): `by` = người nói, `lbl` = nhãn nguồn."""
    d: dict = {"type": "quote", "text": text}
    _put(d, by=by, at=at, lbl=lbl)
    d.update(k)
    return d


def glass(text, at=None, bg=None, pool=None, k_label=None, by=None, y=None, size=None, panel_at=None, text_at=None, **k) -> dict:
    """Tấm kính mờ đặt chữ lên ảnh/clip nền: câu cần yên, trầm (`*từ*` để nhấn). Cần `bg` (ảnh) hoặc `pool` (clip)."""
    d: dict = {"type": "glass", "text": text}
    _put(d, at=at, bg=bg, vid=_pool(pool), k=k_label, by=by, y=y, size=size, panelAt=panel_at, textAt=text_at)
    d.update(k)
    return d


# ---------------------------------------------------------------- số liệu, mốc
def counter(to, pool, label, at=None, until=None, suffix="", prefix=None, frm=0, **k) -> dict:
    """Số đếm lên giữa khung (tiền, năm, số người): `until` = mốc số đáp; năm 1000-2100 tự không có dấu chấm nghìn."""
    d: dict = {"type": "counter", "from": frm, "to": to, "vid": _pool(pool), "label": label}
    _put(d, at=at, until=until, suffix=suffix or None, prefix=prefix)
    if 1000 <= to <= 2100:
        d["year"] = True
    d.update(k)
    return d


def stat(value, label, at=None, until=None, suffix=None, prefix=None, ring=None, of=None, sub=None, pool=None, **k) -> dict:
    """Con số trong vòng tiến độ (tỉ lệ, phần trăm: `ring` 0..1 hoặc `of` = mẫu số): khi số là PHẦN của một cái cả."""
    d: dict = {"type": "stat", "value": value, "label": label}
    _put(d, at=at, until=until, suffix=suffix, prefix=prefix, ring=ring, of=of, sub=sub, vid=_pool(pool))
    d.update(k)
    return d


def date(day, date_text, pool=None, day_at=None, group_at=None, sub=None, at=None, variant=None, **k) -> dict:
    """Mốc ngày: `day` = dòng chữ ngày, `date_text` = "dd/mm/yyyy"; `group_at` tối đa 3 mốc cho 3 nhóm số."""
    d: dict = {"type": "date", "day": day, "date": date_text}
    _put(d, vid=_pool(pool), dayAt=day_at, groupAt=group_at, sub=sub, at=at, variant=variant)
    d.update(k)
    return d


def calendar(from_date, days, end_at, label=None, at=None, months=None, **k) -> dict:
    """Tờ lịch bóc từng ngày tới hạn (`from_date` = [d, m, y], `days` = số ngày): chuỗi ngày đếm ngược/chờ đợi; tên tháng mặc định tiếng Việt."""
    d: dict = {"type": "calendar", "from": from_date, "days": days, "endAt": end_at, "months": months or [f"THÁNG {m}" for m in range(1, 13)]}
    _put(d, label=label, at=at)
    d.update(k)
    return d


def timeline(items, title=None, at=None, variant=None, **k) -> dict:
    """Trục thời gian: items = [(năm, chữ, at)]; `variant` rail/circle/wave/vertical/film/calendar/zoom."""
    d: dict = {"type": "timeline", "items": _rows(items, "year", "text")}
    _put(d, title=title, at=at, variant=variant)
    d.update(k)
    return d


def ledger(title, rows, total=None, at=None, variant=None, **k) -> dict:
    """Sổ/hoá đơn: rows = [(nhãn, giá trị, at)], total = (nhãn, giá trị, at); tối đa 7 dòng kể cả total (lab/chart 6)."""
    d: dict = {"type": "ledger", "title": title, "rows": _rows(rows)}
    if total:
        d["total"] = _rows([total])[0]
    _put(d, at=at, variant=variant)
    d.update(k)
    return d


def bars(title, unit, items, at=None, variant=None, **k) -> dict:
    """Cột so sánh: items = [(nhãn, giá trị, chú thích, at)]; cột cuối tự nhấn màu."""
    out = []
    for j, it in enumerate(items):
        e = {"k": it[0], "v": it[1], "lbl": it[2] if len(it) > 2 else ""}
        if len(it) > 3 and it[3] is not None:
            e["at"] = it[3]
        if j == len(items) - 1:
            e["acc"] = True
        out.append(e)
    d: dict = {"type": "bars", "title": title, "unit": unit, "items": out}
    _put(d, at=at, variant=variant)
    d.update(k)
    return d


def myth(false_text, true_text, strike_at=None, truth_at=None, myth_lab="DỄ NHẦM", truth_lab="THẬT RA", at=None, variant=None, **k) -> dict:
    """Tin sai bị gạch, sự thật hiện ra; `variant` strike/split/stamp/tear/shatter."""
    d: dict = {"type": "myth", "mythLab": myth_lab, "myth": false_text, "truthLab": truth_lab, "truth": true_text}
    _put(d, strikeAt=strike_at, truthAt=truth_at, at=at, variant=variant)
    d.update(k)
    return d


def source(source_name, ref, snippet, hl_at=None, seal_at=None, at=None, variant=None, **k) -> dict:
    """Thẻ nguồn: tên nguồn, số hiệu, đoạn trích tô sáng (hl_at), con dấu (seal_at)."""
    d: dict = {"type": "source", "source": source_name, "ref": ref, "snippet": snippet}
    _put(d, hlAt=hl_at, sealAt=seal_at, at=at, variant=variant)
    d.update(k)
    return d


def file_card(kk, name, desc="", rows=(), img=None, at=None, **k) -> dict:
    """Hồ sơ nhân vật/vụ việc: nhãn, tên, mô tả, các dòng (nhãn, giá trị, at), ảnh thẻ tuỳ chọn."""
    d: dict = {"type": "file", "k": kk, "name": name, "desc": desc, "rows": _rows(rows)}
    if img:
        d["img"] = img
        d["tone"] = "color"
    _put(d, at=at)
    d.update(k)
    return d


def org(root, kids, at=None, **k) -> dict:
    """Sơ đồ tổ chức: root = (tên, mô tả), kids = [(tên, mô tả, at)]; dùng cho băng đảng, công ty, quyền lực."""
    nodes = [{"id": "r", "t": root[0], "s": root[1], "cls": "top", "at": 0}]
    for j, kid in enumerate(kids):
        n = {"id": "k%d" % j, "p": "r", "t": kid[0], "s": kid[1]}
        if len(kid) > 2 and kid[2] is not None:
            n["at"] = kid[2]
        nodes.append(n)
    d: dict = {"type": "org", "nodes": nodes}
    _put(d, at=at)
    d.update(k)
    return d


def explode(title, layers, at=None, **k) -> dict:
    """Khối tách lớp 2.5D: layers = [(tên, mô tả, at, nổi bật?)] TỪ TRÊN XUỐNG; hợp cấu tạo/cơ chế nhiều tầng (router, gói phí, sản phẩm)."""
    ls = []
    for q in layers:
        e: dict = {"t": q[0], "at": q[2] if len(q) > 2 else 0}
        if len(q) > 1 and q[1]:
            e["s"] = q[1]
        if len(q) > 3 and q[3]:
            e["acc"] = True
        ls.append(e)
    d: dict = {"type": "explode", "title": title, "layers": ls}
    _put(d, at=at)
    d.update(k)
    return d


def map_(geo, pins, route=None, at=None, **k) -> dict:
    """Bản đồ: `geo` = khoá địa lý trong spec, pins = [(tên, at)], route = [tên ghim] vẽ đường đi."""
    d: dict = {"type": "map", "geo": geo, "pins": [_put({"name": p[0]}, at=p[1] if len(p) > 1 else None) for p in pins]}
    _put(d, route=route, at=at)
    d.update(k)
    return d


def compare(left, right, title=None, at=None, pool=None, **k) -> dict:
    """Hai thẻ đối chiếu (hai phương án, hai phe, trước/sau): left/right = {"title", "eyebrow"?, "body"?, "badge"?, "at"?}."""
    d: dict = {"type": "compare", "left": dict(left), "right": dict(right)}
    _put(d, title=title, at=at, vid=_pool(pool))
    d.update(k)
    return d


def list_(items, title=None, how="cascade", at=None, pool=None, **k) -> dict:
    """Danh sách đánh số 1-6 mục đọc tới đâu sáng tới đó: items = [(chữ, at)]; `how` cascade/stack/spotlight."""
    d: dict = {"type": "list", "items": [_put({"text": it[0]}, at=it[1] if len(it) > 1 else None) for it in items], "how": how}
    _put(d, title=title, at=at, vid=_pool(pool))
    d.update(k)
    return d


# ---------------------------------------------------------------- biểu đồ (theme "chart")
def candles(bars_, at=None, **k) -> dict:
    """Biểu đồ nến (chỉ theme chart): bars_ = [[ngày, mở, cao, thấp, đóng, khối lượng], ...]."""
    d: dict = {"type": "candles", "bars": bars_}
    _put(d, at=at)
    d.update(k)
    return d


def race(dates, series, at=None, abs_=False, **k) -> dict:
    """Đường so sánh nhiều chuỗi (chỉ theme chart): series = [{label, color, vals}]; abs_=True = giá trị tuyệt đối, không phải %."""
    d: dict = {"type": "race", "dates": dates, "series": series}
    _put(d, at=at, abs=True if abs_ else None)
    d.update(k)
    return d


def waterfall(start, steps, end=None, at=None, **k) -> dict:
    """Thác tiền (chỉ theme chart): start = {k, v}, steps = [{k, v (âm = trừ), at}], end = {k, at}."""
    d: dict = {"type": "waterfall", "start": start, "steps": steps}
    _put(d, end=end, at=at)
    d.update(k)
    return d


# ---------------------------------------------------------------- đồ hoạ kể chuyện (ghi tay): ruler, flow, lanes
def _checked(d: dict, problems) -> dict:
    """Số liệu sai thì báo ngay lúc viết cảnh (cùng luật với scene_params, engine)."""
    bad = problems(d)
    if bad:
        raise ValueError(f"{d['type']}: " + "; ".join(bad))
    return d


def ruler(steps, unit="", direction="in", at=None, title=None, note=None, dim=None, **k) -> dict:
    """Thang phóng đại liên tục: steps = [(tên, v, at)] hoặc [{t, v, at, img?, shape?, s?}]; `direction` "in" (v nhỏ dần) / "out" (lớn dần);
    `dim="area"` khi v là diện tích hay số tiền vẽ thành ô (cạnh = căn bậc hai). shape: circle/square/rod/cell/virus/atom."""
    from scene_params import ruler_problems
    out = [dict(q) if isinstance(q, dict) else {"t": q[0], "v": q[1], "at": q[2]} for q in steps]
    d: dict = {"type": "ruler", "dir": direction, "steps": out}
    _put(d, unit=unit or None, at=at, title=title, note=note, dim=dim)
    d.update(k)
    return _checked(d, ruler_problems)


def flow(source, out, unit="", at=None, title=None, note=None, **k) -> dict:
    """Dòng tiền chia nhánh: source = (tên, số, at), out = [(tên, số, at)] hoặc [{t, v, at, acc?, s?}] (2-6 nhánh, tổng phải bằng nguồn);
    `acc=True` cho nhánh cần nổi hẳn lên. Số suy ra từ tỉ lệ thì ghi ở `note` ("tính từ báo cáo")."""
    from scene_params import flow_problems
    node = lambda q: dict(q) if isinstance(q, dict) else {"t": q[0], "v": q[1], "at": q[2]}  # noqa: E731
    d: dict = {"type": "flow", "source": node(source), "out": [node(q) for q in out]}
    _put(d, unit=unit or None, at=at, title=title, note=note)
    d.update(k)
    return _checked(d, flow_problems)


def lanes(clock, a, b, at=None, title=None, breaks=None, meet_at=None, meet_x=None, meet_text=None, **k) -> dict:
    """Hai tuyến, một đồng hồ: clock = (từ, đến); a, b = (tên tuyến, [(mốc, chữ, at)]) mỗi tuyến 1-4 sự kiện. Mốc "1955", "3/1955", "28/3/1955".
    Trục đúng tỉ lệ; `breaks=[(từ, đến)]` cắt đoạn trống (có vẽ dấu ngắt); `meet_at` = lúc hai tuyến chụm (tại `meet_x`, mặc định cuối trục)."""
    from scene_params import lanes_problems
    lane = lambda q: {"t": q[0], "ev": [dict(e) if isinstance(e, dict) else {"x": e[0], "text": e[1], "at": e[2]} for e in q[1]]}  # noqa: E731
    d: dict = {"type": "lanes", "clock": {"from": clock[0], "to": clock[1]}, "a": lane(a), "b": lane(b)}
    meet = _put({}, x=meet_x, text=meet_text)
    _put(d, at=at, title=title, breaks=[list(q) for q in breaks] if breaks else None, meetAt=meet_at, meet=meet or None)
    d.update(k)
    return _checked(d, lanes_problems)


def canvas(canh, data, at=None, img=None, **k) -> dict:
    """Cảnh canvas 2D (engine/canh/<canh>/: README + data mẫu). Mốc trong data: số = giây từ đầu cảnh, [dòng, "từ"] = neo lời.
    Cảnh hồ sơ CL cần img="<khoá trong spec.imgs>"; `dai` do build ghi theo thời lượng thật."""
    from canvas_scene import problems
    d: dict = {"type": "canvas", "canh": canh, "data": data}
    _put(d, at=at, img=img)
    d.update(k)
    return _checked(d, problems)


# ---------------------------------------------------------------- style #258 (chỉ khi spec ghi tên; ~3 cảnh mỗi Long, không liền nhau)
def style(name: str, at=None, **k) -> dict:
    """Cảnh điểm nhấn #258 theo tên: woodcut, papercut, oneline, film16, blueprint, pencil (khoá riêng từng kiểu: xem motion-library)."""
    if name not in STYLES:
        raise ValueError(f"style lạ {name!r}; chọn trong {STYLES}")
    d: dict = {"type": name}
    _put(d, at=at)
    d.update(k)
    return d


def woodcut(text, motif=None, value=None, **k) -> dict:
    """Mộc bản: một thông điệp mạnh (`text` "A · B"), motif lotus/pagoda/house/mountain/gate/tower... hoặc `value` (số lớn)."""
    return style("woodcut", text=text, **_put({}, motif=motif, value=value), **k)


def papercut(scene, text=None, sub=None, time=None, **k) -> dict:
    """Diorama giấy cắt nhiều lớp: không khí nơi chốn (scene pagoda/mountain/citadel/village, time night/dawn/day/dusk)."""
    return style("papercut", scene=scene, **_put({}, text=text, sub=sub, time=time), **k)


def oneline(items, title=None, **k) -> dict:
    """Một nét liền nối 2-4 ý: items = [{"motif", "label"?, "at"?}]."""
    return style("oneline", items=items, **_put({}, title=title), **k)


def film16(title, kicker=None, sub=None, year=None, leader=None, caption=None, **k) -> dict:
    """Phim tư liệu 16 mm (đen trắng, hạt, đếm ngược): mở hồ sơ vụ án, "năm ấy..."; `year` thành số La Mã."""
    return style("film16", title=title, **_put({}, kicker=kicker, sub=sub, year=year, leader=leader, caption=caption), **k)


def blueprint(scene=None, items=None, bars=None, title=None, sub=None, unit=None, **k) -> dict:
    """Bản vẽ kỹ thuật xanh: mặt bằng (`scene` house/wall), sơ đồ `items` hoặc cột `bars` có kích thước."""
    return style("blueprint", **_put({}, scene=scene, items=items, bars=bars, title=title, sub=sub, unit=unit), **k)


def pencil(scene, title=None, sub=None, notes=None, **k) -> dict:
    """Ký hoạ chì (hiện trường, vật chứng, không lộ mặt): scene pagoda/gate/boat/tower/bust/lotus/house/mountain, notes <= 4."""
    return style("pencil", scene=scene, **_put({}, title=title, sub=sub, notes=notes), **k)


# ---------------------------------------------------------------- #901 vẽ đè lên ảnh: photo("anh", draw=[mark_circle(...), ...])
# Toạ độ x, y, from, to theo tỉ lệ ẢNH (0..1); r theo bề rộng ảnh. Chỉ khoanh người thật khi nguồn ghi rõ vị trí.
def mark_circle(x, y, r, at, label=None, **k) -> dict:
    return _put({"k": "circle", "x": x, "y": y, "r": r, "at": at}, label=label, **k)


def mark_arrow(frm, to, at, label=None, **k) -> dict:
    return _put({"k": "arrow", "from": list(frm), "to": list(to), "at": at}, label=label, **k)


def mark_dim(at, others=0.55, **k) -> dict:
    """Làm tối phần còn lại (others = độ tối), chừa sáng các nét circle/number của cảnh."""
    return {"k": "dim", "others": others, "at": at, **k}


def mark_label(x, y, text, at) -> dict:
    return {"k": "label", "x": x, "y": y, "text": text, "at": at}


def mark_ruler(frm, to, text, at) -> dict:
    """Thước đo trên ảnh (số đo phải có nguồn). Khác với loại cảnh `ruler`."""
    return {"k": "ruler", "from": list(frm), "to": list(to), "text": text, "at": at}


def mark_number(n, x, y, at, label=None) -> dict:
    return _put({"k": "number", "n": n, "x": x, "y": y, "at": at}, label=label)


def guess(text, options, answer, answer_at=None, count=3, pool="night", at=None, **k) -> dict:
    """Đoán trước, lật sau: `answer` đếm từ 0. Không có answer_at thì phải có cảnh guess sau (cùng text) lật đáp án."""
    d = question(text, at=at, pool=pool, variant="guess", options=list(options), answer=answer, count=count, **k)
    return _put(d, answerAt=answer_at)


# ---------------------------------------------------------------- soát
def check(scenes: Sequence[dict], imgs: dict | None = None, theme: str | None = None) -> list[str]:
    """Soát khoá và kiểu giá trị bằng scene_params (không render): trả danh sách lỗi, rỗng = ổn."""
    from scene_params import validate_topic
    return validate_topic([("kit", list(scenes))], imgs, theme)["errors"]
