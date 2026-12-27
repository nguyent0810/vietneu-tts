// BUD · "Mâm cơm không ai nhận" (Tương Ưng Bộ 7.2) · khuôn hỏi, thấy, lật.
// Một mâm cơm đi tới chỗ ngồi trống, dừng lại, rồi về đúng chỗ người dọn. Lời mắng đi cùng một đường như thế.
// Không vẽ Đức Phật, không vẽ ai: chỉ có hiên nhà, bồ đoàn trống dưới ánh cửa, cái mâm.
import { clamp, lerp, lin, smooth, io, pulse, rng, W, H } from "../lib/stage.js";
import { PF, TAU, NGA, NGHE, THAN, anh, doc, nen, cum, qua, laBoDe } from "../lib/kenh2d.js";
export const fonts = ["Playfair Display"];
const X = 495, YT = 800, YD = 1176;                          // chỗ ngồi trống ở xa, chỗ người dọn mâm ở gần

function hien(q, r) {                                        // hiên nhà: cửa chấn song sáng phía sau, sàn ván chạy về xa
  q.fillStyle = doc(q, 560, 760, "rgba(0,0,0,0)", "#0d1a17"); q.fillRect(0, 560, W, 200);
  const cx0 = 232, cx1 = 758; q.save(); q.shadowColor = "rgba(255,196,104,.55)"; q.shadowBlur = 90; q.fillStyle = doc(q, 572, 740, "#ffdf9e", "#d9923f"); q.fillRect(cx0, 578, cx1 - cx0, 164); q.restore();
  q.fillStyle = "#24170d"; for (let i = 0; i <= 12; i++) q.fillRect(cx0 + i * (cx1 - cx0) / 12 - 4, 572, 8, 174); q.fillRect(cx0 - 16, 566, cx1 - cx0 + 32, 14); q.fillRect(cx0 - 16, 640, cx1 - cx0 + 32, 8); q.fillRect(cx0 - 16, 738, cx1 - cx0 + 32, 16);
  q.save(); q.beginPath(); q.rect(0, 752, W, H); q.clip(); q.fillStyle = doc(q, 752, 1600, "#5a3a20", "#2b1a0e", "#120a06"); q.fillRect(0, 752, W, H);
  for (let i = -16; i <= 16; i++) { q.strokeStyle = "rgba(10,5,2,.6)"; q.lineWidth = 3; q.beginPath(); q.moveTo(X + i * 44, 752); q.lineTo(X + i * 190, H); q.stroke(); q.strokeStyle = "rgba(255,206,140,.09)"; q.beginPath(); q.moveTo(X + i * 44 + 3, 752); q.lineTo(X + i * 190 + 6, H); q.stroke(); }
  const s = q.createLinearGradient(0, 752, 0, 1120); s.addColorStop(0, "rgba(255,196,110,.5)"); s.addColorStop(1, "rgba(255,196,110,0)"); q.fillStyle = s; q.beginPath(); q.moveTo(cx0, 752); q.lineTo(cx1, 752); q.lineTo(cx1 + 130, 1120); q.lineTo(cx0 - 130, 1120); q.fill();
  q.fillStyle = "rgba(20,10,4,.35)"; for (let i = 1; i < 12; i++) { const a = cx0 + i * (cx1 - cx0) / 12, b = cx0 - 130 + i * (cx1 - cx0 + 260) / 12; q.beginPath(); q.moveTo(a - 4, 752); q.lineTo(a + 4, 752); q.lineTo(b + 8, 1120); q.lineTo(b - 8, 1120); q.fill(); } q.restore();
}
const boDoan = () => anh(460, 200, q => {                    // bồ đoàn cói tết vòng, viền vải nghệ, một lá bồ đề khô
  q.translate(230, 96); q.fillStyle = "rgba(0,0,0,.5)"; q.beginPath(); q.ellipse(0, 26, 214, 62, 0, 0, TAU); q.fill(); q.fillStyle = "#8a4a1c"; q.beginPath(); q.ellipse(0, 14, 200, 58, 0, 0, TAU); q.fill(); q.fillStyle = "#c98232"; q.beginPath(); q.ellipse(0, 0, 200, 56, 0, 0, TAU); q.fill();
  for (let k = 0; k < 9; k++) { const R = 182 - k * 20; q.strokeStyle = k % 2 ? "#dcb873" : "#b98a48"; q.lineWidth = 11; q.setLineDash([9, 5]); q.beginPath(); q.ellipse(0, 0, R, R * .28, 0, 0, TAU); q.stroke(); } q.setLineDash([]); });
