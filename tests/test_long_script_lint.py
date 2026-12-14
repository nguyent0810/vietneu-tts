"""long_script_lint -- soát kịch bản video dài trước TTS.

Các ca thử lấy từ lỗi thật của kênh (xem .claude/skills/long-script/references/evidence.md): câu đọc 5 năm sinh
(F6 rơi 4-7 điểm mỗi lần), "Video này sẽ..." ở giây 12-35 (B3, B5, F6), chương định nghĩa thứ hai (F1, F3, F6),
"1-3" bị TTS đọc thành ngày tháng.
"""
import json
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import hf_batch_render as HBR  # noqa: E402
import long_script_lint as LL  # noqa: E402

PLAN_W41 = Path(__file__).resolve().parents[1] / "output/cl_staging/long/plan_long_w41.json"
PLAN_W42 = Path(__file__).resolve().parents[1] / "output/cl_staging/long/plan_long_w42.json"
PLAN_W55 = Path(__file__).resolve().parents[1] / "output/cl_staging/long/plan_long_w55.json"


def codes(rep):
    return {c for _, c, _ in rep["issues"]}


@pytest.mark.parametrize("visual", [
    {"type": "timeline"}, {"type": "napam"},
])
def test_visual_rong_is_lint_error(visual):
    row = {"id": "visual-rong", "script": ["Một câu kiểm tra visual."], "visuals": {"1": visual}}
    hit = [x for x in LL.lint(row)["issues"] if x[1] == "visual_rong"]
    assert hit and hit[0][0] == LL.ERROR


def test_visual_day_du_duoc_giu_qua_lint():
    row = {"id": "visual-ok", "script": ["Mốc 2020 còn được nhắc."],
           "visuals": {"1": {"type": "timeline", "items": [{"yr": "2020", "label": "2020", "at": 1}]}}}
    assert "visual_rong" not in codes(LL.lint(row))


def test_render_gate_names_sentence_for_empty_visual(tmp_path):
    ok, reason = HBR.render_one({"id": "visual-rong", "visuals": {"7": {"type": "timeline"}}},
                                tmp_path, "preview")
    assert not ok
    assert "visual_rong" in reason and "câu 7" in reason and "items" in reason


@pytest.mark.parametrize("visual", [
    {"type": "film16", "query": "old film"},
    {"type": "woodcut", "scene": "village"},
    {"type": "timeline", "year": "2020", "text": "Mốc cũ"},
    {"type": "napam", "chi": "Tý", "year": 2027},
])
def test_render_gate_allows_payload_without_schema_fields(tmp_path, visual):
    ok, reason = HBR.render_one({"id": "payload", "script": [], "visuals": {"1": visual}}, tmp_path, "preview")
    assert ok, reason
    assert "visual_rong" not in reason


@pytest.mark.parametrize("visual", [{"type": "timeline"}, {"type": "napam"}])
def test_render_gate_blocks_meta_only_visual(tmp_path, visual):
    ok, reason = HBR.render_one({"id": "empty", "visuals": {"1": visual}}, tmp_path, "preview")
    assert not ok and "visual_rong" in reason


def test_lint_reports_missing_schema_as_warning_and_legacy_shapes_pass():
    row = {"id": "legacy-timeline", "script": ["Mốc lịch sử."],
           "visuals": {"1": {"type": "timeline", "year": "2020", "text": "Mốc cũ"}}}
    issues = LL.lint(row)["issues"]
    assert "visual_rong" not in {code for _, code, _ in issues}
    issue = next(x for x in issues if x[1] == "visual_thieu_truong")
    assert issue[0] == LL.WARN


@pytest.mark.parametrize("n,words", [
    (1983, "một nghìn chín trăm tám mươi ba"),
    (2027, "hai nghìn không trăm hai mươi bảy"),
    (2008, "hai nghìn không trăm lẻ tám"),
    (1068, "một nghìn không trăm sáu mươi tám"),
    (105, "một trăm lẻ năm"),
    (15, "mười lăm"),
    (21, "hai mươi mốt"),
    (24, "hai mươi tư"),
    (2500, "hai nghìn năm trăm"),
])
def test_doc_so_nhu_tts(n, words):
    # khớp cách vieneu_utils.phonemize_text đọc (đo 14/10/2026: "1.068" -> một nghìn không trăm sáu mươi tám)
    assert LL.read_int(n) == words


def test_dem_tieng_doc_tinh_ca_chu_so():
    s = "Tuổi Tý gồm những người sinh năm âm lịch 1960, 1972, 1984, 1996 và 2008."
    assert LL.tokens(s) == 15            # runner đếm 15 -> không bao giờ báo
    assert LL.syllables(s) == 9 + 6 + 7 + 7 + 7 + 1 + 6  # đọc ra 43 tiếng


def test_tieu_de_chuong():
    assert LL.is_heading("**Tuổi Tý**")
    assert not LL.is_heading("Năm nay **Tý** gặp lục hại.")
    assert not LL.is_heading("**Một** câu có **hai** chữ khoá")


def test_doan_khong_ngat_nhip_khop_runner():
    """Lint dùng ĐÚNG định nghĩa của retention_issues: đoạn dài nhất phải ra cùng con số."""
    filler = "Người ta thường nghĩ rằng mọi chuyện đều đã được sắp đặt sẵn từ trước và mình chẳng thể làm gì khác được nữa"
    row = {"script": ["Một câu mở có con số 2027."] + [filler + "."] * 20 + ["**Chương hai**", "Câu hỏi?"]}
    worst = LL.beat_stretches(row)[0][0]
    msg = next(m for m in HBR.retention_issues(row) if "không ngắt nhịp" in m)
    assert f"~{worst:.0f} giây" in msg


@pytest.mark.skipif(not PLAN_W41.exists(), reason="plan thật không có trong máy này")
def test_doan_khong_ngat_nhip_khop_runner_tren_plan_that():
    for row in json.loads(PLAN_W41.read_text(encoding="utf-8")):
        worst = LL.beat_stretches(row)[0][0]
        msgs = [m for m in HBR.retention_issues(row) if "không ngắt nhịp" in m]
        if worst > 90:
            assert msgs and f"~{worst:.0f} giây" in msgs[0]
        else:
            assert not msgs


@pytest.mark.parametrize("sent", [
    "Rồi tham ái, uể oải, sợ hãi, hoài nghi, và cả danh vọng có được bằng cách sai trái.",
    "Tuổi Tý gồm những người sinh năm âm lịch 1960, 1972, 1984, 1996, 2008 và 2020.",
    "Ngài đi qua Lâm Tì Ni, Bồ Đề Đạo Tràng, Lộc Uyển, Câu Thi Na và Vương Xá.",
])
def test_bat_liet_ke_4_muc(sent):
    assert LL.list_issues(sent)


@pytest.mark.parametrize("sent", [
    "Lần thứ nhất, ngài gặp một người già, lưng còng, tóc bạc.",
    "Nghe xong, một người trong năm vị, Kiều Trần Như, bừng hiểu ra một điều.",
    "Hắn đứng lại, hét lớn: dừng lại, sa môn!",
    "Sinh, già và chết.",
])
def test_khong_bat_nham_dong_vi(sent):
    assert LL.list_issues(sent) is None


def test_phan_loai_cau():
    assert LL.kind_of("Bây giờ là giờ gì?") == "question"
    assert LL.kind_of("Video này sẽ đi cùng bạn qua đủ mười hai con giáp.") == "meta"
    assert LL.kind_of("Đêm ấy, bên bờ sông, một người đàn ông ngồi xuống dưới gốc cây.") == "story"
    assert LL.kind_of("Nghiệp được hiểu là hành động có tác ý.") == "abstract"
    assert LL.kind_of("Năm 2027, người sinh năm 1984 bước sang tuổi âm bốn mươi tư.") == "concrete"


