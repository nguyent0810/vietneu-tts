"""Lõi Short FS nằm trọn trong git: builder không nạp mã lịch hay khung dựng từ output/ (ngoài git)."""
import ast
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
FILES = sorted([*(ROOT / "builders" / "short").glob("*.py"), *(ROOT / "fs_calendar").glob("*.py"), *(ROOT / "shortbuild").rglob("*.py")])
BUILDERS = ["build_fs_tet_0117", "build_fs_tet_som", "build_fs_tet_som2", "build_fs_bang", "build_fs_bang2", "build_fs_bang3",
            "build_fs_nt_t3t4", "build_fs_nt_t3t4_v2", "build_fs_card7_0106", "loat07"]
# Tên trần chỉ có thể tới từ bản ngoài git (output/cl_staging/long, output/cl_staging/grok[/tools]).
NGOAI_GIT = {"amlich", "canchi", "batrach", "tuvi_year", "saohan", "ngaytot", "hoangdao_daily", "hoangdao_indep_check",
             "fs_mau_ngay", "build_fs_dot3_1123", "build_fs_phu_1104"}


def _vi_pham(src: str, trong_fs_calendar: bool = False) -> list[str]:
    out, tree = [], ast.parse(src)
    # biến trỏ vào output/ (vd GROK = ROOT / "output" / "cl_staging" / "grok") cũng tính là đường ngoài git
    bien = {t.id for n in tree.body if isinstance(n, ast.Assign) and "cl_staging" in ast.unparse(n.value)
            for t in n.targets if isinstance(t, ast.Name)}
    for n in ast.walk(tree):
        chen = (isinstance(n, ast.Call) and ast.unparse(n.func).startswith("sys.path.")) or (
            isinstance(n, (ast.Assign, ast.AugAssign)) and "sys.path" in ast.unparse(n.targets[0] if isinstance(n, ast.Assign) else n.target))
        if chen and ("cl_staging" in ast.unparse(n) or bien & {x.id for x in ast.walk(n) if isinstance(x, ast.Name)}):
            out.append(f"dòng {n.lineno}: chèn output/ vào sys.path")
        ten = [a.name for a in n.names] if isinstance(n, ast.Import) else [n.module] if isinstance(n, ast.ImportFrom) and not n.level else []
        if not trong_fs_calendar:       # fs_calendar tự nạp tên trần khi chạy thẳng file, lúc đó thư mục của nó đứng trong sys.path
            out += [f"dòng {n.lineno}: import {t} (dùng fs_calendar / shortbuild.fs_bang)" for t in ten if t in NGOAI_GIT]
    return out


@pytest.mark.parametrize("f", FILES, ids=lambda f: str(f.relative_to(ROOT)))
def test_khong_nap_ma_tu_output(f):
    assert _vi_pham(f.read_text(encoding="utf-8"), f.parent.name == "fs_calendar") == []


@pytest.mark.parametrize("src", [
    'import sys\nsys.path.insert(0, str(ROOT / "output/cl_staging/long"))',
    'import sys\nGROK = ROOT / "output" / "cl_staging" / "grok"\nsys.path[:0] = [str(GROK), str(ROOT)]',
    "import amlich as A",
    "from canchi import CHI",
])
def test_bo_quet_bat_duoc_kieu_cu(src):
    assert _vi_pham(src)


def test_builder_nap_duoc_va_khong_cham_ma_ngoai_git():
    """Nạp mọi builder FS trong tiến trình riêng: chạy được từ bản sạch; trên máy có output/ thì không module nào tới từ đó."""
    code = f"""
import importlib, json, sys
sys.path[:0] = [{str(ROOT)!r}, {str(ROOT / 'builders' / 'short')!r}]
m = {{n: importlib.import_module(n) for n in {BUILDERS!r}}}
m["build_fs_bang3"]._render_long(); m["build_fs_nt_t3t4_v2"]._render_9s()   # vá hằng số trên mã nguồn render_one
print("KQ" + json.dumps({{"file": sorted(f for x in list(sys.modules.values()) if (f := getattr(x, "__file__", None))), "path": sys.path}}))
"""
    r = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True, timeout=300)
    assert r.returncode == 0, r.stderr[-3000:]
    kq = json.loads(r.stdout.split("KQ", 1)[1])
    ngoai = str(ROOT / "output")
    assert [f for f in kq["file"] if f.startswith(ngoai)] == []
    assert [p for p in kq["path"] if p.startswith(ngoai)] == []
    assert str(ROOT / "shortbuild" / "fs_bang.py") in kq["file"]


