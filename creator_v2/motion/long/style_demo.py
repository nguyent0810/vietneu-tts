"""Sinh composition mẫu #279: 6 cảnh điểm nhấn #258 (woodcut, papercut, oneline, film16, blueprint, pencil).
Không render; Lead render ảnh tĩnh bằng quy trình HyperFrames thường (still/snapshot). Chạy từ creator_v2:
    python motion/long/style_demo.py
Ghi motion/hf/compositions/long/style_demo.html (thư mục git bỏ qua). Mỗi cảnh 6 giây, đặt liền nhau chỉ để chụp mẫu;
Long thật: floor.py chỉ cảnh báo nếu đặt liền nhau hoặc quá 3 cảnh."""
from pathlib import Path
import json
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_long

SCENES = [
    {"type": "woodcut", "text": "BẢN ÁN\nTỬ HÌNH", "motif": "house", "sid": 1},
    {"type": "film16", "kicker": "HỒ SƠ", "title": "NGÀY CUỐI", "sub": "Thư viện tư liệu", "year": 1962, "sid": 2},
    {"type": "blueprint", "scene": "house", "title": "MẶT BẰNG", "sub": "Bản vẽ hiện trường", "sid": 3},
    {"type": "pencil", "scene": "pagoda", "title": "KÝ HOẠ", "sub": "Nét chì tại phiên toà", "sid": 4},
    {"type": "oneline", "items": [{"motif": "lotus"}, {"motif": "mountain"}], "title": "MỘT NÉT", "sid": 5},
    {"type": "papercut", "scene": "pagoda", "time": "night", "text": "ĐÊM CUỐI", "sub": "Cắt giấy", "sid": 6},
]
SEG = 6.0


def main():
    scenes = []
    for i, s in enumerate(SCENES):
        scenes.append({**s, "t0": i * SEG, "t1": (i + 1) * SEG, "at": i * SEG + 0.3, "label": s["type"]})
    t = len(SCENES) * SEG
    case = {"dur": t, "seed": 279, "hud": {"t": "MẪU CẢNH ĐIỂM NHẤN"}, "lines": [], "imgs": {}, "scenes": scenes}
    html = build_long.html_for(True)
    html = html.replace('<script src="{data}"></script>', '<script>window.CASE = ' + json.dumps(case, ensure_ascii=False).replace('</', '<' + chr(92) + '/') + ';</script>')
    html = (html.replace('{fonts}', build_long.variety.fonts_url(None)).replace('{dur}', str(int(t)))
            .replace('{title}', 'Mẫu cảnh điểm nhấn').replace('{videos}', ''))
    target = build_long.HF / 'compositions' / 'long' / 'style_demo.html'
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(html, encoding='utf-8')
    print(target, t)


if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from factory.console import utf8_console
    utf8_console()
    main()
