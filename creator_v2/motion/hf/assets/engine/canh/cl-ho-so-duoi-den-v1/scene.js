(() => { const TEN = "cl-ho-so-duoi-den-v1";
  // ---- phần chung: hàm thuần của t, không đồng hồ thực, mọi ngẫu nhiên có hạt giống ----
  const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x)), lerp = (a, b, k) => a + (b - a) * k, lin = (a, b, t) => clamp((t - a) / (b - a || 1e-6));
  const smooth = (a, b, t) => { const k = lin(a, b, t); return k * k * (3 - 2 * k); }, io = (a, b, t) => { const k = lin(a, b, t); return k < .5 ? 4 * k * k * k : 1 - (-2 * k + 2) ** 3 / 2; };
  const outCubic = (a, b, t) => 1 - (1 - lin(a, b, t)) ** 3, outBack = (a, b, t, s = 1.4) => { const k = lin(a, b, t) - 1; return 1 + (s + 1) * k ** 3 + s * k * k; }, TAU = Math.PI * 2;
  const rng = seed => { let s = seed >>> 0; return () => { s = (s + 0x6D2B79F5) >>> 0; let x = Math.imul(s ^ s >>> 15, 1 | s); x = x + Math.imul(x ^ x >>> 7, 61 | x) ^ x; return ((x ^ x >>> 14) >>> 0) / 4294967296; }; };
  const h2 = (x, y) => { const s = Math.sin(x * 127.1 + y * 311.7) * 43758.5453; return s - Math.floor(s); };
  const noise = (x, y) => { const i = Math.floor(x), j = Math.floor(y), f = x - i, g = y - j, u = f * f * (3 - 2 * f), v = g * g * (3 - 2 * g); return lerp(lerp(h2(i, j), h2(i + 1, j), u), lerp(h2(i, j + 1), h2(i + 1, j + 1), u), v); };
  const fbm = (x, y, n = 4) => { let a = .5, s = 0; for (let i = 0; i < n; i++) { s += a * noise(x, y); x = x * 2.03 + 17; y = y * 2.03 + 9; a *= .5; } return s; };
  const mk = (w, h) => { const c = document.createElement("canvas"); c.width = Math.ceil(w); c.height = Math.ceil(h); return c; };
  const diem = (w, h, f) => { const c = mk(w, h), g = c.getContext("2d"), d = g.createImageData(c.width, c.height); let i = 0; for (let y = 0; y < c.height; y++) for (let x = 0; x < c.width; x++) { const p = f(x, y); d.data[i++] = p[0]; d.data[i++] = p[1]; d.data[i++] = p[2]; d.data[i++] = p[3] ?? 255; } g.putImageData(d, 0, 0); return c; };
  const BV = "Be Vietnam Pro", PF = "Playfair Display";
  const phong = async () => { await Promise.all([`700 40px "${BV}"`, `900 40px "${BV}"`, `700 40px "${PF}"`].map(f => document.fonts.load(f, "Ăằệợữ"))); };
  // chữ; to = bề rộng tối đa (tự co). Mỗi lần vẽ ghi khung chữ vào SO để máy soát vùng an toàn
  let SO = [];
  function chu(g, s, x, y, { z = 50, w = 700, f = BV, m = "#fff", al = "left", to = 0, a = 1, gian = 0, bong = null, so = true } = {}) {
    if (a <= .004) return 0; g.save(); g.globalAlpha *= a; g.textAlign = al; g.textBaseline = "alphabetic"; g.letterSpacing = gian + "px"; g.font = `${w} ${z}px "${f}"`; let r = g.measureText(s).width; if (to && r > to) { z *= to / r; g.font = `${w} ${z}px "${f}"`; r = g.measureText(s).width; }
    if (bong) { g.shadowColor = bong; g.shadowBlur = z * .35; } g.fillStyle = m; g.fillText(s, x, y); if (so && g.canvas.__chinh) { const T = g.getTransform(), l = al === "center" ? x - r / 2 : al === "right" ? x - r : x, P = [[l, y - z * .8], [l + r, y - z * .8], [l, y + z * .22], [l + r, y + z * .22]].map(([p, q]) => [T.a * p + T.c * q + T.e, T.b * p + T.d * q + T.f]); SO.push({ s, x0: Math.min(...P.map(p => p[0])), y0: Math.min(...P.map(p => p[1])), x1: Math.max(...P.map(p => p[0])), y1: Math.max(...P.map(p => p[1])), z: z * Math.hypot(T.c, T.d), a: g.globalAlpha }); }
    g.restore(); return r;
  }
  const doRong = (g, s, z, w = 700, f = BV) => { g.save(); g.font = `${w} ${z}px "${f}"`; const r = g.measureText(s).width; g.restore(); return r; };
  const hat = (() => { let c; return () => c || (c = (r => diem(256, 256, () => { const v = r() * 255; return [v > 127 ? 255 : 0, v > 127 ? 255 : 0, v > 127 ? 255 : 0, Math.abs(v - 127) * .11]; }))(rng(9))); })();
  const phuHat = (g, W, H, a = 1) => { g.save(); g.globalAlpha = a; g.fillStyle = g.createPattern(hat(), "repeat"); g.fillRect(0, 0, W, H); g.restore(); };
  const noi = (ks, t) => { let i = 0; while (i < ks.length - 1 && t >= ks[i + 1][0]) i++; const a = ks[i], b = ks[Math.min(i + 1, ks.length - 1)], k = a === b ? 0 : smooth(a[0], b[0], t); return a.slice(1).map((v, j) => lerp(v, b[j + 1], k)); };
  // Bàn hồ sơ trong đêm: một tấm ảnh, một tờ hồ sơ, một ngọn đèn dời theo lời. Ánh đèn trung tính, không đỏ, không dấu kết tội.
  const DA = { am: { ban: [58, 40, 27], den: [255, 218, 160], toi: "rgba(5,5,9,.93)", giay: [232, 219, 190], phu: "#E9C987" }, lanh: { ban: [34, 43, 50], den: [226, 238, 246], toi: "rgba(3,6,10,.94)", giay: [222, 224, 216], phu: "#BFD8E6" } };
  // Ảnh giữ chỗ khi chưa có ảnh thật: dáng người ngược sáng KHÔNG có mặt, hoặc một chiếc thìa mòn
  function giuCho(loai) { const c = mk(900, 1120), g = c.getContext("2d"), q = g.createLinearGradient(0, 0, 900, 1120); q.addColorStop(0, "#a7a293"); q.addColorStop(1, "#4e4b44"); g.fillStyle = q; g.fillRect(0, 0, 900, 1120); g.fillStyle = "#26241f"; g.strokeStyle = "#26241f";
    if (loai === "vat") { g.save(); g.translate(450, 560); g.rotate(.5); const m = g.createLinearGradient(-90, 0, 90, 0); m.addColorStop(0, "#5a5850"); m.addColorStop(.45, "#e9e5d6"); m.addColorStop(1, "#4a4842"); g.fillStyle = m; g.shadowColor = "rgba(0,0,0,.6)"; g.shadowBlur = 40; g.shadowOffsetX = 26; g.shadowOffsetY = 34; g.beginPath(); g.ellipse(0, -300, 108, 160, 0, 0, TAU); g.fill(); g.beginPath(); g.moveTo(-26, -150); g.lineTo(26, -150); g.lineTo(38, 400); g.quadraticCurveTo(0, 440, -38, 400); g.fill(); g.shadowColor = "transparent"; g.fillStyle = "rgba(30,28,24,.45)"; g.beginPath(); g.ellipse(8, -292, 78, 124, 0, 0, TAU); g.fill(); g.restore(); }
    else { g.beginPath(); g.ellipse(450, 410, 165, 215, 0, 0, TAU); g.fill(); g.beginPath(); g.moveTo(80, 1120); g.quadraticCurveTo(100, 760, 370, 700); g.lineTo(380, 560); g.lineTo(520, 560); g.lineTo(530, 700); g.quadraticCurveTo(800, 760, 820, 1120); g.fill(); g.strokeStyle = "rgba(255,246,220,.55)"; g.lineWidth = 7; g.beginPath(); g.ellipse(450, 410, 165, 215, 0, -1.2, .7); g.stroke(); }
    return c; }
  const napAnh = src => new Promise((ok, no) => { const i = new Image(); i.onload = () => ok(i); i.onerror = () => no(new Error("không mở được ảnh " + src.slice(0, 80))); i.src = src; });
  async function dung(D, W, H, doc) {
    const m = DA[D.da || "am"], trai = D.lech !== "phai", A = D.anh.src ? await napAnh(D.anh.src) : giuCho(D.anh.giu_cho), aw = A.naturalWidth || A.width, ah = A.naturalHeight || A.height;
    // khung ảnh theo đúng tỉ lệ ảnh thật, không bóp méo
    const mw = doc ? 790 : 860, mh = doc ? 600 : 690, k0 = Math.min(mw / aw, mh / ah), pw = aw * k0, ph = ah * k0, vien = 18;
    const P = doc ? { x: 470, y: 560 } : { x: trai ? 150 + Math.max(pw, 560) / 2 + 40 : W - 190 - Math.max(pw, 560) / 2, y: 474 }, S = doc ? { x: 470, y: 1105, w: 820, h: 440 } : { x: 0, y: 474, w: 0, h: 640 };
    if (!doc) { const l = trai ? P.x + pw / 2 + 90 : 110, r = trai ? W - 110 : P.x - pw / 2 - 90; S.w = Math.min(900, r - l); S.x = trai ? l + S.w / 2 : r - S.w / 2; }
    const gocA = (trai ? -1 : 1) * .022, gocS = (trai ? 1 : -1) * .011;
    // mặt bàn và tờ hồ sơ: vẽ sẵn
    const BAN = mk(W, H), b = BAN.getContext("2d"); b.drawImage(diem(W / 2, H / 2, (x, y) => { const v = fbm(x * .004 + 3, y * .06 + fbm(x * .01, y * .01, 2) * 3, 4), k = .55 + v * .9 - (h2(x, y) - .5) * .06; return m.ban.map(c => c * k); }), 0, 0, W, H);
    const GIAY = mk(S.w + 40, S.h + 40), q = GIAY.getContext("2d"); q.translate(20, 20); q.save(); q.beginPath(); q.rect(0, 0, S.w, S.h); q.clip(); q.drawImage(diem(S.w / 2, S.h / 2, (x, y) => { const e = Math.min(x, y, S.w / 2 - x, S.h / 2 - y), k = 1 - clamp(1 - e / 40) ** 2 * .2 * (.4 + fbm(x * .02, y * .02, 3)) + (fbm(x * .3, y * .3, 2) - .5) * .05; return m.giay.map((c, i) => c * k ** (1 + i * .2)); }), 0, 0, S.w, S.h); q.restore();
    q.fillStyle = "rgba(40,30,20,.75)"; for (const x of [70, 110]) { q.beginPath(); q.arc(x, 30, 9, 0, TAU); q.fill(); }
    // hàng chữ trên tờ hồ sơ: chữ đầu là tên, to nhất
    const z1 = doc ? 82 : 104, z2 = doc ? 46 : 52, x0 = 56, wmax = S.w - 112, H1 = z1 * 1.25, con = D.dong.length, du = (S.h - 90 - H1 - 40) / Math.max(1, con), buoc = Math.min(du, z2 * 2.2), HANG = [{ s: D.ten.chu, at: D.ten.at, y: 70 + z1 * .78, z: z1, ten: 1 }, ...D.dong.map((d, i) => ({ s: d.chu, at: d.at, y: 70 + H1 + 56 + buoc * (i + .55), z: z2 }))];
    const quayS = (x, y) => { const X = x - S.w / 2, Y = y - S.h / 2, c = Math.cos(gocS), s = Math.sin(gocS); return [S.x + X * c - Y * s, S.y + X * s + Y * c]; }, quayA = (u, v) => { const X = (u - .5) * pw, Y = (v - .5) * ph, c = Math.cos(gocA), s = Math.sin(gocA); return [P.x + X * c - Y * s, P.y + X * s + Y * c]; };
    const mat = quayA(...D.anh.mat), chot = quayA(D.chi_tiet.x, D.chi_tiet.y), rA = Math.max(pw, ph) * .78, rG = doc ? 600 : 690, rC = D.chi_tiet.r * pw * 2.5, tc = D.chi_tiet.at;
    // đường đi của đèn: [t, x, y, bán kính, độ sáng phần ngoài]
    const DEN = [[0, ...mat, rA, 0], [Math.max(.2, HANG[0].at - .55), ...mat, rA * 1.03, 0]]; HANG.forEach((h, i) => { const [x, y] = quayS(S.w * .42, h.y - h.z * .25); DEN.push([h.at + .15, x, y, rG, .25]); const n = HANG[i + 1]?.at ?? tc; DEN.push([Math.max(h.at + .2, n - .5), x + 14, y + 6, rG * 1.02, .25]); }); DEN.push([tc + .35, ...chot, rC * 1.5, 0], [tc + 1.2, ...chot, rC, 0], [D.dai, ...chot, rC * 1.02, 0]);
    const phong2 = Math.min(doc ? 1.35 : 1.5, 1 + .09 / D.chi_tiet.r), MAY = [[0, lerp(W / 2, mat[0], .14), lerp(H / 2, mat[1], .14), 1.09], [HANG[0].at, W / 2, H / 2, 1.0], [tc - .1, W / 2, H / 2, 1.02], [tc + 1.3, lerp(W / 2, chot[0], doc ? .3 : .5), lerp(H / 2, chot[1], .5), phong2], [D.dai, lerp(W / 2, chot[0], doc ? .32 : .54), lerp(H / 2, chot[1], .54), phong2 * 1.03]];
    const TOI = mk(W / 2, H / 2), o = TOI.getContext("2d"), bui = rng(5), BUI = [...Array(46)].map(() => [bui() * W, bui() * H, .8 + bui() * 2, bui() * 9]);
    const ve = (g, t) => { const [cx, cy, z] = noi(MAY, t), [dx, dy, dr, nn] = noi(DEN, t), L = m.den, toc = smooth(tc, tc + .9, t);
      g.save(); g.translate(W / 2, H / 2); g.scale(z, z); g.translate(-cx, -cy); g.drawImage(BAN, -80, -80, W + 160, H + 160);
      // bóng đổ ngược phía đèn: đèn dời thì bóng dời
      const bong = (x, y, k = 1) => { const u = x - dx, v = y - dy, d = Math.hypot(u, v) || 1, n = clamp(d / 700) * 30 * k; g.shadowColor = "rgba(0,0,0,.7)"; g.shadowBlur = 34; g.shadowOffsetX = u / d * n * z; g.shadowOffsetY = (v / d * n + 10) * z; };
      g.save(); g.translate(S.x, S.y); g.rotate(gocS); bong(S.x, S.y); g.fillStyle = "#cbb98f"; g.fillRect(-S.w / 2 + 6, -S.h / 2 + 7, S.w, S.h); g.shadowColor = "transparent"; g.drawImage(GIAY, -S.w / 2 - 20, -S.h / 2 - 20); g.translate(-S.w / 2, -S.h / 2);
      HANG.forEach((h, i) => { const k = lin(h.at, h.at + (h.ten ? .28 : .4), t); if (k <= 0) return; g.save(); g.beginPath(); g.rect(0, h.y - h.z * 1.2, x0 + wmax * k + (k >= 1 ? 99 : 0), h.z * 1.8); g.clip(); chu(g, h.s, x0, h.y, { z: h.z, w: h.ten ? 900 : 700, m: "#1d1812", to: wmax, a: 1 - smooth(tc + .2, tc + .9, t) }); g.restore(); if (h.ten) { g.strokeStyle = "rgba(29,24,18,.7)"; g.lineWidth = 4; g.beginPath(); g.moveTo(x0, h.y + 38); g.lineTo(x0 + wmax * k, h.y + 38); g.stroke(); } }); g.restore();
      g.save(); g.translate(P.x, P.y); g.rotate(gocA); bong(P.x, P.y, 1.2); g.fillStyle = "#efe9da"; g.fillRect(-pw / 2 - vien, -ph / 2 - vien, pw + vien * 2, ph + vien * 2); g.shadowColor = "transparent"; g.drawImage(A, -pw / 2, -ph / 2, pw, ph); g.restore();
      // màn tối có lỗ sáng; sau đó phủ màu đèn
      o.setTransform(1, 0, 0, 1, 0, 0); o.globalCompositeOperation = "source-over"; o.clearRect(0, 0, W, H); o.fillStyle = m.toi; o.fillRect(0, 0, W, H); o.setTransform(z / 2, 0, 0, z / 2, W / 4 - cx * z / 2, H / 4 - cy * z / 2); o.globalCompositeOperation = "destination-out";
      const lo = (x, y, r, a) => { const e = o.createRadialGradient(x, y, 0, x, y, r); for (let i = 0; i <= 16; i++) { const u = i / 16; e.addColorStop(u, `rgba(0,0,0,${a * (1 - smooth(.18, 1, u))})`); } o.fillStyle = e; o.beginPath(); o.arc(x, y, r, 0, TAU); o.fill(); };
      lo(dx, dy, dr, 1); const am = smooth(HANG[0].at, HANG[0].at + .5, t) * (1 - toc * .3); lo(...mat, rA, .5 * am); lo(S.x, S.y, S.w * .75, .5 * am * (1 - toc)); g.setTransform(1, 0, 0, 1, 0, 0); g.drawImage(TOI, 0, 0, W, H);
      const X = (dx - cx) * z + W / 2, Y = (dy - cy) * z + H / 2, R = dr * z * 1.15; g.save(); g.globalCompositeOperation = "overlay"; let e = g.createRadialGradient(X, Y, 0, X, Y, R); e.addColorStop(0, `rgba(${L},.42)`); e.addColorStop(1, `rgba(${L},0)`); g.fillStyle = e; g.fillRect(0, 0, W, H); g.globalCompositeOperation = "lighter"; for (const [x, y, r, p] of BUI) { const bx = (x + t * 9 + Math.sin(t * .5 + p) * 20) % W, by = (y - t * 6 + H * 9) % H, a = clamp(1 - Math.hypot(bx - X, by - Y) / R) * .4; if (a > .01) { g.fillStyle = `rgba(${L},${a})`; g.beginPath(); g.arc(bx, by, r, 0, TAU); g.fill(); } } g.restore();
      // chi tiết: vòng khoanh mảnh và một câu ngắn
      if (toc > 0) { const r = D.chi_tiet.r * pw * z, k = io(tc + .5, tc + 1.3, t); g.save(); g.strokeStyle = m.phu; g.lineWidth = 6; g.beginPath(); g.ellipse(X, Y, r * 1.12, r, -.2, -2.2, -2.2 + TAU * 1.04 * k); g.stroke(); g.restore();
        const a = smooth(tc + 1, tc + 1.4, t), ben = !doc && X < W / 2, y1 = doc ? Math.min(1330, Y + r + 150) : clamp(Y, 250, 780), x1 = doc ? 470 : ben ? X + r * 1.12 + 56 : X - r * 1.12 - 56; const rong = doc ? 800 : ben ? W - 90 - x1 : x1 - 90; const cau = D.chi_tiet.chu.split("\n"); cau.forEach((s, i) => chu(g, s, x1, y1 + (i - (cau.length - 1) / 2) * (doc ? 82 : 92) + 24, { z: doc ? 66 : 76, w: 900, m: "#fff", to: rong, al: doc ? "center" : ben ? "left" : "right", a, bong: "rgba(0,0,0,.95)" })); }
      phuHat(g, W, H, .7); if (D.ghi_cong) { g.fillStyle = "rgba(0,0,0,.72)"; g.fillRect(doc ? 46 : 46, doc ? 1370 : 871, Math.min(doc ? 848 : 1528, doRong(g, D.ghi_cong, 26) + 28), 46); } if (D.ghi_cong) chu(g, D.ghi_cong, doc ? 60 : 60, doc ? 1404 : 905, { z: 26, m: "#cfc7b6", to: doc ? 820 : 1500, bong: "rgba(0,0,0,.9)" }); if (D.anh.dung_lai) chu(g, D.anh.dung_lai, doc ? 60 : 60, doc ? 290 : 128, { z: 32, m: "#e9e2d2", bong: "rgba(0,0,0,.9)" });
    }; ve.tieng = [[0, "cong_tac_den", .6], ...HANG.map(h => [h.at, "but", .4]), [tc, "den_doi", .8]]; return ve;
  }
  // ---- cách dùng: const c = await CANH[ten].tao(data); host.append(c.canvas); CANH.gan(tl, c, t0) hoặc c.seek(giây) ----
  const kho = globalThis.CANH = globalThis.CANH || {};
  kho[TEN] = { async tao(data) { await phong(); const doc = data.kho === "doc", W = doc ? 1080 : 1920, H = doc ? 1920 : 1080, canvas = mk(W, H), g = canvas.getContext("2d", { alpha: false }); canvas.__chinh = true;
    const ve = await dung(data, W, H, doc), dur = data.dai; const seek = t => { SO = []; g.setTransform(1, 0, 0, 1, 0, 0); g.globalAlpha = 1; g.globalCompositeOperation = "source-over"; g.filter = "none"; ve(g, clamp(t, 0, dur)); }; seek(0); return { canvas, dur, seek, tieng: ve.tieng || [], chu: () => SO }; } };
  // gắn vào timeline GSAP đang dừng: dùng setter nên tua có tắt sự kiện (suppressEvents) vẫn vẽ lại
  kho.gan = kho.gan || ((tl, c, t0 = 0) => { let v = 0; const o = { get t() { return v; }, set t(x) { v = x; c.seek(x); } }; tl.fromTo(o, { t: 0 }, { t: c.dur, duration: c.dur, ease: "none", immediateRender: false }, t0); return c; });
})();
