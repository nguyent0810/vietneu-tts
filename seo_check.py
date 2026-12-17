"""Pre-upload SEO checks for local long/short plan JSON files.

This is a proposal checker only. It does not call YouTube or mutate upload plans.
"""
from __future__ import annotations

import argparse
import json
import re
import unicodedata
from functools import lru_cache
from pathlib import Path
from typing import Any

AD_TERMS = Path(__file__).resolve().parent / "library" / "ad_friendly_terms.json"
THUMB_TEXT_KEYS = ("thumb_text", "thumbnail_text", "kicker", "badge")   # chữ in trên thumbnail trong plan


def _rows(value: Any) -> list[dict[str, Any]]:
    if isinstance(value, list):
        return [x for x in value if isinstance(x, dict)]
    if isinstance(value, dict):
        if isinstance(value.get("videos"), list):
            return _rows(value["videos"])
        if isinstance(value.get("rows"), list):
            return _rows(value["rows"])
        return [value]
    return []


def _description(row: dict[str, Any]) -> str:
    if isinstance(row.get("description"), str):
        return row["description"]
    seo = row.get("seo") or {}
    parts = []
    parts.extend(seo.get("hook") or [])
    if seo.get("summary"):
        parts.append(seo["summary"])
    if seo.get("chapters"):
        parts.extend(seo["chapters"])
    if seo.get("hashtags"):
        parts.append(seo["hashtags"])
    if row.get("insight"):
        parts.append(row["insight"])
    if row.get("hashtags"):
        parts.append(" ".join(row["hashtags"]))
    return "\n".join(str(x) for x in parts)


def _keyword(row: dict[str, Any]) -> str:
    seo = row.get("seo") or {}
    return str(seo.get("keyword") or row.get("keyword") or row.get("primary_keyword") or "").strip()


def _spoken_first_30(row: dict[str, Any]) -> str:
    script = row.get("script") or []
    # Plan files generally store each sentence as one list item. Three items are
    # an explicit approximation; exact timing is unavailable before rendering.
    return " ".join(str(x) for x in script[:3]) if isinstance(script, list) else str(script)


def _flat(value: Any) -> str:
    if isinstance(value, dict):
        return " | ".join(_flat(v) for v in value.values())
    if isinstance(value, (list, tuple)):
        return " | ".join(_flat(v) for v in value)
    return "" if value is None else str(value)


def _norm_text(text: str) -> str:
    return re.sub(r"\s+", " ", unicodedata.normalize("NFC", text)).casefold()


@lru_cache(maxsize=4)
def _ad_groups(path: str) -> tuple:
    """((mức, mã, mô tả, ((cụm, regex), ...)), ...) từ library/ad_friendly_terms.json. Khớp cụm nguyên vẹn theo ranh giới từ."""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    out = []
    for level, key in (("ERROR", "error"), ("WARN", "warn")):
        for code, group in data[key].items():
            pats = tuple((p, re.compile(r"(?<!\w)" + r"\s+".join(re.escape(w) for w in _norm_text(p).split()) + r"(?!\w)"))
                         for p in group["cum"])
            out.append((level, code, str(group.get("mo_ta") or code), pats))
    return tuple(out)


def ad_lint(fields: dict[str, Any], terms_path: str | Path | None = None) -> list[dict[str, str]]:
    """Soát độ phù hợp quảng cáo (YouTube Help answer/6162278) cho chữ người xem thấy trước khi bấm: tiêu đề, mô tả,
    chữ thumbnail. `fields` = {tên trường: chữ}. ERROR: hứa chữa bệnh / thay điều trị, xổ số - lô đề, tục tĩu, máu me.
    WARN: câu dọa chết chóc, bệnh tật. Danh sách cụm ở library/ad_friendly_terms.json. Thiếu hoặc hỏng file danh sách
    thì báo ERROR AD_TERMS_UNREADABLE: cổng không được lặng lẽ tắt."""
    try:
        groups = _ad_groups(str(terms_path or AD_TERMS))
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        return [{"level": "ERROR", "code": "AD_TERMS_UNREADABLE",
                 "message": f"Không đọc được danh sách cụm từ quảng cáo ({type(exc).__name__}); chưa soát được."}]
    texts = {name: _norm_text(_flat(value)) for name, value in fields.items()}
    issues = []
    for level, code, label, pats in groups:
        hits = list(dict.fromkeys(f"{name}: “{phrase}”" for name, text in texts.items() for phrase, rx in pats
                                  if text and rx.search(text)))
        if hits:
            issues.append({"level": level, "code": code, "message": f"Chữ {label} ({'; '.join(hits[:6])})."})
    return issues


def ad_fields(row: dict[str, Any], description: str | None = None) -> dict[str, Any]:
    """Các trường chữ của một plan row cần soát quảng cáo."""
    return {"tiêu đề": row.get("title"), "mô tả": _description(row) if description is None else description,
            "chữ thumbnail": [row.get(k) for k in THUMB_TEXT_KEYS]}


def ad_block_reason(issues: list[dict[str, str]]) -> str | None:
    """Chuỗi lý do chặn (các mã ERROR) cho uploader Short / VSD; None = không có ERROR."""
    bad = [f"{i['code']}: {i['message']}" for i in issues if i["level"] == "ERROR"]
    return "; ".join(bad) if bad else None


