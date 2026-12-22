// Phần 3D dùng chung: dựng renderer, gộp khối có màu đỉnh (ít lệnh vẽ -> nhẹ khi không có GPU), chiếu điểm 3D ra px.
import * as THREE from "three";
import { W, H, camAt, noise, fbm, mk, rng } from "./stage.js";
export { THREE };
export const col = c => new THREE.Color(c);

// ?nhe=1 (capture.py --light): bỏ khử răng cưa MSAA, bóng 1024 – cho máy không GPU
const NHE = new URLSearchParams(location.search).has("nhe");
export function world({ sky = "#c9d6d2", fog = null, exposure = 1, shadow = 2048 } = {}) {
  if (NHE) shadow = Math.min(shadow, 1024);
  const r = new THREE.WebGLRenderer({ antialias: !NHE, preserveDrawingBuffer: true, powerPreference: "high-performance" }); r.setSize(W, H, false); r.setPixelRatio(1);
  r.shadowMap.enabled = !!shadow; r.shadowMap.type = THREE.PCFSoftShadowMap; r.toneMapping = THREE.ACESFilmicToneMapping; r.toneMappingExposure = exposure;
  const scene = new THREE.Scene(); if (sky) scene.background = typeof sky === "string" ? col(sky) : sky; if (fog) scene.fog = new THREE.Fog(col(fog[0]), fog[1], fog[2]);
  const cam = new THREE.PerspectiveCamera(35, W / H, .1, 400);
  return {
    r, scene, cam,
    sun(c, i, pos, box = 20, look = [0, 0, 0]) { const s = new THREE.DirectionalLight(col(c), i); s.position.set(...pos); s.target.position.set(...look); s.castShadow = !!shadow; s.shadow.mapSize.set(shadow || 16, shadow || 16); Object.assign(s.shadow.camera, { left: -box, right: box, top: box, bottom: -box, near: 1, far: 140 }); s.shadow.bias = -.0006; s.shadow.normalBias = .04; scene.add(s, s.target); return s; },
    hemi(a, b, i) { const h = new THREE.HemisphereLight(col(a), col(b), i); scene.add(h); return h; },
    shoot(st, keys, t, sway = 0) { const c = Array.isArray(keys) ? camAt(keys, t) : keys; cam.fov = c.fov; cam.position.set(c.pos[0] + Math.sin(t * .5) * sway, c.pos[1] + Math.sin(t * .37) * sway * .5, c.pos[2]); cam.up.set(0, 1, 0); cam.lookAt(...c.look); cam.updateProjectionMatrix(); cam.updateMatrixWorld(); r.render(scene, cam); st.g.drawImage(r.domElement, 0, 0); },
    px(x, y, z) { const v = new THREE.Vector3(x, y, z).project(cam); return [(v.x + 1) * W / 2, (1 - v.y) * H / 2, v.z < 1]; },
  };
}

