// FS · "Số cuối năm sinh cho biết bạn là Can gì" · bảng sống, lặp vòng. Giấy dó sáng, mười thẻ mộc, một bộ đếm năm bằng trống gỗ.
// Mười thẻ đủ từ khung 0. Bộ đếm lăn tới đâu thẻ ấy nhấc lên; lăn đủ mười số thì về đúng thẻ cũ: đó là lý do chỉ cần số cuối.
// Dữ kiện: st.tm.bang.can_so (fs_calendar).
import { clamp, lerp, smooth, pulse, rng, mk, noise, W, H } from "../lib/stage.js";
import { PF, TAU, anh, doc, ngang, nen, o, qua } from "../lib/kenh2d.js";
export const fonts = ["Playfair Display"];
const SON = "#A8281C", MUC = "#2B1B12", GO = "#8a5228", TW = 446, TH = 162, TX = [40, 504], TY = 484, BUOC = 168;
const DX = 247, DY = 292, DW = 118, DH = 150;               // bộ đếm: bốn trống

export async function init(st) {
  const g = st.g, B = st.tm.bang.can_so;
  const NEN = nen("#ecdcb8", [[495, 700, 1100, "rgba(255,250,228,.85)"]], { hat: .05, seed: 6, ve: (q, r) => { for (let i = 0; i < 900; i++) { q.globalAlpha = .05 + r() * .13; q.strokeStyle = r() < .6 ? "#8a6a3a" : "#fffdf0"; q.lineWidth = .7 + r(); const x = r() * W, y = r() * H, a = r() * TAU, l = 8 + r() * 34; q.beginPath(); q.moveTo(x, y); q.quadraticCurveTo(x + Math.cos(a) * l * .5 + 5, y + Math.sin(a) * l * .5, x + Math.cos(a) * l, y + Math.sin(a) * l); q.stroke(); }
    q.globalAlpha = 1; const v = q.createRadialGradient(495, 860, 500, 495, 860, 1250); v.addColorStop(0, "rgba(90,50,20,0)"); v.addColorStop(1, "rgba(90,50,20,.5)"); q.fillStyle = v; q.fillRect(0, 0, W, H); } });
  const the = (d, sang) => anh(TW + 60, TH + 60, q => {      // một thẻ: số in son bên trái, tên Can và ba năm sinh gần nhất bên phải
    const v = B.so[d], r = rng(d + 3); q.translate(30, 26); q.save(); q.shadowColor = sang ? "rgba(120,30,10,.55)" : "rgba(80,45,15,.4)"; q.shadowBlur = sang ? 26 : 12; q.shadowOffsetY = sang ? 14 : 6; q.fillStyle = doc(q, 0, TH, sang ? "#fffaf0" : "#fbf1d9", sang ? "#fbe3b4" : "#efdcb2"); o(q, 0, 0, TW, TH, 14); q.fill(); q.restore();
    q.save(); o(q, 0, 0, TW, TH, 14); q.clip(); for (let i = 0; i < 16; i++) { q.globalAlpha = .05 + r() * .06; q.strokeStyle = GO; q.lineWidth = 1 + r() * 2; const y = r() * TH; q.beginPath(); q.moveTo(0, y); q.bezierCurveTo(140, y + 12 * (r() - .5), 300, y + 12 * (r() - .5), TW, y); q.stroke(); } q.globalAlpha = 1; q.fillStyle = doc(q, 0, TH, "#c23a28", "#8d1d13"); q.fillRect(0, 0, 94, TH); q.restore();
    q.strokeStyle = sang ? SON : "rgba(138,82,40,.55)"; q.lineWidth = sang ? 5 : 2; o(q, 0, 0, TW, TH, 14); q.stroke();
    st.type(String(d), 47, 116, { g: q, size: 104, font: PF, weight: 700, color: "#FFF3D6", halo: null });
    st.type(v.can.toUpperCase(), 111, 82, { g: q, size: 72, font: PF, weight: 700, color: MUC, align: "left", halo: null });
    st.type(`${v.nam[0]}·${v.nam[1] % 100}·${v.nam[2]}`, 111, 137, { g: q, size: 43, weight: 700, color: GO, align: "left", halo: null });
  });
  const THE = B.so.map((_, d) => [the(d, false), the(d, true)]);
  const SO = anh(DW, DH * 11, q => { for (let d = 0; d <= 10; d++) st.type(String(d % 10), DW / 2, d * DH + 117, { g: q, size: 122, font: PF, weight: 700, color: MUC, halo: null }); });
  const T = { k: st.cue(1, "không"), m: st.cue(1, "một"), b: st.cue(1, "bốn"), visao: st.cue(2), muoi: st.cue(2, "mười"), quay: st.cue(2, "quay"), tam: st.cue(3, "Tám"), chin: st.cue(3, "chín"), hai: st.cue(3, "hai"), ba: st.cue(3, "cả") };
  const D = st.dur, N0 = 1960, K = [[0, N0], [T.k - .1, N0 + 10], [T.m - .35, N0 + 10], [T.m, N0 + 11], [T.b - .45, N0 + 11], [T.b, N0 + 14], [T.muoi - .5, N0 + 14], [T.muoi - .1, N0 + 10], [T.quay + .7, N0 + 20], [T.chin - .5, N0 + 20], [T.chin, N0 + 30], [T.hai - .5, N0 + 30], [T.hai, N0 + 40], [D - .75, N0 + 40], [D - .05, N0]];
  const trong = (y, i) => {                                  // trống thứ i (0 = nghìn): chỉ lăn khi mọi số sau nó đang qua 9 → 0
    const p = 10 ** (3 - i), lo = y / p, n = Math.floor(lo + 1e-9), du = y - n * p, f = p === 1 ? du : clamp(du - (p - 1)); return [n % 10, smooth(.15, .85, f)]; };
  return t => {
    g.drawImage(NEN, 0, 0); const y = qua(K, t), so = ((Math.round(y) % 10) + 10) % 10, cung = Math.max(0, pulse(T.tam - .1, D - .7, t, .25));
    st.type("NHÌN MỘT SỐ LÀ BIẾT", 495, 96, { size: 30, weight: 700, color: SON, track: 6, halo: null });
    st.type("SỐ CUỐI NĂM SINH", 495, 228, { size: 96, font: PF, weight: 700, color: MUC, halo: null });
    // ---- bộ đếm năm ----
    g.save(); g.shadowColor = "rgba(70,35,10,.5)"; g.shadowBlur = 24; g.shadowOffsetY = 10; g.fillStyle = doc(g, DY - 18, DY + DH + 18, "#a5683a", "#5d3115"); o(g, DX - 20, DY - 16, DW * 4 + 58, DH + 32, 22); g.fill(); g.restore();
    for (let i = 0; i < 4; i++) { const [n, f] = trong(y, i), x = DX + i * (DW + 6); g.save(); o(g, x, DY, DW, DH, 8); g.clip(); g.fillStyle = i === 3 ? "#ffe9b0" : "#f6e8c8"; g.fillRect(x, DY, DW, DH); g.drawImage(SO, x, DY - (n + f) * DH); g.fillStyle = doc(g, DY, DY + DH, "rgba(60,30,8,.6)", "rgba(60,30,8,0)", "rgba(60,30,8,0)", "rgba(60,30,8,.6)"); g.fillRect(x, DY, DW, DH); g.restore(); }
    g.save(); g.strokeStyle = SON; g.lineWidth = 7; o(g, DX + 3 * (DW + 6) - 2, DY - 2, DW + 4, DH + 4, 10); g.stroke(); g.restore();
    // ---- mười thẻ ----
    const ve = d => { const cot = d < 5 ? 0 : 1, x = TX[cot] - 30, yy = TY + (d % 5) * BUOC - 26, dd = Math.abs(((y - d) % 10 + 15) % 10 - 5), s = smooth(.75, .1, dd) || (1 - smooth(.1, .75, dd)), l = pulse(T.visao + d * .1, T.visao + .5 + d * .1, t, .2) * .8, m = Math.max(s, l); g.drawImage(THE[d][0], x, yy); if (m > .01) { g.save(); g.globalAlpha = m; g.translate(x + TW / 2 + 30, yy + TH / 2 + 26 - 5 * m); g.scale(1 + .035 * m, 1 + .035 * m); g.drawImage(THE[d][1], -TW / 2 - 30, -TH / 2 - 26); g.restore(); } };
    for (let d = 0; d < 10; d++) if (d !== so) ve(d); ve(so);
    // ---- câu cuối: ba năm sinh, cùng một Can ----
    if (cung > 0) B.vi_du.forEach((v, i) => { const c = [T.tam, T.chin, T.hai][i], a = smooth(c - .05, c + .25, t) * cung; if (a <= 0) return; const x = 504 + 223, yy = TY + 60 + i * BUOC; g.save(); g.globalAlpha = a; g.fillStyle = "#8d1d13"; g.shadowColor = "rgba(60,20,5,.6)"; g.shadowBlur = 18; g.shadowOffsetY = 8; o(g, x - 225, yy - 60, 450, 162, 14); g.fill(); g.restore(); st.type(String(v.nam), x, yy + 8, { size: 62, font: PF, weight: 700, color: "#FFE9B0", a, halo: null }); st.type(v.can_chi, x, yy + 72, { size: 52, weight: 700, color: "#FFF6E0", a, halo: null }); });
    st.type("Để tham khảo · sinh trước Tết thì tính năm âm trước", 495, 1560, { size: 26, weight: 600, color: MUC, a: .7, halo: null });
    st.captions(t, { y: 1470, x: 495 }); st.finish(.04, .12);
  };
}
