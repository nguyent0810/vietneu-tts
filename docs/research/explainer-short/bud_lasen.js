// BUD · Short "Sầu rơi như giọt nước lá sen" (Pháp Cú 336) · khuôn K2 "thẻ kệ sống", lặp vòng.
// Khung 0 đã đủ bốn dòng kệ, như thẻ kệ đang chạy tốt của kênh. Phần explainer là chính vật mà bài kệ đem ra ví:
// giọt nước rơi xuống lá sen, không thấm, lăn đi, rơi khỏi lá; lá bật lại như chưa có gì. Không vẽ Đức Phật, không vẽ người.
// Chất liệu BUD: nâu trầm, ánh đèn dầu, vàng nghệ, ngà. Chuyển động chậm, không nảy.
import { clamp, lerp, lin, smooth, io, outCubic, rng, mk, W, H } from "../lib/stage.js";
export const fonts = ["Playfair Display"];
const PF = "Playfair Display", TAU = Math.PI * 2, NGA = "#F6EAD0", NGHE = "#F0B24A";
const LX = 480, LY = 1075, RX = 450, RY = 172;               // tâm và hai bán kính của lá sen (nhìn chéo từ trên)
const KE = ["Ai sống trong đời này,", "ái dục được hàng phục,", "sầu rơi khỏi người ấy,", "như giọt nước lá sen."];

function nen() {
  const c = mk(W, H), g = c.getContext("2d"), r = rng(41);
  g.fillStyle = "#170d07"; g.fillRect(0, 0, W, H);
  let q = g.createRadialGradient(540, 250, 60, 540, 520, 1500); q.addColorStop(0, "rgba(240,178,74,.5)"); q.addColorStop(.28, "rgba(150,88,34,.34)"); q.addColorStop(1, "rgba(23,13,7,0)"); g.fillStyle = q; g.fillRect(0, 0, W, H);
  q = g.createLinearGradient(0, 900, 0, H); q.addColorStop(0, "rgba(20,34,30,0)"); q.addColorStop(.35, "rgba(22,40,36,.85)"); q.addColorStop(1, "#0a1412"); g.fillStyle = q; g.fillRect(0, 900, W, H - 900);       // mặt ao tối
  for (let i = 0; i < 1500; i++) { g.globalAlpha = r() * .045; g.fillStyle = r() < .5 ? "#fff1d0" : "#000"; g.fillRect(r() * W, r() * H, 1 + r() * 80, 1); }
  g.globalAlpha = 1; return c;
}
function laSen() {                                           // lá sen vẽ sẵn: đĩa xanh rêu, gân toả từ rốn, mép gợn, một khe xẻ
  const c = mk(W, 600), g = c.getContext("2d"), r = rng(7), cy = 260;
  g.save(); g.translate(LX, cy); g.scale(1, RY / RX);
  g.shadowColor = "rgba(0,0,0,.65)"; g.shadowBlur = 50; g.shadowOffsetY = 60;
  g.beginPath(); for (let i = 0; i <= 180; i++) { const a = i / 180 * TAU, k = 1 + .028 * Math.sin(a * 9) + .016 * Math.sin(a * 23 + 1), xe = Math.abs(a - 5.5) < .07 ? .55 + Math.abs(a - 5.5) * 6.4 : 1; g.lineTo(Math.cos(a) * RX * k * xe, Math.sin(a) * RX * k * xe); } g.closePath();
  const q = g.createRadialGradient(-90, -150, 30, 0, 0, RX * 1.05); q.addColorStop(0, "#8FB26A"); q.addColorStop(.5, "#4E7A4A"); q.addColorStop(1, "#24452F"); g.fillStyle = q; g.fill(); g.shadowColor = "transparent";
  g.strokeStyle = "rgba(210,232,170,.5)"; g.lineWidth = 3; g.stroke();
  g.lineCap = "round"; for (let i = 0; i < 22; i++) { const a = i / 22 * TAU + .08; g.strokeStyle = `rgba(214,236,176,${.2 + r() * .16})`; g.lineWidth = 2.4; g.beginPath(); g.moveTo(Math.cos(a) * 14, Math.sin(a) * 14); g.quadraticCurveTo(Math.cos(a + .05) * RX * .55, Math.sin(a + .05) * RX * .55, Math.cos(a) * RX * .96, Math.sin(a) * RX * .96); g.stroke(); }
  g.fillStyle = "rgba(226,240,190,.6)"; g.beginPath(); g.arc(0, 0, 12, 0, TAU); g.fill();
  g.restore(); return c;
}
function giot(g, x, y, r, a = 1, dai = 1) {                  // giọt nước: bóng dưới, thân trong, đốm sáng
  if (a <= 0 || r <= 0) return; g.save(); g.globalAlpha = a; g.translate(x, y); g.scale(1, dai);
  g.fillStyle = "rgba(0,0,0,.28)"; g.beginPath(); g.ellipse(4, r * .55, r * .95, r * .34, 0, 0, TAU); g.fill();
  const q = g.createRadialGradient(-r * .3, -r * .4, r * .1, 0, 0, r); q.addColorStop(0, "rgba(255,255,255,.95)"); q.addColorStop(.35, "rgba(214,236,240,.7)"); q.addColorStop(1, "rgba(120,170,170,.42)"); g.fillStyle = q; g.beginPath(); g.arc(0, 0, r, 0, TAU); g.fill();
  g.strokeStyle = "rgba(255,255,255,.75)"; g.lineWidth = 2; g.stroke(); g.fillStyle = "#fff"; g.beginPath(); g.ellipse(-r * .34, -r * .4, r * .2, r * .12, -.6, 0, TAU); g.fill(); g.restore();
}