def _row(lines, **kw):
    return {"id": "t", "script": lines, **kw}


def test_90_giay_dau_bat_meta_som_va_chuong_dinh_nghia():
    lines = ["Video này sẽ nói về năm tuổi.", "Năm tuổi được hiểu là năm gặp lại địa chi của mình.",
             "**Năm tuổi là gì?**", "Năm tuổi là năm Thái Tuế đóng ở cung tuổi mình."] + \
            ["Người sinh năm 1991 mang mệnh Thổ, gặp năm nước là năm hao sức."] * 30
    rep = LL.lint(_row(lines))
    c = codes(rep)
    assert {"mo_dau_khong_cu_the", "meta_som", "chuong_dinh_nghia_som"} <= c


def test_mo_dau_tot_khong_bi_bat():
    lines = ["Đêm ấy, bên bờ sông Ni Liên Thiền, một người đàn ông ba mươi lăm tuổi ngồi xuống dưới một gốc cây.",
             "Ông đã đói đến mức da bọc lấy xương.", "Vì sao ông ngồi đó?",
             "Sáu năm trước, ông còn là một thái tử.", "**Khu vườn Lâm Tì Ni**"] + \
            ["Hoàng hậu Ma Da đi qua khu vườn, tay vịn một cành cây sa la trổ hoa."] * 20
    c = codes(LL.lint(_row(lines)))
    assert not c & {"mo_dau_khong_cu_the", "cau2_khong_cu_the", "meta_som", "chuong_dinh_nghia_som", "chua_tra_som"}


def test_cau_dai_khong_con_canh_bao_hay_chan():
    # PO 17/11: không đo độ dài câu nữa (cả cảnh báo lẫn chặn)
    rep = LL.lint(_row([" ".join(["lời"] * 120) + "."]))
    assert not any(c == "cau_dai" for _, c, _ in rep["issues"])


def test_bay_tts():
    # lexicon tắt: lint cảnh báo đủ bốn bẫy như trước
    row = _row(["Mỗi ngày tụng 1-3 lần theo DN 16.", "Ông Sāriputta (Xá Lợi Phất) đến."])
    row["tts"] = {"lexicon": False}
    c = codes(LL.lint(row))
    assert {"tts_gach_noi", "tts_viet_tat", "tts_dau_la", "tts_ky_hieu"} <= c


def test_tts_lexicon_tu_sua_nen_lint_chi_goi_y():
    c = codes(LL.lint(_row(["Mỗi ngày tụng 1-3 lần theo DN 16.", "Ông Sāriputta (Xá Lợi Phất) đến."])))
    assert "tts_tu_sua" in c
    assert not c & {"tts_gach_noi", "tts_viet_tat", "tts_dau_la", "tts_ky_hieu"}
    # tên Pali chưa có trong lexicon vẫn bị cảnh báo
    assert "tts_dau_la" in codes(LL.lint(_row(["Jāṇussoṇi đến gặp Ngài."])))


def test_ket_chuong_bang_tom_tat():
    lines = ["Câu mở có năm 2027.", "Tóm lại, năm nay cần cẩn trọng.", "**Chương sau**", "Một câu khác có số 3."]
    assert "ket_chuong_tom_tat" in codes(LL.lint(_row(lines)))


def test_ket_chuong_bang_nhu_vay():
    lines = ["Vì sao năm nay khác?", "Như vậy, năm nay cần cẩn trọng.", "**Chương sau**", "Một câu khác có số 3."]
    hit = [x for x in LL.lint(_row(lines))["issues"] if x[1] == "ket_chuong_tom_tat"]
    assert hit and hit[0][0] == LL.WARN


def test_cau_dai_va_liet_ke_dung_muc():
    dai = "Tuổi Tý gồm những người sinh năm âm lịch 1960, 1972, 1984, 1996, 2008 và 2020."
    rep = LL.lint(_row([dai, "Bạn giữ câu hỏi này không?"]))
    assert not any(c == "cau_dai" for _, c, _ in rep["issues"])
    assert any(lv == LL.WARN and c == "liet_ke" for lv, c, _ in rep["issues"])


def test_quy_vi_la_canh_bao():
    rep = LL.lint(_row(["Quý vị hãy ngồi xuống.", "Bạn hãy ngồi xuống lắng nghe?"]))
    assert any(lv == LL.WARN and c == "quy_vi" for lv, c, _ in rep["issues"])
    assert "quy_vi" not in codes(LL.lint(_row(["Bạn hãy ngồi xuống và lắng nghe?"])))


def test_cold_open_co_loi_chao():
    chao = LL.lint(_row(["Xin chào các bạn, hôm nay là một câu chuyện.", "Vì sao cánh cửa không mở?"]))
    assert any(lv == LL.WARN and c == "cold_open_chao" for lv, c, _ in chao["issues"])
    sach = LL.lint(_row(["Một người đứng trước cổng năm 2027.", "Vì sao cánh cửa không mở?"]))
    assert "cold_open_chao" not in codes(sach)


def test_cold_open_max_s_tu_plan_va_mac_dinh_60(tmp_path):
    lines = ["Một người đứng trước cổng năm 2027.", "Xin chào các bạn, hôm nay là câu chuyện."]
    plan = tmp_path / "plan.json"
    plan.write_text(json.dumps([{"id": "z", "script": lines, "cold_open_max_s": 40}]), encoding="utf-8")
    (tmp_path / "out").mkdir()
    (tmp_path / "out" / "z.json").write_text(json.dumps({"segments": [{"start": 0, "end": 45}, {"start": 45, "end": 50}]}), encoding="utf-8")
    row = LL.load_row(plan, "z")
    hit = next(m for _, c, m in LL.lint(row, plan)["issues"] if c == "cold_open_dai")
    assert "50 giây (> 40; giây thật (z.json))" in hit
    row.pop("cold_open_max_s")
    assert "cold_open_dai" not in codes(LL.lint(row, plan))


def test_chuong_mo_khong_co_cau_hoi_hay_moc():
    lines = ["Anh đứng trước cổng.", "Chị nhìn ra sân.", "**Chương sau**", "Vì sao họ dừng lại?"]
    assert any(lv == LL.WARN and c == "chuong_mo_khong_moc" for lv, c, _ in LL.lint(_row(lines))["issues"])
    hoi = ["Anh đứng trước cổng.", "Vì sao cánh cửa không mở?", "**Chương sau**", "Năm 2027."]
    assert "chuong_mo_khong_moc" not in codes(LL.lint(_row(hoi)))
    moc = ["Anh đứng trước cổng.", "Lát nữa ta sẽ quay lại cánh cửa ấy.", "**Chương sau**", "Năm 2027."]
    assert "chuong_mo_khong_moc" not in codes(LL.lint(_row(moc)))


def test_khong_ngat_qua_90_giay_la_canh_bao():
    filler = "Người ta thường nghĩ rằng mọi chuyện đều đã được sắp đặt sẵn từ trước và mình chẳng thể làm gì khác được nữa."
    rep = LL.lint(_row([filler] * 16))
    assert any(lv == LL.WARN and c == "khong_ngat_nhip" for lv, c, _ in rep["issues"])