function bat(q, x, y, r, cao, men, trong) {                  // bát sứ: thân, miệng, vành lam; trong(q) vẽ thứ đựng bên trong
  const e = r * .36; q.save(); q.translate(x, y); q.fillStyle = "rgba(0,0,0,.35)"; q.beginPath(); q.ellipse(4, cao + 4, r * .72, e * .7, 0, 0, TAU); q.fill();
  const s = q.createLinearGradient(-r, 0, r, 0); men.forEach((c, i) => s.addColorStop(i / (men.length - 1), c)); q.fillStyle = s; q.beginPath(); q.moveTo(-r, 0); q.bezierCurveTo(-r * .94, cao * .8, -r * .5, cao, -r * .42, cao + 3); q.quadraticCurveTo(0, cao + e * .5, r * .42, cao + 3); q.bezierCurveTo(r * .5, cao, r * .94, cao * .8, r, 0); q.closePath(); q.fill();
  q.strokeStyle = "rgba(52,92,120,.75)"; q.lineWidth = 3; q.beginPath(); q.ellipse(0, cao * .34, r * .93, e * .95, 0, .12, Math.PI - .12); q.stroke(); q.beginPath(); q.ellipse(0, cao * .5, r * .84, e * .85, 0, .2, Math.PI - .2); q.stroke();
  q.fillStyle = "#e9e2cf"; q.beginPath(); q.ellipse(0, 0, r, e, 0, 0, TAU); q.fill(); q.save(); q.beginPath(); q.ellipse(0, 1, r * .91, e * .86, 0, 0, TAU); q.clip(); trong(q, r, e); q.restore(); q.strokeStyle = "rgba(255,255,255,.8)"; q.lineWidth = 2; q.beginPath(); q.ellipse(0, 0, r, e, 0, Math.PI, TAU); q.stroke(); q.restore();
}
const mam = () => anh(720, 330, q => {                       // mâm đồng, bát cơm, canh, đĩa rau, đậu, đũa
  const r = rng(5), SU = ["#a9b8b4", "#f4f1e4", "#cfd6cf", "#8c9c9a"]; q.translate(360, 170);
  q.save(); q.shadowColor = "rgba(0,0,0,.7)"; q.shadowBlur = 34; q.shadowOffsetY = 24; q.fillStyle = "#5d3a10"; q.beginPath(); q.ellipse(0, 18, 330, 122, 0, 0, TAU); q.fill(); q.restore();
  const v = q.createLinearGradient(-330, -60, 330, 90); ["#7a4d15", "#f3cf7c", "#b57a26", "#ffe6a4", "#8a5a1a"].forEach((c, i) => v.addColorStop(i / 4, c)); q.fillStyle = v; q.beginPath(); q.ellipse(0, 0, 332, 122, 0, 0, TAU); q.fill(); const l = q.createRadialGradient(-90, -40, 10, 0, 0, 320); l.addColorStop(0, "#e8b95c"); l.addColorStop(1, "#8b5a1c"); q.fillStyle = l; q.beginPath(); q.ellipse(0, 4, 304, 106, 0, 0, TAU); q.fill();
  q.strokeStyle = "rgba(90,52,10,.5)"; q.lineWidth = 2; for (const k of [.93, .55, .5]) { q.beginPath(); q.ellipse(0, 4, 304 * k, 106 * k, 0, 0, TAU); q.stroke(); }
  bat(q, 6, -66, 82, 40, SU, (z, R, e) => { z.fillStyle = "#c88a35"; z.fillRect(-R, -e, 2 * R, 2 * e); for (let i = 0; i < 26; i++) { z.fillStyle = r() < .5 ? "#7da24a" : "#f0d48a"; z.beginPath(); z.ellipse((r() * 2 - 1) * R, (r() * 2 - 1) * e, 6, 3, r() * 3, 0, TAU); z.fill(); } });
  bat(q, 186, -8, 84, 22, SU, (z, R, e) => { z.fillStyle = "#3f6b2d"; z.fillRect(-R, -e, 2 * R, 2 * e); for (let i = 0; i < 60; i++) { z.strokeStyle = ["#5d9440", "#7fb556", "#2f5524", "#a9cf78"][r() * 4 | 0]; z.lineWidth = 4 + r() * 4; const x = (r() * 2 - 1) * R * .8, y = (r() * 2 - 1) * e * .8; z.beginPath(); z.moveTo(x, y); z.quadraticCurveTo(x + 14, y - 12, x + 30 * (r() - .3), y + 6); z.stroke(); } });
  bat(q, -188, -10, 80, 22, SU, (z, R, e) => { z.fillStyle = "#8a4b1c"; z.fillRect(-R, -e, 2 * R, 2 * e); for (let i = 0; i < 9; i++) { const x = -50 + (i % 5) * 24 + (i > 4 ? 12 : 0), y = i > 4 ? 6 : -12; z.fillStyle = "#c47a2c"; z.fillRect(x, y + 7, 21, 8); z.fillStyle = "#f3cb7f"; z.fillRect(x, y, 21, 9); } });
  bat(q, 8, 34, 94, 54, ["#8fa6a4", "#ffffff", "#dfe5dc", "#7f9492"], (z, R, e) => { z.fillStyle = "#d9d2bd"; z.fillRect(-R, -e, 2 * R, 2 * e); });
  q.save(); q.translate(8, 30); q.fillStyle = "#f6f0df"; q.beginPath(); q.moveTo(-80, 0); q.bezierCurveTo(-64, -50, 64, -50, 80, 0); q.quadraticCurveTo(0, 32, -80, 0); q.fill(); for (let i = 0; i < 170; i++) { const a = r() * TAU, d = Math.sqrt(r()), x = Math.cos(a) * d * 72, y = -12 + Math.sin(a) * d * 22 - (1 - d) * 8; q.fillStyle = r() < .6 ? "#ffffff" : "#ddd3b8"; q.beginPath(); q.ellipse(x, y, 5.5, 2.3, r() * 3, 0, TAU); q.fill(); } q.restore();
  q.lineCap = "round"; for (const d of [0, 13]) { q.strokeStyle = "#3a1c0b"; q.lineWidth = 8; q.beginPath(); q.moveTo(130, 82 + d); q.lineTo(268, 34 + d); q.stroke(); q.strokeStyle = "#b5713a"; q.lineWidth = 4; q.stroke(); }
});

