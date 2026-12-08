/* Nghệ thuật hoá Long v3 (#674 P1/P2/P3/P8). Chỉ được nạp khi chương bật cinematic v3 (build_long.html_for(cv3=True)),
   chạy sau casewide.js và chỉ THÊM tween vào timeline "main" đã dựng: Long cũ không nạp file này nên không đổi byte.
   Tất định: mọi chuyển động nằm trên timeline GSAP tạm dừng (tua được), không số ngẫu nhiên / Date.
     cv3.hud {hold}: dải tiêu đề + thanh tiến độ ẩn sau `hold` giây, hiện lại ở thẻ chương
     scene.lb: letterbox 2.39:1 (thanh đen cv3.bar px) cho cảnh phỏng dựng; chuỗi cảnh liền nhau dùng chung thanh
     scene.depth {cut, rack, dir}: photo 2.5D - nền + chủ thể (PNG tách nền) trôi lệch nhau; rack = rack focus
     scene.depth {cut, chapter}: thẻ chương, chữ nằm GIỮA chủ thể (trên) và nền (dưới) */
(function () {
  const C = window.CASE;
  if (!C || !C.cv3) return;
  const tl = window.__timelines && window.__timelines["main"];
  if (!tl) throw new Error("cine_v3.js phải nạp sau casewide.js");
  const cv = C.cv3, W = 1920, H = 1080, DUR = C.dur;
  const root = document.getElementById("root");
  const px = (v) => v + "px";
  const mk = (tag, cls, parent) => { const n = document.createElement(tag); if (cls) n.className = cls; parent.appendChild(n); return n; };

  // ---------- P8: HUD / thanh tiến độ tự ẩn ----------
  if (cv.hud) {
    const hold = cv.hud.hold || 4.5, HUD = ["#hud", "#prog"];
    const starts = C.scenes.filter((s) => s.type === "chapter").map((s) => s.t0);
    if (!starts.length || starts[0] > 0.05) starts.unshift(0);
    starts.forEach((t) => {
      if (t > 0.05) tl.fromTo(HUD, { opacity: 0 }, { opacity: 1, duration: 0.4, ease: "power1.out", immediateRender: false }, t);
      if (t + hold < DUR - 0.5) tl.fromTo(HUD, { opacity: 1 }, { opacity: 0, duration: 0.6, ease: "power1.inOut", immediateRender: false }, t + hold);
    });
  }

  const scenes = Array.from(document.querySelectorAll("#stage > .scene"));
  const bgOf = (d) => d.querySelector(":scope > .abs");

  // ---------- P8: letterbox 2.39:1 cho cảnh phỏng dựng ----------
  const lbIdx = C.scenes.map((s, i) => (s.lb ? i : -1)).filter((i) => i >= 0);
  if (lbIdx.length) {
    const bar = cv.bar || 138;
    const st = document.createElement("style");
    st.textContent = `#lbx{position:absolute;inset:0;z-index:45;pointer-events:none}#lbx i{position:absolute;left:0;right:0;height:${bar}px;background:#000;transform:scaleY(0)}#lbx i.t{top:0;transform-origin:50% 0}#lbx i.b{bottom:0;transform-origin:50% 100%}`;
    document.head.appendChild(st);
    const box = document.createElement("div"); box.id = "lbx";
    root.insertBefore(box, document.getElementById("prog"));   // dưới HUD (50) và phụ đề (60), trên cảnh + vignette
    const bars = [mk("i", "t", box), mk("i", "b", box)];
    const runs = [];
    lbIdx.forEach((i) => { const last = runs[runs.length - 1]; if (last && last.to === i - 1) last.to = i; else runs.push({ from: i, to: i }); });
    runs.forEach((r) => {
      const t0 = C.scenes[r.from].t0, t1 = C.scenes[r.to].t1;
      tl.fromTo(bars, { scaleY: 0 }, { scaleY: 1, duration: 0.7, ease: "power2.inOut", immediateRender: false }, Math.max(0, t0 - 0.2));
      if (t1 < DUR - 0.05) tl.fromTo(bars, { scaleY: 1 }, { scaleY: 0, duration: 0.7, ease: "power2.inOut", immediateRender: false }, t1 - 0.3);
      for (let i = r.from; i <= r.to; i++) {   // nhãn PHỎNG DỰNG (góc trên phải) tụt xuống dưới thanh đen: không bị đè
        const lab = scenes[i] && scenes[i].querySelector(".illus"); if (lab) lab.style.top = px(bar + 14);
      }
    });
  }

  // ---------- P1/P3: photo 2.5D (+ rack focus) ----------
  C.scenes.forEach((s, i) => {
    const dp = s.depth, d = scenes[i];
    if (!dp || !d) return;
    if (dp.chapter) return chapterDepth(s, d, dp);
    if (s.type !== "photo") return;
    const m = C.imgs[s.img], area = bgOf(d); if (!m || !area) return;
    const fx = (s.focus || [0.5, 0.4])[0], fy = (s.focus || [0.5, 0.4])[1];
    const k = Math.max(W / m.w, H / m.h), iw = m.w * k, ih = m.h * k;
    const il = Math.min(0, Math.max(W - iw, W / 2 - fx * iw)), it = Math.min(0, Math.max(H - ih, H / 2 - fy * ih));
    const tone = (area.querySelector("img") || {}).className || "";
    const wrap = document.createElement("div"); wrap.className = "abs";
    Object.assign(wrap.style, { left: 0, top: 0, width: px(W), height: px(H), overflow: "hidden" });
    area.style.visibility = "hidden"; area.after(wrap);   // lớp gốc giữ nguyên (tween của nó vô hại), lớp 2.5D thế chỗ
    const layer = (src) => { const h = mk("div", "phw", wrap); Object.assign(h.style, { left: 0, top: 0, width: px(W), height: px(H), transformOrigin: `${il + fx * iw}px ${it + fy * ih}px` });
      const im = mk("img", tone, h); im.src = src; Object.assign(im.style, { left: px(il), top: px(it), width: px(iw), height: px(ih) }); return h; };
    const back = layer(m.src), front = layer(dp.cut), dir = dp.dir || 1;
    const t0 = s.t0 - 0.15, dur = Math.max(0.3, s.t1 - s.t0 + 0.3);
    tl.fromTo(back, { scale: 1.0, x: 16 * dir }, { scale: 1.06, x: -16 * dir, duration: dur, ease: "none", immediateRender: false }, t0);
    tl.fromTo(front, { scale: 1.0, x: -40 * dir }, { scale: 1.17, x: 40 * dir, duration: dur, ease: "none", immediateRender: false }, t0);
    if (dp.rack) {   // lấy nét chủ thể trước, giữa cảnh kéo nét ra nền
      const mid = t0 + dur * 0.45;
      back.style.filter = "blur(10px)";
      tl.fromTo(back, { filter: "blur(10px)" }, { filter: "blur(0px)", duration: 0.9, ease: "sine.inOut", immediateRender: false }, mid);
      tl.fromTo(front, { filter: "blur(0px)" }, { filter: "blur(7px)", duration: 0.9, ease: "sine.inOut", immediateRender: false }, mid);
    }
  });

  // ---------- P2: chữ thẻ chương nằm giữa chủ thể và nền ----------
  function chapterDepth(s, d, dp) {
    const m = C.imgs[s.bg], base = d.querySelector(":scope > img.abs"); if (!m || !base) return;
    const k = Math.max(W / m.w, H / m.h), tall = m.w / m.h < 1.25;
    const top = tall ? Math.min(0, Math.max(H - m.h * k, H / 2 - 0.3 * m.h * k)) : H / 2 - m.h * k / 2;
    const im = mk("img", "abs " + base.className.replace(/\babs\b/, "").trim(), d); im.src = dp.cut;   // append cuối: nằm trên chữ
    Object.assign(im.style, { width: px(m.w * k), height: px(m.h * k), left: px(W / 2 - m.w * k / 2), top: px(top), opacity: 0.97 });
    tl.fromTo(im, { scale: 1.1 }, { scale: 1.0, duration: Math.max(0.2, s.t1 - s.t0), ease: "none", immediateRender: false }, s.t0);
  }
})();
