"""Deterministic, in-memory enhancement of planned Long scenes."""
from collections import Counter
import hashlib
import json
import re

IMAGE_TYPES = {"photo", "print", "split"}
CAMS = ("push_in", "pan", "pull_out", "tilt_up", "dolly")
TRANSITIONS = ("dip_black", "whip", "flash_white")

# Kỷ luật chuyển cảnh v2 (#674 P4): mặc định cắt thẳng, hiệu ứng chỉ khi có lý do và có ngân sách thời gian.
FLASH_GAP = 180.0     # flash_white tối đa 1 lần mỗi 180 s
FX_GAP = 20.0         # light_leak / match_dissolve: cách hiệu ứng trước >= 20 s
SOFT_GAP = 30.0       # dip_black / whip (chuyển mềm thường): cách hiệu ứng trước >= 30 s
SHOCK_PREV = {"slam", "question"}   # cảnh liền trước là câu đỉnh -> cảnh ảnh sau nó được flash
YEAR_RE = re.compile(r"(?<!\d)(1[5-9]\d\d|20\d\d)(?!\d)")
YEAR_KEYS = ("caption", "kin", "head", "title", "date", "year", "day", "sub", "text", "cap", "label", "desc")


def _texts(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, (int, float)) and not isinstance(value, bool):
        yield str(int(value))
    elif isinstance(value, dict):
        for v in value.values():
            yield from _texts(v)
    elif isinstance(value, (list, tuple)):
        for v in value:
            yield from _texts(v)


def scene_years(scene):
    """Các năm (1500-2099) xuất hiện trong chữ của cảnh, theo thứ tự."""
    found = []
    for key in YEAR_KEYS:
        for text in _texts(scene.get(key)):
            found.extend(YEAR_RE.findall(text))
    return found


# Clip B-roll (scene_params chỉ cho cam push_in/pull_out): mặc định = 'video' (lùi nhẹ), push_in = 'video_push' (đẩy vào).
VIDEO_CHOICES = (('video', {}), ('video_push', {'cam': 'push_in'}))


def _hand_set_video(scene):
    return any(k in scene for k in ('cam', 'z0', 'z1'))


def _wide(meta):
    return isinstance(meta, dict) and bool(meta.get("h")) and meta.get("w", 0) / meta["h"] >= 1.25


