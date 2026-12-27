// BUD · Short "Dây đàn căng quá, gảy có ra tiếng không?" (kinh Sona) · khuôn K3 "hỏi, thấy, lật".
// Một vật suốt bài: một sợi dây trên cây đàn cổ thân quả lê (dáng đàn tì bà trên phù điêu Gandhara), nhìn thẳng mặt đàn. Căng quá thì đứt, chùng quá thì câm, vừa đủ thì ngân.
// Không vẽ Đức Phật, không vẽ thầy Sona: chỉ có cây đàn dưới ánh đèn dầu và lá bồ đề. Giây 0 dây đã rung và trục đang vặn.
import { clamp, lerp, lin, smooth, io, outCubic, outBack, pulse, rng, mk, W, H } from "../lib/stage.js";
export const fonts = ["Playfair Display"];
const PF = "Playfair Display", TAU = Math.PI * 2, NGA = "#F6EAD0", NGHE = "#F0B24A", THAN = "#D9623A";
const AX = 262, BX = 806, Y = 905, DAI = BX - AX;            // lược đàn, ngựa đàn và cao độ dây
const TRUC = [176, Y - 38];                                  // trục đang vặn: dây chính quấn vào đây
const THUNG = new Path2D("M452 -33C540 -38 566 -204 728 -208C866 -210 952 -116 952 0C952 116 866 210 728 208C566 204 540 38 452 33Z");      // mặt đàn, gốc toạ độ ở dây
const CAN = new Path2D("M250 -25L500 -37V37L250 25Z");

