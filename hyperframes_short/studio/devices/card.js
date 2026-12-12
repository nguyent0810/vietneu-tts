/* Thẻ con giáp 7–10 s (FS, thử 12/12/2026): một thẻ duy nhất trên nền bát quái xoay + khói hương.
 * Khung 0 đã có tiêu đề + bát quái; từng hàng hiện theo lời đọc; bát quái và khói DỪNG trước 3,3 s cuối
 * để khung cuối đứng yên cho người xem dừng hình đọc. Màu chỉ qua token, trừ ô màu (swatch) là dữ liệu.
 * Trường: eyebrow, num, head, sub, rows:[{han, name, why, at, tone: "good"|"warn", sw:[css màu]}], note, noteTone. */
HFS.device("con_giap_card", {
  meta: { purpose: "hook", framing: "card-on-field", axis: "static", circle: 0, energy: "M" },
  css: `.cg-bq{position:absolute;left:0;top:420px;width:1080px;height:1080px;opacity:.34}
        .cg-smoke{position:absolute;left:0;top:0;width:1080px;height:1920px}
        .cg-title{position:absolute;left:70px;right:70px;top:250px;display:flex;align-items:baseline;justify-content:center;gap:26px;white-space:nowrap}
        .cg-num{font-family:var(--font-display);font-weight:900;font-size:190px;line-height:1.05;color:var(--glow)}
        .cg-head{font-family:var(--font-body);font-weight:900;font-size:104px;line-height:1.25;color:var(--ink);letter-spacing:.01em}
        .cg-sub{position:absolute;left:60px;right:60px;top:480px;text-align:center;font-weight:800;font-size:54px;line-height:1.3;color:var(--glow);white-space:nowrap}
        .cg-panel{position:absolute;left:56px;right:56px;top:580px;bottom:470px;border:3px solid var(--glow);border-radius:28px;
          background:color-mix(in srgb, var(--ground) 72%, transparent);box-shadow:0 0 0 10px color-mix(in srgb, var(--ground) 35%, transparent), inset 0 0 0 10px color-mix(in srgb, var(--ground) 20%, transparent), inset 0 0 0 12px var(--glow-soft)}
        .cg-row{position:absolute;left:84px;right:84px;display:flex;align-items:center;gap:34px}
        .cg-med{flex:0 0 auto;border-radius:50%;border:4px solid var(--glow);display:flex;align-items:center;justify-content:center;
          font-family:var(--font-cjk);font-weight:700;color:var(--glow);background:color-mix(in srgb, var(--ground) 60%, transparent)}
        .cg-row.warn .cg-med{border-color:var(--accent);color:var(--accent)}
        .cg-txt{flex:1 1 auto;min-width:0}
        .cg-name{font-weight:900;line-height:1.25;color:var(--ink);white-space:nowrap;display:flex;align-items:center;gap:18px}
        .cg-why{font-weight:700;line-height:1.3;color:var(--ink-soft);white-space:nowrap}
        .cg-row.warn .cg-why{color:var(--ink-soft)}
        .cg-sw{display:inline-block;width:44px;height:44px;border-radius:50%;border:3px solid var(--ink)}
        .cg-sep{position:absolute;left:110px;right:110px;height:2px;background:var(--line)}
        .cg-note{position:absolute;left:70px;right:70px;text-align:center;font-weight:900;font-size:46px;line-height:1.3;color:var(--accent);white-space:nowrap}
        .cg-note.good{color:var(--glow)}`,
  build(c, s, st, i) {
    const W = 1080, fid = "cgBlur-" + (i || 0);   // id filter riêng mỗi cảnh (cảnh lặp nhân bản không trùng id)
    // ---- nền bát quái Hậu Thiên (vẽ bằng code) ----
    const bqBox = c.el("div", "cg-bq", null, st);
    bqBox.setAttribute("data-layout-ignore", "");
    const svg = c.sv("svg", { width: W, height: W, viewBox: "-540 -540 1080 1080" }, bqBox);
    const g = c.sv("g", {}, svg);
    const gold = "var(--glow)";
    c.sv("circle", { r: 520, fill: "none", stroke: gold, "stroke-width": 3 }, g);
    c.sv("circle", { r: 500, fill: "none", stroke: gold, "stroke-width": 1.5 }, g);
    c.sv("circle", { r: 300, fill: "none", stroke: gold, "stroke-width": 2 }, g);
    // Hậu Thiên, bắt đầu Khảm ở trên, theo chiều kim đồng hồ; mỗi quẻ ghi hào ngoài -> trong (1 = liền, 0 = đứt)
    const TRI = [[0, 1, 0], [1, 0, 0], [0, 0, 1], [1, 1, 0], [1, 0, 1], [0, 0, 0], [0, 1, 1], [1, 1, 1]];
    TRI.forEach((lines, k) => {
      const a = k * 45;
      const q = c.sv("g", { transform: `rotate(${a})` }, g);
      lines.forEach((on, j) => {
        const y = -470 + j * 42, w = 150, h = 24;
        if (on) c.sv("rect", { x: -w / 2, y, width: w, height: h, fill: gold }, q);
        else { c.sv("rect", { x: -w / 2, y, width: w * .42, height: h, fill: gold }, q); c.sv("rect", { x: w / 2 - w * .42, y, width: w * .42, height: h, fill: gold }, q); }
      });
      c.sv("line", { x1: 0, y1: -300, x2: 0, y2: -330, stroke: gold, "stroke-width": 3 }, q);
    });
    // thái cực
    const R = 150;
    c.sv("circle", { r: R, fill: "var(--ink)", opacity: .9 }, g);
    c.sv("path", { d: `M0 ${-R} A${R} ${R} 0 0 1 0 ${R} A${R / 2} ${R / 2} 0 0 1 0 0 A${R / 2} ${R / 2} 0 0 0 0 ${-R} Z`, fill: "var(--ground)" }, g);
    c.sv("circle", { cy: -R / 2, r: R / 7, fill: "var(--ground)" }, g);
    c.sv("circle", { cy: R / 2, r: R / 7, fill: "var(--ink)" }, g);
    c.sv("circle", { r: R, fill: "none", stroke: gold, "stroke-width": 3 }, g);

    // ---- khói hương: các dải mờ bay lên (tất định, dừng trước khung giữ) ----
    const sm = c.sv("svg", { class: "cg-smoke", width: W, height: 1920, viewBox: "0 0 1080 1920" }, st);
    sm.setAttribute("data-layout-ignore", "");
    const defs = c.sv("defs", {}, sm);
    const f = c.sv("filter", { id: fid, x: "-50%", y: "-50%", width: "200%", height: "200%" }, defs);
    c.sv("feGaussianBlur", { stdDeviation: 14 }, f);
    const r = c.rng("smoke:" + (s.name || s.head || ""));
    const wisps = [];
    const xs = [60, 190, 900, 1010, 330, 760];
    xs.forEach((x0, k) => {
      const y0 = 1500 - (k % 3) * 120, amp = 40 + r() * 50, hgt = 520 + r() * 260;
      const d = `M${x0} ${y0} C${x0 + amp} ${y0 - hgt * .3}, ${x0 - amp} ${y0 - hgt * .6}, ${x0 + amp * .6} ${y0 - hgt}`;
      const p = c.sv("path", { d, fill: "none", stroke: "var(--ink)", "stroke-width": 26 + r() * 22, "stroke-linecap": "round",
        opacity: (k < 4 ? .3 : .18) + r() * .08, filter: `url(#${fid})` }, sm);
      wisps.push({ p, dx: (r() - .5) * 90, dy: -(160 + r() * 140) });
    });

    // ---- tiêu đề (hiện ngay khung 0) ----
    const tt = c.el("div", "cg-title", null, st);
    if (s.num) c.el("span", "cg-num", c.esc(s.num), tt);
    c.el("span", "cg-head", c.esc(s.head || ""), tt);
    if (s.sub) c.el("div", "cg-sub", c.esc(s.sub), st);

    // ---- thẻ + hàng ----
    const rows = s.rows || [];
    const n = rows.length;
    const top = 610, bottom = 1450 - (s.note ? 96 : 20);
    const rh = Math.min(230, (bottom - top) / Math.max(1, n));
    const y0 = top + ((bottom - top) - rh * n) / 2;
    const panel = c.el("div", "cg-panel", null, st);
    panel.setAttribute("data-layout-allow-overlap", "");
    const med = Math.round(Math.min(150, rh * .74));
    const nameFs = Math.round(Math.min(92, rh * .42));
    const whyFs = Math.round(Math.min(44, Math.max(36, rh * .2)));
    const hrows = rows.map((it, i) => {
      const row = c.el("div", "cg-row" + (it.tone === "warn" ? " warn" : ""), null, st);
      row.style.top = (y0 + i * rh) + "px";
      row.style.height = rh + "px";
      const m = c.el("div", "cg-med", c.esc(it.han || ""), row);
      m.style.width = med + "px"; m.style.height = med + "px"; m.style.fontSize = Math.round(med * .58) + "px";
      const tx = c.el("div", "cg-txt", null, row);
      const nm = c.el("div", "cg-name", null, tx);
      nm.style.fontSize = nameFs + "px";
      c.el("span", "", c.esc(it.name || ""), nm);
      (it.sw || []).forEach((col) => { const d = c.el("i", "cg-sw", null, nm); d.style.background = col; });
      const wy = c.el("div", "cg-why", c.esc(it.why || ""), tx);
      wy.style.fontSize = whyFs + "px";
      let sep = null;
      if (i) { sep = c.el("div", "cg-sep", null, st); sep.style.top = (y0 + i * rh - 1) + "px"; }
      return { row, sep };
    });
    let note = null;
    if (s.note) {
      note = c.el("div", "cg-note" + (s.noteTone === "good" ? " good" : ""), c.esc(s.note), st);
      note.style.top = (1450 - 88) + "px";
    }
    return { bqBox, wisps, hrows, note, panel };
  },
  enter(c, h, t0, s) {
    const tl = c.tl;
    const spin = s.spin != null ? s.spin : 60;
    if (s.static) {                                         // cảnh lặp nhân bản (loop): trạng thái cuối, không tween
      tl.set(h.bqBox, { rotation: spin }, 0);
      h.wisps.forEach((w) => tl.set(w.p, { x: w.dx, y: w.dy }, 0));
      return;                                               // hàng/vạch/ghi chú để hiện sẵn
    }
    const stop = Math.max(t0, (c.dur || 8) - 3.3);          // bát quái + khói dừng trước khung giữ >= 3 s
    if (stop > t0) {
      tl.fromTo(h.bqBox, { rotation: 0 }, { rotation: spin, duration: stop - t0, ease: "sine.out", immediateRender: true }, t0);
      h.wisps.forEach((w) => {
        tl.fromTo(w.p, { x: 0, y: 0 }, { x: w.dx, y: w.dy, duration: stop - t0, ease: "sine.inOut", immediateRender: true }, t0);
      });
    } else {
      tl.set(h.bqBox, { rotation: spin }, 0);
      h.wisps.forEach((w) => tl.set(w.p, { x: w.dx, y: w.dy }, 0));
    }
    const def = (i) => t0 + .3 + i * .3;
    h.hrows.forEach((r, i) => {
      const t = c.t((s.rows[i] || {}).at, def(i));
      c.reveal(r.row, t, { x: 60, y: 0, d: .35 });
      if (r.sep) c.reveal(r.sep, t, { x: 0, y: 0, d: .2 });  // vạch ngăn hiện cùng hàng, không lơ lửng ở khung 0
    });
    if (h.note) c.reveal(h.note, c.t(s.noteAt, def(h.hrows.length)), { y: 24, d: .3 });
  },
});