export async function init(st) {
  const g = st.g, NEN = nen("#0e1c19", [[X, 640, 760, "rgba(238,170,84,.4)"], [500, 300, 700, "rgba(60,96,84,.35)"]], { seed: 31, ve: hien }), BD = boDoan(), MAM = mam(), R = rng(9);
  const T = { an: st.cue(0, "ăn"), ve: st.cue(0, "mâm", 2), kinh: st.cue(1), mang: st.cue(1, "mắng"), khong: st.cue(2), hoi: st.cue(2, "hỏi"), dap: st.cue(3, "vẫn"), loi: st.cue(4), nhan: st.cue(4, "không"), olai: st.cue(4, "ở"), ban: st.cue(5) };
  // u: 0 = chỗ người dọn, 1 = sát chỗ ngồi trống. Mâm tới rồi dừng, không bao giờ chạm bồ đoàn
  const U = [[0, .34], [T.an - .1, .86], [T.ve - .1, .86], [T.ve + 1, .0], [T.kinh + .3, .0], [T.mang + .4, .86], [T.dap - .3, .86], [T.dap + .9, 0], [T.loi, 0], [T.nhan - .3, .86], [T.nhan + .3, .86], [T.olai + .9, 0], [st.dur, .06]];
  const cay = t => Math.max(pulse(T.mang - .3, T.khong + .6, t, .4), smooth(T.loi, T.loi + .6, t) * (1 - smooth(T.ban + .4, T.ban + 1.4, t)));      // lúc mâm chở lời mắng
  // cuộn chỉ rối của lời mắng: năm vòng dây khép, mỗi vòng một nhịp
  const ROI = [[3, 5, .2], [4, 3, 1.1], [5, 7, 2.4], [2, 5, .7], [7, 4, 3.1]];
  return t => {
    g.drawImage(NEN, 0, 0); const u = qua(U, t), y = lerp(YD, YT + 96, u), s = lerp(1.02, .66, u), c = cay(t);
    g.drawImage(BD, X - 184, YT - 88, 368, 160); laBoDe(g, X + 34, YT - 22, .62, 1.9 + .05 * Math.sin(t * 1.2), .95, ["#a5742a", "#e3b25a", "rgba(255,240,190,.8)"]);
    const s0 = pulse(T.an - .2, T.ve + .2, t, .3) + pulse(T.hoi - .4, T.dap - .4, t, .3) + pulse(T.nhan - .1, T.olai + .4, t, .3); if (s0 > 0) { g.save(); g.globalAlpha = Math.min(1, s0) * .9; g.strokeStyle = NGHE; g.lineWidth = 4; g.setLineDash([18, 14]); g.lineDashOffset = -t * 30; g.beginPath(); g.ellipse(X, YT + 6, 226, 74, 0, 0, TAU); g.stroke(); g.restore(); }
    g.save(); g.translate(X, y + 5 * Math.sin(t * 2.2) * (1 - .5 * u)); g.scale(s, s); g.drawImage(MAM, -360, -170);
    // hơi cơm nóng, hoặc cuộn chỉ rối đỏ của lời mắng
    if (c < 1) for (let i = 0; i < 4; i++) { const q = (t * .42 + i / 4) % 1; g.globalAlpha = (1 - c) * Math.sin(q * Math.PI) * .42; g.strokeStyle = "#fff4dc"; g.lineWidth = 11 * (1 - q * .5); g.lineCap = "round"; g.beginPath(); for (let j = 0; j <= 10; j++) { const yy = -34 - q * 110 - j * 9; g.lineTo(-42 + i * 34 + Math.sin(yy * .045 + i * 2 + t) * 13, yy); } g.stroke(); }
    if (c > 0) { g.globalAlpha = c; g.lineCap = "round"; g.lineJoin = "round"; const h = g.createRadialGradient(0, -165, 10, 0, -165, 200); h.addColorStop(0, "rgba(217,98,58,.6)"); h.addColorStop(1, "rgba(217,98,58,0)"); g.fillStyle = h; g.fillRect(-200, -365, 400, 400);
      ROI.forEach(([a, b, p], k) => { g.beginPath(); for (let i = 0; i <= 220; i++) { const s = i / 220 * TAU; const w = b * s + p + t * .6, m = (104 - k * 7) * (.62 + .38 * Math.sin(a * s * 2 + k + t * .8)); g.lineTo(m * Math.cos(w), -168 + m * .84 * Math.sin(w * (1 + 2 / b) + k)); } g.closePath(); g.strokeStyle = "rgba(50,8,4,.55)"; g.lineWidth = 9; g.stroke(); g.strokeStyle = ["#ff9a6a", "#d9482c", "#a5271a", "#f06a40", "#c43d24"][k]; g.lineWidth = 5; g.stroke(); }); }
    g.restore();
    st.type("MỘT LỜI VÍ TRONG KINH", 500, 300, { size: 30, weight: 700, color: NGHE, track: 7, a: .9 });
    cum(st, t, "MÂM ẤY VỀ AI?", -1, T.kinh - .1, { size: 112 }); cum(st, t, "BỊ MẮNG", T.mang - .2, T.khong, { mau: THAN });
    const n = pulse(T.khong, T.dap - .3, t, .3); st.type("Tương Ưng Bộ 7.2", 500, 460, { size: 84, font: PF, weight: 700, italic: true, color: NGHE, a: n }); st.type("Đức Phật hỏi ông Bhāradvāja", 500, 530, { size: 42, weight: 600, color: NGA, a: n * .92 });
    cum(st, t, "VẪN CỦA TÔI", T.dap - .1, T.loi - .05); cum(st, t, "KHÔNG NHẬN", T.nhan - .1, T.ban - .05, { mau: NGHE }); cum(st, t, "CÒN BẠN?", T.ban + .1, st.dur + 1);
    st.type("Hình minh hoạ lời ví trong kinh", 500, 1560, { size: 26, weight: 500, color: NGA, a: .5, halo: null });
    st.captions(t, { y: 1462 }); st.finish(.05, .45);
  };
}