def test_vong_mo_khong_dong_khi_plan_co_bang():
    script = ["Vì sao cánh cửa không mở?", "Năm 2027 họ vẫn đứng đó.", "**Chương bốn**", "Đài Loan cắt viện trợ năm ấy."]
    mo = _row(script, vong=[{"mo": "vì sao đứng lại", "dong": "Đài Loan cắt viện trợ"},
                            {"mo": "ai giữ con đường", "dong": ""}])
    msgs = [m for lv, c, m in LL.lint(mo)["issues"] if c == "vong_khong_dong"]
    assert len(msgs) == 1 and msgs[0] and LL.WARN == next(lv for lv, c, _ in LL.lint(mo)["issues"] if c == "vong_khong_dong")
    mat = _row(script, vong=[{"mo": "ai giữ con đường", "dong": "thuế quá cảnh năm nay"}])
    assert "vong_khong_dong" in codes(LL.lint(mat))
    dong = _row(script, vong=[{"mo": "vì sao đứng lại", "dong": "Đài Loan cắt viện trợ"}])
    assert "vong_khong_dong" not in codes(LL.lint(dong))
    assert "vong_khong_dong" not in codes(LL.lint(_row(script)))


def test_fs_ten_con_vat_va_nhieu_chi_la_loi():
    lines = ["Nếu bạn tuổi Chuột thì đừng lo.", "Tý, Sửu, Dần, Mão đều được nhắc."]
    rep = LL.lint(_row(lines, series="fs"))
    errs = {c for lv, c, _ in rep["issues"] if lv == LL.ERROR}
    assert {"ten_con_vat", "nhieu_chi"} <= errs


def test_che_do_dem_nghe_bo_luat_moc():
    lines = ["Video này là một buổi nghe lời Phật dạy trước khi ngủ.", "Hãy thả lỏng đôi vai."] * 40
    c = codes(LL.lint(_row(lines), kind="night"))
    assert not c & {"meta_som", "mo_dau_khong_cu_the", "it_vong_mo", "thieu_rehook", "it_cau_ngan", "chuong_mo_khong_moc"}


def test_cli_strict_va_ban_nhap_txt(tmp_path, capsys):
    ok = tmp_path / "ok.txt"
    ok.write_text("Đêm ấy, một người đàn ông ngồi dưới gốc cây.\n**Chương một**\nÔng ngồi đến sáng.\n", encoding="utf-8")
    assert LL.main([str(ok), "--strict"]) == 0
    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps([{"id": "x", "script": ["Tuổi Tý gồm 1960, 1972, 1984, 1996 và 2008, còn Tý, Sửu, Dần, Mão gặp nhau."]},
                               {"id": "y", "script": ["Câu."]}], ensure_ascii=False), encoding="utf-8")
    assert LL.main([str(bad), "--only", "x", "--strict"]) == 1
    out = capsys.readouterr().out
    assert "nhieu_chi" in out and "cau_dai" not in out and re.search(r"== x ·", out)
    with pytest.raises(SystemExit):
        LL.main([str(bad)])  # nhiều mục mà không --only


def test_thoi_gian_that_neu_co_segments(tmp_path):
    plan = tmp_path / "plan.json"
    plan.write_text(json.dumps([{"id": "z", "script": ["Câu một.", "Câu hai."]}]), encoding="utf-8")
    (tmp_path / "out").mkdir()
    (tmp_path / "out" / "z.json").write_text(json.dumps({"segments": [{"start": 0, "end": 2}, {"start": 2.5, "end": 100}]}),
                                             encoding="utf-8")
    rep = LL.lint(LL.load_row(plan, "z"), plan)
    assert rep["stats"]["thời gian"].startswith("giây thật") and rep["stats"]["phút"] == round(100 / 60, 1)


# ---------------------------------------------------------------- khuôn nhân vật (format nhan_vat)


@pytest.mark.parametrize("sent,nums", [
    ("Vì sao ông đi, lời đáp ở chương sáu?", [6]),
    ("Lời đáp ở chương mười hai?", [12]),
    ("Lời đáp ở chương 6?", [6]),
    ("Lời đáp ở chương mười?", [10]),
    ("Lời đáp ở chương hai mươi?", [20]),
    ("Lời đáp ở chương mười lăm?", [15]),
    ("Chương mười hai hay chương 4?", [12, 4]),
    ("Để chương sau mới nói.", []),
    ("Chương II mới kể.", []),
])
def test_doc_so_chuong_trong_cau(sent, nums):
    assert LL.chapter_refs(sent) == nums


def _pad_tokens(lines, target):
    have = sum(LL.tokens(x) for x in lines)
    if have > target:
        raise AssertionError(f"khung đã {have} token, lớn hơn đích {target}")
    if have < target:
        lines.append("đi " * (target - have))
    return lines


def _nv_row(*, n=12, tokens=None, name="Đường Tăng", protagonist="Đường Tăng", cold_has_name=True,
            name_until=None, q_lines=None, questions=None, answers=None, format="nhan_vat"):
    who = name if cold_has_name else "một nhà sư"
    lines = [f"Năm sáu trăm hai mươi bảy, tại Trường An, {who} đứng trước cửa ải."]
    if q_lines is None:
        q_lines = [
            "Vì sao ông một mình đi về phía tây, lời đáp ở chương sáu?",
            "Điều gì khiến ông không quay lại, lời đáp ở chương mười hai?",
        ]
    lines.extend(q_lines)
    if name_until is None:
        name_until = n
    for i in range(1, n + 1):
        lines.append(f"**Chặng {i}**")
        lines.append(f"{name} gặp một bước ngoặt mới." if i <= name_until else "Một người khác giữ việc này.")
    if tokens is not None:
        _pad_tokens(lines, tokens)
    row = {"id": "nv", "script": lines}
    if format is not None:
        row["format"] = format
    if protagonist is not None:
        row["protagonist"] = protagonist
    if format == "nhan_vat":
        if questions is None:
            questions = [{"id": "q1", "chapter": 6}, {"id": "q2", "chapter": 12}]
        if answers is None:
            answers = [{"chapter": 6, "answers": ["q1"]}, {"chapter": 12, "answers": ["q2"]}]
    if questions is not None:
        row["questions"] = questions
    if answers is not None:
        row["answers"] = answers
    return row


def _nv(row):
    return LL.lint(row)["issues"]


def test_nhan_vat_du_khuon_khong_bi_bat():
    row = _nv_row(n=12, tokens=5550)
    assert sum(LL.tokens(x) for x in row["script"]) == 5550
    c = codes(LL.lint(row))
    assert not c & {"CAU_HOI_HEN_CHUONG", "SO_CHUONG", "THOI_LUONG", "NHAN_VAT", "so_chuong"}


def test_nhan_vat_16_chuong_khong_ap_dich_12_14_cu():
    """16 thẻ + cold open = 17 chương theo cách đếm cũ. Đích 12–14 không được bật thêm."""
    row = _nv_row(n=16, tokens=5550)
    c = codes(LL.lint(row))
    assert "SO_CHUONG" not in c and "so_chuong" not in c and "THOI_LUONG" not in c


@pytest.mark.parametrize("n", [11, 17])
def test_so_chuong_ngoai_12_16(n):
    rep = LL.lint(_nv_row(n=n, tokens=5550))
    hit = [(lv, m) for lv, c, m in rep["issues"] if c == "SO_CHUONG"]
    assert len(hit) == 1 and hit[0][0] == LL.WARN and hit[0][1].startswith(f"{n} thẻ")
    # 17 thẻ + cold open nằm ngoài đích 12–14 cũ; mã so_chuong không được bật thêm.
    assert "so_chuong" not in codes(rep)


