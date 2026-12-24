"""Chuyển văn xuôi thành script V2, giữ nguyên lời kể.

    python scripts/prose_to_script.py prose.md script.md [--overwrite] [--no-backup]

Chuyển + chạy cổng TRONG BỘ NHỚ trước; chỉ ghi file đích khi qua cổng (ghi nguyên tử). File đích đã có và khác kết
quả (script.md đã sửa tay: `‖`, `{beat: …}`, câu sửa ở vòng soát) thì DỪNG với mã 2, in tóm tắt, đòi --overwrite;
khi đè, bản cũ được giữ ở `<tên>.bak-<giờ>`.
Lời trích `»` nhiều câu: mọi câu của lời trích đều mang `»` và nhãn [TRÍCH DỊCH]/[DIỄN Ý], để cả lời trích đọc bằng
giọng trích.
"""
import argparse
import difflib
import os
import re
import sys
import uuid
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "motion" / "long"))
import script_lines

CHAPTER = re.compile(r"^## CH\d\d · .+$")
# Append the root as in motion/long/floor.py (#076), preserving V2 imports.
_REPO_ROOT = Path(__file__).resolve().parents[2]
if str(_REPO_ROOT) not in sys.path:
    sys.path.append(str(_REPO_ROOT))
from tools.prose_split import PDSplitter, split_sentences


def convert(md):
    lines = md.splitlines(keepends=True)
    out, paragraph = [], []
    in_chapter = False
    splitter = PDSplitter()

    def flush(quote=False):
        if not paragraph:
            return
        text = ' '.join(x.strip() for x in paragraph)
        paragraph.clear()
        pairs = splitter.feed(text)
        if quote:
            pairs = quote_sentences(pairs)
        for sent, pd in pairs:
            if sent.strip() == '‖' and out:      # `[/PD] ‖`: dấu ngắt dính vào cuối câu trước, không đứng riêng
                prev = out[-1].rstrip('\n')
                m = re.search(r'(\s*\{[^{}]*\})+$', prev)      # script_lines tách dấu cảnh cuối dòng trước `‖`: `‖` phải đứng trước `{pd}`
                head, tail = (prev[:m.start()], m.group()) if m else (prev, '')
                out[-1] = head + ' ‖' + tail + '\n'
                continue
            out.append(sent + (' {pd}' if pd else '') + '\n')

    for raw in lines:
        s = raw.strip()
        if CHAPTER.match(s):
            flush()
            if splitter.pd:
                raise ValueError('Marker PD chưa đóng trước chương mới')
            in_chapter = True
            out.append(raw)
        elif in_chapter and s.startswith('## '):
            flush()
            if splitter.pd:
                raise ValueError('Marker PD chưa đóng trước phần cuối')
            in_chapter = False
            out.append(raw)
        elif not in_chapter:
            out.append(raw)
        elif not s or s == '---':
            flush()
            out.append(raw)
        elif '»' in s:      # một dòng = một lời trích: từ `»` tới hết dòng
            flush()
            paragraph.append(raw)
            flush(quote=True)
        else:
            paragraph.append(raw)
    flush()
    splitter.finish()
    return ''.join(out)


_QUOTE_LABELS = (re.compile(r'\*{0,2}\[DIỄN Ý\]\*{0,2}'), re.compile(r'\[TRÍCH DỊCH\]'))


def _strip_labels(s):
    for rx in _QUOTE_LABELS:
        s = rx.sub('', s)
    return s


def quote_sentences(pairs):
    """Các câu của MỘT dòng lời trích. script_lines chỉ coi là lời trích khi dòng có `»`, và split_sentences gắn nhãn
    vào câu cuối: không sửa thì câu thứ hai trở đi đọc bằng giọng kể và câu đầu mất nhãn TRÍCH DỊCH."""
    whole = ' '.join(s for s, _ in pairs)
    labels = [(rx, m.group()) for rx in _QUOTE_LABELS for m in [rx.search(whole)] if m]
    out, started = [], False
    for sent, pd in pairs:
        if started and out and not re.search(r'\w', _strip_labels(sent)):
            # mảnh chỉ còn nhãn (câu kết bằng `."` hoặc `.` rồi mới tới nhãn): nhãn đã gắn cho mọi câu, không sinh câu rỗng làm TTS lỗi
            if '‖' in sent and not out[-1][0].rstrip().endswith('‖'):
                out[-1] = (out[-1][0].rstrip() + ' ‖', out[-1][1])
            continue
        if '»' in sent:
            started = True
        elif started:
            sent = '» ' + sent
        if started:
            for rx, label in labels:
                if not rx.search(sent):
                    pause = sent.rstrip().endswith('‖')
                    body = sent.rstrip().rstrip('‖').rstrip() if pause else sent.rstrip()
                    sent = f'{body} {label}' + (' ‖' if pause else '')
        out.append((sent, pd))
    return out