export async function init(st) {
  const g = st.g, NEN = nen(), LA = laSen(), R = rng(3), D = st.dur;
  const BUI = Array.from({ length: 46 }, () => [R() * W, R() * H * .8, 1 + R() * 2.2, .25 + R() * .6, R() * TAU, 1 + Math.floor(R() * 2)]);
  // mốc của một vòng: rơi → đậu → lăn → rời lá → vòng nước → lặng. Gắn vào hai câu kệ khi có giọng; không giọng thì vẫn theo các mốc này.
  const T = { roi: .3, cham: 1.3, lan: D * .3, mep: D * .56, nuoc: D * .625 };         // có giọng thật thì đổi lan = st.cue(1), mep = st.cue(1, "rơi") + .9
  const DAU = [LX - 60, LY - 30], MEP = [LX + RX * .93, LY + RY * .42], AO = [MEP[0] + 34, LY + 330];
  return t => {
    g.drawImage(NEN, 0, 0);
    for (const [x, y, z, a, ph, n] of BUI) { g.globalAlpha = a * (.35 + .3 * Math.sin(st.vong(t, n, ph / TAU))); g.fillStyle = "#FFE2A6"; g.beginPath(); g.arc(x + Math.sin(st.vong(t, 1, ph)) * 14, y + Math.cos(st.vong(t, 1, ph * .7)) * 22, z, 0, TAU); g.fill(); }
    g.globalAlpha = 1;
    // ---- bốn dòng kệ: đủ ngay từ khung 0, dòng đang ứng với hình thì sáng hơn ----
    st.type("PHÁP CÚ · KỆ 336", 500, 190, { size: 30, weight: 700, color: NGHE, track: 7, a: .9 });
    const sang = [1 - smooth(T.cham, T.cham + .8, t) * .0, 1, smooth(T.lan - .2, T.lan + .5, t), smooth(T.mep - .5, T.mep, t)];
    KE.forEach((s, i) => { const k = i < 2 ? 0 : sang[i] * (1 - st.ve(t, .6)); st.type(s, 500, 330 + i * 104, { size: 72, font: PF, weight: i === 3 ? 700 : 500, italic: i < 3, color: i === 3 ? NGHE : NGA, a: .86 + .14 * k, halo: "rgba(0,0,0,.6)", blur: 18 + 20 * k }); });
    // ---- lá sen: lún nhẹ khi giọt đậu, nghiêng theo giọt lăn, bật lại khi giọt rời ----
    const nang = smooth(T.cham, T.cham + .25, t) * (1 - smooth(T.mep, T.mep + .9, t)), lanK = io(T.lan, T.mep, t), ngh = nang * (.012 + .05 * lanK) + Math.sin(st.vong(t, 2)) * .006;
    g.save(); g.translate(LX, LY); g.rotate(ngh); g.translate(-LX, -LY); g.drawImage(LA, 0, LY - 260 + nang * 7);
    // giọt trên lá (vẽ trong hệ của lá để cùng nghiêng)
    const pos = [lerp(DAU[0], MEP[0], lanK ** 1.6), lerp(DAU[1], MEP[1], lanK ** 1.6) + nang * 7];
    if (t < T.cham) { const k = lin(T.roi, T.cham, t) ** 2; giot(g, DAU[0], lerp(700, DAU[1] - 34, k), 42, smooth(T.roi, T.roi + .3, t), 1.22 - .2 * k); }
    else if (t < T.mep) { const dap = 1 - .22 * Math.exp(-(t - T.cham) * 7) * Math.cos((t - T.cham) * 16); giot(g, pos[0], pos[1] - 34, 46, 1, dap * .86);
      const tia = lin(T.cham, T.cham + .5, t); if (tia < 1) for (let i = 0; i < 7; i++) { const a = -Math.PI * (i + .5) / 7; giot(g, DAU[0] + Math.cos(a) * tia * 120, DAU[1] - 20 + Math.sin(a) * tia * 80 + tia * tia * 60, 7 * (1 - tia), 1 - tia); } }
    g.restore();
    // ---- giọt rời lá, rơi xuống ao, vòng nước lan rồi lặng ----
    if (t >= T.mep && t < T.nuoc) { const k = lin(T.mep, T.nuoc, t); giot(g, lerp(MEP[0], AO[0], k), lerp(MEP[1] - 26, AO[1], k * k), 42 - 6 * k, 1, 1 + .3 * k); }
    for (let i = 0; i < 3; i++) { const k = lin(T.nuoc + i * .35, T.nuoc + i * .35 + 2.2, t); if (k <= 0 || k >= 1) continue; g.save(); g.globalAlpha = (1 - k) ** 1.5 * .7; g.strokeStyle = "#DDEFE6"; g.lineWidth = 3.5 - 2 * k; g.beginPath(); g.ellipse(AO[0], AO[1], 30 + k * 250, 8 + k * 62, 0, 0, TAU); g.stroke(); g.restore(); }
    st.type("Trích Kinh Pháp Cú, phẩm Tham Ái", 500, 1556, { size: 26, weight: 500, color: NGA, a: .5, halo: null });
    st.finish(.05, .5);                                       // không gọi st.captions: bài kệ đã nằm trên hình
  };
}
