/* Nghệ thuật hoá Long v3 (#674 P7): cảnh `desk` (bàn hiện vật). Chỉ được nạp ở HTML v3 (build_long.html_for(cv3=True)),
   NGAY TRƯỚC casewide.js: casewide gọi window.chartScenes({B, ...}) trước khi dựng cảnh, nên ta bọc hàm đó để thêm B.desk
   mà không sửa casewide.js (Long cũ không nạp file này -> render_key không đổi). Tất định: mọi chuyển động trên timeline GSAP
   tạm dừng, không số ngẫu nhiên / Date; góc xoay lấy từ bảng cố định theo thứ tự món.

   desk {title?, items:[{img, cap?, at?, rot?}], marks?:[{item, kind, at, text?, x?, y?}], bg?}
     items : 1-5 ảnh tư liệu đặt như in ra bàn (khung trắng, bóng đổ), rơi xuống lần lượt theo `at` (mặc định t0+0.3+0.45k)
     marks : kind "marker"  -> vạch dạ quang quét qua dòng chú thích `cap` của món (như registry marker-highlight)
             kind "circle"  -> vòng khoanh vẽ tay (x, y theo tỉ lệ 0-1 trong ảnh, mặc định giữa ảnh)
             kind "cursor"  -> con trỏ bay tới điểm (x, y), nhấp, hiện nhãn `text` (như registry cursor-annotate)
     Các hiệu ứng tự dựng bằng SVG/CSS, không tải gì từ registry. */