def test_thoi_luong_dung_30_phut_va_thieu_mot_token():
    du = _nv_row(tokens=5550)
    thieu = _nv_row(tokens=5549)
    assert "THOI_LUONG" not in codes(LL.lint(du))
    hit = [(lv, m) for lv, c, m in _nv(thieu) if c == "THOI_LUONG"]
    assert len(hit) == 1 and hit[0][0] == LL.WARN and hit[0][1].startswith("29:")


def test_cau_hoi_hen_chuong_du_va_thieu():
    assert "CAU_HOI_HEN_CHUONG" not in codes(LL.lint(_nv_row()))
    mot = _nv_row(q_lines=["Vì sao ông đi, lời đáp ở chương sáu?", "Ông vẫn đi."],
                  questions=[{"id": "q1", "chapter": 6}],
                  answers=[{"chapter": 6, "answers": ["q1"]}])
    assert any("có 1 câu hỏi" in m for lv, c, m in _nv(mot) if c == "CAU_HOI_HEN_CHUONG")
    khong_hoi = _nv_row(q_lines=["Lời đáp ở chương sáu sẽ đến sau.", "Lời đáp ở chương mười hai sẽ đến sau."])
    assert any("có 0 câu hỏi" in m for lv, c, m in _nv(khong_hoi) if c == "CAU_HOI_HEN_CHUONG")


def test_cau_hoi_sau_90_giay_khong_tinh():
    first = "Tại Trường An, Đường Tăng đứng trước cửa ải."
    lines = [first, "đi " * (278 - LL.tokens(first))]
    lines += [
        "Vì sao ông đi, lời đáp ở chương sáu?",
        "Vì sao ông không quay lại, lời đáp ở chương mười hai?",
    ]
    for i in range(1, 13):
        lines += [f"**Chặng {i}**", "Đường Tăng gặp một bước ngoặt mới."]
    row = {"id": "nv", "format": "nhan_vat", "protagonist": "Đường Tăng", "script": lines,
           "questions": [{"id": "q1", "chapter": 6}, {"id": "q2", "chapter": 12}],
           "answers": [{"chapter": 6, "answers": ["q1"]}, {"chapter": 12, "answers": ["q2"]}]}
    msgs = [m for lv, c, m in _nv(row) if c == "CAU_HOI_HEN_CHUONG"]
    assert any("có 0 câu hỏi" in m for m in msgs)


def test_chuong_hen_khong_ton_tai_va_thieu_loi_dap():
    mat_chuong = _nv_row(
        q_lines=["Vì sao ông đi, lời đáp ở chương sáu?", "Vì sao ông không về, lời đáp ở chương 99?"],
        questions=[{"id": "q1", "chapter": 6}, {"id": "q2", "chapter": 99}],
        answers=[{"chapter": 6, "answers": ["q1"]}, {"chapter": 99, "answers": ["q2"]}])
    assert any("chương 99" in m and "12 thẻ" in m for lv, c, m in _nv(mat_chuong) if c == "CAU_HOI_HEN_CHUONG")
    thieu_id = _nv_row(questions=[{"id": "q1", "chapter": 6}],
                       answers=[{"chapter": 6, "answers": ["q1"]}])
    assert any("chương 12" in m and "questions" in m for lv, c, m in _nv(thieu_id) if c == "CAU_HOI_HEN_CHUONG")
    thieu_dap = _nv_row(answers=[{"chapter": 6, "answers": ["q1"]}, {"chapter": 12, "answers": []}])
    assert any("q2" in m for lv, c, m in _nv(thieu_dap) if c == "CAU_HOI_HEN_CHUONG")
    sai_chuong = _nv_row(answers=[{"chapter": 7, "answers": ["q1"]}, {"chapter": 12, "answers": ["q2"]}])
    assert any("chương 6" in m and "q1" in m for lv, c, m in _nv(sai_chuong) if c == "CAU_HOI_HEN_CHUONG")


@pytest.mark.parametrize("kwargs,expect", [
    ({"protagonist": None}, "thiếu protagonist"),
    ({"protagonist": "  "}, "thiếu protagonist"),
    ({"cold_has_name": False}, "cold open không có tên"),
    ({"name_until": 8}, "8/12"),
    ({"protagonist": "Duong Tang"}, "cold open không có tên"),
])
def test_nhan_vat_truot(kwargs, expect):
    msgs = [m for lv, c, m in _nv(_nv_row(**kwargs)) if c == "NHAN_VAT"]
    assert msgs and any(expect in m for m in msgs)
    assert all(lv == LL.WARN for lv, c, _ in _nv(_nv_row(**kwargs)) if c == "NHAN_VAT")


def test_nhan_vat_du_70_phan_tram():
    assert "NHAN_VAT" not in codes(LL.lint(_nv_row(n=12, name_until=9)))
    assert "NHAN_VAT" not in codes(LL.lint(_nv_row(n=10, name_until=7)))
    assert "NHAN_VAT" in codes(LL.lint(_nv_row(n=10, name_until=6)))
    assert "NHAN_VAT" not in codes(LL.lint(_nv_row(protagonist="đường tăng")))


def test_khong_format_thi_khong_bat_khuon_nhan_vat():
    row = _nv_row(n=3, format=None, protagonist=None, q_lines=["Ông đi."], questions=None, answers=None)
    assert not codes(LL.lint(row)) & {"CAU_HOI_HEN_CHUONG", "SO_CHUONG", "THOI_LUONG", "NHAN_VAT"}


# ---------------------------------------------------------------- Long tra cứu & Tuyển tập (#138)


def _tra_cuu_row(has_early_table=True, table_line=2, promise_at_end=False, fmt="tra_cuu"):
    lines = [
        "Năm 2027, người tuổi Tý bước sang một năm có nhiều chuyển biến quan trọng.",
        "Mời bạn nhìn vào bảng tra cứu tổng hợp mười hai con giáp trên màn hình.",
        "Mỗi con giáp sẽ có một sao chiếu mệnh riêng trong năm nay.",
        "Bạn sinh năm nào thì tìm đúng dòng của mình để xem sao và hạn.",
    ]
    if promise_at_end:
        lines.append("Ở cuối video có bảng tra cứu đầy đủ cho cả gia đình bạn.")
    else:
        lines.append("Những điều này được đúc kết từ kinh nghiệm quan sát của người xưa.")
    for i in range(1, 13):
        lines += [f"**Tuổi thứ {i}**", f"Con giáp thứ {i} có nhiều điều thuận lợi."]
    visuals = {}
    if has_early_table:
        visuals[str(table_line)] = {"type": "ledger", "title": "BẢNG TRA CỨU SAO HẠN"}
    row = {"id": "tc_test", "script": lines, "visuals": visuals}
    if fmt:
        row["format"] = fmt
    return row


def test_tra_cuu_dat():
    row = _tra_cuu_row(has_early_table=True, table_line=2, promise_at_end=False)
    rep = LL.lint(row)
    c_set = codes(rep)
    assert "tra_cuu_bang_muon" not in c_set
    assert "hua_bang_cuoi" not in c_set


def test_tra_cuu_bang_muon():
    # Bảng ở dòng 20 (~100s > 45s)
    row = _tra_cuu_row(has_early_table=True, table_line=20, promise_at_end=False)
    rep = LL.lint(row)
    c_set = codes(rep)
    assert "tra_cuu_bang_muon" in c_set
    assert "hua_bang_cuoi" not in c_set
    err = [m for lv, c, m in rep["issues"] if c == "tra_cuu_bang_muon"][0]
    assert "> 45s" in err


