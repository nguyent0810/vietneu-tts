/* HỒ SƠ DÀI 16:9 — engine dựng cảnh từ dữ liệu (window.CASE, do motion/long/build_long.py ghi) cho video dài.
   Anh em ngang của casefile.js: cùng triết lý (mọi mốc đã quy về GIÂY từ mốc từng từ của giọng đọc,
   engine chỉ vẽ), cùng tất định (PRNG có hạt, không Math.random / Date / fetch).
   Video B-roll: thẻ <video> được build_long.py NƯỚNG TĨNH vào HTML (compiler HyperFrames chỉ đếm media
   khai báo tĩnh) — cảnh chỉ tham chiếu bằng s.vid và đẩy/chỉnh khung trên timeline.
   sfx_long.py đặt tiếng động theo CÙNG các mốc + độ lệch ghi chú ở từng loại cảnh. */
(function () {
  const C = window.CASE, DUR = C.dur;
  const KWS = (C.look && C.look.kws) || 1;   // font serif của look rộng hơn Playfair bao nhiêu (variety.py): tiêu đề print và câu hỏi co lại tương ứng
  if (C.accent) document.documentElement.style.setProperty("--red", C.accent);
  if (C.look) Object.entries(C.look.vars || {}).forEach(([k, v]) => document.documentElement.style.setProperty(k, v));   // diện mạo riêng từng video (motion/variety.py)
  if (C.look && C.look.vars && C.look.vars["--bed1"])   // nền theo look, kể cả theme noir/shanghai (vốn ghi cứng màu nền)
    document.getElementById("bed").style.background = `radial-gradient(110% 90% at 50% 30%, ${C.look.vars["--bed1"]} 0%, ${C.look.vars["--bed2"]} 55%, #040303 100%)`;
  const $ = (s) => document.querySelector(s);
  const el = (tag, cls, html, parent) => { const e = document.createElement(tag); if (cls) e.className = cls; if (html != null) e.innerHTML = html; if (parent) parent.appendChild(e); return e; };
  const ROOT = document.getElementById("root");
  if (C.theme) ROOT.classList.add("th-" + C.theme);
  const COLLAGE = !!(C.look && C.look.name === "collage");   // look "collage" (cắt dán giấy, #732): mọi nhánh riêng nằm sau cờ này, look khác không đổi
  if (COLLAGE) { ROOT.classList.add("lk-collage"); ["--serif", "--sans"].forEach((k) => ROOT.style.setProperty(k, C.look.vars[k])); }   // theme (chart/lab...) ghi đè --serif trên #root: đặt lại
  if (C.theme === "noir") { el("div", "lbx t", null, ROOT); el("div", "lbx b", null, ROOT); el("div", "layer", null, ROOT).id = "flick"; }   // khung điện ảnh + nhấp nháy phim
  if (C.theme === "shanghai") { const dc = el("div", null, '<i class="a"></i><i class="b"></i><i class="c"></i><i class="d"></i>', ROOT); dc.id = "deco";
    el("div", "layer", null, ROOT).id = "flick"; }   // khung deco mạ vàng
  const NS = "http://www.w3.org/2000/svg";
  const sv = (tag, attrs, parent) => { const e = document.createElementNS(NS, tag); for (const k in attrs) e.setAttribute(k, attrs[k]); if (parent) parent.appendChild(e); return e; };
  let seed = C.seed || 1995; const rnd = () => { seed = (seed * 1664525 + 1013904223) % 4294967296; return seed / 4294967296; };
  const norm = (w) => w.toLowerCase().replace(/[^\p{L}\p{N}]/gu, "");
  // Chữ IN HOA đậm (900) rộng ~0.7 em/ký tự, không phải 0.56: myth "MỘT CHIẾN THẮNG ĐỂ QUẢNG BÁ" tràn mép phải (retro 14/10/2026).
  const fsz = (text, max, width = 1700, k = 0.6) => {
    const cs = [...String(text)], up = cs.filter(c => c !== c.toLowerCase()).length, lo = cs.filter(c => c !== c.toUpperCase()).length;
    return Math.min(max, Math.floor(width / (Math.max(1, cs.length) * (up > lo ? Math.max(k, 0.7) : k))));
  };
  const esc = (t) => String(t).replace(/&/g, "&amp;").replace(/</g, "&lt;");
  const rich = (t) => esc(t).replace(/\*(.+?)\*/g, "<b>$1</b>");
  const IM = (k) => { const m = C.imgs[k]; if (!m) throw new Error("thiếu ảnh " + k); return m; };
  const px = (v) => v + "px";
  const W = 1920, H = 1080;

  const tl = gsap.timeline({ paused: true });
  // bảng ease cho chuyển động chữ/thẻ (hàm thuần theo t, tất định; sao từ motionmaxxing, Apache-2.0)
  const EZ = (() => { const g = (f) => (t) => (t <= 0 ? 0 : t >= 1 ? 1 : f(t));
    const k = 3.41, n = 1 - Math.exp(-k), c = 1.34, om = 5.07, bf = (t) => 1 - Math.exp(-c * t) * (Math.cos(om * t) + (c / om) * Math.sin(om * t)), bn = bf(1), a = 0.15;
    return { softLand: g((t) => (1 - Math.exp(-k * t)) / n), accelExit: g((t) => Math.pow(t, 2.6)), bounceHard: g((t) => bf(t) / bn),
      // cruise: tăng tốc ngắn rồi đều -- cắt cảnh khi cam còn đang chạy, không nghỉ cuối (thay sine.inOut)
      cruise: g((t) => (t < a ? t * t / (2 * a) : a / 2 + t - a) / (1 - a / 2)) }; })();
  let altN = 0; const altIn = () => (altN++ % 2 === 0);   // xen kẽ đẩy vào / lùi ra khi cảnh không đặt cam (tất định theo thứ tự dựng)
  const show = (node, t0, t1, fade = 0.25) => {
    if (t0 > 0.001) tl.set(node, { autoAlpha: 0 }, 0);
    if (t0 <= 0.001) { node.style.opacity = 1; node.style.visibility = "visible"; tl.set(node, { autoAlpha: 1 }, 0); }   // khung 0 phải có hình
    else tl.to(node, { autoAlpha: 1, duration: fade, ease: "none" }, t0 - fade * 0.5);
    if (t1 != null && t1 < DUR - 0.01) tl.to(node, { autoAlpha: 0, duration: fade, ease: "none" }, t1 - fade * 0.5);
  };
  const flash = (t, a = 0.5) => { tl.to("#flash", { opacity: a, duration: 0.04 }, Math.max(0, t)); tl.to("#flash", { opacity: 0, duration: 0.25 }, Math.max(0, t) + 0.04); };
  const leak = (t) => { tl.fromTo("#leak", { opacity: 0, x: -1100 }, { opacity: 0.85, x: 0, duration: 0.4, ease: "power2.out", immediateRender: false }, t);
                        tl.to("#leak", { opacity: 0, x: 1100, duration: 0.5, ease: "power2.in" }, t + 0.4); };
  // con dấu: rơi xuống, chạm lúc t+0.16 (sfx: thud ở t+0.16)
  const stamp = (node, t, rot = -8) => { tl.fromTo(node, { opacity: 0, scale: 2.4, rotation: rot }, { opacity: 0.95, scale: 1, rotation: rot, duration: 0.16, ease: "power4.in", immediateRender: false }, t);
                                         tl.to("#stage", { x: 8, duration: 0.03, yoyo: true, repeat: 3 }, t + 0.16); };
  const draw = (node, t, d, ease = "power2.inOut") => { const len = node.getTotalLength(); node.style.strokeDasharray = len; node.style.strokeDashoffset = len;
                                                         tl.to(node, { strokeDashoffset: 0, duration: d, ease }, t); };
  const toneCls = (t) => ({ bw: "bw", sepia: "sepia", color: "color", dim: "dimbg", noir: "noir", night: "night" }[t || (C.theme === "lab" ? "color" : "sepia")]);
  const circleMark = (svg, x, y, r, t) => {
    const p = sv("path", { d: `M${x + r} ${y - 2} C${x + r} ${y - r - 6} ${x - r - 4} ${y - r} ${x - r} ${y + 2} C${x - r + 2} ${y + r + 4} ${x + r + 6} ${y + r} ${x + r - 2} ${y - 6}`,
      stroke: "var(--red)", "stroke-width": Math.max(4, r / 7), fill: "none", "stroke-linecap": "round" }, svg);
    draw(p, t, 0.25, "steps(5)");
  };
  const stage = $("#stage");
  const B = {};

  /* ================= LOOK "collage" — giấy xé, hình cắt rời, băng dính, halftone, stop-motion (#732) =================
     Kỹ thuật mượn từ skill cộng đồng vox-explainer (hyperframes-community-skills): chuyển động phần tử theo bậc 12 fps (stepEase),
     camera mượt; giấy/bóng/viền sinh bằng CSS + SVG filter, không có tài nguyên ngoài. Mọi hàm chỉ chạy khi COLLAGE. */
  const stepEase = (base, dur, fps = 12) => { const e = gsap.parseEase(base), n = Math.max(1, Math.round(dur * fps)); return (p) => e(Math.floor(p * n) / n); };
  // rung stop-motion: nhảy vị trí/góc vài px mỗi 1/6 giây (tất định theo PRNG có hạt của chương)
  const cjJit = (node, t0, t1, amp = 2.2, rot = 0.5, fps = 6) => { for (let t = Math.max(0, t0); t < t1; t += 1 / fps) tl.set(node, { x: (rnd() - 0.5) * 2 * amp, y: (rnd() - 0.5) * 2 * amp, rotation: (rnd() - 0.5) * 2 * rot }, t); };
  if (COLLAGE) {
    const svg = sv("svg", { width: 0, height: 0, style: "position:absolute;left:0;top:0" }, ROOT), defs = sv("defs", {}, svg);
    const flt = (id, region, kids) => { const f = sv("filter", { id, ...region, "color-interpolation-filters": "sRGB" }, defs); kids.forEach(([tag, at]) => sv(tag, at, f)); };
    const R = { x: "-5%", y: "-5%", width: "110%", height: "110%" };
    // mép giấy xé: dịch điểm ảnh theo nhiễu fractal (dùng trên lớp giấy RỖNG để nội dung không bị méo)
    flt("cj-torn", R, [["feTurbulence", { type: "fractalNoise", baseFrequency: "0.045", numOctaves: "3", seed: "5", result: "n" }],
      ["feDisplacementMap", { in: "SourceGraphic", in2: "n", scale: "16", xChannelSelector: "R", yChannelSelector: "G" }]]);
    flt("cj-rough", R, [["feTurbulence", { type: "fractalNoise", baseFrequency: "0.09", numOctaves: "2", seed: "2", result: "n" }],
      ["feDisplacementMap", { in: "SourceGraphic", in2: "n", scale: "5", xChannelSelector: "R", yChannelSelector: "G" }]]);
    // hình cắt rời: viền giấy trắng (dilate alpha) + bóng đổ + đường cắt kéo hơi run
    flt("cj-cut", { x: "-8%", y: "-8%", width: "116%", height: "116%" }, [
      ["feMorphology", { in: "SourceAlpha", operator: "dilate", radius: "10", result: "d" }],
      ["feTurbulence", { type: "fractalNoise", baseFrequency: "0.05", numOctaves: "2", seed: "9", result: "n" }],
      ["feDisplacementMap", { in: "d", in2: "n", scale: "7", xChannelSelector: "R", yChannelSelector: "G", result: "dd" }],
      ["feFlood", { "flood-color": "#f8f4e8", result: "fl" }], ["feComposite", { in: "fl", in2: "dd", operator: "in", result: "paper" }],
      ["feGaussianBlur", { in: "dd", stdDeviation: "9", result: "b" }], ["feOffset", { in: "b", dx: "8", dy: "16", result: "o" }],
      ["feFlood", { "flood-color": "#281c0a", "flood-opacity": ".45", result: "f2" }], ["feComposite", { in: "f2", in2: "o", operator: "in", result: "sh" }],
      ["feMerge", {}]]);
    const mg = defs.querySelector("#cj-cut feMerge"); ["sh", "paper", "SourceGraphic"].forEach((r) => sv("feMergeNode", { in: r }, mg));
  }
  // chữ kinetic cạnh ảnh dán: cột hẹp -> ngắt thành vài dòng cân bằng (mỗi dòng một mục, vào lệch 0,12 s) để chữ đủ lớn
  const cjWrap = (items, maxChars = 13) => items.flatMap((q) => { const text = String(q.text), n = Math.ceil(text.length / maxChars);
    if (n <= 1 || q.size) return [q];
    const words = text.split(/\s+/), target = text.length / n, lines = []; let cur = "";
    words.forEach((w) => { if (cur && (cur + " " + w).length > target * 1.15 && lines.length < n - 1) { lines.push(cur); cur = w; } else cur = cur ? cur + " " + w : w; });
    lines.push(cur);
    return lines.map((t, i) => ({ ...q, text: t, ...(typeof q.at === "number" ? { at: q.at + i * 0.12 } : {}) })); });
  const cjTape = (host, x, y, rot, w = 150) => { const t = el("div", "cjt", null, host); Object.assign(t.style, { left: px(x), top: px(y), width: px(w), transform: `rotate(${rot}deg)` }); return t; };
  // cửa sổ giấy xé quanh video b-roll: video nằm trong "lỗ" cắt trên tờ giấy báo, dán băng dính hai góc
  const cjWindow = (s, d) => {
    d.classList.add("onvid");
    const w = el("div", "cjwin", null, d); cjTape(d, 70, 62, -32, 170); cjTape(d, 1690, 846, -28, 170);
    tl.fromTo(w, { scale: 1.04 }, { scale: 1, duration: 0.3, ease: stepEase("power2.out", 0.3), immediateRender: false }, Math.max(0, s.t0 - 0.05));
  };
  // ảnh trong cảnh photo: PNG cắt rời (m.cut) nếu có, không thì ảnh in khung giấy xé; băng dính; rung stop-motion
  const collagePhoto = (s, d, m) => {
    const hasText = !!(s.kin && s.kin.length), cut = !!m.cut, P = 20;
    const k = Math.min((hasText ? 860 : 1180) / m.w, 700 / m.h, 1.6), iw = Math.round(m.w * k), ih = Math.round(m.h * k);
    const cx = hasText ? 1330 : W / 2, cy = 470, rot = hasText ? 1.6 : -1.2, dur = Math.max(0.3, s.t1 - s.t0 + 0.3);
    const wrap = el("div", "cjw", null, d), jt = el("div", "jt", null, wrap);
    const bw = cut ? iw + 120 : iw + 2 * P, bh = cut ? ih + 100 : ih + 2 * P;
    Object.assign(wrap.style, { left: px(cx - bw / 2), top: px(cy - bh / 2), width: px(bw), height: px(bh) });
    let holder;
    if (cut) {   // mảnh giấy màu xé phía sau + hình cắt rời đè lên
      const sc = el("div", "cjs", null, jt); Object.assign(sc.style, { left: px(0), top: px(bh * 0.18), width: px(bw), height: px(bh * 0.74), background: hasText ? "var(--yel)" : "var(--kraft)", transform: "rotate(-3deg)" });
      holder = el("div", "cjcut", null, jt); Object.assign(holder.style, { left: px(60), top: px(30), width: px(iw), height: px(ih) });
      const im = el("img", "abs", null, holder); im.src = m.cut; Object.assign(im.style, { left: 0, top: 0, width: px(iw), height: px(ih) });
    } else {
      const cp = el("div", "cjp", null, jt); Object.assign(cp.style, { left: 0, top: 0, width: px(bw), height: px(bh) }); el("div", "pp", null, cp);
      holder = el("div", "abs", null, cp); Object.assign(holder.style, { left: px(P), top: px(P), width: px(iw), height: px(ih), overflow: "hidden" });
      const im = el("img", "", null, holder); im.src = m.src; Object.assign(im.style, { left: 0, top: 0, width: px(iw), height: px(ih) });
      const ht = el("div", "ht", null, holder); Object.assign(ht.style, { left: 0, top: 0, width: px(iw), height: px(ih) });
      cjTape(jt, bw * 0.5 - 75, -24, -4); if (rnd() > 0.5) cjTape(jt, bw - 90, bh - 26, 22, 120);
    }
    const svg = sv("svg", { width: iw, height: ih }, holder); svg.style.cssText = "position:absolute;left:0;top:0;overflow:visible";
    (s.circles || []).forEach((c) => circleMark(svg, c.x * iw, c.y * ih, (c.r || 60) * 0.7, c.at));
    if (s.draw) drawMarks(s, holder, { x: 0, y: 0, w: iw, h: ih }, { l: 0, t: 0, r: iw, b: ih });
    tl.set(wrap, { opacity: 0 }, 0);
    tl.fromTo(wrap, { opacity: 0, scale: 1.12, rotation: rot - 5 }, { opacity: 1, scale: 1, rotation: rot, duration: 0.42, ease: stepEase("back.out(1.5)", 0.42), immediateRender: false }, s.t0);
    tl.to(wrap, { scale: 1.035, duration: Math.max(0.2, dur - 0.5), ease: "none" }, s.t0 + 0.45);   // trôi chậm: máy quay đẩy nhẹ
    cjJit(jt, s.t0 + 0.5, s.t1 + 0.3);
    cineFx(s.fx, d, s.t0 - 0.15, dur, "ph" + s.t0);
    if (hasText) { const box = el("div", "abs", null, d); Object.assign(box.style, { left: 0, top: 0, width: px(cx - bw / 2 - 40), height: px(H) }); kinetic(cjWrap(s.kin), box, "l", cx - bw / 2 - 150); }
    common(s, d);
  };
  // thẻ chương: ô vàng xé mang số chương + tên chương xếp từ các mảnh chữ cắt dán (mỗi từ một mảnh, chất liệu xen kẽ)
  const collageChapter = (s, d) => {
    bg(s, d, 0.2);
    const t0 = Math.max(0, s.t0), ta = Math.max(0, s.titleAt ?? s.t0 + 0.2), onv = !!s.vid;
    const sc = el("div", "cjs", null, d); Object.assign(sc.style, { left: "96px", top: "100px", width: "340px", height: "300px", background: "var(--yel)", transform: "rotate(-2deg)" });
    const no = el("div", "cjnum", esc(s.no), d); Object.assign(no.style, { left: "96px", top: "110px", width: "340px", fontSize: "210px" });
    const kl = el("div", "cjlbl", esc(s.k || "CHƯƠNG " + s.no), d); Object.assign(kl.style, { left: "126px", top: "338px", fontSize: "24px" });
    const lines = (s.title || "").split("\n"), longest = lines.reduce((a, b) => (a.length > b.length ? a : b)), fs = fsz(longest, 112, 1180, 0.8);
    let wi = 0, y = onv ? 470 : 480;
    const pieces = [no, kl];
    lines.forEach((ln, li) => { const row = el("div", "cjline", null, d); Object.assign(row.style, { left: "130px", top: px(y) }); y += fs * 1.42;
      ln.split(/\s+/).filter(Boolean).forEach((w) => { const st = el("div", "cjstrip s" + (wi % 4), esc(w), row); st.style.fontSize = px(fs);
        const r = ((wi * 37) % 7 - 3) * 0.7; tl.set(st, { opacity: 0 }, 0);
        tl.fromTo(st, { opacity: 0, y: 36, rotation: r - 6, scale: 1.18 }, { opacity: 1, y: 0, rotation: r, scale: 1, duration: 0.36, ease: stepEase("back.out(1.5)", 0.36), immediateRender: false }, ta + wi * 0.13);
        wi++; });
      cjJit(row, ta + 0.6, s.t1 + 0.3, 2, 0); });
    if (s.sub) { const sb = el("div", "cjlbl", esc(s.sub), d); Object.assign(sb.style, { left: "130px", top: px(y + 8), fontSize: "26px", background: "var(--yel)", color: "var(--ink)" }); pieces.push(sb);
      tl.set(sb, { opacity: 0 }, 0); tl.to(sb, { opacity: 1, duration: 0.01 }, ta + wi * 0.13 + 0.1); }
    [sc, no, kl].forEach((n, i) => { tl.set(n, { opacity: 0 }, 0);
      tl.fromTo(n, { opacity: 0, scale: 1.2, rotation: -8 }, { opacity: 1, scale: 1, rotation: i === 1 ? 0 : i === 0 ? -2 : -2, duration: 0.34, ease: stepEase("back.out(1.6)", 0.34), immediateRender: false }, t0 + 0.02 + i * 0.06); });
    cjJit(sc, t0 + 0.5, s.t1 + 0.3, 2, 0.4);
  };

  /* ---- lớp phủ dùng chung cho mọi cảnh ----
     label {k, v, s, at}: nhãn góc dưới trái (sfx: tick ở at)
     tag {text, at}: thẻ tang vật góc trên trái; credit: dòng ghi nguồn ảnh; illus: "ẢNH/VIDEO MINH HỌA"
     stamp {text, at, x, y, rot}: con dấu (sfx: thud ở at+0.16) */
  const common = (s, d) => {
    if (s.label && typeof s.label === "object") { const lb = el("div", "lower", null, d);
      if (s.label.k) el("div", "k", esc(s.label.k), lb);
      if (s.label.v) { const v = el("div", "v", esc(s.label.v), lb); v.style.fontSize = px(fsz(s.label.v, 54, 1300, 0.58)); }
      if (s.label.s) el("div", "s", esc(s.label.s), lb);
      tl.fromTo(lb, { opacity: 0, x: -40 }, { opacity: 1, x: 0, duration: 0.35, ease: "power3.out", immediateRender: false }, s.label.at ?? s.t0 + 0.4); }
    if (s.tag) { const tg = el("div", "tagt", esc(s.tag.text || s.tag), d);
      tl.fromTo(tg, { opacity: 0, y: -24 }, { opacity: 1, y: 0, duration: 0.3, ease: "back.out(2)", immediateRender: false }, s.tag.at ?? s.t0 + 0.25); }
    const ck = s.img || s.bg, ci = ck && C.imgs[ck];
    const ctext = typeof s.credit === "string" ? s.credit : (s.credit !== false && ci && ci.lic) ? ("ẢNH: " + (ci.pd ? "TƯ LIỆU · PHẠM VI CÔNG CỘNG" : (ci.by ? ci.by.toUpperCase().slice(0, 40) + " · " : "") + ci.lic.toUpperCase())) : null;
    if (ctext) { const c = el("div", "credit", esc(ctext), d); tl.to(c, { opacity: 1, duration: 0.4 }, s.t0 + 0.3); }
    if (s.punch != null) camPunch(d, s.punch, Math.max(0.6, s.t1 - s.punch));
    if (s.illus) el("div", "illus", s.illus === true ? "ẢNH MINH HỌA" : esc(s.illus), d);
    if (s.srcnote) el("div", "cdsrc", esc(s.srcnote), d);   // dòng ghi nguồn/miễn trừ góc dưới phải (kênh CK: mọi biểu đồ vàng)
    if (s.stamp) { const st = el("div", "stamp" + (s.stamp.ink ? " ink" : ""), esc(s.stamp.text), d); st.style.fontSize = px(fsz(s.stamp.text, 84, 760, 0.72));
      st.style.left = px(s.stamp.x ?? 1150); st.style.top = px(s.stamp.y ?? 560); stamp(st, s.stamp.at, s.stamp.rot ?? -8); }
    // film: tư liệu cũ -> nhấp nháy sáng tối 12 hình/giây + vệt xước dọc (sfx: tiếng máy chiếu)
    if (s.film && $("#flick")) { const n = Math.ceil((s.t1 - s.t0) * 12);
      for (let k = 0; k < n; k++) tl.set("#flick", { opacity: rnd() * 0.07 }, s.t0 + k / 12);
      tl.set("#flick", { opacity: 0 }, s.t1);
      for (let j = 0; j < 2; j++) { const sc = el("div", "scr", null, d); sc.style.left = px(200 + rnd() * 1500);
        for (let k = 0; k < n; k += 2) tl.set(sc, { opacity: rnd() > 0.55 ? 0.6 : 0, x: (rnd() - 0.5) * 30 }, s.t0 + k / 12); } }
  };

  /* ---- nền video (B-roll) cho mọi cảnh có s.vid: đẩy máy chậm + màn che ---- */
  const vidbg = (s, d, veil) => {
    const v = document.getElementById(s.vid); if (!v) throw new Error("thiếu video " + s.vid);
    const dur = Math.max(0.2, s.t1 - s.t0 + 0.3), z0 = s.cam === "push_in" ? 1 : s.cam === "pull_out" ? 1.06 : (s.z0 ?? 1.07), z1 = s.cam === "push_in" ? 1.06 : s.cam === "pull_out" ? 1 : (s.z1 ?? 1.0), dx = s.pan === "l" ? 50 : s.pan === "r" ? -50 : 0;
    tl.fromTo(v, { scale: z0, x: dx }, { scale: z1, x: -dx, duration: dur, ease: "none", immediateRender: false }, s.t0 - 0.15);
    const vl = el("div", "veil", null, d);
    vl.style.background = `linear-gradient(90deg, rgba(5,4,4,${veil + 0.12}) 0%, rgba(5,4,4,${veil}) 55%, rgba(5,4,4,${Math.max(0, veil - 0.1)}) 100%)`;
    if (COLLAGE) cjWindow(s, d);
  };
  const imgbg = (s, d, key, veil = 0.6) => {   // nền ảnh tĩnh mờ cho cảnh chữ
    const m = IM(key), im = el("img", "abs " + (COLLAGE ? "bw" : toneCls(s.bgTone || "dim")), null, d); im.src = m.src; const k = Math.max(W / m.w, H / m.h);
    const tall = m.w / m.h < 1.25, top = tall ? Math.min(0, Math.max(H - m.h * k, H / 2 - 0.3 * m.h * k)) : H / 2 - m.h * k / 2;   // ảnh dọc/vuông: giữ phần trên, không cắt mất đầu
    Object.assign(im.style, { width: px(m.w * k), height: px(m.h * k), left: px(W / 2 - m.w * k / 2), top: px(top), opacity: COLLAGE ? 0.2 : 1 - veil * 0.5 });   // collage: ảnh nền chỉ là vân mờ trên giấy
    if (s.cam && CAM[s.cam]) camTween(im, s.cam, s.t0, Math.max(0.2, s.t1 - s.t0));
    else tl.fromTo(im, altIn() ? { scale: 1.0 } : { scale: 1.1 }, { scale: altN % 2 ? 1.08 : 1.0, duration: Math.max(0.2, s.t1 - s.t0), ease: "none", immediateRender: false }, s.t0);
  };
  const bg = (s, d, veil) => { if (s.vid) vidbg(s, d, veil); else if (s.bg) imgbg(s, d, s.bg, veil); };

  /* ---------- chapter: thẻ chương — số khổng lồ viền, tiêu đề, vạch đỏ ----------
     sfx: t0 -> boom trầm + whoosh; titleAt -> thud */
  const HAN = ["〇", "一", "二", "三", "四", "五", "六", "七", "八", "九", "十", "十一", "十二", "十三", "十四", "十五", "十六"];
  // thẻ chương deco (theme shanghai): số Hán tự viền vàng, quạt deco, tiêu đề giữa. sfx giống chapter thường
  const decoChapter = (s, d) => {
    bg(s, d, 0.7);
    const w = el("div", "dch", null, d); el("div", "fan", null, w);
    const num = el("div", "num", esc(s.num || HAN[+s.no] || s.no), w);
    const k = el("div", "k", esc(s.k || "CHƯƠNG " + s.no), w);
    const lines = (s.title || "").split("\n"), fs = fsz(lines.reduce((a, b) => (a.length > b.length ? a : b)), 104, 1500, 0.58);
    const tt = el("div", "t", lines.map(esc).join("<br/>"), w); tt.style.fontSize = px(fs);
    const rule = el("div", "rule", null, w);
    let sb; if (s.sub) sb = el("div", "s", esc(s.sub), w);
    const ta = s.titleAt ?? s.t0 + 0.35;
    tl.fromTo(num, { opacity: 0, scale: 1.25 }, { opacity: 1, scale: 1, duration: 0.9, ease: "power3.out", immediateRender: false }, s.t0 + 0.05);
    tl.fromTo(k, { opacity: 0, letterSpacing: "1em" }, { opacity: 1, letterSpacing: "0.5em", duration: 0.6, immediateRender: false }, s.t0 + 0.25);
    tl.fromTo(tt, { opacity: 0, y: 30, clipPath: "inset(0% 0% 100% 0%)" }, { opacity: 1, y: 0, clipPath: "inset(0% 0% 0% 0%)", duration: 0.55, ease: "power3.out", immediateRender: false }, ta - 0.05);
    tl.fromTo(rule, { width: 0 }, { width: 520, duration: 0.6, ease: "power2.inOut", immediateRender: false }, ta + 0.2);
    if (sb) tl.fromTo(sb, { opacity: 0 }, { opacity: 1, duration: 0.4, immediateRender: false }, ta + 0.5);
    tl.to(w, { scale: 1.04, duration: Math.max(0.3, s.t1 - s.t0), ease: "none" }, s.t0);
  };

  B.chapter = (s, d) => {
    if (s.variant && s.variant !== "card") { if (!CHV[s.variant]) throw new Error("chapter variant lạ: " + s.variant);
      if (s.variant === "classic" || (C.theme !== "shanghai" && !COLLAGE)) return CHV[s.variant](s, d); }   // theme shanghai / look collage giữ thẻ riêng
    if (C.theme === "shanghai" && !s.classic) return decoChapter(s, d);
    if (COLLAGE) return collageChapter(s, d);
    bg(s, d, 0.62);
    const no = el("div", "chno", esc(s.no), d);
    const k = el("div", "chk", esc(s.k || "CHƯƠNG " + s.no), d);
    const lines = (s.title || "").split("\n"), fs = fsz(lines.reduce((a, b) => (a.length > b.length ? a : b)), 120, 1650, 0.6);
    const tt = el("div", "cht", lines.map(esc).join("<br/>"), d); tt.style.fontSize = px(fs);
    const bar = el("div", "chbar", null, d); const by = 650 + fs * 1.02 * lines.length + 26; Object.assign(bar.style, { top: px(by), width: px(260) });
    let sb; if (s.sub) { sb = el("div", "chs", esc(s.sub), d); sb.style.top = px(by + 34); }
    const ta = Math.max(0, s.titleAt ?? s.t0 + 0.35), t0 = Math.max(0, s.t0);
    // trạng thái đầu đặt TẠI 0: khung 0 đúng điểm xuất phát (trước đây tween bắt đầu ở mốc âm, khung 0 hiện sẵn tiêu đề rồi tắt, chạy lại)
    tl.set(no, { opacity: 0, x: -60 }, 0); tl.set(k, { opacity: 0 }, 0); tl.set(tt, { opacity: 0, y: 28, clipPath: "inset(-30% -5% 100% -5%)" }, 0);
    tl.set(bar, { scaleX: 0 }, 0); if (sb) tl.set(sb, { opacity: 0 }, 0);
    tl.to(no, { opacity: 1, x: 0, duration: 0.45, ease: EZ.softLand, immediateRender: false }, t0 + 0.02);
    tl.to(no, { x: 40, duration: Math.max(0.3, s.t1 - s.t0 - 0.5), ease: "none", immediateRender: false }, t0 + 0.5);
    tl.to(k, { opacity: 1, duration: 0.2, ease: "none", immediateRender: false }, t0 + 0.1);
    tl.to(tt, { opacity: 1, y: 0, clipPath: "inset(-30% -5% -30% -5%)", duration: 0.38, ease: "power3.out", immediateRender: false }, ta);
    tl.to(bar, { scaleX: 1, duration: 0.4, ease: "power3.inOut", immediateRender: false }, ta + 0.15);
    if (sb) tl.to(sb, { opacity: 1, duration: 0.3, immediateRender: false }, ta + 0.35);
    tl.fromTo(tt, { scale: 1.0 }, { scale: 1.025, duration: Math.max(0.3, s.t1 - ta - 0.4), ease: "none", immediateRender: false }, ta + 0.4);   // không đứng im sau khi tiêu đề vào
  };

  /* ---------- broll: video tư liệu tràn khung + chữ phủ tuỳ chọn ----------
     sfx: không (nền nhạc lo); kin.at -> thud nhẹ */
  B.broll = (s, d) => { vidbg(s, d, s.veil ?? 0.28); if (s.kin) kinetic(s.kin, d, s.align); common(s, d); };

  /* ---------- điện ảnh (tuỳ chọn): cam / fx / transition_in cho photo và pano, route cho map ----------
     Không khai các khoá này thì không dòng nào dưới đây chạy -> video cũ dựng y như cũ.
     Mọi chuyển động nằm trên timeline GSAP tạm dừng (tua được). Hạt dùng PRNG có hạt RIÊNG (cineRng),
     không đụng rnd() chung nên cảnh khác không đổi. */
  const cineRng = (key) => { let a = 2166136261; for (const ch of String(key)) a = Math.imul(a ^ ch.charCodeAt(0), 16777619);
    a = (a ^ (C.seed || 1)) >>> 0;
    return () => { a = (a + 0x6D2B79F5) >>> 0; let t = a; t = Math.imul(t ^ (t >>> 15), t | 1); t ^= t + Math.imul(t ^ (t >>> 7), t | 61); return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; };

  // cam: chậm, ease cruise (không dừng cuối); biên độ nằm trong phần dư của khung (scale >= 1.12 -> dư >= 115px ngang, 65px dọc)
  const CAM = { push_in: [{ scale: 1.0 }, { scale: 1.16 }], pull_out: [{ scale: 1.16 }, { scale: 1.0 }],
    dolly: [{ scale: 1.03, x: 36 }, { scale: 1.15, x: -36 }], pan: [{ scale: 1.12, x: 90 }, { scale: 1.12, x: -90 }], tilt_up: [{ scale: 1.12, y: 56 }, { scale: 1.12, y: -56 }] };
  // camPunch (ghi tay, s.punch = mốc nhịp): đẩy nhanh vào đúng nhịp rồi hạ cánh mềm + rung nhẹ biên độ nhỏ (kỹ thuật "beat camera", explainer-video MIT, viết lại)
  const camPunch = (node, at, dur) => { tl.fromTo(node, { scale: 1, transformOrigin: "50% 50%" }, { scale: 1.075, duration: 0.14, ease: "power3.out", immediateRender: false }, at);
    tl.to(node, { scale: 1.035, duration: Math.max(0.3, dur - 0.14), ease: "power2.out" }, at + 0.14);
    tl.fromTo(node, { x: -5, y: 2 }, { x: 5, y: -2, duration: Math.max(0.3, dur), ease: "sine.inOut", immediateRender: false }, at); };
  const camTween = (node, cam, at, dur) => { const c = CAM[cam]; tl.fromTo(node, c[0], { ...c[1], duration: dur, ease: EZ.cruise, immediateRender: false }, at); };

  // fx: lớp phủ nhẹ, mỗi lớp chạy theo nhịp riêng suốt cảnh. o = {r (PRNG), eff, t0, dur, w, h, parts}
  const CINE_FX = {
    fog(L, o) { for (let k = 0; k < 4; k++) { const b = el("div", "fog-bank", null, L), h = 300 + o.r() * 180;
        Object.assign(b.style, { top: (34 + k * 14 + o.r() * 6).toFixed(1) + "%", height: h.toFixed(0) + "px", opacity: ((0.38 + (k % 2) * 0.16) * o.eff).toFixed(3) });
        const dir = k % 2 ? 1 : -1, sp = 9 + o.r() * 8;
        tl.fromTo(b, { xPercent: -sp * dir, scaleY: 0.94 }, { xPercent: sp * dir, scaleY: 1.08, duration: o.dur, ease: "sine.inOut", immediateRender: false }, o.t0); } },
    mist_drift(L, o) { for (let k = 0; k < 4; k++) { const b = el("div", "mist-ribbon", null, L), h = 150 + o.r() * 120;
        Object.assign(b.style, { top: (18 + k * 18 + o.r() * 7).toFixed(1) + "%", height: h.toFixed(0) + "px", opacity: ((0.34 + (k % 2) * 0.18) * o.eff).toFixed(3) });
        const dir = k % 2 ? -1 : 1, dr = 12 + o.r() * 10;
        tl.fromTo(b, { xPercent: -dr * dir }, { xPercent: dr * dir, duration: o.dur, ease: "none", immediateRender: false }, o.t0); } },
    god_rays(L, o) { for (let k = 0; k < 5; k++) { const b = el("div", "ray-beam", null, L), op = (0.28 + (k % 2) * 0.16) * o.eff, a0 = -24 + k * 2.5 + o.r() * 2;
        Object.assign(b.style, { left: (12 + k * 16 + o.r() * 6).toFixed(1) + "%", width: (180 + o.r() * 140).toFixed(0) + "px", opacity: op.toFixed(3) });
        tl.fromTo(b, { rotation: a0, opacity: op * 0.72, scaleX: 0.92 }, { rotation: a0 + 4.5, opacity: Math.min(0.95, op * 1.18), scaleX: 1.08, duration: o.dur, ease: "sine.inOut", immediateRender: false }, o.t0); } },
    dust(L, o) { o.parts(L, 28, "dust-mote", (p) => { const sz = 4 + o.r() * 9; p.style.width = p.style.height = sz.toFixed(1) + "px";
        return { x0: o.r() * o.w, y0: o.r() * o.h, rise: 55 + o.r() * 95, sway: 18 + o.r() * 34, period: Math.max(2.2, o.dur * (0.65 + o.r() * 0.55)), phase: o.r(), peak: (0.42 + o.r() * 0.48) * o.eff }; },
      (q, t) => { const f = ((t / q.period) + q.phase) % 1;
        q.p.style.transform = `translate(${(q.x0 + Math.sin(f * Math.PI * 2) * q.sway).toFixed(1)}px, ${((q.y0 - f * q.rise + o.h) % o.h).toFixed(1)}px)`;
        q.p.style.opacity = (q.peak * (0.38 + 0.62 * Math.sin(f * Math.PI))).toFixed(3); }); },
    embers(L, o) { const g = el("div", "ember-glow", null, L);
      tl.fromTo(g, { opacity: 0.42 * o.eff }, { opacity: 0.78 * o.eff, duration: Math.min(1.6, o.dur * 0.5), yoyo: true, repeat: 1, ease: "sine.inOut", immediateRender: false }, o.t0);
      o.parts(L, 24, "ember-mote", (p) => { const sz = 4 + o.r() * 7; p.style.width = p.style.height = sz.toFixed(1) + "px";
        return { x0: o.r() * o.w, sway: 24 + o.r() * 48, period: 2.6 + o.r() * 2.4, phase: o.r(), peak: (0.55 + o.r() * 0.42) * o.eff }; },
      (q, t) => { const f = ((t / q.period) + q.phase) % 1;
        q.p.style.transform = `translate(${(q.x0 + Math.sin(f * Math.PI * 3) * q.sway).toFixed(1)}px, ${(o.h + 16 - f * o.h * 0.88).toFixed(1)}px) scale(${(1.1 - f * 0.5).toFixed(2)})`;
        q.p.style.opacity = (q.peak * Math.sin(f * Math.PI)).toFixed(3); }); },
    rain(L, o) { o.parts(L, 34, "rain-drop", (p) => { p.style.height = (68 + o.r() * 76).toFixed(0) + "px";
        return { x0: o.r() * (o.w + 220) - 60, period: 0.42 + o.r() * 0.28, phase: o.r(), peak: (0.36 + o.r() * 0.44) * o.eff }; },
      (q, t) => { const f = ((t / q.period) + q.phase) % 1;
        q.p.style.transform = `translate(${(q.x0 - f * 180).toFixed(1)}px, ${(-120 + f * (o.h + 240)).toFixed(1)}px) rotate(14deg)`; q.p.style.opacity = q.peak.toFixed(3); }); },
    candle_flicker(L, o) { const g = el("div", "candle-glow", null, L), clock = { t: 0 };
      const upd = () => { const w = 0.58 + 0.22 * Math.sin(clock.t * 7.1) + 0.14 * Math.sin(clock.t * 13.7 + 1.1) + 0.08 * Math.cos(clock.t * 19.3);
        g.style.opacity = Math.max(0.15, Math.min(0.95, w * o.eff)).toFixed(3); g.style.transform = `scale(${(1 + 0.024 * Math.sin(clock.t * 5.3)).toFixed(3)})`; };
      upd(); tl.to(clock, { t: o.dur, duration: o.dur, ease: "none", onUpdate: upd }, o.t0); },
    snow_ash(L, o) { o.parts(L, 28, "ash-flake", (p) => { const sz = 4 + o.r() * 8; p.style.width = p.style.height = sz.toFixed(1) + "px";
        return { x0: o.r() * o.w, sway: 22 + o.r() * 38, period: 3.2 + o.r() * 2.6, phase: o.r(), peak: (0.45 + o.r() * 0.45) * o.eff }; },
      (q, t) => { const f = ((t / q.period) + q.phase) % 1;
        q.p.style.transform = `translate(${((q.x0 + Math.sin(f * Math.PI * 2.5) * q.sway + o.w) % o.w).toFixed(1)}px, ${(-20 + f * (o.h + 40)).toFixed(1)}px)`;
        q.p.style.opacity = (q.peak * (0.35 + 0.65 * Math.sin(f * Math.PI))).toFixed(3); }); },
  };
  const cineFx = (names, d, t0, dur, key) => {
    if (!names) return;
    (Array.isArray(names) ? names : [names]).slice(0, 3).forEach((name, idx) => {
      if (!CINE_FX[name]) throw new Error("fx lạ " + name);
      const L = el("div", "cfx cfx-" + name, null, d), r = cineRng(`${C.topic}|${C.ch}|${key}|${name}|${idx}`);
      // hạt: n phần tử <i>, mk(p) trả trạng thái riêng, place(q, t) đặt vị trí theo đồng hồ t chạy 0 -> dur trên timeline
      const parts = (host, n, cls, mk, place) => { const ps = []; for (let k = 0; k < n; k++) { const p = el("i", cls, null, host); ps.push({ p, ...mk(p) }); }
        const clock = { t: 0 }, upd = () => ps.forEach((q) => place(q, clock.t)); upd(); tl.to(clock, { t: dur, duration: dur, ease: "none", onUpdate: upd }, t0); };
      CINE_FX[name](L, { r, eff: 0.8, t0, dur, w: W, h: H, parts });
    });
  };

  // transition_in: chuyển cảnh ngắn (<= 0.25 s) thay cho tr/autoTr của cảnh đó
  const cineTrans = (name, d, t0) => {
    if (name === "flash_white") flash(t0 - 0.02, 0.9);
    else if (name === "dip_black") { const dp = $("#cdip") || Object.assign(el("div", "layer", null, ROOT), { id: "cdip" });
      tl.fromTo(dp, { opacity: 0 }, { opacity: 1, duration: 0.08, ease: "power1.in", immediateRender: false }, t0 - 0.1);
      tl.to(dp, { opacity: 0, duration: 0.12, ease: "power1.out" }, t0 - 0.02); }
    else if (name === "whip") tl.fromTo(d, { xPercent: 9, filter: "blur(16px)" }, { xPercent: 0, filter: "blur(0px)", duration: 0.26, ease: "expo.out", immediateRender: false }, t0 - 0.1);
    else throw new Error("transition_in lạ " + name);
  };

  /* ---------- photo: ảnh tư liệu tràn khung, Ken Burns theo tiêu điểm ----------
     sfx: t0 -> màn trập + boom nhẹ; circle.at -> scratch */
  /* ảnh DỌC hoặc gần vuông trên khung 16:9: tràn khung sẽ cắt mất đầu/chân. Đặt nguyên ảnh vào khung giấy,
     nền là chính ảnh đó phóng to làm mờ. Có chữ (kin) thì khung lệch phải, chữ canh trái nửa còn lại.
     Tự bật khi w/h < 1.25; ép bằng "frame": true/false trong spec.
     #532 layout "tilt" (ảnh dọc, build_long gắn khi spec.photo_layout = "auto" hoặc người viết ép): cửa sổ dọc 620x760, ảnh vừa bề rộng
     rồi TRƯỢT dọc từ chân lên mặt (s.tilt = [bắt đầu, kết thúc], 0 = sát đỉnh ảnh, 1 = sát chân) thay cho zoom. */
  const photoFramed = (s, d, m) => {
    const kb = Math.max(W / m.w, H / m.h) * 1.15, bk = el("img", "abs " + toneCls(s.tone || "sepia"), null, d); bk.src = m.src;
    Object.assign(bk.style, { width: px(m.w * kb), height: px(m.h * kb), left: px(W / 2 - m.w * kb / 2), top: px(H / 2 - m.h * kb / 2), filter: "blur(30px) brightness(.34) saturate(.7)" });
    const dim = el("div", "veil", null, d); dim.style.background = "rgba(5,4,4,.35)";
    const hasText = !!(s.kin && s.kin.length), P = 14;
    const tilt = s.layout === "tilt" && Array.isArray(s.tilt) && !s.draw;   // có nét vẽ: hiện trọn ảnh trong khung, không trượt
    const k = tilt ? 620 / m.w : Math.min((hasText ? 720 : 1300) / m.w, 760 / m.h), iw = m.w * k, ih = m.h * k, cx = hasText ? 1400 : W / 2, cy = 515;
    const wh = tilt ? Math.min(ih, 760) : ih;   // chiều cao cửa sổ nhìn ảnh (tilt: ảnh cao hơn cửa sổ)
    const fr = el("div", "phframe", null, d); Object.assign(fr.style, { left: px(cx - iw / 2 - P), top: px(cy - wh / 2 - P), width: px(iw + 2 * P), height: px(wh + 2 * P) });
    const holder = el("div", "phw", null, fr); Object.assign(holder.style, { left: px(P), top: px(P), width: px(iw), height: px(wh), overflow: "hidden" });
    const host = tilt ? el("div", "abs", null, holder) : holder;   // tilt: ảnh + vòng khoanh trượt cùng nhau
    if (tilt) Object.assign(host.style, { left: 0, top: 0, width: px(iw), height: px(ih) });
    const im = el("img", toneCls(s.tone || "sepia"), null, host); im.src = m.src; Object.assign(im.style, { left: 0, top: 0, width: px(iw), height: px(ih) });
    const svg = sv("svg", { width: iw, height: ih }, host);
    (s.circles || []).forEach((c) => circleMark(svg, c.x * iw, c.y * ih, (c.r || 60) * 0.7, c.at));
    const dur = Math.max(0.3, s.t1 - s.t0 + 0.3), rot = hasText ? 1.4 : -1.1;
    tl.fromTo(fr, { opacity: 0, y: 70, rotation: rot * 3, scale: 0.94 }, { opacity: 1, y: 0, rotation: rot, scale: 1, duration: 0.5, ease: "power3.out", immediateRender: false }, s.t0);
    if (tilt) { const span = Math.max(0, ih - wh), y0 = -s.tilt[0] * span, y1 = -s.tilt[1] * span;
      tl.fromTo(host, { y: y0 }, { y: y1, duration: Math.max(0.4, dur - 0.55), ease: "sine.inOut", immediateRender: false }, s.t0 + 0.4); }
    else tl.to(fr, { scale: 1.04, duration: Math.max(0.2, dur - 0.55), ease: "none" }, s.t0 + 0.5);
    if (s.draw) drawFramed(s, host, im, svg, iw, ih, dur);   // ảnh + nét cùng một lớp máy quay
    else if (s.cam && CAM[s.cam] && !tilt) camTween(im, s.cam, s.t0 - 0.15, dur);
    tl.fromTo(bk, { scale: 1.0 }, { scale: 1.08, duration: dur, ease: "none", immediateRender: false }, s.t0 - 0.15);
    cineFx(s.fx, d, s.t0 - 0.15, dur, "ph" + s.t0);
    if (hasText) { const box = el("div", "abs", null, d); Object.assign(box.style, { left: 0, top: 0, width: px(cx - iw / 2 - 60), height: px(H) }); kinetic(s.kin, box, "l", (cx - iw / 2 - 260) * 0.8); }   // 0.8: chữ hoa đậm (M, O, N) rộng hơn ước lượng, không để khung ảnh che chữ
    common(s, d);
  };

  /* #532 layout "triptych": 2-3 ảnh DỌC cạnh nhau (s.imgs = [khoá...], s.tri = [[ax, ay]...] do photo_layout.py tính để mặt nằm trong ô).
     Mỗi ô là khung giấy, ảnh phủ kín ô, cửa sổ cắt đặt theo (ax, ay); vào lần lượt cách nhau 0.22 s, nghiêng nhẹ khác chiều. */
  const photoTriptych = (s, d) => {
    const keys = (Array.isArray(s.imgs) && s.imgs.length ? s.imgs : [s.img]).slice(0, 3), n = keys.length, ms = keys.map((k) => IM(k));
    const kb = Math.max(W / ms[0].w, H / ms[0].h) * 1.15, bk = el("img", "abs " + toneCls(s.tone || "sepia"), null, d); bk.src = ms[0].src;
    Object.assign(bk.style, { width: px(ms[0].w * kb), height: px(ms[0].h * kb), left: px(W / 2 - ms[0].w * kb / 2), top: px(H / 2 - ms[0].h * kb / 2), filter: "blur(30px) brightness(.34) saturate(.7)" });
    const dim = el("div", "veil", null, d); dim.style.background = "rgba(5,4,4,.35)";
    const P = 14, GAP = 36, PH = 780, pw = Math.min(560, (1700 - GAP * (n - 1)) / n), x0 = (W - (pw * n + GAP * (n - 1))) / 2, cy = 515;
    const dur = Math.max(0.3, s.t1 - s.t0 + 0.3), ROT = [-1.4, 0.8, -0.7];
    keys.forEach((key, i) => {
      const m = ms[i], k = Math.max(pw / m.w, PH / m.h), iw = m.w * k, ih = m.h * k, a = (s.tri && s.tri[i]) || [0.5, 0.2];
      const fr = el("div", "phframe", null, d); Object.assign(fr.style, { left: px(x0 + i * (pw + GAP) - P), top: px(cy - PH / 2 - P), width: px(pw + 2 * P), height: px(PH + 2 * P) });
      const holder = el("div", "phw", null, fr); Object.assign(holder.style, { left: px(P), top: px(P), width: px(pw), height: px(PH), overflow: "hidden" });
      const im = el("img", toneCls(s.tone || "sepia"), null, holder); im.src = m.src;
      Object.assign(im.style, { left: px(-(iw - pw) * a[0]), top: px(-(ih - PH) * a[1]), width: px(iw), height: px(ih) });
      const rot = ROT[i % 3], t = s.t0 + i * 0.22;
      tl.fromTo(fr, { opacity: 0, y: 70 + 20 * i, rotation: rot * 3, scale: 0.94 }, { opacity: 1, y: 0, rotation: rot, scale: 1, duration: 0.5, ease: "power3.out", immediateRender: false }, t);
      tl.to(fr, { scale: 1.04, duration: Math.max(0.2, dur - 0.55 - i * 0.22), ease: "none" }, t + 0.5);
    });
    tl.fromTo(bk, { scale: 1.0 }, { scale: 1.08, duration: dur, ease: "none", immediateRender: false }, s.t0 - 0.15);
    cineFx(s.fx, d, s.t0 - 0.15, dur, "ph" + s.t0);
    common(s, d);
  };

  /* ---- draw: đóng băng rồi vẽ đè (#901, s.draw, ghi tay; không khai thì không dòng nào chạy) -------------------------
     Nét nằm TRONG cùng lớp biến đổi với ảnh (toạ độ 0..1 theo ảnh) nên không lệch khi máy chạy hay ảnh cắt khung. Máy chạy tới mốc
     nét đầu tiên rồi đứng yên. Nét = bút dạ: đường run tay, đầu cuối không khớp, lộ dần theo t; PRNG có hạt riêng (cineRng).
     sfx (sfx_long.py): circle/arrow/ruler -> sột soạt ở at; label/number -> tick */
  const drawHold = (s, dur) => Math.min(dur, Math.max(0.6, Math.min(...s.draw.map((q) => q.at)) - (s.t0 - 0.15)));
  // vùng (toạ độ lớp) còn thấy trên khung `box` sau phép biến đổi cuối {scale, x, y} quanh gốc (ox, oy)
  const drawSeen = (box, end, ox, oy) => { const k = end.scale ?? 1, inv = (v, o, d) => o + (v - d - o) / k;
    return { l: inv(box.l, ox, end.x || 0), r: inv(box.r, ox, end.x || 0), t: inv(box.t, oy, end.y || 0), b: inv(box.b, oy, end.y || 0) }; };
  const drawClip = (v, x, y, w, h) => ({ l: Math.max(0, v.l - x), t: Math.max(0, v.t - y), r: Math.min(w, v.r - x), b: Math.min(h, v.b - y) });
  const drawCover = (s, holder, im, under, g) => {
    const { il, it, iw, ih, dur } = g, mdur = drawHold(s, dur), at = s.t0 - 0.15;
    const wide = s.layout === "wide" && Array.isArray(s.glide);
    let from = g.from, to = g.to, left = il;
    if (wide) {   // ảnh siêu rộng: lia tới chỗ các nét rồi đứng
      const xs = s.draw.flatMap((q) => [q.x, q.from && q.from[0], q.to && q.to[0]]).filter((v) => typeof v === "number");
      left = xs.length ? Math.min(0, Math.max(W - iw, W / 2 - (Math.min(...xs) + Math.max(...xs)) / 2 * iw)) : s.glide[1];
      from = to = { scale: 1 };
      tl.fromTo(im, { left: s.glide[0] }, { left, duration: mdur, ease: "power2.out", immediateRender: false }, at);
      tl.fromTo(under, { x: s.glide[0] - il }, { x: left - il, duration: mdur, ease: "power2.out", immediateRender: false }, at);
    } else {
      if (s.cam && CAM[s.cam]) [from, to] = CAM[s.cam];
      tl.fromTo(holder, from, { ...to, duration: mdur, ease: "power2.out", immediateRender: false }, at);
    }
    const free = s.zoom || s.reveal;   // zoom đổi khung theo ý người viết: không soát điểm bị cắt
    const seen = (box) => drawClip(drawSeen(box, to, g.ox, g.oy), left, it, iw, ih);
    const safe = seen({ l: 48, t: 48, r: W - 48, b: s.label ? 750 : 900 });   // chừa phụ đề (y 930) và nhãn góc dưới
    const lay = drawMarks(s, holder, { x: left, y: it, w: iw, h: ih }, safe, free ? null : seen({ l: 0, t: 0, r: W, b: H }));
    if (wide) tl.fromTo(lay, { x: s.glide[0] - left }, { x: 0, duration: mdur, ease: "power2.out", immediateRender: false }, at);
  };
  const drawFramed = (s, host, im, under, iw, ih, dur) => {
    const cam = el("div", "abs", null, host); Object.assign(cam.style, { left: 0, top: 0, width: px(iw), height: px(ih) });
    cam.appendChild(im); cam.appendChild(under);
    let end = { scale: 1 };
    if (s.cam && CAM[s.cam]) { end = CAM[s.cam][1]; tl.fromTo(cam, CAM[s.cam][0], { ...end, duration: drawHold(s, dur), ease: "power2.out", immediateRender: false }, s.t0 - 0.15); }
    const seen = drawClip(drawSeen({ l: 0, t: 0, r: iw, b: ih }, end, iw / 2, ih / 2), 0, 0, iw, ih);
    drawMarks(s, cam, { x: 0, y: 0, w: iw, h: ih }, { l: seen.l + 12, t: seen.t + 12, r: seen.r - 12, b: seen.b - 12 }, seen);
  };
  let drawN = 0;
  // img = vị trí ảnh trong `host`; safe = vùng đặt nhãn, seen = vùng còn thấy (toạ độ px của ẢNH)
  const drawMarks = (s, host, img, safe, seen) => {
    const { w, h } = img, lay = el("div", "abs", null, host); Object.assign(lay.style, { left: px(img.x), top: px(img.y), width: px(w), height: px(h) });
    const svg = sv("svg", { width: w, height: h, viewBox: `0 0 ${w} ${h}` }, lay); svg.style.cssText = "position:absolute;left:0;top:0;overflow:visible";
    const P = (p) => [p[0] * w, p[1] * h], clamp = (v, a, b) => (b < a ? (a + b) / 2 : Math.min(b, Math.max(a, v)));
    const need = (x, y) => { if (seen && (x < seen.l - 2 || x > seen.r + 2 || y < seen.t - 2 || y > seen.b + 2))
      throw new Error(`draw: điểm (${(x / w).toFixed(2)}, ${(y / h).toFixed(2)}) của ảnh ${s.img} bị cắt khỏi khung; đổi focus/cam hoặc đặt "frame": true`); };
    const appear = (n, at) => { tl.set(n, { opacity: 0 }, 0); tl.set(n, { opacity: 1 }, at); };
    const smooth = (pts) => "M" + pts[0].join(" ") + pts.slice(1, -1).map((p, i) => ` Q${p[0].toFixed(1)} ${p[1].toFixed(1)} ${((p[0] + pts[i + 2][0]) / 2).toFixed(1)} ${((p[1] + pts[i + 2][1]) / 2).toFixed(1)}`).join("") + " L" + pts[pts.length - 1].join(" ");
    // một nét bút: viền tối (đọc được trên mọi ảnh) + mực màu nhấn + vệt đầu bút mảnh lệch nhẹ
    const stroke = (make, width, at, dur, key) => {
      const r = cineRng("draw" + s.img + key), a = make(r, 1), b = make(r, 0.6);
      [[a, "rgba(0,0,0,.5)", width + 7, 1], [a, "var(--red)", width, 1], [b, "var(--red)", width * 0.45, 0.8]].forEach(([pts, color, sw, op]) => {
        const p = sv("path", { d: smooth(pts), stroke: color, "stroke-width": sw, "stroke-opacity": op, fill: "none", "stroke-linecap": "round", "stroke-linejoin": "round" }, svg);
        appear(p, at); draw(p, at, dur, "power1.inOut"); });
    };
    const ring = (cx, cy, rx, ry) => (r, amp) => { const a0 = -2.3 + r() * 0.5, p1 = r() * 6.28, p2 = r() * 6.28, tilt = -0.09 + r() * 0.05, N = 44, sweep = 6.283 + 0.62;
      return Array.from({ length: N + 1 }, (_, i) => { const u = i / N, a = a0 + sweep * u, k = 1 + (u - 0.45) * 0.085 + amp * (0.028 * Math.sin(2 * a + p1) + 0.016 * Math.sin(3 * a + p2));
        const x = Math.cos(a) * rx * k, y = Math.sin(a) * ry * k; return [cx + x * Math.cos(tilt) - y * Math.sin(tilt), cy + x * Math.sin(tilt) + y * Math.cos(tilt)]; }); };
    const line = (p0, p1, bend, jit) => (r, amp) => { const dx = p1[0] - p0[0], dy = p1[1] - p0[1], L = Math.hypot(dx, dy) || 1, nx = -dy / L, ny = dx / L, ph = r() * 6.28, N = 18;
      return Array.from({ length: N + 1 }, (_, i) => { const u = i / N, off = bend * L * 4 * u * (1 - u) + amp * jit * Math.sin(u * 7 + ph) * Math.sin(Math.PI * u);
        return [p0[0] + dx * u + nx * off, p0[1] + dy * u + ny * off]; }); };
    // thẻ chữ: rộng ước lượng theo số ký tự, co tới 40px rồi mới ngắt 2 dòng; không overflow hidden nên dấu tiếng Việt không bị cắt
    const plate = (text, x, y, at, place) => {
      const room = Math.max(240, safe.r - safe.l), chars = [...String(text).normalize("NFC")].length;
      const fs = Math.max(room < 600 ? 34 : 40, Math.min(52, Math.floor((room - 44) / (chars * 0.6)))), one = chars * fs * 0.6 + 44;
      const tw = Math.min(room, one), th = Math.ceil(one / room) * fs * 1.36 + 20;
      const [left, top] = place(tw, th);
      const box = el("div", "abs", null, lay); Object.assign(box.style, { left: px(clamp(left, safe.l, safe.r - tw)), top: px(clamp(top, safe.t, safe.b - th)), width: px(tw), display: "flex", justifyContent: "center" });
      const n = el("div", "", esc(text), box);
      Object.assign(n.style, { flex: "none", maxWidth: one > room ? px(tw) : "none", padding: "8px 22px 12px", fontFamily: "var(--sans), sans-serif", fontWeight: 800, fontSize: px(fs), lineHeight: "1.36", textAlign: "center",
        whiteSpace: one > room ? "normal" : "nowrap", color: "#fff", background: "rgba(10,9,9,.84)", borderBottom: "6px solid var(--red)", borderRadius: "6px", boxShadow: "0 8px 26px rgba(0,0,0,.55)" });
      tl.set(n, { opacity: 0 }, 0);
      tl.fromTo(n, { opacity: 0, scale: 0.86 }, { opacity: 1, scale: 1, duration: 0.28, ease: "back.out(2)", immediateRender: false }, at);
    };
    const NR = 40, hole = (q) => q.k === "number" ? [q.x * w, q.y * h, NR * 1.7, NR * 1.7, q.at] : [q.x * w, q.y * h, q.r * w * 1.12, (q.ry ? q.ry * h : q.r * w * 0.92) * 1.12, q.at];
    // lớp tối vẽ trước để nằm dưới mọi nét
    s.draw.filter((q) => q.k === "dim").forEach((q) => {
      const id = "drawdim" + (drawN++), defs = sv("defs", {}, svg), blur = sv("filter", { id: id + "b", x: "-50%", y: "-50%", width: "200%", height: "200%" }, defs);
      sv("feGaussianBlur", { stdDeviation: 14 }, blur);
      const mask = sv("mask", { id, maskUnits: "userSpaceOnUse", x: 0, y: 0, width: w, height: h }, defs); sv("rect", { x: 0, y: 0, width: w, height: h, fill: "#fff" }, mask);
      const holes = q.r != null && q.x != null ? [hole({ ...q, k: "circle" })] : s.draw.filter((o) => o.k === "circle" || o.k === "number").map(hole);
      holes.forEach(([x, y, rx, ry, at]) => { const e = sv("ellipse", { cx: x, cy: y, rx, ry, fill: "#000", filter: `url(#${id}b)` }, mask);
        if (at > q.at) { tl.set(e, { opacity: 0 }, 0); tl.fromTo(e, { opacity: 0 }, { opacity: 1, duration: 0.3, ease: "none", immediateRender: false }, at); } });
      const shade = sv("rect", { x: 0, y: 0, width: w, height: h, fill: "#000", mask: `url(#${id})` }, svg);
      tl.set(shade, { opacity: 0 }, 0);
      tl.fromTo(shade, { opacity: 0 }, { opacity: q.others ?? 0.55, duration: 0.45, ease: "none", immediateRender: false }, q.at);
    });
    s.draw.forEach((q, i) => {
      if (q.k === "circle") {
        const cx = q.x * w, cy = q.y * h, rx = q.r * w, ry = q.ry ? q.ry * h : rx * 0.92; need(cx, cy);
        stroke(ring(cx, cy, rx, ry), Math.min(13, Math.max(8, rx / 10)), q.at, 0.6, i);
        if (q.label) plate(q.label, cx, cy, q.at + 0.45, (tw, th) => [cx - tw / 2, cy + ry + 30 + th <= safe.b ? cy + ry + 30 : cy - ry - 30 - th]);
      } else if (q.k === "arrow") {
        const a = P(q.from), b = P(q.to), bend = q.bend ?? 0.12, len = Math.hypot(b[0] - a[0], b[1] - a[1]); need(b[0], b[1]);
        stroke(line(a, b, bend, 4), 11, q.at, 0.5, i);
        const ang = Math.atan2(b[1] - a[1], b[0] - a[0]) - Math.atan(4 * bend), head = Math.min(58, Math.max(26, len * 0.28));   // tiếp tuyến ở mũi
        [-0.52, 0.5].forEach((d, k) => stroke(line(b, [b[0] - head * Math.cos(ang + d), b[1] - head * Math.sin(ang + d)], 0, 1.5), 11, q.at + 0.46 + k * 0.08, 0.14, i + "h" + k));
        if (q.label) plate(q.label, a[0], a[1], q.at + 0.1, (tw, th) => { const low = a[1] > b[1];   // nhãn ở đuôi tên: phía xa mũi, hết chỗ thì sang bên rồi mới phía kia
          const spots = [[a[0] - tw / 2, low ? a[1] + 18 : a[1] - th - 18], [a[0] > b[0] ? a[0] + 18 : a[0] - tw - 18, a[1] - th / 2], [a[0] - tw / 2, low ? a[1] - th - 18 : a[1] + 18]];
          return spots.find(([x, y]) => x >= safe.l && x + tw <= safe.r && y >= safe.t && y + th <= safe.b) || spots[0]; });
      } else if (q.k === "ruler") {
        const a = P(q.from), b = P(q.to), dx = b[0] - a[0], dy = b[1] - a[1], L = Math.hypot(dx, dy) || 1, nx = -dy / L, ny = dx / L; need(a[0], a[1]); need(b[0], b[1]);
        stroke(line(a, b, 0, 2), 9, q.at, 0.55, i);
        for (let k = 0; k <= 10; k++) { const end = k === 0 || k === 10, half = end ? 30 : k === 5 ? 20 : 11, c = [a[0] + dx * k / 10, a[1] + dy * k / 10];
          stroke(line([c[0] - nx * half, c[1] - ny * half], [c[0] + nx * half, c[1] + ny * half], 0, 1), end ? 9 : 5, q.at + 0.55 * k / 10, 0.14, i + "t" + k); }
        const mx = a[0] + dx / 2, my = a[1] + dy / 2;
        plate(q.text, mx, my, q.at + 0.5, (tw, th) => Math.abs(dx) >= Math.abs(dy) ? [mx - tw / 2, my - th - 40] : [mx + 44, my - th / 2]);
      } else if (q.k === "number") {
        const cx = q.x * w, cy = q.y * h; need(cx, cy);
        const dot = sv("circle", { cx, cy, r: NR - 4, fill: "rgba(10,9,9,.86)" }, svg); appear(dot, q.at);
        stroke(ring(cx, cy, NR, NR), 8, q.at, 0.35, i);
        const t = sv("text", { x: cx, y: cy + 17, "text-anchor": "middle", fill: "#fff", "font-size": 48, "font-weight": 900, "font-family": "Be Vietnam Pro, sans-serif" }, svg);
        t.textContent = String(q.n); appear(t, q.at + 0.12);
        if (q.label) plate(q.label, cx, cy, q.at + 0.25, (tw, th) => [cx + NR + 22 + tw <= safe.r ? cx + NR + 22 : cx - NR - 22 - tw, cy - th / 2]);
      } else if (q.k === "label") {
        const x = q.x * w, y = q.y * h; need(x, y);
        plate(q.text, x, y, q.at, (tw, th) => [x - tw / 2, y - th / 2]);
      }
    });
    return lay;
  };
  /* ---- hết draw ---- */

  B.photo = (s, d) => {
    if (s.layout === "triptych") return photoTriptych(s, d);
    const m = IM(s.img), fx = (s.focus || [0.5, 0.4])[0], fy = (s.focus || [0.5, 0.4])[1];
    if (COLLAGE) return collagePhoto(s, d, m);
    // ảnh dọc/gần vuông LUÔN vào khung (chủ kênh 25/11/2026: mặt nhân vật HKV bị cắt khi "focus" ép tràn 16:9);
    // chỉ "frame": false mới trải tràn. Việc làm toàn diện theo tỉ lệ: #532.
    // #532: s.layout (build_long gắn theo tỉ lệ ảnh khi spec.photo_layout = "auto", hoặc người viết ép): framed | tilt -> khung; cover | wide -> tràn khung; triptych -> 2-3 ô dọc; parallax -> tràn khung như cover, lớp 2.5D do cine_v3.js (scene.depth) thêm.
    if (s.layout ? (s.layout === "framed" || s.layout === "tilt") : (s.frame ?? (m.w / m.h < 1.25))) return photoFramed(s, d, m);
    const area = el("div", "abs", null, d); Object.assign(area.style, { left: 0, top: 0, width: px(W), height: px(H), overflow: "hidden" });
    const k = Math.max(W / m.w, H / m.h), iw = m.w * k, ih = m.h * k;
    const il = Math.min(0, Math.max(W - iw, W / 2 - fx * iw)), it = Math.min(0, Math.max(H - ih, H / 2 - fy * ih));
    const holder = el("div", "phw", null, area); Object.assign(holder.style, { left: 0, top: 0, width: px(W), height: px(H), transformOrigin: `${il + fx * iw}px ${it + fy * ih}px` });
    const im = el("img", toneCls(s.tone || "sepia"), null, holder); im.src = m.src; Object.assign(im.style, { left: px(il), top: px(it), width: px(iw), height: px(ih) });
    const svg = sv("svg", { width: W, height: H }, holder);
    (s.circles || []).forEach((c) => circleMark(svg, il + c.x * iw, it + c.y * ih, c.r || 60, c.at));
    const mv = s.move || (altIn() ? "in" : "out"), dur = Math.max(0.3, s.t1 - s.t0 + 0.3);
    const zc = s.zmax ?? 0.12;   // #532: 4:3..3:2 zoom <= 6% (zmax); mặc định giữ nguyên 1.12 / 1.14
    const from = mv === "out" ? { scale: s.zmax != null ? 1 + zc : 1.14 } : mv === "pan" ? { scale: 1 + zc, x: 60 } : { scale: 1.0 };
    const to = mv === "out" ? { scale: 1.0 } : mv === "pan" ? { scale: 1 + zc, x: -60 } : { scale: 1 + zc };
    if (s.draw) drawCover(s, holder, im, svg, { il, it, iw, ih, ox: il + fx * iw, oy: it + fy * ih, from, to, dur });   // #901: máy đứng lại rồi mới vẽ
    else if (s.layout === "wide" && Array.isArray(s.glide)) {   // #532: ảnh siêu rộng: lia ngang chậm về phía tiêu điểm (không zoom)
      tl.fromTo(im, { left: s.glide[0] }, { left: s.glide[1], duration: dur, ease: "sine.inOut", immediateRender: false }, s.t0 - 0.15);
      tl.fromTo(svg, { x: s.glide[0] - il }, { x: s.glide[1] - il, duration: dur, ease: "sine.inOut", immediateRender: false }, s.t0 - 0.15); }
    else if (s.cam && CAM[s.cam]) camTween(holder, s.cam, s.t0 - 0.15, dur);   // cam (tuỳ chọn) thay move/pan cố định
    else tl.fromTo(holder, from, { ...to, duration: dur, ease: "none", immediateRender: false }, s.t0 - 0.15);
    // 27/10/2026, thẻ thư viện FS/BUD (tuỳ chọn, video cũ không có trường này -> không đổi):
    // reveal {kind: "wipe"|"circle", at?, d?} = image_reveal/mask_reveal: ảnh mở dần qua mặt nạ (circle mở từ tiêu điểm).
    // zoom {x, y, z?, at, d?} = camera_zoom: phóng vào một điểm của ảnh (toạ độ 0–1 theo ảnh) đúng lúc lời đọc nhắc tới.
    if (s.reveal) { const rv = s.reveal, ra = rv.at ?? s.t0, rd = rv.d ?? 0.9;
      const [c0, c1] = rv.kind === "circle" ? [`circle(0% at ${il + fx * iw}px ${it + fy * ih}px)`, `circle(150% at ${il + fx * iw}px ${it + fy * ih}px)`]
        : ["inset(0% 100% 0% 0%)", "inset(0% 0% 0% 0%)"];
      tl.fromTo(area, { clipPath: c0 }, { clipPath: c1, duration: rd, ease: "power2.inOut", immediateRender: true }, ra); }
    if (s.zoom) { const z = s.zoom; area.style.transformOrigin = `${il + z.x * iw}px ${it + z.y * ih}px`;
      tl.fromTo(area, { scale: 1 }, { scale: z.z ?? 1.6, duration: z.d ?? 1.2, ease: "power2.inOut", immediateRender: false }, z.at); }
    if (s.veil) { const vl = el("div", "veil", null, d); vl.style.background = `rgba(5,4,4,${s.veil})`; }
    cineFx(s.fx, d, s.t0 - 0.15, dur, "photo" + s.t0);
    if (s.kin) kinetic(s.kin, d, s.align);
    common(s, d);
  };

  /* ---------- pano: ảnh RỘNG (>= 16:9, vd 3240x1080) lia ngang qua các điểm dừng gắn câu đọc ----------
     stops [{x: 0..1, at}] (x = vị trí trên phần ảnh thừa; at = GIÂY máy phải TỚI nơi đó, build_long đã đổi từ [câu, "từ"]).
     Máy rời điểm trước sớm nhất có thể nhưng không trước lúc đã tới nó, đi bằng sine.inOut, vận tốc trung bình <= 180 px/s
     (build_long chặn stop không thoả). Ảnh KHÔNG cắt 16:9: cao đúng 1080, rộng theo tỉ lệ. fx / cam(push_in|pull_out) tuỳ chọn.
     sfx: t0 -> màn trập như photo */
  B.pano = (s, d) => {
    const m = IM(s.img), k = Math.max(H / m.h, W / m.w), iw = m.w * k, ih = m.h * k, maxX = Math.max(0, iw - W);
    const area = el("div", "abs", null, d); Object.assign(area.style, { left: 0, top: 0, width: px(W), height: px(H), overflow: "hidden" });
    const holder = el("div", "phw", null, area); Object.assign(holder.style, { left: 0, top: 0, width: px(iw), height: px(ih), transformOrigin: "0px 0px" });
    const im = el("img", toneCls(s.tone || "sepia"), null, holder); im.src = m.src; Object.assign(im.style, { left: 0, top: 0, width: px(iw), height: px(ih) });
    const stops = (s.stops || []).filter((q) => q && typeof q.at === "number").slice().sort((a, b) => a.at - b.at);
    const CAP = 180 * (H / 1080), X = (q) => -Math.min(1, Math.max(0, q.x ?? 0)) * maxX;
    let cur = { t: s.t0, x: stops.length ? X(stops[0]) : 0 };
    tl.set(holder, { x: cur.x }, 0);
    stops.forEach((q) => { const tx = X(q), dist = Math.abs(tx - cur.x);
      if (dist >= 1) { const start = Math.max(cur.t, q.at - Math.max(0.8, dist / CAP));
        tl.fromTo(holder, { x: cur.x }, { x: tx, duration: Math.max(0.2, q.at - start), ease: "sine.inOut", immediateRender: false }, start); }
      cur = { t: Math.max(cur.t, q.at), x: tx }; });
    const dur = Math.max(0.3, s.t1 - s.t0 + 0.3);
    if (s.cam === "pull_out" || s.cam === "push_in") camTween(area, s.cam, s.t0 - 0.15, dur);
    else tl.fromTo(area, { scale: 1.0 }, { scale: 1.05, duration: dur, ease: "none", immediateRender: false }, s.t0 - 0.15);
    cineFx(s.fx, d, s.t0 - 0.15, dur, "pano" + s.t0);
    common(s, d);
  };

  /* ---------- print: ảnh in trên nền mờ của chính nó + khối chữ bên cạnh ----------
     (ảnh dọc / chân dung trong khung ngang). side {k, h, hAt, lines:[{text, at}]}
     sfx: t0 -> whoosh + thud nhẹ lúc ảnh chạm; mỗi line.at -> tick */
  B.print = (s, d) => {
    const m = IM(s.img), right = !!s.right;
    const bgk = Math.max(W / m.w, H / m.h), bgi = el("img", "blurbg", null, d); bgi.src = m.src;
    Object.assign(bgi.style, { width: px(m.w * bgk * 1.1), height: px(m.h * bgk * 1.1), left: px(W / 2 - m.w * bgk * 0.55), top: px(H / 2 - m.h * bgk * 0.55) });
    const k = Math.min((s.maxW || 760) / m.w, (s.maxH || 700) / m.h), iw = Math.round(m.w * k), ih = Math.round(m.h * k);
    const pw = iw + 40, ph = ih + 40 + (s.caption ? 50 : 0), px0 = right ? W - 130 - pw : 130, py0 = Math.round(470 - ph / 2);
    const pr = el("div", "print", null, d); Object.assign(pr.style, { left: px(px0), top: px(Math.max(110, py0)), width: px(pw), height: px(ph) });
    const im = el("img", toneCls(s.tone || "bw"), null, pr); im.src = m.src; Object.assign(im.style, { left: px(20), top: px(20), width: px(iw), height: px(ih) });
    if (s.cam && CAM[s.cam]) camTween(im, s.cam, s.t0, Math.max(0.3, s.t1 - s.t0));
    cineFx(s.fx, d, s.t0, Math.max(0.3, s.t1 - s.t0), "print" + s.t0);
    if (s.pos) { im.style.objectFit = "cover"; im.style.objectPosition = s.pos; }
    if (s.caption) { const cp = el("div", "mono", esc(s.caption), pr); Object.assign(cp.style, { position: "absolute", left: "20px", right: "20px", bottom: "14px", textAlign: "center", fontSize: "20px", fontWeight: 700, letterSpacing: ".14em", color: "#3a332b", whiteSpace: "nowrap", overflow: "hidden" }); }
    const svg = sv("svg", { width: pw, height: ph, style: "position:absolute;left:0;top:0;overflow:visible" }, pr);
    (s.circles || []).forEach((c) => circleMark(svg, 20 + c.x * iw, 20 + c.y * ih, c.r || 50, c.at));
    const rot = s.rot ?? (right ? 2 : -2);
    tl.fromTo(pr, { opacity: 0, y: 120, rotation: rot * 3, scale: 1.08 }, { opacity: 1, y: 0, rotation: rot, scale: 1, duration: 0.5, ease: "power3.out", immediateRender: false }, s.t0);
    tl.to(pr, { scale: 1.04, duration: Math.max(0.2, s.t1 - s.t0 - 0.5), ease: "none" }, s.t0 + 0.5);
    if (s.side) {
      const sx = right ? 120 : px0 + pw + 90, sw = right ? px0 - 120 - 90 : W - sx - 110;
      const sd = el("div", "side", null, d); Object.assign(sd.style, { left: px(sx), width: px(sw), top: px(s.side.top ?? 200) });
      if (s.side.k) { const kk = el("div", "k", esc(s.side.k), sd); tl.to(kk, { opacity: 1, duration: 0.3 }, s.t0 + 0.25); }
      if (s.side.h) { const hl = s.side.h.split("\n"); const hh = el("div", "h", hl.map(esc).join("<br/>"), sd);
        hh.style.fontSize = px(fsz(hl.reduce((a, b) => (a.length > b.length ? a : b)), 84, sw, 0.56 * KWS));
        tl.fromTo(hh, { opacity: 0, y: 30 }, { opacity: 1, y: 0, duration: 0.4, ease: "power3.out", immediateRender: false }, s.side.hAt ?? s.t0 + 0.4); }
      (s.side.lines || []).forEach((q) => { const ln = el("div", "ln", rich(q.text), sd);
        tl.fromTo(ln, { opacity: 0, x: 30 }, { opacity: 1, x: 0, duration: 0.3, ease: "power3.out", immediateRender: false }, q.at - 0.05); });
    }
    common(s, d);
  };

  /* ---------- file: ảnh hồ sơ bên trái + thẻ giấy bên phải, các dòng hiện theo lời ----------
     sfx: t0 -> whoosh; mỗi row.at -> key x2; stamp.at+0.16 -> thud */
  // Tám bố cục GH-276 vòng 2. Mỗi chuyển động nằm trên timeline có thể tua.
  const idcardV2 = (s, d) => {
    const style = s.style, t0 = s.t0 || 0, t1 = s.t1 || t0 + 4;
    const rows = Array.isArray(s.rows) ? s.rows : Array.isArray(s.items) ? s.items : [];
    const meta = s.img && C.imgs && C.imgs[s.img];
    const text = (v) => esc(v == null ? "" : v).replace(/\n/g, "<br/>");
    const rowText = (r) => typeof r === "string" ? r : [(r || {}).k, (r || {}).v || (r || {}).text].filter(Boolean).join(": ");
    const rowAt = (r, i) => r && typeof r === "object" && typeof r.at === "number" ? r.at : t0 + .7 + i * .45;
    const reveal = (node, at, duration = .3) => tl.fromTo(node, {opacity:0, y:12}, {opacity:1, y:0, duration, ease:"power2.out", immediateRender:false}, at);
    const title = (parent, value, cls = "id2-title") => el("div", cls, text(value), parent);
    const image = (parent, cls) => { if (!meta) return null; const im = el("img", cls, null, parent); im.src = meta.src; if (s.pos) im.style.objectPosition = s.pos; return im; };
    const graphic = (parent) => el("div", "id2-graphic", "ĐỒ HỌA", parent);
    const appearRows = (parent, cls) => rows.forEach((r, i) => { const line = el("div", cls, text(rowText(r)), parent); reveal(line, rowAt(r, i)); });
    const animateIn = (node, from, to, at = t0) => tl.fromTo(node, from, {...to, immediateRender:false}, at);

    if (style === "lower_third" || style === "callout") {
      // Khoanh điểm trong hệ tọa độ ảnh; ảnh và SVG cùng di chuyển với camera.
      const frame = el("div", "id2-full", null, d);
      const im = image(frame, "id2-cover");
      if (im && meta.w && meta.h) {
        const k = Math.max(W / meta.w, H / meta.h), iw = meta.w * k, ih = meta.h * k;
        const left = (W - iw) / 2, top = meta.w / meta.h < 1.25 ? Math.min(0, Math.max(H - ih, H / 2 - .3 * ih)) : (H - ih) / 2;
        Object.assign(im.style, {width:px(iw), height:px(ih), left:px(left), top:px(top)});
        if (style === "callout") {
          const f = Array.isArray(s.focus) ? s.focus : [.5, .35];
          const fx = Number.isFinite(Number(f[0])) ? Number(f[0]) : .5, fy = Number.isFinite(Number(f[1])) ? Number(f[1]) : .35;
          const x = left + (fx <= 1 ? fx * iw : fx * k), y = top + (fy <= 1 ? fy * ih : fy * k);
          const svg = sv("svg", {class:"id2-callout-svg", viewBox:"0 0 1920 1080"}, frame);
          const circle = sv("circle", {cx:x, cy:y, r:64, fill:"none", stroke:"var(--red)", "stroke-width":7}, svg);
          const endX = x < 960 ? 1170 : 750, endY = 680, dir = endX > x ? 1 : -1;
          const leader = sv("path", {d:`M ${x + dir * 64} ${y} L ${endX - dir * 75} ${endY} L ${endX} ${endY}`, fill:"none", stroke:"var(--red)", "stroke-width":5}, svg);
          draw(circle, t0 + .12, .55); draw(leader, t0 + .7, .5);
          const label = el("div", "id2-callout-label", null, frame);
          Object.assign(label.style, {left:px(endX > x ? endX : endX - 480), top:px(endY)});
          title(label, s.name || s.k); if (s.desc) el("div", "id2-role", text(s.desc), label);
          reveal(label, t0 + 1.25);
        }
      }
      if (im) {
        if (s.cam && CAM[s.cam]) camTween(frame, s.cam, t0, Math.max(.2, t1-t0));
        else animateIn(frame, {scale:1.04}, {scale:1, duration:Math.max(.2,t1-t0), ease:"none"});
      }
      if (style === "lower_third") {
        const bar = el("div", "id2-lower", null, d), rule = el("div", "id2-lower-rule", null, bar);
        const mask = el("div", "id2-lower-mask", null, bar), words = el("div", "id2-lower-words", null, mask);
        title(words, s.name || s.k); if (s.desc) el("div", "id2-role", text(s.desc), words);
        animateIn(rule, {scaleX:0}, {scaleX:1, duration:.6, ease:"power2.inOut"});
        animateIn(words, {y:180}, {y:0, duration:.55, ease:"power3.out"}, t0+.55);
      }
    } else if (style === "news_clip") {
      const paper = el("article", "id2-news", null, d);
      graphic(paper); const year = String(s.date || "").match(/(?:1\d{3}|20\d{2})/);
      el("div", "id2-mast", "TIN TỨC" + (year ? " · " + year[0] : ""), paper);
      title(paper, s.name || s.k); if (s.desc) el("div", "id2-news-deck", text(s.desc), paper);
      const columns = el("div", "id2-news-columns", null, paper);
      if (meta) image(columns, "id2-news-photo"); appearRows(columns, "id2-news-row");
      animateIn(paper, {y:-300, rotation:-8, opacity:0}, {y:0, rotation:-2, opacity:1, duration:.7, ease:"bounce.out"});
      tl.fromTo(paper, {scale:1}, {scale:1.06, duration:Math.max(.3,t1-t0), ease:"none", immediateRender:false}, t0);
    } else if (style === "telegram") {
      const paper = el("div", "id2-telegram-paper", null, d), strip = el("div", "id2-telegram-strip", null, paper);
      graphic(paper); el("div", "id2-telegram-stamp", "ĐIỆN TÍN", paper);
      const lines = [s.name || s.k, s.desc].filter(Boolean).map((v, i) => ({v, at:t0+.35+i*.35}));
      rows.forEach((r,i) => lines.push({v:rowText(r), at:rowAt(r,i)}));
      // Lead 11/11: dòng dài tách thành nhiều dòng ≤ 44 ký tự (font mono nowrap tràn khỏi băng giấy); "STOP" chỉ ở dòng cuối.
      const wrapMono = (str, max = 44) => { const out = []; let cur = ""; for (const w of str.split(/\s+/)) { if (cur && [...(cur + " " + w)].length > max) { out.push(cur); cur = w; } else cur = cur ? cur + " " + w : w; } if (cur) out.push(cur); return out; };
      lines.forEach(({v,at}) => { const parts = wrapMono(String(v).toLocaleUpperCase("vi-VN") + " STOP"); let t = at;
        parts.forEach(p => { const line = el("div", "id2-telegram-line", text(p), strip); const n = [...p].length, dur = Math.max(.3, n*.035);
          animateIn(line, {clipPath:"inset(0 100% 0 0)"}, {clipPath:"inset(0 0% 0 0)", duration:dur, ease:`steps(${Math.max(1,n)})`}, t); t += dur; }); });
      animateIn(strip, {x:-1100, rotation:-4}, {x:0, rotation:-4, duration:.65, ease:"power3.out"});
    } else if (style === "polaroid") {
      const photo = el("figure", "id2-polaroid", null, d), im = image(photo, "id2-polaroid-image");
      title(photo, s.name || s.k, "id2-caption"); if (s.desc) el("figcaption", "id2-caption-sub", text(s.desc), photo);
      animateIn(photo, {y:-500, rotation:12, opacity:0}, {y:0, rotation:-3, opacity:1, duration:.7, ease:"bounce.out"});
      if (im) animateIn(im, {filter:"grayscale(1)"}, {filter:"grayscale(0)", duration:1.3, ease:"none"}, t0+.7);
    } else if (style === "edict_scroll") {
      const scroll = el("div", "id2-scroll", null, d), sheet = el("div", "id2-scroll-sheet", null, scroll); graphic(sheet);
      title(sheet, s.name || s.k); if (s.desc) el("div", "id2-scroll-desc", text(s.desc), sheet); appearRows(sheet, "id2-scroll-row");
      const seal = el("div", "id2-seal", "印", sheet), left = el("div", "id2-rod id2-rod-left", null, scroll), right = el("div", "id2-rod id2-rod-right", null, scroll);
      animateIn(sheet, {clipPath:"inset(0 50% 0 50%)"}, {clipPath:"inset(0 0% 0 0%)", duration:.9, ease:"power2.inOut"});
      animateIn(left, {x:580}, {x:0, duration:.9, ease:"power2.inOut"}); animateIn(right, {x:-580}, {x:0, duration:.9, ease:"power2.inOut"});
      animateIn(seal, {scale:2.2, opacity:0, rotation:-10}, {scale:1, opacity:.85, rotation:-10, duration:.18, ease:"power4.in"}, t0+1);
      tl.to(seal, {x:4, duration:.04, repeat:3, yoyo:true}, t0+1.18);
    } else if (style === "receipt") {
      const receipt = el("div", "id2-receipt", null, d), inner = el("div", "id2-receipt-inner", null, receipt);
      title(inner, s.name || s.k); if (s.desc) el("div", "id2-receipt-desc", text(s.desc), inner);
      rows.forEach((r,i) => { const isTotal = typeof r === "object" && r !== null && (r.total === true || /\btổng\b/iu.test(String(r.k || "")));
        const line = el("div", "id2-receipt-row" + (isTotal ? " total" : ""), null, inner);
        if (typeof r === "string") el("span", "id2-receipt-value", text(r), line);
        else { r = r || {}; el("span", "id2-receipt-key", text(r.k), line); el("span", "id2-receipt-value", text(r.v || r.text), line); }
        animateIn(line, {clipPath:"inset(0 0 100% 0)", opacity:0}, {clipPath:"inset(0 0 0% 0)", opacity:1, duration:.35, ease:"none"}, rowAt(r,i)); });
      animateIn(receipt, {scaleY:0}, {scaleY:1, transformOrigin:"top center", duration:.85, ease:"power1.out"});
    } else if (style === "index_card") {
      const card = el("div", "id3-index", null, d);
      title(card, s.name || s.k); if (s.desc) el("div", "id3-text", text(s.desc), card);
      appearRows(card, "id3-index-row"); el("div", "id3-holes", "●　　　　　●　　　　　●", card);
      animateIn(card, {y:520, opacity:0}, {y:0, opacity:1, duration:.7, ease:"power3.out"});
    } else if (style === "fingerprint") {
      const card = el("div", "id3-fingerprint", null, d); graphic(card);
      const info = el("div", "id3-fingerprint-info", null, card); title(info, s.name || s.k);
      if (s.desc) el("div", "id3-text", text(s.desc), info); appearRows(info, "id3-row");
      const grid = el("div", "id3-finger-grid", null, card);
      for (let i=0; i<5; i++) {
        const cell=el("div", "id3-finger-cell", null, grid), svg=sv("svg", {viewBox:"0 0 120 150"}, cell);
        for (let j=0; j<7; j++) sv("path", {d:`M ${20+j*5} 135 C ${10+j*4} ${30+j*4}, ${110-j*4} ${30+j*4}, ${100-j*5} 135`, fill:"none", stroke:"#252525", "stroke-width":2}, svg);
        animateIn(cell, {opacity:0, scale:1.25}, {opacity:1, scale:1, duration:.25}, t0+.15+i*.22);
      }
      animateIn(info, {opacity:0}, {opacity:1, duration:.4}, t0+1.35);
    } else if (style === "passport") {
      const card=el("div", "id3-passport", null, d); graphic(card);
      const guilloche=sv("svg", {class:"id3-guilloche", viewBox:"0 0 500 500"}, card);
      for(let i=0;i<12;i++) sv("ellipse", {cx:250,cy:250,rx:210,ry:75,transform:`rotate(${i*15} 250 250)`,fill:"none",stroke:"#8a6f4a","stroke-width":1},guilloche);
      const photo=el("div", "id3-pass-photo", null, card); if(meta) image(photo, "id3-pass-image"); else el("div", "id3-pass-placeholder", "ẢNH", photo);
      const info=el("div", "id3-pass-info", null, card); el("div", "id3-overline", "GIẤY THÔNG HÀNH", info); title(info,s.name||s.k); if(s.desc) el("div","id3-text",text(s.desc),info); appearRows(info,"id3-row");
      const stamp=el("div","id3-pass-stamp", "XUẤT NHẬP CẢNH<br/>"+text(s.date||""),card);
      animateIn(card,{rotationY:-85,opacity:0},{rotationY:0,opacity:1,transformPerspective:1600,transformOrigin:"left center",duration:.8});
      animateIn(stamp,{scale:2,opacity:0,rotation:-18},{scale:1,opacity:.8,rotation:-18,duration:.18},t0+1);
    } else if (style === "verdict") {
      const paper=el("div","id3-verdict",null,d); graphic(paper); el("div","id3-verdict-heading","TÒA ÁN · BẢN ÁN",paper); title(paper,s.name||s.k); if(s.desc) el("div","id3-text",text(s.desc),paper); appearRows(paper,"id3-row");
      const stamp=el("div","id3-verdict-stamp","ĐÃ TUYÊN",paper);
      animateIn(paper,{opacity:0,y:40},{opacity:1,y:0,duration:.45}); animateIn(stamp,{opacity:0,scale:2,rotation:-8},{opacity:.9,scale:1,rotation:-8,duration:.18},t0+1.3); tl.to(stamp,{x:5,duration:.04,repeat:3,yoyo:true},t0+1.48);
    } else if (style === "wanted") {
      const poster=el("div","id3-wanted",null,d); graphic(poster); el("div","id3-wanted-heading","TRUY NÃ",poster);
      const photo=el("div","id3-wanted-photo",null,poster); if(meta) image(photo,"id3-pass-image"); else el("div","id3-pass-placeholder","ẢNH",photo);
      title(poster,s.name||s.k); if(s.desc) el("div","id3-text",text(s.desc),poster); if(s.reward) el("div","id3-row", "TIỀN THƯỞNG: " + text(s.reward),poster); appearRows(poster,"id3-row");
      ["tl","tr","bl","br"].forEach((pos,i)=>{const nail=el("div","id3-nail "+pos,"●",poster); animateIn(nail,{y:-250,opacity:0},{y:0,opacity:1,duration:.25,ease:"bounce.out"},t0+i*.12);});
      animateIn(poster,{y:-90,opacity:0},{y:0,opacity:1,duration:.35});
    } else if (style === "envelope") {
      const wrap=el("div","id3-envelope",null,d), letter=el("div","id3-letter",null,wrap); graphic(wrap); title(letter,s.name||s.k); if(s.desc) el("div","id3-text",text(s.desc),letter); appearRows(letter,"id3-row");
      const front=el("div","id3-envelope-front",null,wrap), flap=el("div","id3-flap",null,wrap);
      const wax=sv("svg",{class:"id3-wax",viewBox:"0 0 100 100"},front); sv("path",{d:"M50 3 L61 9 73 7 80 18 92 23 91 36 98 49 91 61 92 73 80 80 73 92 61 90 50 97 38 91 26 93 19 81 7 74 9 61 2 50 9 39 7 26 19 20 26 8 39 10 Z",fill:"#992d27",stroke:"#6e1d1a","stroke-width":4},wax); sv("circle",{cx:50,cy:50,r:25,fill:"none",stroke:"#e27d68","stroke-width":3},wax);
      // Lead 11/11: nắp đã lật thì nằm SAU thư (trước đây nắp che mất tiêu đề thư); mặt trước phong bì luôn trên cùng.
      letter.style.zIndex=2; front.style.zIndex=4; flap.style.zIndex=3; tl.set(flap,{zIndex:1},t0+.5);
      animateIn(flap,{rotationX:0},{rotationX:180,transformPerspective:1200,transformOrigin:"top center",duration:.6},t0+.2); animateIn(letter,{y:180},{y:-170,duration:.65},t0+.75);
    } else if (style === "seal_slip") {
      const wrap=el("div","id3-bamboo",null,d); graphic(wrap);
      for(let i=0;i<4;i++){const slat=el("div","id3-slat",null,wrap); el("div","id3-vertical",text([s.name||s.k,s.desc,...rows.map(rowText)][i]||""),slat); animateIn(slat,{x:(1.5-i)*130,opacity:0},{x:0,opacity:1,duration:.65},t0+i*.1);}
      const seal=el("div","id3-square-seal","印",wrap); animateIn(seal,{scale:2,opacity:0},{scale:1,opacity:.85,duration:.2},t0+1);
    } else if (style === "case_divider") {
      const card=el("div","id3-divider",null,d), tab=el("div","id3-tab","HỒ SƠ",card); el("div","id3-number",text(s.date||s.k||"01"),card); title(card,s.name||s.k); if(s.desc) el("div","id3-text",text(s.desc),card); appearRows(card,"id3-row");
      animateIn(card,{rotationY:85,opacity:0},{rotationY:0,opacity:1,transformPerspective:1400,transformOrigin:"left center",duration:.7}); animateIn(tab,{x:-150},{x:0,duration:.45},t0+.55);
    } else if (style === "terminal") {
      const term=el("div","id3-terminal",null,d); el("div","id3-term-bar","●  ●  ●",term);
      const lines=[{v:s.name||s.k,at:t0+.25},{v:s.desc,at:t0+.7},...rows.map((r,i)=>({v:rowText(r),at:rowAt(r,i)}))].filter(x=>x.v);
      lines.forEach(({v,at})=>{const line=el("div","id3-term-line",null,term); el("span","id3-prompt","&gt; ",line); [...String(v)].forEach((ch,i)=>{const c=el("span","id3-term-char",text(ch),line); animateIn(c,{opacity:0},{opacity:1,duration:.01},at+i*.035);});});
      const cursor=el("span","id3-term-cursor","█",term); animateIn(cursor,{opacity:0},{opacity:1,duration:.4,repeat:Math.max(0,Math.floor((t1-t0)/.4)-1),yoyo:true,ease:"none"},t0);
    } else if (style === "spec_sheet") {
      const board=el("div","id3-blueprint",null,d), grid=el("div","id3-blue-grid",null,board); title(board,s.name||s.k); if(s.desc) el("div","id3-text",text(s.desc),board);
      const svg=sv("svg",{class:"id3-dimensions",viewBox:"0 0 1000 400"},board); const path=sv("path",{d:"M120 60 L120 320 L810 320 M105 75 L120 60 L135 75 M795 305 L810 320 L795 335 M200 90 L700 90 L700 250 L200 250 Z",fill:"none",stroke:"#d5f4ff","stroke-width":4},svg); draw(path,t0+.4,1.2);
      const table=el("div","id3-spec-table",null,board); appearRows(table,"id3-spec-row"); animateIn(grid,{opacity:0},{opacity:1,duration:.5}); reveal(table,t0+1.5);
    } else if (style === "app_card") {
      const phone=el("div","id3-phone",null,d); el("div","id3-phone-notch","",phone); el("div","id3-overline","TỔNG QUAN",phone); title(phone,s.name||s.k); if(s.desc) el("div","id3-text",text(s.desc),phone);
      rows.forEach((r,i)=>{const bubble=el("div","id3-bubble"+(i%2?" right":""),text(rowText(r)),phone); animateIn(bubble,{scale:.8,opacity:0,y:20},{scale:1,opacity:1,y:0,duration:.35},rowAt(r,i));}); animateIn(phone,{y:500,opacity:0},{y:0,opacity:1,duration:.65});
    } else if (style === "slate") {
      const board=el("div","id3-slate",null,d), clapper=el("div","id3-clapper",null,board); const cols=el("div","id3-slate-cols",null,board);
      ["PHIM","ĐỜI THẬT"].forEach((label,i)=>{const col=el("div","id3-slate-col",null,cols); el("div","id3-slate-label",label,col); el("div","id3-text",text(i===0?(s.name||s.k):(s.desc||"")),col); rows.filter((_,j)=>j%2===i).forEach((r,j)=>{const line=el("div","id3-row",text(rowText(r)),col); reveal(line,rowAt(r,j));}); reveal(col,t0+.65+i*.25);});
      animateIn(clapper,{rotation:-24},{rotation:0,transformOrigin:"left bottom",duration:.35,ease:"power3.in"},t0+.15);
    } else if (style === "museum_label") {
      const wrap = el("div", "id2-museum", null, d), visual = el("div", "id2-museum-visual", null, wrap); image(visual, "id2-museum-image");
      const label = el("div", "id2-museum-label", null, wrap); el("div", "id2-museum-k", "HIỆN VẬT", label);
      title(label, s.name); if (s.date) el("div", "id2-museum-date", text(s.date), label); if (s.desc) el("div", "id2-museum-desc", text(s.desc), label); appearRows(label, "id2-museum-row");
      animateIn(visual, {opacity:0}, {opacity:1, duration:.55, ease:"none"});
      animateIn(label, {x:300, opacity:0}, {x:0, opacity:1, duration:.6, ease:"power3.out"}, t0+.5);
    }
    common(s, d);
  };
  const idcard = (s, d) => {
    const style = s.style, t0 = s.t0 || 0, t1 = s.t1 || t0 + 4;
    if (["lower_third", "callout", "news_clip", "telegram", "polaroid", "edict_scroll", "receipt", "museum_label", "index_card", "fingerprint", "passport", "verdict", "wanted", "envelope", "seal_slip", "case_divider", "terminal", "spec_sheet", "app_card", "slate"].includes(style)) return idcardV2(s, d);
    if (s.bg) bg(s, d, 0.62);
    else if ((style === "lower_third" || style === "callout") && s.img && C.imgs && C.imgs[s.img]) imgbg(s, d, s.img, 0.28);
    const card = el("div", "idcard id-" + style, null, d);
    if (s.img && C.imgs && C.imgs[s.img] && style !== "lower_third" && style !== "callout") {
      const im = el("img", "id-picture", null, card); im.src = C.imgs[s.img].src;
      if (s.pos) im.style.objectPosition = s.pos;
    }
    if (["news_clip", "telegram"].includes(style)) el("div", "id-graphic", "ĐỒ HỌA", card);
    if (["fingerprint", "seal_slip", "verdict", "edict_scroll", "passport", "envelope"].includes(style)) {
      const mark = el("div", "id-mark", null, card);
      tl.fromTo(mark, {opacity:0, scale:1.8, rotation:-12}, {opacity:.7, scale:1, rotation:-12, duration:.22, ease:"power3.in", immediateRender:false}, t0 + .65);
    }
    if (style === "callout") { const line = el("div", "id-leader", null, d); const f = Array.isArray(s.focus) ? s.focus : [0.5, 0.35];
      const fx = Number(f[0]), fy = Number(f[1]); line.style.left = px((fx <= 1 ? fx * W : fx)); line.style.top = px((fy <= 1 ? fy * H : fy));
      tl.fromTo(line, { scaleX: 0 }, { scaleX: 1, duration: .45, immediateRender: false }, t0); }
    const body = el("div", "id-body", null, card);
    if (style === "envelope") tl.fromTo(body, {y:140, opacity:0}, {y:0, opacity:1, duration:.65, ease:"power2.out", immediateRender:false}, t0 + .15);
    if (style === "edict_scroll") tl.fromTo(body, {clipPath:"inset(0 48% 0 48%)"}, {clipPath:"inset(0 0% 0 0%)", duration:.8, ease:"power2.inOut", immediateRender:false}, t0 + .1);
    if (style === "news_clip") tl.fromTo(body, {scale:.96}, {scale:1.02, duration:Math.max(.4,t1-t0-.5), ease:"none", immediateRender:false}, t0 + .2);
    const reveal = (node, at, index = 0) => tl.fromTo(node, { opacity: 0, y: 12, clipPath: "inset(0 100% 0 0)" },
      { opacity: 1, y: 0, clipPath: "inset(0 0% 0 0)", duration: style === "telegram" || style === "terminal" ? .65 : .3, ease: style === "telegram" || style === "terminal" ? "steps(18)" : "power2.out", immediateRender: false }, typeof at === "number" ? at : t0 + .2 + index * .3);
    if (s.k) { const k = el("div", "id-k", esc(s.k), body); reveal(k, t0 + .1); }
    if (s.name) { const n = el("div", "id-name", esc(s.name).replace(/\n/g, "<br/>"), body); n.style.fontSize = px(fsz(s.name, 76, 920, .62)); reveal(n, t0 + .2); }
    if (s.desc) { const desc = el("div", "id-desc", esc(s.desc), body); reveal(desc, t0 + .35); }
    if (s.date) { const date = el("div", "id-date", esc(s.date), body); reveal(date, t0 + .45); }
    const rows = Array.isArray(s.rows) ? s.rows : Array.isArray(s.items) ? s.items : [];
    rows.forEach((row, i) => { const r = row && typeof row === "object" ? row : { text: row };
      const text = [r.k, r.v ?? r.text].filter(x => x != null && x !== "").map(esc).join(" &nbsp; ");
      const e = el("div", "id-row", text, body); reveal(e, r.at, i + 2);
      if (style === "news_clip" && typeof r.at === "number") tl.to(body, {y:-Math.min(i * 12, 48), duration:.45, ease:"power2.inOut"}, r.at); });
    if (style === "terminal") { const cursor = el("span", "id-cursor", "", body);
      tl.fromTo(cursor, {opacity:0}, {opacity:1, duration:.4, repeat:Math.max(0,Math.floor((t1-t0)/.4)-1), yoyo:true, ease:"none", immediateRender:false}, t0); }
    const variants = [{x:-160,rotation:-4},{scale:.72,y:25},{y:140,rotation:2},{x:160,rotation:3},{y:-100,rotation:-7},{scale:1.18,rotation:5},{rotationX:55,y:120},{x:-100,rotation:-8},{scale:1.4,rotation:8},{y:180,scale:.85},{x:130,rotation:7},{rotationX:65,x:80},{y:-150,rotation:4},{scale:.85,y:80},{x:-200,y:-30},{x:120,scale:.95},{rotationX:35,scale:1.1},{y:-200,scale:.9},{x:180,rotation:-3}];
    const ix = ["lower_third","callout","news_clip","telegram","polaroid","index_card","fingerprint","passport","verdict","wanted","envelope","edict_scroll","seal_slip","museum_label","case_divider","terminal","spec_sheet","receipt","app_card"].indexOf(style);
    const from = variants[Math.max(0, ix) % variants.length];
    tl.fromTo(card, { ...from, opacity: 0 }, { x:0, y:0, rotation:0, rotationX:0, scale:1, opacity:1, duration:.55, ease:"power3.out", transformPerspective:1600, immediateRender:false }, t0);
    tl.to(card, { ...from, opacity:0, duration:.3, ease:"power2.in" }, Math.max(t0 + .6, t1 - .35));
    common(s, d);
  };
  B.file = (s, d) => {
    if (s.style && s.style !== "clip_file") return idcard(s, d);
    bg(s, d, 0.72);
    let fp;
    if (s.img) { fp = el("div", "fpic", null, d); const im = el("img", toneCls(s.tone || "bw"), null, fp); im.src = IM(s.img).src; if (s.pos) im.style.objectPosition = s.pos;
      el("div", "cap2", esc(s.cap || (s.name || "").replace("\n", " ")), fp);
      tl.fromTo(fp, { opacity: 0, x: -160, rotation: -8 }, { opacity: 1, x: 0, rotation: -3, duration: 0.5, ease: "power3.out", immediateRender: false }, s.t0); }
    const cd = el("div", "fcard", null, d); el("div", "clip", null, cd); if (!s.img) cd.style.left = px(460);
    el("div", "k", esc(s.k || "HỒ SƠ"), cd);
    const lines = (s.name || "").split("\n"), longest = lines.reduce((a, b) => (a.length > b.length ? a : b), "");
    const n = el("div", "n", lines.map(esc).join("<br/>"), cd); n.style.fontSize = px(fsz(longest, 100, 860, 0.58));
    if (s.desc) el("div", "d", esc(s.desc), cd);
    el("div", "ln", null, cd);
    if (s.style === "clip_file" && s.date) el("div", "d", esc(s.date), cd);
    (s.rows || (s.style === "clip_file" ? s.items : null) || []).forEach((r, i) => { r = r && typeof r === "object" ? r : {v:r};
      const e = el("div", "row", `<span>${esc(r.k ?? "")}</span><span>${rich(r.v ?? r.text ?? "")}</span>`, cd);
      tl.fromTo(e, { opacity: 0, x: -24 }, { opacity: 1, x: 0, duration: 0.28, immediateRender: false }, (typeof r.at === "number" ? r.at : s.t0 + .9 + .5 * i) - 0.05); });
    tl.fromTo(cd, { rotationX: 60, y: 260, opacity: 0, rotation: 4 }, { rotationX: 0, y: 0, opacity: 1, rotation: 1.5, duration: 0.55, ease: "power3.out", transformPerspective: 1600, immediateRender: false }, s.t0 + 0.12);
    tl.to([cd, fp].filter(Boolean), { scale: 1.03, duration: Math.max(0.2, s.t1 - s.t0 - 0.6), ease: "none" }, s.t0 + 0.6);
    if (s.style === "clip_file") tl.to([cd, fp].filter(Boolean), {opacity:0, y:70, rotation:3, duration:.3}, Math.max(s.t0+.6,s.t1-.35));
    common(s, d);
  };

  /* ---------- kinetic: chữ lớn xếp tầng, từng dòng đập vào theo lời ----------
     sfx: mỗi item.at -> thud nhẹ */
  const { BEAT, SLAM, beat } = makeBeat({ tl, el, esc, rnd });   // beat.js: thư viện hiệu ứng chữ dùng chung với casefile

  const kinetic = (items, d, align, maxW = 1650) => {
    const kw = (C.look && C.look.kw) || 1, sizes = items.map((q) => q.size || fsz(q.text, q.sm ? 56 : 130, maxW, q.serif ? 0.62 : 0.66 * kw)), total = sizes.reduce((a, b) => a + b * 1.32, 0);
    let y = Math.max(130, 470 - total / 2);
    items.forEach((q, k) => { const e = el("div", "kin" + (q.acc ? " acc" : "") + (q.serif ? " serif" : "") + (q.sm ? " sm" : "") + (align === "l" ? " l" : ""), esc(q.text), d);
      Object.assign(e.style, { fontSize: px(sizes[k]), top: px(y) }); y += sizes[k] * 1.32;   // 1.32: chừa chỗ dấu dưới (Ệ, Ộ) dòng trên + dấu chồng (Ề, Ế) dòng dưới
      beat(e, q); });
  };
  B.kinetic = (s, d) => {
    if (s.variant && s.variant !== "beat") { if (!KNV[s.variant]) throw new Error("kinetic variant lạ: " + s.variant); return KNV[s.variant](s, d); }
    bg(s, d, 0.62);
    const it = s.items.map((q) => ({ ...q })), f = it.reduce((a, q) => (q.at < a.at ? q : a), it[0]);
    if (f.at - s.t0 > 2.0) f.at = s.t0 + 0.5;   // dòng đầu đến muộn -> hiện sớm làm tiêu đề, tránh màn trống
    kinetic(it, d, s.align); common(s, d); };

  /* ---------- slam: một dòng chữ đập mạnh trên nền tư liệu tối ----------
     sfx: at -> boom (theo fx, xem sfx_long.py) */
  B.slam = (s, d) => {
    if (s.variant && s.variant !== "punch" && (!s.fx || s.fx === "punch")) { if (!SLV[s.variant]) throw new Error("slam variant lạ: " + s.variant); return SLV[s.variant](s, d); }
    bg(s, d, 0.6);
    const lines = s.text.split("\n"), fs = fsz(lines.reduce((a, b) => (a.length > b.length ? a : b)), 190, 1700, C.theme === "lab" ? 0.8 : 0.66);
    const sl = el("div", "slam", lines.map(esc).join("<br/>"), d); Object.assign(sl.style, { fontSize: px(fs), top: px(460 - fs * lines.length / 2), lineHeight: 1.02, color: s.white ? "#fff" : "" });
    if (s.fx && s.fx !== "punch" && SLAM[s.fx]) { SLAM[s.fx](sl, s, fs, lines);
      if (s.sub) { const sb = el("div", "dsub", esc(s.sub), d); sb.style.top = px(480 + fs * lines.length / 2 + 20); tl.to(sb, { opacity: 1, duration: 0.3 }, s.at + 0.3); }
      common(s, d); return; }
    if (s.at - s.t0 > 1.6) {   // cú đập đến muộn -> chữ hiện mờ trước (khỏi trống màn), rồi mới đập
      tl.fromTo(sl, { opacity: 0, scale: 1.04 }, { opacity: 0.16, scale: 1, duration: 0.6, immediateRender: false }, s.t0 + 0.2);
      tl.to(sl, { scale: 1.6, duration: 0.01 }, s.at - 0.14);
      tl.to(sl, { opacity: 1, scale: 1, duration: 0.18, ease: "power4.in" }, s.at - 0.13);
    } else tl.fromTo(sl, { opacity: 0, scale: 1.6 }, { opacity: 1, scale: 1, duration: 0.18, ease: "power4.in", immediateRender: false }, s.at - 0.13);
    if (s.sub) { const sb = el("div", "dsub", esc(s.sub), d); sb.style.top = px(480 + fs * lines.length / 2 + 20); tl.to(sb, { opacity: 1, duration: 0.3 }, s.at + 0.3); }
    tl.to("#stage", { x: 10, duration: 0.03, yoyo: true, repeat: 5 }, s.at + 0.05);
    common(s, d);
  };

  /* ---------- brand: logo kênh 2–3 giây, đặt ngay sau cold open (câu "Đây là hồ sơ X") ----------
     {sub: "HỒ SƠ · TAM GIÁC VÀNG", bg?}. Vạch đỏ mọc giữa màn, chữ tên kênh tách từ tâm ra, dòng hồ sơ gõ chữ.
     sfx (sfx_long): whoosh trước t0, âm hiệu 2 nốt + ngân chuông; nhạc nền được né trong cảnh này. */
  const BRAND = C.brand || "INTO THE KILLER’S MIND";
  /* nhận diện kênh theme "lab" (~3 s): quét sáng ngang, các nút mạng sáng lên, tên kênh GIẢI MÃ từ ký tự ngẫu nhiên
     (tất định: rnd có hạt), con trỏ nhấp nháy, dòng phụ gõ chữ. sfx_long: tick theo nhịp giải mã + âm hiệu điện tử. */
  const GLY = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789#%&@<>/";
  const labBrand = (s, d) => {
    el("div", "brbg", null, d);
    const t0 = s.t0, name = s.name || BRAND, wm = el("div", "lbwm", "", d), sub = el("div", "lbsub", "", d), txt = s.sub || "";
    const scan = el("div", "lbscan", null, d);
    tl.fromTo(scan, { top: 300, opacity: 0 }, { top: 780, opacity: 1, duration: 0.5, ease: "power2.inOut", immediateRender: false }, t0);
    tl.to(scan, { opacity: 0, duration: 0.15 }, t0 + 0.5);
    [[560, 380], [1360, 380], [520, 700], [1400, 700], [960, 330], [960, 760]].forEach(([x, y], k) => {
      const n = el("div", "lbnode", null, d); Object.assign(n.style, { left: px(x), top: px(y) });
      tl.fromTo(n, { opacity: 0, scale: 0 }, { opacity: 0.9, scale: 1, duration: 0.18, ease: "back.out(3)", immediateRender: false }, t0 + 0.1 + k * 0.06);
      tl.to(n, { opacity: 0, duration: 0.4 }, t0 + 1.4); });
    const chars = [...name], n = chars.length, steps = 16, t1 = t0 + 0.35, span = 0.95;
    tl.set(wm, { opacity: 1 }, t1);
    const word = (k) => chars.map((c, i) => (i < k || c === " " ? c : GLY[Math.floor(rnd() * GLY.length)])).join("");
    for (let k = 0; k <= steps; k++) {
      const done = Math.round(n * k / steps), w = word(done);
      tl.set(wm, { innerHTML: esc(w.slice(0, done)) + "<b>" + esc(w.slice(done)) + "</b>" + (k < steps ? '<i class="lbcur"></i>' : "") }, t1 + span * (k / steps));
    }
    const cur = '<i class="lbcur"></i>';
    for (let k = 0; k < 4; k++) tl.set(wm, { innerHTML: esc(name) + (k % 2 ? "" : cur) }, t1 + span + 0.2 + k * 0.22);
    tl.fromTo(wm, { scale: 1 }, { scale: 1.03, duration: Math.max(0.4, s.t1 - t1), ease: "none", immediateRender: false }, t1);
    const sc = [...txt], ss = Math.min(0.6, 0.035 * sc.length);
    for (let k = 1; k <= sc.length; k++) tl.set(sub, { textContent: sc.slice(0, k).join("") }, t1 + span + 0.1 + ss * (k / sc.length));
  };
  B.brand = (s, d) => {
    if (C.theme === "lab") return labBrand(s, d);
    if (s.bg) bg(s, d, 0.86); else el("div", "brbg", null, d);
    const t0 = s.t0, bar = el("div", "brbar", null, d), wm = el("div", "brwm", esc(s.name || BRAND), d);
    const sub = el("div", "brsub", "", d), rule = el("div", "brrule", null, d), txt = s.sub || "";
    tl.fromTo(bar, { scaleY: 0 }, { scaleY: 1, duration: 0.28, ease: "power3.out", immediateRender: false }, t0 + 0.02);
    tl.to(bar, { scaleX: 60, opacity: 0, duration: 0.35, ease: "power2.in" }, t0 + 0.32);
    tl.fromTo(wm, { opacity: 0, letterSpacing: "0.6em", clipPath: "inset(0 50% 0 50%)", filter: "blur(10px)" },
      { opacity: 1, letterSpacing: "0.14em", clipPath: "inset(0 0% 0 0%)", filter: "blur(0px)", duration: 0.7, ease: "expo.out", immediateRender: false }, t0 + 0.38);
    tl.fromTo(rule, { scaleX: 0 }, { scaleX: 1, duration: 0.45, ease: "power3.inOut", immediateRender: false }, t0 + 0.75);
    const chars = [...txt], span = Math.min(0.7, 0.04 * chars.length);
    for (let k = 1; k <= chars.length; k++) tl.set(sub, { textContent: chars.slice(0, k).join("") }, t0 + 0.95 + span * (k / chars.length));
    tl.to(wm, { scale: 1.035, duration: Math.max(0.3, s.t1 - t0 - 0.4), ease: "none" }, t0 + 0.4);
    if ($("#flick")) for (let k = 0; k < 10; k++) tl.set("#flick", { opacity: rnd() * 0.06 }, t0 + 0.38 + k / 12);
  };

  /* ---------- endcard: 20 giây cuối cho end screen của YouTube (gắn trong Studio) ----------
     Chừa ô video "XEM TIẾP" bên trái và ô tròn "ĐĂNG KÝ" bên phải đúng chỗ YouTube đặt phần tử; nền ảnh tư liệu tối dần. */
  B.endcard = (s, d) => {
    if (s.bg) bg(s, d, 0.88); else el("div", "brbg", null, d);
    const wm = el("div", "ecwm", esc(BRAND), d), sub = el("div", "ecsub", esc(s.sub || (C.theme === "lab" || C.theme === "chart" ? "VIDEO TIẾP THEO" : "HỒ SƠ TIẾP THEO")), d);
    const box = el("div", "ecbox", "<span>XEM TIẾP</span>", d), cir = el("div", "eccir", "<span>ĐĂNG KÝ</span>", d);
    const note = el("div", "ecnote", esc(s.note || (C.theme === "lab" || C.theme === "chart" ? "Cảm ơn bạn đã xem" : "Cảm ơn bạn đã xem hồ sơ này")), d);
    tl.fromTo(wm, { opacity: 0, y: -20 }, { opacity: 1, y: 0, duration: 0.6, ease: "power3.out", immediateRender: false }, s.t0 + 0.2);
    tl.fromTo(sub, { opacity: 0 }, { opacity: 1, duration: 0.5, immediateRender: false }, s.t0 + 0.5);
    tl.fromTo([box, cir], { opacity: 0, scale: 0.94 }, { opacity: 1, scale: 1, duration: 0.6, ease: "power3.out", stagger: 0.15, immediateRender: false }, s.t0 + 0.6);
    tl.fromTo(note, { opacity: 0 }, { opacity: 1, duration: 0.6, immediateRender: false }, s.t0 + 1.2);
  };

  /* ---------- question: câu hỏi lặng (sfx: tắt nền) ---------- */
  B.question = (s, d) => { if (s.variant && s.variant !== "plain") { if (!QV[s.variant]) throw new Error("question variant lạ: " + s.variant); return QV[s.variant](s, d); } bg(s, d, 0.75); const a = el("div", "ask", esc(s.text).replace(/\n/g, "<br/>"), d);
    a.style.fontSize = px(fsz(s.text.split("\n").reduce((x, y) => (x.length > y.length ? x : y)), 92, 1600, 0.5 * KWS));
    tl.fromTo(a, { opacity: 0, y: 20 }, { opacity: 1, y: 0, duration: 0.45, immediateRender: false }, s.t0 + 0.05); };

  /* ---------- counter: số đếm lớn + nhãn (+ ảnh in bên trái) ----------
     sfx: tick theo từng bước (tối đa 28) từ at tới until; until -> thud */
  const lblOf = (q) => q.lbl || (Number.isInteger(q.v) ? vn(q.v) : String(q.v).replace(".", ","));   // nhãn cột trống ("" từ scene_kit) -> hiện chính giá trị (Long Mixue: 17/24 cột không có số)
  const cpre = (s) => { const p = s.prefix || ""; return /\p{L}$/u.test(p) ? p + " " : p; };   // prefix chữ cần dấu cách: "KHOẢNG89 TRIỆU" (CK c13, 30/11/2026)
  /* Theme chart/lab có --paper TỐI: chữ/nét sáng lấy LITE; đạo cụ giấy thật (biên lai, bưu thiếp, bìa hồ sơ) gọi realPaper để có giấy kem, mực đậm (Long Bách Hoá Xanh 19/12/2026). */
  const DARKPAPER = !COLLAGE && (C.theme === "lab" || C.theme === "chart"), LITE = DARKPAPER ? "var(--ink)" : "var(--paper)";
  const realPaper = (n) => { if (DARKPAPER) [["--paper", "#efe4cb"], ["--ink", "#1b1714"], ["--red", C.theme === "lab" ? "#0e7490" : "#b45309"]].forEach(([k, v]) => n.style.setProperty(k, v)); return n; };
  const vn = (n) => String(Math.round(n)).replace(/\B(?=(\d{3})+(?!\d))/g, ".");
  /* ---------- counter: biến thể (s.variant) ----------
     "classic" (mặc định, Long cũ) = B.counter bên dưới, không đổi byte.
     flap = bảng điện tử lật chữ số | gauge = đồng hồ đo kim | receipt = số in trên biên lai.
     Cùng tham số (from,to,dec,suffix,prefix,year,img,imgAt,label,labelAt,sub,at,until); mọi chuyển động trên tl:
     MỘT tween tiến trình + onUpdate tính từ giá trị (tất định), không random/Date. Màu theo biến look (--red --paper --ink --gold). */
  const CTV = {};
  const ctFmt = (s) => { const dp = s.dec ?? Math.max(...[s.to, s.from || 0].map((n) => (String(n).split(".")[1] || "").length));
    return (n) => { const [a, b] = Number(n).toFixed(dp).split("."); return (s.year ? a : a.replace(/\B(?=(\d{3})+(?!\d))/g, ".")) + (b ? "," + b : ""); }; };
  // ảnh in bên trái (như classic); trả vùng còn lại cho số
  const ctImg = (s, d) => { if (!s.img) return { cx0: 0, cw: W };
    const m = IM(s.img), k = Math.min(600 / m.w, 640 / m.h), w = m.w * k, h = m.h * k;
    const pr = el("div", "print", null, d); Object.assign(pr.style, { left: px(140), top: px(470 - (h + 36) / 2), width: px(w + 36), height: px(h + 36) });
    const im = el("img", toneCls(s.tone || "bw"), null, pr); im.src = m.src; Object.assign(im.style, { left: px(18), top: px(18), width: px(w), height: px(h) });
    tl.fromTo(pr, { opacity: 0, y: 80, rotation: 6 }, { opacity: 1, y: 0, rotation: -2, duration: 0.45, ease: "power3.out", immediateRender: false }, s.imgAt ?? s.t0 + 0.1);
    return { cx0: w + 220, cw: W - (w + 220) - 60 }; };
  // nhãn + dòng phụ dưới số (giống classic); lbTop = đỉnh nhãn
  const ctTail = (s, d, cx0, cw, lbTop) => {
    if (s.label) { const lb = el("div", "countlbl", esc(s.label), d); Object.assign(lb.style, { top: px(lbTop), left: px(cx0), width: px(cw), right: "auto", fontSize: px(fsz(s.label, 44, cw - 60, 0.82)) });
      tl.set(lb, { opacity: 0 }, 0);
      tl.fromTo(lb, { opacity: 0, scale: 1.2 }, { opacity: 1, scale: 1, duration: 0.4, ease: "power3.out", immediateRender: false }, s.labelAt ?? s.until - 0.1); }
    if (s.sub) { const sb = el("div", "countsub", esc(s.sub.text), d); Object.assign(sb.style, { top: px(lbTop + 76), left: px(cx0), width: px(cw), right: "auto" }); tl.to(sb, { opacity: 1, duration: 0.3 }, s.sub.at); } };
  // tiến trình giá trị: số đáp sớm (~72% thời gian) như classic; upd(v, p) với p = 0..1
  const ctDrive = (s, st, upd) => { const from = s.from || 0, cd = Math.max(0.2, s.until - s.at), land = cd * 0.72;
    st.v = from; const pr = (v) => (s.to === from ? 1 : (v - from) / (s.to - from));
    tl.to(st, { v: s.to, duration: land, ease: "power3.out", onUpdate: () => upd(st.v, pr(st.v)) }, s.at);
    upd(from, s.to === from ? 1 : 0);
    return land; };

  // (a) bảng điện tử lật chữ số: mỗi chữ số một thẻ có đường gập giữa, thẻ rung lật khi giá trị đổi
  CTV.flap = (s, d) => { bg(s, d, 0.72);
    const fmt = ctFmt(s), { cx0, cw } = ctImg(s, d), core = fmt(s.to), n = core.length, pre = cpre(s), suf = s.suffix || "", sep = (ch) => ch === "." || ch === ",";
    const tot = (c) => { let w = 0; [...core].forEach((ch) => { w += (sep(ch) ? c * 0.34 : c) + 10; }); return w + (pre.length + suf.length) * c * 1.2 * 0.42 * 0.66 + 40; };
    let c = 230; while (c > 56 && tot(c) > cw - 200) c -= 4;
    const fs = c * 1.2, ch = c * 1.5, top = s.top ?? 360 - ch / 2 + 40;
    const row = abs("", "", d, { left: px(cx0), width: px(cw), top: px(top), display: "flex", justifyContent: "center", alignItems: "center", gap: "10px", opacity: 0 });
    const mkx = (txt) => abs("", esc(txt), row, { position: "relative", fontSize: px(fs * 0.42), fontWeight: 900, letterSpacing: ".06em", color: "var(--gold)", whiteSpace: "nowrap", margin: "0 8px" });
    if (pre) mkx(pre.trim());
    const cards = [...core].map((x) => { if (sep(x)) { const e = abs("", x, row, { position: "relative", width: px(c * 0.34), textAlign: "center", fontFamily: "var(--serif),serif", fontWeight: 900, fontSize: px(fs * 0.7), lineHeight: "1", color: "var(--red)", alignSelf: "flex-end", opacity: 0 }); return { sep: true, ch: x, e }; }
      const e = abs("", "", row, { position: "relative", width: px(c), height: px(ch), borderRadius: "12px", border: "2px solid rgba(239,228,203,.18)", boxSizing: "border-box", overflow: "hidden", background: "linear-gradient(180deg,#2a241e 0 49.4%,#0d0a08 50.6% 100%)", boxShadow: "0 22px 50px rgba(0,0,0,.65)" });
      const t = abs("", "", e, { left: "0", right: "0", top: "0", height: px(ch), lineHeight: px(ch), textAlign: "center", fontFamily: "'JetBrains Mono',monospace", fontWeight: 800, fontSize: px(fs), color: LITE });
      abs("", "", e, { left: "0", right: "0", top: px(ch / 2 - 2), height: "4px", background: "#000", opacity: 0.85 });
      [-1, 1].forEach((sd) => abs("", "", e, { [sd < 0 ? "left" : "right"]: "0", top: px(ch / 2 - 9), width: "8px", height: "18px", background: "#5c534a" }));
      return { sep: false, t, e }; });
    if (suf) mkx(suf.trim());
    const st = {}, upd = (v, p) => { const cur = fmt(v).padStart(n, " "), env = p < 1 ? Math.sqrt(1 - p) : 0;
      cards.forEach((q, i) => { const x = cur[i];
        if (q.sep) { q.e.style.opacity = x === q.ch ? 1 : 0; return; }
        const dig = /\d/.test(x); q.t.textContent = dig ? x : ""; q.e.style.opacity = dig ? 1 : 0.28;
        q.t.style.transform = `scaleY(${(1 - env * 0.5 * Math.abs(Math.sin(Math.PI * p * (16 + i * 3)))).toFixed(3)})`; }); };
    tl.set(row, { opacity: 0 }, 0);
    tl.fromTo(row, { opacity: 0, y: 24 }, { opacity: 1, y: 0, duration: 0.3, ease: EZ.softLand, immediateRender: false }, s.at - 0.2);
    const land = ctDrive(s, st, upd);
    tl.fromTo(row, { scale: 1.03 }, { scale: 1, duration: 0.3, ease: EZ.softLand, immediateRender: false }, s.at + land);
    ctTail(s, d, cx0, cw, top + ch + 34);
    common(s, d); };

  // (b) đồng hồ đo kim: mặt số 240 độ, vạch chia, cung đỏ + kim quay từ giá trị đầu tới đích, chạm đích dao nhẹ; số đọc lớn bên dưới
  CTV.gauge = (s, d) => { bg(s, d, 0.72);
    const fmt = ctFmt(s), { cx0, cw } = ctImg(s, d), from = s.from || 0, to = s.to, hi = Math.max(from, to, 1e-9);
    const e10 = Math.pow(10, Math.floor(Math.log10(hi * 1.05))), mm = hi * 1.05 / e10, nm = [1, 1.2, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10].find((x) => x >= mm - 1e-9), MAX = nm * e10;
    const R = Math.min(280, cw / 2 - 90), cx = cx0 + cw / 2, cy = 350, A0 = -120, SP = 240, pol = (a, r) => [cx + r * Math.sin(a * Math.PI / 180), cy - r * Math.cos(a * Math.PI / 180)];
    const svg = sv("svg", { class: "layer", viewBox: `0 0 ${W} ${H}` }, d), [x0, y0] = pol(A0, R), [x1, y1] = pol(A0 + SP, R), AD = `M${x0} ${y0} A${R} ${R} 0 1 1 ${x1} ${y1}`, L = R * SP * Math.PI / 180;
    sv("path", { d: `M${pol(A0, R + 40)[0]} ${pol(A0, R + 40)[1]} A${R + 40} ${R + 40} 0 1 1 ${pol(A0 + SP, R + 40)[0]} ${pol(A0 + SP, R + 40)[1]}`, fill: "none", stroke: "rgba(239,228,203,.16)", "stroke-width": 3 }, svg);
    sv("path", { d: AD, fill: "none", stroke: "rgba(239,228,203,.2)", "stroke-width": 24, "stroke-linecap": "round" }, svg);
    const arc = sv("path", { d: AD, fill: "none", stroke: "var(--red)", "stroke-width": 24, "stroke-linecap": "round", "stroke-dasharray": L, "stroke-dashoffset": L }, svg);
    for (let i = 0; i <= 40; i++) { const big = i % 5 === 0, [ax, ay] = pol(A0 + SP * i / 40, R - 34), [bx, by] = pol(A0 + SP * i / 40, R - (big ? 76 : 56));
      sv("line", { x1: ax, y1: ay, x2: bx, y2: by, stroke: LITE, "stroke-width": big ? 6 : 3, opacity: big ? 0.9 : 0.5 }, svg); }
    const lab = (txt, a) => { const [lx, ly] = pol(a, R + 4), t = abs("", esc(txt), d, { left: px(lx - 150), width: "300px", top: px(ly + 24), textAlign: "center", fontFamily: "'JetBrains Mono',monospace", fontWeight: 700, fontSize: "30px", color: LITE, opacity: 0.75, whiteSpace: "nowrap" }); return t; };
    lab(fmt(0), A0); lab(fmt(MAX), A0 + SP);
    const ndl = sv("g", {}, svg); sv("line", { x1: cx, y1: cy + 28, x2: cx, y2: cy - R + 56, stroke: LITE, "stroke-width": 11, "stroke-linecap": "round" }, ndl);
    sv("circle", { cx, cy, r: 26, fill: "var(--red)", stroke: LITE, "stroke-width": 6 }, svg);
    const str = cpre(s) + fmt(to) + (s.suffix || ""), fs = fsz(str, 150, cw - 100, /[MWmw]/.test(str) ? 0.7 : 0.6), rtop = cy + R * 0.5 + 125;
    const ro = abs("count", esc(cpre(s) + fmt(from) + (s.suffix || "")), d, { left: px(cx0), width: px(cw), top: px(rtop), fontSize: px(fs), right: "auto" });
    const st = { k: 0 }, ang = (v) => A0 + SP * Math.max(0, Math.min(1, v / MAX));
    const render = (v) => { const a = ang(v) + st.k * Math.sin(st.k * Math.PI * 6) * 5;
      ndl.setAttribute("transform", `rotate(${a.toFixed(2)} ${cx} ${cy})`); arc.setAttribute("stroke-dashoffset", (L * (1 - (ang(v) - A0) / SP)).toFixed(2));
      ro.textContent = cpre(s) + fmt(v) + (s.suffix || ""); };
    tl.set(svg, { opacity: 0 }, 0); tl.set(ro, { opacity: 0 }, 0);
    tl.fromTo([svg, ro], { opacity: 0 }, { opacity: 1, duration: 0.3, immediateRender: false }, s.at - 0.2);
    const land = ctDrive(s, st, (v) => render(v));
    tl.fromTo(st, { k: 1 }, { k: 0, duration: 0.6, ease: "none", immediateRender: false, onUpdate: () => render(st.v) }, s.at + land);
    ctTail(s, d, cx0, cw, rtop + fs * 1.06 + 30);
    common(s, d); };

  // (c) số in trên biên lai: giấy cắt răng cưa trượt từ khe ra, số in kiểu chữ máy, gạch đỏ chạy theo tiến trình, nhãn in dưới số
  CTV.receipt = (s, d) => { bg(s, d, 0.72);
    const fmt = ctFmt(s), { cx0, cw } = ctImg(s, d), str = cpre(s) + fmt(s.to) + (s.suffix || ""), pw = Math.min(cw - 140, 1380), fs = fsz(str, 220, pw - 140, 0.64);
    const lbh = s.label ? 100 : 0, sbh = s.sub ? 70 : 0, ph = Math.round(110 + fs * 1.05 + 34 + lbh + sbh + 120), top = Math.max(40, Math.round((H - ph) / 2 - 10)), zz = 24, pts = [];
    for (let i = 0; i * zz <= pw + zz; i++) pts.push(`${Math.min(pw, i * zz)}px ${i % 2 ? 0 : 14}px`);
    for (let i = Math.ceil(pw / zz); i >= 0; i--) pts.push(`${Math.min(pw, i * zz)}px ${ph - (i % 2 ? 0 : 14)}px`);
    const shadow = abs("", "", d, { left: px(cx0 + (cw - pw) / 2 + 8), top: px(top + 22), width: px(pw), height: px(ph), background: "rgba(0,0,0,.55)", filter: "blur(22px)", transform: "rotate(-1.2deg)", opacity: 0 });
    const paper = abs("", "", d, { left: px(cx0 + (cw - pw) / 2), top: px(top), width: px(pw), height: px(ph), background: "var(--paper)", clipPath: `polygon(${pts.join(",")})`, color: "var(--ink)", transform: "rotate(-1.2deg)", opacity: 0 }); realPaper(paper);
    abs("", "", paper, { left: "40px", right: "40px", top: "50px", borderTop: "5px dashed rgba(27,23,20,.35)" });
    const num = abs("", esc(cpre(s) + fmt(s.from || 0) + (s.suffix || "")), paper, { left: "30px", right: "30px", top: px(78), textAlign: "center", fontFamily: "'JetBrains Mono',monospace", fontWeight: 800, fontSize: px(fs), lineHeight: "1.05", whiteSpace: "nowrap", color: "var(--ink)", textShadow: "1px 1px 0 rgba(27,23,20,.3), 0 0 2px rgba(27,23,20,.45)" });
    const ulTop = 78 + fs * 1.05 + 12, ul = abs("", "", paper, { left: "60px", right: "60px", top: px(ulTop), height: "10px", background: "var(--red)", transformOrigin: "0 50%", transform: "scaleX(0)" });
    abs("", "", paper, { left: "40px", right: "40px", top: px(ulTop + 30), borderTop: "5px dashed rgba(27,23,20,.35)" });
    let ly = ulTop + 52, lb = null, sb = null;
    if (s.label) { lb = abs("", esc(s.label), paper, { left: "40px", right: "40px", top: px(ly), textAlign: "center", fontFamily: "'JetBrains Mono',monospace", fontWeight: 800, letterSpacing: ".16em", fontSize: px(fsz(s.label, 46, pw - 120, 0.9)), color: "var(--ink)", opacity: 0 }); ly += 74; }
    if (s.sub) sb = abs("", esc(s.sub.text), paper, { left: "40px", right: "40px", top: px(ly), textAlign: "center", fontFamily: "'JetBrains Mono',monospace", fontWeight: 700, letterSpacing: ".12em", fontSize: "28px", color: "#4a4238", opacity: 0 });
    abs("", "", paper, { left: "60px", right: "60px", bottom: "44px", height: "46px", background: "repeating-linear-gradient(90deg,#1b1714 0 4px,transparent 4px 8px,#1b1714 8px 9px,transparent 9px 15px,#1b1714 15px 19px,transparent 19px 22px)", opacity: 0.8 });
    const st = {}, upd = (v, p) => { num.textContent = cpre(s) + fmt(v) + (s.suffix || ""); ul.style.transform = `scaleX(${Math.max(0, Math.min(1, p)).toFixed(3)})`; };
    tl.set([paper, shadow], { opacity: 0 }, 0);
    tl.fromTo(paper, { opacity: 0, y: -120 }, { opacity: 1, y: 0, duration: 0.45, ease: "power3.out", immediateRender: false }, s.at - 0.3);
    tl.fromTo(shadow, { opacity: 0 }, { opacity: 1, duration: 0.45, immediateRender: false }, s.at - 0.3);
    const land = ctDrive(s, st, upd);
    tl.fromTo(paper, { scale: 1.015 }, { scale: 1, duration: 0.3, ease: EZ.softLand, immediateRender: false }, s.at + land);
    if (lb) tl.fromTo(lb, { opacity: 0, y: 10 }, { opacity: 1, y: 0, duration: 0.35, ease: "power3.out", immediateRender: false }, s.labelAt ?? s.until - 0.1);
    if (sb) tl.to(sb, { opacity: 1, duration: 0.3 }, s.sub.at);
    common(s, d); };

  B.counter = (s, d) => {
    if (s.variant && s.variant !== "classic") { if (!CTV[s.variant]) throw new Error("counter variant lạ: " + s.variant); return CTV[s.variant](s, d); }
    bg(s, d, 0.72);
    // Số thập phân (vd. "to": 3.6): giữ đúng số chữ số sau dấu phẩy của from/to. Trước 12/10/2026 mọi số bị làm tròn,
    // "3,6 TỶ" hiện thành "4 TỶ" trong khi lời đọc nói "ba tỷ sáu".
    const dp = s.dec ?? Math.max(...[s.to, s.from || 0].map((n) => (String(n).split(".")[1] || "").length));
    const vn = (n) => { const [a, b] = Number(n).toFixed(dp).split("."); return (s.year ? a : a.replace(/\B(?=(\d{3})+(?!\d))/g, ".")) + (b ? "," + b : ""); };   // "year": true -> 1996, không chấm nghìn (26/10/2026: Short Turing hiện "1.996")
    let cx0 = 0, cw = W;
    if (s.img) { const m = IM(s.img), k = Math.min(600 / m.w, 640 / m.h), w = m.w * k, h = m.h * k;
      const pr = el("div", "print", null, d); Object.assign(pr.style, { left: px(140), top: px(470 - (h + 36) / 2), width: px(w + 36), height: px(h + 36) });
      const im = el("img", toneCls(s.tone || "bw"), null, pr); im.src = m.src; Object.assign(im.style, { left: px(18), top: px(18), width: px(w), height: px(h) });
      tl.fromTo(pr, { opacity: 0, y: 80, rotation: 6 }, { opacity: 1, y: 0, rotation: -2, duration: 0.45, ease: "power3.out", immediateRender: false }, s.imgAt ?? s.t0 + 0.1);
      cx0 = w + 220; cw = W - cx0 - 60; }
    const str = cpre(s) + vn(s.to) + (s.suffix || ""), fs = fsz(str, 260, cw - 80, /[MWmw]/.test(str) ? 0.7 : 0.6);
    const ct = el("div", "count", esc(cpre(s) + vn(s.from || 0) + (s.suffix || "")), d); Object.assign(ct.style, { fontSize: px(fs), top: px(s.top ?? 360 - fs / 2 + 40), left: px(cx0), width: px(cw), right: "auto" });
    const top = (s.top ?? 360 - fs / 2 + 40) + fs * 1.06 + 34, o = { v: s.from || 0 };
    tl.fromTo(ct, { opacity: 0, y: 24 }, { opacity: 1, y: 0, duration: 0.3, ease: EZ.softLand, immediateRender: false }, s.at - 0.2);
    // số đáp sớm (~72% thời gian) rồi nhích nhẹ, không bò tới tận lúc đọc xong và không đứng im: lớn dần 0.92 -> 1, chạm đích thì nảy nhẹ, sau đó trôi chậm
    const cd = Math.max(0.2, s.until - s.at), land = cd * 0.72, tEnd = Math.max(s.at + cd + 0.4, s.t1 ?? 0);
    tl.fromTo(ct, { scale: 0.92 }, { scale: 1, duration: land, ease: "power2.out", immediateRender: false }, s.at);
    tl.fromTo(ct, { scale: 1 }, { scale: 1.04, duration: 0.12, ease: "power2.out", immediateRender: false }, s.at + land);
    tl.fromTo(ct, { scale: 1.04 }, { scale: 1, duration: 0.3, ease: EZ.softLand, immediateRender: false }, s.at + land + 0.12);
    tl.fromTo(ct, { scale: 1 }, { scale: 1.025, duration: Math.max(0.3, tEnd - (s.at + land + 0.42)), ease: "none", immediateRender: false }, s.at + land + 0.42);
    tl.to(o, { v: s.to, duration: land, ease: "power3.out", onUpdate: () => { ct.textContent = cpre(s) + vn(o.v) + (s.suffix || ""); } }, s.at);
    if (s.label) { const lb = el("div", "countlbl", esc(s.label), d); Object.assign(lb.style, { top: px(top), left: px(cx0), width: px(cw), right: "auto", fontSize: px(fsz(s.label, 44, cw - 60, 0.82)) });
      tl.fromTo(lb, { opacity: 0, scale: 1.2 }, { opacity: 1, scale: 1, duration: 0.4, ease: "power3.out", immediateRender: false }, s.labelAt ?? s.until - 0.1); }
    if (s.sub) { const sb = el("div", "countsub", esc(s.sub.text), d); Object.assign(sb.style, { top: px(top + 76), left: px(cx0), width: px(cw), right: "auto" }); tl.to(sb, { opacity: 1, duration: 0.3 }, s.sub.at); }
    common(s, d);
  };

  /* ---------- bars: biểu đồ cột mọc lên theo lời ----------
     sfx: mỗi item.at -> tông lên ngắn + thud nhẹ lúc chạm */
  B.bars = (s, d) => {
    if (s.variant && s.variant !== "columns" && !(s.variant === "versus" && s.items.length !== 2)) { if (!BRV[s.variant]) throw new Error("bars variant lạ: " + s.variant); return BRV[s.variant](s, d); }
    bg(s, d, 0.8);
    const ch = el("div", "bch", null, d); if (s.title) el("div", "t", esc(s.title), ch); if (s.unit) el("div", "u", esc(s.unit), ch);
    el("div", "base", null, ch);
    const n = s.items.length, cw = 1620, slot = cw / n, bw = Math.min(170, slot * 0.56), mx = s.max || Math.max(...s.items.map((q) => q.v)), hmax = 470;
    s.items.forEach((q, k) => { const x = slot * k + slot / 2, h = Math.max(4, hmax * q.v / mx);
      const b = el("div", "bb" + (q.acc ? " acc" : ""), null, ch); Object.assign(b.style, { left: px(x - bw / 2), width: px(bw), height: px(h) });
      const v = el("div", "bv2", esc(lblOf(q)), ch); Object.assign(v.style, { left: px(x - 150), width: "300px", bottom: px(63 + h + 10) });
      const kk = el("div", "bk", esc(q.k), ch); Object.assign(kk.style, { left: px(x - 150), width: "300px" });
      tl.to(kk, { opacity: 1, duration: 0.2 }, s.t0 + 0.1 + k * 0.05);
      tl.to(b, { scaleY: 1, duration: 0.5, ease: "power3.out" }, q.at);
      tl.fromTo(v, { opacity: 0, y: 20 }, { opacity: 1, y: 0, duration: 0.3, ease: "power3.out", immediateRender: false }, q.at + 0.35);
      if (q.acc) {   // cột chốt: nhấn MỘT lần khi chạm đỉnh (nhãn nảy nhẹ + cột sáng lên rồi về)
        tl.fromTo(v, { scale: 1 }, { scale: 1.14, duration: 0.14, ease: "power2.out", immediateRender: false }, q.at + 0.5);
        tl.fromTo(v, { scale: 1.14 }, { scale: 1, duration: 0.4, ease: EZ.softLand, immediateRender: false }, q.at + 0.64);
        tl.fromTo(b, { filter: "brightness(1)" }, { filter: "brightness(1.3)", duration: 0.14, ease: "power2.out", immediateRender: false }, q.at + 0.5);
        tl.fromTo(b, { filter: "brightness(1.3)" }, { filter: "brightness(1)", duration: 0.5, ease: "power2.inOut", immediateRender: false }, q.at + 0.64); } });
    tl.fromTo(ch, { opacity: 0, y: 24 }, { opacity: 1, y: 0, duration: 0.3, ease: EZ.softLand, immediateRender: false }, s.t0);
    tl.fromTo(ch, { scale: 1 }, { scale: 1.025, duration: Math.max(0.5, s.t1 - s.t0 - 0.3), ease: "none", immediateRender: false }, s.t0 + 0.3);   // không đứng im khi giữ biểu đồ
    // Retro 5 (14/10/2026): "label" của bars từng là thẻ .lower góc dưới trái, đè lên nhãn trục. Giờ là một dòng chú thích ngay dưới tiêu đề.
    if (s.label && typeof s.label === "object") { const txt = [s.label.k, s.label.v, s.label.s].filter(Boolean).join(" · ");
      const cap = el("div", "mono", esc(txt), ch); Object.assign(cap.style, { position: "absolute", left: "0", top: "-4px", fontSize: px(fsz(txt, 22, 1600, 0.74)), letterSpacing: ".14em", color: "var(--dim)", whiteSpace: "nowrap", opacity: 0 });
      tl.to(cap, { opacity: 1, duration: 0.3 }, s.label.at ?? s.t0 + 0.4); }
    else common(s, d);
  };

  /* ---------- myth / source / units: ý từ skill shorts-studio (vietneu-tts feat/shorts-studio, 14/10/2026), viết lại cho 16:9 ----------
     myth  : {mythLab?, myth, truthLab?, truth, strikeAt, truthAt}  -- gạch chéo ngộ nhận, sự thật đến sau (đúng MỘT nhịp tĩnh trước sự thật)
     source: {source, ref, snippet ("… [[cụm sáng]] …"), hlAt, seal?, sealAt}  -- thẻ dẫn nguồn TRƯỚC phán định
     units : {title, total, cols?, lit (số ô sáng), litAt, unitLabel}  -- "k trên N" bằng lưới ô
     sfx: strikeAt -> scratch; truthAt/sealAt -> thud; litAt -> tick */
  const abs = (cls, html, d, st) => { const e = el("div", cls, html, d); Object.assign(e.style, { position: "absolute" }, st); return e; };
  /* ---------- question / slam / source: biến thể (s.variant) ----------
     "plain" (question), "punch" (slam), "card" (source) = bản cũ, mặc định của Long legacy, không đổi byte (B.<type> bên dưới).
     question: search (gõ vào ô tìm kiếm có con trỏ) | dossier (phiếu thẩm vấn, ô câu hỏi đóng dấu) | ghost (chữ đè nền ảnh mờ, "?" đỏ nét lớn)
     slam    : ink (con dấu đóng xuống giấy, lún mực) | news (tít báo cắt thô) | banner (băng đỏ trượt vào, chữ đập lên).
               s.fx ghi tay khác "punch" -> luôn dùng SLAM[fx] cũ.
     source  : scan (trang quét, thanh sáng lia tới dòng trích) | circle (bút đỏ khoanh đoạn trích) | redact (bôi đen quanh, đoạn trích lộ ra)
     Cùng dữ liệu với bản cũ ({text} / {text, at, sub} / {source, ref, snippet, hlAt, seal, sealAt}); màu theo biến look (--red/--paper/--ink/--dim).
     Mọi chuyển động trên tl; không random/Date. sfx: slam at -> boom; source sealAt -> thud (giữ nguyên mốc). */
  const QV = {}, SLV = {}, SRV = {};
  const onRed = () => { const h = (C.look && C.look.vars && C.look.vars["--red"]) || "#e2402d", n = parseInt(h.slice(1), 16);
    return (0.2126 * (n >> 16 & 255) + 0.7152 * (n >> 8 & 255) + 0.0722 * (n & 255)) / 255 > 0.62 ? "#1b1714" : "#fff"; };   // chữ trên nền --red: tối nếu look sáng (sulfur)
  const REDINK = "color-mix(in srgb, var(--red) 60%, #000)", PENINK = "color-mix(in srgb, var(--red) 82%, #000)";   // mực dấu / bút trên giấy sáng
  const qLines = (text, maxLen) => { const raw = String(text).trim(); let ls = raw.split("\n").map((x) => x.trim()).filter(Boolean);
    if (ls.length === 1 && raw.length > maxLen) { let cut = -1; for (let i = 1; i < raw.length; i++) if (raw[i] === " " && (cut < 0 || Math.abs(i - raw.length / 2) < Math.abs(cut - raw.length / 2))) cut = i;
      if (cut > 0) ls = [raw.slice(0, cut), raw.slice(cut + 1)]; }
    return ls; };
  const longest = (ls) => ls.reduce((a, b) => (a.length > b.length ? a : b), "");
  const QCUR = '<i style="display:inline-block;width:.075em;height:.95em;margin-left:.07em;vertical-align:-.1em;background:var(--red)"></i>';
  const qType = (node, text, t, span) => { const ch = [...String(text).normalize("NFC")], n = ch.length, html = (k) => esc(ch.slice(0, k).join("")).replace(/\n/g, "<br/>");
    for (let k = 1; k <= n; k++) tl.set(node, { innerHTML: html(k) + QCUR }, t + span * k / n);
    for (let j = 0; j < 8; j++) tl.set(node, { innerHTML: html(n) + (j % 2 ? "" : QCUR) }, t + span + 0.12 + j * 0.4);
    tl.set(node, { innerHTML: html(n) + QCUR }, t + span + 0.12 + 8 * 0.4); };
  const MAG = (c, w) => `<svg viewBox="0 0 24 24" width="${w}" height="${w}" fill="none" stroke="${c}" stroke-width="2.6" stroke-linecap="round"><circle cx="10" cy="10" r="6.5"/><path d="M15 15l6 6"/></svg>`;
  const roughDef = () => { if (!$("#qssrough")) { const sw = el("div", "", '<svg width="0" height="0" style="position:absolute"><filter id="qssrough" x="-6%" y="-10%" width="112%" height="120%"><feTurbulence type="fractalNoise" baseFrequency="0.035 0.05" numOctaves="2" seed="4" result="n"/><feDisplacementMap in="SourceGraphic" in2="n" scale="7"/></filter></svg>', ROOT); sw.style.position = "absolute"; } };

  // question (a) search: câu hỏi gõ vào ô tìm kiếm, con trỏ nhấp nháy, nút kính lúp bật khi gõ xong
  QV.search = (s, d) => { bg(s, d, 0.8); const ls = qLines(s.text, 26), full = ls.join("\n"), fs = Math.min(88, fsz(longest(ls), 88, 1300, 0.58 * KWS)), lh = Math.round(fs * 1.22), BH = ls.length * lh + 76, BY = 500 - BH / 2;
    const lab = abs("mono", "TÌM KIẾM", d, { left: "170px", top: px(BY - 62), fontSize: "26px", letterSpacing: ".3em", color: "var(--dim)", opacity: 0 });
    const box = abs("", "", d, { left: "160px", width: "1600px", top: px(BY), height: px(BH), borderRadius: px(Math.min(BH / 2, 62)), background: "var(--paper)", boxShadow: "0 24px 70px rgba(0,0,0,.65), 0 0 0 3px rgba(255,255,255,.08)", opacity: 0 });
    abs("", MAG("#6b6254", 52), box, { left: "40px", top: px(BH / 2 - 26), width: "52px", height: "52px" });
    const txt = abs("", "", box, { left: "122px", right: "150px", top: "38px", fontSize: px(fs), lineHeight: px(lh), fontWeight: 700, color: "var(--ink)", whiteSpace: "nowrap", textAlign: "left" });
    const btn = abs("", MAG(onRed(), 50), box, { right: "24px", top: px(BH / 2 - 44), width: "88px", height: "88px", borderRadius: "50%", background: "var(--red)", display: "flex", alignItems: "center", justifyContent: "center" });
    tl.fromTo([lab, box], { opacity: 0, y: 30 }, { opacity: 1, y: 0, duration: 0.4, ease: "power3.out", immediateRender: false }, s.t0 + 0.05);
    const t = s.t0 + 0.5, span = Math.min(2.2, 0.055 * [...full].length, Math.max(0.6, s.t1 - s.t0 - 1.2));
    qType(txt, full, t, span);
    tl.fromTo(btn, { scale: 1 }, { scale: 1.16, duration: 0.16, yoyo: true, repeat: 1, ease: "power2.out", immediateRender: false }, t + span + 0.15);
    common(s, d); };

  // question (b) dossier: phiếu thẩm vấn, ô câu hỏi viền mực, dấu "CHƯA CÓ LỜI ĐÁP" đóng lên ô trả lời
  QV.dossier = (s, d) => { bg(s, d, 0.82); const ls = qLines(s.text, 30), fs = Math.min(96, fsz(longest(ls), 96, 1300, 0.6 * KWS)), lh = Math.round(fs * 1.2), QH = ls.length * lh + 70, CH = 150 + QH + 250, CY = Math.max(70, 515 - CH / 2);
    const card = abs("", "", d, { left: "200px", width: "1520px", top: px(CY), height: px(CH), borderRadius: "6px", background: "linear-gradient(180deg,#eadfc4,#ddcfa9)", boxShadow: "0 30px 90px rgba(0,0,0,.7)", opacity: 0 });
    abs("mono", "PHIẾU THẨM VẤN", card, { left: "56px", top: "34px", fontSize: "28px", letterSpacing: ".3em", color: "#5b5140", fontWeight: 700 });
    abs("mono", "CÂU HỎI", card, { right: "56px", top: "34px", fontSize: "28px", letterSpacing: ".3em", color: "#8f2a1c", fontWeight: 700 });
    abs("", "", card, { left: "56px", right: "56px", top: "84px", height: "4px", background: "#1b1714" });
    const qb = abs("", esc(ls.join("\n")).replace(/\n/g, "<br/>"), card, { left: "56px", right: "56px", top: "118px", height: px(QH), border: "5px solid #1b1714", boxSizing: "border-box", display: "flex", alignItems: "center", justifyContent: "center", textAlign: "center", fontWeight: 900, fontSize: px(fs), lineHeight: px(lh), color: "#1b1714", fontFamily: "var(--serif)", opacity: 0 });
    abs("mono", "TRẢ LỜI:", card, { left: "56px", top: px(118 + QH + 34), fontSize: "28px", letterSpacing: ".3em", color: "#5b5140", fontWeight: 700 });
    [0, 1, 2].forEach((k) => abs("", "", card, { left: "56px", right: "56px", top: px(118 + QH + 120 + k * 46), height: "4px", background: "rgba(27,23,20,.3)" }));
    const sm = el("div", "stamp ink", "CHƯA CÓ LỜI ĐÁP", card); Object.assign(sm.style, { left: px(760), top: px(118 + QH + 64), fontSize: "56px", padding: "6px 30px", color: "#b3261a", borderColor: "#b3261a", mixBlendMode: "multiply", borderWidth: "8px" });
    tl.fromTo(card, { opacity: 0, y: 50, rotation: -2.4 }, { opacity: 1, y: 0, rotation: -0.8, duration: 0.45, ease: "power3.out", immediateRender: false }, s.t0 + 0.05);
    tl.fromTo(qb, { opacity: 0, y: 18 }, { opacity: 1, y: 0, duration: 0.4, ease: "power3.out", immediateRender: false }, s.t0 + 0.35);
    stamp(sm, s.t0 + 1.0, -7);
    common(s, d); };

  // question (c) ghost: chữ đè lên nền ảnh bị làm mờ mạnh, dấu "?" nét đỏ rất lớn phía sau
  QV.ghost = (s, d) => { bg(s, d, 0.7); const ls = qLines(s.text, 32), fs = Math.min(124, fsz(longest(ls), 124, 1620, 0.6 * KWS)), lh = Math.round(fs * 1.16), TH = ls.length * lh;
    const bl = abs("", "", d, { left: "0", top: "0", width: "1920px", height: "1080px", backdropFilter: "blur(22px) saturate(.7)", WebkitBackdropFilter: "blur(22px) saturate(.7)", background: "rgba(6,5,5,.5)", opacity: 0 });
    const q = abs("", "?", d, { left: "0", width: "1920px", top: "40px", textAlign: "center", fontWeight: 900, fontSize: "1000px", lineHeight: "1000px", fontFamily: "var(--serif)", color: "color-mix(in srgb, var(--red) 18%, transparent)", WebkitTextStroke: "18px var(--red)", opacity: 0, transformOrigin: "50% 50%" });
    const a = abs("", esc(ls.join("\n")).replace(/\n/g, "<br/>"), d, { left: "60px", width: "1800px", top: px(540 - TH / 2), textAlign: "center", fontWeight: 900, fontSize: px(fs), lineHeight: px(lh), color: "#fff", textShadow: "0 4px 34px rgba(0,0,0,.95), 0 0 6px rgba(0,0,0,.8)", opacity: 0 });
    tl.fromTo(bl, { opacity: 0 }, { opacity: 1, duration: 0.5, immediateRender: false }, s.t0 + 0.02);
    tl.fromTo(q, { opacity: 0, scale: 1.3 }, { opacity: 0.9, scale: 1, duration: 0.8, ease: "power3.out", immediateRender: false }, s.t0 + 0.1);
    tl.fromTo(a, { opacity: 0, y: 26 }, { opacity: 1, y: 0, duration: 0.45, ease: "power3.out", immediateRender: false }, s.t0 + 0.35);
    common(s, d); };

  // question (d) guess (#901, ghi tay): câu hỏi + 2-4 lựa chọn + đếm nhịp thấy được; đáp án CHỈ lật ở answerAt (không có thì không lật).
  // sfx: mỗi nhịp đếm -> tick, answerAt -> thud
  const inkOnRed = () => { const h = getComputedStyle(ROOT).getPropertyValue("--red").trim(), n = parseInt(h.slice(1), 16);
    return h[0] === "#" && (0.2126 * (n >> 16 & 255) + 0.7152 * (n >> 8 & 255) + 0.0722 * (n & 255)) / 255 > 0.5 ? "#14110f" : "#fff"; };
  QV.guess = (s, d) => { bg(s, d, 0.84);
    const ls = qLines(s.text, 36), fs = Math.min(80, fsz(longest(ls), 80, 1600, 0.58 * KWS)), lh = Math.round(fs * 1.32), qy = 120;
    const q = abs("", ls.map(esc).join("<br/>"), d, { left: "100px", width: "1720px", top: px(qy), textAlign: "center", fontFamily: "var(--serif)", fontWeight: 900, fontSize: px(fs), lineHeight: px(lh), color: "#fff", textShadow: "0 4px 24px rgba(0,0,0,.9)", opacity: 0 });
    tl.fromTo(q, { opacity: 0, y: 24 }, { opacity: 1, y: 0, duration: 0.4, ease: "power3.out", immediateRender: false }, s.t0 + 0.05);
    const n = s.options.length, count = s.count ?? 3, at = s.answerAt, start = s.countAt ?? (at != null ? at - count : s.t0 + 1.2), step = at != null ? (at - start) / count : 1;
    const top = qy + ls.length * lh + 46, rowH = Math.min(132, Math.floor((900 - top - 26 * (n - 1)) / n)), ink = inkOnRed();
    s.options.forEach((text, i) => {
      const y = top + i * (rowH + 26), ofs = Math.min(60, Math.round(rowH * 0.46), fsz(text, 60, 1040, 0.6));
      const row = abs("", "", d, { left: "180px", top: px(y), width: "1300px", height: px(rowH), borderRadius: "14px", background: "rgba(14,13,14,.86)", boxShadow: "0 0 0 3px rgba(255,255,255,.3)", opacity: 0 });
      const hit = i === s.answer && at != null;
      const lit = hit ? abs("", "", row, { left: 0, top: 0, width: "100%", height: "100%", borderRadius: "14px", background: "var(--red)", opacity: 0 }) : null;
      const badge = abs("", "ABCD"[i], row, { left: "22px", top: px((rowH - 84) / 2), width: "84px", height: "84px", borderRadius: "50%", background: "var(--red)", color: ink, textAlign: "center", fontSize: "46px", fontWeight: 900, lineHeight: "84px" });
      const t = abs("", esc(text), row, { left: "140px", right: "110px", top: px((rowH - ofs * 1.4) / 2), fontSize: px(ofs), lineHeight: "1.4", fontWeight: 800, color: "#fff", whiteSpace: "nowrap" });
      tl.fromTo(row, { opacity: 0, x: -50 }, { opacity: 1, x: 0, duration: 0.3, ease: "power3.out", immediateRender: false }, s.t0 + 0.4 + i * 0.14);
      if (at == null) return;
      if (!hit) { tl.to(row, { opacity: 0.3, duration: 0.3 }, at); return; }
      tl.fromTo(lit, { opacity: 0 }, { opacity: 1, duration: 0.18, ease: "none", immediateRender: false }, at);
      tl.set(t, { color: ink }, at); tl.set(badge, { background: "#14110f", color: "#fff" }, at);
      tl.fromTo(row, { scale: 1 }, { scale: 1.05, duration: 0.3, ease: "back.out(3)", immediateRender: false }, at);
      const svg = sv("svg", { width: 90, height: 90, viewBox: "0 0 90 90" }, row); svg.style.cssText = `position:absolute;right:20px;top:${(rowH - 90) / 2}px`;
      const tick = sv("path", { d: "M14 48 Q28 58 37 70 Q52 38 78 20", stroke: ink, "stroke-width": 12, fill: "none", "stroke-linecap": "round", "stroke-linejoin": "round" }, svg);
      tl.set(tick, { opacity: 0 }, 0); tl.set(tick, { opacity: 1 }, at + 0.08); draw(tick, at + 0.08, 0.3);
    });
    // đồng hồ đếm nhịp: vòng cạn dần, số đổi theo nhịp, mỗi nhịp một chấm tắt
    const cy = top + (n * rowH + 26 * (n - 1)) / 2;
    const clock = abs("", "", d, { left: "1550px", top: px(cy - 130), width: "240px", height: "290px", opacity: 0 });
    const svg = sv("svg", { width: 240, height: 240 }, clock);
    sv("circle", { cx: 120, cy: 120, r: 100, fill: "rgba(14,13,14,.86)", stroke: "rgba(255,255,255,.22)", "stroke-width": 16 }, svg);
    const arc = sv("circle", { cx: 120, cy: 120, r: 100, fill: "none", stroke: "var(--red)", "stroke-width": 16, transform: "rotate(-90 120 120)", "stroke-dasharray": 2 * Math.PI * 100, "stroke-dashoffset": 0 }, svg);
    tl.fromTo(clock, { opacity: 0 }, { opacity: 1, duration: 0.25, immediateRender: false }, s.t0 + 0.6);
    tl.fromTo(arc, { strokeDashoffset: 0 }, { strokeDashoffset: 2 * Math.PI * 100, duration: count * step, ease: "none", immediateRender: false }, start);
    for (let k = 0; k < count; k++) {
      const num = abs("", String(count - k), clock, { left: 0, top: "52px", width: "240px", textAlign: "center", fontSize: "110px", lineHeight: "136px", fontWeight: 900, color: "#fff", opacity: k ? 0 : 1 });
      if (k) { tl.set(num, { opacity: 0 }, 0); tl.set(num, { opacity: 1 }, start + k * step); }
      tl.fromTo(num, { scale: 1.45 }, { scale: 1, duration: 0.28, ease: "power3.out", immediateRender: false }, start + k * step);
      tl.set(num, { opacity: 0 }, start + (k + 1) * step);
      const dot = abs("", "", clock, { left: px(120 - (count * 34 - 12) / 2 + k * 34), top: "260px", width: "22px", height: "22px", borderRadius: "50%", background: "var(--red)" });
      tl.set(dot, { opacity: 1 }, 0); tl.set(dot, { opacity: 0.22 }, start + (k + 1) * step);
    }
    const end = abs("", at != null ? "!" : "?", clock, { left: 0, top: "52px", width: "240px", textAlign: "center", fontSize: "110px", lineHeight: "136px", fontWeight: 900, color: "var(--red)", opacity: 0 });
    tl.set(end, { opacity: 0 }, 0); tl.set(end, { opacity: 1 }, start + count * step);
    common(s, d); };
  /* ---- hết guess ---- */


  const slSub = (s, d, y) => { if (s.sub) { const sb = el("div", "dsub", esc(s.sub), d); sb.style.top = px(y); tl.to(sb, { opacity: 1, duration: 0.3 }, s.at + 0.3); } };
  const slHit = (s) => Math.max(s.at - 0.13, s.t0 + 0.35);   // bắt đầu rơi; chạm lúc +0.18

  // slam (a) ink: chữ nện như con dấu đóng xuống tờ giấy: viền mực nhoè, giấy lún, mực loang
  SLV.ink = (s, d) => { bg(s, d, 0.6); roughDef(); const ls = qLines(s.text, 22), fs = Math.min(200, fsz(longest(ls), 200, 1420, 0.72)), lh = Math.round(fs * 1.04), PH = ls.length * lh + 56 + 190, PY = 470 - PH / 2 - (s.sub ? 26 : 0), st = slHit(s);
    const paper = abs("", "", d, { left: "140px", width: "1640px", top: px(PY), height: px(PH), borderRadius: "4px", background: "linear-gradient(180deg,#ece0c3,#dccfa8)", boxShadow: "0 30px 90px rgba(0,0,0,.7), inset 0 0 90px rgba(120,90,40,.22)", opacity: 0 });
    const mk = (blur) => { const wrap = abs("", "", paper, { left: "0", right: "0", top: "0", bottom: "0", display: "flex", alignItems: "center", justifyContent: "center" }), u = el("div", "", ls.map(esc).join("<br/>"), wrap); Object.assign(u.style, { position: "relative", border: `${Math.round(fs * 0.07)}px solid ${REDINK}`, padding: "10px 52px", fontSize: px(fs), lineHeight: px(lh), fontWeight: 900, letterSpacing: "-.01em", color: REDINK, textAlign: "center", whiteSpace: "nowrap", mixBlendMode: "multiply", filter: blur ? "blur(8px)" : "url(#qssrough)", opacity: 0, transformOrigin: "50% 50%" }); return u; };
    const bleed = mk(true), ink = mk(false);
    tl.fromTo(paper, { opacity: 0, y: 30, rotation: -2 }, { opacity: 1, y: 0, rotation: -1.2, duration: 0.3, ease: "power3.out", immediateRender: false }, s.t0 + 0.05);
    tl.fromTo(ink, { opacity: 0, scale: 2.3, rotation: -6 }, { opacity: 0.96, scale: 1, rotation: -1.5, duration: 0.18, ease: "power4.in", immediateRender: false }, st);
    tl.fromTo(bleed, { opacity: 0, scale: 1, rotation: -1.5 }, { opacity: 0.55, scale: 1.014, rotation: -1.5, duration: 0.35, ease: "power2.out", immediateRender: false }, st + 0.18);
    tl.to(ink, { scale: 0.972, duration: 0.07, ease: "power2.out" }, st + 0.18); tl.to(ink, { scale: 1, duration: 0.25, ease: "power2.out" }, st + 0.25);
    tl.to(paper, { y: 8, duration: 0.05, yoyo: true, repeat: 1 }, st + 0.17);
    tl.to("#stage", { x: 8, duration: 0.03, yoyo: true, repeat: 3 }, st + 0.18);
    slSub(s, d, PY + PH + 26); common(s, d); };

  // slam (b) news: tít báo cũ cắt thô, mỗi chữ một mảnh giấy cắt lệch, rơi lần lượt, mảnh cuối đỏ
  SLV.news = (s, d) => { bg(s, d, 0.6); const ls = qLines(s.text, 22).map((l) => l.trim().split(/\s+/)), nw = ls.reduce((a, l) => a + l.length, 0);
    const fs = Math.max(56, Math.min(150, Math.floor((1700 - longest(ls.map((l) => l.join(" "))).split(" ").length * 84) / (Math.max(...ls.map((l) => l.join(" ").length)) * 0.62)))), lh = Math.round(fs * 1.5), HH = ls.length * lh, st = slHit(s);
    const late = s.at - s.t0 > 1.6, tones = [["#eadfc4", "#1b1714"], ["#d4d1c6", "#1b1714"], ["#1b1714", "#eadfc4"], ["#f2ead2", "#1b1714"]];
    let k = 0, last = null;
    ls.forEach((ws, r) => { const row = abs("", "", d, { left: "0", width: "1920px", top: px(480 - HH / 2 + r * lh - (s.sub ? 20 : 0)), height: px(lh), display: "flex", justifyContent: "center", alignItems: "center", gap: "16px" });
      ws.forEach((w) => { const j = k++, last_ = j === nw - 1, [bgc, fg] = last_ ? ["var(--red)", onRed()] : tones[(j * 3 + r) % 4], h = Math.round(fs * 1.18);
        const chip = el("div", "", null, row); Object.assign(chip.style, { filter: "drop-shadow(0 8px 14px rgba(0,0,0,.65))", opacity: 0, transformOrigin: "50% 50%" });
        const pts = [[0, 4], [9, 0], [24, 3], [41, 0], [58, 4], [76, 1], [100, 3], [98, 36], [100, 66], [97, 100], [78, 96], [60, 100], [37, 97], [16, 100], [0, 96], [2, 62], [0, 30]].map(([x, y], i) => `${x + ((i * 7 + j * 5) % 3) - 1}% ${y + ((i * 11 + j * 3) % 3) - 1}%`).join(",");
        const inner = el("div", "", esc(w), chip); Object.assign(inner.style, { background: bgc, color: fg, fontFamily: "var(--serif)", fontWeight: 900, fontSize: px(fs), lineHeight: px(h), padding: `0 ${Math.round(fs * 0.28)}px`, whiteSpace: "nowrap", clipPath: `polygon(${pts})` });
        const rot = (((j * 37) % 9) - 4) * 0.9, dy = (((j * 53) % 7) - 3) * 5, t = st + j * 0.09;
        tl.set(chip, { rotation: rot, y: dy }, 0);
        if (late) tl.fromTo(chip, { opacity: 0 }, { opacity: 0.16, duration: 0.5, immediateRender: false }, s.t0 + 0.2);
        tl.fromTo(chip, { opacity: late ? 0.16 : 0, scale: 1.7, rotation: rot - 6, y: dy - 30 }, { opacity: 1, scale: 1, rotation: rot, y: dy, duration: 0.16, ease: "power4.in", immediateRender: false }, t);
        tl.to("#stage", { x: 6, duration: 0.03, yoyo: true, repeat: 1 }, t + 0.16); last = t; }); });
    slSub(s, d, 480 + HH / 2 + 30); common(s, d); };

  // slam (c) banner: băng đỏ nghiêng trượt từ trái vào, chữ đập lên băng như tin nóng
  SLV.banner = (s, d) => { bg(s, d, 0.6); const ls = qLines(s.text, 26), fs = Math.min(190, fsz(longest(ls), 190, 1640, 0.7)), lh = Math.round(fs * 1.06), BH = ls.length * lh + 90, BY = 470 - BH / 2 - (s.sub ? 20 : 0), st = slHit(s), fg = onRed();
    const grp = abs("", "", d, { left: "0", top: "0", width: "1920px", height: "1080px", transformOrigin: "50% 50%" }); tl.set(grp, { rotation: -2.4 }, 0);
    const band = abs("", "", grp, { left: "-140px", width: "2200px", top: px(BY), height: px(BH), background: "var(--red)", borderTop: "8px solid rgba(0,0,0,.55)", borderBottom: "8px solid rgba(0,0,0,.55)", boxSizing: "border-box", boxShadow: "0 24px 70px rgba(0,0,0,.7)", opacity: 0 });
    const tx = abs("", ls.map(esc).join("<br/>"), grp, { left: "0", width: "1920px", top: px(BY + 45), textAlign: "center", fontWeight: 900, fontSize: px(fs), lineHeight: px(lh), letterSpacing: "-.02em", whiteSpace: "nowrap", color: fg, textShadow: fg === "#fff" ? "0 4px 0 rgba(0,0,0,.45)" : "none", opacity: 0 });
    tl.fromTo(band, { opacity: 1, x: -2300 }, { opacity: 1, x: 0, duration: 0.22, ease: "power4.out", immediateRender: false }, Math.max(s.t0 + 0.1, st - 0.2));
    tl.fromTo(tx, { opacity: 0, scale: 1.6 }, { opacity: 1, scale: 1, duration: 0.18, ease: "power4.in", immediateRender: false }, st);
    tl.to("#stage", { x: 10, duration: 0.03, yoyo: true, repeat: 5 }, st + 0.18);
    slSub(s, d, BY + BH + 50); common(s, d); };

  // source: dựng thân văn bản; phần ngoài [[...]] vào outs, cụm [[...]] vào hls
  const srcBody = (s, host, st) => { const sn = el("div", "", null, host), outs = [], hls = []; Object.assign(sn.style, { position: "absolute" }, st);
    String(s.snippet || "").split(/\[\[|\]\]/).forEach((p, k) => { const sp = el("span", "", null, sn); sp.textContent = p; (k % 2 ? hls : outs).push(sp); });
    return { sn, outs, hls }; };
  const srcSeal = (s, d) => { if (s.seal !== false) { const se = abs("mono", esc(s.seal || "ĐÃ ĐỐI CHIẾU NGUỒN"), d, { right: "250px", top: "885px", padding: "10px 22px", border: "4px solid var(--red)", background: "rgba(8,6,6,.55)", color: "var(--red)", fontSize: "30px", fontWeight: 800, letterSpacing: ".14em", opacity: 0, whiteSpace: "nowrap" });
      tl.fromTo(se, { opacity: 0, scale: 1.8, rotation: -14 }, { opacity: 1, scale: 1, rotation: -6, duration: 0.22, ease: "power4.in", immediateRender: false }, Math.max(0, s.sealAt ?? s.t0 + 2.2)); } };
  const srcHead = (s, host, cs, cr) => { abs("mono", esc(s.source || ""), host, { left: "70px", top: "46px", fontSize: "26px", letterSpacing: ".18em", color: cs, whiteSpace: "nowrap", fontWeight: 700 });
    abs("", esc(s.ref || ""), host, { left: "70px", top: "88px", fontWeight: 900, fontSize: px(fsz(s.ref || " ", 64, 1360, 0.56 * KWS)), lineHeight: "1.1", color: cr, whiteSpace: "nowrap", fontFamily: "var(--serif)" });
    abs("", "", host, { left: "70px", right: "70px", top: "186px", height: "3px", background: "rgba(27,23,20,.55)" }); };
  const srcMark = (hl) => Object.assign(hl.style, { backgroundImage: "linear-gradient(var(--red), var(--red))", backgroundRepeat: "no-repeat", backgroundPosition: "0 100%", backgroundSize: "0% 22%", fontWeight: 800, color: "#17130f", position: "relative" });
  const srcSheet = (d, bgc, extra) => abs("", "", d, { left: "210px", width: "1500px", top: "150px", height: "700px", overflow: "hidden", borderRadius: "3px", background: bgc, boxShadow: "0 36px 100px rgba(0,0,0,.75), inset 0 0 80px rgba(80,70,50,.3)", opacity: 0, ...extra });
  const srcFake = (host, len) => { const y0 = 225 + Math.ceil(len * 30 / 1360) * 78 + 40; for (let i = 0; i < 4 && y0 + i * 34 < 650; i++) abs("", "", host, { left: "70px", width: px(1360 * (60 + ((i * 37) % 36)) / 100), top: px(y0 + i * 34), height: "12px", background: "rgba(35,32,27,.15)" }); };
  const srcIn = (s, sheet, rot) => tl.fromTo(sheet, { opacity: 0, y: 70, rotation: rot - 1.6 }, { opacity: 1, y: 0, rotation: rot, duration: 0.5, ease: "power3.out", immediateRender: false }, s.t0 + 0.05);
  const SNIP = { left: "70px", right: "70px", top: "225px", fontSize: "56px", lineHeight: "1.38", fontFamily: "var(--serif)", color: "#23201b" };

  // source (a) scan: trang sách quét, thanh sáng lia từ trên xuống dòng trích, chữ quanh mờ đi, dòng trích gạch đỏ
  SRV.scan = (s, d) => { bg(s, d, 0.84); const hlAt = Math.max(s.t0 + 0.9, s.hlAt ?? s.t0 + 1.4), sheet = srcSheet(d, "linear-gradient(180deg,#dcd6c3,#cec7b1)");
    abs("", "", sheet, { left: "0", top: "0", right: "0", bottom: "0", background: "repeating-linear-gradient(0deg,rgba(0,0,0,.045) 0 2px,transparent 2px 5px)", zIndex: 5, pointerEvents: "none" });
    srcHead(s, sheet, "#7a2a1f", "#17130f");
    const { outs, hls } = srcBody(s, sheet, SNIP); srcFake(sheet, String(s.snippet || "").length);
    hls.forEach(srcMark);
    const hl = hls[0];
    if (hl) { const bar = el("i", "", null, hl); Object.assign(bar.style, { position: "absolute", left: "-1600px", width: "3400px", top: "-.32em", height: "calc(100% + .64em)", background: "linear-gradient(180deg,rgba(255,226,140,0),rgba(255,226,140,.6) 22%,rgba(255,226,140,.6) 78%,rgba(255,226,140,0))", borderTop: "3px solid rgba(226,64,45,.55)", borderBottom: "3px solid rgba(226,64,45,.55)", boxShadow: "0 0 46px rgba(255,214,90,.7)", mixBlendMode: "multiply", pointerEvents: "none", opacity: 0 });
      const b0 = Math.max(s.t0 + 0.4, hlAt - 1.0);
      tl.fromTo(bar, { y: -1000, opacity: 0 }, { y: 0, opacity: 1, duration: Math.max(0.4, hlAt - b0), ease: "power2.inOut", immediateRender: false }, b0); }
    tl.to(outs, { opacity: 0.42, duration: 0.5 }, hlAt - 0.4);
    srcIn(s, sheet, -0.5);
    if (hls.length) tl.to(hls, { backgroundSize: "100% 22%", duration: 0.5, ease: "power2.out" }, hlAt);
    srcSeal(s, d); common(s, d); };

  // source (b) circle: giấy sáng, bút đỏ khoanh vòng quanh đoạn trích (vẽ dần), lề đỏ
  SRV.circle = (s, d) => { bg(s, d, 0.84); const hlAt = Math.max(s.t0 + 0.9, s.hlAt ?? s.t0 + 1.4), sheet = srcSheet(d, "linear-gradient(180deg,#f6f1e3,#ebe3cd)", { overflow: "visible" });
    abs("", "", sheet, { left: "34px", top: "0", width: "3px", height: "700px", background: "rgba(180,60,50,.45)" });
    srcHead(s, sheet, PENINK, "#17130f");
    const { hls } = srcBody(s, sheet, SNIP);
    hls.forEach((hl) => { Object.assign(hl.style, { fontWeight: 800, color: "#17130f", position: "relative", display: "block", width: "fit-content", maxWidth: "74%", margin: ".5em auto", padding: "0" });
      const svg = sv("svg", { viewBox: "0 0 200 60", preserveAspectRatio: "none" }, hl); Object.assign(svg.style, { position: "absolute", left: "-15%", top: "-26%", width: "130%", height: "152%", overflow: "visible", pointerEvents: "none" });
      [["M 104 5 C 160 1 198 12 196 31 C 194 51 140 58 92 57 C 32 56 4 45 5 28 C 6 10 52 4 116 7 C 150 9 178 15 186 22", 5.5], ["M 98 3 C 150 -1 196 10 194 30 C 192 52 138 59 88 58", 3]].forEach(([dd, w], i) => {
        const p = sv("path", { d: dd, pathLength: 1, fill: "none", stroke: PENINK, "stroke-width": w, "stroke-linecap": "round", "stroke-linejoin": "round" }, svg); p.style.strokeDasharray = "1 1"; p.style.strokeDashoffset = "1";
        tl.to(p, { strokeDashoffset: 0, duration: i ? 0.45 : 0.7, ease: "power2.inOut" }, hlAt + (i ? 0.6 : 0)); }); });
    srcIn(s, sheet, -0.5); srcSeal(s, d); common(s, d); };

  // source (c) redact: tờ đánh máy bôi đen, chỉ đoạn trích được gỡ băng đen lộ ra, băng "TRÍCH NGUYÊN VĂN" chéo góc
  SRV.redact = (s, d) => { bg(s, d, 0.84); const hlAt = Math.max(s.t0 + 0.9, s.hlAt ?? s.t0 + 1.4), sheet = srcSheet(d, "linear-gradient(180deg,#e9dfc6,#dccfa9)", { overflow: "visible" });
    srcHead(s, sheet, "#7a2a1f", "#17130f");
    const { outs, hls } = srcBody(s, sheet, { ...SNIP, fontFamily: "'JetBrains Mono',monospace", fontSize: "50px", lineHeight: "1.55" });
    const bar = { backgroundColor: "#14110e", color: "rgba(20,17,14,0)", borderRadius: "3px", boxDecorationBreak: "clone", WebkitBoxDecorationBreak: "clone", padding: "0 .12em" };
    outs.forEach((o) => Object.assign(o.style, bar)); hls.forEach((h) => { srcMark(h); Object.assign(h.style, bar, { color: "rgba(23,19,15,0)" }); });
    if (hls.length) tl.to(hls, { backgroundColor: "rgba(20,17,14,0)", color: "rgba(23,19,15,1)", duration: 0.35, ease: "power2.out" }, hlAt);
    if (hls.length) tl.to(hls, { backgroundSize: "100% 22%", duration: 0.5, ease: "power2.out" }, hlAt + 0.3);
    const tp = abs("mono", "TRÍCH NGUYÊN VĂN", sheet, { right: "-70px", top: "58px", width: "560px", textAlign: "center", padding: "12px 0", background: "var(--red)", color: onRed(), fontSize: "30px", fontWeight: 800, letterSpacing: ".22em", boxShadow: "0 10px 30px rgba(0,0,0,.45)", whiteSpace: "nowrap", opacity: 0 });
    srcIn(s, sheet, -0.5);
    tl.fromTo(tp, { opacity: 0, scale: 1.7, rotation: 3 }, { opacity: 0.96, scale: 1, rotation: 8, duration: 0.2, ease: "power4.in", immediateRender: false }, Math.max(s.t0 + 0.8, hlAt - 0.3));
    srcSeal(s, d); common(s, d); };

  /* ---------- myth: biến thể (s.variant) ----------
     "strike" (mặc định, Long cũ) = B.myth bên dưới, không đổi byte.
     split | stamp | tear | shatter: cùng dữ liệu {mythLab?, myth, truthLab?, truth, strikeAt, truthAt}. Mọi chuyển động trên tl; không random/Date.
     sfx: strikeAt -> scratch/thud; truthAt -> thud (giữ nguyên mốc) */
  const MYV = {};
  const myTimes = (s) => { const ts = Math.max(0, s.strikeAt ?? s.t0 + 1.5); return [ts, Math.max(ts + 0.5, s.truthAt ?? ts + 0.9)]; };
  const myIn = (s, d, nodes) => tl.fromTo(nodes, { opacity: 0, y: 30 }, { opacity: 1, y: 0, duration: 0.4, ease: "power3.out", immediateRender: false }, s.t0 + 0.05);
  // đường nứt zigzag dùng chung cho split/tear: toạ độ % của khối chữ, tất định theo chỉ số
  const myZig = (n, amp, mid) => Array.from({ length: n + 1 }, (_, k) => [k * 100 / n, mid + (k % 2 ? amp : -amp) * (1 + (k % 3) * 0.35)]);

  // (a) split: câu sai nứt ngang, hai nửa trượt lên/xuống, câu đúng hiện ở khe
  MYV.split = (s, d) => { bg(s, d, 0.84); const [ts, tt] = myTimes(s), BH = 170, TOP = 455;
    const ml = abs("mono", esc(s.mythLab || "NHIỀU NGƯỜI NGHĨ"), d, { left: "0", right: "0", top: "250px", textAlign: "center", fontSize: "30px", letterSpacing: ".2em", color: "var(--dim)", opacity: 0 });
    const fs = px(fsz(s.myth, 112, 1640, 0.62)), st = { left: "120px", width: "1680px", top: px(TOP), height: px(BH), lineHeight: px(BH), textAlign: "center", fontWeight: 900, whiteSpace: "nowrap", fontSize: fs, color: "#fff", opacity: 0 };
    const zg = myZig(9, 5, 50), up = zg.map(([x, y]) => `${x}% ${y}%`).join(","), dn = zg.slice().reverse().map(([x, y]) => `${x}% ${y}%`).join(",");
    const a = abs("", esc(s.myth), d, { ...st, clipPath: `polygon(0% 0%,100% 0%,${up.split(",").reverse().join(",")})` }), b = abs("", esc(s.myth), d, { ...st, clipPath: `polygon(${up},100% 100%,0% 100%)` });
    const slab = abs("", "", d, { left: "0", right: "0", top: px(TOP + BH / 2), height: "260px", marginTop: "-130px", background: "linear-gradient(90deg,rgba(6,5,5,0),rgba(6,5,5,.88) 12%,rgba(6,5,5,.88) 88%,rgba(6,5,5,0))", opacity: 0, transformOrigin: "50% 50%" });
    const crack = abs("", "", d, { left: "120px", width: "1680px", top: px(TOP + BH / 2 - 3), height: "6px", background: "var(--red)", boxShadow: "0 0 22px var(--red)", opacity: 0, transformOrigin: "50% 50%" });
    const tlb = abs("mono", esc(s.truthLab || "THẬT RA"), d, { left: "0", right: "0", top: px(TOP + BH / 2 - 118), textAlign: "center", fontSize: "30px", letterSpacing: ".2em", color: "var(--red)", opacity: 0 });
    const t = abs("", esc(s.truth), d, { left: "60px", width: "1800px", top: px(TOP), height: px(BH), lineHeight: px(BH), textAlign: "center", fontWeight: 900, whiteSpace: "nowrap", fontSize: px(fsz(s.truth, 128, 1700, 0.62)), color: "var(--red)", opacity: 0, transformOrigin: "50% 50%" });
    tl.fromTo(ml, { opacity: 0 }, { opacity: 1, duration: 0.3, immediateRender: false }, s.t0 + 0.05); myIn(s, d, [a, b]); tl.set([a, b], { opacity: 1 }, s.t0 + 0.05);
    tl.fromTo(crack, { opacity: 0, scaleX: 0 }, { opacity: 1, scaleX: 1, duration: 0.22, ease: "power4.out", immediateRender: false }, ts);
    tl.fromTo(a, { y: 0, rotation: 0 }, { y: -330, rotation: -1.6, duration: 0.45, ease: "power3.in", immediateRender: false }, ts + 0.3);
    tl.fromTo(b, { y: 0, rotation: 0 }, { y: 330, rotation: 1.6, duration: 0.45, ease: "power3.in", immediateRender: false }, ts + 0.3);
    tl.to([a, b], { opacity: 0.12, duration: 0.4 }, ts + 0.5);
    tl.fromTo(slab, { opacity: 0, scaleY: 0.1 }, { opacity: 1, scaleY: 1, duration: 0.35, ease: "power3.out", immediateRender: false }, ts + 0.3);
    tl.to(crack, { opacity: 0, duration: 0.2 }, ts + 0.5);
    tl.to(tlb, { opacity: 1, duration: 0.2 }, tt);
    tl.fromTo(t, { opacity: 0, scale: 1.18 }, { opacity: 1, scale: 1, duration: 0.5, ease: "expo.out", immediateRender: false }, tt);
    common(s, d); };

  // (b) stamp: con dấu SAI đóng lên tờ báo cũ, tờ giấy lật mặt sau ra câu đúng
  MYV.stamp = (s, d) => { bg(s, d, 0.84); const [ts, tt] = myTimes(s), PW = 1500, PH = 560;
    const host = abs("", "", d, { left: px(960 - PW / 2), top: "250px", width: px(PW), height: px(PH), perspective: "2000px" });
    const face = (back) => abs("", "", host, { left: "0", top: "0", width: px(PW), height: px(PH), borderRadius: "6px", boxShadow: "0 28px 70px rgba(0,0,0,.6)", overflow: "hidden", background: back ? "#e4d6b4" : "linear-gradient(180deg,#eadfc4,#ddcfa9)", backfaceVisibility: "hidden" });
    const f = face(false), g = face(true);
    [f, g].forEach((p) => { for (let k = 0; k < 3; k++) abs("", "", p, { left: px(70), right: px(70), top: px(380 + k * 40), height: "10px", background: "rgba(27,23,20,.16)" }); });
    abs("mono", "BẢN TIN CŨ", f, { left: "60px", top: "36px", fontSize: "26px", letterSpacing: ".3em", color: "#5b5140", fontWeight: 700 });
    abs("", "", f, { left: "60px", right: "60px", top: "84px", height: "4px", background: "#1b1714" });
    abs("mono", esc(s.mythLab || "NHIỀU NGƯỜI NGHĨ"), f, { left: "60px", top: "110px", fontSize: "28px", letterSpacing: ".2em", color: "#5b5140", fontWeight: 700 });
    abs("", esc(s.myth), f, { left: "50px", right: "50px", top: "160px", height: "210px", lineHeight: "210px", textAlign: "center", fontWeight: 900, whiteSpace: "nowrap", fontSize: px(fsz(s.myth, 100, 1380, 0.62)), color: "#1b1714" });
    abs("mono", esc(s.truthLab || "THẬT RA"), g, { left: "60px", top: "60px", fontSize: "30px", letterSpacing: ".2em", color: "#9c2a1c", fontWeight: 800 });
    abs("", "", g, { left: "60px", right: "60px", top: "112px", height: "4px", background: "#9c2a1c" });
    abs("", esc(s.truth), g, { left: "50px", right: "50px", top: "140px", height: "230px", lineHeight: "230px", textAlign: "center", fontWeight: 900, whiteSpace: "nowrap", fontSize: px(fsz(s.truth, 116, 1400, 0.62)), color: "#9c2a1c" });
    const sm = el("div", "stamp ink", "SAI", host); Object.assign(sm.style, { left: "960px", top: "290px", fontSize: "150px", padding: "6px 44px", color: "#b3261a", borderColor: "#b3261a", mixBlendMode: "multiply" });
    tl.fromTo(host, { opacity: 0, y: 40, rotation: -2.5 }, { opacity: 1, y: 0, rotation: -1, duration: 0.45, ease: "power3.out", immediateRender: false }, s.t0 + 0.05);
    tl.set(g, { opacity: 0 }, 0);
    stamp(sm, ts, -9);
    tl.fromTo(f, { rotationY: 0 }, { rotationY: 90, duration: 0.22, ease: "power2.in", immediateRender: false }, tt - 0.05);
    tl.fromTo(sm, { rotationY: 0 }, { rotationY: 90, duration: 0.22, ease: "power2.in", immediateRender: false }, tt - 0.05);
    tl.set(sm, { opacity: 0 }, tt + 0.17);
    tl.set(g, { opacity: 1 }, tt + 0.17);
    tl.fromTo(g, { rotationY: -90 }, { rotationY: 0, duration: 0.3, ease: "power2.out", immediateRender: false }, tt + 0.17);
    common(s, d); };

  // (c) tear: mảnh giấy câu sai bị xé đôi theo đường răng cưa, hai nửa văng ra, lộ câu đúng bên dưới
  MYV.tear = (s, d) => { bg(s, d, 0.84); const [ts, tt] = myTimes(s), PW = 1560, PH = 330, X = 960 - PW / 2, Y = 380;
    const ml = abs("mono", esc(s.mythLab || "NHIỀU NGƯỜI NGHĨ"), d, { left: "0", right: "0", top: "270px", textAlign: "center", fontSize: "30px", letterSpacing: ".2em", color: "var(--dim)", opacity: 0 });
    const under = abs("", "", d, { left: px(X), top: px(Y), width: px(PW), height: px(PH), background: "rgba(8,6,6,.9)", border: "4px solid var(--red)", boxSizing: "border-box", borderRadius: "6px", opacity: 0 });
    const tlb = abs("mono", esc(s.truthLab || "THẬT RA"), under, { left: "0", right: "0", top: "22px", textAlign: "center", fontSize: "28px", letterSpacing: ".2em", color: "var(--red)" });
    const t = abs("", esc(s.truth), under, { left: "20px", right: "20px", top: "62px", height: "230px", lineHeight: "230px", textAlign: "center", fontWeight: 900, whiteSpace: "nowrap", fontSize: px(fsz(s.truth, 120, 1500, 0.62)), color: "var(--red)", opacity: 0 });
    const zg = Array.from({ length: 9 }, (_, k) => [47 + (k % 2 ? 3.2 : -3.2) * (1 + (k % 3) * 0.3), k * 100 / 8]);   // đường xé dọc, x% theo y%
    const L = zg.map(([x, y]) => `${x}% ${y}%`).join(",");
    const piece = (clip) => { const p = abs("", "", d, { left: px(X), top: px(Y), width: px(PW), height: px(PH), clipPath: clip, background: "linear-gradient(180deg,#eadfc4,#d9caa2)", boxShadow: "0 18px 50px rgba(0,0,0,.55)", transformOrigin: "50% 50%" });
      abs("", esc(s.myth), p, { left: "30px", right: "30px", top: "0", height: px(PH), lineHeight: px(PH), textAlign: "center", fontWeight: 900, whiteSpace: "nowrap", fontSize: px(fsz(s.myth, 104, 1440, 0.62)), color: "#1b1714" }); return p; };
    const pa = piece(`polygon(0% 0%,${L},0% 100%)`), pb = piece(`polygon(${L},100% 100%,100% 0%)`);
    tl.fromTo(ml, { opacity: 0 }, { opacity: 1, duration: 0.3, immediateRender: false }, s.t0 + 0.05);
    myIn(s, d, [pa, pb]);
    tl.set(under, { opacity: 1 }, ts + 0.25);
    tl.fromTo(pa, { x: 0, y: 0, rotation: 0 }, { x: -60, y: 8, rotation: -2, duration: 0.18, ease: "power2.out", immediateRender: false }, ts);
    tl.fromTo(pb, { x: 0, y: 0, rotation: 0 }, { x: 60, y: -6, rotation: 2, duration: 0.18, ease: "power2.out", immediateRender: false }, ts);
    tl.to(pa, { x: -1250, y: 140, rotation: -14, opacity: 0, duration: 0.55, ease: "power3.in" }, ts + 0.22);
    tl.to(pb, { x: 1250, y: 120, rotation: 12, opacity: 0, duration: 0.55, ease: "power3.in" }, ts + 0.22);
    tl.fromTo(t, { opacity: 0, scale: 1.12 }, { opacity: 1, scale: 1, duration: 0.5, ease: "expo.out", immediateRender: false }, tt);
    common(s, d); };

  // (d) shatter: từng ký tự câu sai vỡ văng ra, rồi các ký tự câu đúng bay về ghép lại (vị trí xuất phát tính theo chỉ số)
  MYV.shatter = (s, d) => { bg(s, d, 0.84); const [ts, tt] = myTimes(s);
    const ml = abs("mono", esc(s.mythLab || "NHIỀU NGƯỜI NGHĨ"), d, { left: "0", right: "0", top: "260px", textAlign: "center", fontSize: "30px", letterSpacing: ".2em", color: "var(--dim)", opacity: 0 });
    const line = (txt, size, top, color) => { const row = abs("", "", d, { left: "60px", width: "1800px", top: px(top), textAlign: "center", fontWeight: 900, whiteSpace: "nowrap", fontSize: px(size), lineHeight: "1.3", color });
      return Array.from(String(txt).normalize("NFC")).map((ch) => { const c = el("span", "", ch === " " ? "&nbsp;" : esc(ch), row); c.style.display = "inline-block"; return c; }); };
    const ms = line(s.myth, fsz(s.myth, 112, 1640, 0.62), 400, "#fff"), tlb = abs("mono", esc(s.truthLab || "THẬT RA"), d, { left: "0", right: "0", top: "350px", textAlign: "center", fontSize: "30px", letterSpacing: ".2em", color: "var(--red)", opacity: 0 });
    const ts2 = line(s.truth, fsz(s.truth, 128, 1700, 0.62), 400, "var(--red)");
    const sc = (k, a, b) => ({ x: ((k * 53 + a) % 41 - 20) * 22, y: ((k * 29 + b) % 37 - 18) * 11, rotation: ((k * 17 + a) % 31 - 15) * 9 });
    tl.fromTo(ml, { opacity: 0 }, { opacity: 1, duration: 0.3, immediateRender: false }, s.t0 + 0.05);
    tl.fromTo(ms, { opacity: 0, y: 30 }, { opacity: 1, y: 0, duration: 0.4, ease: "power3.out", immediateRender: false }, s.t0 + 0.05);
    ms.forEach((c, k) => { const o = sc(k, 3, 5);
      tl.fromTo(c, { x: 0, y: 0, rotation: 0, opacity: 1 }, { x: o.x, y: o.y, rotation: o.rotation, opacity: 0, duration: 0.55, ease: "power2.out", immediateRender: false }, ts + (k % 7) * 0.025); });
    tl.set(ts2, { opacity: 0 }, 0);
    tl.to(tlb, { opacity: 1, duration: 0.2 }, tt);
    ts2.forEach((c, k) => { const o = sc(k, 11, 7);
      tl.fromTo(c, { x: o.x, y: o.y, rotation: o.rotation, opacity: 0 }, { x: 0, y: 0, rotation: 0, opacity: 1, duration: 0.55, ease: "power3.out", immediateRender: false }, tt + (k % 9) * 0.02); });
    common(s, d); };

  B.myth = (s, d) => {
    if (s.variant && s.variant !== "strike") { if (!MYV[s.variant]) throw new Error("myth variant lạ: " + s.variant); return MYV[s.variant](s, d); }
    bg(s, d, 0.84);
    const ml = abs("mono", esc(s.mythLab || "NHIỀU NGƯỜI NGHĨ"), d, { left: "160px", top: "200px", fontSize: "28px", letterSpacing: ".2em", color: "var(--dim)" });
    const m = abs("", esc(s.myth), d, { left: "160px", top: "250px", fontWeight: 900, whiteSpace: "nowrap", fontSize: px(fsz(s.myth, 104, 1560, 0.56)), color: "#fff" });
    const mk = (rot) => { const x = el("div", "", null, m); Object.assign(x.style, { position: "absolute", left: "-14px", right: "-14px", top: "50%", height: "10px", background: "var(--red)", transformOrigin: "0 50%", transform: `rotate(${rot}deg) scaleX(0)` }); return x; };
    const x1 = mk(-4), x2 = mk(4);
    const tlb = abs("mono", esc(s.truthLab || "THẬT RA"), d, { left: "160px", top: "560px", fontSize: "28px", letterSpacing: ".2em", color: "var(--red)", opacity: 0 });
    const t = abs("", esc(s.truth), d, { left: "160px", top: "610px", fontWeight: 900, whiteSpace: "nowrap", fontSize: px(fsz(s.truth, 132, 1600, 0.56)), color: "var(--red)", opacity: 0, transformOrigin: "0 50%" });
    tl.fromTo([ml, m], { opacity: 0, x: -60 }, { opacity: 1, x: 0, duration: 0.4, ease: "power3.out", immediateRender: false }, s.t0 + 0.05);
    const ts = Math.max(0, s.strikeAt ?? s.t0 + 1.5), tt = Math.max(ts + 0.5, s.truthAt ?? ts + 0.9);
    tl.fromTo(x1, { scaleX: 0, rotation: -4 }, { scaleX: 1, rotation: -4, duration: 0.3, ease: "power2.out", immediateRender: false }, ts);
    tl.fromTo(x2, { scaleX: 0, rotation: 4 }, { scaleX: 1, rotation: 4, duration: 0.3, ease: "power2.out", immediateRender: false }, ts + 0.15);
    tl.to(m, { opacity: 0.5, duration: 0.3 }, ts + 0.15);
    tl.to(tlb, { opacity: 1, duration: 0.2 }, tt);
    tl.fromTo(t, { opacity: 0, scale: 1.2 }, { opacity: 1, scale: 1, duration: 0.5, ease: "expo.out", immediateRender: false }, tt);
    common(s, d);
  };
  B.source = (s, d) => {
    if (s.variant && s.variant !== "card") { if (!SRV[s.variant]) throw new Error("source variant lạ: " + s.variant); return SRV[s.variant](s, d); }
    bg(s, d, 0.84);
    const card = abs("", null, d, { left: "260px", width: "1400px", top: "190px", padding: "50px 60px 56px", background: "rgba(12,20,34,.92)", border: "2px solid var(--red)", borderRadius: "10px", boxSizing: "border-box" });
    if (COLLAGE) card.classList.add("cj-card");
    const sr = el("div", "mono", esc(s.source || ""), card); Object.assign(sr.style, { fontSize: "26px", letterSpacing: ".18em", color: "var(--red)", whiteSpace: "nowrap" });
    const rf = el("div", "", esc(s.ref || ""), card); Object.assign(rf.style, { fontWeight: 900, fontSize: px(fsz(s.ref || " ", 72, 1260, 0.56)), lineHeight: 1.1, margin: "14px 0 24px", color: "#fff", whiteSpace: "nowrap" });
    const sn = el("div", "", null, card); Object.assign(sn.style, { fontSize: "44px", lineHeight: 1.36, color: "#e6edf7", fontStyle: "italic" });
    let hl = null;
    String(s.snippet || "").split(/\[\[|\]\]/).forEach((p, k) => { if (k % 2) { hl = el("span", "", esc(p), sn);
        Object.assign(hl.style, { backgroundImage: "linear-gradient(var(--red), var(--red))", backgroundRepeat: "no-repeat", backgroundPosition: "0 100%", backgroundSize: "0% 22%", fontStyle: "normal", fontWeight: 800, color: "#fff" }); }
      else sn.appendChild(document.createTextNode(p)); });
    tl.fromTo(card, { opacity: 0, y: 70 }, { opacity: 1, y: 0, duration: 0.5, ease: "power3.out", immediateRender: false }, s.t0 + 0.05);
    if (hl) tl.to(hl, { backgroundSize: "100% 22%", duration: 0.6, ease: "power2.out" }, Math.max(0, s.hlAt ?? s.t0 + 1.4));
    if (s.seal !== false) { const se = abs("mono", esc(s.seal || "ĐÃ ĐỐI CHIẾU NGUỒN"), d, { right: "280px", top: "820px", padding: "10px 22px", border: "4px solid var(--red)", color: "var(--red)", fontSize: "30px", fontWeight: 800, letterSpacing: ".14em", opacity: 0, whiteSpace: "nowrap" });
      tl.fromTo(se, { opacity: 0, scale: 1.8, rotation: -14 }, { opacity: 1, scale: 1, rotation: -6, duration: 0.22, ease: "power4.in", immediateRender: false }, Math.max(0, s.sealAt ?? s.t0 + 2.2)); }
    common(s, d);
  };
  B.units = (s, d) => {
    bg(s, d, 0.84);
    if (s.title) { const t = abs("", esc(s.title), d, { left: "120px", right: "120px", top: "110px", textAlign: "center", fontWeight: 900, whiteSpace: "nowrap", fontSize: px(fsz(s.title, 56, 1640, 0.58)), color: "#fff", opacity: 0 });
      tl.to(t, { opacity: 1, duration: 0.3 }, s.t0 + 0.02); }
    const n = s.total, cols = s.cols || Math.min(n, 10), rows = Math.ceil(n / cols), gap = 16, cw = Math.min(118, Math.floor((1500 - (cols - 1) * gap) / cols), Math.floor((560 - (rows - 1) * gap) / rows));
    const gw = cols * cw + (cols - 1) * gap, x0 = 960 - gw / 2, y0 = 250, lit = Math.min(n, s.lit || 0), at = Math.max(0, s.litAt ?? s.t0 + 0.8), step = Math.min(0.09, 1.2 / Math.max(1, lit));
    for (let k = 0; k < n; k++) { const c = abs("mono", "", d, { left: px(x0 + (k % cols) * (cw + gap)), top: px(y0 + Math.floor(k / cols) * (cw + gap)), width: px(cw), height: px(cw), border: "3px solid rgba(226,232,240,.55)", borderRadius: "8px", boxSizing: "border-box", opacity: 0 });
      tl.to(c, { opacity: 1, duration: 0.18 }, s.t0 + 0.08 + k * Math.min(0.02, 0.5 / n));
      if (k < lit) tl.to(c, { backgroundColor: "var(--red)", borderColor: "var(--red)", duration: 0.16 }, at + k * step); }
    const lb = abs("", `<b style="color:var(--red);font-family:'JetBrains Mono',monospace">${lit}</b> / ${n} ${esc(s.unitLabel || "")}`, d, { left: "120px", right: "120px", top: px(y0 + rows * (cw + gap) + 26), textAlign: "center", fontWeight: 900, fontSize: "60px", color: "#fff", opacity: 0, whiteSpace: "nowrap" });
    tl.to(lb, { opacity: 1, duration: 0.3 }, at + lit * step + 0.15);
    common(s, d);
  };

  /* ---------- timeline: biến thể (s.variant) ----------
     "rail" (mặc định, Long cũ) = B.timeline bên dưới, không đổi byte.
     circle | wave | vertical | film | calendar | zoom: cùng dữ liệu items[{year,text,at,color?}], title?. Mọi chuyển động trên tl; không random/Date.
     sfx: vẫn tick theo item.at */
  const TLV = {};
  const tlAcc = (q) => q.color || "var(--red)";
  const tlTitle = (s, d, top = 70) => { if (!s.title) return; top = Math.max(top, C.theme === "noir" ? 112 : 92);   // dưới dòng tên kênh (#hud tới ~80 px)
   
    const t = abs("", esc(s.title), d, { left: "120px", right: "120px", top: px(top), textAlign: "center", fontWeight: 900, whiteSpace: "nowrap", fontSize: px(fsz(s.title, 46, 1640, 0.58)), color: "#fff", opacity: 0 });
    tl.to(t, { opacity: 1, duration: 0.3 }, s.t0 + 0.02); };
  const tlSort = (s) => s.items.map((q, k) => ({ q, k, at: q.at })).sort((a, b) => a.at - b.at || a.k - b.k).map((o) => o.q);
  const tlNum = (y) => (/^\d{1,4}$/.test(String(y).trim()) ? parseInt(y, 10) : null);
  // đếm số từ năm a sang b: MỘT tween tiến trình + onUpdate (tất định); năm không phải số thì đổi chữ ở giữa
  const tlCount = (node, a, b, t, dur) => { const na = tlNum(a), nb = tlNum(b), p = { v: 0 };
    tl.fromTo(p, { v: 0 }, { v: 1, duration: dur, ease: "power2.inOut", immediateRender: false,
      onUpdate: () => { node.textContent = na != null && nb != null ? String(Math.round(na + (nb - na) * p.v)) : (p.v < 0.5 ? String(a) : String(b)); } }, t); };

  // (a) trục dọc: máy trượt xuống từng mốc; mốc hiện tại sáng, mốc cũ mờ
  TLV.vertical = (s, d) => { bg(s, d, 0.82); tlTitle(s, d, 50);
    const it = tlSort(s), n = it.length, GAP = 360, AX = 700, T = s.title ? 150 : 0, clip = abs("", "", d, { left: "0px", top: px(T), width: px(W), height: px(H - T), overflow: "hidden" }),
      col = abs("", "", clip, { left: "0px", top: px(-T), width: px(W), height: px(H) });
    if (T) clip.style.cssText += ";-webkit-mask-image:linear-gradient(to bottom,transparent 0,#000 110px);mask-image:linear-gradient(to bottom,transparent 0,#000 110px)";   // mốc cũ trôi lên mờ dần dưới tiêu đề, không đè chữ
    abs("", "", col, { left: px(AX - 3), top: "-4000px", width: "6px", height: px(8000 + n * GAP), background: "rgba(239,228,203,.3)" });
    it.forEach((q, k) => { const y = 540 + k * GAP, c = tlAcc(q), e = abs("", "", col, { left: "0px", top: px(y - 150), width: px(W), height: "300px", opacity: 0 });
      abs("", "", e, { left: px(AX - 22), top: "128px", width: "44px", height: "44px", borderRadius: "50%", background: c, boxShadow: `0 0 28px ${c}` });
      abs("", esc(q.year), e, { left: "60px", width: px(AX - 120), top: "60px", textAlign: "right", fontFamily: "var(--serif),serif", fontWeight: 900, fontSize: "120px", lineHeight: "1", color: c });
      abs("", rich(q.text || ""), e, { left: px(AX + 70), width: px(W - AX - 200), top: "50%", transform: "translateY(-50%)", fontSize: "50px", lineHeight: "1.25", color: "#fff", fontWeight: 600 });
      tl.fromTo(e, { opacity: 0, y: 40 }, { opacity: 1, y: 0, duration: 0.4, ease: "power3.out", immediateRender: false }, q.at - 0.1);
      if (k + 1 < n) tl.to(e, { opacity: 0.28, duration: 0.5, ease: "power2.out" }, it[k + 1].at - 0.1);
      if (k > 0) tl.fromTo(col, { y: -(k - 1) * GAP }, { y: -k * GAP, duration: 0.7, ease: "power2.inOut", immediateRender: false }, q.at - 0.45); });
    common(s, d); };

  // (b) dải phim: mỗi mốc một khung lớn trượt ngang, khung trước lùi ra
  TLV.film = (s, d) => { bg(s, d, 0.84); tlTitle(s, d, 50);
    const it = tlSort(s), n = it.length, FW = 1240, STEP = 1400, strip = abs("", "", d, { left: "0px", top: "0px", width: px(W), height: px(H) });
    const holes = "repeating-linear-gradient(90deg, transparent 0 18px, rgba(239,228,203,.8) 18px 46px, transparent 46px 74px)";
    it.forEach((q, k) => { const c = tlAcc(q), f = abs("", "", strip, { left: px(960 - FW / 2 + k * STEP), top: "170px", width: px(FW), height: "740px", background: "#0d0b0a", border: "6px solid rgba(239,228,203,.55)", borderRadius: "10px", boxSizing: "border-box", opacity: 0, transformOrigin: "50% 50%" });
      abs("", "", f, { left: "0", right: "0", top: "14px", height: "26px", background: holes }); abs("", "", f, { left: "0", right: "0", bottom: "14px", height: "26px", background: holes });
      abs("mono", "KHUNG " + String(k + 1).padStart(2, "0"), f, { left: "44px", top: "62px", fontFamily: "'JetBrains Mono',monospace", fontSize: "28px", letterSpacing: ".18em", color: "#8c8378" });
      abs("", esc(q.year), f, { left: "44px", right: "44px", top: "110px", textAlign: "center", fontFamily: "var(--serif),serif", fontWeight: 900, fontSize: "190px", lineHeight: "1", color: c });
      abs("", "", f, { left: "44%", right: "44%", top: "345px", height: "5px", background: c });
      abs("", rich(q.text || ""), f, { left: "70px", right: "70px", top: "380px", textAlign: "center", fontSize: "50px", lineHeight: "1.28", color: "#fff", fontWeight: 600 });
      tl.fromTo(f, { opacity: 0, scale: 0.92 }, { opacity: 1, scale: 1, duration: 0.45, ease: "power3.out", immediateRender: false }, q.at - 0.25);
      if (k + 1 < n) tl.to(f, { opacity: 0.35, scale: 0.8, duration: 0.6, ease: "power2.inOut" }, it[k + 1].at - 0.4);
      if (k > 0) tl.fromTo(strip, { x: -(k - 1) * STEP }, { x: -k * STEP, duration: 0.7, ease: "power2.inOut", immediateRender: false }, q.at - 0.45); });
    common(s, d); };

  // (c) tờ lịch: xếp chồng; tờ trước bóc lên, lộ tờ có năm của mốc rồi chữ hiện
  TLV.calendar = (s, d) => { bg(s, d, 0.8); tlTitle(s, d, 40);
    const it = tlSort(s), n = it.length, PW = 1080, PH = 800, host = abs("", "", d, { left: px(960 - PW / 2), top: "190px", width: px(PW), height: px(PH), perspective: "1600px", opacity: 0 });
    for (let k = n - 1; k >= 0; k--) { const q = it[k], c = tlAcc(q), rot = ((k * 37) % 5 - 2) * 0.6;
      const pg = abs("", "", host, { left: "0", top: "0", width: px(PW), height: px(PH), background: "#f3ecdc", borderRadius: "14px", boxShadow: "0 30px 70px rgba(0,0,0,.55)", overflow: "hidden", transformOrigin: "50% 0%" }); tl.set(pg, { rotation: rot }, 0);
      abs("", "NĂM", pg, { left: "0", right: "0", top: "0", height: "110px", background: c, color: "#fff", fontWeight: 900, fontSize: "52px", letterSpacing: ".4em", textAlign: "center", lineHeight: "110px" });
      [0.2, 0.5, 0.8].forEach((fx) => abs("", "", pg, { left: px(PW * fx - 14), top: "40px", width: "28px", height: "28px", borderRadius: "50%", background: "rgba(0,0,0,.35)" }));
      abs("", esc(q.year), pg, { left: "0", right: "0", top: "130px", textAlign: "center", whiteSpace: "nowrap", fontFamily: "var(--serif),serif", fontWeight: 900, fontSize: px(Math.min(260, (PW - 70) / ([...String(q.year)].length * 0.64))), lineHeight: "1", color: "#1b1714" });
      const tx = abs("", rich(q.text || ""), pg, { left: "70px", right: "70px", top: "470px", textAlign: "center", fontSize: "52px", lineHeight: "1.28", color: "#2a2118", fontWeight: 700, opacity: 0 });
      tl.to(tx, { opacity: 1, duration: 0.3 }, q.at);
      if (k + 1 < n) { const tp = it[k + 1].at - 0.45;
        tl.fromTo(pg, { rotationX: 0, y: 0, opacity: 1 }, { rotationX: -115, y: -30, opacity: 0, duration: 0.5, ease: "power2.in", immediateRender: false }, tp); } }
    tl.fromTo(host, { opacity: 0, y: 40, scale: 0.96 }, { opacity: 1, y: 0, scale: 1, duration: 0.4, ease: "power3.out", immediateRender: false }, it[0].at - 0.4);
    common(s, d); };

  // (d) năm rất lớn ở giữa, số chạy giữa các mốc; chữ mốc dưới; dải mốc nhỏ ở đáy
  TLV.zoom = (s, d) => { bg(s, d, 0.84); tlTitle(s, d, 50);
    const it = tlSort(s), n = it.length, yr = abs("", esc(it[0].year), d, { left: "60px", right: "60px", top: "120px", textAlign: "center", fontFamily: "var(--serif),serif", fontWeight: 900, fontSize: "380px", lineHeight: "1", color: tlAcc(it[0]), opacity: 0, whiteSpace: "nowrap" });
    tl.fromTo(yr, { opacity: 0, scale: 0.9 }, { opacity: 1, scale: 1, duration: 0.45, ease: "power3.out", immediateRender: false }, it[0].at - 0.3);
    const SX0 = 260, SX1 = 1660, SY = 960, xs = (k) => n > 1 ? SX0 + (SX1 - SX0) * k / (n - 1) : 960;
    abs("", "", d, { left: px(SX0 - 30), top: px(SY - 2), width: px(SX1 - SX0 + 60), height: "4px", background: "rgba(239,228,203,.3)" });
    const mk = abs("", "", d, { left: "0", top: px(SY - 16), width: "32px", height: "32px", marginLeft: "-16px", borderRadius: "50%", background: "var(--red)", boxShadow: "0 0 24px var(--red)", opacity: 0 });
    it.forEach((q, k) => { const c = tlAcc(q);
      const tk = abs("", "", d, { left: px(xs(k)), top: px(SY - 9), width: "18px", height: "18px", marginLeft: "-9px", borderRadius: "50%", background: "rgba(239,228,203,.45)" });
      abs("", esc(q.year), d, { left: px(xs(k) - 100), width: "200px", top: px(SY + 24), textAlign: "center", fontFamily: "'JetBrains Mono',monospace", fontWeight: 700, fontSize: "30px", color: "#d8cfbf", whiteSpace: "nowrap" });
      const tx = abs("", rich(q.text || ""), d, { left: "160px", right: "160px", top: "590px", textAlign: "center", fontSize: "58px", lineHeight: "1.25", color: "#fff", fontWeight: 700, opacity: 0 });
      tl.fromTo(tx, { opacity: 0, y: 24 }, { opacity: 1, y: 0, duration: 0.35, ease: "power3.out", immediateRender: false }, q.at);
      if (k + 1 < n) tl.to(tx, { opacity: 0, duration: 0.2 }, it[k + 1].at - 0.55);
      tl.set(tk, { background: c }, q.at);
      if (k === 0) { tl.set(mk, { left: px(xs(0)), opacity: 1 }, it[0].at - 0.3); }
      else { const dur = Math.min(0.7, Math.max(0.25, (q.at - it[k - 1].at) * 0.6)), t = q.at - dur;
        tlCount(yr, it[k - 1].year, q.year, t, dur);
        tl.fromTo(mk, { left: xs(k - 1) }, { left: xs(k), duration: dur, ease: "power2.inOut", immediateRender: false }, t);
        tl.set(yr, { color: c }, q.at); } });
    common(s, d); };

  // (e) vòng thời gian: các mốc trên mặt đồng hồ, kim + cung sáng chạy tới từng mốc, năm đếm ở giữa
  TLV.circle = (s, d) => { bg(s, d, 0.84); tlTitle(s, d, 50);
    const it = tlSort(s), n = it.length, CX = 610, CY = 560, R = 330, CIR = 2 * Math.PI * R, ang = (k) => 360 * k / n, svg = sv("svg", { class: "layer", viewBox: `0 0 ${W} ${H}` }, d);
    sv("circle", { cx: CX, cy: CY, r: R, fill: "none", stroke: "rgba(239,228,203,.28)", "stroke-width": 6 }, svg);
    const arc = sv("circle", { cx: CX, cy: CY, r: R, fill: "none", stroke: "var(--red)", "stroke-width": 10, "stroke-linecap": "round", transform: `rotate(-90 ${CX} ${CY})`, "stroke-dasharray": CIR, "stroke-dashoffset": CIR }, svg);
    const hand = sv("line", { x1: CX, y1: CY - 150, x2: CX, y2: CY - R + 24, stroke: "var(--red)", "stroke-width": 8, "stroke-linecap": "round", opacity: 0 }, svg);
        tl.set(hand, { opacity: 1, rotation: 0, svgOrigin: `${CX} ${CY}` }, it[0].at - 0.3);
    const yr = abs("", esc(it[0].year), d, { left: px(CX - 210), width: "420px", top: px(CY - 60), textAlign: "center", fontFamily: "var(--serif),serif", fontWeight: 900, fontSize: "120px", lineHeight: "1", color: tlAcc(it[0]), opacity: 0 });
    tl.fromTo(yr, { opacity: 0 }, { opacity: 1, duration: 0.4, immediateRender: false }, it[0].at - 0.3);
    const panel = abs("", "", d, { left: "1130px", right: "110px", top: "0px", height: px(H) });
    it.forEach((q, k) => { const c = tlAcc(q), a = (ang(k) - 90) * Math.PI / 180, x = CX + R * Math.cos(a), y = CY + R * Math.sin(a);
      const dot = abs("", "", d, { left: px(x - 17), top: px(y - 17), width: "34px", height: "34px", borderRadius: "50%", background: "#0d0b0a", border: `5px solid ${c}`, boxSizing: "border-box" });
      tl.to(dot, { scale: 1.5, background: c, duration: 0.3, ease: "back.out(2)" }, q.at - 0.1);
      if (k + 1 < n) tl.to(dot, { scale: 1, duration: 0.3 }, it[k + 1].at - 0.1);
      const tx = abs("", `<span style="display:block;font-family:var(--serif),serif;font-weight:900;font-size:84px;line-height:1.05;margin-bottom:14px;color:${c}">${esc(q.year)}</span>${rich(q.text || "")}`, panel, { left: "0", right: "0", top: "50%", transform: "translateY(-50%)", fontSize: "58px", lineHeight: "1.28", color: "#fff", fontWeight: 700, opacity: 0 });
      const gap = k + 1 < n ? it[k + 1].at - q.at : 9;   // mốc sát nhau: hiện/ẩn co theo khoảng cách, không để chữ cũ nằm lại
      tl.fromTo(tx, { opacity: 0, x: 30 }, { opacity: 1, x: 0, duration: Math.min(0.4, gap * 0.4), ease: "power3.out", immediateRender: false }, q.at);
      if (k + 1 < n) tl.to(tx, { opacity: 0, duration: Math.min(0.2, gap * 0.2) }, it[k + 1].at - Math.min(0.45, gap * 0.4));
      const tw = k === 0 ? 0.45 : Math.min(0.8, Math.max(0.3, (q.at - it[k - 1].at) * 0.6)), t = q.at - tw;
      tl.fromTo(arc, { strokeDashoffset: CIR * (1 - (k === 0 ? 0 : (k - 1) / n)) }, { strokeDashoffset: k === 0 ? CIR : CIR * (1 - k / n), duration: tw, ease: "power2.inOut", immediateRender: false }, t);
      tl.fromTo(hand, { rotation: k === 0 ? 0 : ang(k - 1), svgOrigin: `${CX} ${CY}` }, { rotation: ang(k), svgOrigin: `${CX} ${CY}`, duration: tw, ease: "power2.inOut", immediateRender: false }, t);
      if (k > 0) { tlCount(yr, it[k - 1].year, q.year, t, tw); tl.set(yr, { color: c }, q.at); } });
    common(s, d); };

  // (f) hình sin: đường thời gian uốn sóng, mốc trên đỉnh/đáy sóng, vẽ dần từ mốc này tới mốc kế
  TLV.wave = (s, d) => { bg(s, d, 0.82); tlTitle(s, d, 50);
    const it = tlSort(s), n = it.length, X0 = 250, X1 = 1670, CY = 520, A = 125, svg = sv("svg", { class: "layer", viewBox: `0 0 ${W} ${H}` }, d);
    const P = (k) => ({ x: n > 1 ? X0 + (X1 - X0) * k / (n - 1) : 960, y: CY + (k % 2 === 0 ? -A : A) });
    const seg = (k) => { const a = P(k - 1), b = P(k), mx = (a.x + b.x) / 2; return `M${a.x} ${a.y} C${mx} ${a.y} ${mx} ${b.y} ${b.x} ${b.y}`; };
    for (let k = 1; k < n; k++) sv("path", { d: seg(k), fill: "none", stroke: "rgba(239,228,203,.22)", "stroke-width": 5 }, svg);
    for (let k = 1; k < n; k++) { const p = sv("path", { d: seg(k), fill: "none", stroke: "var(--red)", "stroke-width": 9, "stroke-linecap": "round" }, svg); draw(p, it[k - 1].at, Math.max(0.35, it[k].at - it[k - 1].at - 0.1), "power1.inOut"); }
    it.forEach((q, k) => { const p = P(k), up = k % 2 === 0, c = tlAcc(q), g = abs("", "", d, { left: px(p.x - 190), width: "380px", top: "0px", height: px(H), opacity: 0 });
      abs("", "", g, { left: "163px", top: px(p.y - 17), width: "34px", height: "34px", borderRadius: "50%", background: c, boxShadow: `0 0 26px ${c}` });
      const lab = abs("", `<div style="font-family:var(--serif),serif;font-weight:900;font-size:78px;line-height:1;color:${c}">${esc(q.year)}</div><div style="font-size:36px;line-height:1.25;color:#fff;font-weight:600;margin-top:6px">${rich(q.text || "")}</div>`, g, { left: "0", width: "380px", textAlign: "center" });
      if (up) lab.style.bottom = px(H - (p.y - 40)); else lab.style.top = px(p.y + 40);
      tl.fromTo(g, { opacity: 0, y: up ? -26 : 26 }, { opacity: 1, y: 0, duration: 0.35, ease: "power3.out", immediateRender: false }, q.at - 0.1); });
    common(s, d); };

  /* ---------- timeline: mốc năm nằm ngang ----------
     sfx: mỗi item.at -> tick + thud nhẹ */
  B.timeline = (s, d) => {
    if (s.variant && s.variant !== "rail") { if (!TLV[s.variant]) throw new Error("timeline variant lạ: " + s.variant); return TLV[s.variant](s, d); }
    bg(s, d, 0.78);
    const n = s.items.length, x0 = 240, x1 = 1680, gap = n > 1 ? (x1 - x0) / (n - 1) : 0;
    const line = el("div", "tlh", null, d); Object.assign(line.style, { left: px(x0 - 60), width: px(x1 - x0 + 120) });
    tl.fromTo(line, { scaleX: 0 }, { scaleX: 1, duration: Math.max(0.4, s.items[n - 1].at - s.t0), ease: "none", immediateRender: false }, s.t0);
    s.items.forEach((q, k) => { const up = k % 2 === 0, e = el("div", "tlp", null, d);
      e.innerHTML = up ? `<div class="yr">${esc(q.year)}</div><div class="tx">${rich(q.text || "")}</div><div class="dot" style="margin-top:22px"></div>`
                       : `<div class="dot" style="margin-bottom:22px"></div><div class="yr">${esc(q.year)}</div><div class="tx">${rich(q.text || "")}</div>`;
      Object.assign(e.style, { left: px(x0 + gap * k) }); if (up) e.style.bottom = px(H - 533); else e.style.top = px(507);
      if (q.color) { const dt = e.querySelector(".dot"); dt.style.background = q.color; dt.style.boxShadow = `0 0 20px ${q.color}`; e.querySelector(".yr").style.color = q.color; }   // màu riêng từng mốc (tuỳ chọn)
      tl.fromTo(e, { opacity: 0, y: up ? -30 : 30 }, { opacity: 1, y: 0, duration: 0.3, ease: "power3.out", immediateRender: false }, q.at - 0.1); });
    common(s, d);
  };

  /* ---------- map: biên giới thật tự vẽ, ghim, tuyến ----------
     sfx: t0-0.3 -> whoosh; pin.at -> blip; route at..until -> tông lên */
  /* map: tuỳ chọn "tiến công / dòng chảy" (kỹ thuật học từ explainer-video, MIT; viết lại, tất định theo t).
     s.arrows: đầu mũi tên bám tiếp tuyến cuối tuyến | s.packets: chấm sáng có đuôi chạy dọc tuyến sau khi vẽ xong
     s.clock: [{at, text}] bộ đếm ngày/mốc khoá trên màn, đổi chữ đúng lúc. Không bật thì cảnh map giữ nguyên như cũ. */
  const mapFlow = (s, svg, rp, r) => {
    const len = rp.getTotalLength();
    if (s.arrows) { const a = rp.getPointAtLength(len), b = rp.getPointAtLength(Math.max(0, len - 6)), ang = Math.atan2(a.y - b.y, a.x - b.x) * 180 / Math.PI;
      const hd = sv("polygon", { points: "0,0 -34,-17 -34,17", fill: "var(--red)", stroke: "#060505", "stroke-width": 3, transform: `translate(${a.x.toFixed(1)} ${a.y.toFixed(1)}) rotate(${ang.toFixed(1)})` }, svg);
      tl.fromTo(hd, { opacity: 0 }, { opacity: 1, duration: 0.2, immediateRender: false }, Math.max(s.t0, r.until - 0.15)); }
    if (s.packets) flowDots(svg, rp, r.until, (s.t1 || r.until + 3) - r.until); };
  // flowDots: chấm sáng có đuôi chạy lặp dọc một path (tween tiến trình + getPointAtLength, tất định theo t)
  const flowDots = (svg, path, t0, dur0, per = 1.5) => { const len = path.getTotalLength(), N = 4, dur = Math.max(0.5, dur0);
    const dots = Array.from({ length: N }, (_, k) => sv("circle", { r: 11 - k * 2, fill: "var(--gold)", opacity: 0 }, svg)), clock = { t: 0 };
    const upd = () => dots.forEach((c, k) => { const u = (((clock.t / per) - k * 0.035) % 1 + 1) % 1, q = path.getPointAtLength(len * u);
      c.setAttribute("cx", q.x.toFixed(1)); c.setAttribute("cy", q.y.toFixed(1)); c.setAttribute("opacity", clock.t > 0 ? (1 - k * 0.22).toFixed(2) : 0); });
    upd(); tl.to(clock, { t: dur, duration: dur, ease: "none", onUpdate: upd }, t0); };
  const mapClock = (s, d) => { if (!s.clock || !s.clock.length) return;
    s.clock.forEach((c, k) => { const nx = s.clock[k + 1], e = abs("mono", esc(c.text), d, { left: "90px", top: "70px", fontSize: "64px", fontWeight: 900, letterSpacing: ".06em", color: "var(--gold)", opacity: 0, textShadow: "0 3px 14px #000" });
      tl.fromTo(e, { opacity: 0 }, { opacity: 1, duration: 0.12, immediateRender: false }, c.at);
      if (nx) tl.to(e, { opacity: 0, duration: 0.08 }, nx.at - 0.08); }); };
  B.map = (s, d) => {
    const G = C.geo[s.geo || "main"], svg = sv("svg", { class: "layer", viewBox: `0 0 ${W} ${H}` }, d);
    const borders = G.countries.slice().sort((a, b) => a.focus - b.focus).map((c) => [sv("path", { d: c.d, class: "ctry" + (c.focus ? " focus" : "") }, svg), c.focus]);
    borders.forEach(([p, f], k) => draw(p, s.t0 - 0.05 + (f ? 0.1 : 0) + k * 0.03, f ? 1.0 : 0.7));
    const flowOn = !!(s.arrows || s.packets), r0 = flowOn && (s.routes || []).length ? Math.min(...s.routes.map((r) => r.at)) : null;
    G.countries.filter((c) => c.label && c.lx > 0).forEach((c) => { const t = sv("text", { x: c.lx, y: c.ly, class: "clbl", "text-anchor": "middle" }, svg); t.textContent = c.label;
      tl.fromTo(t, { opacity: 0 }, { opacity: 1, duration: 0.4, immediateRender: false }, s.t0 + 0.5);
      if (r0 != null) tl.to(t, { opacity: 0.06, duration: 0.3 }, Math.max(s.t0 + 0.95, r0 - 0.1)); });   // tuyến chạy qua: nhãn nước lùi xuống, không bị tuyến đè
    const P = (n) => { const p = G.pins.find((q) => q.name === n); if (!p) throw new Error("thiếu ghim " + n); return p; };
    (s.routes || []).forEach((r) => { const a = P(r.from), b = P(r.to), bend = r.bend ?? 0.25;
      const mx = (a.x + b.x) / 2 - (b.y - a.y) * bend, my = (a.y + b.y) / 2 + (b.x - a.x) * bend, dd = `M${a.x} ${a.y} Q${mx} ${my} ${b.x} ${b.y}`;
      const rp = sv("path", { d: dd, stroke: "var(--red)", "stroke-width": 6, fill: "none", "stroke-linecap": "round" }, svg);
      sv("path", { d: dd, stroke: "#060505", "stroke-width": 8, fill: "none", "stroke-dasharray": "2 20" }, svg);
      draw(rp, r.at, Math.max(0.3, r.until - r.at), "power1.inOut"); mapFlow(s, svg, rp, r); });
    mapClock(s, d);
    // route (tuỳ chọn): ["Tên ghim", ...] vẽ dần một đường qua các ghim; đoạn tới ghim k kết thúc đúng pin.at của ghim k
    if (s.route && s.route.length > 1) { const atOf = (n, k) => { const q = (s.pins || []).find((x) => x.name === n); return q && q.at != null ? q.at : s.t0 + 0.5 + 0.35 * k; };
      let prev = { p: P(s.route[0]), t: atOf(s.route[0], 0) };
      s.route.slice(1).forEach((n, j) => { const b = P(n), tb = atOf(n, j + 1), a = prev.p, bend = 0.18;
        const dd = `M${a.x} ${a.y} Q${(a.x + b.x) / 2 - (b.y - a.y) * bend} ${(a.y + b.y) / 2 + (b.x - a.x) * bend} ${b.x} ${b.y}`;
        const rp = sv("path", { d: dd, stroke: "var(--red)", "stroke-width": 6, fill: "none", "stroke-linecap": "round" }, svg);
        const t0 = Math.max(s.t0, tb - 1.2, Math.min(prev.t + 0.15, tb - 0.35));
        draw(rp, t0, Math.max(0.35, tb - t0), "power1.inOut"); prev = { p: b, t: tb }; }); }
    (s.pins || []).forEach((q) => { const p = P(q.name), g = sv("g", {}, svg);
      const ring = sv("circle", { cx: p.x, cy: p.y, r: 30, fill: "none", stroke: "var(--red)", "stroke-width": 4 }, g);
      sv("circle", { cx: p.x, cy: p.y, r: 13, fill: "var(--red)" }, g);
      const lbl = q.label || p.label || p.name, lw = [...lbl].length * 18 + 40;
      let side = q.side || "r";
      if (side === "r" && p.x + lw > W - 40) side = "l";
      if (side === "l" && p.x - lw < 40) side = "r";
      const tx = side === "r" ? p.x + 36 : side === "l" ? p.x - 36 : p.x, ta = side === "r" ? "start" : side === "l" ? "end" : "middle";
      const t = sv("text", { x: tx, y: side === "t" ? p.y - 48 : p.y + 10, class: "pinlbl", "text-anchor": ta }, g); t.textContent = lbl;
      if (q.sub) { const t2 = sv("text", { x: tx, y: (side === "t" ? p.y - 48 : p.y + 10) + 30, class: "pinsub", "text-anchor": ta }, g); t2.textContent = q.sub; }
      tl.fromTo(g, { opacity: 0, y: -60 }, { opacity: 1, y: 0, duration: 0.35, ease: "bounce.out", immediateRender: false }, q.at);
      tl.fromTo(ring, { scale: 0.4, transformOrigin: "50% 50%" }, { scale: 2.2, opacity: 0, duration: 0.8, ease: "power2.out", immediateRender: false }, q.at + 0.25); });
    const zt = s.zoom ? P(s.zoom) : null;
    if (zt) tl.to(svg, { scale: s.zoomK || 1.15, transformOrigin: `${(zt.x / 19.2).toFixed(1)}% ${(zt.y / 10.8).toFixed(1)}%`, duration: s.t1 - s.t0, ease: "none" }, s.t0);
    common(s, d);
  };

  /* ---------- quote / chapter / kinetic: biến thể (s.variant) ----------
     Mặc định (không có s.variant, hoặc "type" / "card" / "beat") = nhánh cũ bên dưới, không đổi byte.
     quote  : press (trích trên trang báo/thư, gạch chân dần theo nhịp đọc) | radio (sóng âm, bật `radio`) | soft (hiện mờ cả câu, bật `quoteKinetic`) | plain (chữ lớn trên nền, vạch đỏ bên trái)
     chapter: leader (đếm lùi phim 16mm 3-2-1 rồi số chương) | dossier (bìa hồ sơ, tiêu đề trên nhãn, dấu đóng "CHƯƠNG n") | classic (bật `classic`)
     kinetic: ink (chữ viết tay hiện theo nét) | cutout (chữ dán từ mẩu giấy cắt, ransom-note nhẹ)
     Mọi chuyển động trên tl; vị trí/góc xoay tính từ chỉ số, không random/Date. Màu theo biến của look (--red --paper --gold --ink). */
  const QTV = {}, CHV = {}, KNV = {};
  const vwords = (txt) => String(txt).split(/\s+/).filter(Boolean);
  const estLines = (L, fs, w, k = 0.52) => Math.max(1, Math.ceil(L * fs * k / w));

  // quote (a) press: tờ báo/thư cũ, đoạn trích được gạch chân dần theo nhịp đọc
  QTV.press = (s, d) => { bg(s, d, 0.8);
    const L = [...s.text].length, fs = L < 70 ? 68 : L < 140 ? 54 : L < 220 ? 44 : 36, at = s.at ?? s.t0 + 0.6, TD = Math.max(1, s.typeDur || 2);
    const PW = 1500, top = Math.max(110, 470 - (150 + estLines(L, fs, PW - 150) * fs * 1.52) / 2);
    const pp = abs("", "", d, { left: px(960 - PW / 2), top: px(top), width: px(PW), padding: "40px 74px 50px", background: "linear-gradient(180deg,#eadfc4,#ddcfa9)", color: "#221c16", borderRadius: "4px", boxShadow: "0 28px 70px rgba(0,0,0,.6)", opacity: 0, transformOrigin: "50% 50%" });
    const mh = el("div", "mono", null, pp); Object.assign(mh.style, { display: "flex", justifyContent: "space-between", fontSize: "24px", fontWeight: 700, letterSpacing: ".26em", color: "#5b5140", paddingBottom: "12px", marginBottom: "30px", borderBottom: "6px double #1b1714" });
    el("span", "", esc(s.lbl || (s.dy ? "DIỄN Ý" : "TRÍCH NGUYÊN VĂN")), mh); el("span", "", "·  ·  ·", mh);
    const qt = el("div", "", null, pp); Object.assign(qt.style, { fontFamily: "var(--serif), Georgia, serif", fontWeight: 700, fontSize: px(fs), lineHeight: 1.52 });
    const ws = vwords(s.text); ws.forEach((w, k) => { const sp = el("span", "", esc(w), qt); Object.assign(sp.style, { display: "inline-block", position: "relative", marginRight: ".3em" });
      const u = el("i", "", null, sp); Object.assign(u.style, { position: "absolute", left: "-2px", right: "-.3em", bottom: "2px", height: "5px", background: "var(--red)", transformOrigin: "0 50%", opacity: 0.9 });
      tl.set(u, { scaleX: 0 }, 0); tl.to(u, { scaleX: 1, duration: Math.max(0.08, TD / ws.length * 1.1), ease: "none", immediateRender: false }, at + (k / ws.length) * TD); });
    if (s.by) { const by = el("div", "mono", "— " + esc(s.by), pp); Object.assign(by.style, { marginTop: "30px", fontSize: "26px", letterSpacing: ".2em", color: "#5b5140", opacity: 0 });
      tl.to(by, { opacity: 1, duration: 0.3 }, at - s.t0 > 2.0 ? s.t0 + 0.6 : at + TD); }
    tl.fromTo(pp, { opacity: 0, y: 70, rotation: 1.4 }, { opacity: 1, y: 0, rotation: -0.8, duration: 0.45, ease: "power3.out", immediateRender: false }, s.t0);
    tl.to(pp, { scale: 1.02, duration: Math.max(0.2, s.t1 - s.t0 - 0.45), ease: "none" }, s.t0 + 0.45);
    common(s, d); };
  // quote (b) radio / soft: bật hai tham số đã có, khung tờ giấy cũ giữ nguyên (nhánh type)
  QTV.radio = (s, d) => { B.quote({ ...s, variant: "type", radio: true }, d); const vt = d.querySelector(".vt"); if (vt) vt.style.left = "150px"; };   // nhãn né dấu “ ở góc
  QTV.soft = (s, d) => B.quote({ ...s, variant: "type", quoteKinetic: true, fx: s.fx || "soft-rise", typeDur: Math.max(1.2, s.typeDur || 1.2) }, d);
  // quote (c) plain: chữ lớn trên nền tối, vạch đỏ bên trái, hiện theo từng từ
  QTV.plain = (s, d) => { bg(s, d, 0.7);
    const L = [...s.text].length, fs = L < 70 ? 90 : L < 140 ? 72 : L < 220 ? 58 : 46, at = s.at ?? s.t0 + 0.6, TD = Math.max(1, s.typeDur || 2), TW = 1400;
    const h = estLines(L, fs, TW, 0.6) * fs * 1.36, top = Math.max(200, 470 - h / 2);
    const qm = abs("serif", "“", d, { left: "176px", top: px(Math.max(30, top - 190)), fontSize: "230px", lineHeight: 1, color: "var(--red)", opacity: 0 });
    const rule = abs("", "", d, { left: "176px", top: px(top), width: "8px", height: px(h), background: "var(--red)", transformOrigin: "50% 0%" });
    const box = abs("", "", d, { left: "250px", width: px(TW), top: px(top), fontFamily: "var(--serif), Georgia, serif", fontWeight: 700, fontSize: px(fs), lineHeight: 1.36, color: C.theme === "lab" || C.theme === "chart" ? "var(--ink)" : "var(--paper)", textShadow: "0 6px 30px rgba(0,0,0,.85)" });
    const ws = vwords(s.text).map((w) => { const sp = el("span", "", esc(w), box); Object.assign(sp.style, { display: "inline-block", marginRight: ".28em", opacity: 0 }); return sp; });
    tl.fromTo(qm, { opacity: 0, y: 24 }, { opacity: 0.9, y: 0, duration: 0.4, ease: "power3.out", immediateRender: false }, s.t0 + 0.05);
    tl.fromTo(rule, { scaleY: 0 }, { scaleY: 1, duration: 0.5, ease: "power3.inOut", immediateRender: false }, s.t0 + 0.05);
    ws.forEach((sp, k) => tl.fromTo(sp, { opacity: 0, y: 16 }, { opacity: 1, y: 0, duration: 0.28, ease: "power2.out", immediateRender: false }, at + (k / ws.length) * TD));
    if (s.by) { const by = el("div", "mono", "— " + esc(s.by), box); Object.assign(by.style, { marginTop: "30px", fontSize: "28px", fontWeight: 500, letterSpacing: ".2em", lineHeight: 1.2, color: "var(--gold)", textShadow: "none", opacity: 0 });
      tl.to(by, { opacity: 1, duration: 0.3 }, at - s.t0 > 2.0 ? s.t0 + 0.6 : at + TD); }
    common(s, d); };

  // chapter (a) leader: đếm lùi phim 16mm (3-2-1, quét kim đồng hồ) rồi số chương; tiêu đề bên phải hiện đúng titleAt
  CHV.leader = (s, d) => { bg(s, d, 0.7);
    const t0 = Math.max(0, s.t0), ta = Math.max(0, s.titleAt ?? t0 + 0.35), step = Math.min(0.3, Math.max(0.14, (s.t1 - t0) * 0.2)), CX = 470, CY = 540, R = 300, RW = R - 64;
    const svg = sv("svg", { class: "layer", viewBox: `0 0 ${W} ${H}` }, d), g = sv("g", { fill: "none", "stroke-width": 5, opacity: 0.85 }, svg); g.style.stroke = LITE;
    for (let k = 0; k < 12; k++) [34, 1850].forEach((x) => sv("rect", { x, y: 48 + k * 86, width: 36, height: 54, rx: 9, "stroke-width": 3, opacity: 0.55 }, g));   // lỗ kéo phim hai mép
    sv("circle", { cx: CX, cy: CY, r: R }, g); sv("circle", { cx: CX, cy: CY, r: R - 64, "stroke-width": 3 }, g);
    sv("path", { d: `M${CX - R - 40} ${CY}H${CX + R + 40}M${CX} ${CY - R - 40}V${CY + R + 40}`, "stroke-width": 3, opacity: 0.6 }, g);
    const wedge = sv("circle", { cx: CX, cy: CY, r: RW / 2, fill: "none", stroke: "rgba(239,228,203,.2)", "stroke-width": RW, transform: `rotate(-90 ${CX} ${CY})` }, svg), CIRC = Math.PI * RW;
    wedge.style.strokeDasharray = CIRC;
    const digs = ["3", "2", "1"].map((n, k) => { const e = el("div", "serif", n, d); Object.assign(e.style, { position: "absolute", left: px(CX - 200), width: "400px", textAlign: "center", top: px(CY - 190), fontSize: "380px", fontWeight: 900, lineHeight: 1, color: LITE, opacity: 0 });
      tl.set(e, { opacity: 1 }, t0 + k * step); tl.set(e, { opacity: 0 }, t0 + (k + 1) * step);
      tl.fromTo(wedge, { strokeDashoffset: CIRC }, { strokeDashoffset: 0, duration: step, ease: "none", immediateRender: false }, t0 + k * step); return e; });
    const no = el("div", "serif", esc(s.no), d); const nf = String(s.no).length > 2 ? 230 : 330; Object.assign(no.style, { position: "absolute", left: px(CX - 210), width: "420px", textAlign: "center", top: px(CY - nf * 0.52), fontSize: px(nf), fontWeight: 900, lineHeight: 1, color: "var(--red)", opacity: 0 });
    tl.set(no, { opacity: 1 }, t0 + 3 * step); tl.fromTo(no, { scale: 1.2 }, { scale: 1, duration: 0.3, ease: "power3.out", immediateRender: false }, t0 + 3 * step);
    tl.set(wedge, { opacity: 0 }, t0 + 3 * step);
    for (let k = 0; k < 2; k++) { const sc = el("i", "", null, d); Object.assign(sc.style, { position: "absolute", top: "0", width: "2px", height: "1080px", background: "rgba(239,228,203,.5)", opacity: 0 });   // vết xước phim, nhảy vị trí mỗi 0.12 s
      for (let j = 0, n = Math.floor(Math.min(4, s.t1 - t0) / 0.12); j < n; j++) tl.set(sc, { x: 120 + ((j * 211 + k * 677) % 1700), opacity: (j + k) % 3 === 0 ? 0.55 : 0 }, t0 + j * 0.12); }
    const tx = 900, k = el("div", "chk", esc(s.k || "CHƯƠNG " + s.no), d); k.style.left = px(tx); k.style.top = "380px";
    const lines = (s.title || "").split("\n"), fs = fsz(lines.reduce((a, b) => (a.length > b.length ? a : b)), 108, 900, 0.6);
    const tt = el("div", "cht", lines.map(esc).join("<br/>"), d); Object.assign(tt.style, { left: px(tx), top: "430px", fontSize: px(fs) });
    const by = 430 + fs * 1.02 * lines.length + 26, bar = el("div", "chbar", null, d); Object.assign(bar.style, { left: px(tx), top: px(by), width: "260px" });
    let sb; if (s.sub) { sb = el("div", "chs", esc(s.sub), d); sb.style.left = px(tx); sb.style.top = px(by + 34); }
    tl.set(k, { opacity: 0 }, 0); tl.set(tt, { opacity: 0, y: 28, clipPath: "inset(-30% -5% 100% -5%)" }, 0); tl.set(bar, { scaleX: 0 }, 0); if (sb) tl.set(sb, { opacity: 0 }, 0);
    tl.to(k, { opacity: 1, duration: 0.2, ease: "none", immediateRender: false }, t0 + 0.1);
    tl.to(tt, { opacity: 1, y: 0, clipPath: "inset(-30% -5% -30% -5%)", duration: 0.38, ease: "power3.out", immediateRender: false }, ta);
    tl.to(bar, { scaleX: 1, duration: 0.4, ease: "power3.inOut", immediateRender: false }, ta + 0.15);
    if (sb) tl.to(sb, { opacity: 1, duration: 0.3, immediateRender: false }, ta + 0.35);
    tl.to(svg, { scale: 1.03, transformOrigin: "50% 50%", duration: Math.max(0.3, s.t1 - t0), ease: "none" }, t0); };
  // chapter (b) dossier: bìa hồ sơ giấy màu, tiêu đề trên nhãn dán, dấu đóng "CHƯƠNG n"
  CHV.dossier = (s, d) => { bg(s, d, 0.7);
    const ta = Math.max(0, s.titleAt ?? s.t0 + 0.35), t0 = Math.max(0, s.t0), FW = 1560;
    const lines = (s.title || "").split("\n"), fs = fsz(lines.reduce((a, b) => (a.length > b.length ? a : b)), 96, FW - 220, 0.6);
    const lblH = lines.length * fs * 1.14 + 64, FH = Math.max(540, 110 + lblH + (s.sub ? 120 : 50) + 190), FY = Math.max(130, 560 - FH / 2);
    const host = abs("", "", d, { left: px(960 - FW / 2), top: px(FY), width: px(FW), height: px(FH), opacity: 0, transformOrigin: "50% 50%" }); realPaper(host);
    const man = "linear-gradient(180deg,color-mix(in srgb,var(--paper) 86%,#8a6d3b),color-mix(in srgb,var(--paper) 74%,#6b5330))";
    const tab = abs("mono", esc(s.k || "CHƯƠNG " + s.no), host, { left: "40px", top: "-56px", width: "470px", height: "64px", lineHeight: "64px", textAlign: "center", fontSize: "28px", fontWeight: 700, letterSpacing: ".24em", color: "#1b1714", background: man, borderRadius: "16px 16px 0 0" });
    const body = abs("", "", host, { left: "0", top: "0", width: px(FW), height: px(FH), background: man, borderRadius: "0 10px 10px 10px", boxShadow: "0 28px 70px rgba(0,0,0,.6)" });
    [0.5, 0.52].forEach((p) => abs("", "", body, { left: "0", right: "0", top: px(FH * p), height: "2px", background: "rgba(27,23,20,.1)" }));
    const lab = abs("", "", host, { left: "110px", top: "110px", width: px(FW - 220), padding: "30px 40px", background: "#f4eedd", border: "3px solid #1b1714", boxShadow: "0 6px 18px rgba(0,0,0,.25)", opacity: 0 });
    const tt = el("div", "", lines.map(esc).join("<br/>"), lab); Object.assign(tt.style, { fontFamily: "var(--serif), Georgia, serif", fontWeight: 900, lineHeight: 1.14, fontSize: px(fs), color: "#1b1714", whiteSpace: "nowrap" });
    let sb; if (s.sub) { sb = abs("mono", esc(s.sub), host, { left: "110px", top: px(110 + lblH + 36), fontSize: "28px", letterSpacing: ".2em", fontWeight: 700, color: "#3a3226", opacity: 0 }); }
    const sm = el("div", "stamp ink", esc(s.k || "CHƯƠNG " + s.no), host); Object.assign(sm.style, { left: px(FW - 520), top: px(FH - 190), fontSize: "76px", padding: "4px 30px", borderWidth: "8px", color: "#b3261a", borderColor: "#b3261a" });
    tl.fromTo(host, { opacity: 0, y: 90, rotation: 2.5 }, { opacity: 1, y: 0, rotation: -1, duration: 0.5, ease: "power3.out", immediateRender: false }, t0 + 0.02);
    tl.fromTo(lab, { opacity: 0, scale: 1.12, rotation: 1.5 }, { opacity: 1, scale: 1, rotation: 0, duration: 0.32, ease: "power3.out", immediateRender: false }, ta - 0.05);
    stamp(sm, ta - 0.1, -9);
    if (sb) tl.to(sb, { opacity: 1, duration: 0.3, immediateRender: false }, ta + 0.4);
    tl.to(host, { scale: 1.025, duration: Math.max(0.3, s.t1 - ta - 0.4), ease: "none", immediateRender: false }, ta + 0.4); };
  CHV.classic = (s, d) => B.chapter({ ...s, variant: "card", classic: true }, d);

  // kinetic (a) ink: chữ viết tay (Itim) hiện theo nét — viền chạy rồi tô, quét trái sang phải; dòng nhấn có nét gạch tay
  KNV.ink = (s, d) => { bg(s, d, 0.62);
    const it = s.items.map((q) => ({ ...q })), f = it.reduce((a, q) => (q.at < a.at ? q : a), it[0]);
    if (f.at - s.t0 > 2.0) f.at = s.t0 + 0.5;
    const sizes = it.map((q) => q.size || fsz(q.text, q.sm ? 64 : 138, 1640, 0.5)), total = sizes.reduce((a, b) => a + b * 1.5, 0), left = s.align === "l";
    let y = Math.max(110, 470 - total / 2);
    it.forEach((q, k) => { const fs = sizes[k], hh = fs * 1.5, est = [...q.text].length * fs * 0.47, xs = left ? 120 : 960 - est / 2, col = q.acc ? "var(--red)" : q.sm ? "#e6dccb" : LITE, LD = fs * 6;
      const svg = sv("svg", { viewBox: `0 0 ${W} ${hh}`, width: W, height: hh }, d); Object.assign(svg.style, { position: "absolute", left: "0", top: px(y), overflow: "visible" });
      const flt = sv("filter", { id: "inkw" + k + "_" + Math.round(s.t0 * 100), x: "-2%", y: "-10%", width: "104%", height: "120%" }, svg);
      sv("feTurbulence", { type: "fractalNoise", baseFrequency: "0.03", numOctaves: 2, seed: 4 + k, result: "n" }, flt); sv("feDisplacementMap", { in: "SourceGraphic", in2: "n", scale: 3.2 }, flt);
      const tx = sv("text", { x: left ? 120 : 960, y: fs * 1.08, "text-anchor": left ? "start" : "middle", "font-size": fs, "font-weight": 700, "stroke-width": 3, "stroke-linejoin": "round", "stroke-linecap": "round", filter: `url(#${flt.id})` }, svg);
      tx.textContent = q.text; Object.assign(tx.style, { fontFamily: "'Itim','Be Vietnam Pro',cursive", fill: col, stroke: col, fillOpacity: 0, strokeDasharray: LD, strokeDashoffset: LD });
      const dd = Math.max(0.5, Math.min(1.3, [...q.text].length * 0.055)), a = Math.max(0, q.at);
      tl.set(svg, { opacity: 0 }, 0); tl.set(svg, { opacity: 1 }, a - 0.02);
      tl.fromTo(svg, { clipPath: `inset(0px ${Math.max(0, W - xs - 20)}px 0px 0px)` }, { clipPath: "inset(0px 0px 0px 0px)", duration: dd, ease: "power1.inOut", immediateRender: false }, a);
      tl.to(tx, { strokeDashoffset: 0, duration: dd, ease: "power1.out", immediateRender: false }, a);
      tl.to(tx, { fillOpacity: 1, duration: 0.35, ease: "none", immediateRender: false }, a + dd * 0.75);
      if (q.acc) { const ue = est * 0.96, ux = left ? xs : 960 - ue / 2, u = sv("path", { d: `M${ux} ${fs * 1.3}C${ux + ue * 0.3} ${fs * 1.2} ${ux + ue * 0.6} ${fs * 1.4} ${ux + ue} ${fs * 1.26}`, fill: "none", "stroke-width": 6, "stroke-linecap": "round" }, svg); u.style.stroke = "var(--red)"; draw(u, a + dd * 0.85, 0.35); }
      y += hh; });
    common(s, d); };
  // kinetic (b) cutout: mỗi từ là một mẩu giấy cắt (nền/phông/góc nghiêng xen kẽ), dán bật vào theo lời; vẫn dễ đọc
  KNV.cutout = (s, d) => { bg(s, d, 0.62);
    const it = s.items.map((q) => ({ ...q })), f = it.reduce((a, q) => (q.at < a.at ? q : a), it[0]);
    if (f.at - s.t0 > 2.0) f.at = s.t0 + 0.5;
    const FONTS = ["var(--serif), Georgia, serif", "var(--sans), system-ui, sans-serif", "'JetBrains Mono', monospace", "var(--serif), Georgia, serif"];
    const PAPERS = [["var(--paper)", "#1b1714"], ["#f7f3ea", "#1b1714"], ["#1b1714", "var(--paper)"], ["var(--gold)", "#1b1714"]];
    const left = s.align === "l", sizes = it.map((q) => { const ws = vwords(q.text).length, ch = [...q.text].length;
      return q.size || Math.max(48, Math.min(q.sm ? 60 : 118, Math.floor((1640 - ws * 46) / (ch * 0.64)))); });
    const total = sizes.reduce((a, b) => a + b * 1.72, 0); let y = Math.max(110, 470 - total / 2), n = 0;
    it.forEach((q, k) => { const fs = sizes[k], row = abs("", "", d, { left: "120px", right: "120px", top: px(y), display: "flex", flexWrap: "wrap", justifyContent: left ? "flex-start" : "center", gap: px(fs * 0.12) + " " + px(fs * 0.16) }); realPaper(row);
      const ws = vwords(q.text); ws.forEach((w, j) => { const i = n++, acc = q.acc, pp = acc ? ["var(--red)", "#fff"] : PAPERS[(i + k) % 4], sc = el("span", "", esc(w), row);
        const rot = (((i * 37) % 7) - 3) * 0.9, dy = (((i * 53) % 5) - 2) * 4;
        Object.assign(sc.style, { position: "relative", display: "inline-block", padding: `${fs * 0.05}px ${fs * 0.2}px`, fontFamily: FONTS[(i * 3 + k) % 4], fontWeight: 900, fontSize: px(fs), lineHeight: 1.1, whiteSpace: "nowrap", color: pp[1], background: pp[0], borderRadius: ((i % 3) + 1) + "px", boxShadow: pp[0] === "#1b1714" ? "inset 0 0 0 3px rgba(239,228,203,.6)" : "none", opacity: 0, clipPath: i % 2 ? "polygon(0 4%,100% 0,98% 100%,2% 96%)" : "polygon(1% 0,100% 5%,99% 95%,0 100%)" });
        tl.fromTo(sc, { opacity: 0, scale: 1.35, rotation: rot * 4, y: dy - 30 }, { opacity: 1, scale: 1, rotation: rot, y: dy, duration: 0.22, ease: "back.out(1.8)", immediateRender: false }, Math.max(0, q.at) + j * 0.07); });
      y += fs * 1.72; });
    common(s, d); };

  /* ---------- quote: trích dẫn gõ máy chữ ----------
     dy=true -> nhãn "DIỄN Ý" (không phải nguyên văn). sfx: key mỗi ký tự (tối đa 40) từ at trong typeDur */
  B.quote = (s, d) => {
    if (s.variant && s.variant !== "type") { if (!QTV[s.variant]) throw new Error("quote variant lạ: " + s.variant); return QTV[s.variant](s, d); }
    bg(s, d, 0.8);
    const pp = el("div", "qpaper", null, d); el("div", "qm", "“", pp); if (s.dy || s.lbl) el("div", "dy", s.lbl || "DIỄN Ý", pp);
    const qt = el("div", "qt", null, pp); const L = [...s.text].length; qt.style.fontSize = px(C.theme === "lab" ? (L < 30 ? 76 : L < 70 ? 58 : L < 140 ? 46 : 36) : L < 70 ? 50 : L < 140 ? 40 : 32);
    if (s.quoteKinetic) {
      qt.textContent = s.text;
      const from = { opacity: 0 };
      if (s.fx === "blur") from.filter = "blur(8px)";
      if (s.fx === "mask-reveal-up") from.y = 12;
      if (s.fx === "shimmer-sweep") from.scale = 0.98;
      if (s.fx === "per-word-crossfade") from.y = -8;
      if (s.fx === "soft-rise") from.y = 18;
      if (s.fx === "soft-zoom") from.scale = 1.02;
      if (s.fx === "soft-drift") from.x = -12;
      if (s.fx === "soft-blur") from.filter = "blur(4px)";
      tl.fromTo(qt, from, { opacity: 1, filter: "blur(0px)", x: 0, y: 0, scale: 1,
        duration: Math.max(1, s.typeDur || 1), ease: "sine.out", immediateRender: false }, s.at);
    } else {
      const spans = [...s.text].map((ch) => el("span", null, esc(ch), qt));
      spans.forEach((sp, k) => tl.set(sp, { opacity: 1 }, s.at + (k / L) * s.typeDur));
    }
    if (s.by) { const by = el("div", "by", "— " + esc(s.by), pp); tl.to(by, { opacity: 1, duration: 0.3 }, s.at - s.t0 > 2.0 ? s.t0 + 0.6 : s.at + s.typeDur); }
    // radio: câu này đọc bằng GIỌNG TRÍCH lọc radio -> sóng âm + nhãn "giọng đọc minh hoạ" (không phải băng ghi âm thật)
    if (s.radio) { el("div", "vt", "GIỌNG ĐỌC MINH HỌA", pp); const wv = el("div", "qwave", null, pp), bars = [];
      for (let k = 0; k < 18; k++) bars.push(el("i", null, null, wv));
      const a = s.voiceAt ?? s.at - 0.2, z = Math.min(s.t1, s.voiceEnd ?? s.at + s.typeDur / 0.75);
      for (let t = a; t < z; t += 0.1) bars.forEach((b) => tl.to(b, { scaleY: 0.15 + rnd() * 0.85, duration: 0.1, ease: "none" }, t));
      tl.to(bars, { scaleY: 0.12, duration: 0.2 }, z); }
    tl.fromTo(pp, { opacity: 0, y: 80, rotation: 1.5 }, { opacity: 1, y: 0, rotation: -1, duration: 0.45, ease: "power3.out", immediateRender: false }, s.t0);
    tl.to(pp, { scale: 1.03, duration: Math.max(0.2, s.t1 - s.t0 - 0.45), ease: "none" }, s.t0 + 0.45);
    common(s, d);
  };

  /* ---------- org: sơ đồ "gia đình" — nút theo tầng, dây nối vẽ khi nút hiện ----------
     nodes [{id, t, s, p (id cha), at, cls: top|acc}]. sfx: mỗi node.at -> tick + thud nhẹ */
  B.org = (s, d) => {
    bg(s, d, 0.8);
    const depth = {}, byLv = {};
    s.nodes.forEach((q) => { depth[q.id] = q.p ? depth[q.p] + 1 : 0; (byLv[depth[q.id]] = byLv[depth[q.id]] || []).push(q); });
    const lv = Object.keys(byLv).length, y0 = s.y0 ?? 150, gy = Math.min(200, (820 - y0) / Math.max(1, lv - 1 || 1));
    const pos = {};
    Object.entries(byLv).forEach(([L, arr]) => { const n = arr.length, span = Math.min(1700, n * 420); arr.forEach((q, k) => { pos[q.id] = { x: W / 2 - span / 2 + span * (k + 0.5) / n, y: y0 + L * gy }; }); });
    const svg = sv("svg", { class: "layer", viewBox: `0 0 ${W} ${H}` }, d);
    s.nodes.forEach((q) => {
      const P = pos[q.id], e = el("div", "onode" + (q.cls ? " " + q.cls : ""), `<div class="t">${esc(q.t)}</div>${q.s ? `<div class="s">${esc(q.s)}</div>` : ""}`, d);
      Object.assign(e.style, { left: px(P.x), top: px(P.y) });
      tl.fromTo(e, { opacity: 0, y: -20, scale: 0.9 }, { opacity: 1, y: 0, scale: 1, duration: 0.3, ease: "back.out(2)", immediateRender: false }, q.at);
      if (q.p) { const A = pos[q.p], ln = sv("path", { d: `M${A.x} ${A.y + 86} C${A.x} ${A.y + 86 + gy * 0.4} ${P.x} ${P.y - gy * 0.4} ${P.x} ${P.y}`, class: "oline" }, svg); draw(ln, q.at - 0.25, 0.3); if (s.packets) flowDots(svg, ln, q.at + 0.1, (s.t1 || q.at + 3) - q.at - 0.1, 1.2); }
    });
    common(s, d);
  };

  /* ---------- explode: khối tách lớp 2.5D (không three.js) ----------
     layers = [{t, s?, at, acc?}] TỪ TRÊN XUỐNG; các tấm hình thoi xếp chồng rồi tách ra theo trục dọc (s.explodeAt, mặc định t0+0.8), nhãn bên phải có đường dẫn.
     Hợp: cấu tạo một thứ (router, gói phí, sản phẩm tài chính), cơ chế nhiều tầng. Kỹ thuật cutaway/exploded học từ explainer-video (MIT), viết lại bằng SVG. Tất định. */
  B.explode = (s, d) => { bg(s, d, 0.85);
    const L = s.layers, n = L.length, svg = sv("svg", { class: "layer", viewBox: `0 0 ${W} ${H}` }, d), cx = 640, PW = 620, PH = 250, TH = 20, ytop = 250;
    const gapC = 30, gapX = Math.min(150, Math.floor(560 / Math.max(1, n - 1))), yb0 = ytop + (n - 1) * gapX + 20, ex = { e: 0 };
    if (s.title) { const tt = abs("", esc(s.title), d, { left: "120px", top: "104px", fontFamily: "var(--serif),serif", fontWeight: 900, fontSize: px(fsz(s.title, 56, 1300, 0.6)), color: "#efe4cb", opacity: 0 }); tl.to(tt, { opacity: 1, duration: 0.4 }, s.t0 + 0.2); }
    const ys = (k, e) => yb0 - (n - 1 - k) * (gapC + (gapX - gapC) * e) - ((n - 1) * gapX - (n - 1) * (gapC + (gapX - gapC) * e)) / 2;
    const plates = [];
    for (let k = n - 1; k >= 0; k--) { const q = L[k], g = sv("g", { opacity: 0 }, svg), acc = !!q.acc;
      const top = sv("polygon", { fill: acc ? "var(--red)" : "#2b2622", stroke: acc ? "#ffb0a0" : "#efe4cb", "stroke-width": 3, "stroke-linejoin": "round" }, g);
      const sl = sv("polygon", { fill: acc ? "#8f2a1e" : "#171310", stroke: "#efe4cb", "stroke-width": 2, "stroke-linejoin": "round" }, g), sr = sv("polygon", { fill: acc ? "#b73a29" : "#221d19", stroke: "#efe4cb", "stroke-width": 2, "stroke-linejoin": "round" }, g);
      const ln = sv("line", { stroke: acc ? "var(--red)" : "rgba(239,228,203,.55)", "stroke-width": 3, "stroke-dasharray": "3 9", opacity: 0 }, svg);
      const lb = abs("", `<div style="font-weight:900;font-size:${fsz(q.t, 44, 640, 0.6)}px;color:${acc ? "#ff6a52" : "#efe4cb"};white-space:nowrap">${esc(q.t)}</div>${q.s ? `<div class="mono" style="font-size:26px;letter-spacing:.1em;color:var(--dim);margin-top:4px;white-space:nowrap">${esc(q.s)}</div>` : ""}`, d, { left: "1230px", width: "640px", opacity: 0 });
      plates.push({ k, g, top, sl, sr, ln, lb }); tl.to(g, { opacity: 1, duration: 0.3 }, q.at); tl.to(lb, { opacity: 1, duration: 0.3 }, q.at + 0.15); tl.to(ln, { opacity: 1, duration: 0.2 }, q.at + 0.25); }
    const upd = () => plates.forEach((p) => { const y = ys(p.k, ex.e) + 100, a = [cx, y - PH / 2], r = [cx + PW / 2, y], b = [cx, y + PH / 2], l = [cx - PW / 2, y], f = (v) => v.map((z) => z.toFixed(1)).join(",");
      p.top.setAttribute("points", [a, r, b, l].map(f).join(" ")); p.sl.setAttribute("points", [l, b, [b[0], b[1] + TH], [l[0], l[1] + TH]].map(f).join(" ")); p.sr.setAttribute("points", [b, r, [r[0], r[1] + TH], [b[0], b[1] + TH]].map(f).join(" "));
      p.ln.setAttribute("x1", (r[0] + 8).toFixed(1)); p.ln.setAttribute("y1", y.toFixed(1)); p.ln.setAttribute("x2", 1210); p.ln.setAttribute("y2", y.toFixed(1)); p.lb.style.top = px(y - 30); });
    upd(); tl.to(ex, { e: 1, duration: 1.0, ease: "power3.inOut", onUpdate: upd }, s.explodeAt ?? s.t0 + 0.8);
    common(s, d);
  };

  /* ---------- ledger + bars: biến thể (s.variant), #876 đợt A ----------
     ledger: "book" (mặc định, Long cũ) = B.ledger bên dưới, không đổi byte | receipt (hoá đơn cuộn, dòng tổng đóng dấu) | register (máy tính tiền, số tổng nhảy) | notebook (sổ tay viết tay, khoanh tròn tổng)
     bars:   "columns" (mặc định, Long cũ) = B.bars bên trên | race (thanh ngang chạy đua) | pictograph (cột đồng xu/khối xếp chồng) | versus (hai cột đối đầu, đúng 2 mục)
     Cùng dữ liệu với kiểu cũ (rows/total/title; items/max/unit/label). Mọi chuyển động trên tl; không random/Date; màu theo biến look (--paper --red --gold --ink --dim). */
  const LGV = {}, BRV = {};
  const numParse = (str) => { const m = String(str).match(/[-−–]?\s*\d[\d.,]*/); if (!m) return null;
    let t = m[0].replace(/\s/g, ""); const neg = /^[-−–]/.test(t); t = t.replace(/^[-−–]/, ""); let x;
    if (t.includes(",")) x = parseFloat(t.replace(/\./g, "").replace(",", ".")); else if (/^\d{1,3}(\.\d{3})+$/.test(t)) x = parseInt(t.replace(/\./g, ""), 10); else x = parseFloat(t);
    if (isNaN(x)) return null; const dm = t.includes(",") ? t.split(",")[1].length : (/^\d{1,3}(\.\d{3})+$/.test(t) ? 0 : (t.split(".")[1] || "").length);
    return { v: neg ? -x : x, dp: dm, pre: String(str).slice(0, m.index), post: String(str).slice(m.index + m[0].length) }; };
  const numFmt = (x, dp) => { const [a, b] = Math.abs(x).toFixed(dp).split("."); return (x < 0 ? "−" : "") + a.replace(/\B(?=(\d{3})+(?!\d))/g, ".") + (b ? "," + b : ""); };
  const ledgerRows = (s) => [...(s.rows || []), ...(s.total ? [{ ...s.total, tot: true }] : [])];
  const ledgerEnter = (s, ctn, y0 = 60, rot = 0) => {   // vào / trôi / rời giống thẻ cũ (không khung chết); chỉ transform ở ctn
    tl.fromTo(ctn, { opacity: 0, y: y0, rotation: rot }, { opacity: 1, y: 0, rotation: 0, duration: 0.4, ease: EZ.softLand, immediateRender: false }, s.t0);
    tl.fromTo(ctn, { scale: 1 }, { scale: 1.03, duration: Math.max(0.5, s.t1 - s.t0 - 0.85), ease: "none", immediateRender: false }, s.t0 + 0.4);
    tl.fromTo(ctn, { y: 0 }, { y: -60, duration: 0.43, ease: EZ.accelExit, immediateRender: false }, s.t1 - 0.45); };

  // (a) hoá đơn / phiếu thu: dải giấy hẹp, dòng in dần, cuộn lên khi dài, dòng tổng đóng dấu viền đỏ
  LGV.receipt = (s, d) => { bg(s, d, 0.82);
    const rows = ledgerRows(s), n = rows.length, RW = 840, RH = 66, TH = 100, VH = 780, HEAD = s.title ? 140 : 56, X = (W - RW) / 2;
    const mxl = Math.max(...rows.map((r) => String(r.k).length + String(r.v).length + 3)), fs = Math.max(28, Math.min(34, Math.floor((RW - 96) / (mxl * 0.6))));
    const strip = abs("", "", d, { left: px(X), top: "100px", width: px(RW), height: px(VH), overflow: "hidden", background: "var(--paper)", color: "#1f1a15", boxShadow: "0 50px 120px rgba(0,0,0,.8)", opacity: 0 }); realPaper(strip);
    const roll = abs("", "", strip, { left: "0", top: "0", width: px(RW), height: px(HEAD + n * RH + TH + 80) });
    if (s.title) abs("", esc(s.title), roll, { left: "40px", right: "40px", top: "30px", textAlign: "center", fontFamily: "var(--serif),serif", fontWeight: 900, whiteSpace: "nowrap", fontSize: px(fsz(s.title, 48, RW - 80, 0.62)) });
    abs("", "", roll, { left: "40px", right: "40px", top: px(HEAD - 18), borderTop: "4px dashed rgba(31,26,21,.55)" });
    abs("", "", strip, { left: "0", right: "0", bottom: "0", height: "22px", background: "linear-gradient(135deg, transparent 50%, #060505 50%) 0 0/24px 22px repeat-x, linear-gradient(225deg, transparent 50%, #060505 50%) 0 0/24px 22px repeat-x" });
    let prev = 0, ring = null;
    rows.forEach((r, k) => { const tot = !!r.tot, y = HEAD + k * RH + (tot ? 14 : 0), h = tot ? TH : RH, t = Math.max(0, r.at - 0.12);
      const e = abs("", `<span style="overflow:hidden;text-overflow:ellipsis">${esc(r.k)}</span><span>${esc(r.v)}</span>`, roll, { left: "48px", right: "48px", top: px(y), height: px(h), display: "flex", justifyContent: "space-between", alignItems: "center", gap: "20px", whiteSpace: "nowrap", fontFamily: "'JetBrains Mono',monospace", fontWeight: tot ? 900 : 700, fontSize: px(tot ? Math.min(fs + 10, Math.floor((RW - 130) / ((String(r.k).length + String(r.v).length) * 0.62))) : fs), borderTop: tot ? "4px dashed rgba(31,26,21,.55)" : "0", opacity: 0 });
      const vv = e.children[1]; tl.fromTo(e, { opacity: 0, y: 22 }, { opacity: 1, y: 0, duration: 0.25, ease: "power3.out", immediateRender: false }, t);
      if (!tot) { tl.set(vv, { opacity: 0 }, 0); tl.set(vv, { opacity: 1 }, r.at + 0.07); }
      const off = Math.max(0, y + h + 50 - VH);
      if (off > prev) { tl.fromTo(roll, { y: -prev }, { y: -off, duration: 0.3, ease: "power2.out", immediateRender: false }, Math.max(0, t - 0.05)); prev = off; }
      if (tot) { const fsT = Math.min(fs + 10, Math.floor((RW - 130) / ((String(r.k).length + String(r.v).length) * 0.62))), len = String(r.v).length * fsT * 0.6 + 34;
        ring = abs("", "", roll, { right: "30px", top: px(y + 6), width: px(len + 20), height: px(h - 12), border: "7px double var(--red)", borderRadius: "12px", opacity: 0, transformOrigin: "50% 50%" });
        tl.fromTo(ring, { opacity: 0, scale: 1.8, rotation: -9 }, { opacity: 0.92, scale: 1, rotation: -3, duration: 0.22, ease: "power4.in", immediateRender: false }, r.at);
        tl.fromTo(ring, { scale: 1 }, { scale: 1.06, duration: 0.14, ease: "power2.out", immediateRender: false }, r.at + 0.24);
        tl.fromTo(ring, { scale: 1.06 }, { scale: 1, duration: 0.35, ease: EZ.softLand, immediateRender: false }, r.at + 0.38); } });
    ledgerEnter(s, strip); common(s, d); };

  // (b) máy tính tiền: cuộn băng in từng dòng bên trái, màn hình LCD bên phải cộng dồn; dòng tổng làm số nhảy
  LGV.register = (s, d) => { bg(s, d, 0.82);
    const rows = ledgerRows(s), n = rows.length, TX = 130, TW = 760, VH = 720, TOP = 130, HEAD = s.title ? 120 : 40, RH = Math.min(76, Math.floor((VH - HEAD - 50) / n));
    const mxl = Math.max(...rows.map((r) => String(r.k).length + String(r.v).length + 4)), fs = Math.max(26, Math.min(36, Math.floor((TW - 80) / (mxl * 0.6))));
    const tape = abs("", "", d, { left: px(TX), top: px(TOP), width: px(TW), height: px(VH), background: "var(--paper)", color: "var(--ink)", boxShadow: "0 50px 120px rgba(0,0,0,.8)", overflow: "hidden", opacity: 0 });
    if (s.title) abs("", esc(s.title), tape, { left: "36px", right: "36px", top: "26px", textAlign: "center", fontFamily: "var(--serif),serif", fontWeight: 900, whiteSpace: "nowrap", fontSize: px(fsz(s.title, 46, TW - 72, 0.62)) });
    const num = rows.map((r) => numParse(r.v)), tp = s.total ? num[n - 1] : null, body = s.total ? num.slice(0, n - 1) : num;
    let acc = 0, run = []; body.forEach((p) => { acc += p ? p.v : 0; run.push(acc); });
    const dp = Math.max(0, ...num.filter(Boolean).map((p) => p.dp)), okAdd = !!tp && body.length > 0 && body.every(Boolean) && Math.abs(acc - tp.v) <= Math.max(0.5, Math.abs(tp.v) * 0.005);
    const post = tp ? tp.post : "", pre = tp ? tp.pre : "";
    const texts = rows.map((r, k) => (r.tot ? String(r.v) : okAdd ? pre + numFmt(run[k], dp) + post : String(r.v)));
    const cal = abs("", "", d, { left: "960px", top: px(TOP + 20), width: "820px", height: "680px", borderRadius: "36px", background: "linear-gradient(180deg,#2c2723,#14110f)", border: "3px solid rgba(239,228,203,.28)", boxShadow: "0 50px 120px rgba(0,0,0,.8)", opacity: 0 });
    const lcd = abs("", "", cal, { left: "36px", right: "36px", top: "36px", height: "200px", borderRadius: "14px", background: "#0b0e0c", boxShadow: "inset 0 0 0 3px rgba(239,228,203,.2)", overflow: "hidden" });
    abs("mono", okAdd ? "CỘNG DỒN" : "NHẬP", lcd, { left: "22px", top: "14px", fontSize: "22px", letterSpacing: ".2em", color: "var(--dim)", fontWeight: 700 });
    const spans = [["0", 1]].concat(texts.map((t, k) => [t, 0])).map(([t], j) => { const fl = Math.max(46, Math.min(110, Math.floor(700 / (Math.max(1, t.length) * 0.62))));
      return abs("", esc(t), lcd, { right: "28px", bottom: "20px", fontFamily: "'JetBrains Mono',monospace", fontWeight: 900, fontSize: px(fl), lineHeight: "1", whiteSpace: "nowrap", color: j === n && s.total ? "var(--red)" : "var(--gold)", opacity: j === 0 ? 1 : 0, transformOrigin: "100% 60%" }); });
    const keyEls = []; [["7", "8", "9", "÷"], ["4", "5", "6", "×"], ["1", "2", "3", "−"], ["0", ",", "=", "+"]].forEach((row, ri) => row.forEach((kt, ci) => {
      const kk = abs("", kt, cal, { left: px(36 + ci * 190), top: px(266 + ri * 100), width: "166px", height: "80px", borderRadius: "16px", background: "linear-gradient(180deg,#3a342e,#25201c)", color: "#d8cfbf", fontFamily: "'JetBrains Mono',monospace", fontWeight: 700, fontSize: "40px", textAlign: "center", lineHeight: "80px" }); keyEls.push(kk); }));
    const kPlus = keyEls[15], kEq = keyEls[14];
    rows.forEach((r, k) => { const tot = !!r.tot, y = HEAD + k * RH + (tot ? 8 : 0), t = Math.max(0, r.at - 0.12);
      const e = abs("", `<span style="color:var(--dim)">${tot ? "=" : "+"}</span><span style="flex:1;overflow:hidden;text-overflow:ellipsis;padding:0 14px">${esc(r.k)}</span><span>${esc(r.v)}</span>`, tape, { left: "36px", right: "36px", top: px(y), height: px(RH), display: "flex", alignItems: "center", whiteSpace: "nowrap", fontFamily: "'JetBrains Mono',monospace", fontWeight: tot ? 900 : 700, fontSize: px(tot ? fs + 6 : fs), borderTop: tot ? "4px double var(--ink)" : "0", opacity: 0 });
      tl.fromTo(e, { opacity: 0, clipPath: "inset(0% 0% 100% 0%)" }, { opacity: 1, clipPath: "inset(0% 0% 0% 0%)", duration: 0.22, ease: "none", immediateRender: false }, t);
      tl.set(spans[k], { opacity: 0 }, r.at + 0.07); tl.set(spans[k + 1], { opacity: 1 }, r.at + 0.07);
      const key = tot ? kEq : kPlus; tl.fromTo(key, { background: "linear-gradient(180deg,#3a342e,#25201c)" }, { background: tot ? "var(--red)" : "var(--gold)", duration: 0.08, immediateRender: false }, r.at);
      tl.to(key, { background: "linear-gradient(180deg,#3a342e,#25201c)", duration: 0.3, immediateRender: false }, r.at + 0.14);
      if (tot) { tl.fromTo(spans[k + 1], { scale: 0.7 }, { scale: 1.12, duration: 0.2, ease: "power3.out", immediateRender: false }, r.at + 0.07);
        tl.fromTo(spans[k + 1], { scale: 1.12 }, { scale: 1, duration: 0.5, ease: EZ.bounceHard, immediateRender: false }, r.at + 0.27); } });
    ledgerEnter(s, tape, 50); ledgerEnter(s, cal, 70); common(s, d); };

  // (c) sổ tay viết tay: giấy kẻ dòng + lề đỏ + lỗ gáy, dòng "viết" từ trái sang, tổng khoanh tròn bằng nét tay
  LGV.notebook = (s, d) => { bg(s, d, 0.82);
    const rows = ledgerRows(s), n = rows.length, PW = 1180, PH = 780, HEAD = s.title ? 130 : 50, RH = Math.min(84, Math.floor((PH - HEAD - 50) / (n + 0.3)));
    const mk = Math.max(...rows.map((r) => String(r.k).length)), mv = Math.max(...rows.map((r) => String(r.v).length)), fs = Math.max(30, Math.min(48, Math.floor(RH * 0.62), Math.floor(820 / (mk * 0.5 + mv * 0.6 + 2))));
    const pg = abs("", "", d, { left: px((W - PW) / 2), top: "100px", width: px(PW), height: px(PH), background: `var(--paper) repeating-linear-gradient(0deg, transparent 0 ${RH - 3}px, rgba(70,110,170,.38) ${RH - 3}px ${RH}px)`, backgroundPosition: `0 ${HEAD + 8}px`, backgroundRepeat: "no-repeat", boxShadow: "0 50px 120px rgba(0,0,0,.8)", borderRadius: "6px 14px 14px 6px", color: "var(--ink)", opacity: 0 });
    pg.style.backgroundSize = `100% ${n * RH + 6}px`; pg.style.backgroundImage = `repeating-linear-gradient(0deg, transparent 0 ${RH - 3}px, rgba(70,110,170,.38) ${RH - 3}px ${RH}px)`; pg.style.backgroundColor = "var(--paper)";
    abs("", "", pg, { left: "128px", top: "0", width: "3px", height: px(PH), background: "var(--red)", opacity: 0.6 });
    for (let k = 0; k < 8; k++) abs("", "", pg, { left: "34px", top: px(46 + k * 96), width: "30px", height: "30px", borderRadius: "50%", background: "#14110f", boxShadow: "inset 0 3px 6px rgba(0,0,0,.6)" });
    if (s.title) { const tt = abs("", esc(s.title), pg, { left: "170px", right: "60px", top: "28px", fontFamily: "var(--serif),serif", fontStyle: "italic", fontWeight: 900, whiteSpace: "nowrap", fontSize: px(fsz(s.title, 54, PW - 240, 0.6)) });
      tl.fromTo(tt, { clipPath: "inset(0% 100% 0% 0%)" }, { clipPath: "inset(0% 0% 0% 0%)", duration: 0.45, ease: "none", immediateRender: false }, s.t0 + 0.25); }
    const svg = sv("svg", { viewBox: `0 0 ${PW} ${PH}`, width: PW, height: PH }, pg); Object.assign(svg.style, { position: "absolute", left: "0", top: "0", overflow: "visible" });
    rows.forEach((r, k) => { const tot = !!r.tot, y = HEAD + k * RH, t = Math.max(0, r.at - 0.12), fsr = tot ? Math.min(fs + 8, 56) : fs;
      const e = abs("", `<span style="font-family:var(--serif),serif;font-style:italic;font-weight:700;white-space:nowrap">${esc(r.k)}</span><i style="flex:1;border-bottom:3px dotted rgba(31,26,21,.4);margin:0 14px 10px"></i><span style="font-family:'JetBrains Mono',monospace;font-weight:900;white-space:nowrap">${esc(r.v)}</span>`, pg, { left: "164px", right: "70px", top: px(y), height: px(RH), display: "flex", alignItems: "baseline", paddingTop: px(Math.round(RH * 0.12)), fontSize: px(fsr), lineHeight: "1.1", transformOrigin: "0% 100%", opacity: 0 });
      tl.set(e, { rotation: ((k * 37) % 5 - 2) * 0.3 }, 0);
      tl.fromTo(e, { opacity: 0, clipPath: "inset(-10% 100% -10% 0%)" }, { opacity: 1, clipPath: "inset(-10% 0% -10% 0%)", duration: 0.4, ease: "none", immediateRender: false }, t);
      if (tot) { const wv = String(r.v).length * fsr * 0.6, cx = PW - 70 - wv / 2, cy = y + RH - fsr * 0.45, rx = wv / 2 + 36, ry = fsr * 0.78, pts = [];
        for (let i = 0; i <= 44; i++) { const th = -2.6 + i / 44 * (2 * Math.PI + 0.55), w = 1 + 0.045 * Math.sin(th * 3 + 1) + 0.03 * i / 44; pts.push(`${(cx + rx * w * Math.cos(th)).toFixed(1)} ${(cy + ry * w * Math.sin(th)).toFixed(1)}`); }
        const ring = sv("path", { d: "M" + pts.join(" L"), fill: "none", stroke: "var(--red)", "stroke-width": 7, "stroke-linecap": "round", "stroke-linejoin": "round" }, svg); draw(ring, r.at + 0.1, 0.55, "power2.out");
        const ul = sv("path", { d: `M${cx - rx} ${y + RH + 6} q${rx} 8 ${rx * 2} -2 M${cx - rx + 14} ${y + RH + 20} q${rx} 8 ${rx * 2 - 24} -2`, fill: "none", stroke: "var(--red)", "stroke-width": 5, "stroke-linecap": "round" }, svg); draw(ul, r.at + 0.62, 0.4, "power1.out"); } });
    ledgerEnter(s, pg, 70, 1.5); common(s, d); };

  const barsTail = (s, d, ch) => {   // vào / trôi / nhãn cảnh: giống bars cũ
    tl.fromTo(ch, { opacity: 0, y: 24 }, { opacity: 1, y: 0, duration: 0.3, ease: EZ.softLand, immediateRender: false }, s.t0);
    tl.fromTo(ch, { scale: 1 }, { scale: 1.025, duration: Math.max(0.5, s.t1 - s.t0 - 0.3), ease: "none", immediateRender: false }, s.t0 + 0.3);
    if (s.label && typeof s.label === "object") { const txt = [s.label.k, s.label.v, s.label.s].filter(Boolean).join(" · ");
      const cap = el("div", "mono", esc(txt), ch); Object.assign(cap.style, { position: "absolute", left: "0", top: "-4px", fontSize: px(fsz(txt, 22, 1600, 0.74)), letterSpacing: ".14em", color: "var(--dim)", whiteSpace: "nowrap", opacity: 0 });
      tl.to(cap, { opacity: 1, duration: 0.3 }, s.label.at ?? s.t0 + 0.4); } else common(s, d); };
  const barsHead = (s, d) => { const ch = el("div", "bch", null, d); if (s.title) el("div", "t", esc(s.title), ch); if (s.unit) el("div", "u", esc(s.unit), ch); return ch; };
  const barVal = (ch, q, left, w, bottom, fs) => { const v = el("div", "bv2", esc(lblOf(q)), ch); Object.assign(v.style, { left: px(left), width: px(w), bottom: bottom == null ? "" : px(bottom), fontSize: px(fs) }); return v; };
  const barGrad = (q) => (q.acc ? "linear-gradient(180deg, #ff6a52, var(--red))" : "linear-gradient(180deg, #f1e7d3, #b9ab93)");

  // (a) thanh ngang chạy đua: mỗi mục một làn, thanh lao từ trái, số ở mũi thanh
  BRV.race = (s, d) => { bg(s, d, 0.8); const ch = barsHead(s, d), items = s.items, n = items.length, mx = s.max || Math.max(...items.map((q) => q.v)),
      RH = Math.min(104, Math.floor(590 / n)), BH = Math.floor(RH * 0.62), LW = 340, BX = 370, BW = 1000, y0 = Math.floor((620 - n * RH) / 2) + 14;
    abs("", "", ch, { left: px(BX - 3), top: px(y0 - 8), width: "4px", height: px(n * RH + 8), background: "rgba(239,228,203,.5)" });
    items.forEach((q, k) => { const y = y0 + k * RH, w = Math.max(6, BW * q.v / mx), t = q.at;
      abs("", "", ch, { left: px(BX), top: px(y + RH / 2 - 1), width: px(BW + 80), height: "2px", background: "rgba(239,228,203,.1)" });
      const kk = abs("", esc(q.k), ch, { left: "0", width: px(LW), top: px(y + (RH - BH) / 2), height: px(BH), display: "flex", alignItems: "center", justifyContent: "flex-end", textAlign: "right", fontFamily: "'JetBrains Mono',monospace", fontWeight: 700, color: "#d8cfbf", whiteSpace: "nowrap", opacity: 0, fontSize: px(Math.min(30, fsz(q.k, 30, LW, 0.62))) });
      tl.to(kk, { opacity: 1, duration: 0.2 }, s.t0 + 0.1 + k * 0.05);
      const b = abs("", "", ch, { left: px(BX), top: px(y + (RH - BH) / 2), width: px(w), height: px(BH), background: q.acc ? "var(--red)" : barGrad(q).replace("180deg", "90deg"), borderRadius: "0 8px 8px 0", transformOrigin: "0% 50%", transform: "scaleX(0)" });
      tl.to(b, { scaleX: 1, duration: 0.7, ease: "power3.out" }, t);
      const v = barVal(ch, q, BX + w + 18, 330, null, 44); v.style.textAlign = "left"; v.style.top = px(y + (RH - 56) / 2); v.style.lineHeight = "56px";
      tl.fromTo(v, { opacity: 0, x: -30 }, { opacity: 1, x: 0, duration: 0.3, ease: "power3.out", immediateRender: false }, t + 0.5);
      if (q.acc) { tl.fromTo(v, { scale: 1 }, { scale: 1.14, duration: 0.14, ease: "power2.out", immediateRender: false }, t + 0.7); v.style.transformOrigin = "0% 50%";
        tl.fromTo(v, { scale: 1.14 }, { scale: 1, duration: 0.4, ease: EZ.softLand, immediateRender: false }, t + 0.84); } });
    barsTail(s, d, ch); };

  // (b) cột tượng hình: cột xếp chồng đồng xu (hoặc khối, s.icon:"block"); cùng số: mỗi đồng = một bước tròn, nhãn vẫn ghi số thật
  BRV.pictograph = (s, d) => { bg(s, d, 0.8); const ch = barsHead(s, d); el("div", "base", null, ch);
    const items = s.items, n = items.length, mx = s.max || Math.max(...items.map((q) => q.v)), slot = 1620 / n, bw = Math.min(150, slot * 0.6), MAXU = 12, HU = 36, block = s.icon === "block";
    const raw = mx / MAXU, pw = Math.pow(10, Math.floor(Math.log10(raw))), step = items.every((q) => Number.isInteger(q.v)) && mx <= MAXU ? 1 : [1, 2, 5, 10].map((m) => m * pw).find((x) => x >= raw);
    const lg = abs("", "", ch, { right: "0", top: "-4px" }); const ico = abs("", "", lg, { left: "0", top: "6px", width: "30px", height: block ? "24px" : "16px", background: "linear-gradient(180deg,#f6e3a4,var(--gold))", borderRadius: block ? "3px" : "50%" });
    abs("mono", "= " + numFmt(step, step < 1 ? 1 : 0) + (s.unit ? " " + esc(s.unit) : ""), lg, { left: "42px", top: "0", fontSize: "26px", whiteSpace: "nowrap", color: "#d8cfbf", fontWeight: 700 }); lg.style.width = "260px"; lg.style.height = "36px"; lg.style.left = ""; lg.style.right = "0"; if (s.unit) ch.querySelector(".u").style.display = "none";
    items.forEach((q, k) => { const x = slot * k + slot / 2, c = Math.max(1, Math.round(q.v / step)), kk = el("div", "bk", esc(q.k), ch); Object.assign(kk.style, { left: px(x - 150), width: "300px" });
      tl.to(kk, { opacity: 1, duration: 0.2 }, s.t0 + 0.1 + k * 0.05);
      for (let j = 0; j < c; j++) { const cn = abs("", "", ch, { left: px(x - bw / 2), bottom: px(63 + j * HU), width: px(bw), height: px(HU - 3), opacity: 0,
          background: q.acc ? "linear-gradient(180deg,#ff8a70,var(--red))" : block ? "linear-gradient(180deg,#f1e7d3,#b9ab93)" : "linear-gradient(180deg,#f6e3a4,var(--gold))",
          borderRadius: block ? "4px" : `${bw / 2}px / ${(HU - 3) / 2}px`, boxShadow: "inset 0 -5px 0 rgba(0,0,0,.28), inset 0 3px 0 rgba(255,255,255,.35)" });
        tl.fromTo(cn, { opacity: 0, y: -430 }, { opacity: 1, y: 0, duration: 0.3, ease: "power2.in", immediateRender: false }, q.at + j * 0.045); }
      const tv = q.at + (c - 1) * 0.045 + 0.3, v = barVal(ch, q, x - 150, 300, 63 + c * HU + 8, 44);
      tl.fromTo(v, { opacity: 0, y: 20 }, { opacity: 1, y: 0, duration: 0.3, ease: "power3.out", immediateRender: false }, tv);
      if (q.acc) { tl.fromTo(v, { scale: 1 }, { scale: 1.14, duration: 0.14, ease: "power2.out", immediateRender: false }, tv + 0.15);
        tl.fromTo(v, { scale: 1.14 }, { scale: 1, duration: 0.4, ease: EZ.softLand, immediateRender: false }, tv + 0.29); } });
    barsTail(s, d, ch); };

  // (c) hai cột đối đầu (đúng 2 mục): cột to hai bên, vạch đứt ở đỉnh cột cao, nhãn "gấp N lần" nổi lên cuối
  BRV.versus = (s, d) => { bg(s, d, 0.8); const ch = barsHead(s, d); el("div", "base", null, ch);
    const it = s.items.slice(0, 2), mx = s.max || Math.max(it[0].v, it[1].v), CW = 330, HM = 440, cx = [490, 1130], hh = it.map((q) => Math.max(4, HM * q.v / mx));
    it.forEach((q, k) => { const x = cx[k], kk = el("div", "bk", esc(q.k), ch); Object.assign(kk.style, { left: px(x - 220), width: "440px", fontSize: px(Math.min(38, fsz(q.k, 38, 430, 0.62))), color: "#fff" });
      tl.to(kk, { opacity: 1, duration: 0.2 }, s.t0 + 0.1 + k * 0.05);
      const b = el("div", "bb" + (q.acc ? " acc" : ""), null, ch); Object.assign(b.style, { left: px(x - CW / 2), width: px(CW), height: px(hh[k]) }); tl.to(b, { scaleY: 1, duration: 0.6, ease: "power3.out" }, q.at);
      const v = barVal(ch, q, x - 200, 400, 63 + hh[k] + 10, 64); tl.fromTo(v, { opacity: 0, y: 20 }, { opacity: 1, y: 0, duration: 0.3, ease: "power3.out", immediateRender: false }, q.at + 0.4);
      if (q.acc) { tl.fromTo(v, { scale: 1 }, { scale: 1.12, duration: 0.14, ease: "power2.out", immediateRender: false }, q.at + 0.55); tl.fromTo(v, { scale: 1.12 }, { scale: 1, duration: 0.4, ease: EZ.softLand, immediateRender: false }, q.at + 0.69); } });
    abs("mono", "VS", ch, { left: px((cx[0] + cx[1]) / 2 - 60), width: "120px", bottom: "78px", textAlign: "center", fontSize: "40px", fontWeight: 900, letterSpacing: ".12em", color: "var(--dim)" });
    const hi = hh[0] >= hh[1] ? 0 : 1, lo = 1 - hi, lowV = Math.min(it[0].v, it[1].v), ratio = lowV > 0 ? Math.max(it[0].v, it[1].v) / lowV : 0;
    if (ratio >= 1.3) { const ta = Math.max(it[0].at, it[1].at) + 0.75, gl = cx[0] + CW / 2, gr = cx[1] - CW / 2, gc = (gl + gr) / 2;
      const dash = (bottom) => abs("", "", ch, { left: px(gl + 6), width: px(gr - gl - 12), bottom: px(bottom), height: "0px", borderTop: "4px dashed var(--gold)", opacity: 0 });
      const l1 = dash(63 + hh[hi]), l2 = dash(63 + hh[lo]);
      const br = abs("", "", ch, { left: px(gc - 2), width: "4px", bottom: px(63 + hh[lo]), height: px(Math.max(0, hh[hi] - hh[lo])), background: "var(--gold)", opacity: 0, transformOrigin: "50% 100%" });
      const txt = "gấp " + numFmt(ratio, ratio < 10 ? 1 : 0).replace(",0", "") + " lần", rt = abs("", esc(txt), ch, { left: px(gc - 200), width: "400px", bottom: px(63 + hh[hi] + 14), textAlign: "center", fontFamily: "var(--serif),serif", fontWeight: 900, fontSize: "52px", color: "var(--gold)", whiteSpace: "nowrap", opacity: 0 });
      tl.to([l1, l2], { opacity: 1, duration: 0.25 }, ta); tl.fromTo(br, { opacity: 0, scaleY: 0 }, { opacity: 1, scaleY: 1, duration: 0.35, ease: "power2.out", immediateRender: false }, ta);
      tl.fromTo(rt, { opacity: 0, scale: 0.6 }, { opacity: 1, scale: 1, duration: 0.45, ease: "back.out(2)", immediateRender: false }, ta + 0.2); }
    barsTail(s, d, ch); };

  // (d) gap: hai đường xuất phát cùng một mốc rồi tách nhau (kỹ thuật "divergence", explainer-video, MIT; viết lại).
  // đúng 2 mục; items[k] = {k, v: chỉ số cuối (mốc đầu = s.base, mặc định 100), at, acc}; s.yearA / s.yearB nhãn trục. Chỉ ghi tay "variant": "gap".
  BRV.gap = (s, d) => { bg(s, d, 0.8); const ch = barsHead(s, d), it = s.items.slice(0, 2), W0 = 1620, H0 = 520, x0 = 40, x1 = 1330, base = s.base ?? 100;
    const mx = s.max || Math.max(base, it[0].v, it[1].v), Y = (v) => 40 + (H0 - 100) * (1 - v / mx), yb = Y(base);
    const svg = sv("svg", { viewBox: `0 0 ${W0} ${H0}`, width: W0, height: H0, style: "position:absolute;left:0;top:0;overflow:visible" }, ch);
    sv("line", { x1: x0, y1: yb, x2: x1, y2: yb, stroke: "rgba(239,228,203,.35)", "stroke-width": 2, "stroke-dasharray": "10 12" }, svg);
    const ys = it.map((q) => Y(q.v)); if (Math.abs(ys[0] - ys[1]) < 70) { const hi = ys[0] <= ys[1] ? 0 : 1; ys[hi] -= (70 - Math.abs(ys[0] - ys[1])) * 0.5; ys[1 - hi] += (70 - Math.abs(ys[0] - ys[1])) * 0.5; }
    const ta = it.map((q) => q.at);
    it.forEach((q, k) => { const ye = Y(q.v), dd = `M${x0} ${yb} C${x0 + 520} ${yb} ${x1 - 560} ${ye + (yb - ye) * 0.12} ${x1} ${ye}`;
      const path = sv("path", { d: dd, fill: "none", stroke: q.acc ? "var(--red)" : "#efe4cb", "stroke-width": q.acc ? 9 : 7, "stroke-linecap": "round" }, svg);
      draw(path, Math.max(s.t0, ta[k] - 1.3), 1.3, "power2.inOut");
      const dot = sv("circle", { cx: x1, cy: ye, r: 13, fill: q.acc ? "var(--red)" : "#efe4cb", opacity: 0 }, svg); tl.to(dot, { opacity: 1, duration: 0.15 }, ta[k]);
      const v = barVal(ch, q, x1 + 34, 280, null, 64); v.style.bottom = ""; v.style.top = px(ys[k] - 78); v.style.textAlign = "left"; v.style.opacity = 0; v.style.color = q.acc ? "#ff6a52" : "#efe4cb";
      const kk = el("div", "bk", esc(q.k), ch); Object.assign(kk.style, { left: px(x1 + 34), width: "300px", top: px(ys[k] + 4), textAlign: "left", fontSize: "30px", opacity: 0 });
      tl.fromTo(v, { opacity: 0, x: -14 }, { opacity: 1, x: 0, duration: 0.3, ease: "power3.out", immediateRender: false }, ta[k]); tl.to(kk, { opacity: 1, duration: 0.25 }, ta[k] + 0.1); });
    [[s.yearA, x0], [s.yearB, x1]].forEach(([t, x]) => { if (t) abs("mono", esc(t), ch, { left: px(x - 90), width: "180px", top: px(H0 - 60), textAlign: "center", fontSize: "28px", letterSpacing: ".14em", color: "var(--dim)" }); });
    const hv = it[0].v >= it[1].v ? 0 : 1, lo = Math.min(it[0].v, it[1].v), ratio = lo > 0 ? Math.max(it[0].v, it[1].v) / lo : 0;
    if (ratio >= 1.3 && Math.abs(ys[0] - ys[1]) > 90) { const tt = Math.max(ta[0], ta[1]) + 0.7, ymid = (ys[0] + ys[1]) / 2;
      const br = sv("line", { x1: x1 - 36, y1: ys[hv] + 16, x2: x1 - 36, y2: ys[1 - hv] - 16, stroke: "var(--gold)", "stroke-width": 5, opacity: 0 }, svg); tl.fromTo(br, { opacity: 0 }, { opacity: 1, duration: 0.3, immediateRender: false }, tt);
      const txt = "gấp " + numFmt(ratio, ratio < 10 ? 1 : 0).replace(",0", "") + " lần", rt = abs("", esc(txt), ch, { left: px(x1 - 620), width: "560px", top: px(ymid - 34), textAlign: "right", fontFamily: "var(--serif),serif", fontWeight: 900, fontSize: "56px", color: "var(--gold)", whiteSpace: "nowrap", opacity: 0 });
      tl.fromTo(rt, { opacity: 0, scale: 0.7 }, { opacity: 1, scale: 1, duration: 0.45, ease: "back.out(2)", immediateRender: false }, tt + 0.1); }
    barsTail(s, d, ch); };

  /* ---------- ledger: sổ sách tiền ----------
     sfx: mỗi row.at -> key x3; total.at -> thud */
  B.ledger = (s, d) => {
    if (s.variant && s.variant !== "book") { if (!LGV[s.variant]) throw new Error("ledger variant lạ: " + s.variant); return LGV[s.variant](s, d); }
    bg(s, d, 0.8);
    const lg = el("div", "ledger", null, d); if (s.title) el("div", "lt", esc(s.title), lg);
    const rows = [...(s.rows || []), ...(s.total ? [{ ...s.total, tot: true }] : [])];
    rows.forEach((r) => { const e = el("div", "row" + (r.tot ? " tot" : ""), `<span>${esc(r.k)}</span><span>${esc(r.v)}</span>`, lg);
      const vv = e.children[1], t = Math.max(0, r.at - 0.12);   // chữ đến 0-2 khung TRƯỚC khi được đọc
      if (r.tot) {   // dòng chốt = MỘT lò xo nhìn thấy được, đúng một lần
        tl.fromTo(e, { opacity: 0 }, { opacity: 1, duration: 0.2, ease: "none", immediateRender: false }, t);
        tl.fromTo(e, { scale: 0.8, transformOrigin: "50% 50%" }, { scale: 1, duration: 0.73, ease: EZ.bounceHard, immediateRender: false }, t);
      } else {   // dòng thường: opacity 6 khung + trượt 12 khung; giá trị cắt cứng sau 2 khung
        tl.fromTo(e, { opacity: 0 }, { opacity: 1, duration: 0.2, ease: "none", immediateRender: false }, t);
        tl.fromTo(e, { x: -36 }, { x: 0, duration: 0.4, ease: EZ.softLand, immediateRender: false }, t);
        tl.set(vv, { opacity: 0 }, 0); tl.set(vv, { opacity: 1 }, r.at + 0.07);
      } });
    tl.fromTo(lg, { opacity: 0, y: 80, rotation: 1.5 }, { opacity: 1, y: 0, rotation: -1, duration: 0.4, ease: EZ.softLand, immediateRender: false }, s.t0);
    // không khung chết: thẻ trôi nhẹ tuyến tính suốt phần giữ; rời bằng accelExit (chữ cảnh cũ đã thoát nhanh ở vòng dựng cảnh)
    tl.fromTo(lg, { scale: 1, yPercent: 0 }, { scale: 1.035, yPercent: -4, duration: Math.max(0.5, s.t1 - s.t0 - 0.85), ease: "none", immediateRender: false }, s.t0 + 0.4);
    tl.fromTo(lg, { y: 0, rotation: -1 }, { y: -70, rotation: -3, duration: 0.43, ease: EZ.accelExit, immediateRender: false }, s.t1 - 0.45);
    common(s, d);
  };

  /* ---------- split: hai ảnh đối chiếu + dấu ----------
     sfx: a.at, b.at -> thud; signAt -> boom */
  B.split = (s, d) => {
    bg(s, d, 0.82);
    if (s.title) { const t = el("div", "spt", esc(s.title), d); t.style.fontSize = px(fsz(s.title, 44, 1700, 0.6)); tl.fromTo(t, { opacity: 0, y: 20 }, { opacity: 1, y: 0, duration: 0.3, immediateRender: false }, s.t0); }
    [["a", 300, -3], ["b", 1060, 3]].forEach(([key, left, rot]) => { const q = s[key]; const w = el("div", "splitw", null, d); w.style.left = px(left);
      const pr = el("div", "print", null, w), mt = el("div", null, null, pr); Object.assign(mt.style, { position: "relative", width: "528px", height: "560px", overflow: "hidden" });   // khung cắt: cam phóng/lia ảnh không tràn khỏi khung, không che nhãn
      const im = el("img", toneCls(q.tone || "bw"), null, mt); im.src = IM(q.img).src; if (q.pos) im.style.objectPosition = q.pos;
      if (s.cam && CAM[s.cam]) camTween(im, s.cam, s.t0, Math.max(0.3, s.t1 - s.t0));
      else { const dir = key === "a" ? 1 : -1;   // không đặt cam: hai ảnh trôi ngược chiều nhẹ suốt phần giữ (trước đây đứng im tới 5 s)
        tl.fromTo(im, { scale: 1, x: -8 * dir }, { scale: 1.03, x: 8 * dir, duration: Math.max(0.3, s.t1 - q.at + 0.2), ease: "none", immediateRender: false }, q.at - 0.1); }
      const lb = el("div", "lb", esc(q.label || ""), pr); lb.style.fontSize = px(fsz(q.label || "", 26, 500, 0.62));
      tl.fromTo(w, { opacity: 0, y: 120, rotation: rot * 3 }, { opacity: 1, y: 0, rotation: rot, duration: 0.4, ease: "power3.out", immediateRender: false }, q.at - 0.2 + (key === "b" ? 0.04 : 0)); });
    cineFx(s.fx, d, s.t0, Math.max(0.3, s.t1 - s.t0), "split" + s.t0);
    if (s.sign) { const sg = el("div", "sign", esc(s.sign), d); tl.fromTo(sg, { opacity: 0, scale: 2 }, { opacity: 1, scale: 1, duration: 0.2, ease: "power4.in", immediateRender: false }, s.signAt - 0.1); }
    common(s, d);
  };

  /* ---------- date: chữ gõ + số lật ----------
     sfx: mỗi ký tự dayAt+k*0.045 -> key; mỗi nhóm số groupAt -> 8 tick trong 0.55s; stamp.at+0.16 -> thud */
  /* ---------- date: biến thể (s.variant) ----------
     "reel" (mặc định, Long cũ) = B.date bên dưới, không đổi byte.
     tearcal = tờ lịch xé từng trang tới ngày | postmark = dấu bưu điện đóng lên giấy | typed = dòng ngày gõ máy chữ trên hồ sơ.
     Cùng tham số (date, day, dayAt, groupAt tối đa 3 nhóm, sub); nhóm số k hiện đúng lúc groupAt[k]; mọi chuyển động trên tl, không random/Date. */
  const DTV = {};
  const dtParts = (s) => { const out = []; let gi = -1, prev = false;
    [...s.date].forEach((ch) => { if (/\d/.test(ch)) { if (!prev) gi++; prev = true; const l = out[out.length - 1]; if (l && l.dig && l.g === gi) l.txt += ch; else out.push({ txt: ch, g: gi, dig: true }); }
      else { prev = false; out.push({ txt: ch, g: -1, dig: false }); } });
    const ga = (g) => s.groupAt[Math.min(g, s.groupAt.length - 1)];
    out.forEach((p, i) => { if (p.dig) { p.t = ga(p.g); return; }
      let j = i - 1; while (j >= 0 && !out[j].dig) j--; if (j < 0) { j = i + 1; while (j < out.length && !out[j].dig) j++; }
      p.t = j >= 0 && j < out.length ? ga(out[j].g) : ga(0); });
    return out; };
  // dòng chữ ngày (gõ từng ký tự) như bản gốc, đặt ở top tuỳ ý
  const dtDay = (s, d, top) => { if (!s.day) return;
    const dy = el("div", "day", null, d); dy.style.top = px(top);
    dy.style.fontSize = px(Math.min(38, Math.floor(1760 / ([...s.day].length * 1.02))));
    [...s.day].forEach((ch, k) => { const sp = el("span", null, ch === " " ? "&nbsp;" : esc(ch), dy); sp.style.opacity = 0; tl.set(sp, { opacity: 1 }, s.dayAt + k * 0.045); }); };
  const dtSub = (s, d, top) => { if (!s.sub) return; const sb = el("div", "dsub", esc(s.sub.text), d); sb.style.top = px(top); tl.to(sb, { opacity: 1, duration: 0.3 }, s.sub.at); };

  // (a) tờ lịch xé từng trang: mỗi nhóm số là một xấp lịch, các trang cũ bị xé bay đi, trang cuối là ngày đúng
  DTV.tearcal = (s, d) => { bg(s, d, 0.62); dtDay(s, d, 150);
    const parts = dtParts(s), M = 3, dpart = parts.filter((p) => p.dig);
    const sepw = (p, fz) => (/[\p{L}]/u.test(p.txt) ? fz * 0.3 * 0.7 : fz * 0.32) + 6, tot = (fz) => dpart.reduce((a, p) => a + p.txt.length * fz * 0.62 + 56, 0) + parts.filter((p) => !p.dig).reduce((a, p) => a + sepw(p, fz), 0) + parts.length * 14;
    let fz = 250; while (fz > 80 && tot(fz) > 1740) fz -= 6;
    const ph = Math.round(fz * 1.1 + 76), row = abs("", "", d, { left: "0", right: "0", top: px(300), display: "flex", justifyContent: "center", alignItems: "center", gap: "14px" });
    parts.forEach((p) => {
      if (!p.dig) { const e = abs("", /\s/.test(p.txt) ? "&nbsp;" : esc(p.txt), row, { position: "relative", fontFamily: "var(--serif),serif", fontWeight: 900, fontSize: px(fz * (/[\p{L}]/u.test(p.txt) ? 0.3 : 0.5)), color: "var(--red)", whiteSpace: "nowrap", opacity: 0, alignSelf: "center" });
        tl.set(e, { opacity: 1 }, Math.max(s.t0 + 0.02, p.t - 0.6)); return; }
      const L = p.txt.length, v = parseInt(p.txt, 10), pw = Math.round(L * fz * 0.62 + 56), up = v - M >= 1, pad = abs("", "", row, { position: "relative", width: px(pw), height: px(ph), opacity: 0 });
      [10, 5].forEach((o) => abs("", "", pad, { left: px(o * 0.6), top: px(o), width: px(pw), height: px(ph), borderRadius: "12px", background: o === 10 ? "#cfc4ab" : "#ddd2b9", boxShadow: "0 18px 36px rgba(0,0,0,.45)" }));
      const pgs = [];
      for (let j = M; j >= 0; j--) { const val = j === M ? v : (up ? v - (M - j) : v + (M - j)), txt = String(val).padStart(L, "0").slice(-L);
        const pg = abs("", "", pad, { left: "0", top: "0", width: px(pw), height: px(ph), borderRadius: "12px", background: "var(--paper)", overflow: "hidden", boxShadow: "0 4px 14px rgba(0,0,0,.35)", transformOrigin: "50% 0%" });
        abs("", "", pg, { left: "0", right: "0", top: "0", height: "52px", background: "var(--red)" });
        [0.22, 0.78].forEach((fx) => abs("", "", pg, { left: px(pw * fx - 9), top: "15px", width: "18px", height: "18px", borderRadius: "50%", background: "rgba(0,0,0,.4)" }));
        abs("", esc(txt), pg, { left: "0", right: "0", top: "52px", height: px(ph - 52), lineHeight: px(ph - 52), textAlign: "center", fontFamily: "var(--serif),serif", fontWeight: 900, fontSize: px(fz), color: "var(--ink)" });
        pgs[j] = pg; }
      const tA = Math.max(s.t0 + 0.02, p.t - 0.72), dt = Math.max(0.08, (p.t - 0.12 - (tA + 0.2)) / M);
      tl.set(pad, { opacity: 0 }, 0);
      tl.fromTo(pad, { opacity: 0, y: 40 }, { opacity: 1, y: 0, duration: 0.25, ease: "power3.out", immediateRender: false }, tA);
      for (let j = 0; j < M; j++) { tl.set(pgs[j], { transformPerspective: 1400, transformOrigin: "50% 0%" }, 0);
        tl.to(pgs[j], { rotationX: -105, y: -30, rotation: (j % 2 ? 5 : -5), opacity: 0, duration: 0.28, ease: "power2.in" }, tA + 0.2 + j * dt); }
      tl.fromTo(pgs[M], { y: 0 }, { y: 5, duration: 0.08, yoyo: true, repeat: 1, ease: "power1.out", immediateRender: false }, p.t); });
    dtSub(s, d, 760);
    common(s, d); };

  // (b) dấu bưu điện: tờ giấy có tem, dấu tròn hai vòng đóng xuống (mực đỏ), ngày hiện theo từng nhóm số, vạch huỷ tem lượn sóng
  DTV.postmark = (s, d) => { bg(s, d, 0.62); dtDay(s, d, 50);
    const parts = dtParts(s), txt = parts.map((p) => p.txt).join(""), PL = 300, PT = 150, PW = 1400, PH = 660, R = 270, cx = PL + 470, cy = PT + 330;
    const paper = abs("", "", d, { left: px(PL), top: px(PT), width: px(PW), height: px(PH), background: "var(--paper)", borderRadius: "6px", boxShadow: "0 40px 90px rgba(0,0,0,.7)", transform: "rotate(-1deg)", opacity: 0 }); realPaper(paper);
    for (let i = 0; i < 4; i++) abs("", "", paper, { left: "60px", right: px(PW - 760), top: px(60 + i * 18), height: "7px", background: "rgba(27,23,20,.1)" });
    abs("", "", paper, { left: px(PW - 250), top: "50px", width: "170px", height: "210px", border: "4px dashed rgba(27,23,20,.4)", background: "rgba(27,23,20,.05)" });
    const host = abs("", "", d, { left: px(cx - R), top: px(cy - R), width: px(2 * R), height: px(2 * R), opacity: 0, mixBlendMode: "multiply", transform: "rotate(-9deg)" }); realPaper(host);
    const sg = sv("svg", { width: 2 * R, height: 2 * R, viewBox: `0 0 ${2 * R} ${2 * R}`, style: "position:absolute;left:0;top:0" }, host);
    sv("circle", { cx: R, cy: R, r: R - 8, fill: "none", stroke: "var(--red)", "stroke-width": 10 }, sg); sv("circle", { cx: R, cy: R, r: R - 44, fill: "none", stroke: "var(--red)", "stroke-width": 4 }, sg);
    const two = [...txt].length > 10, lastDig = parts.map((p) => p.dig).lastIndexOf(true), cut = two && lastDig > 0 ? lastDig : parts.length, rowLen = (a, z) => parts.slice(a, z).reduce((n, p) => n + [...p.txt].length, 0);   // ngày dài: dòng 2 là nhóm số cuối (năm)
    const fz = Math.min(110, Math.floor((two ? 430 : 400) / (Math.max(5, rowLen(0, cut), rowLen(cut, parts.length)) * 0.6))), ry = Math.round(fz * (two ? 1.18 : 0.72));
    [-1, 1].forEach((sd) => sv("line", { x1: R - 190, y1: R + sd * ry, x2: R + 190, y2: R + sd * ry, stroke: "var(--red)", "stroke-width": 4 }, sg));
    for (let i = -2; i <= 2; i++) sv("circle", { cx: R + i * 34, cy: R - ry - 46, r: 7, fill: "var(--red)" }, sg);
    const tx = abs("", "", host, { left: "0", right: "0", top: px(R - fz * (two ? 1.15 : 0.62)), textAlign: "center", fontFamily: "'JetBrains Mono',monospace", fontWeight: 800, fontSize: px(fz), lineHeight: "1.2", color: "var(--red)", whiteSpace: "nowrap" });
    parts.forEach((p, pi) => { if (two && pi === cut) el("br", null, null, tx); const e = el("span", null, /\s/.test(p.txt) ? "&nbsp;" : esc(p.txt), tx); e.style.display = "inline-block"; e.style.opacity = 0; tl.set(e, { opacity: 1 }, p.t);
      if (p.dig) tl.fromTo(e, { scale: 1.25 }, { scale: 1, duration: 0.14, ease: "power2.out", immediateRender: false }, p.t); });
    const wv = sv("svg", { class: "layer", viewBox: `0 0 ${W} ${H}` }, d), x0 = cx + R - 60, x1 = PL + PW - 70;
    realPaper(wv);
    for (let i = 0; i < 5; i++) { const y = cy - 80 + i * 40, n = 8, dx = (x1 - x0) / n; let dd = `M${x0} ${y}`; for (let k = 0; k < n; k++) dd += ` q${dx / 4} ${k % 2 ? 22 : -22} ${dx / 2} 0 t${dx / 2} 0`;
      const pth = sv("path", { d: dd, fill: "none", stroke: "var(--ink)", "stroke-width": 6, "stroke-linecap": "round", opacity: 0.72 }, wv); draw(pth, s.groupAt[0] + 0.05, 0.35, "power1.out"); }
    const t0 = s.groupAt[0] - 0.05;
    tl.set([paper, host], { opacity: 0 }, 0);
    tl.fromTo(paper, { opacity: 0, y: 50 }, { opacity: 1, y: 0, duration: 0.4, ease: "power3.out", immediateRender: false }, Math.max(s.t0 + 0.02, t0 - 0.5));
    tl.fromTo(host, { opacity: 0, scale: 1.55 }, { opacity: 0.93, scale: 1, duration: 0.18, ease: "power4.in", immediateRender: false }, t0);
    tl.fromTo(host, { y: 0 }, { y: 4, duration: 0.07, yoyo: true, repeat: 1, immediateRender: false }, t0 + 0.18);
    dtSub(s, d, 830);
    common(s, d); };

  // (c) dòng ngày gõ máy chữ trên hồ sơ: tờ hồ sơ có vài dòng bị che, ký tự gõ ra từng chữ đúng nhịp nhóm số, con trỏ chạy theo
  DTV.typed = (s, d) => { bg(s, d, 0.62); dtDay(s, d, 110);
    const parts = dtParts(s), chars = [], SX = 190, SW = W - 380, SY = 230, SH = 500;
    let last = -1e9; parts.forEach((p) => [...p.txt].forEach((ch, k) => { const t = p.dig ? p.t + k * 0.06 : Math.max(p.t, last + 0.06); last = Math.max(last, t); chars.push({ ch, t }); }));
    const n = chars.length, fz = Math.min(170, Math.floor((SW - 120) / (n * 0.6))), cwd = fz * 0.6, x0 = (SW - n * cwd) / 2, ty = (SH - fz * 1.2) / 2;
    const sheet = abs("", "", d, { left: px(SX), top: px(SY), width: px(SW), height: px(SH), background: "var(--paper)", borderRadius: "4px", boxShadow: "0 40px 90px rgba(0,0,0,.7)", transform: "rotate(.8deg)", opacity: 0 });
    abs("", "", sheet, { left: "0", top: "0", width: "10px", height: px(SH), background: "var(--red)", opacity: 0.85 });
    [[54, 520], [86, 340], [118, 430]].forEach(([y, w]) => abs("", "", sheet, { left: "56px", top: px(y), width: px(w), height: "14px", background: "rgba(27,23,20,.16)" }));
    [[SH - 78, 620], [SH - 46, 280]].forEach(([y, w]) => abs("", "", sheet, { left: "56px", top: px(y), width: px(w), height: "14px", background: "rgba(27,23,20,.16)" }));
    abs("", "", sheet, { left: px(x0 - 14), width: px(n * cwd + 28), top: px(ty + fz * 1.12), height: "6px", background: "var(--red)", transformOrigin: "0 50%", transform: "scaleX(0)" });
    const ul = sheet.lastChild;
    chars.forEach((c, i) => { const e = abs("", c.ch === " " ? "&nbsp;" : esc(c.ch), sheet, { left: px(x0 + i * cwd), top: px(ty), width: px(cwd), textAlign: "center", fontFamily: "'JetBrains Mono',monospace", fontWeight: 700, fontSize: px(fz), lineHeight: "1.2", color: "var(--ink)", textShadow: "1px 1px 0 rgba(27,23,20,.28), 0 0 2px rgba(27,23,20,.4)", opacity: 0 }); tl.set(e, { opacity: 1 }, c.t); });
    const caret = abs("", "", sheet, { left: px(x0), top: px(ty + fz * 0.12), width: px(Math.max(6, cwd * 0.7)), height: px(fz * 0.95), background: "var(--ink)", opacity: 0 });
    const order = chars.map((c, i) => ({ i, t: c.t })).sort((a, b) => a.t - b.t || a.i - b.i), tEnd = order[order.length - 1].t;
    tl.set(caret, { opacity: 0.85 }, order[0].t - 0.1); tl.set(caret, { left: px(x0) }, order[0].t - 0.1);
    order.forEach((o) => tl.set(caret, { left: px(x0 + (o.i + 1) * cwd) }, o.t));
    tl.set(caret, { opacity: 0 }, tEnd + 0.7);
    tl.set(sheet, { opacity: 0 }, 0);
    tl.fromTo(sheet, { opacity: 0, y: 50 }, { opacity: 1, y: 0, duration: 0.4, ease: "power3.out", immediateRender: false }, Math.max(s.t0 + 0.02, order[0].t - 0.6));
    tl.to(ul, { scaleX: 1, duration: 0.3, ease: "power2.out" }, tEnd + 0.1);
    dtSub(s, d, 800);
    common(s, d); };

  B.date = (s, d) => {
    if (s.variant && s.variant !== "reel") { if (!DTV[s.variant]) throw new Error("date variant lạ: " + s.variant); return DTV[s.variant](s, d); }
    bg(s, d, 0.62);
    if (s.day) { const dy = el("div", "day", null, d);
      dy.style.fontSize = px(Math.min(38, Math.floor(1760 / ([...s.day].length * 1.02))));   // mono 0.6em + giãn chữ 0.42em: quá 45 ký tự là tràn hai mép, nên co cỡ chữ
      [...s.day].forEach((ch, k) => { const sp = el("span", null, ch === " " ? "&nbsp;" : esc(ch), dy); sp.style.opacity = 0; tl.set(sp, { opacity: 1 }, s.dayAt + k * 0.045); }); }
    const chars = [...s.date], D = chars.filter((c) => /\d/.test(c)).length, P = chars.length - D;
    const cw = Math.min(130, Math.floor((1600 - P * 44 - chars.length * 8) / Math.max(1, D))), fz = Math.min(160, Math.floor(cw * 1.3));
    const row = el("div", "date", null, d);
    const groups = [[]];
    chars.forEach((ch) => {
      if (!/\d/.test(ch)) { const sp = el("div", "dsep", ch === " " ? "&nbsp;" : esc(ch), row); sp.style.width = px(ch === " " ? 24 : 44); sp.style.fontSize = px(fz * 0.85); groups.push([]); return; }
      const g = el("div", "dg", null, row); g.style.width = px(cw); const r = el("div", "reel", null, g); const fin = +ch;
      const seq = []; for (let k = 0; k < 9; k++) seq.push((fin + 1 + k * 3) % 10); seq.push(fin);
      seq.forEach((v) => { const e = el("div", null, String(v), r); e.style.fontSize = px(fz); }); groups[groups.length - 1].push(r);
    });
    tl.set(row, { opacity: 0 }, 0); tl.to(row, { opacity: 1, duration: 0.15 }, s.groupAt[0] - 0.1);
    groups.filter((g) => g.length).forEach((g, gi) => g.forEach((r, j) => tl.fromTo(r, { y: 0 }, { y: -9 * 200, duration: 0.55, ease: "power3.out", immediateRender: false }, s.groupAt[gi] - 0.05 + j * 0.07)));
    if (s.sub) { const sb = el("div", "dsub", esc(s.sub.text), d); sb.style.top = px(600); tl.to(sb, { opacity: 1, duration: 0.3 }, s.sub.at); }
    common(s, d);
  };

  /* ---------- cards: ván Oicho-Kabu 8-9-3 — lật bài, đọc YA-KU-ZA, cộng 20, ra 0 điểm ----------
     sfx: mỗi flip.at -> whoosh ngắn + tick; sumAt -> thud; zeroAt -> boom */
  B.cards = (s, d) => {
    bg(s, d, 0.7);
    const n = s.cards.length, cw = 250, gap = 90, x0 = W / 2 - (n * cw + (n - 1) * gap) / 2;
    s.cards.forEach((v, k) => { const c = el("div", "okc", null, d); c.style.left = px(x0 + k * (cw + gap));
      const inn = el("div", "in", null, c); el("div", "b", null, inn); el("div", "f", esc(v), inn);
      tl.fromTo(c, { opacity: 0, y: -200, rotation: (k - 1) * 8 }, { opacity: 1, y: 0, rotation: (k - 1) * 3, duration: 0.35, ease: "power3.out", immediateRender: false }, s.t0 + 0.1 + k * 0.12);
      tl.to(inn, { rotationY: 180, duration: 0.45, ease: "power2.inOut" }, s.flips[k]);
      if (s.reads) { const rd = el("div", "rd", esc(s.reads[k]), c); tl.to(rd, { opacity: 1, duration: 0.25 }, s.readAt ? s.readAt[k] - 0.05 : s.flips[k] + 0.35); } });
    if (s.sumAt != null) { const sm = el("div", "oksum", `${esc(s.cards.join(" + "))} = <em>${esc(s.sum)}</em>`, d);
      tl.fromTo(sm, { opacity: 0, y: 30 }, { opacity: 1, y: 0, duration: 0.3, immediateRender: false }, s.sumAt - 0.1);
      if (s.zeroAt != null) { tl.to(sm, { opacity: 0, duration: 0.15 }, s.zeroAt - 0.15);
        const z = el("div", "oksum", `<em>${esc(s.zero)}</em>`, d); z.style.fontSize = "120px"; tl.fromTo(z, { opacity: 0, scale: 1.6 }, { opacity: 1, scale: 1, duration: 0.18, ease: "power4.in", immediateRender: false }, s.zeroAt - 0.1); } }
    common(s, d);
  };

  /* ---------- evidence: tang vật dưới đèn + nhãn chú thích ----------
     sfx: t0 -> màn trập; mỗi callout.at -> tick */
  B.evidence = (s, d) => {
    el("div", "evbg", null, d);
    const m = IM(s.img), k = Math.min((s.maxW || 900) / m.w, (s.maxH || 700) / m.h), w = m.w * k, h = m.h * k, L = W / 2 - w / 2, T = Math.max(120, 470 - h / 2);
    const holder = el("div", "phw", null, d); Object.assign(holder.style, { left: px(L), top: px(T), width: px(w), height: px(h) });
    const im = el("img", toneCls(s.tone || "color"), null, holder); im.src = m.src; Object.assign(im.style, { left: 0, top: 0, width: px(w), height: px(h), boxShadow: "0 40px 120px rgba(0,0,0,.9)" });
    tl.fromTo(holder, { opacity: 0, scale: 1.1 }, { opacity: 1, scale: 1, duration: 0.5, ease: "power3.out", immediateRender: false }, s.t0);
    tl.to(holder, { scale: 1.05, duration: Math.max(0.2, s.t1 - s.t0 - 0.5), ease: "none" }, s.t0 + 0.5);
    const svg = sv("svg", { class: "layer", viewBox: `0 0 ${W} ${H}` }, d);
    (s.callouts || []).forEach((c) => { const x = L + c.x * w, y = T + c.y * h, right = (c.side || (c.x < 0.5 ? "l" : "r")) === "r", lx = right ? L + w + 70 : L - 70;
      const ln = sv("path", { d: `M${x} ${y} L${lx} ${y}`, stroke: "#fff", "stroke-width": 3, fill: "none" }, svg); sv("circle", { cx: x, cy: y, r: 9, fill: "var(--red)" }, svg);
      draw(ln, c.at, 0.25);
      const co = el("div", "co", esc(c.text), d); Object.assign(co.style, right ? { left: px(lx + 6), top: px(y - 22) } : { right: px(W - lx + 6), top: px(y - 22) });
      Object.assign(co.style, { maxWidth: px((right ? W - lx : lx) - 46), whiteSpace: "normal", lineHeight: "1.3" });   // chú thích dài thì xuống dòng, không chạy ra ngoài khung (ảnh rộng 900 chỉ còn chỗ ~25 ký tự)
      tl.to(co, { opacity: 1, duration: 0.2 }, c.at + 0.2); });
    common(s, d);
  };

  /* ================= cảnh riêng của theme noir (Mafia Ý) ================= */
  let UID = 0;

  /* ---------- seismo: băng địa chấn cuộn dưới kim; vụ nổ thành cú vọt đúng hitAt ----------
     {label, read, hit, hitAt}. sfx: kim cào giấy suốt cảnh; hitAt -> boom lớn */
  B.seismo = (s, d) => {
    bg(s, d, 0.85);
    const box = el("div", "seis", null, d);
    if (s.label) el("div", "lb", esc(s.label), box);
    if (s.read) el("div", "rd", esc(s.read), box);
    const NX = 1400, v = 230, dur = s.t1 - s.t0 + 0.5, hitX = NX + v * (s.hitAt - s.t0), L = NX + v * dur + 60, cy = 320;
    let dd = `M0 ${cy}`;
    for (let x = 4; x <= L; x += 4) {
      const r = x - hitX; let a = 2.5 + rnd() * 3;
      if (r > -30 && r < 0) a = 6 + (30 + r) * 0.6;
      if (r >= 0) a = 270 * Math.exp(-r / 260) + 4;
      dd += ` L${x} ${(cy + (rnd() * 2 - 1) * a * (r >= 0 ? 0.6 + 0.4 * Math.abs(Math.sin(r / 9)) : 1)).toFixed(1)}`;
    }
    const svg = sv("svg", { width: W, height: 640, style: "position:absolute;left:0;top:0;overflow:hidden" }, box), id = "sc" + (++UID);
    sv("rect", { x: 0, y: 0, width: NX, height: 640 }, sv("clipPath", { id }, sv("defs", {}, svg)));
    const g = sv("g", {}, sv("g", { "clip-path": `url(#${id})` }, svg));
    sv("path", { d: dd, stroke: "#1a1412", "stroke-width": 2.4, fill: "none", "stroke-linejoin": "round" }, g);
    sv("line", { x1: NX, y1: 40, x2: NX, y2: 600, stroke: "rgba(90,29,22,.5)", "stroke-width": 2 }, svg);
    const pen = sv("circle", { cx: NX, cy, r: 9, fill: "var(--red)" }, svg);
    tl.fromTo(g, { x: 0 }, { x: -v * dur, duration: dur, ease: "none", immediateRender: false }, s.t0);
    for (let k = 0; k < 14; k++) tl.set(pen, { attr: { cy: cy + (rnd() * 2 - 1) * 260 * Math.exp(-k / 5) } }, s.hitAt + k * 0.05);
    tl.set(pen, { attr: { cy } }, s.hitAt + 0.75);
    if (s.hit) { const h = el("div", "hit", esc(s.hit), box); tl.fromTo(h, { opacity: 0, scale: 1.3 }, { opacity: 1, scale: 1, duration: 0.25, ease: "power4.in", immediateRender: false }, s.hitAt + 0.35); }
    flash(s.hitAt, 0.35); tl.to("#stage", { x: 14, duration: 0.03, yoyo: true, repeat: 9 }, s.hitAt);
    tl.fromTo(box, { opacity: 0, y: 40 }, { opacity: 1, y: 0, duration: 0.4, immediateRender: false }, s.t0);
    common(s, d);
  };

  /* ---------- saint: thẻ hình thánh bốc cháy từ đáy lên (lời thề nhập hội) ----------
     {img, burnAt, burnDur, burnTo (% bán kính cháy, mặc định 135 = cháy hết), kin}. sfx: burnAt-0.5 quẹt diêm; burnAt..+burnDur lửa lách tách */
  B.saint = (s, d) => {
    bg(s, d, 0.85);
    const glow = el("div", "glowfire", null, d);
    const c = el("div", "saint", null, d), im = el("img", toneCls(s.tone || "sepia"), null, c); im.src = IM(s.img).src; if (s.pos) im.style.objectPosition = s.pos;
    if (!document.getElementById("burnwarp")) {   // mép cháy răng cưa: bẻ cong vòng lửa bằng nhiễu (mặt nạ vẫn tròn nhưng bị vòng lửa che)
      const svg = sv("svg", { width: 0, height: 0, style: "position:absolute" }, ROOT), f = sv("filter", { id: "burnwarp" }, svg);
      sv("feTurbulence", { type: "fractalNoise", baseFrequency: ".02", numOctaves: 3, seed: 11 }, f); sv("feDisplacementMap", { in: "SourceGraphic", scale: 60 }, f); }
    el("div", "fr", null, c); el("div", "burn", null, c).style.filter = "url(#burnwarp)";
    tl.fromTo(c, { opacity: 0, y: 60, rotation: -3 }, { opacity: 1, y: 0, rotation: -1, duration: 0.6, ease: "power3.out", immediateRender: false }, s.t0);
    tl.to(c, { scale: 1.05, duration: Math.max(0.3, s.t1 - s.t0), ease: "none" }, s.t0 + 0.6);
    tl.fromTo(c, { "--b": "0%" }, { "--b": (s.burnTo ?? 135) + "%", duration: s.burnDur, ease: "power1.in", immediateRender: false }, s.burnAt);
    tl.fromTo(glow, { opacity: 0 }, { opacity: 1, duration: 0.6, immediateRender: false }, s.burnAt - 0.2);
    for (let k = 0; k < Math.round(s.burnDur * 10); k++) tl.set(glow, { opacity: 0.7 + rnd() * 0.3 }, s.burnAt + 0.4 + k * 0.1);
    tl.to(glow, { opacity: 0, duration: 0.8 }, s.burnAt + s.burnDur);
    for (let k = 0; k < 46; k++) { const e = el("div", "ember", null, d), f = k / 46, t = s.burnAt + f * s.burnDur * 0.95;
      Object.assign(e.style, { left: px(W / 2 - 230 + rnd() * 460), top: px(870 - f * 760 + rnd() * 40) });
      tl.fromTo(e, { opacity: 0, x: 0, y: 0 }, { opacity: 1, duration: 0.1, immediateRender: false }, t);
      tl.to(e, { x: (rnd() - 0.5) * 160, y: -(160 + rnd() * 260), opacity: 0, duration: 1.2 + rnd() * 0.8, ease: "power1.out" }, t + 0.1); }
    if (s.kin) kinetic(s.kin, d, s.align);
    common(s, d);
  };

  /* ---------- paper: trang nhất báo MÔ PHỎNG xoáy vào (kiểu phim cũ) ----------
     {mast, date, ed, head (tiếng Ý), vi (dịch), img}. sfx: whoosh xoáy; t0+0.9 -> thud + giấy */
  B.paper = (s, d) => {
    bg(s, d, 0.85);
    const p = el("div", "npaper", null, d);
    el("div", "ms", esc(s.mast || "LA CRONACA"), p);
    el("div", "dl", `<span>${esc(s.date || "")}</span><span>${esc(s.ed || "EDIZIONE STRAORDINARIA")}</span>`, p);
    const hl = s.head.split("\n"), hd = el("div", "hd", hl.map(esc).join("<br/>"), p);
    hd.style.fontSize = px(fsz(hl.reduce((a, b) => (a.length > b.length ? a : b)), 118, 1060, 0.62));
    if (s.vi) el("div", "vi", esc(s.vi), p);
    const cols = el("div", "cols", null, p); el("div", null, null, cols);
    if (s.img) { const ph = el("div", "ph", null, cols); ph.style.backgroundImage = `url(${IM(s.img).src})`; }
    el("div", null, null, cols); el("div", null, null, cols);
    tl.fromTo(p, { opacity: 0, rotation: -540, scale: 0.08 }, { opacity: 1, rotation: -2, scale: 1, duration: 0.9, ease: "power3.out", immediateRender: false }, s.t0);
    tl.to(p, { scale: 1.06, rotation: 0, duration: Math.max(0.3, s.t1 - s.t0 - 0.9), ease: "none" }, s.t0 + 0.9);
    common({ ...s, illus: s.illus ?? "MÔ PHỎNG TRANG BÁO" }, d);
  };

  /* ---------- pizzini: mẩu giấy đánh máy + mật mã chữ -> số (bảng chữ Ý 21 chữ, cộng 3: A=4 … Z=24) ----------
     {notes:[{text, at, x, y, rot, typeDur}], cipher:{word, key, at, decodeAt}}. sfx: key theo ký tự; mỗi số -> tick; decode -> thud */
  const IT = "ABCDEFGHILMNOPQRSTUVZ";
  B.pizzini = (s, d) => {
    bg(s, d, 0.82);
    (s.notes || []).forEach((n) => { const z = el("div", "pz" + (n.text.length < 40 ? " big" : ""), null, d); Object.assign(z.style, { left: px(n.x ?? 700), top: px(n.y ?? 170) });
      const tx = el("div", "tx", null, z), sp = [...n.text].map((ch) => el("span", null, ch === "\n" ? "<br/>" : esc(ch), tx));
      tl.fromTo(z, { opacity: 0, y: 40, rotation: (n.rot ?? -2) * 3 }, { opacity: 1, y: 0, rotation: n.rot ?? -2, duration: 0.35, ease: "power3.out", immediateRender: false }, n.at - 0.4);
      sp.forEach((e, k) => tl.set(e, { opacity: 1 }, n.at + (k / sp.length) * n.typeDur)); });
    if (s.cipher) { const c = s.cipher, row = el("div", "ciph", null, d);
      if (c.key) { const kk = el("div", "ciphk", esc(c.key), d); tl.to(kk, { opacity: 1, duration: 0.3 }, c.at - 0.3); }
      [...c.word].forEach((ch, k) => { const b = el("div", "c", `<div class="n">${IT.indexOf(ch) + 4}</div><div class="l">${esc(ch)}</div>`, row);
        tl.fromTo(b, { opacity: 0, y: 20 }, { opacity: 1, y: 0, duration: 0.2, immediateRender: false }, c.at + k * 0.18);
        tl.to(b.querySelector(".l"), { opacity: 1, duration: 0.2 }, c.decodeAt + k * 0.15); }); }
    common(s, d);
  };

  /* ---------- dots: mỗi chấm một người; nhóm đổi màu theo lời ----------
     {total, title, cols, groups:[{from, n, cls: red|hollow|gold|ghost, label, at}]}. sfx: rào tick khi hiện; group.at -> tone + thud */
  B.dots = (s, d) => {
    bg(s, d, 0.88);
    const N = s.total, cols = s.cols || Math.ceil(Math.sqrt(N * 2.8)), rows = Math.ceil(N / cols);
    const cell = Math.min(1500 / cols, (s.gh || 500) / rows), r = cell * 0.36, x0 = W / 2 - cols * cell / 2, y0 = s.y0 ?? 230, dots = [];
    for (let k = 0; k < N; k++) { const e = el("div", "dt", null, d);
      Object.assign(e.style, { left: px(x0 + (k % cols) * cell + cell / 2 - r), top: px(y0 + Math.floor(k / cols) * cell + cell / 2 - r), width: px(r * 2), height: px(r * 2), opacity: 0 });
      dots.push(e); tl.set(e, { opacity: 1 }, s.t0 + 0.2 + (k / N) * (s.appearDur ?? 1.2)); }
    if (s.title) { const t = el("div", "dtt", esc(s.title), d); t.style.fontSize = px(fsz(s.title, 60, 1700, 0.6)); tl.to(t, { opacity: 1, duration: 0.3 }, s.t0 + 0.1); }
    const leg = el("div", "dleg", null, d); leg.style.top = px(y0 + rows * cell + 34);
    (s.groups || []).forEach((g) => { const part = dots.slice(g.from || 0, (g.from || 0) + g.n);
      part.forEach((e, k) => tl.set(e, { attr: { class: "dt " + g.cls } }, g.at + (k / part.length) * 0.8));
      if (g.label) { const it = el("div", "g", `<i class="dt ${g.cls}" style="position:static"></i>${esc(g.label)}`, leg); tl.to(it, { opacity: 1, duration: 0.3 }, g.at); } });
    common(s, d);
  };

  /* ---------- board: bảng điều tra — ảnh polaroid ghim, dây đỏ nối ----------
     {pins:[{id, img?, label, x, y, w, h, rot, at, note}], links:[{a, b, at}]}. sfx: pin.at -> thud; link.at -> scratch */
  B.board = (s, d) => {
    el("div", "cork", null, d);
    const svg = sv("svg", { class: "layer", viewBox: `0 0 ${W} ${H}`, style: "z-index:3" }, d), P = {};
    (s.pins || []).forEach((q) => { const w = q.w || 230, h = q.img ? (q.h || 270) : 0, e = el("div", "pol" + (q.note ? " note" : ""), null, d);
      Object.assign(e.style, { left: px(q.x - w / 2 - 14), top: px(q.y - h / 2 - 14), zIndex: 2, width: q.img ? "auto" : px(w + 28) });
      if (q.img) { const im = el("img", toneCls(q.tone || "bw"), null, e); im.src = IM(q.img).src; Object.assign(im.style, { width: px(w), height: px(h) }); if (q.pos) im.style.objectPosition = q.pos; }
      el("div", "pl", esc(q.label || ""), e); el("div", "pin", null, e);
      P[q.id] = { x: q.x, y: q.y - h / 2 - 2 };
      const rot = q.rot ?? Math.round((rnd() * 6 - 3) * 10) / 10;
      tl.fromTo(e, { opacity: 0, scale: 1.25, rotation: rot * 3 }, { opacity: 1, scale: 1, rotation: rot, duration: 0.25, ease: "power3.in", immediateRender: false }, q.at - 0.2); });
    (s.links || []).forEach((l) => { const a = P[l.a], b = P[l.b]; if (!a || !b) throw new Error("dây nối thiếu ghim " + l.a + "/" + l.b);
      const p = sv("path", { d: `M${a.x} ${a.y} Q${(a.x + b.x) / 2} ${Math.max(a.y, b.y) + 70} ${b.x} ${b.y}`, class: "bstr" }, svg); draw(p, l.at, 0.45, "power1.inOut"); });
    common(s, d);
  };

  /* ---------- memorial: tên khắc trên đá + ánh nến ----------
     {title, names:[{n, s, at}], fs}. sfx: t0+0.2 -> chuông nhà thờ; name.at -> thud rất nhẹ */
  B.memorial = (s, d) => {
    el("div", "marble", null, d);
    const cdl = el("div", "candle", null, d); cdl.style.left = px(W / 2);
    for (let k = 0; k < Math.ceil((s.t1 - s.t0) * 8); k++) tl.set(cdl, { opacity: 0.7 + rnd() * 0.3 }, s.t0 + k / 8);
    if (s.title) { const t = el("div", "mtt", esc(s.title), d); tl.to(t, { opacity: 1, duration: 0.6 }, s.t0 + 0.2); }
    const n = s.names.length, cols = n > 6 ? 2 : 1, per = Math.ceil(n / cols), fs = s.fs || (n > 6 ? 48 : 60), gap = fs * (s.names.some((q) => q.s) ? 1.95 : 1.45);
    const y0 = Math.max(205, 520 - (per * gap) / 2);
    s.names.forEach((q, k) => { const c = Math.floor(k / per), e = el("div", "mnm", esc(q.n) + (q.s ? `<small>${esc(q.s)}</small>` : ""), d);
      Object.assign(e.style, { fontSize: px(fs), top: px(y0 + (k % per) * gap) });
      if (cols === 2) Object.assign(e.style, { left: px(c === 0 ? 120 : 980), right: "auto", width: "820px" });
      tl.fromTo(e, { opacity: 0, filter: "blur(6px)" }, { opacity: 1, filter: "blur(0px)", duration: 0.7, immediateRender: false }, q.at - 0.1); });
    common(s, d);
  };

  /* ---------- calendar: lịch xé từ ngày `from`, xé `days` trang, dừng đúng endAt ----------
     {from:[d, m, y], days, endAt, label}. sfx: mỗi trang -> tick giấy; nhịp tim dồn; endAt -> boom */
  const MON = ["GENNAIO", "FEBBRAIO", "MARZO", "APRILE", "MAGGIO", "GIUGNO", "LUGLIO", "AGOSTO", "SETTEMBRE", "OTTOBRE", "NOVEMBRE", "DICEMBRE"];
  const MDAYS = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31];
  const addDays = ([dd, mm, yy], k) => { dd += k; while (dd > MDAYS[mm - 1] + (mm === 2 && yy % 4 === 0 ? 1 : 0)) { dd -= MDAYS[mm - 1] + (mm === 2 && yy % 4 === 0 ? 1 : 0); mm++; if (mm > 12) { mm = 1; yy++; } } return [dd, mm, yy]; };
  B.calendar = (s, d) => {
    bg(s, d, 0.85);
    const cal = el("div", "cal", null, d), N = s.days, a = s.t0 + 0.7, span = s.endAt - a, pages = [];
    for (let k = N; k >= 0; k--) { const [dd, mm, yy] = addDays(s.from, k), pg = el("div", "pg", `<div class="mo">${(s.months || MON)[mm - 1]}</div><div class="dd">${dd}</div><div class="yy">${yy}</div>`, cal); pages[k] = pg; }
    tl.fromTo(cal, { opacity: 0, y: 60 }, { opacity: 1, y: 0, duration: 0.4, ease: "power3.out", immediateRender: false }, s.t0);
    const cnt = el("div", "calc", `${esc(s.label || "NGÀY")} <b>0</b>`, d), b = cnt.querySelector("b");
    tl.to(cnt, { opacity: 1, duration: 0.3 }, a - 0.2);
    for (let k = 0; k < N; k++) { const t = a + span * (0.5 - 0.5 * Math.cos(Math.PI * (k + 1) / N)) - 0.3;
      tl.to(pages[k], { rotationX: -110, y: -120, opacity: 0, duration: 0.3, ease: "power2.in" }, t);
      tl.set(b, { textContent: String(k + 1) }, t + 0.15); }
    tl.fromTo(pages[N], { boxShadow: "0 40px 100px rgba(0,0,0,.8)" }, { boxShadow: "0 0 0 10px #c8102e, 0 40px 100px rgba(0,0,0,.8)", duration: 0.2, immediateRender: false }, s.endAt);
    tl.to("#stage", { x: 10, duration: 0.03, yoyo: true, repeat: 5 }, s.endAt);
    common(s, d);
  };

  /* ---------- sticker: tờ dán kiểu cáo phó đập lên tường ----------
     {items:[{it, vi, at, x, y, rot, sm}]}. sfx: item.at -> slap */
  B.sticker = (s, d) => {
    bg(s, d, s.veil ?? 0.55);
    s.items.forEach((q) => { const w = q.sm ? 420 : 760, e = el("div", "stk" + (q.sm ? " sm" : ""), `<div class="it">${esc(q.it).replace(/\n/g, "<br/>")}</div>${q.vi ? `<div class="vi">${esc(q.vi)}</div>` : ""}`, d);
      Object.assign(e.style, { left: px((q.x ?? W / 2) - w / 2), top: px(q.y ?? 300) });
      tl.fromTo(e, { opacity: 0, scale: 1.35, rotation: (q.rot ?? -2) * 2 }, { opacity: 1, scale: 1, rotation: q.rot ?? -2, duration: 0.16, ease: "power4.in", immediateRender: false }, q.at - 0.16); });
    common(s, d);
  };

  /* ---------- sketch: tranh minh hoạ nét mực, vẽ dần từng nét (on twos) ----------
     {art: boy|dinner|boat, title, drawDur}. Luôn gắn nhãn TRANH MINH HỌA. sfx: tiếng bút sột soạt suốt lúc vẽ */
  const C2 = (x, y, r) => `M${x + r} ${y} a${r} ${r} 0 1 1 ${-2 * r} 0 a${r} ${r} 0 1 1 ${2 * r} 0`;
  // nét người/la kiểu storyboard (không vẽ mặt) cho các tranh minh họa
  const MAN = (x, y, gun) => `M${x + 9} ${y} a9 9 0 1 1 -18 0 a9 9 0 1 1 18 0 M${x - 14} ${y - 6} L${x + 14} ${y - 6} M${x} ${y + 9} L${x - 2} ${y + 55}`
    + ` M${x} ${y + 22} L${x - 16} ${y + 44} M${x} ${y + 22} L${x + 16} ${y + 40} M${x - 2} ${y + 55} L${x - 14} ${y + 92} M${x - 2} ${y + 55} L${x + 12} ${y + 92}`
    + (gun ? ` M${x + 10} ${y + 14} L${x - 12} ${y + 60}` : "");
  const MULE = (x, y) => `M${x} ${y} Q${x + 45} ${y - 18} ${x + 90} ${y} L${x + 92} ${y + 26} Q${x + 45} ${y + 36} ${x} ${y + 26} Z M${x + 90} ${y + 4} L${x + 112} ${y - 24} L${x + 124} ${y - 16} L${x + 104} ${y + 12}`
    + ` M${x + 8} ${y + 26} L${x + 4} ${y + 64} M${x + 24} ${y + 28} L${x + 26} ${y + 64} M${x + 70} ${y + 28} L${x + 66} ${y + 64} M${x + 86} ${y + 26} L${x + 90} ${y + 64}`
    + ` M${x + 18} ${y - 6} L${x + 18} ${y - 34} L${x + 72} ${y - 34} L${x + 72} ${y - 6} M${x + 18} ${y - 20} L${x + 72} ${y - 20}`;
  const CHUTE = (x, y) => `M${x - 46} ${y} Q${x} ${y - 70} ${x + 46} ${y} Q${x + 23} ${y - 12} ${x} ${y} Q${x - 23} ${y - 12} ${x - 46} ${y} M${x - 46} ${y} L${x - 12} ${y + 70} M${x + 46} ${y} L${x + 12} ${y + 70} M${x} ${y} L${x} ${y + 70}`
    + ` M${x - 16} ${y + 70} L${x + 16} ${y + 70} L${x + 16} ${y + 98} L${x - 16} ${y + 98} Z`;
  const DESK = (x, y) => `M${x} ${y} L${x + 150} ${y} M${x + 10} ${y} L${x + 10} ${y + 60} M${x + 140} ${y} L${x + 140} ${y + 60} M${x + 40} ${y - 62} L${x + 110} ${y - 62} L${x + 110} ${y - 12} L${x + 40} ${y - 12} Z M${x + 75} ${y - 12} L${x + 75} ${y}`
    + ` M${x + 84} ${y + 34} a14 14 0 1 1 -28 0 a14 14 0 1 1 28 0 M${x + 70} ${y + 48} L${x + 70} ${y + 96} M${x + 50} ${y + 96} L${x + 92} ${y + 96}`;
  const POPPY = (x, y, h) => `M${x} ${y} Q${x - 6} ${y - h / 2} ${x + 2} ${y - h} M${x + 2} ${y - h} a9 11 0 1 1 0.1 0 M${x - 2} ${y - h * 0.4} q-16 -6 -22 -20`;
  const SKETCH = {
    // --- hồ sơ Capone (10/2026): ga-ra phố Clark, con chó Highball, đoàn xe ở Hawthorne, ghế bồi thẩm ---
    garage: [
      ["M60 720 L1440 720", 3], ["M360 720 L360 250 L1140 250 L1140 720", 3],
      ["M620 720 L620 430 L880 430 L880 720 M620 520 L880 520 M750 430 L750 720", 2.5],
      ["M430 330 L560 330 L560 430 L430 430 Z M940 330 L1070 330 L1070 430 L940 430 Z", 2],
      ["M90 700 L90 640 L130 640 L150 590 L270 590 L290 640 L330 640 L330 700 Z M150 640 L290 640 " + C2(140, 702, 22) + " " + C2(285, 702, 22), 3],
      [MAN(420, 628, true) + " " + MAN(480, 628) + " " + MAN(540, 628) + " " + MAN(596, 628, true), 2.5],
    ],
    dogbark: [
      ["M80 180 L1420 180 M80 700 L1420 700", 3], ["M300 600 L300 380 L760 380 L760 600 M760 460 L900 460 L940 520 L940 600 Z", 3],
      [C2(400, 630, 40) + " " + C2(840, 630, 40), 3],
      ["M560 628 Q600 606 660 622 L664 664 M572 630 L568 672 M650 626 L652 672 M660 622 L690 598 L706 606 L694 628 M556 630 L540 606", 3],
      ["M600 612 Q580 520 620 470", 1.6], ["M724 584 q22 14 0 36 M752 568 q34 26 0 66 M784 552 q46 40 0 96", 2.5],
    ],
    motorcade: [
      ["M60 740 L1440 740", 3], ["M300 560 L300 140 L1200 140 L1200 560", 3],
      ["M400 200 L400 500 M520 200 L520 500 M640 200 L640 500 M760 200 L760 500 M880 200 L880 500 M1000 200 L1000 500 M1100 200 L1100 500 M300 300 L1200 300 M300 420 L1200 420", 1.4],
      ["M560 560 L560 500 L940 500 L940 560", 2.5],
      ...[120, 380, 640, 900, 1160].map((x) => [`M${x} 724 L${x} 668 L${x + 36} 668 L${x + 56} 622 L${x + 160} 622 L${x + 180} 668 L${x + 216} 668 L${x + 216} 724 Z ` + C2(x + 46, 726, 20) + " " + C2(x + 172, 726, 20), 2.5]),
      ["M230 640 L420 480 M490 640 L620 470 M750 640 L800 470 M1010 640 L960 470 M1270 640 L1090 480", 1.4],
    ],
    jurybox: [
      ["M560 250 L560 120 L940 120 L940 250 Z " + C2(750, 88, 20), 3], ["M260 640 L1240 640 M260 640 L260 740 M1240 640 L1240 740", 3],
      ...[0, 1, 2, 3, 4, 5].map((k) => [C2(400 + k * 140, 430, 18) + ` M${370 + k * 140} 500 Q${400 + k * 140} 452 ${430 + k * 140} 500`, 2.5]),
      ...[0, 1, 2, 3, 4, 5].map((k) => [C2(330 + k * 140, 550, 20) + ` M${296 + k * 140} 632 Q${330 + k * 140} 574 ${364 + k * 140} 632`, 2.5]),
    ],
    // --- hồ sơ Bulger (10/2026): thang máy ga-ra, xe đậu ở bãi biển, cho mèo ăn, tiệm rượu, xe lăn vào khu giam ---
    elevator: [
      ["M60 720 L1440 720", 3], ["M200 720 L200 330 L1300 330 L1300 720", 2],
      ["M640 720 L640 450 L860 450 L860 720", 3.5], ["M676 450 L676 720 M824 450 L824 720", 2.5], ["M720 392 L780 392 L780 428 L720 428 Z M738 410 L762 410", 2],
      [MAN(750, 628), 3.5],
      ["M90 700 L90 640 L130 640 L150 590 L270 590 L290 640 L330 640 L330 700 Z M150 640 L290 640 " + C2(140, 702, 22) + " " + C2(285, 702, 22), 3],
      [MAN(420, 628, true) + " " + MAN(500, 628, true) + " " + MAN(1010, 628, true) + " " + MAN(1090, 628, true), 2.5],
      ["M1180 720 L1180 520 L1230 520 L1230 720", 2.5],
    ],
    beachcar: [
      ["M60 430 L1440 430", 2], ["M60 478 Q300 462 520 478 T980 478 T1440 476 M120 530 Q380 514 620 530 T1100 530", 1.4],
      ["M60 700 L1440 700", 3], [C2(1180, 250, 46), 2.5], ["M240 700 L240 340 Q240 310 280 310 L300 310", 2],
      ["M480 690 L480 600 L560 600 L610 510 L890 510 L940 600 L1020 600 L1020 690 Z M560 600 L940 600 M750 510 L750 600", 3.5],
      [C2(580, 692, 40) + " " + C2(920, 692, 40), 3], [C2(680, 562, 18) + " " + C2(830, 562, 18), 3],
    ],
    catfeed: [
      ["M60 720 L1440 720", 3], ["M300 720 L300 200 L1200 200 L1200 720", 3], ["M420 720 L420 420 L600 420 L600 720 M576 572 L560 572", 3],
      ["M940 300 L1120 300 L1120 470 L940 470 Z M1030 300 L1030 470 M940 385 L1120 385", 2],
      [C2(700, 606, 13) + " M700 620 Q688 660 664 690 L694 718 M664 690 L650 718 M702 634 L766 690", 3.5],
      ["M770 704 L832 704 L822 720 L780 720 Z", 2.5],
      ["M852 700 Q884 656 932 690 L936 720 M858 702 L854 720 M932 690 Q964 636 994 656 M852 700 L838 690 L832 668 L846 678 L858 668 L862 690", 3],
    ],
    liquor: [
      ["M60 720 L1440 720", 3], ["M260 720 L260 240 L1240 240 L1240 720", 3], ["M260 330 L1240 330", 2.5],
      ["M340 400 L700 400 L700 640 L340 640 Z M460 400 L460 640 M580 400 L580 640", 2],
      ...[372, 492, 612].map((x) => [`M${x} 620 l0 -60 l10 -24 l0 -20 l12 0 l0 20 l10 24 l0 60 Z`, 1.8]),
      ["M820 720 L820 420 L980 420 L980 720 M958 572 L944 572 " + C2(900, 486, 22), 3], [MAN(1090, 628), 3.5],
      ["M1330 720 L1330 380 M1300 380 L1360 380 L1350 340 L1310 340 Z", 2.5],
    ],
    wheelchair: [
      ["M60 720 L1440 720", 3],
      ["M140 720 L140 260 M200 720 L200 260 M260 720 L260 260 M320 720 L320 260 M380 720 L380 260 M120 260 L400 260", 2],
      ["M1120 720 L1120 260 M1180 720 L1180 260 M1240 720 L1240 260 M1300 720 L1300 260 M1360 720 L1360 260 M1100 260 L1380 260", 2],
      [C2(760, 684, 36) + " " + C2(838, 708, 12), 3], ["M736 596 L736 644 L812 644 L832 700 M736 596 L718 584", 3.5],
      [C2(762, 590, 9) + " M762 599 L758 640 L806 640 L822 694 M760 614 L796 630", 3], [MAN(684, 628), 3], ["M700 668 L718 584", 2],   // người ngồi cùng cỡ với MAN
    ],
    // --- hồ sơ Escobar (10/2026): cuộc gọi cuối, mái ngói, xe tải, hà mã, mô tô ---
    phonecall: [
      ["M80 720 L1420 720", 3], ["M980 160 L1300 160 L1300 470 L980 470 Z M1140 160 L1140 470 M980 315 L1300 315", 3],
      ["M300 560 L760 560 M330 560 L330 720 M730 560 L730 720", 3], ["M560 530 L660 530 L650 560 L570 560 Z M575 520 Q610 495 645 520", 2.5],
      [MAN(470, 430), 3], ["M580 522 Q520 500 486 440", 2], [C2(700, 230, 46) + " M700 230 L700 198 M700 230 L724 240", 2.5],
    ],
    rooftop: [
      ["M60 760 L1440 760", 3], ["M420 760 L420 420 L1080 420 L1080 760", 3], ["M380 420 L750 250 L1120 420", 3.5],
      ["M470 380 L1030 380 M560 340 L940 340 M650 300 L850 300", 1.6], ["M560 470 L680 470 L680 580 L560 580 Z M620 470 L620 580", 2.5],
      ["M1080 470 L1300 380 L1440 440", 3], [MAN(900, 227, true), 3],
      ["M100 750 L100 680 L240 680 L270 712 L270 750 Z " + C2(140, 752, 14) + " " + C2(235, 752, 14), 2.5],
      ["M1180 750 L1180 680 L1320 680 L1350 712 L1350 750 Z " + C2(1220, 752, 14) + " " + C2(1315, 752, 14), 2.5],
      [MAN(330, 665, true) + " " + MAN(1130, 665, true), 2.5],
    ],
    truck: [
      ["M60 380 L300 220 L520 360 L760 200 L1040 380 L1300 260 L1440 360", 2], ["M60 700 L1440 700", 3],
      ["M300 420 L900 420 L900 660 L300 660 Z", 3], ["M900 500 L1060 500 L1120 580 L1120 660 L900 660 M930 520 L1040 520 L1080 580 L930 580 Z", 3],
      [C2(420, 680, 44) + " " + C2(780, 680, 44) + " " + C2(1020, 680, 44), 3], [C2(600, 628, 36) + " " + C2(600, 628, 13), 3.5],
      ["M540 570 Q600 540 660 570 M532 690 Q600 720 668 690", 1.6], [MAN(180, 605, true) + " " + MAN(1250, 605), 2.5],
    ],
    hippos: [
      ["M60 300 Q400 240 760 300 T1440 280", 3], ["M60 660 Q420 720 800 660 T1440 680", 3],
      ["M200 300 L200 190 M180 210 L200 190 L224 214 M1220 284 L1220 170 M1196 196 L1220 170 L1246 198", 2],
      ...[[360, 430], [640, 520], [920, 440], [1160, 540]].map(([x, y]) => [`M${x - 70} ${y} Q${x - 70} ${y - 46} ${x} ${y - 50} Q${x + 60} ${y - 50} ${x + 84} ${y - 20} L${x + 96} ${y} M${x + 40} ${y - 48} l6 -14 l10 12 M${x + 62} ${y - 40} l8 -12 l8 14 M${x - 96} ${y + 8} L${x + 124} ${y + 8}`, 3]),
      ["M260 470 L330 470 M520 560 L600 560 M1000 480 L1080 480 M760 600 L860 600", 1.6],
    ],
    motorbike: [
      ["M60 690 L1440 690", 3], ["M160 690 L160 300 Q160 270 200 270 M1340 690 L1340 300 Q1340 270 1300 270", 2],
      ["M330 610 L372 528 L590 528 L650 610 Z M290 610 L730 610 L730 668 L290 668 Z", 3], [C2(390, 672, 30) + " " + C2(640, 672, 30), 3],
      [C2(980, 656, 34) + " " + C2(1104, 656, 34) + " M980 656 L1030 594 L1092 594 L1104 656 M1030 594 L1010 564", 3],
      [MAN(1036, 486) + " " + MAN(1082, 494, true), 2.5],
    ],
    boy: [
      ["M80 700 L1420 700", 3], ["M150 700 L150 300 L430 250 L430 700", 3], ["M190 360 L270 350 L270 430 L190 440 Z", 2], ["M320 340 L400 330 L400 410 L320 420 Z", 2],
      ["M120 300 L460 245 L470 275 L130 330 Z", 2.5], ["M1100 700 L1100 330 L1380 360 L1380 700", 3], ["M1150 420 L1240 425 L1240 520 L1150 515 Z", 2],
      [C2(750, 330, 34), 4], ["M690 322 Q750 262 810 322", 4], ["M750 364 L744 500", 5], ["M748 398 L700 432", 4], ["M752 398 L798 420", 4],
      ["M744 500 L722 610 L706 690", 5], ["M744 500 L774 600 L792 690", 5], ["M560 392 L940 372", 4],
      ["M582 391 L560 520 M582 391 L612 520", 2], ["M542 520 Q586 592 630 520 Z", 3.5], [C2(570, 528, 13) + " " + C2(598, 524, 13), 2.5],
      ["M920 374 L898 505 M920 374 L950 505", 2], ["M880 505 Q924 577 968 505 Z", 3.5], [C2(910, 513, 13) + " " + C2(938, 509, 13), 2.5],
    ],
    dinner: [
      ["M80 720 L1420 720", 3], ["M300 720 L500 560 L1000 560 L1200 720", 2.5], ["M500 560 L500 120 M1000 560 L1000 120", 2],
      ["M560 560 L560 260 L720 260 L720 560", 3], ["M720 260 L800 292 L800 592 L720 560", 3],
      [C2(640, 330, 24), 3], ["M640 354 L636 470 M640 380 L610 430 M640 380 L668 432 M636 470 L620 552 M636 470 L654 552", 3],
      ["M520 610 a230 60 0 1 0 460 0 a230 60 0 1 0 -460 0", 4], ["M600 660 L588 720 M900 660 L912 720", 4],
      ["M620 600 a40 10 0 1 0 80 0 a40 10 0 1 0 -80 0 M800 596 a40 10 0 1 0 80 0 a40 10 0 1 0 -80 0 M720 616 a34 9 0 1 0 68 0 a34 9 0 1 0 -68 0", 2.5],
      ["M750 120 L750 226", 2], ["M700 228 L800 228 L780 196 L720 196 Z", 3],
      ["M400 560 L400 720 M400 640 L480 640 L480 720", 3.5], ["M1100 560 L1100 720 M1100 640 L1020 640 L1020 720", 3.5],
    ],
    boat: [
      ["M80 470 Q300 420 500 470 T900 460 T1420 470", 2], ["M80 640 Q380 620 700 640 T1420 640", 2], ["M120 690 Q420 670 740 690 T1420 690", 2],
      ["M440 560 Q750 640 1110 560 L1070 604 Q750 664 482 604 Z", 4.5], ["M760 566 L760 180", 4],
      ["M760 190 L982 232 L1002 522 L760 542 Z", 3.5], ["M760 262 L990 292 M760 332 L996 362 M760 402 L999 430 M760 472 L1001 492", 2],
      ["M560 548 q20 -32 42 0 M610 552 q20 -32 42 0 M660 556 q20 -32 42 0", 3], [C2(1044, 468, 18), 3], ["M1044 486 L1034 552", 4],
      ["M1066 420 L980 690", 3],
    ],
    // từ đường: hoành phi, bài vị, lư hương — cửa sau mở vào xưởng (bình cầu, bếp lửa)
    altar: [
      ["M80 720 L1420 720", 3], ["M200 720 L200 140 M1300 720 L1300 140", 3], ["M160 140 L1340 140 M160 170 L1340 170", 2.5],
      ["M560 200 L940 200 L940 290 L560 290 Z", 3], ["M580 215 L920 215 L920 275 L580 275 Z", 1.5],
      ["M620 230 l30 0 l-10 30 M700 230 l0 32 M690 245 l24 0 M780 228 l20 34 M800 228 l-20 34 M860 230 l24 0 l0 30", 2],
      ["M640 430 L680 430 L680 340 L660 325 L640 340 Z M820 430 L860 430 L860 340 L840 325 L820 340 Z", 2.5], ["M730 400 L730 330 L750 315 L770 330 L770 400", 2.5],
      ["M520 430 L980 430 L980 450 L520 450 Z", 3], ["M545 450 L545 720 M955 450 L955 720", 4], ["M560 450 L560 620 L940 620 L940 450", 2],
      ["M720 430 L725 400 L775 400 L780 430", 3], ["M740 400 L736 350 M750 400 L750 345 M760 400 L764 350", 1.5], ["M750 340 q-15 -20 0 -40 q15 -20 0 -40", 1.5],
      ["M1060 720 L1060 380 L1220 380 L1220 720", 3], ["M1070 630 L1210 630", 3],
      ["M1095 520 L1115 520 M1100 520 L1100 570 L1080 630 M1115 520 L1115 570 L1135 630", 2.5], ["M1158 560 L1180 560 M1163 560 L1163 590 L1150 630 M1177 560 L1177 590 L1190 630", 2.5],
      ["M1105 680 q8 -14 0 -26 q14 10 6 26 M1165 680 q8 -14 0 -26 q14 10 6 26", 2], ["M1080 690 L1200 690", 2.5],
    ],
    // nhà thạch khố môn bên ngoài — mặt cắt bên trong là tường bê tông, lỗ châu mai, nòng súng
    pillbox: [
      ["M80 720 L1420 720", 3], ["M250 720 L250 260 L750 260 L750 720", 3], ["M220 260 L500 160 L780 260", 3],
      ["M420 720 L420 470 L580 470 L580 720", 3], ["M400 470 Q500 400 600 470", 3], ["M500 470 L500 720", 2],
      ["M300 320 L380 320 L380 400 L300 400 Z M620 320 L700 320 L700 400 L620 400 Z", 2],
      ["M770 500 L830 500 M815 488 L830 500 L815 512", 2.5],
      ["M850 720 L850 260 L1350 260 L1350 720", 3], ["M820 260 L1100 160 L1380 260", 3], ["M890 720 L890 300 L1310 300 L1310 720", 2],
      ["M850 700 L890 660 M850 640 L890 600 M850 580 L890 540 M850 400 L890 360 M850 340 L890 300 M1310 700 L1350 660 M1310 640 L1350 600 M1310 580 L1350 540 M1310 520 L1350 480 M1310 460 L1350 420 M1310 400 L1350 360 M1310 340 L1350 300", 1.5],
      ["M840 470 L900 470 M840 490 L900 490", 3], ["M905 480 L1010 480", 6],
      [C2(1060, 446, 22), 3], ["M1056 468 L1084 560 L1044 640 M1084 560 L1124 640", 3.5], ["M1062 492 L1008 482", 3.5],
    ],
    // tàu khách rời bến — một bóng người đứng lại trên cầu tàu
    liner: [
      ["M80 560 Q400 540 750 560 T1420 560", 2], ["M80 640 Q450 620 800 640 T1420 640", 2], ["M80 700 Q500 685 900 700 T1420 700", 1.5],
      ["M80 520 L380 520 L380 545 L80 545 Z", 3], ["M120 545 L120 600 M200 545 L200 600 M280 545 L280 600 M360 545 L360 600", 3],
      [C2(300, 470, 13), 2.5], ["M300 483 L298 520 M299 495 L284 512 M299 495 L314 512", 2.5],
      ["M600 470 L1380 470 L1330 560 L650 560 Z", 4.5], ["M720 470 L720 410 L1220 410 L1220 470", 3], ["M800 410 L800 360 L1140 360 L1140 410", 3],
      [C2(720, 510, 9) + " " + C2(800, 510, 9) + " " + C2(880, 510, 9) + " " + C2(960, 510, 9) + " " + C2(1040, 510, 9) + " " + C2(1120, 510, 9) + " " + C2(1200, 510, 9), 2],
      ["M880 360 L870 260 L930 260 L940 360 M1020 360 L1010 260 L1070 260 L1080 360", 3.5],
      ["M900 255 q-40 -40 -100 -30 q-60 10 -110 -20 M1040 255 q-40 -40 -100 -30 q-60 10 -110 -20", 2],
      ["M1300 470 L1300 300", 2.5], ["M1300 300 L1350 315 L1300 330", 2], ["M1380 520 q30 10 60 0 M1370 545 q40 10 70 0", 2],
    ],
    // ngựa chồm lên trong sân tối, cạnh xe kéo; một vật nằm dưới đất
    horse: [
      ["M80 720 L1420 720", 3], ["M120 720 L120 200 M1380 720 L1380 200", 2.5],
      [C2(1050, 620, 100), 4], ["M1050 520 L1050 720 M950 620 L1150 620 M980 550 L1120 690 M1120 550 L980 690", 2],
      ["M900 520 L1300 520 L1300 440 L900 440 Z", 3.5], ["M900 500 L700 470 M900 520 L700 500", 3],
      ["M520 420 Q600 360 700 400 Q720 440 690 480 Q600 500 540 470 Z", 4], ["M690 420 Q720 330 760 300 L800 320 L790 345 L750 350 Q730 400 700 440", 3.5],
      ["M680 460 L730 420 L760 440 M660 470 L700 520 L740 500", 3.5], ["M560 480 L540 600 L560 720 M600 490 L610 600 L590 720", 4],
      ["M520 430 Q470 450 460 520", 3], ["M720 340 q-10 20 -5 40 M735 325 q-10 20 -5 40", 2],
      ["M300 700 Q360 660 440 690 Q460 710 420 720 L300 720 Z", 3],
    ],
    // phòng trọ: hàng người ngủ gục trên sợi dây thừng căng ngang (2 xu)
    rope: [
      ["M80 720 L1420 720", 3], ["M80 160 L1420 160", 2], ["M640 200 L860 200 L860 330 L640 330 Z M750 200 L750 330 M640 265 L860 265", 2],
      ["M150 600 L1350 600 M150 620 L1350 620 M200 620 L200 720 M700 620 L700 720 M1300 620 L1300 720", 3],
      ["M120 400 L120 720 M1380 400 L1380 720", 4], ["M120 470 Q750 492 1380 470", 4],
      [C2(340, 455, 26) + " " + C2(600, 458, 26) + " " + C2(860, 459, 26) + " " + C2(1120, 456, 26), 3],
      ["M300 600 Q290 530 330 482 M560 600 Q550 530 590 485 M820 600 Q810 530 850 486 M1080 600 Q1070 530 1110 483", 3.5],
      ["M330 485 L390 480 L398 515 M590 488 L650 484 L658 518 M850 489 L910 485 L918 520 M1110 486 L1170 482 L1178 516", 3],
      ["M300 600 L330 700 M560 600 L590 700 M820 600 L850 700 M1080 600 L1110 700", 3],
    ],
    // cảnh sát xách đèn bão rọi vào góc quảng trường
    lantern: [
      ["M80 720 L1420 720 M300 720 L620 420 M1200 720 L880 420", 2], ["M80 160 L620 420 M1420 160 L880 420 M620 420 L880 420 L880 160 M620 420 L620 160", 2],
      ["M380 300 Q410 250 440 300 Z", 3], [C2(410, 325, 24), 3], ["M380 350 L350 560 L470 560 L440 350 Z", 3.5], ["M380 560 L370 700 M440 560 L455 700", 4],
      ["M440 380 L520 430", 4], ["M510 430 L540 430 L545 470 L505 470 Z", 3], ["M545 450 L1100 600 M545 462 L1100 700", 1.5],
      ["M1050 640 Q1120 610 1190 650 Q1180 690 1100 690 Z", 3],
    ],
    // chiếc hộp bưu kiện nhỏ buộc dây, có nhãn và dấu bưu điện
    parcel: [
      ["M200 640 L1300 640", 3], ["M520 380 L880 340 L1040 420 L680 470 Z", 4], ["M520 380 L520 560 L680 650 L680 470", 4], ["M680 650 L1040 590 L1040 420", 4],
      ["M600 425 L960 380 M780 360 L860 445", 2], ["M600 425 L600 605 M960 380 L960 610", 2],
      ["M560 470 L640 505 L640 560 L560 525 Z", 2], ["M570 495 l50 22 M570 510 l40 18", 1.5], [C2(900, 520, 40), 2],
    ],
    // cửa phòng số 13: ô kính vỡ, bàn tay thò vào mở then, áo khoác chắn gió
    window: [
      ["M80 720 L1420 720", 3], ["M400 720 L400 180 L680 180 L680 720", 3.5], ["M440 240 L640 240 L640 420 L440 420 Z M440 470 L640 470 L640 680 L440 680 Z", 2],
      ["M640 450 L690 450", 3], ["M760 250 L1140 250 L1140 560 L760 560 Z M950 250 L950 560 M760 405 L1140 405", 3],
      ["M760 470 L820 430 L860 480 L800 520 Z M820 430 L840 405 M860 480 L900 470", 2],
      ["M700 470 Q760 470 810 475 M700 495 Q760 495 805 495", 3], ["M810 475 l20 -6 M810 482 l22 0 M808 490 l20 6", 2],
      ["M970 270 Q1050 300 1120 270 L1110 390 Q1040 370 980 390 Z", 2], ["M1300 720 L1300 300 M1270 300 L1330 300 L1320 250 L1280 250 Z", 3],
    ],
    // người đánh xe đứng cạnh cổng chuồng ngựa, "tấm bạt" dưới đất, xe phía sau
    carter: [
      ["M80 720 L1420 720", 3], ["M200 720 L200 260 L620 260 L620 720 M200 260 L410 200 L620 260", 3],
      ["M260 300 L260 720 M330 300 L330 720 M400 300 L400 720 M470 300 L470 720 M540 300 L540 720", 2],
      ["M240 710 Q330 660 450 690 Q480 710 450 720 L240 720 Z", 3],
      ["M820 290 Q860 260 900 290 L910 300 L810 300 Z", 3], [C2(860, 325, 26), 3], ["M820 355 L790 560 L930 560 L900 355 Z", 3.5],
      ["M820 560 L815 700 M900 560 L905 700", 4], ["M820 380 L780 480 M900 380 L940 480", 3.5],
      [C2(1250, 620, 90), 3.5], ["M1100 520 L1420 520 L1420 450 L1100 450 Z", 3], ["M1250 530 L1250 710 M1160 620 L1340 620", 2],
      ["M100 600 Q400 580 700 600 M800 640 Q1100 620 1400 640", 1.5],
    ],
    // đoàn la thồ và người cầm súng lội qua sông, núi phía sau (trận Ban Khwan 1967)
    convoy: [
      ["M80 300 L250 190 L400 260 L560 160 L740 250 L900 180 L1080 250 L1240 170 L1420 260", 2],
      ["M80 560 Q400 540 750 560 T1420 560", 2], ["M80 640 Q420 620 760 640 T1420 640", 1.5], ["M80 710 Q450 690 820 710 T1420 710", 1.5],
      [MULE(160, 470), 3], [MAN(330, 420, 1), 3], [MULE(470, 486), 3], [MAN(640, 436, 1), 3], [MULE(780, 470), 3], [MAN(950, 420, 1), 3],
      [MULE(1090, 486), 3], [MAN(1270, 436, 1), 3],
    ],
    // máy bay vận tải không phù hiệu thả dù tiếp tế xuống thung lũng rừng (Chiến dịch Giấy)
    airdrop: [
      ["M80 720 L260 600 L420 680 L600 560 L780 660 L960 580 L1160 670 L1420 590", 2.5],
      ["M150 720 q20 -40 40 0 M330 700 q20 -40 40 0 M700 690 q20 -40 40 0 M1050 700 q20 -40 40 0 M1300 690 q20 -40 40 0", 2],
      ["M520 150 Q760 120 1000 150 Q1040 160 1000 172 Q760 195 540 170 Z", 4], ["M700 156 L640 230 L700 230 L800 162", 3.5], ["M760 150 L820 100 L860 102 L800 152", 2.5],
      ["M540 160 L480 120 L520 120 L590 156", 3],
      [CHUTE(560, 300), 3], [CHUTE(760, 340), 3], [CHUTE(960, 290), 3], [CHUTE(1140, 360), 3],
    ],
    // phòng giam: song sắt, cửa sổ nhỏ trên cao, một người ngồi đọc sách (nhà tù Mandalay 1969)
    prison: [
      ["M80 720 L1420 720", 3], ["M300 120 L300 720 M1200 120 L1200 720 M300 120 L1200 120", 3],
      ["M640 200 L860 200 L860 320 L640 320 Z M695 200 L695 320 M750 200 L750 320 M805 200 L805 320", 2.5],
      ["M350 120 L350 720 M430 120 L430 720 M510 120 L510 720 M1000 120 L1000 720 M1080 120 L1080 720 M1150 120 L1150 720", 4],
      ["M600 560 L900 560 L900 590 L600 590 Z M620 590 L620 720 M880 590 L880 720", 3],
      [C2(750, 420, 26), 3.5], ["M750 446 L746 556 M748 476 L712 516 L760 520 M750 476 L786 512 L740 522", 3.5],
      ["M712 510 L790 510 L800 540 L702 540 Z", 2.5], ["M746 556 L700 560 L690 640 M746 556 L800 560 L810 640", 3.5],
    ],
    // phòng lừa đảo trực tuyến: dãy bàn máy tính, người ngồi quay lưng, cửa sổ chấn song, đồng hồ trên tường
    scamroom: [
      ["M80 720 L1420 720", 3], ["M80 150 L1420 150", 2], ["M1180 190 L1340 190 L1340 330 L1180 330 Z M1220 190 L1220 330 M1260 190 L1260 330 M1300 190 L1300 330", 3],
      [C2(260, 230, 40), 3], ["M260 230 L260 204 M260 230 L282 240", 2.5],
      [DESK(140, 470), 3], [DESK(420, 470), 3], [DESK(700, 470), 3], [DESK(980, 470), 3],
      ["M140 600 L1260 600", 1.5],
    ],
    // nông dân đội nón lá thu hoạch nhựa anh túc trên sườn núi
    harvest: [
      ["M80 720 Q500 520 1420 600", 3], ["M80 300 L260 210 L420 270 L620 190 L820 260 L1040 200 L1260 260 L1420 220", 2],
      [POPPY(200, 700, 120) + " " + POPPY(270, 690, 140) + " " + POPPY(340, 676, 110) + " " + POPPY(420, 664, 130), 2.5],
      [POPPY(980, 590, 130) + " " + POPPY(1060, 588, 110) + " " + POPPY(1140, 590, 140) + " " + POPPY(1220, 594, 120) + " " + POPPY(1300, 600, 130), 2.5],
      ["M640 420 L760 420 L700 380 Z", 3.5], ["M700 420 Q690 470 650 500 M700 430 Q720 480 760 520 L780 600 M650 500 L630 610", 3.5],
      ["M676 470 L620 520 M720 470 L770 470 L790 500", 3], ["M760 520 L840 520 L830 590 L770 590 Z", 3],
    ],
    // tháp sòng bạc mái vòm bên bờ sông, phà chạy ngang (đặc khu hôm nay)
    casino: [
      ["M80 600 Q400 580 750 600 T1420 600", 2], ["M80 680 Q450 660 800 680 T1420 680", 1.5],
      ["M80 560 L1420 560", 2.5], ["M640 560 L640 260 L860 260 L860 560", 3.5], ["M620 260 L880 260 L860 230 L640 230 Z", 3],
      ["M690 230 Q750 120 810 230", 3.5], ["M750 150 L750 100", 2.5],
      ["M670 300 L830 300 M670 350 L830 350 M670 400 L830 400 M670 450 L830 450 M670 500 L830 500", 1.5],
      ["M420 560 L420 380 L560 380 L560 560 M960 560 L960 400 L1120 400 L1120 560 M1160 560 L1160 450 L1260 450 L1260 560", 3],
      ["M300 640 L460 640 L440 662 L320 662 Z M350 640 L350 615 L410 615 L410 640", 3],
    ],
    // máy bay chao đảo giữa mưa trên dãy núi
    plane: [
      ["M80 720 L300 480 L460 640 L640 400 L860 660 L1040 460 L1250 640 L1420 520", 3],
      ["M200 120 L180 180 M320 90 L300 150 M440 140 L420 200 M1120 110 L1100 170 M1240 160 L1220 220 M1360 100 L1340 160 M260 260 L240 320 M1300 300 L1280 360 M380 380 L360 440 M1180 360 L1160 420", 1.5],
      ["M520 300 Q760 270 1000 300 Q1040 310 1000 322 Q760 345 540 320 Z", 4], ["M540 312 L480 250 L520 250 L590 300", 3], ["M520 318 L470 340 L540 330", 2.5],
      ["M720 318 L640 400 L700 400 L820 322", 3.5], ["M740 300 L820 250 L860 252 L800 302", 2.5], ["M960 300 Q985 296 1000 304", 2],
      ["M480 280 q-80 -30 -160 -10 q-80 20 -150 -20", 2], ["M1200 60 L1170 170 L1210 170 L1170 290", 3],
    ],
    // pháo đài đá 1847 bên bờ vịnh: tường đá, vọng lâu, cổng nam, nòng pháo; núi phía sau
    fort: [
      ["M80 300 L260 180 L420 260 L560 150 L760 250 L900 170 L1120 260 L1260 190 L1420 280", 2],
      ["M80 720 L1420 720", 3], ["M80 680 Q400 660 700 680 T1420 680", 1.5],
      ["M220 640 L220 400 L1280 400 L1280 640", 4], ["M220 400 L220 370 L260 370 L260 400 M320 400 L320 370 L360 370 L360 400 M420 400 L420 370 L460 370 L460 400 M1040 400 L1040 370 L1080 370 L1080 400 M1140 400 L1140 370 L1180 370 L1180 400 M1240 400 L1240 370 L1280 370 L1280 400", 2.5],
      ["M640 640 L640 500 Q750 430 860 500 L860 640", 4], ["M750 470 L750 640", 2],
      ["M600 400 L600 300 L900 300 L900 400 M570 300 L750 230 L930 300", 3.5], ["M680 330 L820 330 L820 380 L680 380 Z", 2.5],
      ["M260 440 L360 440 L360 520 L260 520 Z M1140 440 L1240 440 L1240 520 L1140 520 Z", 2],
      ["M300 600 L470 600 M300 620 L470 620 M1030 600 L1200 600 M1030 620 L1200 620", 1.5],
      ["M400 470 L330 455 M1100 470 L1170 455 M520 470 L460 455 M980 470 L1040 455", 5],
      ["M250 560 L1250 560", 1.2], ["M250 480 L590 480 M910 480 L1250 480", 1.2],
    ],
    // cô gái đứng trên boong tàu, ôm hộp kèn, bến cảng Hồng Kông phía trước
    oboe: [
      ["M80 560 Q400 540 750 560 T1420 560", 2], ["M80 640 Q450 620 800 640 T1420 640", 2],
      ["M900 520 L960 430 L1010 470 L1080 360 L1130 420 L1200 330 L1260 410 L1320 380 L1420 450", 2.5],
      ["M940 520 L940 470 L980 470 L980 520 M1010 520 L1010 440 L1050 440 L1050 520 M1090 520 L1090 400 L1130 400 L1130 520 M1170 520 L1170 450 L1210 450 L1210 520", 2],
      ["M80 600 L760 600 L700 700 L80 700", 4.5], ["M80 600 L80 520 M200 600 L200 520 M320 600 L320 520 M440 600 L440 520 M560 600 L560 520 M80 520 L620 520", 2.5],
      [C2(380, 330, 30), 3.5], ["M352 318 Q380 280 410 318 L414 350 M350 318 L346 352", 2.5],
      ["M380 360 L372 470 M376 390 L330 430 M378 390 L420 430", 3.5], ["M340 470 L410 470 L420 540 L330 540 Z", 3],
      ["M372 540 L360 600 M392 540 L400 600", 3.5], ["M310 420 L450 420 L450 450 L310 450 Z", 3], ["M330 435 L430 435", 1.5],
      ["M600 200 q30 -20 60 0 q30 -20 60 0 M700 150 q20 -14 40 0 q20 -14 40 0", 1.5],
    ],
    // mặt cắt: hai tấm bia đá nằm dưới lòng đất, bên trên là những khối nhà chồng chất
    plaque: [
      ["M80 420 L1420 420", 3], ["M80 440 L1420 440", 1.5],
      ["M140 420 L140 120 L300 120 L300 420 M300 420 L300 80 L470 80 L470 420 M470 420 L470 150 L620 150 L620 420 M620 420 L620 60 L800 60 L800 420 M800 420 L800 130 L960 130 L960 420 M960 420 L960 90 L1130 90 L1130 420 M1130 420 L1130 160 L1300 160 L1300 420", 2.5],
      ["M170 160 L270 160 M170 200 L270 200 M170 240 L270 240 M330 120 L440 120 M330 160 L440 160 M330 200 L440 200 M650 100 L770 100 M650 140 L770 140 M650 180 L770 180 M990 130 L1100 130 M990 170 L1100 170 M990 210 L1100 210", 1.5],
      ["M520 70 L520 40 M560 70 L560 30 M900 90 L900 50 M1060 60 L1060 20", 2],
      ["M120 480 Q300 470 500 490 T900 480 T1380 490 M120 560 Q350 545 600 565 T1100 555 T1380 565 M120 660 Q400 650 700 665 T1380 660", 1.2],
      ["M470 580 L690 560 L700 650 L480 670 Z", 4], ["M520 595 L520 640 M560 592 L560 636 M600 588 L600 634 M640 585 L640 630", 2],
      ["M760 600 L1040 580 L1050 660 L770 680 Z", 4], ["M800 615 L800 660 M850 612 L850 656 M900 608 L900 652 M950 604 L950 648 M1000 600 L1000 644", 2],
      ["M560 520 L560 545 M552 535 L560 548 L568 535 M900 520 L900 548 M892 538 L900 551 L908 538", 2],
    ],
  };
  B.sketch = (s, d) => {
    el("div", "skbg", null, d);
    const svg = sv("svg", { class: "sksvg", viewBox: "0 0 1500 820" }, d), id = "skw" + (++UID);
    const f = sv("filter", { id }, sv("defs", {}, svg));
    sv("feTurbulence", { type: "fractalNoise", baseFrequency: ".035", numOctaves: 2, seed: 3 }, f); sv("feDisplacementMap", { in: "SourceGraphic", scale: 3.5 }, f);
    const g = sv("g", { filter: `url(#${id})` }, svg), paths = SKETCH[s.art] || SKETCH.boy;
    const dd = s.drawDur ?? Math.min(4.5, (s.t1 - s.t0) * 0.7), n = paths.length;
    paths.forEach(([pd, w], k) => { const p = sv("path", { d: pd, class: "ink", "stroke-width": w }, g); draw(p, s.t0 + 0.3 + (k / n) * dd, Math.max(0.25, dd / n * 1.6), "steps(6)"); });
    tl.fromTo(svg, { scale: 1.0 }, { scale: 1.05, duration: Math.max(0.3, s.t1 - s.t0), ease: "none", immediateRender: false }, s.t0);
    if (s.title) { const t = el("div", "sktitle", esc(s.title), d); tl.to(t, { opacity: 1, duration: 0.5 }, s.t0 + 0.3 + dd); }
    common({ ...s, illus: s.illus ?? "TRANH MINH HỌA" }, d);
  };

  // chuyển cảnh tự xoay vòng (theme có autoTr): chọn kiểu ít dùng nhất, không trùng kiểu vừa dùng, tất định theo seed
  const TR = {
    push: [{ x: 140, opacity: 0 }, { x: 0, opacity: 1 }], pushup: [{ y: 110, opacity: 0 }, { y: 0, opacity: 1 }],
    zoom: [{ scale: 1.14, opacity: 0 }, { scale: 1, opacity: 1 }], wipe: [{ clipPath: "inset(0% 100% 0% 0%)" }, { clipPath: "inset(0% 0% 0% 0%)" }],
    iris: [{ clipPath: "circle(0% at 50% 50%)" }, { clipPath: "circle(80% at 50% 50%)" }], blurfade: [{ filter: "blur(16px)", opacity: 0 }, { filter: "blur(0px)", opacity: 1 }],
  };
  const trUse = {}; let trLast = null;
  const pickTr = () => { const ks = Object.keys(TR).filter((k) => k !== trLast); let best = null, bu = 1e9;
    ks.forEach((k) => { const u = (trUse[k] || 0) + rnd() * 0.9; if (u < bu) { bu = u; best = k; } }); trUse[best] = (trUse[best] || 0) + 1; trLast = best; return best; };

  // cảnh riêng kênh MIM (assets/engine/lab.js, nạp trước file này) -- không có file thì kênh khác y như cũ
  if (window.labScenes) window.labScenes({ B, tl, el, sv, esc, px, fsz, rnd, bg, common, W, H, C });
  if (window.chartScenes) window.chartScenes({ B, tl, el, sv, esc, px, fsz, rnd, bg, common, W, H, C });

  /* ---------- 3 cảnh tuỳ chọn #733 — CHỈ chạy khi spec ghi đúng type (escape | glass | zoom); không nằm trong gợi ý/bộ chọn/xoay vòng nào ----------
     Kỹ thuật học từ repo cộng đồng shawn137080/video-effects (không chép tài nguyên): lớp chủ thể cắt rời chồng lên ảnh cùng toạ độ rồi đẩy ra khỏi khung;
     kính mờ = backdrop-filter + viền sáng + vệt quét; lao xuyên ảnh = phóng vào một điểm rồi mờ nhoè sang cảnh kế.
     escape {img (cần img/<khoá>_cut.png cạnh ảnh: motion/long/cutout.py), bg?, focus?, anchor?, frame?{x,y,w,h}, push?{s,x,y,r}, pushAt?, head?, headAt?, tone?}
     glass  {text, bg|vid, k?, by?, y?, size?, panelAt?, textAt?, veil?, bgTone?}
     zoom   {img, focus?, dive?, to?, over?, tone?}  -- Long chỉ dùng ở chỗ sang chương
     look "collage": escape = ảnh in giấy xé + hình cắt viền giấy; glass = giấy can mờ; zoom = ảnh đen trắng. sfx: escape pushAt -> whoosh+thud; zoom -> whoosh trước cú lao */
  const fxWords = (ln) => { let on = false; return ln.split(/\s+/).filter(Boolean).map((w) => { const o = on, k = (w.match(/\*/g) || []).length; if (k % 2) on = !on; const x = esc(w.replace(/\*/g, "")); return (o || k) ? "<b>" + x + "</b>" : x; }); };   // *từ nhấn*: nhấn theo từng từ (không để thẻ b vắt qua nhiều span)
  const fxRich = (t) => esc(t).replace(/\*(.+?)\*/g, "<b>$1</b>");
  const fxDiveOver = (s) => (s.type === "zoom" ? (s.over ?? (0.4 * (s.dive ?? 0.8) + 0.05)) : 0);
  const fxCover = (m, w, h, fo) => { const k = Math.max(w / m.w, h / m.h), iw = m.w * k, ih = m.h * k;
    return { iw, ih, il: Math.min(0, Math.max(w - iw, w / 2 - fo[0] * iw)), it: Math.min(0, Math.max(h - ih, h / 2 - fo[1] * ih)) }; };
  B.escape = (s, d) => {
    const m = IM(s.img); if (!m.cut) throw new Error("escape: ảnh " + s.img + " thiếu img/" + s.img + "_cut.png (chạy motion/long/cutout.py)");
    const BD = s.border ?? (COLLAGE ? 16 : 14), kf = Math.min(1100 / m.w, 600 / m.h), dw = Math.round(m.w * kf) + 2 * BD, dh = Math.round(m.h * kf) + 2 * BD;
    const fr = Object.assign({ w: dw, h: dh, x: Math.round((W - dw) / 2), y: 130 }, s.frame || {}), hw = fr.w - 2 * BD, hh = fr.h - 2 * BD;
    const fo = s.focus || [0.5, 0.5], an = s.anchor || [0.5, 0.9], g = fxCover(m, hw, hh, fo);
    const frame = el("div", "fxe-frame" + (COLLAGE ? " fxe-cj" : ""), null, d); Object.assign(frame.style, { left: px(fr.x), top: px(fr.y), width: px(fr.w), height: px(fr.h), borderWidth: px(BD) });
    if (COLLAGE) { const pp = el("div", "cjp", null, d); Object.assign(pp.style, { left: px(fr.x), top: px(fr.y), width: px(fr.w), height: px(fr.h) }); el("div", "pp", null, pp); d.insertBefore(pp, frame);
      cjTape(d, fr.x + fr.w / 2 - 75, fr.y - 26, -4); }
    const hole = el("div", "fxe-hole", null, frame);
    const bg = s.bg ? IM(s.bg) : m, bgc = s.bg ? fxCover(bg, hw, hh, s.bgFocus || [0.5, 0.5]) : g;
    const pic = el("img", COLLAGE ? "bw" : toneCls(s.tone || "color"), null, hole); pic.src = bg.src; Object.assign(pic.style, { left: px(bgc.il), top: px(bgc.it), width: px(bgc.iw), height: px(bgc.ih) });
    const dim = el("div", "fxe-dim", null, hole);
    const cut = el("div", "fxe-cut", null, d); Object.assign(cut.style, { left: px(fr.x + BD + g.il), top: px(fr.y + BD + g.it), width: px(g.iw), height: px(g.ih), transformOrigin: `${an[0] * g.iw}px ${an[1] * g.ih}px` });
    const cin = COLLAGE ? el("div", "cjcut", null, cut) : cut; if (COLLAGE) Object.assign(cin.style, { left: 0, top: 0, width: px(g.iw), height: px(g.ih) });
    const ci = el("img", null, null, cin); ci.src = m.cut; Object.assign(ci.style, { width: px(g.iw), height: px(g.ih) });
    const clip0 = `inset(${-g.it}px ${g.iw + g.il - hw}px ${g.ih + g.it - hh}px ${-g.il}px)`, clip1 = "inset(-900px -900px -900px -900px)";
    tl.set(cut, { clipPath: clip0 }, 0);
    const P = Object.assign({ s: 1.28, x: 0, y: 0, r: -2.5 }, s.push || {}), ta = s.pushAt ?? s.t0 + 0.9, pe = COLLAGE ? stepEase("back.out(1.5)", 0.6) : "back.out(1.7)";
    if (s.t0 > 0.05) tl.fromTo(frame, { y: 70, opacity: 0, rotation: 2 }, { y: 0, opacity: 1, rotation: 0, duration: 0.45, ease: "power3.out", immediateRender: false }, s.t0 - 0.1);
    else tl.fromTo(frame, { scale: 1.04 }, { scale: 1, duration: 0.7, ease: "power2.out", immediateRender: false }, 0);
    tl.to(cut, { clipPath: clip1, duration: 0.01 }, ta - 0.01);
    tl.fromTo(cut, { scale: 1, x: 0, y: 0, rotation: 0, ...(COLLAGE ? {} : { filter: "drop-shadow(0px 0px 0px rgba(0,0,0,0))" }) },
      { scale: P.s, x: P.x, y: P.y, rotation: P.r, ...(COLLAGE ? {} : { filter: "drop-shadow(0px 36px 40px rgba(0,0,0,.7))" }), duration: 0.6, ease: pe, immediateRender: false }, ta);
    tl.fromTo(cut, { scale: P.s, y: P.y }, { scale: P.s * 1.03, y: P.y - 10, duration: Math.max(0.4, s.t1 - ta - 0.6), ease: "sine.inOut", immediateRender: false }, ta + 0.6);
    tl.to(dim, { opacity: 0.5, duration: 0.5, ease: "power2.out" }, ta);
    if (!COLLAGE) { tl.to(frame, { scale: 0.98, duration: 0.18, yoyo: true, repeat: 1, ease: "power2.out" }, ta); flash(ta, 0.14); }
    if (s.head) { const hd = el("div", "fxe-head" + (COLLAGE ? " cj" : ""), esc(s.head).replace(/\n/g, "<br/>"), d); hd.style.fontSize = px(fsz(String(s.head).split("\n").reduce((a, b) => (a.length > b.length ? a : b)), 80, 1500, 0.6)); hd.style.top = px(fr.y + fr.h + 30);
      tl.fromTo(hd, { opacity: 0, y: 24 }, { opacity: 1, y: 0, duration: 0.4, ease: "power3.out", immediateRender: false }, s.headAt ?? ta + 0.2); }
    common(s, d);
  };
  B.glass = (s, d) => {
    bg({ ...s, bgTone: s.bgTone || "color" }, d, s.veil ?? 0.25);
    // câu dài một dòng co chữ tới mức không đọc được trên điện thoại: tự xuống dòng ~30 ký tự (tối đa 4 dòng), giữ cặp *nhấn* khi ngắt giữa cụm
    const wrapG = (ln) => { const n = ln.replace(/\*/g, "").length; if (n <= 36) return [ln]; const lim = Math.max(26, Math.ceil(n / Math.min(4, Math.ceil(n / 30))) + 2), out = []; let cur = "", on = false;
      ln.split(" ").forEach((w) => { if (cur && (cur + " " + w).replace(/\*/g, "").length > lim) { out.push(cur + (on ? "*" : "")); cur = (on ? "*" : "") + w; } else cur = cur ? cur + " " + w : w; if ((w.match(/\*/g) || []).length % 2) on = !on; });
      if (cur) out.push(cur); return out; };
    const lines = String(s.text).split("\n").filter(Boolean).flatMap(wrapG), fs = fsz(lines.reduce((a, b) => (a.replace(/\*/g, "").length > b.replace(/\*/g, "").length ? a : b)).replace(/\*/g, ""), s.size || (lines.length > 2 ? 76 : 92), 1040, lines.length > 1 ? 0.63 : 0.56);
    const panel = el("div", "fxg" + (COLLAGE ? " fxg-cj" : ""), null, d); panel.style.top = px(s.y ?? 300); if (!COLLAGE) panel.style.backgroundColor = "rgba(8,12,20,.42)";   // nền ảnh sáng: chữ trắng vẫn đủ tương phản
    if (COLLAGE) { cjTape(d, 330, (s.y ?? 300) - 22, -6, 150); cjTape(d, 1440, (s.y ?? 300) + 8, 8, 150); }
    el("div", "fxg-edge", null, panel); const sh = el("div", "fxg-shine", null, panel);
    if (s.k) el("div", "fxg-k mono", esc(s.k), panel);
    const tx = el("div", "fxg-t", null, panel); tx.style.fontSize = px(fs);
    const wordEls = []; lines.forEach((ln) => { const row = el("div", null, null, tx); fxWords(ln).forEach((w) => wordEls.push(el("span", "gw", w, row))); });
    if (s.by) el("div", "fxg-by mono", esc(s.by), panel);
    const pa = s.panelAt ?? s.t0 + 0.3, ta = s.textAt ?? pa + 0.4;
    tl.set(panel, { opacity: 0 }, 0);
    tl.fromTo(panel, { opacity: 0, y: 60, scale: 0.95, "--bl": "0px" }, { opacity: 1, y: 0, scale: 1, "--bl": COLLAGE ? "10px" : "28px", duration: 0.6, ease: "power3.out", immediateRender: false }, pa);
    tl.fromTo(sh, { xPercent: -140 }, { xPercent: 260, duration: 1.3, ease: "power2.inOut", immediateRender: false }, pa + 0.3);
    wordEls.forEach((w, i) => tl.fromTo(w, { opacity: 0, y: 14 }, { opacity: 1, y: 0, duration: 0.3, ease: "power2.out", immediateRender: false }, ta + i * 0.09));
    tl.fromTo(panel, { y: 0 }, { y: -14, duration: Math.max(0.3, s.t1 - pa - 0.6), ease: "sine.inOut", immediateRender: false }, pa + 0.6);
    common(s, d);
  };
  B.zoom = (s, d) => {
    const m = IM(s.img), fo = s.focus || [0.5, 0.45], g = fxCover(m, W, H, fo), dv = s.dive ?? 0.8, tD = s.t1 - dv * 0.6;
    const area = el("div", "abs", null, d); Object.assign(area.style, { left: 0, top: 0, width: px(W), height: px(H), overflow: "hidden" }); d.style.zIndex = 5;
    const holder = el("div", "phw", null, area); Object.assign(holder.style, { left: 0, top: 0, width: px(W), height: px(H), transformOrigin: `${g.il + fo[0] * g.iw}px ${g.it + fo[1] * g.ih}px` });
    const im = el("img", COLLAGE ? "bw" : toneCls(s.tone || "sepia"), null, holder); im.src = m.src; Object.assign(im.style, { left: px(g.il), top: px(g.it), width: px(g.iw), height: px(g.ih) });
    if (s.veil) { const vl = el("div", "veil", null, area); vl.style.background = `rgba(5,4,4,${s.veil})`; }
    tl.fromTo(holder, { scale: 1.0 }, { scale: 1.1, duration: Math.max(0.2, tD - s.t0), ease: "none", immediateRender: false }, s.t0 - 0.15);
    tl.fromTo(holder, { scale: 1.1, filter: "blur(0px)" }, { scale: s.to ?? 9, filter: "blur(9px)", duration: dv, ease: "power3.in", immediateRender: false }, tD);
    tl.to(area, { opacity: 0, duration: dv * 0.5, ease: "power1.in" }, tD + dv * 0.5);
    common(s, d);
  };

  /* ---------- 4 cảnh chuyển từ kho BUD/FS (longform.js) sang casewide (#876 đợt B): compare | stat | list | doc ----------
     Viết lại cho 1920x1080, màu theo biến look (--red --gold --paper --ink --dim), tất định (một tween giá trị + onUpdate, không random).
     CHỈ chạy khi cảnh ghi đúng type; Long cũ không có các type này nên không đổi khung.
     compare {title?, left:{eyebrow?,title,body?,badge?,at?}, right:{...}, bg|vid?}: hai thẻ đối chiếu trượt vào xoay 3D, huy hiệu nảy. sfx: left.at / right.at -> thud
     stat    {value, suffix?, prefix?, dec?, ring?(0..1, mặc định 1), of?, label, sub?, at?, until?, labelAt?, bg|vid?}: số lớn đếm lên trong vòng tiến độ, chạm đích tại until
     list    {title?, items:[{text, at}], how?: "cascade"|"stack"|"spotlight", bg|vid?}: danh sách đánh số, mục nào đọc tới thì sáng; tối đa 6 mục
     doc     {img, moves:[{x,y,z?,at,d?}], marks?:[{x,y,w,h,at}], tone?, veil?}: trang tư liệu phủ kín khung, máy lia tới dòng đang kể (x,y,w,h theo tỉ lệ ảnh 0..1) */
  const nvn = (n, dp = 0) => { const [a, b] = Number(n).toFixed(dp).split("."); return a.replace(/\B(?=(\d{3})+(?!\d))/g, ".") + (b ? "," + b : ""); };
  B.compare = (s, d) => {
    bg(s, d, 0.78);
    if (s.title) { const t = el("div", "cmpt", esc(s.title), d); t.style.fontSize = px(fsz(s.title, 64, 1500, 0.6));
      tl.fromTo(t, { opacity: 0, y: -16 }, { opacity: 1, y: 0, duration: 0.5, ease: "power3.out", immediateRender: false }, s.t0 + 0.1); }
    const mk = (side, o) => { const c = el("div", "cmpc " + side, null, d);
      if (o.eyebrow) el("div", "eb mono", esc(o.eyebrow), c);
      const hd = el("div", "hd", esc(o.title || ""), c); hd.style.fontSize = px((o.title || "").length > 40 ? 44 : (o.title || "").length > 22 ? 54 : 64);
      if (o.body) { const bd = el("div", "bd", esc(o.body), c); bd.style.fontSize = px(o.body.length > 110 ? 28 : o.body.length > 60 ? 32 : 36); }
      if (o.badge) el("div", "badge", esc(o.badge), c);
      if (!(s.left || {}).body && !(s.right || {}).body) c.style.minHeight = "230px";   // không có thân chữ: thẻ thấp lại, khỏi trống nửa dưới
      return c; };
    const L = s.left || {}, Rt = s.right || {}, cL = mk("left", L), cR = mk("right", Rt);
    // đứng yên ở rotationY 0: thẻ còn nghiêng 3D thì Chrome dựng phần mềm (Mint) hở khe đen ngang qua chữ suốt cảnh (19/12/2026)
    const tL = L.at ?? s.t0 + 0.3, tR = Rt.at ?? Math.max(tL + 0.6, s.t0 + 1.3);
    tl.fromTo(cL, { x: -260, rotationY: 34, opacity: 0, transformPerspective: 1600 }, { x: 0, rotationY: 0, opacity: 1, duration: 0.8, ease: "power3.out", immediateRender: false }, tL);
    tl.fromTo(cR, { x: 260, rotationY: -34, opacity: 0, transformPerspective: 1600 }, { x: 0, rotationY: 0, opacity: 1, duration: 0.8, ease: "power3.out", immediateRender: false }, tR);
    [[cL, tL], [cR, tR]].forEach(([c, t]) => { const b = c.querySelector(".badge");
      if (b) tl.fromTo(b, { scale: 0 }, { scale: 1, duration: 0.45, ease: "back.out(3)", immediateRender: false }, t + 0.7); });
    const hold = Math.max(1, s.t1 - tR - 1.3);
    tl.fromTo(cL, { y: 0 }, { y: -8, duration: hold, ease: "sine.inOut", immediateRender: false }, tR + 0.9);
    tl.fromTo(cR, { y: 0 }, { y: 8, duration: hold, ease: "sine.inOut", immediateRender: false }, tR + 0.9);
    common(s, d);
  };
  B.stat = (s, d) => {
    bg(s, d, 0.8);
    const R = 230, CIRC = 2 * Math.PI * R, dp = s.dec ?? (String(s.value).split(".")[1] || "").length, frac = Math.max(0, Math.min(1, s.ring ?? (s.of ? s.value / s.of : 1)));
    const wrap = el("div", "stt", null, d), svg = sv("svg", { viewBox: "-260 -260 520 520", width: 520, height: 520 }, wrap);
    sv("circle", { r: R, class: "trk" }, svg);
    const arc = sv("circle", { r: R, class: "arc", transform: "rotate(-90)" }, svg); arc.style.strokeDasharray = CIRC; arc.style.strokeDashoffset = CIRC;
    const pre = esc(cpre(s)), suf = s.suffix ? esc(s.suffix) : "", full = pre + nvn(s.value, dp) + suf;
    const num = el("div", "num", pre + nvn(0, dp) + suf, wrap); num.style.fontSize = px(fsz(full, 190, 400, 0.62));
    const a = s.at ?? s.t0 + 0.2, land = Math.max(a + 0.6, s.until ?? a + 1.6), cnt = land - a, o = { v: 0 };
    tl.fromTo(wrap, { opacity: 0, scale: 0.92 }, { opacity: 1, scale: 1, duration: 0.35, ease: "power3.out", immediateRender: false }, a - 0.1);
    tl.fromTo(arc, { strokeDashoffset: CIRC }, { strokeDashoffset: CIRC * (1 - frac), duration: cnt, ease: "power2.out", immediateRender: false }, a);
    tl.fromTo(num, { scale: 0.7, opacity: 0 }, { scale: 1, opacity: 1, duration: 0.6, ease: "back.out(2)", immediateRender: false }, a);
    tl.to(o, { v: s.value, duration: cnt, ease: "power2.out", onUpdate: () => { num.textContent = pre + nvn(o.v, dp) + suf; } }, a);
    const lb = el("div", "lab", esc(s.label || ""), d); lb.style.fontSize = px(fsz(s.label || " ", 56, 1500, 0.7));
    tl.fromTo(lb, { opacity: 0, y: 24 }, { opacity: 1, y: 0, duration: 0.5, ease: "power3.out", immediateRender: false }, s.labelAt ?? land - 0.1);
    if (s.sub) { const sb = el("div", "sub mono", esc(s.sub.text ?? s.sub), d); tl.fromTo(sb, { opacity: 0 }, { opacity: 1, duration: 0.4, immediateRender: false }, s.sub.at ?? land + 0.6); }
    tl.fromTo(wrap, { y: 0 }, { y: -10, duration: Math.max(0.5, s.t1 - land - 0.6), ease: "sine.inOut", immediateRender: false }, land + 0.4);
    common(s, d);
  };
  B.list = (s, d) => {
    bg(s, d, 0.8);
    const items = s.items || [], n = items.length, how = s.how || "cascade";
    if (n < 1 || n > 6) throw new Error("list: cần 1-6 mục, có " + n);
    if (s.title) { const t = el("div", "lstt", esc(s.title), d); t.style.fontSize = px(fsz(s.title, 64, 1400, 0.62));
      tl.fromTo(t, { opacity: 0, y: 14 }, { opacity: 1, y: 0, duration: 0.5, ease: "power3.out", immediateRender: false }, s.t0 + 0.1); }
    const top0 = s.title ? 230 : 160, area = 840 - top0, gap = 20, h = Math.min(130, Math.floor((area - gap * (n - 1)) / n)), off = top0 + Math.max(0, (area - (n * (h + gap) - gap)) / 2);
    const rows = items.map((it, k) => { const r = el("div", "lsti", null, d); r.style.top = px(off + k * (h + gap)); r.style.height = px(h);
      el("div", "no", String(k + 1), r); const tx = el("div", "tx", esc(it.text || ""), r); tx.style.fontSize = px(Math.min(56, fsz(it.text || " ", 56, 1050, 0.58)));
      return r; });
    const dim = how === "spotlight" ? 0.32 : 0.45;
    if (how === "spotlight") tl.fromTo(rows, { opacity: 0, y: 20 }, { opacity: dim, y: 0, duration: 0.24, stagger: 0.02, ease: "power2.out", immediateRender: false }, s.t0 + 0.05);
    rows.forEach((r, k) => { const t = items[k].at ?? s.t0 + 0.4 + k * 0.8;
      if (k) tl.to(rows.slice(0, k), { opacity: dim, scale: 1, duration: 0.4, overwrite: false }, t);
      if (how === "cascade") tl.fromTo(r, { x: -120, rotationY: -22, opacity: 0, transformPerspective: 1400 }, { x: 0, rotationY: 0, opacity: 1, duration: 0.7, ease: "power4.out", immediateRender: false }, t);
      else if (how === "stack") tl.fromTo(r, { y: 220, opacity: 0, scale: 0.9 }, { y: 0, opacity: 1, scale: 1, duration: 0.6, ease: "back.out(1.8)", immediateRender: false }, t);
      else tl.to(r, { opacity: 1, scale: 1.04, duration: 0.45, ease: "power2.out" }, t);
      if (how !== "spotlight") tl.fromTo(r.querySelector(".no"), { scale: 0 }, { scale: 1, duration: 0.45, ease: "back.out(2.6)", immediateRender: false }, t + 0.12); });
    common(s, d);
  };
  B.doc = (s, d) => {
    const m = IM(s.img), k = Math.max(W / m.w, H / m.h), iw = m.w * k, ih = m.h * k;
    const area = el("div", "abs", null, d); Object.assign(area.style, { left: 0, top: 0, width: px(W), height: px(H), overflow: "hidden" });
    const hold = el("div", "docp", null, area); Object.assign(hold.style, { width: px(iw), height: px(ih) });
    const im = el("img", toneCls(s.tone || "sepia"), null, hold); im.src = m.src; Object.assign(im.style, { left: 0, top: 0, width: px(iw), height: px(ih) });
    (s.marks || []).forEach((q) => { const hl = el("div", "dochl", null, hold); Object.assign(hl.style, { left: px(q.x * iw), top: px(q.y * ih), width: px(q.w * iw), height: px(q.h * ih) });
      tl.fromTo(hl, { opacity: 0, scaleX: 0 }, { opacity: 1, scaleX: 1, duration: 0.5, ease: "power2.out", immediateRender: false }, q.at ?? s.t0 + 0.5); });
    const veil = el("div", "veil", null, area); veil.style.background = `linear-gradient(0deg, rgba(5,4,4,${s.veil ?? 0.5}) 0%, rgba(5,4,4,0) 38%)`;
    const st = (mv) => { const z = mv.z ?? 1, sw = iw * z, sh = ih * z, cl = (v, lo, hi) => Math.min(hi, Math.max(lo, v));
      return { scale: z, x: sw <= W ? (W - sw) / 2 : cl(W / 2 - mv.x * sw, W - sw, 0), y: sh <= H ? (H - sh) / 2 : cl(H / 2 - mv.y * sh, H - sh, 0) }; };
    const mvs = (s.moves && s.moves.length ? s.moves : [{ x: 0.5, y: 0.2, z: 1, at: s.t0 }]);
    const first = st(mvs[0]); tl.set(hold, { ...first, transformOrigin: "0 0" }, 0);
    for (let j = 1; j < mvs.length; j++) { const p = st(mvs[j - 1]), q = st(mvs[j]), dur = mvs[j].d ?? 0.9;
      tl.fromTo(hold, p, { ...q, duration: dur, ease: "power2.inOut", immediateRender: false }, Math.max(s.t0, mvs[j].at - dur)); }
    const last = st(mvs[mvs.length - 1]);   // không khung chết: sau điểm dừng cuối máy vẫn nhích 3%
    tl.fromTo(hold, last, { scale: last.scale * 1.03, x: last.x - W * 0.01, duration: Math.max(0.5, s.t1 - mvs[mvs.length - 1].at), ease: "none", immediateRender: false }, mvs[mvs.length - 1].at);
    common(s, d);
  };

  /* ---------- ruler: thang phóng đại liên tục (ghi tay) ----------
     {unit?, dir?: "in"|"out", dim?: "length"|"area", title?, note?, steps:[{t, v, at, s?, img?, shape?: circle|square|rod|cell|virus|atom}]}
     Một "máy" duy nhất: m(t) = cỡ (đơn vị thật) đang lấp khung, đổi theo log nên lao vào / lùi ra đều tay. Mọi vật vẽ cùng tỉ lệ P/m
     nên hai bậc liền nhau đúng tỉ lệ, bậc trước luôn đứng bên trái làm thước; chữ nằm ở lớp DOM, không phóng theo. Mọi thứ là hàm của t.
     sfx: mỗi steps[k>0].at -> whoosh + thud */
  const rlNum = (v) => nvn(v, Math.min(4, (String(v).split(".")[1] || "").length));
  const rlShort = (v) => v >= 1e9 ? nvn(v / 1e9) + " tỷ" : v >= 1e6 ? nvn(v / 1e6) + " triệu" : rlNum(v);
  B.ruler = (s, d) => {
    bg(s, d, 0.86);
    const st = s.steps || [], n = st.length, out = s.dir === "out", unit = s.unit ? " " + s.unit : "";
    if (n < 2 || n > 7) throw new Error("ruler: cần 2-7 bậc, có " + n);
    st.forEach((q, k) => { if (!(q.v > 0) || (k && (out ? q.v <= st[k - 1].v : q.v >= st[k - 1].v))) throw new Error("ruler: v phải dương và " + (out ? "lớn dần" : "nhỏ dần")); });
    if (st.some((q) => !String(q.t || "").trim())) throw new Error("ruler: mỗi bậc cần tên (t)");
    const size = st.map((q) => (s.dim === "area" ? Math.sqrt(q.v) : q.v));
    const P = 440, FX = 1220, FY = 455, GAP = 0.24, X = [0];
    for (let k = 1; k < n; k++) X.push(X[k - 1] + size[k - 1] / 2 + GAP * Math.min(size[k - 1], size[k]) + size[k] / 2);
    // lịch máy: tới bậc k lúc arr[k] (ngay sau mốc đọc), bắt đầu đi sớm hơn move[k] giây
    const arr = [s.t0], move = [0];
    for (let k = 1; k < n; k++) { const a = st[k].at + 0.35, dur = Math.min(1.5, Math.max(0.6, (st[k].at - st[k - 1].at) * 0.6));
      arr.push(Math.max(arr[k - 1] + 0.45, a)); move.push(Math.min(dur, arr[k] - arr[k - 1] - 0.15)); }
    const io = (u) => (u <= 0 ? 0 : u >= 1 ? 1 : u < 0.5 ? 4 * u * u * u : 1 - Math.pow(-2 * u + 2, 3) / 2);
    const state = (t) => { let k = 0; while (k < n - 1 && t >= arr[k + 1]) k++;
      if (k === n - 1) return { a: k, b: k, u: 0, m: size[k], cx: X[k] };
      const u = io((t - (arr[k + 1] - move[k + 1])) / move[k + 1]), m = Math.exp(Math.log(size[k]) + (Math.log(size[k + 1]) - Math.log(size[k])) * u);
      return { a: k, b: k + 1, u, m, cx: X[k + 1] - (X[k + 1] - X[k]) * (m - size[k + 1]) / (size[k] - size[k + 1]) }; };
    const drift = (t) => Math.log10(state(t).m);
    const svg = sv("svg", { class: "layer", viewBox: `0 0 ${W} ${H}` }, d);
    // đường hầm: vòng đồng tâm nở ra khi lao vào (co lại khi lùi ra) + vệt tốc độ
    const rings = Array.from({ length: 7 }, () => sv("circle", { cx: FX, cy: FY, class: "rl-ring" }, svg));
    const rays = Array.from({ length: 34 }, () => sv("line", { class: "rl-ray" }, svg));
    const gObj = sv("g", {}, svg);
    const unitShape = (q, g) => {
      const sh = q.img ? "img" : q.shape || "circle";
      if (sh === "img") { sv("image", { href: IM(q.img).src, x: -50, y: -50, width: 100, height: 100, preserveAspectRatio: "xMidYMid meet" }, g); return; }
      const add = (tag, at, cls) => sv(tag, { ...at, class: cls || "rl-body", "vector-effect": "non-scaling-stroke" }, g);
      if (sh === "square") add("rect", { x: -50, y: -50, width: 100, height: 100, rx: 5 });
      else if (sh === "rod") { add("rect", { x: -50, y: -62, width: 100, height: 114, rx: 8 }); [-22, 4, 27].forEach((x) => add("line", { x1: x, y1: -58, x2: x + 6, y2: 48 }, "rl-mark")); }
      else if (sh === "cell") { add("circle", { r: 50 }); add("ellipse", { rx: 24, ry: 20 }, "rl-mark"); }
      else if (sh === "virus") { for (let i = 0; i < 14; i++) { const a = (i / 14) * Math.PI * 2, c = Math.cos(a), sn = Math.sin(a);
          add("circle", { cx: c * 46, cy: sn * 46, r: 4 }); } add("circle", { r: 43 }); add("circle", { r: 20 }, "rl-mark"); }
      else if (sh === "atom") { add("circle", { r: 50 }, "rl-body rl-cloud"); [30, -30, 90].forEach((r) => add("ellipse", { rx: 46, ry: 17, transform: `rotate(${r})` }, "rl-mark")); add("circle", { r: 11 }); }
      else add("circle", { r: 50 });
    };
    const objs = st.map((q) => { const g = sv("g", {}, gObj); unitShape(q, g); return { g, wall: sv("rect", { class: "rl-body rl-wall", y: -10, height: H + 20 }, gObj) }; });
    const lead = sv("path", { class: "rl-lead" }, svg), br = sv("path", { class: "rl-brk" }, svg);
    // thước log bên phải: vạch mỗi lần gấp mười trượt theo máy
    const e0 = Math.floor(Math.log10(Math.min(...size))) - 1, e1 = Math.ceil(Math.log10(Math.max(...size))) + 1;
    const ticks = []; if (s.dim !== "area") for (let e = e0; e <= e1; e++) { const g = sv("g", {}, svg); sv("line", { x1: 1800, x2: 1840, y1: 0, y2: 0, class: "rl-tick" }, g);
      const tx = sv("text", { x: 1788, y: 8, class: "rl-tl", "text-anchor": "end" }, g); tx.textContent = (e < 0 ? nvn(Math.pow(10, e), -e) : rlShort(Math.pow(10, e))) + unit; ticks.push({ g, e }); }
    if (ticks.length) sv("path", { d: `M1858 ${FY} l26 -15 v30 Z`, class: "rl-mk" }, svg);
    if (s.title) { const t = el("div", "rl-title", esc(s.title), d); t.style.fontSize = px(fsz(s.title, 56, 1300, 0.66)); }
    if (s.note) el("div", "rl-note mono", esc(s.note), d);
    const labs = st.map((q, k) => { const e = el("div", "rl-lab", null, d), nm = el("div", "nm", esc(q.t), e); nm.style.fontSize = px(fsz(q.t, 60, 760, 0.62));
      el("div", "val mono", esc(rlNum(q.v) + unit), e); if (q.s) el("div", "sub", esc(q.s), e);
      const prev = el("div", "rl-prev", `<b>${esc(q.t)}</b><span class="mono">${esc(rlNum(q.v) + unit)}</span>`, d);
      let ratio = null; if (k) { const r = Math.max(q.v, st[k - 1].v) / Math.min(q.v, st[k - 1].v), rt = r >= 1000 ? rlShort(Math.round(r)) : r >= 10 ? nvn(r) : nvn(r, 1).replace(/,0$/, "");
        ratio = el("div", "rl-ratio", `${out ? "lớn hơn" : "nhỏ hơn"} <b>${rt}</b> lần`, d); }
      return { e, prev, ratio }; });
    const t0 = Math.max(0, s.t0 - 0.3), t1 = s.t1 + 0.3, clock = { t: t0 };
    const set = (node, o) => { node.style.opacity = o.toFixed(3); node.style.visibility = o > 0.005 ? "visible" : "hidden"; };
    const upd = () => {
      const t = clock.t, q = state(t), sc = P / q.m, focus = q.a === q.b ? q.a : q.u < 0.5 ? q.a : q.b;
      const settle = q.a === q.b ? 1 : Math.max(0, q.u < 0.5 ? 1 - q.u * 4 : (q.u - 0.75) * 4);
      const speed = Math.abs(drift(t) - drift(t - 0.05)) / 0.05, lg = Math.log10(q.m), ph = ((((out ? 1 : -1) * lg * 2) % 1) + 1) % 1;
      rings.forEach((c, i) => c.setAttribute("r", (46 * Math.pow(10, (i + ph) / 4.2)).toFixed(1)));
      rays.forEach((l, i) => { const a = i * 2.39996, c = Math.cos(a), sn = Math.sin(a), r = 320 + ((((out ? 1 : -1) * lg * 700 + i * 137) % 760) + 760) % 760, len = 40 + Math.min(260, speed * 130);
        l.setAttribute("x1", (FX + c * r).toFixed(1)); l.setAttribute("y1", (FY + sn * r).toFixed(1)); l.setAttribute("x2", (FX + c * (r + len)).toFixed(1)); l.setAttribute("y2", (FY + sn * (r + len)).toFixed(1));
        l.style.opacity = Math.min(0.75, speed * 0.3).toFixed(3); });
      let prevX = 0, prevD = 0;
      objs.forEach((o, k) => { const D = size[k] * sc, x = FX + (X[k] - q.cx) * sc, isWall = D > 5000;
        const near = Math.max(0, 1 - Math.abs(Math.log(size[k] / q.m)) / Math.abs(Math.log(size[k] / size[k ? k - 1 : 1])));
        const fill = `color-mix(in srgb, var(--red) ${Math.round(near * 100)}%, var(--dim))`;
        const vis = D >= 1.5 && x + D / 2 > -20 && x - D / 2 < W + 20;   // bậc ngoài khung hay bé hơn điểm ảnh: ẩn
        o.g.style.display = vis && !isWall ? "" : "none"; o.wall.style.display = vis && isWall ? "" : "none";
        if (vis && !isWall) { o.g.setAttribute("transform", `translate(${x.toFixed(2)} ${FY}) scale(${(D / 100).toFixed(5)})`); o.g.style.setProperty("--rl", fill); }
        if (vis && isWall) { const right = Math.min(W + 20, x + D / 2), left = Math.max(-20, x - D / 2); o.wall.setAttribute("x", left.toFixed(1)); o.wall.setAttribute("width", Math.max(0, right - left).toFixed(1)); o.wall.style.setProperty("--rl", fill); }
        if (k === focus - 1) { prevX = x; prevD = D; } });
      labs.forEach((l, k) => { const on = k === focus ? settle : 0; set(l.e, on);
        set(l.prev, k === focus - 1 ? settle : 0); if (l.ratio) set(l.ratio, on); });
      // bậc trước bé quá (lùi ra hàng nghìn lần): chỉ còn là chấm -> kéo đường chỉ từ nhãn tới đúng chỗ nó đứng
      const tiny = focus > 0 && prevD < 90;
      lead.setAttribute("d", tiny ? `M860 ${FY - 120} L${prevX.toFixed(1)} ${FY - Math.max(8, prevD / 2) - 4} M${(prevX - 9).toFixed(1)} ${FY} a9 9 0 1 0 18 0 a9 9 0 1 0 -18 0` : "");
      lead.style.opacity = settle.toFixed(3);
      labs.forEach((l) => { l.prev.style.top = px(tiny ? FY - 210 : FY - 80); });
      br.setAttribute("d", `M${FX - P / 2} ${FY + P / 2 + 14} v22 h${P} v-22`); br.style.opacity = settle.toFixed(3);
      ticks.forEach((k) => { const y = FY - (k.e - lg) * 150; k.g.setAttribute("transform", `translate(0 ${y.toFixed(1)})`); k.g.style.opacity = y > 140 && y < 800 ? "1" : "0"; });
    };
    upd(); tl.fromTo(clock, { t: t0 }, { t: t1, duration: t1 - t0, ease: "none", onUpdate: upd, immediateRender: false }, t0);
    st.forEach((q, k) => { if (k) tl.fromTo(d, { scale: 1.018 }, { scale: 1, duration: 0.45, ease: "power3.out", immediateRender: false }, arr[k]); });   // nhịp chạm đích
    common(s, d);
  };
  /* ---------- hết ruler ---------- */

  /* ---------- flow: dòng tiền chia nhánh, độ rộng dải = số tiền (ghi tay) ----------
     {title?, unit?, note?, source:{t, v, at}, out:[{t, v, at, acc?, s?}]} : 2-6 nhánh, tổng nhánh phải bằng nguồn.
     Dải mảnh được vẽ tối thiểu FL_MIN px (có ghi chú) và luôn ghi số. Tiền "chảy": vạch sáng trượt + flowDots, đều tính theo t.
     sfx: source.at -> thud; mỗi out.at -> whoosh + tick; nhánh acc -> boom nhẹ */
  B.flow = (s, d) => {
    bg(s, d, 0.86);
    const src = s.source || {}, br = s.out || [], n = br.length, unit = s.unit ? " " + s.unit : "";
    if (n < 2 || n > 6) throw new Error("flow: cần 2-6 nhánh, có " + n);
    const sum = br.reduce((a, q) => a + q.v, 0);
    if (!(src.v > 0) || br.some((q) => !(q.v > 0)) || Math.abs(sum - src.v) > src.v * 0.001) throw new Error("flow: tổng nhánh " + sum + " khác nguồn " + src.v);
    const FL_MIN = 10, num = (v) => nvn(v, Math.min(3, (String(v).split(".")[1] || "").length));
    const widths = (T) => { const fixed = new Set(); let w;
      for (;;) { const rest = br.reduce((a, q, k) => a + (fixed.has(k) ? 0 : q.v), 0), room = T - fixed.size * FL_MIN;
        w = br.map((q, k) => (fixed.has(k) ? FL_MIN : (q.v / rest) * room));
        const low = w.findIndex((x, k) => !fixed.has(k) && x < FL_MIN); if (low < 0) return { w, clamped: fixed.size > 0 }; fixed.add(low); } };
    const slotMin = br.map((q) => (q.acc ? 144 : n > 4 ? 108 : 124)), CY = 520, AREA = 700, GAP = 12;
    let T = 540, W0 = widths(T), slot = W0.w.map((w, k) => Math.max(w, slotMin[k]));
    while (T > 200 && slot.reduce((a, b) => a + b, GAP * (n - 1)) > AREA) { T -= 20; W0 = widths(T); slot = W0.w.map((w, k) => Math.max(w, slotMin[k])); }
    const x0 = 556, x1 = 1210, xm = (x0 + x1) / 2, total = slot.reduce((a, b) => a + b, GAP * (n - 1));
    let ya = CY - T / 2, yb = CY - total / 2;
    const svg = sv("svg", { class: "layer", viewBox: `0 0 ${W} ${H}` }, d), defs = sv("defs", {}, svg), uid = "fl" + Math.round(s.t0 * 1000);
    if (s.title) { const t = el("div", "fl-title", esc(s.title), d); t.style.fontSize = px(fsz(s.title, 58, 1500, 0.66));
      tl.fromTo(t, { opacity: 0, y: 14 }, { opacity: 1, y: 0, duration: 0.4, immediateRender: false }, s.t0 + 0.05); }
    const sAt = src.at ?? s.t0 + 0.2;
    const bar = sv("rect", { x: x0 - 56, y: CY - T / 2, width: 56, height: T, rx: 6, class: "fl-src" }, svg);
    tl.fromTo(bar, { scaleY: 0, svgOrigin: `${x0 - 28} ${CY}` }, { scaleY: 1, svgOrigin: `${x0 - 28} ${CY}`, duration: 0.5, ease: "power3.out", immediateRender: false }, sAt);
    tl.set(bar, { opacity: 0 }, 0); tl.set(bar, { opacity: 1 }, sAt);
    const sl = el("div", "fl-from", null, d), sn = el("div", "nm", esc(src.t || ""), sl); sn.style.fontSize = px(Math.max(30, fsz(src.t || " ", 46, 380, 0.58)));
    const sval = num(src.v) + unit; el("div", "val", esc(sval), sl).style.fontSize = px(fsz(sval, 84, 390, 0.62));
    sl.style.top = px(CY); tl.set(sl, { opacity: 0 }, 0);
    tl.fromTo(sl, { opacity: 0, x: -30, yPercent: -50 }, { opacity: 1, x: 0, yPercent: -50, duration: 0.45, ease: "power3.out", immediateRender: false }, sAt);
    const groups = [], labels = [], accK = br.findIndex((q) => q.acc);
    br.forEach((q, k) => {
      const w = W0.w[k], a0 = ya, a1 = ya + w, mid = yb + slot[k] / 2, b0 = mid - w / 2, b1 = mid + w / 2, at = q.at, ac = (a0 + a1) / 2;
      ya = a1; yb += slot[k] + GAP;
      const curve = (p, r) => `M${x0} ${p} C${xm} ${p} ${xm} ${r} ${x1} ${r}`;
      const cp = sv("clipPath", { id: uid + "_" + k }, defs), cr = sv("rect", { x: x0, y: 0, width: 0, height: H }, cp);
      const g = sv("g", { "clip-path": `url(#${uid}_${k})` }, svg);
      const area = `${curve(a0, b0)} L${x1} ${b1} C${xm} ${b1} ${xm} ${a1} ${x0} ${a1} Z`;
      if (q.acc) { const glow = sv("path", { d: area, class: "fl-glow" }, g);
        tl.fromTo(glow, { opacity: 0 }, { opacity: 0.7, duration: 0.3, immediateRender: false }, at + 0.7); tl.to(glow, { opacity: 0.42, duration: 0.5 }, at + 1.0); tl.set(glow, { opacity: 0 }, 0); }
      sv("path", { d: area, class: "fl-band" + (q.acc ? " fl-acc" : k % 2 ? " fl-alt" : "") }, g);
      const dur = Math.max(1, s.t1 - at), lanes = Math.max(1, Math.min(9, Math.floor(w / 30)));   // dòng hạt vàng chảy về đích
      for (let j = 0; j < lanes; j++) { const off = ((j + 0.5) / lanes - 0.5) * w * 0.84, ph = (j * 37) % 58;
        const ln = sv("path", { d: curve(ac + off, mid + off), class: "fl-run" + (q.acc ? " fl-acc" : ""), "stroke-width": Math.max(5, Math.min(10, w * 0.45)), "stroke-dasharray": "1 57" }, g);
        tl.fromTo(ln, { strokeDashoffset: ph }, { strokeDashoffset: ph - 170 * dur, duration: dur, ease: "none", immediateRender: false }, at); }
      const spine = sv("path", { d: curve(ac, mid), fill: "none" }, g);
      flowDots(g, spine, at + 0.7, dur - 0.7, 1.7);
      const end = sv("rect", { x: x1, y: b0, width: 26, height: w, rx: Math.min(6, w / 2), class: "fl-band" + (q.acc ? " fl-acc" : "") }, svg);
      tl.set(end, { opacity: 0 }, 0); tl.set(end, { opacity: 1 }, at + 0.7);
      tl.fromTo(cr, { attr: { width: 0 } }, { attr: { width: x1 - x0 + 2 }, duration: 0.75, ease: "power2.inOut", immediateRender: false }, at);
      const lb = el("div", "fl-to" + (q.acc ? " fl-acc" : ""), null, d); lb.style.top = px(mid); tl.set(lb, { opacity: 0 }, 0);
      const nm = el("div", "nm", esc(q.t || ""), lb); nm.style.fontSize = px(Math.max(30, fsz(q.t || " ", q.acc ? 46 : 38, 590, 0.56)));
      const share = src.v === 100 ? "" : `<small>${nvn((q.v / src.v) * 100, 1).replace(/,0$/, "")}%</small>`;
      el("div", "val", esc(num(q.v) + unit) + share + (q.s ? `<i>${esc(q.s)}</i>` : ""), lb);
      tl.fromTo(lb, { opacity: 0, x: -24, yPercent: -50 }, { opacity: 1, x: 0, yPercent: -50, duration: 0.4, ease: "power3.out", immediateRender: false }, at + 0.55);
      if (q.acc) tl.fromTo(lb.querySelector(".val"), { scale: 1.5 }, { scale: 1, duration: 0.55, ease: "back.out(2.2)", immediateRender: false }, at + 0.55);
      groups.push([g, end]); labels.push(lb);
    });
    if (accK >= 0) { const at = br[accK].at + 0.7;   // nhánh nhấn mạnh: các nhánh còn lại lùi xuống
      br.forEach((q, k) => { if (q.acc) return; const t = Math.max(at, q.at + 1.1);
        tl.to(groups[k], { opacity: 0.55, duration: 0.45 }, t); tl.to(labels[k], { opacity: 0.7, duration: 0.45 }, t); }); }
    const foot = [s.note, W0.clamped ? "dải quá mảnh được vẽ rộng tối thiểu" : ""].filter(Boolean).join(" · ");
    if (foot) el("div", "fl-note mono", esc(foot), d);
    common(s, d);
  };
  /* ---------- hết flow ---------- */

  /* ---------- lanes: hai tuyến, một đồng hồ (ghi tay) ----------
     {title?, clock:{from, to}, a:{t, ev:[{x, text, at}]}, b:{...}, breaks?:[[from, to]], meetAt?, meet?:{x?, text?}}
     x/from/to: "1955", "3/1955", "28/3/1955" hoặc "1955-03-28". Trục đúng tỉ lệ thời gian; đoạn trong `breaks` bị cắt và vẽ dấu ngắt.
     Một kim đồng hồ quét trục: hai tuyến cùng mọc tới mốc đang kể, tại meetAt chụm vào điểm gặp. Mọi vị trí là hàm của t.
     sfx: mỗi ev.at -> tick + thud; meetAt -> boom */
  const lnYear = (v) => {
    const m = /^\s*(?:(?:(\d{1,2})\/)?(\d{1,2})\/)?(\d{3,4})\s*$/.exec(String(v)), iso = /^\s*(\d{4})-(\d{1,2})(?:-(\d{1,2}))?\s*$/.exec(String(v));
    const p = m ? { y: +m[3], mo: m[2] ? +m[2] : null, day: m[1] ? +m[1] : null } : iso ? { y: +iso[1], mo: +iso[2], day: iso[3] ? +iso[3] : null } : null;
    if (!p || (p.mo != null && (p.mo < 1 || p.mo > 12)) || (p.day != null && (p.day < 1 || p.day > 31))) throw new Error("lanes: mốc thời gian không đọc được: " + v);
    return { v: p.y + ((p.mo || 1) - 1) / 12 + ((p.day || 1) - 1) / 372, prec: p.day ? 2 : p.mo ? 1 : 0, text: p.day ? `${p.day}/${p.mo}/${p.y}` : p.mo ? `${p.mo}/${p.y}` : `${p.y}` };
  };
  B.lanes = (s, d) => {
    bg(s, d, 0.86);
    const from = lnYear(s.clock.from), to = lnYear(s.clock.to), X0 = 420, X1 = 1680, BW = 76, YA = 392, YB = 628, YM = 510, AX = 858, BEND = 230;
    const cuts = (s.breaks || []).map(([a, b]) => [lnYear(a).v, lnYear(b).v]).sort((p, q) => p[0] - q[0]);
    const span = to.v - from.v - cuts.reduce((n, c) => n + c[1] - c[0], 0), unit = (X1 - X0 - cuts.length * BW) / span;
    if (!(span > 0)) throw new Error("lanes: clock.to phải sau clock.from");
    const xOf = (v) => { let x = X0, last = from.v; for (const [a, b] of cuts) { if (v <= a) break; x += (a - last) * unit + BW * Math.min(1, (v - a) / (b - a)); last = b; if (v < b) return x; } return x + (v - last) * unit; };
    const vOf = (x) => { let px0 = X0, last = from.v; for (const [a, b] of cuts) { const xa = px0 + (a - last) * unit; if (x <= xa) return last + (x - px0) / unit; if (x < xa + BW) return a + ((x - xa) / BW) * (b - a); px0 = xa + BW; last = b; } return last + (x - px0) / unit; };
    const lanes = [s.a, s.b].map((L) => ({ t: L.t, ev: (L.ev || []).map((e) => ({ ...e, d: lnYear(e.x) })).sort((p, q) => p.d.v - q.d.v) }));
    lanes.forEach((L) => { if (!L.ev.length || L.ev.length > 4) throw new Error("lanes: mỗi tuyến 1-4 sự kiện"); });
    const meets = s.meetAt != null, mv = s.meet && s.meet.x ? lnYear(s.meet.x) : to, xm = xOf(mv.v);
    const evs = lanes.flatMap((L) => L.ev), prec = Math.max(from.prec, to.prec, ...evs.map((e) => e.d.prec));
    const fmt = (v) => { const y = Math.floor(v + 1e-9), f = (v - y) * 12, mo = Math.floor(f + 1e-6), day = Math.min(31, Math.floor((f - mo) * 31 + 1e-6) + 1);
      return prec === 2 ? `${day}/${mo + 1}/${y}` : prec === 1 ? `${mo + 1}/${y}` : `${y}`; };
    const laneY = (y0, x) => { if (!meets || x <= xm - BEND) return y0; const q = Math.min(1, (x - (xm - BEND)) / BEND); let lo = 0, hi = 1;   // x(u) của đoạn cong tăng đơn điệu
      for (let i = 0; i < 18; i++) { const u = (lo + hi) / 2, f = 1.5 * u * (1 - u) * (1 - u) + 1.5 * u * u * (1 - u) + u * u * u; if (f < q) lo = u; else hi = u; }
      const u = (lo + hi) / 2; return y0 + (YM - y0) * u * u * (3 - 2 * u); };
    const linePath = (y0) => !meets ? `M360 ${y0} L${X1} ${y0}` : `M360 ${y0} L${xm - BEND} ${y0} C${xm - BEND / 2} ${y0} ${xm - BEND / 2} ${YM} ${xm} ${YM}`;
    const svg = sv("svg", { class: "layer", viewBox: `0 0 ${W} ${H}` }, d), defs = sv("defs", {}, svg), uid = "ln" + Math.round(s.t0 * 1000);
    const cp = sv("clipPath", { id: uid }, defs), cr = sv("rect", { x: 0, y: 0, width: 360, height: H }, cp), grow = sv("g", { "clip-path": `url(#${uid})` }, svg);
    if (s.title) { const t = el("div", "ln-title", esc(s.title), d); t.style.fontSize = px(fsz(s.title, 52, 1150, 0.66)); }
    const clockEl = el("div", "ln-clock mono", esc(from.text), d);
    // trục thời gian + vạch năm/tháng + dấu ngắt
    let start = X0; const segs = []; cuts.forEach(([a, b]) => { const xa = xOf(a); segs.push([start, xa]); start = xOf(b); sv("path", { d: `M${xa + 14} ${AX + 20} l16 -40 M${xa + BW - 30} ${AX + 20} l16 -40`, class: "ln-brk" }, svg); }); segs.push([start, X1]);
    segs.forEach(([a, b]) => sv("line", { x1: a, x2: b, y1: AX, y2: AX, class: "ln-axis" }, svg));
    const monthly = span < 2.5, steps = monthly ? [1, 2, 3, 6].map((m) => m / 12) : [1, 2, 5, 10, 20, 25, 50, 100, 200, 500], step = steps.find((v) => unit * v >= 130) || steps[steps.length - 1];
    for (let v = Math.ceil(from.v / step - 1e-6) * step; v <= to.v + 1e-6; v += step) { if (cuts.some(([a, b]) => v > a && v < b)) continue; const x = xOf(v);
      sv("line", { x1: x, x2: x, y1: AX - 8, y2: AX + 8, class: "ln-axis" }, svg); const anchor = cuts.some(([a]) => Math.abs(v - a) < 1e-6) ? "end" : cuts.some(([, b]) => Math.abs(v - b) < 1e-6) ? "start" : "middle";   // sát dấu ngắt: chữ quay ra ngoài
      const tx = sv("text", { x, y: AX + 40, class: "ln-tick", "text-anchor": anchor }, svg);
      tx.textContent = monthly ? `${Math.floor((v % 1) * 12 + 1e-4) + 1}/${Math.floor(v + 1e-6)}` : String(Math.round(v)); }
    const head = sv("line", { x1: 0, x2: 0, y1: YA - 16, y2: AX, class: "ln-head" }, svg);
    lanes.forEach((L, i) => {
      const y0 = i ? YB : YA, cls = i ? " ln-b" : " ln-a";
      svg.insertBefore(sv("path", { d: linePath(y0), class: "ln-ghost" }), grow);   // tuyến mờ nằm DƯỚI tuyến đã đi
      sv("path", { d: linePath(y0), class: "ln-line" + cls }, grow);
      const name = el("div", "ln-name" + cls, esc(L.t), d); name.style.top = px(y0); name.style.fontSize = px(Math.max(30, fsz(L.t, 42, 260, 0.6)));
      // nhãn không chồng: xếp theo trục x rồi đẩy ra đủ khoảng, nối về chấm bằng đường chỉ
      const WL = 300, lo = 360 + WL / 2, hi = 1880 - WL / 2, cx = L.ev.map((e) => Math.min(hi, Math.max(lo, xOf(e.d.v))));
      for (let k = 1; k < cx.length; k++) cx[k] = Math.max(cx[k], cx[k - 1] + WL + 14);
      for (let k = cx.length - 1; k >= 0; k--) cx[k] = Math.min(cx[k], k === cx.length - 1 ? hi : cx[k + 1] - WL - 14);
      L.ev.forEach((e, k) => { const x = xOf(e.d.v), y = laneY(y0, x), ly = i ? YB + 62 : YA - 62;
        const g = sv("g", {}, svg); sv("path", { d: `M${x} ${y} L${cx[k]} ${ly}`, class: "ln-lead" }, g);
        const dot = sv("circle", { cx: x, cy: y, r: 15, class: "ln-dot" + cls }, g);
        const lb = el("div", "ln-ev" + cls, `<b class="mono">${esc(e.d.text)}</b><span>${esc(e.text)}</span>`, d);
        lb.style.left = px(cx[k] - WL / 2); lb.style.width = px(WL); if (i) lb.style.top = px(ly + 4); else lb.style.bottom = px(H - ly + 4);
        tl.set([g, lb], { opacity: 0 }, 0);
        tl.fromTo(g, { opacity: 0 }, { opacity: 1, duration: 0.25, immediateRender: false }, e.at);
        tl.fromTo(dot, { scale: 2.6, svgOrigin: `${x} ${y}` }, { scale: 1, svgOrigin: `${x} ${y}`, duration: 0.45, ease: "back.out(2)", immediateRender: false }, e.at);
        tl.fromTo(lb, { opacity: 0, y: i ? 18 : -18 }, { opacity: 1, y: 0, duration: 0.35, ease: "power3.out", immediateRender: false }, e.at); });
    });
    // một đồng hồ: kim đi tới mốc đúng lúc mốc được đọc (khoá theo thời gian đọc, có thể lùi lại nếu lời kể lùi)
    const keys = evs.map((e) => ({ t: e.at, x: xOf(e.d.v) })); if (meets) keys.push({ t: s.meetAt, x: xm });
    keys.sort((p, q) => p.t - q.t); keys.unshift({ t: Math.max(0, s.t0), x: X0 });
    const io = (u) => (u <= 0 ? 0 : u >= 1 ? 1 : u < 0.5 ? 2 * u * u : 1 - Math.pow(-2 * u + 2, 2) / 2);
    const at = (t) => { let k = 0; while (k < keys.length - 1 && t >= keys[k + 1].t) k++; if (k === keys.length - 1) return { x: keys[k].x, far: Math.max(...keys.map((q) => q.x)) };
      const a = keys[k], b = keys[k + 1], lead = Math.min(1.1, b.t - a.t), x = a.x + (b.x - a.x) * io((t - (b.t - lead)) / Math.max(0.01, lead));
      return { x, far: Math.max(x, ...keys.slice(0, k + 1).map((q) => q.x)) }; };
    const t0 = Math.max(0, s.t0), t1 = s.t1 + 0.3, clock = { t: t0 };
    const upd = () => { const q = at(clock.t); cr.setAttribute("width", q.far.toFixed(1)); head.setAttribute("x1", q.x.toFixed(1)); head.setAttribute("x2", q.x.toFixed(1)); clockEl.textContent = fmt(vOf(q.x)); };
    upd(); tl.fromTo(clock, { t: t0 }, { t: t1, duration: t1 - t0, ease: "none", onUpdate: upd, immediateRender: false }, t0);
    if (meets) {   // nhịp gặp nhau: vòng nổ, điểm sáng, chữ chốt
      const rings = [0, 1].map((i) => sv("circle", { cx: xm, cy: YM, r: 20, class: "ln-burst", opacity: 0 }, svg)), core = sv("circle", { cx: xm, cy: YM, r: 24, class: "ln-core" }, svg);
      tl.set(core, { opacity: 0 }, 0); tl.set(core, { opacity: 1 }, s.meetAt);
      tl.fromTo(core, { scale: 3, svgOrigin: `${xm} ${YM}` }, { scale: 1, svgOrigin: `${xm} ${YM}`, duration: 0.5, ease: "back.out(2.4)", immediateRender: false }, s.meetAt);
      rings.forEach((r, i) => tl.fromTo(r, { attr: { r: 24 }, opacity: 1 }, { attr: { r: 190 + i * 70 }, opacity: 0, duration: 0.9, ease: "power2.out", immediateRender: false }, s.meetAt + i * 0.18));
      flash(s.meetAt, 0.22);
      if (s.meet && s.meet.text) { const m = el("div", "ln-meet", esc(s.meet.text), d), right = Math.max(1000, xm - BEND - 20);
        m.style.left = px(right - 600); m.style.fontSize = px(fsz(s.meet.text, 60, 600, 0.62)); tl.set(m, { opacity: 0 }, 0);
        tl.fromTo(m, { opacity: 0, scale: 1.4, yPercent: -50 }, { opacity: 1, scale: 1, yPercent: -50, duration: 0.4, ease: "power3.out", immediateRender: false }, s.meetAt + 0.1); }
    }
    common(s, d);
  };
  /* ---------- hết lanes ---------- */

  /* ---------- canvas: cảnh canvas 2D nhận dữ liệu (engine/canh/<tên>/scene.js, chỉ nạp ở chương có dùng) ---------- */
  // Phải nạp đủ tập chữ (latin + tiếng Việt) trước khi vẽ: canvas không tự chờ phông như DOM.
  const CV_CHARS = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789 .,:;!?%+-–—·…“”\"'()/×→=₫ĂÂĐÊÔƠƯăâđêôơưẠạẢảẤấỀềỆệỊịỌọỜờỤụỨứỲỳỸỹ";
  let cvN = 0;
  B.canvas = (s, d) => {
    const kho = window.CANH;
    if (!kho || !kho[s.canh]) throw new Error("thiếu script cảnh canvas " + s.canh);
    // timeline gắn NGAY (đồng bộ); canvas tạo xong thì vẽ đúng giây timeline đang đứng
    let real = null, last = 0;
    kho.gan(tl, { dur: s.data.dai, seek(t) { last = t; if (real) real.seek(t); } }, s.t0);
    const ready = (async () => {
      const chars = CV_CHARS + JSON.stringify(s.data);
      for (const w of [700, 900]) {
        const faces = await document.fonts.load(`${w} 40px "Be Vietnam Pro"`, chars);
        if (!faces.length) throw new Error("không nạp được phông Be Vietnam Pro " + w);
      }
      const c = await kho[s.canh].tao(s.data);
      Object.assign(c.canvas.style, { position: "absolute", left: "0", top: "0", width: px(W), height: px(H) });
      d.insertBefore(c.canvas, d.firstChild);   // nằm dưới nhãn/chip do common() thêm
      real = c; c.seek(last);
      (window.__canvasScenes = window.__canvasScenes || []).push({ t0: s.t0, canh: s.canh, c });
    })();
    // HyperFrames giữ "render ready" tới khi mọi buildReady xong. Lỗi thì KHÔNG cho xong: render dừng, không chụp khung trống.
    const hf = (window.__hf = window.__hf || {});
    (hf.buildReady = hf.buildReady || {})["canvas" + cvN++] = ready.catch((e) => {
      console.error(`canvas ${s.canh}: ${(e && e.message) || e}`);
      return new Promise(() => {});
    });
    common(s, d);
  };
  /* ---------- hết canvas ---------- */

  // ---------- dựng cảnh ----------
  C.scenes.forEach((s, i) => {
    const d = el("div", "scene", null, stage); show(d, s.t0, s.t1 + fxDiveOver(s), s.type === "question" ? 0.12 : s.fade ?? 0.3);
    const prevZoom = i > 0 && C.scenes[i - 1].type === "zoom";   // #733: cảnh sau cú lao xuyên ảnh bung từ lớn về 1 (thay chuyển cảnh thường)
    if (!B[s.type]) throw new Error("loại cảnh lạ: " + s.type);
    B[s.type](s, d);
    // lớp CHỮ của cảnh cũ thoát nhanh (0.13 s) trong khi ảnh/nền vẫn mờ chéo mềm: hết chữ đè lên chữ giữa hai cảnh
    if (s.t1 != null && s.t1 < DUR - 0.01) [...d.children].forEach((c) => {
      if (c.tagName === "IMG" || c.tagName === "VIDEO" || c.querySelector("img,video") || !c.textContent.trim()) return;
      tl.to(c, { opacity: 0, duration: 0.13, ease: "power1.in", immediateRender: false }, Math.max(0, s.t1 - 0.15)); });
    if (prevZoom) tl.fromTo(d, { scale: 1.3 }, { scale: 1, duration: 0.7, ease: "power3.out", immediateRender: false }, s.t0 - 0.1);
    else if (i > 0) {
      let tr = s.tr || (s.type === "chapter" ? "leak" : "cut");
      if (C.autoTr && !s.tr && !s.transition_in && !["chapter", "question", "slam"].includes(s.type)) tr = pickTr();
      if (s.transition_in) cineTrans(s.transition_in, d, s.t0); else if (tr === "leak") leak(s.t0 - 0.1); else if (tr === "flash") flash(s.t0, 0.3);
      else if (TR[tr]) tl.fromTo(d, TR[tr][0], { ...TR[tr][1], duration: 0.5, ease: "power3.out", immediateRender: false }, s.t0 - 0.12);
    }
  });

  // ---------- không khí ----------
  for (let i = 0; i < 30; i++) { const m = el("div", "mote", null, $("#motes")); Object.assign(m.style, { left: px(rnd() * W), top: px(rnd() * H), transform: `scale(${0.5 + rnd() * 1.4})` });
    tl.to(m, { y: -120 - rnd() * 220, x: (rnd() - 0.5) * 200, opacity: 0.15 + rnd() * 0.5, duration: DUR, ease: "none" }, 0); }
  tl.fromTo("#prog i", { scaleX: C.prog0 || 0 }, { scaleX: C.prog1 || 1, duration: DUR, ease: "none" }, 0);
  for (let k = 0; k < Math.ceil(DUR * 2); k++) tl.set("#grain", { opacity: 0.07 + ((k * 37) % 7) / 100 }, k * 0.5);
  $("#hud .t").innerHTML = (C.hud.k ? `<b>${esc(C.hud.k)}</b>` : "") + esc(C.hud.t || "");

  // ---------- phụ đề: cụm tối đa 7 từ, một màu nhấn ----------
  const ACC = new Set((C.acc || []).map(norm));
  const caps = $("#caps"), chunks = [], ALLW = C.lines.flatMap((ln) => ln.words);
  C.lines.forEach((ln) => { let cur = []; ln.words.forEach((w, k) => { cur.push(w);
    const n = cur.length, punct = /[.,…?!:;]$/.test(w.w);
    if ((punct && n >= 2) || n >= 7 || k === ln.words.length - 1) { cur.ask = !!ln.ask; chunks.push(cur); cur = []; } }); });
  chunks.forEach((c, n) => { const box = el("div", "cap" + (c.ask ? " ask" : ""), null, caps);
    if (c.ask) el("i", "askk", "BẠN HỎI", box);
    c.forEach((w) => { const clean = w.w.replace(/["“”]/g, ""), acc = ACC.has(norm(w.w)) || /\d/.test(w.w);
      const sp = el("span", "cw" + (acc ? " acc" : ""), esc(clean), box); tl.to(sp, { opacity: 1, duration: 0.08 }, w.t);
      // theme lab (MIM): karaoke -- chữ đang đọc màu nhấn, đọc xong về màu cũ (đổi tức thì). Chữ nhấn + số giữ màu nhấn.
      if (C.theme === "lab" && !acc) { const base = getComputedStyle(sp).color, nx = ALLW[ALLW.indexOf(w) + 1];
        tl.set(sp, { color: C.accent || "#22d3ee" }, w.t); tl.set(sp, { color: base }, nx ? nx.t : w.t + 0.4); } });
    box.style.fontSize = px(fsz(c.map((w) => w.w).join(" "), 44, 1560, 0.52));
    const t0 = c[0].t - 0.06, nx = chunks[n + 1], t1 = nx ? Math.min(nx[0].t - 0.06, c[c.length - 1].t + c[c.length - 1].d + 0.6) : DUR;
    tl.set(box, { opacity: 1 }, t0); tl.set(box, { opacity: 0 }, t1); });
  C.scenes.filter((s) => s.type === "question" || s.type === "chapter" || s.type === "endcard" || s.nocaps).forEach((s) => { tl.set("#caps", { opacity: 0 }, s.t0 - 0.01); tl.set("#caps", { opacity: 1 }, s.t1); });
  C.scenes.filter((s) => s.type === "endcard").forEach((s) => { tl.to(["#hud", "#prog"], { opacity: 0, duration: 0.4 }, s.t0); tl.set("#caps", { opacity: 0 }, s.t0 + 0.01); });

  window.__timelines = window.__timelines || {};
  window.__timelines["main"] = tl;
})();
