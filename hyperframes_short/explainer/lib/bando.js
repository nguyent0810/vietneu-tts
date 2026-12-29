// Bản đồ thật cho cảnh explainer: ảnh nền có định vị + máy bay + nét vẽ đè. Canvas 2D, không WebGL, mọi thứ là hàm thuần của t.
// Toạ độ đưa vào luôn là [kinh, vĩ] hoặc tên trong bando.json (vien, nhan). Cách gọi: DUNG_THE_NAO.md.
import { W, H, clamp, lerp, lin, smooth, outBack, mk } from "./stage.js";
const VANG = "#FFD36B", TRANG = "#FFF7E6", DAM = "rgba(20,12,4,.62)", BIEN = "#16303f", A = 6378.137, E2 = .00669437999014, E = Math.sqrt(E2), R = Math.PI / 180;
const q = s => (1 - E2) * (s / (1 - E2 * s * s) - Math.log((1 - E * s) / (1 + E * s)) / (2 * E)), QP = q(1), RQ = A * Math.sqrt(QP / 2);
function phep(tam) {                                          // kinh vĩ -> km quanh tâm nhóm (LAEA/WGS84, trùng PROJ dưới 1 m)
  const s0 = Math.sin(tam[1] * R), b0 = Math.asin(q(s0) / QP), d = A * Math.cos(tam[1] * R) / Math.sqrt(1 - E2 * s0 * s0) / (RQ * Math.cos(b0));
  return ([lo, la]) => { const b = Math.asin(q(Math.sin(la * R)) / QP), l = (lo - tam[0]) * R, k = RQ * Math.sqrt(2 / (1 + Math.sin(b0) * Math.sin(b) + Math.cos(b0) * Math.cos(b) * Math.cos(l))); return [k * d * Math.cos(b) * Math.sin(l), k / d * (Math.cos(b0) * Math.sin(b) - Math.sin(b0) * Math.cos(b) * Math.cos(l))]; };
}
const cong = p => { const o = []; for (let i = 0; i < p.length - 1; i++) { const a = p[Math.max(0, i - 1)], b = p[i], c = p[i + 1], d = p[Math.min(p.length - 1, i + 2)]; for (let k = 0; k < 10; k++) { const u = k / 10, f = n => .5 * (2 * b[n] + (c[n] - a[n]) * u + (2 * a[n] - 5 * b[n] + 4 * c[n] - d[n]) * u * u + (3 * b[n] - a[n] - 3 * c[n] + d[n]) * u ** 3); o.push([f(0), f(1)]); } } o.push(p.at(-1)); return o; };
const dai = p => { const S = [0]; for (let i = 1; i < p.length; i++) S.push(S[i - 1] + Math.hypot(p[i][0] - p[i - 1][0], p[i][1] - p[i - 1][1])); return S; };
const tai = (p, S, s) => { let i = 1; while (i < S.length - 1 && S[i] < s) i++; const u = clamp((s - S[i - 1]) / (S[i] - S[i - 1] || 1)); return [lerp(p[i - 1][0], p[i][0], u), lerp(p[i - 1][1], p[i][1], u), Math.atan2(p[i][1] - p[i - 1][1], p[i][0] - p[i - 1][0])]; };

const du = x => x - Math.floor(x);                            // phần lẻ, luôn 0..1 kể cả khi t âm

