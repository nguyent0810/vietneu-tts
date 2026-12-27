// BUD · "Mũi tên thứ hai" (Tương Ưng Bộ 36.6) · khuôn hỏi, thấy, lật.
// Hai mũi tên, một thân cây: mũi đầu đã cắm, mũi sau còn đang giương. Tới chỗ "chỉ một mũi" thì mũi sau rời ra, tan thành lá.
// Kinh ví với người trúng tên; ở đây mũi tên cắm vào thân cây, không vẽ ai bị thương.
import { clamp, lerp, lin, smooth, outCubic, pulse, rng, noise, fbm, W, H } from "../lib/stage.js";
import { PF, TAU, NGA, NGHE, THAN, anh, diem, doc, nen, cum, laBoDe } from "../lib/kenh2d.js";
export const fonts = ["Playfair Display"];
const CX = 712, Y1 = 800, Y2 = 1010, DAI = 430;              // mặt vỏ cây bên trái, cao độ hai mũi tên

const than = () => diem(120, 462, (x, y0) => { const y = y0 - 192;                // thân cây cổ thụ: vỏ nứt dọc, sáng từ trái
  const u = (x - 62 - 5 * Math.sin(y * .02)) / (45 + 26 * clamp((y - 205) / 60) ** 2 + 5 * noise(y * .05, 2)); if (Math.abs(u) > 1) return [0, 0, 0, 0];
  const n = fbm(x * .16 + u * 3, y * .028, 4), nut = clamp(Math.abs(fbm(x * .2 + 9, y * .022 + 4, 4) - .47) * 9), s = clamp(.98 - .8 * (u * .5 + .5) + .25 * (n - .5)), k = lerp(.3, 1, clamp((y + 120) / 170)) * (.18 + .95 * s) * (.3 + .7 * nut), reu = clamp((fbm(x * .06, y * .04 + 30, 3) - .5) * 5) * .7; return [lerp(156, 104, reu) * k, lerp(118, 124, reu) * k, lerp(82, 62, reu) * k, clamp((1 - Math.abs(u)) * 14)]; }, 3);
const ten = mau => anh(DAI + 60, 90, q => {                  // mũi tên: đầu sắt bên phải, cán tre, ba phiến lông
  q.translate(20, 45); q.save(); q.shadowColor = "rgba(0,0,0,.55)"; q.shadowBlur = 12; q.shadowOffsetY = 12; q.fillStyle = doc(q, -6, 6, "#f0cf92", "#b57c3c", "#6b431b"); q.fillRect(18, -5.5, DAI - 60, 11); q.restore();
  for (const x of [150, 268]) { q.fillStyle = "rgba(80,46,16,.7)"; q.fillRect(x, -6, 4, 12); }
  for (const d of [-1, 1]) { q.fillStyle = doc(q, 0, d * 30, mau[0], mau[1]); q.beginPath(); q.moveTo(112, d * 4); q.quadraticCurveTo(92, d * 27, 56, d * 32); q.lineTo(4, d * 30); q.lineTo(24, d * 4); q.closePath(); q.fill(); q.strokeStyle = "rgba(20,10,4,.35)"; q.lineWidth = 1.5; for (let i = 0; i < 8; i++) { q.beginPath(); q.moveTo(34 + i * 10, d * 5); q.lineTo(14 + i * 10, d * 29); q.stroke(); } } q.fillStyle = mau[2]; q.fillRect(18, -3, 98, 6);
  q.fillStyle = "#8d1d13"; q.fillRect(DAI - 62, -8, 20, 16); q.fillStyle = doc(q, -16, 16, "#f2f4f2", "#8f9a9c", "#4c5557"); q.beginPath(); q.moveTo(DAI - 44, -5); q.lineTo(DAI - 38, -17); q.lineTo(DAI + 8, 0); q.lineTo(DAI - 38, 17); q.lineTo(DAI - 44, 5); q.closePath(); q.fill(); });

