// FS · "Tam Tai của bạn rơi vào ba năm nào?" · bảng sống, lặp vòng. Một mặt la bàn đồng trên nền chàm.
// Vòng trong là tuổi (mỗi cánh một nhóm tam hợp), vòng ngoài là mười hai năm; cánh nào chạm ba ô nào thì đó là ba năm Tam Tai của cánh ấy.
// Bốn cung ghép kín vòng: đó cũng là lời đáp cho "vì sao ba năm". Dữ kiện: st.tm.bang.tam_tai (fs_calendar).
import { clamp, lerp, smooth, outBack, pulse, rng, mk, W, H } from "../lib/stage.js";
import { PF, TAU, NGA, nen, anh, qua } from "../lib/kenh2d.js";
export const fonts = ["Playfair Display"];
const CX = 495, CY = 862, R0 = 84, R1 = 282, R2 = 314, R3 = 454, RB = 298;      // cánh trong, rãnh bi, vòng ngoài
const MAU = [["#A9E3C2", "#4FA27C"], ["#F6D98C", "#C4913A"], ["#F5B59C", "#C76B4C"], ["#B5D3F5", "#5C86BD"]], MUC = "#0b1420", VANG = "#E8C36A";
const goc = i => (i * 30 - 90) * Math.PI / 180, quat = (g, a, b, r0, r1) => { g.beginPath(); g.arc(CX, CY, r1, a, b); g.arc(CX, CY, r0, b, a, true); g.closePath(); };

