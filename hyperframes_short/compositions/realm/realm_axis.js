/* Trục cõi (realm_axis) + chuyển chương `tower` + thẻ chương `axis` cho Long BUD theo tầng (31 cõi, 27/01/2027).
   Chỉ nạp khi plan có khoá `realm_axis` (bridge hf_realm.inject chèn thẻ script này SAU longform.js), và chỉ chạy khi
   biến mp = "v2" + biến ra có mặt. File nằm trong thư mục con: không vào băm engine (_engine_sig) của Long cũ.
   Không sửa longform.js / engine.js: bọc HF_LONG.motion2 (engine chỉ gọi khi mp = "v2") và HF_LONG.chapter /
   signatureChapter (chỉ câu có ln.realm.card = "axis" đi nhánh mới).
   Luật tất định (motion-scene-dev): mọi chuyển động trên tl đã pause; vị trí tính từ chỉ số + HF.rng seed cố định;
   tween lặp trên cùng thuộc tính dùng fromTo đủ hai đầu + immediateRender:false; trạng thái đầu bằng tl.set ở 0;
   không đo toạ độ chữ; không tween transform của phần tử đang dùng translate (chip đặt bằng margin). */
(function () {
  const L = window.HF_LONG;
  if (!L || !L.motion2 || !window.gsap) return;   // Short dọc (PORTRAIT) không có motion2: không làm gì

  const W = 1920, H = 1080;
  const RAIL_TOP = 170, RH = 690, RAIL_X = 70;     // trục: y 170..860 (trên phụ đề, dưới HUD góc trái)
  const PAN_H = 1200, VIA_TOP = 860, BOT_TOP = 1640, STACK_H = BOT_TOP + PAN_H;   // tháp ảnh dọc
  const TRAVEL = STACK_H - H;                     // quãng máy quay đi (px)
  const NEAR_K = 1.8;                             // mây/khói tiền cảnh trôi nhanh hơn tháp (thị sai)

  const vars = () => (window.__hyperframes && window.__hyperframes.getVariables && window.__hyperframes.getVariables()) || {};
  function cfgOf(V) {
    if (!V || V.mp !== "v2" || !V.ra) return null;
    if (typeof V.ra === "object") return V.ra;
    try { return JSON.parse(V.ra); } catch (_) { return null; }
  }
  const el = (tag, cls, txt) => { const n = document.createElement(tag); if (cls) n.className = cls; if (txt != null) n.textContent = txt; return n; };
  const hexRgb = (h) => { const s = h.length === 4 ? h.slice(1).split("").map((c) => c + c).join("") : h.slice(1);
    return [0, 2, 4].map((k) => parseInt(s.slice(k, k + 2), 16)); };
  const rgba = (h, a) => { const [r, g, b] = hexRgb(h); return `rgba(${r},${g},${b},${a})`; };

  let cssDone = false;
  function css() {
    if (cssDone) return; cssDone = true;
    const s = el("style"); s.id = "ra-css";
    s.textContent = `
#ra { position:absolute; inset:0; pointer-events:none; font-family:"Be Vietnam Pro", system-ui, sans-serif; }
#ra .ra-shade { position:absolute; left:0; top:0; bottom:0; width:700px; opacity:0;
  background:linear-gradient(90deg, rgba(10,7,4,.84) 0%, rgba(10,7,4,.78) 62%, rgba(10,7,4,0) 100%); }
#ra .ra-pill { position:absolute; left:${RAIL_X - 22}px; top:${RAIL_TOP - 22}px; width:64px; height:${RH + 44}px; border-radius:32px;
  background:rgba(10,7,4,.52); box-shadow:0 0 0 1px rgba(255,236,200,.22), 0 6px 26px rgba(0,0,0,.35); }
#ra .ra-rail { position:absolute; left:${RAIL_X}px; top:${RAIL_TOP}px; width:20px; height:${RH}px; }
#ra .ra-spine { position:absolute; left:9px; top:0; width:2px; height:100%; background:rgba(255,240,210,.6); }
#ra .ra-tick { position:absolute; left:4px; width:12px; height:2px; margin-top:-1px; background:rgba(255,240,210,.62); }
#ra .ra-band { position:absolute; left:6px; width:8px; border-radius:4px; opacity:.6; }
#ra .ra-range { position:absolute; left:-2px; width:24px; border-radius:8px; opacity:0;
  background:rgba(255,226,150,.30); box-shadow:0 0 14px rgba(255,214,120,.45); }
#ra .ra-lab { position:absolute; left:52px; margin-top:-21px; white-space:nowrap; opacity:0; font-size:30px; line-height:42px;
  font-weight:600; color:rgba(255,244,224,.94); text-shadow:0 2px 8px rgba(0,0,0,.85); }
#ra .ra-lab .n { margin-left:10px; font-size:22px; font-weight:400; color:rgba(255,244,224,.72); }
#ra .ra-mk { position:absolute; left:-3px; width:26px; height:26px; margin-top:-13px; border-radius:50%;
  background:radial-gradient(circle, #fffbe8 0 30%, #ffd77a 56%, rgba(255,200,90,0) 74%); box-shadow:0 0 22px 8px rgba(255,210,120,.55); }
#ra .ra-chip { position:absolute; left:40px; margin-top:-22px; height:44px; line-height:44px; padding:0 16px; border-radius:22px; opacity:0;
  white-space:nowrap; font-size:26px; font-weight:800; letter-spacing:.08em; color:#ffe7b0;
  background:rgba(12,9,6,.8); box-shadow:0 0 0 1px rgba(255,226,160,.5); }
.ra-tower { position:absolute; inset:0; overflow:hidden; background:#120c08; }
.ra-cam { position:absolute; inset:0; transform-origin:50% 50%; }
.ra-stack { position:absolute; left:-60px; top:0; width:${W + 120}px; height:${STACK_H}px; }
.ra-pan { position:absolute; left:0; width:100%; height:${PAN_H}px; overflow:hidden; }
.ra-pan img { width:100%; height:100%; object-fit:cover; display:block; }
.ra-top { top:0; -webkit-mask-image:linear-gradient(180deg,#000 0,#000 80%,transparent 100%); mask-image:linear-gradient(180deg,#000 0,#000 80%,transparent 100%); }
.ra-bot { top:${BOT_TOP}px; -webkit-mask-image:linear-gradient(180deg,transparent 0,#000 20%,#000 100%); mask-image:linear-gradient(180deg,transparent 0,#000 20%,#000 100%); }
.ra-via { position:absolute; left:0; top:${VIA_TOP}px; width:100%; height:${PAN_H}px; }
.ra-via img { width:100%; height:100%; object-fit:cover; display:block; }
.ra-puff { position:absolute; border-radius:50%; }
.ra-near { position:absolute; left:-120px; top:0; width:${W + 240}px; height:3000px; }
.ra-grade { position:absolute; inset:0; mix-blend-mode:soft-light; }
.ra-vig { position:absolute; inset:0; background:radial-gradient(120% 95% at 55% 50%, rgba(0,0,0,0) 55%, rgba(0,0,0,.5) 100%); }
.ra-card { position:absolute; left:640px; top:360px; width:1180px; opacity:0; text-transform:none; }
.ra-card::before { content:""; position:absolute; left:-180px; top:-150px; width:1500px; height:560px; z-index:-1;
  background:radial-gradient(50% 50% at 40% 50%, rgba(28,16,6,.62), rgba(28,16,6,0) 100%); }
.ra-k { font-size:26px; font-weight:800; letter-spacing:.32em; color:#ffe3a0; text-shadow:0 2px 10px rgba(0,0,0,.8); }
.ra-t { margin-top:8px; font-family:"Noto Serif", "Lora", Georgia, serif; font-weight:700; font-size:96px; line-height:1.08;
  color:#fffaf0; text-shadow:0 3px 24px rgba(40,20,0,.85), 0 1px 3px rgba(0,0,0,.6); }
.ra-t.long { font-size:74px; } .ra-t.xlong { font-size:60px; }
.ra-rule { margin-top:20px; width:560px; height:3px; transform-origin:0 50%; background:linear-gradient(90deg,#ffd77a,rgba(255,215,122,0)); }
.ra-s { margin-top:16px; font-size:32px; font-weight:600; color:rgba(255,246,226,.97); text-shadow:0 2px 10px rgba(0,0,0,.85); }`;
    document.head.appendChild(s);
  }

  const yOf = (lv, N) => RH - (lv - 0.5) * RH / N;
  const midY = (lo, hi, N) => (yOf(lo, N) + yOf(hi, N)) / 2;
  const bandById = (C, id) => C.bands.find((b) => b.id === id) || C.bands[C.bands.length - 1];
  const bandOf = (C, lo, hi) => { const m = Math.floor((lo + hi) / 2); return C.bands.find((b) => b.from <= m && m <= b.to) || C.bands[C.bands.length - 1]; };
  const chipText = (lo, hi, N) => (lo === hi ? lo : lo + "–" + hi) + " / " + N;
  // Quãng máy đi: 60% khoảng thẻ chương, kẹp 2,4–5 s (giống nhau ở trục và tháp để chấm sáng leo cùng máy quay).
  const travelOf = (ln) => { const R = ln.realm, span = Math.max(1, (R.until || ln.end + 1) - ln.start);
    return Math.min(5.0, Math.max(2.4, span * 0.6)); };

  /* ---------- Lớp phủ trục: mở thành mục lục ở thẻ chương, thu gọn trong thân chương ---------- */
  function realmAxis(tl, DUR, ctx, C) {
    css();
    const LINES = ctx.LINES || [], root = ctx.root, N = C.levels;
    const box = el("div"); box.id = "ra";
    const shade = el("div", "ra-shade"), pill = el("div", "ra-pill"), rail = el("div", "ra-rail");
    box.appendChild(shade); box.appendChild(pill); box.appendChild(rail);
    rail.appendChild(el("div", "ra-spine"));
    for (let lv = 1; lv <= N; lv++) { const t = el("div", "ra-tick"); t.style.top = yOf(lv, N).toFixed(1) + "px"; rail.appendChild(t); }
    const bands = {}, labs = {};
    C.bands.forEach((b) => {
      const top = yOf(b.to, N) - RH / N / 2 + 1, bot = yOf(b.from, N) + RH / N / 2 - 1;
      const d = el("div", "ra-band"); d.style.top = top.toFixed(1) + "px"; d.style.height = (bot - top).toFixed(1) + "px";
      d.style.background = b.color; rail.appendChild(d); bands[b.id] = d;
      const l = el("div", "ra-lab"); l.style.top = ((top + bot) / 2).toFixed(1) + "px";
      l.appendChild(document.createTextNode(b.name));
      l.appendChild(el("span", "n", b.from === b.to ? String(b.from) : b.from + "–" + b.to));
      rail.appendChild(l); labs[b.id] = l;
    });
    const mk = el("div", "ra-mk");
    // các trạng thái: [level0?] + mỗi chương có realm. Mỗi trạng thái một chip tĩnh (GSAP không tween được chữ).
    const states = [];
    if (C.level0) states.push({ lo: C.level0.lo, hi: C.level0.hi, ln: null });
    LINES.forEach((ln) => { if (ln.realm) states.push({ lo: ln.realm.lo, hi: ln.realm.hi, ln }); });
    if (!states.length) return;
    states.forEach((s) => {
      s.y = midY(s.lo, s.hi, N); s.band = s.ln ? bandById(C, s.ln.realm.band) : bandOf(C, s.lo, s.hi);
      s.chip = el("div", "ra-chip", chipText(s.lo, s.hi, N)); s.chip.style.top = s.y.toFixed(1) + "px";
      if (s.hi > s.lo) {
        s.range = el("div", "ra-range");
        const top = yOf(s.hi, N) - RH / N / 2, bot = yOf(s.lo, N) + RH / N / 2;
        s.range.style.top = top.toFixed(1) + "px"; s.range.style.height = (bot - top).toFixed(1) + "px";
        rail.appendChild(s.range);
      }
      rail.appendChild(s.chip);
    });
    rail.appendChild(mk);
    root.insertBefore(box, document.getElementById("capzone"));

    const ON = { opacity: 1, width: 12, left: 4 }, OFF = { opacity: .6, width: 8, left: 6 };
    const LAB_OFF = "rgba(255,244,224,0.94)", LAB_ON = "#ffe3a0";
    const s0 = states[0], hidden0 = !s0.ln ? false : true;   // không có level0 -> ẩn tới thẻ chương đầu
    tl.set(box, { opacity: hidden0 ? 0 : 1 }, 0);
    tl.set(mk, { top: s0.ln && s0.ln.realm.plo ? midY(s0.ln.realm.plo, s0.ln.realm.phi, N) : s0.y }, 0);
    // mỗi phần tử MỘT tl.set ở mốc 0 (hai set trái ngược cùng mốc không seek-safe)
    C.bands.forEach((b) => tl.set(bands[b.id], (!s0.ln && b.id === s0.band.id) ? ON : OFF, 0));
    if (!s0.ln) { tl.set(labs[s0.band.id], { color: LAB_ON }, 0); tl.set(s0.chip, { opacity: 1 }, 0); if (s0.range) tl.set(s0.range, { opacity: 1 }, 0); }
    let prev = s0.ln ? null : s0;
    states.forEach((s) => {
      if (!s.ln) return;
      const ln = s.ln, t = Number(ln.start) || 0, TR = travelOf(ln), until = ln.realm.until || (ln.end + 1);
      const E0 = Math.max(0, t - .25), E1 = Math.max(until, t + TR + 1.2) + .6;
      if (!prev && hidden0) tl.fromTo(box, { opacity: 0 }, { opacity: 1, duration: .5, ease: "power1.out", immediateRender: false }, E0);
      // mở: nền tối mép trái, nhãn nhóm hiện dần từ dưới lên, chip cũ tắt
      tl.fromTo(shade, { opacity: 0 }, { opacity: 1, duration: .6, ease: "power1.out", immediateRender: false }, E0);
      tl.fromTo(pill, { opacity: 1 }, { opacity: 0, duration: .4, ease: "power1.out", immediateRender: false }, E0);
      C.bands.forEach((b, j) => tl.fromTo(labs[b.id], { opacity: 0 }, { opacity: 1, duration: .45, ease: "power1.out", immediateRender: false }, E0 + .1 + j * .1));
      if (prev) {
        tl.fromTo(prev.chip, { opacity: 1 }, { opacity: 0, duration: .3, immediateRender: false }, E0);
        if (prev.range) tl.fromTo(prev.range, { opacity: 1 }, { opacity: 0, duration: .4, immediateRender: false }, E0 + .2);
      }
      // đi: chấm sáng leo/xuống đúng nhịp máy quay của tháp; dải mới bừng lên
      const fromY = prev ? prev.y : (ln.realm.plo ? midY(ln.realm.plo, ln.realm.phi, N) : s.y);
      tl.fromTo(mk, { top: fromY }, { top: s.y, duration: TR * .7, ease: "power2.inOut", immediateRender: false }, t + .1 + TR * .2);
      const tb = t + .1 + TR * .55;
      if (!prev || prev.band.id !== s.band.id) {
        if (prev) {
          tl.fromTo(bands[prev.band.id], ON, { ...OFF, duration: .7, immediateRender: false }, tb);
          tl.fromTo(labs[prev.band.id], { color: LAB_ON }, { color: LAB_OFF, duration: .5, immediateRender: false }, tb);
        }
        tl.fromTo(bands[s.band.id], OFF, { ...ON, duration: .7, immediateRender: false }, tb);
        tl.fromTo(labs[s.band.id], { color: LAB_OFF }, { color: LAB_ON, duration: .5, immediateRender: false }, tb);
      }   // cùng dải: dải + nhãn đã sáng, chỉ chấm sáng đi
      if (s.range) tl.fromTo(s.range, { opacity: 0 }, { opacity: 1, duration: .6, immediateRender: false }, t + .1 + TR * .85);
      // thu gọn: nhãn tắt, nền tối tắt, nền viên thuốc + chip "n / 31" (đọc được trên nền sáng lẫn tối)
      if (E1 < DUR - .2) {
        C.bands.forEach((b) => tl.fromTo(labs[b.id], { opacity: 1 }, { opacity: 0, duration: .6, immediateRender: false }, E1));
        tl.fromTo(shade, { opacity: 1 }, { opacity: 0, duration: .9, immediateRender: false }, E1);
        tl.fromTo(pill, { opacity: 0 }, { opacity: 1, duration: .7, immediateRender: false }, E1 + .2);
        tl.fromTo(s.chip, { opacity: 0 }, { opacity: 1, duration: .5, immediateRender: false }, E1 + .4);
      }
      prev = s;
    });
  }

  /* ---------- Thẻ chương `axis` + chuyển `tower` ---------- */
  const PUFF = {
    cloud: ["rgba(255,246,228,.92)", "rgba(255,240,215,.55)"],
    light: ["rgba(255,252,240,.95)", "rgba(255,244,214,.6)"],
    mist: ["rgba(222,228,232,.85)", "rgba(206,214,220,.5)"],
    ember: ["rgba(34,20,13,.78)", "rgba(46,26,16,.45)"],
  };
  const VIA_BG = {
    cloud: "linear-gradient(180deg, #f3dcb2 0%, #fff4df 45%, #f6dfb8 100%)",
    light: "radial-gradient(60% 55% at 50% 50%, #fffdf4 0%, #fff1cf 45%, #f2d9a6 100%)",
    mist: "linear-gradient(180deg, #b9c3c9 0%, #dfe4e6 50%, #aeb8be 100%)",
    ember: "radial-gradient(70% 40% at 50% 78%, rgba(214,104,40,.55) 0%, rgba(120,48,20,.35) 40%, rgba(0,0,0,0) 75%), linear-gradient(180deg, #2a1810 0%, #3a1d10 55%, #1d110b 100%)",
  };
  function panOf(cls, src, band) {
    const p = el("div", "ra-pan " + cls);
    if (src) { const im = el("img"); im.src = src; im.alt = ""; p.appendChild(im); }
    else p.style.background = `linear-gradient(180deg, ${rgba(band.color, .55)} 0%, #1a120c 100%)`;
    return p;
  }
  function puffs(box, kind, seed, y0, y1, n) {
    const r = window.HF.rng(window.HF.hashSeed(seed));
    const [c0, c1] = PUFF[kind] || PUFF.cloud;
    for (let k = 0; k < n; k++) {
      const w = 520 + r() * 520, h = w * (.36 + r() * .14);
      const p = el("div", "ra-puff");
      p.style.left = (-200 + (k % 4) * 560 + r() * 220).toFixed(0) + "px";
      p.style.top = (y0 + (y1 - y0) * (k / Math.max(1, n - 1)) + r() * 60).toFixed(0) + "px";
      p.style.width = w.toFixed(0) + "px"; p.style.height = h.toFixed(0) + "px";
      p.style.background = `radial-gradient(closest-side, ${c0}, ${c1} 45%, rgba(0,0,0,0) 100%)`;
      box.appendChild(p);
    }
    if (kind === "ember") {   // than hồng xa, nhỏ, ấm — không lửa dữ
      for (let k = 0; k < 34; k++) {
        const d = el("div", "ra-puff"), s = 3 + r() * 5;
        d.style.left = (r() * (W + 200)).toFixed(0) + "px"; d.style.top = (y0 + r() * (y1 - y0)).toFixed(0) + "px";
        d.style.width = d.style.height = s.toFixed(1) + "px";
        d.style.background = `rgba(255,${(130 + r() * 60).toFixed(0)},60,${(.5 + r() * .4).toFixed(2)})`;
        d.style.boxShadow = "0 0 10px 3px rgba(255,120,40,.45)";
        box.appendChild(d);
      }
    }
  }
  function useTower(ln, V) { return !!(ln && ln.realm && ln.realm.card === "axis" && cfgOf(V || vars())); }

  const tower = {
    build(inner, ln, i, ctx) {
      css();
      const C = cfgOf((ctx && ctx.V) || vars()), R = ln.realm, up = R.dir !== "down";
      const band = bandById(C, R.band), pband = R.pband ? bandById(C, R.pband) : band;
      const wrap = el("div", "ra-tower"), cam = el("div", "ra-cam"), stack = el("div", "ra-stack");
      // đi lên: ảnh mới ở TRÊN, ảnh cũ ở DƯỚI; đi xuống thì ngược lại
      stack.appendChild(panOf("ra-top", up ? R.to : R.from, up ? band : pband));
      const via = el("div", "ra-via");
      via.style.background = VIA_BG[R.via] || VIA_BG.cloud;
      via.style.webkitMaskImage = via.style.maskImage = "linear-gradient(180deg,transparent 0,#000 24%,#000 76%,transparent 100%)";
      if (R.via_img) { const im = el("img"); im.src = R.via_img; im.alt = ""; via.appendChild(im); }
      else puffs(via, R.via || "cloud", "rv|" + ln.sentence_id, 60, PAN_H - 380, 16);   // mây/khói trong lớp chuyển: không thành mảng phẳng
      stack.appendChild(via);
      stack.appendChild(panOf("ra-bot", up ? R.from : R.to, up ? pband : band));
      cam.appendChild(stack);
      const near = el("div", "ra-near");
      puffs(near, R.via || "cloud", "ra|" + ln.sentence_id, 1000, 2000, 12);
      cam.appendChild(near);
      wrap.appendChild(cam);
      const g1 = el("div", "ra-grade"), g2 = el("div", "ra-grade");
      g1.style.background = `linear-gradient(180deg, ${rgba(pband.color, .4)}, ${rgba(pband.color, .25)})`;
      g2.style.background = `linear-gradient(180deg, ${rgba(band.color, .4)}, ${rgba(band.color, .25)})`;
      wrap.appendChild(g1); wrap.appendChild(g2); wrap.appendChild(el("div", "ra-vig"));
      const card = el("div", "ra-card");
      card.appendChild(el("div", "ra-k", "CHƯƠNG " + ln.chapter_no));
      const said = (ln.words || []).map((w) => w.w).join(" ");   // key_parts của tiêu đề viết HOA; thẻ trục dùng chữ thường
      const title = String(said || (ln.key_parts || []).map((p) => p.t).join(" ")).replace(/\*\*/g, "").replace(/\s+/g, " ").trim().replace(/[.:;,]$/, "");
      const tt = el("div", "ra-t", title);
      const glen = Array.from(title).length;
      if (glen > 46) tt.classList.add("xlong"); else if (glen > 30) tt.classList.add("long");
      card.appendChild(tt);
      card.appendChild(el("div", "ra-rule"));
      const N = C.levels, where = R.lo === R.hi ? `Tầng thứ ${R.lo} trên ${N}` : `Tầng ${R.lo}–${R.hi} trên ${N}`;
      card.appendChild(el("div", "ra-s", R.sub ? where + " · " + R.sub : where));
      wrap.appendChild(card);
      inner.appendChild(wrap);
      inner._ra = { cam, stack, near, g1, g2, card, rule: card.querySelector(".ra-rule"), up };
    },
    enter(tl, inner, ln) {
      const S = inner._ra; if (!S) return;
      const R = ln.realm, t0 = Number(ln.start) || 0, until = R.until || (ln.end + 1), TR = travelOf(ln), ts = t0 + .1;
      const y0 = S.up ? -TRAVEL : 0, y1 = S.up ? 0 : -TRAVEL;
      const n0 = S.up ? -2600 : 120, n1 = n0 + (y1 - y0) * NEAR_K;
      tl.set(S.stack, { y: y0 }, 0); tl.set(S.near, { y: n0 }, 0); tl.set(S.cam, { scale: 1.0 }, 0);
      tl.set(S.g2, { opacity: 0 }, 0); tl.set(S.card, { opacity: 0, y: 16 }, 0); tl.set(S.rule, { scaleX: 0 }, 0);
      tl.to(S.stack, { y: y1, duration: TR, ease: "power2.inOut" }, ts);
      tl.to(S.near, { y: n1, duration: TR, ease: "power2.inOut" }, ts);
      tl.to(S.g2, { opacity: 1, duration: TR * .45, ease: "power1.inOut" }, ts + TR * .35);
      tl.to(S.g1, { opacity: 0, duration: TR * .45, ease: "power1.inOut" }, ts + TR * .35);
      // thẻ chương hiện khi máy gần tới tầng mới (mốc nhảy của người xem)
      const cin = ts + TR * .62;
      tl.to(S.card, { opacity: 1, y: 0, duration: .9, ease: "power2.out" }, cin);
      tl.to(S.rule, { scaleX: 1, duration: 1.0, ease: "power2.out" }, cin + .3);
      const cout = Math.max(cin + 1.4, until - .5);
      if (cout < until - .05) tl.to(S.card, { opacity: 0, duration: .4, ease: "power1.in" }, cout);
      // tới nơi: đẩy máy rất chậm cho tới hết khoảng thẻ chương
      if (until - (ts + TR) > .3) tl.to(S.cam, { scale: 1.035, duration: until - (ts + TR), ease: "none" }, ts + TR);
    },
  };

  /* ---------- Bọc vào kho (không đổi hành vi câu không có ln.realm) ---------- */
  const m2 = L.motion2;
  L.motion2 = function (tl, DUR, ctx) {
    m2.call(this, tl, DUR, ctx);
    const C = cfgOf(ctx && ctx.V);
    if (C) realmAxis(tl, DUR, ctx, C);
  };
  [L.chapter, L.signatureChapter].forEach((obj) => {
    if (!obj || obj._raWrapped) return;
    const b = obj.build, e = obj.enter;
    obj.build = function (inner, ln, i, ctx) { return useTower(ln, ctx && ctx.V) ? tower.build(inner, ln, i, ctx) : b.apply(this, arguments); };
    obj.enter = function (tl, inner, ln, ctx) { return (inner && inner._ra) ? tower.enter(tl, inner, ln, ctx) : e.apply(this, arguments); };
    obj._raWrapped = true;
  });
  L.realmAxis = realmAxis; L.realmTower = tower;
})();