def test_tra_cuu_khong_co_bang():
    row = _tra_cuu_row(has_early_table=False, promise_at_end=False)
    rep = LL.lint(row)
    c_set = codes(rep)
    assert "tra_cuu_bang_muon" in c_set
    err = [m for lv, c, m in rep["issues"] if c == "tra_cuu_bang_muon"][0]
    assert "không có bảng" in err


def test_tra_cuu_hua_bang_cuoi():
    row = _tra_cuu_row(has_early_table=True, table_line=2, promise_at_end=True)
    rep = LL.lint(row)
    c_set = codes(rep)
    assert "hua_bang_cuoi" in c_set
    assert "tra_cuu_bang_muon" not in c_set
    err = [m for lv, c, m in rep["issues"] if c == "hua_bang_cuoi"][0]
    assert "hứa bảng ở cuối" in err


def test_tra_cuu_khong_chay_khi_khong_khai_format():
    row = _tra_cuu_row(has_early_table=False, promise_at_end=True, fmt=None)
    rep = LL.lint(row)
    c_set = codes(rep)
    assert "tra_cuu_bang_muon" not in c_set
    assert "hua_bang_cuoi" not in c_set


@pytest.mark.parametrize("extra_lines", [
    ["Cuối video mình chiếu bảng tóm tắt."],
    ["Ở cuối video mình đưa bảng."],
    ["Bảng tra cứu. Mình để nó ở cuối video."],
    ["Bảng tra cứu.", "Mình để nó ở cuối video."],
    ["chiếu bảng ở cuối video"],
    ["đưa bảng ở cuối video"],
    ["Năm nay chưa có gì lạ, cuối video mình chiếu bảng tóm tắt."],
])
def test_tra_cuu_hua_bang_cuoi_cac_mau_cau_moi(extra_lines):
    row = _tra_cuu_row(has_early_table=True, table_line=2, promise_at_end=False)
    row["script"] = row["script"][:4] + extra_lines + row["script"][4:]
    rep = LL.lint(row)
    c_set = codes(rep)
    assert "hua_bang_cuoi" in c_set
    assert "tra_cuu_bang_muon" not in c_set


@pytest.mark.parametrize("extra_lines", [
    ["Người sinh ở cuối năm hãy tìm đúng dòng trên bảng tra cứu."],
    ["Cuối video mình trả lời câu hỏi này, còn bảng tra cứu thì bạn xem ngay bây giờ."],
    ["Bảng tóm tắt ở ngay đây, không phải ở cuối video."],
    ["không phải ở cuối video"],
    ["Mình không hề để bảng ở cuối video."],
    ["Mời bạn xem bảng tra cứu mười hai con giáp.", "Cuối video mình sẽ nói tuổi nào nên thận trọng nhất."],
    ["Bảng tra cứu nằm ở đây, cuối video mình để bạn tự đối chiếu."],
    ["Bạn cứ xem bảng tra cứu ngay từ đầu đến cuối video cho chắc."],
    ["Phần cuối bài viết có nhắc bảng tra cứu này."],
])
def test_tra_cuu_khong_hua_bang_cuoi_cac_mau_phu_dinh_va_vong_mo(extra_lines):
    row = _tra_cuu_row(has_early_table=True, table_line=2, promise_at_end=False)
    row["script"] = row["script"][:4] + extra_lines + row["script"][4:]
    rep = LL.lint(row)
    c_set = codes(rep)
    assert "hua_bang_cuoi" not in c_set
    assert "tra_cuu_bang_muon" not in c_set


def test_tra_cuu_phu_dinh_khong_phai_o_cuoi_video_dat():
    row = _tra_cuu_row(has_early_table=True, table_line=2, promise_at_end=False)
    row["script"].insert(2, "Bảng tóm tắt ở ngay đây, không phải ở cuối video.")
    rep = LL.lint(row)
    c_set = codes(rep)
    assert "hua_bang_cuoi" not in c_set
    assert "tra_cuu_bang_muon" not in c_set


def test_tra_cuu_uu_tien_khoa_hop_le_truoc_at_line():
    # Khóa '2' hợp lệ (< len(script)) -> lấy dòng 2 (< 45s), dù 'at': 40
    line15 = "Năm 2027 người sinh năm này bước sang một chặng đường mới có nhiều điều."
    row = {"id": "tc_key_prior", "format": "tra_cuu", "script": [line15] * 45, "visuals": {"2": {"type": "lookup", "at": 40}}}
    rep = LL.lint(row)
    c_set = codes(rep)
    assert "tra_cuu_bang_muon" not in c_set


@pytest.mark.parametrize("visuals", [
    {"999": {"type": "ledger"}, "40": {"type": "lookup"}},
    {"999": {"type": "lookup", "at": 40}},
    {"999": {"type": "lookup", "rows": [{"at": 40, "cells": ["1984", "Giáp Tý"]}]}},
])
def test_tra_cuu_khoa_visual_ngoai_kich_ban_lay_giay_that_dong_40(visuals):
    # 15 token mỗi dòng -> dòng 40 bắt đầu ở 39 * 15 / (185/60) = 189.7s
    line15 = "Năm 2027 người sinh năm này bước sang một chặng đường mới có nhiều điều."
    assert LL.tokens(line15) == 15
    row = {"id": "tc_999", "format": "tra_cuu", "script": [line15] * 45, "visuals": visuals}
    rep = LL.lint(row)
    c_set = codes(rep)
    assert "tra_cuu_bang_muon" in c_set
    err = [m for lv, c, m in rep["issues"] if c == "tra_cuu_bang_muon"][0]
    assert "dòng 40: 189.7s > 45s" in err


def test_tuyen_tap_dem_tren_song_roi_bai_hoc_thu_nhat_dat():
    # Mở bằng **Đêm trên sông** (giây 2,6) rồi **Bài học thứ nhất** -> phải ĐẠT
    lines = [
        "Đêm ấy bên bờ sông trăng sáng tỏ.",  # 8 token -> 2.6s
        "**Đêm trên sông**",
        "Một người lái đò ngồi bên bếp lửa nghe tiếng nước chảy qua mạn thuyền.",
        "**Bài học thứ nhất**",
        "Người lái đò nhận ra dòng nước không bao giờ đứng yên một chỗ.",
    ]
    row = {"id": "tt_song", "format": "tuyen_tap", "script": lines}
    rep = LL.lint(row)
    c_set = codes(rep)
    assert "tuyen_tap_ly_thuyet_truoc_truyen1" not in c_set
    assert "tuyen_tap_truyen1_muon" not in c_set


def test_tuyen_tap_chuong_thu_nhat_ly_thuyet_ve_nghiep_bi_chan():
    # Mở bằng **Chương thứ nhất: Lý thuyết về nghiệp** rồi truyện thật sau giây 60 -> phải BỊ CHẶN
    filler = "Khái niệm này được giải thích qua nhiều bộ luận cổ xưa của các bậc thầy."
    lines = [
        "Nhiều người thường tự hỏi nghiệp vận hành như thế nào trong đời sống.",
        "**Chương thứ nhất: Lý thuyết về nghiệp**",
    ] + [filler] * 14 + [
        "**Đêm trên sông**",
        "Một người lái đò ngồi bên bếp lửa nghe tiếng nước chảy qua mạn thuyền.",
    ]
    row = {"id": "tt_lt", "format": "tuyen_tap", "script": lines}
    rep = LL.lint(row)
    c_set = codes(rep)
    assert "tuyen_tap_ly_thuyet_truoc_truyen1" in c_set
    assert "tuyen_tap_truyen1_muon" in c_set


