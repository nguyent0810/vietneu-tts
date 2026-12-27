// BUD · Short "Dây đàn căng quá, gảy có ra tiếng không?" (kinh Sona) · khuôn K3 "hỏi, thấy, lật".
// Một vật suốt bài: một sợi dây trên cần đàn gỗ. Căng quá thì đứt, chùng quá thì câm, vừa đủ thì ngân.
// Không vẽ Đức Phật, không vẽ thầy Sona: chỉ có cây đàn dưới ánh đèn dầu và lá bồ đề. Giây 0 dây đã rung và trục đang vặn.
import { clamp, lerp, lin, smooth, io, outCubic, outBack, pulse, rng, mk, W, H } from "../lib/stage.js";
export const fonts = ["Playfair Display"];
const PF = "Playfair Display", TAU = Math.PI * 2, NGA = "#F6EAD0", NGHE = "#F0B24A", THAN = "#D9623A";
const AX = 150, BX = 900, Y = 930, DAI = BX - AX;            // hai ngựa đàn và cao độ dây

function nen() {
  const c = mk(W, H), g = c.getContext("2d"), r = rng(52);
  g.fillStyle = "#1a0f08"; g.fillRect(0, 0, W, H);
  let q = g.createRadialGradient(520, 700, 60, 520, 800, 1300); q.addColorStop(0, "rgba(240,178,74,.46)"); q.addColorStop(.3, "rgba(140,84,34,.32)"); q.addColorStop(1, "rgba(26,15,8,0)"); g.fillStyle = q; g.fillRect(0, 0, W, H);
  for (let i = 0; i < 1500; i++) { g.globalAlpha = r() * .045; g.fillStyle = r() < .5 ? "#fff1d0" : "#000"; g.fillRect(r() * W, r() * H, 1 + r() * 80, 1); }
  g.globalAlpha = 1;
  // cần đàn gỗ: thân dài, vân gỗ, hai ngựa đàn, bầu cộng hưởng bên phải
  g.save(); g.shadowColor = "rgba(0,0,0,.7)"; g.shadowBlur = 40; g.shadowOffsetY = 26;
  q = g.createLinearGradient(0, Y + 30, 0, Y + 120); q.addColorStop(0, "#9a6a3a"); q.addColorStop(.5, "#6e4522"); q.addColorStop(1, "#3c2411"); g.fillStyle = q; g.beginPath(); g.roundRect(60, Y + 34, 900, 78, 30); g.fill();
  g.beginPath(); g.ellipse(800, Y + 150, 150, 120, 0, 0, TAU); q = g.createRadialGradient(760, Y + 100, 10, 800, Y + 150, 160); q.addColorStop(0, "#b07a40"); q.addColorStop(1, "#4a2c14"); g.fillStyle = q; g.fill(); g.restore();
  g.fillStyle = "#1a0d06"; g.beginPath(); g.ellipse(800, Y + 150, 46, 38, 0, 0, TAU); g.fill(); g.strokeStyle = "rgba(240,190,110,.5)"; g.lineWidth = 3; g.stroke();
  g.save(); g.beginPath(); g.roundRect(60, Y + 34, 900, 78, 30); g.clip(); for (let i = 0; i < 26; i++) { g.strokeStyle = `rgba(40,20,6,${.1 + r() * .16})`; g.lineWidth = 1 + r() * 2; const y0 = Y + 38 + r() * 70; g.beginPath(); g.moveTo(60, y0); g.bezierCurveTo(300, y0 + (r() - .5) * 16, 650, y0 + (r() - .5) * 16, 960, y0 + (r() - .5) * 8); g.stroke(); } g.fillStyle = "rgba(255,226,170,.22)"; g.fillRect(60, Y + 36, 900, 4); g.restore();
  for (const x of [AX, BX]) { g.fillStyle = "#e9d2a4"; g.beginPath(); g.moveTo(x - 16, Y + 36); g.lineTo(x - 5, Y - 2); g.lineTo(x + 5, Y - 2); g.lineTo(x + 16, Y + 36); g.closePath(); g.fill(); g.strokeStyle = "rgba(60,36,12,.6)"; g.lineWidth = 2; g.stroke(); }
  return c;
}
function la(g, x, y, s, a, al) { if (al <= 0) return; g.save(); g.globalAlpha = al; g.translate(x, y); g.rotate(a); g.scale(s, s); g.beginPath(); g.moveTo(0, -22); g.bezierCurveTo(26, -34, 40, -2, 16, 20); g.quadraticCurveTo(6, 30, 2, 52); g.quadraticCurveTo(-4, 30, -16, 20); g.bezierCurveTo(-40, -2, -26, -34, 0, -22); g.closePath(); g.fillStyle = "#B9A24A"; g.fill(); g.strokeStyle = "rgba(40,26,10,.5)"; g.lineWidth = 1.5; g.stroke(); g.restore(); }

