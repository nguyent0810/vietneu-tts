// FS · Tam Tai: bốn nhóm tam hợp, mỗi nhóm ba năm liền, ghép lại kín vòng mười hai chi.
// Chất liệu: sơn mài (nền then, cánh gián, vàng quỳ, khảm vỏ trứng). Một vật chính: chiếc đĩa mười hai chi, Ngọ ở trên như la bàn.
// Không người, gọi tên chi, không màu doạ: cung Tam Tai mang màu ngũ hành của chính nhóm tam hợp.
import { clamp, lerp, lin, smooth, io, outCubic, outBack, rng, fbm, mk, W, H } from "../lib/stage.js";
export const fonts = ["Playfair Display"];
const PF = "Playfair Display", TAU = Math.PI * 2;
const CHI = ["Tý", "Sửu", "Dần", "Mão", "Thìn", "Tỵ", "Ngọ", "Mùi", "Thân", "Dậu", "Tuất", "Hợi"];
const VANG = "#E8C36A", VANG2 = "#B98A2E", NGA = "#F1E6CF";
// nhóm tam hợp (thứ tự như lời đọc), màu theo hành của cục, ba năm Tam Tai của nhóm
const NHOM = [
  { chi: [8, 0, 4], mau: "#5E8FCB", tai: [2, 3, 4] },      // Thân Tý Thìn · Thuỷ
  { chi: [5, 9, 1], mau: "#EDE2CB", tai: [11, 0, 1] },     // Tỵ Dậu Sửu · Kim
  { chi: [2, 6, 10], mau: "#D9552F", tai: [8, 9, 10] },    // Dần Ngọ Tuất · Hoả
  { chi: [11, 3, 7], mau: "#5FB58A", tai: [5, 6, 7] },     // Hợi Mão Mùi · Mộc
];
const CX = 560, CY = 498, R0 = 244, R1 = 334, R2 = 344, R3 = 372;      // lòng đĩa, vành chữ, cung Tam Tai
const goc = i => (-90 + (i - 6) * 30) * Math.PI / 180;                  // Ngọ ở đỉnh
const P = (r, a) => [CX + Math.cos(a) * r, CY + Math.sin(a) * r];
const ten = idx => idx.map(i => CHI[i]).join(" · ");

function nen() {                                            // nền then loang cánh gián + bụi vàng quỳ
  const c = mk(W, H), g = c.getContext("2d"), s = mk(240, 135), q = s.getContext("2d"), d = q.createImageData(240, 135), r = rng(27);
  for (let y = 0; y < 135; y++) for (let x = 0; x < 240; x++) { const v = fbm(x * .012 + 3, y * .02, 3), k = clamp((v - .3) * 1.7) ** 1.5, i = (y * 240 + x) * 4; d.data[i] = 16 + 70 * k; d.data[i + 1] = 8 + 14 * k; d.data[i + 2] = 7 + 5 * k; d.data[i + 3] = 255; }
  q.putImageData(d, 0, 0); g.imageSmoothingQuality = "high"; g.drawImage(s, 0, 0, W, H);
  const v = g.createRadialGradient(CX, CY, 200, CX, CY, 1300); v.addColorStop(0, "rgba(0,0,0,0)"); v.addColorStop(1, "rgba(0,0,0,.78)"); g.fillStyle = v; g.fillRect(0, 0, W, H);
  for (let i = 0; i < 900; i++) { const x = r() * W, y = r() * H, z = .8 + r() * 2.6; g.globalAlpha = .1 + r() * .4; g.fillStyle = r() < .8 ? VANG : NGA; g.fillRect(x, y, z, z * (.6 + r())); }
  g.globalAlpha = 1; return c;
}
function voTrung(mau) {                                     // mảnh khảm rạn: nền màu + vết nứt tối
  const c = mk(160, 160), g = c.getContext("2d"), r = rng(5); g.fillStyle = mau; g.fillRect(0, 0, 160, 160);
  g.strokeStyle = "rgba(30,14,8,.5)"; g.lineWidth = 1.3;
  for (let i = 0; i < 150; i++) { let x = r() * 160, y = r() * 160; g.beginPath(); g.moveTo(x, y); for (let k = 0; k < 3; k++) { x += (r() - .5) * 26; y += (r() - .5) * 26; g.lineTo(x, y); } g.stroke(); }
  for (let i = 0; i < 90; i++) { g.globalAlpha = r() * .16; g.fillStyle = r() < .5 ? "#fff" : "#000"; g.fillRect(r() * 160, r() * 160, 10 + r() * 14, 8 + r() * 12); }
  return c;
}
function quat(g, r0, r1, a0, a1) { g.beginPath(); g.arc(CX, CY, r1, a0, a1); g.arc(CX, CY, r0, a1, a0, true); g.closePath(); }