// Gộp nhiều khối nhỏ (mỗi khối một màu, tuỳ chọn sắc đậm nhạt) thành một BufferGeometry có màu đỉnh.
export class Kit {
  constructor() { this.p = []; this.n = []; this.c = []; }
  add(geo, color, { at = [0, 0, 0], rot = [0, 0, 0], scale = [1, 1, 1], m = null, shade = null } = {}) {
    const g = geo.index ? geo.toNonIndexed() : geo; const M = m || new THREE.Matrix4().compose(new THREE.Vector3(...at), new THREE.Quaternion().setFromEuler(new THREE.Euler(...rot)), new THREE.Vector3(...(typeof scale === "number" ? [scale, scale, scale] : scale)));
    const N = new THREE.Matrix3().getNormalMatrix(M), v = new THREE.Vector3(), P = g.attributes.position, Q = g.attributes.normal, base = col(color);
    for (let i = 0; i < P.count; i++) { v.fromBufferAttribute(P, i).applyMatrix4(M); this.p.push(v.x, v.y, v.z); const k = shade ? shade(v.x, v.y, v.z) : 1; this.c.push(base.r * k, base.g * k, base.b * k); v.fromBufferAttribute(Q, i).applyMatrix3(N).normalize(); this.n.push(v.x, v.y, v.z); } return this;
  }
  box(w, h, d, color, o) { return this.add(new THREE.BoxGeometry(w, h, d), color, o); }
  cyl(a, b, h, color, o = {}) { return this.add(new THREE.CylinderGeometry(a, b, h, o.seg || 10, 1), color, o); }
  ball(r, color, o = {}) { return this.add(new THREE.SphereGeometry(r, o.seg || 10, o.seg2 || 8), color, o); }
  cone(r, h, color, o = {}) { return this.add(new THREE.ConeGeometry(r, h, o.seg || 8), color, o); }
  // thanh nối hai điểm
  rod(a, b, r, color, o = {}) { const A = new THREE.Vector3(...a), B = new THREE.Vector3(...b), d = B.clone().sub(A), q = new THREE.Quaternion().setFromUnitVectors(new THREE.Vector3(0, 1, 0), d.clone().normalize()); return this.add(o.flat ? new THREE.BoxGeometry(r * 2, d.length(), o.flat) : new THREE.CylinderGeometry(o.r2 || r, r, d.length(), o.seg || 7, 1), color, { m: new THREE.Matrix4().compose(A.add(B).multiplyScalar(.5), q, new THREE.Vector3(1, 1, 1)), shade: o.shade }); }
  // mặt lưới f(u,v)->[x,y,z], u,v trong 0..1; hai mặt nếu double
  grid(f, nu, nv, color, { double = false, shade = null } = {}) { const base = col(color), a = new THREE.Vector3(), b = new THREE.Vector3(), c = new THREE.Vector3(), n = new THREE.Vector3(); const tri = (A, B, C, s) => { a.set(...A); b.set(...B); c.set(...C); n.copy(b).sub(a).cross(c.clone().sub(a)).normalize().multiplyScalar(s); for (const P of s > 0 ? [A, B, C] : [A, C, B]) { this.p.push(...P); this.n.push(n.x, n.y, n.z); const k = shade ? shade(...P) : 1; this.c.push(base.r * k, base.g * k, base.b * k); } }; for (let i = 0; i < nu; i++) for (let j = 0; j < nv; j++) { const p = f(i / nu, j / nv), q = f((i + 1) / nu, j / nv), r = f((i + 1) / nu, (j + 1) / nv), s = f(i / nu, (j + 1) / nv); for (const d of double ? [1, -1] : [1]) { tri(p, q, r, d); tri(p, r, s, d); } } return this; }
  geo() { const g = new THREE.BufferGeometry(); g.setAttribute("position", new THREE.Float32BufferAttribute(this.p, 3)); g.setAttribute("normal", new THREE.Float32BufferAttribute(this.n, 3)); g.setAttribute("color", new THREE.Float32BufferAttribute(this.c, 3)); return g; }
  mesh(mat = null, { cast = true, receive = true } = {}) { const m = new THREE.Mesh(this.geo(), mat || new THREE.MeshLambertMaterial({ vertexColors: true })); m.castShadow = cast; m.receiveShadow = receive; return m; }
}
// Đội hình: InstancedMesh đặt lại vị trí mỗi khung bằng set(i, x,y,z, rx,ry,rz, s)
export function swarm(kit, n, mat = null) { const m = new THREE.InstancedMesh(kit.geo ? kit.geo() : kit, mat || new THREE.MeshLambertMaterial({ vertexColors: true }), n); m.castShadow = m.receiveShadow = true; m.frustumCulled = false; const M = new THREE.Matrix4(), q = new THREE.Quaternion(), e = new THREE.Euler(0, 0, 0, "YXZ"); return { mesh: m, set(i, x, y, z, rx = 0, ry = 0, rz = 0, s = 1) { e.set(rx, ry, rz, "YXZ"); M.compose(new THREE.Vector3(x, y, z), q.setFromEuler(e), typeof s === "number" ? new THREE.Vector3(s, s, s) : new THREE.Vector3(...s)); m.setMatrixAt(i, M); }, done() { m.instanceMatrix.needsUpdate = true; } }; }

export function canvasTex(w, h, f, rep = null) { const c = mk(w, h); f(c.getContext("2d"), w, h); const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 8; if (rep) { t.wrapS = t.wrapT = THREE.RepeatWrapping; t.repeat.set(...rep); } return t; }
// bản đồ pháp tuyến sóng nước lặp liền mép
export function waveNormal(size = 256, amp = 2.2, seed = 3) { const r = rng(seed), k = Array.from({ length: 26 }, () => { const a = Math.round((r() * 2 - 1) * 9), b = Math.round((r() * .8 + .2) * 11) * (r() < .5 ? -1 : 1); return [a, b, r() * 6.28, 1 / (1 + Math.hypot(a, b) * .5)]; }), c = mk(size, size), g = c.getContext("2d"), d = g.createImageData(size, size); for (let y = 0; y < size; y++) for (let x = 0; x < size; x++) { let nx = 0, ny = 0; for (const [a, b, p, m] of k) { const s = Math.cos((a * x + b * y) / size * 6.28318 + p) * m; nx += s * a * .12; ny += s * b * .12; } const i = (y * size + x) * 4, l = Math.hypot(nx * amp, ny * amp, 4); d.data[i] = 128 + 127 * nx * amp / l; d.data[i + 1] = 128 + 127 * ny * amp / l; d.data[i + 2] = 128 + 127 * 4 / l; d.data[i + 3] = 255; } g.putImageData(d, 0, 0); const t = new THREE.CanvasTexture(c); t.wrapS = t.wrapT = THREE.RepeatWrapping; t.anisotropy = 4; return t; }
export { noise, fbm };
