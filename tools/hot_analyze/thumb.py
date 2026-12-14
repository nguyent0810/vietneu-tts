"""Thumbnail: chữ (OCR), mặt, sáng/tương phản/bão hoà, màu chủ đạo, độ dồn chủ thể, độ đọc được ở cỡ 168x94."""
from __future__ import annotations

from pathlib import Path

from . import vision as V
from .common import Metrics, QuoteBudget, optional_import, sanitize

OCR_WIDTH = 1280            # phóng/thu thumbnail về rộng 1280 trước khi OCR cho ổn định
SMALL = (168, 94)           # cỡ thumbnail trong danh sách gợi ý / tìm kiếm trên điện thoại
SMALL_OCR_SCALE = 4         # phóng lại x4 (bicubic) rồi OCR: chữ còn đọc được sau khi mất chi tiết ở 168 px
KEYS_OCR = ("ocr_word_count", "ocr_words", "text_area_share", "legible_words_168", "legibility_168")


def legible_matches(full_words: list[str], small_words: list[str]) -> int:
    """Số chữ của bản đầy đủ còn đọc lại được ở bản nhỏ (so khớp không phân biệt hoa thường, mỗi chữ nhỏ dùng 1 lần)."""
    pool = [w.casefold() for w in small_words]
    n = 0
    for w in full_words:
        k = w.casefold()
        if k in pool:
            pool.remove(k)
            n += 1
    return n


def analyze(thumb_path: str | None, budget: QuoteBudget | None = None, small_out: Path | None = None) -> dict:
    m = Metrics("thumb")
    budget = budget or QuoteBudget()
    all_keys = KEYS_OCR + ("width", "height", "brightness", "contrast", "saturation", "colorfulness", "warmth",
                           "dominant_colors", "center_edge_share", "face_count", "largest_face_share")
    if not thumb_path or not Path(thumb_path).exists():
        m.null_many(all_keys, "không có thumbnail")
        return m.to_dict()
    try:
        img = V.load_rgb(thumb_path)
    except (V.Unavailable, ValueError) as e:
        m.null_many(all_keys, sanitize(str(e)))
        return m.to_dict()
    h, w = img.shape[:2]
    m.set("width", w, "ảnh gốc yt-dlp tải (bản lớn nhất)")
    m.set("height", h, "ảnh gốc")
    L = V.luma(img)
    m.set("brightness", float(L.mean() / 255), "luma Rec.601 trung bình, 0..1")
    m.set("contrast", float(L.std() / 255), "độ lệch chuẩn luma, 0..~0.5 (RMS contrast)")
    m.set("saturation", float(V.saturation(img).mean()), "S của HSV trung bình, 0..1")
    m.set("colorfulness", V.colorfulness(img), "Hasler-Süsstrunk; >60 rất rực, <15 gần xám")
    m.set("warmth", V.warmth(img), "(R-B)/255 trung bình; >0 ấm")
    m.set("dominant_colors", V.kmeans_colors(img, 3), "k-means k=3 trên 4096 điểm ảnh, seed cố định")
    m.set("center_edge_share", V.center_edge_share(img),
          "năng lượng biên trong ô giữa 25% diện tích / tổng; 0.25 = đều; cao = một chủ thể giữa (thô)",
          "ảnh phẳng không có biên")
    try:
        fs = V.faces(img)
        m.set("face_count", len(fs), "opencv Haar frontalface_default, minSize 5% cạnh ngắn (bỏ sót mặt nghiêng/vẽ)")
        m.set("largest_face_share", max((fw * fh for _, _, fw, fh in fs), default=0) / (w * h),
              "diện tích mặt lớn nhất / diện tích ảnh")
    except V.Unavailable as e:
        m.null_many(["face_count", "largest_face_share"], sanitize(str(e)))
    # OCR
    try:
        sc = OCR_WIDTH / w
        big = V.resize(img, OCR_WIDTH, max(1, int(round(h * sc))), up=sc > 1)
        words = V.ocr_words(big)
        texts = [x["text"] for x in words]
        m.set("ocr_word_count", len(texts), f"tesseract vie+eng psm 11, conf >= {V.OCR_MIN_CONF}, ảnh rộng {OCR_WIDTH}")
        quoted = budget.take(" ".join(texts[:12]), 80)
        m.set("ocr_words", quoted, "tối đa 12 chữ / 80 ký tự đầu (ngân sách trích dẫn)",
              "không đọc được chữ nào" if not texts else "hết ngân sách trích dẫn")
        bh = big.shape[0]
        m.set("text_area_share", V.boxes_area_share([x["box"] for x in words], OCR_WIDTH, bh),
              "hợp các ô chữ OCR / diện tích ảnh (thô: chữ cách điệu OCR không thấy thì không tính)")
        small = V.resize(img, *SMALL)
        if small_out is not None:
            try:
                small_out.parent.mkdir(parents=True, exist_ok=True)
                pil = optional_import("PIL.Image")
                if pil is not None:
                    pil.fromarray(small).save(small_out)
            except Exception:  # noqa: BLE001 — ảnh nhỏ chỉ để người xem, lỗi không ảnh hưởng số đo
                pass
        up = V.resize(small, SMALL[0] * SMALL_OCR_SCALE, SMALL[1] * SMALL_OCR_SCALE, up=True)
        small_words = [x["text"] for x in V.ocr_words(up)]
        leg = legible_matches(texts, small_words)
        m.set("legible_words_168", leg, f"chữ của bản đầy đủ còn OCR lại được sau khi thu về {SMALL[0]}x{SMALL[1]} "
                                        f"rồi phóng x{SMALL_OCR_SCALE} bicubic (gần đúng mắt người trên điện thoại)")
        m.set("legibility_168", (leg / len(texts)) if texts else None, "legible_words_168 / ocr_word_count",
              "thumbnail không có chữ OCR đọc được")
    except V.Unavailable as e:
        m.null_many(KEYS_OCR, sanitize(str(e)))
    return m.to_dict()
