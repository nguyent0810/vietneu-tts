(() => { const TEN = "ck-to-tien-cat-phan-v1";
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
  // Một tờ phiếu tiền; mỗi phần bị cắt khỏi tờ ấy đúng tỉ lệ diện tích. Phần nhấn là phần còn lại.
  const DA = { giay: { nen: ["#fbf6ea", "#e9dfca"], ke: "rgba(70,105,150,.17)", chu: "#1b1d24", mo: "#6b6456", to: ["#ffd95a", "#efb21f"], van: "rgba(146,92,0,.23)", phan: ["#aebccb", "#8fa3b7", "#e0935f", "#b5a8c4", "#a9c0ae", "#c9adad"], chuPhan: "#1b1d24", bong: "rgba(70,48,10,.38)", vien: "rgba(27,29,36,.36)" },
    dem: { nen: ["#17273f", "#0a1220"], ke: "rgba(150,180,220,.10)", chu: "#f1f5f9", mo: "#94a3b8", to: ["#ffd25a", "#e9a41c"], van: "rgba(110,64,0,.24)", phan: ["#4b617f", "#3f5470", "#b06a3c", "#4d6a6c", "#6a5a52", "#47596a"], chuPhan: "#f1f5f9", bong: "rgba(0,0,0,.6)", vien: "rgba(241,245,249,.34)" } };
  async function dung(D, W, H, doc) {
    const m = DA[D.da || "giay"], tong = D.phan.reduce((s, p) => s + p.so, 0) + D.con_lai.so; if (Math.abs(tong - D.tong.so) > D.tong.so * .002) throw new Error(`tổng các phần ${tong} khác tổng ${D.tong.so}`);
    const phai = D.lech !== "trai", bo = D.phan.reduce((s, p) => s + p.so, 0);
    // khung tờ phiếu. Ngang: cột bị cắt nằm một bên; dọc: dải bị cắt nằm trên
    const K = doc ? { x: 70, y: 545, w: 800, h: 810 } : { x: phai ? 150 : 330, y: 252, w: 1440, h: 552 }, O = []; let d = 0;
    for (const p of D.phan) { const k = p.so / bo; if (doc) { const h = K.h * bo / tong; O.push({ p, x: K.x + K.w * d, y: K.y, w: K.w * k, h }); } else { const w = K.w * bo / tong; O.push({ p, x: phai ? K.x + K.w - w : K.x, y: K.y + K.h * d, w, h: K.h * k }); } d += k; }
    const con = doc ? { x: K.x, y: K.y + K.h * bo / tong, w: K.w, h: K.h * D.con_lai.so / tong } : { x: phai ? K.x : K.x + K.w * bo / tong, y: K.y, w: K.w * D.con_lai.so / tong, h: K.h };
    // mặt tờ phiếu vẽ sẵn: vân sóng trừu tượng, không giống tiền thật nào
    const TO = mk(K.w, K.h), q = TO.getContext("2d"), gr = q.createLinearGradient(0, 0, K.w * .5, K.h); gr.addColorStop(0, m.to[0]); gr.addColorStop(1, m.to[1]); q.fillStyle = gr; q.fillRect(0, 0, K.w, K.h);
    q.strokeStyle = m.van; q.lineWidth = 1.5; for (let i = -6; i < K.h / 13 + 6; i++) { q.beginPath(); for (let x = 0; x <= K.w; x += 8) { const y = i * 13 + Math.sin(x * .011 + i * .16) * 24 + Math.sin(x * .027 - i * .09) * 9; q[x ? "lineTo" : "moveTo"](x, y); } q.stroke(); }
    const NOI = diem(K.w / 2, K.h / 2, (x, y) => { const v = (fbm(x * .03, y * .03, 4) - .47) * 70 + (h2(x, y) - .5) * 16; return [v > 0 ? 255 : 80, v > 0 ? 250 : 40, v > 0 ? 220 : 0, Math.abs(v)]; }); q.drawImage(NOI, 0, 0, K.w, K.h);
    q.strokeStyle = "rgba(90,52,0,.5)"; q.lineWidth = 3; q.strokeRect(20, 20, K.w - 40, K.h - 40); q.lineWidth = 1.5; q.strokeRect(30, 30, K.w - 60, K.h - 60);
    // phần bị cắt đổi sang màu nguội: vẽ sẵn từng miếng
    O.forEach((o, i) => { const c = mk(o.w, o.h), a = c.getContext("2d"); a.drawImage(TO, K.x - o.x, K.y - o.y); a.globalCompositeOperation = "saturation"; a.fillStyle = "#888"; a.fillRect(0, 0, o.w, o.h); a.globalCompositeOperation = "source-over"; a.globalAlpha = .84; a.fillStyle = m.phan[i % 6]; a.fillRect(0, 0, o.w, o.h); o.c = c; });
    const NEN = mk(W, H), n = NEN.getContext("2d"), v = n.createLinearGradient(0, 0, W, 0); v.addColorStop(0, m.nen[0]); v.addColorStop(.45, m.nen[0]); v.addColorStop(1, m.nen[1]); /* chỉ đổi màu theo chiều ngang: mép trên, mép dưới để engine tự làm tối */ n.fillStyle = v; n.fillRect(0, 0, W, H); n.strokeStyle = m.ke; n.lineWidth = 1.5; n.beginPath(); for (let x = 24; x < W; x += 48) { n.moveTo(x, 0); n.lineTo(x, H); } for (let y = 24; y < H; y += 48) { n.moveTo(0, y); n.lineTo(W, y); } n.stroke();
    const le = D.tong.le ?? 2, dv = D.tong.don_vi || "", so = v => String(+v.toFixed(le)).replace(".", ",").replace(/^\d+/, x => x.replace(/\B(?=(\d{3})+$)/g, ".")) + dv; let cl = D.tong.so; const MUC = [[-9, D.tong.nhan, D.tong.ten], ...D.phan.map(p => [p.at, so(cl = +(cl - p.so).toFixed(6)), p.con || "còn lại"])]; MUC[MUC.length - 1] = [D.phan.at(-1).at, "?", D.con_lai.ten]; const cuoi = D.con_lai.at, HO = doc ? 26 : 30, ten = s => s.split("\n");
    // máy quay: mở đầu áp sát cho tờ phiếu lấp khung, lùi dần theo từng nhát cắt
    const c0 = D.phan[0].at, z0 = doc ? 1.08 : 1.16, MAY = [[0, K.x + K.w / 2, K.y + K.h / 2 - (doc ? 40 : 20), z0], [Math.max(.1, c0 - .5), K.x + K.w / 2, K.y + K.h / 2 - (doc ? 40 : 20), z0 * 1.025], [c0 + .7, W / 2, H / 2, 1], [cuoi, W / 2, H / 2, 1.0], [D.dai, lerp(W / 2, con.x + con.w / 2, .06), lerp(H / 2, con.y + con.h / 2, .04), 1.008]];
    const ve = (g, t) => {
      g.drawImage(NEN, 0, 0); const [cx, cy, z] = noi(MAY, t); g.save(); g.translate(W / 2, H / 2); g.scale(z, z); g.translate(-cx, -cy);
      const nhan = io(cuoi - .1, cuoi + .6, t);
      // vết tích tờ phiếu ban đầu
      const l = smooth(c0, c0 + .8, t); if (l > 0) { g.save(); g.globalAlpha = l; g.strokeStyle = m.vien; g.lineWidth = 4; g.setLineDash([16, 13]); g.strokeRect(K.x, K.y, K.w, K.h); g.restore(); }
      // phần còn dính lại = tờ phiếu trừ các miếng đã rời
      g.save(); g.beginPath(); g.rect(con.x, con.y, con.w, con.h); O.forEach(o => { if (t < o.p.at) g.rect(o.x, o.y, o.w + .5, o.h + .5); }); g.save(); g.shadowColor = m.bong; g.shadowBlur = 34 + nhan * 26; g.shadowOffsetY = 18 + nhan * 14; g.fillStyle = m.to[1]; g.fill(); g.restore(); for (let i = 5; i > 0; i--) { g.save(); g.translate(i * 2.6, i * 3.2); g.fillStyle = i % 2 ? "#b57f12" : "#f3cf6a"; g.fill(); g.restore(); } g.clip(); g.drawImage(TO, K.x, K.y);
      // trước nhát cắt đầu: ánh sáng trôi chậm qua mặt giấy, để mấy giây đầu không đứng hình
      if (t < c0) { const x = lerp(K.x - 420, K.x + K.w + 120, lin(0, c0, t)), s = g.createLinearGradient(x, 0, x + 420, 150); s.addColorStop(0, "rgba(255,255,255,0)"); s.addColorStop(.5, "rgba(255,252,228,.34)"); s.addColorStop(1, "rgba(255,255,255,0)"); g.fillStyle = s; g.fillRect(K.x, K.y, K.w, K.h); }
      // vệt sáng lướt qua phần còn lại khi chốt
      if (nhan > 0 && t < cuoi + 1.6) { const x = lerp(con.x - 500, con.x + con.w + 300, lin(cuoi, cuoi + 1.3, t)), s = g.createLinearGradient(x, 0, x + 340, 130); s.addColorStop(0, "rgba(255,255,255,0)"); s.addColorStop(.5, "rgba(255,255,240,.55)"); s.addColorStop(1, "rgba(255,255,255,0)"); g.fillStyle = s; g.fillRect(con.x, con.y, con.w, con.h); } g.restore();
      // các miếng: lưỡi cắt chạy trước 0,35 giây, rồi miếng rời ra, nghiêng nhẹ
      O.forEach((o, i) => { const a = o.p.at, b = lin(a - .38, a, t);
        if (b > 0 && t < a + .12) { g.save(); g.strokeStyle = "#fff"; g.lineWidth = 7; g.shadowColor = m.to[0]; g.shadowBlur = 22; g.globalAlpha = 1 - lin(a, a + .12, t); const P = doc ? [[o.x + o.w, o.y], [o.x + o.w, o.y + o.h], [o.x, o.y + o.h]] : phai ? [[o.x + o.w, o.y + o.h], [o.x, o.y + o.h], [o.x, o.y]] : [[o.x, o.y + o.h], [o.x + o.w, o.y + o.h], [o.x + o.w, o.y]]; const d1 = Math.hypot(P[1][0] - P[0][0], P[1][1] - P[0][1]), d2 = Math.hypot(P[2][0] - P[1][0], P[2][1] - P[1][1]), s = b * (d1 + d2), k1 = clamp(s / d1), k2 = clamp((s - d1) / d2); g.beginPath(); g.moveTo(...P[0]); g.lineTo(lerp(P[0][0], P[1][0], k1), lerp(P[0][1], P[1][1], k1)); if (k2 > 0) g.lineTo(lerp(P[1][0], P[2][0], k2), lerp(P[1][1], P[2][1], k2)); g.stroke(); g.restore(); }
        if (t >= a) { const k = outBack(a, a + .55, t, 1.2), nua = i - (O.length - 1) / 2, dx = doc ? nua * HO * .8 : (phai ? 1 : -1) * HO * 1.5, dy = doc ? -HO * 1.6 : nua * HO * .85, r = (i % 2 ? -1 : 1) * (doc ? .012 : .011); g.save(); g.translate(o.x + o.w / 2 + dx * k, o.y + o.h / 2 + dy * k); g.rotate(r * k); g.shadowColor = m.bong; g.shadowBlur = 24; g.shadowOffsetY = 12; g.globalAlpha = lerp(1, .93, nhan); g.drawImage(o.c, -o.w / 2, -o.h / 2); g.shadowColor = "transparent";
          // chữ trong miếng; miếng hẹp quá thì đưa ra ngoài
          const A = smooth(a + .1, a + .4, t), s1 = o.p.ten, s2 = o.p.nhan, w0 = o.w - 36, mot = o.h < 150, fit = z => doRong(g, s1, z) <= w0;
          if (!doc || fit(30)) { if (mot) { const zz = Math.min(54, o.h * .8), w2 = doRong(g, s2, zz, 900); chu(g, s2, o.w / 2 - 20, zz * .36, { z: zz, w: 900, m: m.chuPhan, al: "right", a: A }); chu(g, s1, -o.w / 2 + 20, zz * .36, { z: Math.min(48, zz * .9), m: m.chuPhan, to: o.w - 60 - w2, a: A }); }
            else { const zz = Math.min(92, o.h * .34, o.w * .3); chu(g, s2, -o.w / 2 + 24, zz * .5 - (o.h > 260 ? 10 : 18), { z: zz, w: 900, m: m.chuPhan, to: w0, a: A }); chu(g, s1, -o.w / 2 + 26, zz * .5 + (o.h > 260 ? 46 : 30), { z: 38, m: m.chuPhan, to: w0, a: A }); } }
          g.restore(); if (doc && !fit(30)) { const X = o.x + o.w / 2 + dx, Y = o.y + dy - 16, x1 = clamp(X, K.x + 130, K.x + K.w - 130); g.save(); g.globalAlpha = A; g.strokeStyle = m.chu; g.lineWidth = 4; g.beginPath(); g.moveTo(X, Y + 30); g.lineTo(X, Y - 14); g.stroke(); chu(g, `${s1} ${s2}`, K.x + K.w, Y - 28, { z: 46, w: 900, m: m.chu, al: "right" }); g.restore(); } } });
      // số to trên tờ phiếu: tổng ở đầu, phần còn lại ở cuối; không cho số chạy
      const tamT = { x: K.x + 64, y: K.y + K.h * (doc ? .62 : .5) }, mt = 1 - smooth(cuoi - .25, cuoi, t), sizeT = doc ? 190 : 250, sizeC = doc ? 190 : Math.min(250, con.w * .24), bay = Math.min(con.w, K.w) - 120, xt = phai || doc ? K.x + 64 : con.x + 64;
      const vua = lerp(K.w - 128, con.w - 110, smooth(c0 - .3, c0 + .4, t)), xc = phai || doc ? xt : lerp(K.x + 64, con.x + 56, smooth(c0 - .3, c0 + .4, t));
      const cuoiPhan = cuoi - .04; if (t < cuoi) MUC.forEach(([a, nhan, ten], i) => { const b = i + 1 < MUC.length ? MUC[i + 1][0] : cuoiPhan, k = outBack(a, a + .3, t, 1.5), al = lin(a, a + .1, t) * (1 - lin(b - .06, b + .02, t)); if (al <= 0) return; g.save(); g.translate(xc, tamT.y); g.scale(lerp(.94, 1, k), lerp(.94, 1, k)); chu(g, nhan, 0, sizeT * .3, { z: sizeT, w: 900, m: "#2a1a02", to: vua, a: al, gian: -sizeT * .035 }); chu(g, ten, 6, sizeT * .3 + (doc ? 84 : 92), { z: doc ? 48 : 56, m: "#4a3208", to: vua, a: al }); g.restore(); });
      if (t > cuoi - .05) { const k = outBack(cuoi - .05, cuoi + .35, t, 1.6), y = con.y + con.h * (doc ? .53 : .5), a = lin(cuoi - .05, cuoi + .1, t); g.save(); g.translate(con.x + 56, y); g.scale(lerp(.9, 1, k), lerp(.9, 1, k)); chu(g, D.con_lai.nhan, 0, sizeC * .3, { z: sizeC * 1.06, w: 900, m: "#2a1a02", to: con.w - 110, a, gian: -sizeC * .035 }); chu(g, D.con_lai.ten, 6, sizeC * .3 + (doc ? 88 : 96), { z: doc ? 54 : 62, m: "#4a3208", to: con.w - 120, a }); g.restore(); }
      g.restore();
      // đầu khung: tổng luôn còn đó để so; nhãn giả định; nguồn
      const dk = smooth(c0 + .3, c0 + .8, t), x0 = doc ? 70 : 150; if (D.gia_dinh) chu(g, D.gia_dinh, x0, doc ? 285 : 146, { z: doc ? 34 : 32, m: m.mo, gian: 1.5, to: doc ? 800 : 1500 }); chu(g, `${D.tong.ten}: ${D.tong.nhan}`, x0, doc ? 354 : 208, { z: doc ? 46 : 46, w: 900, m: m.chu, to: doc ? 800 : 1500, a: dk });
      if (D.nguon) chu(g, D.nguon, x0, doc ? 1404 : 880, { z: 33, m: m.chu, to: doc ? 800 : 1500, a: dk }); phuHat(g, W, H, .5);
    }; ve.tieng = [...D.phan.flatMap(p => [[p.at - .36, "keo", .7], [p.at + .08, "giay", .5]]), [cuoi, "chot", 1]]; return ve;
  }
  // ---- cách dùng: const c = await CANH[ten].tao(data); host.append(c.canvas); CANH.gan(tl, c, t0) hoặc c.seek(giây) ----
  const kho = globalThis.CANH = globalThis.CANH || {};
  kho[TEN] = { async tao(data) { await phong(); const doc = data.kho === "doc", W = doc ? 1080 : 1920, H = doc ? 1920 : 1080, canvas = mk(W, H), g = canvas.getContext("2d", { alpha: false }); canvas.__chinh = true;
    const ve = await dung(data, W, H, doc), dur = data.dai; const seek = t => { SO = []; g.setTransform(1, 0, 0, 1, 0, 0); g.globalAlpha = 1; g.globalCompositeOperation = "source-over"; g.filter = "none"; ve(g, clamp(t, 0, dur)); }; seek(0); return { canvas, dur, seek, tieng: ve.tieng || [], chu: () => SO }; } };
  // gắn vào timeline GSAP đang dừng: dùng setter nên tua có tắt sự kiện (suppressEvents) vẫn vẽ lại
  kho.gan = kho.gan || ((tl, c, t0 = 0) => { let v = 0; const o = { get t() { return v; }, set t(x) { v = x; c.seek(x); } }; tl.fromTo(o, { t: 0 }, { t: c.dur, duration: c.dur, ease: "none", immediateRender: false }, t0); return c; });
})();
