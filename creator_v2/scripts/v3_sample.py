"""Chuẩn bị chương mẫu so sánh cinematic v3 với bản gốc (#674): tạo hai topic tạm từ một topic có sẵn, KHÔNG ghi đè output của topic nguồn.

  python scripts/v3_sample.py prepare golden        # tạo data/long/golden-v3test (cinematic v3) và golden-v1test (v1, đối chứng)
  python scripts/v3_sample.py clone-media golden    # sau khi golden-v3test có giọng/ảnh: chép sang golden-v1test để hai bản cùng giọng, cùng ảnh
Hai bản chỉ khác khoá spec "cinematic". In ra các lệnh dựng (Lead chạy tay, một chương một lần).
"""
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CHAPTER = "ch03"


def main(argv):
    if len(argv) < 3 or argv[1] not in ("prepare", "clone-media"):
        raise SystemExit(__doc__)
    src = argv[2]
    data, out = ROOT / "data" / "long", ROOT / "output" / "long"
    if argv[1] == "prepare":
        for suffix, mode in (("v3test", "v3"), ("v1test", "v1")):
            dst = data / f"{src}-{suffix}"
            if dst.exists():
                raise SystemExit(f"{dst.name} đã có, xoá tay nếu muốn tạo lại")
            shutil.copytree(data / src, dst)
            spec = json.loads((dst / "spec.json").read_text(encoding="utf-8"))
            spec.update(cinematic=mode, transitions="v2")   # cùng chuyển cảnh v2: chỉ khác cinematic
            spec.pop("approved", None)
            (dst / "spec.json").write_text(json.dumps(spec, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"""Đã tạo {src}-v3test và {src}-v1test (output của {src} không bị đụng). Các lệnh (chạy từ creator_v2/, từng bước một):
  python motion/long/build_long.py {src}-v3test takes 3 && python motion/long/stt_takes.py {src}-v3test && python motion/long/build_long.py {src}-v3test pick && python motion/long/build_long.py {src}-v3test tts
  python scripts/v3_sample.py clone-media {src}
  python motion/long/build_long.py {src}-v3test html {CHAPTER} && python motion/long/build_long.py {src}-v3test render {CHAPTER} --draft
  python motion/long/build_long.py {src}-v1test html {CHAPTER} && python motion/long/build_long.py {src}-v1test render {CHAPTER} --draft
(so sánh khung: output/long/{src}-v3test/{CHAPTER} với output/long/{src}-v1test/{CHAPTER}; bản v3 in dòng "cinematic v3 {CHAPTER}: {{...}} " ở bước html)""")
    else:
        a, b = out / f"{src}-v3test", out / f"{src}-v1test"
        if not a.is_dir():
            raise SystemExit(f"chưa có {a.name}: chạy tts cho nó trước")
        for item in a.iterdir():
            if item.name in ("depth", "cinematic.mode", "final.mp4") or item.suffix == ".key":
                continue
            target = b / item.name
            if item.is_dir():
                shutil.copytree(item, target, dirs_exist_ok=True, ignore=shutil.ignore_patterns("*.mp4", "silent.key", "data.js"))
            else:
                b.mkdir(parents=True, exist_ok=True)
                shutil.copy2(item, target)
        print("đã chép media sang", b.name)


if __name__ == "__main__":
    main(sys.argv)
