// BUD · thẻ kệ Pháp Cú 81 "Như đá tảng kiên cố" · lặp vòng, không lời đọc.
// Gió thổi suốt bài: cỏ rạp, lá bay, hai mảnh giấy khen, chê bay tới đều rẽ qua. Chỉ tảng đá không nhúc nhích.
import { clamp, lerp, smooth, rng, noise, fbm, W, H } from "../lib/stage.js";
import { PF, TAU, NGA, NGHE, anh, diem, doc, nen, ke, laBoDe } from "../lib/kenh2d.js";
export const fonts = ["Playfair Display"];
const DX = 500, DY = 1160;                                   // tâm tảng đá

const MAT = (() => { const r = rng(44), P = []; for (let i = 0; i < 26; i++) { const a = i * 2.399, z = i < 11 ? .16 + r() * .16 : .45 + r() * .5, m = Math.sqrt(1 - z * z); P.push([Math.cos(a) * m, Math.sin(a) * m, z, .8 + r() * .2]); } return P; })();
const daCao = (x, y) => {                                    // khối đá: đa diện lồi đẽo bằng các mặt phẳng, thêm nhám; âm = ngoài đá
  const u = (x - 170) / 160, v = (y - 128) / 116; let h = 9; for (const [a, b, c, d] of MAT) h = Math.min(h, (d - a * u - b * v) / c); if (h <= 0) return -1;
  return Math.min(h, 1.4) * 62 + fbm(x * .06, y * .06, 5) * 14; };
const DA = () => diem(340, 250, (x, y) => { const h = daCao(x, y); if (h < -.5 && daCao(x + 1, y) < 0) return [0, 0, 0, 0]; const hx = daCao(x + 1, y) - h, hy = daCao(x, y + 1) - h, l = Math.hypot(hx, hy, 1.5), s = clamp((hx * .62 + hy * .7 + .62) / l * 1.05), re = fbm(x * .05 + 20, y * .05, 4), reu = clamp((re - .52) * 5) * clamp(1.5 - y / 130), k = .16 + .95 * s, am = clamp(1 - (y - 150) / 160, .35);
  return [lerp(172, 116, reu) * k * am, lerp(152, 128, reu) * k * am, lerp(126, 66, reu) * k * am, 1]; }, 2);

