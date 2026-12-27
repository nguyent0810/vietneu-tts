// FS · Short "Kim Lâu 2027: năm sinh của bạn nằm ở ô nào?" · khuôn K1 "bảng sống", lặp vòng.
// Khung 0 đã là bảng tra đủ 36 năm sinh (1970–2005) trong chín ô, bốn ô Kim Lâu dát vàng sẵn: người xem tìm thấy mình trước khi nghe hết câu đầu.
// Phần explainer chỉ THÊM lời đáp cho "vì sao là số dư": một hạt vàng đếm qua chín ô rồi quay về ô một.
// Chất liệu FS: sơn mài (then, cánh gián, vàng quỳ). Không người, không màu doạ: ô phạm là ô dát vàng, không tô đỏ.
import { clamp, lerp, lin, smooth, io, outCubic, outBack, pulse, rng, fbm, mk, W, H } from "../lib/stage.js";
export const fonts = ["Playfair Display"];
const PF = "Playfair Display", TAU = Math.PI * 2;
const VANG = "#E8C36A", VANG2 = "#B98A2E", NGA = "#F1E6CF", THEN = "#2a0c08", NGOC = "#7FD3A6";
const NAM = 2027, Y0 = 1970, Y1 = 2005;                      // tuổi mụ năm 2027 = 2028 − năm sinh (người sinh trước Tết tính theo năm âm trước)
const GX = 40, GY = 412, CW = 290, CH = 304, GAP = 20;       // lưới dừng ở x = 950: chừa cột nút Shorts bên phải
const TEN = { 1: "THÂN", 3: "THÊ", 6: "TỬ", 8: "LỤC SÚC" };
const O = Array.from({ length: 9 }, (_, i) => { const r = (i + 1) % 9; return { r, x: GX + (i % 3) * (CW + GAP), y: GY + Math.floor(i / 3) * (CH + GAP), nam: [], kl: TEN[r] }; });
for (let b = Y0; b <= Y1; b++) O[((NAM + 1 - b) % 9 + 8) % 9].nam.push(b);
const lo = i => [O[i].x + CW - 46, O[i].y + 48];             // lỗ đặt hạt ở góc phải trên mỗi ô

function nen() {                                            // nền then loang cánh gián + bụi vàng quỳ
  const c = mk(W, H), g = c.getContext("2d"), s = mk(135, 240), q = s.getContext("2d"), d = q.createImageData(135, 240), r = rng(27);
  for (let y = 0; y < 240; y++) for (let x = 0; x < 135; x++) { const v = fbm(x * .02 + 3, y * .012, 3), k = clamp((v - .3) * 1.7) ** 1.5, i = (y * 135 + x) * 4; d.data[i] = 16 + 64 * k; d.data[i + 1] = 8 + 13 * k; d.data[i + 2] = 7 + 5 * k; d.data[i + 3] = 255; }
  q.putImageData(d, 0, 0); g.imageSmoothingQuality = "high"; g.drawImage(s, 0, 0, W, H);
  const v = g.createRadialGradient(W / 2, 860, 300, W / 2, 860, 1300); v.addColorStop(0, "rgba(0,0,0,0)"); v.addColorStop(1, "rgba(0,0,0,.8)"); g.fillStyle = v; g.fillRect(0, 0, W, H);
  for (let i = 0; i < 700; i++) { const x = r() * W, y = r() * H, z = .8 + r() * 2.4; g.globalAlpha = .08 + r() * .34; g.fillStyle = r() < .8 ? VANG : NGA; g.fillRect(x, y, z, z * (.6 + r())); }
  g.globalAlpha = 1; return c;
}
function vangQuy() {                                         // lá vàng quỳ: từng miếng vuông dát chồng mép, có vết rạn
  const c = mk(232, 232), g = c.getContext("2d"), r = rng(11);
  for (let j = 0; j < 4; j++) for (let i = 0; i < 4; i++) { const k = r(); g.fillStyle = `rgb(${226 + k * 22 | 0},${186 + k * 26 | 0},${92 + k * 34 | 0})`; g.fillRect(i * 58, j * 58, 58, 58); g.fillStyle = "rgba(120,74,16,.28)"; g.fillRect(i * 58 + (r() * 5 | 0), j * 58, 1.5, 58); g.fillRect(i * 58, j * 58 + (r() * 5 | 0), 58, 1.5); }
  for (let i = 0; i < 260; i++) { g.globalAlpha = r() * .2; g.fillStyle = r() < .55 ? "#fff6cf" : "#7a4a12"; g.fillRect(r() * 232, r() * 232, 2 + r() * 16, 1 + r() * 3); }
  return c;
}
const rr = (g, x, y, w, h, r) => { g.beginPath(); g.roundRect(x, y, w, h, r); };