(function () {
  const prev = window.chartScenes;
  window.chartScenes = function (ctx) {
    if (prev) prev(ctx);
    const { B, tl, el, esc, px, common, W, H, C } = ctx;
    if (B.desk) return;
    const ROT = [-3.2, 2.4, -1.6, 3.0, -2.2];
    const SLOT = {   // [tâm x, tâm y, rộng hộp, cao hộp] theo số món
      1: [[960, 520, 1000, 640]],
      2: [[560, 540, 780, 560], [1360, 520, 780, 560]],
      3: [[430, 540, 560, 520], [960, 520, 560, 520], [1490, 560, 560, 520]],
      4: [[520, 330, 700, 330], [1400, 330, 700, 330], [520, 760, 700, 330], [1400, 760, 700, 330]],
      5: [[400, 330, 560, 330], [960, 330, 560, 330], [1520, 330, 560, 330], [680, 760, 640, 330], [1240, 760, 640, 330]],
    };
    const NS = "http://www.w3.org/2000/svg";
    const sv = (tag, at, parent) => { const n = document.createElementNS(NS, tag); Object.entries(at).forEach(([k, v]) => n.setAttribute(k, v)); parent.appendChild(n); return n; };
    const credit = (m) => (m && m.lic ? ("ẢNH: " + (m.pd ? "TƯ LIỆU · PHẠM VI CÔNG CỘNG" : (m.by ? m.by.toUpperCase().slice(0, 32) + " · " : "") + m.lic.toUpperCase())) : "");

    B.desk = (s, d) => {
      const items = (s.items || []).slice(0, 5), n = items.length;
      if (!n) throw new Error("desk: cần items[]");
      const slots = SLOT[n], t0 = s.t0, dur = Math.max(1, s.t1 - s.t0);
      if (s.bg) { const m = C.imgs[s.bg]; if (m) { const im = el("img", "abs", null, d); im.src = m.src; const k = Math.max(W / m.w, H / m.h);
        Object.assign(im.style, { width: px(m.w * k), height: px(m.h * k), left: px((W - m.w * k) / 2), top: px((H - m.h * k) / 2), filter: "blur(26px) brightness(.35)", opacity: 0.9 }); } }
      const table = el("div", "dsk", null, d);
      Object.assign(table.style, { position: "absolute", left: 0, top: 0, width: px(W), height: px(H), transformOrigin: "50% 50%",
        background: s.bg ? "radial-gradient(ellipse at 50% 38%, rgba(255,214,150,.20), rgba(0,0,0,.62) 78%)"
          : "radial-gradient(ellipse at 50% 38%, rgba(255,214,150,.30), rgba(0,0,0,0) 62%), repeating-linear-gradient(92deg, #2b1d12 0px, #33231a 46px, #281a10 47px, #2d1e14 112px), #1d130b" });
      tl.fromTo(table, { scale: 1.0 }, { scale: 1.035, duration: dur + 0.3, ease: "none", immediateRender: false }, t0 - 0.15);
      if (s.title) { const t = el("div", "mono", esc(s.title), d);
        Object.assign(t.style, { position: "absolute", left: "96px", top: "64px", fontSize: "30px", letterSpacing: ".2em", color: "rgba(255,236,200,.82)", whiteSpace: "nowrap", opacity: 0 });
        tl.to(t, { opacity: 1, duration: 0.4 }, t0 + 0.15); }
      const boxes = [];
      items.forEach((it, k) => {
        const m = C.imgs[it.img]; if (!m) throw new Error("desk: thiếu ảnh " + it.img);
        const [cx, cy, bw, bh] = slots[k], pad = 16, capH = it.cap ? 62 : 0, rot = it.rot ?? ROT[k % ROT.length];
        const f = Math.min((bw - 2 * pad) / m.w, (bh - 2 * pad - capH) / m.h), iw = Math.round(m.w * f), ih = Math.round(m.h * f);
        const card = el("div", "dsk-item", null, d);
        Object.assign(card.style, { position: "absolute", left: px(cx - iw / 2 - pad), top: px(cy - (ih + capH) / 2 - pad), width: px(iw + 2 * pad), height: px(ih + 2 * pad + capH),
          background: "#f3ead8", boxShadow: "0 22px 46px rgba(0,0,0,.55), 0 3px 8px rgba(0,0,0,.4)", opacity: 0, transformOrigin: "50% 50%" });
        const im = el("img", "", null, card); im.src = m.src;
        Object.assign(im.style, { position: "absolute", left: px(pad), top: px(pad), width: px(iw), height: px(ih), objectFit: "cover", filter: "sepia(.12) contrast(1.03)" });
        let hl = null;
        if (it.cap) { const cp = el("div", "mono", null, card);
          Object.assign(cp.style, { position: "absolute", left: px(pad), top: px(pad + ih + 8), width: px(iw), height: px(capH - 8), fontSize: "26px", lineHeight: "30px", color: "#2a2118", whiteSpace: "nowrap", overflow: "hidden" });
          hl = el("span", "", esc(it.cap), cp);
          Object.assign(hl.style, { backgroundImage: "linear-gradient(rgba(255,226,70,.85), rgba(255,226,70,.85))", backgroundRepeat: "no-repeat", backgroundPosition: "0 62%", backgroundSize: "0% 56%" });
          const cr = credit(m); if (cr) { const c2 = el("div", "mono", esc(cr), cp); Object.assign(c2.style, { fontSize: "15px", lineHeight: "20px", color: "#7a6a52", letterSpacing: ".08em" }); } }
        const at = it.at ?? t0 + 0.3 + 0.45 * k;
        tl.fromTo(card, { opacity: 0, y: -90, rotation: rot * 3, scale: 1.08 }, { opacity: 1, y: 0, rotation: rot, scale: 1, duration: 0.5, ease: "power3.out", immediateRender: false }, at);
        tl.fromTo(card, { x: 0 }, { x: k % 2 ? -14 : 14, duration: Math.max(0.5, s.t1 - at), ease: "none", immediateRender: false }, at + 0.5);   // trôi nhẹ, không khung chết
        boxes.push({ card, hl, cx, cy, iw, ih, pad, capH, top: cy - (ih + capH) / 2 });
      });
      // ---- dấu nhấn ----
      const layer = sv("svg", { viewBox: `0 0 ${W} ${H}`, width: W, height: H }, d);
      Object.assign(layer.style, { position: "absolute", left: 0, top: 0, pointerEvents: "none" });
      let cur = null, curX = W - 220, curY = H - 160;
      (s.marks || []).forEach((mk) => {
        const bx = boxes[mk.item ?? 0]; if (!bx) return;
        const px0 = bx.cx - bx.iw / 2 + (mk.x ?? 0.5) * bx.iw, py0 = bx.top + bx.pad + (mk.y ?? 0.5) * bx.ih;
        if (mk.kind === "marker") {
          if (bx.hl) tl.fromTo(bx.hl, { backgroundSize: "0% 56%" }, { backgroundSize: "100% 56%", duration: 0.7, ease: "power2.out", immediateRender: false }, mk.at);
        } else if (mk.kind === "circle") {
          const rx = (mk.rx ?? 0.22) * bx.iw, ry = (mk.ry ?? 0.22) * bx.ih;
          const p = sv("path", { d: `M ${px0 - rx} ${py0 + ry * 0.1} C ${px0 - rx} ${py0 - ry * 1.3}, ${px0 + rx} ${py0 - ry * 1.3}, ${px0 + rx * 1.06} ${py0} C ${px0 + rx} ${py0 + ry * 1.3}, ${px0 - rx * 1.1} ${py0 + ry * 1.2}, ${px0 - rx * 0.7} ${py0 - ry * 0.5}`,
            fill: "none", stroke: "#e2402d", "stroke-width": 7, "stroke-linecap": "round", pathLength: 1 }, layer);
          p.style.strokeDasharray = "1"; p.style.strokeDashoffset = "1";
          tl.to(p, { strokeDashoffset: 0, duration: 0.6, ease: "power2.inOut", immediateRender: false }, mk.at);
        } else if (mk.kind === "cursor") {
          if (!cur) { cur = sv("g", { opacity: 0 }, layer);
            sv("path", { d: "M0 0 L0 38 L10 29 L17 45 L25 41 L18 26 L31 26 Z", fill: "#fff", stroke: "#111", "stroke-width": 3, "stroke-linejoin": "round" }, cur);
            tl.set(cur, { x: curX, y: curY }, 0); }
          const arrive = mk.at;
          tl.fromTo(cur, { opacity: 0 }, { opacity: 1, duration: 0.2, immediateRender: false }, Math.max(t0, arrive - 0.75));
          tl.to(cur, { x: px0, y: py0, duration: 0.65, ease: "power2.inOut" }, arrive - 0.7);
          const rip = sv("circle", { cx: px0, cy: py0, r: 8, fill: "none", stroke: "#fbbf24", "stroke-width": 5, opacity: 0 }, layer);
          tl.fromTo(rip, { opacity: 1, attr: { r: 8 } }, { opacity: 0, attr: { r: 46 }, duration: 0.5, ease: "power2.out", immediateRender: false }, arrive);
          if (mk.text) { const wpx = [...mk.text].length * 21 + 44, lx = Math.min(W - wpx / 2 - 40, Math.max(wpx / 2 + 40, px0 + 40 + wpx / 2)), ly = Math.max(70, py0 - 70);
            const g = sv("g", { opacity: 0 }, layer);
            sv("rect", { x: lx - wpx / 2, y: ly - 28, width: wpx, height: 56, rx: 28, fill: "#0a1426", "fill-opacity": 0.94, stroke: "#fbbf24", "stroke-width": 3 }, g);
            const tx = sv("text", { x: lx, y: ly + 10, "text-anchor": "middle", fill: "#fde68a", "font-size": 28, "font-family": "JetBrains Mono, monospace", "font-weight": 700 }, g);
            tx.textContent = mk.text;
            tl.fromTo(g, { opacity: 0, y: 12 }, { opacity: 1, y: 0, duration: 0.3, ease: "power2.out", immediateRender: false }, arrive + 0.1); }
          curX = px0; curY = py0;
        }
      });
      common(s, d);
    };
  };
})();