def test_moi_thuoc_tinh_builder_goi_deu_co_trong_loi():
    """Builder gọi `B.<tên>` (B = shortbuild.fs_bang): tên phải có thật. Bắt cả đường chỉ chạy lúc render (B.measure_lufs...)."""
    from shortbuild import fs_bang
    gan = {"HTML_BUILDERS", "RENDER_DIR", "ROOT_RENDER_DIR", "PLAN_FILE", "BATCH"}
    thieu = []
    for ten in BUILDERS:
        src = (ROOT / "builders" / "short" / f"{ten}.py").read_text(encoding="utf-8")
        for n in ast.walk(ast.parse(src)):
            if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and n.value.id == "B" and n.attr not in gan and not hasattr(fs_bang, n.attr):
                thieu.append(f"{ten}:{n.lineno} B.{n.attr}")
    assert thieu == []


MAU_HTML = """
import datetime as dt, importlib, sys
sys.path[:0] = [%r, %r]
segs = lambda ds: [{"start": .1 + i * 3, "end": 3 + i * 3, "text": x} for i, x in enumerate(ds)]
def thu(m, it):
    h = m.B.HTML_BUILDERS[it["style"]](it, 12.5, segs(it["display_script"]))
    assert it["display_script"][0] in h, (it["id"], it["style"])
    assert "@font-face" in h or it["style"] in ("ledger", "yeartable"), (it["id"], it["style"])     # hai kiểu này theo khuôn review_yeartable.html
    print("DAT", it["style"])
for ten in ("build_fs_tet_0117", "build_fs_tet_som", "build_fs_tet_som2"):
    m = importlib.import_module(ten)
    for it in {x["style"]: x for x in m.build_all()}.values():
        thu(m, it)
cau = ["Tháng này, hai tuổi thuận.", "Dừng hình, xem tuổi nhà mình nhé."]
chung = {"title": "Bài mẫu", "script": cau, "display_script": cau, "title_main": "THÁNG MẪU", "title_gold": "2 TUỔI", "kicker": "MẪU", "subfoot_text": "MẪU"}
G = importlib.import_module("build_fs_bang")
hang = [{"chi": c, "why": "tam hợp", "years": G.years(c)} for c in ("Dần", "Tuất")]
it = G.B._base("mau_bang", "", "", "bang_khoi", "navy", "tuoi", 0, blocks=[{"lab": "THUẬN", "cls": "hop", "rows": hang}], **{k: chung[k] for k in ("kicker", "title_main", "title_gold", "subfoot_text")})
thu(G, {**it, **chung, "orn": "giua"})
M = importlib.import_module("build_fs_bang2")
it = M.B._base("mau_bang2", "", "", "b2_hopxung", "ivory", "tuoi", 0, bang={c: {"tam hợp": ["Tý", "Thìn"], "lục hợp": ["Tỵ"], "xung": ["Dần"], "hại": ["Hợi"]} for c in M.CHI})
thu(M, {**it, **chung, "nen": "laban", "anim": "xoe"})
V = importlib.import_module("build_fs_nt_t3t4_v2")
V.art = lambda *a, **k: ""          # tranh nền nằm ngoài git
V.B.HTML_BUILDERS["nt_v2"] = V.html
x = next(i for i in V.V1.build()[1] if i["id"] == "fs_bang3_17")
thu(V, {**x, "style": "nt_v2", "display_script": V.SKIN[x["id"]]["shown"]})
"""


def test_dung_html_bai_mau_tu_ban_sach():
    """Mỗi builder dựng được HTML thật cho bài mẫu, không cần dữ liệu trong output/."""
    r = subprocess.run([sys.executable, "-c", MAU_HTML % (str(ROOT), str(ROOT / "builders" / "short"))], cwd=ROOT, capture_output=True, text=True, timeout=600)
    assert r.returncode == 0, r.stderr[-3000:]
    assert {"DAT bang_khoi", "DAT b2_hopxung", "DAT nt_v2", "DAT tet_table"} <= set(r.stdout.splitlines()), r.stdout
