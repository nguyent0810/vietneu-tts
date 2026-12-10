/* HFS cinematic v3 cho Short dọc (port từ Long #680 creator_v2/motion/hf/assets/engine/cine_v3.js). OPT-IN:
 * studio.py chỉ nhúng file này khi spec có "cine": "v3" (nằm NGOÀI devices/ -> engine_version và HTML cũ không đổi byte).
 * Chạy SAU HFS.run(DATA) và chỉ THÊM tween vào timeline "main" đã dựng; không sửa core.js / thiết bị.
 * Tất định: mọi chuyển động trên timeline GSAP paused (tua được); không Math.random / Date; mọi fromTo đủ thuộc tính hai đầu.
 *   cfg.dur = độ dài video; cfg.hud {hide, show}: kicker + chân trang ẩn sau cảnh móc, hiện lại ở cảnh kết (khung cuối ~ khung đầu khi lặp)
 *   cfg.scenes[i] = null | {t0, t1, device,
 *     layers: {mode: "depth", bg, fg} | {mode: "css", fx, fy}   2.5D: nền + chủ thể trôi lệch nhau
 *     rack: bool          rack focus nhẹ: nền mờ -> nét giữa cảnh (chủ thể giữ nét); chỉ khi có layers
 *     letterbox: bool     cảnh phỏng dựng: matte mảnh trên/dưới TRONG khung ảnh (không phải thanh 2.39 ăn khung dọc)
 *     hero: bool}         ẩn phụ đề trong cảnh (khoảnh khắc hình) */
