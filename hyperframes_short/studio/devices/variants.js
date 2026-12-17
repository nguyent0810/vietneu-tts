/* BIẾN THỂ KIỂU NHÌN (16/12/2026) -- chỉ ở hai chỗ đo thấy lặp trong Short VSD: pan_tour (~40% số cảnh) và cảnh mở hook_slam.
 * Cảnh chọn bằng field `variant`; không có field = kiểu cũ (core.js không đi qua file này). Chỉ khổ dọc 1080x1920.
 * Không thêm chữ: chỉ dựng lại các field đã có (note, groups, kick, img). Giữ cấu trúc DOM cine v3 cần
 * (pan_tour: .pt-vp > [nền mờ, camera > img, svg]; hook: .hk-ph > img) để lớp 2.5D / letterbox vẫn bám đúng ảnh.
 * Tất định: mọi tween trên timeline paused, fromTo đủ hai đầu, ẩn/hiện bằng autoAlpha.
 * Metadata khung/trục của từng biến thể khai ở studio.VARIANTS (luật đa dạng đọc từ đó). */

// pan_tour "frame": khung tranh treo -- ảnh trong viền sơn + passe-partout, dây treo, chú thích thành bảng đồng dưới khung.
HFS.variant("pan_tour", "frame", {
  css: `.pvf-frame{position:absolute;left:116px;top:390px;width:820px;height:940px;background:var(--card, var(--ground2));
          border:14px solid var(--accent2);box-shadow:0 34px 70px var(--shadow, rgba(0,0,0,.35));transform-origin:50% 0}
        .pt-vp.pvf-vp{left:38px;top:38px;width:716px;height:836px}
        .pvf-plaq{position:absolute;left:120px;right:120px;top:1376px;padding:12px 24px;text-align:center;background:var(--card, var(--ground2));
          border:3px solid var(--accent);color:var(--ink);font-size:30px;line-height:1.2;white-space:normal;overflow-wrap:anywhere;max-height:2.4em;overflow:visible}`,
  build(c, s, st, i) {
    const svg = c.sv("svg", { width: 1080, height: 1920, style: "position:absolute;left:0;top:0" }, st);
    const cord = c.sv("path", { d: "M300,404 L540,290 L780,404", style: "fill:none;stroke:var(--ink-soft, var(--ink))", "stroke-width": 3 }, svg);
    c.sv("circle", { cx: 540, cy: 288, r: 9, style: "fill:var(--accent)" }, svg);
    const frame = c.el("div", "pvf-frame", null, st), vp = c.el("div", "pt-vp pvf-vp", null, frame);
    const h = HFS.DEV.pan_tour.build(c, s, st, i, { vp, W: 716, H: 836, noNotes: true });
    h.frame = frame; h.cord = cord;
    h.plaqs = (s.stops || []).map((p) => (p.note ? c.el("div", "pvf-plaq mono", c.esc(p.note), st) : null));
    return h;
  },
  enter(c, h, t0, s) {
    c.tl.fromTo(h.frame, { rotation: -2.4, y: -36 }, { rotation: -.6, y: 0, duration: c.S(.9), ease: c.E.entry, immediateRender: false }, t0);
    HFS.DEV.pan_tour.enter(c, h, t0, s);
    const live = h.plaqs.map((p, k) => (p ? k : -1)).filter((k) => k >= 0);
    live.forEach((k, j) => { const t = Math.max(t0 + .5, c.t(s.stops[k].at, t0 + .6 + k * 2));
      c.reveal(h.plaqs[k], t, { y: 24, d: .35 });
      if (j + 1 < live.length) { const tn = Math.max(t + .5, c.t(s.stops[live[j + 1]].at, t + 2)); c.tl.to(h.plaqs[k], { autoAlpha: 0, duration: .2 }, tn - .2); } });
  },
});