export async function init(st) {
  const g = st.g, D = st.dur, R = rng(13);
  const NEN = nen("#171a24", [[760, 560, 900, "rgba(240,160,84,.5)"], [500, 200, 700, "rgba(120,84,60,.45)"]], { seed: 9, ve: q => {
    for (const [y0, b, m, s] of [[930, 90, "rgba(92,84,96,.55)", 3], [1010, 110, "rgba(58,56,70,.8)", 8]]) { q.fillStyle = m; q.beginPath(); q.moveTo(0, H); for (let x = 0; x <= W; x += 12) q.lineTo(x, y0 - b * fbm(x * .004 + s, s, 4) * 1.6 + 60); q.lineTo(W, H); q.fill(); }
    q.fillStyle = doc(q, 1180, 1700, "#33311f", "#14130d"); q.beginPath(); q.moveTo(0, H); for (let x = 0; x <= W; x += 12) q.lineTo(x, 1240 + 34 * noise(x * .006, 3)); q.lineTo(W, H); q.fill(); } });
  const da = DA(), gio = (x, t) => .62 + .26 * Math.sin(st.vong(t, 4) - x * .009) + .12 * Math.sin(st.vong(t, 9) - x * .021);      // sức gió chạy từ trái sang phải
  const CO = Array.from({ length: 300 }, () => { const x = -20 + R() * 1120, tr = R(); return [x, 1262 + tr * 300, 60 + R() * 80 + tr * 40, tr, R()]; }).sort((a, b) => a[1] - b[1]);
  const LAY = Array.from({ length: 11 }, () => [R(), 700 + R() * 470, .42 + R() * .45, R() * TAU, 2 + Math.floor(R() * 2), R() < .5 ? 1 : -1]);
  const VET = Array.from({ length: 13 }, () => [R(), 690 + R() * 560, 220 + R() * 300, 2 + Math.floor(R() * 3), .1 + R() * .22]);
  const re = (x, y) => { const k = Math.exp(-(((x - DX) / 300) ** 2)); return y < DY ? y - k * clamp((y - 760) / 260) * 250 : y + k * 150; };      // đường gió vòng qua đá
  const giay = s => anh(190, 110, q => { q.translate(10, 8); q.shadowColor = "rgba(0,0,0,.5)"; q.shadowBlur = 10; q.fillStyle = doc(q, 0, 90, "#fbf0d2", "#e2cc9a"); q.beginPath(); q.moveTo(2, 10); q.quadraticCurveTo(60, -6, 110, 8); q.quadraticCurveTo(145, 16, 168, 6); q.lineTo(164, 82); q.quadraticCurveTo(110, 98, 70, 84); q.quadraticCurveTo(30, 76, 4, 88); q.closePath(); q.fill(); q.shadowColor = "transparent"; st.type(s, 85, 64, { g: q, size: 54, font: PF, weight: 700, italic: true, color: "#5a2e14", halo: null }); });
  const KC = [[giay("khen"), .02, 860, 1], [giay("chê"), .52, 930, -1]];
  const co = (t, a, b) => { for (const [x, y, h, tr, m] of CO) { if (y < a || y >= b) continue; const n = gio(x, t) * h * (.75 + .35 * m), c = lerp(26, 74, 1 - Math.abs(tr * 2 - 1) ** 2 * .9) * lerp(1, .55, tr) | 0; g.strokeStyle = `rgb(${c + 34 * m | 0},${c + 26 | 0},${c * .55 | 0})`; g.lineWidth = 3 + tr * 3; g.beginPath(); g.moveTo(x, y); g.quadraticCurveTo(x + n * .22, y - h * .62, x + n, y - h * (1 - .28 * gio(x, t))); g.stroke(); } };
  return t => {
    g.drawImage(NEN, 0, 0); g.lineCap = "round";
    for (const [ph, y, l, n, a] of VET) { const u = (ph + n * st.p(t)) % 1, x = -400 + u * (W + 700); g.strokeStyle = "#ffe9c8"; g.globalAlpha = a * Math.sin(u * Math.PI); g.lineWidth = 2.5; g.beginPath(); for (let i = 0; i <= 16; i++) { const X = x + l * i / 16; g.lineTo(X, re(X, y) + 8 * Math.sin(X * .012 + ph * 9)); } g.stroke(); }
    g.globalAlpha = 1; co(t, 0, 1330);
    g.save(); const b = g.createRadialGradient(DX, DY + 170, 30, DX, DY + 170, 360); b.addColorStop(0, "rgba(0,0,0,.75)"); b.addColorStop(1, "rgba(0,0,0,0)"); g.translate(0, (DY + 170) * .72); g.scale(1, .28); g.fillStyle = b; g.fillRect(0, DY - 300, W, 900); g.restore();
    g.drawImage(da, DX - 340, DY - 250);
    for (const [ph, y, s, a, n, d] of LAY) { const u = (ph + n * st.p(t)) % 1, x = -80 + u * (W + 160); laBoDe(g, x, re(x, y) + 26 * Math.sin(u * 9 + a), s, a + d * u * TAU, smooth(0, .06, u) * (1 - smooth(.94, 1, u)), ["#8a5a24", "#D39A44", "rgba(255,230,170,.7)"]); }
    for (const [c, ph, y, d] of KC) { const u = (ph + st.p(t)) % 1, x = -160 + u * (W + 320); g.save(); g.translate(x, re(x, y) + 14 * Math.sin(u * 14)); g.rotate(-.12 * d + .2 * Math.sin(u * 11)); g.drawImage(c, -95, -55); g.restore(); }
    co(t, 1330, 9999);
    ke(st, t, "PHÁP CÚ · KỆ 81");
    st.type("Kinh Pháp Cú, phẩm Hiền Trí · HT Thích Minh Châu dịch", 500, 1560, { size: 26, weight: 500, color: NGA, a: .6 });
    st.finish(.04, .45);
  };
}
