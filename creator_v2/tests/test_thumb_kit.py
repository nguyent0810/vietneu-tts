"""thumb_kit: sinh HTML thumbnail từ mô tả JSON; từ chối ghi đè, escape chữ, bắt tràn khung, mẫu cũ lint như trước."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "motion" / "long"), str(ROOT / "motion"), str(ROOT)]
import thumb as T  # noqa: E402
import thumb_kit as K  # noqa: E402


def spec(words=("SAO", "VẪN", "NGHE?"), size=170, fx=None, block=None, **kw):
    out = {"bg": {"src": "bg.jpg"}, "block": dict(block or {"pos": "left"}),
           "lines": [{"size": size, "words": [w if isinstance(w, dict) else {"t": w, **({"fx": fx} if fx else {})} for w in words]}]}
    out.update(kw)
    return out


@pytest.mark.parametrize("fx", ["marker", "brush_box", "underline", "size_jump", "metal", "stone", "tag_box", "news_cut"])
def test_word_effects_render_and_pass_lint(fx):
    html, problems = K.build(spec(words=["AI", {"t": "LẤY", "fx": fx}, "14"]))
    assert problems == []
    assert f"fx-{fx}" in html and "THUMB" not in html
    warns, errs = T.lint_html(html)
    feed_warns, feed_errs = T.lint_feed(html)
    assert errs == [] and feed_errs == [] and feed_warns == []


@pytest.mark.parametrize("fx", ["slant", "punch"])
def test_block_effects_set_transform(fx):
    html, problems = K.build(spec(words=["GIÂY", "THỨ"], block={"pos": "left", "fx": [fx], "x": 120}))
    assert problems == []
    assert ("skewX(" in html) if fx == "slant" else ("perspective(" in html and "paint-order:stroke fill" in html)
    assert T.lint_html(html)[1] == [] and T.lint_feed(html)[1] == []


def test_font_stack_is_vietnamese_safe():
    for key, font in K.FONTS.items():
        assert font["lh"] >= 1.05, key                  # dấu chồng Ẫ Ể Ỗ cần bước dòng đủ
    html, _ = K.build(spec(words=["LUẬT", {"t": "SƯ", "fx": "news_cut"}]))
    assert "fonts.googleapis.com" in html


def test_marks_svg_in_percent_frame():
    html, problems = K.build(spec(marks=[{"type": "circle", "cx": 70, "cy": 40}, {"type": "arrow", "from": [10, 20], "to": [30, 60]},
                                         {"type": "line", "from": [5, 5], "to": [50, 50]}]))
    assert problems == [] and html.count("<path") >= 4 and 'viewBox="0 0 1920 1080"' in html
    with pytest.raises(K.KitError):
        K.build(spec(marks=[{"type": "circle", "cx": 150}]))
    with pytest.raises(K.KitError):
        K.build(spec(marks=[{"type": "star"}]))


def test_more_than_two_effects_rejected():
    words = [{"t": "A", "fx": "marker"}, {"t": "B", "fx": "underline"}, {"t": "C", "fx": "stone"}]
    with pytest.raises(K.KitError, match="hiệu ứng"):
        K.build(spec(words=words))
    with pytest.raises(K.KitError):
        K.build(spec(words=["A"], block={"pos": "left", "fx": ["slant"]}, ) | {"lines": [{"size": 150, "words": [
            {"t": "A", "fx": "marker"}, {"t": "B", "fx": "stone"}]}]})


def test_text_and_src_are_escaped():
    html, _ = K.build(spec(words=['<script>alert(1)</script>', 'A"B&C']))
    assert "<script>alert(1)" not in html
    assert "&lt;script&gt;" in html and "&quot;" in html and "&amp;" in html
    with pytest.raises(K.KitError):
        K.build({**spec(), "bg": {"src": 'x.jpg" onerror="alert(1)'}})
    with pytest.raises(K.KitError):
        K.build({**spec(), "bg": {"src": "bg.jpg", "base": "red;}</style>"}})


def test_overflow_after_transform_is_caught():
    long_line = ["MỘT", "DÒNG", "CHỮ", "QUÁ", "DÀI"]
    assert K.build(spec(words=long_line, size=330))[1]                       # tràn phải ngay cả khi thẳng
    # vừa khít khi thẳng nhưng xoay xéo quanh tâm thì lệch ra mép trái
    def one(**block):
        return K.build({"bg": {"src": "a.jpg"}, "block": {"pos": "left", "x": 60, **block},
                        "lines": [{"size": 260, "font": "anton", "words": ["GIÂY", "THỨ", "SÁU"]}]})[1]
    assert one() == []
    p1 = one(fx=["slant"], rotate=-14, skew=-30)
    assert p1 and "tràn" in p1[0]


def test_badge_and_min_size_are_caught():
    _, p = K.build(spec(words=["GÓC", "PHẢI"], size=200, block={"pos": "right", "valign": "bottom", "x": 60}))
    assert any("badge" in x for x in p)
    _, p = K.build(spec(words=["NHỎ"], size=40))
    assert any("66px" in x for x in p)
    _, p = K.build(spec(words=["MỘT", {"t": "SỐ", "scale": 0.4}], size=120))
    assert any("66px" in x for x in p)


def test_write_refuses_overwrite_and_writes_utf8(tmp_path):
    code, msg, dest = K.write_thumb(spec(), "demo-topic", "t1", out_dir=tmp_path)
    assert code == 0 and dest.exists()
    assert "VẪN" in dest.read_text(encoding="utf-8")
    before = dest.read_text(encoding="utf-8")
    code, msg, _ = K.write_thumb(spec(words=["KHÁC"]), "demo-topic", "t1", out_dir=tmp_path)
    assert code == 1 and "--overwrite" in msg and dest.read_text(encoding="utf-8") == before
    code, _, _ = K.write_thumb(spec(words=["KHÁC"]), "demo-topic", "t1", overwrite=True, out_dir=tmp_path)
    assert code == 0 and "KHÁC" in dest.read_text(encoding="utf-8")


def test_write_refuses_bad_names_and_overflow(tmp_path):
    assert K.write_thumb(spec(), "../x", "t1", out_dir=tmp_path)[0] == 2
    assert K.write_thumb(spec(), "ok", "tx", out_dir=tmp_path)[0] == 2
    code, msg, _ = K.write_thumb(spec(words=["TRÀN", "KHUNG", "NGANG"], size=400), "ok", "t1", out_dir=tmp_path)
    assert code == 1 and "KHÔNG GHI" in msg and not list(tmp_path.iterdir())


def test_cli_dry_run_and_lists(tmp_path, capsys):
    import json
    p = tmp_path / "s.json"
    p.write_text(json.dumps(spec(), ensure_ascii=False), encoding="utf-8")
    assert K.main([str(p), "cli-topic", "t9", "--dry-run"]) == 0
    assert not (K.THUMBS / "cli-topic_t9.html").exists()
    assert K.main(["--effects"]) == 0 and "news_cut" in capsys.readouterr().out
    assert K.main(["--hints"]) == 0 and "mim" in capsys.readouterr().out


def test_channel_hints_are_suggestions_only():
    assert set(K.CHANNEL_HINTS) == {"mim", "ck", "cl"}
    for ch in K.CHANNEL_HINTS:
        html, problems = K.build(spec(channel=ch))
        assert problems == []


# ---- mẫu cũ lint như trước (kit không đụng thumb.py) ----
OLD = {
    "bulger_t1": ([], [], ["không có <img> chủ thể"], 2),
    "bao-thanh-thien_t1": ([], [], [], 2),
    "capone_t2": ([], [], ["không có <img> chủ thể"], 2),
}


@pytest.mark.parametrize("name", sorted(OLD))
def test_old_templates_lint_unchanged(name):
    html = (ROOT / "motion" / "long" / "thumbs" / f"{name}.html").read_text(encoding="utf-8")
    warns, errs, feed_warns, n_feed_errs = OLD[name]
    assert T.lint_html(html) == (warns, errs)
    fw, fe = T.lint_feed(html)
    assert fw == feed_warns and len(fe) == n_feed_errs


def test_shipped_examples_build():
    import json
    files = sorted((K.HERE / "thumb_kit_examples").glob("*.json"))
    assert len(files) >= 10
    for f in files:
        html, problems = K.build(json.loads(f.read_text(encoding="utf-8")))
        assert problems == [], f.name


# ---- vòng 2: tự phóng vào vùng, nét cọ thật, chiều sâu ----
def _sizes(html):
    import re
    return [float(x) for x in re.findall(r'class="kl big"[^>]*font-size:([\d.]+)px', html)]


def test_box_autofit_short_line_bigger_and_inside_box():
    sp = {"bg": {"src": "a.jpg"}, "block": {"pos": "left", "box": [4, 14, 50, 72]},
          "lines": [{"size": 150, "words": ["SAO", "VẪN"]}, {"size": 150, "words": ["NGHE?"]}]}
    html, problems = K.build(sp)
    assert problems == []
    long_sz, short_sz = _sizes(html)
    assert short_sz > long_sz > 100                      # dòng ngắn to hơn dòng dài, cả hai lớn hơn cỡ gốc
    import re
    tops = [float(x) for x in re.findall(r'class="kl big"[^>]*top:([\d.]+)px', html)]
    assert tops[0] >= 0.14 * 1080 - 2 and tops[-1] + short_sz <= 0.86 * 1080 + 2   # trong vùng cao 14-86%


def test_box_autofit_width_fills_about_half_frame():
    html, _ = K.build({"bg": {"src": "a.jpg"}, "block": {"pos": "left", "box": [4, 10, 52, 80]},
                       "lines": [{"size": 80, "words": ["GIÂY", "THỨ"]}, {"size": 80, "words": ["61"]}]})
    big = max(_sizes(html))
    assert K.est_width("GIÂY THỨ", big, "bevn") <= 0.52 * 1920 * 1.1


def test_box_slant_translates_not_shrinks_to_fit():
    sp = {"bg": {"src": "a.jpg"}, "block": {"pos": "left", "box": [3, 12, 50, 74], "fx": ["slant"], "rotate": -8, "skew": -10},
          "lines": [{"size": 100, "words": ["99", "ĐIỆN"]}, {"size": 100, "words": ["THOẠI", "="]}]}
    html, problems = K.build(sp)
    assert problems == [] and max(_sizes(html)) > 150


def test_brush_strokes_deterministic_and_variable_width():
    a = K.brush_stroke([(0, 0), (50, 4), (100, 0), (150, 5), (200, 0)], 24, "#f00", 7)
    assert a == K.brush_stroke([(0, 0), (50, 4), (100, 0), (150, 5), (200, 0)], 24, "#f00", 7)
    assert a != K.brush_stroke([(0, 0), (50, 4), (100, 0), (150, 5), (200, 0)], 24, "#f00", 8)
    assert a.count("<path") >= 5                         # thân, lớp lệch, vệt khô, lông đuôi
    assert K.underline_uri("#f00") == K.underline_uri("#f00") and K.brush_box_uri("#f00").count("%3Cpath") >= 7


def test_arrow_has_solid_head_and_thick_stroke():
    html, _ = K.build(spec(marks=[{"type": "arrow", "from": [10, 80], "to": [40, 40]}]))
    assert 'stroke-linejoin="round"' in html            # đầu mũi tên tô đặc
    import re
    d = re.findall(r'<svg class="abs"[^>]*>(.*?)</svg>', html, flags=re.S)[0]
    assert len(re.findall(r"<path", d)) >= 2
    with pytest.raises(K.KitError):
        K.build(spec(marks=[{"type": "arrow", "from": [10, 80], "to": [40, 40], "width": 3}]))   # nét quá mảnh


def test_punch_is_thicker_rotated_and_lit():
    html, problems = K.build(spec(words=["GIÂY", "THỨ"], size=200, block={"pos": "left", "fx": ["punch"], "x": 150}))
    assert problems == [] and "rotate(-5deg) perspective(" in html and "drop-shadow(0 0 " in html
    assert html.count("px 0 rgb(") >= 16                # khối 3D dày


def test_metal_stone_have_outer_dark_outline_and_rim_light():
    for fx in ("metal", "stone"):
        html, _ = K.build(spec(words=[{"t": "VUA", "fx": fx}]))
        assert "#07090c" in html or "#0d0a06" in html
        assert "rgba(255," in html


def test_halo_and_fg_depth():
    html, problems = K.build(spec(block={"pos": "left", "halo": {"color": "#000000", "opacity": 0.5}},
                                  fg={"src": "cut.png", "box": [50, 0, 50, 100]}))
    assert problems == [] and "radial-gradient(ellipse" in html
    assert html.index("cut.png") > html.index('class="kl big"')   # chủ thể cắt nền nằm TRÊN lớp chữ
    with pytest.raises(K.KitError):
        K.build(spec(fg={"src": 'a.png" onerror="x'}))
    with pytest.raises(K.KitError):
        K.build(spec(block={"pos": "left", "halo": {"color": "red"}}))


def test_diacritic_room_on_marker_and_paper():
    html, _ = K.build(spec(words=[{"t": "VẪN", "fx": "marker"}, {"t": "SƯ", "fx": "news_cut"}]))
    assert "top:-.13em" in html and "padding:.12em" in html


def test_examples_pass_lint():
    import json
    for f in sorted((K.HERE / "thumb_kit_examples").glob("*.json")):
        html, problems = K.build(json.loads(f.read_text(encoding="utf-8")))
        assert problems == [], f.name
        assert T.lint_html(html)[1] == [] and T.lint_feed(html)[1] == [], f.name


# ---- vòng 3: preset kênh, news_cut theo dòng, avoid, offset/scale nền ----
def _news_papers(html):
    import re
    out = []
    for line in re.findall(r'<div class="kl big".*?</div>', html, flags=re.S):
        out.append(re.findall(r'class="w fx-news_cut" style="[^"]*?background:(#[0-9a-f]{6})', line))
    return out


def test_news_cut_color_by_line_and_tighter_word_gap():
    sp = {"bg": {"src": "a.jpg"}, "block": {"pos": "left", "box": [3, 10, 54, 80]},
          "lines": [{"size": 150, "words": [{"t": "LUẬT", "fx": "news_cut"}, {"t": "SƯ", "fx": "news_cut"}]},
                    {"size": 150, "words": [{"t": "HAI", "fx": "news_cut"}, {"t": "VAI", "fx": "news_cut"}]}]}
    html, problems = K.build(sp)
    assert problems == []
    papers = _news_papers(html)
    assert len(papers) == 2 and len(set(papers[0])) == 1 and len(set(papers[1])) == 1   # một dòng một màu
    assert papers[0][0] != papers[1][0]                                                  # hai dòng khác màu: không đọc theo cột
    assert ".sp.sm{width:.07em}" in html and html.count('class="sp sm"') == 2           # khoảng từ trong dòng hẹp hơn mặc định .26em
    import re
    tops = [float(x) for x in re.findall(r'class="kl big"[^>]*top:([\d.]+)px', html)]
    heights = [float(x) for x in re.findall(r'class="kl big"[^>]*line-height:([\d.]+)px', html)]
    assert tops[1] - tops[0] == pytest.approx(heights[0], abs=1.5) and heights[0] > 150 * 1.18   # khoảng dòng rộng hơn khoảng từ


def test_avoid_zone_warns_when_text_touches_it():
    sp = {"bg": {"src": "a.jpg"}, "block": {"pos": "left", "box": [3, 10, 50, 70]}, "lines": ["SAO VẪN", "NGHE?"],
          "avoid": [[10, 10, 20, 30]]}
    html, problems, warns = K.build_full(sp)
    assert problems == [] and warns and "đè vùng cần chừa" in warns[0]
    sp["avoid"] = [[80, 10, 15, 30]]
    assert K.build_full(sp)[2] == []
    code, msg, _ = K.write_thumb({**sp, "avoid": [[10, 10, 20, 30]]}, "ok", "t1", dry_run=True, out_dir=Path("."))
    assert code == 0 and "đè vùng cần chừa" in msg
    with pytest.raises(K.KitError):
        K.build_full({**sp, "avoid": [[1, 2, 3]]})


def test_bg_offset_and_scale():
    html, _ = K.build({"bg": {"src": "a.jpg", "offset": [0, 17], "scale": 0.9}, "lines": ["AB"]})
    assert "translate(0%,17%) scale(0.9)" in html
    with pytest.raises(K.KitError):
        K.build({"bg": {"src": "a.jpg", "offset": [0]}, "lines": ["AB"]})


def test_channel_palettes_rotate_and_override():
    for ch, hint in K.CHANNEL_HINTS.items():
        assert 3 <= len(hint["palettes"]) <= 4
        names = [p["name"] for p in hint["palettes"]]
        assert len(set(names)) == len(names)
        bases = {K.resolve_palette(ch, n)["base"] for n in names}
        assert len(bases) == len(names)                 # bảng màu khác nhau thật
        for n in names:
            html, problems = K.build(spec(channel=ch, palette=n))
            assert problems == [] and f"bảng màu={n}" in html
    assert K.resolve_palette("ck", 1)["name"] == K.CHANNEL_HINTS["ck"]["palettes"][1]["name"]
    with pytest.raises(K.KitError):
        K.resolve_palette("ck", "khong-co")
    html, _ = K.build({**spec(channel="mim", palette="troi"), "bg": {"src": "a.jpg", "base": "#123456"}})   # JSON ghi đè
    assert "#123456" in html


def test_channel_presets_character():
    assert "marker" in K.CHANNEL_HINTS["mim"]["fx"] and all(p["tone"] == "light" for p in K.CHANNEL_HINTS["mim"]["palettes"])
    assert {"size_jump", "tag_box", "punch"} <= set(K.CHANNEL_HINTS["ck"]["fx"])
    assert {"news_cut", "brush_box"} <= set(K.CHANNEL_HINTS["cl"]["fx"])
    ck, _ = K.build(spec(channel="ck", words=["AI", {"t": "14", "fx": "size_jump"}]))
    assert "-webkit-text-stroke:.06em" in ck                       # CK: chữ viền đậm
    assert "#ffd400" in ck                                          # số vàng vượt trội (accent3)
    mim, _ = K.build(spec(channel="mim"))
    assert "-webkit-text-stroke:.06em" not in mim


def test_suggest_avoids_recent_palettes_and_effects():
    hist = [{"channel": "ck", "palette": "ngoc", "lines": [{"words": [{"t": "A", "fx": "size_jump"}]}]},
            {"channel": "ck", "palette": "cam", "block": {"fx": ["punch"]}, "lines": ["B"]},
            {"channel": "ck", "palette": "tim", "lines": [{"fx": "tag_box", "words": ["C"]}]},
            {"channel": "ck", "palette": "do-den", "lines": ["D"]}]                  # cũ hơn 3 bản gần nhất: bỏ qua
    g = K.suggest("ck", hist)
    assert g["palette"] == "do-den" and set(g["avoid_palettes"]) == {"ngoc", "cam", "tim"}
    assert g["fx"] == ["underline"] and "size_jump" in g["avoid_fx"] and "punch" in g["avoid_fx"]
    assert K.suggest("mim", [])["palette"] == "bac-ha"
    with pytest.raises(K.KitError):
        K.suggest("xx", [])


def test_cli_preset_and_suggest_read_only(tmp_path, capsys):
    import json
    import os
    import time
    for i, pal in enumerate(["bac-ha", "troi", "vang-nhat", "kem-cam"]):
        f = tmp_path / f"s{i}.json"
        f.write_text(json.dumps({**spec(), "channel": "mim", "palette": pal}), encoding="utf-8")
        os.utime(f, (time.time() + i, time.time() + i))
    before = sorted(p.name for p in tmp_path.iterdir())
    assert K.main(["--preset", "cl"]) == 0 and "den-vang-cu" in capsys.readouterr().out
    assert K.main(["--suggest", "mim", "--history-dir", str(tmp_path)]) == 0
    out = capsys.readouterr().out
    assert "bảng màu bac-ha" in out and "đã đọc 3" in out        # 3 file mới nhất là troi, vang-nhat, kem-cam
    assert sorted(p.name for p in tmp_path.iterdir()) == before


def test_metal_stone_box_covers_stacked_diacritics():
    """background-clip:text chỉ tô trong hộp phần tử: dấu chồng (Ố, Ề, Ậ) nhô lên trên hộp sẽ mất nếu hộp không được nới lên."""
    html, _ = K.build(spec(words=[{"t": "TỐNG", "fx": "stone"}, {"t": "NGUYỀN", "fx": "metal"}]))
    assert html.count("padding-top:.24em;margin-top:-.24em") == 2


def test_fg_inset_options():
    html, problems = K.build(spec(fg={"src": "inset.jpg", "box": [55, 50, 40, 40], "fit": "cover", "border": "#f1ead6", "rotate": -3,
                                     "filter": "brightness(1.3)"}))
    assert problems == [] and "object-fit:cover" in html and "border:10px solid #f1ead6" in html and "rotate(-3deg)" in html
    with pytest.raises(K.KitError):
        K.build(spec(fg={"src": "a.jpg", "filter": "url(x)"}))
    with pytest.raises(K.KitError):
        K.build(spec(fg={"src": "a.jpg", "fit": "fill"}))


def test_bg_fade_left_blends_shifted_image_into_base():
    html, problems = K.build({"bg": {"src": "a.jpg", "offset": [28, 0], "fade_left": 12, "base": "#d89e5f"}, "lines": ["AB"]})
    assert problems == [] and "mask-image:linear-gradient(90deg,transparent 0,#000 12%)" in html
    with pytest.raises(K.KitError):
        K.build({"bg": {"src": "a.jpg", "fade_left": 90}, "lines": ["AB"]})


def _tops(html):
    import re
    return [(int(z or 0), float(t), float(h)) for z, t, h in
            re.findall(r'class="kl big" style="[^">]*?(?:z-index:(\d+);)?top:([\d.]+)px[^>]*line-height:([\d.]+)px', html)]


@pytest.mark.parametrize("fx", ["brush_box", "marker", "tag_box"])
def test_dot_below_is_not_covered_by_next_line_box(fx):
    """"TUỔI NGỌ" trên vệt cọ từng thành "TUỔI NGO": dòng trên nằm lớp trên và được chừa chỗ cho dấu nặng."""
    def build(top):
        html, problems = K.build({"bg": {"src": "a.jpg"}, "block": {"pos": "left", "box": [3, 12, 50, 74]},
                                  "lines": [{"size": 150, "words": [top]}, {"size": 150, "words": [{"t": "HƯƠNG", "fx": fx}]}]})
        assert problems == []
        return _tops(html)
    dot, plain = build("TUOI NGỌ"), build("TUOI NGO")
    assert dot[0][0] > dot[1][0]
    gap = lambda r: r[1][1] - r[0][1] - r[0][2]  # noqa: E731
    assert abs(gap(plain)) < 2 and gap(dot) > 20
    stone, _ = K.build({"bg": {"src": "a.jpg"}, "block": {"pos": "left"}, "lines": [{"words": [{"t": "HẸN", "fx": "stone"}]}, {"words": [{"t": "CUỐI", "fx": "stone"}]}]})
    assert "z-index:2;top" not in stone          # không băng thì giữ thứ tự lớp: bóng dòng trên không phủ dấu dòng dưới


def test_stacked_marks_get_a_taller_box():
    assert K.stacked_mark("CUỐI") and K.stacked_mark("ẤN") and K.stacked_mark("DẪN")
    assert not K.stacked_mark("NGỌ") and not K.stacked_mark("LỘC") and not K.stacked_mark("MÃO") and not K.stacked_mark("CÂN")
    html, _ = K.build({"bg": {"src": "a.jpg"}, "block": {"pos": "left"}, "lines": [{"words": [{"t": "CUỐI", "fx": "tag_box"}, "NAM"]}]})
    assert 'class="w fx-tag_box tall"' in html and ".fx-tag_box.tall{padding-top:.2em;margin-top:-.2em}" in html
    import unicodedata
    assert K.stacked_mark(unicodedata.normalize("NFD", "CUỐI")) and not K.stacked_mark(unicodedata.normalize("NFD", "NGỌ"))


def test_raised_line_stays_behind_foreground():
    """Nâng lớp dòng có dấu nặng chỉ trong khối chữ: chủ thể `fg` vẫn đè lên chữ."""
    html, _ = K.build({"bg": {"src": "a.jpg"}, "fg": {"src": "cut.png", "box": [50, 10, 40, 80]}, "block": {"pos": "left"},
                       "lines": [{"words": ["TUOI NGỌ"]}, {"words": [{"t": "HAY", "fx": "marker"}]}]})
    block = html.index("isolation:isolate;\">")
    assert block < html.index("z-index:2;top") < html.index('src="cut.png"')


@pytest.mark.parametrize("fx", ["brush_box", "marker", "tag_box"])
def test_tall_box_has_room_above_it(fx):
    """Băng ôm "CUỐI" cao hơn băng ôm "CUOI": bố cục phải chừa phần nhô, không đè dòng trên, không tràn mép trên."""
    def rows(word, **block):
        html, problems = K.build({"bg": {"src": "a.jpg"}, "block": {"pos": "left", **block},
                                  "lines": [{"size": 120, "words": ["CON NGAY"]}, {"size": 120, "words": [{"t": word, "fx": fx}]}]})
        return _tops(html), problems
    gap = lambda r: r[1][1] - r[0][1] - r[0][2]  # noqa: E731
    tall, plain = rows("CUỐI")[0], rows("CUOI")[0]
    assert abs(gap(plain)) < 2 and gap(tall) >= K.TALL_HEAD * 120 - 2
    one = {"bg": {"src": "a.jpg"}, "block": {"pos": "left", "y": 45}, "lines": [{"size": 150, "words": [{"t": "CUỐI", "fx": fx}]}]}
    html, problems = K.build(one)
    assert problems == [] and _tops(html)[0][1] >= 45 + K.TALL_HEAD * 150 - 1


def test_reserved_room_follows_word_scale():
    """`size_jump` phóng chữ 2,2 lần thì chỗ chừa cho dấu cũng phải 2,2 lần."""
    def gap(top, bottom):
        html, _ = K.build({"bg": {"src": "a.jpg"}, "block": {"pos": "left", "y": 45},
                           "lines": [{"size": 80, "words": [top]}, {"size": 80, "words": [bottom]}]})
        rows = _tops(html)
        return rows[1][1] - rows[0][1] - rows[0][2]
    big_box = {"t": "CUỐI", "fx": ["size_jump", "tag_box"]}
    assert gap("NGAY", big_box) >= K.TALL_HEAD * 2.2 * 80 - 2
    assert gap({"t": "TRIỆU", "fx": "size_jump"}, {"t": "NAM", "fx": "tag_box"}) >= K.DOT_AIR * 2.2 * 80 - 2