function nen() {
  const c = mk(W, H), g = c.getContext("2d"), r = rng(52);
  g.fillStyle = "#1a0f08"; g.fillRect(0, 0, W, H);
  let q = g.createRadialGradient(520, 700, 60, 520, 800, 1300); q.addColorStop(0, "rgba(240,178,74,.46)"); q.addColorStop(.3, "rgba(140,84,34,.32)"); q.addColorStop(1, "rgba(26,15,8,0)"); g.fillStyle = q; g.fillRect(0, 0, W, H);
  for (let i = 0; i < 1500; i++) { g.globalAlpha = r() * .045; g.fillStyle = r() < .5 ? "#fff1d0" : "#000"; g.fillRect(r() * W, r() * H, 1 + r() * 80, 1); }
  g.globalAlpha = 1;
  return c;
}
function van(g, r, x0, x1, h, n, mau, a) {                   // vân gỗ chạy dọc thân đàn
  for (let i = 0; i < n; i++) { const y = (r() * 2 - 1) * h, d = (r() - .5) * 22; g.strokeStyle = mau; g.globalAlpha = a * (.4 + r()); g.lineWidth = .8 + r() * 2.2; g.beginPath(); g.moveTo(x0, y); g.bezierCurveTo(lerp(x0, x1, .3), y + d, lerp(x0, x1, .65), y - d, x1, y + d * .4); g.stroke(); }
  g.globalAlpha = 1;
}
function sen(g, x, y, r, n, mau, vien) {                     // bông sen khảm: hai lớp cánh quanh nhuỵ
  g.save(); g.translate(x, y); g.fillStyle = mau; g.strokeStyle = vien; g.lineWidth = 1.6;
  for (const [k, lech] of [[1, 0], [.66, .5]]) for (let i = 0; i < n; i++) { g.save(); g.rotate((i + lech) / n * TAU); g.beginPath(); g.moveTo(0, -r * .2); g.bezierCurveTo(r * .3 * k, -r * .45 * k, r * .2 * k, -r * .8 * k, 0, -r * k); g.bezierCurveTo(-r * .2 * k, -r * .8 * k, -r * .3 * k, -r * .45 * k, 0, -r * .2); g.fill(); g.stroke(); g.restore(); }
  g.beginPath(); g.arc(0, 0, r * .2, 0, TAU); g.fillStyle = vien; g.fill(); g.restore();
}
function truc(g, x, y, goc, lat, mau = ["#3a1d0d", "#7a4822", "#b98148"]) {      // một trục vặn; lat 0..1 là bề mặt tai trục đang quay
  g.save(); g.translate(x, y); g.rotate(goc); const q = g.createLinearGradient(-20, 0, 20, 0); q.addColorStop(0, mau[0]); q.addColorStop(.45, mau[2]); q.addColorStop(1, mau[0]); g.fillStyle = q; g.strokeStyle = "rgba(20,9,3,.8)"; g.lineWidth = 2;
  g.beginPath(); g.moveTo(-5, 26); g.lineTo(-8, -34); g.lineTo(8, -34); g.lineTo(5, 26); g.closePath(); g.fill(); g.stroke();
  const w = lerp(8, 23, lat); g.beginPath(); g.moveTo(-7, -34); g.bezierCurveTo(-w, -44, -w * 1.15, -78, 0, -88); g.bezierCurveTo(w * 1.15, -78, w, -44, 7, -34); g.closePath(); g.fill(); g.stroke();
  g.fillStyle = NGA; g.beginPath(); g.arc(0, -90, 5, 0, TAU); g.fill(); g.fillStyle = mau[1]; g.fillRect(-9, -37, 18, 5); g.restore();
}
function dan() {
  const c = mk(W, H), g = c.getContext("2d"), r = rng(17); g.translate(0, Y);
  const go = (x0, y0, x1, y1, ...m) => { const q = g.createLinearGradient(x0, y0, x1, y1); m.forEach((c, i) => q.addColorStop(i / (m.length - 1), c)); return q; };
  // bóng đổ và thành đàn (thân sâu, ló ra phía dưới)
  g.save(); g.shadowColor = "rgba(0,0,0,.75)"; g.shadowBlur = 60; g.shadowOffsetY = 44; g.translate(0, 20); g.fillStyle = "#2a1408"; g.fill(THUNG); g.restore(); g.save(); g.shadowColor = "rgba(0,0,0,.7)"; g.shadowBlur = 26; g.shadowOffsetY = 22; g.fillStyle = "#24100a"; g.fill(CAN); g.restore();
  g.save(); g.translate(0, 13); g.fillStyle = go(0, 60, 0, 215, "#4a2611", "#6d3b1a", "#2c1508"); g.fill(THUNG); g.restore();
  // mặt đàn: gỗ ngô đồng sáng, vân dọc, hai đường viền khảm
  g.save(); g.clip(THUNG); const q = g.createRadialGradient(690, -70, 20, 740, 0, 270); q.addColorStop(0, "#e2b273"); q.addColorStop(.5, "#c08a4b"); q.addColorStop(1, "#7f4f24"); g.fillStyle = q; g.fillRect(440, -220, 520, 440);
  van(g, r, 440, 960, 210, 70, "#5a3210", .2); van(g, r, 440, 960, 210, 26, "#ffe3ae", .14);
  g.strokeStyle = "#3a1c0b"; g.lineWidth = 34; g.stroke(THUNG); g.strokeStyle = "#e9cf94"; g.lineWidth = 3; g.save(); g.translate(740, 0); g.scale(.905, .905); g.translate(-740, 0); g.stroke(THUNG); g.restore(); g.restore();
  g.strokeStyle = "rgba(255,226,170,.6)"; g.lineWidth = 2.5; g.stroke(THUNG);
  for (let i = 0; i < 46; i++) { const a = -2.36 + i / 45 * 4.72, x = 738 + Math.cos(a) * 204, y = Math.sin(a) * 200; g.fillStyle = i % 2 ? "#F6EAD0" : "#9fc7bd"; g.save(); g.translate(x, y); g.rotate(a); g.beginPath(); g.ellipse(0, 0, 3.4, 6.4, 0, 0, TAU); g.fill(); g.restore(); }      // khảm xà cừ quanh vành
  // bông sen khảm giữa mặt đàn
  g.globalAlpha = .8; sen(g, 662, 0, 62, 8, "#7a4319", "#e9cf94"); g.globalAlpha = 1;
  // cần đàn gỗ trắc, phím ngà
  g.fillStyle = go(0, -36, 0, 36, "#7a4424", "#4a2411", "#24100a"); g.fill(CAN); g.save(); g.clip(CAN); van(g, r, 240, 510, 36, 18, "#1c0b04", .3); g.restore(); g.strokeStyle = "rgba(255,214,150,.45)"; g.lineWidth = 2; g.stroke(CAN);
  g.beginPath(); g.moveTo(500, -37); g.quadraticCurveTo(548, 0, 500, 37); g.fillStyle = go(0, -36, 0, 36, "#7a4424", "#4a2411", "#24100a"); g.fill(); g.strokeStyle = "#e9cf94"; g.stroke();
  for (let i = 1; i <= 7; i++) { const x = BX - DAI * 2 ** (-i / 12 * 1.35), h = i < 6 ? 27 + i * 1.4 : 30; g.fillStyle = "rgba(0,0,0,.45)"; g.fillRect(x + 4, -h, 4, h * 2); g.fillStyle = go(0, -h, 0, h, "#fff4d6", "#d9bd86", "#a98650"); g.fillRect(x - 3, -h, 7, h * 2); }
  // hộp trục uốn cong, đầu là nụ sen
  const P = u => { const a = 1 - u; return [a ** 3 * 262 + 3 * a * a * u * 170 + 3 * a * u * u * 96 + u ** 3 * 112, a ** 3 * 0 + 3 * a * a * u * 4 + 3 * a * u * u * -66 + u ** 3 * -196]; };
  const than = (dx, dy) => { const L = [], R = []; for (let i = 0; i <= 40; i++) { const u = i / 40, [x, y] = P(u), [x2, y2] = P(u + .01), l = Math.hypot(x2 - x, y2 - y), n = [-(y2 - y) / l, (x2 - x) / l], w = lerp(25, 11, u); L.push([x + n[0] * w + dx, y + n[1] * w + dy]); R.unshift([x - n[0] * w + dx, y - n[1] * w + dy]); } g.beginPath(); [...L, ...R].forEach((p, i) => i ? g.lineTo(...p) : g.moveTo(...p)); g.closePath(); };
  [[.42, 2.75, .3], [.66, -1.05, .75], [.74, 2.3, .55]].forEach(([u, goc, lat]) => truc(g, ...P(u), goc, lat));
  g.save(); g.shadowColor = "rgba(0,0,0,.6)"; g.shadowBlur = 24; g.shadowOffsetY = 16; than(0, 0); g.fillStyle = go(90, 0, 270, 0, "#a5683a", "#6d3a1b", "#4a2411"); g.fill(); g.restore(); than(0, 0); g.strokeStyle = "rgba(255,214,150,.6)"; g.lineWidth = 2.5; g.stroke();
  g.save(); g.translate(114, -206); g.rotate(.12); for (const [w, h, m] of [[30, 74, "#8a4f27"], [19, 80, "#b87a42"], [9, 84, "#e2b273"]]) { g.beginPath(); g.moveTo(0, 14); g.bezierCurveTo(w * 1.5, -6, w, -h * .55, 0, -h); g.bezierCurveTo(-w, -h * .55, -w * 1.5, -6, 0, 14); g.fillStyle = m; g.fill(); g.strokeStyle = "rgba(40,18,6,.7)"; g.lineWidth = 2; g.stroke(); } g.fillStyle = "#e9cf94"; g.fillRect(-15, 8, 30, 7); g.restore();
  // lược đàn, ngựa đàn, chốt giữ dây
  g.fillStyle = go(0, -30, 0, 30, "#fff4d6", "#cdb07a"); g.beginPath(); g.roundRect(AX - 7, -30, 13, 60, 4); g.fill();
  g.save(); g.shadowColor = "rgba(0,0,0,.6)"; g.shadowBlur = 12; g.shadowOffsetX = 6; g.fillStyle = "#2c1408"; g.beginPath(); g.moveTo(BX - 9, -58); g.quadraticCurveTo(BX + 18, -70, BX + 20, -34); g.lineTo(BX + 20, 34); g.quadraticCurveTo(BX + 18, 70, BX - 9, 58); g.closePath(); g.fill(); g.restore(); g.fillStyle = go(0, -44, 0, 44, "#fff4d6", "#cdb07a"); g.fillRect(BX - 5, -44, 8, 88);
  sen(g, 894, 0, 27, 8, "#e2b273", "#3a1c0b");
  // hai dây phụ nằm yên, và đoạn dây chính sau ngựa đàn
  for (const [d, w, a] of [[-17, 2, .5], [17, 2, .5]]) { g.strokeStyle = `rgba(250,232,190,${a})`; g.lineWidth = w; g.beginPath(); g.moveTo(AX - 60, d * .7 + 6); g.lineTo(AX, d); g.lineTo(BX, d * 1.25); g.lineTo(886, d * .4); g.stroke(); }
  g.strokeStyle = "#FAE8BE"; g.lineWidth = 4; g.beginPath(); g.moveTo(BX, 0); g.lineTo(880, 0); g.stroke();
  // ánh đèn lướt trên mặt đàn
  g.save(); g.clip(THUNG); const s = g.createLinearGradient(560, -210, 700, 40); s.addColorStop(0, "rgba(255,244,210,.34)"); s.addColorStop(.5, "rgba(255,244,210,.06)"); s.addColorStop(1, "rgba(255,244,210,0)"); g.fillStyle = s; g.fillRect(440, -220, 520, 440); g.restore(); return c;
}
function la(g, x, y, s, a, al) {                             // lá bồ đề: hai nửa sáng tối, gân, đuôi nhọn dài
  if (al <= 0) return; g.save(); g.globalAlpha = al; g.translate(x, y); g.rotate(a); g.scale(s, s);
  for (const d of [-1, 1]) { g.beginPath(); g.moveTo(0, -20); g.bezierCurveTo(d * 20, -38, d * 46, -10, d * 24, 16); g.bezierCurveTo(d * 12, 30, d * 4, 34, 0, 66); g.closePath(); g.fillStyle = d < 0 ? "#8f7a30" : "#C9AE52"; g.fill(); }
  g.strokeStyle = "rgba(255,238,180,.75)"; g.lineWidth = 1.6; g.lineCap = "round"; g.beginPath(); g.moveTo(0, -26); g.quadraticCurveTo(2, 10, 0, 60); for (const [y0, w] of [[-6, 24], [5, 22], [16, 14]]) for (const d of [-1, 1]) { g.moveTo(0, y0); g.quadraticCurveTo(d * w * .5, y0 - 4, d * w, y0 - 13); } g.stroke(); g.restore();
}