def check_row(row: dict[str, Any], plan_path: str = "") -> list[dict[str, str]]:
    issues: list[dict[str, str]] = []

    def add(level: str, code: str, message: str) -> None:
        issues.append({"level": level, "code": code, "message": message})

    title = str(row.get("title") or "")
    keyword = _keyword(row)
    description = _description(row)
    tags = row.get("tags") or []
    hashtags = re.findall(r"(?<!\w)#[\wÀ-ỹ]+", description)
    hashtags += [str(x) for x in (row.get("hashtags") or []) if str(x).startswith("#")]
    # De-duplicate if hashtags are already included in description.
    hashtags = list(dict.fromkeys(hashtags))
    # Short plans also carry ``dur``. Long plans carry a thumbnail and SEO
    # block, which is a more reliable format discriminator for this repo.
    long_form = bool(row.get("series") in {"bud", "fs"} and ("thumbnail" in row or "seo" in row))
    if len(title) > 60:
        add("WARN", "TITLE_OVER_60", f"Tiêu đề {len(title)} ký tự (>60; 60 chỉ là ngưỡng đề xuất).")
    if not keyword:
        add("WARN", "KEYWORD_MISSING", "Plan chưa khai báo keyword chính; không tự đoán để chấm.")
    else:
        norm_title = " ".join(title.casefold().split())
        norm_kw = " ".join(keyword.casefold().split())
        kw_pos = norm_title.find(norm_kw)
        # keyword phải BẮT ĐẦU trong 4 từ đầu (keyword dài hơn 4 từ, vd "Vía Phật A Di Đà", vẫn đạt khi đứng đầu)
        if not norm_kw or kw_pos < 0 or norm_title[:kw_pos].count(" ") >= 4:
            add("ERROR", "KEYWORD_NOT_EARLY", "Keyword không xuất hiện trong 4 từ đầu tiêu đề.")
        pos = description.casefold().find(keyword.casefold())
        if pos < 0 or pos >= 150:
            add("ERROR", "KEYWORD_NOT_IN_DESCRIPTION", "Keyword thiếu trong 150 ký tự đầu mô tả.")
        if keyword.casefold() not in _spoken_first_30(row).casefold():
            add("WARN", "KEYWORD_NOT_SPOKEN", "Không thấy keyword trong 3 câu đầu (xấp xỉ 30 giây; cần kiểm thời lượng thật).")
    if long_form and not re.search(r"(?m)^\d{1,2}:\d{2}\s+\S", description):
        chapters = (row.get("chapters") or (row.get("seo") or {}).get("chapters") or [])
        if not chapters:
            add("WARN", "CHAPTERS_MISSING", "Long chưa có timestamp chương trong mô tả/plan.")
    if len(hashtags) > 5:
        add("WARN", "HASHTAGS_OVER_5", f"Có {len(hashtags)} hashtag (>5; ngưỡng khuyến nghị).")
    if len(hashtags) > 15:
        add("WARN", "HASHTAGS_OVER_15", f"Có {len(hashtags)} hashtag (>15; ngưỡng biên tập, YouTube bỏ qua hashtag khi quá 60).")
    if len(hashtags) > 60:
        add("ERROR", "HASHTAGS_OVER_60", f"Có {len(hashtags)} hashtag (>60; YouTube bỏ qua toàn bộ hashtag).")
    if len(tags) < 8:
        add("WARN", "TAGS_UNDER_8", f"Có {len(tags)} tag (<8; YouTube nói tag thường là tín hiệu phụ).")
    if keyword and tags and str(tags[0]).casefold() != keyword.casefold():
        add("WARN", "FIRST_TAG_MISMATCH", "Tag đầu không trùng chính xác keyword.")
    if long_form and row.get("thumbnail"):
        thumb = Path(plan_path).parent / str(row["thumbnail"]) if plan_path else Path(str(row["thumbnail"]))
        if not thumb.exists():
            # Common project convention: long plan thumbnails live in ../thumbs.
            if plan_path:
                thumb = Path(plan_path).parent / "thumbs" / str(row["thumbnail"])
        if not thumb.exists():
            add("WARN", "THUMBNAIL_MISSING", f"Không tìm thấy thumbnail cục bộ: {row['thumbnail']}.")
        else:
            try:
                from PIL import Image
                with Image.open(thumb) as im:
                    if im.size != (1280, 720):
                        add("ERROR", "THUMBNAIL_SIZE", f"Thumbnail {im.width}×{im.height}, cần 1280×720.")
                if thumb.stat().st_size > 2 * 1024 * 1024:
                    add("ERROR", "THUMBNAIL_OVER_2MB", f"Thumbnail {thumb.stat().st_size} byte (>2 MiB).")
            except ImportError:
                add("WARN", "THUMBNAIL_UNCHECKED", "Thiếu Pillow; chưa đo được kích thước thumbnail.")
    issues.extend(ad_lint(ad_fields(row)))   # answer/6162278: chữ không hợp quảng cáo ở tiêu đề / mô tả / thumbnail
    return issues


def check_plan(path: str | Path) -> list[dict[str, Any]]:
    path = Path(path)
    data = json.loads(path.read_text(encoding="utf-8"))
    return [{"id": row.get("id"), "title": row.get("title"), "issues": check_row(row, str(path))}
            for row in _rows(data)]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plans", nargs="+", help="Long/short plan JSON paths")
    args = parser.parse_args()
    failed = False
    for plan in args.plans:
        results = check_plan(plan)
        print(f"PLAN {plan}: {len(results)} mục")
        for result in results:
            issues = result["issues"]
            print(f"  {result['id'] or '?'}: " + (", ".join(f"{i['level']} {i['code']}" for i in issues) if issues else "OK"))
            failed |= any(i["level"] == "ERROR" for i in issues)
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
