// FS · "Bảng hợp xung mười hai chi" · bảng sống, lặp vòng. Lụa tím thêu chỉ: mười hai miếng vải, sợi ngang là hợp, sợi chéo qua nút giữa là xung.
// Xếp hai cột như trải thẳng vòng mười hai chi: cùng hàng là lục hợp, đối qua tâm là lục xung. Dữ kiện: st.tm.bang.hop_xung (fs_calendar).
import { clamp, lerp, lin, smooth, outCubic, pulse, rng, fbm, W, H } from "../lib/stage.js";
import { PF, TAU, NGA, anh, diem, doc, o } from "../lib/kenh2d.js";
export const fonts = ["Playfair Display"];
const OW = 306, OH = 142, X = [40, 644], Y0 = 366, BUOC = 158, CX = 495, CY = Y0 + 2.5 * BUOC + OH / 2, NGOC = "#8FE0B8", HONG = "#F59A86", VANG = "#E9C77B";

export async function init(st) {
  const g = st.g, B = st.tm.bang.hop_xung.hang, R = rng(8);
  const NEN = anh(W, H, q => { q.drawImage(diem(270, 480, (x, y) => { const v = fbm(x * .012 + 2, y * .03, 4), s = .5 + .5 * Math.sin(x * .05 + y * .018 + v * 7), k = clamp(.25 + .5 * s * v * 1.7); return [30 + 62 * k, 10 + 22 * k, 38 + 58 * k]; }, 4), 0, 0); q.globalAlpha = .08; q.strokeStyle = "#f7d9ff"; for (let y = 0; y < H; y += 4) { q.beginPath(); q.moveTo(0, y); q.lineTo(W, y); q.stroke(); }
    q.globalAlpha = .2; q.strokeStyle = VANG; q.lineWidth = 2; for (let i = 0; i < 26; i++) { const x = R() * W, y = 1380 + R() * 500, s = 18 + R() * 30; for (const k of [1, .66, .33]) { q.beginPath(); q.arc(x, y, s * k, Math.PI, 0); q.stroke(); } } q.globalAlpha = 1;
    const v = q.createRadialGradient(CX, CY, 300, CX, CY, 1250); v.addColorStop(0, "rgba(10,2,14,0)"); v.addColorStop(1, "rgba(10,2,14,.78)"); q.fillStyle = v; q.fillRect(0, 0, W, H); });
  const C = B.flatMap((h, i) => h.map((x, c) => ({ ...x, i, c, x: X[c], y: Y0 + i * BUOC, neo: [c ? X[1] : X[0] + OW, Y0 + i * BUOC + OH / 2] })));
  const mieng = (x, m) => anh(OW + 40, OH + 40, q => {        // miếng lụa ngà viền chỉ khâu
    q.translate(20, 16); q.save(); q.shadowColor = "rgba(0,0,0,.6)"; q.shadowBlur = 16; q.shadowOffsetY = 8; q.fillStyle = doc(q, 0, OH, m ? "#fffdf5" : "#f8ecd6", m ? "#ffe9bf" : "#e2caa4"); o(q, 0, 0, OW, OH, 24); q.fill(); q.restore();
    q.save(); q.strokeStyle = m || "#9c6a3e"; q.lineWidth = m ? 6 : 3; q.setLineDash([13, 9]); o(q, 9, 9, OW - 18, OH - 18, 17); q.stroke(); q.restore();
    st.type(x.chi.toUpperCase(), OW / 2, 74, { g: q, size: 72, font: PF, weight: 700, color: "#3a1230", halo: null }); st.type("xung " + x.xung, OW / 2, 119, { g: q, size: 43, weight: 700, color: "#B23A2C", halo: null }); });
  for (const x of C) x.anh = [mieng(x, null), mieng(x, "#2f9c6c"), mieng(x, "#d2503d")];
  const tim = s => C.find(x => x.chi === s), T = { tim: st.cue(0, "Tìm"), ngang: st.cue(1, "ngang"), h1: st.cue(1, "Ngọ"), h2: st.cue(1, "Tý"), cheo: st.cue(2, "chéo"), x1: st.cue(2, "Ngọ"), x2: st.cue(2, "Mão"), visao: st.cue(3), doi: st.cue(3, "đối"), nhuong: st.cue(3, "nhường") };
  const D = st.dur, het = t => 1 - st.ve(t, .5);
  const CAP = B.map(([a, b]) => [a.chi, b.chi]), XUNG = B.map(([a]) => [a.chi, a.xung]);
  const hop = (k, t) => Math.max(pulse(T.ngang - .1 + k * .1, T.ngang + .7 + k * .1, t, .2), CAP[k].includes("Ngọ") ? pulse(T.h1, T.h2, t, .2) : 0, CAP[k].includes("Tý") ? pulse(T.h2 - .05, T.cheo - .3, t, .2) : 0);
  const xg = (k, t) => Math.max(pulse(T.cheo - .1 + k * .1, T.cheo + .75 + k * .1, t, .2), XUNG[k].includes("Ngọ") ? pulse(T.x1, T.x2, t, .2) : 0, XUNG[k].includes("Mão") ? pulse(T.x2 - .05, T.visao, t, .2) : 0, pulse(T.doi - .1, T.nhuong + .3, t, .3) * .9);
  const soi = (P, mau, w, a) => { g.save(); g.globalAlpha = a; g.lineCap = "round"; for (const [c, z] of [["rgba(20,4,24,.7)", w + 5], [mau, w], ["rgba(255,255,255,.45)", w * .25]]) { g.strokeStyle = c; g.lineWidth = z; g.beginPath(); g.moveTo(...P[0]); g.quadraticCurveTo(...P[1], ...P[2]); g.stroke(); } g.restore(); };
  return t => {
    g.drawImage(NEN, 0, 0);
    st.type("MƯỜI HAI CHI · MỘT BẢNG", 495, 112, { size: 30, weight: 700, color: VANG, track: 6, a: .95 });
    st.type("AI HỢP, AI XUNG?", 495, 222, { size: 100, font: PF, weight: 700, color: NGA });
    st.type("ngang hàng", 296, 312, { size: 43, weight: 800, color: NGOC, align: "right" }); st.type("là hợp", 310, 312, { size: 43, weight: 600, color: NGA, align: "left" }); st.type("chéo tâm", 702, 312, { size: 43, weight: 800, color: HONG, align: "right" }); st.type("là xung", 716, 312, { size: 43, weight: 600, color: NGA, align: "left" });
    // ---- sợi chéo (dưới) rồi sợi ngang ----
    XUNG.forEach(([a, b], k) => { const p = tim(a).neo, q = tim(b).neo, s = xg(k, t); soi([p, [CX, CY], q].map(v => [...v]), HONG, 4 + 6 * s, .34 + .66 * s); });
    CAP.forEach(([a, b], k) => { const p = tim(a).neo, q = tim(b).neo, s = hop(k, t), vong = 13 * Math.sin(st.vong(t, 4, k / 6)); soi([p, [CX, p[1] + vong * (1 + s)], q], NGOC, 5 + 7 * s, .62 + .38 * s); const u = ((st.p(t) * 5 + k * .37) % 1), x = lerp(p[0], q[0], u), y = p[1] + 2 * u * (1 - u) * vong * (1 + s); g.save(); g.globalAlpha = Math.sin(u * Math.PI); g.fillStyle = "#EafFF3"; g.shadowColor = NGOC; g.shadowBlur = 18; g.beginPath(); g.arc(x, y, 9, 0, TAU); g.fill(); g.restore(); });
    // ---- câu 4: hai đầu xung đi vào tâm, gặp nhau rồi mỗi bên lùi một bước ----
    const vao = lin(T.doi - .1, T.nhuong - .2, t), lui = smooth(T.nhuong, T.nhuong + .7, t), aX = pulse(T.doi - .2, T.nhuong + 1.2, t, .3) * het(t);
    if (aX > 0) for (const [a, b] of XUNG) for (const n of [tim(a).neo, tim(b).neo]) { const k = (.84 * vao) - .42 * lui; g.save(); g.globalAlpha = aX; g.fillStyle = lui > .5 ? NGOC : "#FFD9CF"; g.shadowColor = lui > .5 ? NGOC : HONG; g.shadowBlur = 22; g.beginPath(); g.arc(lerp(n[0], CX, k), lerp(n[1], CY, k), 10, 0, TAU); g.fill(); g.restore(); }
    // ---- nút thắt giữa ----
    g.save(); g.translate(CX, CY); g.rotate(st.vong(t, 1) / 4 * 4); g.shadowColor = "#000"; g.shadowBlur = 16; for (let i = 0; i < 4; i++) { g.rotate(Math.PI / 2); g.strokeStyle = VANG; g.lineWidth = 7; g.beginPath(); g.ellipse(20, 0, 20, 12, 0, 0, TAU); g.stroke(); } g.fillStyle = "#B23A2C"; g.beginPath(); g.arc(0, 0, 13, 0, TAU); g.fill(); g.restore();
    // ---- mười hai miếng ----
    for (const x of C) { const kh = CAP.findIndex(p => p.includes(x.chi)), kx = XUNG.findIndex(p => p.includes(x.chi)), h = hop(kh, t), v = xg(kx, t), q = pulse(T.tim + x.i * .13 + x.c * .06, T.tim + .7 + x.i * .13 + x.c * .06, t, .25) * .7, s = Math.max(h, v, q); g.save(); g.translate(x.x + OW / 2, x.y + OH / 2); g.scale(1 + .035 * s, 1 + .035 * s); g.drawImage(x.anh[0], -OW / 2 - 20, -OH / 2 - 16); for (const [a, k] of [[Math.max(h, q), 1], [v, 2]]) if (a > .01) { g.globalAlpha = a; g.drawImage(x.anh[k], -OW / 2 - 20, -OH / 2 - 16); } g.restore(); }
    st.type("Dân gian truyền lại, để tham khảo", 495, 1560, { size: 26, weight: 500, color: NGA, a: .6, halo: null });
    st.captions(t, { y: 1462, x: 495 }); st.finish(.04, .3);
  };
}
