// BUD · 31 cõi = 4 + 7 + 16 + 4. Một vật chính: toà tháp ba mươi mốt bậc đặt trên đài sen; bốn con số bay về đúng nhóm bậc của mình.
// Chất liệu: gỗ trầm, vàng nghệ, ngà, ánh đèn dầu từ trên rọi xuống. Chuyển động chậm, không nảy. Không vẽ hình Đức Phật, không cảnh cực hình.
import { clamp, lerp, lin, smooth, io, outCubic, rng, mk, W, H } from "../lib/stage.js";
export const fonts = ["Playfair Display"];
const PF = "Playfair Display", TAU = Math.PI * 2, NGA = "#F6EAD0", NGHE = "#F0B24A", TRAM = "#C9B38C";
const NHOM = [
  { n: 4, a: 0, so: "4", ten: "cõi khổ", phu: "ở dưới đáy", c0: "#9A4424", c1: "#5E2614", sang: "#E57B45" },
  { n: 7, a: 4, so: "7", ten: "cõi dục giới", phu: "cõi người và sáu tầng trời", c0: "#EDB548", c1: "#B77E20", sang: "#FFD98A" },
  { n: 16, a: 11, so: "16", ten: "cõi sắc giới", phu: "sống bằng thiền định", c0: "#F6EBD2", c1: "#D6C49B", sang: "#FFFFFF" },
  { n: 4, a: 27, so: "4", ten: "cõi vô sắc", phu: "không còn thân, chỉ còn tâm", c0: "#FFF8E6", c1: "#EFE2C2", sang: "#FFFFFF" },
];
const CX = 700, Y0 = 838, BUOC = 24, CAO = 19;
const cua = i => NHOM.findIndex(q => i >= q.a && i < q.a + q.n);
const rong = i => 640 - i * 13 - cua(i) * 18, yy = i => Y0 - i * BUOC;
function bo(g, x, y, w, h, r) { g.beginPath(); g.roundRect(x - w / 2, y - h / 2, w, h, r); }

function nen() {
  const c = mk(W, H), g = c.getContext("2d"), r = rng(11);
  g.fillStyle = "#1f120a"; g.fillRect(0, 0, W, H);
  let q = g.createRadialGradient(CX, 40, 40, CX, 420, 1150); q.addColorStop(0, "rgba(236,170,84,.62)"); q.addColorStop(.3, "rgba(150,88,34,.42)"); q.addColorStop(1, "rgba(31,18,10,0)"); g.fillStyle = q; g.fillRect(0, 0, W, H);
  q = g.createLinearGradient(0, 860, 0, H); q.addColorStop(0, "rgba(10,6,3,0)"); q.addColorStop(1, "rgba(10,6,3,.7)"); g.fillStyle = q; g.fillRect(0, 860, W, H - 860);
  for (let i = 0; i < 2600; i++) { g.globalAlpha = r() * .05; g.fillStyle = r() < .5 ? "#fff1d0" : "#000"; g.fillRect(r() * W, r() * H, 1 + r() * 90, 1); }      // thớ gỗ rất nhẹ
  g.globalAlpha = 1; return c;
}
function sen(g, a) {                                         // đài sen đỡ chân tháp
  g.save(); g.globalAlpha = a;
  for (const [lop, n, cao, mau] of [[0, 11, 78, "#8E4A3A"], [1, 10, 58, "#C7785F"]]) for (let k = 0; k < n; k++) {
    const x = CX + (k - (n - 1) / 2) * (700 / n), y = 912 - lop * 4, w = 700 / n * .56;
    g.beginPath(); g.moveTo(x - w, y); g.bezierCurveTo(x - w * 1.05, y - cao * .55, x - w * .3, y - cao * .8, x, y - cao); g.bezierCurveTo(x + w * .3, y - cao * .8, x + w * 1.05, y - cao * .55, x + w, y); g.closePath();
    const q = g.createLinearGradient(0, y - cao, 0, y); q.addColorStop(0, "#F2C3A0"); q.addColorStop(1, mau); g.fillStyle = q; g.fill(); g.strokeStyle = "rgba(60,24,14,.55)"; g.lineWidth = 2; g.stroke();
  }
  g.fillStyle = "#6b3a22"; bo(g, CX, 916, 730, 12, 6); g.fill(); g.restore();
}