export async function init(st) {
  const g = st.g, NEN = nen(), R = rng(5), c = (i, w, n) => st.cue(i, w, n);
  const LA = Array.from({ length: 9 }, () => [120 + R() * 800, R(), .8 + R() * .9, R() * TAU, .6 + R() * .8]);
  const T = { dut: c(0, "tiếng"), chung: c(1), sao: c(1, "sao"), kinh: c(2), sona: c(2, "Sona"), thay: c(3), ep: c(3, "ép"), khong: c(4), vua: c(4, "dây"), len: c(4, "lên"), hoi: c(5), cang2: c(5, "căng"), chung2: c(5, "chùng") };
  // độ căng 0 (chùng) … .5 (vừa) … 1 (sắp đứt): một đường duy nhất cho trục vặn, dây và kim chỉ
  const cang = t => t < T.dut ? lerp(.86, 1, lin(0, T.dut, t)) : t < T.chung ? 1 : t < T.kinh ? lerp(.02, .06, lin(T.chung, T.kinh, t)) : t < T.thay ? lerp(.06, .5, io(T.kinh, T.kinh + .9, t))
    : t < T.khong ? lerp(.5, .96, io(T.ep - .3, T.khong - .1, t)) : t < T.hoi ? lerp(.96, .5, io(T.khong, T.vua, t)) : .5 + .34 * pulse(T.cang2 - .2, T.cang2 + .7, t, .3) - .36 * pulse(T.chung2 - .2, T.chung2 + .8, t, .3);
  const dayDut = t => t >= T.dut && t < T.chung;
  const diem = (t, u) => {                                    // một điểm trên dây, u từ 0 tới 1
    const k = cang(t), vong = Math.max(0, .5 - k) * 2, x = AX + DAI * u, ngan = smooth(T.len, T.len + .25, t) * Math.exp(-Math.max(0, t - T.len) * .55) * (t < T.hoi + 2 ? 1 : 0);
    let y = Y + vong * vong * 150 * 4 * u * (1 - u);
    y += Math.sin(u * Math.PI) * Math.sin(t * 60) * (k > .8 ? 2.5 + (k - .8) * 26 : 0);                       // căng quá: rung nhỏ, gắt
    y += Math.sin(u * Math.PI * 2 + t * 3.2) * vong * 14;                                                    // chùng: lượn lờ
    if (t >= T.sao && t < T.kinh) y += Math.sin(u * Math.PI) * 46 * Math.exp(-(t - T.sao) * 4) * Math.cos((t - T.sao) * 9);   // gảy dây chùng: phập phều rồi tắt
    y += Math.sin(u * Math.PI) * Math.sin(t * 44) * 34 * ngan;                                               // vừa đủ: ngân dài
    return [x, y];
  };
  return t => {
    g.drawImage(NEN, 0, 0);
    const k = cang(t), nong = smooth(.8, 1, k);
    // ---- lá bồ đề rơi chậm từ lúc nhắc tới kinh ----
    for (const [x, ph, s, a, v] of LA) { const u = ((t - T.kinh) * .11 * v + ph) % 1, al = smooth(T.kinh, T.kinh + 1, t) * Math.sin(u * Math.PI) * .75; la(g, x + Math.sin(u * 6 + a) * 40, 650 + u * 230, s * .9, a + u * 2, al); }
    // ---- trục vặn bên trái: quay theo độ căng ----
    g.save(); g.translate(96, Y + 72); g.rotate(k * 5.2); g.fillStyle = "#d9b673"; g.strokeStyle = "rgba(50,28,8,.7)"; g.lineWidth = 3; g.beginPath(); g.roundRect(-40, -11, 80, 22, 11); g.fill(); g.stroke(); g.beginPath(); g.arc(0, 0, 16, 0, TAU); g.fillStyle = "#8a5a28"; g.fill(); g.stroke(); g.restore();
    // ---- dây ----
    g.save(); g.lineCap = "round"; g.lineJoin = "round"; g.shadowColor = nong > 0 ? THAN : "#FFE2A6"; g.shadowBlur = 10 + 26 * nong; g.strokeStyle = nong > 0 ? `rgb(${lerp(250, 240, nong) | 0},${lerp(232, 120, nong) | 0},${lerp(190, 80, nong) | 0})` : "#FAE8BE"; g.lineWidth = 5;
    if (dayDut(t)) { const d = t - T.dut, co = outCubic(0, .5, d);
      for (const [x0, huong] of [[AX, 1], [BX, -1]]) { g.strokeStyle = "#FAE8BE"; g.shadowColor = "#FFE2A6"; g.shadowBlur = 10; g.beginPath(); g.moveTo(x0, Y); for (let i = 1; i <= 24; i++) { const u = i / 24, dai = DAI * .5 * (1 - .52 * co), xo = huong * dai * u, quan = co * u * u * (2.6 + Math.sin(d * 5 + u * 3) * .5); g.lineTo(x0 + xo * Math.cos(quan * .9) , Y - Math.sin(quan) * dai * u * .62 * huong * (huong > 0 ? 1 : -1) + co * u * u * 70); } g.stroke(); }
      const no = lin(0, .45, d); if (no < 1) for (let i = 0; i < 12; i++) { const a = i / 12 * TAU; g.globalAlpha = 1 - no; g.strokeStyle = "#FFF3D0"; g.lineWidth = 4; g.beginPath(); g.moveTo(525 + Math.cos(a) * (20 + no * 60), Y + Math.sin(a) * (20 + no * 60)); g.lineTo(525 + Math.cos(a) * (40 + no * 150), Y + Math.sin(a) * (40 + no * 150)); g.stroke(); } }
    else { g.beginPath(); for (let i = 0; i <= 80; i++) { const [x, y] = diem(t, i / 80); i ? g.lineTo(x, y) : g.moveTo(x, y); } g.stroke(); }
    g.restore();
    // ---- tiếng: vòng âm toả ra khi dây vừa đủ được gảy ----
    for (let i = 0; i < 4; i++) { const q = lin(T.len + i * .42, T.len + i * .42 + 2.1, t); if (q <= 0 || q >= 1 || t > T.hoi + 1.2) continue; g.save(); g.globalAlpha = (1 - q) ** 1.4 * .8; g.strokeStyle = NGHE; g.lineWidth = 5 - 3 * q; g.beginPath(); g.ellipse(525, Y, 90 + q * 420, 50 + q * 330, 0, Math.PI * 1.08, Math.PI * 1.92); g.stroke(); g.restore(); }
    // ---- thước độ căng dưới cần đàn ----
    const tx = 190, tw = 660, ty = Y + 330, kim = tx + tw * clamp(k);
    g.save(); const q = g.createLinearGradient(tx, 0, tx + tw, 0); q.addColorStop(0, "rgba(120,150,150,.75)"); q.addColorStop(.5, NGHE); q.addColorStop(1, THAN); g.fillStyle = q; g.beginPath(); g.roundRect(tx, ty, tw, 12, 6); g.fill();
    g.fillStyle = NGA; g.shadowColor = "#000"; g.shadowBlur = 10; g.beginPath(); g.moveTo(kim, ty - 8); g.lineTo(kim - 17, ty - 40); g.lineTo(kim + 17, ty - 40); g.closePath(); g.fill(); g.restore();
    const o = (a, b) => .5 + .5 * smooth(a, b, k) * (1 - smooth(b, b + .22, k) * (b < 1 ? 1 : 0));
    st.type("chùng", tx, ty + 66, { size: 40, weight: 700, color: NGA, a: k < .25 ? 1 : .5 });
    st.type("vừa", tx + tw / 2, ty + 66, { size: 40, weight: 700, color: NGHE, a: Math.abs(k - .5) < .12 ? 1 : .5 });
    st.type("căng", tx + tw, ty + 66, { size: 40, weight: 700, color: THAN, a: k > .75 ? 1 : .5 });
    // ---- chữ lớn: mỗi lúc một cụm ----
    const cum = (s, a, b, mau = NGA) => { const al = pulse(a, b, t, .25); if (al > 0) st.type(s, 500, 560 + (1 - outCubic(a, a + .4, t)) * 24, { size: 112, font: PF, weight: 700, color: mau, a: al }); };
    cum("CĂNG QUÁ?", -1, T.dut + .1); cum("ĐỨT.", T.dut + .12, T.chung, THAN); cum("CHÙNG QUÁ?", T.chung, T.sao + .5); cum("CÂM.", T.sao + .55, T.kinh, "#9DB6B4");
    cum("ÉP MÌNH", T.ep - .1, T.khong, THAN); cum("VỪA ĐỦ", T.vua, T.hoi - .1, NGHE); cum("CÒN BẠN?", T.hoi + .1, st.dur + 1);
    const nguon = smooth(T.kinh, T.kinh + .4, t) * (1 - smooth(T.thay + 1.2, T.thay + 1.6, t));
    st.type("Kinh Sona", 500, 520, { size: 84, font: PF, weight: 700, italic: true, color: NGHE, a: nguon * (1 - smooth(T.ep - .4, T.ep - .1, t)) });
    st.type("Tăng Chi Bộ, chương Sáu pháp", 500, 596, { size: 38, weight: 600, color: NGA, a: nguon * (1 - smooth(T.ep - .4, T.ep - .1, t)) * .9 });
    st.type("Hình minh hoạ lời ví trong kinh", 500, 1556, { size: 26, weight: 500, color: NGA, a: .5, halo: null });
    st.captions(t); st.finish(.05, .5);
  };
}