// pan_tour "split": ảnh nửa trên, chú thích thành dòng chữ lớn ở nửa dưới (khung đôi ảnh + chữ).
HFS.variant("pan_tour", "split", {
  css: `.pt-vp.pvs-vp{top:250px;height:780px}
        .pvs-rule{position:absolute;left:0;right:0;top:1030px;height:8px;background:var(--accent);transform-origin:0 50%}
        .pvs-note{position:absolute;left:100px;right:110px;top:1110px;font-size:84px;line-height:1.14;color:var(--ink)}
        .pvs-tick{position:absolute;left:100px;top:1080px;width:90px;height:10px;background:var(--accent)}`,
  build(c, s, st, i) {
    const vp = c.el("div", "pt-vp pvs-vp", null, st);
    const h = HFS.DEV.pan_tour.build(c, s, st, i, { vp, W: 1080, H: 780, noNotes: true });
    h.rule = c.el("div", "pvs-rule", null, st); h.tick = c.el("div", "pvs-tick", null, st);
    h.notes = (s.stops || []).map((p) => { if (!p.note) return null; const b = c.el("div", "pvs-note heavy", null, st); return { b, ws: c.words(b, p.note) }; });
    return h;
  },
  enter(c, h, t0, s) {
    HFS.DEV.pan_tour.enter(c, h, t0, s);
    c.tl.set(h.rule, { scaleX: 0 }, 0); c.tl.to(h.rule, { scaleX: 1, duration: c.S(.6), ease: c.E.draw }, t0 + .1);
    c.reveal(h.tick, t0 + .3, { x: -40, y: 0, d: .3 });
    const live = h.notes.map((n, k) => (n ? k : -1)).filter((k) => k >= 0);
    live.forEach((k, j) => { const n = h.notes[k], t = Math.max(t0 + .35, c.t(s.stops[k].at, t0 + .5 + k * 2));
      c.tl.set(n.b, { autoAlpha: 0 }, 0); c.tl.set(n.b, { autoAlpha: 1 }, t);
      c.waterfall(n.ws, c.spread(t, t + .35, n.ws.length));
      if (j + 1 < live.length) { const tn = Math.max(t + .6, c.t(s.stops[live[j + 1]].at, t + 2)); c.tl.set(n.b, { autoAlpha: 0 }, tn - .05); } });
  },
});

// hook_slam "fullbleed": ảnh tràn cả vùng nội dung, chữ móc nằm trên tấm thẻ đặc đè lên ảnh (đọc được ở khung 0).
HFS.variant("hook_slam", "fullbleed", {
  css: `.hkf-band{position:absolute;left:64px;right:64px;top:300px;padding:34px 44px 42px;background:var(--card, var(--ground2));
          border-left:14px solid var(--accent);box-shadow:0 26px 60px var(--shadow, rgba(0,0,0,.35))}
        .hkf-kick{font-size:28px;color:var(--accent);margin-bottom:18px}
        .hkf-band .hs-wrap{position:relative;left:auto;right:auto;top:auto;gap:14px}
        .hkf-band .hs-g{font-size:104px}.hkf-band .hs-g.big{font-size:150px}`,
  build(c, s, st) {
    st.setAttribute("data-layout-allow-overlap", "");
    const im = hookPhoto(c, s, st, 250, 1210);
    const band = c.el("div", "hkf-band", null, st);
    if (s.kick) c.el("div", "hkf-kick mono", c.esc(s.kick), band);
    const w = c.el("div", "hs-wrap", null, band);
    return { im, band, gs: s.groups.map((g) => { const d = c.el("div", "hs-g heavy" + (g.big ? " big disp" : ""), null, w); c.words(d, g.text); return d; }) };
  },
  enter(c, h, t0, s) {
    if (!s.static) c.tl.fromTo(h.band, { x: -60 }, { x: 0, duration: c.S(.5), ease: c.E.entry, immediateRender: false }, t0);
    HFS.DEV.hook_slam.enter(c, h, t0, s);
  },
});

// hook_slam "frame": đảo bố cục -- ảnh lớn ở trên, vạch son, chữ móc ở dưới.
HFS.variant("hook_slam", "frame", {
  css: `.hkr-rule{position:absolute;left:0;right:0;top:900px;height:10px;background:var(--accent);transform-origin:0 50%}
        .hkr-kick{position:absolute;left:108px;top:946px;font-size:28px;color:var(--accent)}
        .hkr-wrap{position:absolute;left:100px;right:110px;top:1000px;display:flex;flex-direction:column;gap:14px}
        .hkr-wrap .hs-g{font-size:84px}.hkr-wrap .hs-g.big{font-size:124px}`,
  build(c, s, st) {
    const im = hookPhoto(c, s, st, 250, 650);
    const rule = c.el("div", "hkr-rule", null, st);
    if (s.kick) c.el("div", "hkr-kick mono", c.esc(s.kick), st);
    const w = c.el("div", "hkr-wrap", null, st);
    return { im, rule, gs: s.groups.map((g) => { const d = c.el("div", "hs-g heavy" + (g.big ? " big disp" : ""), null, w); c.words(d, g.text); return d; }) };
  },
  enter(c, h, t0, s) {
    if (!s.static) c.tl.fromTo(h.rule, { scaleX: .2 }, { scaleX: 1, duration: c.S(.6), ease: c.E.draw, immediateRender: false }, t0);
    HFS.DEV.hook_slam.enter(c, h, t0, s);
  },
});