export async function init(st) {
  const g = st.g, R = rng(12), CAY = than(), T1 = ten(["#f4ead2", "#b9a47c", "#6b4a26"]), T2 = ten(["#f08a62", "#a5341f", "#5d160c"]);
  const NEN = nen("#141a14", [[250, 760, 900, "rgba(198,190,120,.42)"], [760, 300, 700, "rgba(96,116,88,.3)"]], { seed: 15, ve: q => {
    for (const [x, w, a] of [[70, 40, .16], [210, 26, .12], [420, 34, .14], [980, 60, .3]]) { q.fillStyle = `rgba(16,24,16,${a * 2})`; q.fillRect(x, 0, w, 1360); }
    q.fillStyle = doc(q, 1290, 1650, "#2a2c18", "#0b0c08"); q.beginPath(); q.moveTo(0, H); for (let x = 0; x <= W; x += 12) q.lineTo(x, 1310 + 26 * noise(x * .008, 5)); q.lineTo(W, H); q.fill(); } });
  const T = { hai: st.cue(0, "hai"), kinh: st.cue(1), dau: st.cue(1, "đầu"), than: st.cue(1, "thân"), thu2: st.cue(2), tam: st.cue(2, "tâm"), chong: st.cue(2, "chống"), hieu: st.cue(3), mot: st.cue(3, "một"), dat: st.cue(4, "đặt"), ban: st.cue(5) };
  const BAN = T.thu2 + .35, TROI = T.mot - .1;                // mũi sau phóng đi; mũi sau rời ra
  const LA = Array.from({ length: 13 }, (_, i) => [i / 13, 150 + R() * 640, 1286 + R() * 30, .55 + R() * .5, R() * TAU, R() * 5]), RUNG = Array.from({ length: 7 }, () => [620 + R() * 330, R(), .5 + R() * .4, R() * TAU]);
  const CO = Array.from({ length: 70 }, () => [600 + R() * 460, 1372 + R() * 26, 30 + R() * 46, (R() - .5) * 40]);
  const run = (t, t0, k) => t < t0 ? 0 : Math.sin((t - t0) * 46) * Math.exp(-(t - t0) * 3.6) * k;
  const cay = t => run(t, BAN + .16, 7) + run(t, 0, 5), muc = (im, x, y, a, al) => { if (al <= 0) return; g.save(); g.globalAlpha = al; g.translate(x, y); g.rotate(a); g.drawImage(im, -DAI - 20, -45); g.restore(); };
  return t => {
    g.drawImage(NEN, 0, 0);
    const b = lin(BAN, BAN + .16, t), roi = smooth(TROI, TROI + 1.5, t), dx = cay(t), GAP = 246 - 26 * Math.sin(t * 1.7) * (1 - b);
    // ---- mũi sau: giương, bay, cắm; rồi lùi ra và nhạt đi ----
    if (t < BAN + .4) { g.save(); g.lineCap = "round"; for (let i = 0; i < 5; i++) { g.globalAlpha = (t < BAN ? .12 + .1 * Math.sin(t * 5 + i) : .7 * (1 - lin(BAN, BAN + .4, t))); g.strokeStyle = "#ffb594"; g.lineWidth = 4; const x = t < BAN ? 20 : 60 + 60 * i; g.beginPath(); g.moveTo(x, Y2 - 40 + i * 20); g.lineTo(x + 90 + 200 * b, Y2 - 40 + i * 20); g.stroke(); } g.restore(); }
    const rx = CX + 26 - GAP * (1 - b) - 190 * roi, ry = Y2 + (t < BAN ? 3 * Math.sin(t * 40) : 0) + 46 * roi;
    // cây che phần đầu mũi tên đã cắm
    muc(T1, CX + 26 + dx * .3, Y1, run(t, 0, .03) + .012 * Math.sin(t * 2.1) - .03, 1); muc(T2, rx + dx * .3, ry, (t >= BAN ? run(t, BAN + .16, .05) : 0) + .2 * roi + .02, 1 - smooth(TROI + .35, TROI + 1.4, t));
    g.drawImage(CAY, 652 + dx, -1); g.save(); g.fillStyle = "rgba(0,0,0,.35)"; g.beginPath(); g.ellipse(840, 1372, 230, 22, 0, 0, TAU); g.fill(); g.restore();
    for (const [y, a, m] of [[Y1, 1, "#FFE9C0"], [Y2, b >= 1 ? 1 - smooth(TROI, TROI + .6, t) : 0, THAN]]) if (a > 0) { const v = y === Y1 ? .35 + .25 * Math.sin(t * 2.4) : .5 + .3 * Math.sin(t * 4); g.save(); g.globalAlpha = a * v; g.strokeStyle = m; g.lineWidth = 4; for (const r of [26, 46]) { g.beginPath(); g.ellipse(CX + 8 + dx, y, r * .7, r, 0, 0, TAU); g.stroke(); } g.restore(); }
    CO.forEach(([x, y, h, n]) => { g.strokeStyle = n > 0 ? "#4a5226" : "#353c1c"; g.lineWidth = 4; g.lineCap = "round"; g.beginPath(); g.moveTo(x, y); g.quadraticCurveTo(x + n * .3, y - h * .6, x + n + 3 * Math.sin(t * 1.4 + x), y - h); g.stroke(); });
    // ---- lá: vài chiếc rụng khi cây rung, cả chùm hiện ra từ mũi tên thứ hai rồi đáp đất ----
    for (const [x, ph, s, a] of RUNG) for (const t0 of [0, T.kinh + .4, BAN + .16, T.chong, T.dat + .2, T.ban + .6]) { const u = (t - t0 - ph * .7) / 2.6; if (u > 0 && u < 1) laBoDe(g, x + Math.sin(u * 7 + a) * 40 - 60 * u, 600 + u * 700, s, a + u * 4, Math.sin(u * Math.PI) * .9, ["#5d6a2c", "#9aa84c", "rgba(230,240,180,.7)"]); }
    for (const [u, x, y, s, a, w] of LA) { const t0 = TROI + .35 + u * .5, k = clamp((t - t0) / (2 + u)); if (k <= 0) continue; const x0 = rx - DAI + u * DAI, e = outCubic(0, 1, k); laBoDe(g, lerp(x0, x, e) + Math.sin(k * 9 + w) * 46 * (1 - k), lerp(ry, y, k * k * .5 + k * .5), s * lerp(.5, 1, clamp(k * 4)), a + k * 5 + .05 * Math.sin(t * 1.5 + w) * k, clamp(k * 6), ["#a5742a", "#e8b85e", "rgba(255,240,190,.8)"]); }
    // ---- tên của từng mũi ----
    const n1 = smooth(T.than - .3, T.than + .1, t), n2 = smooth(T.tam - .3, T.tam + .1, t) * (1 - smooth(TROI, TROI + .5, t)); st.type("đau của thân", 330, Y1 - 52, { size: 54, font: PF, weight: 700, italic: true, color: NGA, a: n1 }); st.type("đau của tâm", 330, Y2 + 96, { size: 54, font: PF, weight: 700, italic: true, color: "#FFB08E", a: n2 });
    st.type("MỘT LỜI VÍ TRONG KINH", 500, 300, { size: 30, weight: 700, color: NGHE, track: 7, a: .9 });
    cum(st, t, "ĐAU HAI LẦN?", -1, T.kinh - .05, { size: 116 });
    const n = pulse(T.kinh, T.thu2 + .1, t, .3); st.type("Kinh Mũi Tên", 500, 460, { size: 92, font: PF, weight: 700, italic: true, color: NGHE, a: n }); st.type("Tương Ưng Bộ 36.6", 500, 534, { size: 42, weight: 600, color: NGA, a: n * .92 });
    cum(st, t, "MŨI THỨ HAI", T.thu2 + .15, T.hieu - .05, { mau: THAN, size: 116 }); cum(st, t, "CHỈ MỘT MŨI", T.hieu + .15, T.dat - .3, { mau: NGHE, size: 116 }); cum(st, t, "ĐẶT XUỐNG", T.dat - .25, T.ban - .05, { mau: NGHE }); cum(st, t, "CÒN BẠN?", T.ban + .1, st.dur + 1);
    st.type("Hình minh hoạ lời ví trong kinh", 500, 1560, { size: 26, weight: 500, color: NGA, a: .5, halo: null });
    st.captions(t, { y: 1462 }); st.finish(.05, .45);
  };
}
