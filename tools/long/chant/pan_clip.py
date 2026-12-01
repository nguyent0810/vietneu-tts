"""tools/long/chant/pan_clip.py <img> <out.mp4> <seg_s> <fps> <smoke_loop.mp4> <title.png>
Lia ngang trái->phải một chiều, đều (smoothstep hai đầu), dịch lẻ điểm ảnh bằng OpenCV: zoompan/crop nguyên
điểm ảnh của ffmpeg giật từng nấc (PO 01/12). Phủ khói thật (screen ~35%) + lớp chữ đứng yên. Cần opencv-python-headless."""
import os, subprocess, sys
import cv2
import numpy as np

img, out, seg, fps, smoke, title = sys.argv[1], sys.argv[2], float(sys.argv[3]), int(sys.argv[4]), sys.argv[5], sys.argv[6]
W, H = 1920, 1080
SCALE = 1.12                      # ảnh to hơn khung 12% để có chỗ lia
src = cv2.imread(img, cv2.IMREAD_COLOR)
if src is None:
    sys.exit(f"Không đọc được ảnh: {img}")
sw, sh = int(W * SCALE), int(H * SCALE)
src = cv2.resize(src, (sw, sh), interpolation=cv2.INTER_LANCZOS4)
span = sw - W                     # tổng quãng lia (px)
n = int(round(seg * fps))
y0 = (sh - H) / 2.0
ff = subprocess.Popen([
    "ffmpeg", "-loglevel", "error", "-y",
    "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(fps), "-i", "-",
    "-stream_loop", "-1", "-i", smoke, "-loop", "1", "-i", title,
    "-filter_complex",
    f"[1:v]scale={W}:{H},fps={fps},format=gbrp,colorchannelmixer=rr=0.95:gg=0.9:bb=0.82[s];"
    f"[0:v]format=gbrp[b];[b][s]blend=all_mode=screen:all_opacity=0.35,format=yuv420p[bs];"
    f"[2:v]format=rgba[t];[bs][t]overlay=0:0:format=auto,format=yuv420p[v]",
    "-map", "[v]", "-frames:v", str(n), "-c:v", "libx264", "-preset", "medium", "-crf", os.environ.get("CRF", "20"), "-r", str(fps), out],
    stdin=subprocess.PIPE)
try:
    for i in range(n):
        # đi đều + êm hai đầu (smoothstep) -> không giật khi bắt đầu/kết thúc
        u = i / max(1, n - 1)
        u = u * u * (3 - 2 * u)
        x0 = span * u
        M = np.float32([[1, 0, -x0], [0, 1, -y0]])
        frame = cv2.warpAffine(src, M, (W, H), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT)
        ff.stdin.write(frame.tobytes())
except BrokenPipeError:  # ffmpeg thoát sớm (vd --smoke hỏng): lấy mã lỗi của nó bên dưới
    pass
finally:
    try:
        ff.stdin.close()
    except BrokenPipeError:
        pass
ff.wait()
sys.exit(ff.returncode)