export async function init(st) {
  const g = st.g, NEN = nen(), LA = vangQuy();
  // ---- lưới chín ô vẽ sẵn: đây là thứ người xem đọc ở khung 0, không cảnh nào che nó ----
  const LUOI = mk(W, H), d = LUOI.getContext("2d"), pat = d.createPattern(LA, "repeat");
  const chu = (s, x, y, o) => st.type(s, x, y, { g: d, halo: null, ...o });
  for (const o of O) {
    d.save(); d.shadowColor = "rgba(0,0,0,.7)"; d.shadowBlur = 26; d.shadowOffsetY = 10; rr(d, o.x, o.y, CW, CH, 20);
    if (o.kl) { d.fillStyle = pat; d.fill(); d.shadowColor = "transparent"; const q = d.createLinearGradient(0, o.y, 0, o.y + CH); q.addColorStop(0, "rgba(255,246,200,.28)"); q.addColorStop(1, "rgba(110,62,10,.34)"); d.fillStyle = q; d.fill(); d.strokeStyle = "#FFF0B8"; d.lineWidth = 3; d.stroke(); }
    else { const q = d.createLinearGradient(0, o.y, 0, o.y + CH); q.addColorStop(0, "#43150c"); q.addColorStop(1, "#1e0906"); d.fillStyle = q; d.fill(); d.shadowColor = "transparent"; d.strokeStyle = "rgba(185,138,46,.7)"; d.lineWidth = 2; d.stroke(); }
    d.restore();
    const dam = o.kl ? THEN : VANG, sang = o.kl ? THEN : NGA;
    chu("DƯ", o.x + 26, o.y + 62, { size: 26, weight: 800, color: dam, align: "left", track: 3, a: .85 });
    chu(String(o.r), o.x + 82, o.y + 70, { size: 62, font: PF, weight: 700, color: dam, align: "left" });
    const [lx, ly] = lo(O.indexOf(o)); d.fillStyle = o.kl ? "rgba(70,36,6,.55)" : "rgba(0,0,0,.5)"; d.beginPath(); d.arc(lx, ly, 19, 0, TAU); d.fill(); d.strokeStyle = o.kl ? "rgba(255,244,200,.7)" : "rgba(185,138,46,.6)"; d.lineWidth = 1.5; d.stroke();
    o.nam.forEach((b, k) => chu(String(b), o.x + CW * (k % 2 ? .745 : .255), o.y + 150 + Math.floor(k / 2) * 62, { size: 43, weight: 700, color: sang }));
    d.fillStyle = o.kl ? "rgba(70,36,6,.4)" : "rgba(185,138,46,.28)"; d.fillRect(o.x + 30, o.y + 236, CW - 60, 1.5);
    chu(o.kl ? "KIM LÂU " + o.kl : "không phạm", o.x + CW / 2, o.y + 276, o.kl ? { size: 28, weight: 800, color: "#5a1a10", track: 1 } : { size: 25, weight: 600, color: NGA, a: .42 });
  }
  const c = (i, w, n) => st.cue(i, w, n);
  const T = { mot: c(1, "một"), ba: c(1, "ba"), sau: c(1, "sáu"), tam: c(1, "tám"), visao: c(2), lay: c(2, "Lấy"), quay: c(2, "quay"),
    sinh: c(3), tuoi: c(3, "tuổi"), bon: c(3, "bốn"), du: c(3, "dư"), khong: c(3, "Không") };
  const D = st.dur, BUOC = .22;
  const nhay = u => { const i = Math.floor(u), f = u - i, a = lo(((i % 9) + 9) % 9), b = lo((((i + 1) % 9) + 9) % 9), k = io(0, 1, clamp(f * 1.6 - .3)); return [lerp(a[0], b[0], k), lerp(a[1], b[1], k) - Math.sin(k * Math.PI) * 34]; };
  const mix = (p, q, k) => [lerp(p[0], q[0], k), lerp(p[1], q[1], k)];
  const hat = t => {                                          // vị trí hạt vàng: hàm thuần của t, khung cuối trùng khung 0
    let p;
    if (t < T.visao) p = nhay(t / BUOC);
    else if (t < T.lay) p = mix(nhay(T.visao / BUOC), lo(0), io(T.visao, T.lay, t));
    else if (t < T.quay) p = nhay(lin(T.lay, T.quay, t) * 8);                                                   // đếm thong thả ô 1 tới ô 9
    else if (t < T.sinh) { const k = io(T.quay, T.quay + .55, t); p = mix(lo(8), lo(0), k); p[1] -= Math.sin(k * Math.PI) * 150; }   // vòng về ô một
    else if (t < T.bon) p = lo(0);
    else if (t < T.du) p = nhay(lin(T.bon, T.du, t) * 36);                                                    // bốn vòng trọn
    else p = nhay(Math.min(1, lin(T.du, T.du + .5, t)) * .999 + (t >= T.du + .5 ? .001 : 0));                 // thêm hai bước: ô 1 rồi ô 2 (hạt 37, 38)
    return mix(p, nhay((t - D) / BUOC), smooth(D - .55, D - .2, t));
  };
  const vong = t => t < T.bon ? 0 : Math.min(4, Math.floor(lin(T.bon, T.du, t) * 4) + (t < T.du ? 1 : 0));
  const het = t => 1 - st.ve(t, .5);                          // mọi lớp phủ tắt trong nửa giây cuối để khép vòng

  return t => {
    g.drawImage(NEN, 0, 0);
    // ---- đầu bài ----
    st.type("KIM LÂU · NĂM ĐINH MÙI " + NAM, 495, 124, { size: 30, weight: 700, color: VANG, track: 6, a: .9 });
    st.type("TUỔI MỤ CHIA 9", 495, 268, { size: 104, font: PF, weight: 700, color: NGA, stroke: 0 });
    const vd = smooth(T.sinh - .25, T.sinh + .2, t) * het(t);
    st.type("Năm sinh của bạn nằm ở ô nào?", 495, 346, { size: 44, weight: 600, color: VANG, a: 1 - vd });
    if (vd > 0) {
      const b2 = smooth(T.bon - .15, T.bon + .25, t), s1 = "1990  ·  tuổi mụ 38";
      st.type(s1, 495, 350, { size: 54, font: PF, weight: 700, color: VANG, a: vd * (1 - b2) * smooth(T.sinh, T.sinh + .3, t) });
      if (b2 > 0) { const v = vong(t), xong = smooth(T.du, T.du + .3, t);
        st.type("38  =  9 × " + (v || 1) + " vòng" + (xong > .5 ? "  +  2" : ""), 495, 350, { size: 56, font: PF, weight: 700, color: xong > .5 ? NGOC : VANG, a: vd * b2 }); }
    }
    g.drawImage(LUOI, 0, 0);
    // ---- ánh bóng lướt qua bốn ô vàng (bốn lượt trọn một bài: tự khép vòng) ----
    const sw = (st.p(t) * 4) % 1;
    for (const o of O) if (o.kl) { g.save(); rr(g, o.x, o.y, CW, CH, 20); g.clip(); const x0 = o.x - 260 + (sw * 2.2 - .3) * (CW + 520) - (o.y - GY) * .35, q = g.createLinearGradient(x0, 0, x0 + 150, 60); q.addColorStop(0, "rgba(255,255,235,0)"); q.addColorStop(.5, "rgba(255,255,235,.5)"); q.addColorStop(1, "rgba(255,255,235,0)"); g.fillStyle = q; g.fillRect(o.x, o.y, CW, CH); g.restore(); }
    // ---- câu 2: từng ô Kim Lâu được gọi tên ----
    [[T.mot, 0], [T.ba, 2], [T.sau, 5], [T.tam, 7]].forEach(([tc, i]) => { const k = lin(tc, tc + .9, t); if (k <= 0 || k >= 1) return; const o = O[i], e = outCubic(0, 1, k) * 26; g.save(); g.globalAlpha = (1 - k) ** 1.3; g.strokeStyle = "#FFF6CF"; g.lineWidth = 7; g.shadowColor = VANG; g.shadowBlur = 30; rr(g, o.x - e, o.y - e, CW + e * 2, CH + e * 2, 20 + e); g.stroke(); g.restore(); });
    // ---- câu 3: lỗ đã đếm qua sáng dần, tới ô chín thì cả vệt tắt ----
    const dem = lin(T.lay, T.quay, t) * 8, tat = 1 - smooth(T.quay + .1, T.quay + .6, t);
    if (t >= T.lay && tat > 0) for (let i = 0; i < 9; i++) { const k = clamp(dem - i + .4) * tat; if (k <= 0) continue; const [x, y] = lo(i); g.save(); g.globalAlpha = k * .9; g.fillStyle = "#FFE9A8"; g.shadowColor = VANG; g.shadowBlur = 18; g.beginPath(); g.arc(x, y, 9, 0, TAU); g.fill(); g.restore(); st.type(String(i + 1), x - 44, y + 12, { size: 34, font: PF, weight: 700, color: O[i].kl ? THEN : "#FFE9A8", a: k, halo: null }); }
    // ---- câu 4: năm 1990 trong ô dư 2 ----
    const o2 = O[1], k90 = smooth(T.sinh, T.sinh + .35, t) * het(t), kp = smooth(T.du + .35, T.du + .75, t) * het(t);
    if (k90 > 0) { const i = o2.nam.indexOf(1990), x = o2.x + CW * (i % 2 ? .745 : .255), y = o2.y + 150 + Math.floor(i / 2) * 62; g.save(); g.globalAlpha = k90; g.strokeStyle = kp > .5 ? NGOC : VANG; g.lineWidth = 4; g.shadowColor = g.strokeStyle; g.shadowBlur = 16; rr(g, x - 66, y - 46, 132, 62, 14); g.stroke(); g.restore(); }
    if (kp > 0) { g.save(); g.globalAlpha = kp; g.strokeStyle = NGOC; g.lineWidth = 5; g.shadowColor = NGOC; g.shadowBlur = 34; rr(g, o2.x, o2.y, CW, CH, 20); g.stroke(); g.fillStyle = "#12241b"; rr(g, o2.x + 34, o2.y + 246, CW - 68, 44, 22); g.fill(); g.restore(); st.type("KHÔNG PHẠM", o2.x + CW / 2, o2.y + 279, { size: 28, weight: 800, color: NGOC, a: kp, track: 2, halo: null }); }
    // ---- hạt vàng ----
    const [hx, hy] = hat(t); g.save(); g.shadowColor = "#FFD97A"; g.shadowBlur = 34; const q = g.createRadialGradient(hx - 6, hy - 7, 2, hx, hy, 19); q.addColorStop(0, "#FFFBE6"); q.addColorStop(.45, "#F5CE6A"); q.addColorStop(1, "#A8741C"); g.fillStyle = q; g.beginPath(); g.arc(hx, hy, 17, 0, TAU); g.fill(); g.restore();
    st.type("Dân gian truyền lại, để tham khảo · sinh trước Tết tính theo năm âm", 495, 1556, { size: 25, weight: 500, color: NGA, a: .5, halo: null });
    st.captions(t); st.finish(.05, .4);
  };
}
