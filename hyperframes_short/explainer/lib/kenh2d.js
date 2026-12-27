// Đồ dùng chung cho cảnh Short FS, BUD: nền, ảnh tính từng điểm, lá bồ đề, chữ lớn từng lúc một cụm. Mọi thứ là hàm thuần của t.
import { smooth, outCubic, pulse, rng, mk, W, H } from "./stage.js";
export const PF = "Playfair Display", TAU = Math.PI * 2, NGA = "#F6EAD0", NGHE = "#F0B24A", THAN = "#D9623A";
export const anh = (w, h, f) => { const c = mk(w, h); f(c.getContext("2d")); return c; };
// ảnh tính từng điểm: f(x, y) -> [r, g, b, a 0..1]; vẽ nhỏ rồi phóng `z` lần cho nhẹ
export const diem = (w, h, f, z = 1) => { const s = anh(w, h, g => { const d = g.createImageData(w, h); for (let y = 0, i = 0; y < h; y++) for (let x = 0; x < w; x++, i += 4) { const p = f(x, y); d.data[i] = p[0]; d.data[i + 1] = p[1]; d.data[i + 2] = p[2]; d.data[i + 3] = 255 * (p[3] ?? 1); } g.putImageData(d, 0, 0); }); return z === 1 ? s : anh(w * z, h * z, g => { g.imageSmoothingQuality = "high"; g.drawImage(s, 0, 0, w * z, h * z); }); };
// nền một màu, các quầng sáng [x, y, r, màu], thớ ngang mịn; ve(g, r) vẽ thêm
export const nen = (mau, quang = [], { hat = .045, seed = 1, ve = null } = {}) => anh(W, H, g => {
  const r = rng(seed); g.fillStyle = mau; g.fillRect(0, 0, W, H);
  for (const [x, y, R, c] of quang) { const q = g.createRadialGradient(x, y, 0, x, y, R); q.addColorStop(0, c); q.addColorStop(1, c.replace(/[\d.]+\)$/, "0)")); g.fillStyle = q; g.fillRect(0, 0, W, H); }
  for (let i = 0; i < 1500; i++) { g.globalAlpha = r() * hat; g.fillStyle = r() < .5 ? "#fff1d0" : "#000"; g.fillRect(r() * W, r() * H, 1 + r() * 80, 1); }
  g.globalAlpha = 1; if (ve) ve(g, r);
});
export const doc = (g, y0, y1, ...m) => { const q = g.createLinearGradient(0, y0, 0, y1); m.forEach((c, i) => q.addColorStop(i / (m.length - 1), c)); return q; };
export const ngang = (g, x0, x1, ...m) => { const q = g.createLinearGradient(x0, 0, x1, 0); m.forEach((c, i) => q.addColorStop(i / (m.length - 1), c)); return q; };
export const o = (g, x, y, w, h, r) => { g.beginPath(); g.roundRect(x, y, w, h, r); };
export function laBoDe(g, x, y, s, a, al, [toi, sang, gan] = ["#8f7a30", "#C9AE52", "rgba(255,238,180,.75)"]) {      // hai nửa sáng tối, gân, đuôi nhọn dài
  if (al <= 0) return; g.save(); g.globalAlpha *= al; g.translate(x, y); g.rotate(a); g.scale(s, s);
  for (const d of [-1, 1]) { g.beginPath(); g.moveTo(0, -20); g.bezierCurveTo(d * 20, -38, d * 46, -10, d * 24, 16); g.bezierCurveTo(d * 12, 30, d * 4, 34, 0, 66); g.closePath(); g.fillStyle = d < 0 ? toi : sang; g.fill(); }
  g.strokeStyle = gan; g.lineWidth = 1.6; g.lineCap = "round"; g.beginPath(); g.moveTo(0, -26); g.quadraticCurveTo(2, 10, 0, 60); for (const [y0, w] of [[-6, 24], [5, 22], [16, 14]]) for (const d of [-1, 1]) { g.moveTo(0, y0); g.quadraticCurveTo(d * w * .5, y0 - 4, d * w, y0 - 13); } g.stroke(); g.restore();
}
// chữ lớn chỉ hiện trong [a, b]: trồi lên nhẹ, một lúc một cụm
export const cum = (st, t, s, a, b, { mau = NGA, y = 500, x = 500, size = 124 } = {}) => { const al = pulse(a, b, t, .25); if (al > 0) st.type(s, x, y + (1 - outCubic(a, a + .4, t)) * 24, { size, font: PF, weight: 700, color: mau, a: al }); };
// đường đi qua các mốc [giây, giá trị], êm ở mỗi mốc
export const qua = (K, t) => { let i = 0; while (i < K.length - 1 && t >= K[i + 1][0]) i++; const a = K[i], b = K[Math.min(i + 1, K.length - 1)]; return a[1] + (b[1] - a[1]) * (a === b ? 0 : smooth(a[0], b[0], t)); };
// bốn dòng kệ: đủ ngay từ khung 0, dòng đang ứng với hình thì sáng hơn, dòng cuối màu nghệ
export function ke(st, t, tieuDe, { y = 330, x = 500, size = 72, tu = 2 } = {}) {
  st.type(tieuDe, x, y - 140, { size: 30, weight: 700, color: NGHE, track: 7, a: .9 });
  st.tm.lines.forEach(({ text }, i) => { const c = st.cue(i), k = i < tu ? 0 : smooth(c - .3, c + .4, t) * (1 - st.ve(t, .6)), n = st.tm.lines.length - 1; st.type(text, x, y + i * 104, { size, font: PF, weight: i === n ? 700 : 500, italic: i < n, color: i === n ? NGHE : NGA, a: .86 + .14 * k, halo: "rgba(0,0,0,.6)", blur: 18 + 20 * k }); });
}
