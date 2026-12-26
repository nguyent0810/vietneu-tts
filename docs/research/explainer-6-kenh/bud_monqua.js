// BUD · "Khi bị chửi mắng": lời mắng hoá thành mâm cơm mời khách; khách không nhận thì mâm quay về chủ.
// Phỏng theo Tương Ưng Bộ 7.2 (Akkosa). Không vẽ hình Đức Phật: chỗ Ngài ngồi là toà trống dưới cội bồ đề, có vầng sáng
// (cách mỹ thuật Phật giáo buổi đầu ở Sanchi, Bharhut vẫn làm). Người mắng cũng không vẽ: chỉ có khung cửa nhà ông ta.
import { clamp, lerp, lin, smooth, io, outCubic, rng, mk, W, H } from "../lib/stage.js";
export const fonts = ["Playfair Display"];
const PF = "Playfair Display", TAU = Math.PI * 2, NGA = "#F6EAD0", NGHE = "#F0B24A", TRAM = "#C9B38C", THAN = "#D9623A";
const SAN = 780, TOA = [1530, 690], CUA = [180, 520];

function la(g, x, y, s, a, mau) {                            // lá bồ đề: tim tròn, đuôi nhọn dài
  g.save(); g.translate(x, y); g.rotate(a); g.scale(s, s); g.beginPath(); g.moveTo(0, -22); g.bezierCurveTo(26, -34, 40, -2, 16, 20); g.quadraticCurveTo(6, 30, 2, 52); g.quadraticCurveTo(-4, 30, -16, 20); g.bezierCurveTo(-40, -2, -26, -34, 0, -22); g.closePath();
  g.fillStyle = mau; g.fill(); g.strokeStyle = "rgba(40,26,10,.5)"; g.lineWidth = 1.5; g.stroke(); g.beginPath(); g.moveTo(0, -18); g.lineTo(1, 30); g.strokeStyle = "rgba(255,236,180,.35)"; g.stroke(); g.restore();
}
function nen() {
  const c = mk(W, H), g = c.getContext("2d"), r = rng(31);
  g.fillStyle = "#1f120a"; g.fillRect(0, 0, W, H);
  let q = g.createRadialGradient(TOA[0], 470, 40, TOA[0], 470, 1250); q.addColorStop(0, "rgba(240,176,88,.6)"); q.addColorStop(.3, "rgba(150,90,36,.4)"); q.addColorStop(1, "rgba(31,18,10,0)"); g.fillStyle = q; g.fillRect(0, 0, W, H);
  q = g.createLinearGradient(0, SAN, 0, H); q.addColorStop(0, "#4a2c17"); q.addColorStop(1, "#1a0e07"); g.fillStyle = q; g.fillRect(0, SAN, W, H - SAN);
  g.fillStyle = "rgba(255,220,160,.18)"; g.fillRect(0, SAN, W, 3);
  for (let i = 0; i < 2200; i++) { g.globalAlpha = r() * .05; g.fillStyle = r() < .5 ? "#fff1d0" : "#000"; g.fillRect(r() * W, r() * H, 1 + r() * 90, 1); }
  g.globalAlpha = 1;
  // khung cửa nhà người mắng, bên trong tối
  g.fillStyle = "#0e0704"; g.fillRect(66, 230, 224, SAN - 230); g.fillStyle = "#3b2314"; g.fillRect(40, 220, 36, SAN - 220); g.fillRect(280, 220, 36, SAN - 220); g.fillRect(14, 188, 328, 40);
  g.fillStyle = "rgba(255,220,160,.12)"; g.fillRect(40, 220, 5, SAN - 220); g.fillRect(280, 220, 5, SAN - 220); g.fillRect(14, 188, 328, 4);
  // cội bồ đề
  g.strokeStyle = "#3a2414"; g.lineCap = "round"; g.lineWidth = 46; g.beginPath(); g.moveTo(1810, SAN + 6); g.bezierCurveTo(1790, 560, 1840, 400, 1740, 250); g.stroke(); g.lineWidth = 20; g.beginPath(); g.moveTo(1776, 380); g.bezierCurveTo(1700, 300, 1620, 280, 1540, 240); g.stroke(); g.beginPath(); g.moveTo(1790, 330); g.bezierCurveTo(1820, 240, 1860, 200, 1890, 150); g.stroke();
  // bệ đá
  g.fillStyle = "rgba(0,0,0,.35)"; g.beginPath(); g.ellipse(TOA[0], SAN + 8, 270, 24, 0, 0, TAU); g.fill();
  q = g.createLinearGradient(0, TOA[1], 0, SAN); q.addColorStop(0, "#9b7a52"); q.addColorStop(1, "#5a4129"); g.fillStyle = q; g.beginPath(); g.roundRect(TOA[0] - 220, TOA[1], 440, SAN - TOA[1], 12); g.fill(); g.fillStyle = "rgba(255,236,190,.25)"; g.fillRect(TOA[0] - 214, TOA[1], 428, 4);
  return c;
}
function mam(g, x, y, a, t) {                                // mâm đồng, ba bát cơm, hơi nóng
  if (a <= 0) return; g.save(); g.translate(x, y); g.scale(1.55, 1.55); x = 0; y = 0; g.globalAlpha = a; g.fillStyle = "rgba(0,0,0,.4)"; g.beginPath(); g.ellipse(x, y + 16, 170, 20, 0, 0, TAU); g.fill();
  let q = g.createLinearGradient(0, y - 30, 0, y + 20); q.addColorStop(0, "#E0A14A"); q.addColorStop(1, "#8A5520"); g.fillStyle = q; g.beginPath(); g.ellipse(x, y, 160, 34, 0, 0, TAU); g.fill(); g.strokeStyle = "#F6CF86"; g.lineWidth = 3; g.stroke(); g.fillStyle = "rgba(60,30,8,.35)"; g.beginPath(); g.ellipse(x, y - 2, 132, 24, 0, 0, TAU); g.fill();
  for (const [dx, s] of [[-78, .9], [0, 1.08], [80, .9]]) { const bx = x + dx, by = y - 14; g.fillStyle = "#FFF7E2"; g.beginPath(); g.ellipse(bx, by - 26 * s, 30 * s, 20 * s, 0, Math.PI, 0); g.fill();
    q = g.createLinearGradient(0, by - 28 * s, 0, by + 10); q.addColorStop(0, "#F4E8CC"); q.addColorStop(1, "#BCA77C"); g.fillStyle = q; g.beginPath(); g.moveTo(bx - 40 * s, by - 26 * s); g.quadraticCurveTo(bx - 34 * s, by + 8, bx - 14 * s, by + 8); g.lineTo(bx + 14 * s, by + 8); g.quadraticCurveTo(bx + 34 * s, by + 8, bx + 40 * s, by - 26 * s); g.closePath(); g.fill(); g.strokeStyle = "#A8423A"; g.lineWidth = 2.5; g.beginPath(); g.moveTo(bx - 37 * s, by - 16 * s); g.quadraticCurveTo(bx, by - 8 * s, bx + 37 * s, by - 16 * s); g.stroke();
    g.strokeStyle = "rgba(255,244,220,.4)"; g.lineWidth = 3; g.lineCap = "round"; g.beginPath(); for (let k = 0; k <= 10; k++) { const u = k / 10, px = bx + Math.sin(u * 5 + t * 1.6 + dx) * 9 * u, py = by - 50 * s - u * 70; k ? g.lineTo(px, py) : g.moveTo(px, py); } g.stroke(); }
  g.restore();
}