window.HFS_CINE = (function () {
  "use strict";
  const PHOTO = { pan_tour: ".pt-vp", hook_slam: ".hk-ph", hook_poster: ".hk-ph" };
  const CSS = ".cv3-fg{position:absolute;left:0;top:0;pointer-events:none}" +
    ".cv3-mat{position:absolute;left:0;right:0;pointer-events:none}" +
    ".cv3-mat.t{top:0;transform-origin:50% 0;background:linear-gradient(to bottom,rgba(0,0,0,.9) 72%,rgba(0,0,0,0))}" +
    ".cv3-mat.b{bottom:0;transform-origin:50% 100%;background:linear-gradient(to top,rgba(0,0,0,.9) 72%,rgba(0,0,0,0))}";

  function el(tag, cls, parent, before) {
    const n = document.createElement(tag); if (cls) n.className = cls;
    if (before) parent.insertBefore(n, before); else parent.appendChild(n); return n;
  }

  // Ảnh gốc của cảnh: pan_tour = <img> trong camera (con thứ 2 của .pt-vp); hook = <img> đầu của .hk-ph.
  function photoOf(sec, dev) {
    const sel = PHOTO[dev]; if (!sel) return null;
    const box = sec.querySelector(sel); if (!box) return null;
    if (dev === "pan_tour") { const cam = box.children[1], img = cam && cam.children[0]; return img ? { box, holder: cam, img, tour: true } : null; }
    const img = box.children[0]; return img ? { box, holder: box, img, tour: false } : null;
  }

  // Mọi tween nằm TRỌN trong cửa sổ cảnh [t0, t1] (cảnh lặp cuối chỉ ~0,45 s): không sàn độ dài, không vượt t1/dur.
  // Trạng thái đặt ở mốc 0 = trạng thái "from" của tween đầu tiên -> tua tới 0 theo thứ tự nào cũng ra cùng khung.
  const spanOf = (sc) => Math.max(0, sc.t1 - sc.t0);

  function layers(tl, ph, sc, i) {
    const L = sc.layers, depth = L.mode === "depth", t0 = sc.t0, span = spanOf(sc);
    if (depth) ph.img.src = L.bg;                       // nền đã khoét chủ thể + lấp mờ (hf_depth)
    const fg = el("img", "cv3-fg", ph.holder, ph.img.nextSibling);
    fg.src = depth ? L.fg : ph.img.src;
    fg.setAttribute("data-cv3", "fg" + i); fg.setAttribute("data-layout-ignore", "");
    if (ph.tour) { fg.style.width = ph.img.style.width; fg.style.height = ph.img.style.height; }
    else Object.assign(fg.style, { width: "100%", height: "100%", objectFit: "cover", objectPosition: ph.img.style.objectPosition || "50% 50%" });
    if (!depth) {                                       // không có depth map: tách giả bằng mặt nạ mềm quanh tâm chú ý
      const m = `radial-gradient(ellipse 34% 30% at ${Math.round(L.fx * 100)}% ${Math.round(L.fy * 100)}%, #000 50%, rgba(0,0,0,0) 100%)`;
      fg.style.webkitMaskImage = m; fg.style.maskImage = m;
    }
    fg.style.transformOrigin = `${Math.round(L.fx * 100)}% ${Math.round(L.fy * 100)}%`;
    // hook: ảnh gốc đẩy 1.00 -> 1.06 trong 6 s (hookPhotoMove); lớp trước đẩy nhanh hơn CHÚT ÍT (lệch lớn lộ viền kép ở mép chủ thể)
    const dx = ph.tour ? (depth ? 12 : 5) : 0, zRate = ph.tour ? (depth ? .04 : .02) : (depth ? .072 : .07);
    const d = ph.tour ? span : Math.min(6, span), z1 = ph.tour ? 1 + zRate : 1 + zRate * (d / 6);
    tl.set(fg, { x: -dx, scale: 1 }, 0);
    if (d > 0) tl.fromTo(fg, { x: -dx, scale: 1 }, { x: dx, scale: z1, duration: d, ease: "none", immediateRender: false }, t0);
    return fg;
  }

  // rack focus nhẹ: nền mờ tối đa 2,5px (4px trông như mô hình tilt-shift), kéo nét chậm, chủ thể (lớp trước) luôn nét
  const RACK_BLUR = 2.5;
  function rack(tl, ph, sc) {
    const span = spanOf(sc), mid = sc.t0 + span * .35, d = Math.min(1.6, span * .4), blur = `blur(${RACK_BLUR}px)`;
    if (d <= 0) return;
    tl.set(ph.img, { filter: sc.t0 === 0 ? blur : "none" }, 0);
    if (sc.t0 > 0) tl.set(ph.img, { filter: blur }, sc.t0);
    tl.fromTo(ph.img, { filter: blur }, { filter: "blur(0px)", duration: d, ease: "sine.inOut", immediateRender: false }, mid);
    tl.set(ph.img, { filter: "none" }, mid + d);
  }

  function letterbox(tl, ph, sc, i) {
    const box = ph && ph.box; if (!box) return false;   // chỉ trong khung ảnh; không có khung -> bỏ, không sập
    const H = box.offsetHeight || parseFloat(box.style.height) || (ph.tour ? 1180 : 450);
    const bar = Math.round(Math.max(24, Math.min(72, H * .055)));
    // không z-index: thứ tự DOM đặt matte trên ảnh/camera nhưng DƯỚI vòng khoanh + nhãn chú thích của pan_tour
    const before = ph.tour ? box.children[2] || null : null;
    const bars = ["t", "b"].map((k) => { const b = el("i", "cv3-mat " + k, box, before); b.style.height = bar + "px";
      b.setAttribute("data-cv3", "mat" + i); b.setAttribute("data-layout-ignore", ""); return b; });
    const span = spanOf(sc), d = Math.min(.6, span * .25);
    if (d <= 0) return false;
    tl.set(bars, { scaleY: 0 }, 0);
    tl.fromTo(bars, { scaleY: 0 }, { scaleY: 1, duration: d, ease: "power2.inOut", immediateRender: false }, sc.t0);
    tl.fromTo(bars, { scaleY: 1 }, { scaleY: 0, duration: d, ease: "power2.inOut", immediateRender: false }, sc.t1 - d);
    return true;
  }

  function hero(tl, sc) {
    const cap = document.getElementById("cap"), span = spanOf(sc), d = Math.min(.3, span * .4);
    if (!cap || d <= 0) return false;
    tl.set(cap, { opacity: 1 }, 0);
    tl.fromTo(cap, { opacity: 1 }, { opacity: 0, duration: d, ease: "power1.out", immediateRender: false }, sc.t0);
    tl.fromTo(cap, { opacity: 0 }, { opacity: 1, duration: d, ease: "power1.in", immediateRender: false }, sc.t1 - d);
    return true;
  }

  function run(cfg) {
    const tl = window.__timelines && window.__timelines["main"];
    if (!tl) throw new Error("cine_v3.js phải chạy sau HFS.run");
    const st = document.createElement("style"); st.textContent = CSS; document.head.appendChild(st);
    const diag = (window.__hfsCine = { v: 3, layers: 0, depth: 0, rack: 0, letterbox: 0, hero: 0 });
    (cfg.scenes || []).forEach((sc, i) => {
      if (!sc) return;
      const sec = document.getElementById("s" + i); if (!sec) return;
      const ph = photoOf(sec, sc.device);
      const fg = sc.layers && ph ? layers(tl, ph, sc, i) : null;
      if (fg) { diag.layers++; if (sc.layers.mode === "depth") diag.depth++; }
      if (sc.rack && fg) { rack(tl, ph, sc); diag.rack++; }       // rack chỉ khi có lớp chủ thể nét
      if (sc.letterbox && letterbox(tl, ph, sc, i)) diag.letterbox++;
      if (sc.hero && hero(tl, sc)) diag.hero++;
    });
    const hud = cfg.hud, END = cfg.dur != null ? cfg.dur : Infinity;
    if (hud && hud.show != null && hud.show > hud.hide) {
      const tg = ["kicker", "foot"].map((k) => document.getElementById(k)).filter(Boolean);
      const dOut = Math.min(.5, hud.show - hud.hide), dIn = Math.min(.4, Math.max(0, END - hud.show));
      if (tg.length) {
        tl.set(tg, { opacity: 1 }, 0);
        tl.fromTo(tg, { opacity: 1 }, { opacity: 0, duration: dOut, ease: "power1.inOut", immediateRender: false }, hud.hide);
        if (dIn > 0) tl.fromTo(tg, { opacity: 0 }, { opacity: 1, duration: dIn, ease: "power1.out", immediateRender: false }, hud.show);
        else tl.set(tg, { opacity: 1 }, hud.show);
      }
    }
    tl.seek(0);
    return diag;
  }
  return { run, CSS };
})();
