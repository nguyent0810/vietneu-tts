// BUD · thẻ kệ Pháp Cú 172 "Như trăng thoát mây che" · lặp vòng, không lời đọc.
// Khung 0 trăng còn nửa sau mây. Mây trôi, trăng ra trọn, mặt hồ sáng dần lên; cuối vòng một dải mây khác trôi qua, về lại lúc đầu.
import { clamp, lerp, smooth, rng, fbm, noise, W, H } from "../lib/stage.js";
import { TAU, NGA, NGHE, diem, doc, nen, ke } from "../lib/kenh2d.js";
export const fonts = ["Playfair Display"];
const MX = 500, MY = 905, MR = 138, HO = 1240;               // trăng, mép hồ

const may = (seed, w, h, day) => diem(w, h, (x, y) => { const u = x / w * 2 - 1, v = y / h * 2 - 1, n = fbm(x * .022 + seed, y * .05 + seed, 5), a = clamp((n * 1.75 - .45 - (u * u) * .75 - (v * v) * .7) * day), s = clamp(.35 + (fbm(x * .022 + seed, (y + 7) * .05 + seed, 4) - n) * 3.2 + .3 * (1 - y / h)); return [lerp(78, 158, s), lerp(90, 168, s), lerp(120, 192, s), a]; }, 4);

export async function init(st) {
  const g = st.g, R = rng(21), D = st.dur;
  const SAO = Array.from({ length: 90 }, () => [R() * W, R() * 1150, .7 + R() * 1.7, R(), 1 + Math.floor(R() * 3)]);
  const NEN = nen("#0a1226", [[MX, MY, 1000, "rgba(66,98,150,.6)"], [500, 120, 700, "rgba(92,66,44,.4)"]], { seed: 3 });
  const NUI = nen("rgba(0,0,0,0)", [], { hat: 0, ve: q => { for (const [y0, b, m, s] of [[1230, 170, "#1b2a44", 2], [1262, 120, "#101b30", 7]]) { q.fillStyle = m; q.beginPath(); q.moveTo(0, HO); for (let x = 0; x <= W; x += 10) q.lineTo(x, Math.min(HO, y0 - b * fbm(x * .005 + s, s, 4) * 1.5 + 40)); q.lineTo(W, HO); q.fill(); } q.fillStyle = doc(q, HO, H, "#16243d", "#070c18"); q.fillRect(0, HO, W, H - HO); } });
  const TRANG = diem(150, 150, (x, y) => { const u = (x - 75) / 73, v = (y - 75) / 73, d = Math.hypot(u, v), n = fbm(x * .035 + 6, y * .035 + 2, 4), k = 1 - .3 * smooth(.44, .72, n) - .12 * d * d; return [255 * k, 246 * k, 214 * k * .97, clamp((1 - d) * 40)]; }, 2);
  const M1 = may(3, 230, 90, 3.4), M2 = may(11, 250, 80, 3), M3 = may(19, 210, 66, 2.6);
  const SONG = Array.from({ length: 46 }, (_, i) => [HO + 10 + i * 5.7 + R() * 3, R(), 1 + Math.floor(R() * 3), R()]);
  const T = { ra: st.cue(1), sang: st.cue(2), thoat: st.cue(3) };
  return t => {
    // k: trăng đã ra khỏi mây bao nhiêu. Dải mây lớn đi hẳn sang phải; dải thứ hai từ trái vào đúng chỗ ấy ở cuối vòng
    const di = smooth(.1, T.thoat, t), ve = smooth(T.thoat + 1.2, D, t), k = clamp(.45 + .55 * smooth(T.ra - .4, T.thoat - .3, t) - .55 * ve);
    g.drawImage(NEN, 0, 0);
    for (const [x, y, z, a, n] of SAO) { g.globalAlpha = (.2 + .5 * a) * (.6 + .4 * Math.sin(st.vong(t, n, a))); g.fillStyle = "#e8efff"; g.beginPath(); g.arc(x, y, z, 0, TAU); g.fill(); }
    g.globalAlpha = 1; for (const [r, a] of [[620, .34], [300, .5]]) { const q = g.createRadialGradient(MX, MY, MR * .8, MX, MY, r); q.addColorStop(0, `rgba(255,236,186,${a * k})`); q.addColorStop(1, "rgba(255,236,186,0)"); g.fillStyle = q; g.fillRect(0, 0, W, H); }
    g.save(); g.shadowColor = `rgba(255,240,200,${.9 * k})`; g.shadowBlur = 60; g.drawImage(TRANG, MX - 150 * .94, MY - 150 * .94, 282, 282); g.restore();
    g.globalAlpha = .55; g.drawImage(M3, -840 + ((st.p(t) + .35) % 1) * (W + 840), 700); g.drawImage(M3, -840 + ((st.p(t) + .85) % 1) * (W + 840), 1010); g.globalAlpha = 1;
    const x1 = 190; g.drawImage(M1, x1 + di * 1000, 800); g.drawImage(M1, x1 - 1000 + ve * 1000, 800); g.drawImage(M2, -560 - 330 * di + 330 * ve, 850);
    g.drawImage(NUI, 0, 0);
    // ---- hồ: vệt trăng rộng và sáng theo k ----
    { const q = g.createRadialGradient(MX, HO, 10, MX, HO, 330); q.addColorStop(0, `rgba(255,233,180,${.4 * k})`); q.addColorStop(1, "rgba(255,233,180,0)"); g.fillStyle = q; g.fillRect(0, HO, W, 340); }
    g.lineCap = "round"; for (const [y, ph, n, z] of SONG) { const xa = (y - HO) / 270, rong = (30 + 150 * xa * z + 40 * xa) * (.35 + .65 * k) * (.55 + .45 * Math.sin(st.vong(t, n + 1, ph))), lech = (ph - .5) * 150 * xa + Math.sin(st.vong(t, n, ph * 2)) * 34 * (.3 + xa); g.globalAlpha = (.1 + .72 * k) * (1 - xa * .85) * (.35 + .65 * z); g.strokeStyle = "#ffe9b4"; g.lineWidth = 2.5 + 3 * xa; g.beginPath(); g.moveTo(MX + lech - rong, y); g.lineTo(MX + lech + rong, y); g.stroke(); }
    g.globalAlpha = 1; ke(st, t, "PHÁP CÚ · KỆ 172");
    st.type("Kinh Pháp Cú, phẩm Thế Gian · HT Thích Minh Châu dịch", 500, 1560, { size: 26, weight: 500, color: NGA, a: .7 });
    st.finish(.04, .4);
  };
}