def overwrite_summary(old: str, new: str) -> list[str]:
    """Tóm tắt những gì sẽ mất nếu đè file đích đang có."""
    a, b = old.splitlines(), new.splitlines()
    gone = [x for x in difflib.ndiff(a, b) if x.startswith('- ')]
    added = sum(1 for x in difflib.ndiff(a, b) if x.startswith('+ '))
    marked = [x[2:] for x in gone if '‖' in x or re.search(r'\{[^{}]+\}', x)]
    rows = [f'{len(gone)} dòng của file đang có sẽ mất hoặc đổi, {added} dòng mới']
    if marked:
        rows.append(f'{len(marked)} dòng có `‖` hoặc dấu cảnh `{{…}}` sẽ mất:')
        rows += [f'  - {x[:140]}' for x in marked[:12]]
        if len(marked) > 12:
            rows.append(f'  … và {len(marked) - 12} dòng khác')
    else:
        rows += [f'  - {x[2:][:140]}' for x in gone[:8]]
    return rows


def write_output(path: Path, result: str, overwrite=False, backup=True) -> str:
    """'written' | 'unchanged'. File đích khác kết quả mà chưa có overwrite -> SystemExit(2), không ghi gì."""
    if path.exists():
        old = path.read_text(encoding='utf-8')      # chế độ văn bản: CRLF trên đĩa không bị coi là khác
        if old == result:
            return 'unchanged'
        if not overwrite:
            print(f'KHÔNG GHI {path}: file đã có và khác kết quả chuyển (đã sửa tay sau lần chuyển trước?)')
            for row in overwrite_summary(old, result):
                print(' ', row)
            print('Chép các chỉnh ấy vào văn xuôi nguồn, hoặc chạy lại với --overwrite (bản cũ được giữ ở .bak-<giờ>).')
            raise SystemExit(2)
        if backup:
            bak = path.with_name(f'{path.name}.bak-{datetime.now():%Y%m%d-%H%M%S}')
            bak.write_bytes(path.read_bytes())
            print(f'bản cũ: {bak}')
    tmp = path.with_name(f'.{path.stem}-{uuid.uuid4().hex[:8]}{path.suffix}')
    try:
        tmp.write_text(result, encoding='utf-8')
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)
    return 'written'


def parse_chapters(md):
    # Parser V2 dừng ở Ghi chú; những tiêu đề cuối khác cũng không phải lời đọc.
    lines = md.splitlines(keepends=True)
    started = False
    for index, line in enumerate(lines):
        if CHAPTER.match(line.strip()):
            started = True
        elif started and line.strip().startswith('## '):
            return script_lines.parse(''.join(lines[:index]))
    return script_lines.parse(md)


def main(argv=None):
    from factory.console import utf8_console
    utf8_console()
    ap = argparse.ArgumentParser()
    ap.add_argument('input', type=Path)
    ap.add_argument('output', type=Path)
    ap.add_argument('--overwrite', action='store_true', help='đè file đích dù nó khác kết quả (giữ bản cũ ở .bak-<giờ>)')
    ap.add_argument('--no-backup', action='store_true', help='với --overwrite: không giữ .bak (file kiểm tạm)')
    args = ap.parse_args(argv)
    result = convert(args.input.read_text(encoding='utf-8'))
    chs = parse_chapters(result)      # cổng chạy trên chuỗi trong bộ nhớ: hỏng thì file đích còn nguyên
    if not chs:
        raise SystemExit('Không tìm thấy chương CHNN')
    quote_errors, quote_warnings = script_lines.quote_problems(chs)
    errors = quote_errors + (script_lines.gate(chs) if all(ch['lines'] for ch in chs) else [])
    for note in quote_warnings:
        print('CẢNH BÁO:', note)
    longest = ('', 0)
    count = 0
    for ch in chs:
        texts = [x if isinstance(x, str) else x['t'] for x in ch['lines']]
        count += len(texts)
        print(f"{ch['name']}: {len(texts)} câu, {sum(len(t.split()) for t in texts)} tiếng")
        for t in texts:
            if len(t.split()) > longest[1]:
                longest = (t, len(t.split()))
    print(f"Tổng: {count} câu; câu dài nhất {longest[1]} tiếng: {longest[0]}")
    for error in errors:
        print('LỖI:', error)
    if errors:
        print(f'KHÔNG GHI {args.output}: chưa qua cổng (file đích giữ nguyên)')
        raise SystemExit(1)
    state = write_output(args.output, result, overwrite=args.overwrite, backup=not args.no_backup)
    print(f"{args.output}: {'không đổi' if state == 'unchanged' else 'đã ghi'}")


if __name__ == '__main__':
    main()
