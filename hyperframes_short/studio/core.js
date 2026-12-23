/* HFS -- HyperFrames Shorts Studio core (engine 1.0, 14/10/2026).
 * Một video = một composition, MỘT timeline paused ("main"). Mỗi cảnh là <section class="clip scene" data-start data-duration>
 * do builder Python viết sẵn -> runtime HyperFrames tự quản ẩn/hiện (không tween visibility trên .clip).
 * Thiết bị (device) = module: build(ctx, spec, stage) -> handle; enter(ctx, handle, t0). Mọi mốc thời gian đã được builder
 * phân giải ra GIÂY (anchor -> số). Màu/chữ chỉ qua biến CSS của theme; JS đọc token một lần (ctx.T).
 * Luật: fromTo có from tường minh; không Math.random/Date; không repeat:-1; blur chữ <= 10px rồi về "none";
 * một bảng ease trung tâm (ctx.E) -> ngân sách nảy (overshoot) kiểm soát được.
 */
window.HFS = (function () {
  "use strict";
  const DEV = {};
  const NS = "http://www.w3.org/2000/svg";
  // css = khổ dọc 1080x1920 (short); cssW = khổ ngang 1920x1080 (video dài, vùng nội dung ~ x 150..1770, y 110..850 -- dưới là phụ đề).
  // Tiêm CSS LƯỜI theo khổ lúc chạy (inject) -> cùng một bộ thiết bị phục vụ cả short lẫn long.
  const device = (name, def) => { DEV[name] = def; };
  // Biến thể kiểu nhìn (field `variant` của cảnh, chỉ khổ dọc): ghi đè build/enter/css của thiết bị gốc.
  // Cảnh không có `variant` đi đúng đường cũ (khung hình Short cũ không đổi).
  const VAR = {};
  const variant = (dev, name, def) => { (VAR[dev] = VAR[dev] || {})[name] = def; };
  let injected = null;
  function inject(wide) {
    if (injected !== null) return; injected = wide;
    const st = document.createElement("style");
    st.textContent = Object.keys(DEV).map((k) => (wide && DEV[k].cssW != null ? DEV[k].cssW : DEV[k].css) || "").join("\n")
      + (wide ? "" : Object.keys(VAR).map((k) => Object.keys(VAR[k]).map((v) => VAR[k][v].css || "").join("\n")).join("\n"));
    document.head.appendChild(st);
  }

  // ---------- tiện ích ----------
  const el = (tag, cls, html, parent) => { const e = document.createElement(tag); if (cls) e.className = cls; if (html != null) e.innerHTML = html; if (parent) parent.appendChild(e); return e; };
  const sv = (tag, a, parent) => { const e = document.createElementNS(NS, tag); for (const k in a) e.setAttribute(k, a[k]); if (parent) parent.appendChild(e); return e; };
  function hash(s) { let h = 2166136261; for (let i = 0; i < s.length; i++) { h ^= s.charCodeAt(i); h = Math.imul(h, 16777619); } return h >>> 0; }
  function rng(key) { let a = hash(String(key)) || 1; return () => { a |= 0; a = (a + 0x6D2B79F5) | 0; let t = Math.imul(a ^ (a >>> 15), 1 | a); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; }
  const nfc = (s) => String(s).normalize("NFC");
  const esc = (s) => nfc(s).replace(/&/g, "&amp;").replace(/</g, "&lt;");
  // "**từ**" = nhấn (màu accent). Trả [{w, hot}]
  function tokens(text) { const out = []; let hot = false;
    nfc(text).split(/\s+/).filter(Boolean).forEach((tok) => { let t = tok; if (t.startsWith("**")) { hot = true; t = t.slice(2); }
      const end = t.endsWith("**") || /\*\*[.,:;!?]$/.test(t); t = t.replace(/\*\*/g, ""); out.push({ w: t, hot }); if (end) hot = false; });
    return out; }

  // Bộ công cụ cho device. tl đọc qua C.tl (video dài dựng DOM trước khi có timeline -> gán sau).
  function makeCtx(o) {
    const cs = getComputedStyle(o.tokenEl || document.documentElement);
    const tok = (n, d) => (cs.getPropertyValue("--" + n).trim() || d);
    const T = { ground: tok("ground", "#F3EEE5"), ground2: tok("ground2", "#EAE2D4"), ink: tok("ink", "#1C1410"), soft: tok("ink-soft", "#5A4A40"),
                accent: tok("accent", "#C32F27"), accent2: tok("accent2", "#780116"), glow: tok("glow", "#E2A93B"), mute: tok("mute", "#8A7F72"),
                on2: tok("on-accent2", "#F3EEE5"), line: tok("line", "rgba(28,20,16,.18)") };
    const M = Object.assign({ entry: "expo.out", exit: "power3.in", move: "power2.inOut", calm: "sine.inOut", draw: "power2.out",
                              accent: "back.out(1.5)", speed: 1, overshoot: 1, blur: 10 }, o.motion || {});
    const S = (d) => d * M.speed;                    // theme chậm (BUD) -> speed > 1
    let overshootLeft = M.overshoot;
    const E = { entry: M.entry, exit: M.exit, move: M.move, calm: M.calm, draw: M.draw,
                pop: () => (overshootLeft-- > 0 ? M.accent : M.entry) };   // nảy chỉ khi còn ngân sách
    const diag = (window.__hfsDiag = window.__hfsDiag || { engine: o.engine, errors: [] });
    const fail = (code, d) => { diag.errors.push([code, d]); console.error("HFS", code, d); };
    const wide = !!o.wide;
    // safeL/safeR: mép trái/phải chữ lớn & nhãn được chạm tới (khung trừ lề) -- c.fitText / c.fitSeal co chữ theo đây
    const L = wide ? { W: 1920, H: 1080, wide, cx: 960, top: 120, bottom: 850, left: 150, right: 1770, safeL: 150, safeR: 1770 }
                   : { W: 1080, H: 1920, wide, cx: 540, top: 300, bottom: 1460, left: 100, right: 970, safeL: 60, safeR: 1020 };
    // Co chữ theo bề rộng THẬT. Đo lúc dựng là đo bằng font dự phòng (webfont chưa nạp -- bẫy motion-scene-dev),
    // nên mỗi lần co được ghi lại và chạy lại khi đúng mặt chữ đã nạp (document.fonts.load trên chính chữ đó;
    // renderer HyperFrames chờ document.fonts.ready trước khi chụp nên lần co lại luôn xong trước khung đầu).
    const FITS = [];
    // window.HFS_NOFIT = true: tắt co chữ (chỉ để test hồi quy dựng lại lỗi cũ -- tests/test_studio_overflow.py)
    const refit = (fn, node) => { if (window.HFS_NOFIT) return; FITS.push(fn); fn();
      if (!document.fonts || !document.fonts.load) return;
      const cs = getComputedStyle(node), txt = node.textContent || "x";
      document.fonts.load(`${cs.fontStyle} ${cs.fontWeight} 100px ${cs.fontFamily}`, txt).then(fn, fn); };
    const fitFail = (node, what) => { (diag.fit = diag.fit || []).push([what, (node.textContent || "").trim()]);
      fail("fit", `${what}: "${(node.textContent || "").trim()}" vẫn tràn ở cỡ nhỏ nhất`); };
    // Dòng chữ (khối absolute, rộng theo nội dung) phải vừa bề rộng w (px):
    //   1) co một dòng tới min*cỡ gốc; 2) chưa vừa mà có dấu cách -> xuống dòng giữa các tiếng (cân dòng, <= lines dòng),
    //   co tiếp tới minPx; 3) vẫn tràn -> ghi lỗi "fit" (check thấy runtime error), giữ cỡ nhỏ nhất.
    function fitText(node, { w, min = .55, minPx = 0, lines = 2 } = {}) {
      const run = () => {
        if (!node.dataset.f0) node.dataset.f0 = parseFloat(getComputedStyle(node).fontSize);
        const f0 = +node.dataset.f0, W = typeof w === "function" ? w() : w, fOne = f0 * min, fMin = Math.min(fOne, Math.max(minPx, f0 * .3));
        const set = (f) => { node.style.fontSize = f.toFixed(1) + "px"; };
        // textWrap TRƯỚC whiteSpace: white-space là thuộc tính gộp có text-wrap -> xoá textWrap sau sẽ xoá luôn nowrap
        Object.assign(node.style, { textWrap: "", width: "", whiteSpace: "nowrap" }); set(f0);
        const cw = node.scrollWidth; if (cw <= W) return;
        let f = Math.max(fOne, f0 * W / cw * .985); set(f);
        for (let k = 0; k < 8 && node.scrollWidth > W && f > fOne; k++) { f = Math.max(fOne, f * .97); set(f); }
        if (node.scrollWidth <= W) return;
        if (lines > 1 && /\s/.test(node.textContent.trim())) {         // tiếng Việt: chỉ ngắt ở dấu cách giữa các tiếng
          f = f0; set(f); const h1 = () => { Object.assign(node.style, { textWrap: "", width: "", whiteSpace: "nowrap" }); const h = node.offsetHeight;
            Object.assign(node.style, { whiteSpace: "normal", width: W + "px", textWrap: "balance" }); return h; };
          for (let k = 0; k < 40 && f > fMin; k++) { const one = h1();
            if (node.scrollWidth <= W && Math.round(node.offsetHeight / one) <= lines) return;
            f = Math.max(fMin, f * .95); set(f); }
          const one = h1(); if (node.scrollWidth <= W && Math.round(node.offsetHeight / one) <= lines) return;
        }
        fitFail(node, "fitText");
      };
      refit(run, node);
    }
    // Khối nhiều nhóm chữ xếp dọc phải cao <= h (px), vd chữ móc nằm trên dải ảnh: co đều mọi nhóm, tới min*cỡ gốc.
    function fitStack(box, kids, h, { min = .55 } = {}) {
      const run = () => {
        kids.forEach((k) => { if (!k.dataset.f0) k.dataset.f0 = parseFloat(getComputedStyle(k).fontSize); });
        const set = (q) => kids.forEach((k) => { k.style.fontSize = (+k.dataset.f0 * q).toFixed(1) + "px"; });
        let q = 1; set(q);
        while (box.offsetHeight > h && q > min) { q = Math.max(min, q - .02); set(q); }
        if (box.offsetHeight > h + 2) fitFail(box, "fitStack");
      };
      kids.forEach((k) => refit(run, k));                     // mỗi nhóm một mặt chữ: font nào nạp xong cũng đo lại
    }
    // Nhãn/dấu son xoay rot độ quanh tâm, đặt ở (x, y): hình bao SAU xoay = w|cos| + h|sin| phải nằm trong [safeL, safeR];
    // co cỡ chữ (tới minPx) rồi dời x vào trong. Trả về hàm lấy x đã dời (burst/hiệu ứng bám theo).
    function fitSeal(node, { x, y, rot = 0, minPx = 30 } = {}) {
      const a = Math.abs(rot) * Math.PI / 180, cos = Math.cos(a), sin = Math.sin(a), avail = L.safeR - L.safeL, box = { x };
      const run = () => {
        if (!node.dataset.f0) node.dataset.f0 = parseFloat(getComputedStyle(node).fontSize);
        let f = +node.dataset.f0; node.style.fontSize = f + "px";
        const bw = () => node.offsetWidth * cos + node.offsetHeight * sin;
        for (let k = 0; k < 30 && bw() > avail && f > minPx; k++) { f = Math.max(minPx, f * Math.min(.97, avail / bw())); node.style.fontSize = f.toFixed(1) + "px"; }
        const w = node.offsetWidth, h = node.offsetHeight, half = bw() / 2, cx = x + w / 2;
        const ncx = Math.min(Math.max(cx, L.safeL + half), L.safeR - half);
        box.x = Math.round(ncx - w / 2); node.style.left = box.x + "px";
        if (y != null) { const hh = (w * sin + h * cos) / 2, cy = y + h / 2, ncy = Math.min(Math.max(cy, hh + 20), L.H - hh - 20);
          node.style.top = Math.round(ncy - h / 2) + "px"; }
        if (bw() > avail + 2) fitFail(node, "fitSeal");
      };
      refit(run, node);
      return box;
    }
    // Chữ lớn một dòng xoay rot độ quanh góc DƯỚI-TRÁI (transform-origin 0 100%), vd năm trên hook_poster: hình bao SAU
    // xoay của VÙNG CHỮ THẬT (ascent+descent của font -- cái `hyperframes check` đo; Playfair ~1,38em dù line-height 1)
    // phải nằm gọn trong dải {l, t, r, b}. Co cỡ chữ (tới minPx), rồi đặt top để đáy hình bao = b, dời left nếu lẹm l/r.
    // Không đọc getBoundingClientRect (cảnh cha có thể đang scale/dịch lúc dựng): chỉ offsetWidth + số đo font từ canvas.
    const CV = document.createElement("canvas").getContext("2d");
    function fitBand(node, { rot = 0, l, t, r, b, minPx = 120 } = {}) {
      const a = rot * Math.PI / 180, cos = Math.cos(a), sin = Math.sin(a);
      const run = () => {
        if (!node.dataset.f0) { node.dataset.f0 = parseFloat(getComputedStyle(node).fontSize); node.dataset.l0 = node.offsetLeft; }
        const l0 = +node.dataset.l0;
        if (!node.offsetHeight) return;                                   // chưa bày (display:none): không đo
        const box = (f) => {
          node.style.fontSize = f.toFixed(1) + "px";
          const cs = getComputedStyle(node), w = node.offsetWidth, h = node.offsetHeight;
          CV.font = `${cs.fontStyle} ${cs.fontWeight} ${f}px ${cs.fontFamily}`;
          const m = CV.measureText(node.textContent || "0");
          const ch = Math.max(h, (m.fontBoundingBoxAscent || 0) + (m.fontBoundingBoxDescent || 0) || f * 1.4);
          const y0 = -(h + ch) / 2, y1 = -(h - ch) / 2;                 // vùng chữ, toạ độ so với gốc xoay (0, h)
          const ps = [[0, y0], [w, y0], [0, y1], [w, y1]].map(([x, y]) => [x * cos - y * sin, x * sin + y * cos]);
          const xs = ps.map((p) => p[0]), ys = ps.map((p) => p[1]);
          return { h, x0: Math.min(...xs), x1: Math.max(...xs), y0: Math.min(...ys), y1: Math.max(...ys) };
        };
        const fits = (q) => q.x1 - q.x0 <= r - l && q.y1 - q.y0 <= b - t;
        let f = +node.dataset.f0, q = box(f);
        for (let k = 0; k < 40 && !fits(q) && f > minPx; k++) {
          f = Math.max(minPx, f * Math.min(.97, (r - l) / (q.x1 - q.x0), (b - t) / (q.y1 - q.y0))); q = box(f); }
        node.style.left = Math.round(Math.min(Math.max(l0, l - q.x0), r - q.x1)) + "px";
        node.style.top = Math.round(b - q.y1 - q.h) + "px";
        if (!fits(q)) fitFail(node, "fitBand");
      };
      refit(run, node);
    }
    // Chữ SVG <text> căn giữa: co font-size (mọi bản sao chữ, vd lớp clip + lớp viền) cho vừa w.
    function fitSvgText(texts, { w, min = .4 } = {}) {
      const t0 = texts[0]; if (!t0) return;
      const run = () => {
        if (!t0.dataset.f0) t0.dataset.f0 = parseFloat(t0.getAttribute("font-size"));
        const f0 = +t0.dataset.f0; texts.forEach((t) => t.setAttribute("font-size", f0));
        const len = t0.getComputedTextLength ? t0.getComputedTextLength() : 0; if (!(len > w)) return;
        const f = Math.max(f0 * min, f0 * w / len * .985); texts.forEach((t) => t.setAttribute("font-size", f.toFixed(1)));
        if (t0.getComputedTextLength() > w + 2) fitFail(t0, "fitSvgText");
      };
      refit(run, t0);
    }
    const C = { tl: o.tl || null, T, E, S, M, L, el, sv, tokens, esc, rng, dur: o.dur, lines: o.lines || [], fail, fitText, fitStack, fitSeal, fitBand, fitSvgText,
      t: (x, def) => (typeof x === "number" ? x : (def != null ? def : (fail("anchor", x), 0))),
      // chữ theo từ; mask = khung che có đệm dấu tiếng Việt
      words(box, text, { mask = false } = {}) {
        return tokens(text).map((x, i) => { if (i) box.appendChild(document.createTextNode(" "));
          const wd = el("span", "wd" + (mask ? " mask" : ""), null, box), inn = el("span", "in" + (x.hot ? " hot" : ""), null, wd);
          inn.textContent = x.w; return { wd, inn, w: x.w }; }); },
      // hiện nhị phân theo mốc, từ cuối đi xa hơn (waterfall)
      waterfall(items, times, { y = 46, axis = "y" } = {}) { const tl = C.tl;
        items.forEach((it, i) => { const last = i === items.length - 1, d = S(last ? .2 : .15), off = last ? y * 1.5 : y, t = Math.max(0, times[i]);
          tl.set(it.inn, { opacity: 0 }, 0); tl.set(it.inn, { opacity: 1 }, t);
          tl.fromTo(it.inn, { [axis]: off }, { [axis]: 0, duration: d, ease: "power4.out", immediateRender: false }, t); }); },
      spread: (t0, t1, n) => Array.from({ length: n }, (_, i) => t0 + (t1 - t0) * (n > 1 ? i / (n - 1) : 0)),
      // hiện một khối tại mốc (nhị phân + trượt ngắn)
      reveal(node, t, { y = 30, x = 0, d = .3, ease } = {}) { const tl = C.tl; t = Math.max(0, t);
        tl.set(node, { autoAlpha: 0 }, 0); tl.set(node, { autoAlpha: 1 }, t);
        tl.fromTo(node, { x, y }, { x: 0, y: 0, duration: S(d), ease: ease || E.entry, immediateRender: false }, t); },
      // vạch/gạch chân: phần tử tuyệt đối trong cha, scaleX 0->1 (không đo layout)
      underline(node, t, { cls = "u-line", d = .5 } = {}) { const u = el("span", cls, null, node); C.tl.set(u, { scaleX: 0 }, 0);
        C.tl.to(u, { scaleX: 1, duration: S(d), ease: E.draw }, Math.max(0, t)); return u; },
      draw(path, t, d = .5, ease) { const tl = C.tl, len = path.getTotalLength ? (path.getTotalLength() || 800) : 800;
        path.setAttribute("stroke-dasharray", len); tl.set(path, { attr: { "stroke-dashoffset": len }, autoAlpha: 1 }, 0);
        tl.to(path, { attr: { "stroke-dashoffset": 0 }, duration: S(d), ease: ease || E.draw }, Math.max(0, t)); },
      stamp(node, t, rot = -6) { const tl = C.tl; t = Math.max(0, t); tl.set(node, { autoAlpha: 0 }, 0); tl.set(node, { autoAlpha: 1 }, t);
        tl.fromTo(node, { scale: 1.7, rotation: rot - 6 }, { scale: 1, rotation: rot, duration: .28, ease: "power4.out", immediateRender: false }, t); },
      burst(parent, cx, cy, t, key, n = 12) { const tl = C.tl, r = rng(key);
        for (let k = 0; k < n; k++) { const d = el("i", "dot", null, parent); d.style.left = cx + "px"; d.style.top = cy + "px";
          const a = (k / n) * Math.PI * 2 + r() * .4, R = 90 + r() * 90; tl.set(d, { autoAlpha: 0 }, 0);
          tl.fromTo(d, { x: 0, y: 0, autoAlpha: 1, scale: 1 }, { x: Math.cos(a) * R, y: Math.sin(a) * R, autoAlpha: 0, scale: .4, duration: .55, ease: "power3.out", immediateRender: false }, Math.max(0, t)); } },
      count(node, from, to, t, d = 1.2, fmt) { const st = { v: from }; const f = fmt || ((v) => String(Math.round(v)));
        node.textContent = f(from); C.tl.fromTo(st, { v: from }, { v: to, duration: S(d), ease: "power3.out", immediateRender: false, onUpdate: () => (node.textContent = f(st.v)) }, Math.max(0, t)); },
    };
    return C;
  }

  function run(DATA) {
    inject(false);
    const root = document.getElementById("root");
    const tl = gsap.timeline({ paused: true });
    const ctx = makeCtx({ tl, tokenEl: root, motion: DATA.motion, engine: DATA.engine, dur: DATA.dur, lines: DATA.lines });
    const { M, S, fail } = ctx;

    // ---------- chuyển cảnh (seam) trên .stage; clip tự ẩn/hiện ----------
    const SEAM = {
      curve(a, b, t) { tl.fromTo(a, { y: 0, opacity: 1 }, { y: -230, opacity: 0, duration: .3, ease: "power4.in", immediateRender: false }, t - .3);
                       tl.fromTo(b, { y: 230, opacity: .35 }, { y: 0, opacity: 1, duration: .34, ease: "power4.out", immediateRender: false }, t); },
      side(a, b, t) { tl.fromTo(a, { x: 0, opacity: 1 }, { x: -230, opacity: 0, duration: .3, ease: "power4.in", immediateRender: false }, t - .3);
                      tl.fromTo(b, { x: 230, opacity: .35 }, { x: 0, opacity: 1, duration: .34, ease: "power4.out", immediateRender: false }, t); },
      zoom(a, b, t, inv) { const bl = `blur(${M.blur}px)`;
        tl.fromTo(a, { scale: 1, filter: "blur(0px)", opacity: 1 }, { scale: inv ? .8 : 1.2, filter: bl, opacity: .15, duration: .2, ease: "power3.in", immediateRender: false }, t - .2);
        tl.fromTo(b, { scale: inv ? 1.25 : .75, filter: bl, opacity: .15 }, { scale: 1, filter: "blur(0px)", opacity: 1, duration: .5, ease: "expo.out", immediateRender: false }, t);
        tl.set(b, { filter: "none" }, t + .5); },
      inv(a, b, t) { SEAM.zoom(a, b, t, true); },
      blur(a, b, t) { tl.fromTo(a, { opacity: 1, filter: "blur(0px)", scale: 1 }, { opacity: 0, filter: "blur(12px)", scale: 1.03, duration: S(.4), ease: "power1.in", immediateRender: false }, t - S(.4));
                      tl.fromTo(b, { opacity: 0, filter: "blur(12px)", scale: .97 }, { opacity: 1, filter: "blur(0px)", scale: 1, duration: S(.55), ease: "power2.out", immediateRender: false }, t);
                      tl.set(b, { filter: "none" }, t + S(.55)); },
      hard() {},
    };

    // ---------- dựng cảnh ----------
    const scenes = DATA.scenes.map((s, i) => {
      const sec = document.getElementById("s" + i), stage = sec.querySelector(".stage");
      let def = DEV[s.device]; if (!def) { fail("device", s.device); return null; }
      if (s.variant) { const v = VAR[s.device] && VAR[s.device][s.variant];
        if (v) def = Object.assign({}, def, v); else fail("variant", s.device + ":" + s.variant); }
      const h = def.build(ctx, s, stage, i) || {};
      return { s, sec, stage, def, h, t0: +sec.dataset.start };
    });
    scenes.forEach((sc, i) => { if (!sc) return;
      if (i) { const k = sc.s.seam || DATA.seam || "curve"; (SEAM[k] || SEAM.curve)(scenes[i - 1].stage, sc.stage, sc.t0); }
      sc.def.enter && sc.def.enter(ctx, sc.h, sc.t0, sc.s); });

    // ---------- chữ nền mờ + thanh tiến độ ----------
    const ghost = document.getElementById("ghost");
    if (ghost) scenes.forEach((sc) => sc && tl.set(ghost, { textContent: sc.s.ghost || "" }, sc.t0));
    const bar = document.getElementById("topbar"); if (bar) tl.fromTo(bar, { scaleX: 0 }, { scaleX: 1, duration: DATA.dur, ease: "none" }, 0);
    const kick = document.getElementById("kick"); if (kick) kick.textContent = DATA.kicker || "";

    // ---------- phụ đề: nhóm dựng sẵn, bật/tắt bằng set (thấy được bởi check) ----------
    const cap = document.getElementById("cap");
    if (cap && DATA.captions !== false) DATA.lines.forEach((ln, li) => {
      const ws = ln.words, n = DATA.capGroup || 5;
      for (let k = 0; k < ws.length; k += n) {
        // nhóm sau hiện sớm LEAD giây, nên nhóm trước phải tắt cùng lúc đó; nếu không, 1–2 khung chồng hai nhóm
        const LEAD = .05, g = ws.slice(k, k + n), t0 = g[0].t, t1 = k + n >= ws.length ? ln.end + .1 : Math.max(t0, ws[k + n].t - LEAD);
        const grp = el("div", "cg", null, cap);
        g.forEach((x, j) => { if (j) grp.appendChild(document.createTextNode(" ")); const w = el("span", "cw", null, grp); w.textContent = x.w.replace(/\*\*/g, "");
          tl.set(w, { attr: { class: "cw on now" } }, x.t); tl.set(w, { attr: { class: "cw on" } }, x.t + Math.max(.12, x.d || .25)); });
        tl.set(grp, { autoAlpha: 0 }, 0); tl.set(grp, { autoAlpha: 1 }, Math.max(0, t0 - LEAD)); tl.set(grp, { autoAlpha: 0 }, t1);
      }
    });

    window.__timelines["main"] = tl;
    tl.seek(0);
    return tl;
  }
  // Video dài (longform.js visuals.studio): một ctx dùng chung cho cả video, khổ ngang.
  let LONGCTX = null;
  function long(o) { inject(true); if (!LONGCTX) LONGCTX = makeCtx(Object.assign({ wide: true }, o)); else Object.assign(LONGCTX, { dur: o.dur || LONGCTX.dur }); return LONGCTX; }
  return { device, variant, run, long, inject, hash, rng, DEV, VAR };
})();
