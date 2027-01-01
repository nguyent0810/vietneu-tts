// Sân khấu chung: một canvas 1080x1920 (chương của Long: 1920x1080), mọi thứ là hàm thuần của t. Cảnh xuất ra {theme, init(st)->draw(t)}.
const NGANG = new URLSearchParams(globalThis.location?.search).has("ngang");      // capture.py mở trang với ?ngang khi timing.json ghi kho: ngang
export const W = NGANG ? 1920 : 1080, H = NGANG ? 1080 : 1920;
const CHU_MAX = NGANG ? 1720 : 940;                          // bề rộng tối đa của một dòng chữ căn giữa
const CAP = NGANG ? { y: 950, x: 960, size: 50, max: 1360, dai: 52 } : { y: 1440, x: 500, size: 58, max: 780, dai: 30 };   // phụ đề; dai = ký tự một cụm
export const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
export const lerp = (a, b, k) => a + (b - a) * k;
export const lin = (a, b, t) => clamp((t - a) / (b - a || 1e-6));
export const smooth = (a, b, t) => { const k = lin(a, b, t); return k * k * (3 - 2 * k); };
export const io = (a, b, t) => { const k = lin(a, b, t); return k < .5 ? 4 * k * k * k : 1 - (-2 * k + 2) ** 3 / 2; };
export const outBack = (a, b, t, s = 1.4) => { const k = lin(a, b, t) - 1; return 1 + (s + 1) * k ** 3 + s * k * k; };
export const outCubic = (a, b, t) => 1 - (1 - lin(a, b, t)) ** 3;
export const pulse = (a, b, t, f = .35) => smooth(a, a + f, t) * (1 - smooth(b - f, b, t));   // hiện rồi tắt trong [a,b]
export function rng(seed) { let s = seed >>> 0; return () => { s = (s + 0x6D2B79F5) >>> 0; let x = Math.imul(s ^ s >>> 15, 1 | s); x = x + Math.imul(x ^ x >>> 7, 61 | x) ^ x; return ((x ^ x >>> 14) >>> 0) / 4294967296; }; }
const h2 = (x, y) => { const s = Math.sin(x * 127.1 + y * 311.7) * 43758.5453; return s - Math.floor(s); };
export function noise(x, y) { const i = Math.floor(x), j = Math.floor(y), f = x - i, g = y - j, u = f * f * (3 - 2 * f), v = g * g * (3 - 2 * g); return lerp(lerp(h2(i, j), h2(i + 1, j), u), lerp(h2(i, j + 1), h2(i + 1, j + 1), u), v); }
export const fbm = (x, y, n = 4) => { let a = .5, s = 0; for (let i = 0; i < n; i++) { s += a * noise(x, y); x = x * 2.03 + 17; y = y * 2.03 + 9; a *= .5; } return s; };

// Đường máy quay: [[t, pos[3], look[3], fov], ...]; giữ hai khung liền nhau giống nhau = máy đứng yên.
// Nhảy cảnh: đặt hai khung có cùng t.
export function camAt(keys, t) {
  let i = 0; while (i < keys.length - 1 && t >= keys[i + 1][0]) i++;
  const a = keys[i], b = keys[Math.min(i + 1, keys.length - 1)], k = b === a ? 0 : (x => x * x * (3 - 2 * x))(lin(a[0], b[0], t));
  const mix = (p, q) => p.map((v, n) => lerp(v, q[n], k));
  return { pos: mix(a[1], b[1]), look: mix(a[2], b[2]), fov: lerp(a[3], b[3], k) };
}
export const mk = (w, h) => { const c = document.createElement("canvas"); c.width = w; c.height = h; return c; };