def test_tuyen_tap_truyen_thu_nhat_nguon_goc_thang_ly_thuyet_dat():
    # Tiêu đề "Truyện thứ nhất: Nguồn gốc của dòng sông" ở giây 1 -> LUÔN là truyện 1, thắng cả từ khóa lý thuyết ("nguồn gốc")
    lines = [
        "Xưa kia có một dòng sông chảy qua bình nguyên xanh ngát.",
        "**Truyện thứ nhất: Nguồn gốc của dòng sông**",
        "Một người lái đò ngồi bên bếp lửa nghe tiếng nước chảy qua mạn thuyền.",
        "**Truyện thứ hai: Ngọn gió qua rừng**",
        "Người lái đò nhận ra dòng nước không bao giờ đứng yên một chỗ.",
    ]
    row = {"id": "tt_nguon_goc", "format": "tuyen_tap", "script": lines}
    rep = LL.lint(row)
    c_set = codes(rep)
    assert "tuyen_tap_ly_thuyet_truoc_truyen1" not in c_set
    assert "tuyen_tap_truyen1_muon" not in c_set


def test_tuyen_tap_mo_dau_roi_truyen_thu_nhat_sau_60s_bi_chan():
    # **Mở đầu** rồi **Truyện thứ nhất** sau giây 60 -> phải BÁO tuyen_tap_truyen1_muon
    filler = "Khái niệm này được giải thích qua nhiều bộ luận cổ xưa của các bậc thầy."
    lines = [
        "Nhiều người thường tự hỏi nghiệp vận hành như thế nào trong đời sống.",
        "**Mở đầu**",
    ] + [filler] * 14 + [
        "**Truyện thứ nhất**",
        "Một người lái đò ngồi bên bếp lửa nghe tiếng nước chảy qua mạn thuyền.",
    ]
    row = {"id": "tt_mo_dau_muon", "format": "tuyen_tap", "script": lines}
    rep = LL.lint(row)
    c_set = codes(rep)
    assert "tuyen_tap_truyen1_muon" in c_set
    assert "tuyen_tap_ly_thuyet_truoc_truyen1" in c_set


def _tuyen_tap_row(story1_at_sec=10, has_theory_before=False, fmt="tuyen_tap"):
    lines = []
    if has_theory_before:
        lines += [
            "Mở đầu bằng vài suy ngẫm về các câu chuyện xưa.",
            "**Một tập thơ của những người phụ nữ**",
            "Đây là phần dẫn nhập lý thuyết về nguồn gốc các câu chuyện cổ.",
            "Các câu chuyện được lưu truyền qua nhiều thế hệ.",
        ]
    else:
        lines += [
            "Đêm ấy bên bờ sông, một người ngồi xuống nhìn vầng trăng sáng.",
        ]

    if story1_at_sec > 60:
        filler = "Lời kể chuyện bối cảnh đời xưa trôi qua từng dòng một cách chậm rãi đều đặn."
        count = int(story1_at_sec * LL.RATE / LL.tokens(filler)) + 1
        lines.extend([filler] * count)

    lines += [
        "**Truyện thứ nhất: Người lái buôn qua sa mạc**",
        "Có một đoàn buôn gồm năm trăm cỗ xe đi qua vùng cát nóng.",
        "Họ thiếu nước uống giữa trưa hè oi ả.",
        "**Truyện thứ hai: Hai người bạn trong rừng sâu**",
        "Hai người bạn cùng đi qua một cánh rừng rậm rạp.",
    ]
    for i in range(3, 13):
        lines += [f"**Truyện thứ {i}: Câu chuyện tiếp theo**", f"Bài học thứ {i} về lòng kiên trì."]
    row = {"id": "tt_test", "script": lines}
    if fmt:
        row["format"] = fmt
    return row


def test_tuyen_tap_dat():
    row = _tuyen_tap_row(story1_at_sec=10, has_theory_before=False)
    rep = LL.lint(row)
    c_set = codes(rep)
    assert "tuyen_tap_truyen1_muon" not in c_set
    assert "tuyen_tap_ly_thuyet_truoc_truyen1" not in c_set


def test_tuyen_tap_truyen1_muon():
    row = _tuyen_tap_row(story1_at_sec=90, has_theory_before=False)
    rep = LL.lint(row)
    c_set = codes(rep)
    assert "tuyen_tap_truyen1_muon" in c_set
    err = [m for lv, c, m in rep["issues"] if c == "tuyen_tap_truyen1_muon"][0]
    assert "≥ 60s" in err


def test_tuyen_tap_ly_thuyet_truoc_truyen1():
    row = _tuyen_tap_row(story1_at_sec=10, has_theory_before=True)
    rep = LL.lint(row)
    c_set = codes(rep)
    assert "tuyen_tap_ly_thuyet_truoc_truyen1" in c_set
    err = [m for lv, c, m in rep["issues"] if c == "tuyen_tap_ly_thuyet_truoc_truyen1"][0]
    assert "Một tập thơ của những người phụ nữ" in err


def test_tuyen_tap_khong_chay_khi_khong_khai_format():
    row = _tuyen_tap_row(story1_at_sec=90, has_theory_before=True, fmt=None)
    rep = LL.lint(row)
    c_set = codes(rep)
    assert "tuyen_tap_truyen1_muon" not in c_set
    assert "tuyen_tap_ly_thuyet_truoc_truyen1" not in c_set


@pytest.mark.skipif(not PLAN_W42.exists(), reason="plan W42 không có trong máy này")
def test_plan_that_fs_sao_han_2027():
    row = LL.load_row(PLAN_W42, "L_fs_07")
    rep = LL.lint(row, PLAN_W42, format="tra_cuu")
    c_set = codes(rep)
    assert "tra_cuu_bang_muon" in c_set
    assert "hua_bang_cuoi" in c_set
    bang_muon_err = [m for lv, c, m in rep["issues"] if c == "tra_cuu_bang_muon"][0]
    assert "1243" in bang_muon_err or "261.6" in bang_muon_err
    hua_err = [m for lv, c, m in rep["issues"] if c == "hua_bang_cuoi"][0]
    assert "dòng 11" in hua_err


@pytest.mark.skipif(not PLAN_W55.exists(), reason="plan W55 không có trong máy này")
def test_plan_that_bud_tuyen_tap():
    row = LL.load_row(PLAN_W55, "L_bud_19")
    rep = LL.lint(row, PLAN_W55, format="tuyen_tap")
    c_set = codes(rep)
    assert "tuyen_tap_truyen1_muon" in c_set
    assert "tuyen_tap_ly_thuyet_truoc_truyen1" in c_set
    t1_err = [m for lv, c, m in rep["issues"] if c == "tuyen_tap_truyen1_muon"][0]
    assert "175.7" in t1_err
    lt_err = [m for lv, c, m in rep["issues"] if c == "tuyen_tap_ly_thuyet_truoc_truyen1"][0]
    assert "Một tập thơ của những người phụ nữ" in lt_err



def _tuyen_tap_mo_dau(title2: str, filler_n: int = 0) -> dict:
    filler = "Người lái đò ngồi bên bếp lửa nghe tiếng nước chảy qua mạn thuyền cũ."
    lines = ["Đêm ấy bên bờ sông trăng sáng tỏ.", "**Đêm trên sông**", filler]
    lines += [filler] * filler_n
    lines += [title2, "Người lái đò nhận ra dòng nước không bao giờ đứng yên một chỗ."]
    return {"id": "tt_mot", "format": "tuyen_tap", "script": lines}