export async function init(st) {
  const g = st.g, NEN = nen(), KHAM = NHOM.map(n => g.createPattern(voTrung(n.mau), "repeat"));
  // đĩa tĩnh: lòng đĩa then, vân tròn vàng, vành mười hai ô
  const DIA = mk(W, H), d = DIA.getContext("2d");
  d.shadowColor = "rgba(0,0,0,.8)"; d.shadowBlur = 60; d.shadowOffsetY = 18; d.fillStyle = "#120807"; d.beginPath(); d.arc(CX, CY, R1 + 6, 0, TAU); d.fill(); d.shadowColor = "transparent";
  const lg = d.createRadialGradient(CX - 90, CY - 120, 20, CX, CY, R1); lg.addColorStop(0, "#5a1a10"); lg.addColorStop(.55, "#2a0c08"); lg.addColorStop(1, "#140706"); d.fillStyle = lg; d.beginPath(); d.arc(CX, CY, R1, 0, TAU); d.fill();
  d.strokeStyle = VANG2; d.globalAlpha = .5; for (const r of [R0 - 8, R0 - 14, 70, 64]) { d.lineWidth = r > 100 ? 2 : 1.5; d.beginPath(); d.arc(CX, CY, r, 0, TAU); d.stroke(); }
  d.globalAlpha = .28; d.lineWidth = 1; for (let i = 0; i < 72; i++) { const a = i / 72 * TAU, p = P(R0 - 14, a), q = P(R0 - (i % 6 ? 24 : 34), a); d.beginPath(); d.moveTo(...p); d.lineTo(...q); d.stroke(); }
  d.globalAlpha = 1;

  const c = (i, w, n) => st.cue(i, w, n);
  const T = {
    vanh: 0.1, nhom: c(0, "bốn"), deu: c(0, "gọi"), dongho: c(0, "tam"), tai: c(1, "ba"), ten: c(1, "Tam"),
    ty: c(2, "Tỵ,"), ngo: c(2, "Ngọ,"), mui: c(2, "Mùi."), bon: c(3), kin: c(3, "vừa"),
  };

  return t => {
    g.drawImage(NEN, 0, 0); g.drawImage(DIA, 0, 0);
    const moc = smooth(T.deu - .3, T.deu + .5, t) * (1 - smooth(T.bon - .2, T.bon + .5, t));       // lúc chỉ soi nhóm Hợi Mão Mùi
    const mo = n => n === 3 ? 1 : 1 - .82 * moc;
    // vành mười hai chi: từng ô khảm hiện lần lượt, ô đang được nhắc sáng lên
    for (let i = 0; i < 12; i++) {
      const k = outCubic(T.vanh + i * .07, T.vanh + i * .07 + .45, t); if (k <= 0) continue;
      const a = goc(i), n = NHOM.findIndex(x => x.chi.includes(i)), on = smooth(T.nhom + n * .45, T.nhom + n * .45 + .4, t) * mo(n);
      g.save(); g.globalAlpha = k; quat(g, R0, lerp(R0 + 20, R1, k), a - .252, a + .252);
      g.fillStyle = "#1c0b08"; g.fill(); g.globalAlpha = k * (.1 + .32 * on); g.fillStyle = NHOM[n].mau; g.fill();
      g.globalAlpha = k * .8; g.strokeStyle = VANG2; g.lineWidth = 2; g.stroke(); g.restore();
      const [x, y] = P((R0 + R1) / 2, a);
      st.type(CHI[i], x, y + 16, { font: PF, size: 46, weight: 700, color: on > .5 ? "#FFF3CF" : VANG, a: k * (.5 + .5 * Math.max(on, 1 - smooth(T.nhom, T.nhom + .6, t)) * (n === 3 || (i >= 5 && i <= 7 && t > T.tai + .3) ? 1 : 1 - .5 * moc)), blur: 8 });
      if (i >= 5 && i <= 6) st.type(CHI[i], x, y + 16, { font: PF, size: 46, weight: 700, color: "#FFF3CF", a: k * moc * smooth(T.tai + .3, T.tai + .8, t), blur: 8 });      // Tỵ, Ngọ thuộc nhóm khác nhưng là năm Tam Tai của nhóm đang soi
    }
    // bốn tam giác tam hợp, kéo như sợi chỉ vàng nối ba chi
    NHOM.forEach((n, j) => {
      const k = io(T.nhom + j * .45, T.nhom + j * .45 + .7, t); if (k <= 0) return;
      const V = n.chi.map(i => P(R0 - 16, goc(i))), L = 3 * Math.hypot(V[0][0] - V[1][0], V[0][1] - V[1][1]);
      g.save(); g.globalAlpha = mo(j) * (j === 3 ? 1 : .86) * (1 - .55 * smooth(T.kin, T.kin + .8, t)); g.lineJoin = "round"; g.setLineDash([L * k, L]); g.beginPath(); g.moveTo(...V[0]); g.lineTo(...V[1]); g.lineTo(...V[2]); g.closePath();
      g.shadowColor = n.mau; g.shadowBlur = 18 + 14 * (j === 3 ? moc : 0); g.strokeStyle = n.mau; g.lineWidth = j === 3 ? 5 + 3 * moc : 5; g.stroke(); g.setLineDash([]);
      if (j === 3 && moc > 0) { g.globalAlpha = .16 * moc; g.fillStyle = n.mau; g.fill(); }
      g.globalAlpha = mo(j) * clamp(k * 3 - 2); for (const v of V) { g.beginPath(); g.arc(...v, 9, 0, TAU); g.fillStyle = n.mau; g.fill(); g.lineWidth = 2; g.strokeStyle = "#1a0907"; g.stroke(); }
      g.restore();
    });
    // "như ba điểm chia đều một cái đồng hồ": ba kim từ tâm, mỗi kim cách nhau bốn chi
    const dh = smooth(T.dongho - .2, T.dongho + .5, t) * (1 - smooth(T.tai - .5, T.tai, t));
    if (dh > 0) {
      g.save(); g.globalAlpha = dh; g.strokeStyle = NGA; g.lineCap = "round";
      NHOM[3].chi.forEach((i, m) => { const k = outBack(T.dongho + m * .28, T.dongho + m * .28 + .5, t, 1.2), [x, y] = P((R0 - 40) * clamp(k, 0, 1.06), goc(i)); g.lineWidth = 5; g.beginPath(); g.moveTo(CX, CY); g.lineTo(x, y); g.stroke(); });
      g.fillStyle = VANG; g.beginPath(); g.arc(CX, CY, 13, 0, TAU); g.fill(); g.restore();
      [1, 5, 9].forEach((i, m) => { const [x, y] = P(120, goc(i)); st.type("4 chi", x, y + 12, { font: PF, size: 34, weight: 700, color: NGA, a: dh * smooth(T.dongho + .5 + m * .25, T.dongho + .9 + m * .25, t), italic: true, blur: 10 }); });
    }
    // cung Tam Tai: ba năm liền nằm sát nhau trên vành ngoài; nhóm Mộc trước, cuối bài ba nhóm còn lại khép kín vòng
    NHOM.forEach((n, j) => {
      const t0 = j === 3 ? T.tai : T.bon + .25 + j * .42, k = io(t0, t0 + .8, t); if (k <= 0) return;
      const a0 = goc(n.tai[0]) - .262, a1 = a0 + Math.max(.03, k * Math.PI / 2), hoi = 1 + .5 * Math.sin(t * 2.2 + j);
      g.save(); quat(g, R2, R3, a0 + .012, a1 - .012); g.shadowColor = n.mau; g.shadowBlur = 16 + 8 * hoi; g.fillStyle = KHAM[j]; g.fill(); g.shadowBlur = 0; g.lineWidth = 2.5; g.strokeStyle = VANG; g.stroke(); g.restore();
    });
    // ba năm của nhóm đang xem, gọi tới năm nào thẻ năm ấy bật lên
    [[5, "2025", T.ty], [6, "2026", T.ngo], [7, "2027", T.mui]].forEach(([i, nam, t0]) => {
      const k = outBack(t0, t0 + .4, t, 1.6), tat = 1 - smooth(T.bon + .6, T.bon + 1.1, t); if (k <= 0 || tat <= 0) return;
      const [x, y] = P(R3 + 44 + (1 - clamp(k)) * 30, goc(i)); st.type(nam, x, y + 16, { font: PF, size: 50, weight: 900, color: i === 7 ? "#FFF3CF" : VANG, a: clamp(k) * tat, blur: 12 });
      if (i === 7) st.type("năm cuối", x + 150, y + 62, { size: 36, weight: 700, color: NHOM[3].mau, a: smooth(t0 + .35, t0 + .8, t) * tat });
    });
    // ánh bóng sơn mài lướt qua mặt đĩa
    g.save(); g.beginPath(); g.arc(CX, CY, R3, 0, TAU); g.clip(); const sx = CX - 520 + ((t * 95) % 1500), sh = g.createLinearGradient(sx, 0, sx + 240, 180);
    sh.addColorStop(0, "rgba(255,240,210,0)"); sh.addColorStop(.5, "rgba(255,240,210,.09)"); sh.addColorStop(1, "rgba(255,240,210,0)"); g.fillStyle = sh; g.fillRect(0, 0, W, H); g.restore();
    // lúc khép vòng: viền vàng chạy một lượt quanh đĩa
    const kin = lin(T.kin, T.kin + 1.1, t); if (kin > 0 && kin < 1) { g.save(); g.strokeStyle = "#FFF3CF"; g.lineWidth = 6; g.globalAlpha = Math.sin(kin * Math.PI); g.shadowColor = VANG; g.shadowBlur = 30; g.beginPath(); g.arc(CX, CY, R3 + 8, -Math.PI / 2, -Math.PI / 2 + TAU * outCubic(0, 1, kin)); g.stroke(); g.restore(); }

    // ---- bảng bên phải: cùng dữ kiện với đĩa, hiện theo đúng nhịp ấy ----
    const X1 = 1030, X2 = 1482, Y0 = 318, DY = 112, b = smooth(T.nhom - .3, T.nhom + .2, t);
    st.type("VÒNG MƯỜI HAI CHI", X1, 140, { size: 32, weight: 600, color: VANG2, align: "left", track: 6, a: smooth(.2, .9, t), halo: null });
    st.type("TAM HỢP", X1, 232, { font: PF, size: 46, weight: 700, color: VANG, align: "left", a: b, track: 3 });
    const ct = smooth(T.ten - .1, T.ten + .4, t); st.type("TAM TAI", X2, 232, { font: PF, size: 46, weight: 700, color: VANG, align: "left", a: ct, track: 3 });
    if (b > 0) { g.save(); g.globalAlpha = b * .7; g.fillStyle = VANG2; g.fillRect(X1, 256, lerp(0, 400, b), 2); g.globalAlpha = ct * .7; g.fillRect(X2, 256, lerp(0, 360, ct), 2); g.restore(); }
    NHOM.forEach((n, j) => {
      const y = Y0 + j * DY + 34, k = smooth(T.nhom + j * .45 + .2, T.nhom + j * .45 + .7, t), a = k * (.25 + .75 * mo(j)); if (k <= 0) return;
      if (j === 3 && moc > 0) { g.save(); g.globalAlpha = .13 * moc; g.fillStyle = n.mau; g.fillRect(X1 - 24, y - 58, 850, 84); g.restore(); }
      g.save(); g.globalAlpha = a; g.fillStyle = n.mau; g.beginPath(); g.moveTo(X1 + 18, y - 40); g.lineTo(X1 + 38, y - 4); g.lineTo(X1 - 2, y - 4); g.closePath(); g.fill(); g.restore();
      st.type(ten(n.chi), X1 + 60, y, { font: PF, size: 44, weight: 700, color: NGA, align: "left", a, blur: 8 });
      const t0 = j === 3 ? T.tai + .5 : T.bon + .55 + j * .42; st.type(ten(n.tai), X2, y, { font: PF, size: 44, weight: 700, color: n.mau, align: "left", a: smooth(t0, t0 + .45, t), blur: 8 });
    });
    // dòng chốt: mỗi pha một cụm, không chồng nhau
    const y3 = 812, f1 = smooth(T.tai + .3, T.tai + .8, t) * (1 - smooth(T.bon - .3, T.bon + .1, t)), f2 = outBack(T.kin, T.kin + .5, t, 1.3);
    st.type("3 NĂM LIỀN", X1, y3, { font: PF, size: 84, weight: 900, color: "#FFF3CF", align: "left", a: f1 });
    if (f2 > 0) { g.save(); g.translate(X1, y3); g.scale(.9 + .1 * clamp(f2, 0, 1.1), .9 + .1 * clamp(f2, 0, 1.1)); st.type("4 × 3 = 12 NĂM", 0, 0, { font: PF, size: 84, weight: 900, color: "#FFF3CF", align: "left", a: clamp(f2) }); g.restore(); }
    st.captions(t, { hot: "#F2C14E", size: 46, y: 962 }); st.finish(.05, .3);
  };
}
