/* Chuyển cảnh mới cho casewide (#674 P4): light_leak (chuyển thời gian) và match_dissolve (hoà tan chậm hai ảnh cùng bố cục).
   Nạp SAU hf_styles.js (nếu có) và TRƯỚC casewide.js; bọc window.chartScenes như hf_styles.js. Không sửa casewide.js:
   chương không dùng hai tên này không nạp file => render_key chương cũ giữ nguyên.
   Dùng qua scene.transition_in = "light_leak" | "match_dissolve". Wrapper bọc từng builder B[type]: gỡ tên khỏi
   transition_in (casewide cineTrans sẽ ném lỗi tên lạ), ép tr = "cut", dựng cảnh rồi gắn hiệu ứng lên timeline tạm dừng.
   Tất định: chỉ GSAP trên timeline chung, không random, không đọc đồng hồ máy, tua được. */
(() => {
  const prevHook = window.chartScenes;
  const NEW = { light_leak: 1, match_dissolve: 1 };
  const W = 1920;

  function lightLeak(tl, root, t0) {
    // dải sáng cam/đỏ quét ngang 0,75 s; đỉnh sáng rơi đúng điểm cắt
    const L = document.createElement("div");
    L.className = "layer";
    L.style.cssText = "z-index:43;pointer-events:none;mix-blend-mode:screen;opacity:0;" +
      "background:linear-gradient(100deg,rgba(255,90,20,0) 0%,rgba(255,120,30,.55) 28%,rgba(255,170,70,.95) 46%," +
      "rgba(255,70,40,.7) 62%,rgba(255,110,30,.25) 80%,rgba(255,90,20,0) 100%)";
    root.appendChild(L);
    const s = Math.max(0, t0 - 0.3);
    tl.set(L, { x: -W * 1.15, opacity: 0 }, 0);
    tl.to(L, { x: W * 1.15, duration: 0.75, ease: "sine.inOut", immediateRender: false }, s);
    tl.to(L, { opacity: 0.9, duration: 0.25, ease: "power1.out", immediateRender: false }, s);
    tl.to(L, { opacity: 0, duration: 0.45, ease: "power1.in", immediateRender: false }, s + 0.3);
  }

  function dissolve(tl, d, prevD, t0, DUR) {
    // cảnh vào mờ dần 0,8 s (t0-0,4 -> t0+0,4); cảnh trước giữ nguyên đến khi cảnh vào đã đặc, rồi mới tắt
    const find = (node, to) => (node ? tl.getTweensOf(node).find((tw) => tw.vars && tw.vars.autoAlpha === to && tw.duration() > 0) : null);
    const inT = find(d, 1);
    if (inT) inT.startTime(Math.max(0, t0 - 0.4)).duration(0.8);
    const outT = find(prevD, 0);
    if (inT && outT && t0 + 0.5 < DUR - 0.01) outT.startTime(t0 + 0.4).duration(0.05);
  }

  window.chartScenes = (ctx) => {
    if (typeof prevHook === "function") prevHook(ctx);
    const { B, tl, C } = ctx;
    const root = document.getElementById("root");
    let lastD = null;
    Object.keys(B).forEach((type) => {
      const orig = B[type];
      if (typeof orig !== "function") return;
      B[type] = (s, d) => {
        const prevD = lastD;
        const tx = NEW[s.transition_in] ? s.transition_in : null;
        if (tx) { delete s.transition_in; s.tr = "cut"; }
        lastD = d;
        orig(s, d);
        if (tx === "light_leak") lightLeak(tl, root, s.t0);
        else if (tx === "match_dissolve") dissolve(tl, d, prevD, s.t0, C.dur);
      };
    });
  };
})();