export async function init(st) {
  const g = st.g, B = st.tm.bang.tam_tai, le = .012;
  const NEN = nen("#0a1220", [[CX, CY, 900, "rgba(58,98,150,.55)"], [540, 60, 700, "rgba(232,195,106,.14)"]], { seed: 4, ve: (q, r) => {
    q.strokeStyle = VANG; for (const [k, a] of [[464, .5], [472, .22]]) { q.globalAlpha = a; q.lineWidth = 2; q.beginPath(); q.arc(CX, CY, k, 0, TAU); q.stroke(); }
    for (let i = 0; i < 120; i++) { const a = i / 120 * TAU, d = i % 10 ? 464 : 458; q.globalAlpha = .45; q.beginPath(); q.moveTo(CX + Math.cos(a) * d, CY + Math.sin(a) * d); q.lineTo(CX + Math.cos(a) * 472, CY + Math.sin(a) * 472); q.stroke(); }
    for (let i = 0; i < 150; i++) { q.globalAlpha = r() * .5; q.fillStyle = r() < .6 ? VANG : "#cfe0f5"; q.beginPath(); q.arc(r() * W, r() * H, .6 + r() * 1.5, 0, TAU); q.fill(); } q.globalAlpha = 1; } });
  // mỗi nhóm một tấm vẽ sẵn: cánh tuổi + cung ba năm, để nháy riêng từng nhóm
  const TAM = B.nhom.map((n, k) => anh(W, H, q => {
    const [sang, dam] = MAU[k], gi = n.nam.map(x => x.i), a0 = goc(gi[0]) - Math.PI / 12, a1 = a0 + Math.PI / 2, m = (a0 + a1) / 2;
    const nuoc = q.createRadialGradient(CX, CY, R0, CX, CY, R3); nuoc.addColorStop(0, dam); nuoc.addColorStop(.6, sang); nuoc.addColorStop(1, dam);
    q.save(); q.shadowColor = "rgba(0,0,0,.6)"; q.shadowBlur = 22; q.shadowOffsetY = 8; q.fillStyle = "#14243a"; quat(q, a0 + le * 2, a1 - le * 2, R0, R1); q.fill(); q.fillStyle = nuoc; quat(q, a0 + le, a1 - le, R2, R3); q.fill(); q.restore();
    q.strokeStyle = sang; q.lineWidth = 3.5; quat(q, a0 + le * 2, a1 - le * 2, R0, R1); q.stroke();
    q.strokeStyle = "rgba(11,20,32,.55)"; q.lineWidth = 3; for (const d of [1, 2]) { const a = a0 + d * Math.PI / 6; q.beginPath(); q.moveTo(CX + Math.cos(a) * R2, CY + Math.sin(a) * R2); q.lineTo(CX + Math.cos(a) * R3, CY + Math.sin(a) * R3); q.stroke(); }
    n.nam.forEach(x => { const a = goc(x.i), X = CX + Math.cos(a) * 384, Y = CY + Math.sin(a) * 384; st.type(x.chi, X, Y + 2, { g: q, size: 48, weight: 800, color: MUC, halo: null }); st.type(String(x.nam), X, Y + 41, { g: q, size: 34, weight: 700, color: MUC, halo: null, a: .85 }); });
    const X = CX + Math.cos(m) * 186, Y = CY + Math.sin(m) * 182; n.tuoi.forEach((c, i) => st.type(c, X, Y + 18 + (i - 1) * 57, { g: q, size: 55, font: PF, weight: 700, color: sang, halo: null }));
  }));
  const T = { trong: st.cue(0, "tìm"), ngoai: st.cue(1), mau: st.cue(1, "cùng"), a: st.cue(2, "Thân"), ga: st.cue(2, "gặp"), b: st.cue(2, "Hợi"), gb: st.cue(2, "gặp", 2), visao: st.cue(3), bon: st.cue(3, "bốn"), ba: st.cue(3, "giữ"), qua: st.cue(4) };
  const kA = B.nhom.findIndex(n => n.tuoi.includes("Thân")), kB = B.nhom.findIndex(n => n.tuoi.includes("Hợi")), iA = B.nhom[kA].nam[0].i, iB = B.nhom[kB].nam[0].i;
  const D = st.dur, BI = [[0, iB], [T.ga, iA + 12], [T.b - .1, iA + 14], [T.gb, iB + 12], [T.visao, iB + 14], [T.qua, iB + 22], [D, iB + 24]];
  // độ nháy của nhóm k: lần lượt ở câu 2 và ở "bốn nhóm", riêng hai nhóm ví dụ thì sáng lâu
  const nhay = (k, t) => Math.max(...[T.mau, T.bon].map(c => pulse(c + k * .22, c + k * .22 + .55, t, .2)), k === kA ? pulse(T.a - .1, T.b - .05, t, .25) : 0, k === kB ? pulse(T.b - .05, T.visao, t, .25) : 0);
  const vd = t => pulse(T.a - .2, T.visao + .1, t, .3);
  return t => {
    g.drawImage(NEN, 0, 0);
    st.type("ĐỦ MƯỜI HAI TUỔI", 495, 118, { size: 30, weight: 700, color: VANG, track: 6, a: .9 });
    st.type("TAM TAI CỦA BẠN", 495, 230, { size: 98, font: PF, weight: 700, color: NGA });
    st.type("trong: tuổi bạn · ngoài: năm Tam Tai", 495, 310, { size: 42, weight: 600, color: VANG });
    TAM.forEach((c, k) => { const s = nhay(k, t), z = 1 + .028 * s; g.save(); g.globalAlpha = 1 - .55 * vd(t) * (1 - Math.min(1, s * 1.4)); g.translate(CX, CY); g.scale(z, z); g.translate(-CX, -CY); if (s > 0) { g.shadowColor = MAU[k][0]; g.shadowBlur = 34 * s; } g.drawImage(c, 0, 0); g.restore(); });
    // rãnh bi: hạt đi qua từng năm, để lại vệt
    const u = qua(BI, t);
    for (let j = 7; j >= 0; j--) { const a = goc(u - j * .13), X = CX + Math.cos(a) * RB, Y = CY + Math.sin(a) * RB; g.save(); g.globalAlpha = j ? .34 * (1 - j / 8) : 1; g.fillStyle = j ? VANG : "#FFF3CC"; g.shadowColor = VANG; g.shadowBlur = j ? 0 : 26; g.beginPath(); g.arc(X, Y, j ? 10 - j * .7 : 14, 0, TAU); g.fill(); g.restore(); }
    // trục giữa: đồng tiền tròn, chữ TUỔI
    g.save(); const q = g.createRadialGradient(CX - 20, CY - 24, 6, CX, CY, 72); q.addColorStop(0, "#fff0bd"); q.addColorStop(.5, "#d9a948"); q.addColorStop(1, "#7d5516"); g.fillStyle = q; g.shadowColor = "#000"; g.shadowBlur = 20; g.beginPath(); g.arc(CX, CY, 70, 0, TAU); g.fill(); g.restore(); st.type("TUỔI", CX, CY + 15, { size: 43, weight: 800, color: "#3a2408", halo: null });
    st.type("Để tham khảo · sinh trước Tết thì tính năm âm trước", 495, 1560, { size: 26, weight: 500, color: NGA, a: .5, halo: null });
    st.captions(t, { y: 1462, x: 495 }); st.finish(.05, .35);
  };
}