@pytest.mark.parametrize("title2", [
    "**Chuyện một vị tỳ kheo**",
    "**Câu chuyện một người lái đò**",
    "**Truyện một đêm mưa**",
])
def test_tuyen_tap_mot_la_mao_tu_khong_keo_moc(title2):
    # "một" là mạo từ: tiêu đề sau không thành truyện 1; **Đêm trên sông** vẫn là truyện 1.
    rep = LL.lint(_tuyen_tap_mo_dau(title2, filler_n=25))
    c_set = codes(rep)
    assert "tuyen_tap_ly_thuyet_truoc_truyen1" not in c_set
    assert "tuyen_tap_truyen1_muon" not in c_set


@pytest.mark.parametrize("title", ["**Truyện một**", "**Truyện một: Người lái buôn**", "**Truyện số 1**", "**Truyện thứ 1**"])
def test_tuyen_tap_mot_la_so_van_la_moc(title):
    assert LL.STORY_1_EXPLICIT_RE.search(title)


def test_cau_sao_la_canh_bao():  # #266
    rep = LL.lint(_row(["Bạn có bao giờ tự hỏi vì sao mẹ ngồi đó?", "Giữa dòng đời hối hả, ta quên mất."]))
    assert sum(1 for lv, c, _ in rep["issues"] if lv == LL.WARN and c == "cau_sao") == 2
    assert "cau_sao" not in codes(LL.lint(_row(["Chiếc ghế mẹ ngồi vẫn ở đó?", "Chén trà đã nguội."])))


def test_tinh_tu_cam_xuc_day():  # #266
    dense = ["Nỗi đau đớn xót xa.", "Cô nghẹn ngào thổn thức?", "Lòng quặn thắt."]
    assert "tinh_tu_cam_xuc" in codes(LL.lint(_row(dense)))
    sparse = ["Cô nghẹn ngào?"] + ["Chén trà nguội trên bàn gỗ cũ của mẹ."] * 40
    assert "tinh_tu_cam_xuc" not in codes(LL.lint(_row(sparse)))


def test_ba_cham_nhieu():  # #266
    assert "ba_cham" in codes(LL.lint(_row(["Mẹ đi rồi... con về..."] * 4)))
    assert "ba_cham" not in codes(LL.lint(_row(["Mẹ đi rồi..."] + ["Con về nhà?"] * 30)))


def test_soc_40s_can_cau_hoi_hoac_nghich_ly_som():
    phang = ["Một người đứng trước cổng."] * 40 + ["Vì sao cánh cửa không mở?"]
    assert "soc_40s" in codes(LL.lint(_row(phang)))
    hoi = ["Một người đứng trước cổng.", "Vì sao cánh cửa không mở?"] + ["Anh nhìn ra sân."] * 19
    assert "soc_40s" not in codes(LL.lint(_row(hoi)))
    nghich = ["Ngày đẹp nhất tháng, nhưng lại xung tuổi mình."] + ["Anh nhìn ra sân."] * 20
    assert "soc_40s" not in codes(LL.lint(_row(nghich)))


def test_open_loop_nhan_cau_hen_chuong():
    assert LL.OPEN_LOOP.search("Câu ấy, ta sẽ nghe ở chương ba.")
    assert LL.OPEN_LOOP.search("Lời đáp nằm ở chương 4.")


def test_soc_40s_nghich_ly_muon_van_canh_bao():
    muon = ["Anh nhìn ra sân."] * 40 + ["Ngày đẹp nhất tháng, nhưng lại xung tuổi mình."]
    assert "soc_40s" in codes(LL.lint(_row(muon)))


def test_soc_40s_theo_giay_that(tmp_path):
    lines = ["Một người đứng trước cổng.", "Anh nhìn ra sân.", "Vì sao cánh cửa không mở?"]
    plan = tmp_path / "plan.json"
    plan.write_text(json.dumps([{"id": "z", "script": lines}]), encoding="utf-8")
    (tmp_path / "out").mkdir()
    seg = lambda a, b: {"start": a, "end": b}
    (tmp_path / "out" / "z.json").write_text(json.dumps({"segments": [seg(0, 20), seg(20, 45), seg(45, 50)]}), encoding="utf-8")
    assert "soc_40s" in codes(LL.lint(LL.load_row(plan, "z"), plan))      # câu hỏi bắt đầu giây 45
    (tmp_path / "out" / "z.json").write_text(json.dumps({"segments": [seg(0, 20), seg(20, 35), seg(35, 50)]}), encoding="utf-8")
    assert "soc_40s" not in codes(LL.lint(LL.load_row(plan, "z"), plan))  # câu hỏi bắt đầu giây 35


# ---- PO 15/11: mở đầu bằng hình động + câu sốc, không chữ khoá / thẻ chữ ngay
def _codes_open(row):
    times, _ = LL.timeline(row)
    return [c for c, _m in LL.opening_visual_issues(row, row["script"], times)]


def test_mo_dau_anh_tinh_va_chu_khoa_bi_bao():
    row = {"id": "x", "script": ["Hai tấm **thiệp cưới** nằm trên bàn.", "Cô dâu tuổi Tý."],
           "media": {"1": {"kind": "local", "path": "a.jpg"}}, "visuals": {"2": {"type": "word", "text": "TÝ"}}}
    codes = _codes_open(row)
    assert {"mo_hinh_tinh", "mo_chu_khoa", "mo_the_chu", "mo_cau_soc"} <= set(codes)


def test_mo_dau_clip_va_nghich_ly_khong_bao():
    row = {"id": "x", "script": ["Cùng mệnh Lộ Bàng Thổ, nhưng năm 2027 một người gặp năm tuổi.", "Người kia lại được lục hợp."],
           "media": {"1": {"kind": "local", "path": "open.mp4"}}}
    assert _codes_open(row) == []


def test_mo_dau_pano_hoac_cine_tinh_la_hinh_dong():
    for m in ({"kind": "local", "path": "a.jpg", "pan": {"dir": "ltr"}}, {"kind": "local", "path": "a.jpg", "cine": "push"},
              {"kind": "local", "path": "a.jpg", "layout": "depth"}):
        row = {"id": "x", "script": ["Vì sao người giết cha lại tìm đến Phật?"], "media": {"1": m}}
        assert "mo_hinh_tinh" not in _codes_open(row)


def test_cau_tach_doi_ket_thuc_dau_phay_bi_bao():
    row = {"id": "x", "script": ["Ở đó, Đức Phật đang ngồi,", "cùng một nghìn hai trăm năm mươi vị tăng.", "Bạn nghe được không?"]}
    rep = LL.lint(row)
    assert any(lv == LL.WARN and code == "cau_tron" for lv, code, _ in rep["issues"])


@pytest.mark.parametrize("camera", [{"cine": {"cam": "push_in"}}, {"cine": "push"},
                                    {"camera": {"orbit": True}}])
def test_open40_l01_camera_on_stills_warns_but_old_check_passes(camera):
    row = {"script": ["Vì sao cánh cửa vẫn đóng?", "Anh đứng trước sân."],
           "media": {str(i): {"kind": "local", "path": f"a{i}.jpg", **camera} for i in (1, 2)}}
    rep = LL.lint(row)
    assert "mo_hinh_tinh" not in codes(rep)
    assert {"mo_40s_an_tuong", "mo_cau1_clip_pano"} <= codes(rep)
    assert all(level == LL.WARN for level, code, _ in rep["issues"]
               if code in {"mo_40s_an_tuong", "mo_cau1_clip_pano"})