class Director:
    def __init__(self, topic, total_duration=0, existing_panos=0, pano_duration=0, transitions="v1"):
        # transitions="v1": xoay vòng cũ (giữ nguyên từng byte cho Long cũ); "v2": kỷ luật chuyển cảnh.
        self.transitions = transitions
        self.last_flash = -1e9
        self.last_fx = -1e9
        self.last_year = None
        self.year_shift = False
        self.prev = None
        self.prev_img = None
        self.soft_i = 0
        self.seed = int(hashlib.sha256(topic.encode('utf-8')).hexdigest()[:8], 16)
        self.index = 0
        self.image_index = 0
        self.cam_index = self.seed % len(CAMS)
        self.last_cam = None
        self.last_image_cam = None
        self.panos = existing_panos
        self.pano_duration = pano_duration
        self.total_duration = total_duration
        self.history = []
        self.video_index = 0

    def apply(self, scenes, imgs, offset=0, context='', ambience=()):
        context = (context + ' ' + json.dumps(ambience, ensure_ascii=False)).lower()
        self._imgs = imgs
        for s in scenes:
            typ = s.get('type')
            start = offset + s.get('t0', 0)
            end = offset + s.get('t1', s.get('t0', 0))
            recent = {kind for a, b, kind in self.history if b > start - 120 and a < end}
            if typ in IMAGE_TYPES:
                n = self.image_index
                self.image_index += 1
                meta = imgs.get(s.get('img'), {})
                stops = s.get('stops')
                duration = s.get('t1', 0) - s.get('t0', 0)
                # Conversion requires explicit anchors, valid timing and a compatible photo.
                if (typ == 'photo' and not any(k in s for k in ('frame', 'layout', 'focus', 'circles', 'kin', 'zoom', 'reveal', 'move'))
                    and isinstance(meta, dict) and meta.get('h', 0) and meta.get('w', 0) / meta['h'] >= 2
                    and isinstance(stops, list) and len(stops) >= 2 and 8 <= duration <= 20
                    and self.panos < 6 and self.total_duration and self.pano_duration + duration <= self.total_duration * .25
                    and all(isinstance(x.get('at'), (int, float)) and isinstance(x.get('x'), (int, float)) and 0 <= x['x'] <= 1 for x in stops)
                    and all(a['at'] < b['at'] and abs(b['x']-a['x']) * (1080 * meta['w']/meta['h'] - 1920) <= 180 * (b['at']-a['at']) for a,b in zip(stops, stops[1:]))):
                    s['type'] = typ = 'pano'
                    self.panos += 1
                    self.pano_duration += duration
                if typ == 'photo' and offset + s.get('t0', 0) < 120 and 'frame' not in s and 'layout' not in s:
                    s['frame'] = False
                # 1/3 ảnh đứng yên để nghỉ mắt (đợt 1); chỉ cho chuyển động khi cửa sổ 120 s còn thiếu kiểu.
                if 'cam' not in s and (n % 3 != 2 or len(recent) < 3):
                    choices = ('push_in', 'pull_out') if typ == 'pano' else CAMS
                    cam = choices[self.cam_index % len(choices)]
                    ordered = [choices[(self.cam_index + step) % len(choices)] for step in range(len(choices))]
                    valid = [c for c in ordered if c != self.last_cam and c != self.last_image_cam]
                    if valid:
                        # Ưu tiên kiểu chưa có trong 120 s gần nhất, còn lại giữ vòng xoay đợt 1.
                        cam = next((c for c in valid if c not in recent), valid[0])
                    s['cam'] = cam
                    self.cam_index += 1
                if s.get('cam'):
                    self.last_cam = s['cam']
                    self.last_image_cam = s['cam']
                if 'fx' not in s and n % 7 == self.seed % 7:
                    local = context + ' ' + json.dumps(s, ensure_ascii=False).lower()
                    fx = next((effect for words, effect in [
                        (('mưa', 'rain'), 'rain'), (('nến', 'candle'), 'candle_flicker'),
                        (('tuyết', 'snow'), 'snow_ash'), (('lửa', 'cháy', 'fire'), 'embers'),
                        (('sương', 'mist', 'fog'), 'mist_drift'), (('nắng', 'sunlight'), 'god_rays')]
                        if any(word in local for word in words)), 'dust')
                    s['fx'] = fx
                if 'transition_in' not in s and 'tr' not in s:
                    if self.transitions == 'v2':
                        choice = self._pick_v2(s, typ, start, meta)
                        if choice:
                            s['transition_in'] = choice
                    else:
                        s['transition_in'] = TRANSITIONS[(self.index + self.seed) % len(TRANSITIONS)]
            elif typ in {'kinetic', 'slam', 'question'} and s.get('bg') and 'cam' not in s:
                s['cam'] = 'pan' if self.last_cam == 'push_in' else 'push_in' if self.last_cam == 'pan' else ('push_in', 'pan')[(self.index + self.seed) % 2]
                self.last_cam = s['cam']
            elif typ == 'broll' and s.get('vid') and not _hand_set_video(s):
                # #274: clip B-roll chiếm nhiều cửa sổ; vidbg() đọc s.cam. Xoay vòng mặc định / push_in
                # cho clip chưa ghi tay: mỗi cửa sổ có >= 2 clip đều có cả hai kiểu clip; kiểu thứ ba lấy từ ảnh.
                choice = VIDEO_CHOICES[self.video_index % len(VIDEO_CHOICES)][1]
                self.video_index += 1
                s.update(choice)
            elif s.get('cam'):
                self.last_cam = s['cam']
            kind = motion_kind(s)
            if kind and end > start:
                self.history.append((start, end, kind))
            if self.transitions == 'v2':
                self._track_v2(s, typ, start)
            self.index += 1
        return scenes

    def _pick_v2(self, s, typ, start, meta):
        """Cắt thẳng (None) là mặc định. Trả tên chuyển cảnh khi có lý do và còn ngân sách."""
        gap = start - self.last_fx
        prev = self.prev
        shock = bool(s.get('reveal') or s.get('shock') or (prev and prev.get('type') in SHOCK_PREV))
        ys = scene_years(s)
        shifted = self.year_shift or bool(ys and self.last_year is not None and ys[0] != self.last_year)
        same_layout = bool(prev and self.prev_img is not None and prev.get('type') == typ and prev.get('img') != s.get('img')
                           and prev.get('frame') == s.get('frame') and prev.get('layout') == s.get('layout')
                           and _wide(self.prev_img) == _wide(meta))
        if shock and start - self.last_flash >= FLASH_GAP:
            return 'flash_white'
        if shifted and gap >= FX_GAP:
            return 'light_leak'
        if same_layout and gap >= FX_GAP:
            return 'match_dissolve'
        if gap >= SOFT_GAP:
            self.soft_i += 1
            return ('dip_black', 'whip')[(self.soft_i + self.seed) % 2]
        return None

    def _track_v2(self, s, typ, start):
        ti = s.get('transition_in')
        if ti:
            self.last_fx = start
            if ti == 'flash_white':
                self.last_flash = start
        elif typ == 'chapter' and start > 0:
            self.last_fx = start      # thẻ chương tự có leak vàng
        ys = scene_years(s)
        if ys:
            if self.last_year is not None and ys[-1] != self.last_year and typ not in IMAGE_TYPES:
                self.year_shift = True
            self.last_year = ys[-1]
        if typ in IMAGE_TYPES:
            self.year_shift = False
        self.prev = s
        self.prev_img = (self._imgs.get(s.get('img'), {}) if typ in IMAGE_TYPES else None)


