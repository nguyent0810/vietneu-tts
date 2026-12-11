/* beat.js — thư viện hiệu ứng chữ (beat text) dùng chung cho casewide (Long 16:9) và casefile (Short 9:16).
   Nạp TRƯỚC engine:  const { BEAT, SLAM, beat } = makeBeat({ tl, el, esc, rnd });
   q.fx / s.fx do build_long.assign_beats / stier build.assign_beats chọn (tất định). CSS: beat.css. */
window.makeBeat = ({ tl, el, esc, rnd }) => {
  /* ---------- BEAT: thư viện hiệu ứng chữ (beat text) ----------
     Mỗi dòng chữ (kinetic item / kin phủ) mang q.fx do build_long chọn (tất định, không lặp kiểu liền kề, hợp nội dung):
     pop · rise · blur · slice · drop · marker · redact · stamp · tape · flicker · outline · type · scramble · strike.
     Hàm nhận phần tử .kin đã đặt chữ + vị trí, tự gắn animation vào tl tại q.at. sfx tương ứng ở sfx_long.py. */
  const words = (t) => esc(t).split(" ");
  // bọc từng chữ, giữ xuống dòng "\n" của text (slam/kinetic hai dòng) thành <br/>, không gộp thành một dòng tràn khung
  const wrapWords = (t, wrap) => String(t).split("\n").map((ln) => words(ln.trim()).map(wrap).join(" ")).join("<br/>");
  const inner = (e, cls) => { const s = el("span", "kt" + (cls ? " " + cls : ""), e.innerHTML); e.innerHTML = ""; e.appendChild(s); return s; };
  const wordMotion = (e, q, from, ease, center = false) => {
    e.innerHTML = wrapWords(q.text, (w) => `<span class="hfword dw">${w}</span>`);
    const ws = [...e.querySelectorAll(".hfword")]; tl.set(e, { opacity: 1 }, q.at - 0.08);
    ws.forEach((w, k) => { const order = center ? Math.abs(k - (ws.length - 1) / 2) : k;
      const to = { opacity: 1, y: 0, scale: 1, rotationX: 0, filter: "blur(0px)", duration: 0.42, ease, immediateRender: false };
      tl.fromTo(w, from, to, q.at - 0.08 + order * 0.065); });
  };
  const wrapExisting = (e, cls) => {
    const s = el("span", "kt " + cls, null, null);
    while (e.firstChild) s.appendChild(e.firstChild);
    e.appendChild(s); return s;
  };
  const GLY = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789#%&$@";
  const BEAT = {
    // dòng mở Short: hiện SẴN từ khung 0 (hook + thumbnail), chỉ lùi máy nhẹ -- không có mốc âm, không có khung trống
    hold: (e, q) => { e.style.opacity = 1; tl.set(e, { opacity: 1 }, 0);
      tl.fromTo(e, { scale: 1.07 }, { scale: 1, duration: 0.6, ease: "power2.out", immediateRender: true }, Math.max(0, q.at)); },
    pop: (e, q) => tl.fromTo(e, { opacity: 0, scale: 1.3, y: -16 }, { opacity: 1, scale: 1, y: 0, duration: 0.2, ease: "power4.in", immediateRender: false }, q.at - 0.08),
    // từng chữ trồi lên từ sau một mép che (kiểu Vox)
    // soft-*: chữ đọc được TRƯỚC hoặc ngay khi từ được đọc: bắt đầu sớm 0.12 s, 0.35 s (trước đây 0.8 s sine.out, tới 90% sau ~0.57 s tức đã nói xong)
    "soft-fade": (e, q) => tl.fromTo(e, { opacity: 0 }, { opacity: 1, duration: 0.35, ease: "power2.out", immediateRender: false }, Math.max(0, q.at - 0.12)),
    "soft-rise": (e, q) => tl.fromTo(e, { opacity: 0, y: 14 }, { opacity: 1, y: 0, duration: 0.35, ease: "power2.out", immediateRender: false }, Math.max(0, q.at - 0.12)),
    "soft-drift": (e, q) => tl.fromTo(e, { opacity: 0, x: -14 }, { opacity: 1, x: 0, duration: 0.35, ease: "power2.out", immediateRender: false }, Math.max(0, q.at - 0.12)),
    "soft-zoom": (e, q) => tl.fromTo(e, { opacity: 0, scale: 0.96 }, { opacity: 1, scale: 1, duration: 0.35, ease: "power2.out", immediateRender: false }, Math.max(0, q.at - 0.12)),
    "soft-blur": (e, q) => tl.fromTo(e, { opacity: 0, filter: "blur(6px)" }, { opacity: 1, filter: "blur(0px)", duration: 0.35, ease: "power2.out", immediateRender: false }, Math.max(0, q.at - 0.12)),
    rise: (e, q) => { e.innerHTML = wrapWords(q.text, (w) => `<span class="rw"><span>${w}</span></span>`);
      tl.set(e, { opacity: 1 }, q.at - 0.12);
      tl.fromTo(e.querySelectorAll(".rw > span"), { yPercent: 115 }, { yPercent: 0, duration: 0.42, ease: "power3.out", stagger: 0.055, immediateRender: false }, q.at - 0.12); },
    // nhòe + giãn chữ -> nét (tiêu đề điện ảnh)
    blur: (e, q) => tl.fromTo(e, { opacity: 0, filter: "blur(22px)", letterSpacing: "0.35em" }, { opacity: 1, filter: "blur(0px)", letterSpacing: "0em", duration: 0.65, ease: "power3.out", immediateRender: false }, q.at - 0.25),
    // nửa trên lướt từ trái, nửa dưới lướt từ phải, ghép lại
    slice: (e, q) => { const h = e.innerHTML; e.innerHTML = `<span class="sl a">${h}</span><span class="sl b">${h}</span><span class="sl0">${h}</span>`;
      tl.set(e, { opacity: 1 }, q.at - 0.2);
      tl.fromTo(e.querySelector(".sl.a"), { x: -260, opacity: 0 }, { x: 0, opacity: 1, duration: 0.32, ease: "power4.out", immediateRender: false }, q.at - 0.2);
      tl.fromTo(e.querySelector(".sl.b"), { x: 260, opacity: 0 }, { x: 0, opacity: 1, duration: 0.32, ease: "power4.out", immediateRender: false }, q.at - 0.2); },
    // từng chữ rơi xuống, nảy nhẹ
    drop: (e, q) => { e.innerHTML = wrapWords(q.text, (w) => `<span class="dw">${w}</span>`);
      tl.set(e, { opacity: 1 }, q.at - 0.15);
      tl.fromTo(e.querySelectorAll(".dw"), { y: -90, opacity: 0 }, { y: 0, opacity: 1, duration: 0.45, ease: "bounce.out", stagger: 0.07, immediateRender: false }, q.at - 0.15); },
    // bút dạ quang quét phía sau chữ (kiểu Johnny Harris)
    marker: (e, q) => { if (q.markerUnderline) {
      const text = inner(e, "mk-under"), line = el("i", "mk-line", null, text);
      tl.fromTo(e, { opacity: 0 }, { opacity: 1, duration: 0.12, immediateRender: false }, q.at - 0.1);
      tl.fromTo(line, { scaleX: 0 }, { scaleX: 1, duration: 0.38, ease: "power2.inOut", immediateRender: false }, q.at);
      return;
    } const s = inner(e, "mk"); tl.fromTo(e, { opacity: 0 }, { opacity: 1, duration: 0.12, immediateRender: false }, q.at - 0.1);
      tl.fromTo(s, { backgroundSize: "0% 78%" }, { backgroundSize: "100% 78%", duration: 0.38, ease: "power2.inOut", immediateRender: false }, q.at); },
    // vạch bôi đen phủ chữ rồi rút đi: hồ sơ được giải mật
    redact: (e, q) => { const s = inner(e, "rd"), bar = el("i", "rdb", null, s); tl.set(e, { opacity: 1 }, q.at - 0.32);
      tl.fromTo(bar, { scaleX: 0, transformOrigin: "0% 50%" }, { scaleX: 1, duration: 0.16, ease: "power2.out", immediateRender: false }, q.at - 0.32);
      tl.to(bar, { scaleX: 0, transformOrigin: "100% 50%", duration: 0.3, ease: "power3.inOut" }, q.at); },
    // con dấu đỏ đóng mạnh
    stamp: (e, q) => { const s = inner(e, "stp"), rot = (rnd() - 0.5) * 9; tl.set(e, { opacity: 1 }, q.at - 0.14);
      tl.fromTo(s, { opacity: 0, scale: 2.3, rotation: rot }, { opacity: 1, scale: 1, rotation: rot, duration: 0.15, ease: "power4.in", immediateRender: false }, q.at - 0.14);
      tl.to("#stage", { x: 7, duration: 0.03, yoyo: true, repeat: 3 }, q.at + 0.02); },
    // băng dán vàng kiểu dây phong tỏa hiện trường
    tape: (e, q) => { const s = inner(e, "tp"), rot = -2.5 + rnd() * 1.5; tl.set(e, { opacity: 1 }, q.at - 0.22);
      tl.fromTo(s, { clipPath: "inset(-40% 100% -40% 0)", rotation: rot }, { clipPath: "inset(-40% 0% -40% 0)", rotation: rot, duration: 0.3, ease: "power3.out", immediateRender: false }, q.at - 0.22); },
    // bảng neon chập chờn rồi sáng hẳn
    flicker: (e, q) => { e.classList.add("neo"); const seq = [0, 0.9, 0.1, 0.8, 0, 1, 0.35, 1];
      seq.forEach((o, k) => tl.set(e, { opacity: o }, q.at - 0.2 + k * 0.055)); },
    // viền chữ vẽ ra trước, rồi màu tràn đầy
    outline: (e, q) => { e.classList.add("otl"); const s = inner(e), fill = getComputedStyle(e).color;
      tl.fromTo(e, { opacity: 0, scale: 1.08 }, { opacity: 1, scale: 1, duration: 0.3, ease: "power2.out", immediateRender: false }, q.at - 0.3);
      tl.fromTo(s, { color: "rgba(0,0,0,0)" }, { color: fill, duration: 0.3, ease: "power1.in", immediateRender: false }, q.at + 0.05); },
    // máy đánh chữ + con trỏ nhấp nháy
    type: (e, q) => { e.classList.add("typ"); const chars = [...q.text], n = chars.length, span = Math.min(0.9, 0.045 * n);
      const s = el("span", null, "", null), cur = el("span", "cur", "▌", null); e.innerHTML = ""; e.appendChild(s); e.appendChild(cur);
      tl.set(e, { opacity: 1 }, q.at - 0.05);
      for (let k = 1; k <= n; k++) tl.set(s, { textContent: chars.slice(0, k).join("") }, q.at - 0.05 + span * (k / n));
      for (let k = 0; k < 6; k++) tl.set(cur, { opacity: k % 2 ? 1 : 0 }, q.at + span + 0.25 * k);
      tl.set(cur, { opacity: 0 }, q.at + span + 1.6); },
    // ký tự ngẫu nhiên giải mã dần từ trái sang phải
    scramble: (e, q) => { e.classList.add("scr2"); const chars = [...q.text], n = chars.length, steps = 14;
      tl.set(e, { opacity: 1 }, q.at - 0.35);
      for (let k = 0; k <= steps; k++) { const done = Math.floor(n * k / steps);
        tl.set(e, { textContent: chars.map((c, i) => (i < done || c === " " ? c : GLY[Math.floor(rnd() * GLY.length)])).join("") }, q.at - 0.35 + k * 0.035); } },
    // từng chữ hiện ĐÚNG lúc được đọc: q.wt do beatfx.apply_sync tính (mọi chữ của dòng đều khớp lời đọc).
    // Chữ chưa đọc ẩn bằng CSS (.kin .sw opacity 0) -- khung dòng hiện ở chữ đầu, không chữ nào hiện sớm.
    // Chữ đầu được đọc muộn (> 1,2 s sau khi cảnh mở) -> cả dòng hiện mờ trước, khỏi "màn chết" (luật của v1 longform.js).
    sync: (e, q) => { if (!q.wt || !q.wt.length) return BEAT.rise(e, q);   // "sync" ghi tay mà không có mốc chữ
      e.innerHTML = wrapWords(q.text, (w) => `<span class="sw">${w}</span>`);
      const sw = e.querySelectorAll(".sw"), pre = !q.syncExact && q.t0 != null && q.wt[0] - q.t0 > 1.2;
      // q.emw (Short phối): mảng chỉ số chữ nhấn. KHÔNG dùng lại khoá q.em -- beat2 của video dài đã dùng q.em với kiểu khác
      // (12/10/2026: dùng chung khoá làm vỡ mọi cảnh sync của video dài, cảnh sau không dựng).
      (Array.isArray(q.emw) ? q.emw : []).forEach((k) => { const w = sw[k]; if (!w) return; w.classList.add("emw");
        tl.fromTo(w, { backgroundSize: "0% 84%" }, { backgroundSize: "100% 84%", duration: 0.24, ease: "power2.out", immediateRender: false }, q.wt[k] + 0.1);
        tl.to(w, { color: "#04121a", duration: 0.12 }, q.wt[k] + 0.16); });
      tl.set(e, { opacity: 1 }, pre ? q.t0 + 0.1 : q.wt[0] - 0.08);
      if (pre) tl.fromTo(sw, { opacity: 0 }, { opacity: 0.16, duration: 0.5, immediateRender: false }, q.t0 + 0.1);
      sw.forEach((s, k) => tl.fromTo(s, { opacity: pre ? 0.16 : 0, y: pre ? 0 : 40, filter: "blur(6px)" },
        { opacity: 1, y: 0, filter: "blur(0px)", duration: 0.28, ease: "back.out(2)", immediateRender: false }, q.wt[k] - (q.syncExact ? 0 : 0.06))); },
    // tách kênh màu, giật rồi khớp -- CHỈ trên chữ (khác SLAM.glitch: không rung #stage)
    "depth-parallax-words": (e, q) => wordMotion(e, q, { y: 65, scale: 1.35, opacity: 0 }, "power3.out"),
    "kinetic-center-build": (e, q) => wordMotion(e, q, { scale: 0.3, opacity: 0 }, "back.out(1.7)", true),
    "mask-reveal-up": (e, q) => BEAT.rise(e, q),
    "shimmer-sweep": (e, q) => { BEAT.pop(e, q); const s = inner(e, "shimmer");
      tl.fromTo(s, { backgroundPosition: "180% 0" }, { backgroundPosition: "-80% 0", duration: 0.8, ease: "none", immediateRender: false }, q.at + 0.1); },
    "focus-blur-resolve": (e, q) => wordMotion(e, q, { filter: "blur(16px)", opacity: 0 }, "power2.out"),
    "per-word-crossfade": (e, q) => wordMotion(e, q, { opacity: 0 }, "sine.out"),
    "stagger-from-center": (e, q) => wordMotion(e, q, { y: 45, opacity: 0 }, "power3.out", true),
    flip: (e, q) => wordMotion(e, q, { rotationX: -90, opacity: 0 }, "back.out(1.5)"),
    glitch: (e, q) => { const s = inner(e, "glw"), h = s.innerHTML;
      s.innerHTML = `<span class="gl r">${h}</span><span class="gl c">${h}</span>${h}`;
      tl.set(e, { opacity: 1 }, q.at - 0.05);
      const r = s.querySelector(".gl.r"), c = s.querySelector(".gl.c");
      for (let k = 0; k < 8; k++) { const t = q.at - 0.05 + k * 0.04, a = (rnd() - 0.5) * 30, b = (rnd() - 0.5) * 10;
        tl.set(r, { x: a, y: b, opacity: 0.85 }, t); tl.set(c, { x: -a, y: -b, opacity: 0.85 }, t); tl.set(s, { skewX: (rnd() - 0.5) * 12 }, t); }
      tl.set([r, c], { x: 0, y: 0, opacity: 0 }, q.at + 0.28); tl.set(s, { skewX: 0 }, q.at + 0.28); },
    // gạch ngang đè lên chữ (dùng cho "không phải X") — q.strikeAt (mặc định: at + 0.6)
    strike: (e, q) => { const s = inner(e, "stk2"), ln = el("i", "stl", null, s); BEAT.pop(e, q);
      tl.fromTo(ln, { scaleX: 0 }, { scaleX: 1, duration: 0.25, ease: "power2.out", immediateRender: false }, q.strikeAt ?? q.at + 0.6);
      tl.to(s, { opacity: 0.55, duration: 0.25 }, (q.strikeAt ?? q.at + 0.6) + 0.1); },
  };

  /* ---------- SLAM fx: các kiểu đập chữ khác "punch" (mặc định) ----------
     glitch: tách kênh màu, giật hình rồi khớp · slice: 3 dải ngang trượt so le · zoom: từ xa lao tới, nhòe -> nét
     outline: viền chữ hiện trước, màu đổ đầy đúng nhịp. Nếu cú đập đến muộn, chữ hiện mờ trước để khỏi trống màn. */
  const preshow = (sl, s) => { if (s.at - s.t0 > 1.6) tl.fromTo(sl, { opacity: 0 }, { opacity: 0.14, duration: 0.6, immediateRender: false }, s.t0 + 0.2); };
  const SLAM = {
    glitch: (sl, s) => { const h = sl.innerHTML; sl.innerHTML = `<span class="gl r">${h}</span><span class="gl c">${h}</span><span class="gl0">${h}</span>`;
      preshow(sl, s); tl.set(sl, { opacity: 1 }, s.at - 0.05);
      const r = sl.querySelector(".gl.r"), c = sl.querySelector(".gl.c");
      for (let k = 0; k < 9; k++) { const t = s.at - 0.05 + k * 0.04, a = (rnd() - 0.5) * 40, b = (rnd() - 0.5) * 14;
        tl.set(r, { x: a, y: b, opacity: 0.85 }, t); tl.set(c, { x: -a, y: -b, opacity: 0.85 }, t); tl.set(sl, { skewX: (rnd() - 0.5) * 14 }, t); }
      tl.set([r, c], { x: 0, y: 0, opacity: 0 }, s.at + 0.32); tl.set(sl, { skewX: 0 }, s.at + 0.32);
      tl.to("#stage", { x: 10, duration: 0.03, yoyo: true, repeat: 5 }, s.at + 0.05); },
    slice: (sl, s) => { const h = sl.innerHTML; sl.innerHTML = [0, 1, 2].map((k) => `<span class="sx s${k}">${h}</span>`).join("") + `<span class="sx0">${h}</span>`;
      preshow(sl, s); tl.set(sl, { opacity: 1 }, s.at - 0.25);
      sl.querySelectorAll(".sx").forEach((p, k) => tl.fromTo(p, { x: (k % 2 ? 1 : -1) * 900, opacity: 0 }, { x: 0, opacity: 1, duration: 0.3, ease: "power4.out", immediateRender: false }, s.at - 0.25 + k * 0.05));
      tl.to("#stage", { x: 8, duration: 0.03, yoyo: true, repeat: 3 }, s.at + 0.08); },
    zoom: (sl, s) => { preshow(sl, s);
      tl.fromTo(sl, { opacity: 0, scale: 0.25, filter: "blur(16px)" }, { opacity: 1, scale: 1, filter: "blur(0px)", duration: 0.32, ease: "expo.out", immediateRender: false }, s.at - 0.18);
      tl.to(sl, { scale: 1.04, duration: 1.4, ease: "none" }, s.at + 0.14);
      tl.to("#stage", { x: 10, duration: 0.03, yoyo: true, repeat: 5 }, s.at + 0.05); },
    outline: (sl, s) => { sl.classList.add("otl"); const fill = s.white ? "#fff" : getComputedStyle(sl).color; sl.style.color = "rgba(0,0,0,0)"; sl.style.webkitTextStroke = `0.02em ${fill}`;
      tl.fromTo(sl, { opacity: 0, scale: 1.12 }, { opacity: 1, scale: 1, duration: 0.45, ease: "power2.out", immediateRender: false }, Math.max(s.t0 + 0.1, s.at - 0.6));
      tl.to(sl, { color: fill, duration: 0.12, ease: "power4.in" }, s.at - 0.06);
      tl.to("#stage", { x: 8, duration: 0.03, yoyo: true, repeat: 3 }, s.at + 0.06); },
  };

  const beat = (e, q) => {
    if (q.typestyle) e.classList.add("ts-" + q.typestyle);
    (BEAT[q.fx] || BEAT.pop)(e, q);
    if (q.typestyle === "outline") {
      const fill = getComputedStyle(e).color, target = wrapExisting(e, "style-outline");
      e.style.webkitTextStrokeColor = fill;
      tl.fromTo(target, { color: "rgba(0,0,0,0)" }, { color: fill, duration: 0.35, immediateRender: false }, q.at + 0.08);
    }
    if (q.autoStrike) {
      const holder = wrapExisting(e, "auto-strike"), line = el("i", "stl", null, holder);
      const left = q.text.split("\u00b7")[0];
      line.style.right = q.text.includes("\u00b7") ? `${100 * (1 - left.length / q.text.length)}%` : "0";
      tl.fromTo(line, { scaleX: 0 }, { scaleX: 1, duration: 0.25, ease: "power2.out", immediateRender: false }, q.strikeAt ?? q.at + 0.6);
    }
  };
  ["depth-parallax-words", "kinetic-center-build", "mask-reveal-up", "shimmer-sweep",
   "focus-blur-resolve", "per-word-crossfade", "stagger-from-center", "flip"].forEach((name) => {
    SLAM[name] = (e, q) => beat(e, q);
  });
  return { BEAT, SLAM, beat };
};