export class Stage {
  constructor(timing, faces) { this.tm = timing; this.dur = timing.duration; this.cv = mk(W, H); document.body.append(this.cv); this.g = this.cv.getContext("2d", { alpha: false }); this.faces = faces; this.boxes = []; }
  L(i) { return this.tm.lines[i]; }
  // giây của một từ trong câu i (bỏ dấu câu, không phân biệt hoa thường); thiếu từ -> lỗi ngay
  cue(i, w = null, n = 1) {
    const L = this.L(i); if (w === null) return L.start; if (typeof w === "number") return lerp(L.start, L.end, w);
    const norm = s => s.toLowerCase().replace(/[^\p{L}\p{N}]/gu, ""); let k = 0;
    for (const x of L.words) if (norm(x.w) === norm(w) && ++k === n) return x.t;
    throw new Error(`cue: không thấy "${w}" lần ${n} trong câu ${i}`);
  }
  // ---- bài lặp vòng: mọi thứ là hàm thuần của t, và ở t = dur bằng đúng giá trị ở t = 0 ----
  p(t) { return t / this.dur; }                              // 0 → 1 trọn bài
  vong(t, n = 1, pha = 0) { return Math.PI * 2 * (Math.round(n) * this.p(t) + pha); }   // góc quay n vòng NGUYÊN: sin/cos của nó tự khép
  ve(t, giay = .4) { return smooth(this.dur - giay, this.dur, t); }                       // 0 suốt bài, tới 1 đúng ở cuối
  khep(v, v0, t, giay = .4) { const k = this.ve(t, giay); return Array.isArray(v) ? v.map((x, i) => lerp(x, v0[i], k)) : lerp(v, v0, k); }   // đưa v về giá trị lúc mở bài
  async fonts(list) { for (const f of this.faces) if (list.includes(f.family)) { const url = f.file.replace(/^fonts\//, "fonts/"); const pick = k => (f.css.match(new RegExp(k + ":\\s*([^;]+);")) || [])[1]; const ff = new FontFace(f.family, `url(${url})`, { weight: pick("font-weight"), style: pick("font-style"), unicodeRange: pick("unicode-range"), featureSettings: '"lnum" 1' }); document.fonts.add(ff); await ff.load(); } }
  // ---- chữ ----
  // viền tối mềm quanh chữ để đọc được trên mọi nền; trả về bề rộng
  type(s, x, y, { size = 60, font = "Be Vietnam Pro", weight = 700, color = "#fff", halo = "rgba(0,0,0,.55)", blur = 14, stroke = 0, strokeColor = "#000", align = "center", a = 1, track = 0, italic = false, g = this.g } = {}) {
    if (a <= 0) return 0; g.save(); g.globalAlpha *= a; g.font = `${italic ? "italic " : ""}${weight} ${size}px "${font}"`; g.textAlign = align; g.textBaseline = "alphabetic"; g.letterSpacing = track + "px"; g.lineJoin = "round"; if (align === "center") { const m = g.measureText(s).width; if (m > CHU_MAX) g.font = g.font.replace(/[\d.]+px/, (size * CHU_MAX / m).toFixed(1) + "px"); }
    if (halo) { g.shadowColor = halo; g.shadowBlur = blur; }
    if (stroke) { g.lineWidth = stroke; g.strokeStyle = strokeColor; g.strokeText(s, x, y); g.shadowBlur = 0; }
    g.fillStyle = color; g.fillText(s, x, y); const w = g.measureText(s).width;
    if (g === this.g) { const T = g.getTransform(), l = align === "center" ? x - w / 2 : align === "right" ? x - w : x, z = parseFloat(g.font.match(/([\d.]+)px/)[1]), P = [[l, y - z * .78], [l + w, y - z * .78], [l, y + z * .2], [l + w, y + z * .2]].map(([a, b]) => [T.a * a + T.c * b + T.e, T.b * a + T.d * b + T.f]), X = P.map(p => p[0]), Y = P.map(p => p[1]);
      this.boxes.push([s, Math.min(...X), Math.min(...Y), Math.max(...X), Math.max(...Y), z * Math.hypot(T.c, T.d), g.globalAlpha].map(v => typeof v === "number" ? Math.round(v * 100) / 100 : v)); }   // sổ chữ để QA đo vùng an toàn (đúng cả khi xoay, lật); chữ viết vào ảnh vẽ sẵn (g khác) thì không ghi
    g.restore(); return w;
  }
  // chữ hiện của một từ: timing.chu_hien {"Ca-tê": "Katê"} đổi chữ trên phụ đề, giữ dấu câu; giọng và cue() vẫn theo từ trong lời
  hien(w) { const M = this.tm.chu_hien, m = M && w.match(/^([^\p{L}\p{N}]*)(.*?)([^\p{L}\p{N}]*)$/u); return m && m[2] && Object.hasOwn(M, m[2]) ? m[1] + M[m[2]] + m[3] : w; }
  // cụm phụ đề: cắt câu theo dấu phẩy/độ dài, mỗi cụm tối đa ~26 ký tự một dòng, hai dòng
  _caps() {
    if (this.caps) return this.caps; const out = [];
    for (const L of this.tm.lines) {
      let cur = []; const flush = () => { if (cur.length) out.push(cur); cur = []; };
      L.words.forEach((w, i) => { cur.push(w); const n = cur.reduce((s, x) => s + this.hien(x.w).length + 1, 0), left = L.words.length - i - 1; if ((/[.?!]$/.test(w.w)) || (/,$/.test(w.w) && cur.length > 2) || (n > CAP.dai && left > 2)) flush(); }); flush();
    }
    this.caps = out.map((c, i) => ({ c, a: c[0].t - .06, b: i + 1 < out.length ? Math.min(out[i + 1][0].t - .06, c.at(-1).t + c.at(-1).d + .5) : c.at(-1).t + c.at(-1).d + .6 }));
    if (this.tm.loai === "lap_vong" && this.caps.length) this.caps.at(-1).b = Math.min(this.caps.at(-1).b, this.dur - .1);   // khung cuối không còn phụ đề
    return this.caps;
  }
  captions(t, { y = CAP.y, x = CAP.x, size = CAP.size, font = "Be Vietnam Pro", weight = 700, color = "#fff", hot = "#FFD36B", max = CAP.max, halo = "rgba(0,0,0,.8)", stroke = 9, strokeColor = "rgba(10,8,5,.85)" } = {}) {
    const cap = this._caps().find(c => t >= c.a && t < c.b); if (!cap) return; const g = this.g; g.save(); g.font = `${weight} ${size}px "${font}"`;
    const sp = g.measureText(" ").width, ws = cap.c.map(w => { const h = this.hien(w.w); return { ...w, h, m: g.measureText(h).width }; }), tot = ws.reduce((s, w) => s + w.m + sp, -sp), rows = [[]];
    const lim = tot > max ? Math.max(tot / Math.ceil(tot / max) + 70, 0) : max; let acc = 0;
    for (let m = Math.min(lim, max), n = 0; n < 6; n++, m = Math.min(max * 1.08, m * 1.12)) { rows.length = 1; rows[0] = []; acc = 0; for (const w of ws) { if (acc + w.m > m && rows.at(-1).length) { rows.push([]); acc = 0; } rows.at(-1).push(w); acc += w.m + sp; } if (rows.length <= 2) break; }
    const pop = outBack(cap.a, cap.a + .22, t, 1.1), y0 = y - (rows.length - 1) * size * .66;
    rows.forEach((r, i) => { const rw = r.reduce((s, w) => s + w.m + sp, -sp); let px = x - rw / 2; const py = y0 + i * size * 1.32 + (1 - pop) * 18; for (const w of r) { const nx = ws[ws.indexOf(w) + 1], on = t >= w.t - .03 && t < (nx ? nx.t - .03 : w.t + w.d + .1); this.type(w.h, px, py, { size, font, weight, color: on ? hot : color, halo, blur: 16, stroke, strokeColor, align: "left", a: clamp(pop) }); px += w.m + sp; } });
    g.restore();
  }
  // nhãn có đường dẫn tới điểm (px) trên hình; dot chạy trước, chữ hiện sau
  tag(s, tx, ty, lx, ly, k, { size = 40, color = "#fff", line = "#FFD36B", font = "Be Vietnam Pro", weight = 700, align = "center", sub = null, plate = null, subColor = null, stroke = 7, strokeColor = "rgba(10,8,5,.8)" } = {}) {
    if (k <= 0) return; const g = this.g, d = clamp(k * 2), v = clamp(k * 2 - .8); g.save(); g.strokeStyle = line; g.lineWidth = 4; g.lineCap = "round"; g.shadowColor = "rgba(0,0,0,.5)"; g.shadowBlur = 8;
    g.beginPath(); g.moveTo(tx, ty); g.lineTo(lerp(tx, lx, d), lerp(ty, ly, d)); g.stroke(); g.fillStyle = line; g.beginPath(); g.arc(tx, ty, 9 * clamp(k * 4), 0, 7); g.fill(); g.restore();
    const up = ly <= ty, by = up ? ly - 18 - (sub ? size * .95 : 0) : ly + size * 1.02;
    if (plate && v > 0) { g.save(); g.globalAlpha = v; g.font = `${weight} ${size}px "${font}"`; const mw = g.measureText(s).width + 44; g.fillStyle = plate; g.fillRect(align === "center" ? lx - mw / 2 : align === "left" ? lx - 22 : lx - mw + 22, by - size * .98, mw, size * 1.36); g.restore(); }
    this.type(s, lx, by, { size, color, font, weight, align, a: v, stroke, strokeColor }); if (sub) this.type(sub, lx, by + size * .95, { size: size * .68, color: subColor || color, font, weight: 600, align, a: v, stroke, strokeColor });
  }
  shade(y0, y1, c0, c1) { const g = this.g, q = g.createLinearGradient(0, y0, 0, y1); q.addColorStop(0, c0); q.addColorStop(1, c1); g.fillStyle = q; g.fillRect(0, Math.min(y0, y1), W, Math.abs(y1 - y0)); }
  // hạt giấy/hạt phim đứng yên + tối góc: vẽ một lần rồi dán lại (nhẹ cho máy không GPU)
  finish(grain = .07, vig = .45) {
    if (!this._fin) { const c = mk(W, H), g = c.getContext("2d"), n = mk(256, 256), q = n.getContext("2d"), d = q.createImageData(256, 256), r = rng(9); for (let i = 0; i < d.data.length; i += 4) { const v = r() * 255; d.data[i] = d.data[i + 1] = d.data[i + 2] = v > 127 ? 255 : 0; d.data[i + 3] = Math.abs(v - 127) * grain * 2; } q.putImageData(d, 0, 0); g.fillStyle = g.createPattern(n, "repeat"); g.fillRect(0, 0, W, H); const v = g.createRadialGradient(W / 2, H * .47, Math.max(W, H) * .3, W / 2, H * .47, Math.max(W, H) * .66); v.addColorStop(0, "rgba(0,0,0,0)"); v.addColorStop(1, `rgba(0,0,0,${vig})`); g.fillStyle = v; g.fillRect(0, 0, W, H); this._fin = c; }
    this.g.drawImage(this._fin, 0, 0);
  }
}

export async function boot() {
  const [timing, faces] = await Promise.all([fetch("job/timing.json").then(r => r.json()), fetch("fonts/faces.json").then(r => r.json())]);
  const st = new Stage(timing, faces), mod = await import(timing.ngoai ? "../job/scene.js" : `../scenes/${timing.scene}.js`);
  await st.fonts(["Be Vietnam Pro", ...(mod.fonts || [])]); const draw = await mod.init(st);
  const render = t => { const g = st.g; st.boxes = []; g.setTransform(1, 0, 0, 1, 0, 0); g.globalAlpha = 1; g.globalCompositeOperation = "source-over"; g.filter = "none"; draw(clamp(t, 0, st.dur)); };
  window.VSX = { duration: st.dur, seek: render, texts: () => st.boxes, frame: t => { render(t); return st.cv.toDataURL("image/jpeg", .94); }, ready: true };
  render(0);
}