export async function init(st) {
  const g = st.g, NEN = nen(), R = rng(8);
  const LA = Array.from({ length: 46 }, () => { const u = R(), v = R(); return [1470 + u * 440, 110 + v * 250 - Math.sin(u * 3.1) * 60, .7 + R() * .7, (R() - .5) * 1.2, R() * TAU, R() < .3 ? "#B9A24A" : R() < .5 ? "#8E8A3E" : "#A8923F"]; });
  const MANH = Array.from({ length: 16 }, (_, i) => ({ p: Array.from({ length: 6 }, (_, k) => { const a = k / 6 * TAU + R() * .5, r = (k % 2 ? .45 : 1) * (38 + R() * 46); return [Math.cos(a) * r, Math.sin(a) * r]; }), dx: (R() - .5) * 430, dy: (R() - .5) * 270, q: R() * TAU, v: 1.5 + R() * 3, mau: R() < .5 ? "#8E2A1B" : R() < .6 ? "#D9623A" : "#3a1712", bx: 250 + i * 22 + R() * 30, by: SAN - 10 - (i % 3) * 20 }));
  const BUI = Array.from({ length: 60 }, () => [R() * W, R() * H, 1 + R() * 2.4, .3 + R() * .7, R() * TAU]);
  const c = (i, w, n) => st.cue(i, w, n);
  const T = { mang: c(0, "mắng"), don: c(1, "dọn"), dai: c(1, "đãi"), dung: c(1, "khách", 2) + .15, khong: c(1, "không"), ve: c(2, "vẫn"), loi: c(3), ta: c(3, "ta"), ong: c(3, "ở") };
  const X_HOA = 760, X_DUNG = 960, X_VE = 640, Y_MAM = SAN - 34;

  return t => {
    g.drawImage(NEN, 0, 0);
    for (const [x, y, z, v, f] of BUI) { const py = ((y - t * 12 * v) % H + H) % H; g.globalAlpha = .1 + .14 * (.5 + .5 * Math.sin(t * .8 + f)); g.fillStyle = "#FFE2A8"; g.beginPath(); g.arc(x + Math.sin(t * .4 + f) * 18, py, z, 0, TAU); g.fill(); }
    g.globalAlpha = 1;
    // vầng sáng và toà trống: từ đầu tới cuối không đổi, đó là điều cảnh muốn nói
    const hoi = .5 + .5 * Math.sin(t * .9), hx = TOA[0], hy = 468;
    { const q = g.createRadialGradient(hx, hy, 20, hx, hy, 430); q.addColorStop(0, `rgba(255,224,150,${.34 + .06 * hoi})`); q.addColorStop(.5, "rgba(255,205,120,.1)"); q.addColorStop(1, "rgba(255,205,120,0)"); g.fillStyle = q; g.fillRect(hx - 440, hy - 440, 880, 880);
      g.save(); g.strokeStyle = NGHE; g.shadowColor = NGHE; g.shadowBlur = 22; g.lineWidth = 5; g.globalAlpha = .9; g.beginPath(); g.arc(hx, hy, 168 + 2 * hoi, 0, TAU); g.stroke(); g.lineWidth = 1.5; g.globalAlpha = .5; g.beginPath(); g.arc(hx, hy, 190 + 2 * hoi, 0, TAU); g.stroke(); g.restore();
      const q2 = g.createLinearGradient(0, TOA[1] - 34, 0, TOA[1] + 8); q2.addColorStop(0, "#F3B654"); q2.addColorStop(1, "#B9741F"); g.fillStyle = q2; g.beginPath(); g.ellipse(hx, TOA[1] - 10, 160, 30, 0, 0, TAU); g.fill(); g.strokeStyle = "rgba(90,45,10,.6)"; g.lineWidth = 2; g.stroke(); }
    for (const [x, y, s, a, f, mau] of LA) la(g, x + Math.sin(t * .7 + f) * 3, y, s, a + Math.sin(t * .9 + f) * .06, mau);

    // lời mắng (mảnh nhọn) <-> mâm cơm
    const hoa = io(T.don - .1, T.don + .8, t) * (1 - io(T.loi + .1, T.loi + .9, t));      // 0 = mảnh nhọn, 1 = mâm
    const xm = t < T.loi ? lerp(lerp(X_HOA, X_DUNG, io(T.dai, T.dung, t)), X_VE, io(T.ve, T.ve + 1.5, t)) : X_VE;
    const roi = io(T.loi + .7, T.loi + 2.2, t);                                            // cuối bài: mảnh rơi về bậc cửa
    MANH.forEach((m, i) => {
      const bay = outCubic(T.mang + i * .05, T.mang + i * .05 + 1.3, t); if (bay <= 0) return;
      const lo = [lerp(CUA[0], 800 + m.dx * .9 + (t - T.mang) * 22, bay), lerp(CUA[1], 470 + m.dy, bay) + Math.sin(t * 2 + m.q) * 10];
      const tu = [xm + m.dx * .3, Y_MAM - 50 + m.dy * .12], ve = [m.bx, m.by];
      let x = lerp(lo[0], tu[0], hoa), y = lerp(lo[1], tu[1], hoa), a = 1 - hoa, s = 1 - .6 * hoa, q = m.q + t * m.v * (1 - roi);
      if (t >= T.loi) { const bung = [X_VE + m.dx * .8, 520 + m.dy * .8]; x = lerp(lerp(tu[0], bung[0], 1 - hoa), ve[0], roi); y = lerp(lerp(tu[1], bung[1], 1 - hoa), ve[1], roi * roi); a = (1 - hoa) * (1 - .45 * roi); s = lerp(1 - .6 * hoa, .7, roi); }
      if (a <= .01) return; g.save(); g.translate(x, y); g.rotate(q); g.scale(s, s); g.globalAlpha = a; g.beginPath(); m.p.forEach(([px, py], k) => k ? g.lineTo(px, py) : g.moveTo(px, py)); g.closePath(); g.fillStyle = m.mau; g.shadowColor = "rgba(217,98,58,.6)"; g.shadowBlur = 14 * (1 - roi); g.fill(); g.strokeStyle = "rgba(255,170,120,.5)"; g.lineWidth = 1.5; g.stroke(); g.restore();
    });
    mam(g, xm, Y_MAM, hoa, t);
    // khoảng cách không khép lại giữa mâm và toà
    const dung = smooth(T.dung, T.dung + .4, t) * (1 - smooth(T.ve - .2, T.ve + .3, t));
    if (dung > 0) { g.save(); g.globalAlpha = dung * .8; g.strokeStyle = NGA; g.lineWidth = 3; g.setLineDash([4, 14]); g.lineCap = "round"; g.beginPath(); g.moveTo(X_DUNG + 268, Y_MAM); g.lineTo(TOA[0] - 232, Y_MAM); g.stroke(); g.restore(); }
    const kn = smooth(T.khong, T.khong + .5, t) * (1 - smooth(T.ve + .2, T.ve + .8, t));
    st.type("khách không ăn", X_DUNG, 520, { font: PF, size: 76, weight: 700, color: NGA, a: kn, italic: true });
    if (t > T.ve && t < T.loi + .4) { const k = smooth(T.ve + .1, T.ve + .5, t) * (1 - smooth(T.loi - .2, T.loi + .3, t)), x0 = xm + 290; g.save(); g.globalAlpha = k * .9; g.strokeStyle = NGHE; g.fillStyle = NGHE; g.lineWidth = 5; g.lineCap = "round"; g.beginPath(); g.moveTo(x0 + 150, Y_MAM - 40); g.lineTo(x0 + 10, Y_MAM - 40); g.stroke(); g.beginPath(); g.moveTo(x0 - 8, Y_MAM - 40); g.lineTo(x0 + 22, Y_MAM - 56); g.lineTo(x0 + 22, Y_MAM - 24); g.closePath(); g.fill(); g.restore();
      st.type("vẫn là của chủ nhà", 820, 470, { font: PF, size: 76, weight: 700, color: NGHE, a: k, italic: true }); }
    // câu chốt hai phía
    st.type("KHÔNG NHẬN", 975, 400, { font: PF, size: 100, weight: 900, color: NGA, a: smooth(T.ta, T.ta + .5, t), track: 2 });
    st.type("Ở LẠI VỚI NGƯỜI MẮNG", 760, 620, { font: PF, size: 62, weight: 900, color: THAN, a: smooth(T.ong, T.ong + .6, t), track: 1 });
    st.type("Phỏng theo Tương Ưng Bộ 7.2 · Akkosa", 70, 110, { size: 32, weight: 500, color: TRAM, align: "left", a: smooth(.4, 1.2, t) * .9, halo: null });
    st.captions(t, { hot: "#F4B860", color: "#FFF6E2", size: 46, y: 990, stroke: 8, strokeColor: "rgba(24,12,6,.85)" }); st.finish(.04, .34);
  };
}