@pytest.mark.parametrize("media", [{"kind": "local", "path": "open.mp4"},
                                   {"kind": "local", "path": "Open Rock.MOV"},
                                   {"kind": "commons", "ref": "File:Rock.webm"},
                                   {"kind": "pdvideo", "ref": "ia:rock"},
                                   {"kind": "local", "path": "wide.jpg", "pan": {"dir": "ltr"}}])
def test_open40_bud26_clip_or_pano_in_first_line_passes(media):
    row = {"script": ["Vì sao người giết cha lại tìm đến Phật?"], "media": {"1": media}}
    assert not {"mo_40s_an_tuong", "mo_cau1_clip_pano"} & set(_codes_open(row))


@pytest.mark.parametrize("visual", [False, True])
@pytest.mark.parametrize("start,warns", [(20, False), (39.99, False), (40, True), (45, True)])
def test_open40_pano_at_20_seconds_and_window_boundary(visual, start, warns):
    row = {"script": ["Vì sao cánh cửa vẫn đóng?", "Anh đứng trước sân."],
           "media": {"1": {"kind": "local", "path": "a.jpg", "cine": {"cam": "push_in"}}}}
    if visual:
        row["visuals"] = {"2": {"type": "pano"}}
    else:
        row["media"]["2"] = {"kind": "local", "path": "wide.jpg", "pan": {"dir": "ltr"}}
    findings = LL.opening_visual_issues(row, row["script"], [(0, start), (start, start + 10)])
    assert ("mo_40s_an_tuong" in {code for code, _ in findings}) is warns
    assert "mo_cau1_clip_pano" in {code for code, _ in findings}


def test_open40_intrinsic_motion_visual_passes_and_empty_script_is_safe():
    row = {"script": ["Vì sao cánh cửa vẫn đóng?"], "visuals": {"1": {"type": "shadow"}}}
    assert "mo_40s_an_tuong" not in _codes_open(row)
    assert LL.opening_visual_issues({}, [], []) == []


def test_open40_uses_real_timing(tmp_path):
    row = {"id": "open40", "script": ["Vì sao?", "Anh bước đi."],
           "media": {"1": {"kind": "local", "path": "a.jpg", "cine": "push"},
                     "2": {"kind": "local", "path": "walk.mp4"}}}
    plan = tmp_path / "plan.json"
    (tmp_path / "out").mkdir()
    manifest = tmp_path / "out/open40.json"
    for start, warns in [(20, False), (41, True)]:
        manifest.write_text(json.dumps({"segments": [{"start": 0, "end": start},
                                                      {"start": start, "end": start + 10}]}))
        assert ("mo_40s_an_tuong" in codes(LL.lint(row, plan))) is warns


@pytest.mark.parametrize("parallax", [{"layout": "depth"}, {"cine": {"cam": "dolly_parallax"}},
                                      {"cine": {"cam": "push_in", "depth": True}}, {"preset": "parallax"},
                                      {"shots": [{"at": 0, "preset": "parallax"}]}, {"layers": ["fg.png", "bg.png"]}])
def test_open40_depth_parallax_counts_like_pano(parallax):
    """PO 21/11: hiệu ứng chiều sâu đạt như ảnh lia."""
    row = {"script": ["Vì sao cánh cửa vẫn đóng?"], "media": {"1": {"kind": "local", "path": "a.jpg", **parallax}}}
    assert not {"mo_40s_an_tuong", "mo_cau1_clip_pano"} & set(_codes_open(row))


def test_line_text_types_pass_render_gate():
    from library.tools.visual_schema import visual_empty
    for typ in ("ask", "quote", "word"):
        assert visual_empty({"type": typ}) == (False, [])
    assert visual_empty({"type": "timeline"})[0] is True
    assert visual_empty({"type": "napam"})[0] is True


def _long_lines(extra=None, n=80):
    body = ["Chiếc bát gốm nằm yên trên chạn gỗ cũ trong gian bếp nhỏ ấy suốt nhiều năm qua."] * n
    if extra:
        body[10] = extra
    return body


def test_loi_hua_goi_y_khi_thieu_cau_hua():
    rep = LL.lint(_row(_long_lines()))
    assert "loi_hua" in codes(rep)


@pytest.mark.parametrize("line", [
    "Ta sẽ xem điều gì thật sự đang đứng chắn giữa hai người thương nhau.",
    "Câu trả lời cho điều đó sẽ không đến ngay lúc này.",
    "Chúng ta cứ theo giọt nước ấy một đoạn, để nghe người xưa nói gì về tính của nước.",
])
def test_loi_hua_khong_bao_khi_co_cau_hua(line):
    assert "loi_hua" not in codes(LL.lint(_row(_long_lines(line))))


def test_loi_hua_chi_la_goi_y():
    rep = LL.lint(_row(_long_lines()))
    levels = [lv for lv, c, _ in rep["issues"] if c == "loi_hua"]
    assert levels and all(lv == LL.INFO for lv in levels)


@pytest.mark.parametrize("line", [
    "Ông ghé tai vào vách để nghe tiếng động.",
    "Họ sợ hàng xóm sẽ biết chuyện.",
    "Đặt giường hướng đó, bạn sẽ mất ngủ.",
    "Người ta đồn rằng ai đến đây sẽ thấy người cũ.",
    "Cô ngồi một mình bên cửa sổ để nghe tiếng mưa.",
    "Bà ở lại bên giường để nghe ông dặn dò.",
    "Ông hỏi ba lần mà chẳng nhận được câu trả lời nào.",
    "Ở cuối hành trình, vị thương nhân chỉ còn hai bàn tay trắng.",
])
def test_loi_hua_cau_canh_khong_tinh_la_hua(line):
    assert "loi_hua" in codes(LL.lint(_row(_long_lines(line))))


@pytest.mark.parametrize("line", [
    "Ta cùng xem điều gì đang đứng chắn giữa hai người.",
    "Đêm nay ta nghe người xưa nói gì về tính của nước.",
    "Hãy chậm lại một chút để nghe người xưa nói gì về tính của nước.",
    "Chúng ta cùng nhau nhìn lại một ngày rất bình thường.",
    "Câu trả lời cho điều đó sẽ không đến ngay lúc này.",
])
def test_loi_hua_cau_ke_tu_nhien(line):
    assert "loi_hua" not in codes(LL.lint(_row(_long_lines(line))))


def test_loi_hua_sau_cua_so_van_bao_va_nguong_tuy_chinh():
    lines = _long_lines()
    lines[-1] = "Ta sẽ xem điều gì thật sự đang đứng chắn giữa hai người thương nhau."
    assert "loi_hua" in codes(LL.lint(_row(lines)))
    early = _long_lines("Ta sẽ xem điều gì thật sự đang đứng chắn giữa hai người thương nhau.")
    assert "loi_hua" in codes(LL.lint(_row(early, loi_hua_max_s=20)))
    assert "loi_hua" not in codes(LL.lint(_row(early, loi_hua_max_s=None)))


def test_loi_hua_bai_ngan_khong_bao_dem_nghe_van_bao():
    assert "loi_hua" not in codes(LL.lint(_row(_long_lines(n=8))))
    assert "loi_hua" in codes(LL.lint(_row(_long_lines()), kind="night"))


def test_loi_hua_nguong_mac_dinh_la_cold_open_cong_90():
    lines = _long_lines()
    lines[22] = "Ta sẽ xem điều gì thật sự đang đứng chắn giữa hai người thương nhau."
    assert "loi_hua" not in codes(LL.lint(_row(lines)))
    assert "loi_hua" in codes(LL.lint(_row(lines, cold_open_max_s=20)))
