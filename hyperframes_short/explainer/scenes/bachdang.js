// Bạch Đằng 1288 – sa bàn cắt mặt trước như bể kính: thấy cùng lúc thuyền trên mặt nước và cọc dưới lòng sông.
import { clamp, lerp, smooth, io, lin, outBack, outCubic, pulse, rng, noise, fbm, W, H } from "../lib/stage.js";
import { THREE, world, Kit, swarm, canvasTex, waveNormal, col } from "../lib/three3d.js";
import { thuyenTran, thuyenNguyen, coc, bui, sulVet, nuiDa, nguoi, co, SAC } from "../lib/viet3d.js";
export const fonts = ["Playfair Display"];
const CAO = 0, THAP = -1.32, BED = -2.05;
const tam = z => 1.5 * Math.sin(z * .11);                                                   // tim sông
const LACH = [[-1, -5.2], [1, -9.6], [-1, -14.5]];                                          // lạch hai bờ, chỗ giấu quân (minh hoạ)
function dat(x, z) {
  const d = Math.abs(x - tam(z)), s = Math.sign(x - tam(z)); let b = smooth(4.7, 6.7, d);
  for (const [m, z0] of LACH) if (s === m) b = Math.min(b, Math.max(smooth(.75, 1.75, Math.abs(z - z0 - (d - 5) * -.12)), smooth(10.5, 13, d) * .9));
  return lerp(BED + .18 * noise(x * 1.1, z * 1.1) + .035 * d, .34 + .5 * fbm(x * .35 + 4, z * .35, 3) + .22 * smooth(7, 12, d), b);
}
const NG = [[.1, -2.5], [-3.1, -3.9], [3.0, -4.6], [-.7, -7.0], [3.6, -8.9], [-3.3, -8.7], [1.1, -11.6], [-2.6, -13.2], [2.2, -15.6], [-.9, -18], [1.6, -21]];
const duong = P => { const c = new THREE.CatmullRomCurve3(P.map(p => new THREE.Vector3(p[0], 0, p[1])), false, "centripetal"); return k => { const u = clamp(k, .001, .999), p = c.getPointAt(u), q = c.getTangentAt(u); return [p.x, p.z, Math.atan2(-q.x, -q.z)]; }; };