export async function init(st) {
  const g = st.g, NEN = nen(), DAN = dan(), R = rng(5);
  const LA = Array.from({ length: 6 }, (_, i) => [170 + i * 140 + R() * 40, (i * .618 + .1) % 1, .75 + R() * .5, R() * TAU, .6 + R() * .8]);
  const T = { dut: st.cue(0, "tiếng"), chung: st.cue(1), gay: st.cue(1, "thì"), kinh: st.cue(2, "Đức"), thay: st.cue(3), ep: st.cue(3, "ép"), khong: st.cue(4), vua: st.cue(4, "dây"), len: st.cue(4, "lên"), hoi: st.cue(5), cang2: st.cue(5, "căng"), chung2: st.cue(5, "chùng") };
  // độ căng 0 (chùng) … .5 (vừa) … 1 (sắp đứt): một đường duy nhất cho trục vặn, dây và kim chỉ
  const cang = t => t < T.dut ? lerp(.86, 1, lin(0, T.dut, t)) : t < T.chung ? 1 : t < T.kinh ? lerp(.02, .06, lin(T.chung, T.kinh, t)) : t < T.thay ? lerp(.06, .5, io(T.kinh, T.kinh + .9, t))
    : t < T.khong ? lerp(.5, .96, io(T.ep - .3, T.khong - .1, t)) : t < T.hoi ? lerp(.96, .5, io(T.khong, T.vua, t)) : .5 + .34 * pulse(T.cang2 - .2, T.cang2 + .7, t, .3) - .36 * pulse(T.chung2 - .2, T.chung2 + .8, t, .3);
  const dayDut = t => t >= T.dut && t < T.chung;
  const diem = (t, u) => {                                    // một điểm trên dây, u từ 0 tới 1
    const k = cang(t), vong = Math.max(0, .5 - k) * 2, x = AX + DAI * u, ngan = smooth(T.len, T.len + .25, t) * Math.exp(-Math.max(0, t - T.len) * .55) * (t < T.hoi + 2 ? 1 : 0);
    let y = Y + vong * vong * 130 * 4 * u * (1 - u);
    y += Math.sin(u * Math.PI) * Math.sin(t * 60) * (k > .8 ? 2.5 + (k - .8) * 26 : 0);                       // căng quá: rung nhỏ, gắt
    y += Math.sin(u * Math.PI * 2 + t * 3.2) * vong * 14;                                                    // chùng: lượn lờ
    if (t >= T.gay && t < T.kinh) y += Math.sin(u * Math.PI) * 46 * Math.exp(-(t - T.gay) * 4) * Math.cos((t - T.gay) * 9);   // gảy dây chùng: phập phều rồi tắt
    y += Math.sin(u * Math.PI) * Math.sin(t * 44) * 34 * ngan;                                               // vừa đủ: ngân dài
    return [x, y];
  };
  return t => {
    g.drawImage(NEN, 0, 0);
    const k = cang(t), nong = smooth(.8, 1, k);
    // ---- lá bồ đề rơi chậm sau cây đàn, từ lúc nhắc tới kinh ----
    for (const [x, ph, s, a, v] of LA) { const u = ((t - T.kinh) * .09 * v + ph) % 1, al = smooth(T.kinh, T.kinh + 1, t) * smooth(0, .2, u) * (1 - smooth(.75, 1, u)) * .9; la(g, x + Math.sin(u * 6 + a) * 40, 590 + u * 420, s, Math.sin(u * 5 + a) * .9, al); }
    g.drawImage(DAN, 0, 0);
    // ---- trục vặn: tai trục lật theo độ căng; đoạn dây từ trục tới lược đàn ----
    truc(g, TRUC[0], TRUC[1], .28, Math.abs(Math.cos(k * 11)), ["#6b3d18", "#b98148", "#F0C77E"]);
    g.save(); g.strokeStyle = "#FAE8BE"; g.lineWidth = 4; g.lineCap = "round"; g.beginPath(); g.moveTo(TRUC[0] + 2, TRUC[1] + 14); g.lineTo(AX, Y); g.stroke(); g.restore();
    // ---- dây ----
    g.save(); g.lineCap = "round"; g.lineJoin = "round"; g.shadowColor = nong > 0 ? THAN : "#FFE2A6"; g.shadowBlur = 10 + 26 * nong; g.strokeStyle = nong > 0 ? `rgb(${lerp(250, 240, nong) | 0},${lerp(232, 120, nong) | 0},${lerp(190, 80, nong) | 0})` : "#FAE8BE"; g.lineWidth = 5;
    if (dayDut(t)) { const d = t - T.dut, co = outCubic(0, .5, d);
      for (const [x0, huong] of [[AX, 1], [BX, -1]]) { g.strokeStyle = "#FAE8BE"; g.shadowColor = "#FFE2A6"; g.shadowBlur = 10; g.beginPath(); g.moveTo(x0, Y); for (let i = 1; i <= 24; i++) { const u = i / 24, dai = DAI * .5 * (1 - .52 * co), xo = huong * dai * u, quan = co * u * u * (2.6 + Math.sin(d * 5 + u * 3) * .5); g.lineTo(x0 + xo * Math.cos(quan * .9) , Y - Math.sin(quan) * dai * u * .62 * huong * (huong > 0 ? 1 : -1) + co * u * u * 70); } g.stroke(); }
      const no = lin(0, .45, d); if (no < 1) for (let i = 0; i < 12; i++) { const a = i / 12 * TAU; g.globalAlpha = 1 - no; g.strokeStyle = "#FFF3D0"; g.lineWidth = 4; g.beginPath(); g.moveTo(534 + Math.cos(a) * (20 + no * 60), Y + Math.sin(a) * (20 + no * 60)); g.lineTo(534 + Math.cos(a) * (40 + no * 150), Y + Math.sin(a) * (40 + no * 150)); g.stroke(); } }
    else { g.beginPath(); for (let i = 0; i <= 80; i++) { const [x, y] = diem(t, i / 80); i ? g.lineTo(x, y) : g.moveTo(x, y); } g.stroke(); }
    g.restore();
    // ---- tiếng: vòng âm toả ra khi dây vừa đủ được gảy ----
    for (let i = 0; i < 4; i++) { const q = lin(T.len + i * .42, T.len + i * .42 + 2.1, t); if (q <= 0 || q >= 1 || t > T.hoi + 1.2) continue; g.save(); g.globalAlpha = (1 - q) ** 1.4 * .8; g.strokeStyle = NGHE; g.lineWidth = 5 - 3 * q; g.beginPath(); g.ellipse(534, Y, 90 + q * 420, 50 + q * 330, 0, Math.PI * 1.08, Math.PI * 1.92); g.stroke(); g.restore(); }
    // ---- thước độ căng dưới cần đàn ----
    const tx = 190, tw = 620, ty = Y + 318, kim = tx + tw * clamp(k);
    g.save(); const q = g.createLinearGradient(tx, 0, tx + tw, 0); q.addColorStop(0, "rgba(120,150,150,.75)"); q.addColorStop(.5, NGHE); q.addColorStop(1, THAN); g.fillStyle = q; g.beginPath(); g.roundRect(tx, ty, tw, 12, 6); g.fill();
    g.fillStyle = NGA; g.shadowColor = "#000"; g.shadowBlur = 10; g.beginPath(); g.moveTo(kim, ty - 8); g.lineTo(kim - 17, ty - 40); g.lineTo(kim + 17, ty - 40); g.closePath(); g.fill(); g.restore();
    st.type("chùng", tx, ty + 66, { size: 40, weight: 700, color: NGA, a: k < .25 ? 1 : .5 });
    st.type("vừa", tx + tw / 2, ty + 66, { size: 40, weight: 700, color: NGHE, a: Math.abs(k - .5) < .12 ? 1 : .5 });
    st.type("căng", tx + tw, ty + 66, { size: 40, weight: 700, color: THAN, a: k > .75 ? 1 : .5 });
    // ---- chữ lớn: mỗi lúc một cụm ----
    const cum = (s, a, b, mau = NGA) => { const al = pulse(a, b, t, .25); if (al > 0) st.type(s, 500, 500 + (1 - outCubic(a, a + .4, t)) * 24, { size: 124, font: PF, weight: 700, color: mau, a: al }); };
    cum("CĂNG QUÁ?", -1, T.dut + .1); cum("ĐỨT.", T.dut + .12, T.chung, THAN); cum("CHÙNG QUÁ?", T.chung, T.gay + .1); cum("CÂM.", T.gay + .12, T.kinh + .1, "#9DB6B4");
    cum("ÉP MÌNH", T.ep - .1, T.khong, THAN); cum("VỪA ĐỦ", T.vua, T.hoi - .1, NGHE); cum("CÒN BẠN?", T.hoi + .1, st.dur + 1);
    st.type("MỘT LỜI VÍ TRONG KINH", 500, 300, { size: 30, weight: 700, color: NGHE, track: 7, a: .9 });
    const nguon = smooth(T.kinh + .1, T.kinh + .5, t);
    st.type("Kinh Sona", 500, 456, { size: 96, font: PF, weight: 700, italic: true, color: NGHE, a: nguon * (1 - smooth(T.ep - .35, T.ep - .05, t)) });
    st.type("Tăng Chi Bộ 6.55", 500, 534, { size: 42, weight: 600, color: NGA, a: nguon * (1 - smooth(T.ep - .35, T.ep - .05, t)) * .9 });
    st.type("Hình minh hoạ lời ví trong kinh", 500, 1556, { size: 26, weight: 500, color: NGA, a: .5, halo: null });
    st.captions(t); st.finish(.05, .5);
  };
}
