/* HỒ SƠ S-TIER — engine dựng cảnh từ dữ liệu (window.CASE, do motion/stier/build.py ghi).
   Mỗi cảnh là một "loại" (hero, date, doc, photo, map, mug, counter, ...), mọi mốc thời gian
   đã được build.py quy về GIÂY từ mốc từng từ của giọng đọc — engine chỉ vẽ, không đoán.
   Tất định: PRNG có hạt theo slug, không Math.random / Date / fetch.
   build.py (sfx) đặt tiếng động theo CÙNG các mốc + độ lệch cố định ghi chú ở từng loại. */
(function () {
  const C = window.CASE, DUR = C.dur - (C.hold_end > 0 ? C.hold_end : 0);   // hold_end (#913): khung cuối đứng yên; DUR là phần có chuyển động
  // Giao diện theo kênh (motion/stier/themes.py): class trên #root do build.py ghi; ở đây chỉ nhãn/mặc định.
  const TH = C.theme || {}, LB = TH.labels || {};
  const LK = C.look || {};   // thư viện look của Short phối (motion/stier/looks.py); không có -> mặc định cũ
  if (C.accent) document.documentElement.style.setProperty("--red", C.accent);
  const $ = (s) => document.querySelector(s);
  const el = (tag, cls, html, parent) => { const e = document.createElement(tag); if (cls) e.className = cls; if (html != null) e.innerHTML = html; if (parent) parent.appendChild(e); return e; };
  const NS = "http://www.w3.org/2000/svg";
  const sv = (tag, attrs, parent) => { const e = document.createElementNS(NS, tag); for (const k in attrs) e.setAttribute(k, attrs[k]); if (parent) parent.appendChild(e); return e; };
  let seed = C.seed || 1911; const rnd = () => { seed = (seed * 1664525 + 1013904223) % 4294967296; return seed / 4294967296; };
  const norm = (w) => w.toLowerCase().replace(/[^\p{L}\p{N}]/gu, "");
  const fsz = (text, max, width = 1000, k = 0.62) => Math.min(max, Math.floor(width / (Math.max(1, [...text].length) * k)));
  const esc = (t) => String(t).replace(/&/g, "&amp;").replace(/</g, "&lt;");
  const IM = (k) => { const m = C.imgs[k]; if (!m) throw new Error("thiếu ảnh " + k); return m; };
  const px = (v) => v + "px";
  // màu ngữ nghĩa bảng giá VN (kênh CK): xanh = tăng, đỏ = giảm, vàng = tham chiếu. Spec ghi "c": "up"/"down"/"ref"/"dim" hoặc mã màu.
  const CC = { up: "#22c55e", down: "#ef4444", ref: "#fbbf24", dim: "#64748b", ink: "#e2e8f0" };
  const ccol = (c) => CC[c] || c || "var(--red)";

  const tl = gsap.timeline({ paused: true });
  const show = (node, t0, t1, fade = 0.1) => {
    if (t0 > 0.001) tl.set(node, { autoAlpha: 0 }, 0);
    if (t0 <= 0.001) { node.style.opacity = 1; node.style.visibility = "visible"; tl.set(node, { autoAlpha: 1 }, 0); }   // khung 0 phải có hình (thumbnail)
    else tl.to(node, { autoAlpha: 1, duration: fade, ease: "none" }, t0);
    if (t1 != null && t1 < DUR - 0.01) tl.to(node, { autoAlpha: 0, duration: fade, ease: "none" }, t1 - fade);
  };
  const flash = (t, a = 0.5) => { tl.to("#flash", { opacity: a, duration: 0.04 }, Math.max(0, t)); tl.to("#flash", { opacity: 0, duration: 0.22 }, Math.max(0, t) + 0.04); };
  const leak = (t) => { tl.fromTo("#leak", { opacity: 0, x: -700 }, { opacity: 0.9, x: 0, duration: 0.35, ease: "power2.out", immediateRender: false }, t);
                        tl.to("#leak", { opacity: 0, x: 700, duration: 0.45, ease: "power2.in" }, t + 0.35); };
  // con dấu: rơi xuống, chạm lúc t+0.16 (sfx: thud ở t+0.16)
  const stamp = (node, t, rot = -8) => { tl.fromTo(node, { opacity: 0, scale: 2.4, rotation: rot }, { opacity: 0.95, scale: 1, rotation: rot, duration: 0.16, ease: "power4.in", immediateRender: false }, t);
                                         tl.to("#stage", { x: 10, duration: 0.03, yoyo: true, repeat: 3 }, t + 0.16); };
  const draw = (node, t, d, ease = "power2.inOut") => { const len = node.getTotalLength(); node.style.strokeDasharray = len; node.style.strokeDashoffset = len;
                                                         tl.to(node, { strokeDashoffset: 0, duration: d, ease }, t); };
  const credit = (d, text, top = 1360, t = 0) => { if (!text) return; const c = el("div", "credit mono", esc(text), d); c.style.top = px(top); tl.to(c, { opacity: 1, duration: 0.3 }, t); };
  const toneCls = (t) => ({ bw: "bw", sepia: "sepia", color: "color", dim: "dimbg" }[t || TH.tone || "sepia"]);
  const circleMark = (svg, x, y, r, t, k) => {
    const p = sv("path", { d: `M${x + r} ${y - 2} C${x + r} ${y - r - 6} ${x - r - 4} ${y - r} ${x - r} ${y + 2} C${x - r + 2} ${y + r + 4} ${x + r + 6} ${y + r} ${x + r - 2} ${y - 6}`,
      stroke: "var(--red)", "stroke-width": Math.max(4, r / 7), fill: "none", "stroke-linecap": "round" }, svg);
    draw(p, t, 0.25, "steps(5)");
  };
  // CSS cubic-bezier của mockup, tính theo thời gian để seek được.
  const bezierEase = (x1, y1, x2, y2) => (x) => {
    const curve = (t, a, b) => 3 * (1-t) * (1-t) * t * a + 3 * (1-t) * t * t * b + t*t*t;
    let lo = 0, hi = 1;
    for (let i = 0; i < 20; i++) { const mid = (lo + hi) / 2; if (curve(mid, x1, x2) < x) lo = mid; else hi = mid; }
    return curve((lo + hi) / 2, y1, y2);
  };
  const stage = $("#stage");
  const B = {};
  // Cảnh đầu (t0 = 0) là khung người xem thấy trên feed: số ở đó đứng ngay ở giá trị cuối, không chạy (tránh "7%" thay cho 8%).
  const opening = (s) => s.t0 <= 0.001;

  /* ---------- hero: khung tranh/ảnh in + tiêu đề + gạch + băng dán + vỡ dải + khép vòng ----------
     sfx: strike -> scratch; tape.at -> thud nhẹ; shatter.at -> whoosh(-0.62) + boom(+0.05); loop -> pad */
  B.hero = (s, d) => {
    const m = IM(s.img), gold = (s.frame || TH.frame || "gold") === "gold", pad = gold ? 48 : 22, extra = gold ? 0 : 58;
    const k = Math.min((s.maxW || (m.w > m.h ? 940 : 780)) / m.w, (s.maxH || 930) / m.h), hw = Math.round(m.w * k), hh = Math.round(m.h * k);
    const W = hw + 2 * pad, H = hh + 2 * pad + extra, top = Math.max(190, Math.round(730 - H / 2));
    const fb = el("div", "fbox", null, d); Object.assign(fb.style, { width: px(W), height: px(H), marginLeft: px(-W / 2), top: px(top) });
    el("div", gold ? "gold" : "printf", null, fb);
    const hole = el("div", "hole", null, fb); Object.assign(hole.style, { left: px(pad), top: px(pad), width: px(hw), height: px(hh) });
    const N = 14, sh = hh / N, slices = [];
    for (let i = 0; i < N; i++) {
      const sl = el("div", "slice " + toneCls(s.tone || "color"), null, hole);
      Object.assign(sl.style, { top: px(i * sh), height: px(sh + 1), width: px(hw), backgroundImage: `url(${m.src})`, backgroundSize: `${hw}px ${hh}px`, backgroundPosition: `0 ${-i * sh}px` });
      slices.push(sl);
    }
    const lines = (s.head || "").split("\n").filter(Boolean);
    const fs = lines.length ? fsz(lines.reduce((a, b) => (a.length > b.length ? a : b)), 72, 1020, 0.68) : 0;
    const htop = top + H + 34, words = [];
    lines.forEach((ln, li) => { const hl = el("div", "hline", null, d); hl.style.top = px(htop + li * fs * 1.08);
      ln.split(" ").forEach((w) => { const e = el("span", "hw", esc(w), hl); e.style.fontSize = px(fs); words.push(e); }); });
    const t0 = s.t0, tEnd = s.shatter ? s.shatter.at - 0.2 : s.t1;
    if (s.intro) { tl.fromTo(fb, { scale: 1.38 }, { scale: 1.0, duration: 0.75, ease: "power3.out" }, t0); tl.to(fb, { scale: 1.06, duration: Math.max(0.1, tEnd - t0 - 0.75), ease: "none" }, t0 + 0.75); flash(t0, 0.4); }
    else if (s.loop) {
      slices.forEach((sl, i) => { tl.set(sl, { x: (i % 2 ? 1 : -1) * (700 + (i * 53) % 260), opacity: 0 }, 0);
        tl.to(sl, { x: 0, opacity: 1, duration: 0.5, ease: "power3.out" }, t0 + 0.02 + (N - i) * 0.02); });
      tl.fromTo(fb, { scale: 1.07 }, { scale: 1.0, duration: Math.max(0.3, s.t1 - t0), ease: "power2.out" }, t0);
    } else tl.fromTo(fb, { scale: 1.0 }, { scale: 1.06, duration: Math.max(0.1, tEnd - t0), ease: "none" }, t0);
    const ht = s.headTimes || words.map((_, i) => (s.headAt ?? t0 + 0.25) + i * (s.headStep || 0.14));
    words.forEach((w, i) => tl.fromTo(w, { opacity: 0, y: 40 }, { opacity: 1, y: 0, duration: 0.22, ease: "power3.out", immediateRender: false }, ht[Math.min(i, ht.length - 1)] - 0.05));
    let strike, tape;
    if (s.strike != null && lines.length === 1) {
      strike = el("div", "strike", null, d); strike.style.top = px(htop + fs * 0.5);
      tl.to(strike, { scaleX: 1, duration: 0.32, ease: "power3.inOut" }, s.strike);
      tl.to(words, { opacity: 0.35, duration: 0.3 }, s.strike + 0.2);
    }
    if (s.tape) {
      tape = el("div", "tape", esc(s.tape.text), d); tape.style.top = px(htop + lines.length * fs * 1.08 + 34);
      tl.fromTo(tape, { opacity: 0, y: 60, rotation: -9, xPercent: -50 }, { opacity: 1, y: 0, rotation: -3.5, xPercent: -50, duration: 0.35, ease: "back.out(2)", immediateRender: false }, s.tape.at - 0.05);
    }
    if (s.shatter) {
      const tb = s.shatter.at, txt = s.shatter.text || "";
      slices.forEach((sl, i) => tl.to(sl, { x: (i % 2 ? 1 : -1) * (700 + (i * 53) % 260), opacity: 0, duration: 0.55, ease: "power3.in" }, tb - 0.18 + i * 0.018));
      tl.to([...words, strike, tape].filter(Boolean), { opacity: 0, duration: 0.2 }, tb - 0.2);
      if (txt) { const sz = fsz(txt, 150, 980, 0.74); const sl = el("div", "slam", esc(txt), d); Object.assign(sl.style, { fontSize: px(sz), top: px(top + H / 2 - sz / 2) });
        tl.fromTo(sl, { opacity: 0, scale: 1.6 }, { opacity: 1, scale: 1, duration: 0.18, ease: "power4.in", immediateRender: false }, tb + 0.05); }
      tl.to(fb, { x: 14, duration: 0.03, yoyo: true, repeat: 5 }, tb + 0.23); flash(tb + 0.22, 0.35);
    }
  };

  /* ---------- date: nền tư liệu + chữ gõ + số lật + con dấu ----------
     sfx: mỗi ký tự dayAt+k*0.045 -> key; mỗi nhóm số groupAt -> 8 tick trong 0.55s; stamp.at+0.16 -> thud */
  B.date = (s, d) => {
    if (s.variant && SV.date[s.variant]) return SV.date[s.variant](s, d);   // biến thể Short (#885); không có s.variant = kiểu cũ
    if (s.bg) { const m = IM(s.bg); const im = el("img", "abs " + toneCls("dim"), null, d); im.src = m.src;
      const k = Math.max(1260 / m.w, 1920 / m.h); Object.assign(im.style, { width: px(m.w * k), height: px(m.h * k), left: px(-90), top: 0 });
      tl.fromTo(im, { x: 0, scale: 1.08 }, { x: -140, scale: 1.0, duration: s.t1 - s.t0 + 0.3, ease: "none" }, s.t0);
      el("div", "layer", null, d).style.background = "linear-gradient(180deg, rgba(5,4,4,.25) 0%, rgba(5,4,4,.1) 35%, rgba(5,4,4,.85) 78%)"; }
    if (s.day) { const dy = el("div", "day mono", null, d);
      [...s.day].forEach((ch, k) => { const sp = el("span", null, ch === " " ? "&nbsp;" : esc(ch), dy); sp.style.opacity = 0; tl.set(sp, { opacity: 1 }, s.dayAt + k * 0.045); }); }
    const chars = [...s.date], D = chars.filter((c) => /\d/.test(c)).length, P = chars.length - D;
    const cw = Math.min(104, Math.floor((1000 - P * 34 - chars.length * 6) / Math.max(1, D))), fz = Math.min(140, Math.floor(cw * 1.3));
    const row = el("div", "date", null, d); if (s.top) row.style.top = px(s.top);
    const groups = [[]];
    chars.forEach((ch) => {
      if (!/\d/.test(ch)) { const sp = el("div", "dsep", ch === " " ? "&nbsp;" : esc(ch), row); sp.style.width = px(ch === " " ? 18 : 34); sp.style.fontSize = px(fz * 0.85); groups.push([]); return; }
      const g = el("div", "dg", null, row); g.style.width = px(cw); const r = el("div", "reel", null, g); const fin = +ch;
      const seq = []; for (let k = 0; k < 9; k++) seq.push((fin + 1 + k * 3) % 10); seq.push(fin);
      seq.forEach((v) => { const e = el("div", null, String(v), r); e.style.fontSize = px(fz); }); groups[groups.length - 1].push(r);
    });
    if (opening(s)) groups.forEach((g) => g.forEach((r) => gsap.set(r, { y: -9 * 176 })));
    else { tl.set(row, { opacity: 0 }, 0); tl.to(row, { opacity: 1, duration: 0.15 }, s.groupAt[0] - 0.1); }
    if (!opening(s)) groups.filter((g) => g.length).forEach((g, gi) => g.forEach((r, j) => tl.fromTo(r, { y: 0 }, { y: -9 * 176, duration: 0.55, ease: "power3.out", immediateRender: false }, s.groupAt[gi] - 0.05 + j * 0.07)));
    if (s.sub) { const sb = el("div", "dsub mono", esc(s.sub.text), d); if (s.top) sb.style.top = px(s.top + 260); tl.to(sb, { opacity: 1, duration: 0.3 }, s.sub.at); }
    if (s.stamp) { const st = el("div", "stamp", esc(s.stamp.text), d); st.style.fontSize = px(fsz(s.stamp.text, 104, 760, 0.72)); st.style.left = px(150); st.style.top = px((s.top || 640) + 400); stamp(st, s.stamp.at, -9); }
  };

  /* ---------- doc: trang báo/tài liệu lớn, máy quay lia từng vùng ----------
     sfx: t0 -> màn trập; mỗi move.at-0.3 -> whoosh; tag.reveal -> scratch */
  B.doc = (s, d) => {
    const m = IM(s.img), wrap = el("div", "layer", null, d); wrap.style.background = "#16120e";
    const w = el("div", "docw " + toneCls(s.tone), null, wrap); Object.assign(w.style, { width: px(m.w), height: px(m.h) });
    const im = el("img", null, null, w); im.src = m.src;
    const cy = s.cy || 860;
    const cam = (x, y, z) => { const sc = z * 1080 / m.w; return { x: 540 - x * m.w * sc, y: cy - y * m.h * sc, scale: sc }; };
    const mv = s.moves && s.moves.length ? s.moves : [{ at: s.t0, x: 0.5, y: 0.3, z: 1.25 }, { at: s.t0 + 0.4, x: 0.5, y: 0.7, z: 1.25, d: Math.max(0.5, s.t1 - s.t0 - 0.5), ease: "none" }];
    tl.set(w, cam(mv[0].x, mv[0].y, mv[0].z), 0);
    mv.slice(1).forEach((q) => tl.to(w, { ...cam(q.x, q.y, q.z), duration: q.d || 0.8, ease: q.ease || "power3.inOut" }, q.at - 0.3));
    if (s.tag) { const tg = el("div", "tagline", esc(s.tag.text) + (s.tag.hidden ? ` <span class="redact">${esc(s.tag.hidden)}<i></i></span>` : ""), d);
      tl.fromTo(tg, { opacity: 0, x: -60 }, { opacity: 1, x: 0, duration: 0.3, ease: "power3.out", immediateRender: false }, s.tag.at - 0.1);
      if (s.tag.hidden && s.tag.reveal != null) tl.to(tg.querySelector(".redact i"), { scaleX: 0, duration: 0.35, ease: "power3.inOut" }, s.tag.reveal); }
    credit(d, s.credit, 1360, s.t0 + 0.3);
  };

  /* ---------- photo: ảnh tư liệu tràn khung / ảnh in, vòng tròn đánh dấu ----------
     sfx: t0 -> màn trập + boom nhẹ; mỗi circle.at -> scratch */
  B.photo = (s, d) => {
    if (s.variant && SV.photo[s.variant]) return SV.photo[s.variant](s, d);   // biến thể Short đợt 2 (#885); không có s.variant = kiểu cũ
    const m = IM(s.img), fx = (s.focus || [0.5, 0.4])[0], fy = (s.focus || [0.5, 0.4])[1];
    const mode = s.mode || (m.w / m.h > 1.05 && !s.focus ? "print" : "full");   // ảnh ngang trên khung dọc: tràn khung mất 1/3 hai bên -> vào khung in; có "focus" = người viết đã chọn cách cắt
    let area, iw, ih, il, it, holder;
    if (mode === "full") {
      area = el("div", "abs", null, d); Object.assign(area.style, { left: 0, top: px(190), width: px(1080), height: px(1540), overflow: "hidden" });
      const k = Math.max(1080 / m.w, 1540 / m.h); iw = m.w * k; ih = m.h * k;
      il = Math.min(0, Math.max(1080 - iw, 540 - fx * iw)); it = Math.min(0, Math.max(1540 - ih, 770 - fy * ih));
      holder = el("div", "phw", null, area); Object.assign(holder.style, { left: 0, top: 0, width: px(1080), height: px(1540), transformOrigin: `${il + fx * iw}px ${it + fy * ih}px` });
    } else {
      const k = Math.min((s.maxW || 860) / m.w, (s.maxH || 980) / m.h); iw = m.w * k; ih = m.h * k; il = 22; it = 22;
      area = el("div", "print", null, d); Object.assign(area.style, { width: px(iw + 44), height: px(ih + 100), left: px(540 - (iw + 44) / 2), top: px(Math.max(200, 800 - (ih + 100) / 2)) });
      holder = el("div", "phw", null, area); Object.assign(holder.style, { left: 0, top: 0, width: px(iw + 44), height: px(ih + 100) });
    }
    const im = el("img", toneCls(s.tone || "bw"), null, holder); im.src = m.src; Object.assign(im.style, { left: px(il), top: px(it), width: px(iw), height: px(ih) });
    const svg = sv("svg", { width: holder.style.width.replace("px", ""), height: holder.style.height.replace("px", "") }, holder);
    (s.circles || []).forEach((c) => circleMark(svg, il + c.x * iw, it + c.y * ih, c.r || 34, c.at));
    const z0 = s.z0 || 1.14, z1 = s.z1 || 1.0, dur = s.t1 - s.t0;
    if (mode === "full") {
      if ((s.reveal || "iris") === "iris") tl.fromTo(area, { clipPath: "circle(0% at 50% 45%)" }, { clipPath: "circle(150% at 50% 45%)", duration: 0.7, ease: "power3.out", immediateRender: false }, s.t0);
      else tl.fromTo(area, { clipPath: "inset(0% 100% 0% 0%)" }, { clipPath: "inset(0% 0% 0% 0%)", duration: 0.6, ease: "power3.inOut", immediateRender: false }, s.t0);
      tl.fromTo(holder, { scale: z0 }, { scale: z1, duration: 0.7, ease: "power3.out", immediateRender: false }, s.t0);
      tl.to(holder, { scale: z1 * 1.06, duration: Math.max(0.2, dur - 0.7), ease: "none" }, s.t0 + 0.7);
    } else {
      tl.fromTo(area, { y: 140, scale: 1.12, rotation: 4, opacity: 0 }, { y: 0, scale: 1, rotation: s.rot ?? -2, opacity: 1, duration: 0.45, ease: "power3.out", immediateRender: false }, s.t0);
      tl.to(area, { scale: 1.04, duration: Math.max(0.2, dur - 0.45), ease: "none" }, s.t0 + 0.45);
      if (C.mix) { gsap.set(area, { transformPerspective: 1300 });   // ảnh in nghiêng 3D trôi chậm + vệt sáng quét
        tl.fromTo(area, { rotationY: 10 }, { rotationY: -8, duration: Math.max(0.3, dur), ease: "sine.inOut", immediateRender: false }, s.t0);
        holder.style.overflow = "hidden"; const sh = el("div", "shine", null, holder); tl.fromTo(sh, { xPercent: -160 }, { xPercent: 260, duration: 1.1, ease: "power2.inOut", immediateRender: false }, s.t0 + 0.5); }
    }
    if (s.label) { const lb = el("div", "boxlbl mono", esc(s.label.text), d); lb.style.top = px(s.label.y || 1120); tl.to(lb, { opacity: 1, duration: 0.25 }, s.label.at); }
    credit(d, s.credit, s.creditY || 1330, s.t0 + 0.2);
    if (s.stamp) { const st = el("div", "stamp", esc(s.stamp.text), d); st.style.fontSize = px(fsz(s.stamp.text, 104, 900 - (s.stamp.x || 330), 0.72)); st.style.left = px(s.stamp.x || 330); st.style.top = px(s.stamp.y || 1180); stamp(st, s.stamp.at, s.stamp.rot || -8); }
  };

  /* ---------- counter: số đếm lớn + nhãn (+ ảnh in) ----------
     sfx: tick theo từng bước (tối đa 28) theo ease power2.out từ at tới until; until -> thud */
  const cpre = (s) => { const p = s.prefix || ""; return /\p{L}$/u.test(p) ? p + " " : p; };   // prefix chữ cần dấu cách: "KHOẢNG89 TRIỆU" (CK c13, 30/11/2026)
  const vn = (n) => String(Math.round(n)).replace(/\B(?=(\d{3})+(?!\d))/g, ".");
  B.counter = (s, d) => {
    if (s.variant && SV.counter[s.variant]) return SV.counter[s.variant](s, d);   // biến thể Short (#885); không có s.variant = kiểu cũ
    // số thập phân (vd. "to": 3.1) giữ đúng số chữ số sau dấu phẩy; trước 12/10/2026 bị làm tròn thành "3"
    const dp = s.dec ?? Math.max(...[s.to, s.from || 0].map((n) => (String(n).split(".")[1] || "").length));
    const vn = (n) => { const [a, b] = Number(n).toFixed(dp).split("."); return (s.year ? a : a.replace(/\B(?=(\d{3})+(?!\d))/g, ".")) + (b ? "," + b : ""); };   // "year": true -> 1996, không chấm nghìn (26/10/2026: Short Turing hiện "1.996")
    const str = cpre(s) + vn(s.to) + (s.suffix || ""), fs = fsz(str, 300, 1000, /[MWmw]/.test(str) ? 0.72 : 0.66);   // chữ có M/W rộng hơn hẳn: "500 NĂM" từng chạm hai mép khung (14/10/2026)
    const ct = el("div", "count", esc(cpre(s) + vn(opening(s) ? s.to : s.from || 0) + (s.suffix || "")), d); ct.style.fontSize = px(fs); if (s.top) ct.style.top = px(s.top);
    const top = (s.top || 360) + fs + 20;
    const o = { v: s.from || 0 };
    if (!opening(s)) tl.to(o, { v: s.to, duration: Math.max(0.2, s.until - s.at), ease: "power2.out", onUpdate: () => { ct.textContent = cpre(s) + vn(o.v) + (s.suffix || ""); } }, s.at);
    if (s.label) { const lb = el("div", "countlbl", esc(s.label), d); lb.style.top = px(top); lb.style.fontSize = px(fsz(s.label, 52, 980, 0.9));
      tl.fromTo(lb, { opacity: 0, scale: 1.25 }, { opacity: 1, scale: 1, duration: 0.4, ease: "power3.out", immediateRender: false }, s.labelAt ?? s.until - 0.1); }
    if (s.sub) { const sb = el("div", "countsub mono", esc(s.sub.text), d); sb.style.top = px(top + 90); sb.style.fontSize = px(fsz(s.sub.text, 30, 980, 0.86)); tl.to(sb, { opacity: 1, duration: 0.3 }, s.sub.at); }
    if (s.img) { const m = IM(s.img), k = Math.min(520 / m.w, 480 / m.h), w = m.w * k, h = m.h * k;
      const pr = el("div", "print", null, d); Object.assign(pr.style, { left: px(540 - (w + 36) / 2), top: px(top + 170), width: px(w + 36), height: px(h + 84) });
      const im = el("img", "abs " + toneCls(s.tone || "bw"), null, pr); im.src = m.src; Object.assign(im.style, { left: px(18), top: px(18), width: px(w), height: px(h) });
      tl.fromTo(pr, { opacity: 0, y: 80, rotation: 6 }, { opacity: 1, y: 0, rotation: -3, duration: 0.4, ease: "power3.out", immediateRender: false }, s.imgAt ?? s.t0 + 0.2); }
  };

  /* ---------- calendar: N ô bị gạch chéo ----------
     sfx: mỗi ô 2 nét scratch ở at+k*step và at+k*step+0.06 */
  B.calendar = (s, d) => {
    const n = s.n, cols = n <= 7 ? n : n <= 14 ? 7 : n <= 30 ? 10 : 13, rows = Math.ceil(n / cols), gap = n <= 7 ? 14 : 10;
    const w = Math.floor((952 - (cols - 1) * gap) / cols), h = Math.round(w * (n <= 7 ? 1.7 : 1.3));
    if (s.title) { const t = el("div", "calt", esc(s.title).replace(/\*(.+?)\*/g, "<em>$1</em>"), d); t.style.fontSize = px(fsz(s.title, 62, 1000, 0.6));
      tl.fromTo(t, { opacity: 0, y: 30 }, { opacity: 1, y: 0, duration: 0.25, immediateRender: false }, s.t0); }
    const cal = el("div", "cal", null, d); cal.style.top = px(Math.max(640, 900 - (rows * (h + gap)) / 2)); cal.style.gap = px(gap);
    for (let k = 0; k < n; k++) {
      const c = el("div", "cell", `<b>${k + 1}</b><i>${esc(s.unit || LB.unit || "NGÀY")}</i>`, cal); Object.assign(c.style, { width: px(w), height: px(h) });
      c.querySelector("b").style.fontSize = px(Math.round(w * 0.55)); c.querySelector("b").style.top = px(Math.round(h * 0.14)); c.querySelector("i").style.fontSize = px(Math.max(14, Math.round(w * 0.16)));
      const g = sv("svg", { viewBox: "0 0 100 150", preserveAspectRatio: "none" }, c);
      const p1 = sv("path", { d: `M14 ${24 + k % 3} Q52 80 ${86 - k % 2} 128`, stroke: "var(--red)", "stroke-width": 9, fill: "none", "stroke-linecap": "round" }, g);
      const p2 = sv("path", { d: `M${84 + k % 2} 22 Q46 78 16 ${126 - k % 3}`, stroke: "var(--red)", "stroke-width": 9, fill: "none", "stroke-linecap": "round" }, g);
      tl.fromTo(c, { opacity: 0, y: 40 }, { opacity: 1, y: 0, duration: 0.2, ease: "back.out(2)", immediateRender: false }, s.t0 + 0.05 + k * Math.min(0.05, 0.6 / n));
      if (k < (s.cross ?? n)) { draw(p1, s.at + k * s.step, 0.12, "steps(3)"); draw(p2, s.at + k * s.step + 0.06, 0.12, "steps(3)"); }
    }
  };

  /* ---------- clock: kim quay, đổi nhãn ngày, "+N" ----------
     sfx: tick đều ~0.1s suốt cảnh; plusAt -> thud */
  B.clock = (s, d) => {
    const cd = el("div", "clockday", null, d); const sp = el("span", null, esc(s.from || ""), cd);
    const g = sv("svg", { class: "layer", viewBox: "0 0 1080 1920" }, d);
    sv("circle", { cx: 540, cy: 780, r: 290, fill: "rgba(239,228,203,.05)", stroke: "#e9ddc4", "stroke-width": 6 }, g);
    for (let k = 0; k < 12; k++) { const a = k * Math.PI / 6; sv("line", { x1: 540 + Math.sin(a) * 250, y1: 780 - Math.cos(a) * 250, x2: 540 + Math.sin(a) * 272, y2: 780 - Math.cos(a) * 272, stroke: "#e9ddc4", "stroke-width": k % 3 ? 4 : 9 }, g); }
    const hh = sv("line", { x1: 540, y1: 780, x2: 540, y2: 610, stroke: "#fff", "stroke-width": 16, "stroke-linecap": "round" }, g);
    const mh = sv("line", { x1: 540, y1: 780, x2: 540, y2: 540, stroke: "var(--red)", "stroke-width": 9, "stroke-linecap": "round" }, g);
    sv("circle", { cx: 540, cy: 780, r: 18, fill: "var(--red)" }, g);
    const dur = s.t1 - s.t0, turns = s.turns || 2;
    tl.fromTo(mh, { rotation: 0 }, { rotation: 360 * turns, svgOrigin: "540 780", duration: dur, ease: "power2.inOut", immediateRender: false }, s.t0);
    tl.fromTo(hh, { rotation: 0 }, { rotation: 30 * turns, svgOrigin: "540 780", duration: dur, ease: "power2.inOut", immediateRender: false }, s.t0);
    if (s.to) { tl.to(sp, { y: -30, opacity: 0, duration: 0.15 }, s.swap - 0.15); tl.set(sp, { textContent: s.to }, s.swap); tl.fromTo(sp, { y: 30, opacity: 0 }, { y: 0, opacity: 1, duration: 0.2, immediateRender: false }, s.swap + 0.01); }
    if (s.plus) { const p = el("div", "plus", esc(s.plus), d); p.style.fontSize = px(fsz(s.plus, 92, 980, 0.72));
      tl.fromTo(p, { opacity: 0, scale: 1.5 }, { opacity: 1, scale: 1, duration: 0.18, ease: "power4.in", immediateRender: false }, s.plusAt - 0.1); }
  };

  /* ---------- file: thẻ hồ sơ giấy, lật 3D + con dấu ----------
     sfx: t0 -> whoosh; stamp.at+0.16 -> thud */
  const shortIdcard = (s, d) => {
    const style = s.style, t0 = s.t0 || 0, t1 = s.t1 || t0 + 4;
    const cd = el("div", "short-idcard sid-" + style, null, d);
    if (["news_clip", "edict_scroll"].includes(style)) el("div", "sid-graphic", "ĐỒ HỌA", cd);
    if (s.img && C.imgs && C.imgs[s.img]) { const im = el("img", "sid-picture", null, cd); im.src = C.imgs[s.img].src; }
    if (style === "callout") { const pointer = el("div", "sid-leader", null, d); const focus = Array.isArray(s.focus) ? s.focus : [.5,.3];
      pointer.style.left = px((focus[0] <= 1 ? focus[0] * 1080 : focus[0])); pointer.style.top = px((focus[1] <= 1 ? focus[1] * 1920 : focus[1]));
      tl.fromTo(pointer, {scaleX:0}, {scaleX:1,duration:.4,immediateRender:false}, t0); }
    const add = (cls, text, at) => { if (text == null || text === "") return; const e = el("div", cls, esc(text), cd);
      tl.fromTo(e, {opacity:0,y:12}, {opacity:1,y:0,duration:.3,immediateRender:false}, typeof at === "number" ? at : t0 + .3); };
    add("sid-k", s.k, t0 + .1); add("sid-name", s.name, t0 + .2); add("sid-desc", s.desc, t0 + .4); add("sid-desc", s.date, t0 + .5);
    const rows = Array.isArray(s.rows) ? s.rows : Array.isArray(s.items) ? s.items : [];
    rows.forEach((row, i) => { const r = row && typeof row === "object" ? row : {text:row}; add("sid-row", [r.k, r.v ?? r.text].filter(x => x != null).join("  "), r.at ?? (t0 + .8 + i * .4)); });
    const poses = {lower_third:{x:-130},callout:{scale:.8},news_clip:{y:180},polaroid:{rotation:-9,scale:1.1},edict_scroll:{rotationX:65},receipt:{y:-200}};
    tl.fromTo(cd, {...poses[style],opacity:0}, {x:0,y:0,rotation:0,rotationX:0,scale:1,opacity:1,duration:.5,transformPerspective:1400,immediateRender:false}, t0);
    tl.to(cd, {...poses[style],opacity:0,duration:.3}, Math.max(t0+.6,t1-.35));
  };
  B.file = (s, d) => {
    if (["lower_third", "callout", "news_clip", "polaroid", "edict_scroll", "receipt"].includes(s.style)) return shortIdcard(s, d);
    const cd = el("div", "card", null, d); el("div", "clip", null, cd);
    el("div", "k", esc(s.k || LB.file || "HỒ SƠ"), cd);
    const lines = (s.name || "").split("\n"), longest = lines.reduce((a, b) => (a.length > b.length ? a : b), "");
    const n = el("div", "n", lines.map(esc).join("<br/>"), cd); n.style.fontSize = px(fsz(longest, 112, s.img ? 430 : 720, 0.6));
    if (s.desc) el("div", "d", esc(s.desc), cd);
    el("div", "ln", null, cd);
    if (s.img) { const im = el("img", "pic bw", null, cd); im.src = IM(s.img).src; if (s.imgPos) im.style.objectPosition = s.imgPos; }
    tl.fromTo(cd, { rotationX: 70, y: 300, opacity: 0, rotation: 6 }, { rotationX: 0, y: 0, opacity: 1, rotation: -3, duration: 0.5, ease: "power3.out", transformPerspective: 1400, immediateRender: false }, s.t0);
    tl.to(cd, { scale: 1.04, duration: Math.max(0.2, s.t1 - s.t0 - 0.5), ease: "none" }, s.t0 + 0.5);
    if (s.stamp) { const st = el("div", "stamp ink", esc(s.stamp.text), d); st.style.left = px(s.stamp.x || 330); st.style.top = px(s.stamp.y || 930); st.style.fontSize = px(fsz(s.stamp.text, 92, 560, 0.72)); stamp(st, s.stamp.at, -11); }
  };

  /* ---------- crowd: đám đông bóng đen ngược sáng ----------
     sfx: rì rầm suốt cảnh */
  B.crowd = (s, d) => {
    el("div", "layer wall7", null, d);
    if ((s.object || "frame") === "frame") { const f = el("div", "minif", null, d); tl.fromTo(f, { opacity: 0, scale: 0.6 }, { opacity: 1, scale: 1, duration: 0.3, immediateRender: false }, s.t0); }
    el("div", "layer floor7", null, d); const cr = el("div", "layer", null, d);
    for (let row = 0; row < 8; row++) {
      const depth = row / 7, y = 760 + Math.pow(depth, 1.35) * 720, sc = 0.5 + depth * 1.9, span = 520 + depth * 1100, cnt = 7 + row, shade = Math.round(96 - depth * 90);
      for (let j = 0; j < cnt; j++) {
        const fg = el("div", "fig", null, cr); const x = 540 + (j / (cnt - 1) - 0.5) * span + (rnd() - 0.5) * 60 * (0.5 + depth);
        Object.assign(fg.style, { left: px(x - 23), top: px(y - 120 + (rnd() - 0.5) * 18), transform: `scale(${sc * (0.88 + rnd() * 0.22)})` });
        fg.style.setProperty("--c", `rgb(${shade + 8},${shade + 2},${Math.max(0, shade - 4)})`);
        tl.fromTo(fg, { opacity: 0, y: 24 }, { opacity: 1, y: 0, duration: 0.18, ease: "power2.out", immediateRender: false }, s.t0 + 0.02 + (7 - row) * 0.07 + rnd() * 0.2);
      }
    }
    tl.to(cr, { scale: 1.08, transformOrigin: "50% 40%", duration: s.t1 - s.t0 + 0.2, ease: "none" }, s.t0);
    if (s.label) { const lb = el("div", "boxlbl mono", esc(s.label.text), d); lb.style.top = px(1220); tl.to(lb, { opacity: 1, duration: 0.25 }, s.label.at); }
  };

  /* ---- lớp phủ dùng chung: ảnh hồ sơ (mugshot) + con dấu + song sắt + chữ lớn ----
     sfx: mug.at-0.13 -> thud; stamp.at+0.16 -> boom; bars.at+0.35+k*0.035 -> clank; */
  const overlay = (s, d, pos) => {
    const L = pos === "center" ? 305 : 70, T = pos === "center" ? 560 : 860;
    if (s.mug) {
      const mg = el("div", "mug", null, d); Object.assign(mg.style, { left: px(L), top: px(T) });
      const im = el("img", null, null, mg); im.src = IM(s.mug.img).src; if (s.mug.pos) im.style.objectPosition = s.mug.pos;
      const nm = el("div", "nm", esc(s.mug.name || ""), mg); const bar = el("i", null, null, nm);
      nm.style.fontSize = px(fsz(s.mug.name || "", 30, 420, 0.66));
      tl.fromTo(mg, { opacity: 0, scale: 1.7, rotation: 10 }, { opacity: 1, scale: 1, rotation: -4, duration: 0.22, ease: "power4.in", immediateRender: false }, s.mug.at - 0.35);
      if (s.mug.reveal != null) tl.to(bar, { scaleX: 0, duration: 0.35, ease: "power3.inOut" }, s.mug.reveal); else tl.set(bar, { scaleX: 0 }, 0);
    }
    if (s.stamp) { const st = el("div", "stamp", esc(s.stamp.text), d); st.style.fontSize = px(fsz(s.stamp.text, 100, 400, 0.72));
      Object.assign(st.style, pos === "center" ? { left: px(250), top: px(1250) } : { left: px(600), top: px(1250) }); stamp(st, s.stamp.at);
      if (s.bars) tl.to(st, { opacity: 0, duration: 0.2 }, s.bars.at); }
    if (s.bars) { const b = el("div", "bars", null, d); Object.assign(b.style, { left: px(L), top: px(T), width: px(470), height: px(580) });
      for (let k = 0; k < 8; k++) { const r = el("div", "bar2", null, b); r.style.left = px(18 + k * 60); r.style.height = px(580); tl.set(r, { y: -600 }, 0);
        tl.fromTo(r, { y: -600 }, { y: 0, duration: 0.3, ease: "power4.in", immediateRender: false }, s.bars.at + 0.05 + k * 0.035); } }
    if (s.big) { const bg = el("div", "big", esc(s.big.text) + (s.big.small ? `<small>${esc(s.big.small)}</small>` : ""), d);
      bg.style.fontSize = px(fsz(s.big.text, 210, 900, 0.62));
      Object.assign(bg.style, pos === "center" ? { left: px(40), right: px(40), top: px(250), textAlign: "center" } : { right: px(70), top: px(430), textAlign: "right" });
      tl.fromTo(bg, { opacity: 0, x: pos === "center" ? 0 : 80, y: pos === "center" ? 40 : 0 }, { opacity: 1, x: 0, y: 0, duration: 0.3, ease: "power3.out", immediateRender: false }, s.big.at - 0.12); }
  };

  /* ---------- map: biên giới thật tự vẽ, ghim, tuyến đường ----------
     sfx: t0-0.3 -> whoosh; pin.at -> blip; route at..until -> tông lên */
  B.map = (s, d) => {
    const G = C.geo, svg = sv("svg", { class: "layer", viewBox: "0 0 1080 1920" }, d);
    const borders = G.countries.slice().sort((a, b) => a.focus - b.focus).map((c) => [sv("path", { d: c.d, class: "ctry" + (c.focus ? " focus" : "") }, svg), c.focus]);
    borders.forEach(([p, f], k) => draw(p, s.t0 - 0.05 + (f ? 0.1 : 0) + k * 0.03, f ? 0.9 : 0.7));
    G.countries.filter((c) => c.label && c.lx > 0).forEach((c) => { const t = sv("text", { x: c.lx, y: c.ly, class: "clbl", "text-anchor": "middle" }, svg); t.textContent = c.label;
      tl.fromTo(t, { opacity: 0 }, { opacity: 1, duration: 0.4, immediateRender: false }, s.t0 + 0.5); });
    const P = (n) => G.pins.find((p) => p.name === n);
    (s.routes || []).forEach((r) => { const a = P(r.from), b = P(r.to), bend = r.bend ?? 0.25;
      const mx = (a.x + b.x) / 2 - (b.y - a.y) * bend, my = (a.y + b.y) / 2 + (b.x - a.x) * bend;
      const dd = `M${a.x} ${a.y} Q${mx} ${my} ${b.x} ${b.y}`;
      const rp = sv("path", { d: dd, stroke: "var(--red)", "stroke-width": 7, fill: "none", "stroke-linecap": "round" }, svg);
      sv("path", { d: dd, stroke: "#060505", "stroke-width": 9, fill: "none", "stroke-dasharray": "2 22" }, svg);
      draw(rp, r.at, Math.max(0.3, r.until - r.at), "power1.inOut"); });
    (s.pins || []).forEach((q) => { const p = P(q.name), g = sv("g", {}, svg);
      const ring = sv("circle", { cx: p.x, cy: p.y, r: 34, fill: "none", stroke: "var(--red)", "stroke-width": 4 }, g);
      sv("circle", { cx: p.x, cy: p.y, r: 16, fill: "var(--red)" }, g);
      const lbl = q.label || p.label || p.name, lw = [...lbl].length * 22 + 40;
      let side = q.side || (p.x > 700 ? "t" : "r");
      // nhãn không được tràn mép khung (lỗi thật: ANTWERP/QUEBEC bị cắt)
      if (side === "r" && p.x + lw > 1050) side = p.x - lw > 30 ? "l" : "t";
      if (side === "l" && p.x - lw < 30) side = p.x + lw < 1050 ? "r" : "t";
      if (side === "t" && (p.x - lw / 2 < 30 || p.x + lw / 2 > 1050)) side = p.x < 540 ? "r" : "l";
      const t = sv("text", { x: side === "r" ? p.x + 40 : side === "l" ? p.x - 40 : p.x, y: side === "t" ? p.y - 56 : p.y + 12, class: "pinlbl", "text-anchor": side === "r" ? "start" : side === "l" ? "end" : "middle" }, g);
      t.textContent = lbl;
      tl.fromTo(g, { opacity: 0, y: -70 }, { opacity: 1, y: 0, duration: 0.35, ease: "bounce.out", immediateRender: false }, q.at);
      tl.fromTo(ring, { scale: 0.4, transformOrigin: "50% 50%" }, { scale: 2.2, opacity: 0, duration: 0.8, ease: "power2.out", immediateRender: false }, q.at + 0.25); });
    const zt = s.zoom ? P(s.zoom) : null;
    if (zt) tl.to(svg, { scale: 1.12, transformOrigin: `${(zt.x / 10.8).toFixed(1)}% ${(zt.y / 19.2).toFixed(1)}%`, duration: s.t1 - s.t0, ease: "none" }, s.t0);
    if (s.dimAt != null) tl.to(svg, { opacity: 0.25, duration: 0.3 }, s.dimAt);
    overlay(s, d, "left");
  };

  /* ---------- explode: khối tách lớp 2.5D dọc (Short 9:16, không three.js) ----------
     layers = [{t, s?, at, acc?}] TỪ TRÊN XUỐNG; tấm hình thoi xếp chồng rồi tách theo trục dọc, nhãn bên phải. Cùng dữ liệu với casewide.js B.explode. Kỹ thuật học từ explainer-video (MIT), viết lại. Tất định. */
  B.explode = (s, d) => {
    const L = s.layers, n = L.length, svg = sv("svg", { class: "layer", viewBox: "0 0 1080 1920" }, d), cx = 290, PW = 440, PH = 190, TH = 16, gapC = 26, gapX = Math.min(170, Math.floor(820 / Math.max(1, n - 1))), ex = { e: 0 };
    const ycen = 960, abs = (html, st) => { const e = el("div", "", html, d); Object.assign(e.style, { position: "absolute" }, st); return e; };
    if (s.title) { const tt = abs(esc(s.title), { left: "60px", right: "60px", top: "230px", fontWeight: 900, fontSize: px(fsz(s.title, 64, 960, 0.6)), lineHeight: 1.1, color: "#efe4cb", opacity: 0 }); tl.to(tt, { opacity: 1, duration: 0.4 }, s.t0 + 0.2); }
    const ys = (k, e) => ycen + (k - (n - 1) / 2) * (gapC + (gapX - gapC) * e);
    const plates = [];
    for (let k = n - 1; k >= 0; k--) { const q = L[k], g = sv("g", { opacity: 0 }, svg), acc = !!q.acc;
      const top = sv("polygon", { fill: acc ? "var(--red)" : "#2b2622", stroke: acc ? "#ffb0a0" : "#efe4cb", "stroke-width": 3, "stroke-linejoin": "round" }, g);
      const sl = sv("polygon", { fill: acc ? "#8f2a1e" : "#171310", stroke: "#efe4cb", "stroke-width": 2, "stroke-linejoin": "round" }, g), sr = sv("polygon", { fill: acc ? "#b73a29" : "#221d19", stroke: "#efe4cb", "stroke-width": 2, "stroke-linejoin": "round" }, g);
      const ln = sv("line", { stroke: acc ? "var(--red)" : "rgba(239,228,203,.55)", "stroke-width": 3, "stroke-dasharray": "3 9", opacity: 0 }, svg);
      const lb = abs(`<div style="font-weight:900;font-size:${fsz(q.t, 42, 440, 0.6)}px;line-height:1.05;color:${acc ? "#ff6a52" : "#efe4cb"}">${esc(q.t)}</div>${q.s ? `<div style="font-size:26px;letter-spacing:.08em;color:#9c917e;margin-top:6px">${esc(q.s)}</div>` : ""}`, { left: "590px", width: "440px", opacity: 0 });
      plates.push({ k, g, top, sl, sr, ln, lb }); tl.to(g, { opacity: 1, duration: 0.3 }, q.at); tl.to(lb, { opacity: 1, duration: 0.3 }, q.at + 0.15); tl.to(ln, { opacity: 1, duration: 0.2 }, q.at + 0.25); }
    const upd = () => plates.forEach((p) => { const y = ys(p.k, ex.e), a = [cx, y - PH / 2], r = [cx + PW / 2, y], b = [cx, y + PH / 2], l = [cx - PW / 2, y], f = (v) => v.map((z) => z.toFixed(1)).join(",");
      p.top.setAttribute("points", [a, r, b, l].map(f).join(" ")); p.sl.setAttribute("points", [l, b, [b[0], b[1] + TH], [l[0], l[1] + TH]].map(f).join(" ")); p.sr.setAttribute("points", [b, r, [r[0], r[1] + TH], [b[0], b[1] + TH]].map(f).join(" "));
      p.ln.setAttribute("x1", (r[0] + 8).toFixed(1)); p.ln.setAttribute("y1", y.toFixed(1)); p.ln.setAttribute("x2", 575); p.ln.setAttribute("y2", y.toFixed(1)); p.lb.style.top = px(y - 34); });
    upd(); tl.to(ex, { e: 1, duration: 1.0, ease: "power3.inOut", onUpdate: upd }, s.explodeAt ?? s.t0 + 0.8);
  };

  /* ---------- mug: ảnh hồ sơ đứng riêng trên nền số tù ---------- */
  B.mug = (s, d) => {
    if (s.ghost) { const g = el("div", "ghost", esc(s.ghost), d); g.style.fontSize = px(fsz(s.ghost, 330, 1120, 0.62)); g.style.top = px(1000); }
    overlay(s, d, "center");
  };

  /* ---------- question: lặng (sfx: tắt nền trầm) ---------- */
  B.question = (s, d) => { const a = el("div", "ask", esc(s.text), d); a.style.fontSize = px(fsz(s.text, 96, 1000, 0.5));
    tl.fromTo(a, { opacity: 0, y: 20 }, { opacity: 1, y: 0, duration: 0.35, immediateRender: false }, s.t0 + 0.02); };

  /* ---------- quote: trích dẫn gõ máy chữ trên giấy ----------
     sfx: key mỗi ký tự (tối đa 40, rải đều) từ at trong typeDur */
  B.quote = (s, d) => {
    const pp = el("div", "qpaper", null, d); el("div", "qm", "“", pp).setAttribute("data-layout-allow-overlap", "");
    const qt = el("div", "qt", null, pp); const L = [...s.text].length; qt.style.fontSize = px(L < 60 ? 54 : L < 120 ? 44 : 36);
    const spans = [...s.text].map((ch) => el("span", null, esc(ch), qt));
    spans.forEach((sp, k) => tl.set(sp, { opacity: 1 }, s.at + (k / L) * s.typeDur));
    if (s.by) { const by = el("div", "by mono", "— " + esc(s.by), pp); tl.to(by, { opacity: 1, duration: 0.3 }, s.at + s.typeDur); }
    tl.fromTo(pp, { opacity: 0, y: 80, rotation: 2 }, { opacity: 1, y: 0, rotation: -1.5, duration: 0.4, ease: "power3.out", immediateRender: false }, s.t0);
    tl.to(pp, { scale: 1.03, duration: Math.max(0.2, s.t1 - s.t0 - 0.4), ease: "none" }, s.t0 + 0.4);
  };

  /* ---------- quote karaoke (BUD v2, Shorts Studio port): cả câu hiện mờ, từng chữ sáng đúng lúc được đọc (s.wt từ build.py) ---------- */
  const quoteKaraoke = (s, d) => {
    const pp = el("div", "qkara", null, d);
    Object.assign(pp.style, { position: "absolute", left: "90px", right: "90px", top: "430px", textAlign: "left" });
    const qm = el("div", null, "“", pp); qm.setAttribute("data-layout-allow-overlap", ""); Object.assign(qm.style, { fontFamily: "'Playfair Display',serif", fontSize: "200px", lineHeight: "0.8", color: "var(--red)" });
    const qt = el("div", null, null, pp); const ws = s.text.split(/\s+/), L = s.text.length;
    Object.assign(qt.style, { fontFamily: "'Playfair Display',serif", fontStyle: "italic", fontWeight: "700", fontSize: px(L < 70 ? 78 : L < 110 ? 68 : 58), lineHeight: "1.3", color: "#f4efe3" });
    const sp = ws.map((w) => { const e = el("span", null, esc(w) + " ", qt); e.style.opacity = 0.28; return e; });
    sp.forEach((e, k) => { const t = (s.wt && s.wt[k] != null) ? s.wt[k] : s.t0 + k * 0.25; tl.to(e, { opacity: 1, duration: 0.15, ease: "none" }, Math.max(s.t0, t - 0.03)); });
    if (s.by) { const by = el("div", "mono", "— " + esc(s.by), pp); Object.assign(by.style, { marginTop: "36px", fontSize: "34px", letterSpacing: ".08em", color: "var(--red)", opacity: 0 });
      tl.to(by, { opacity: 1, duration: 0.3 }, s.t0 + 0.3); }
    tl.fromTo(pp, { opacity: 0, y: 50 }, { opacity: 1, y: 0, duration: 0.45, ease: "power3.out", immediateRender: false }, s.t0);
  };
  const quoteType = B.quote;
  B.quote = (s, d) => (s.mode === "karaoke" ? quoteKaraoke(s, d) : quoteType(s, d));

  /* ---------- source: thẻ dẫn kinh (BUD v2, Shorts Studio source_card) -- chữ lớn đọc được, "diễn ý" cùng dòng nguồn ----------
     sfx: sealAt -> thud (con dấu) */
  B.source = (s, d) => {
    const card = el("div", "srccard", null, d); card.setAttribute("data-layout-allow-occlusion", "");   // #scrims phủ mờ có chủ đích
    Object.assign(card.style, { position: "absolute", left: "80px", right: "80px", top: px(s.top || 400), padding: "56px 56px 64px",
      background: "rgba(250,246,236,0.97)", borderLeft: "14px solid var(--red)", borderRadius: "10px", boxShadow: "0 30px 80px rgba(0,0,0,.45)", color: "#1c1a17" });
    const src = el("div", "mono", esc(s.source || "") + (s.paraphrase === false ? "" : ' <span style="color:#7a5c2e">· DIỄN Ý</span>'), card);
    Object.assign(src.style, { fontSize: "36px", fontWeight: "700", letterSpacing: ".06em", color: "#7a3f10", whiteSpace: "nowrap" });   // nâu đậm trên kem: đạt WCAG AA
    if (s.ref) { const rf = el("div", null, esc(s.ref), card); Object.assign(rf.style, { fontFamily: "'Playfair Display',serif", fontWeight: "900", fontSize: px(fsz(s.ref, 92, 880, 0.55)), lineHeight: "1.1", margin: "20px 0 28px" }); }
    const sn = el("div", null, null, card); Object.assign(sn.style, { fontFamily: "'Playfair Display',serif", fontStyle: "italic", fontWeight: "700", fontSize: px(s.size || 64), lineHeight: "1.32" });
    let hl = null; String(s.snippet || "").split(/\[\[|\]\]/).forEach((p, k) => { if (k % 2) { hl = el("span", null, esc(p), sn);
      Object.assign(hl.style, { backgroundImage: "linear-gradient(transparent 58%, rgba(224,159,62,.55) 58%)", backgroundRepeat: "no-repeat", backgroundSize: "0% 100%" }); }
      else sn.appendChild(document.createTextNode(p)); });
    tl.fromTo(card, { opacity: 0, x: 140 }, { opacity: 1, x: 0, duration: 0.45, ease: "power3.out", immediateRender: false }, s.t0 + 0.02);
    if (hl) tl.to(hl, { backgroundSize: "100% 100%", duration: 0.5, ease: "power2.inOut" }, s.hlAt);
    if (s.seal !== false) { const se = el("div", "mono", esc(s.seal || "ĐÃ ĐỐI CHIẾU"), d);
      Object.assign(se.style, { position: "absolute", right: "110px", top: px((s.top || 400) - 70), padding: "14px 22px", border: "5px solid var(--red)", color: "var(--red)",
        fontSize: "34px", fontWeight: "700", letterSpacing: ".08em", borderRadius: "8px", opacity: 0 });
      stamp(se, s.sealAt, -7); }
  };

  /* ---------- kinetic: chữ lớn xếp tầng, từng dòng đập vào theo lời ----------
     sfx: mỗi item.at -> thud nhẹ */
  const { SLAM, beat } = makeBeat({ tl, el, esc, rnd });   // beat.js: thư viện hiệu ứng chữ dùng chung với casewide
  // "sm": true = dòng phụ nhỏ (như casewide.js: trần 56 thay 130 ở khung 1920 ngang -> 64 thay 150 ở khung dọc),
  // nét 700 + màu giấy (.kin.sm trong casefile.css). Không có "sm" -> cỡ/class y hệt cũ.
  B.kinetic = (s, d) => {
    if (s.variant && SV.kinetic[s.variant]) return SV.kinetic[s.variant](s, d);   // biến thể Short (#885); không có s.variant = kiểu cũ
    const term = (q) => TH.prompt && q.fx === "type", cap = (q) => (q.sm ? 64 : 150);
    const it = s.items, sizes = it.map((q) => q.size || (term(q) ? fsz("> " + q.text, cap(q), 900, 0.8) : fsz(q.text, cap(q), 960, 0.8))),
          lh = (k) => (it[k].sm ? 1.4 : 1.08),   // dòng nhỏ: chừa chỗ cho dấu tiếng Việt của dòng lớn kề bên
          total = sizes.reduce((a, b, k) => a + b * lh(k), 0);
    let y = Math.max(300, (s.cy || (s.win ? 1235 : 820)) - total / 2);
    it.forEach((q, k) => { const e = el("div", "kin" + (q.acc ? " acc" : "") + (q.serif ? " serif" : "") + (q.sm ? " sm" : ""), esc(q.text), d); Object.assign(e.style, { fontSize: px(sizes[k]), top: px(y) }); y += sizes[k] * lh(k);
      if (q.c) e.style.color = ccol(q.c);   // màu riêng của dòng (CK: đỏ/xanh theo bảng giá); không ghi -> như cũ
      if (LK.kin === "left" && !s.win) { e.style.textAlign = "left"; e.style.left = px(96); }
      else if (LK.kin === "tilt") gsap.set(e, { rotation: -3.5, transformOrigin: "50% 50%" });
      beat(e, q); });
    if (LK.kin === "left" && !s.win) { const bar = el("div", "kbar", null, d), y0 = Math.max(300, (s.cy || 820) - total / 2);
      Object.assign(bar.style, { top: px(y0 + 8), height: px(Math.max(40, total - 16)) });
      tl.fromTo(bar, { scaleY: 0 }, { scaleY: 1, duration: 0.4, ease: "power3.out", immediateRender: false }, s.t0 + 0.05); }
    if (s.bg) { const m = IM(s.bg), im = el("img", "abs " + toneCls("dim"), null, d); im.src = m.src; const k = Math.max(1080 / m.w, 1920 / m.h);
      Object.assign(im.style, { width: px(m.w * k), height: px(m.h * k), left: px(540 - m.w * k / 2), top: px(960 - m.h * k / 2), opacity: 0.55 });
      d.insertBefore(im, d.firstChild); tl.fromTo(im, { scale: 1.1 }, { scale: 1.0, duration: s.t1 - s.t0, ease: "none", immediateRender: false }, s.t0); }
  };

  /* ---------- evidence: tang vật dưới đèn + nhãn chú thích ----------
     sfx: t0 -> màn trập; mỗi callout.at -> tick */
  B.evidence = (s, d) => {
    el("div", "layer", null, d).style.background = "radial-gradient(55% 40% at 50% 42%, #3a3026 0%, #120e0b 70%, #060505 100%)";
    const m = IM(s.img), k = Math.min((s.maxW || 900) / m.w, (s.maxH || 980) / m.h), w = m.w * k, h = m.h * k, L = 540 - w / 2, T = Math.max(300, 800 - h / 2);
    const holder = el("div", "phw", null, d); Object.assign(holder.style, { left: px(L), top: px(T), width: px(w), height: px(h) });
    const im = el("img", toneCls(s.tone || "color"), null, holder); im.src = m.src; Object.assign(im.style, { left: 0, top: 0, width: px(w), height: px(h), boxShadow: "0 40px 120px rgba(0,0,0,.9)" });
    tl.fromTo(holder, { opacity: 0, scale: 1.12 }, { opacity: 1, scale: 1, duration: 0.5, ease: "power3.out", immediateRender: false }, s.t0);
    tl.to(holder, { scale: 1.05, duration: Math.max(0.2, s.t1 - s.t0 - 0.5), ease: "none" }, s.t0 + 0.5);
    if (s.tag) { const tg = el("div", "evtag", esc(s.tag), d); tl.fromTo(tg, { opacity: 0, y: -30 }, { opacity: 1, y: 0, duration: 0.3, ease: "back.out(2)", immediateRender: false }, s.t0 + 0.2); }
    const svg = sv("svg", { class: "layer", viewBox: "0 0 1080 1920" }, d);
    (s.callouts || []).forEach((c) => { const x = L + c.x * w, y = T + c.y * h, right = (c.side || (c.x < 0.5 ? "l" : "r")) === "r", lx = right ? 760 : 320;
      const ln = sv("path", { d: `M${x} ${y} L${lx} ${y}`, stroke: "#fff", "stroke-width": 3, fill: "none" }, svg); sv("circle", { cx: x, cy: y, r: 10, fill: "var(--red)" }, svg);
      draw(ln, c.at, 0.25);
      const co = el("div", "co", esc(c.text), d); Object.assign(co.style, right ? { left: px(lx + 6), top: px(y - 26) } : { right: px(1080 - lx + 6), top: px(y - 26) });
      tl.to(co, { opacity: 1, duration: 0.2 }, c.at + 0.2); });
    credit(d, s.credit, 1360, s.t0 + 0.3);
  };

  /* ---------- split: hai ảnh đối chiếu + dấu (= ≠ →) ----------
     sfx: a.at, b.at -> thud; signAt -> boom */
  B.split = (s, d) => {
    if (s.title) { const t = el("div", "spt", esc(s.title), d); t.style.fontSize = px(fsz(s.title, 54, 1000, 0.6)); tl.fromTo(t, { opacity: 0, y: 20 }, { opacity: 1, y: 0, duration: 0.3, immediateRender: false }, s.t0); }
    [["a", 50, -3], ["b", 560, 3]].forEach(([key, left, rot]) => { const q = s[key]; const w = el("div", "splitw", null, d); w.style.left = px(left);
      const pr = el("div", "print", null, w); const im = el("img", toneCls(q.tone || "bw"), null, pr); im.src = IM(q.img).src; if (q.pos) im.style.objectPosition = q.pos;
      const lb = el("div", "lb", esc(q.label || ""), pr); lb.style.fontSize = px(fsz(q.label || "", 30, 420, 0.66));
      tl.fromTo(w, { opacity: 0, y: 120, rotation: rot * 3 }, { opacity: 1, y: 0, rotation: rot, duration: 0.4, ease: "power3.out", immediateRender: false }, q.at - 0.2); });
    if (s.sign) { const sg = el("div", "sign", esc(s.sign), d); tl.fromTo(sg, { opacity: 0, scale: 2 }, { opacity: 1, scale: 1, duration: 0.2, ease: "power4.in", immediateRender: false }, s.signAt - 0.1); }
  };

  /* ---------- timeline: mốc năm dọc ----------
     sfx: mỗi item.at -> tick + thud nhẹ */
  B.timeline = (s, d) => {
    if (s.variant && SV.timeline[s.variant]) return SV.timeline[s.variant](s, d);   // biến thể Short đợt 2 (#885); không có s.variant = kiểu cũ
    const n = s.items.length, gap = Math.min(250, 860 / n), line = el("div", "tlx", null, d); line.style.height = px(gap * (n - 1) + 60);
    tl.fromTo(line, { scaleY: 0 }, { scaleY: 1, duration: Math.max(0.4, s.items[n - 1].at - s.t0), ease: "none", immediateRender: false }, s.t0);
    s.items.forEach((q, k) => { const e = el("div", "tli", `<div class="dot"></div><div class="yr">${esc(q.year)}</div><div class="tx">${esc(q.text || "")}</div>`, d); e.style.top = px(410 + k * gap);
      tl.fromTo(e, { opacity: 0, x: 60 }, { opacity: 1, x: 0, duration: 0.3, ease: "power3.out", immediateRender: false }, q.at - 0.1); });
  };

  /* ---------- ledger: sổ sách tiền ----------
     sfx: mỗi row.at -> key x3; total.at -> thud */
  B.ledger = (s, d) => {
    if (s.variant && SV.ledger[s.variant]) return SV.ledger[s.variant](s, d);   // biến thể Short đợt 2 (#885); không có s.variant = kiểu cũ
    const lg = el("div", "ledger", null, d); if (s.title) el("div", "lt", esc(s.title), lg);
    const rows = [...(s.rows || []), ...(s.total ? [{ ...s.total, tot: true }] : [])];
    rows.forEach((r) => { const e = el("div", "row" + (r.tot ? " tot" : ""), `<span>${esc(r.k)}</span><span>${esc(r.v)}</span>`, lg);
      tl.fromTo(e, { opacity: 0, x: -30 }, { opacity: 1, x: 0, duration: 0.25, immediateRender: false }, r.at - 0.05); });
    tl.fromTo(lg, { opacity: 0, y: 80, rotation: 2 }, { opacity: 1, y: 0, rotation: -1.2, duration: 0.4, ease: "power3.out", immediateRender: false }, s.t0);
  };

  /* ---------- slam: một dòng chữ đập mạnh trên nền tư liệu tối ----------
     sfx: at -> boom */
  B.slam = (s, d) => {
    if (s.variant && (!s.fx || s.fx === "punch") && SV.slam[s.variant]) return SV.slam[s.variant](s, d);   // biến thể Short (#885); không có s.variant = kiểu cũ
    if (s.bg) { const m = IM(s.bg), im = el("img", "abs " + toneCls("dim"), null, d); im.src = m.src; const k = Math.max(1080 / m.w, 1920 / m.h);
      Object.assign(im.style, { width: px(m.w * k), height: px(m.h * k), left: px(540 - m.w * k / 2), top: px(960 - m.h * k / 2) });
      tl.fromTo(im, { scale: 1.12 }, { scale: 1.0, duration: s.t1 - s.t0, ease: "none", immediateRender: false }, s.t0); }
    const lines = s.text.split("\n"), fs = fsz(lines.reduce((a, b) => (a.length > b.length ? a : b)), 170, 960, 0.8);
    const sl = el("div", "slam", lines.map(esc).join("<br/>"), d); Object.assign(sl.style, { fontSize: px(fs), top: px(820 - fs * lines.length / 2), lineHeight: 1.02, color: s.white ? "#fff" : "" });
    if (s.fx && s.fx !== "punch" && SLAM[s.fx]) SLAM[s.fx](sl, s);
    else tl.fromTo(sl, { opacity: 0, scale: 1.6 }, { opacity: 1, scale: 1, duration: 0.18, ease: "power4.in", immediateRender: false }, s.at - 0.13);
    if (s.sub) { const sb = el("div", "dsub mono", esc(s.sub), d); sb.style.top = px(840 + fs * lines.length / 2 + 30); sb.style.fontSize = px(fsz(s.sub, 30, 980, 0.84)); tl.to(sb, { opacity: 1, duration: 0.3 }, s.at + 0.3); }
    tl.to("#stage", { x: 12, duration: 0.03, yoyo: true, repeat: 5 }, s.at + 0.05);
  };

  /* ---------- chart: biểu đồ cột / đường (kênh CK "Biểu Đồ Biết Nói"; style ở theme-ck.css) ----------
     kind "bars": bars[{label, v, text, c, at, ghost?, gapAt?, gapText?}] mọc từ đường 0 (âm thì mọc xuống);
       ghost = khung đứt nét tới giá trị cũ, phần hụt tô đỏ lúc gapAt (vd. sức mua 100 -> 95,7).
     kind "line": points[{x?, v, at, tag?, pos?, c?}] vẽ dần từng đoạn tới mốc điểm sau (lên = xanh, xuống = đỏ);
       tag = nhãn cạnh điểm (pos "t"/"b"/"l"/"r"), ticks[{x, label}] = nhãn trục ngang. x theo thời gian thật, không giãn đều.
     Chung: title, unit, grid[] (vạch ngang + số), ref{v, label, at, below?}, badge{text, at, c, y}, note (dòng nguồn).
     Trục dọc tính từ 0 cho cột (không phóng đại chênh lệch); đường thì vừa khít dữ liệu, có grid ghi số.
     sfx: bar.at -> thud nhẹ + tick; point.at -> blip; badge.at -> thud; gapAt -> scratch */
  const nfmt = (v) => String(v).replace(".", ",");
  B.chart = (s, d) => {
    if (s.variant && SV.chart[s.variant]) return SV.chart[s.variant](s, d);   // biến thể Short đợt 2 (#885); không có s.variant = kiểu cũ
    const line = s.kind === "line", MIMC = TH.cls === "theme-mim", X0 = s.left || 150, X1 = s.right || 940, Y0 = s.top || (MIMC ? 470 : 560), Y1 = s.bottom || (MIMC ? 1300 : 1150), H = Y1 - Y0;   // MIM (21/10/2026): biểu đồ dùng cả khung -- số liệu chính to, cột cao; CK giữ nguyên
    const vals = line ? s.points.map((p) => p.v) : s.bars.flatMap((b) => [b.v, b.ghost ?? b.v]);
    if (s.ref) vals.push(s.ref.v);
    let lo = Math.min(...vals), hi = Math.max(...vals);
    if (!line) { lo = Math.min(0, lo); hi = Math.max(0, hi); }
    const span = hi - lo || 1, vmin = s.min ?? (line ? lo - span * 0.15 : lo), vmax = s.max ?? hi + span * (line ? 0.2 : 0.16);
    const Y = (v) => Y1 - ((v - vmin) / (vmax - vmin)) * H;
    tl.fromTo(d, { scale: 1.0 }, { scale: 1.03, transformOrigin: "50% 45%", duration: Math.max(0.3, s.t1 - s.t0), ease: "none", immediateRender: false }, s.t0);
    if (s.title) { const t = el("div", "chtitle", esc(s.title), d); t.style.fontSize = px(fsz(s.title, 60, 960, 0.72)); t.style.top = px(s.titleY || Y0 - 210);
      tl.fromTo(t, { opacity: 0, y: 24 }, { opacity: 1, y: 0, duration: 0.3, ease: "power3.out", immediateRender: false }, s.t0 + 0.02); }
    if (s.unit) { const u = el("div", "chunit mono", esc(s.unit), d); u.style.fontSize = px(fsz(s.unit, 28, 1000, 0.82)); u.style.top = px(s.titleY ? s.titleY + 84 : Y0 - 122); tl.to(u, { opacity: 1, duration: 0.3 }, s.t0 + 0.15); }
    const svg = sv("svg", { class: "layer", viewBox: "0 0 1080 1920" }, d);
    (s.grid || []).forEach((g) => { const y = Y(g), gl = sv("line", { x1: X0, y1: y, x2: X1, y2: y, class: "chgrid", opacity: 0 }, svg);
      const t = sv("text", { x: X0 - 16, y: y + 9, class: "chgl", "text-anchor": "end", opacity: 0 }, svg); t.textContent = nfmt(g);
      tl.fromTo([gl, t], { opacity: 0 }, { opacity: 1, duration: 0.3, immediateRender: false }, s.t0 + 0.1); });
    const yb = line ? Y1 : Y(0), axis = sv("line", { x1: X0 - 24, y1: yb, x2: X1 + 24, y2: yb, class: "chaxis" }, svg);
    draw(axis, s.t0 + 0.05, 0.35);
    if (line) {
      const P = s.points, xs = P.map((p, k) => p.x ?? k), xa = Math.min(...xs), xb = Math.max(...xs);
      const X = (x) => X0 + ((x - xa) / ((xb - xa) || 1)) * (X1 - X0);
      (s.ticks || []).forEach((q) => { const t = sv("text", { x: X(q.x), y: Y1 + 52, class: "chtick", "text-anchor": "middle", opacity: 0 }, svg); t.textContent = q.label;
        tl.fromTo(t, { opacity: 0 }, { opacity: 1, duration: 0.3, immediateRender: false }, s.t0 + 0.2); });
      for (let k = 0; k < P.length - 1; k++) {
        const a = P[k], b = P[k + 1], col = ccol(b.c || (b.v >= a.v ? "up" : "down"));
        const seg = sv("line", { x1: X(xs[k]), y1: Y(a.v), x2: X(xs[k + 1]), y2: Y(b.v), stroke: col, "stroke-width": 11, "stroke-linecap": "round", class: "chseg" }, svg);
        const dd = Math.max(0.25, Math.min(0.9, b.at - a.at - 0.05));
        draw(seg, b.at - dd, dd, "power1.inOut");          // đường chạm điểm sau ĐÚNG lúc nó được đọc
      }
      P.forEach((p, k) => { const x = X(xs[k]), y = Y(p.v), g = sv("g", { opacity: 0 }, svg);
        sv("circle", { cx: x, cy: y, r: 30, fill: "var(--red)", opacity: 0.22 }, g); sv("circle", { cx: x, cy: y, r: 14, fill: "#fff", stroke: "var(--red)", "stroke-width": 6 }, g);
        tl.fromTo(g, { opacity: 0 }, { opacity: 1, duration: 0.2, immediateRender: false }, Math.max(s.t0, (k ? p.at : P[0].at) - 0.05));
        if (p.tag) { const pos = p.pos || "t", t = sv("text", { x: pos === "l" ? x - 40 : pos === "r" ? x + 40 : x, y: pos === "b" ? y + 78 : pos === "t" ? y - 46 : y + 14,
            class: "chtag", "text-anchor": pos === "l" ? "end" : pos === "r" ? "start" : "middle", opacity: 0 }, svg); t.textContent = p.tag;
          if (p.c) t.style.fill = ccol(p.c);
          tl.fromTo(t, { opacity: 0, y: 14 }, { opacity: 1, y: 0, duration: 0.3, ease: "power3.out", immediateRender: false }, p.at + 0.1); } });
    } else {
      const n = s.bars.length, gap = n > 3 ? 36 : 80, bw = Math.min(260, (X1 - X0 - gap * (n - 1)) / n), L0 = (X0 + X1) / 2 - (n * bw + (n - 1) * gap) / 2, y0 = Y(0);
      s.bars.forEach((b, k) => {
        const x = L0 + k * (bw + gap), up = b.v >= 0, top = up ? Y(b.v) : y0, h = Math.max(6, Math.abs(Y(b.v) - y0)), col = ccol(b.c || (up ? "up" : "down"));
        if (b.ghost != null) { const gt = Y(b.ghost), gh = el("div", "chghost", null, d); Object.assign(gh.style, { left: px(x), width: px(bw), top: px(gt), height: px(y0 - gt) });
          tl.fromTo(gh, { opacity: 0 }, { opacity: 1, duration: 0.3, immediateRender: false }, b.at - 0.2);
          if (b.gapAt != null) { const gp = el("div", "chgap", null, d); Object.assign(gp.style, { left: px(x), width: px(bw), top: px(gt), height: px(Math.max(6, Y(b.v) - gt)) });
            tl.fromTo(gp, { opacity: 0, scaleY: 0 }, { opacity: 1, scaleY: 1, transformOrigin: "50% 100%", duration: 0.35, ease: "power3.out", immediateRender: false }, b.gapAt);
            if (b.gapText) { const gh2 = Y(b.v) - gt, gx = el("div", "chgapt", esc(b.gapText), d);   // chữ giữa phần hụt; phần hụt mỏng -> ngay trên khung
              Object.assign(gx.style, { left: px(x - gap / 2), width: px(bw + gap), top: px(gh2 > 70 ? gt + gh2 / 2 - 26 : gt - 64) });
              tl.fromTo(gx, { opacity: 0, scale: 1.3 }, { opacity: 1, scale: 1, duration: 0.25, ease: "power3.out", immediateRender: false }, b.gapAt + 0.15); } } }
        const bar = el("div", "chbar", null, d);
        Object.assign(bar.style, { left: px(x), width: px(bw), top: px(top), height: px(h), transformOrigin: up ? "50% 100%" : "50% 0%",
          background: `linear-gradient(180deg, ${col} 0%, color-mix(in srgb, ${col} 55%, #050912) 100%)`, boxShadow: `0 0 50px color-mix(in srgb, ${col} 35%, transparent)` });
        tl.fromTo(bar, { scaleY: 0 }, { scaleY: 1, duration: 0.6, ease: "power3.out", immediateRender: false }, b.at - 0.1);
        if (b.text) { const v = el("div", "chval", esc(b.text), d); v.style.fontSize = px(fsz(b.text, MIMC ? 170 : 76, bw + gap - 10, 0.6));
          // cột có khung "ghost": số nằm TRONG cột (phía trên là phần hụt + chữ hụt)
          Object.assign(v.style, { left: px(x - gap / 2), width: px(bw + gap), top: px(b.ghost != null ? top + 22 : up ? top - (MIMC ? 190 : 96) : top + h + 14), color: b.ghost != null ? "#fff" : col });
          tl.fromTo(v, { opacity: 0, y: 20 }, { opacity: 1, y: 0, duration: 0.3, ease: "power3.out", immediateRender: false }, b.at + 0.3); }
        if (b.label) { const lb = el("div", "chlbl", esc(b.label).replace(/\n/g, "<br/>"), d);
          Object.assign(lb.style, { left: px(x - gap / 2 + 4), width: px(bw + gap - 8), top: px(up ? y0 + 22 : y0 - 22 - 44 * (b.label.split("\n").length)) });
          tl.fromTo(lb, { opacity: 0 }, { opacity: 1, duration: 0.25, immediateRender: false }, b.at - 0.15); }
      });
    }
    if (s.ref) { const top2 = sv("svg", { class: "layer", viewBox: "0 0 1080 1920" }, d);   // trên các cột (cột là div vẽ sau svg nền)
      const y = Y(s.ref.v), rl = sv("line", { x1: X0 - 10, y1: y, x2: X1 + 10, y2: y, class: "chref" }, top2); draw(rl, s.ref.at, 0.5, "power1.inOut");
      if (s.ref.label) { const t = sv("text", { x: X0 - 10, y: s.ref.below ? y + 44 : y - 18, class: "chreft", "text-anchor": "start", opacity: 0 }, top2); t.textContent = s.ref.label;
        tl.fromTo(t, { opacity: 0 }, { opacity: 1, duration: 0.3, immediateRender: false }, s.ref.at + 0.3); } }
    if (s.badge) { const bg = el("div", "chbadge", esc(s.badge.text), d); bg.style.fontSize = px(fsz(s.badge.text, 92, 960, 0.76)); bg.style.top = px(s.badge.y || 1310);
      if (s.badge.c) bg.style.color = ccol(s.badge.c);
      tl.fromTo(bg, { opacity: 0, scale: 1.5 }, { opacity: 1, scale: 1, duration: 0.2, ease: "power4.in", immediateRender: false }, s.badge.at - 0.12); }
    if (s.note) { const nt = el("div", "chnote mono", esc(s.note), d); nt.style.top = px(s.noteY || 1428); tl.to(nt, { opacity: 1, duration: 0.3 }, s.t0 + 0.4); }
  };

  /* ---------- board: bảng trắng vẽ tay (12/10/2026: Short phải phối chữ / hình / biểu đồ / sơ đồ) ----------
     nodes[{text, x, y, at, shape? "box"|"circle"|"none", c? "acc", cross?: mốc gạch chéo}] -- x, y là tâm, tỉ lệ 0..1 trên bảng;
     arrows[{from, to, at, label?}] -- chỉ số node; nét vẽ dần ĐÚNG lúc at. title, note (dòng nguồn dưới bảng).
     Nét run tay tất định (rnd có hạt). sfx: node.at -> scratch; arrow.at -> whoosh; cross -> scratch */
  B.board = (s, d) => {
    const BS = LK.board || "paper", INK = { paper: "#1f2937", chalk: "#f4f1e8", blueprint: "#bfe9ff", lined: "#1e3a8a", glass: "#e8f7ff" }[BS] || "#1f2937";
    const CW = BS === "blueprint" ? 0.63 : BS === "glass" ? 0.6 : 0.5;   // bề rộng chữ theo phông của kiểu bảng
    const W = 940, H = s.h || 880, X0 = 70, Y0 = s.top || 450;
    const bd = el("div", "board bd-" + BS, null, d); Object.assign(bd.style, { left: px(X0), top: px(Y0), width: px(W), height: px(H) });
    tl.fromTo(bd, { opacity: 0, y: 90, rotation: 2.5 }, { opacity: 1, y: 0, rotation: -0.8, duration: 0.45, ease: "power3.out", immediateRender: false }, s.t0);
    tl.to(bd, { scale: 1.03, duration: Math.max(0.3, s.t1 - s.t0 - 0.45), ease: "none" }, s.t0 + 0.45);
    if (s.title) { const t = el("div", "bdt", esc(s.title), bd); t.style.fontSize = px(fsz(s.title, 76, W - 100, CW)); t.style.color = INK; t.style.borderBottomColor = INK; }
    const svg = sv("svg", { class: "bdsvg", viewBox: `0 0 ${W} ${H}`, width: W, height: H }, bd);
    const j = (a) => (rnd() - 0.5) * a, col = (q) => (q.c === "acc" ? "var(--red)" : q.c ? ccol(q.c) : INK);
    const N = (s.nodes || []).map((q) => { const fs = Math.min(q.size || 68, fsz(q.text, q.size || 68, (q.w || 640) - 40, CW)), w = Math.max(150, [...q.text].length * fs * CW + 64), h = fs + 54;
      return { q, fs, w, h, cx: q.x * W, cy: q.y * H }; });
    N.forEach((n) => { const { q, fs, w, h, cx, cy } = n, x = cx - w / 2, y = cy - h / 2, c = col(q), shape = q.shape || "box";
      if (shape === "box") { const p = sv("path", { d: `M${x + j(8)} ${y + j(8)} L${x + w + j(10)} ${y + j(10)} L${x + w + j(10)} ${y + h + j(8)} L${x + j(10)} ${y + h + j(10)} L${x + j(6)} ${y - 6 + j(6)}`,
        stroke: c, "stroke-width": 6, fill: "none", "stroke-linecap": "round", "stroke-linejoin": "round" }, svg); draw(p, q.at - 0.12, 0.42); }
      else if (shape === "circle") { const rx = w / 2 + 8, ry = h / 2 + 10; const p = sv("path", { d: `M${cx + rx} ${cy + j(6)} C${cx + rx} ${cy - ry * 1.25} ${cx - rx} ${cy - ry * 1.2} ${cx - rx} ${cy + j(6)} C${cx - rx} ${cy + ry * 1.25} ${cx + rx + 10} ${cy + ry * 1.15} ${cx + rx - 6} ${cy - 12}`,
        stroke: c, "stroke-width": 6, fill: "none", "stroke-linecap": "round" }, svg); draw(p, q.at - 0.12, 0.42); }
      const t = el("div", "bdn", esc(q.text), bd); Object.assign(t.style, { left: px(x), top: px(y), width: px(w), height: px(h), lineHeight: px(h), fontSize: px(fs), color: c });
      tl.fromTo(t, { opacity: 0, scale: 0.86 }, { opacity: 1, scale: 1, duration: 0.22, ease: "back.out(2)", immediateRender: false }, q.at);
      if (q.cross != null) { [[x + 14, y + 10, x + w - 14, y + h - 10], [x + w - 14, y + 10, x + 14, y + h - 10]].forEach((v, k) => {
        const ln = sv("path", { d: `M${v[0]} ${v[1]} L${v[2] + j(8)} ${v[3] + j(8)}`, stroke: "var(--red)", "stroke-width": 9, fill: "none", "stroke-linecap": "round" }, svg); draw(ln, q.cross + k * 0.14, 0.16, "power2.in"); }); } });
    (s.arrows || []).forEach((a) => { const A = N[a.from], Bn = N[a.to]; if (!A || !Bn) throw new Error("board: arrow trỏ tới node không có");
      const dx = Bn.cx - A.cx, dy = Bn.cy - A.cy, L = Math.hypot(dx, dy) || 1, ux = dx / L, uy = dy / L;
      const edge = (n, sx, sy) => Math.min(Math.abs(sx) > 0.001 ? (n.w / 2 + 16) / Math.abs(sx) : 1e9, Math.abs(sy) > 0.001 ? (n.h / 2 + 16) / Math.abs(sy) : 1e9);
      const x1 = A.cx + ux * edge(A, ux, uy), y1 = A.cy + uy * edge(A, ux, uy), x2 = Bn.cx - ux * edge(Bn, ux, uy), y2 = Bn.cy - uy * edge(Bn, ux, uy);
      const bend = (a.bend ?? 0.12) * L, mx = (x1 + x2) / 2 - uy * bend, my = (y1 + y2) / 2 + ux * bend, c = a.c === "acc" ? "var(--red)" : INK;
      const p = sv("path", { d: `M${x1} ${y1} Q${mx} ${my} ${x2} ${y2}`, stroke: c, "stroke-width": 6, fill: "none", "stroke-linecap": "round" }, svg); draw(p, a.at - 0.05, 0.35);
      const tx = x2 - mx, ty = y2 - my, tL = Math.hypot(tx, ty) || 1, hx = tx / tL, hy = tL ? ty / tL : 0;
      [0.5, -0.5].forEach((r) => { const cs = Math.cos(r), sn = Math.sin(r), bx = -(hx * cs - hy * sn), by = -(hx * sn + hy * cs);
        const hd = sv("path", { d: `M${x2} ${y2} L${x2 + bx * 34} ${y2 + by * 34}`, stroke: c, "stroke-width": 6, fill: "none", "stroke-linecap": "round" }, svg); draw(hd, a.at + 0.28, 0.12); });
      if (a.label) { const lb = el("div", "bdl", esc(a.label), bd); const off = Math.abs(bend) < 1 ? -250 : 34;   // mũi tên thẳng: nhãn đứng hẳn sang một bên, không đè lên nét
        Object.assign(lb.style, { left: px(mx - 200 - uy * off), top: px(my - 30 + ux * off), width: px(400), color: c });
        tl.fromTo(lb, { opacity: 0 }, { opacity: 1, duration: 0.25, immediateRender: false }, a.at + 0.2); } });
    if (s.note) { const nt = el("div", "bdnote mono", esc(s.note), d); nt.style.top = px(Y0 + H + 26); tl.to(nt, { opacity: 1, duration: 0.3 }, s.t0 + 0.4); }
  };

  /* ---------- cards3d: 2–3 thẻ kính lật trong không gian 3D (so sánh A / B) ----------
     cards[{k, v, sub?, at, c? "acc"|"up"|"down"|mã màu}] xếp dọc; mỗi thẻ lật lên đúng lúc at rồi nghiêng trôi chậm. title, note.
     sfx: card.at -> whoosh(-0.15) + thud */
  B.cards3d = (s, d) => {
    if (s.variant && SV.cards3d[s.variant]) return SV.cards3d[s.variant](s, d);   // biến thể Short đợt 2 (#885); không có s.variant = kiểu cũ
    const n = s.cards.length, Hc = n <= 2 ? 370 : 280, gap = 46, tot = n * Hc + (n - 1) * gap, top = Math.max(430, 900 - tot / 2);
    if (s.title) { const t = el("div", "c3t", esc(s.title), d); t.style.fontSize = px(fsz(s.title, 60, 940, /[MW]/.test(s.title) ? 0.7 : 0.64)); t.style.top = px(top - 130);
      tl.fromTo(t, { opacity: 0, y: 24 }, { opacity: 1, y: 0, duration: 0.3, ease: "power3.out", immediateRender: false }, s.t0 + 0.02); }
    s.cards.forEach((c, k) => { const col = c.c === "acc" ? "var(--red)" : c.c ? ccol(c.c) : "#fff", dir = k % 2 ? 1 : -1;
      const CS = LK.cards || "glass";
      const e = el("div", "c3 c3-" + CS, `<div class="c3k">${esc(c.k)}</div><div class="c3v">${esc(c.v)}</div>${c.sub ? `<div class="c3s">${esc(c.sub)}</div>` : ""}`, d);
      Object.assign(e.style, { top: px(top + k * (Hc + gap)), height: px(Hc), borderColor: col });
      const v = e.querySelector(".c3v"); v.style.color = col; v.style.fontSize = px(fsz(c.v, n <= 2 ? 170 : 130, 700, /[MW]/.test(c.v) ? 0.72 : 0.66));
      if (CS === "solid") { e.style.background = c.c ? col : "#e2e8f0"; v.style.color = "#06121a"; }
      else if (CS === "index") { v.style.color = c.c ? col : "#111827"; gsap.set(e, { rotation: dir * 1.6 }); }
      else if (CS === "gradient") { e.style.background = `linear-gradient(135deg, color-mix(in srgb, ${col} 82%, #000) 0%, color-mix(in srgb, ${col} 30%, #0b1220) 100%)`; v.style.color = "#fff"; }
      gsap.set(e, { transformPerspective: 1300, transformOrigin: "50% 100%" });
      tl.fromTo(e, { opacity: 0, rotationX: -92, rotationY: 0, y: 110 }, { opacity: 1, rotationX: 0, rotationY: 11 * dir, y: 0, duration: 0.55, ease: "back.out(1.3)", immediateRender: false }, c.at - 0.15);
      tl.to(e, { rotationY: -7 * dir, rotationX: 3, duration: Math.max(0.4, s.t1 - c.at - 0.4), ease: "sine.inOut" }, c.at + 0.4); });
    if (s.note) { const nt = el("div", "bdnote mono", esc(s.note), d); nt.style.top = px(top + tot + 34); tl.to(nt, { opacity: 1, duration: 0.3 }, s.t0 + 0.4); }
  };

  /* ---------- table: bảng tra tự dò (khuôn "bảng dừng hình", CK lô 4, chủ kênh duyệt 20/10/2026) ----------
     Người xem dừng hình để tìm ô của mình: hàng = chìa khoá thứ nhất, cột = chìa khoá thứ hai.
     title, rowHead (nhãn cột đầu), colHead (nhãn trên hàng tiêu đề), cols[], rows[{k, sub?, v[], at?}],
     hl[{r?, c?, at, until?}] (r+c = một ô, chỉ r = cả hàng, chỉ c = cả cột; phần còn lại mờ tới hl kế tiếp; hết hl thì mọi ô sáng lại để khung cuối dò được),
     foot (dòng mời dừng hình -- chỉ chữ trên màn, không đọc), note (dòng nhỏ: ví dụ / cách làm tròn).
     Vùng an toàn: x 40–940 (nút Shorts bên phải), y 230–1440 (phụ đề từ 1478).
     sfx: row.at -> key x2; hl.at -> thud + blip */
  B.table = (s, d) => {
    const X0 = 40, W = 900, LW = 236, nc = s.cols.length, CW = (W - LW) / nc, nr = s.rows.length;
    const RH = Math.min(140, Math.floor(820 / nr)), Y0 = 300, HY = Y0 + 70, RY = HY + 96;
    const tb = el("div", "tbl", null, d);
    if (s.title) { const t = el("div", "tbt", esc(s.title), tb); t.style.fontSize = px(fsz(s.title, 54, W, 0.7)); t.style.top = px(Y0 - 66); }
    if (s.colHead) { const ch = el("div", "tbch mono", esc(s.colHead), tb); Object.assign(ch.style, { left: px(X0 + LW), width: px(W - LW), top: px(Y0 + 12) }); }
    const hdr = el("div", "tbh", null, tb); Object.assign(hdr.style, { left: px(X0), width: px(W), top: px(HY), height: px(82) });
    const rh = el("div", "tbrh mono", esc(s.rowHead || ""), hdr); rh.style.width = px(LW); rh.style.fontSize = px(fsz(s.rowHead || "", 24, LW - 30, 0.66));
    const colEl = s.cols.map((c) => { const e = el("div", "tbc", esc(c), hdr); e.style.width = px(CW); e.style.fontSize = px(fsz(c, 46, CW - 16, 0.62)); return e; });
    const cells = [], rowEl = [];
    s.rows.forEach((r, i) => {
      const re = el("div", "tbr" + (i % 2 ? " odd" : ""), null, tb); Object.assign(re.style, { left: px(X0), width: px(W), top: px(RY + i * RH), height: px(RH - 8) });
      const k = el("div", "tbk", `<b>${esc(r.k)}</b>${r.sub ? `<small class="mono">${esc(r.sub)}</small>` : ""}`, re); k.style.width = px(LW);
      k.querySelector("b").style.fontSize = px(fsz(r.k, Math.min(58, RH * 0.42), LW - 30, 0.6));
      cells.push(r.v.map((v) => { const c = el("div", "tbv", esc(v), re); c.style.width = px(CW); c.style.fontSize = px(fsz(String(v), Math.min(84, RH * 0.62), CW - 20, 0.6)); return c; }));
      rowEl.push(k);
      const at = r.at ?? s.t0 + 0.25 + i * 0.08;
      tl.fromTo(re, { opacity: 0, x: -40 }, { opacity: 1, x: 0, duration: 0.28, ease: "power3.out", immediateRender: false }, at - 0.05);
    });
    if (s.foot) { const f = el("div", "tbf", esc(s.foot), tb); f.style.fontSize = px(fsz(s.foot, 42, W, 0.6)); f.style.top = px(RY + nr * RH + 14);
      tl.fromTo(f, { opacity: 0, y: 20 }, { opacity: 1, y: 0, duration: 0.3, immediateRender: false }, s.footAt ?? s.t0 + 1.2); }
    if (s.note) { const n = el("div", "tbn mono", esc(s.note), tb); n.style.top = px(RY + nr * RH + 70); tl.to(n, { opacity: 1, duration: 0.3 }, s.t0 + 1.2); }
    tl.fromTo([hdr, ...(s.title ? [tb.querySelector(".tbt")] : []), ...(s.colHead ? [tb.querySelector(".tbch")] : [])],
      { opacity: 0, y: -24 }, { opacity: 1, y: 0, duration: 0.3, ease: "power3.out", immediateRender: false }, s.t0 + 0.05);
    // Làm sáng bằng tween màu (tua tới đâu cũng đúng trạng thái), không đổi class giữa timeline.
    const ACC = (getComputedStyle(stage).getPropertyValue("--red") || "#fbbf24").trim(), INK = "#f1f5f9";
    // hl có cả r và c = một ô; chỉ r = cả hàng (dẫn mắt "tìm hàng của bạn"); chỉ c = cả cột.
    const all = cells.flat(), hl = s.hl || [];
    hl.forEach((h, j) => { const end = j + 1 < hl.length ? hl[j + 1].at : (h.until ?? s.t1 - 0.5);
      const hasR = h.r != null, hasC = h.c != null;
      const on = hasR && hasC ? [cells[h.r][h.c]] : hasR ? cells[h.r] : cells.map((row) => row[h.c]);
      const lab = [...(hasR ? [rowEl[h.r]] : []), ...(hasC ? [colEl[h.c]] : [])];
      tl.to(all.filter((x) => !on.includes(x)), { opacity: 0.28, duration: 0.18 }, h.at);
      tl.to(on, { opacity: 1, duration: 0.12 }, h.at);
      tl.to(lab, { color: ACC, duration: 0.12 }, h.at);
      tl.to(lab, { color: INK, duration: 0.2 }, end);
      if (on.length === 1) { const cell = on[0];
        tl.to(cell, { backgroundColor: ACC, color: "#0a1426", duration: 0.12 }, h.at);
        tl.fromTo(cell, { scale: 1 }, { scale: 1.16, duration: 0.22, ease: "back.out(2)", immediateRender: false }, h.at);
        tl.to(cell, { scale: 1, backgroundColor: "rgba(0,0,0,0)", color: INK, duration: 0.2 }, end); }
      else tl.fromTo(on, { scale: 1 }, { scale: 1.08, duration: 0.18, yoyo: true, repeat: 1, ease: "power2.out", immediateRender: false }, h.at);
      if (j + 1 === hl.length) tl.to(all, { opacity: 1, duration: 0.3 }, end); });
  };

  /* ---------- ucard: thẻ giao diện nổi trên sàn lưới (theme "gridcard", GH #727; style ở theme-gridcard.css) ----------
     {hue: blue|red|green|orange, step?: "01", icon?, head?, pill?, headAt?, top?, cards: [card]}
     card.kind: "window" (title, rows[{n?,t,v?,st?: hot|bad|ok,at}]) | "chips" (title?, cols?, items[{t,sub?,st?,at}])
                | "stat" (title?, big, unit?, sub?, eg?, bigAt?, subAt?) | "cta" (k, t, btn)
     Có step: nhãn BƯỚC + số khổng lồ mờ + tiêu đề 2 dòng (dòng 2 = viên thuốc đỏ). Không step: head/pill nằm dưới thẻ.
     Mọi `at` đã quy ra giây (build.py). sfx: mỗi hàng/ô hiện = tick (không bắt buộc). */
  B.ucard = (s, d) => {
    // tween vào; mốc <= 0,15 s (cảnh mở) -> hiện sẵn từ khung 0 (thumbnail phải có hình)
    const pop = (n, from, to, t, dur, ease) => { if (t <= 0.15) { gsap.set(n, { ...to }); tl.set(n, { ...to }, 0); }   /* set ngay, không chờ timeline: khung n=0 phải đủ hình */ else tl.fromTo(n, from, { ...to, duration: dur, ease, immediateRender: false }, t); };
    const hue = s.hue || "blue", t0 = s.t0, step = !!s.step;
    el("div", "gctop " + hue, null, d); el("div", "gcglow " + hue, null, d);
    let y = s.top ?? (step ? 250 : 270);
    if (step) { const nm = el("div", "gcnum", esc(s.step), d); nm.style.top = px(s.numTop ?? 150);
      pop(nm, { opacity: 0, scale: 1.15 }, { opacity: 1, scale: 1 }, t0, 0.5, "power2.out"); }
    if (s.icon) { const ic = el("div", "gcicon " + hue, esc(s.icon), d); ic.style.top = px(y); y += 320;
      pop(ic, { opacity: 0, scale: 0.7 }, { opacity: 1, scale: 1 }, t0, 0.4, "back.out(1.6)"); }
    (s.cards || []).forEach((c) => {
      const kind = c.kind || "window", at0 = c.at ?? t0;
      const card = el("div", "gcwin", null, d); card.style.top = px(y);
      if (c.title !== undefined || kind === "window") el("div", "gcbar", `<i></i><i></i><i></i><b>${esc(c.title || "")}</b>`, card);
      const stagger = [];
      let h = 76;
      if (kind === "window") {
        const rows = el("div", "gcrows", null, card);
        (c.rows || []).forEach((r) => { const e = el("div", "gcrow" + (r.st ? " " + r.st : ""), `${r.n != null ? `<span class="n">${esc(r.n)}</span>` : ""}<span class="t">${esc(r.t)}</span>${r.v != null ? `<span class="v">${esc(r.v)}</span>` : ""}`, rows);
          e.querySelector(".t").style.fontSize = px(fsz(r.t, 38, r.v != null ? 440 : 640, 0.58)); stagger.push([e, r.at ?? at0 + 0.2]); });
        h += 26 + (c.rows || []).length * 112 + 34;
      } else if (kind === "chips") {
        const cols = c.cols || 7, n = (c.items || []).length, rows = Math.ceil(n / cols), g = el("div", "gcchips", null, card);
        g.style.gridTemplateColumns = `repeat(${cols}, 1fr)`;
        c.items.forEach((it) => { const e = el("div", "gcchip" + (it.st ? " " + it.st : ""), `${esc(it.t)}${it.sub ? `<small>${esc(it.sub)}</small>` : ""}`, g); stagger.push([e, it.at ?? at0 + 0.2]); });
        h += 28 + rows * 128 + 34;
      } else if (kind === "stat") {
        const g = el("div", "gcstat", null, card), big = el("div", "gbig", `${esc(c.big)}${c.unit ? `<small>${esc(c.unit)}</small>` : ""}`, g);
        big.style.fontSize = px(fsz(String(c.big), 190, 700, 0.7)); stagger.push([big, c.bigAt ?? at0 + 0.2]); h += 34 + 190 + 14;
        if (c.sub) { const e = el("div", "gsub", esc(c.sub), g); stagger.push([e, c.subAt ?? at0 + 0.6]); h += 52; }
        if (c.eg) { const e = el("div", "geg", esc(c.eg), g); stagger.push([e, c.egAt ?? at0 + 0.2]); h += 76; }
        h += 34;
      } else if (kind === "cta") {
        card.className = "gccta"; card.innerHTML = "";
        el("div", "k", esc(c.k || ""), card); el("div", "t", esc(c.t || ""), card); if (c.btn) el("div", "b", esc(c.btn), card);
        h = 520;
      }
      if (kind !== "cta") card.style.height = px(h);
      gsap.set(card, { transformPerspective: 1300, transformOrigin: "50% 100%" });
      pop(card, { opacity: 0, y: 70, rotationX: -22 }, { opacity: 1, y: 0, rotationX: 0 }, at0 - 0.1, 0.5, "power3.out");
      tl.to(card, { y: -14, rotationX: 2, duration: Math.max(0.6, s.t1 - at0 - 0.6), ease: "sine.inOut" }, at0 + 0.45);
      stagger.forEach(([e, t]) => pop(e, { opacity: 0, y: 26, scale: 0.94 }, { opacity: 1, y: 0, scale: 1 }, t, 0.28, "back.out(1.5)"));
      y += h + 60;
    });
    if (step) {
      const lb = el("div", "gcstep", `<span>BƯỚC ${esc(s.step)}</span>`, d); lb.style.top = px(s.labelTop ?? 720);
      pop(lb, { opacity: 0, y: 20 }, { opacity: 1, y: 0 }, t0 + 0.05, 0.3);
    }
    if (s.head) {
      const tt = el("div", "gcttl", `<div class="l1">${esc(s.head)}</div>${s.pill ? `<div class="l2">${esc(s.pill)}</div>` : ""}`, d);
      tt.style.top = px(step ? (s.titleTop ?? 800) : Math.max(y, 780));
      tt.querySelector(".l1").style.fontSize = px(fsz(s.head, 108, 980, 0.56));
      if (s.pill) tt.querySelector(".l2").style.fontSize = px(fsz(s.pill, 104, 920, 0.56));
      pop(tt, { opacity: 0, y: 30 }, { opacity: 1, y: 0 }, s.headAt ?? t0 + 0.12, 0.35, "power3.out");
      if (s.pill) pop(tt.querySelector(".l2"), { scale: 0.7 }, { scale: 1 }, s.headAt ?? t0 + 0.12, 0.3, "back.out(2)");
    }
  };

  /* ---------- 3 cảnh tuỳ chọn #733 — CHỈ chạy khi spec ghi đúng type (escape | glass | zoom); không nằm trong gợi ý/bộ chọn nào ----------
     escape: ảnh trong khung + PNG cắt rời (spec.cuts) cùng toạ độ; chủ thể bật ra khỏi khung (push) và đè lên viền.
       {img, cut sẵn ở spec.cuts[img], focus?, anchor?, frame?{x,y,w,h}, push?{s,x,y,r}, pushAt?, head?, headAt?, tone?}
     glass: tấm kính mờ (backdrop-filter) chứa một câu trên nền ảnh bg / clip. {text, bg?|clip, k?, by?, y?, textAt?}
     zoom: cảnh ảnh kết bằng cú lao xuyên ảnh vào cảnh kế (cảnh kế bung từ lớn về 1). {img, focus?, dive?, to?, over?}
     sfx: escape pushAt -> whoosh; zoom lúc lao -> whoosh; glass at -> không có */
  const fxWords = (ln) => { let on = false; return ln.split(/\s+/).filter(Boolean).map((w) => { const o = on, k = (w.match(/\*/g) || []).length; if (k % 2) on = !on; const x = esc(w.replace(/\*/g, "")); return (o || k) ? "<b>" + x + "</b>" : x; }); };   // *từ nhấn*: nhấn theo từng từ (không để thẻ b vắt qua nhiều span)
  const fxRich = (t) => esc(t).replace(/\*(.+?)\*/g, "<b>$1</b>");
  const fxDiveOver = (s) => (s.type === "zoom" ? (s.over ?? (0.4 * (s.dive ?? 0.8) + 0.05)) : 0);   // cảnh zoom còn hiện thêm phần chồng sang cảnh kế
  const fxCover = (m, w, h, fo) => { const k = Math.max(w / m.w, h / m.h), iw = m.w * k, ih = m.h * k;
    return { iw, ih, il: Math.min(0, Math.max(w - iw, w / 2 - fo[0] * iw)), it: Math.min(0, Math.max(h - ih, h / 2 - fo[1] * ih)) }; };
  B.escape = (s, d) => {
    const m = IM(s.img); if (!m.cut) throw new Error("escape: ảnh " + s.img + " chưa có PNG cắt rời (spec.cuts)");
    const fr = Object.assign({ x: 150, y: 300, w: 780, h: 960 }, s.frame || {}), BD = s.border ?? 18, hw = fr.w - 2 * BD, hh = fr.h - 2 * BD;
    const fo = s.focus || [0.5, 0.5], an = s.anchor || [0.5, 0.9], g = fxCover(m, hw, hh, fo);
    const frame = el("div", "fxe-frame", null, d); Object.assign(frame.style, { left: px(fr.x), top: px(fr.y), width: px(fr.w), height: px(fr.h), borderWidth: px(BD) });
    const hole = el("div", "fxe-hole", null, frame);
    const bg = s.bg ? IM(s.bg) : m, bgc = s.bg ? fxCover(bg, hw, hh, s.bgFocus || [0.5, 0.5]) : g;
    const pic = el("img", toneCls(s.tone || "color"), null, hole); pic.src = bg.src; Object.assign(pic.style, { left: px(bgc.il), top: px(bgc.it), width: px(bgc.iw), height: px(bgc.ih) });
    const dim = el("div", "fxe-dim", null, hole);
    // lớp cắt rời: đúng toạ độ ảnh trong khung; ban đầu bị cắt theo lỗ khung (không lộ ra ngoài), lúc push mở hết
    const cut = el("div", "fxe-cut", null, d); Object.assign(cut.style, { left: px(fr.x + BD + g.il), top: px(fr.y + BD + g.it), width: px(g.iw), height: px(g.ih), transformOrigin: `${an[0] * g.iw}px ${an[1] * g.ih}px` });
    const ci = el("img", null, null, cut); ci.src = m.cut; Object.assign(ci.style, { width: px(g.iw), height: px(g.ih) });
    const clip0 = `inset(${-g.it}px ${g.iw + g.il - hw}px ${g.ih + g.it - hh}px ${-g.il}px)`, clip1 = "inset(-900px -900px -900px -900px)";
    tl.set(cut, { clipPath: clip0 }, 0);
    const P = Object.assign({ s: 1.32, x: 0, y: 0, r: -3 }, s.push || {}), ta = s.pushAt ?? s.t0 + 0.7, dur = Math.max(0.3, s.t1 - s.t0);
    if (s.t0 > 0.05) tl.fromTo(frame, { y: 90, opacity: 0, rotation: 3 }, { y: 0, opacity: 1, rotation: 0, duration: 0.4, ease: "power3.out", immediateRender: false }, s.t0);
    else tl.fromTo(frame, { scale: 1.05 }, { scale: 1, duration: 0.6, ease: "power2.out", immediateRender: false }, 0);
    tl.to(cut, { clipPath: clip1, duration: 0.01 }, ta - 0.01);
    tl.fromTo(cut, { scale: 1, x: 0, y: 0, rotation: 0, filter: "drop-shadow(0px 0px 0px rgba(0,0,0,0))" },
      { scale: P.s, x: P.x, y: P.y, rotation: P.r, filter: "drop-shadow(0px 44px 46px rgba(0,0,0,.72))", duration: 0.6, ease: "back.out(1.7)", immediateRender: false }, ta);
    tl.fromTo(cut, { scale: P.s, y: P.y }, { scale: P.s * 1.04, y: P.y - 14, duration: Math.max(0.4, s.t1 - ta - 0.6), ease: "sine.inOut", immediateRender: false }, ta + 0.6);
    tl.to(dim, { opacity: 0.5, duration: 0.5, ease: "power2.out" }, ta);
    tl.to(frame, { scale: 0.975, duration: 0.18, yoyo: true, repeat: 1, ease: "power2.out" }, ta);
    flash(ta, 0.18);
    if (s.head) { const lines = String(s.head).split("\n").filter(Boolean), fs = fsz(lines.reduce((a, b) => (a.length > b.length ? a : b)), 92, 960, 0.66), ht = fr.y + fr.h + 40;
      lines.forEach((ln, li) => { const hl = el("div", "fxe-head", null, d); hl.style.top = px(ht + li * fs * 1.1);
        ln.split(" ").forEach((w, wi) => { const e = el("span", "hw", esc(w), hl); e.style.fontSize = px(fs); tl.fromTo(e, { opacity: 0, y: 30 }, { opacity: 1, y: 0, duration: 0.3, ease: "power3.out", immediateRender: false }, (s.headAt ?? ta + 0.2) + li * 0.2 + wi * 0.07); }); }); }
    credit(d, s.credit, 1400, s.t0 + 0.3);
  };
  B.glass = (s, d) => {
    if (s.bg) { const m = IM(s.bg), g = fxCover(m, 1080, 1920, s.focus || [0.5, 0.5]), pic = el("img", "abs " + toneCls(s.tone || "color"), null, d); pic.src = m.src;
      Object.assign(pic.style, { left: px(g.il), top: px(g.it), width: px(g.iw), height: px(g.ih) });
      tl.fromTo(pic, { scale: 1.0 }, { scale: 1.1, duration: Math.max(0.3, s.t1 - s.t0 + 0.3), ease: "none", immediateRender: false }, s.t0);
      const vl = el("div", "vveil", null, d); vl.style.background = `rgba(4,8,16,${s.veil ?? 0.28})`; }
    const lines = String(s.text).split("\n").filter(Boolean), fs = fsz(lines.reduce((a, b) => (a.replace(/\*/g, "").length > b.replace(/\*/g, "").length ? a : b)).replace(/\*/g, ""), s.size || 88, 800, 0.56);
    const panel = el("div", "fxg", null, d); panel.style.top = px(s.y ?? 600);
    el("div", "fxg-edge", null, panel); const sh = el("div", "fxg-shine", null, panel);
    if (s.k) el("div", "fxg-k mono", esc(s.k), panel);
    const tx = el("div", "fxg-t", null, panel); tx.style.fontSize = px(fs);
    const wordEls = []; lines.forEach((ln, li) => { const row = el("div", null, null, tx);
      fxWords(ln).forEach((w) => { wordEls.push(el("span", "gw", w, row)); }); });
    if (s.by) el("div", "fxg-by mono", esc(s.by), panel);
    const pa = s.panelAt ?? s.t0 + 0.25, ta = s.textAt ?? pa + 0.35;
    tl.set(panel, { opacity: 0 }, 0);
    tl.fromTo(panel, { opacity: 0, y: 80, scale: 0.94, "--bl": "0px" }, { opacity: 1, y: 0, scale: 1, "--bl": "30px", duration: 0.55, ease: "power3.out", immediateRender: false }, pa);
    tl.fromTo(sh, { xPercent: -140 }, { xPercent: 260, duration: 1.2, ease: "power2.inOut", immediateRender: false }, pa + 0.3);
    wordEls.forEach((w, i) => tl.fromTo(w, { opacity: 0, y: 16 }, { opacity: 1, y: 0, duration: 0.28, ease: "power2.out", immediateRender: false }, ta + i * 0.08));
    tl.fromTo(panel, { y: 0 }, { y: -18, duration: Math.max(0.3, s.t1 - pa - 0.6), ease: "sine.inOut", immediateRender: false }, pa + 0.6);
    credit(d, s.credit, 1400, s.t0 + 0.3);
  };
  B.zoom = (s, d) => {
    const m = IM(s.img), fo = s.focus || [0.5, 0.45], g = fxCover(m, 1080, 1920, fo), dv = s.dive ?? 0.8, tD = s.t1 - dv * 0.6;
    const area = el("div", "abs", null, d); Object.assign(area.style, { left: 0, top: 0, width: px(1080), height: px(1920), overflow: "hidden" }); d.style.zIndex = 5;
    const holder = el("div", "phw", null, area); Object.assign(holder.style, { left: 0, top: 0, width: px(1080), height: px(1920), transformOrigin: `${g.il + fo[0] * g.iw}px ${g.it + fo[1] * g.ih}px` });
    const im = el("img", toneCls(s.tone || "color"), null, holder); im.src = m.src; Object.assign(im.style, { left: px(g.il), top: px(g.it), width: px(g.iw), height: px(g.ih) });
    if (s.veil) { const vl = el("div", "vveil", null, area); vl.style.background = `rgba(4,8,16,${s.veil})`; }
    tl.fromTo(holder, { scale: 1.0 }, { scale: 1.1, duration: Math.max(0.2, tD - s.t0), ease: "none", immediateRender: false }, s.t0);
    tl.fromTo(holder, { scale: 1.1, filter: "blur(0px)" }, { scale: s.to ?? 9, filter: "blur(9px)", duration: dv, ease: "power3.in", immediateRender: false }, tD);
    tl.to(area, { opacity: 0, duration: dv * 0.5, ease: "power1.in" }, tD + dv * 0.5);
    credit(d, s.credit, 1400, s.t0 + 0.3);
  };

  /* ---------- biến thể hiển thị Short (#885 đợt 1): s.variant ----------
     Cùng dữ liệu với bản cũ; kiểu cũ là mặc định (không có s.variant -> B.<type> chạy y hệt, không đổi byte). Khung dọc 1080x1920,
     nội dung nằm trong y 200..1440 (kicker ở trên, phụ đề từ y 1478). Màu theo --red/--paper/--ink; mọi chuyển động trên tl, không random/Date.
     counter: stack (chữ số rơi xếp chồng) | ring (vòng tiến trình) | odometer (đồng hồ cây số lăn)
     date   : tearcal (xé lịch) | postmark (dấu bưu điện) | typed (gõ máy chữ)
     slam   : glitch/slice/zoom/outline (fx có sẵn của beat.js) | ink (con dấu) | banner (băng rôn chéo)
     kinetic: wordstack (chữ xếp dần nửa dưới) | ticker (thanh chữ trượt) | karaoke (một dòng tô màu theo lời) */
  const SV = { counter: {}, date: {}, slam: {}, kinetic: {} };
  const paperDark = () => { const pr = el("div", null, null, stage); pr.style.color = "var(--paper)"; const m = getComputedStyle(pr).color.match(/\d+(\.\d+)?/g) || [239, 228, 203]; stage.removeChild(pr);
    return (0.2126 * m[0] + 0.7152 * m[1] + 0.0722 * m[2]) / 255 < 0.45; };   // theme tối (MIM/CK) đổi --paper thành nền tối: mực dấu không được nhân (multiply) lên nền tối
  const inkOf = () => (paperDark() ? "var(--red)" : "color-mix(in srgb, var(--red) 62%, #000)"), blendOf = () => (paperDark() ? "normal" : "multiply");
  const sabs = (cls, html, parent, css) => { const e = el("div", cls, html, parent); e.style.position = "absolute"; if (css) Object.assign(e.style, css); return e; };
  const onRedS = () => { const h = (getComputedStyle(document.documentElement).getPropertyValue("--red") || "#e2402d").trim(), n = parseInt(h.slice(1), 16);
    return /^#[0-9a-f]{6}$/i.test(h) && (0.2126 * (n >> 16 & 255) + 0.7152 * (n >> 8 & 255) + 0.0722 * (n & 255)) / 255 > 0.62 ? "#1b1714" : "#fff"; };
  const svBg = (s, d, k = 0.55) => { if (!s.bg) return; const m = IM(s.bg), im = el("img", "abs " + toneCls("dim"), null, d); im.src = m.src; const z = Math.max(1080 / m.w, 1920 / m.h);
    Object.assign(im.style, { width: px(m.w * z), height: px(m.h * z), left: px(540 - m.w * z / 2), top: px(960 - m.h * z / 2), opacity: k });
    tl.fromTo(im, { scale: 1.1 }, { scale: 1.0, duration: s.t1 - s.t0, ease: "none", immediateRender: false }, s.t0); };
  const svFmt = (s) => { const dp = s.dec ?? Math.max(...[s.to, s.from || 0].map((n) => (String(n).split(".")[1] || "").length));
    return (n) => { const [a, b] = Number(n).toFixed(dp).split("."); return (s.year ? a : a.replace(/\B(?=(\d{3})+(?!\d))/g, ".")) + (b ? "," + b : ""); }; };
  const svPre = (s) => { const p = s.prefix || ""; return /\p{L}$/u.test(p) ? p + " " : p; };
  const svCapt = (s, d, y) => {   // nhãn + dòng phụ của counter (giống bản cũ, đặt theo y)
    if (s.label) { const lb = sabs("countlbl", esc(s.label), d, { top: px(y), fontSize: px(fsz(s.label, 52, 980, 0.9)), opacity: 0 });
      tl.fromTo(lb, { opacity: 0, scale: 1.25 }, { opacity: 1, scale: 1, duration: 0.4, ease: "power3.out", immediateRender: false }, s.labelAt ?? s.until - 0.1); }
    if (s.sub) { const sb = sabs("countsub mono", esc(s.sub.text), d, { top: px(y + 90), fontSize: px(fsz(s.sub.text, 30, 980, 0.86)), opacity: 0 }); tl.to(sb, { opacity: 1, duration: 0.3 }, s.sub.at); } };

  // counter (a) stack: từng chữ số rơi từ trên xuống, nảy rồi xếp thành hàng (số dài tách hai hàng ở dấu chấm nghìn)
  const svInl = (s) => (s.suffix || "").trim().length <= 2;   // hậu tố ngắn ("+", "%", "x") đi liền số; dài (" LẠNG VÀNG") thành dòng đơn vị riêng
  SV.counter.stack = (s, d) => { const f = svFmt(s), str = svPre(s) + f(s.to) + (svInl(s) ? (s.suffix || "").trim() : ""), cs = [...str], n = cs.length;
    const wOf = (ch) => (/[.,]/.test(ch) ? 0.34 : /\d/.test(ch) ? 0.7 : 0.62), fz = Math.min(330, Math.floor(980 / cs.reduce((a, ch) => a + wOf(ch), 0))), rh = Math.round(fz * 1.22), top = Math.round(700 - rh / 2), rows = [cs];   // một dòng, co cỡ theo số chữ số
    const sz = svInl(s) ? "" : (s.suffix || ""), span = Math.max(0.3, s.until - s.at); let k = 0;
    rows.forEach((r, ri) => { const row = sabs("", "", d, { left: "0", right: "0", top: px(top + ri * rh), height: px(rh), display: "flex", justifyContent: "center" });
      r.forEach((ch) => { const sep = !/\d/.test(ch), w = fz * wOf(ch), tile = el("div", null, esc(ch), row);
        Object.assign(tile.style, { width: px(w), height: px(rh), lineHeight: px(rh), textAlign: "center", fontFamily: "'Playfair Display',serif", fontWeight: 900, fontSize: px(fz), color: sep ? "var(--red)" : "#fff", opacity: 0, textShadow: "0 18px 40px rgba(0,0,0,.7)" });
        const t = s.at + span * (k / Math.max(1, n - 1)) * 0.85; k++;
        if (opening(s)) { tile.style.opacity = 1; return; }
        tl.set(tile, { opacity: 1 }, t); tl.fromTo(tile, { y: -820 }, { y: 0, duration: 0.55, ease: "bounce.out", immediateRender: false }, t); }); });
    if (sz) { const u = sabs("countlbl", esc(sz.trim()), d, { top: px(top + rows.length * rh + 6), fontSize: px(fsz(sz, 84, 980, 0.8)), opacity: opening(s) ? 1 : 0 }); if (!opening(s)) tl.fromTo(u, { opacity: 0, y: 30 }, { opacity: 1, y: 0, duration: 0.3, immediateRender: false }, s.until - 0.1); }
    svCapt(s, d, top + rows.length * rh + (sz ? 110 : 30)); };

  // counter (b) ring: vòng tròn tiến trình, số đếm ở giữa; % thì vòng điền đúng tỉ lệ, còn lại điền đầy
  SV.counter.ring = (s, d) => { const f = svFmt(s), str = svPre(s) + f(s.to) + (s.suffix || ""), R = 370, SW = 54, C0 = 2 * Math.PI * R, frac = /%/.test(s.suffix || "") && s.to <= 100 ? s.to / 100 : 1;
    const holder = sabs("", "", d, { left: "90px", top: "250px", width: "900px", height: "900px" });
    const g = sv("svg", { width: 900, height: 900, viewBox: "0 0 900 900", style: "position:absolute;left:0;top:0;transform:rotate(-90deg)" }, holder);
    sv("circle", { cx: 450, cy: 450, r: R, fill: "none", stroke: "rgba(255,255,255,.12)", "stroke-width": SW }, g);
    const arc = sv("circle", { cx: 450, cy: 450, r: R, fill: "none", stroke: "var(--red)", "stroke-width": SW, "stroke-linecap": "round", "stroke-dasharray": C0, "stroke-dashoffset": C0 }, g);
    const fs = Math.min(230, fsz(str, 230, 560, /[MWmw]/.test(str) ? 0.74 : 0.66)), ct = sabs("count", esc(svPre(s) + f(opening(s) ? s.to : s.from || 0) + (s.suffix || "")), holder, { left: "0", right: "0", top: px(450 - fs * 0.5), fontSize: px(fs) });
    tl.fromTo(holder, { opacity: 0, scale: 0.9 }, { opacity: 1, scale: 1, duration: 0.35, ease: "power3.out", immediateRender: false }, s.t0 + 0.05);
    const o = { p: 0 };
    if (opening(s)) arc.setAttribute("stroke-dashoffset", C0 * (1 - frac));
    else tl.to(o, { p: 1, duration: Math.max(0.2, s.until - s.at), ease: "power2.out", onUpdate: () => { ct.textContent = svPre(s) + f((s.from || 0) + (s.to - (s.from || 0)) * o.p) + (s.suffix || ""); arc.setAttribute("stroke-dashoffset", C0 * (1 - frac * o.p)); } }, s.at);
    svCapt(s, d, 1210); };

  // counter (c) odometer: mỗi chữ số là một cuộn 0-9 lăn dừng ở số đúng, lần lượt từ trái sang phải
  SV.counter.odometer = (s, d) => { const f = svFmt(s), cs = [...f(s.to) + (svInl(s) ? (s.suffix || "").trim() : "")], n = cs.length, dig = cs.filter((c) => /\d/.test(c)).length, sepN = n - dig, fz = Math.min(250, Math.floor(1000 / (dig * 0.78 + sepN * 0.62))), cw = Math.round(fz * 0.78), ch = Math.round(fz * 1.28);
    const wrap = sabs("", "", d, { left: "0", right: "0", top: px(720 - ch / 2), height: px(ch), display: "flex", justifyContent: "center", alignItems: "center", gap: px(Math.round(fz * 0.05)) });
    const pre = svPre(s).trim(); let k = 0; const span = Math.max(0.3, s.until - s.at);
    if (pre) el("div", null, esc(pre), wrap).style.cssText = `font-weight:900;font-size:${Math.round(fz * 0.4)}px;color:var(--red);margin-right:10px`;
    cs.forEach((c) => { if (!/\d/.test(c)) { const e = el("div", null, esc(c), wrap); e.style.cssText = `font-family:'Playfair Display',serif;font-weight:900;font-size:${Math.round(fz * 0.7)}px;color:var(--red);width:${Math.round(fz * (/[.,]/.test(c) ? 0.3 : 0.62))}px;text-align:center;align-self:flex-end;line-height:${ch}px`; return; }
      const win = el("div", null, null, wrap); win.style.cssText = `position:relative;width:${cw}px;height:${ch}px;overflow:hidden;border-radius:14px;background:linear-gradient(180deg,#0b0908 0%,#2a241f 50%,#0b0908 100%);box-shadow:0 0 0 3px rgba(255,255,255,.14), 0 24px 60px rgba(0,0,0,.6)`;
      const reel = el("div", null, null, win), fin = +c, seq = []; for (let j = 0; j < 9; j++) seq.push((fin + 1 + j * 3) % 10); seq.push(fin);
      seq.forEach((v) => { const e = el("div", null, String(v), reel); e.style.cssText = `height:${ch}px;line-height:${ch}px;text-align:center;font-family:'Playfair Display',serif;font-weight:900;font-size:${fz}px;color:#f4f1ea`; });
      el("div", null, null, win).style.cssText = `position:absolute;left:0;right:0;top:50%;height:3px;background:rgba(0,0,0,.65)`;
      const t = s.at + span * 0.55 * (k / Math.max(1, dig)); k++;
      if (opening(s)) gsap.set(reel, { y: -9 * ch });
      else tl.fromTo(reel, { y: 0 }, { y: -9 * ch, duration: Math.max(0.3, s.until - t), ease: "power3.out", immediateRender: false }, t); });
    if (s.suffix && !svInl(s)) { const u = sabs("countlbl", esc(s.suffix.trim()), d, { top: px(720 + ch / 2 + 40), fontSize: px(fsz(s.suffix, 96, 980, 0.8)), opacity: opening(s) ? 1 : 0 }); if (!opening(s)) tl.fromTo(u, { opacity: 0, y: 30 }, { opacity: 1, y: 0, duration: 0.3, immediateRender: false }, s.until - 0.1); }
    svCapt(s, d, 720 + ch / 2 + (s.suffix && !svInl(s) ? 190 : 60)); };

  // ----- date: dùng chung -----
  const dtP = (s) => { const out = []; let gi = -1, prev = false;
    [...s.date].forEach((ch) => { if (/\d/.test(ch)) { if (!prev) gi++; prev = true; const l = out[out.length - 1]; if (l && l.dig && l.g === gi) l.txt += ch; else out.push({ txt: ch, g: gi, dig: true }); }
      else { prev = false; out.push({ txt: ch, g: -1, dig: false }); } });
    const ga = (g) => s.groupAt[Math.min(g, s.groupAt.length - 1)];
    out.forEach((p, i) => { if (p.dig) { p.t = ga(p.g); return; }
      let j = i - 1; while (j >= 0 && !out[j].dig) j--; if (j < 0) { j = i + 1; while (j < out.length && !out[j].dig) j++; }
      p.t = j >= 0 && j < out.length ? ga(out[j].g) : ga(0); });
    return out; };
  const dtDayS = (s, d, top) => { if (!s.day) return; const dy = sabs("mono", null, d, { left: "0", right: "0", top: px(top), textAlign: "center", color: "var(--paper)", letterSpacing: ".3em", whiteSpace: "nowrap", fontSize: px(Math.min(40, Math.floor(1000 / ([...s.day].length * 0.95)))) });
    [...s.day].forEach((ch, k) => { const sp = el("span", null, ch === " " ? "&nbsp;" : esc(ch), dy); sp.style.opacity = 0; tl.set(sp, { opacity: 1 }, s.dayAt + k * 0.045); }); };
  const dtBg = (s, d) => { if (!s.bg) return; svBg(s, d, 0.5); };
  const dtTail = (s, d, ySub, yStamp) => {
    if (s.sub) { const sb = sabs("dsub mono", esc(s.sub.text), d, { top: px(ySub), fontSize: px(fsz(s.sub.text, 30, 980, 0.84)) }); tl.to(sb, { opacity: 1, duration: 0.3 }, s.sub.at); }
    if (s.stamp) { const st = el("div", "stamp", esc(s.stamp.text), d); st.style.fontSize = px(fsz(s.stamp.text, 100, 800, 0.72)); st.style.left = px(540 - Math.min(400, fsz(s.stamp.text, 100, 800, 0.72) * 0.36 * [...s.stamp.text].length) - 40); st.style.top = px(yStamp); stamp(st, s.stamp.at, -9); } };

  // date (a) tearcal: mỗi nhóm số là một xấp lịch, các trang cũ bị xé bay đi, trang cuối là ngày đúng; các xấp xếp hàng/xuống dòng giữa khung
  SV.date.tearcal = (s, d) => { dtBg(s, d); dtDayS(s, d, 250);
    const parts = dtP(s), M = opening(s) ? 0 : 3, dig = parts.filter((p) => p.dig), maxL = Math.max(...dig.map((p) => p.txt.length)), fz = Math.min(200, Math.floor((900 - 56) / (maxL * 0.62))), ph = Math.round(fz * 1.1 + 76);
    const row = sabs("", "", d, { left: "40px", right: "40px", top: "290px", height: "900px", display: "flex", flexWrap: "wrap", justifyContent: "center", alignContent: "center", alignItems: "center", gap: "30px 22px" });
    parts.forEach((p) => {
      if (!p.dig) { const e = el("div", null, /\s/.test(p.txt) ? "" : esc(p.txt), row); e.style.cssText = `font-family:'Playfair Display',serif;font-weight:900;font-size:${Math.round(fz * (/\p{L}/u.test(p.txt) ? 0.26 : 0.4))}px;color:var(--red);opacity:0;white-space:nowrap`;
        if (/\s/.test(p.txt)) { e.style.display = "none"; return; } if (opening(s)) { e.style.opacity = 1; return; } tl.set(e, { opacity: 1 }, Math.max(s.t0 + 0.02, p.t - 0.6)); return; }
      const L = p.txt.length, v = parseInt(p.txt, 10), pw = Math.round(L * fz * 0.62 + 56), up = v - M >= 1, pad = el("div", null, null, row); pad.style.cssText = `position:relative;width:${pw}px;height:${ph}px;opacity:0`;
      [10, 5].forEach((o) => sabs("", "", pad, { left: px(o * 0.6), top: px(o), width: px(pw), height: px(ph), borderRadius: "12px", background: o === 10 ? "#cfc4ab" : "#ddd2b9", boxShadow: "0 18px 36px rgba(0,0,0,.45)" }));
      const pgs = [];
      for (let j = M; j >= 0; j--) { const val = j === M ? v : (up ? v - (M - j) : v + (M - j)), txt = String(val).padStart(L, "0").slice(-L);
        const pg = sabs("", "", pad, { left: "0", top: "0", width: px(pw), height: px(ph), borderRadius: "12px", background: "var(--paper)", overflow: "hidden", boxShadow: "0 4px 14px rgba(0,0,0,.35)", transformOrigin: "50% 0%" });
        sabs("", "", pg, { left: "0", right: "0", top: "0", height: "52px", background: "var(--red)" });
        [0.22, 0.78].forEach((fx) => sabs("", "", pg, { left: px(pw * fx - 9), top: "15px", width: "18px", height: "18px", borderRadius: "50%", background: "rgba(0,0,0,.4)" }));
        sabs("", esc(txt), pg, { left: "0", right: "0", top: "52px", height: px(ph - 52), lineHeight: px(ph - 52) , textAlign: "center", fontFamily: "'Playfair Display',serif", fontWeight: 900, fontSize: px(fz), color: "var(--ink)" });
        pgs[j] = pg; }
      const tA = Math.max(s.t0 + 0.02, p.t - 0.72), dt = Math.max(0.08, (p.t - 0.12 - (tA + 0.2)) / M);
      if (opening(s)) pad.style.opacity = 1;
      else tl.fromTo(pad, { opacity: 0, y: 40 }, { opacity: 1, y: 0, duration: 0.25, ease: "power3.out", immediateRender: false }, tA);
      for (let j = 0; j < M; j++) { tl.set(pgs[j], { transformPerspective: 1400, transformOrigin: "50% 0%" }, 0);
        tl.to(pgs[j], { rotationX: -105, y: -30, rotation: (j % 2 ? 5 : -5), opacity: 0, duration: 0.28, ease: "power2.in" }, tA + 0.2 + j * dt); }
      tl.fromTo(pgs[M], { y: 0 }, { y: 5, duration: 0.08, yoyo: true, repeat: 1, ease: "power1.out", immediateRender: false }, p.t); });
    dtTail(s, d, 1160, 1200); };

  // date (b) postmark: tờ giấy dọc có tem, dấu bưu điện hai vòng đóng xuống (mực đỏ), ngày hiện theo nhóm số, vạch huỷ tem lượn sóng
  SV.date.postmark = (s, d) => { dtBg(s, d); dtDayS(s, d, 250);
    const parts = dtP(s), txt = parts.map((p) => p.txt).join(""), PL = 70, PT = 300, PW = 940, PH = 860, R = 310, cx = 540, cy = PT + 440;
    const paper = sabs("", "", d, { left: px(PL), top: px(PT), width: px(PW), height: px(PH), background: "var(--paper)", borderRadius: "6px", boxShadow: "0 40px 90px rgba(0,0,0,.7)", transform: "rotate(-1.2deg)", opacity: 0 });
    for (let i = 0; i < 3; i++) sabs("", "", paper, { left: "56px", width: "420px", top: px(56 + i * 20), height: "7px", background: "rgba(27,23,20,.12)" });
    sabs("", "", paper, { left: px(PW - 230), top: "44px", width: "160px", height: "190px", border: "4px dashed rgba(27,23,20,.4)", background: "rgba(27,23,20,.05)" });
    const host = sabs("", "", d, { left: px(cx - R), top: px(cy - R), width: px(2 * R), height: px(2 * R), opacity: 0, mixBlendMode: blendOf(), transform: "rotate(-9deg)" });
    const sg = sv("svg", { width: 2 * R, height: 2 * R, viewBox: `0 0 ${2 * R} ${2 * R}`, style: "position:absolute;left:0;top:0" }, host);
    sv("circle", { cx: R, cy: R, r: R - 8, fill: "none", stroke: "var(--red)", "stroke-width": 11 }, sg); sv("circle", { cx: R, cy: R, r: R - 48, fill: "none", stroke: "var(--red)", "stroke-width": 4 }, sg);
    const lastDig = parts.map((p) => p.dig).lastIndexOf(true), two = [...txt].length > 8 && lastDig > 0, cut = two ? lastDig : parts.length, rl = (a, z) => parts.slice(a, z).reduce((n, p) => n + [...p.txt].length, 0);
    const fz = Math.min(120, Math.floor(430 / (Math.max(4, rl(0, cut), rl(cut, parts.length)) * 0.62))), ry = Math.round(fz * (two ? 1.16 : 0.7));
    [-1, 1].forEach((sd) => sv("line", { x1: R - 215, y1: R + sd * ry, x2: R + 215, y2: R + sd * ry, stroke: "var(--red)", "stroke-width": 4 }, sg));
    for (let i = -2; i <= 2; i++) sv("circle", { cx: R + i * 38, cy: R - ry - 52, r: 8, fill: "var(--red)" }, sg);
    const tx = sabs("", "", host, { left: "0", right: "0", top: px(R - fz * (two ? 1.15 : 0.62)), textAlign: "center", fontFamily: "'JetBrains Mono',monospace", fontWeight: 800, fontSize: px(fz), lineHeight: "1.2", color: "var(--red)", whiteSpace: "nowrap" });
    parts.forEach((p, pi) => { if (two && pi === cut) el("br", null, null, tx); const e = el("span", null, /\s/.test(p.txt) ? "&nbsp;" : esc(p.txt), tx); e.style.display = "inline-block"; e.style.opacity = 0; tl.set(e, { opacity: 1 }, p.t);
      if (p.dig) tl.fromTo(e, { scale: 1.25 }, { scale: 1, duration: 0.14, ease: "power2.out", immediateRender: false }, p.t); });
    const wv = sv("svg", { class: "layer", viewBox: "0 0 1080 1920" }, d);
    for (let i = 0; i < 4; i++) { const y = PT + 120 + i * 44, x0 = cx + 120, x1 = PL + PW - 24, n = 6, dx = (x1 - x0) / n; let dd = `M${x0} ${y}`; for (let k = 0; k < n; k++) dd += ` q${dx / 4} ${k % 2 ? 20 : -20} ${dx / 2} 0 t${dx / 2} 0`;
      draw(sv("path", { d: dd, fill: "none", stroke: "var(--ink)", "stroke-width": 6, "stroke-linecap": "round", opacity: 0.7 }, wv), s.groupAt[0] + 0.05, 0.35, "power1.out"); }
    const t0 = s.groupAt[0] - 0.05;
    tl.fromTo(paper, { opacity: 0, y: 50 }, { opacity: 1, y: 0, duration: 0.4, ease: "power3.out", immediateRender: false }, Math.max(s.t0 + 0.02, t0 - 0.5));
    tl.fromTo(host, { opacity: 0, scale: 1.55 }, { opacity: 0.93, scale: 1, duration: 0.18, ease: "power4.in", immediateRender: false }, t0);
    tl.fromTo(host, { y: 0 }, { y: 4, duration: 0.07, yoyo: true, repeat: 1, immediateRender: false }, t0 + 0.18);
    dtTail(s, d, 1370, 1200); };

  // date (c) typed: dòng ngày gõ máy chữ trên tờ hồ sơ dọc (ngày dài tách hai dòng), con trỏ chạy theo, gạch chân đỏ khi xong
  SV.date.typed = (s, d) => { dtBg(s, d); dtDayS(s, d, 330);
    const parts = dtP(s), chars = []; let last = -1e9;
    parts.forEach((p) => [...p.txt].forEach((ch, k) => { const t = p.dig ? p.t + k * 0.06 : Math.max(p.t, last + 0.06); last = Math.max(last, t); chars.push({ ch, t }); }));
    const n = chars.length; let cutI = n; if (n > 9) { let best = 1e9; chars.forEach((c, i) => { if (c.ch === " " && Math.abs(i - n / 2) < best) { best = Math.abs(i - n / 2); cutI = i; } }); }
    const rows = cutI < n ? [chars.slice(0, cutI), chars.slice(cutI + 1)] : [chars], mx = Math.max(...rows.map((r) => r.length)), SW = 940, SH = 760 + (rows.length - 1) * 60, SX = 70, SY = 400;
    const fz = Math.min(150, Math.floor((SW - 120) / (mx * 0.6))), cwd = fz * 0.6, lh = Math.round(fz * 1.3);
    const sheet = sabs("", "", d, { left: px(SX), top: px(SY), width: px(SW), height: px(SH), background: "var(--paper)", borderRadius: "4px", boxShadow: "0 40px 90px rgba(0,0,0,.7)", transform: "rotate(.8deg)", opacity: 0 });
    sabs("", "", sheet, { left: "0", top: "0", width: "12px", height: px(SH), background: "var(--red)", opacity: 0.85 });
    [[56, 520], [90, 340], [124, 430]].forEach(([y, w]) => sabs("", "", sheet, { left: "60px", top: px(y), width: px(w), height: "14px", background: "rgba(27,23,20,.16)" }));
    [[SH - 84, 640], [SH - 50, 300]].forEach(([y, w]) => sabs("", "", sheet, { left: "60px", top: px(y), width: px(w), height: "14px", background: "rgba(27,23,20,.16)" }));
    const y0 = Math.round(SH / 2 - rows.length * lh / 2 + 20), uls = [], order = [];
    rows.forEach((r, ri) => { const x0 = (SW - r.length * cwd) / 2, ty = y0 + ri * lh;
      r.forEach((c, i) => { const e = sabs("", c.ch === " " ? "&nbsp;" : esc(c.ch), sheet, { left: px(x0 + i * cwd), top: px(ty), width: px(cwd), textAlign: "center", fontFamily: "'JetBrains Mono',monospace", fontWeight: 700, fontSize: px(fz), lineHeight: "1.2", color: "var(--ink)", textShadow: "1px 1px 0 rgba(27,23,20,.28), 0 0 2px rgba(27,23,20,.4)", opacity: 0 });
        if (opening(s)) e.style.opacity = 1; else tl.set(e, { opacity: 1 }, c.t); order.push({ t: c.t, x: x0 + (i + 1) * cwd, y: ty }); });
      const ul = sabs("", "", sheet, { left: px(x0 - 10), width: px(r.length * cwd + 20), top: px(ty + fz * 1.15), height: "6px", background: "var(--red)", transformOrigin: "0 50%", transform: "scaleX(0)" }); uls.push(ul); });
    const caret = sabs("", "", sheet, { top: px(y0 + fz * 0.12), width: px(Math.max(6, cwd * 0.7)), height: px(fz * 0.95), background: "var(--ink)", opacity: 0 });
    order.sort((a, b) => a.t - b.t); const tEnd = order[order.length - 1].t;
    if (!opening(s)) { tl.set(caret, { opacity: 0.85, left: px(order[0].x - cwd), top: px(order[0].y + fz * 0.12) }, order[0].t - 0.1);
    order.forEach((o) => tl.set(caret, { left: px(o.x), top: px(o.y + fz * 0.12) }, o.t)); tl.set(caret, { opacity: 0 }, tEnd + 0.7); }
    tl.fromTo(sheet, { opacity: 0, y: 50 }, { opacity: 1, y: 0, duration: 0.4, ease: "power3.out", immediateRender: false }, Math.max(s.t0 + 0.02, order[0].t - 0.6));
    uls.forEach((u) => tl.to(u, { scaleX: 1, duration: 0.3, ease: "power2.out" }, tEnd + 0.1));
    dtTail(s, d, SY + SH + 50, SY + SH + 100); };

  // slam (a) glitch / slice / zoom / outline: bật các fx có sẵn của beat.js làm biến thể (cùng B.slam, chỉ đổi fx)
  ["glitch", "slice", "zoom", "outline"].forEach((fx) => { SV.slam[fx] = (s, d) => B.slam({ ...s, variant: null, fx }, d); });
  const slSubS = (s, d, y) => { if (s.sub) { const sb = sabs("dsub mono", esc(s.sub), d, { top: px(y), fontSize: px(fsz(s.sub, 30, 980, 0.84)) }); tl.to(sb, { opacity: 1, duration: 0.3 }, s.at + 0.3); } };
  // slam (b) ink: con dấu đỏ nét đôi đóng xuống tờ giấy, lún mực (chữ nhiều dòng thì xuống dòng)
  SV.slam.ink = (s, d) => { svBg(s, d, 0.45);
    const lines = s.text.split("\n"), fs = fsz(lines.reduce((a, b) => (a.length > b.length ? a : b)), 190, 760, 0.7), lh = Math.round(fs * 1.08), BH = lines.length * lh + 150, BY = Math.round(780 - BH / 2);
    const paper = sabs("", "", d, { left: "60px", right: "60px", top: px(BY - 90), height: px(BH + 180), background: "var(--paper)", borderRadius: "6px", boxShadow: "0 40px 90px rgba(0,0,0,.7)", transform: "rotate(1.4deg)", opacity: 0 });
    [0, 1, 2].forEach((k) => sabs("", "", paper, { left: "50px", width: px(300 + k * 120), top: px(34 + k * 22), height: "7px", background: "rgba(27,23,20,.13)" }));
    const box = sabs("", lines.map(esc).join("<br/>"), d, { left: "130px", right: "130px", top: px(BY), height: px(BH), boxSizing: "border-box", border: "14px solid " + inkOf(), outline: "4px solid " + inkOf(), outlineOffset: "10px", borderRadius: "10px", color: inkOf(), display: "flex", alignItems: "center", justifyContent: "center", textAlign: "center",
      fontWeight: 900, fontSize: px(fs), lineHeight: px(lh), letterSpacing: ".02em", mixBlendMode: blendOf(), opacity: 0, textShadow: "0 0 3px " + inkOf() });
    const hit = Math.max(s.at - 0.13, s.t0 + 0.3);
    tl.fromTo(paper, { opacity: 0, y: 70 }, { opacity: 1, y: 0, duration: 0.4, ease: "power3.out", immediateRender: false }, s.t0 + 0.04);
    tl.fromTo(box, { opacity: 0, scale: 2.3, rotation: -14 }, { opacity: 0.94, scale: 1, rotation: -6, duration: 0.18, ease: "power4.in", immediateRender: false }, hit);
    tl.fromTo(box, { y: 0 }, { y: 6, duration: 0.06, yoyo: true, repeat: 1, immediateRender: false }, hit + 0.18);
    tl.to("#stage", { x: 12, duration: 0.03, yoyo: true, repeat: 5 }, s.at + 0.05); slSubS(s, d, BY + BH + 150); };
    // slam (c) banner: băng rôn đỏ nghiêng quét ngang khung, chữ đập lên băng
  SV.slam.banner = (s, d) => { svBg(s, d, 0.5);
    const lines = s.text.split("\n"), fs = fsz(lines.reduce((a, b) => (a.length > b.length ? a : b)), 180, 900, 0.7), lh = Math.round(fs * 1.08), BH = lines.length * lh + 90, CY = 780;
    const grp = sabs("", "", d, { left: "-200px", width: "1480px", top: px(CY - BH / 2), height: px(BH), transform: "rotate(-7deg)", opacity: 0 });
    sabs("", "", grp, { left: "0", right: "0", top: "-16px", height: "10px", background: "var(--paper)", opacity: 0.8 }); sabs("", "", grp, { left: "0", right: "0", bottom: "-16px", height: "10px", background: "var(--paper)", opacity: 0.8 });
    sabs("", "", grp, { left: "0", right: "0", top: "0", bottom: "0", background: "var(--red)", boxShadow: "0 30px 80px rgba(0,0,0,.6)" });
    const tx = sabs("", lines.map(esc).join("<br/>"), d, { left: "0", right: "0", top: px(CY - lh * lines.length / 2), textAlign: "center", fontWeight: 900, fontSize: px(fs), lineHeight: px(lh), color: onRedS(), transform: "rotate(-7deg)", whiteSpace: "nowrap", opacity: 0, letterSpacing: "-.01em" });
    const hit = Math.max(s.at - 0.13, s.t0 + 0.3);
    tl.fromTo(grp, { opacity: 1, x: -1500 }, { opacity: 1, x: 0, duration: 0.3, ease: "power4.out", immediateRender: false }, Math.max(s.t0 + 0.04, hit - 0.35));
    tl.fromTo(tx, { opacity: 0, scale: 1.5 }, { opacity: 1, scale: 1, duration: 0.18, ease: "power4.in", immediateRender: false }, hit);
    tl.to("#stage", { x: 12, duration: 0.03, yoyo: true, repeat: 5 }, s.at + 0.05); slSubS(s, d, CY + BH / 2 + 180); };

  // ----- kinetic: dùng chung -----
  const kiSizes = (it, W, max, k = 0.8) => it.map((q) => Math.min(q.size || 1e4, fsz(q.text, q.sm ? Math.round(max * 0.45) : max, W, k)));
  const kiBg = (s, d) => { if (!s.bg) return; const m = IM(s.bg), im = el("img", "abs " + toneCls("dim"), null, d); im.src = m.src; const k = Math.max(1080 / m.w, 1920 / m.h);
    Object.assign(im.style, { width: px(m.w * k), height: px(m.h * k), left: px(540 - m.w * k / 2), top: px(960 - m.h * k / 2), opacity: 0.55 }); d.insertBefore(im, d.firstChild);
    tl.fromTo(im, { scale: 1.1 }, { scale: 1.0, duration: s.t1 - s.t0, ease: "none", immediateRender: false }, s.t0); };
  const kiCol = (q) => (q.c ? ccol(q.c) : q.acc ? "var(--red)" : q.sm ? "#e6dccb" : "#fff");
  // kinetic (a) wordstack: các dòng xếp dần từ dưới lên ở nửa dưới khung; nửa trên để trống cho clip / nền; dòng cũ mờ đi khi dòng mới tới
  SV.kinetic.wordstack = (s, d) => { kiBg(s, d); const it = s.items, sz = kiSizes(it, 940, 130), lh = (k) => Math.round(sz[k] * (it[k].sm ? 1.35 : 1.1)), total = sz.reduce((a, _, k) => a + lh(k), 0), bottom = 1360;
    let y = Math.max(760, bottom - total);
    it.forEach((q, k) => { const e = sabs("", esc(q.text), d, { left: "70px", right: "70px", top: px(y), textAlign: "left", fontWeight: 900, fontSize: px(sz[k]), lineHeight: px(lh(k)), color: kiCol(q), whiteSpace: "nowrap", opacity: 0, textShadow: "0 6px 30px rgba(0,0,0,.7)" });
      const t = Math.max(s.t0 + 0.05, q.at - 0.05); tl.fromTo(e, { opacity: 0, y: 70 }, { opacity: 1, y: 0, duration: 0.32, ease: "power3.out", immediateRender: false }, t);
      if (k + 1 < it.length) tl.to(e, { opacity: 0.7, duration: 0.3 }, Math.max(t + 0.35, it[k + 1].at - 0.05)); y += lh(k); });
    const bar = sabs("", "", d, { left: "40px", top: px(Math.max(760, bottom - total) + 8), width: "10px", height: px(Math.min(total, bottom - 760) - 16), background: "var(--red)", borderRadius: "5px", transformOrigin: "50% 0%" });
    tl.fromTo(bar, { scaleY: 0 }, { scaleY: 1, duration: 0.4, ease: "power3.out", immediateRender: false }, s.t0 + 0.05); };
  // kinetic (b) ticker: mỗi dòng là một thanh ngang trượt vào từ hai phía luân phiên, thanh nhấn tô đỏ
  SV.kinetic.ticker = (s, d) => { kiBg(s, d); const it = s.items, n = it.length, sz = kiSizes(it, 900, 110, 0.72), bh = it.map((q, k) => Math.round(sz[k] * 1.55)), gap = 22, total = bh.reduce((a, b) => a + b, 0) + gap * (n - 1);
    let y = Math.max(300, 840 - total / 2);
    it.forEach((q, k) => { const bar = sabs("", "", d, { left: "0", width: "1080px", top: px(y), height: px(bh[k]), opacity: 0 }), hot = q.acc || q.c;
      sabs("", "", bar, { left: "28px", right: "28px", top: "0", bottom: "0", background: hot ? (q.c ? ccol(q.c) : "var(--red)") : "rgba(8,6,5,.82)", borderLeft: "14px solid " + (hot ? "var(--paper)" : "var(--red)"), boxShadow: "0 14px 40px rgba(0,0,0,.5)" });
      sabs("", esc(q.text), bar, { left: "70px", right: "56px", top: "0", height: px(bh[k]), lineHeight: px(bh[k]), fontWeight: 900, fontSize: px(sz[k]), whiteSpace: "nowrap", textAlign: "left", color: hot ? onRedS() : "#fff" });
      tl.fromTo(bar, { opacity: 1, x: k % 2 ? 1200 : -1200 }, { opacity: 1, x: 0, duration: 0.34, ease: "power3.out", immediateRender: false }, Math.max(s.t0 + 0.05, q.at - 0.12)); y += bh[k] + gap; }); };
  // kinetic (c) karaoke: cả đoạn là một khối chữ lớn, mờ sẵn; từng cụm sáng lên (trắng, nhấn thì đỏ) đúng lúc được đọc
  SV.kinetic.karaoke = (s, d) => { kiBg(s, d); const it = s.items, N = it.reduce((a, q) => a + [...q.text].length + 1, 0), fz = Math.max(64, Math.min(150, Math.floor(Math.sqrt(900 * 760 / (N * 0.62 * 1.25))))), lh = Math.round(fz * 1.25);
    const box = sabs("", "", d, { left: "70px", right: "70px", top: "300px", height: "1100px", display: "flex", alignItems: "center" }), p = el("div", null, null, box);
    p.style.cssText = `width:100%;text-align:center;font-weight:900;font-size:${fz}px;line-height:${lh}px;color:#fff;text-shadow:0 6px 30px rgba(0,0,0,.7)`;
    it.forEach((q, k) => { const sp = el("span", null, esc(q.text), p); sp.style.cssText = `display:inline-block;opacity:.28;margin-right:.28em`; const lit = q.c ? ccol(q.c) : q.acc ? "var(--red)" : "#fff"; if (q.sm) sp.style.fontSize = px(Math.round(fz * 0.6));
      tl.set(sp, { opacity: 1, color: lit }, Math.max(s.t0 + 0.05, q.at - 0.02)); tl.fromTo(sp, { scale: 1 }, { scale: 1.06, duration: 0.1, yoyo: true, repeat: 1, ease: "power2.out", immediateRender: false }, Math.max(s.t0 + 0.05, q.at - 0.02)); });
    tl.fromTo(p, { opacity: 0, y: 30 }, { opacity: 1, y: 0, duration: 0.3, ease: "power3.out", immediateRender: false }, s.t0 + 0.04); };

  /* ---------- đợt 2 (#885): photo, chart, ledger, cards3d, timeline ----------
     photo   : polaroid (thẻ ảnh in nghiêng, chú thích dưới) | halfsplit (ảnh nửa trên, chữ nửa dưới) | stampcrop (cắt vào ảnh + vòng khoanh đỏ)
     chart   : race (thanh ngang xếp hạng) | lollipop (que + chấm) cho kind bars; area (đường có tô vùng) cho kind line
     ledger  : receipt (hoá đơn in nhiệt, mép răng cưa)
     cards3d : versus (hai thẻ trên/dưới + VS ở giữa; chỉ khi đúng 2 thẻ)
     timeline: zigzag (trục giữa, mốc trái/phải luân phiên) | bigyear (năm cực lớn bên trái trục) */
  Object.assign(SV, { photo: {}, chart: {}, ledger: {}, cards3d: {}, timeline: {} });
  const phCredit = (s, d, y) => credit(d, s.credit, y, s.t0 + 0.3);
  const phStamp = (s, d, x, y) => { if (!s.stamp) return; const st = el("div", "stamp", esc(s.stamp.text), d); st.style.fontSize = px(fsz(s.stamp.text, 96, 760, 0.72)); st.style.left = px(x); st.style.top = px(y); stamp(st, s.stamp.at, s.stamp.rot || -8); };

  // photo (a) polaroid: thẻ ảnh in có băng dính, rơi xuống hơi nghiêng; chú thích (label.text) viết ở mép dưới
  SV.photo.polaroid = (s, d) => { svBg(s, d, 0.35); const m = IM(s.img), CW = 800, IW = 720, IH = Math.round(Math.max(520, Math.min(820, IW * m.h / m.w))), CH = IH + 60 + 170, top = Math.max(250, Math.round(790 - CH / 2));
    const card = sabs("", "", d, { left: px(540 - CW / 2), top: px(top), width: px(CW), height: px(CH), background: "#f4f0e4", borderRadius: "6px", boxShadow: "0 40px 90px rgba(0,0,0,.7)", opacity: 0 });
    const im = el("img", toneCls(s.tone || "bw"), null, card); im.src = m.src; Object.assign(im.style, { position: "absolute", left: px(40), top: px(40), width: px(IW), height: px(IH), objectFit: "cover" });
    sabs("", "", card, { left: px(CW / 2 - 110), top: "-26px", width: "220px", height: "54px", background: "rgba(226,214,170,.75)", transform: "rotate(-3deg)", boxShadow: "0 4px 12px rgba(0,0,0,.25)" });
    const cap = s.label ? sabs("", esc(s.label.text), card, { left: "40px", right: "40px", top: px(IH + 40 + 36), textAlign: "center", fontFamily: "'Playfair Display',serif", fontStyle: "italic", fontWeight: 700, fontSize: px(fsz(s.label.text, 64, 720, 0.55)), color: "#1b1714", opacity: 0, whiteSpace: "nowrap" }) : null;
    gsap.set(card, { transformOrigin: "50% 0%" });
    tl.fromTo(card, { opacity: 0, y: -900, rotation: -14 }, { opacity: 1, y: 0, rotation: -3, duration: 0.55, ease: "back.out(1.2)", immediateRender: false }, s.t0 + 0.04);
    tl.to(card, { scale: 1.03, duration: Math.max(0.3, s.t1 - s.t0 - 0.6), ease: "none" }, s.t0 + 0.6);
    if (cap) tl.to(cap, { opacity: 1, duration: 0.3 }, s.label.at);
    phCredit(s, d, Math.min(1420, top + CH + 40)); phStamp(s, d, s.stamp ? Math.max(70, 540 + CW / 2 - 20 - Math.round(fsz(s.stamp.text, 96, 760, 0.72) * 0.72 * [...s.stamp.text].length + 90)) : 0, top + 70); };

  // photo (b) halfsplit: ảnh tràn ngang nửa trên (lau từ trên xuống), nửa dưới là bảng chữ (label/stamp/credit)
  SV.photo.halfsplit = (s, d) => { const m = IM(s.img), txt = !!(s.label || s.stamp), IH = txt ? 780 : 1100, T = 200;
    const area = sabs("", "", d, { left: "0", top: px(T), width: "1080px", height: px(IH), overflow: "hidden" });
    const z = Math.max(1080 / m.w, IH / m.h), im = el("img", toneCls(s.tone || "color"), null, area); im.src = m.src; Object.assign(im.style, { position: "absolute", width: px(m.w * z), height: px(m.h * z), left: px((1080 - m.w * z) / 2), top: px((IH - m.h * z) * 0.4) });
    sabs("", "", d, { left: "0", top: px(T + IH), width: "1080px", height: "8px", background: "var(--red)", opacity: 1 });
    tl.fromTo(area, { clipPath: "inset(0% 0% 100% 0%)" }, { clipPath: "inset(0% 0% 0% 0%)", duration: 0.55, ease: "power3.inOut", immediateRender: false }, s.t0 + 0.03);
    tl.fromTo(im, { scale: 1.12 }, { scale: 1.0, duration: Math.max(0.3, s.t1 - s.t0), ease: "none", immediateRender: false }, s.t0);
    if (s.label) { const lb = sabs("", esc(s.label.text), d, { left: "70px", right: "70px", top: px(T + IH + 50), textAlign: "left", fontWeight: 900, fontSize: px(fsz(s.label.text, 84, 940, 0.62)), lineHeight: 1.1, color: "#fff", opacity: 0, whiteSpace: "nowrap", borderLeft: "12px solid var(--red)", paddingLeft: "28px", boxSizing: "border-box" });
      tl.fromTo(lb, { opacity: 0, x: -40 }, { opacity: 1, x: 0, duration: 0.35, ease: "power3.out", immediateRender: false }, s.label.at); }
    phCredit(s, d, T + IH + 190); phStamp(s, d, 540 - Math.min(360, fsz(s.stamp ? s.stamp.text : "", 96, 760, 0.72) * 0.36 * [...(s.stamp ? s.stamp.text : "")].length) - 40, T + IH + 230); };

  // photo (c) stampcrop: khung lớn cắt vào chi tiết, máy quay đẩy chậm, vòng khoanh đỏ vẽ dần quanh điểm nhìn; label là băng nhãn đáy khung
  SV.photo.stampcrop = (s, d) => { const m = IM(s.img), FW = 940, FH = 1020, FL = 70, FT = 250;
    const fr = sabs("", "", d, { left: px(FL), top: px(FT), width: px(FW), height: px(FH), overflow: "hidden", borderRadius: "18px", border: "5px solid var(--paper)", boxSizing: "border-box", boxShadow: "0 40px 90px rgba(0,0,0,.7)", opacity: 0 });
    const z = Math.max(FW / m.w, FH / m.h), im = el("img", toneCls(s.tone || "color"), null, fr); im.src = m.src; Object.assign(im.style, { position: "absolute", width: px(m.w * z), height: px(m.h * z), left: px((FW - m.w * z) / 2), top: px((FH - m.h * z) * 0.4), transformOrigin: "50% 42%" });
    const g = sv("svg", { width: FW, height: FH, viewBox: `0 0 ${FW} ${FH}`, style: "position:absolute;left:0;top:0" }, fr); circleMark(g, FW / 2, FH * 0.42, 150, s.t0 + 0.9);
    tl.fromTo(fr, { opacity: 0, scale: 0.94 }, { opacity: 1, scale: 1, duration: 0.4, ease: "power3.out", immediateRender: false }, s.t0 + 0.03);
    tl.fromTo(im, { scale: 1.0 }, { scale: 1.28, duration: Math.max(0.4, s.t1 - s.t0), ease: "power1.inOut", immediateRender: false }, s.t0);
    if (s.label) { const lb = sabs("mono", esc(s.label.text), fr, { left: "0", right: "0", bottom: "0", padding: "22px 30px", background: "rgba(4,6,10,.82)", color: "#fff", fontWeight: 800, letterSpacing: ".08em", fontSize: px(fsz(s.label.text, 44, 880, 0.7)), opacity: 0, whiteSpace: "nowrap", borderTop: "5px solid var(--red)" });
      tl.to(lb, { opacity: 1, duration: 0.3 }, s.label.at); }
    phCredit(s, d, FT + FH + 24); phStamp(s, d, s.stamp ? Math.max(FL + 20, FL + FW - 40 - Math.round(fsz(s.stamp.text, 96, 760, 0.72) * 0.72 * [...s.stamp.text].length + 90)) : 0, FT + 40); };

  // ----- chart: dùng chung (thanh ngang) -----
  const chHead = (s, d, Y0) => { const MIM = TH.cls === "theme-mim";
    if (s.title) { const t = el("div", "chtitle", esc(s.title), d); t.style.fontSize = px(fsz(s.title, 60, 960, 0.72)); t.style.top = px(Y0 - 210); tl.fromTo(t, { opacity: 0, y: 24 }, { opacity: 1, y: 0, duration: 0.3, ease: "power3.out", immediateRender: false }, s.t0 + 0.02); }
    if (s.unit) { const u = el("div", "chunit mono", esc(s.unit), d); u.style.fontSize = px(fsz(s.unit, 28, 1000, 0.82)); u.style.top = px(Y0 - 122); tl.to(u, { opacity: 1, duration: 0.3 }, s.t0 + 0.15); }
    if (s.note) { const nt = el("div", "chnote mono", esc(s.note), d); nt.style.top = px(s.noteY || 1428); tl.to(nt, { opacity: 1, duration: 0.3 }, s.t0 + 0.4); } return MIM; };
  const chRows = (s, d, lollipop) => { const Y0 = s.top || (TH.cls === "theme-mim" ? 470 : 540); chHead(s, d, Y0);
    const bars = [...s.bars].sort((a, b) => b.v - a.v), n = bars.length, mx = Math.max(...bars.map((b) => b.v)) || 1, rh = Math.min(170, Math.floor((1400 - Y0) / n)), LX = 70, BW = 640;
    bars.forEach((b, k) => { const y = Y0 + k * rh, col = ccol(b.c || "up"), w = Math.max(14, Math.round(BW * b.v / mx)), th = Math.round(rh * (lollipop ? 0.12 : 0.4)), by = y + Math.round(rh * 0.5);
      if (b.label) { const lb = sabs("", esc(b.label.replace(/\n/g, " ")), d, { left: px(LX), top: px(y), width: "940px", fontWeight: 800, fontSize: px(Math.min(44, fsz(b.label, 44, 940, 0.6))), color: "#e6dccb", whiteSpace: "nowrap", opacity: 0 }); tl.fromTo(lb, { opacity: 0 }, { opacity: 1, duration: 0.25, immediateRender: false }, b.at - 0.2); }
      const bar = sabs("", "", d, { left: px(LX), top: px(by), width: px(w), height: px(th), borderRadius: px(th / 2), transformOrigin: "0% 50%", background: `linear-gradient(90deg, color-mix(in srgb, ${col} 55%, #050912) 0%, ${col} 100%)`, boxShadow: `0 0 36px color-mix(in srgb, ${col} 35%, transparent)` });
      tl.fromTo(bar, { scaleX: 0 }, { scaleX: 1, duration: 0.6, ease: "power3.out", immediateRender: false }, b.at - 0.1);
      let ex = LX + w; if (lollipop) { const r = Math.round(rh * 0.2), dot = sabs("", "", d, { left: px(LX + w - r), top: px(by + th / 2 - r), width: px(2 * r), height: px(2 * r), borderRadius: "50%", background: col, boxShadow: `0 0 30px ${col}`, opacity: 0 }); ex = LX + w + r;
        tl.fromTo(dot, { opacity: 0, scale: 0.2 }, { opacity: 1, scale: 1, duration: 0.25, ease: "back.out(2)", immediateRender: false }, b.at + 0.4); }
      const vt = b.text || nfmt(b.v), v = sabs("", esc(vt), d, { left: px(ex + 18), top: px(by + th / 2 - 36), fontWeight: 900, fontSize: px(fsz(vt, 64, Math.max(150, 1060 - ex - 18), 0.62)), lineHeight: "72px", color: col, whiteSpace: "nowrap", opacity: 0 });
      tl.fromTo(v, { opacity: 0, x: -20 }, { opacity: 1, x: 0, duration: 0.3, ease: "power3.out", immediateRender: false }, b.at + 0.3); }); };
  SV.chart.race = (s, d) => chRows(s, d, false);
  SV.chart.lollipop = (s, d) => chRows(s, d, true);
  // chart (c) area: bản đường cũ + vùng tô dưới đường lộ dần từ trái sang phải cùng nhịp điểm
  SV.chart.area = (s, d) => { B.chart({ ...s, variant: null }, d);
    const MIMC = TH.cls === "theme-mim", X0 = s.left || 150, X1 = s.right || 940, Y0 = s.top || (MIMC ? 470 : 560), Y1 = s.bottom || (MIMC ? 1300 : 1150), H = Y1 - Y0, P = s.points, vals = P.map((p) => p.v);
    if (s.ref) vals.push(s.ref.v);
    const lo = Math.min(...vals), hi = Math.max(...vals), span = hi - lo || 1, vmin = s.min ?? lo - span * 0.15, vmax = s.max ?? hi + span * 0.2, Y = (v) => Y1 - ((v - vmin) / (vmax - vmin)) * H;
    const xs = P.map((p, k) => p.x ?? k), xa = Math.min(...xs), xb = Math.max(...xs), X = (x) => X0 + ((x - xa) / ((xb - xa) || 1)) * (X1 - X0);
    const g = sv("svg", { class: "layer", viewBox: "0 0 1080 1920" }, d), id = "arg" + Math.round(P[0].v * 7) % 997 + P.length;
    const df = sv("defs", {}, g), lg = sv("linearGradient", { id, x1: 0, y1: 0, x2: 0, y2: 1 }, df); sv("stop", { offset: "0%", "stop-color": "#fff", "stop-opacity": 0.32 }, lg); sv("stop", { offset: "100%", "stop-color": "#fff", "stop-opacity": 0 }, lg);
    const pts = P.map((p, k) => `${X(xs[k])},${Y(p.v)}`).join(" L"), path = sv("path", { d: `M${X(xs[0])},${Y1} L${pts} L${X(xs[P.length - 1])},${Y1} Z`, fill: `url(#${id})` }, g);
    d.insertBefore(g, d.firstChild);
    tl.fromTo(g, { clipPath: "inset(0% 100% 0% 0%)" }, { clipPath: "inset(0% 0% 0% 0%)", duration: Math.max(0.4, P[P.length - 1].at - P[0].at), ease: "none", immediateRender: false }, P[0].at); };

  // ledger (receipt): hoá đơn in nhiệt trượt xuống, mép dưới răng cưa, từng dòng hiện đúng mốc, tổng cộng đậm, mã vạch cuối
  SV.ledger.receipt = (s, d) => { const rows = [...(s.rows || []), ...(s.total ? [{ ...s.total, tot: true }] : [])], RW = 880, RL = 100, top = 300;
    const sheet = sabs("", "", d, { left: px(RL), top: px(top), width: px(RW), padding: "56px 48px 120px", boxSizing: "border-box", background: "#f4f0e4", color: "#1b1714", fontFamily: "'JetBrains Mono',monospace", boxShadow: "0 40px 90px rgba(0,0,0,.65)", opacity: 0 });
    const zz = []; for (let i = 0; i <= 26; i++) zz.push(`${(i * 100 / 26).toFixed(2)}% ${i % 2 ? "calc(100% - 22px)" : "100%"}`); sheet.style.clipPath = `polygon(0 0, 100% 0, ${zz.reverse().join(", ")})`;
    if (s.title) sabs("", esc(s.title), sheet, { position: "relative", textAlign: "center", fontWeight: 800, fontSize: px(fsz(s.title, 56, 780, 0.66)), letterSpacing: ".04em", marginBottom: "10px" }).style.position = "relative";
    el("div", null, "- - - - - - - - - - - - - - - -", sheet).style.cssText = "text-align:center;color:rgba(27,23,20,.5);margin:6px 0 18px;font-size:30px;overflow:hidden;white-space:nowrap";
    rows.forEach((r) => { const e = el("div", null, `<span>${esc(r.k)}</span><span>${esc(r.v)}</span>`, sheet), fz = r.tot ? 52 : 44;
      e.style.cssText = `display:flex;justify-content:space-between;gap:24px;align-items:baseline;font-size:${fz}px;font-weight:${r.tot ? 800 : 600};padding:12px 0;border-bottom:${r.tot ? "0" : "3px dotted rgba(27,23,20,.35)"};${r.tot ? "border-top:5px double #1b1714;margin-top:16px;color:var(--red);" : ""}opacity:0`;
      e.firstChild.style.cssText = "flex:1;min-width:0"; e.lastChild.style.cssText = "white-space:nowrap;text-align:right";
      tl.fromTo(e, { opacity: 0, y: -14 }, { opacity: 1, y: 0, duration: 0.2, immediateRender: false }, r.at - 0.05); });
    sabs("", "", sheet, { left: "48px", right: "48px", bottom: "46px", height: "48px", background: "repeating-linear-gradient(90deg,#1b1714 0 4px,transparent 4px 7px,#1b1714 7px 8px,transparent 8px 13px,#1b1714 13px 17px,transparent 17px 20px)" });
    tl.fromTo(sheet, { opacity: 0, y: -260 }, { opacity: 1, y: 0, duration: 0.5, ease: "power3.out", immediateRender: false }, s.t0 + 0.03); };

  // cards3d (versus): hai thẻ trên/dưới trượt vào từ hai phía, huy hiệu VS ở giữa
  SV.cards3d.versus = (s, d) => { const CS = LK.cards || "glass", H0 = 380, T0 = 400, T1 = 900;
    if (s.title) { const t = el("div", "c3t", esc(s.title), d); t.style.fontSize = px(fsz(s.title, 60, 940, /[MW]/.test(s.title) ? 0.7 : 0.64)); t.style.top = px(290); tl.fromTo(t, { opacity: 0, y: 24 }, { opacity: 1, y: 0, duration: 0.3, ease: "power3.out", immediateRender: false }, s.t0 + 0.02); }
    s.cards.forEach((c, k) => { const col = c.c === "acc" ? "var(--red)" : c.c ? ccol(c.c) : "#fff", dir = k ? 1 : -1;
      const e = el("div", "c3 c3-" + CS, `<div class="c3k">${esc(c.k)}</div><div class="c3v">${esc(c.v)}</div>${c.sub ? `<div class="c3s">${esc(c.sub)}</div>` : ""}`, d);
      Object.assign(e.style, { top: px(k ? T1 : T0), height: px(H0), borderColor: col }); const v = e.querySelector(".c3v"); v.style.color = col; v.style.fontSize = px(fsz(c.v, 150, 700, /[MW]/.test(c.v) ? 0.72 : 0.66));
      if (CS === "solid") { e.style.background = c.c ? col : "#e2e8f0"; v.style.color = "#06121a"; } else if (CS === "index") v.style.color = c.c ? col : "#111827";
      else if (CS === "gradient") { e.style.background = `linear-gradient(135deg, color-mix(in srgb, ${col} 82%, #000) 0%, color-mix(in srgb, ${col} 30%, #0b1220) 100%)`; v.style.color = "#fff"; }
      tl.fromTo(e, { opacity: 0, x: dir * 1200 }, { opacity: 1, x: 0, duration: 0.5, ease: "power3.out", immediateRender: false }, c.at - 0.2); });
    const vs = sabs("", "VS", d, { left: px(540 - 80), top: px(T0 + H0 + 60 - 80), width: "160px", height: "160px", borderRadius: "50%", background: "var(--red)", color: onRedS(), fontWeight: 900, fontSize: "72px", lineHeight: "160px", textAlign: "center", boxShadow: "0 0 60px color-mix(in srgb, var(--red) 55%, transparent), 0 0 0 8px rgba(0,0,0,.55)", opacity: 0, zIndex: 3 });
    tl.fromTo(vs, { opacity: 0, scale: 2.2 }, { opacity: 1, scale: 1, duration: 0.2, ease: "power4.in", immediateRender: false }, s.cards[1].at - 0.1);
    if (s.note) { const nt = el("div", "bdnote mono", esc(s.note), d); nt.style.top = px(T1 + H0 + 40); tl.to(nt, { opacity: 1, duration: 0.3 }, s.t0 + 0.4); } };

  // timeline (a) zigzag: trục dọc giữa khung mọc dần; mốc trái/phải luân phiên, năm đỏ đậm trên chữ
  SV.timeline.zigzag = (s, d) => { const it = s.items, n = it.length, gap = Math.min(260, Math.floor(1000 / n)), T0 = 380, CWd = 440;
    const line = sabs("", "", d, { left: "534px", top: px(T0), width: "12px", height: px(gap * (n - 1) + 40), background: "var(--red)", borderRadius: "6px", transformOrigin: "50% 0%" });
    tl.fromTo(line, { scaleY: 0 }, { scaleY: 1, duration: Math.max(0.4, it[n - 1].at - s.t0), ease: "none", immediateRender: false }, s.t0);
    it.forEach((q, k) => { const left = k % 2 === 0, y = T0 + k * gap;
      const dot = sabs("", "", d, { left: "518px", top: px(y), width: "44px", height: "44px", borderRadius: "50%", background: "var(--red)", border: "8px solid #0b0908", boxShadow: "0 0 24px color-mix(in srgb, var(--red) 70%, transparent)", opacity: 0 });
      const box = sabs("", `<div style="font-family:'Playfair Display',serif;font-weight:900;color:var(--red);font-size:${fsz(q.year, 76, CWd, 0.82)}px;line-height:1.05;white-space:nowrap">${esc(q.year)}</div><div style="font-weight:700;color:#f4f1ea;font-size:40px;line-height:1.25;margin-top:6px">${esc(q.text || "")}</div>`, d, { top: px(y - 14), width: px(CWd), [left ? "right" : "left"]: px(left ? 1080 - 500 : 580), textAlign: left ? "right" : "left", opacity: 0 });
      tl.fromTo(dot, { opacity: 0, scale: 0.3 }, { opacity: 1, scale: 1, duration: 0.2, ease: "back.out(2)", immediateRender: false }, q.at - 0.12);
      tl.fromTo(box, { opacity: 0, x: left ? -60 : 60 }, { opacity: 1, x: 0, duration: 0.32, ease: "power3.out", immediateRender: false }, q.at - 0.1); }); };

  // timeline (b) bigyear: năm cực lớn bên trái, trục dọc, chữ giải thích bên phải; mốc trượt lên từ dưới
  SV.timeline.bigyear = (s, d) => { const it = s.items, n = it.length, gap = Math.min(270, Math.floor(1000 / n)), T0 = 370;
    const line = sabs("", "", d, { left: "438px", top: px(T0 + 10), width: "8px", height: px(gap * (n - 1) + 40), background: "rgba(255,255,255,.28)", transformOrigin: "50% 0%" });
    tl.fromTo(line, { scaleY: 0 }, { scaleY: 1, duration: Math.max(0.4, it[n - 1].at - s.t0), ease: "none", immediateRender: false }, s.t0);
    it.forEach((q, k) => { const y = T0 + k * gap;
      const yr = sabs("", esc(q.year), d, { left: "40px", width: "370px", top: px(y), textAlign: "right", fontFamily: "'Playfair Display',serif", fontWeight: 900, fontSize: px(fsz(q.year, 100, 370, 0.82)), lineHeight: "1.05", color: "var(--red)", whiteSpace: "nowrap", opacity: 0 });
      const dot = sabs("", "", d, { left: "428px", top: px(y + 16), width: "28px", height: "28px", borderRadius: "50%", background: "#fff", boxShadow: "0 0 0 6px var(--red)", opacity: 0 });
      const tx = sabs("", esc(q.text || ""), d, { left: "490px", width: "520px", top: px(y + 4), fontWeight: 700, fontSize: "38px", lineHeight: "1.25", color: "#f4f1ea", opacity: 0 });
      tl.fromTo([yr, dot, tx], { opacity: 0, y: 70 }, { opacity: 1, y: 0, duration: 0.35, ease: "power3.out", immediateRender: false }, q.at - 0.1); }); };

  /* ---------- ba vùng dọc + khuôn cực ngắn 5–12 s (#913) ----------
     CHỈ chạy khi spec ghi đúng `type: "zone3"` / `"loopcard"`; không bộ chọn nào tự đưa vào, cảnh cũ không đổi byte.
     zone3   : vùng TRÊN (y 0..880) ảnh đổi 2–3 s, mỗi ảnh một đường máy chậm | vùng GIỮA (y 880..1250) chữ 2–4 từ theo giọng, số/từ khoá nhấn màu
               | vùng DƯỚI (y 1250..1920) nền chuyển động tự làm: bg = tunnel | grid3d | mapdrift | waves.
               shots[{img, at?, focus?}] (at: mốc từ như mọi cảnh; không ghi at thì chia đều, `every` giây một ảnh, xoay vòng khi ít ảnh).
     loopcard: khung chữ 4–6 dòng (lines[] + question cuối) trên nền chuyển động tràn khung, khép vòng liền mạch (chu kỳ nền chia đúng thời lượng,
               hết cảnh trả mọi dòng về trạng thái đầu). rows: chuỗi hoặc {text, at}; `*từ*` nhấn màu.
     Nền chuyển động: MỘT tween tiến trình `o.t` (giây) + onUpdate tính hình từ t -> tất định, seek được; không Math.random / Date (PRNG của engine có hạt theo slug). */
  const ZBG = {};
  const zSvg = (box, W, H) => { const e = sv("svg", { width: W, height: H, viewBox: `0 0 ${W} ${H}` }, box); e.style.cssText = "position:absolute;left:0;top:0"; return e; };
  const zLine = (g, x1, y1, x2, y2, col, w, op) => { const l = sv("line", { x1, y1, x2, y2 }, g); l.style.stroke = col; l.style.strokeWidth = w; l.style.opacity = op; return l; };
  const zPath = (g, col, w, fill) => { const p = sv("path", {}, g); p.style.stroke = col; p.style.strokeWidth = w; p.style.fill = fill || "none"; return p; };
  // đường hầm 3D: các khung chữ nhật lao ra từ điểm biến mất (mũ), chu kỳ P giây
  ZBG.tunnel = (box, W, H, P) => { const svg = zSvg(box, W, H), N = 9, cx = W / 2, cy = H * 0.46, rs = [];
    for (let j = 0; j < 14; j++) { const a = (j / 14) * Math.PI * 2; zLine(svg, cx, cy, cx + Math.cos(a) * W * 1.2, cy + Math.sin(a) * W * 1.2, "var(--red)", 1.5, 0.16); }
    for (let i = 0; i < N; i++) rs.push(sv("rect", { rx: 10 }, svg)); rs.forEach((r, i) => { r.style.fill = "none"; r.style.stroke = i % 2 ? "#e9eef7" : "var(--red)"; });
    return (t) => rs.forEach((r, i) => { const p = ((i / N + t / P) % 1 + 1) % 1, k = 0.035 * Math.pow(64, p), w = W * 0.8 * k, h = H * 0.7 * k;
      r.setAttribute("x", cx - w / 2); r.setAttribute("y", cy - h / 2); r.setAttribute("width", w); r.setAttribute("height", h);
      r.style.strokeWidth = 1.5 + 5 * p; r.style.opacity = Math.pow(Math.sin(Math.PI * p), 0.8) * 0.9; }); };
  // lưới 3D trôi: sàn có phối cảnh, các vạch ngang chạy về phía người xem
  ZBG.grid3d = (box, W, H, P) => { const svg = zSvg(box, W, H), h0 = H * 0.2, N = 10, hs = [];
    for (let j = -13; j <= 13; j++) zLine(svg, W / 2 + j * 46, h0, W / 2 + j * 340, H, "var(--red)", 1.6, 0.4);
    zLine(svg, 0, h0, W, h0, "#e9eef7", 2, 0.5);
    for (let i = 0; i < N; i++) hs.push(zLine(svg, 0, 0, W, 0, "#e9eef7", 2, 0));
    return (t) => hs.forEach((l, i) => { const p = ((i / N + t / P) % 1 + 1) % 1, y = h0 + (H - h0) * p * p;
      l.setAttribute("y1", y); l.setAttribute("y2", y); l.style.strokeWidth = 1 + 3.5 * p; l.style.opacity = 0.15 + 0.7 * p; }); };
  // bản đồ / đường kẻ trôi chậm: đường đồng mức + kinh vĩ tuyến cuộn ngang, chu kỳ đúng một bề rộng khung (khép vòng)
  ZBG.mapdrift = (box, W, H, P) => { const svg = zSvg(box, W, H), g = sv("g", {}, svg), W2 = W * 2, pins = [];
    for (let x = 0; x <= W2; x += W / 8) zLine(g, x, 0, x, H, "#e9eef7", 1, 0.10);
    for (let y = H / 6; y < H; y += H / 6) zLine(g, 0, y, W2, y, "#e9eef7", 1, 0.10);
    for (let c = 0; c < 6; c++) { const y0 = H * (0.1 + c * 0.15), a1 = 22 + rnd() * 26, a2 = 8 + rnd() * 12, k1 = 1 + Math.floor(rnd() * 2), k2 = 3 + Math.floor(rnd() * 3), f1 = rnd() * 6.28, f2 = rnd() * 6.28;
      let dd = ""; for (let x = 0; x <= W2; x += 18) dd += (x ? "L" : "M") + x + " " + (y0 + a1 * Math.sin(2 * Math.PI * k1 * x / W + f1) + a2 * Math.sin(2 * Math.PI * k2 * x / W + f2)).toFixed(1);
      const p = zPath(g, c % 3 === 0 ? "var(--red)" : "#9fb3d1", c % 3 === 0 ? 3 : 1.6); p.setAttribute("d", dd); p.style.opacity = c % 3 === 0 ? 0.8 : 0.4; }
    for (let k = 0; k < 5; k++) { const px0 = W * (0.1 + 0.18 * k), py = H * (0.2 + ((k * 37) % 5) * 0.14);
      [0, W].forEach((o) => { const c = sv("circle", { cx: px0 + o, cy: py }, g); c.style.fill = "var(--red)"; pins.push({ c, k }); }); }
    return (t) => { g.setAttribute("transform", `translate(${(-(((t / P) % 1 + 1) % 1) * W).toFixed(2)} 0)`);
      pins.forEach((q) => q.c.setAttribute("r", (7 + 5 * Math.sin(2 * Math.PI * (3 * t / P + q.k / 5))).toFixed(2))); }; };
  // mặt nước: các lớp sóng sin, mỗi lớp một số chu kỳ nguyên mỗi P giây (khép vòng)
  ZBG.waves = (box, W, H, P) => { const svg = zSvg(box, W, H), L = 6, ps = [];
    for (let i = 0; i < L; i++) { const p = zPath(svg, "none", 0, i % 2 ? "var(--red)" : "#6f8fc4"); p.style.opacity = 0.1 + i * 0.07; ps.push(p); }
    return (t) => ps.forEach((p, i) => { const y0 = H * (0.12 + i * 0.15), a = 20 + i * 5, k = 1 + (i % 3), m = (i % 2 ? -1 : 1) * (1 + (i % 2)); let dd = "M0 " + H;
      for (let x = 0; x <= W + 12; x += 12) dd += "L" + x + " " + (y0 + a * Math.sin(2 * Math.PI * (k * x / W + m * t / P))).toFixed(1);
      p.setAttribute("d", dd + "L" + W + " " + H + "Z"); }); };
  const zBg = (kind, parent, y, W, H, t0, span, per) => {
    if (!ZBG[kind]) throw new Error("nền chuyển động lạ: " + kind);
    const box = sabs("", "", parent, { left: "0", top: px(y), width: px(W), height: px(H), overflow: "hidden" }), P = span / Math.max(1, Math.round(span / (per || 4))), upd = ZBG[kind](box, W, H, P), o = { t: 0 };
    upd(0); tl.to(o, { t: span, duration: span, ease: "none", onUpdate: () => upd(o.t) }, t0);
    return box; };
  const zChunks = (s, maxW) => { const ws = C.lines.flatMap((ln) => ln.words).filter((w) => w.t >= s.t0 - 0.05 && w.t < s.t1), out = []; let cur = [];
    ws.forEach((w, k) => { cur.push(w); if ((/[.,…?!:;]$/.test(w.w) && cur.length >= 2) || cur.length >= maxW || k === ws.length - 1) { out.push(cur); cur = []; } });
    if (out.length > 1 && out[out.length - 1].length === 1 && out[out.length - 2].length < maxW) { const l = out.pop(); out[out.length - 1].push(...l); }
    return out; };
  const zAcc = () => new Set((C.acc || []).map(norm));
  B.zone3 = (s, d) => {
    const W = 1080, TOP = 880, MID = 370, BH = 1920 - TOP - MID, span = s.t1 - s.t0, shots = s.shots || [];
    if (!shots.length) throw new Error("zone3: thiếu shots");
    // ---- vùng trên: ảnh đổi 2–3 s, mỗi ảnh một đường máy chậm
    const hasAt = shots.every((q) => typeof q.at === "number"), every = s.every || 2.6, n = hasAt ? shots.length : (s.every ? Math.max(1, Math.round(span / every)) : shots.length);
    const seq = Array.from({ length: n }, (_, i) => { const q = shots[i % shots.length]; return { img: q.img, focus: q.focus || [0.5, 0.45], ts: hasAt ? Math.max(s.t0, q.at) : s.t0 + i * span / n }; });
    seq[0].ts = s.t0;
    const top = sabs("", "", d, { left: "0", top: "0", width: px(W), height: px(TOP), overflow: "hidden" });
    seq.forEach((q, i) => { const m = IM(q.img), g = fxCover(m, W, TOP, q.focus), te = i + 1 < n ? seq[i + 1].ts : s.t1;
      const h = sabs("", "", top, { left: "0", top: "0", width: px(W), height: px(TOP), opacity: 0, transformOrigin: `${g.il + q.focus[0] * g.iw}px ${g.it + q.focus[1] * g.ih}px` });
      const im = el("img", "abs " + toneCls(s.tone || "color"), null, h); im.src = m.src; Object.assign(im.style, { left: px(g.il), top: px(g.it), width: px(g.iw), height: px(g.ih) });
      if (i === 0) tl.set(h, { opacity: 1 }, s.t0); else { tl.to(h, { opacity: 1, duration: 0.14, ease: "none" }, q.ts); tl.set(seq[i - 1].h, { opacity: 0 }, q.ts + 0.14); }
      q.h = h; const dir = i % 2 ? -1 : 1, sc = dir > 0 ? [1.06, 1.18] : [1.18, 1.06];
      tl.fromTo(h, { scale: sc[0], x: -dir * 18 }, { scale: sc[1], x: dir * 18, duration: Math.max(0.3, te - q.ts + 0.1), ease: "none", immediateRender: false }, q.ts); });
    const fade = sabs("", "", d, { left: "0", top: px(TOP - 260), width: px(W), height: "260px", background: "linear-gradient(180deg,rgba(6,10,18,0),rgba(6,10,18,.95))" });
    // ---- vùng giữa: chữ 2–4 từ theo mốc từng từ của giọng
    const band = sabs("", "", d, { left: "0", top: px(TOP), width: px(W), height: px(MID), background: "rgba(6,10,18,.95)" });
    sabs("", "", band, { left: "60px", right: "60px", top: "0", height: "3px", background: "var(--red)", opacity: 0.8 });
    const ACC = zAcc(), chunks = zChunks(s, s.maxWords || 4);
    chunks.forEach((c, k) => { const txt = c.map((w) => w.w).join(" "), len = [...txt].length, lines = len > 16 ? 2 : 1, fs = Math.max(72, Math.min(132, fsz(txt, 132, 940 * lines * 0.9, 0.6)));
      const box = sabs("", "", band, { left: "40px", right: "40px", top: "0", height: px(MID), display: "flex", alignItems: "center", justifyContent: "center", textAlign: "center", opacity: 0 });
      const row = el("div", null, null, box); row.style.cssText = `font-weight:900;font-size:${fs}px;line-height:${Math.round(fs * 1.12)}px;color:#f4f7fb;text-shadow:0 5px 24px rgba(0,0,0,.7)`;
      c.forEach((w) => { const acc = ACC.has(norm(w.w)) || /\d/.test(w.w), sp = el("span", null, esc(w.w.replace(/["“”]/g, "")), row);
        sp.style.cssText = `display:inline-block;margin:0 .13em;opacity:.22;${acc ? "color:var(--red)" : ""}`;
        tl.to(sp, { opacity: 1, duration: 0.07, ease: "none" }, w.t);
        if (acc) tl.fromTo(sp, { scale: 1 }, { scale: 1.1, duration: 0.07, yoyo: true, repeat: 1, ease: "power2.out", immediateRender: false }, w.t); });
      tl.set(box, { opacity: 1 }, k === 0 ? s.t0 : c[0].t - 0.04); tl.set(box, { opacity: 0 }, k + 1 < chunks.length ? chunks[k + 1][0].t - 0.04 : s.t1); });
    // ---- vùng dưới: nền chuyển động tự làm
    const bg = zBg(s.bg || "tunnel", d, TOP + MID, W, BH, s.t0, span, s.period);
    bg.style.background = "linear-gradient(180deg,#0a1222,#05080f)"; d.insertBefore(bg, d.firstChild); bg.style.zIndex = 0;
    credit(d, s.credit, 1400, s.t0 + 0.3);
  };
  B.loopcard = (s, d) => {
    const W = 1080, span = s.t1 - s.t0, raw = (s.lines || []).map((q) => (typeof q === "string" ? { text: q } : q)).concat(s.question ? [{ text: s.question, q: 1 }] : []), n = raw.length;
    if (n < 4 || n > 6) throw new Error("loopcard: cần 4–6 dòng (kể cả câu hỏi cuối), đang có " + n);
    const bg = zBg(s.bg || "tunnel", d, 0, W, 1920, s.t0, span, s.period); bg.style.background = "linear-gradient(180deg,#0a1222,#05080f)"; bg.style.opacity = 0.55; d.insertBefore(bg, d.firstChild);
    const vl = C.lines.filter((ln) => ln.start >= s.t0 - 0.05 && ln.start < s.t1), at = raw.map((q, k) => (typeof q.at === "number" ? q.at : vl.length === n ? vl[k].start : s.t0 + span * 0.9 * k / n));
    const FY = 360, FH = 1000, panel = sabs("", "", d, { left: "70px", right: "70px", top: px(FY), height: px(FH), border: "3px solid var(--red)", borderRadius: "22px", background: "rgba(6,10,18,.74)", boxShadow: "0 30px 90px rgba(0,0,0,.6)" });
    const rh = (FH - 80) / n, fs = Math.min(86, Math.max(52, Math.floor(Math.min(...raw.map((q) => fsz(q.text.replace(/\*/g, ""), 86, 840, 0.58))))));
    raw.forEach((q, k) => { const row = sabs("", "", panel, { left: "36px", right: "36px", top: px(40 + k * rh), height: px(rh), display: "flex", alignItems: "center", opacity: 0.42 });
      const bar = sabs("", "", row, { left: "0", top: "14%", width: "10px", height: "72%", background: q.q ? "var(--red)" : "#e9eef7", borderRadius: "5px", transformOrigin: "50% 0%", opacity: 0.3 });
      const tx = el("div", null, null, row); tx.style.cssText = `padding-left:34px;font-weight:900;font-size:${fs}px;line-height:${Math.round(fs * 1.12)}px;color:${q.q ? "var(--red)" : "#f4f7fb"};text-shadow:0 4px 20px rgba(0,0,0,.7)`;
      tx.innerHTML = fxWords(q.text).join(" "); if (!q.q) tx.querySelectorAll("b").forEach((b) => { b.style.color = "var(--red)"; });
      const t = Math.max(s.t0 + 0.02, at[k]), tEnd = k + 1 < n ? Math.max(t + 0.3, at[k + 1]) : s.t1 - 0.35;
      if (t > s.t0 + 0.05) tl.to(row, { opacity: 1, duration: 0.12, ease: "none" }, t); else tl.set(row, { opacity: 1 }, s.t0 + 0.001);
      tl.to(bar, { opacity: 1, duration: 0.12, ease: "none" }, t);
      if (k + 1 < n) { tl.to(row, { opacity: 0.62, duration: 0.2, ease: "none" }, tEnd); tl.to(bar, { opacity: 0.55, duration: 0.2, ease: "none" }, tEnd);
        tl.to(row, { opacity: 0.42, duration: 0.3, ease: "none" }, s.t1 - 0.35); tl.to(bar, { opacity: 0.3, duration: 0.3, ease: "none" }, s.t1 - 0.35); }
      else { tl.to(row, { opacity: 0.42, duration: 0.3, ease: "none" }, tEnd); tl.to(bar, { opacity: 0.3, duration: 0.3, ease: "none" }, tEnd); }
      if (q.q) tl.fromTo(tx, { scale: 1 }, { scale: 1.04, duration: 0.5, yoyo: true, repeat: 1, ease: "sine.inOut", immediateRender: false }, t + 0.2); });
    credit(d, s.credit, 1400, s.t0 + 0.3);
  };

  // ---------- dựng cảnh ----------
  if (window.__SCENE_TYPES_ONLY) { window.__SCENE_TYPES = Object.keys(B).filter((name) => typeof B[name] === "function"); return; }
  if (window.HFS && window.HFS.mount) window.HFS.mount(tl, C, B);   // BUD v2.1: thiết bị Shorts Studio -> B.hf_* (chỉ khi bridge được nạp)
  C.scenes.forEach((s, i) => {
    const d = el("div", "scene", null, stage); show(d, s.t0, s.t1 + fxDiveOver(s), s.type === "question" ? 0.06 : 0.1);
    if (i && C.scenes[i - 1].type === "zoom") tl.fromTo(d, { scale: 1.3 }, { scale: 1, duration: 0.7, ease: "power3.out", immediateRender: false }, s.t0);   // #733: cảnh sau cú lao xuyên ảnh bung từ lớn về 1
    if (!B[s.type]) throw new Error("loại cảnh lạ: " + s.type);
    if ((s.type === "photo" || s.type === "crowd") && s.label != null) {   // {text, at}; chuỗi = hiện từ đầu cảnh
      if (typeof s.label === "string") s.label = { text: s.label, at: s.t0 + 0.25 };
      if (!s.label.text) delete s.label;
    }
    if (s.vid) {   // nền video: đẩy máy chậm + màn che (chữ phía trên vẫn đọc rõ); thẻ <video> do build.py nướng sẵn
      const v = document.getElementById(s.vid) || (window.__HF_CHECK ? el("div", "clip bv", null, document.getElementById("root")) : null); if (!v) throw new Error("thiếu video " + s.vid);   // __HF_CHECK: bản sao cho `hyperframes check` (BUD v2) -- trình kiểm tách thẻ video
      if (s.win) {   // cửa sổ video (12/10/2026): hình chiếm nửa trên, chữ/số nằm dưới -- hình và chữ cùng lúc, không che nhau
        const WS = LK.win || "top", G = { top: [215, 1010, 56, 1024, 40], tilt: [250, 980, 120, 960, 6], band: [330, 930, 0, 1080, 0], circle: [220, 1000, 150, 930, 390] }[WS] || [215, 1010, 56, 1024, 40];
        const T = G[0], Bt = G[1], L = G[2], R = G[3];
        v.style.clipPath = WS === "circle" ? `circle(${G[4]}px at 540px 610px)` : `inset(${T}px ${1080 - R}px ${1920 - Bt}px ${L}px round ${G[4]}px)`;
        v.style.objectPosition = s.winPos || "50% 35%";
        const fr = el("div", "vwin vw-" + WS, null, d); Object.assign(fr.style, { left: px(L), top: px(T), width: px(R - L), height: px(Bt - T) });
        if (WS === "tilt") { gsap.set(v, { rotation: -3, transformOrigin: "540px 615px" }); gsap.set(fr, { rotation: -3 }); }
        tl.fromTo(fr, { opacity: 0, scale: 0.94 }, { opacity: 1, scale: 1, duration: 0.35, ease: "power3.out", immediateRender: false }, s.t0);
        if (s.winLabel) { const lb = el("div", "vwlbl mono", esc(s.winLabel), fr); tl.fromTo(lb, { opacity: 0, x: -20 }, { opacity: 1, x: 0, duration: 0.3, immediateRender: false }, s.t0 + 0.25); }
      } else {
      tl.fromTo(v, { scale: 1.08 }, { scale: 1.0, duration: Math.max(0.2, s.t1 - s.t0 + 0.3), ease: "none", immediateRender: false }, s.t0 - 0.2);
      const vl = el("div", "vveil", null, d), a = s.veil ?? 0.55;
      vl.style.background = `linear-gradient(180deg, rgba(4,8,16,${a + 0.15}) 0%, rgba(4,8,16,${a}) 40%, rgba(4,8,16,${a + 0.2}) 100%)`;
      }
    }
    const hasHypo = (s.hypo === true || (typeof s.hypo === "string" && s.hypo.trim())) && (!TH.cls || TH.cls === "theme-ck" || TH.cls === "theme-mim");
    if (hasHypo) d.className += " has-hypo";
    // Isolate adjustable content so scaling does not affect the label or child tweens.
    const adjustable = hasHypo && ["cards3d", "table", "board", "kinetic"].includes(s.type);
    const content = adjustable ? el("div", "hypo-content", null, d) : d;
    B[s.type](s, content);
    (s.pd_ranges || []).forEach(([start, end]) => {
      const chip = el("div", "pd-chip", "PHỎNG DỰNG", d);
      tl.set(chip, {opacity: 1}, start);
      tl.set(chip, {opacity: 0}, end);
    });

    if ((s.hypo === true || (typeof s.hypo === "string" && s.hypo.trim())) && (!TH.cls || TH.cls === "theme-ck" || TH.cls === "theme-mim")) {
      const ck = TH.cls === "theme-ck", mim = TH.cls === "theme-mim";
      const wrap = el("div", "hypo-label " + (ck ? "hypo-ribbon" : mim ? "hypo-bracket" : "hypo-tape-wrap"), null, d);
      const body = ck || mim ? wrap : el("div", "hypo-tape", null, wrap);
      const sub = typeof s.hypo_sub === "string" && s.hypo_sub.trim() ? s.hypo_sub : "";
      if (mim) {
        const meta = el("div", "hypo-meta", null, body);
        el("span", "hypo-meta-tag", "MÔ PHỎNG", meta);
        if (sub) el("span", "hypo-sub", esc(sub), meta);
      }
      const row = mim ? el("div", "hypo-row", null, body) : body;
      if (mim) el("span", "hypo-prompt", "&gt;", row);
      el("span", "hypo-title", esc(s.hypo === true ? "VÍ DỤ GIẢ ĐỊNH" : s.hypo), row);
      if (mim) {
        const cursor = el("span", "hypo-cursor", null, row);
        for (let t = s.t0 + 0.5; t < s.t1; t += 0.5) tl.set(cursor, { opacity: Math.round((t - s.t0) * 2) % 2 ? 0 : 1 }, t);
      }
      if (!mim && sub) el("div", "hypo-sub", esc(sub), body);
      if (adjustable) {
        // Measure the complete label and untransformed content boxes.
        const selectors = {cards3d: ".c3t, .c3, .bdnote", table: ".tbl > *", board: ".board, .bdnote", kinetic: ".kin, .kbar"};
        const parts = Array.from(content.querySelectorAll(selectors[s.type]));
        if (parts.length) {
          const top = Math.min(...parts.map(e => e.offsetTop));
          const bottom = Math.max(...parts.map(e => e.offsetTop + e.offsetHeight)) + 32;
          const labelBottom = wrap.offsetTop + wrap.offsetHeight;
          const target = Math.max(top, labelBottom + 24);
          const scale = Math.min(1, Math.max(0, (1440 - target) / Math.max(1, bottom - top)));
          const shift = target - top * scale;
          d.style.setProperty("--hypo-offset", px(wrap.offsetHeight));
          d.style.setProperty("--hypo-shift", px(shift));
          d.style.setProperty("--hypo-scale", scale);
        }
      }
      const duration = Math.max(0.01, Math.min(ck ? 0.5 : 0.45, s.t1 - s.t0));
      const from = ck ? {opacity:0, x:-40} : mim ? {opacity:0, y:-15, scale:0.97} : {opacity:0, y:-20, rotation:-1};
      tl.fromTo(wrap, from, {opacity:1, x:0, y:0, scale:1, rotation:0, duration, ease:ck ? bezierEase(.16, 1, .3, 1) : bezierEase(0, 0, .58, 1), immediateRender:false}, s.t0);
    }

    if (i > 0 && C.mix && !s.tr) {   // chuyển cảnh Short phối: lia nhoè / đẩy vào
      const TR = LK.tr || ["whip", "zoom"], tr = TR[(i - 1) % TR.length];
      if (tr === "whip") tl.fromTo(d, { x: i % 4 === 1 ? 110 : -110, filter: "blur(18px)" }, { x: 0, filter: "blur(0px)", duration: 0.26, ease: "power3.out", immediateRender: false }, s.t0);
      else if (tr === "up") tl.fromTo(d, { y: 150 }, { y: 0, duration: 0.32, ease: "power3.out", immediateRender: false }, s.t0);
      else if (tr === "swipe") tl.fromTo(d, { clipPath: "inset(0% 100% 0% 0%)" }, { clipPath: "inset(0% 0% 0% 0%)", duration: 0.32, ease: "power3.inOut", immediateRender: false }, s.t0);
      else if (tr === "flash") { flash(s.t0, 0.3); tl.fromTo(d, { scale: 1.06 }, { scale: 1, duration: 0.3, ease: "power2.out", immediateRender: false }, s.t0); }
      else tl.fromTo(d, { scale: 1.14, filter: "blur(14px)" }, { scale: 1, filter: "blur(0px)", duration: 0.28, ease: "power3.out", immediateRender: false }, s.t0);
    } else
    if (i > 0) { const tr = s.tr || ["leak", "flash", "cut"][i % 3]; if (tr === "leak") leak(s.t0 - 0.08); else if (tr === "flash") flash(s.t0, 0.25); }
  });

  // ---------- không khí ----------
  for (let i = 0; i < 38; i++) { const m = el("div", "mote", null, $("#motes")); Object.assign(m.style, { left: px(rnd() * 1080), top: px(rnd() * 1920), transform: `scale(${0.5 + rnd() * 1.4})` });
    tl.to(m, { y: -160 - rnd() * 260, x: (rnd() - 0.5) * 140, opacity: 0.2 + rnd() * 0.6, duration: DUR, ease: "none" }, 0); }
  tl.to("#prog i", { scaleX: 1, duration: DUR, ease: "none" }, 0);
  if (TH.drift) tl.fromTo("#bed", { backgroundPosition: "0px 0px, 0px 0px, 50% 0%" },
    { backgroundPosition: `0px ${Math.round(DUR * 14)}px, ${Math.round(DUR * 6)}px 0px, 50% 0%`, duration: DUR, ease: "none", immediateRender: true }, 0);
  for (let k = 0; k < Math.ceil(DUR * 2); k++) tl.set("#grain", { opacity: 0.08 + ((k * 37) % 7) / 100 }, k * 0.5);
  $("#kicker .t").innerHTML = esc(C.kicker) + `<small>${esc(C.sub || "")}</small>`;

  // ---------- phụ đề: cụm 2–4 từ, một màu nhấn (spec "caps": "cum" -> cụm theo nghĩa, tối đa 2 dòng, chu/chia.js) ----------
  const ACC = new Set((C.acc || []).map(norm));
  const caps = $("#caps"), chunks = [], ALLW = C.lines.flatMap((ln) => ln.words);
  const CUM = C.caps === "cum", rows = [], starts = [];
  if (CUM) {
    caps.classList.add("cum");
    const CH = window.CHIA.tao({ ghep: window.TU_GHEP });
    C.lines.forEach((ln) => CH.cum(ln.words, { so: false }).forEach((q) => { const c = q.dong.flat(); rows.push(q.dong); chunks.push(c);
      // mốc giọng có thể lùi nhẹ: mốc hiện cụm phải tăng dần, nếu không cụm trước bị tắt trước khi bật (đứng mãi trên hình)
      starts.push(Math.max(c[0].t - 0.06, starts.length ? starts[starts.length - 1] + 0.1 : -Infinity)); }));
  } else C.lines.forEach((ln) => { let cur = []; ln.words.forEach((w, k) => { cur.push(w);
    if (/[.,…?!:;]$/.test(w.w) || cur.length >= 4 || k === ln.words.length - 1) { chunks.push(cur); cur = []; } }); });
  // bề rộng ước lượng (em) của một dòng: tất định, không đo DOM lúc font chưa tải
  const UP = /gridcard/.test(TH.cls || ""), em = (row) => row.reduce((a, w) => a + 0.24 + [...w.w.replace(/["“”]/g, "")].reduce((s, ch) => { const x = UP ? ch.toUpperCase() : ch;
    return s + (/[\s.,:;!'|ilìíỉĩịIÌÍỈĨỊ]/.test(x) ? 0.32 : /[mwMW—%]/.test(x) ? 0.92 : /\p{Lu}/u.test(x) ? 0.72 : 0.6); }, 0), 0);
  chunks.forEach((c, n) => { const box = el("div", "cap", null, caps);
    let host = box, row = null;
    if (CUM) { const base = UP ? 52 : 62, wide = Math.max(...rows[n].map(em)) * base * (UP ? 1.42 : 1); if (wide > 850) box.style.fontSize = Math.floor((base * 850) / wide) + "px"; }
    c.forEach((w) => {
      if (CUM) { const r = rows[n].find((h) => h.includes(w)); if (r !== row) { row = r; host = el("div", "cl", null, box); } }
      const clean = w.w.replace(/["“”]/g, ""), acc = ACC.has(norm(w.w)) || /\d/.test(w.w);
      const sp = el("span", "cw" + (acc ? " acc" : ""), esc(clean), host); tl.to(sp, { opacity: 1, duration: 0.08 }, w.t);
      if (TH.karaoke && !acc) { tl.set(sp, { color: C.accent }, w.t); const nx = ALLW[ALLW.indexOf(w) + 1]; tl.set(sp, { color: "#f4f7fb" }, nx ? nx.t : w.t + 0.4); }
      // Beat Text MIM: từ nhấn (không phải số) nảy nhẹ ĐÚNG lúc được đọc -- chỉ transform, <=0.12s (Grok: to hơn là
      // kiểu "Hormozi bounce" engine tránh, và cắt dòng 62px).
      if (TH.pop && ACC.has(norm(w.w))) tl.fromTo(sp, { scale: 1 }, { scale: 1.06, duration: 0.06, yoyo: true, repeat: 1, ease: "power2.out", immediateRender: false }, w.t); });
    const nx = chunks[n + 1], t0 = CUM ? starts[n] : c[0].t - 0.06, t1 = !nx ? DUR : CUM ? starts[n + 1] : nx[0].t - 0.06;
    tl.set(box, { opacity: 1 }, t0); tl.set(box, { opacity: 0 }, t1); });
  { const hid = []; C.scenes.filter((s) => s.type === "question" || s.type === "zone3" || s.type === "loopcard" || (s.type === "quote" && s.mode === "karaoke") || s.loop).forEach((s) => { const l = hid[hid.length - 1]; if (l && s.t0 - l[1] < 0.02) l[1] = s.t1; else hid.push([s.t0, s.t1]); });   // gộp các cảnh ẩn phụ đề liền nhau (nếu không, mốc hiện lại của cảnh trước đè mốc ẩn của cảnh sau: phụ đề đáy lọt vào zone3)
    hid.forEach(([a, b]) => { tl.set("#caps", { opacity: 0 }, a - 0.01); tl.set("#caps", { opacity: 1 }, b); }); }

  window.__timelines = window.__timelines || {};
  if (C.hold_end > 0) {   // #913: khung cuối đứng yên -- timeline chính chỉ tua `tl` tới DUR rồi giữ nguyên tới hết video (tất định, seek được)
    const master = gsap.timeline({ paused: true });
    master.to(tl, { time: DUR, duration: DUR, ease: "none" }, 0);
    master.to({}, { duration: 0.001 }, C.dur - 0.001);
    window.__timelines["main"] = master;
  } else window.__timelines["main"] = tl;
})();