def motion_kind(scene):
    typ = scene.get('type')
    if typ == 'broll' or scene.get('vid'):
        if scene.get('cam') == 'push_in':
            return 'video_push'
        return 'video'
    if typ == 'pano':
        return 'pano'
    if typ in IMAGE_TYPES or (typ in {'kinetic', 'slam', 'question'} and scene.get('bg')):
        return scene.get('cam')
    return None


def window_stats(scenes, duration=None, step=10):
    """Complete 120-second windows at 10-second intervals, using scene overlap."""
    duration = max((s.get('t1', 0) for s in scenes), default=0) if duration is None else duration
    windows = []
    start = 0
    while start + 120 <= duration + 1e-9:
        kinds = {motion_kind(s) for s in scenes
                 if s.get('t0', 0) < start + 120 and s.get('t1', 0) > start}
        kinds.discard(None)
        windows.append((start, len(kinds)))
        start += step
    return {'total': len(windows), 'under_3': sum(n < 3 for _, n in windows)}


def distribution(scenes):
    images = [s for s in scenes if s.get('type') in IMAGE_TYPES | {'pano'}]
    cams = Counter(s['cam'] for s in images if s.get('cam'))
    seq = [s['cam'] for s in images if s.get('cam')]
    run = longest = 0
    last = None
    for cam in seq:
        run = run + 1 if cam == last else 1
        longest = max(run, longest)
        last = cam
    return {'images': len(images), 'cams': dict(cams), 'cam_pct': 100 * sum(cams.values()) / max(1, len(images)),
            'fx_pct': 100 * sum(bool(s.get('fx')) for s in images) / max(1, len(images)),
            'pano_pct': 100 * sum(s.get('type') == 'pano' for s in scenes) / max(1, len(scenes)), 'longest_run': longest,
            'windows': window_stats(scenes)}


def transition_stats(scenes):
    """Đếm chuyển cảnh có hiệu ứng: transition_in của cảnh + leak mặc định của thẻ chương (trừ thẻ đầu)."""
    names = Counter()
    effects = []
    for i, s in enumerate(scenes):
        t0 = s.get('t0', 0)
        if s.get('transition_in'):
            names[s['transition_in']] += 1
            effects.append((t0, s['transition_in']))
        elif s.get('type') == 'chapter' and i > 0:
            names['chapter_leak'] += 1
            effects.append((t0, 'chapter_leak'))
    total = max((s.get('t1', 0) for s in scenes), default=0)
    flashes = [t for t, n in effects if n == 'flash_white']
    return {'scenes': len(scenes), 'seconds': round(total), 'effects': len(effects), 'by_name': dict(names),
            'seconds_per_effect': round(total / len(effects), 1) if effects else None,
            'seconds_per_flash': round(total / len(flashes), 1) if flashes else None,
            'min_flash_gap': round(min((b - a for a, b in zip(flashes, flashes[1:])), default=0), 1)}


def _compare(topic, root):
    """Chạy lại Director v1 và v2 trên các chương đã có data.js; in số liệu trước/sau."""
    base = root / 'output' / 'long' / topic
    chapters = []
    for path in sorted(base.glob('*/data.js')):
        raw = path.read_text(encoding='utf-8').strip()
        chapters.append(json.loads(raw[len('window.CASE = '):-1]))
    total = sum(c['dur'] for c in chapters)
    result = {}
    for mode in ('v1', 'v2'):
        director = Director(topic, total, transitions=mode)
        offset, merged = 0.0, []
        for c in chapters:
            scenes = json.loads(json.dumps(c['scenes']))
            for s in scenes:
                s.pop('transition_in', None)
            director.apply(scenes, c.get('imgs', {}), offset)
            merged.extend({**s, 't0': s['t0'] + offset, 't1': s['t1'] + offset} for s in scenes)
            offset += c['dur']
        result[mode] = transition_stats(merged)
    return result


def main(argv=None):
    import argparse
    from pathlib import Path
    from factory.console import utf8_console
    utf8_console()
    ap = argparse.ArgumentParser(description='So sánh số chuyển cảnh v1 / v2 trên một Long đã dựng (đọc output/long/<topic>/*/data.js).')
    ap.add_argument('topic')
    ap.add_argument('--root', default=str(Path(__file__).resolve().parents[2]))
    args = ap.parse_args(argv)
    print(json.dumps(_compare(args.topic, Path(args.root)), ensure_ascii=False, indent=2))


if __name__ == '__main__':
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    main()