class BanDo {
  constructor(st, so, hinh) {
    this.st = st; this.so = so; this.ph = {}; this.lop = {}; for (const [k, v] of Object.entries(so.nhom)) this.ph[k] = phep(v);
    for (const [ten, i] of Object.entries(hinh)) { const a = so.anh[ten], c = [], w = i.naturalWidth, h = i.naturalHeight, m = mk(w, h), g = m.getContext("2d"), e = Math.min(.2, (a.mem || 0) / (a.hop[2] - a.hop[0])) * w; g.drawImage(i, 0, 0);
      const mo = mk(w, h), z = mo.getContext("2d"); z.drawImage(m, 0, 0); z.globalCompositeOperation = "destination-in"; for (const [x, y] of [[1, 0], [0, 1]]) { const G = z.createLinearGradient(0, 0, x * w, y * h), f = clamp(e / (x ? w : h), .001, .45); G.addColorStop(0, "rgba(0,0,0,0)"); G.addColorStop(f, "#000"); G.addColorStop(1 - f, "#000"); G.addColorStop(1, "rgba(0,0,0,0)"); z.fillStyle = G; z.fillRect(0, 0, w, h); }
      for (const s of [m, mo]) { const n = mk(w >> 1, h >> 1), y = n.getContext("2d"); y.imageSmoothingQuality = "high"; y.drawImage(s, 0, 0, w >> 1, h >> 1); c.push([s, n]); } this.lop[ten] = { ...a, mem: a.mem || 0, dac: c[0], mo: c[1], rong: a.hop[2] - a.hop[0] }; }
  }
  // ---- máy bay: khoá [{t, tam:[kinh,vĩ] hoặc tên nhãn, rong: km ngang khung, nghieng: 0–35 độ, huong: độ}] ----
  may(t, K, { tho = 1 } = {}) {
    let i = 0; while (i < K.length - 1 && t >= K[i + 1].t) i++; const a = K[i], b = K[Math.min(i + 1, K.length - 1)], k = a === b ? 0 : (b.deu ? lin : smooth)(a.t, b.t, t), A = this.diem(a.tam), B = this.diem(b.tam);
    const r = Math.exp(lerp(Math.log(a.rong), Math.log(b.rong), k)), d = b.rong - a.rong, u = Math.abs(d) > .08 * a.rong ? (r - a.rong) / d : k, z = n => lerp(a[n] || 0, b[n] || 0, k);
    return { tam: [lerp(A[0], B[0], u), lerp(A[1], B[1], u)], rong: r * (1 + .008 * tho * Math.sin(t * .6)), nghieng: clamp(z("nghieng"), 0, 35), huong: z("huong") + .5 * tho * Math.sin(t * .29) };
  }
  diem(p) { if (typeof p !== "string") return p; const n = this.so.nhan[p]; if (!n) throw new Error(`bando: không có nhãn "${p}"`); return n; }
  duong(p) { if (typeof p !== "string") return [{ kin: false, diem: p }]; const v = this.so.vien[p]; if (!v) throw new Error(`bando: không có viền "${p}"`); return v.ds.map(diem => ({ kin: v.kin, diem })); }
  // ---- nền: anh = [xa, ..., gần] cùng nhóm; man = kéo màn sang ảnh khác {anh, k: 0..1, huong: [1,0]}; khung = [x,y,w,h] khi chia đôi màn ----
  nen(cam, { anh, man = null, khung = null, toi = 0, xam = 0 } = {}) {
    const g = this.st.g, [X, Y, w, h] = khung || [0, 0, W, H], lay = n => { const l = this.lop[n]; if (!l) throw new Error(`bando: chưa nạp ảnh "${n}"`); return l; }, L = anh.map(lay), nh = L[0].nhom, f = this.ph[nh], c = f(this.diem(cam.tam)), s = w / cam.rong, a = clamp(cam.nghieng || 0, 0, 35) * R, d = h / 2 / Math.tan(18 * R), hg = (cam.huong || 0) * R;
    if ([...L, ...(man ? [lay(man.anh)] : [])].some(l => l.nhom !== nh)) throw new Error("bando: các ảnh trong một khung phải cùng nhóm " + nh);
    this.v = { f, c, s, a, d, X, Y, w, h, ch: Math.cos(hg), sh: Math.sin(hg), rong: cam.rong };
    g.save(); g.beginPath(); g.rect(X, Y, w, h); g.clip(); g.fillStyle = BIEN; g.fillRect(X, Y, w, h);
    let q = g, cx = X + w / 2, cy = Y + h / 2, F = null, nua = [w / 2, h / 2];   // nua: nửa bề rộng, bề cao mặt đất nhìn thấy (px)
    if (a > .004) {                                             // nghiêng: vẽ phẳng ra tờ phụ rồi trải từng dải. Cỡ tờ phụ chỉ phụ thuộc khung, không phụ thuộc khung nào vẽ trước
      const co = b => { const o = h / 2 * d / (d * Math.cos(b) - h / 2 * Math.sin(b)), u = h / 2 * d / (d * Math.cos(b) + h / 2 * Math.sin(b)); return [o, u, Math.ceil(w * (o * Math.sin(b) + d) / d) + 8]; }, [yt, yb, fw] = co(a), [mt, , mw] = co(35 * R), ten = `${w}x${h}`;
      F = (this.F ??= {})[ten] ??= mk((mw + 61) & ~1, Math.ceil(mt + h / 2) + 68); nua = [fw / 2, Math.max(yt, yb)];
      q = F.getContext("2d", { alpha: false }); q.setTransform(1, 0, 0, 1, 0, 0); q.globalAlpha = 1; q.fillStyle = BIEN; q.fillRect(0, 0, F.width, F.height); cx = F.width / 2; cy = yt + 4; F.cy = cy;
    }
    q.imageSmoothingEnabled = true; q.imageSmoothingQuality = "medium";
    const dat = (l, m, al) => { if (al <= 0) return; const p = l.dac[0].width / l.rong; q.save(); q.globalAlpha = al; q.translate(cx, cy); q.rotate(-hg); q.scale(s, s); q.translate(-c[0], c[1]); q.drawImage(l[m][p > s * 1.7 ? 1 : 0], l.hop[0], -l.hop[3], l.rong, l.hop[3] - l.hop[1]); q.restore(); };
    const dam = (l, i) => i ? 1 - smooth(...(l.tat || [l.rong * 2.4, l.rong * 4]), cam.rong) : 1, ve = (l, i) => dat(l, i ? "mo" : "dac", dam(l, i));
    const co = Math.abs(Math.cos(hg)), si = Math.abs(Math.sin(hg)), rx = (nua[0] * co + nua[1] * si) / s, ry = (nua[0] * si + nua[1] * co) / s, kin = L.findLastIndex((l, i) => i && dam(l, i) === 1 && l.hop[0] + l.mem < c[0] - rx && l.hop[2] - l.mem > c[0] + rx && l.hop[1] + l.mem < c[1] - ry && l.hop[3] - l.mem > c[1] + ry); L.forEach((l, i) => i >= kin && ve(l, i));   // lớp gần đã phủ kín thì khỏi vẽ lớp xa
    let vach = null; if (man && man.k > 0) { const [ux, uy] = man.huong || [1, 0], n = Math.hypot(ux, uy) || 1, nx = ux / n, ny = uy / n, e = Math.abs(nx) * nua[0] + Math.abs(ny) * nua[1] + 20, m = lerp(-e, e, clamp(man.k)), o = 4000; q.save(); if (man.k < 1) { q.translate(cx, cy); q.rotate(-Math.atan2(ny, nx)); q.beginPath(); q.rect(-o, -o, o + m, 2 * o); q.clip(); q.rotate(Math.atan2(ny, nx)); q.translate(-cx, -cy); vach = [nx, ny, m]; } dat(this.lop[man.anh], "mo", 1); q.restore(); }
    if (vach) { q.save(); q.translate(cx, cy); q.rotate(-Math.atan2(vach[1], vach[0])); for (const [al, z] of [[.18, 34], [.35, 18], [1, 6]]) { q.fillStyle = al < 1 ? `rgba(255,211,107,${al})` : "#fff"; q.fillRect(vach[2] - z / 2, -4000, z, 8000); } q.restore(); }
    if (F) { const B = 3; for (let y = 0; y < h; y += B) { const v = h / 2 - y - B / 2, k = d / (d * Math.cos(a) - v * Math.sin(a)), yy = v * k, sc = d / (yy * Math.sin(a) + d), sh = B * k * k * Math.cos(a), sw = w / sc; g.drawImage(F, F.width / 2 - sw / 2, F.cy - yy - sh / 2, sw, sh, X, Y + y, w, B + .6); } const G = g.createLinearGradient(0, Y, 0, Y + h * .45); G.addColorStop(0, `rgba(190,206,210,${Math.min(.55, a * 1.1)})`); G.addColorStop(1, "rgba(190,206,210,0)"); g.fillStyle = G; g.fillRect(X, Y, w, h * .45); }
    if (xam > 0) { g.globalCompositeOperation = "saturation"; g.globalAlpha = xam; g.fillStyle = "#777"; g.fillRect(X, Y, w, h); g.globalCompositeOperation = "source-over"; g.globalAlpha = 1; }
    if (toi > 0) { g.fillStyle = `rgba(12,9,6,${toi})`; g.fillRect(X, Y, w, h); } g.restore();
    if (cam.rong > 1100) for (const o of this.so.nuoc.dao) { const p = this.px(o.nhan); this._cat(() => { for (const m of o.diem) { const [x, y] = this.px(m); g.fillStyle = TRANG; g.beginPath(); g.arc(x, y, 3.4, 0, 7); g.fill(); } }); if (p[0] > X + 60 && p[0] < X + w - 60 && p[1] > Y + 30 && p[1] < Y + h - 60) this.st.type(o.ten, p[0], p[1] - 10, { size: 30, weight: 700, color: TRANG, stroke: 7, strokeColor: DAM, halo: null }); }   // ra tới cả nước là luôn có hai quần đảo
  }
  px(p) { const v = this.v, [x, y] = v.f(this.diem(p)), a = (x - v.c[0]) * v.s, b = (y - v.c[1]) * v.s, u = a * v.ch - b * v.sh, w = a * v.sh + b * v.ch, m = v.d / Math.max(v.d * .05, w * Math.sin(v.a) + v.d);   // điểm ở sau máy bay: giữ ngoài mép dưới, không lật lên trên
     return [v.X + v.w / 2 + u * m, v.Y + v.h / 2 - w * Math.cos(v.a) * m]; }
  km(a, b) { const f = phep(this.diem(a)); return Math.hypot(...f(this.diem(b))); }
  noi(a, b, k, n = 140) { const f = p => { const d = cong(this.duong(p)[0].diem), S = dai(d); return Array.from({ length: n + 1 }, (_, i) => tai(d, S, S.at(-1) * i / n)); }, x = f(a), y = f(b); return x.map((p, i) => [lerp(p[0], y[i][0], k), lerp(p[1], y[i][1], k)]); }   // nét ở giữa hai nét bờ a -> b
  _cat(fn) { const g = this.st.g, v = this.v; g.save(); g.beginPath(); g.rect(v.X, v.Y, v.w, v.h); g.clip(); g.lineJoin = g.lineCap = "round"; fn(g); g.restore(); }
  // ---- nét vẽ đè; k = 0..1 là phần đã vẽ, a = độ đậm ----
  vien(ten, k = 1, { mau = VANG, day = 6, dut = false, to = null, dam = .32, net = true, kin = null, tron = false, a = 1, t = 0 } = {}) {
    if (k <= 0 || a <= 0) return; this._cat(g => { g.globalAlpha = a; for (const d of this.duong(ten)) { const K = kin ?? d.kin, P = (tron ? cong(d.diem) : d.diem).map(p => this.px(p)); if (P.length < 2) continue; if (K) P.push(P[0]); const S = dai(P), L = S.at(-1) * clamp(k), ve = () => { g.beginPath(); g.moveTo(...P[0]); for (let i = 1; i < P.length; i++) { if (S[i] <= L) g.lineTo(...P[i]); else { const z = tai(P, S, L); g.lineTo(z[0], z[1]); break; } } };
      if (to) { g.save(); g.globalAlpha = a * dam * clamp(k); g.fillStyle = to; g.beginPath(); P.forEach((p, i) => i ? g.lineTo(...p) : g.moveTo(...p)); g.fill(); g.restore(); }
      if (net) { if (dut) { g.setLineDash([day * 3.2, day * 2.8]); g.lineDashOffset = -t * 20; } ve(); g.strokeStyle = DAM; g.lineWidth = day + 7; g.stroke(); if (!dut) { g.globalAlpha = a * .25; g.strokeStyle = mau; g.lineWidth = day + 16; g.stroke(); g.globalAlpha = a; } g.strokeStyle = mau; g.lineWidth = day; g.stroke(); g.setLineDash([]); } } });
  }
  vong(o, r, k = 1, op = {}) { const [lo, la] = this.diem(o), p = []; for (let i = 0; i < 60; i++) { const z = i / 60 * Math.PI * 2 - Math.PI / 2; p.push([lo + Math.cos(z) * r / (111.32 * Math.cos(la * R)), la - Math.sin(z) * r / 110.9]); } this.vien(p, k, { kin: true, ...op }); }   // vòng tròn bán kính r km
  dong(ten, t, k = 1, { mau = VANG, day = 16, cach = 74, nhanh = 90, a = 1 } = {}) {   // mũi tên chảy dọc đường
    if (k <= 0 || a <= 0) return; this._cat(g => { for (const d of this.duong(ten)) { const p = cong(d.diem).map(x => this.px(x)), S = dai(p), L = S.at(-1), z = day; for (let s = du(t * nhanh / cach) * cach; s < L * k; s += cach) { const m = a * clamp(s / 50) * clamp((L - s) / 50); if (m <= 0) continue; const [x, y, c] = tai(p, S, s); g.save(); g.globalAlpha = m; g.translate(x, y); g.rotate(c); for (const [e, w] of [[DAM, z * .42 + 7], [mau, z * .42]]) { g.strokeStyle = e; g.lineWidth = w; g.beginPath(); g.moveTo(-z * .75, -z); g.lineTo(z * .5, 0); g.lineTo(-z * .75, z); g.stroke(); } g.restore(); } } });
  }
  chay(ten, k, { mau = "#ff5a3c", r = 12 } = {}) { const p = cong(this.duong(ten)[0].diem).map(x => this.px(x)), S = dai(p), z = tai(p, S, S.at(-1) * clamp(k)); this._cat(g => { for (const [c, w] of [[DAM, r + 5], [TRANG, r + 2], [mau, r - 2]]) { g.fillStyle = c; g.beginPath(); g.arc(z[0], z[1], w, 0, 7); g.fill(); } }); return z; }   // chấm chạy dọc đường, trả [x, y, góc] để vẽ thuyền của mình lên
  ghim(o, k = 1, t = 0, { mau = VANG, r = 11 } = {}) { if (k <= 0) return; const [x, y] = this.px(o), u = du(t * .8); this._cat(g => { g.globalAlpha = clamp(k) * (1 - u); g.strokeStyle = mau; g.lineWidth = 5; g.beginPath(); g.arc(x, y, r + u * 38, 0, 7); g.stroke(); g.globalAlpha = clamp(k); for (const [c, w] of [[DAM, r + 5], [mau, r]]) { g.fillStyle = c; g.beginPath(); g.arc(x, y, w * outBack(0, 1, k), 0, 7); g.fill(); } }); }
  nhan(chu, o, k = 1, { lech = [0, -90], phu = null, size = 40, mau = TRANG } = {}) {
    if (k <= 0) return; const v = this.v, g = this.st.g, [x, y] = this.px(o); if (x < v.X || x > v.X + v.w || y < v.Y || y > v.Y + v.h) return; g.save(); g.font = `800 ${size}px "Be Vietnam Pro"`; let m = g.measureText(chu).width / 2 + 28; if (phu) { g.font = `600 ${size * .68}px "Be Vietnam Pro"`; m = Math.max(m, g.measureText(phu).width / 2 + 24); } const w = m + 22; g.restore();
    const lx = clamp(x + lech[0], v.X + w + 20, Math.max(v.X + w + 20, v.X + v.w - w - 20)), tren = v.Y + 130, ly = clamp(y + lech[1], tren, Math.max(tren, Math.min(780, v.Y + v.h - 100))), p = phu ? size * .95 : 0, by = ly <= y ? ly - 18 - p : ly + size * 1.02, z = clamp(k * 2 - .8); this.st.tag("", x, y, lx, ly, k, { size });
    g.save(); g.globalAlpha = z; g.fillStyle = "rgba(18,14,10,.8)"; g.beginPath(); g.roundRect(lx - m, by - size, m * 2, size * 1.42 + p * .92, 10); g.fill(); g.restore();
    this.st.type(chu, lx, by, { size, weight: 800, color: mau, halo: null, a: z }); if (phu) this.st.type(phu, lx, by + p * .94, { size: size * .68, weight: 600, color: VANG, halo: null, a: z });
  }
  thuoc(a, b, k = 1, { chu = null, mau = VANG, day = 7, lech = null, size = 46 } = {}) {   // thước nối hai điểm, tự ghi "khoảng N km"
    if (k <= 0) return; const P = this.px(a), Q = this.px(b), z = smooth(0, .75, k), E = [lerp(P[0], Q[0], z), lerp(P[1], Q[1], z)], c = Math.atan2(Q[1] - P[1], Q[0] - P[0]), n = [Math.sin(c), -Math.cos(c)], d = this.km(a, b), so = d > 60 ? Math.round(d / 10) * 10 : d > 12 ? Math.round(d) : d >= 1 ? Math.round(d * 10) / 10 : Math.round(d * 100) * 10;
    this._cat(g => { for (const [m, w] of [[DAM, day + 7], [mau, day]]) { g.strokeStyle = m; g.lineWidth = w; g.beginPath(); g.moveTo(...P); g.lineTo(...E); for (const o of [P, E]) { g.moveTo(o[0] + n[0] * 20, o[1] + n[1] * 20); g.lineTo(o[0] - n[0] * 20, o[1] - n[1] * 20); } g.stroke(); } });
    const [lx, ly] = lech || [n[0] * (n[1] > 0 ? -70 : 70), n[1] * (n[1] > 0 ? -46 : 46)]; this.st.type(chu || `khoảng ${so.toLocaleString("vi-VN")} ${d < 1 ? "m" : "km"}`, (P[0] + Q[0]) / 2 + lx, clamp((P[1] + Q[1]) / 2 + ly, 90, 790), { size, weight: 800, color: TRANG, stroke: 11, strokeColor: "rgba(14,10,6,.88)", halo: null, align: lx > 30 ? "left" : lx < -30 ? "right" : "center", a: smooth(.55, 1, k) });
  }
  thuocKm(k = 1, { x = null, y = null } = {}) { if (k <= 0) return; const v = this.v, m = 250 / v.s, e = 10 ** Math.floor(Math.log10(m)), n = ([5, 2, 1].find(c => c * e <= m * (1 + 1e-9)) ?? 1) * e, w = n * v.s, X = x ?? v.X + 70, Y = y ?? v.Y + v.h - 270, g = this.st.g; g.save(); g.globalAlpha = k; for (const [c, z] of [[DAM, 11], [TRANG, 5]]) { g.strokeStyle = c; g.lineWidth = z; g.beginPath(); g.moveTo(X, Y - 12); g.lineTo(X, Y); g.lineTo(X + w, Y); g.lineTo(X + w, Y - 12); g.stroke(); } g.restore(); this.st.type(n < 1 ? `${Math.round(n * 1000)} m` : `${n.toLocaleString("vi-VN")} km`, X + w / 2, Y - 22, { size: 30, weight: 700, color: TRANG, stroke: 7, strokeColor: DAM, halo: null, a: k }); }
  nam(chu, k = 1, { x = null, y = null, size = 74, mau = VANG } = {}) { if (k <= 0) return; const v = this.v, g = this.st.g, X = x ?? v.X + v.w / 2, Y = y ?? v.Y + 120, b = outBack(0, 1, k, 1.1); g.save(); g.font = `800 ${size}px "Be Vietnam Pro"`; const w = (g.measureText(chu).width + size) * b; g.globalAlpha = clamp(k * 2); g.fillStyle = "rgba(18,14,10,.84)"; g.beginPath(); g.roundRect(X - w / 2, Y - size, w, size * 1.38, 18); g.fill(); g.strokeStyle = VANG; g.lineWidth = 4; g.stroke(); g.restore(); this.st.type(chu, X, Y, { size, weight: 800, color: mau, halo: null, a: clamp(k * 2 - .6) }); }
  nuoc(k = 1, t = 0, { o = null, chu = "", x = 60, y = 60, cao = 380 } = {}) {   // bản đồ con cả nước, có Hoàng Sa và Trường Sa
    if (k <= 0) return; const st = this.st, g = st.g, B = [101.6, 6.6, 118, 23.8], w = cao * .84, X = p => [x + (p[0] - B[0]) / (B[2] - B[0]) * w, y + cao - (p[1] - B[1]) / (B[3] - B[1]) * cao], n = this.so.nuoc, a = clamp(k); g.save(); g.globalAlpha = a; g.fillStyle = "rgba(16,34,44,.9)"; g.beginPath(); g.roundRect(x, y, w, cao, 18); g.fill(); g.strokeStyle = VANG; g.lineWidth = 4; g.stroke(); g.fillStyle = "#e9dcc0"; for (const d of n.dat) { g.beginPath(); d.forEach((p, i) => i ? g.lineTo(...X(p)) : g.moveTo(...X(p))); g.fill(); } for (const d of n.dao) for (const p of d.diem) { g.beginPath(); g.arc(...X(p), 2.4, 0, 7); g.fill(); }
    if (o) { const [cx, cy] = X(this.diem(o)), u = du(t * .9); g.strokeStyle = g.fillStyle = "#ff5a3c"; g.lineWidth = 4; g.globalAlpha = a * (1 - u); g.beginPath(); g.arc(cx, cy, 7 + u * 26, 0, 7); g.stroke(); g.globalAlpha = a; g.beginPath(); g.arc(cx, cy, 9, 0, 7); g.fill(); } g.restore();
    for (const d of n.dao) { const [lx, ly] = X(d.nhan); st.type(d.ten, Math.min(lx, x + w - 76), ly, { size: 26, weight: 700, color: TRANG, halo: null, a }); } if (chu) st.type(chu, x + w / 2, y + cao + 48, { size: 38, weight: 800, color: VANG, stroke: 9, a });
  }
}
// ten = danh sách ảnh cần dùng trong chương. goi = gói nhúng sẵn do gan.py đặt vào scene.js; bỏ trống thì đọc thư mục bando/ của job.
export async function napBanDo(st, ten, goi = null) {
  if (!goi) goi = { so: await fetch("job/bando/bando.json").then(r => r.json()) };
  const hinh = {}; for (const n of ten) { const a = goi.so.anh[n]; if (!a) throw new Error(`bando: không có ảnh "${n}"`); const i = new Image(); i.src = goi.anh ? goi.anh[n] : "job/bando/" + a.tep; await i.decode(); hinh[n] = i; }
  return new BanDo(st, goi.so, hinh);
}