export async function init(st) {
  const w = world({ sky: "#d8c9a4", fog: ["#d8c9a4", 24, 62], exposure: 1.08 }), { scene } = w;
  const hemi = w.hemi("#fff1d4", "#54604a", 1.5), sun = w.sun("#ffdca6", 3.0, [-13, 17, 9], 15, [0, 0, -8]);
  // đất: màu theo cao độ + vân bình độ như bản đồ khắc
  const nx = 104, nz = 160, X = 13, Z = 48, geo = new THREE.PlaneGeometry(1, 1, nx, nz), P = geo.attributes.position, C = [];
  for (let i = 0; i < P.count; i++) { const x = P.getX(i) * 2 * X, z = (P.getY(i) - .5) * Z, y = dat(x, z); P.setXYZ(i, x, y, z); const c = col("#4a3b26").lerp(col("#8c7a4c"), smooth(-2, -.3, y)).lerp(col("#7e8d4e"), smooth(.1, .5, y)).lerp(col("#5f7c43"), smooth(.55, 1, y + .25 * noise(x, z))); const v = .86 + .24 * noise(x * 2.3, z * 2.3); C.push(c.r * v, c.g * v, c.b * v); }
  geo.setAttribute("color", new THREE.Float32BufferAttribute(C, 3)); geo.computeVertexNormals(); const land = new THREE.Mesh(geo, new THREE.MeshLambertMaterial({ vertexColors: true })); land.receiveShadow = true; scene.add(land);
  // mặt cắt đất phía trước + khung gỗ sơn
  const K = new Kit(); K.grid((u, v) => { const x = lerp(-X, X, u), top = dat(x, 0); return [x, lerp(-3.3, top, v), .001]; }, 130, 9, "#8a6238", { shade: (x, y) => { const l = Math.floor((y + .1 * Math.sin(x * .9) + 6) / .27); return .62 + .42 * noise(l * 7.7, l) + .1 * noise(x * 6, y * 9); } }); scene.add(K.mesh(null, { cast: false, receive: false }));
  const F = new Kit(); F.box(X * 2 + 1.2, .5, .6, "#4a1511", { at: [0, -3.5, .1] }).box(X * 2 + 1.2, .07, .62, SAC.vang, { at: [0, -3.27, .12] }).box(X * 2 + 1.2, .05, .62, SAC.vang, { at: [0, -3.72, .12] }).box(X * 2 + 8, .1, 30, "#1d100c", { at: [0, -3.85, 10] }); scene.add(F.mesh());
  // núi đá vôi + cây ngập mặn hai bờ
  for (const [i, x, z, h, b] of [[1, -9.5, -17, 6.5, 2.3], [2, -11.5, -12, 4.6, 1.7], [3, 9.6, -21, 7.4, 2.5], [4, 11.4, -15.5, 5, 1.8], [5, -7.6, -27, 8, 2.7], [6, 8, -33, 9, 3], [7, -11, -36, 9, 3.2], [8, 1, -46, 9, 3.6], [9, -5.4, -43, 7, 2.6]]) { const m = nuiDa(i, h, b).mesh(); m.position.set(x, .1, z); scene.add(m); }
  const r = rng(4), trees = [], spots = []; for (let i = 0; i < 900 && spots.length < 210; i++) { const z = -.6 - r() * 40, x = (r() * 2 - 1) * 12.4, y = dat(x, z); if (y > .12 && !(z > -1.4 && Math.abs(x) < 6)) spots.push([x, y, z, .62 + r() * .75, r() * 6]); }
  for (let k = 0; k < 3; k++) { const s = swarm(sulVet(k + 1), 70); trees.push(s); scene.add(s.mesh); } spots.forEach((p, i) => trees[i % 3].set(Math.floor(i / 3), p[0], p[1], p[2], 0, p[4], 0, p[3])); trees.forEach(s => s.done());
  // cọc: xếp hàng so le, đứng hơi nghiêng ngược dòng
  const cocP = []; for (let j = 0; j < 9; j++) for (let i = 0; i < 12; i++) { const z = -.55 - j * 1.02 - r() * .3, x = tam(z) - 4.75 + i * .86 + (j % 2) * .42 + (r() - .5) * .22; if (Math.abs(x - tam(z)) < 4.9) cocP.push([x, dat(x, z) - .25, z, (r() - .5) * .16, r() * 6, .1 + (r() - .5) * .16, .86 + r() * .16]); }
  const cs = [1, 2].map(k => { const s = swarm(coc(k, 1.62), cocP.length); scene.add(s.mesh); return s; }), co1 = swarm(bui(2, "#7f8d45"), cocP.length); scene.add(co1.mesh);
  // thuyền, quân mai phục
  const TR = swarm(thuyenTran(), 16), NGs = swarm(thuyenNguyen(), NG.length); scene.add(TR.mesh, NGs.mesh);
  const Q = new Kit(), qp = []; for (let i = 0; i < 9; i++) nguoi(Q, (i % 3) * .24 - .24, 0, Math.floor(i / 3) * .24, i % 2 ? SAC.son : "#7a2a1a", { giao: true, s: 1.05 }); co(Q, .1, 0, .2, SAC.sonSang, SAC.vang, 1.3, .75); for (const s of [-1, 1]) for (const z of [-2.6, -7.2, -11.8, -16.5]) { const x = tam(z) + s * 7.1; qp.push([x, dat(x, z), z, s]); } const quan = swarm(Q, qp.length); scene.add(quan.mesh);
  // nước: mặt trên + mặt cắt trước
  const nm = waveNormal(256, 2.4), wm = new THREE.MeshPhongMaterial({ color: col("#2f8f8c"), specular: col("#ffe6b0"), shininess: 90, normalMap: nm, normalScale: new THREE.Vector2(.55, .55), transparent: true, opacity: .8 }); nm.repeat.set(5, 9);
  const nuoc = new THREE.Mesh(new THREE.PlaneGeometry(X * 2, Z), wm); nuoc.rotation.x = -Math.PI / 2; nuoc.position.z = -Z / 2; nuoc.receiveShadow = true; scene.add(nuoc);
  const fn = 120, fg = new THREE.BufferGeometry(), fp = new Float32Array((fn + 1) * 6), fc = new Float32Array((fn + 1) * 8), idx = []; for (let i = 0; i < fn; i++) idx.push(i * 2, i * 2 + 1, i * 2 + 2, i * 2 + 1, i * 2 + 3, i * 2 + 2); fg.setIndex(idx.map((v, i) => idx[i])); fg.setAttribute("position", new THREE.BufferAttribute(fp, 3)); fg.setAttribute("color", new THREE.BufferAttribute(fc, 4));
  const mat = new THREE.Mesh(fg, new THREE.MeshBasicMaterial({ vertexColors: true, transparent: true, side: THREE.DoubleSide, depthWrite: false, fog: false })); mat.frustumCulled = false; mat.renderOrder = 5; scene.add(mat);
  const vien = new THREE.Mesh(new THREE.PlaneGeometry(1, .035), new THREE.MeshBasicMaterial({ color: col("#eafff2"), transparent: true, opacity: .9 })); vien.renderOrder = 6; scene.add(vien);
  const cA = col("#2a9a90"), cB = col("#0b3d46");
  // tên lửa cung
  const ten = swarm(new Kit().rod([0, 0, -.32], [0, 0, .32], .014, "#3b2a18", { seg: 4 }).ball(.05, "#ff8a2a", { at: [0, 0, -.34], seg: 6, seg2: 5 }), 56, new THREE.MeshBasicMaterial({ vertexColors: true })); scene.add(ten.mesh); ten.mesh.castShadow = false;

  // vệt nước sau lái
  const vt = canvasTex(64, 256, (g, a, b) => { for (const s of [-1, 1]) for (let i = 0; i < 60; i++) { g.fillStyle = `rgba(235,255,246,${.5 * (1 - i / 60) ** 1.4})`; g.fillRect(a / 2 + s * (5 + i * .42) - 2, i * 4, 4, 4); } g.fillStyle = "rgba(220,250,240,.13)"; for (let i = 0; i < 60; i++) g.fillRect(a / 2 - 5 - i * .4, i * 4, 10 + i * .8, 4); });
  const vg = new THREE.PlaneGeometry(1, 1); vg.rotateX(-Math.PI / 2); const vet = swarm(vg, 27, new THREE.MeshBasicMaterial({ map: vt, transparent: true, depthWrite: false })); vet.mesh.castShadow = vet.mesh.receiveShadow = false; vet.mesh.renderOrder = 3; scene.add(vet.mesh);
  const T = i => st.cue(i), t1 = T(1) - .1, t2 = T(2) - .1, t3 = T(3) - .1, t4 = T(4) - .1, t5 = T(5) - .1, t6 = T(6) - .1, t7 = T(7) - .1, t8 = T(8) - .1, t9 = T(9) - .1;
  const dong = st.cue(1, "đóng"), phu = st.cue(1, "phủ"), gia = st.cue(3, "giả"), bon = st.cue(8, "bốn"), ket = st.cue(6, "mắc"), nho = st.cue(6, "cọc");
  const muc = t => t < t1 ? CAO : t < t2 ? THAP : t < t5 ? lerp(THAP, CAO, smooth(t2 + .1, t3 - .15, t)) : t < t9 ? lerp(CAO, THAP, .1 * smooth(t5, t6, t) + .9 * smooth(t6, ket + .25, t)) : lerp(THAP, CAO, smooth(t9 + .4, t9 + 3, t));
  const cam = [
    [0, [1.3, 1.05, 10.2], [0, -.42, -3], 43], [t1, [.3, .55, 8.3], [0, -.35, -3], 41],
    [t1, [-5.2, 4.2, 6.2], [.3, -1.5, -3.8], 40], [phu, [-2.4, 2.9, 5.0], [.4, -1.5, -4.2], 38], [t2, [-1.4, 2.4, 4.6], [.4, -1.35, -4.4], 38],
    [t2, [3.4, .5, 7.6], [-.2, -.95, -3], 38], [t3, [2.6, 1.15, 7.2], [-.2, -.6, -4], 38],
    [t3, [-3.4, 9.5, 2.5], [-1.4, 0, -11], 42], [t4, [1.5, 11, 3.5], [.4, 0, -10], 42], [t5, [3.6, 6.6, 8.2], [0, -.4, -5.5], 38],
    [t5, [-1.9, .15, 8.6], [-.2, -.85, -2], 36], [t6, [-1.2, .1, 7.6], [-.2, -.9, -2], 36], [ket, [1.6, .5, 7.2], [.2, -.75, -3.4], 40], [t7, [3.2, 1.5, 7.4], [0, -.6, -4.4], 42],
    [t7, [-8.5, 5.6, 6.5], [0, -.8, -6], 42], [t8, [-3.5, 9.5, 5.5], [0, -.8, -6.6], 42],
    [t8 + 1.2, [0, 25, -1.5], [0, -1, -8.4], 40], [t9, [0, 28, -2.6], [0, -1, -8.8], 40],
    [t9, [-1.2, 1.5, 11], [0, -.55, -4], 42], [st.dur, [1.2, 1.0, 10.1], [0, -.42, -3], 43]];
  const diRa = duong([[-10.5, -4.6], [-6.6, -5.3], [-1.4, -8.2], [.4, -12.6], [1.6, -14.4], [3.0, -13.2], [4.4, -10.6], [7.4, -9.5], [12.5, -9]]);
  // đợt khép vây: từ lạch hai bên + hai đầu bãi
  const vay = [[-10, -5, -5.6, -4.1], [-11.4, -5.6, -5.4, -6.0], [10, -9.6, 5.6, -7.2], [11.4, -9.2, 5.9, -9.6], [-10, -14.4, -5.6, -11.5], [-11.4, -14.8, -5.2, -13.6], [12, -10, 5.2, -11.9], [-12.5, -5.2, -5.2, -8.3], [13.5, -9.6, 5.6, -5.2], [-12.8, -14.4, -4.4, -16], [14.6, -9.8, 4.6, -14.0], [-14, -5.4, -4.9, -2.2]];

  return t => {
    const g = st.g, y = muc(t), toi = smooth(t9, t9 + .6, t), song = i => .05 * Math.sin(t * 1.7 + i * 2.1);
    sun.color.set("#ffdca6").lerp(col("#ff9a5a"), toi); sun.intensity = lerp(3, 2.5, toi); hemi.intensity = lerp(1.5, 1.05, toi); scene.fog.color.set("#d8c9a4").lerp(col("#c98f6a"), toi); scene.background.copy(scene.fog.color); scene.fog.near = t >= t8 && t < t9 ? 40 : 24; scene.fog.far = t >= t8 && t < t9 ? 90 : 62;
    nuoc.position.y = y; nm.offset.set(t * .012, t * .045); wm.opacity = t >= t1 && t < t2 ? .42 : lerp(.62, .84, smooth(THAP, CAO, y)); wm.color.set("#2f8f8c").lerp(col("#1f352c"), .85 * smooth(CAO, THAP, y)); wm.shininess = t >= t7 && t < t9 ? 300 : 90; wm.specular.set(t >= t8 && t < t9 ? "#1c1a12" : "#ffe6b0");
    for (let i = 0; i <= fn; i++) { const x = lerp(-X, X, i / fn), b = dat(x, 0), top = Math.max(b, y + .025 * Math.sin(x * 3 + t * 2.4) + .02 * Math.sin(x * 7.3 - t * 3.1)); fp.set([x, b, .02, x, top, .02], i * 6); fc.set([cB.r, cB.g, cB.b, .72, cA.r, cA.g, cA.b, .5], i * 8); } fg.attributes.position.needsUpdate = fg.attributes.color.needsUpdate = true;
    let xl = -6, xr = 6; for (let x = 0; x > -9; x -= .05) if (dat(x, 0) > y) { xl = x; break; } for (let x = 0; x < 9; x += .05) if (dat(x, 0) > y) { xr = x; break; } vien.position.set((xl + xr) / 2, y, .03); vien.scale.set(xr - xl, 1, 1);
    // cọc: đoạn đầu được nện xuống từng cọc
    cocP.forEach((p, i) => { const s = cs[i % 2], a = i < 26 ? t1 - 1 : t1 + .35 + ((i - 26) / (cocP.length - 26)) * (phu - t1 - .6), k = t >= t1 && t < t2 ? lin(a, a + .28, t) : 1, dy = (1 - k * k) * 2.6 + (t >= t1 && k >= 1 && t < a + .45 && t < t2 ? -.05 * Math.sin((t - a - .28) * 40) * Math.exp(-(t - a - .28) * 18) : 0); s.set(i, p[0], p[1] + dy, p[2], p[3], p[4], p[5], k <= 0 ? .0001 : p[6]); const q = t < t1 ? 1 : outBack(phu + (i % 17) * .045, phu + .3 + (i % 17) * .045, t); co1.set(i, p[0], p[1] + 1.38 * p[6], p[2] + .02, 0, p[4] * 2, 0, q <= 0.001 ? .0001 : q * .8 * lerp(1, .55, smooth(t5, ket, t))); cs[1 - i % 2].set(i, 0, -40, 0, 0, 0, 0, .0001); }); cs.forEach(s => s.done()); co1.done();
    // thuyền Nguyên: đuổi vào bãi, khi nước rút thì kẹt lại và nghiêng
    const co_ng = t < t1 || (t >= t3 && t < t9), D = t < t1 ? lerp(5.2, 2.4, lin(0, t1, t)) : lerp(18, 0, outCubic(gia - .3, t5 + .3, t) * .55 + .45 * lin(gia - .3, t5 + .3, t));
    NG.forEach((p, i) => { const z = p[1] - D, vuong = i < 7 ? 1 : .7, rest = lerp(-.55, -.86, i < 7 ? 0 : 1), f = Math.max(y, rest), ng = smooth(rest + .05, rest - .5, y) * vuong, sg = i % 2 ? 1 : -1; NGs.set(i, p[0] + tam(z) * .7 - tam(p[1]) * .7, f + .16 + song(i) * (1 - ng), z, (i % 3 - 1) * .1 * ng + .015 * Math.sin(t * 1.3 + i), Math.PI + (sg * .06) + ng * sg * .2, sg * (.03 * Math.sin(t * 1.5 + i) + ng * (.2 + .05 * (i % 3))), co_ng ? .92 : .0001); const vk = co_ng && t < t6 ? 1 - smooth(t5, t6, t) : 0; vet.set(i, p[0] + tam(z) * .7 - tam(p[1]) * .7, y + .03, z - 4.1, 0, Math.PI, 0, vk > .02 ? [2.7, 1, 5 * vk] : .0001); }); NGs.done();
    // thuyền Trần
    for (let i = 0; i < 16; i++) { let p = null; if (t >= t1 && t < t2 && i < 3) p = [[-3.4, -2.2, .5], [3.8, -4.4, -2.4], [-2.2, -8.8, 1.2]][i]; else if (t >= t3 && t < t5 && i < 4) { const k = lin(t3 - .4, t5 - .9, t); p = diRa(k * 1.3 - .02 - i * .085); } else if (t >= t7 && t < t9 && i < 12) { const v = vay[i], k = outCubic(t7 - .3 + (i % 4) * .12, t8 + .9, t), ax = lerp(v[0], v[2], k), az = lerp(v[1], v[3], k); p = [ax, az, Math.atan2(-(v[2] - v[0]), -(v[3] - v[1]))]; } else if (t >= t9 && i < 2) p = [[2.2 - (t - t9) * .22, -4.8 + (t - t9) * .1, 1.9], [-1.8 - (t - t9) * .16, -10, 1.7]][i];
      if (p) TR.set(i, p[0], y + .1 + song(i + 4), p[1], .02 * Math.sin(t * 2 + i), p[2], .05 * Math.sin(t * 1.9 + i), .86); else TR.set(i, 0, -20, 0, 0, 0, 0, .0001); const vk = !p ? 0 : t >= t3 && t < t9 ? (t < t5 ? 1 : 1 - smooth(t8, t8 + .9, t)) : t >= t9 ? .5 : 0; if (vk > .02) vet.set(11 + i, p[0] + Math.sin(p[2]) * 2.7, y + .03, p[1] + Math.cos(p[2]) * 2.7, 0, p[2], 0, [1.5, 1, 3.2 * vk]); else vet.set(11 + i, 0, -20, 0, 0, 0, 0, .0001); } TR.done(); vet.done();
    const qk = t < t1 ? 0 : t >= t7 && t < t9 ? 1 : 0; qp.forEach((p, i) => quan.set(i, lerp(p[0] + p[3] * 2, p[0] - p[3] * .5, smooth(t7, t7 + 1, t)), p[1] + .02 + .05 * Math.abs(Math.sin(t * 6 + i)), p[2], 0, p[3] > 0 ? 1.57 : -1.57, 0, qk ? 1.15 : .0001)); quan.done();
    for (let i = 0; i < 56; i++) { const s = qp[i % qp.length], a = t7 + .35 + (i * .618 % 1) * 2.4, k = (t - a) / .85, d = NG[i % 7]; if (k > 0 && k < 1 && t < t9) { const x = lerp(s[0], d[0] + (i % 5 - 2) * .3, k), z = lerp(s[2], d[1] + (i % 3 - 1) * .5, k), hh = 2.4 * k * (1 - k) * 2 + lerp(.8, .3, k), vy = 4.8 * (1 - 2 * k); ten.set(i, x, hh, z, Math.atan2(vy, 7), Math.atan2(-(d[0] - s[0]), -(d[1] - s[2])), 0, 1.25); } else ten.set(i, 0, -30, 0, 0, 0, 0, .0001); } ten.done();

    w.shoot(st, cam, t, .04);
    // ---- lớp chữ ----
    const D1 = "Playfair Display", vang = "#FFD98A";
    st.shade(0, 620, `rgba(28,18,10,${lerp(.62, .5, toi)})`, "rgba(28,18,10,0)"); st.shade(1920, 1240, "rgba(16,12,8,.86)", "rgba(16,12,8,0)");
    if (t < t1) { const k = 1 - smooth(t1 - .25, t1, t); st.type("DƯỚI MẶT NƯỚC", 540, 300, { size: 92, font: D1, weight: 800, color: "#fff6df", a: k, blur: 24 }); st.type("CÓ GÌ?", 540, 438, { size: 138, font: D1, weight: 800, color: vang, a: k, blur: 24 }); }
    if (t >= t1 && t < t2) { const k = smooth(t1, t1 + .3, t); st.type("Sông Bạch Đằng", 540, 280, { size: 84, font: D1, weight: 800, color: "#fff6df", a: k, blur: 22 }); st.type("1288", 540, 400, { size: 112, font: D1, weight: 800, color: vang, a: k, blur: 22 }); }
    // thước nước: người xem đọc được con triều
    const tg = Math.max(pulse(t2, t3, t, .2), pulse(t5, t7, t, .2)); if (tg > 0) { const x = 118, a = 560, b = 1130, ky = lerp(b - 70, a + 70, (y - THAP) / (CAO - THAP)); g.save(); g.globalAlpha = tg; g.shadowColor = "rgba(0,0,0,.6)"; g.shadowBlur = 14; g.fillStyle = "rgba(20,14,9,.62)"; g.beginPath(); g.roundRect(x - 34, a - 18, 68, b - a + 36, 34); g.fill(); g.beginPath(); g.roundRect(x - 40, a - 136, 184, 112, 22); g.fill(); g.shadowBlur = 0; g.save(); g.beginPath(); g.roundRect(x - 24, a - 8, 48, b - a + 16, 24); g.clip(); const q = g.createLinearGradient(0, ky, 0, b); q.addColorStop(0, "#63d3c4"); q.addColorStop(1, "#11595d"); g.fillStyle = q; g.beginPath(); g.moveTo(x - 30, b + 20); for (let i = -30; i <= 30; i += 4) g.lineTo(x + i, ky + Math.sin(i * .16 + t * 5) * 5); g.lineTo(x + 30, b + 20); g.fill(); g.restore(); g.strokeStyle = vang; g.lineWidth = 4; for (let i = 0; i <= 8; i++) { const yy = lerp(a + 14, b - 14, i / 8); g.beginPath(); g.moveTo(x + 24, yy); g.lineTo(x + (i % 4 ? 8 : -2), yy); g.stroke(); } g.restore(); const up = t < t5 || t >= t9; st.type("TRIỀU", x - 20, a - 86, { size: 40, align: "left", a: tg, color: "#fff6df" }); st.type(up ? "DÂNG" : "RÚT", x - 20, a - 38, { size: 46, weight: 800, align: "left", a: tg, color: up ? "#8ff0df" : vang }); }
    if (t >= t3 && t < t5) { const a = TR.mesh, M = new THREE.Matrix4(); a.getMatrixAt(0, M); const p = w.px(M.elements[12], .9, M.elements[14]); st.tag("Thuyền Trần", p[0], p[1], clamp(p[0], 250, 800), p[1] - 110, pulse(t3 + .35, gia + .1, t, .3), { size: 46, line: "#ff9d7a" }); NGs.mesh.getMatrixAt(0, M); const q = w.px(M.elements[12], 2.6, M.elements[14]); st.tag("Thuyền Nguyên", q[0], q[1], clamp(q[0] + 40, 280, 780), Math.max(470, q[1] - 130), pulse(gia + .5, t5 - .1, t, .4), { size: 46, line: "#9fc3e8" }); }
    if (t >= t6 && t < t7) { const p = w.px(...[cocP[7][0], cocP[7][1] + 1.7, cocP[7][2]]); st.type("MẮC CẠN", 560, 380, { size: 128, font: D1, weight: 800, color: vang, a: smooth(ket - .05, ket + .12, t), blur: 26 }); }
    if (t >= t7 && t < t8) st.type("Phục binh hai bờ", 540, 330, { size: 84, font: D1, weight: 800, color: "#fff6df", a: pulse(t7 + .1, t8, t, .25), blur: 24 });
    if (t >= t8 && t < t9) { const k = pulse(bon - .75, t9, t, .25), n = Math.round(lerp(120, 400, outCubic(bon - .7, bon + .3, t)) / 10) * 10; st.type("Toàn thư chép", 540, 400, { size: 100, font: D1, weight: 800, color: "#fff6df", a: pulse(t8 + .1, bon - .7, t, .25), blur: 24 }); st.type("HƠN " + n, 540, 420, { size: 190, font: D1, weight: 800, color: vang, a: k, blur: 30 }); st.type("chiếc thuyền bị bắt", 540, 505, { size: 56, color: "#fff6df", a: k, blur: 20 }); st.type("theo Đại Việt sử ký toàn thư", 540, 566, { size: 34, weight: 600, color: "#f1dfb8", a: k }); }
    if (t >= t9) { const k = smooth(t9 + .15, t9 + .5, t); st.type("CỌC GỖ", 540, 290, { size: 112, font: D1, weight: 800, color: "#fff6df", a: k, blur: 24 }); st.type("hay", 540, 362, { size: 52, font: D1, weight: 700, italic: true, color: "#fff6df", a: smooth(st.cue(9, "hay") - .1, st.cue(9, "hay") + .2, t), blur: 20 }); st.type("CON NƯỚC?", 540, 474, { size: 124, font: D1, weight: 800, color: vang, a: smooth(st.cue(9, "hay") - .1, st.cue(9, "hay") + .2, t), blur: 24 }); }
    if (t >= t3 && t < t9) st.type("Thế trận, dáng thuyền, cọc: minh hoạ", 48, 1890, { size: 26, weight: 500, align: "left", color: "rgba(255,240,210,.7)", blur: 6 });
    st.captions(t); st.finish(.05, .42);
  };
}