export async function init(st) {
  const g = st.g, NEN = nen(), B = rng(4), BUI = Array.from({ length: 70 }, () => [B() * W, B() * H, 1 + B() * 2.4, .3 + B() * .7, B() * TAU]);
  const c = (i, w, n) => st.cue(i, w, n);
  const T = { so: [c(0, "bốn", 2), c(0, "bảy"), c(0, "mười"), c(0, "bốn", 3)], nh: [c(1), c(2), c(3), c(4)], nguoi: c(2, "người"), sau: c(2, "sáu"), than: c(4, "không"), tong: c(5), dem: c(5, "ba") };
  const HANG = [1150, 1340, 1545, 1750];                    // bốn con số lúc mới đọc lên, xếp một hàng
  const tam = q => (yy(q.a) + yy(q.a + q.n - 1)) / 2;

  return t => {
    g.drawImage(NEN, 0, 0);
    for (const [x, y, z, v, f] of BUI) { const py = ((y - t * 14 * v) % H + H) % H; g.globalAlpha = .1 + .16 * (.5 + .5 * Math.sin(t * .8 + f)); g.fillStyle = "#FFE2A8"; g.beginPath(); g.arc(x + Math.sin(t * .4 + f) * 18, py, z, 0, TAU); g.fill(); }
    g.globalAlpha = 1; { const q = g.createRadialGradient(CX, 330, 30, CX, 330, 430), hoi = .5 + .5 * Math.sin(t * .7); q.addColorStop(0, `rgba(255,214,140,${.2 + .05 * hoi})`); q.addColorStop(.55, "rgba(255,200,120,.07)"); q.addColorStop(1, "rgba(255,200,120,0)"); g.fillStyle = q; g.fillRect(CX - 440, -110, 880, 880); g.strokeStyle = "rgba(240,190,110,.16)"; g.lineWidth = 2; g.beginPath(); g.arc(CX, 330, 360 + 4 * hoi, 0, TAU); g.stroke(); }
    sen(g, smooth(.1, 1, t)); st.type("TẤM BẢN ĐỒ", 1150, 150, { size: 32, weight: 600, color: TRAM, align: "left", track: 7, a: smooth(.3, 1.1, t) * (1 - smooth(T.nh[3] - .4, T.nh[3] + .2, t)), halo: null });
    // bóng mờ của cả ba mươi mốt bậc: tấm bản đồ có sẵn, lời tới đâu bậc đặc lại tới đó
    const mo = smooth(.2, 1.4, t), song = lin(T.tong, T.tong + 1.6, t);
    for (let i = 0; i < 31; i++) {
      const j = cua(i), q = NHOM[j], w = rong(i), y = yy(i), k = io(T.nh[j] + (i - q.a) * (j === 2 ? .05 : .09), T.nh[j] + (i - q.a) * (j === 2 ? .05 : .09) + .8, t);
      g.save(); g.globalAlpha = mo * .4 * (1 - k); g.strokeStyle = TRAM; g.lineWidth = 1.5; bo(g, CX, y, w, CAO, 7); g.stroke(); g.restore();
      if (k <= 0) continue;
      const tan = j === 3 ? smooth(T.than, T.than + 1.4, t) : 0;                                   // vô sắc: thân tan, chỉ còn đường sáng
      const nguoi = i === 4 ? smooth(T.nguoi - .1, T.nguoi + .5, t) : 0, troi = i > 4 && i < 11 ? smooth(T.sau + (i - 5) * .12, T.sau + (i - 5) * .12 + .35, t) * (1 - smooth(T.nh[2] - .4, T.nh[2] + .2, t)) : 0;
      const qua = song > 0 && song < 1 ? Math.max(0, 1 - Math.abs(song * 36 - 3 - i) / 3) : 0;      // lúc cộng lại: một vệt sáng đi từ đáy lên đỉnh
      g.save(); g.translate(0, (1 - k) * 26); g.globalAlpha = k * (1 - .9 * tan);
      const f = g.createLinearGradient(0, y - CAO / 2, 0, y + CAO / 2); f.addColorStop(0, q.c0); f.addColorStop(1, q.c1); g.fillStyle = f; g.shadowColor = "rgba(0,0,0,.5)"; g.shadowBlur = 10; g.shadowOffsetY = 4; bo(g, CX, y, w, CAO, 7); g.fill();
      g.shadowColor = "transparent"; g.globalAlpha = k * (1 - tan) * .5; g.fillStyle = "#fff"; bo(g, CX, y - CAO / 2 + 3, w - 16, 2, 1); g.fill();
      if (nguoi + troi + qua > 0) { g.globalAlpha = k * clamp(nguoi * .9 + troi * .55 + qua * .7); g.shadowColor = q.sang; g.shadowBlur = 26; g.fillStyle = q.sang; bo(g, CX, y, w, CAO, 7); g.fill(); }
      if (tan > 0) { g.globalAlpha = k * tan; g.shadowColor = "#FFF3CF"; g.shadowBlur = 18 + 8 * Math.sin(t * 1.6 + i); g.strokeStyle = "rgba(255,248,230,.92)"; g.lineWidth = 2; bo(g, CX, y, w, CAO, 9); g.stroke(); g.fillStyle = "#FFF8E6"; g.beginPath(); g.arc(CX, y, 3.2, 0, TAU); g.fill(); }
      g.restore();
    }
    // cõi người: ngọn đèn nhỏ ở đầu bậc thứ năm + nhãn bên trái
    const ng = smooth(T.nguoi, T.nguoi + .6, t) * (1 - smooth(T.tong - .5, T.tong, t));
    if (ng > 0) { const y = yy(4), x = CX - rong(4) / 2; g.save(); g.globalAlpha = ng; g.strokeStyle = NGHE; g.lineWidth = 3; g.beginPath(); g.moveTo(x - 10, y); g.lineTo(lerp(x - 10, 318, ng), y); g.stroke(); g.fillStyle = NGHE; g.shadowColor = NGHE; g.shadowBlur = 18; g.beginPath(); g.arc(x - 10, y, 8, 0, TAU); g.fill(); g.restore();
      st.type("cõi người", 300, y + 2, { font: PF, size: 52, weight: 700, color: NGA, align: "right", a: ng }); st.type("mình đang đứng", 300, y + 46, { size: 30, weight: 500, color: TRAM, align: "right", a: ng }); }
    // bốn con số: đọc tới thì hiện thành hàng, tới lượt nhóm nào thì bay về cạnh nhóm ấy
    NHOM.forEach((q, j) => {
      const hien = smooth(T.so[j] - .05, T.so[j] + .45, t), k = io(T.nh[j], T.nh[j] + 1.1, t); if (hien <= 0) return;
      const x = lerp(HANG[j], 1200, k), y = lerp(470, tam(q) + 38, k), size = lerp(170, 112, k), xuong = (1 - hien) * 24;
      st.type(q.so, x, y + xuong, { font: PF, size, weight: 900, color: j === 0 ? "#F0A070" : j === 1 ? NGHE : NGA, align: k > .5 ? "right" : "center", a: hien, blur: 18 });
      const nhan = smooth(T.nh[j] + .7, T.nh[j] + 1.3, t); if (nhan <= 0) return;
      st.type(q.ten, 1228, tam(q) + 10, { font: PF, size: 60, weight: 700, color: NGA, align: "left", a: nhan }); st.type(q.phu, 1230, tam(q) + 54, { size: 34, weight: 500, color: TRAM, align: "left", a: nhan });
      const y0 = yy(q.a + q.n - 1) - CAO / 2, y1 = yy(q.a) + CAO / 2, xb = CX + rong(q.a) / 2 + 26; g.save(); g.globalAlpha = nhan * .8; g.strokeStyle = TRAM; g.lineWidth = 2.5; g.lineCap = "round";
      g.beginPath(); g.moveTo(xb - 10, y0); g.lineTo(xb, y0); g.lineTo(xb, y1); g.lineTo(xb - 10, y1); g.moveTo(xb, tam(q)); g.lineTo(lerp(xb, 1084, nhan), tam(q)); g.stroke(); g.restore();
    });
    // cộng lại: ngoặc dài ôm cả toà tháp, số đếm lên 31
    const tg = io(T.tong, T.tong + 1.1, t);
    if (tg > 0) { const xb = 352, ya = yy(30) - 12, yb = yy(0) + 12; g.save(); g.globalAlpha = tg; g.strokeStyle = NGHE; g.lineWidth = 4; g.lineCap = "round"; g.beginPath(); g.moveTo(xb + 14, yb); g.lineTo(xb, yb); g.lineTo(xb, lerp(yb, ya, tg)); if (tg > .98) g.lineTo(xb + 14, ya); g.stroke(); g.restore();
      const dem = Math.round(lerp(0, 31, outCubic(T.dem - .2, T.dem + 1, t))); st.type(String(dem), 196, 500, { font: PF, size: 220, weight: 900, color: NGA, a: tg, blur: 26, halo: "rgba(240,178,74,.35)" }); st.type("cõi", 196, 580, { font: PF, size: 64, weight: 700, color: NGHE, a: smooth(T.dem + .6, T.dem + 1.2, t), italic: true }); }
    st.captions(t, { hot: "#F4B860", color: "#FFF6E2", size: 46, y: 990, stroke: 8, strokeColor: "rgba(24,12,6,.85)" }); st.finish(.04, .34);
  };
}
