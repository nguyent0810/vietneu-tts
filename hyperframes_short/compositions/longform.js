/* ===== VIDEO DÀI: bố cục ảnh, sơ đồ dữ liệu, thẻ chương =====
   Nạp SAU engine.js và TRƯỚC HF.build(). engine.js gọi vào window.HF_LONG khi
   một câu có `visual` (sơ đồ), `media.layout` (bố cục ảnh khác ô mặc định của
   style), hoặc `chapter_no` (câu tiêu đề chương của video dài).

   Nguyên tắc (skill hyperframes-animation / faceless-explainer):
   - Không một bố cục cho cả video -- mỗi cảnh một việc, luân phiên bố cục.
   - Thứ gì trên sơ đồ cũng hiện ĐÚNG LÚC giọng đọc nhắc tới (bước `at` = số
     thứ tự câu, `word` = từ trong câu đó), không đổ hết ra ở giây đầu.
   - Mọi chuyển động nằm trên timeline GSAP đã pause -- tất định khi seek.
   - Sơ đồ vẽ từ dữ liệu plan (tên chi, quan hệ, ngũ hành) mà plan đã đối chiếu
     tay; file này không tự suy ra quan hệ nào. */
(function () {
  const NS = "http://www.w3.org/2000/svg";
  const el = (t, c, x) => HF.el(t, c, x);
  function sv(tag, attrs, parent) {
    const n = document.createElementNS(NS, tag);
    for (const k in attrs || {}) n.setAttribute(k, attrs[k]);
    if (parent) parent.appendChild(n);
    return n;
  }
  const CHI = ["Tý", "Sửu", "Dần", "Mão", "Thìn", "Tỵ", "Ngọ", "Mùi", "Thân", "Dậu", "Tuất", "Hợi"];
  const REL = {  // màu + nhãn mặc định của từng quan hệ
    xung: ["--lf-xung", "LỤC XUNG"], tamhinh: ["--lf-hinh", "TAM HÌNH"], tamhop: ["--lf-hop", "TAM HỢP"],
    luchop: ["--lf-luchop", "LỤC HỢP"], hai: ["--lf-hai", "LỤC HẠI"], pha: ["--lf-hinh", "LỤC PHÁ"],
    focus: ["--accent", ""],
  };
  const ELEM = ["Hỏa", "Thổ", "Kim", "Thủy", "Mộc"];  // theo chiều kim đồng hồ = vòng tương sinh
  const ELEM_COLOR = { "Mộc": "#5fae5a", "Hỏa": "#e05a47", "Thổ": "#d0a44c", "Kim": "#e6e1d3", "Thủy": "#4c86e0" };
  const ELEM_INK = { "Mộc": "#0b1130", "Hỏa": "#0b1130", "Thổ": "#0b1130", "Kim": "#0b1130", "Thủy": "#f3f6ff" };
  const css = (v) => getComputedStyle(document.documentElement).getPropertyValue(v).trim() || "#d4a93a";
  const clean = (s) => (s || "").replace(/\*\*/g, "").trim();
  const esc = (t) => String(t).replace(/&/g, "&amp;").replace(/</g, "&lt;");
  // Short dọc (1080x1920) chỉ mượn các cảnh chữ/minh hoạ; chuyển cảnh + không khí
  // giữ của riêng style short (đã chỉnh cho nhịp 30 giây).
  const PORTRAIT = document.documentElement.getAttribute("data-resolution") === "portrait";

  // Thời điểm của một bước: đầu câu `at` (+ lệch), hoặc lúc giọng đọc tới `word`.
  function when(ctx, step, fallback) {
    const L = step && step.at ? ctx.LINES[step.at - 1] : null;
    if (!L) return fallback;
    if (step.word) {
      const key = String(step.word).toLowerCase();   // yr số (2025) không được làm sập cả chương (Tam Tai ch02 22/12)
      const w = (L.words || []).find((x) => clean(x.w).toLowerCase().includes(key));
      if (w) return w.t;
    }
    return L.start + (step.offset != null ? step.offset : 0.3);
  }
  function drawOn(tl, path, at, dur, ease) {
    const len = path.getTotalLength ? path.getTotalLength() : 1000;
    path.style.strokeDasharray = `${len}`;
    tl.fromTo(path, { strokeDashoffset: len }, { strokeDashoffset: 0, duration: dur, ease: ease || "power2.inOut" }, at);
  }
  /* ---------- Bộ chọn đa dạng (kho hiệu ứng) ----------
     Mỗi họ hiệu ứng (chuyển cảnh, thẻ chương, bố cục, lối vào sơ đồ...) có
     nhiều biến thể. pick() lấy biến thể ÍT DÙNG NHẤT trong video, không bao
     giờ trùng lần ngay trước; hoà thì ưu tiên biến thể ít dùng ở 3–6 Long gần
     nhất cùng kênh (biến `vhist`, hf_batch_render đóng băng theo video), còn hoà
     nữa mới bốc bằng rng hạt giống theo nội dung video -- cùng video render lại
     ra y hệt, video khác ra tổ hợp khác. TALLY đếm biến thể thực dùng (kể cả
     biến thể plan ghi tay) -> hf_qa.long_variants -> sổ cái hình. */
  /* PICK_PURE_START */
  let R = () => 0.5, USED = {}, LINES_REF = [], HIST = {}, TALLY = {};
  function begin(LINES, V) {
    LINES_REF = LINES || [];
    const sig = LINES_REF.slice(0, 3).map((l) => (l.words || []).map((w) => w.w).join(" ")).join("|");
    R = HF.rng(HF.hashSeed(sig + "|" + LINES_REF.length));
    USED = {}; TALLY = {}; HIST = {};
    const vh = V && V.vhist;
    try { HIST = (typeof vh === "string" ? (vh ? JSON.parse(vh) : {}) : (vh || {})) || {}; } catch (e) { HIST = {}; }
  }
  function tallyOne(family, ch) { const t = TALLY[family] || (TALLY[family] = {}); t[ch] = (t[ch] || 0) + 1; }
  function pick(family, options) {
    const u = USED[family] || (USED[family] = { c: {}, last: null });
    let pool = options.filter((o) => o !== u.last);
    if (!pool.length) pool = options.slice();
    const lo = Math.min(...pool.map((o) => u.c[o] || 0));
    let cand = pool.filter((o) => (u.c[o] || 0) === lo);
    const h = HIST[family];
    if (h) {   // Long gần cùng kênh: ít dùng trước (không lịch sử -> y như cũ, cùng số lần gọi R())
      const hlo = Math.min(...cand.map((o) => h[o] || 0));
      cand = cand.filter((o) => (h[o] || 0) === hlo);
    }
    const ch = cand[Math.floor(R() * cand.length) % cand.length];
    u.c[ch] = (u.c[ch] || 0) + 1; u.last = ch;
    tallyOne(family, ch);
    return ch;
  }
  // Biến thể do plan chỉ định (spec.variant) thắng; không có thì để kho chọn.
  function variantOf(family, spec, options) {
    if (spec && spec.variant && options.includes(spec.variant)) { tallyOne(family, spec.variant); return spec.variant; }
    return pick(family, options);
  }
  function tally() { return JSON.parse(JSON.stringify(TALLY)); }
  /* PICK_PURE_END */

  // Co chữ theo bề rộng THẬT (cách core.js fitText, #887): hộp `box` chữ nowrap rộng hơn maxW px thì co cỡ chữ các
  // `texts` (tới min × cỡ gốc), vẫn quá thì cho xuống dòng trong maxW. Đo lúc dựng là đo bằng font dự phòng -> chạy lại
  // khi đúng webfont nạp xong (renderer chờ document.fonts.ready trước khung đầu). 17/12: nhãn chip vòng con giáp dài
  // "TUỔI TUẤT GẶP NĂM LỤC PHÁ..." tràn mép phải 345 px (cổng tràn chữ Long bắt được trên showreel).
  function fitWidth(box, maxW, texts, min = .55) {
    if (!box || !texts.length) return;
    const run = () => {
      const W = typeof maxW === "function" ? maxW() : maxW;
      texts.forEach((n) => { if (!n.dataset.f0) n.dataset.f0 = parseFloat(getComputedStyle(n).fontSize) || 0;
        n.style.fontSize = n.dataset.f0 + "px"; });
      box.style.whiteSpace = ""; box.style.maxWidth = "";
      let k = 1;
      for (let i = 0; i < 14 && box.offsetWidth > W && k > min; i++) {
        k = Math.max(min, k * Math.min(.97, W / box.offsetWidth));
        texts.forEach((n) => { n.style.fontSize = (n.dataset.f0 * k).toFixed(1) + "px"; });
      }
      if (box.offsetWidth > W) { box.style.whiteSpace = "normal"; box.style.maxWidth = W + "px"; }
    };
    run();
    if (typeof document !== "undefined" && document.fonts && document.fonts.load) {
      const cs = getComputedStyle(texts[0]);
      document.fonts.load(`${cs.fontStyle} ${cs.fontWeight} 100px ${cs.fontFamily}`, texts.map((n) => n.textContent).join(" ")).then(run, run);
    }
  }

  function title(parent, text, left, top) {
    if (!text) return null;
    const t = el("div", "lf-title", text);
    t.style.left = left + "px"; t.style.top = top + "px";
    parent.appendChild(t);
    return t;
  }

  const OVERLAY_OK = { ask: 1, timeline: 1, stat: 1, list: 1 };
  const cameraSpan = (ln, end, minimum = 1) => Math.max(ln.word_cut ? .001 : minimum, end - ln.start);
  function applyOverlay(st, ln) {
    const v = ln && ln.visual;
    if (!st || !v || !v.overlay || !OVERLAY_OK[v.type]) return false;
    st.classList.add("lf-overlay");
    const gid = ln.media_cont || (ln.media && ln.sentence_id);
    const clip = gid && typeof document !== "undefined" ? document.getElementById("mediaclip" + gid) : null;
    const ownerMedia = (ln.media && ln.media.src) ? ln.media
      : (ln.media_cont && LINES_REF[ln.media_cont - 1] && LINES_REF[ln.media_cont - 1].media) ? LINES_REF[ln.media_cont - 1].media
      : null;
    const src = v.src || (ownerMedia && ownerMedia.src) || "";
    if (!clip && src) {
      const bg = el("div", "lf-overlay-bg");
      bg.style.backgroundImage = `url(${src})`;
      st.insertBefore(bg, st.firstChild);
    }
    return true;
  }

  function holdCameraMove(tl, clip, ln) {
    if (!tl || !clip || !ln) return false;
    const step = Math.max(1, (Number(ln.sentence_id) || 1) - (Number(ln.media_cont) || 0));
    const dir = ((Number(ln.sentence_id) || 1) % 2) ? 1 : -1;
    const sTarget = Math.min(1.14, 1.035 + (step % 3) * 0.025);
    const xTarget = dir * (1.1 + (step % 2) * 0.75);
    const yTarget = (step % 2) ? -0.55 : 0.55;
    const dur = Math.max(0.6, (Number(ln.end) || (Number(ln.start) + 2)) - (Number(ln.start) || 0));
    tl.to(clip, { scale: sTarget, xPercent: xTarget, yPercent: yTarget, duration: dur, ease: "sine.inOut" }, ln.start);
    const fg = clip.dataset && clip.dataset.fg ? document.getElementById(clip.dataset.fg) : null;
    if (fg) {
      tl.to(fg, { scale: Math.min(1.18, sTarget + 0.02), xPercent: xTarget * 1.35, yPercent: yTarget, duration: dur, ease: "sine.inOut" }, ln.start);
    }
    return true;
  }

  /* ---------------- Bố cục ảnh ---------------- */
  const layouts = {
    // Ảnh tràn khung, tối dần xuống đáy để phụ đề đọc được.
    full: {
      build(inner) { inner.appendChild(el("div", "lf-full-shade")); },
    },
    // Ảnh bên trái, chữ bên phải -- gương của split.
    split_r: {
      build(inner, ln) {
        if (!(ln.key_parts || []).some((p) => p.hot)) return;
        const w = el("div", "lf-split lf-split-right card-box");
        const key = el("div", "lf-split-key", (ln.key_parts || []).filter((p) => p.hot).map((p) => p.t).join(" "));
        if (key.textContent.length > 26) key.classList.add("long");
        w.appendChild(key); w.appendChild(el("div", "lf-split-rule"));
        inner.appendChild(w);
      },
      enter(tl, inner, ln) {
        tl.fromTo(inner.querySelector(".lf-split-key"), { x: 90, opacity: 0 }, { x: 0, opacity: 1, duration: .6, ease: "power4.out" }, ln.start + .15);
        tl.fromTo(inner.querySelector(".lf-split-rule"), { width: 0 }, { width: 200, duration: .7, ease: "power2.out" }, ln.start + .35);
      },
      enterCont(tl, inner, ln) { this.enter(tl, inner, ln); },
      motion(tl, clip, ln, mEnd) {
        tl.fromTo(clip, { rotationY: 10, scale: 1, transformPerspective: 1900 },
          { rotationY: 3, scale: 1.04, duration: Math.max(1, mEnd - ln.start), ease: "sine.inOut" }, ln.start);
        return true;
      },
    },
    // Ảnh in có viền trắng, rơi xuống bàn nghiêng một chút rồi trôi chậm.
    polaroid: {
      build() {},
      motion(tl, clip, ln, mEnd) {
        const s = ln.sentence_id % 2 ? 1 : -1;
        const span = cameraSpan(ln, mEnd), enter = ln.word_cut ? Math.min(.9, span * .5) : .9;
        tl.fromTo(clip, { y: -120, rotation: -9 * s, scale: 1.08 }, { y: 0, rotation: -3 * s, scale: 1, duration: enter, ease: "power3.out" }, ln.start);
        tl.to(clip, { rotation: -1.5 * s, y: -10, duration: Math.max(.001, span - enter), ease: "sine.inOut" }, ln.start + enter);
        return true;
      },
    },
    // Ảnh là một tấm thẻ nghiêng trong không gian 3D, xoay chậm suốt khoảng giữ.
    card3d: {
      build() {},
      motion(tl, clip, ln, mEnd) {
        const s = ln.sentence_id % 2 ? 1 : -1;
        tl.fromTo(clip, { rotationY: -16 * s, rotationX: 7, scale: .93, transformPerspective: 1900 },
          { rotationY: -4 * s, rotationX: 2, scale: 1, duration: cameraSpan(ln, mEnd), ease: "sine.inOut" }, ln.start);
        return true;
      },
    },
    // Ảnh bên phải, ý chính của câu bên trái -- mỗi câu nối tiếp thay chữ.
    split: {
      build(inner, ln) {
        if (!(ln.key_parts || []).some((p) => p.hot)) return;
        const w = el("div", "lf-split card-box");
        const key = el("div", "lf-split-key", (ln.key_parts || []).filter((p) => p.hot).map((p) => p.t).join(" "));
        if (key.textContent.length > 26) key.classList.add("long");
        w.appendChild(key);
        w.appendChild(el("div", "lf-split-rule"));
        inner.appendChild(w);
      },
      enter(tl, inner, ln) {
        tl.fromTo(inner.querySelector(".lf-split-key"), { x: -90, opacity: 0 },
          { x: 0, opacity: 1, duration: .6, ease: "power4.out" }, ln.start + .15);
        tl.fromTo(inner.querySelector(".lf-split-rule"), { width: 0 }, { width: 200, duration: .7, ease: "power2.out" }, ln.start + .35);
      },
      enterCont(tl, inner, ln) { this.enter(tl, inner, ln); },
      motion(tl, clip, ln, mEnd) {
        tl.fromTo(clip, { rotationY: -10, scale: 1, transformPerspective: 1900 },
          { rotationY: -3, scale: 1.04, duration: cameraSpan(ln, mEnd), ease: "sine.inOut" }, ln.start);
        return true;
      },
    },
  };

  /* ---------------- Thẻ chương (5 biến thể) ---------------- */
  const CHAPTER_VARIANTS = ["zoom", "slam", "split", "roll", "depth"];
  const chapter = {
    build(inner, ln) {
      ln._chap = variantOf("chapter", ln, CHAPTER_VARIANTS);
      const w = el("div", "lf-chap lf-chap-" + ln._chap);
      if (ln.chapter_bg) {  // PR5: nền ảnh ESTAB mờ/tối sau thẻ chương (không chữ trần)
        const bg = el("img", "lf-chap-bg"); bg.src = ln.chapter_bg; bg.alt = ""; w.appendChild(bg);
      }
      const no = String(ln.chapter_no).padStart(2, "0");
      w.appendChild(el("div", "lf-chap-ghost", no));
      const lab = el("div", "lf-chap-no");
      if (ln._chap === "roll") {  // số chương lăn như đồng hồ cơ
        lab.appendChild(document.createTextNode("PHẦN "));
        const col = el("span", "lf-roll");
        const strip = el("span", "lf-roll-strip");
        for (let d = 0; d <= Number(no); d++) strip.appendChild(el("span", "", String(d).padStart(2, "0")));
        col.appendChild(strip); lab.appendChild(col);
      } else lab.textContent = "PHẦN " + no;
      w.appendChild(lab);
      const t = clean((ln.key_parts || []).map((p) => p.t).join(" ")).replace(/[.:;,]$/, "");
      const tt = el("div", "lf-chap-title");
      if (t.length > 34) tt.classList.add("long");
      if (ln._chap === "slam" || ln._chap === "roll") t.split(/\s+/).forEach((wd) => { const sp = el("span", "lf-word", wd); tt.appendChild(sp); });
      else tt.textContent = t;
      if (ln._chap === "depth") {  // chữ nổi khối: 6 lớp lùi sau, lớp trước cùng
        const stack = el("div", "lf-depth");
        for (let k = 6; k >= 1; k--) { const b = el("div", "lf-chap-title lf-depth-back", t); if (t.length > 34) b.classList.add("long");
          b.style.transform = `translate(${k * 3}px, ${k * 4}px)`; b.style.opacity = String(0.5 - k * 0.06); stack.appendChild(b); }
        stack.appendChild(tt); w.appendChild(stack);
      } else w.appendChild(tt);
      if (ln._chap === "split") { w.appendChild(el("div", "lf-bar lf-bar-a")); w.appendChild(el("div", "lf-bar lf-bar-b")); }
      w.appendChild(el("div", "lf-chap-rule"));
      inner.appendChild(w);
      inner._lf = { t };
    },
    enter(tl, inner, ln) {
      const t0 = ln.start, span = Math.max(1.5, ln.end - ln.start), v = ln._chap;
      const q = (c) => inner.querySelector(c);
      tl.fromTo(q(".lf-chap-ghost"), { scale: .82, opacity: 0 }, { scale: 1.08, opacity: .5, duration: span + .6, ease: "power1.out" }, t0);
      tl.fromTo(q(".lf-chap-no"), { x: -60, opacity: 0 }, { x: 0, opacity: 1, duration: .6, ease: "power4.out" }, t0 + .1);
      const title = inner.querySelector(".lf-depth > .lf-chap-title:last-child") || q(".lf-chap-title");
      if (v === "zoom") {  // zoom-through: chữ lao từ sau ra, nhoè 10px (cut-catalog)
        tl.fromTo(title, { opacity: 0, scale: .75, rotationX: 26, filter: "blur(10px)", transformPerspective: 1200 },
          { opacity: 1, scale: 1, rotationX: 0, filter: "blur(0px)", duration: .95, ease: "expo.out" }, t0 + .05);
      } else if (v === "slam") {  // từng chữ đập xuống, khung rung nhẹ ở chữ cuối
        const ws = inner.querySelectorAll(".lf-word");
        tl.fromTo(ws, { opacity: 0, scale: 1.9, filter: "blur(8px)" },
          { opacity: 1, scale: 1, filter: "blur(0px)", duration: .32, ease: "power4.out", stagger: .1 }, t0 + .05);
      } else if (v === "split") {  // hai thanh vàng tách ra, chữ lộ giữa
        tl.fromTo(title, { clipPath: "inset(50% 0% 50% 0%)" }, { clipPath: "inset(-40% 0% -40% 0%)", duration: .75, ease: "power3.inOut" }, t0 + .15);   // lề âm: giữ dấu chồng chữ hoa
        tl.fromTo(q(".lf-bar-a"), { y: 0, opacity: 1 }, { y: -95, opacity: .0, duration: .9, ease: "power3.inOut" }, t0 + .15);
        tl.fromTo(q(".lf-bar-b"), { y: 0, opacity: 1 }, { y: 95, opacity: .0, duration: .9, ease: "power3.inOut" }, t0 + .15);
      } else if (v === "roll") {  // số lăn, rồi tiêu đề gõ ra từng chữ
        const n = Number(ln.chapter_no) || 1;
        tl.fromTo(q(".lf-roll-strip"), { yPercent: 0 }, { yPercent: -100 * n / (n + 1), duration: .8, ease: "power3.out" }, t0 + .1);
        // Gõ theo TỪNG TỪ: xén ngang cả khối làm tiêu đề hai dòng lộ ra theo cột,
        // giữa chừng thấy mảnh chữ vô nghĩa ("NĂM ĐINI").
        const ws = inner.querySelectorAll(".lf-word");
        tl.fromTo(ws, { opacity: 0 }, { opacity: 1, duration: .01, stagger: Math.min(.14, 1.2 / Math.max(1, ws.length)) }, t0 + .5);
      } else {  // depth: khối chữ xoay vào từ bên, các lớp sau dày dần
        tl.fromTo(q(".lf-depth"), { rotationY: -38, opacity: 0, transformPerspective: 1400 },
          { rotationY: 0, opacity: 1, duration: 1.0, ease: "power3.out" }, t0 + .05);
      }
      tl.fromTo(q(".lf-chap-rule"), { width: 0 }, { width: 360, duration: .8, ease: "power2.out" }, t0 + .45);
    },
  };

  /* ---------------- Sơ đồ ---------------- */
  const visuals = {
    // Vòng 12 con giáp, Tý ở đỉnh như mặt đồng hồ; quan hệ vẽ lần lượt theo lời.
    wheel: {
      build(inner, ln) {
        const v = ln.visual, S = { steps: [] };
        const st = el("div", "lf-stage"); inner.appendChild(st);
        const wrap = el("div", "lf-wheel"); st.appendChild(wrap);
        const svg = sv("svg", { viewBox: "-500 -500 1000 1000" }, wrap);
        const deco = sv("g", {}, svg);
        sv("circle", { r: 462, fill: "none", stroke: "var(--lf-line)", "stroke-width": 3 }, deco);
        for (let k = 0; k < 72; k++) {
          const a = (k / 72) * Math.PI * 2, r1 = 462, r2 = k % 6 ? 448 : 432;
          sv("line", { x1: Math.cos(a) * r1, y1: Math.sin(a) * r1, x2: Math.cos(a) * r2, y2: Math.sin(a) * r2,
            stroke: "var(--lf-line)", "stroke-width": k % 6 ? 1.5 : 3 }, deco);
        }
        sv("circle", { r: 250, fill: "none", stroke: "var(--lf-line)", "stroke-width": 1.5, "stroke-dasharray": "6 12" }, deco);
        const relG = sv("g", {}, svg);
        const pos = {};
        CHI.forEach((c, k) => {
          const a = (-90 + k * 30) * Math.PI / 180;
          pos[c] = [Math.cos(a) * 360, Math.sin(a) * 360];
        });
        const nodes = {};
        CHI.forEach((c) => {
          const g = sv("g", { transform: `translate(${pos[c][0]},${pos[c][1]})` }, svg);
          const inG = sv("g", {}, g);
          const circ = sv("circle", { r: 66, class: "node-c" }, inG);
          const txt = sv("text", { class: "node-t" }, inG); txt.textContent = c;
          nodes[c] = { g: inG, circ, txt };
        });
        (v.steps || []).forEach((step) => {
          const color = css((REL[step.rel] || REL.focus)[0]);
          const pts = (step.chi || []).map((c) => pos[c]).filter(Boolean);
          let path = null;
          if (step.rel !== "focus" && pts.length >= 2) {
            const d = "M" + pts.map((p) => p.join(",")).join(" L") + (pts.length > 2 ? " Z" : "");
            path = sv("path", { d, class: "rel", stroke: color }, relG);
          }
          S.steps.push({ step, color, path });
        });
        S.wrap = wrap; S.deco = deco; S.nodes = nodes; S.st = st;
        S.title = title(st, v.title || "VÒNG 12 CON GIÁP", 1090, 96);
        const legend = el("div", "lf-legend"); st.appendChild(legend);
        let row = 0;
        S.steps.forEach((s) => {
          const label = s.step.label || (REL[s.step.rel] || REL.focus)[1];
          if (!label) return;
          const chip = el("div", "lf-chip");
          chip.style.top = (row++ * 128) + "px";
          const bar = el("div", "bar"); bar.style.background = s.color;
          const box = el("div", "");
          const t1 = el("div", "t1", label); t1.style.color = s.color;
          box.appendChild(t1); box.appendChild(el("div", "t2", (s.step.chi || []).join(" – ")));
          chip.appendChild(bar); chip.appendChild(box);
          legend.appendChild(chip); s.chip = chip;
          fitWidth(chip, () => legend.clientWidth || 720, [t1, box.lastChild]);   // bề rộng THẬT của .lf-legend (Long 720, Short khác)
        });
        inner._lf = S;
      },
      enter(tl, inner, ln, ctx) {
        const S = inner._lf, v = ln.visual, t0 = ln.start, span = Math.max(2, ctx.until - t0);
        const nodeGs = Object.values(S.nodes).map((n) => n.g);
        const how = variantOf("wheel", v, ["tilt", "assemble", "spin"]);
        if (how === "tilt") {  // mặt đồng hồ nằm ngửa trong không gian 3D rồi dựng lên
          tl.fromTo(S.wrap, { rotationX: 62, rotationZ: -24, scale: .72, opacity: 0, transformPerspective: 1600 },
            { rotationX: 0, rotationZ: 0, scale: 1, opacity: 1, duration: 1.5, ease: "power3.out" }, t0);
          tl.fromTo(nodeGs, { scale: 0, transformOrigin: "50% 50%" },
            { scale: 1, duration: .6, ease: "expo.out", stagger: .045 }, t0 + .35);
        } else if (how === "assemble") {  // mười hai chi bay từ tâm ra đúng vị trí trên vòng
          tl.fromTo(S.wrap, { opacity: 0 }, { opacity: 1, duration: .4 }, t0);
          CHI.forEach((c, k) => {
            const a = (-90 + k * 30) * Math.PI / 180;
            tl.fromTo(S.nodes[c].g, { x: -Math.cos(a) * 360, y: -Math.sin(a) * 360, scale: .3 },
              { x: 0, y: 0, scale: 1, duration: .8, ease: "expo.out" }, t0 + .15 + k * .05);
          });
          tl.fromTo(S.deco, { scale: .6, svgOrigin: "0 0", opacity: 0 }, { scale: 1, opacity: 1, duration: 1.2, ease: "power3.out" }, t0 + .1);
        } else {  // spin: cả vòng xoay vào như bánh la bàn, dừng có đà
          tl.fromTo(S.wrap, { rotation: -150, scale: .55, opacity: 0 },
            { rotation: 0, scale: 1, opacity: 1, duration: 1.4, ease: "power3.out" }, t0);
          tl.fromTo(nodeGs, { scale: 0, transformOrigin: "50% 50%" },
            { scale: 1, duration: .5, ease: "expo.out", stagger: { each: .035, from: "random" } }, t0 + .6);
        }
        tl.fromTo(S.deco, { rotation: 0, svgOrigin: "0 0" }, { rotation: 14, duration: span, ease: "none" }, t0);
        tl.fromTo(S.st, { scale: 1 }, { scale: 1.035, duration: span, ease: "none" }, t0);
        if (S.title) tl.fromTo(S.title, { opacity: 0, y: 16 }, { opacity: 1, y: 0, duration: .6 }, t0 + .5);
        if (v.focus && S.nodes[v.focus]) {
          const n = S.nodes[v.focus];
          tl.to(n.circ, { fill: css("--accent"), duration: .5 }, t0 + 1.1);
          tl.to(n.txt, { fill: "#0b1130", duration: .5 }, t0 + 1.1);
          tl.to(n.g, { scale: 1.16, duration: .45, ease: "expo.out" }, t0 + 1.1);
        }
        let prev = [];
        S.steps.forEach((s, k) => {
          const t = when(ctx, s.step, t0 + 1.4 + k * 1.2);
          prev.forEach((p) => {
            if (p.path) tl.to(p.path, { opacity: .28, duration: .45 }, t);
            if (p.chip) tl.to(p.chip, { opacity: .45, duration: .45 }, t);
          });
          if (s.path) drawOn(tl, s.path, t, 1.0);
          (s.step.chi || []).forEach((c) => {
            const n = S.nodes[c]; if (!n) return;
            tl.to(n.circ, { fill: s.color, stroke: s.color, duration: .4 }, t + .2);
            tl.to(n.txt, { fill: "#0b1130", duration: .4 }, t + .2);
            tl.fromTo(n.g, { scale: 1 }, { scale: 1.08, duration: .4, ease: "power2.inOut", yoyo: true, repeat: 1 }, t + .2);
          });
          if (s.chip) tl.fromTo(s.chip, { x: 80, opacity: 0 }, { x: 0, opacity: 1, duration: .55, ease: "power4.out" }, t + .1);
          prev.push(s);
        });
      },
    },

    // Ngũ hành: vòng tương sinh + sao tương khắc; mỗi bước là một thẻ năm sinh
    // lật 3D bên trái và mũi tên quan hệ vẽ ra bên phải.
    elements: {
      build(inner, ln) {
        const v = ln.visual, S = { steps: [] };
        const st = el("div", "lf-stage"); inner.appendChild(st);
        const wrap = el("div", "lf-elem"); st.appendChild(wrap);
        const svg = sv("svg", { viewBox: "-420 -420 840 840" }, wrap);
        const pos = {};
        ELEM.forEach((e, k) => {
          const a = (-90 + k * 72) * Math.PI / 180;
          pos[e] = { x: Math.cos(a) * 300, y: Math.sin(a) * 300, a: -90 + k * 72 };
        });
        const base = sv("g", {}, svg);
        S.ring = sv("circle", { r: 300, class: "base", "stroke-dasharray": "4 10" }, base);
        const star = ELEM.map((e, k) => pos[ELEM[(k * 2) % 5]]);
        S.star = sv("path", { d: "M" + star.map((p) => `${p.x},${p.y}`).join(" L") + " Z", class: "base", opacity: .45 }, base);
        const arrows = sv("g", {}, svg);
        const nodes = {};
        ELEM.forEach((e) => {
          const g = sv("g", { transform: `translate(${pos[e].x},${pos[e].y})` }, svg);
          const inG = sv("g", {}, g);
          sv("circle", { r: 86, fill: ELEM_COLOR[e], opacity: .95 }, inG);
          const t = sv("text", { class: "el-t", fill: ELEM_INK[e] }, inG); t.textContent = e;
          nodes[e] = inG;
        });
        if (v.year && pos[v.year.element]) {
          const p = pos[v.year.element];
          S.halo = sv("circle", { cx: p.x, cy: p.y, r: 112, fill: "none", stroke: css("--accent"),
            "stroke-width": 5, "stroke-dasharray": "14 12" }, svg);
          const lab = el("div", "lf-yearlabel", v.year.label || "");
          lab.style.left = (1010 + 420 + p.x - 150) + "px"; lab.style.top = (40 + 420 + p.y + 130) + "px";
          st.appendChild(lab); S.yearLabel = lab;
        }
        (v.steps || []).forEach((step) => {
          const a = pos[step.from], b = pos[step.to];
          const color = ELEM_COLOR[step.from] || css("--accent");
          let path = null, head = null;
          if (step.kind === "hoa" && a) {
            path = sv("circle", { cx: a.x, cy: a.y, r: 118, fill: "none", stroke: color, "stroke-width": 10 }, arrows);
          } else if (a && b) {
            let p1, p2, dir;
            if (step.kind === "sinh") {  // cung tròn theo vòng sinh, chừa chỗ cho hai nút
              const a1 = (a.a + 19) * Math.PI / 180, a2 = (a.a + 72 - 19) * Math.PI / 180;
              p1 = [Math.cos(a1) * 300, Math.sin(a1) * 300]; p2 = [Math.cos(a2) * 300, Math.sin(a2) * 300];
              path = sv("path", { d: `M${p1} A300 300 0 0 1 ${p2}`, class: "arrow", stroke: color }, arrows);
              dir = (a.a + 72 - 19 + 90);
            } else {  // tương khắc: dây cung thẳng
              const dx = b.x - a.x, dy = b.y - a.y, L = Math.hypot(dx, dy), u = [dx / L, dy / L];
              p1 = [a.x + u[0] * 100, a.y + u[1] * 100]; p2 = [b.x - u[0] * 108, b.y - u[1] * 108];
              path = sv("path", { d: `M${p1} L${p2}`, class: "arrow", stroke: color }, arrows);
              dir = Math.atan2(dy, dx) * 180 / Math.PI;
            }
            head = sv("path", { d: "M-2,-16 L26,0 L-2,16 Z", fill: color,
              transform: `translate(${p2[0]},${p2[1]}) rotate(${dir})` }, arrows);
          }
          const card = el("div", "lf-card");
          const c = step.card || {};
          card.appendChild(el("div", "yr", c.yr || ""));
          card.appendChild(el("div", "sub", c.sub || ""));
          card.appendChild(el("div", "note", c.note || ""));
          if (step.pill) { const pl = el("div", "pill", step.pill); pl.style.background = color; card.appendChild(pl); }
          st.appendChild(card);
          S.steps.push({ step, path, head, card, color });
        });
        S.wrap = wrap; S.nodes = nodes; S.st = st;
        S.title = title(st, v.title || "NGŨ HÀNH NẠP ÂM", 150, 124);
        inner._lf = S;
      },
      enter(tl, inner, ln, ctx) {
        const S = inner._lf, t0 = ln.start, span = Math.max(2, ctx.until - t0);
        if (variantOf("elements", ln.visual, ["swing", "rise"]) === "swing") {
          tl.fromTo(S.wrap, { rotationY: -40, scale: .8, opacity: 0, transformPerspective: 1700 },
            { rotationY: 0, scale: 1, opacity: 1, duration: 1.3, ease: "power3.out" }, t0);
        } else {  // ngũ hành trồi lên từ đáy khung, nghiêng về phía người xem
          tl.fromTo(S.wrap, { y: 260, rotationX: 40, opacity: 0, transformPerspective: 1700 },
            { y: 0, rotationX: 0, opacity: 1, duration: 1.2, ease: "expo.out" }, t0);
        }
        tl.fromTo(Object.values(S.nodes), { scale: 0, transformOrigin: "50% 50%" },
          { scale: 1, duration: .6, ease: "power3.out", stagger: .08 }, t0 + .3);
        drawOn(tl, S.ring, t0 + .4, 1.2); drawOn(tl, S.star, t0 + .9, 1.4);
        if (S.halo) tl.fromTo(S.halo, { rotation: 0, svgOrigin: `${S.halo.getAttribute("cx")} ${S.halo.getAttribute("cy")}`, opacity: 0 },
          { rotation: 90, opacity: 1, duration: span, ease: "none" }, t0 + .8);
        if (S.yearLabel) tl.fromTo(S.yearLabel, { opacity: 0, y: 10 }, { opacity: 1, y: 0, duration: .5 }, t0 + 1.0);
        if (S.title) tl.fromTo(S.title, { opacity: 0, y: 16 }, { opacity: 1, y: 0, duration: .6 }, t0 + .4);
        S.steps.forEach((s) => gsap.set(s.card, { opacity: 0 }));
        let prev = null, prevYr = null;
        S.steps.forEach((s, k) => {
          const t = when(ctx, s.step, t0 + 1.5 + k * 1.5);
          if (prev) {
            tl.to(prev.card, { rotationY: 70, opacity: 0, duration: .4, ease: "power2.in", transformPerspective: 1400 }, t - .1);
            if (prev.path) tl.to([prev.path, prev.head].filter(Boolean), { opacity: 0, duration: .4 }, t);
          }
          tl.fromTo(s.card, { rotationY: -80, opacity: 0, transformPerspective: 1400 },
            { rotationY: 0, opacity: 1, duration: .75, ease: "power3.out" }, t + .15);
          const yrEl = s.card.querySelector(".yr"), target = parseInt(s.step.card && s.step.card.yr, 10);
          if (!isNaN(target)) {  // đếm số năm tới giá trị thật
            const o = { v: prevYr != null ? prevYr : target - 24 };
            tl.to(o, { v: target, duration: .9, ease: "power2.out",
              onUpdate: () => { yrEl.textContent = String(Math.round(o.v)); } }, t + .15);
            prevYr = target;
          }
          if (s.path) drawOn(tl, s.path, t + .35, .9);
          if (s.head) tl.fromTo(s.head, { opacity: 0, scale: 0, transformOrigin: "50% 50%" },
            { opacity: 1, scale: 1, duration: .3, ease: "expo.out" }, t + 1.15);
          [s.step.from, s.step.to].forEach((e) => {
            if (S.nodes[e]) tl.fromTo(S.nodes[e], { scale: 1 }, { scale: 1.08, duration: .4, yoyo: true, repeat: 1, ease: "power2.inOut" }, t + .5);
          });
          prev = s;
        });
      },
    },

    // Hàng thẻ năm sinh lật vào đúng lúc giọng đọc nói tới năm đó.
    years: {
      build(inner, ln) {
        const row = el("div", "lf-years");
        const cards = (ln.visual.items || []).map((it) => {
          const c = el("div", "lf-ycard");
          c.appendChild(el("div", "yr", it.yr || ""));
          if (it.sub) c.appendChild(el("div", "sub", it.sub));
          if (it.note) c.appendChild(el("div", "note", it.note));
          row.appendChild(c);
          return c;
        });
        if (cards.length > 3) row.classList.add("many");
        inner.appendChild(row);
        inner._lf = { cards };
      },
      enter(tl, inner, ln, ctx) {
        const S = inner._lf, items = ln.visual.items || [];
        const how = variantOf("years", ln.visual, ["flip", "deal", "count"]);
        let last = ln.start;
        S.cards.forEach((c, k) => {
          const it = items[k];
          const t = when(ctx, { at: it.at || ln.sentence_id, word: it.word || it.yr }, ln.start + .3 + k * .45);
          const at = Math.max(ln.start, t - .15);
          last = Math.max(last, t);
          if (how === "flip") {  // lật 3D đúng lúc nghe năm đó
            tl.fromTo(c, { rotationY: -95, opacity: 0, y: 40, transformPerspective: 1400 },
              { rotationY: 0, opacity: 1, y: 0, duration: .8, ease: "power3.out" }, at);
          } else if (how === "deal") {  // chia bài: bay ra từ một xấp ở giữa đáy khung
            tl.fromTo(c, { x: (S.cards.length / 2 - k - .5) * 330, y: 360, rotation: -14 + k * 7, opacity: 0 },
              { x: 0, y: 0, rotation: 0, opacity: 1, duration: .75, ease: "power3.out" }, at);
          } else {  // đếm: thẻ nở ra, con số chạy tới năm thật
            tl.fromTo(c, { scale: .6, opacity: 0 }, { scale: 1, opacity: 1, duration: .5, ease: "power3.out" }, at);
            const yrEl = c.querySelector(".yr"), target = parseInt(it.yr, 10);
            if (!isNaN(target)) {
              const o = { v: target - 36 };
              tl.to(o, { v: target, duration: .9, ease: "power3.out", onUpdate: () => { yrEl.textContent = String(Math.round(o.v)); } }, at);
            }
          }
        });
        const idle = Math.max(1, ctx.until - last - .9);
        S.cards.forEach((c, k) => tl.to(c, { y: k % 2 ? 10 : -10, duration: idle, ease: "sine.inOut" }, last + .9));
      },
    },

    // Danh sách đánh số: từng mục bật vào theo câu, mục cũ lùi mờ.
    list: {
      build(inner, ln) {
        const st = el("div", "lf-stage"); applyOverlay(st, ln); inner.appendChild(st);
        const box = el("div", "lf-list"); st.appendChild(box);
        const items = ln.visual.items || [];
        const H = Math.min(130, Math.floor((640 - 22 * (items.length - 1)) / Math.max(1, items.length)));
        const rows = items.map((it, k) => {
          const r = el("div", "lf-item");
          const off = Math.max(0, (640 - (items.length * (H + 22) - 22)) / 2);
          r.style.top = (off + k * (H + 22)) + "px"; r.style.height = H + "px";
          r.appendChild(el("div", "no", String(k + 1)));
          r.appendChild(el("div", "tx", it.text || ""));
          box.appendChild(r);
          return r;
        });
        inner._lf = { rows, title: title(st, ln.visual.title, 260, 124) };
      },
      enter(tl, inner, ln, ctx) {
        const S = inner._lf, items = ln.visual.items || [];
        if (S.title) tl.fromTo(S.title, { opacity: 0, y: 14 }, { opacity: 1, y: 0, duration: .5 }, ln.start + .1);
        const how = variantOf("list", { ...ln.visual, variant: ln.visual.variant || (ln.text_effect || {}).list }, ["cascade", "stack", "spotlight"]);
        if (how === "spotlight")  // cả danh sách hiện mờ sẵn, câu nào nói tới thì mục đó sáng lên
          // Phải xong TRƯỚC lần làm sáng đầu tiên (đầu câu + .3s): tween mờ kết
          // thúc sau sẽ ghi đè mục đang được đọc về lại mờ.
          tl.fromTo(S.rows, { opacity: 0, y: 20 }, { opacity: .32, y: 0, duration: .24, stagger: .02, ease: "power2.out" }, ln.start);
        else S.rows.forEach((r) => gsap.set(r, { opacity: 0 }));
        S.rows.forEach((r, k) => {
          const t = when(ctx, items[k], ln.start + .4 + k * .8);
          if (k) tl.to(S.rows.slice(0, k), { opacity: how === "spotlight" ? .32 : .45, scale: 1, duration: .4 }, t);
          if (how === "cascade") {
            tl.fromTo(r, { x: -120, rotationY: -22, opacity: 0, transformPerspective: 1400 },
              { x: 0, rotationY: 0, opacity: 1, duration: .7, ease: "power4.out" }, t);
          } else if (how === "stack") {  // bật lên từ đáy như lò xo
            tl.fromTo(r, { y: 220, opacity: 0, scale: .9 }, { y: 0, opacity: 1, scale: 1, duration: .6, ease: "power3.out" }, t);
          } else {
            tl.to(r, { opacity: 1, scale: 1.04, duration: .45, ease: "power2.out" }, t);
          }
          if (how !== "spotlight")  // spotlight: số thứ tự có sẵn, cả danh sách đọc được ngay
            tl.fromTo(r.querySelector(".no"), { scale: 0 }, { scale: 1, duration: .45, ease: "expo.out" }, t + .12);
        });
      },
    },
  };

  // Dòng thời gian: các mốc năm trên một trục, một điểm sáng chạy tới từng mốc
  // đúng lúc được đọc (spatial-pan-stations, rút gọn một khung).
  visuals.timeline = {
    build(inner, ln) {
      const v = ln.visual, items = v.items || [];
      const st = el("div", "lf-stage"); applyOverlay(st, ln); inner.appendChild(st);
      const box = el("div", "lf-tl"); st.appendChild(box);
      box.appendChild(el("div", "lf-tl-axis"));
      const dot = el("div", "lf-tl-dot"); box.appendChild(dot);
      // Khung dọc: trục DỌC, mốc xếp từ trên xuống, số lớn bên phải trục.
      if (PORTRAIT) box.classList.add("vert");
      const W = PORTRAIT ? 780 : 1500, gap = items.length > 1 ? W / (items.length - 1) : 0;
      const marks = items.map((it, k) => {
        const m = el("div", "lf-tl-mark" + (it.now ? " now" : ""));
        if (PORTRAIT) m.style.top = (k * gap) + "px"; else m.style.left = (k * gap) + "px";
        const up = PORTRAIT ? true : k % 2 === 0;
        m.appendChild(el("div", "pin"));
        const lab = el("div", "lab " + (up ? "up" : "down"));
        lab.appendChild(el("div", "yr", it.yr || ""));
        if (it.label) lab.appendChild(el("div", "sub", it.label));
        m.appendChild(lab); box.appendChild(m);
        return m;
      });
      inner._lf = { box, dot, marks, gap, title: title(st, v.title, 210, 124) };
    },
    enter(tl, inner, ln, ctx) {
      const S = inner._lf, items = ln.visual.items || [];
      if (S.title) tl.fromTo(S.title, { opacity: 0, y: 14 }, { opacity: 1, y: 0, duration: .5 }, ln.start + .1);
      const vert = S.box.classList.contains("vert");
      tl.fromTo(S.box.querySelector(".lf-tl-axis"), vert ? { scaleY: 0, transformOrigin: "50% 0%" } : { scaleX: 0, transformOrigin: "0% 50%" },
        vert ? { scaleY: 1, duration: 1.0, ease: "power3.inOut" } : { scaleX: 1, duration: 1.0, ease: "power3.inOut" }, ln.start);
      tl.fromTo(S.dot, { opacity: 0, x: 0 }, { opacity: 1, duration: .3 }, ln.start + .5);
      S.marks.forEach((m, k) => {
        const t = when(ctx, { at: items[k].at || ln.sentence_id, word: items[k].word || items[k].yr }, ln.start + .6 + k * .6);
        tl.to(S.dot, vert ? { y: k * S.gap, duration: .55, ease: "power3.inOut" } : { x: k * S.gap, duration: .55, ease: "power3.inOut" }, t - .3);
        tl.fromTo(m.querySelector(".pin"), vert ? { scaleX: 0 } : { scaleY: 0 }, vert ? { scaleX: 1, duration: .35, ease: "power3.out" } : { scaleY: 1, duration: .35, ease: "power3.out" }, t);
        tl.fromTo(m.querySelector(".lab"), vert ? { opacity: 0, x: 40 } : { opacity: 0, y: m.querySelector(".up") ? 30 : -30 },
          { opacity: 1, x: 0, y: 0, duration: .5, ease: "power3.out" }, t + .05);
      });
    },
  };

  // So sánh hai vế: hai thẻ mở như cuốn sách (split-tilt-cards).
  visuals.compare = {
    build(inner, ln) {
      if (KINETIC.take(inner, ln, "compare")) return;
      const v = ln.visual, st = el("div", "lf-stage lf-cmp"); inner.appendChild(st);
      const mk = (side, d) => {
        const c = el("div", "lf-cmp-card " + side);
        if (d.eyebrow) c.appendChild(el("div", "eb", d.eyebrow));
        c.appendChild(el("div", "hd", d.title || ""));
        if (d.body) c.appendChild(el("div", "bd", d.body));
        if (d.badge) c.appendChild(el("div", "badge", d.badge));
        st.appendChild(c); return c;
      };
      inner._lf = { L: mk("left", v.left || {}), Rt: mk("right", v.right || {}), title: title(st, v.title, 210, 124) };
    },
    enter(tl, inner, ln, ctx) {
      if (inner._kin) { KINETIC.play(tl, inner, ln, ctx); return; }
      const S = inner._lf, v = ln.visual;
      if (S.title) tl.fromTo(S.title, { opacity: 0 }, { opacity: 1, duration: .5 }, ln.start + .1);
      const tL = when(ctx, v.left, ln.start + .2), tR = when(ctx, v.right, ln.start + 1.2);
      tl.fromTo(S.L, { x: -260, rotationY: 34, opacity: 0, transformPerspective: 1600 },
        { x: 0, rotationY: 12, opacity: 1, duration: .8, ease: "power3.out" }, tL);
      tl.fromTo(S.Rt, { x: 260, rotationY: -34, opacity: 0, transformPerspective: 1600 },
        { x: 0, rotationY: -12, opacity: 1, duration: .8, ease: "power3.out" }, tR);
      [S.L, S.Rt].forEach((c, k) => {
        const b = c.querySelector(".badge");
        if (b) tl.fromTo(b, { scale: 0 }, { scale: 1, duration: .45, ease: "expo.out" }, (k ? tR : tL) + .7);
      });
      tl.to(S.L, { y: -8, duration: Math.max(1, ctx.until - tR - 1), ease: "sine.inOut" }, tR + .9);
      tl.to(S.Rt, { y: 8, duration: Math.max(1, ctx.until - tR - 1), ease: "sine.inOut" }, tR + .9);
    },
  };

  // Một con số lớn đếm lên cùng vòng tiến độ (dataviz-countup).
  visuals.stat = {
    build(inner, ln) {
      if (KINETIC.take(inner, ln, "stat")) return;
      const v = ln.visual, st = el("div", "lf-stage lf-stat"); applyOverlay(st, ln); inner.appendChild(st);
      const svg = sv("svg", { viewBox: "-260 -260 520 520", class: "ring" }, st);
      sv("circle", { r: 230, class: "track" }, svg);
      const arc = sv("circle", { r: 230, class: "arc", transform: "rotate(-90)" }, svg);
      const isIntro = ln.start === 0;
      const target = Number(v.value) || 0, suf = v.suffix || "";
      const plain = v.plain ?? (/NĂM/i.test(v.label || "") || (!suf && Number.isInteger(target) && target >= 1000 && target <= 2100 && !/NGƯỜI|NGỰA|ĐỒNG|TRIỆU|VẠN|CHỮ|TIẾNG|BÀI|LẦN|NGÀY|MÉT|KM/i.test(v.label || "")));
      const startVal = isIntro ? (v.start_val != null ? Number(v.start_val) : Math.max(1, Math.round(target * 0.15))) : 0;
      const initN = isIntro ? String(startVal) : String(v.value);
      const num = el("div", "num", (plain ? initN : initN.replace(/\B(?=(\d{3})+(?!\d))/g, ".")) + suf);
      if (num.textContent.length > 5) num.style.fontSize = "96px";
      const lab = el("div", "lab", v.label || "");
      st.appendChild(num); st.appendChild(lab);
      if (v.suffix) num.setAttribute("data-suffix", v.suffix);
      inner._lf = { arc, num, lab, isIntro, startVal, target, suf, plain };
    },
    enter(tl, inner, ln, ctx) {
      if (inner._kin) { KINETIC.play(tl, inner, ln, ctx); return; }
      // Đếm từ đầu câu và CHẠM đích đúng lúc giọng đọc tới con số -- chờ tới lúc đọc
      // mới bắt đầu thì vòng trống ~2 giây (hook short mất khung đầu).
      const S = inner._lf, v = ln.visual, land = when(ctx, v, ln.start + .3);
      const t = ln.start + .1, cnt = Math.max(1.4, land + .5 - t);
      const o = { v: S.startVal || 0 };
      if (S.isIntro) {
        tl.set(S.num, { opacity: 1, scale: 1 }, 0);
        tl.to(o, { v: S.target, duration: cnt + .1, ease: "power2.out", onUpdate: () => { const n = String(Math.round(o.v)); S.num.textContent = (S.plain ? n : n.replace(/\B(?=(\d{3})+(?!\d))/g, ".")) + S.suf; } }, 0);
        drawOn(tl, S.arc, 0, cnt + .1, "power2.out");
        tl.fromTo(S.lab, { y: 24, opacity: 0 }, { y: 0, opacity: 1, duration: .5, ease: "power3.out" }, land);
      } else if (ctx && ctx.V && ctx.V.mp === "v2") {
        // motion v2 (#728 counter): số CHẠM đích đúng lúc giọng đọc tới (trước đây bò thêm 0,5 s), rồi trôi chậm tới
        // hết cảnh -- không khung chết. Không nảy (tests/test_longform_motion_spec: thẻ không nảy).
        const land2 = Math.max(t + .6, land), cnt2 = land2 - t, hold = Math.max(.3, (ctx.until || ln.end) - land2);
        drawOn(tl, S.arc, t, cnt2, "power2.out");
        tl.to(o, { v: S.target, duration: cnt2, ease: "power3.out", onUpdate: () => { const n = String(Math.round(o.v)); S.num.textContent = (S.plain ? n : n.replace(/\B(?=(\d{3})+(?!\d))/g, ".")) + S.suf; } }, t);
        tl.fromTo(S.num, { scale: .7, opacity: 0 }, { scale: 1, opacity: 1, duration: .45, ease: "power3.out" }, t);
        tl.fromTo(S.num, { scale: 1 }, { scale: 1.025, duration: hold, ease: "none", immediateRender: false }, Math.max(t + .45, land2));
        tl.fromTo(S.lab, { y: 24, opacity: 0 }, { y: 0, opacity: 1, duration: .4, ease: "power3.out" }, Math.max(t, land2 - .12));
      } else {
        drawOn(tl, S.arc, t, cnt, "power2.out");
        tl.to(o, { v: S.target, duration: cnt, ease: "power2.out", onUpdate: () => { const n = String(Math.round(o.v)); S.num.textContent = (S.plain ? n : n.replace(/\B(?=(\d{3})+(?!\d))/g, ".")) + S.suf; } }, t);
        tl.fromTo(S.num, { scale: .7, opacity: 0 }, { scale: 1, opacity: 1, duration: .6, ease: "power3.out" }, t);
        tl.fromTo(S.lab, { y: 24, opacity: 0 }, { y: 0, opacity: 1, duration: .5, ease: "power3.out" }, land);
      }
    },
  };

  /* ---------- Chuyển cảnh (6 biến thể) ----------
     Luật chọn: vào thẻ chương = đổi phần -> zoom-through / iris (cut-catalog:
     state change). Cảnh cũ có ảnh bên dưới -> chỉ dùng loại kéo ảnh đi cùng
     (blur trên ảnh sẽ đè filter màu của kênh). Còn lại chọn trong cả kho. */
  function transition(tl, oldS, newS, T, ctx) {
    const newCine = ctx && ctx.newLn && ctx.newLn.media && (ctx.newLn.media.cine || ctx.newLn.media.pan);
    const oldCine = !!(ctx && ctx.oldClip && ctx.oldClip.dataset && (ctx.oldClip.dataset.cine || ctx.oldClip.dataset.pan));
    // motion v2 (plan "motion_policy": "v2", hf_motion_v2): lớp CHỮ của cảnh cũ thoát nhanh 0,13 s trong khi ảnh
    // mờ chéo mềm (#728); cảnh không có lý do thì CẮT (crossfade 0,3 s), kho push/zoom/wipe/iris chỉ khi bridge ghi tr="fx".
    const MV2 = !!(ctx && ctx.V && ctx.V.mp === "v2");
    if (newCine) {
      const tCut = ctx.newLn.start;
      if (oldCine) {
        tl.set(oldS, { opacity: 0 }, tCut);
        tl.set(newS, { opacity: 1 }, tCut);
      } else {
        tl.to(oldS, { opacity: 0, duration: MV2 ? .13 : .28, ease: MV2 ? "power1.in" : "sine.inOut" }, T);
        tl.fromTo(newS, { opacity: 0 }, { opacity: 1, duration: .28, ease: "sine.out" }, tCut);
      }
      return true;
    }
    if (oldCine) {
      tl.to(oldS, { opacity: 0, duration: MV2 ? .13 : .34, ease: MV2 ? "power1.in" : "sine.inOut" }, T);
      tl.fromTo(newS, { opacity: 0 }, { opacity: 1, duration: .4, ease: "sine.out" }, T + .08);
      return true;
    }
    // Thẻ nạp âm phủ ảnh tràn khung: iris (clipPath circle) để lộ một đĩa nền giữa ảnh -> bỏ iris
    // khi vào/ra cảnh này (showreel 28/10, #51). Các cảnh khác giữ đủ kho chuyển cảnh.
    const np = [oldS, newS].some((s) => s && s.querySelector && s.querySelector(".lf-np"));
    // PR5: blurfade (≈ crossfade, quy_uoc.md luật 3) rời bộ tự chọn; chỉ còn khi visual ghi `transition_in: "blurfade"`.
    const kinds = ctx.toChapter ? ["zoom", "iris"]
      : ctx.oldClip ? ["push", "pushup"]
      : np ? ["push", "pushup", "zoom", "wipe"]
      : ["push", "pushup", "zoom", "wipe", "iris"];
    // shotlist: visual DATA ghi `transition_in` (iris/zoom…) thì ép, kể cả khi cảnh trước là clip/ảnh (kho đầy đủ bên dưới).
    const FORCEABLE = ["push", "pushup", "zoom", "wipe", "iris", "blurfade"];
    const forced = ctx.newLn && ctx.newLn.visual && ctx.newLn.visual.transition_in;
    if (MV2 && !(forced && FORCEABLE.includes(forced)) && !ctx.toChapter && !(ctx.newLn && ctx.newLn.tr === "fx")) {
      tl.to(oldS, { opacity: 0, duration: .13, ease: "power1.in" }, T);
      tl.fromTo(newS, { opacity: 0 }, { opacity: 1, duration: .3, ease: "sine.out" }, T);
      return true;
    }
    const k = forced && FORCEABLE.includes(forced) ? forced : pick("transition", kinds);
    // Word-cut media already has a camera tween ending at the cut. Transition
    // the scene wrapper; media opacity is handled by its own handoff. Moving
    // the old clip here would extend its camera past the next shot boundary.
    const clip = ctx.oldLn && ctx.oldLn.word_cut ? null : ctx.oldClip;
    const fgClip = clip && clip.dataset.fg ? document.getElementById(clip.dataset.fg) : null;  // lớp chủ thể 2.5D
    if (k === "push" || k === "pushup") {  // cut-the-curve: hai bên cùng hướng, cắt ở đỉnh tốc độ
      const ax = k === "push" ? "x" : "y", d = 230;
      tl.to(oldS, { [ax]: -d, duration: .34, ease: "power4.in" }, T);
      if (clip) tl.to(clip, { [ax]: -d, duration: .34, ease: "power4.in" }, T);
      if (fgClip) tl.to(fgClip, { [ax]: -d, duration: .34, ease: "power4.in" }, T);
      tl.to(oldS, { opacity: 0, duration: .22, ease: "power1.in" }, T + .1);
      tl.fromTo(newS, { [ax]: d, opacity: 0 }, { [ax]: 0, opacity: 1, duration: .42, ease: "power4.out" }, T + .32);
    } else if (k === "zoom") {  // zoom-through: cả khung lao về phía người xem
      tl.to(oldS, { scale: 1.2, filter: "blur(18px)", duration: .22, ease: "power3.in" }, T);
      tl.to(oldS, { opacity: 0, duration: .22, ease: "none" }, T);
      tl.fromTo(newS, { opacity: 0, scale: .75, filter: "blur(18px)" },
        { opacity: 1, scale: 1, filter: "blur(0px)", duration: .55, ease: "expo.out" }, T + .22);
    } else if (k === "wipe") {  // quét ngang, mép vàng dẫn đường
      tl.fromTo(newS, { opacity: 1, clipPath: "inset(0% 0% 0% 100%)" }, { clipPath: "inset(0% 0% 0% 0%)", duration: .6, ease: "power3.inOut" }, T);
      tl.to(oldS, { opacity: 0, duration: .2 }, T + .55);
    } else if (k === "iris") {  // mở từ tâm như ống kính
      tl.fromTo(newS, { opacity: 1, clipPath: "circle(0% at 50% 45%)" }, { clipPath: "circle(78% at 50% 45%)", duration: .7, ease: "power2.inOut" }, T);
      tl.to(oldS, { opacity: 0, duration: .2 }, T + .6);
    } else {
      return false;  // blurfade: để style tự chuyển (mỗi style một chất riêng)
    }
    return true;
  }

  /* ================= PHASE A (29/09/2026) =================
     Xu hướng motion 2026 cho video tài liệu/giải thích: nét vẽ tay "on twos"
     (Vox / Johnny Harris), kính lỏng, hạt chuyển động theo thuật toán, vệt
     sáng analog, chữ động theo lời. Tất cả tất định: rng hạt giống, không
     Math.random, mọi chuyển động nằm trên timeline đã pause. */
  const theme = () => (css("--lf-theme") || "night").replace(/["']/g, "");
  // "On twos": nét vẽ tay nhảy theo nấc 12 hình/giây trong video 30 hình/giây --
  // trông như được đặt tay lên khung, không trượt mượt như máy.
  const twos = (dur) => `steps(${Math.max(2, Math.round(dur * 12))})`;
  function jitter(seed) { const r = HF.rng(HF.hashSeed(String(seed))); return () => r() - 0.5; }
  // Vòng tròn vẽ tay: hơi méo, vẽ quá một chút (1.12 vòng) như bút lướt.
  function sketchLoop(cx, cy, rx, ry, seed) {
    const j = jitter(seed), N = 30, pts = [];
    for (let k = 0; k <= N; k++) {
      const a = -Math.PI * 0.62 + (k / N) * Math.PI * 2 * 1.12, w = 1 + j() * 0.09;
      pts.push(`${(cx + Math.cos(a) * rx * w).toFixed(1)},${(cy + Math.sin(a) * ry * w).toFixed(1)}`);
    }
    return "M" + pts.join(" L");
  }
  function sketchUnder(x1, x2, y, seed) {
    const j = jitter(seed), mid = (x1 + x2) / 2;
    return `M${x1},${y + j() * 6} Q${mid},${y + 10 + j() * 8} ${x2},${y - 4 + j() * 6}`;
  }
  // Nét vẽ tay / dạ quang là PHẦN TỬ CON của thứ nó đánh dấu, đặt bằng CSS
  // inset + SVG toạ độ chuẩn hoá 0..100: không đo toạ độ lúc dựng. Đo lúc dựng
  // từng lệch vì font (Lora) nạp xong SAU khi dựng -> chữ đổi bề rộng, dải dạ
  // quang nằm lệch sang chữ khác.
  function sketchOn(target, cls, d) {
    const s = sv("svg", { class: "lf-sketch " + cls, viewBox: "0 0 100 100", preserveAspectRatio: "none" });
    const p = sv("path", { d, class: "lf-ink", "vector-effect": "non-scaling-stroke" }, s);
    target.appendChild(s);
    return p;
  }
  // Vẽ ra bằng cách LỘ dần (không dùng stroke-dash): với non-scaling-stroke,
  // dash tính theo pixel nên pathLength=1 hết tác dụng -> nét thành chấm 1px.
  // Gạch chân: quét trái -> phải. Vòng tròn: mặt nạ hình nón quay một vòng.
  function drawSketch(tl, p, at, dur) {
    const s = p.ownerSVGElement;
    if (s.classList.contains("loop"))
      tl.fromTo(s, { "--sweep": "0deg" }, { "--sweep": "400deg", duration: dur, ease: twos(dur) }, at);
    else
      tl.fromTo(s, { clipPath: "inset(-20% 100% -20% 0%)" }, { clipPath: "inset(-20% 0% -20% 0%)", duration: dur, ease: twos(dur) }, at);
  }
  // Bút dạ quang (Vox): dải màu nghiêng quét qua SAU chữ.
  function marker(target, color) {
    const m = el("div", "lf-marker");
    if (color) m.style.background = color;
    target.insertBefore(m, target.firstChild);
    return m;
  }
  function sweep(tl, m, at, dur) {
    tl.fromTo(m, { scaleX: 0, transformOrigin: "0% 50%" }, { scaleX: 1, duration: dur || .5, ease: twos(dur || .5) }, at);
  }
  // Vệt sáng kính: dải trắng mờ trượt chéo qua tấm panel một lần khi nó vào.
  function sheen(tl, panel, at) {
    if (!panel) return;
    const wrap = el("div", "lf-sheen-wrap"), g = el("div", "lf-sheen");
    wrap.appendChild(g); panel.appendChild(wrap);
    tl.fromTo(g, { xPercent: -160 }, { xPercent: 260, duration: 1.1, ease: "power2.inOut" }, at);
  }

  // ---- 1) Trích dẫn: trang sách xưa / chữ động / kính ----
  visuals.quote = {
    build(inner, ln) {
      if (KINETIC.take(inner, ln, "quote")) return;
      const v = ln.visual, planned = v.variant || (ln.text_effect || {}).quote;
      const how = ["page", "kinetic", "glass", "type", "rise"].includes(planned) ? planned : variantOf("quote", v, ["page", "kinetic", "glass"]);
      ln._q = how;
      const st = el("div", "lf-stage lf-q lf-q-" + how); inner.appendChild(st);
      const card = el("div", "lf-q-card"); st.appendChild(card);
      if (how === "page") { card.appendChild(el("div", "tape a")); card.appendChild(el("div", "tape b")); }
      const body = el("div", "lf-q-text"); card.appendChild(body);
      // Chữ lấy đúng câu đang đọc (bỏ dấu **), cụm đánh dấu là cụm được tô.
      let words = (ln.words || []).map((w) => ({ t: clean(w.w), hot: !!w.hot, at: w.t }));
      // "Trong kinh X, Đức Phật dạy: <lời kinh>" -> thẻ chỉ mang lời kinh (nguồn đã ghi
      // ở dòng dưới thẻ). Phần dẫn ngắn thì giữ nguyên cả câu.
      const colon = words.findIndex((w) => /:$/.test(w.t));
      if (v.source && colon >= 0 && words.length - colon > 3) {
        words = words.slice(colon + 1);
        words[0] = { ...words[0], t: words[0].t.charAt(0).toUpperCase() + words[0].t.slice(1) };
      }
      // class "qw", KHÔNG "w": .w là chữ phụ đề trong base.css (trắng, gạch chân)
      const spans = words.map((w) => { const sp = el("span", "qw" + (w.hot ? " hot" : "")); sp.appendChild(document.createTextNode(w.t)); body.appendChild(sp); return sp; });
      // rise: mỗi từ nằm trong một khe che (đệm dấu tiếng Việt như .wd.mask ở kit.css), lõi trồi lên đúng lúc đọc
      if (how === "rise") spans.forEach((sp) => { const inn = el("span", "qi", sp.textContent); inn.setAttribute("data-layout-allow-overflow", ""); sp.textContent = ""; sp.appendChild(inn); sp._in = inn; });
      if (v.source) card.appendChild(el("div", "lf-q-src", "— " + v.source));
      // Lời kinh dài: thu chữ để thẻ không chạm phụ đề (B12 45 chữ đã sát mép, B13/B14 có câu 60 chữ).
      const nch = words.reduce((a, w) => a + w.t.length + 1, 0);
      if (nch > 330) st.classList.add("lf-q-xlong"); else if (nch > 250) st.classList.add("lf-q-long"); else if (nch > 185) st.classList.add("lf-q-mid");
      inner._lf = { st, card, spans, words, markers: [] };
      if (how === "page")  // bút dạ quang dưới từng từ được đánh dấu
        spans.forEach((sp, k) => { if (words[k].hot) inner._lf.markers.push({ m: marker(sp), at: words[k].at }); });
    },
    enter(tl, inner, ln) {
      if (inner._kin) { KINETIC.play(tl, inner, ln); return; }
      const S = inner._lf, how = ln._q, t0 = ln.start;
      if (how === "page") {  // tờ giấy rơi xuống, nghiêng, nhảy nấc như ảnh chụp từng khung
        tl.fromTo(S.card, { y: -220, rotation: -9, opacity: 0 }, { y: 0, rotation: -2.2, opacity: 1, duration: .6, ease: twos(.6) }, t0);
        tl.fromTo(S.card.querySelectorAll(".tape"), { scale: 0 }, { scale: 1, duration: .25, ease: twos(.25), stagger: .1 }, t0 + .55);
        tl.fromTo(S.spans, { opacity: 0 }, { opacity: 1, duration: .3, stagger: .015 }, t0 + .3);
        S.markers.forEach((mk) => sweep(tl, mk.m, mk.at, .3));
        tl.to(S.card, { rotation: -1.4, duration: Math.max(1, ln.end - t0 - 1), ease: twos(Math.max(1, ln.end - t0 - 1)) }, t0 + 1);
      } else if (how === "kinetic") {  // từng từ hiện đúng lúc được đọc
        S.spans.forEach((sp, k) => {
          const hot = S.words[k].hot;
          tl.fromTo(sp, { opacity: 0, y: 30, scale: hot ? 1.5 : 1 },
            { opacity: 1, y: 0, scale: 1, duration: hot ? .4 : .28, ease: hot ? "expo.out" : "power3.out" }, S.words[k].at - .05);
        });
      } else if (how === "rise") {  // chữ trồi theo lời (thẻ thư viện canh.text_reveal): khe che cố định, chỉ lõi chữ chuyển động
        tl.fromTo(S.card, { opacity: 0 }, { opacity: 1, duration: .3, ease: "power1.out" }, t0);
        S.spans.forEach((sp, k) => tl.fromTo(sp._in, { yPercent: 160 }, { yPercent: 0, duration: .5, ease: "power3.out" }, Math.max(t0, S.words[k].at - .05)));
      } else if (how === "type") {  // máy chữ (S-tier): từng ký tự gõ ra đều, xong trước cuối câu
        tl.fromTo(S.card, { opacity: 0, y: 30 }, { opacity: 1, y: 0, duration: .45, ease: "power3.out" }, t0);
        const chars = [];
        S.spans.forEach((sp) => { const txt = sp.textContent; sp.textContent = "";
          Array.from(txt).forEach((c) => { const e = el("span", "tc", c); sp.appendChild(e); chars.push(e); }); });
        const a = t0 + .45, b = Math.max(a + .8, ln.end - .5), step = (b - a) / Math.max(1, chars.length);
        chars.forEach((c, k) => tl.fromTo(c, { opacity: 0 }, { opacity: 1, duration: .01 }, a + k * step));
      } else {  // glass: tấm kính trồi lên, vệt sáng lướt qua, chữ hiện theo cụm
        tl.fromTo(S.card, { y: 60, opacity: 0, scale: .96 }, { y: 0, opacity: 1, scale: 1, duration: .8, ease: "expo.out" }, t0);
        sheen(tl, S.card, t0 + .5);
        S.spans.forEach((sp, k) => tl.fromTo(sp, { opacity: .18 }, { opacity: 1, duration: .25 }, S.words[k].at - .05));
      }
    },
  };

  // ---- 2) Bố cục "ghim bảng": ảnh dán băng keo, rơi xuống từng nấc ----
  layouts.pinned = {
    build(inner, ln) {
      const s = ln.sentence_id % 2 ? 1 : -1;
      const g = el("div", "lf-pin"); g.style.transform = `rotate(${-2.4 * s}deg)`;
      g.appendChild(el("div", "tape a")); g.appendChild(el("div", "tape b"));
      inner.appendChild(g);
    },
    enter(tl, inner, ln) {
      const g = inner.querySelector(".lf-pin"); if (!g) return;
      tl.fromTo(g, { y: -160 }, { y: 0, duration: .5, ease: twos(.5) }, ln.start);
      tl.fromTo(g.querySelectorAll(".tape"), { scale: 0 }, { scale: 1, duration: .2, ease: twos(.2), stagger: .08 }, ln.start + .45);
    },
    enterCont() {},
    motion(tl, clip, ln, mEnd) {
      const s = ln.sentence_id % 2 ? 1 : -1;
      gsap.set(clip, { rotation: -2.4 * s });
      tl.fromTo(clip, { y: -160 }, { y: 0, duration: Math.min(.5, cameraSpan(ln, mEnd)), ease: twos(.5) }, ln.start);
      tl.fromTo(clip, { scale: 1 }, { scale: 1.035, duration: cameraSpan(ln, mEnd), ease: "none" }, ln.start);
      return true;
    },
  };

  /* ================= PHASE B ================= */
  // ---- 2.5D: nền trôi chậm, chủ thể (tách bằng Vision) đẩy nhanh hơn ----
  layouts.depth = {
    build(inner) { inner.appendChild(el("div", "lf-full-shade")); },
    motion(tl, clip, ln, mEnd) {
      const fg = clip.dataset.fg ? document.getElementById(clip.dataset.fg) : null;
      const d = cameraSpan(ln, mEnd), s = ln.sentence_id % 2 ? 1 : -1;
      // Chênh tốc độ giữa hai lớp là thứ tạo chiều sâu: nền 1.06 -> 1.11,
      // chủ thể 1.07 -> 1.20 và dạt ngang gấp gần ba lần.
      tl.fromTo(clip, { scale: 1.06, x: 0 }, { scale: 1.11, x: -18 * s, duration: d, ease: "none" }, ln.start);
      if (fg) {
        tl.fromTo(fg, { opacity: 0 }, { opacity: 1, duration: .55, ease: "sine.out" }, ln.start);
        tl.to(fg, { opacity: 0, duration: .45, ease: "sine.in" }, Math.max(ln.start + .6, mEnd - .45));
        tl.fromTo(fg, { scale: 1.07, x: 0, y: 0 }, { scale: 1.2, x: -48 * s, y: -10, duration: d, ease: "none" }, ln.start);
      }
      return true;
    },
  };

  // ---- Bản đồ (vector lane): biên giới vẽ ra, ghim rơi đúng lúc được nhắc,
  // tuyến nối các ghim. Toạ độ đã nướng sẵn trong spec._geo (hf_geo.py). ----
  function appendVietnamMapInset(countries, st, el, sv) {
    if (!countries.some((c) => /^(Vietnam|Viet Nam|Việt Nam)$/i.test(c.name || ""))) return null;
    const inset = el("div", "lf-map-islands"); st.appendChild(inset);
    inset.dataset.mapInset = "vietnam-islands";
    const islandSvg = sv("svg", { viewBox: "0 0 220 176", "aria-hidden": "true" }, inset);
    // Sơ đồ khái quát dựa trên Cổng TTĐT Đà Nẵng (Hoàng Sa: Đảo Hoàng Sa
    // 16°32′B, 111°36′Đ) và tài liệu ĐCSVN (Trường Sa: 6°30′–12°B,
    // 111°30′–117°20′Đ): https://cttdt.danangportal.gov.vn/vi/w/ubnd-huyen-hoang-sa-i
    // https://tulieuvankien.dangcongsan.vn/van-kien-tu-lieu-ve-dang/book/sach-chinh-tri/100-cau-hoi-dap-ve-bien-dao-danh-cho-tuoi-tre-viet-nam-337
    // Hoàng Sa khoảng 16°30′B, 112°Đ; Trường Sa khoảng 8°B, 112°Đ.
    // Tọa độ vẽ trong inset theo cùng hướng địa lý (đông ở bên phải, bắc ở trên).
    const groups = [
      { name: "Hoàng Sa", x: 146, y: 48, points: [[0,0],[16,-7],[30,4],[-14,10],[10,15]] },
      { name: "Trường Sa", x: 155, y: 127, points: [[0,0],[20,-10],[38,-5],[-17,9],[7,16],[29,14]] },
    ];
    groups.forEach((island) => {
      const g = sv("g", { class: "lf-map-island-group", "data-island": island.name }, islandSvg);
      island.points.forEach(([dx, dy]) => sv("circle", { cx: island.x + dx, cy: island.y + dy, r: 3.2, class: "lf-map-island" }, g));
      const label = sv("text", { x: 12, y: island.y + 5, class: "lf-map-island-label" }, g);
      label.textContent = island.name;
    });
    const source = el("div", "lf-map-islands-source", "Sơ đồ vị trí · Cổng TTĐT Đà Nẵng");
    inset.appendChild(source);
    return inset;
  }
  visuals.map = {
    build(inner, ln) {
      const v = ln.visual, G = v._geo || { countries: [], pins: [] };
      const st = el("div", "lf-stage lf-map"); inner.appendChild(st);
      const svg = sv("svg", { viewBox: "0 0 1920 1080", class: "lf-map-svg" }, st);
      const world = sv("g", { class: "world" }, svg);
      const S = { st, world, borders: [], fills: [], labels: [], pins: [], routes: [] };
      G.countries.forEach((c) => {
        const f = sv("path", { d: c.d, class: c.focus ? "cty focus" : "cty ctx" }, world);
        if (c.focus) { S.fills.push(f); S.borders.push(sv("path", { d: c.d, class: "border" }, world)); }
        if (c.label && c.lx > 0) {
          const t = sv("text", { x: c.lx, y: c.ly, class: "cty-label" }, world); t.textContent = c.label; S.labels.push(t);
        }
      });
      // Inset đất liền được giữ ngoài world để không bị cắt khi zoom.
      appendVietnamMapInset(G.countries, st, el, sv);
      (G.islands || []).forEach((c) => {
        const f = sv("path", { d: c.d, class: c.focus ? "cty focus isl" : "cty ctx isl" }, world);
        S.fills.push(f);
        const border = sv("path", { d: c.d, class: "border isl" }, world);
        border.style.strokeWidth = (c.sw || 3.2) + "px";
        S.borders.push(border);
        if (c.label) {
          const t = sv("text", { x: c.lx, y: c.ly, class: "isl-label" }, world);
          t.textContent = c.label;
          S.labels.push(t);
        }
        if (c.inset) {  // ô phóng to cụm đảo
          const b = c.inset, g = sv("g", { class: "isl-inset" }, world);
          sv("rect", { x: b.x, y: b.y, width: b.w, height: b.h, rx: 12, class: "isl-panel" }, g);
          const z = sv("path", { d: c.d, class: "isl-zoom", transform: b.tf }, g);
          z.style.strokeWidth = (2.4 / b.s) + "px";
          const dg = sv("g", { transform: b.tf }, g);
          (b.dots || []).forEach(([x, y]) => sv("circle", { cx: x, cy: y, r: 5.5 / b.s, class: "isl-zoom" }, dg));
          S.labels.push(g);
        }
      });
      const routeG = sv("g", {}, world);
      if (G.features && G.features.length) {
        const featG = sv("g", { class: "lf-map-features" }, world);
        G.features.forEach((f) => {
          if (f.type === "polygon") {
            const p = sv("path", { d: f.d, class: "lf-map-feat " + (f.cls || "terrain") }, featG);
            S.fills.push(p);
          } else if (f.type === "line") {
            const p = sv("path", { d: f.d, class: "lf-map-line " + (f.cls || "river") }, featG);
            S.borders.push(p);
          }
          if (f.label && f.lx > 0 && f.ly > 0) {
            const t = sv("text", { x: f.lx, y: f.ly, class: "lf-map-feat-label " + (f.cls || "") }, featG);
            t.textContent = f.label;
            S.labels.push(t);
          }
        });
      }
      G.pins.forEach((p, k) => {
        if (v.route && k > 0) {  // cung cong nhẹ giữa hai ghim liền nhau
          const a = G.pins[k - 1], mx = (a.x + p.x) / 2, my = (a.y + p.y) / 2 - Math.hypot(p.x - a.x, p.y - a.y) * .18;
          S.routes[k] = sv("path", { d: `M${a.x},${a.y} Q${mx},${my} ${p.x},${p.y}`, class: "route" }, routeG);
        }
        const g = sv("g", { transform: `translate(${p.x},${p.y})` }, world);
        const inG = sv("g", {}, g);
        const ring = sv("circle", { r: 12, class: "pulse" }, inG);
        sv("circle", { r: 11, class: "pin" }, inG);
        const card = el("div", "lf-pin-card " + (p.side || (k % 2 ? "left" : "right")));
        card.style.left = p.x + "px"; card.style.top = p.y + "px";
        card.appendChild(el("div", "nm", p.name || ""));
        if (p.sub) card.appendChild(el("div", "sb", p.sub));
        st.appendChild(card);
        S.pins.push({ g: inG, ring, card, p });
      });
      S.title = title(v.camera ? inner : st, v.title, 160, 110);
      if (v.camera && S.title) S.title.style.zIndex = "12";
      inner._lf = S;
    },
    enter(tl, inner, ln, ctx) {
      const S = inner._lf, t0 = ln.start, span = Math.max(2, ctx.until - t0);
      // Thu phóng CẢ sân khấu (bản đồ SVG + thẻ tên HTML) -- thu riêng SVG thì thẻ
      // tên trôi lệch khỏi ghim tới ~40px ở mép khung.
      if (t0 === 0) {
        tl.set(S.world, { opacity: 1 }, 0);
        if (S.title) tl.set(S.title, { opacity: 1, y: 0 }, 0);
        tl.set(S.fills, { opacity: 1 }, 0);
        if (S.labels.length) tl.set(S.labels, { opacity: 1 }, 0);
      } else {
        tl.fromTo(S.world, { opacity: 0 }, { opacity: 1, duration: 1.1, ease: "power2.out" }, t0);
        if (S.title) tl.fromTo(S.title, { opacity: 0, y: 14 }, { opacity: 1, y: 0, duration: .5 }, t0 + .2);
        tl.fromTo(S.fills, { opacity: 0 }, { opacity: 1, duration: .8, stagger: .2 }, t0 + 0.3);
        if (S.labels.length) tl.fromTo(S.labels, { opacity: 0 }, { opacity: 1, duration: .5, stagger: .1 }, t0 + 0.5);
      }
      if (!ln.visual || !ln.visual.camera) {
        tl.fromTo(S.st, { scale: .95 }, { scale: 1.04, duration: span, ease: "sine.out" }, t0);
      }
      S.borders.forEach((b, k) => drawOn(tl, b, (t0 === 0 ? 0.05 : t0 + .3) + k * .25, 1.2, "power2.inOut"));
      S.pins.forEach((P, k) => {
        const t = when(ctx, P.p, t0 + 1.6 + k * 1.2);
        if (S.routes[k]) drawOn(tl, S.routes[k], t - .7, .8, "power2.inOut");
        tl.fromTo(P.g, { y: -60, opacity: 0 }, { y: 0, opacity: 1, duration: .5, ease: "expo.out" }, t);
        tl.fromTo(P.ring, { attr: { r: 12 }, opacity: .9 }, { attr: { r: 46 }, opacity: 0, duration: 1.1, ease: "power2.out", repeat: 1 }, t + .3);
        // Thẻ tên đặt bằng transform translate(-50%) -> chỉ tween opacity; tween x
        // sẽ ghi đè transform, thẻ nhảy khỏi ghim (skill maps: centered overlays).
        tl.fromTo(P.card, { opacity: 0 }, { opacity: 1, duration: .45, ease: "power2.out" }, t + .2);
        tl.fromTo(P.card.querySelector(".nm"), { x: P.card.classList.contains("left") ? 24 : -24 },
          { x: 0, duration: .5, ease: "power3.out" }, t + .2);
      });
    },
  };

  // ---- Bản đồ VÙNG (hf_geo_region.py): ảnh nền địa hình nướng sẵn lớn hơn khung,
  // camera lia/phóng trên ảnh, lớp phủ mỏng: đường lũy / tuyến quân vẽ dần, ghim,
  // vùng ước định (nét đứt). Camera + vị trí nhãn tính trong MỘT tween tiến trình
  // (onUpdate từ t) -- tua tới khung nào cũng ra đúng một hình. Nhãn là HTML đặt
  // NGOÀI lớp camera nên cỡ chữ không phình theo độ phóng. ----
  const camEase = (x) => x <= 0 ? 0 : x >= 1 ? 1 : .5 - Math.cos(Math.PI * x) / 2;
  visuals.region = {
    build(inner, ln) {
      const v = ln.visual, G = v._geo;
      const st = el("div", "lf-stage lf-region"); inner.appendChild(st);
      const cam = el("div", "lf-rg-cam"); st.appendChild(cam);
      Object.assign(cam.style, { width: G.W + "px", height: G.H + "px" });
      const img = el("div", "lf-rg-img"); cam.appendChild(img);
      img.style.backgroundImage = `url(${G.src})`;
      const svg = sv("svg", { viewBox: `0 0 ${G.W} ${G.H}`, width: G.W, height: G.H, class: "lf-rg-svg" }, cam);
      const labels = el("div", "lf-rg-labels"); st.appendChild(labels);
      const S = { st, cam, G, lines: [], pins: [], areas: [], tags: [] };
      const tag = (txt, sub, x, y, cls) => {   // nhãn HTML bám một điểm ảnh nền
        const t = el("div", "lf-rg-tag " + (cls || ""));
        t.appendChild(el("div", "nm", txt));
        if (sub) t.appendChild(el("div", "sb", sub));
        labels.appendChild(t); const o = { t, x, y }; S.tags.push(o); return t;
      };
      (G.areas || []).forEach((a) => {
        const c = sv("circle", { cx: a.x, cy: a.y, r: a.r, class: "rg-area" }, svg);
        S.areas.push({ c, a, tag: tag(a.name, a.sub || "vùng ước định", a.x, a.y - a.r, "area") });
      });
      S.isl = [];
      (G.islands || []).forEach((a) => {
        S.isl.push(sv("path", { d: a.d, class: "rg-isl" }, svg));
        if (a.label) tag(a.label, "", a.lx, a.ly, "isl");
      });
      (G.lines || []).forEach((l) => {
        const kind = l.kind || "wall";
        const casing = kind === "wall" ? sv("path", { d: l.d, class: "rg-casing" }, svg) : null;
        const p = sv("path", { d: l.d, class: "rg-line " + kind + (l.certainty && l.certainty !== "A" ? " unsure" : "") }, svg);
        const head = kind === "arrow" ? sv("path", { d: "M0,0 L-34,-18 L-26,0 L-34,18 Z", class: "rg-head",
          transform: `translate(${l.end[0]},${l.end[1]}) rotate(${l.angle})` }, svg) : null;
        const t = l.name ? tag(l.name, l.sub || (l.year ? String(l.year) : ""), l.lx, l.ly, "line " + kind) : null;
        S.lines.push({ p, casing, head, l, t, w: { wall: 9, route: 6, arrow: 10, river: 7 }[kind] || 7 });
      });
      (G.pins || []).forEach((p) => {
        const g = sv("g", {}, svg);
        sv("circle", { r: 13, class: "rg-pin" }, g);
        S.pins.push({ g, p, t: tag(p.name, p.sub, p.x, p.y, "pin " + (p.side || "right")) });
      });
      S.title = title(v.camera ? inner : st, v.title, 160, 110);
      if (v.camera && S.title) S.title.style.zIndex = "12";
      const src = el("div", "lf-rg-src", [v.source, v.certainty ? "mức " + v.certainty : "", G.credit].filter(Boolean).join(" · "));
      st.appendChild(src); S.src = src;
      inner._lf = S;
    },
    enter(tl, inner, ln, ctx) {
      const S = inner._lf, G = S.G, t0 = ln.start, span = Math.max(2, ctx.until - t0);
      // khung hình camera: zoom 1 = cả ảnh nền vừa khung; tâm bị kẹp để ảnh luôn phủ kín khung
      const keys = G.cams.map((c, k) => ({ ...c, t: k ? when(ctx, c, t0 + k * 3) : t0, dur: c.dur || 2.4 }));
      // Mốc tăng dần và mỗi cú máy xong trước mốc sau: mốc k+1 tới khi cú máy k chưa xong thì camAt nhảy từ giữa
      // đường thẳng về khung V[k] (giật một khung). Kẹp thời lượng thay vì để hai đoạn chồng (17/11).
      keys.forEach((c, k) => { if (k) c.t = Math.max(c.t, keys[k - 1].t + .5); });
      keys.forEach((c, k) => { if (k + 1 < keys.length) c.dur = Math.max(.4, Math.min(c.dur, keys[k + 1].t - c.t)); });
      const view = (c) => {
        const s = Math.max(1, c.zoom || 1) * 1920 / G.W, hw = 960 / s, hh = 540 / s;
        const x = Math.min(G.W - hw, Math.max(hw, c.x)), y = Math.min(G.H - hh, Math.max(hh, c.y));
        return { s, x, y };
      };
      const V = keys.map(view);
      // mốc k bắt đầu lúc keys[k].t: camera đi từ khung mốc k-1 sang khung mốc k trong keys[k].dur
      // giây (phóng theo log để tốc độ phóng đều mắt), rồi đứng yên tới mốc sau.
      const camAt = (t) => {
        let k = 0; while (k + 1 < keys.length && t >= keys[k + 1].t) k++;
        const a = V[k], prev = k > 0 ? V[k - 1] : a, e = k > 0 ? camEase((t - keys[k].t) / keys[k].dur) : 1;
        return { s: Math.exp(Math.log(prev.s) + (Math.log(a.s) - Math.log(prev.s)) * e),
                 x: prev.x + (a.x - prev.x) * e, y: prev.y + (a.y - prev.y) * e };
      };
      const place = (t) => {
        const c = camAt(t), tx = 960 - c.x * c.s, ty = 540 - c.y * c.s;
        S.cam.style.transform = `translate(${tx}px,${ty}px) scale(${c.s})`;
        S.tags.forEach((o) => {
          let x = tx + o.x * c.s, y = ty + o.y * c.s;
          // Nhãn đảo neo giữa phía trên điểm; không để đáy chữ chui vào #capzone.
          if (o.t.classList.contains("isl")) { x = Math.min(1580, Math.max(340, x)); y = Math.min(y, 860); }
          o.t.style.left = x + "px"; o.t.style.top = y + "px";
        });
        S.pins.forEach((P) => P.g.setAttribute("transform", `translate(${P.p.x},${P.p.y}) scale(${1 / c.s})`));
        S.lines.forEach((L) => {   // nét giữ bề dày trên màn hình dù camera phóng
          L.p.style.strokeWidth = (L.w / c.s) + "px";
          if (L.casing) L.casing.style.strokeWidth = ((L.w + 7) / c.s) + "px";
          if (L.head) L.head.setAttribute("transform", `translate(${L.l.end[0]},${L.l.end[1]}) rotate(${L.l.angle}) scale(${1 / c.s})`);
        });
        S.areas.forEach((A) => { A.c.style.strokeWidth = (5 / c.s) + "px"; A.c.style.strokeDasharray = `${18 / c.s} ${12 / c.s}`; });
        (S.isl || []).forEach((p) => { p.style.strokeWidth = (5 / c.s) + "px"; });
      };
      place(t0);
      const prog = { t: t0 };
      tl.fromTo(prog, { t: t0 }, { t: t0 + span, duration: span, ease: "none", onUpdate: () => place(prog.t) }, t0);
      if (t0 === 0) {
        tl.set(S.cam, { opacity: 1 }, 0);
        if (S.title) tl.set(S.title, { opacity: 1, y: 0 }, 0);
        if (S.src) tl.set(S.src, { opacity: 1 }, 0);
      } else {
        tl.fromTo(S.cam, { opacity: 0 }, { opacity: 1, duration: .8, ease: "power2.out" }, t0);
        if (S.title) tl.fromTo(S.title, { opacity: 0, y: 14 }, { opacity: 1, y: 0, duration: .5 }, t0 + .2);
        tl.fromTo(S.src, { opacity: 0 }, { opacity: 1, duration: .5 }, t0 + .6);
      }
      S.lines.forEach((L, k) => {
        const t = when(ctx, L.l, t0 + 1 + k * 1.2), d = L.l.draw || 2.2;
        // đầu nét tròn vẽ thành một chấm dù dash đã giấu hết đường -> ẩn hẳn tới lúc bắt đầu vẽ
        tl.fromTo([L.p, L.casing].filter(Boolean), { opacity: 0 }, { opacity: 1, duration: .05 }, t);
        drawOn(tl, L.p, t, d, "power1.inOut");
        if (L.casing) drawOn(tl, L.casing, t, d, "power1.inOut");
        if (L.head) tl.fromTo(L.head, { opacity: 0 }, { opacity: 1, duration: .3 }, t + d - .2);
        if (L.t) tl.fromTo(L.t, { opacity: 0 }, { opacity: 1, duration: .45 }, t + d * .6);
      });
      S.pins.forEach((P, k) => {
        const t = when(ctx, P.p, t0 + .8 + k * .9);
        tl.fromTo(P.g, { opacity: 0 }, { opacity: 1, duration: .35, ease: "power2.out" }, t);
        tl.fromTo(P.t, { opacity: 0 }, { opacity: 1, duration: .45 }, t + .15);
      });
      S.areas.forEach((A, k) => {
        const t = when(ctx, A.a, t0 + 1 + k);
        tl.fromTo([A.c, A.tag], { opacity: 0 }, { opacity: 1, duration: .6 }, t);
      });
    },
  };

  // ---- Mặt cắt độ cao (hf_geo_region.profile): đường địa hình vẽ dần từ trái sang,
  // mốc (biển, lũy, sông, núi) hiện khi được nhắc. Ghi rõ độ phóng đứng. ----
  visuals.profile = {
    build(inner, ln) {
      const v = ln.visual, P = v._prof, [x0, y0, x1, y1] = P.box;
      const st = el("div", "lf-stage lf-profile"); inner.appendChild(st);
      const svg = sv("svg", { viewBox: "0 0 1920 1080", width: 1920, height: 1080, class: "lf-pf-svg" }, st);
      const axis = sv("g", { class: "pf-axis" }, svg);
      P.ticks.y.forEach((t) => {
        sv("line", { x1: x0, x2: x1, y1: t.p, y2: t.p, class: "pf-grid" }, axis);
        const s = sv("text", { x: x0 - 18, y: t.p, class: "pf-tick y" }, axis); s.textContent = t.v + " m";
      });
      P.ticks.x.forEach((t) => { const s = sv("text", { x: t.p, y: y1 + 44, class: "pf-tick x" }, axis); s.textContent = t.v + " km"; });
      const area = sv("path", { d: P.area, class: "pf-area" }, svg);
      const line = sv("path", { d: P.line, class: "pf-line" }, svg);
      const marks = P.marks.map((m) => {
        const g = sv("g", {}, svg);
        sv("line", { x1: m.x, x2: m.x, y1: m.y - 8, y2: y0 - 10, class: "pf-mark" }, g);
        sv("circle", { cx: m.x, cy: m.y, r: 9, class: "pf-dot" }, g);
        const t = el("div", "lf-pf-tag", m.label); st.appendChild(t);
        Object.assign(t.style, { left: m.x + "px", top: (y0 - 20) + "px" });
        return { g, t, m };
      });
      // vùng che để đường + mặt địa hình lộ dần từ trái sang (không dùng dash: mặt tô không có nét)
      const clip = sv("clipPath", { id: "pfc" + ln.sentence_id }, sv("defs", {}, svg));
      const rect = sv("rect", { x: 0, y: 0, width: 0, height: 1080 }, clip);
      area.setAttribute("clip-path", `url(#pfc${ln.sentence_id})`);
      line.setAttribute("clip-path", `url(#pfc${ln.sentence_id})`);
      const title_ = title(st, v.title, 150, 124);
      const foot = el("div", "lf-rg-src", [v.source, `độ cao phóng đại ${P.exag}×`, P.credit].filter(Boolean).join(" · "));
      st.appendChild(foot);
      inner._lf = { axis, rect, marks, title: title_, foot, x0, x1 };
    },
    enter(tl, inner, ln, ctx) {
      const S = inner._lf, t0 = ln.start;
      tl.fromTo(S.axis, { opacity: 0 }, { opacity: 1, duration: .5 }, t0);
      tl.fromTo(S.rect, { attr: { width: S.x0 } }, { attr: { width: S.x1 + 20 }, duration: 2.6, ease: "power1.inOut" }, t0 + .3);
      if (S.title) tl.fromTo(S.title, { opacity: 0, y: 14 }, { opacity: 1, y: 0, duration: .5 }, t0 + .2);
      tl.fromTo(S.foot, { opacity: 0 }, { opacity: 1, duration: .5 }, t0 + .6);
      S.marks.forEach((M, k) => {
        const t = when(ctx, M.m, t0 + 2.4 + k * 1.1);
        tl.fromTo([M.g, M.t], { opacity: 0 }, { opacity: 1, duration: .45, ease: "power2.out" }, t);
      });
    },
  };

  // ---- 3) Ảnh full không gắn thêm thẻ chữ; nhấn ý dùng visual beat riêng ----

  // ---- 4) Bút dạ quang / nét vẽ tay gắn vào các sơ đồ có sẵn ----
  // Gắn thêm vào một sơ đồ có sẵn: `measure` chạy NGAY SAU khi dựng (lúc chưa có
  // tween nào dịch/nghiêng phần tử -- đo vị trí mới đúng), `extra` chạy sau lối vào.
  const withInk = (base, extra, measure) => ({
    build(inner, ln, i, ctx) { base.build(inner, ln, i, ctx); if (measure) measure(inner, ln); },
    enter(tl, inner, ln, ctx) { base.enter(tl, inner, ln, ctx); extra(tl, inner, ln, ctx); },
  });
  // Danh sách: mục đang đọc được tô dạ quang.
  visuals.list = withInk(visuals.list, (tl, inner, ln, ctx) => {
    const items = ln.visual.items || [];
    (inner._marks || []).forEach((m, k) => sweep(tl, m, when(ctx, items[k], ln.start + .4 + k * .8) + .25, .45));
  }, (inner) => {
    inner._marks = inner._lf.rows.map((r) => marker(r.querySelector(".tx"), "var(--lf-marker)"));
  });
  // Thẻ năm: vòng tròn vẽ tay quanh năm được `mark` (hoặc thẻ cuối nếu không đánh dấu).
  visuals.years = withInk(visuals.years, (tl, inner, ln, ctx) => {
    const items = ln.visual.items || [], k = inner._circleAt, p = inner._circle;
    if (!p) return;
    const t = when(ctx, { at: items[k].at || ln.sentence_id, word: items[k].word || items[k].yr }, ln.start + 1) + .6;
    drawSketch(tl, p, t, .6);
  }, (inner, ln) => {
    const items = ln.visual.items || [];
    let k = items.findIndex((it) => it.mark);
    if (k < 0) k = items.length - 1;
    const card = inner._lf.cards[k]; if (!card) return;
    // Vòng vẽ tay là con của con số -> đi theo thẻ khi thẻ lật/bay vào.
    inner._circle = sketchOn(card.querySelector(".yr"), "loop", sketchLoop(50, 50, 47, 45, ln.sentence_id));
    inner._circleAt = k;
  });

  // ---- 5) Thẻ chương thêm biến thể "ink": gạch chân vẽ tay + chữ nhảy nấc ----
  CHAPTER_VARIANTS.push("ink");
  const chapBase = { build: chapter.build, enter: chapter.enter };
  chapter.build = function (inner, ln) {
    chapBase.build(inner, ln);
    // hạt bung ra khi thẻ chương vào (particle-burst)
    const b = el("div", "lf-burst");
    const r = HF.rng(HF.hashSeed("burst" + ln.sentence_id));
    for (let k = 0; k < 26; k++) {
      const d = el("i", ""); const a = (k / 26) * Math.PI * 2 + r() * .3, dist = 220 + r() * 360;
      d.dataset.x = String(Math.cos(a) * dist); d.dataset.y = String(Math.sin(a) * dist * .6);
      d.style.width = d.style.height = (3 + r() * 6).toFixed(1) + "px"; b.appendChild(d);
    }
    inner.querySelector(".lf-chap").appendChild(b);
    if (ln._chap === "ink") {
      inner._ink = sketchOn(inner.querySelector(".lf-chap-title"), "under", sketchUnder(2, 98, 45, ln.sentence_id));
      inner.querySelector(".lf-chap-rule").style.display = "none";
    }
  };
  chapter.enter = function (tl, inner, ln) {
    if (ln._chap === "ink") {
      const t0 = ln.start, q = (c) => inner.querySelector(c);
      tl.fromTo(q(".lf-chap-ghost"), { opacity: 0 }, { opacity: .5, duration: .6 }, t0);
      tl.fromTo(q(".lf-chap-no"), { opacity: 0 }, { opacity: 1, duration: .3, ease: twos(.3) }, t0 + .1);
      tl.fromTo(q(".lf-chap-title"), { opacity: 0, y: 40, rotation: -2 }, { opacity: 1, y: 0, rotation: 0, duration: .5, ease: twos(.5) }, t0 + .1);
      drawSketch(tl, inner._ink, t0 + .6, .5);
    } else chapBase.enter(tl, inner, ln);
    // set + to chứ không fromTo: fromTo vẽ trạng thái đầu ngay lúc dựng, hạt sẽ
    // lơ lửng giữa khung từ giây 0.
    const ps = inner.querySelectorAll(".lf-burst i"), tb = ln.start + .1;
    tl.set(ps, { x: 0, y: 0, opacity: 1, scale: 1 }, tb);
    tl.to(ps, { x: (k, e) => Number(e.dataset.x), y: (k, e) => Number(e.dataset.y), scale: .3,
      duration: 1.4, ease: "expo.out" }, tb);
    tl.to(ps, { opacity: 0, duration: 1.1, ease: "power2.in" }, tb + .3);
  };

  // Vệt sáng kính khi panel của sơ đồ vào (thẻ ngũ hành, thẻ so sánh, chip vòng con giáp).
  ["elements", "compare", "wheel"].forEach((k) => {
    visuals[k] = withInk(visuals[k], (tl, inner, ln) => {
      // Preset kinetic không dựng _lf. Vệt kính chỉ dành cho thẻ so sánh cũ.
      if (!inner._lf) return;
      const S = inner._lf;
      const panels = k === "elements" ? S.steps.map((s) => s.card) : k === "compare" ? [S.L, S.Rt] : S.steps.map((s) => s.chip).filter(Boolean);
      panels.forEach((p, i) => sheen(tl, p, ln.start + 1 + i * .4));
    });
  });

  // ---- 6) Không khí: hạt bay + vệt sáng analog theo chủ đề style ----
  function ambient(tl, DUR, ctx) {
    const root = ctx.root, stage = document.getElementById("stage");
    const layer = el("div", "lf-ambient"); root.insertBefore(layer, stage);
    const night = theme() === "night", r = HF.rng(HF.hashSeed("ambient|" + Math.round(DUR)));
    const N = night ? 34 : 12, parts = [];
    for (let k = 0; k < N; k++) {
      const p = el("i", night ? "mote" : "petal");
      const size = night ? 2 + r() * 5 : 14 + r() * 12;
      p.style.width = size + "px"; p.style.height = (night ? size : size * .62) + "px";
      p.style.left = (r() * 1920).toFixed(0) + "px";
      layer.appendChild(p);
      parts.push({ p, period: night ? 14 + r() * 16 : 11 + r() * 9, phase: r(), sway: (night ? 22 : 90) * (.5 + r()),
        spin: night ? 0 : 180 + r() * 240, peak: night ? .2 + r() * .5 : .55 });
    }
    // Một tween tiến trình duy nhất: vị trí mỗi hạt là hàm của t -> tất định khi
    // seek bất kỳ, không cần đặt tween ở thời điểm âm.
    const clock = { t: 0 }, y0 = night ? 1120 : -60, y1 = night ? -60 : 1140;
    const place = () => parts.forEach((q) => {
      const f = ((clock.t / q.period) + q.phase) % 1;
      q.p.style.transform = `translate(${(Math.sin(f * Math.PI * 4) * q.sway).toFixed(1)}px, ${(y0 + (y1 - y0) * f).toFixed(1)}px) rotate(${(f * q.spin).toFixed(0)}deg)`;
      q.p.style.opacity = (q.peak * Math.sin(f * Math.PI)).toFixed(3);
    });
    place();
    tl.to(clock, { t: DUR, duration: DUR, ease: "none", onUpdate: place }, 0);
    // Vệt sáng ấm quét qua mỗi lần sang chương (analog light leak).
    const leak = el("div", "lf-leak " + (night ? "night" : "paper")); root.insertBefore(leak, stage);
    (ctx.LINES || []).forEach((ln) => {
      if (!ln.chapter_no) return;
      const t = Math.max(0, ln.start - .4);
      tl.set(leak, { xPercent: -120, opacity: 0 }, t);
      tl.to(leak, { xPercent: 130, duration: 2.6, ease: "sine.inOut" }, t);
      tl.to(leak, { opacity: night ? .35 : .55, duration: 1.3, ease: "sine.out" }, t);
      tl.to(leak, { opacity: 0, duration: 1.3, ease: "sine.in" }, t + 1.3);
    });
  }

  /* ================= PHASE C (29/09/2026) =================
     Theo quy trình motion graphic "thuần code" (không footage): chữ động theo
     NGHĨA của từ, minh hoạ SVG tự vẽ nét, nền shader WebGL cho thẻ kết. */

  // ---- C2: chữ lớn với hiệu ứng theo nghĩa ----
  const FX_LEXICON = [
    ["dissolve", ["vô thường", "buông", "tan ", "qua đi", "biến mất", "không còn"]],
    ["rays", ["tỉnh thức", "bình an", "giác ngộ", "thành đạo", "ánh sáng", "thuận", "an lạc", "tỏa sáng"]],
    ["split", ["xung", "chia", "đối diện", "tách", "hai cực"]],
    ["crack", ["phá", "hại", "vỡ", "gián đoạn", "nứt", "hình "]],
    ["ripple", ["nước", "thủy", "sóng", "sông", "suối", "biển"]],
    ["wave", ["khổ", "buồn", "khóc", "lo ", "đau", "hận thù"]],
    ["flicker", ["lửa", "hỏa", "giận", "nóng"]],
    ["grow", ["mộc", "cây", "sinh ra", "lớn lên", "nảy mầm", "bắt đầu"]],
  ];
  function fxFor(text) {
    const t = " " + text.toLowerCase() + " ";
    for (const [fx, keys] of FX_LEXICON) if (keys.some((k) => t.includes(k))) return fx;
    return "slam";
  }
  const glyphs = (s) => Array.from((s || "").normalize("NFC"));

  // Kiểu chữ thẻ chữ (plan "wordts", 04/10/2026): trước đây mọi thẻ cùng Be Vietnam Pro 800 màu kem, chỉ khác
  // chuyển động -> người xem thấy "text nào cũng một màu một kiểu". Mỗi kênh một bộ kiểu hợp mood, pick() lấy
  // kiểu ÍT DÙNG NHẤT, không lặp ngay kiểu trước; spec "ts" ép một kiểu. Phông nạp ở bridge (WORDTS_FONTS).
  const TS_SETS = { bud: ["solid", "duo", "editorial", "serene", "script", "marker", "outline"],
                    fs: ["solid", "duo", "editorial", "gold", "poster", "outline", "marker"] };
  const TS_MIXED = new Set(["editorial", "serene", "script"]);
  const titleCase = (t) => t.toLowerCase().split(/(\s+)/).map((w) => w.charAt(0).toUpperCase() + w.slice(1)).join("");
  function wordStyle(v, fx) {
    const V = (window.__hyperframes && window.__hyperframes.getVariables && window.__hyperframes.getVariables()) || {};
    if (!V.ts) return "";
    let opts = TS_SETS[V.series] || TS_SETS.bud;
    if ((css("--lf-theme") || "").includes("paper")) opts = opts.filter((o) => o !== "gold" && o !== "marker");
    if (fx === "split" || fx === "crack") opts = opts.filter((o) => !["duo", "marker", "outline"].includes(o));
    return (v.ts && opts.includes(v.ts)) ? v.ts : pick("wordts", opts);
  }

  /* Kinetic beat text (#59). Chỉ chạy khi spec.preset là một trong 8 tên.
     Không có preset: word/quote/stat/compare/ask giữ nguyên đường cũ.
     Thiếu mốc từ hoặc thiếu ảnh: một lần hiện chữ, không hiệu ứng.
     Mức subtle|medium|impact. BUD (series bud) không được decode gắt. */
  const K_HOST = {
    kinetic_punch: "word", keyword_spotlight: "word", decode_reveal: "word", image_text_fusion: "word",
    number_impact: "stat", quote_reveal: "quote", contrast_split: "compare", question_answer: "ask",
  };
  const K_LEVEL = {
    subtle: { enter: 0.62, emphasis: 0.4, travel: 28, blur: 0, scale: 1.04, count: 1.9, startScale: 0.86 },
    medium: { enter: 0.46, emphasis: 0.32, travel: 64, blur: 6, scale: 1.12, count: 1.5, startScale: 0.62 },
    impact: { enter: 0.36, emphasis: 0.26, travel: 90, blur: 10, scale: 1.2, count: 1.25, startScale: 0.5 },
  };
  const K_FONTS = new Set(["Be Vietnam Pro", "Lora", "Playfair Display", "Fraunces", "Cormorant Garamond", "Charm"]);
  function kTypography() {
    const V = (window.__hyperframes && window.__hyperframes.getVariables && window.__hyperframes.getVariables()) || {};
    let t = V.typography;
    if (typeof t === "string") {
      try { t = JSON.parse(t); } catch (_) { t = {}; }
    }
    return (t && typeof t === "object") ? t : {};
  }
  function kSeries() {
    const V = (window.__hyperframes && window.__hyperframes.getVariables && window.__hyperframes.getVariables()) || {};
    return V.series || "";
  }
  function kNum(v, key, fb) {
    const n = Number(v && v[key]);
    return Number.isFinite(n) && n >= 0 ? n : fb;
  }
  function kNorm(s) {
    return clean(String(s || "")).toLowerCase().normalize("NFC").replace(/[^\p{L}\p{N}]/gu, "");
  }
  function kText(ln, v) {
    if (v && v.text) return clean(v.text);
    const hot = (ln.words || []).filter((w) => w.hot).map((w) => clean(w.w).replace(/[.,:;!?…]+$/g, "")).join(" ");
    if (hot) return hot;
    return clean((ln.words || []).map((w) => w.w).join(" "));
  }
  function kFace(cfg, text, kind) {
    if (!text) return "";
    if (kind === "quote" || kind === "ask" || cfg.level === "subtle") return text;
    if (glyphs(text).length > 48) return text;
    return text.toUpperCase();
  }
  function kAscii(text) {
    return /^[0-9A-Z ]+$/.test(String(text || "").normalize("NFC"));
  }
  function kTooFast(ln, text) {
    const span = Math.max(0.2, (ln.end || 0) - (ln.start || 0));
    return span + 0.05 < Math.max(1.5, glyphs(text).length * 0.05);
  }
  function kTimes(ln, tokens) {
    const said = (ln.words || []).filter((w) => w && Number.isFinite(w.t));
    if (!said.length || !tokens.length) return null;
    let j = 0, hit = 0, last = ln.start || 0;
    const out = tokens.map((tok) => {
      const key = kNorm(tok);
      let at = null;
      for (let i = j; i < said.length; i++) {
        if (key && kNorm(said[i].w) === key) { at = said[i].t; j = i + 1; hit++; break; }
      }
      if (at == null) at = last + 0.22;
      else at = Math.max(at, last + 0.04);
      last = at;
      return at;
    });
    if (tokens.length === 1) return hit ? out : null;
    return hit >= 2 ? out : null;
  }
  function kWords(box, text) {
    const parts = String(text || "").split(/\s+/).filter(Boolean);
    return parts.map((word, i) => {
      if (i) box.appendChild(document.createTextNode(" "));
      const wd = el("span", "wd");
      const ki = el("span", "ki", word);
      ki.setAttribute("data-layout-allow-overflow", "");
      wd.appendChild(ki);
      box.appendChild(wd);
      return { wd, ki, word };
    });
  }
  function kStage(cfg, extra) {
    const st = el("div", "lf-stage lf-kin lv-" + cfg.level + (extra ? " " + extra : ""));
    if (cfg.font && K_FONTS.has(cfg.font)) {
      st.classList.add("use-face");
      st.style.fontFamily = '"' + cfg.font + '", serif';
    }
    if (cfg.color) {
      st.classList.add("use-ink");
      st.style.color = cfg.color;
    }
    return st;
  }
  function kCfg(v) {
    const typo = kTypography();
    const pTypo = (typo.presets && typo.presets[v.preset]) || {};

    let level = ["subtle", "medium", "impact"].includes(v.level) ? v.level :
      (["subtle", "medium", "impact"].includes(pTypo.level) ? pTypo.level :
        (["subtle", "medium", "impact"].includes(typo.mac_dinh) ? typo.mac_dinh : "medium"));

    const decodeAllowed = v.decode !== undefined ? !!v.decode :
      (pTypo.decode !== undefined ? !!pTypo.decode : (typo.decode !== undefined ? !!typo.decode : true));
    if (v.preset === "decode_reveal" && !decodeAllowed) level = "subtle";

    const glitchAllowed = v.glitch !== undefined ? !!v.glitch :
      (pTypo.glitch !== undefined ? !!pTypo.glitch : (typo.glitch !== undefined ? !!typo.glitch : false));

    const font = v.font || pTypo.font || typo.font || "";
    const color = v.color || pTypo.color || pTypo.mau_chu || typo.mau_chu || "";

    const L = K_LEVEL[level];
    return {
      level, font, color,
      decode: decodeAllowed, glitch: glitchAllowed,
      entrance: kNum(v, "entrance", L.enter), emphasis: kNum(v, "emphasis", L.emphasis),
      hold: kNum(v, "hold", 0), exit: kNum(v, "exit", 0),
      travel: L.travel, blur: L.blur, scale: L.scale, count: L.count, startScale: L.startScale,
    };
  }
  function kSimple(tl, root, t0) {
    const bits = root.querySelectorAll(".wd, .krow, .kcard, .num, .klab, .ki");
    tl.set(bits, { opacity: 1, x: 0, y: 0, yPercent: 0, scale: 1, rotationX: 0, filter: "none" }, t0);
    tl.fromTo(root, { opacity: 0 }, { opacity: 1, duration: 0.42, ease: "power2.out", immediateRender: false }, t0);
    tl.set(root, { opacity: 1, filter: "none" }, t0 + 0.42);
  }
  function kKaraoke(tl, items, times, t0, t1) {
    const driver = { t: t0 }, A = 0.14, R = 0.28;
    tl.fromTo(driver, { t: t0 }, {
      t: t1, duration: Math.max(0.2, t1 - t0), ease: "none",
      immediateRender: false,
      onUpdate: () => {
        const t = driver.t;
        items.forEach((it, i) => {
          const s = times[i], e = times[i + 1] != null ? times[i + 1] : s + 0.42;
          let k = 0;
          if (t >= s && t < s + A) k = (t - s) / A;
          else if (t >= s + A && t < e) k = 1;
          else if (t >= e && t < e + R) k = 1 - ((t - e) / R) * 0.85;
          it.ki.style.transform = `scale(${(1 + 0.08 * k).toFixed(4)})`;
          it.ki.classList.toggle("hot", k > 0.55);
        });
      },
    }, t0);
  }
  const KINETIC = {
    take(inner, ln, host) {
      const v = ln.visual || {};
      if (K_HOST[v.preset] !== host) return false;
      const cfg = kCfg(v);
      const built = this.make[v.preset](inner, ln, cfg, v);
      if (built && built.st) applyOverlay(built.st, ln);
      inner._kin = Object.assign({ name: v.preset, cfg, v }, built);
      return true;
    },
    play(tl, inner, ln, ctx) {
      const K = inner._kin;
      if (!K) return;
      this.go[K.name](tl, inner, ln, ctx || {}, K);
    },
    make: {
      kinetic_punch(inner, ln, cfg, v) {
        const text = kFace(cfg, kText(ln, v), "punch");
        const parts = text.split(/\s*·\s*/).map((s) => s.trim()).filter(Boolean);
        const phrases = (parts.length > 1 ? parts : [text]).slice(0, 3);
        const st = kStage(cfg, "lf-kin-punch"); inner.appendChild(st);
        const box = el("div", "ktext"); st.appendChild(box);
        const rows = phrases.map((p) => {
          const row = el("div", "krow"); box.appendChild(row);
          return { row, text: p, words: kWords(row, p) };
        });
        const bar = el("i", "kbar"); box.appendChild(bar);
        return { st, box, rows, bar, text };
      },
      keyword_spotlight(inner, ln, cfg, v) {
        const text = kFace(cfg, kText(ln, v), "spot");
        const st = kStage(cfg, "lf-kin-spot"); inner.appendChild(st);
        const box = el("div", "ktext"); st.appendChild(box);
        return { st, box, words: kWords(box, text), text };
      },
      decode_reveal(inner, ln, cfg, v) {
        const text = kFace(cfg, v.text ? clean(v.text) : kText(ln, v), "punch");
        const st = kStage(cfg, "lf-kin-decode"); inner.appendChild(st);
        const box = el("div", "ktext"); st.appendChild(box);
        const ascii = kAscii(text) && cfg.level !== "subtle" && cfg.decode !== false;
        let chars = [];
        if (ascii) {
          const wd = el("span", "wd"); box.appendChild(wd);
          chars = glyphs(text).map((g) => {
            const ki = el("span", "ki", g); ki.setAttribute("data-layout-allow-overflow", "");
            wd.appendChild(ki); return ki;
          });
        }
        return { st, box, words: ascii ? [] : kWords(box, text), chars, text, ascii };
      },
      image_text_fusion(inner, ln, cfg, v) {
        const text = kFace(cfg, kText(ln, v), "spot");
        const st = kStage(cfg, "lf-kin-fuse" + (v.src ? " has-img" : "")); inner.appendChild(st);
        let img = null;
        if (v.src) {
          img = el("div", "fuse-img");
          img.style.backgroundImage = `url(${v.src})`;
          st.appendChild(img);
        }
        const panel = el("div", "fuse-panel"); st.appendChild(panel);
        const box = el("div", "ktext"); panel.appendChild(box);
        return { st, box, img, words: kWords(box, text), text, src: v.src || "" };
      },
      number_impact(inner, ln, cfg, v) {
        const st = kStage(cfg, "lf-kin-num lf-stat"); inner.appendChild(st);
        const svg = sv("svg", { viewBox: "-260 -260 520 520", class: "ring" }, st);
        sv("circle", { r: 230, class: "track" }, svg);
        const arc = sv("circle", { r: 230, class: "arc", transform: "rotate(-90)" }, svg);
        const target = Number(v.value) || 0;
        const plain = v.plain != null ? !!v.plain : (target >= 1000 && target <= 2100);
        const from = v.from != null ? Number(v.from) : (plain ? Math.max(0, target - 12) : 0);
        const fmt = (n) => { const s = String(Math.round(n)); return plain ? s : s.replace(/\B(?=(\d{3})+(?!\d))/g, "."); };
        const num = el("div", "num");
        const val = el("span", "kval", fmt(from)); num.appendChild(val);
        const suf = v.suffix ? el("span", "ksuf", v.suffix) : null;
        if (suf) num.appendChild(suf);
        const lab = el("div", "lab", v.label || "");
        st.appendChild(num); st.appendChild(lab);
        return { st, arc, num, val, suf, lab, from, target, plain, fmt, text: String(target) };
      },
      quote_reveal(inner, ln, cfg, v) {
        let words = (ln.words || []).map((w) => ({ t: clean(w.w), hot: !!w.hot, at: w.t }));
        const colon = words.findIndex((w) => /:$/.test(w.t));
        if (v.source && colon >= 0 && words.length - colon > 3) words = words.slice(colon + 1);
        const text = words.map((w) => w.t).join(" ") || kText(ln, v);
        const st = kStage(cfg, "lf-kin-quote" + (glyphs(text).length > 90 ? " long" : "")); inner.appendChild(st);
        const card = el("div", "kcard"); st.appendChild(card);
        const box = el("div", "ktext"); card.appendChild(box);
        const spans = words.length ? words.map((w, i) => {
          if (i) box.appendChild(document.createTextNode(" "));
          const wd = el("span", "wd mask");
          const ki = el("span", "ki", w.t);
          ki.setAttribute("data-layout-allow-overflow", "");
          wd.appendChild(ki); box.appendChild(wd);
          return { wd, ki, word: w.t, hot: w.hot, at: w.at };
        }) : kWords(box, text).map((it) => Object.assign(it, { hot: false, at: null }));
        let src = null;
        if (v.source) { src = el("div", "ksrc", "— " + v.source); card.appendChild(src); }
        return { st, card, box, spans, src, text };
      },
      contrast_split(inner, ln, cfg, v) {
        const st = kStage(cfg, "lf-kin-split"); inner.appendChild(st);
        const mk = (side, d) => {
          const c = el("div", "kcard " + side);
          if (d && d.eyebrow) c.appendChild(el("div", "keb", d.eyebrow));
          const hd = el("div", "khd"); c.appendChild(hd);
          const words = kWords(hd, (d && d.title) || "");
          if (d && d.body) c.appendChild(el("div", "kbd", d.body));
          const a = el("i", "kstrike a"), b = el("i", "kstrike b");
          c.appendChild(a); c.appendChild(b);
          st.appendChild(c);
          return { c, words, a, b, data: d || {} };
        };
        const title = v.title ? el("div", "ktitle", v.title) : null;
        if (title) st.appendChild(title);
        return { st, title, L: mk("left", v.left), R: mk("right", v.right), text: ((v.left && v.left.title) || "") + " " + ((v.right && v.right.title) || "") };
      },
      question_answer(inner, ln, cfg, v) {
        const qText = kFace(cfg, v.text ? clean(v.text) : kText(ln, v), "ask");
        const aText = v.answer ? clean(v.answer) : "";
        const st = kStage(cfg, "lf-kin-qa"); inner.appendChild(st);
        const q = el("div", "ktext kq"); st.appendChild(q);
        const a = el("div", "ktext ka"); st.appendChild(a);
        return { st, qWords: kWords(q, qText), aWords: aText ? kWords(a, aText) : [], q, a, text: qText + " " + aText, answer: aText };
      },
    },
    go: {
      kinetic_punch(tl, inner, ln, ctx, K) {
        const t0 = ln.start + 0.1;
        if (kTooFast(ln, K.text)) { kSimple(tl, K.box, t0); return; }
        const flat = [];
        K.rows.forEach((r) => r.words.forEach((w) => flat.push(w.word)));
        const times = kTimes(ln, flat);
        if (!times) { kSimple(tl, K.box, t0); return; }
        let cursor = 0;
        const axes = [
          (row, at) => tl.fromTo(row, { opacity: 0, scale: K.cfg.scale, filter: `blur(${K.cfg.blur}px)` },
            { opacity: 1, scale: 1, filter: "blur(0px)", duration: K.cfg.entrance, ease: "power4.out", immediateRender: false }, at),
          (row, at) => tl.fromTo(row, { opacity: 0, x: -K.cfg.travel },
            { opacity: 1, x: 0, duration: Math.min(0.48, K.cfg.entrance), ease: "expo.out", immediateRender: false }, at),
          (row, at) => tl.fromTo(row, { opacity: 0, y: Math.round(K.cfg.travel * 0.55) },
            { opacity: 1, y: 0, duration: K.cfg.entrance, ease: "circ.out", immediateRender: false }, at),
        ];
        K.rows.forEach((r, i) => {
          const at = Math.max(t0, times[cursor] - 0.04);
          cursor += r.words.length;
          tl.set(r.words.map((w) => w.wd), { opacity: 1 }, at);
          axes[i % 3](r.row, at);
          tl.set(r.row, { filter: "none", scale: 1, x: 0, y: 0, opacity: 1 }, at + K.cfg.entrance + 0.02);
        });
        const last = times[times.length - 1] + K.cfg.hold;
        tl.fromTo(K.bar, { scaleX: 0 }, { scaleX: 1, duration: K.cfg.emphasis, ease: "power2.out", immediateRender: false }, Math.min(last, ln.end - 0.35));
      },
      keyword_spotlight(tl, inner, ln, ctx, K) {
        const t0 = ln.start + 0.08, t1 = ln.end - 0.05;
        if (kTooFast(ln, K.text)) { kSimple(tl, K.box, t0); return; }
        const times = kTimes(ln, K.words.map((w) => w.word));
        if (!times) { kSimple(tl, K.box, t0); return; }
        K.words.forEach((w, i) => {
          const at = Math.max(t0, times[i] - 0.03);
          const y = i === K.words.length - 1 ? 64 : (w.word.length <= 2 ? 30 : 44);
          tl.set(w.wd, { opacity: 1 }, at);
          tl.fromTo(w.wd, { y }, { y: 0, duration: Math.min(0.2, K.cfg.entrance), ease: "power4.out", immediateRender: false }, at);
        });
        kKaraoke(tl, K.words, times, t0, t1);
        tl.set(K.words.map((w) => w.ki), { transform: "scale(1)" }, t1);
      },
      decode_reveal(tl, inner, ln, ctx, K) {
        const t0 = ln.start + 0.12;
        if (!K.ascii || kTooFast(ln, K.text)) {
          if (!kTimes(ln, K.words.map((w) => w.word)) || kTooFast(ln, K.text)) { kSimple(tl, K.box, t0); return; }
          KINETIC.go.keyword_spotlight(tl, inner, ln, ctx, { cfg: K.cfg, words: K.words, box: K.box, text: K.text });
          return;
        }
        const dur = K.cfg.level === "impact" ? 0.7 : 0.48;
        const pool = "0123456789";
        const driver = { p: 0 };
        tl.fromTo(driver, { p: 0 }, {
          p: 1, duration: dur, ease: "power2.out",
          immediateRender: false,
          onUpdate: () => {
            const p = driver.p;
            K.chars.forEach((ch, i) => {
              const local = Math.min(1, Math.max(0, (p * K.chars.length - i) / 1.2));
              if (local < 0.62) {
                const n = Math.floor(local * 6);
                const u = Math.abs(Math.sin(i * 12.9898 + n * 78.233));
                ch.textContent = pool[Math.floor(u * 10) % 10];
              } else ch.textContent = glyphs(K.text)[i];
              if (K.cfg.level === "impact") {
                const flip = local < 0.5 ? (1 - local / 0.5) * -80 : 0;
                ch.style.transform = `rotateX(${flip.toFixed(2)}deg)`;
              }
            });
          },
        }, t0);
        tl.set(K.box.querySelectorAll(".wd"), { opacity: 1 }, t0);
        tl.set(K.chars, { opacity: 1 }, t0);
        const done = t0 + dur + 0.02;
        const lock = { p: 0 };
        tl.to(lock, { p: 1, duration: 0.02, onUpdate: () => { K.chars.forEach((ch, i) => { ch.textContent = glyphs(K.text)[i]; ch.style.transform = "none"; }); } }, done);
      },
      image_text_fusion(tl, inner, ln, ctx, K) {
        const t0 = ln.start + 0.1;
        if (!K.src) { kSimple(tl, K.box, t0); return; }
        tl.fromTo(K.img, { opacity: 0, scale: 1.06 }, { opacity: 1, scale: 1, duration: 0.5, ease: "power2.out", immediateRender: false }, t0);
        const times = kTimes(ln, K.words.map((w) => w.word));
        if (!times || kTooFast(ln, K.text)) {
          tl.set(K.words.map((w) => w.wd), { opacity: 1, y: 0 }, t0 + 0.12);
          tl.fromTo(K.box, { opacity: 0 }, { opacity: 1, duration: 0.4, ease: "power2.out", immediateRender: false }, t0 + 0.12);
          return;
        }
        K.words.forEach((w, i) => {
          const at = Math.max(t0 + 0.16, times[i] - 0.02);
          tl.set(w.wd, { opacity: 1 }, at);
          tl.fromTo(w.wd, { y: 28 }, { y: 0, duration: 0.28, ease: "power3.out", immediateRender: false }, at);
        });
        kKaraoke(tl, K.words, times, t0, ln.end - 0.05);
        tl.set(K.img, { opacity: 1, scale: 1 }, ln.end - 0.05);
      },
      number_impact(tl, inner, ln, ctx, K) {
        const t0 = ln.start + 0.12;
        const room = Math.max(0.9, ln.end - t0 - 0.4);
        const dur = Math.min(K.cfg.count, 2.4, room);
        const o = { v: K.from };
        tl.fromTo(o, { v: K.from }, {
          v: K.target, duration: dur, ease: "power3.out",
          immediateRender: false,
          onUpdate: () => { K.val.textContent = K.fmt(o.v); },
        }, t0);
        tl.fromTo(K.num, { scale: K.cfg.startScale, opacity: 0 }, { scale: 1, opacity: 1, duration: dur, ease: "power3.out", immediateRender: false }, t0);
        drawOn(tl, K.arc, t0, dur, "power3.out");
        tl.fromTo(K.lab, { opacity: 0, y: 18 }, { opacity: 1, y: 0, duration: 0.4, ease: "power2.out", immediateRender: false }, Math.min(t0 + 0.25, ln.end - 0.5));
        if (K.suf) tl.fromTo(K.suf, { opacity: 0, y: 14 }, { opacity: 1, y: 0, duration: 0.35, ease: "power3.out", immediateRender: false }, t0 + dur);
        const lock = { p: 0 };
        tl.to(lock, { p: 1, duration: 0.02, onUpdate: () => { K.val.textContent = K.fmt(K.target); } }, t0 + dur);
        tl.set(K.num, { scale: 1, opacity: 1, filter: "none" }, Math.min(ln.end - 0.04, t0 + dur + 0.05));
      },
      quote_reveal(tl, inner, ln, ctx, K) {
        const t0 = ln.start + 0.1;
        const times = K.spans.map((s) => s.at).filter((t) => Number.isFinite(t));
        if (times.length < 2 || kTooFast(ln, K.text)) { kSimple(tl, K.card, t0); return; }
        tl.fromTo(K.card, { opacity: 0 }, { opacity: 1, duration: 0.3, ease: "power1.out", immediateRender: false }, t0);
        K.spans.forEach((s) => {
          const at = Math.max(t0, (Number.isFinite(s.at) ? s.at : t0) - 0.04);
          tl.set(s.ki, { yPercent: 130 }, 0);
          tl.to(s.ki, { yPercent: 0, duration: Math.max(0.42, K.cfg.entrance), ease: "power3.out" }, at);
          if (s.hot) {
            const m = marker(s.wd, null);
            sweep(tl, m, at + K.cfg.hold, K.cfg.emphasis);
          }
        });
        if (K.src) tl.fromTo(K.src, { opacity: 0 }, { opacity: 1, duration: 0.35, ease: "power2.out", immediateRender: false }, t0 + 0.3);
        tl.set(K.spans.map((s) => s.ki), { yPercent: 0 }, ln.end - 0.04);
      },
      contrast_split(tl, inner, ln, ctx, K) {
        const t0 = ln.start + 0.1;
        const words = K.L.words.concat(K.R.words).map((w) => w.word);
        const times = kTimes(ln, words);
        if (!times) { kSimple(tl, K.st, t0); return; }
        const tL = Math.max(t0, times[0] - 0.04);
        const tR = Math.max(tL + 0.2, times[K.L.words.length] || (tL + 0.6));
        tl.set(K.L.words.concat(K.R.words).map((w) => w.wd), { opacity: 1 }, t0);
        tl.fromTo(K.L.c, { opacity: 0, x: -K.cfg.travel }, { opacity: 1, x: 0, duration: Math.min(0.5, K.cfg.entrance + 0.05), ease: "expo.out", immediateRender: false }, tL);
        tl.fromTo(K.R.c, { opacity: 0, scale: K.cfg.level === "subtle" ? 1.04 : 1.12 },
          { opacity: 1, scale: 1, duration: K.cfg.entrance + 0.08, ease: "expo.out", immediateRender: false }, tR);
        const strikeAt = Math.min(tR + K.cfg.hold, ln.end - 0.45);
        if (K.cfg.level !== "subtle") {
          tl.fromTo(K.L.a, { scaleX: 0, rotation: -12 }, { scaleX: 1, rotation: -12, duration: 0.3, ease: "power2.out", immediateRender: false }, strikeAt);
          tl.fromTo(K.L.b, { scaleX: 0, rotation: 12 }, { scaleX: 1, rotation: 12, duration: 0.3, ease: "power2.out", immediateRender: false }, strikeAt + 0.15);
          tl.to(K.L.c, { opacity: 0.78, duration: 0.3, ease: "power2.out" }, strikeAt + 0.12);
        }
        if (K.title) tl.fromTo(K.title, { opacity: 0 }, { opacity: 1, duration: 0.35, immediateRender: false }, t0);
        tl.set([K.L.c, K.R.c], { x: 0, scale: 1, filter: "none" }, ln.end - 0.04);
      },
      question_answer(tl, inner, ln, ctx, K) {
        const t0 = ln.start + 0.1;
        if (!K.answer) { kSimple(tl, K.q, t0); return; }
        const qTimes = kTimes(ln, K.qWords.map((w) => w.word));
        if (!qTimes) { kSimple(tl, K.st, t0); return; }
        K.qWords.forEach((w, i) => {
          const at = Math.max(t0, qTimes[i]);
          tl.set(w.wd, { opacity: 1 }, at);
          tl.fromTo(w.ki, { yPercent: 120 }, { yPercent: 0, duration: Math.max(0.4, K.cfg.entrance), ease: "power3.out", immediateRender: false }, at);
        });
        let aAt = t0 + (ln.end - ln.start) * 0.55;
        if (K.v.answer_word && ctx.LINES) {
          const hit = when(ctx, { at: ln.sentence_id, word: K.v.answer_word }, aAt);
          if (Number.isFinite(hit)) aAt = hit;
        }
        aAt = Math.min(Math.max(aAt, t0 + 0.4), ln.end - 0.6);
        tl.set(K.aWords.map((w) => w.wd), { opacity: 1 }, aAt);
        tl.fromTo(K.a, { opacity: 0, scale: K.cfg.level === "impact" ? 1.16 : 1.06 },
          { opacity: 1, scale: 1, duration: 0.45, ease: "expo.out", immediateRender: false }, aAt);
        tl.set(K.a, { opacity: 1, scale: 1, filter: "none" }, ln.end - 0.04);
        tl.set(K.qWords.map((w) => w.ki), { yPercent: 0 }, ln.end - 0.04);
      },
    },
  };

  visuals.word = {
    build(inner, ln) {
      if (KINETIC.take(inner, ln, "word")) return;
      const v = ln.visual;
      const hot = (ln.words || []).filter((w) => w.hot).map((w) => clean(w.w).replace(/[.,:;!?]+$/, "")).join(" ");
      const raw = v.text || hot || clean((ln.key_parts || []).map((p) => p.t).join(" "));
      const plannedFx = (ln.text_effect || {}).word;
      let fx = v.fx || plannedFx || fxFor(raw.toUpperCase());
      let ts = wordStyle(v, fx);   // "" = kiểu cũ (một phông, một màu) khi plan không bật "wordts"
      if (ts && !v.fx && !plannedFx) { // kế hoạch toàn Long đã xoay thì không tự ép strike
        if (/^(KHÔNG PHẢI|CHẲNG PHẢI|ĐỪNG|SAI)\b[^·]*·/i.test(raw.trim())) fx = "strike";   // "KHÔNG PHẢI X · Y": gạch vế X
        // split/crack chồng hai bản chữ khít nhau: với kiểu chữ wordts + câu dài/có "·" hai nửa lệch, ra chữ dồn nét
        // và vạch nứt cắt ngang (L_fs_21 câu 14 "LỖI NÀY HẠI GÌ · ...", 05/10/2026) -> chỉ giữ cho thẻ ngắn một vế.
        else if ((fx === "split" || fx === "crack") && (raw.includes("·") || raw.length > 14)) fx = "slam";
        if (fx === "slam") fx = pick("wordmo", ["slam", "rise", "drop", "type", "sync", "flip", "wipe", "zoom"]
          .concat(ts === "serene" || ts === "script" ? ["breathe", "breathe"] : []));
        if (["duo", "marker", "outline"].includes(ts) && (fx === "split" || fx === "crack")) ts = wordStyle({}, fx);
      }
      ln._fx = fx;
      const text = TS_MIXED.has(ts) ? titleCase(raw) : raw.toUpperCase();
      const st = el("div", "lf-stage lf-word-stage lf-fx-" + fx + (ts ? " lf-ts-" + ts : "")); inner.appendChild(st);
      if (fx === "rays") {
        const s = sv("svg", { class: "lf-rays", viewBox: "-500 -500 1000 1000" }, st);
        for (let k = 0; k < 24; k++) {
          const a = (k / 24) * Math.PI * 2, w = k % 2 ? 0.035 : 0.06;
          sv("path", { d: `M0,0 L${Math.cos(a - w) * 520},${Math.sin(a - w) * 520} L${Math.cos(a + w) * 520},${Math.sin(a + w) * 520} Z` }, s);
        }
      }
      if (fx === "ripple") {
        const s = sv("svg", { width: 0, height: 0, style: "position:absolute" }, st);
        const f = sv("filter", { id: "lfRipple" + ln.sentence_id, x: "-20%", y: "-40%", width: "140%", height: "180%" }, s);
        sv("feTurbulence", { type: "fractalNoise", baseFrequency: "0.012 0.06", numOctaves: "2", seed: "3", result: "n" }, f);
        sv("feDisplacementMap", { in: "SourceGraphic", in2: "n", scale: "0", xChannelSelector: "R", yChannelSelector: "G" }, f);
      }
      const box = el("div", "lf-bigword");
      if (fx === "split" || fx === "crack") {  // hai bản chồng khít, mỗi bản giữ một nửa
        box.appendChild(el("div", "half top", text)); box.appendChild(el("div", "half bot", text));   // giữ một dòng: tách đôi 2 dòng cắt mất dấu
        if (fx === "crack") {
          const s = sv("svg", { class: "lf-crack", viewBox: "0 0 100 40", preserveAspectRatio: "none" }, box);
          const j = jitter(ln.sentence_id); let d = "M0,20";
          for (let x = 8; x <= 100; x += 8) d += ` L${x},${(20 + j() * 14).toFixed(1)}`;
          sv("path", { d, "vector-effect": "non-scaling-stroke" }, s);
        }
      } else {
        // Ký tự gom theo TỪ (không ngắt giữa từ): mỗi ký tự là một inline-block
        // nên trình duyệt được phép xuống dòng giữa hai ký tự bất kỳ -- ra
        // "NƯỚC CHỈ ĐANG BỊ KHU / ẤY" (L_bud_04 bản đầu).
        if (!ts) {
          text.split(/\s+/).forEach((word, wi) => {
            if (wi) box.appendChild(document.createTextNode(" "));
            const wd = el("span", "wd");
            glyphs(word).forEach((g) => wd.appendChild(el("span", "ch", g)));
            box.appendChild(wd);
          });
        } else {
          // "A · B": vế A nhỏ (dẫn), xuống dòng, vế B to màu nhấn. Một vế: nhấn 1-2 từ cuối (từ ghép tiếng Việt
          // thường là 2 tiếng). marker/solid/script/serene không nhấn màu riêng.
          const parts = text.split(/\s*·\s*/).filter(Boolean);
          const plain = ["solid", "marker", "script", "serene"].includes(ts);
          parts.forEach((part, pi) => {
            if (pi) box.appendChild(el("span", "lf-br"));
            const ws = part.split(/\s+/);
            const nAcc = parts.length > 1 ? (pi === parts.length - 1 ? ws.length : 0) : (ws.length >= 4 ? 2 : ws.length > 1 || ts === "duo" ? 1 : 0);
            ws.forEach((word, wi) => {
              if (wi) box.appendChild(document.createTextNode(" "));
              const cls = ["wd"];
              if (parts.length > 1 && pi < parts.length - 1) cls.push("p1");
              if (!plain && wi >= ws.length - nAcc) cls.push("acc");
              const wd = el("span", cls.join(" "));
              glyphs(word).forEach((g) => wd.appendChild(el("span", "ch", g)));
              box.appendChild(wd);
            });
          });
        }
      }
      if (fx === "wipe") box.appendChild(el("i", "ts-under"));
      if (fx === "strike") {   // vạch gạch chỉ phủ vế đầu (phần ngộ nhận), bọc các từ vế đầu vào một khối
        const p1 = [...box.querySelectorAll(".wd.p1")];
        if (p1.length) {
          const wrap = el("span", "ts-p1"); p1[0].before(wrap);
          let n = wrap.nextSibling;
          while (n && !(n.classList && n.classList.contains("lf-br"))) { const nx = n.nextSibling; wrap.appendChild(n); n = nx; }
          wrap.appendChild(el("i", "ts-strike"));
        } else box.appendChild(el("i", "ts-strike"));
      }
      const rules = [];
      if (ts === "editorial") ["top", "bot"].forEach((k) => { const r = el("div", "ts-rule " + k); st.appendChild(r); rules.push(r); });
      if (ts === "poster") { const r = el("div", "ts-bar"); st.appendChild(r); rules.push(r); }
      if (fx === "ripple") box.style.filter = `url(#lfRipple${ln.sentence_id})`;
      st.appendChild(box);
      if (text.length > 14) box.classList.add("long");
      if (text.length > 22) box.classList.add("xlong");
      inner._lf = { st, box, text, fx, ts, rules };
    },
    enter(tl, inner, ln) {
      if (inner._kin) { KINETIC.play(tl, inner, ln); return; }
      const S = inner._lf, fx = S.fx, t0 = ln.start + .1, span = Math.max(1.5, ln.end - ln.start);
      if (["rise", "drop", "type", "sync", "flip", "wipe", "breathe"].includes(fx))
        tl.fromTo(S.st, { scale: 1 }, { scale: 1.035, duration: span + .5, ease: "none" }, t0);
      if (S.ts === "marker")   // bút dạ quang quét sau từng từ
        tl.fromTo(S.box.querySelectorAll(".wd"), { backgroundSize: "0% 100%" }, { backgroundSize: "100% 100%", duration: .4, stagger: .1, ease: "power2.out" }, t0 + .15);
      if (S.rules && S.rules.length)
        tl.fromTo(S.rules, { scaleX: 0 }, { scaleX: 1, duration: .6, stagger: .08, ease: "power3.out" }, t0 + .2);
      const chs = S.box.querySelectorAll(".ch");
      const r = HF.rng(HF.hashSeed("fx" + ln.sentence_id));
      if (fx === "split" || fx === "crack") {
        const top = S.box.querySelector(".top"), bot = S.box.querySelector(".bot");
        tl.fromTo(S.box, { opacity: 0, scale: 1.25 }, { opacity: 1, scale: 1, duration: .45, ease: "power4.out" }, t0);
        if (fx === "split") {
          tl.to(top, { y: -46, x: -18, duration: .7, ease: "expo.out" }, t0 + .6);
          tl.to(bot, { y: 46, x: 18, duration: .7, ease: "expo.out" }, t0 + .6);
        } else {
          const p = S.box.querySelector(".lf-crack path");
          tl.fromTo(S.box.querySelector(".lf-crack"), { clipPath: "inset(0 100% 0 0)" }, { clipPath: "inset(0 0% 0 0)", duration: .35, ease: twos(.35) }, t0 + .5);
          tl.to(top, { y: -8, x: -10, rotation: -1.5, duration: .18, ease: "power4.out" }, t0 + .85);
          tl.to(bot, { y: 10, x: 12, rotation: 1.2, duration: .18, ease: "power4.out" }, t0 + .85);
        }
      } else if (fx === "dissolve") {  // hiện rồi tan: từng chữ bay lên, nhoè, mờ
        tl.fromTo(chs, { opacity: 0, y: 30 }, { opacity: 1, y: 0, duration: .5, stagger: .04, ease: "power3.out" }, t0);
        // Câu dài: tan ở ~2 giây để lại màn trống hết phần còn lại của câu (b44_a, f40_c 04/10/2026; V2 gọi là
        // "dead air"). Giữ chữ tới gần cuối câu rồi mới tan.
        const at = span > 4.5 ? t0 + span - 1.9 : t0 + Math.min(span * .55, 2.2);
        chs.forEach((c) => tl.to(c, { y: -(60 + r() * 140), x: (r() - .5) * 120, rotation: (r() - .5) * 60, opacity: 0,
          filter: "blur(6px)", duration: 1.4 + r() * .6, ease: "power2.in" }, at + r() * .5));
      } else if (fx === "rays") {
        tl.fromTo(chs, { opacity: 0, filter: "blur(10px)" }, { opacity: 1, filter: "blur(0px)", duration: .6, stagger: .03 }, t0);
        const rays = S.st.querySelector(".lf-rays");
        tl.fromTo(rays, { opacity: 0, scale: .6, rotation: 0 }, { opacity: 1, scale: 1, duration: 1.2, ease: "power2.out" }, t0 + .3);
        tl.to(rays, { rotation: 25, duration: span + .5, ease: "none" }, t0 + .3);
        tl.fromTo(S.box, { textShadow: "0 0 0px rgba(255,220,140,0)" }, { textShadow: "0 0 60px rgba(255,220,140,.9)", duration: 1 }, t0 + .4);
      } else if (fx === "ripple") {
        const dm = S.st.querySelector("feDisplacementMap"), tb = S.st.querySelector("feTurbulence");
        tl.fromTo(chs, { opacity: 0 }, { opacity: 1, duration: .5, stagger: .03 }, t0);
        tl.fromTo(dm, { attr: { scale: 60 } }, { attr: { scale: 6 }, duration: 1.4, ease: "power2.out" }, t0);
        tl.fromTo(tb, { attr: { baseFrequency: "0.012 0.06" } }, { attr: { baseFrequency: "0.02 0.09" }, duration: span, ease: "sine.inOut" }, t0);
      } else if (fx === "wave") {
        tl.fromTo(chs, { opacity: 0 }, { opacity: 1, duration: .4, stagger: .03 }, t0);
        chs.forEach((c, k) => tl.fromTo(c, { y: 0 }, { y: 16, duration: .5, ease: "sine.inOut", yoyo: true,
          repeat: Math.max(1, Math.floor(span / .5)), delay: 0 }, t0 + .3 + k * .06));
      } else if (fx === "flicker") {  // lửa: sáng tối chập chờn theo chuỗi tất định
        tl.fromTo(chs, { opacity: 0, y: 20 }, { opacity: 1, y: 0, duration: .35, stagger: .03 }, t0);
        let t = t0 + .5;
        while (t < t0 + span) { const d = .06 + r() * .12;
          tl.to(S.box, { opacity: .55 + r() * .45, textShadow: `0 0 ${20 + r() * 50}px rgba(255,120,40,.9)`, duration: d, ease: "none" }, t); t += d; }
      } else if (fx === "grow") {  // chữ nhú lên từ mặt đất
        tl.fromTo(chs, { scaleY: 0, transformOrigin: "50% 100%", opacity: 0 }, { scaleY: 1, opacity: 1, duration: .6, stagger: .07, ease: "power3.out" }, t0);
      } else if (fx === "rise") {  // từng từ trồi lên sau mép che (kiểu Vox)
        S.box.querySelectorAll(".wd").forEach((wd, k) =>
          tl.fromTo(wd.querySelectorAll(".ch"), { yPercent: 125 }, { yPercent: 0, duration: .46, ease: "power3.out" }, t0 + k * .07));
      } else if (fx === "drop") {  // từng từ rơi xuống, nảy nhẹ
        tl.fromTo(S.box.querySelectorAll(".wd"), { y: -120, opacity: 0 }, { y: 0, opacity: 1, duration: .6, ease: "expo.out", stagger: .08 }, t0);
      } else if (fx === "type") {  // máy đánh chữ, xong trong ~1 giây
        const step = Math.min(.06, 1.1 / Math.max(1, chs.length));
        chs.forEach((c, k) => tl.fromTo(c, { opacity: 0 }, { opacity: 1, duration: .01 }, t0 + k * step));
      } else if (fx === "sync") {   // mỗi từ hiện ĐÚNG lúc giọng đọc tới (mốc từ hf_align); từ nhấn nảy khi được đọc
        const norm = (x) => clean(String(x)).toLowerCase().normalize("NFC").replace(/[^\p{L}\p{N}]/gu, "");
        const said = (ln.words || []).map((w) => ({ k: norm(w.w), t: w.t }));
        let j = 0, last = t0 - .2;
        const wds = [...S.box.querySelectorAll(".wd")], times = [];
        wds.forEach((wd) => {
          const key = norm(wd.textContent);
          let at = null;
          for (let i = j; i < said.length; i++) if (said[i].k === key) { at = said[i].t; j = i + 1; break; }
          at = at == null ? last + .22 : Math.max(at, last + .06);
          times.push(last = at);
        });
        // từ đầu được đọc muộn (cụm nằm cuối câu) -> hiện mờ trước để khỏi trống màn (luật "dead air" của V2)
        const pre = times.length && times[0] - t0 > 1.2;
        if (pre) tl.fromTo(wds, { opacity: 0 }, { opacity: .16, duration: .5 }, t0 + .1);
        wds.forEach((wd, k) => {
          const at = times[k];
          tl.fromTo(wd, { opacity: pre ? .16 : 0, y: pre ? 0 : 46, scale: 1.4, filter: "blur(6px)" },
            { opacity: 1, y: 0, scale: 1, filter: "blur(0px)", duration: .3, ease: "power3.out", immediateRender: !pre }, at - .06);
        });
      } else if (fx === "flip") {   // từng từ lật 3D từ chân lên
        tl.set(S.box, { perspective: 900 }, t0);
        tl.fromTo(S.box.querySelectorAll(".wd"), { rotationX: -95, opacity: 0, transformOrigin: "50% 100%" },
          { rotationX: 0, opacity: 1, duration: .55, stagger: .09, ease: "power3.out" }, t0);
      } else if (fx === "wipe") {   // vệt quét mở chữ, rồi gạch chân màu nhấn vẽ ra
        tl.fromTo(S.box, { clipPath: "inset(-30% 100% -30% 0)" }, { clipPath: "inset(-30% 0% -30% 0)", duration: .7, ease: "power3.inOut" }, t0);
        const u = S.box.querySelector(".ts-under");
        if (u) tl.fromTo(u, { scaleX: 0 }, { scaleX: 1, duration: .45, ease: "power3.out" }, t0 + .65);
      } else if (fx === "zoom") {   // từ xa lao tới, nhoè -> nét (SLAM zoom của V2), rồi trôi chậm
        tl.fromTo(S.box, { scale: .28, opacity: 0, filter: "blur(16px)" }, { scale: 1, opacity: 1, filter: "blur(0px)", duration: .42, ease: "expo.out" }, t0);
        tl.to(S.box, { scale: 1.05, duration: Math.max(1, span - .4), ease: "none" }, t0 + .42);
      } else if (fx === "breathe") {   // chữ giãn rộng + nhoè khép lại thành nét (thanh thoát, hợp BUD)
        tl.fromTo(S.box, { opacity: 0, letterSpacing: ".38em", filter: "blur(16px)" },
          { opacity: 1, letterSpacing: "0em", filter: "blur(0px)", duration: 1.1, ease: "power3.out" }, t0);
      } else if (fx === "strike") {  // hiện chữ rồi gạch ngang phần sai
        tl.fromTo(chs, { opacity: 0, scale: 1.5 }, { opacity: 1, scale: 1, duration: .28, stagger: .025, ease: "power4.out" }, t0);
        const at = t0 + Math.min(1.3, span * .45), line = S.box.querySelector(".ts-strike");
        if (line) tl.fromTo(line, { scaleX: 0 }, { scaleX: 1, duration: .3, ease: "power2.out" }, at);
        tl.to(S.box.querySelectorAll(".ts-p1"), { opacity: .55, duration: .3 }, at + .15);
      } else {
        tl.fromTo(chs, { opacity: 0, scale: 1.8, filter: "blur(8px)" }, { opacity: 1, scale: 1, filter: "blur(0px)", duration: .32, stagger: .05, ease: "power4.out" }, t0);
      }
    },
  };

  // ---- C3: minh hoạ SVG tự vẽ nét ----
  const ILLUS = {
    // Con đường một điểm tụ, máy quay dolly tiến về chân trời.
    road(s) {
      const g = sv("g", {}, s), hz = 380;
      sv("path", { d: `M0,${hz} L1920,${hz}`, class: "il-line thin" }, g);
      [[-900, 0], [900, 0], [-420, 0], [420, 0]].forEach(([x]) => sv("path", { d: `M${960 + x * 1.6},1080 L960,${hz}`, class: "il-line" + (Math.abs(x) < 500 ? " thin" : "") }, g));
      const dash = sv("path", { d: `M960,1080 L960,${hz}`, class: "il-dash" }, g);
      [[300, 250, 120], [1560, 240, 140], [620, 300, 70], [1320, 305, 60]].forEach(([x, w, h]) =>
        sv("path", { d: `M${x - w / 2},${hz} L${x},${hz - h} L${x + w / 2},${hz}`, class: "il-line thin" }, g));
      const sun = sv("circle", { cx: 960, cy: hz - 10, r: 70, class: "il-sun" }, g);
      return { g, dash, sun, cam: g };
    },
    // Núi nhiều lớp, mặt trời lên kèm tia sáng.
    sunrise(s) {
      const g = sv("g", {}, s);
      const sun = sv("circle", { cx: 960, cy: 700, r: 110, class: "il-sun" }, g);
      const rays = sv("g", { class: "il-rays" }, g);
      for (let k = 0; k < 16; k++) { const a = Math.PI + (k / 15) * Math.PI;
        sv("path", { d: `M${960 + Math.cos(a) * 150},${700 + Math.sin(a) * 150} L${960 + Math.cos(a) * 260},${700 + Math.sin(a) * 260}`, class: "il-line thin" }, rays); }
      const far = sv("path", { d: "M0,760 L240,600 L420,690 L640,540 L900,720 L1150,560 L1380,700 L1600,590 L1920,720 L1920,1080 L0,1080 Z", class: "il-fill far" }, g);
      const near = sv("path", { d: "M0,860 L300,740 L560,830 L820,700 L1100,860 L1400,730 L1700,850 L1920,780 L1920,1080 L0,1080 Z", class: "il-fill near" }, g);
      return { g, sun, rays, far, near, cam: g };
    },
    // Hoa sen nở trên mặt nước, gợn sóng lan ra.
    lotus(s) {
      const g = sv("g", { transform: "translate(960,620)" }, s);
      const ripples = [1, 2, 3].map((k) => sv("ellipse", { cx: 0, cy: 150, rx: 120 * k, ry: 26 * k, class: "il-line thin" }, g));
      const petals = [];
      [[-70, 1.0], [-35, 1.08], [0, 1.15], [35, 1.08], [70, 1.0], [-110, .85], [110, .85]].forEach(([a, k]) => {
        const p = sv("path", { d: `M0,120 C${-60 * k},40 ${-40 * k},${-120 * k} 0,${-190 * k} C${40 * k},${-120 * k} ${60 * k},40 0,120 Z`,
          class: "il-line petal", transform: `rotate(${a} 0 120)` }, g);
        petals.push(p);
      });
      return { g, petals, ripples, cam: g };
    },
    // Trăng khuyết, mây trôi, sao nhấp nháy.
    moon(s) {
      const g = sv("g", {}, s);
      const moon = sv("path", { d: "M1040,260 A150,150 0 1 0 1040,560 A118,118 0 1 1 1040,260 Z", class: "il-line il-moon" }, g);
      const clouds = [[520, 520, 1], [1320, 640, 1.3], [880, 780, .9]].map(([x, y, k]) =>
        sv("path", { d: `M${x - 180 * k},${y} q${40 * k},-60 ${100 * k},-30 q${40 * k},-70 ${120 * k},-20 q${60 * k},-30 ${90 * k},20 q${50 * k},10 ${50 * k},30 Z`, class: "il-line thin" }, g));
      const r = HF.rng(HF.hashSeed("stars"));
      const stars = Array.from({ length: 26 }, () => sv("circle", { cx: r() * 1920, cy: r() * 520, r: 1.5 + r() * 2.5, class: "il-star" }, g));
      return { g, moon, clouds, stars, cam: g };
    },
    // Ngôi nhà nét vẽ, cửa chính, la bàn hướng (phong thuỷ nhà ở).
    house(s) {
      const g = sv("g", { transform: "translate(960,560)" }, s);
      const parts = [
        "M-300,120 L-300,-60 L0,-260 L300,-60 L300,120 Z", "M-360,-40 L0,-300 L360,-40",
        "M-60,120 L-60,-20 L60,-20 L60,120", "M-230,0 L-130,0 L-130,70 L-230,70 Z", "M130,0 L230,0 L230,70 L130,70 Z",
        "M-420,120 L420,120"].map((d) => sv("path", { d, class: "il-line" }, g));
      const comp = sv("g", { transform: "translate(470,-190)" }, g);
      sv("circle", { r: 90, class: "il-line thin" }, comp);
      const needle = sv("path", { d: "M0,-78 L14,0 L0,78 L-14,0 Z", class: "il-fill needle" }, comp);
      [["B", 0, -112], ["N", 0, 128], ["Đ", 118, 10], ["T", -118, 10]].forEach(([t, x, y]) => {
        const e = sv("text", { x, y, class: "il-label" }, comp); e.textContent = t; });
      return { g, parts, comp, needle, cam: g };
    },
  };
  visuals.illus = {
    build(inner, ln) {
      const v = ln.visual, st = el("div", "lf-stage lf-illus"); inner.appendChild(st);
      const s = sv("svg", { viewBox: "0 0 1920 1080", class: "lf-illus-svg", preserveAspectRatio: PORTRAIT ? "xMidYMid slice" : "xMidYMid meet" }, st);
      const make = ILLUS[v.scene] || ILLUS.sunrise;
      inner._lf = { st, s, scene: v.scene in ILLUS ? v.scene : "sunrise", P: make(s), title: title(st, v.title, 150, 124) };
    },
    enter(tl, inner, ln, ctx) {
      const S = inner._lf, P = S.P, t0 = ln.start, span = Math.max(2, ctx.until - t0);
      const draw = (els, at, dur, each) => [].concat(els).forEach((p, k) => drawOn(tl, p, at + k * (each || 0), dur, "power2.inOut"));
      if (S.title) tl.fromTo(S.title, { opacity: 0 }, { opacity: 1, duration: .5 }, t0 + .2);
      if (S.scene === "road") {
        draw(Array.from(P.g.querySelectorAll(".il-line")), t0, 1.2, .08);
        tl.fromTo(P.sun, { attr: { cy: 470 }, opacity: 0 }, { attr: { cy: 300 }, opacity: 1, duration: span, ease: "sine.out" }, t0 + .6);
        tl.fromTo(P.dash, { strokeDashoffset: 0 }, { strokeDashoffset: -600, duration: span, ease: "none" }, t0);
        tl.fromTo(P.cam, { scale: 1, svgOrigin: "960 380" }, { scale: 1.35, duration: span, ease: "power1.in" }, t0 + .8);  // dolly
      } else if (S.scene === "sunrise") {
        tl.fromTo(P.far, { y: 60, opacity: 0 }, { y: 0, opacity: 1, duration: 1.2, ease: "power3.out" }, t0);
        tl.fromTo(P.near, { y: 120, opacity: 0 }, { y: 0, opacity: 1, duration: 1.2, ease: "power3.out" }, t0 + .2);
        tl.fromTo(P.sun, { attr: { cy: 900 } }, { attr: { cy: 560 }, duration: span, ease: "sine.out" }, t0 + .3);
        tl.fromTo(P.rays, { opacity: 0, y: 340 }, { opacity: 1, y: 0, duration: span, ease: "sine.out" }, t0 + .3);
        draw(Array.from(P.rays.children), t0 + 1.2, .6, .05);
        tl.fromTo(P.near, { x: 0 }, { x: -40, duration: span, ease: "none", immediateRender: false }, t0 + 1.4);   // parallax
        tl.fromTo(P.far, { x: 0 }, { x: -14, duration: span, ease: "none", immediateRender: false }, t0 + 1.4);
      } else if (S.scene === "lotus") {
        draw(P.ripples, t0, 1.0, .2);
        P.petals.forEach((p, k) => { drawOn(tl, p, t0 + .5 + k * .12, .9, "power2.inOut");
          tl.fromTo(p, { scale: .2, svgOrigin: "0 120" }, { scale: 1, duration: 1.1, ease: "power3.out" }, t0 + .5 + k * .12); });
        P.ripples.forEach((rp, k) => tl.to(rp, { scale: 1.12, opacity: .3, svgOrigin: "0 150", duration: 2, yoyo: true, repeat: Math.ceil(span / 4), ease: "sine.inOut" }, t0 + 1 + k * .5));
      } else if (S.scene === "moon") {
        drawOn(tl, P.moon, t0, 1.4, "power2.inOut");
        tl.fromTo(P.moon, { fillOpacity: 0 }, { fillOpacity: 1, duration: 1 }, t0 + 1.2);
        P.clouds.forEach((c, k) => { drawOn(tl, c, t0 + .4 + k * .2, 1.0);
          tl.to(c, { x: (k % 2 ? -1 : 1) * 90, duration: span, ease: "none" }, t0 + .4); });
        P.stars.forEach((st, k) => tl.fromTo(st, { opacity: 0 }, { opacity: 1, duration: .6, yoyo: true, repeat: Math.ceil(span / 1.2), ease: "sine.inOut" }, t0 + .2 + (k % 7) * .17));
      } else if (S.scene === "house") {
        draw(P.parts, t0, .9, .18);
        tl.fromTo(P.comp, { opacity: 0, scale: .6, svgOrigin: "0 0" }, { opacity: 1, scale: 1, duration: .6, ease: "power3.out" }, t0 + 1.2);
        tl.fromTo(P.needle, { rotation: -140, svgOrigin: "0 0" }, { rotation: 0, duration: 1.6, ease: "elastic.out(1, .5)" }, t0 + 1.4);
      }
      tl.fromTo(S.st, { scale: 1 }, { scale: 1.04, duration: span, ease: "none" }, t0);
    },
  };

  // ---- C4: thẻ kết nền shader WebGL (mây/mực chuyển động) ----
  // Thời gian shader lấy từ timeline (tween tiến trình), vẽ lại trong onUpdate:
  // seek tới đâu vẽ đúng khung đó. Không có WebGL -> nền gradient tĩnh.
  visuals.endcard = {
    build(inner, ln) {
      const v = ln.visual, st = el("div", "lf-stage lf-end"); inner.appendChild(st);
      const cv = el("canvas", "lf-end-gl"); cv.width = 960; cv.height = 540; st.appendChild(cv);
      const night = theme() === "night";
      const gl = cv.getContext("webgl", { preserveDrawingBuffer: true, antialias: false });
      let draw = null;
      if (gl) {
        const vs = "attribute vec2 p;void main(){gl_Position=vec4(p,0.,1.);}";
        const fs = `precision mediump float;uniform float t;uniform vec2 r;
          float h(vec2 p){return fract(sin(dot(p,vec2(127.1,311.7)))*43758.5453);}
          float n(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);
            return mix(mix(h(i),h(i+vec2(1,0)),f.x),mix(h(i+vec2(0,1)),h(i+vec2(1,1)),f.x),f.y);}
          float fbm(vec2 p){float v=0.,a=.5;for(int k=0;k<5;k++){v+=a*n(p);p*=2.03;a*=.5;}return v;}
          void main(){vec2 uv=gl_FragCoord.xy/r;vec2 q=uv*vec2(3.2,1.8);
            float c=fbm(q+vec2(t*.06,t*.02)+fbm(q*1.6-vec2(t*.04,0.)));
            vec3 a=${night ? "vec3(.03,.05,.14)" : "vec3(.94,.91,.84)"}, b=${night ? "vec3(.55,.42,.16)" : "vec3(.62,.30,.20)"};
            gl_FragColor=vec4(mix(a,b,smoothstep(.45,.95,c)*${night ? ".85" : ".55"}),1.);}`;
        const sh = (type, src) => { const s2 = gl.createShader(type); gl.shaderSource(s2, src); gl.compileShader(s2); return s2; };
        const pr = gl.createProgram(); gl.attachShader(pr, sh(gl.VERTEX_SHADER, vs)); gl.attachShader(pr, sh(gl.FRAGMENT_SHADER, fs));
        gl.linkProgram(pr);
        if (gl.getProgramParameter(pr, gl.LINK_STATUS)) {
          gl.useProgram(pr);
          const b = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, b);
          gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 1, -1, -1, 1, 1, 1]), gl.STATIC_DRAW);
          const loc = gl.getAttribLocation(pr, "p"); gl.enableVertexAttribArray(loc); gl.vertexAttribPointer(loc, 2, gl.FLOAT, false, 0, 0);
          const ut = gl.getUniformLocation(pr, "t"); gl.uniform2f(gl.getUniformLocation(pr, "r"), cv.width, cv.height);
          draw = (tt) => { gl.uniform1f(ut, tt); gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4); };
          draw(0);
        }
      }
      if (!draw) cv.classList.add("nogl");
      const box = el("div", "lf-end-box");
      box.appendChild(el("div", "lf-end-main", v.text || "Đăng ký kênh"));
      if (v.sub) box.appendChild(el("div", "lf-end-sub", v.sub));
      st.appendChild(box);
      inner._lf = { st, cv, draw, box };
    },
    enter(tl, inner, ln, ctx) {
      const S = inner._lf, t0 = ln.start, span = Math.max(2, ctx.until - t0);
      tl.fromTo(S.cv, { opacity: 0 }, { opacity: 1, duration: 1.0 }, t0);
      if (S.draw) { const clock = { t: 0 }; tl.to(clock, { t: span * 1.0 + 1, duration: span + 1, ease: "none", onUpdate: () => S.draw(clock.t) }, t0); }
      tl.fromTo(S.box.children, { opacity: 0, y: 30 }, { opacity: 1, y: 0, duration: .7, stagger: .25, ease: "expo.out" }, t0 + .4);
      sheen(tl, S.box, t0 + 1.1);
    },
  };

  /* ================= PHASE D: mượn từ hồ sơ S-tier (Youtube_Creator_V2) =================
     Ảnh tư liệu Commons + máy quay lia (doc), ảnh có vòng khoanh đỏ vẽ tay (photo),
     đồng hồ 12 canh giờ (clock), câu hỏi trong lặng (ask). Âm thanh của các cảnh
     này do hf_sfx.py đặt theo cùng mốc (when). */
  const FRAME = () => (PORTRAIT ? { W: 1080, H: 1920 } : { W: 1920, H: 1080 });

  // doc: moves [{at, word, x, y, z, d}] -- x,y = điểm ảnh (0..1) đặt vào tâm khung, z = độ phóng.
  visuals.doc = {
    build(inner, ln) {
      const v = ln.visual, F = FRAME(), st = el("div", "lf-stage lf-doc"); inner.appendChild(st);
      const img = el("div", "lf-doc-img " + (v.tone || "sepia")); st.appendChild(img);
      const k = Math.max(F.W / v.w, F.H / v.h), w = v.w * k, h = v.h * k;
      Object.assign(img.style, { width: w + "px", height: h + "px", backgroundImage: `url(${v.src})` });
      st.appendChild(el("div", "lf-doc-veil"));
      const tag = v.tag ? el("div", "lf-doc-tag", v.tag) : null;
      if (tag) st.appendChild(tag);
      inner._lf = { img, w, h, F, tag };
    },
    enter(tl, inner, ln, ctx) {
      const S = inner._lf, v = ln.visual, moves = v.moves && v.moves.length ? v.moves : [{ x: .5, y: .5, z: 1 }];
      const pos = (m) => {
        const z = Math.max(1, m.z || 1);
        let x = S.F.W / 2 - (m.x == null ? .5 : m.x) * S.w * z, y = S.F.H / 2 - (m.y == null ? .5 : m.y) * S.h * z;
        x = Math.min(0, Math.max(S.F.W - S.w * z, x)); y = Math.min(0, Math.max(S.F.H - S.h * z, y));
        return { x, y, scale: z };
      };
      tl.set(S.img, { transformOrigin: "0 0", ...pos(moves[0]) }, 0);
      tl.fromTo(S.img, { opacity: 0 }, { opacity: 1, duration: .35 }, ln.start);
      let prev = ln.start;
      moves.slice(1).forEach((m) => {
        const t = when(ctx, m, prev + 1.2), d = m.d || 1.6;
        tl.to(S.img, { ...pos(m), duration: d, ease: "power2.inOut" }, t - .2);
        prev = t;
      });
      if (S.tag) tl.fromTo(S.tag, { opacity: 0, y: 20 }, { opacity: 1, y: 0, duration: .5, ease: "power3.out" },
        when(ctx, v.tag_at || {}, ln.start + .6));
      // Kết vòng lặp (V.loop): cảnh đầu quay lại khung mở màn ở những khung cuối.
      const DUR = Number(ctx.V && ctx.V.duration) || 0;
      if (ctx.V && ctx.V.loop && ln.sentence_id === 1 && DUR)
        tl.to(S.img, { ...pos(moves[0]), duration: .4, ease: "power2.out" }, DUR - .45);
    },
  };

  // photo: ảnh in viền trắng hơi nghiêng + vòng khoanh đỏ vẽ tay. circles [{x,y,r,at,word}] theo tỉ lệ ảnh.
  visuals.photo = {
    build(inner, ln) {
      const v = ln.visual, F = FRAME(), st = el("div", "lf-stage lf-photo"); inner.appendChild(st);
      const maxW = F.W - 160, maxH = PORTRAIT ? 1000 : 740;
      const k = Math.min(maxW / v.w, maxH / v.h), w = Math.round(v.w * k), h = Math.round(v.h * k);
      const card = el("div", "lf-photo-card"); st.appendChild(card);
      const cardTop = PORTRAIT ? 330 + (1000 - h) / 2 : 70;  // nhãn ngay dưới ảnh, trên vùng phụ đề (~880)
      Object.assign(card.style, { width: w + "px", height: h + "px", marginLeft: (-w / 2) + "px", top: cardTop + "px" });
      const img = el("div", "lf-photo-img " + (v.tone || "color")); card.appendChild(img);
      img.style.backgroundImage = `url(${v.src})`;
      const marks = (v.circles || []).map((c, n) => {
        const box = el("div", "lf-photo-mark"); card.appendChild(box);
        const r = (c.r || .12) * Math.min(w, h);
        Object.assign(box.style, { left: (c.x * w - r) + "px", top: (c.y * h - r) + "px", width: 2 * r + "px", height: 2 * r + "px" });
        const p = sketchOn(box, "loop", sketchLoop(50, 50, 46, 46, (ln.sentence_id * 7 + n)));
        return { p, c, box };
      });
      const lab = v.label ? el("div", "lf-photo-label", v.label) : null;
      if (lab) { st.appendChild(lab); lab.style.top = (PORTRAIT ? 330 + (1000 + h) / 2 + 40 : cardTop + h + 44) + "px"; }
      inner._lf = { card, marks, lab, n: ln.sentence_id };
    },
    enter(tl, inner, ln, ctx) {
      const S = inner._lf, rot = S.n % 2 ? -2.2 : 2.0;
      tl.fromTo(S.card, { y: -180, rotation: rot * 3, opacity: 0 }, { y: 0, rotation: rot, opacity: 1, duration: .55, ease: twos(.55) }, ln.start);
      tl.to(S.card, { scale: 1.04, duration: Math.max(1, ctx.until - ln.start), ease: "none" }, ln.start + .5);
      S.marks.forEach((m) => drawSketch(tl, m.p, when(ctx, m.c, ln.start + .8), .45));
      if (S.lab) tl.fromTo(S.lab, { opacity: 0, y: 16 }, { opacity: 1, y: 0, duration: .45 },
        S.marks.length ? when(ctx, S.marks[0].c, ln.start + .8) + .3 : ln.start + .6);
    },
  };

  // clock: 12 canh giờ trên mặt 24 giờ. steps [{at, word, chi}] -> tô cung giờ + kim chỉ + thẻ.
  const CANH = { "Tý": "23:00 – 01:00", "Sửu": "01:00 – 03:00", "Dần": "03:00 – 05:00", "Mão": "05:00 – 07:00",
    "Thìn": "07:00 – 09:00", "Tỵ": "09:00 – 11:00", "Ngọ": "11:00 – 13:00", "Mùi": "13:00 – 15:00",
    "Thân": "15:00 – 17:00", "Dậu": "17:00 – 19:00", "Tuất": "19:00 – 21:00", "Hợi": "21:00 – 23:00" };
  visuals.clock = {
    build(inner, ln) {
      const v = ln.visual, st = el("div", "lf-stage lf-clock"); inner.appendChild(st);
      const wrap = el("div", "lf-clock-wrap"); st.appendChild(wrap);
      const sz = PORTRAIT ? 800 : 660;
      if (!PORTRAIT) {
        Object.assign(wrap.style, {
          left: ((1920 - sz) / 2) + "px",
          top: "100px",
          width: sz + "px",
          height: sz + "px"
        });
      }
      const svg = sv("svg", { viewBox: "-500 -500 1000 1000" }, wrap);
      const ring = sv("circle", { r: 470, class: "ring" }, svg);
      const arc = (a0, a1, r0, r1) => {
        const P = (a, r) => [Math.cos(a) * r, Math.sin(a) * r].map((x) => x.toFixed(1)).join(",");
        return `M${P(a0, r1)} A${r1},${r1} 0 0 1 ${P(a1, r1)} L${P(a1, r0)} A${r0},${r0} 0 0 0 ${P(a0, r0)} Z`;
      };
      const sectors = {}, labels = [];
      CHI.forEach((c, k) => {   // Tý ở đỉnh (0 giờ), mỗi chi một cung 30°
        const mid = (k * 30 - 90) * Math.PI / 180, a0 = mid - Math.PI / 12, a1 = mid + Math.PI / 12;
        sectors[c] = sv("path", { d: arc(a0 + .01, a1 - .01, 250, 440), class: "sec" }, svg);
        const t = sv("text", { x: (Math.cos(mid) * 345).toFixed(1), y: (Math.sin(mid) * 345).toFixed(1), class: "chi" }, svg);
        t.textContent = c; labels.push(t);
      });
      const ticks = sv("g", {}, svg);
      for (let h = 0; h < 24; h++) {
        const a = (h * 15 - 90) * Math.PI / 180, r2 = h % 2 ? 458 : 450;
        sv("line", { x1: Math.cos(a) * 470, y1: Math.sin(a) * 470, x2: Math.cos(a) * r2, y2: Math.sin(a) * r2, class: "tk" }, ticks);
        if (h % 6 === 0) { const n = sv("text", { x: Math.cos(a) * 205, y: Math.sin(a) * 205, class: "hr" }, svg); n.textContent = String(h); }
      }
      const hand = sv("g", { class: "hand" }, svg);
      sv("line", { x1: 0, y1: 30, x2: 0, y2: -230, class: "hand-l" }, hand);
      sv("circle", { r: 16, class: "hub" }, svg);
      const chips = (v.steps || []).map((s) => {
        const c = el("div", "lf-clock-chip"); st.appendChild(c);
        if (!PORTRAIT) {
          c.style.top = "775px";
        }
        c.innerHTML = `<b>GIỜ ${esc(String(s.chi || "").toUpperCase())}</b><span>${CANH[s.chi] || ""}</span>`;
        return c;
      });
      const tt = title(st, v.title, PORTRAIT ? 60 : 150, PORTRAIT ? 330 : 110);  // dưới dòng đầu trang
      inner._lf = { wrap, ring, sectors, labels, ticks, hand, chips, tt };
    },
    enter(tl, inner, ln, ctx) {
      const S = inner._lf, v = ln.visual, t0 = ln.start;
      if (S.tt) tl.fromTo(S.tt, { opacity: 0, y: 14 }, { opacity: 1, y: 0, duration: .5 }, t0 + .1);
      drawOn(tl, S.ring, t0, 1.0, "power2.inOut");
      tl.fromTo(Object.values(S.sectors), { opacity: 0, scale: .6, svgOrigin: "0 0" },
        { opacity: 1, scale: 1, duration: .5, ease: "power3.out", stagger: .06 }, t0 + .2);
      tl.fromTo(S.labels, { opacity: 0 }, { opacity: 1, duration: .3, stagger: .06 }, t0 + .45);
      tl.fromTo(S.ticks, { opacity: 0 }, { opacity: 1, duration: .6 }, t0 + .3);
      tl.set(S.hand, { rotation: 0, svgOrigin: "0 0" }, 0);
      let prev = null;
      (v.steps || []).forEach((st, k) => {
        const t = when(ctx, st, t0 + 1.2 + k * 1.2), sec = S.sectors[st.chi];
        if (!sec) return;
        const deg = CHI.indexOf(st.chi) * 30;
        tl.to(S.hand, { rotation: deg, svgOrigin: "0 0", duration: .7, ease: "power3.out" }, t - .15);
        if (prev) tl.to(prev, { fill: "var(--lf-clock-sec)", duration: .3 }, t);
        tl.to(sec, { fill: css("--accent"), duration: .35 }, t);
        tl.fromTo(sec, { scale: 1, svgOrigin: "0 0" }, { scale: 1.06, svgOrigin: "0 0", duration: .3, yoyo: true, repeat: 1 }, t);
        if (k) tl.to(S.chips[k - 1], { opacity: 0, duration: .2 }, t);
        tl.fromTo(S.chips[k], { opacity: 0, y: 24 }, { opacity: 1, y: 0, duration: .4, ease: "power3.out" }, t + .05);
        prev = sec;
      });
      tl.to(S.wrap, { rotation: 0, scale: 1.0, duration: Math.max(1, ctx.until - t0), ease: "none" }, t0);
    },
  };

  // ask: câu hỏi trong LẶNG -- chữ lớn, không phụ đề, không tiếng (hf_sfx + mux tắt nhạc nền).
  visuals.ask = {
    build(inner, ln) {
      if (KINETIC.take(inner, ln, "ask")) return;
      const st = el("div", "lf-stage lf-ask"); applyOverlay(st, ln); inner.appendChild(st);
      const text = (ln.visual.text || clean((ln.words || []).map((w) => w.w).join(" ")));
      const q = el("div", "lf-ask-q"); st.appendChild(q);
      const words = text.split(/\s+/).map((w) => { const s = el("span", "aw", w); q.appendChild(s); q.appendChild(document.createTextNode(" ")); return s; });
      inner._lf = { words };
    },
    enter(tl, inner, ln) {
      if (inner._kin) { KINETIC.play(tl, inner, ln); return; }
      const S = inner._lf, words = ln.words || [];
      // Cả câu hỏi hiện NGAY đầu cảnh (người xem đọc trong lặng); chữ đang được đọc sáng lên.
      S.words.forEach((s, k) => {
        tl.fromTo(s, { opacity: 0, y: 26, filter: "blur(6px)" }, { opacity: .55, y: 0, filter: "blur(0px)", duration: .45, ease: "power3.out" }, ln.start + .05 + k * .06);
        if (words[k]) tl.to(s, { opacity: 1, duration: .2 }, words[k].t - .03);
      });
    },
  };

  /* ================= E: cảnh VẼ thay tư liệu (video dài 30+ phút) =================
     Khi không có ảnh thật đúng nghĩa: rối bóng (shadow), gieo quẻ (hexagram),
     ô Lạc Thư (luoshu), dấu chân trên bản đồ. Mọi cảnh dựng lại gắn nhãn MINH HOẠ. */
  const NIGHT = () => theme() !== "paper";
  function shadowDefs(svg, id) {
    const defs = sv("defs", {}, svg);
    const g = sv("radialGradient", { id: "shg" + id, cx: "50%", cy: "42%", r: "75%" }, defs);
    const stops = NIGHT()
      ? [["0%", "#f2c274", .95], ["38%", "#b8742e", .85], ["72%", "#3a220f", 1], ["100%", "#0b0a12", 1]]
      : [["0%", "#fbf1d8", 1], ["45%", "#f1e0b8", 1], ["80%", "#dcc596", 1], ["100%", "#c9ad7a", 1]];
    stops.forEach(([o, c, a]) => sv("stop", { offset: o, "stop-color": c, "stop-opacity": a }, g));
    const f = sv("filter", { id: "shb" + id, x: "-5%", y: "-5%", width: "110%", height: "110%" }, defs);
    sv("feGaussianBlur", { stdDeviation: 1.6 }, f);
    return { grad: `url(#shg${id})`, blur: `url(#shb${id})` };
  }
  const INK = () => (NIGHT() ? "#090705" : "#22180f");
  const SHADOW = {
    // Gốc bồ-đề đêm trăng: người ngồi thiền nhìn từ phía sau (không vẽ mặt -- như nghệ
    // thuật Phật giáo sơ kỳ Sanchi/Bharhut chỉ dùng biểu tượng).
    bodhi(g, P) {
      const ink = INK();
      P.moon = sv("circle", { cx: 1500, cy: 230, r: 74, fill: NIGHT() ? "#fff3d6" : "#fffaf0", opacity: .85 }, g);
      P.far = sv("path", { d: "M0,650 C220,560 380,610 560,580 C760,540 900,620 1100,590 C1320,555 1500,610 1700,575 C1800,560 1880,590 1920,600 L1920,1080 L0,1080 Z",
        fill: ink, opacity: .38 }, g);
      P.river = sv("g", {}, g);
      sv("rect", { x: 0, y: 700, width: 1920, height: 60, fill: ink, opacity: .55 }, P.river);
      P.shimmer = [0, 1, 2].map((k) => sv("path", { d: `M0,${712 + k * 16} L1920,${712 + k * 16}`, stroke: NIGHT() ? "#f6d7a0" : "#fff7e6",
        "stroke-width": 2.5, "stroke-dasharray": "60 140", opacity: .55, fill: "none" }, P.river));
      P.ground = sv("path", { d: "M0,760 C400,748 900,770 1300,756 C1600,746 1800,760 1920,756 L1920,800 L0,800 Z", fill: ink }, g);
      const tree = sv("g", {}, g); P.tree = tree;
      sv("path", { d: "M640,780 C650,700 630,620 600,560 C580,520 560,470 520,430 L540,420 C580,455 610,500 630,540 C640,470 655,420 700,370 L716,384 C680,430 668,490 672,560 C700,500 760,460 820,440 L826,458 C770,480 712,530 694,600 C690,660 700,720 712,780 Z", fill: ink }, tree);
      const r = HF.rng(HF.hashSeed("bodhi"));
      P.canopy = sv("g", {}, tree);
      for (let k = 0; k < 46; k++) {
        const a = r() * Math.PI * 2, d = Math.sqrt(r()) * 1;
        sv("circle", { cx: 640 + Math.cos(a) * 330 * d, cy: 330 + Math.sin(a) * 170 * d, r: 55 + r() * 60, fill: ink }, P.canopy);
      }
      P.leaves = [];
      for (let k = 0; k < 34; k++) {   // lá bồ-đề hình tim, đuôi nhọn, lắc nhẹ ở rìa tán
        const a = (k / 34) * Math.PI * 2, x = 640 + Math.cos(a) * 400, y = 330 + Math.sin(a) * 215;
        if (y > 470) continue;
        const lf = sv("path", { d: "M0,0 C-16,-10 -22,-30 -10,-40 C-4,-44 0,-40 0,-34 C0,-40 4,-44 10,-40 C22,-30 16,-10 0,0 L0,14 Z",
          fill: ink, transform: `translate(${x},${y}) rotate(${(a * 180) / Math.PI + 90}) scale(${1 + r() * .5})` }, P.canopy);
        P.leaves.push(lf);
      }
      P.figure = sv("path", { d: "M790,778 C790,742 812,712 838,702 C828,692 824,680 826,666 C828,646 842,634 858,634 C874,634 888,646 890,666 C892,680 888,692 878,702 C904,712 926,742 926,778 Z", fill: ink }, g);
      P.stars = Array.from({ length: 14 }, () => sv("circle", { cx: 900 + r() * 1000, cy: 60 + r() * 300, r: 1.6 + r() * 1.8, fill: "#fff6dc", opacity: 0 }, g));
    },
    // Đêm rời cung: sân trong (màn sáng) bên trái, cung điện mờ ở xa, tường thành + cổng
    // hai cánh ở tiền cảnh bên phải. Ngựa vẽ TRƯỚC tường -> đi qua cổng thì bị tường che,
    // chỉ lộ trong khung cổng (bóng đen trên bóng đen thì hoà làm một, không thấy ngựa).
    departure(g, P) {
      const ink = INK();
      P.moon = sv("circle", { cx: 980, cy: 200, r: 62, fill: NIGHT() ? "#fff3d6" : "#fffaf0", opacity: .85 }, g);
      const pal = sv("g", { opacity: .42 }, g); P.far = pal;
      sv("path", { d: "M40,790 L40,560 C40,470 90,440 130,400 C170,440 220,470 220,560 L220,790 Z M120,400 L130,360 L140,400 Z", fill: ink }, pal);
      sv("path", { d: "M240,790 L240,600 C240,540 280,520 310,500 C340,520 380,540 380,600 L380,790 Z", fill: ink }, pal);
      sv("path", { d: "M400,790 L400,620 L420,620 C450,580 560,580 590,620 L610,620 L610,790 Z", fill: ink }, pal);
      for (let k = 0; k < 3; k++) sv("rect", { x: 100 + k * 160, y: 660, width: 26, height: 50, rx: 13, fill: NIGHT() ? "#f2c274" : "#fff6dc", opacity: .8 }, pal);
      P.ground = sv("rect", { x: 0, y: 788, width: 1920, height: 30, fill: ink }, g);
      const hr = sv("g", { transform: "translate(200,790)" }, g); P.horse = hr;
      const body = sv("g", {}, hr); P.hbody = body;
      sv("path", { d: "M-150,-150 C-150,-185 -110,-200 -40,-198 C20,-196 70,-200 95,-215 C110,-250 120,-285 150,-300 L178,-292 L200,-270 L192,-258 L168,-262 C160,-240 150,-215 140,-195 C130,-170 120,-150 100,-140 C40,-128 -60,-128 -120,-135 Z", fill: ink }, body);
      sv("path", { d: "M-150,-170 C-185,-165 -205,-140 -215,-100 L-206,-98 C-195,-128 -178,-148 -150,-152 Z", fill: ink }, body);
      sv("path", { d: "M-20,-198 C-30,-235 -10,-265 10,-280 C14,-300 30,-312 40,-300 C48,-292 44,-280 36,-276 C46,-262 48,-238 36,-210 L60,-205 C66,-188 40,-190 20,-196 Z", fill: ink }, body);
      sv("path", { d: "M12,-292 L22,-322 L32,-292 Z", fill: ink }, body);
      P.legs = [[-120, 0], [-95, 1], [70, 1], [95, 0]].map(([x, ph]) => {
        const l = sv("path", { d: `M${x - 12},-142 L${x - 8},-70 L${x - 12},0 L${x + 8},0 L${x + 10},-70 L${x + 12},-142 Z`, fill: ink }, body);
        return { l, x, ph };
      });
      const wall = sv("g", {}, g); P.palace = wall;
      sv("path", { d: "M1300,790 L1300,440 L1340,440 L1340,410 L1380,410 L1380,440 L1680,440 L1680,410 L1720,410 L1720,440 L1780,440 L1780,410 L1820,410 L1820,440 L1920,440 L1920,790 L1640,790 L1640,560 C1640,520 1600,500 1530,500 C1460,500 1420,520 1420,560 L1420,790 Z", fill: ink }, wall);
      sv("path", { d: "M1380,446 L1380,410 C1380,330 1440,300 1530,260 C1620,300 1680,330 1680,410 L1680,446 Z", fill: ink }, wall);
      P.doorL = sv("rect", { x: 1420, y: 520, width: 110, height: 270, fill: ink }, g);
      P.doorR = sv("rect", { x: 1530, y: 520, width: 110, height: 270, fill: ink }, g);
    },
    // Rừng đêm (Trung Bộ 86): một người đi thong thả phía trước, một người chạy hết sức phía sau
    // mà không đuổi kịp. Không vẽ vũ khí, không vẽ mặt -- chỉ bóng dáng.
    forest(g, P) {
      const ink = INK(), r = HF.rng(HF.hashSeed("forest"));
      P.moon = sv("circle", { cx: 1450, cy: 190, r: 58, fill: NIGHT() ? "#fff3d6" : "#fffaf0", opacity: .8 }, g);
      P.far = sv("g", { opacity: .35 }, g);
      for (let k = 0; k < 16; k++) { const x = k * 130 + r() * 60, w = 18 + r() * 16;
        sv("path", { d: `M${x},790 L${x + 4},0 L${x + w},0 L${x + w - 4},790 Z`, fill: ink }, P.far); }
      sv("path", { d: "M0,0 L1920,0 L1920,90 C1600,150 1300,70 1000,130 C700,180 400,90 0,140 Z", fill: ink }, P.far);
      P.trees = sv("g", {}, g);
      [[60, 46], [420, 38], [880, 30], [1340, 42], [1760, 52]].forEach(([x, w]) => {
        sv("path", { d: `M${x},800 C${x + 6},500 ${x - 8},250 ${x + 4},-20 L${x + w},-20 C${x + w - 10},250 ${x + w + 6},520 ${x + w + 4},800 Z`, fill: ink }, P.trees);
        sv("path", { d: `M${x + w / 2},${300 + r() * 120} C${x + w + 60},${260 + r() * 60} ${x + w + 120},${240 + r() * 40} ${x + w + 170},${230 + r() * 40} L${x + w + 172},${244 + r() * 30} C${x + w + 110},${262} ${x + w + 50},${300} ${x + w / 2},${330 + r() * 100} Z`, fill: ink }, P.trees);
      });
      P.ground = sv("path", { d: "M0,790 C500,770 1100,800 1920,780 L1920,830 L0,830 Z", fill: ink }, g);
      const mk = sv("g", { transform: "translate(1060,790)" }, g); P.monk = sv("g", {}, mk);
      sv("circle", { cx: 0, cy: -178, r: 19, fill: ink }, P.monk);
      sv("path", { d: "M-24,-150 C-30,-120 -34,-60 -40,0 L34,0 C30,-60 26,-120 22,-150 C10,-160 -12,-160 -24,-150 Z", fill: ink }, P.monk);
      sv("path", { d: "M18,-140 C34,-110 40,-90 36,-70 L28,-68 C28,-90 22,-108 10,-130 Z", fill: ink }, P.monk);
      const ch = sv("g", { transform: "translate(380,790)" }, g); P.chaser = sv("g", {}, ch);
      sv("circle", { cx: 6, cy: -182, r: 18, fill: ink }, P.chaser);
      sv("path", { d: "M-16,-160 C-6,-166 20,-166 28,-156 L40,-90 L-6,-86 Z", fill: ink }, P.chaser);
      P.clegs = [[-4, 1], [24, -1]].map(([x, s]) => sv("path", { d: `M${x - 8},-90 L${x + 8},-90 L${x + 6},0 L${x - 6},0 Z`, fill: ink }, P.chaser));
      P.carms = [[0, 1], [26, -1]].map(([x]) => sv("path", { d: `M${x - 5},-152 L${x + 5},-152 L${x + 4},-100 L${x - 4},-100 Z`, fill: ink }, P.chaser));
    },
    // Ngọn đèn dầu (Trường Bộ 16: "hãy tự mình là ngọn đèn cho chính mình"): bấc bắt lửa, rồi
    // nhiều ngọn đèn nhỏ sáng dần ở xa.
    lamp(g, P) {
      const ink = INK();
      P.far = sv("rect", { x: 0, y: 862, width: 1920, height: 14, fill: ink, opacity: .9 }, g);   // mép bàn mỏng: vùng phụ đề bên dưới vẫn sáng
      P.lamp = sv("g", {}, sv("g", { transform: "translate(860,822)" }, g));   // nhóm trong để tween y không đè translate
      sv("path", { d: "M-170,-60 C-150,10 150,10 170,-60 C120,-40 -120,-40 -170,-60 Z", fill: ink }, P.lamp);
      sv("path", { d: "M150,-58 C190,-90 230,-92 250,-80 C220,-74 190,-66 168,-50 Z", fill: ink }, P.lamp);
      sv("path", { d: "M-40,-2 L40,-2 L60,40 L-60,40 Z", fill: ink }, P.lamp);
      P.wick = sv("path", { d: "M232,-82 L240,-104", stroke: ink, "stroke-width": 6, "stroke-linecap": "round" }, P.lamp);
      P.flame = sv("path", { d: "M240,-104 C214,-140 226,-190 240,-230 C254,-190 268,-140 240,-104 Z", fill: NIGHT() ? "#ffcf73" : "#e2661f", opacity: 0 }, P.lamp);
      P.core = sv("path", { d: "M240,-108 C230,-128 234,-152 240,-170 C246,-152 250,-128 240,-108 Z", fill: NIGHT() ? "#fff6dc" : "#ffc04d", opacity: 0 }, P.lamp);
      const r = HF.rng(HF.hashSeed("lamps"));
      P.small = Array.from({ length: 26 }, (_, k) => {
        const x = 80 + r() * 1760, y = 560 + r() * 160, s = .22 + r() * .26;
        const gg = sv("g", { transform: `translate(${x},${y}) scale(${s})`, opacity: 0 }, g);
        sv("path", { d: "M0,-104 C-26,-140 -14,-190 0,-230 C14,-190 26,-140 0,-104 Z", fill: NIGHT() ? "#ffcf73" : "#e2661f" }, gg);
        return gg;
      });
    },
    // Rùa thần nổi lên từ sông Lạc, trên mai có chín nhóm chấm (Lạc Thư).
    turtle(g, P) {
      const ink = INK();
      P.moon = sv("circle", { cx: 1560, cy: 200, r: 60, fill: NIGHT() ? "#fff3d6" : "#fffaf0", opacity: .7 }, g);
      P.far = sv("path", { d: "M0,600 C200,520 420,560 640,530 C860,500 1100,560 1320,520 C1560,480 1760,540 1920,520 L1920,1080 L0,1080 Z", fill: ink, opacity: .3 }, g);
      const t = sv("g", {}, sv("g", { transform: "translate(960,560)" }, g)); P.tt = t;
      sv("path", { d: "M-290,-30 C-360,-80 -400,-60 -410,-20 C-380,-10 -330,-6 -290,10 Z M290,-30 C360,-80 400,-60 410,-20 C380,-10 330,-6 290,10 Z M-250,90 C-320,130 -340,170 -320,190 C-290,170 -250,140 -220,110 Z M250,90 C320,130 340,170 320,190 C290,170 250,140 220,110 Z M-40,-170 C-50,-230 -20,-262 0,-262 C20,-262 50,-230 40,-170 Z", fill: ink }, t);
      sv("ellipse", { cx: 0, cy: 0, rx: 300, ry: 185, fill: ink }, t);
      const ring = NIGHT() ? "#f2c274" : "#f6e3b8";
      sv("ellipse", { cx: 0, cy: 0, rx: 262, ry: 154, fill: "none", stroke: ring, "stroke-width": 2, opacity: .35 }, t);
      const LS = [[4, 9, 2], [3, 5, 7], [8, 1, 6]];
      P.dots = [];
      LS.forEach((row, ry) => row.forEach((n, rx) => {
        const cx = (rx - 1) * 150, cy = (ry - 1) * 92;
        for (let k = 0; k < n; k++) {
          const a = (k / n) * Math.PI * 2 - Math.PI / 2, rr = n === 1 ? 0 : 12 + n * 2.2;
          const d = sv("circle", { cx: cx + Math.cos(a) * rr, cy: cy + Math.sin(a) * rr * .8, r: 7,
            fill: n % 2 ? "#fff3d6" : "none", stroke: "#fff3d6", "stroke-width": 2.4, opacity: 0 }, t);
          P.dots.push({ d, n, cell: ry * 3 + rx });
        }
      }));
      P.waves = [0, 1, 2, 3].map((k) => sv("path", {
        d: Array.from({ length: 26 }, (_, i) => `${i ? "L" : "M"}${i * 90 - 120},${720 + k * 34 + (i % 2 ? -12 : 12)}`).join(" ") + ` L2300,1080 L-120,1080 Z`,
        fill: ink, opacity: .55 + k * .12 }, g));
    },
  };
  visuals.shadow = {
    build(inner, ln, i) {
      const v = ln.visual, st = el("div", "lf-stage lf-shadow"); inner.appendChild(st);
      const svg = sv("svg", { viewBox: "0 0 1920 1080", class: "lf-shadow-svg", preserveAspectRatio: "xMidYMid slice" }, st);
      const D = shadowDefs(svg, ln.sentence_id);
      const screen = sv("rect", { x: -40, y: -40, width: 2000, height: 1160, fill: D.grad }, svg);
      const g = sv("g", { filter: D.blur, transform: v.scene === "bodhi" || !(v.scene in SHADOW) ? "translate(0,55)" : "" }, svg);
      const P = {};
      (SHADOW[v.scene] || SHADOW.bodhi)(g, P);
      const tag = el("div", "lf-shadow-tag", esc(v.tag || "MINH HOẠ")); st.appendChild(tag);
      inner._lf = { st, svg, screen, g, P, tag, scene: v.scene in SHADOW ? v.scene : "bodhi" };
    },
    enter(tl, inner, ln, ctx) {
      const S = inner._lf, P = S.P, v = ln.visual, t0 = ln.start, span = Math.max(2, ctx.until - t0);
      tl.fromTo(S.screen, { opacity: 0 }, { opacity: 1, duration: 1.0, ease: "power2.out" }, t0 - .2);
      // Đèn sau màn rối: chập chờn nhẹ, tất định theo hạt giống.
      const r = HF.rng(HF.hashSeed("flick" + ln.sentence_id));
      for (let t = t0 + 1; t < t0 + span; t += .35 + r() * .5) tl.to(S.screen, { opacity: .86 + r() * .14, duration: .18, ease: "sine.inOut" }, t);
      tl.fromTo(S.tag, { opacity: 0 }, { opacity: .8, duration: .5 }, t0 + .6);
      tl.fromTo(S.st, { scale: 1 }, { scale: 1.06, duration: span, ease: "none", transformOrigin: "50% 60%" }, t0);
      const step = (k, fb) => when(ctx, (v.steps || [])[k], fb);
      if (P.moon) tl.fromTo(P.moon, { opacity: 0, y: 40 }, { opacity: .85, y: 0, duration: 2, ease: "sine.out" }, t0);
      if (P.far) tl.fromTo(P.far, { opacity: 0, x: 0 }, { opacity: P.far.getAttribute("opacity"), x: -30, duration: span, ease: "none" }, t0);
      if (S.scene === "bodhi") {
        tl.fromTo([P.ground, P.river], { opacity: 0 }, { opacity: 1, duration: .8 }, t0);
        P.shimmer.forEach((s, k) => tl.fromTo(s, { strokeDashoffset: 0 }, { strokeDashoffset: -400 - k * 80, duration: span, ease: "none" }, t0));
        tl.fromTo(P.tree, { opacity: 0, y: 30 }, { opacity: 1, y: 0, duration: 1.4, ease: "power2.out" }, t0 + .3);
        P.leaves.forEach((lf, k) => tl.to(lf, { rotation: (k % 2 ? 6 : -6), svgOrigin: lf.getAttribute("transform").match(/translate\(([^)]+)\)/)[1].replace(",", " "),
          duration: 1.6 + (k % 5) * .2, yoyo: true, repeat: Math.ceil(span / 1.6), ease: "sine.inOut" }, t0 + .4 + (k % 7) * .1));
        tl.fromTo(P.figure, { opacity: 0 }, { opacity: 1, duration: 1.6, ease: "power1.inOut" }, t0 + 1.4);
        P.stars.forEach((s, k) => tl.to(s, { opacity: .8, duration: .8, yoyo: true, repeat: Math.ceil(span / 1.6), ease: "sine.inOut" }, t0 + .8 + k * .23));
      } else if (S.scene === "departure") {
        tl.fromTo([P.palace, P.ground, P.doorL, P.doorR], { opacity: 0 }, { opacity: 1, duration: .9 }, t0);
        const open = step(0, t0 + span * .45);
        // Ngựa bước chậm qua sân tới trước cổng, cổng mở (bản lề hai bên), rồi phi qua cổng.
        tl.fromTo(P.horse, { x: 60, opacity: 0 }, { x: 1000, opacity: 1, duration: Math.max(1, open - t0 - .2), ease: "sine.inOut" }, t0 + .2);
        tl.to(P.doorL, { scaleX: .06, svgOrigin: "1420 655", duration: 1.2, ease: "power2.inOut" }, open);
        tl.to(P.doorR, { scaleX: .06, svgOrigin: "1640 655", duration: 1.2, ease: "power2.inOut" }, open);
        const go = open + 1.0, out = Math.max(go + 1.2, t0 + span - .2);
        tl.to(P.horse, { x: 2300, duration: out - go, ease: "power1.in" }, go);
        const gait = (from, to, per) => { for (let t = from, k = 0; t < to; t += per, k++) {
          P.legs.forEach((L) => tl.to(L.l, { rotation: ((k + L.ph) % 2 ? 1 : -1) * (per < .3 ? 24 : 12), svgOrigin: `${L.x} -140`, duration: per, ease: "sine.inOut" }, t));
          tl.to(P.hbody, { y: (k % 2) * (per < .3 ? -14 : -5), duration: per, ease: "sine.inOut" }, t); } };
        gait(t0 + .2, open, .42);
        gait(go, out, .2);
      } else if (S.scene === "forest") {
        tl.fromTo([P.trees, P.ground], { opacity: 0 }, { opacity: 1, duration: 1.0 }, t0);
        const stop = step(0, t0 + span * .6);
        // Người đi trước bước đều; người phía sau chạy (nhún nhanh) nhưng khoảng cách KHÔNG đổi.
        tl.fromTo(P.monk.parentNode, { x: 1060, y: 790 }, { x: 1320, y: 790, duration: Math.max(1, stop - t0), ease: "none" }, t0);
        tl.fromTo(P.chaser.parentNode, { x: 380, y: 790 }, { x: 640, y: 790, duration: Math.max(1, stop - t0), ease: "none" }, t0);
        for (let t = t0, k = 0; t < stop; t += .5, k++) tl.to(P.monk, { y: k % 2 ? -3 : 0, duration: .5, ease: "sine.inOut" }, t);
        for (let t = t0, k = 0; t < stop; t += .18, k++) {
          tl.to(P.chaser, { y: k % 2 ? -10 : 0, rotation: 12, svgOrigin: "0 0", duration: .18, ease: "sine.inOut" }, t);
          P.clegs.forEach((l, j) => tl.to(l, { rotation: ((k + j) % 2 ? 1 : -1) * 28, svgOrigin: `${j ? 24 : -4} -90`, duration: .18 }, t));
        }
        tl.to(P.chaser, { rotation: 0, y: 0, duration: .5, ease: "power2.out" }, stop);
        P.clegs.forEach((l) => tl.to(l, { rotation: 0, duration: .4 }, stop));
      } else if (S.scene === "lamp") {
        tl.fromTo(P.lamp, { opacity: 0, y: 30 }, { opacity: 1, y: 0, duration: 1.4, ease: "power2.out" }, t0);
        const lit = step(0, t0 + 1.5), many = step(1, lit + span * .5);
        tl.fromTo(P.flame, { opacity: 0, scale: .2, svgOrigin: "240 -104" }, { opacity: 1, scale: 1, duration: .8, ease: "power3.out" }, lit);
        tl.to(P.core, { opacity: 1, duration: .6 }, lit + .2);
        for (let t = lit + 1, k = 0; t < t0 + span; t += .4, k++) tl.to(P.flame, { scaleY: k % 2 ? .92 : 1.05, scaleX: k % 2 ? 1.04 : .97, svgOrigin: "240 -104", duration: .4, ease: "sine.inOut" }, t);
        P.small.forEach((m, k) => tl.to(m, { opacity: .9, duration: .6 }, many + k * .12));
      } else if (S.scene === "turtle") {
        P.waves.forEach((w, k) => tl.fromTo(w, { x: 0 }, { x: k % 2 ? -180 : -90, duration: span, ease: "none" }, t0));
        tl.fromTo(P.tt, { y: 300, scale: .55, opacity: 0, svgOrigin: "0 0" }, { y: 0, scale: 1, opacity: 1, duration: 3.2, ease: "power2.out" }, t0 + .4);
        const dt = step(0, t0 + span * .55);
        P.dots.forEach((d, k) => tl.fromTo(d.d, { opacity: 0, scale: 0, svgOrigin: `${d.d.getAttribute("cx")} ${d.d.getAttribute("cy")}` },
          { opacity: 1, scale: 1, duration: .35, ease: "expo.out" }, dt + d.cell * .22 + (k % 9) * .02));
      }
    },
  };

  // ---- Gieo quẻ: ba đồng xu (đồng tiền lỗ vuông), mỗi lần gieo thêm một hào, từ dưới lên ----
  visuals.hexagram = {
    build(inner, ln) {
      const v = ln.visual, st = el("div", "lf-stage lf-hex"); inner.appendChild(st);
      const svg = sv("svg", { viewBox: "0 0 1920 1080", class: "lf-hex-svg" }, st);
      const coin = (cx, cy) => {
        const o = sv("g", { transform: `translate(${cx},${cy})` }, svg), g = sv("g", {}, o), f = sv("g", {}, g);
        sv("circle", { r: 78, class: "coin" }, f);
        sv("circle", { r: 64, class: "coin-rim" }, f);
        sv("rect", { x: -18, y: -18, width: 36, height: 36, class: "coin-hole" }, f);
        const chu = sv("g", { class: "coin-chu" }, f);
        [[0, -42], [0, 42], [-42, 0], [42, 0]].forEach(([x, y]) => sv("path", { d: `M${x - 9},${y - 8} L${x + 9},${y - 8} M${x},${y - 12} L${x},${y + 10} M${x - 8},${y + 2} L${x + 8},${y + 10}`, class: "coin-glyph" }, chu));
        const val = sv("text", { x: 0, y: 132, class: "coin-val" }, g);
        return { g, f, chu, val };
      };
      const coins = [360, 560, 760].map((x) => coin(x, 470));
      const sum = el("div", "lf-hex-sum"); st.appendChild(sum);
      const X0 = 1150, W = 440, base = 790, gap = 92;
      const slots = (v.lines || []).map((yang, k) => {
        const y = base - k * gap, g = sv("g", {}, svg);
        sv("rect", { x: X0, y: y - 19, width: W, height: 38, rx: 4, class: "hex-ghost" }, g);
        const bars = yang ? [sv("rect", { x: X0, y: y - 19, width: W, height: 38, rx: 4, class: "hex-bar" }, g)]
          : [sv("rect", { x: X0, y: y - 19, width: W * .42, height: 38, rx: 4, class: "hex-bar" }, g),
             sv("rect", { x: X0 + W * .58, y: y - 19, width: W * .42, height: 38, rx: 4, class: "hex-bar" }, g)];
        const lab = sv("text", { x: X0 - 34, y: y + 10, class: "hex-lab" }, g); lab.textContent = `HÀO ${k + 1}`;
        return { bars, lab, y, yang };
      });
      const name = el("div", "lf-hex-name"); name.innerHTML = `<b>${esc(v.name || "")}</b><span>${esc(v.sub || "")}</span>`; st.appendChild(name);
      inner._lf = { st, coins, sum, slots, name, X0, W };
    },
    enter(tl, inner, ln, ctx) {
      const S = inner._lf, v = ln.visual, t0 = ln.start, steps = v.steps || [];
      tl.fromTo(S.coins.map((c) => c.g), { opacity: 0, y: 40 }, { opacity: 1, y: 0, duration: .6, stagger: .1, ease: "power3.out" }, t0);
      tl.fromTo(S.slots.map((s) => s.lab), { opacity: 0 }, { opacity: .55, duration: .4, stagger: .05 }, t0 + .3);
      S.slots.forEach((s) => s.bars.forEach((b) => gsap.set(b, { scaleX: 0, transformOrigin: "50% 50%" })));
      let last = t0;
      S.slots.forEach((s, k) => {
        const t = Math.max(last + 1.0, when(ctx, steps[k], last + 1.4)); last = t;
        // 1 mặt chữ (3) + 2 mặt trơn (2+2) = 7 lẻ -> dương; 2 chữ + 1 trơn = 8 chẵn -> âm.
        const heads = s.yang ? [k % 3] : [k % 3, (k + 1) % 3];
        S.coins.forEach((c, j) => {
          const up = j * .06;
          tl.to(c.g, { y: -230 - j * 30, duration: .38, ease: "power2.out" }, t + up);
          tl.to(c.g, { y: 0, duration: .34, ease: "expo.out" }, t + .38 + up);
          tl.fromTo(c.f, { scaleX: 1 }, { scaleX: -1, duration: .12, repeat: 5, yoyo: true, ease: "none" }, t + up);
          tl.set(c.chu, { opacity: heads.includes(j) ? 1 : 0 }, t + .5);
          tl.set(c.val, { textContent: heads.includes(j) ? "3" : "2" }, t + .74);
          tl.fromTo(c.val, { opacity: 0, y: 10 }, { opacity: 1, y: 0, duration: .25 }, t + .74 + up);
        });
        const total = heads.length * 3 + (3 - heads.length) * 2;
        tl.set(S.sum, { innerHTML: `<b>${total}</b><span>${total % 2 ? "LẺ · DƯƠNG" : "CHẴN · ÂM"}</span>` }, t + .9);
        tl.fromTo(S.sum, { opacity: 0, scale: .7 }, { opacity: 1, scale: 1, duration: .3, ease: "power3.out" }, t + .9);
        tl.to(s.bars, { scaleX: 1, duration: .45, ease: "power3.out", stagger: .06 }, t + 1.0);
        tl.to(s.lab, { opacity: 1, duration: .3 }, t + 1.0);
        tl.to(S.coins.map((c) => c.val), { opacity: 0, duration: .25 }, t + 1.6);
        tl.to(S.sum, { opacity: 0, duration: .25 }, t + 1.6);
      });
      const rv = when(ctx, v.reveal, last + 1.6);
      tl.fromTo(S.name, { opacity: 0, y: 20 }, { opacity: 1, y: 0, duration: .6, ease: "power3.out" }, Math.max(rv, last + 1.5));
      tl.to(S.slots.flatMap((s) => s.bars), { opacity: .45, duration: .35, yoyo: true, repeat: 3, ease: "sine.inOut" }, Math.max(rv, last + 1.5));
    },
  };

  // ---- Ô Lạc Thư 3x3: chấm -> số -> hàng/cột/chéo cùng ra 15 -> tâm Thổ -> phương vị ----
  const LUOSHU = [[4, 9, 2], [3, 5, 7], [8, 1, 6]];
  visuals.luoshu = {
    build(inner, ln) {
      const v = ln.visual, st = el("div", "lf-stage lf-ls"); inner.appendChild(st);
      const svg = sv("svg", { viewBox: "0 0 1920 1080", class: "lf-ls-svg" }, st);
      const C = 205, X = 960 - 1.5 * C, Y = 165;
      const hl = sv("g", {}, svg);
      const grid = [0, 1, 2, 3].flatMap((k) => [
        sv("path", { d: `M${X},${Y + k * C} L${X + 3 * C},${Y + k * C}`, class: "ls-grid" }, svg),
        sv("path", { d: `M${X + k * C},${Y} L${X + k * C},${Y + 3 * C}`, class: "ls-grid" }, svg)]);
      const cells = [];
      LUOSHU.forEach((row, ry) => row.forEach((n, rx) => {
        const cx = X + rx * C + C / 2, cy = Y + ry * C + C / 2, g = sv("g", {}, svg);
        const dots = Array.from({ length: n }, (_, k) => {
          const a = (k / n) * Math.PI * 2 - Math.PI / 2, rr = n === 1 ? 0 : 22 + n * 4;
          return sv("circle", { cx: cx + Math.cos(a) * rr, cy: cy + Math.sin(a) * rr, r: 11, class: n % 2 ? "ls-yang" : "ls-yin" }, g);
        });
        const num = sv("text", { x: cx, y: cy + 40, class: "ls-num" }, g); num.textContent = n;
        cells.push({ g, dots, num, cx, cy, n });
      }));
      const band = (x, y, w, h) => sv("rect", { x, y, width: w, height: h, rx: 14, class: "ls-band" }, hl);
      const rows = [0, 1, 2].map((k) => ({ b: band(X - 10, Y + k * C + 10, 3 * C + 20, C - 20), lx: X + 3 * C + 50, ly: Y + k * C + C / 2 + 22, a: "start" }));
      const cols = [0, 1, 2].map((k) => ({ b: band(X + k * C + 10, Y - 10, C - 20, 3 * C + 20), lx: X + k * C + C / 2, ly: Y - 30, a: "middle" }));
      const diags = [sv("path", { d: `M${X},${Y} L${X + 3 * C},${Y + 3 * C}`, class: "ls-diag" }, svg), sv("path", { d: `M${X + 3 * C},${Y} L${X},${Y + 3 * C}`, class: "ls-diag" }, svg)];
      const lab = (x, y, a, t, cls) => { const e = sv("text", { x, y, class: cls || "ls-sum", "text-anchor": a }, svg); e.textContent = t; return e; };
      rows.forEach((r) => { r.t = lab(r.lx, r.ly, r.a, "= 15"); });
      cols.forEach((c) => { c.t = lab(c.lx, c.ly, c.a, "15"); });
      const dl = [lab(X - 40, Y - 26, "end", "15"), lab(X + 3 * C + 40, Y - 26, "start", "15")];
      const tho = lab(960, Y + 1.5 * C + 82, "middle", "THỔ", "ls-tho");
      const dirs = [[960, Y - 70, "NAM"], [960, Y + 3 * C + 60, "BẮC"], [X - 90, Y + 1.5 * C + 12, "ĐÔNG"], [X + 3 * C + 90, Y + 1.5 * C + 12, "TÂY"]]
        .map(([x, y, t]) => lab(x, y, "middle", t, "ls-dir"));
      inner._lf = { st, grid, cells, rows, cols, diags, dl, tho, dirs, title: title(st, v.title, 150, 124) };
    },
    enter(tl, inner, ln, ctx) {
      const S = inner._lf, v = ln.visual, t0 = ln.start;
      if (S.title) tl.fromTo(S.title, { opacity: 0, y: 14 }, { opacity: 1, y: 0, duration: .5 }, t0 + .1);
      S.grid.forEach((p, k) => drawOn(tl, p, t0 + k * .06, .7));
      S.cells.forEach((c, k) => tl.fromTo(c.dots, { opacity: 0, scale: 0, svgOrigin: `${c.cx} ${c.cy}` }, { opacity: 1, scale: 1, duration: .35, stagger: .03, ease: "power3.out" }, t0 + .5 + k * .16));
      const hide = [...S.rows.flatMap((r) => [r.b, r.t]), ...S.cols.flatMap((c) => [c.b, c.t]), ...S.diags, ...S.dl, S.tho, ...S.dirs, ...S.cells.map((c) => c.num)];
      gsap.set(hide, { opacity: 0 });
      const st = {}; (v.steps || []).forEach((s) => { st[s.do] = s; });
      const T = (k, fb) => when(ctx, st[k], fb);
      const tn = T("numbers", t0 + 3);
      S.cells.forEach((c, k) => {
        const t = tn + k * .18;
        tl.to(c.dots, { opacity: 0, scale: .2, svgOrigin: `${c.cx} ${c.cy}`, duration: .25 }, t);
        tl.fromTo(c.num, { opacity: 0, scale: .4, svgOrigin: `${c.cx} ${c.cy}` }, { opacity: 1, scale: 1, duration: .35, ease: "expo.out" }, t + .12);
      });
      const flash = (els, t, each) => els.forEach((e, k) => {
        tl.fromTo(e.b, { opacity: 0 }, { opacity: 1, duration: .25 }, t + k * each);
        tl.to(e.b, { opacity: 0, duration: .35 }, t + k * each + .55);
        tl.fromTo(e.t, { opacity: 0, y: 10 }, { opacity: 1, y: 0, duration: .3 }, t + k * each + .1);
      });
      if (st.rows) flash(S.rows, T("rows"), .45);
      if (st.cols) flash(S.cols, T("cols"), .45);
      if (st.diags) {
        const t = T("diags");
        S.diags.forEach((d, k) => { tl.set(d, { opacity: 1 }, t + k * .5); drawOn(tl, d, t + k * .5, .5); tl.fromTo(S.dl[k], { opacity: 0 }, { opacity: 1, duration: .3 }, t + k * .5 + .4); });
      }
      if (st.center) {
        const t = T("center"), c = S.cells[4];
        tl.to([...S.rows.map((r) => r.t), ...S.cols.map((c2) => c2.t), ...S.diags, ...S.dl], { opacity: .18, duration: .4 }, t);
        tl.fromTo(c.num, { scale: 1, svgOrigin: `${c.cx} ${c.cy}` }, { scale: 1.35, duration: .5, ease: "power3.out" }, t);
        tl.to(c.num, { fill: css("--accent"), duration: .3 }, t);
        tl.fromTo(S.tho, { opacity: 0, y: 10 }, { opacity: 1, y: 0, duration: .4 }, t + .3);
      }
      if (st.dirs) {
        const t = T("dirs");
        tl.to([...S.rows.map((r) => r.t), ...S.cols.map((c2) => c2.t), ...S.diags, ...S.dl], { opacity: 0, duration: .4 }, t - .2);
        tl.fromTo(S.dirs, { opacity: 0, scale: .6 }, { opacity: 1, scale: 1, duration: .4, stagger: .15, ease: "power3.out" }, t);
      }
    },
  };

  // Bề rộng chữ (em) của Be Vietnam Pro 700, ước dư theo loại ký tự; scene_warnings._xl_em dùng cùng bảng số này.
  const xlEm = (t) => [...t].reduce((a, c) => a + (/\s/.test(c) ? .27 : "mM—…%".includes(c) ? .92 : "Ww".includes(c) ? 1.08 : /\d/.test(c) ? .72 : /\p{Lu}/u.test(c) ? .84 : /\p{L}/u.test(c) ? .69 : "–+=×-?&".includes(c) ? .72 : .55), 0);

  // ---- Bảng kê: nhiều dòng hiện dần theo lời (bảng tổng hợp 12 tuổi, đối chiếu) ----
  visuals.ledger = {
    build(inner, ln) {
      const v = ln.visual, st = el("div", "lf-stage lf-ledger"); inner.appendChild(st);
      const box = el("div", "lf-led"); st.appendChild(box);
      const cols = v.cols || [];
      const W = v.widths || cols.map(() => 1);
      const grid = W.map((w) => w + "fr").join(" ");
      const all = v.rows || [];
      // Bảng dài (> 8 dòng, vd 12 con giáp): chia hai cột cạnh nhau -> dòng cao, chữ to đọc được trên điện thoại.
      const two = all.length > 8, per = two ? Math.ceil(all.length / 2) : all.length;
      const parts = two ? [el("div", "lf-led-col"), el("div", "lf-led-col")] : [box];
      if (two) { box.classList.add("two"); parts.forEach((c) => box.appendChild(c)); }
      parts.forEach((pc) => {
        if (!cols.length) return;
        const h = el("div", "lf-led-row head"); h.style.gridTemplateColumns = grid;
        cols.forEach((c) => h.appendChild(el("div", "c", esc(c)))); pc.appendChild(h);
      });
      const rows = all.map((r, i) => {
        const e = el("div", "lf-led-row" + (r.hot ? " hot" : "")); e.style.gridTemplateColumns = grid;
        (r.cells || []).forEach((c, k) => e.appendChild(el("div", "c" + (k ? "" : " k"), esc(c))));
        parts[two ? Math.floor(i / per) : 0].appendChild(e); return e;
      });
      // "big": true -> dòng tới 88 px, chữ ~37 px (bảng "hãy dừng hình", đọc trên điện thoại); chữ mỗi ô phải ngắn.
      const rh = v.big ? Math.min(88, Math.floor((620 - (cols.length ? 50 : 0) - 6 * (per - 1)) / Math.max(1, per)))
        : Math.min(66, Math.floor(640 / Math.max(1, per + 1)));
      if (v.big) box.classList.add("big");
      box.style.setProperty("--rh", rh + "px");
      // "size": "xl" -> bảng cho người lớn tuổi: dòng tới 132 px, chữ tới 60 px, cả khối nằm giữa vùng trống trên phụ đề. Chữ tự lùi cho vừa cột dài nhất.
      if (v.size === "xl") {
        const head = cols.length ? 58 : 0, area = 650, top = 190, gap = 10;
        const xh = Math.min(132, Math.floor((area - head - gap * per) / Math.max(1, per)));
        const n = Math.max(cols.length, 1, ...all.map((r) => (r.cells || []).length));
        const w = Array.from({ length: n }, (_, k) => (W[k] > 0 ? W[k] : 1)), sum = w.reduce((a, b) => a + b, 0);
        const room = (two ? (1920 - 160 - 44) / 2 : 1920 - 260) - 46, cell = (k) => room * w[k] / sum - 12;
        let fs = Math.min(60, xh * .6), hs = 30;
        all.forEach((r) => (r.cells || []).forEach((c, k) => { fs = Math.min(fs, cell(k) / Math.max(.6, xlEm(String(c)))); }));
        cols.forEach((c, k) => { hs = Math.min(hs, cell(k) / Math.max(1, String(c).length * .66)); });
        box.querySelectorAll(".lf-led-row").forEach((e) => { e.style.gridTemplateColumns = w.map((x) => `minmax(0, ${x}fr)`).join(" "); });
        box.classList.add("xl");
        box.style.setProperty("--rh", xh + "px");
        box.style.setProperty("--fs", Math.floor(fs) + "px");
        box.style.setProperty("--hs", Math.floor(hs) + "px");
        box.style.top = Math.round(top + (area - head - (xh + gap) * per) / 2) + "px";
      }
      inner._lf = { box, rows, title: title(st, v.title, 150, 124) };
    },
    enter(tl, inner, ln, ctx) {
      const S = inner._lf, v = ln.visual, rows = v.rows || [];
      if (S.title) tl.fromTo(S.title, { opacity: 0, y: 14 }, { opacity: 1, y: 0, duration: .5 }, ln.start + .1);
      const heads = S.box.querySelectorAll(".head");
      if (heads.length) tl.fromTo(heads, { opacity: 0, y: -10 }, { opacity: 1, y: 0, duration: .4 }, ln.start + .2);
      const MV2 = !!(ctx && ctx.V && ctx.V.mp === "v2");
      S.rows.forEach((r, k) => {
        const t = when(ctx, rows[k], ln.start + .5 + k * .25);
        if (MV2) {   // motion v2 (#728 ledger): dòng đến 0,12 s TRƯỚC khi được đọc; dòng chốt (hot) phóng nhẹ vào (không nảy: spec chống mùi AI)
          const t2 = Math.max(ln.start, t - .12);
          tl.fromTo(r, { opacity: 0 }, { opacity: 1, duration: .2, ease: "none" }, t2);
          if (rows[k] && rows[k].hot) tl.fromTo(r, { x: 0, scale: .94 }, { x: 0, scale: 1, duration: .45, ease: "power3.out" }, t2);
          else tl.fromTo(r, { x: -36 }, { x: 0, duration: .4, ease: "power3.out" }, t2);
          tl.fromTo(r, { backgroundColor: "rgba(255,255,255,0)" }, { backgroundColor: "var(--lf-led-flash)", duration: .25, yoyo: true, repeat: 1 }, t2 + .1);
          return;
        }
        tl.fromTo(r, { opacity: 0, x: -40 }, { opacity: 1, x: 0, duration: .4, ease: "power3.out" }, t);
        tl.fromTo(r, { backgroundColor: "rgba(255,255,255,0)" }, { backgroundColor: "var(--lf-led-flash)", duration: .25, yoyo: true, repeat: 1 }, t + .1);
      });
      if (MV2) {   // không khung chết: cả bảng trôi rất nhẹ suốt phần giữ
        const hold = Math.max(.5, (ctx.until || ln.end) - ln.start - .6);
        tl.fromTo(S.box, { scale: 1, yPercent: 0 }, { scale: 1.02, yPercent: -1.5, duration: hold, ease: "none", immediateRender: false }, ln.start + .4);
      }
    },
  };

  // ---- Thở cùng người xem: vòng tròn nở khi hít vào, thu lại khi thở ra ----
  visuals.breath = {
    build(inner, ln) {
      const v = ln.visual, st = el("div", "lf-stage lf-breath"); inner.appendChild(st);
      const svg = sv("svg", { viewBox: "0 0 1920 1080", class: "lf-breath-svg" }, st);
      const halo = sv("circle", { cx: 960, cy: 470, r: 150, class: "br-halo" }, svg);
      const ring = sv("circle", { cx: 960, cy: 470, r: 150, class: "br-ring" }, svg);
      const lab = el("div", "lf-breath-lab", ""); st.appendChild(lab);
      inner._lf = { halo, ring, lab, title: title(st, v.title, 150, 124) };
    },
    enter(tl, inner, ln, ctx) {
      const S = inner._lf, v = ln.visual, inh = v.inhale || 4, exh = v.exhale || 5;
      if (S.title) tl.fromTo(S.title, { opacity: 0 }, { opacity: 1, duration: .6 }, ln.start + .1);
      tl.fromTo(S.ring, { opacity: 0 }, { opacity: 1, duration: .8 }, ln.start);
      tl.fromTo(S.halo, { opacity: 0 }, { opacity: .1, duration: .8 }, ln.start);
      let t = when(ctx, v, ln.start + .6);
      const end = ctx.until - .4;
      while (t + inh + exh <= end + .5) {
        tl.set(S.lab, { textContent: "HÍT VÀO" }, t);
        tl.fromTo(S.lab, { opacity: 0 }, { opacity: 1, duration: .5 }, t);
        tl.to([S.ring, S.halo], { attr: { r: 300 }, duration: inh, ease: "sine.inOut" }, t);
        tl.set(S.lab, { textContent: "THỞ RA" }, t + inh);
        tl.fromTo(S.lab, { opacity: .3 }, { opacity: 1, duration: .5 }, t + inh);
        tl.to([S.ring, S.halo], { attr: { r: 150 }, duration: exh, ease: "sine.inOut" }, t + inh);
        t += inh + exh;
      }
    },
  };

  /* ================= F: SS-tier (plan "kinetic": true) =================
     Đo trên F1/B1 (01/10/2026): ~45% thời lượng là chữ khoá đứng yên trên nền trơn và
     sơ đồ lặp khuôn. Ở đây: thẻ chữ động 5 biến thể có bộ chọn chống lặp, cảnh "bảo tàng"
     (máy quay tiến vào từng chi tiết hiện vật, có nhãn chỉ dẫn), mở chương riêng mỗi kênh. */
  function blobs(st, n) {   // nền luôn chuyển động nhẹ: các quầng màu lớn trôi chậm
    const out = [];
    for (let k = 0; k < n; k++) { const b = el("div", "kc-blob kc-blob" + k); st.appendChild(b); out.push(b); }
    return out;
  }
  function driftBlobs(tl, bs, t0, span) {
    bs.forEach((b, k) => tl.fromTo(b, { x: (k ? 120 : -160), y: (k ? -60 : 40), scale: 1 },
      { x: (k ? -140 : 180), y: (k ? 50 : -40), scale: 1.25, duration: Math.max(2, span + 1), ease: "sine.inOut" }, t0 - .4));
  }
  // Chữ khoá mang nghĩa xấu không được đóng dấu 吉 ("tốt lành") -- Long thử Cao Biền 23/10 hiện 吉 cạnh "BỊ GIẾT", "TRỊ TỘI".
  const KC_GRIM = ["giết", "chết", "tội", "hoạ", "họa", "ốm", "bệnh", "phản", "sai", "thua", "mất", "bỏ chạy",
    "chạy trốn", "yểm", "hại", "diệt", "thảm", "loạn", "bại", "chém", "phạt", "hung", "nạn", "khổ", "đau", "oan", "cướp", "giặc", "nguyền"];
  // Ghép chuỗi bằng template: test_chu_tach_tung_tu_khong_dinh_lien cấm mẫu cộng chuỗi với khoảng trắng.
  const kcGrim = (key) => { const s = ` ${(key || "").normalize("NFC").toLowerCase().replace(/[^\p{L}\p{N}]+/gu, " ")} `;
    return KC_GRIM.some((g) => s.includes(` ${g} `)); };
  const KC_VARIANTS = () => (NIGHT() ? ["stamp", "cascade", "placard", "lens", "gold"] : ["brush", "cascade", "placard", "lens", "stamp"]);
  const keycard = {
    build(inner, ln, i, ctx) {
      const hot = (ln.key_parts || []).filter((p) => p.hot).map((p) => p.t).join(" ");
      if (!hot) return;
      const key = clean(hot).replace(/[.:;,!?]+$/, "");
      const planned = (ln.text_effect || {}).keycard;
      ln._kc = KC_VARIANTS().includes(planned) ? planned : pick("keycard", KC_VARIANTS());
      const st = el("div", "lf-stage kc kc-" + ln._kc); inner.appendChild(st);
      const bs = blobs(st, 2);
      const box = el("div", "kc-box"); st.appendChild(box);
      const t = el("div", "kc-key" + (key.length > 26 ? " long" : "") + (key.length > 40 ? " xlong" : "")); box.appendChild(t);
      const words = key.toUpperCase().split(/\s+/).map((w) => { const s = el("span", "kc-w", esc(w)); t.appendChild(s); t.appendChild(document.createTextNode(" ")); return s; });
      const S = { st, bs, box, t, words, key };
      if (ln._kc === "brush" || ln._kc === "gold") {
        const svg = sv("svg", { class: "kc-stroke", viewBox: "0 0 1000 120", preserveAspectRatio: "none" }, box);
        const r = HF.rng(HF.hashSeed("brush" + ln.sentence_id));
        let d = "M10,70"; for (let x = 60; x <= 990; x += 70) d += ` L${x},${60 + (r() - .5) * 18}`;
        S.stroke = sv("path", { d, class: "kc-stroke-p" }, svg);
      }
      if (ln._kc === "placard") {
        const chap = ctx && ctx.LINES ? ctx.LINES.slice(0, i).reverse().find((l) => l.chapter_no) : null;
        S.eye = el("div", "kc-eye", chap ? `PHẦN ${String(chap.chapter_no).padStart(2, "0")} · ${esc(clean((chap.key_parts || []).map((p) => p.t).join(" ")).toUpperCase())}` : "");
        box.insertBefore(S.eye, t);
        S.frame = sv("svg", { class: "kc-frame", viewBox: "0 0 1000 300", preserveAspectRatio: "none" }, box);
        S.rects = [sv("rect", { x: 4, y: 4, width: 992, height: 292, class: "kc-fr" }, S.frame), sv("rect", { x: 16, y: 16, width: 968, height: 268, class: "kc-fr thin" }, S.frame)];
      }
      if (ln._kc === "stamp") {
        S.seal = el("div", "kc-seal"); box.appendChild(S.seal);
        // FS (la bàn đêm, sơn mài, Đông Hồ): chữ 吉; BUD (giấy mực, trăng thiền, than hồng): bánh xe pháp
        if (skin() === "dongho" || (NIGHT() && skin() !== "moon" && skin() !== "ember")) S.seal.appendChild(el("span", "", kcGrim(key) ? "記" : "吉"));   // 記 "ghi chép": dấu trung tính
        else {   // bánh xe pháp 8 nan (biểu tượng Phật giáo sơ kỳ), không dùng chữ Hán
          const w = sv("svg", { viewBox: "-50 -50 100 100", class: "kc-wheel" }, S.seal);
          sv("circle", { r: 34, class: "kw" }, w); sv("circle", { r: 9, class: "kw" }, w);
          for (let k = 0; k < 8; k++) { const A = k * Math.PI / 4; sv("line", { x1: Math.cos(A) * 9, y1: Math.sin(A) * 9, x2: Math.cos(A) * 34, y2: Math.sin(A) * 34, class: "kw" }, w);
            sv("circle", { cx: Math.cos(A) * 42, cy: Math.sin(A) * 42, r: 4, class: "kwd" }, w); }
        }
      }
      if (ln._kc === "lens") { S.glow = el("div", "kc-glow"); st.insertBefore(S.glow, box); }
      inner._kc = S;
    },
    enter(tl, inner, ln, ctx) {
      const S = inner._kc, t0 = ln.start, span = Math.max(1.6, (ctx && ctx.until ? ctx.until : ln.end) - t0), v = ln._kc;
      driftBlobs(tl, S.bs, t0, span);
      tl.fromTo(S.box, { scale: 1 }, { scale: 1.045, duration: span + .5, ease: "none" }, t0);   // máy quay đẩy nhẹ, không đứng yên
      const hotWords = (ln.words || []).filter((w) => w.hot);
      if (v === "cascade") {   // mỗi chữ khoá rơi xuống ĐÚNG lúc được đọc
        S.words.forEach((w, k) => { const at = hotWords[k] ? hotWords[k].t - .05 : t0 + .15 + k * .14;
          tl.fromTo(w, { opacity: 0, y: -60, rotationX: 70, transformPerspective: 900 }, { opacity: 1, y: 0, rotationX: 0, duration: .45, ease: "power3.out" }, at); });
      } else if (v === "brush" || v === "gold") {   // nét cọ quét ngang, chữ lộ theo nét
        const len = S.stroke.getTotalLength ? S.stroke.getTotalLength() : 1000;
        S.stroke.style.strokeDasharray = `${len}`;
        tl.fromTo(S.stroke, { strokeDashoffset: len }, { strokeDashoffset: 0, duration: .7, ease: "power2.inOut" }, t0 + .05);
        // Lề âm trên/dưới: inset 0% cắt dấu chồng của chữ hoa tiếng Việt (THỀ → "THÊ", BỎ → "BÓ"; tt04 20/10/2026).
        tl.fromTo(S.t, { clipPath: "inset(-40% 100% -40% 0%)" }, { clipPath: "inset(-40% 0% -40% 0%)", duration: .75, ease: "power2.inOut" }, t0 + .15);
        if (v === "gold") sheen(tl, S.t, t0 + .9);
      } else if (v === "placard") {   // biển chú thích bảo tàng: khung tự vẽ, nhãn chương, chữ hiện
        S.rects.forEach((r, k) => drawOn(tl, r, t0 + k * .15, .9, "power2.inOut"));
        tl.fromTo(S.eye, { opacity: 0, letterSpacing: "0.6em" }, { opacity: 1, letterSpacing: "0.3em", duration: .8, ease: "power3.out" }, t0 + .2);
        tl.fromTo(S.t, { opacity: 0, y: 18 }, { opacity: 1, y: 0, duration: .6, ease: "power3.out" }, t0 + .45);
      } else if (v === "lens") {      // chữ siết dần từ rộng về chuẩn, quầng sáng lướt sau
        tl.fromTo(S.t, { opacity: 0, letterSpacing: "0.5em", filter: "blur(8px)" }, { opacity: 1, letterSpacing: "0.02em", filter: "blur(0px)", duration: 1.2, ease: "expo.out" }, t0);
        tl.fromTo(S.glow, { x: -500, opacity: 0 }, { x: 500, opacity: .9, duration: span + .5, ease: "sine.inOut" }, t0);
      } else {                        // stamp: chữ hiện, ấn son/ấn vàng đập xuống bên cạnh
        tl.fromTo(S.t, { opacity: 0, x: -30 }, { opacity: 1, x: 0, duration: .5, ease: "power3.out" }, t0 + .05);
        tl.fromTo(S.seal, { opacity: 0, scale: 2.2, rotation: -18 }, { opacity: 1, scale: 1, rotation: -6, duration: .35, ease: "power4.in" }, t0 + .55);
      }
    },
  };

  // ---- Cảnh "bảo tàng": hiện vật + máy quay tiến vào từng chi tiết + nhãn chỉ dẫn ----
  // notes: [{at, word, x, y, label, sub}] -- x,y là toạ độ trên ảnh (0..1). Máy quay đưa chi tiết
  // vào giữa khung (phóng z), chấm + vòng sáng + đường dẫn + nhãn hiện đúng lúc lời kể nhắc tới.
  visuals.museum = {
    build(inner, ln) {
      const v = ln.visual, st = el("div", "lf-stage lf-mus"); inner.appendChild(st);
      const F = { W: 1920, H: 1080 };
      const cam = el("div", "mus-cam"); st.appendChild(cam);
      // contain = thấy TRỌN hiện vật (ảnh dọc mặc định contain -- cover sẽ cắt mất đầu tượng); cover = phủ kín khung.
      const contain = v.fit === "contain" || (v.fit !== "cover" && v.h > v.w);
      const k = contain ? Math.min(F.W / v.w, F.H / v.h) * .92 : Math.max(F.W / v.w, F.H / v.h), w = v.w * k, h = v.h * k;
      const img = el("div", "mus-img"); Object.assign(img.style, { width: w + "px", height: h + "px", backgroundImage: `url(${v.src})` });
      cam.appendChild(img);
      const vig = el("div", "mus-vig"); st.appendChild(vig);
      st.appendChild(el("div", "mus-veil"));   // phụ đề đọc được trên đá tối (nền giấy: dải sáng; nền đêm: dải tối)
      const layer = el("div", "mus-notes"); st.appendChild(layer);
      const notes = (v.notes || []).map((n, j) => {
        const g = el("div", "mus-note " + (n.side || (j % 2 ? "left" : "right")));
        g.appendChild(el("div", "dot")); g.appendChild(el("div", "ring")); g.appendChild(el("div", "lead"));
        const lab = el("div", "lab"); lab.appendChild(el("b", "", esc(n.label || ""))); if (n.sub) lab.appendChild(el("span", "", esc(n.sub)));
        g.appendChild(lab); layer.appendChild(g); return { g, n };
      });
      const plate = el("div", "mus-plate"); plate.innerHTML = `<b>${esc(v.title || "")}</b><span>${esc(v.tag || "")}</span>`; st.appendChild(plate);
      inner._mus = { st, cam, img, vig, notes, plate, w, h, F };
    },
    enter(tl, inner, ln, ctx) {
      const S = inner._mus, v = ln.visual, t0 = ln.start, span = Math.max(3, ctx.until - t0);
      const camAt = (x, y, z) => ({ x: S.F.W / 2 - x * S.w * z, y: S.F.H / 2 - y * S.h * z, scale: z });
      tl.set(S.cam, { transformOrigin: "0 0" }, 0);
      const z0 = 1.0;
      // Mọi tween camera nối đuôi, không chồng giờ (hai tween cùng giành x/y/scale -> ảnh trượt rồi giật một khung,
      // lỗi pan_tour Quét nhà 17/11). Cú máy tới ghi chú j bắt đầu ở t-.7, dài MV; ghi chú sau cách ít nhất MV+.1.
      const MV = 1.1, times = [];
      let prev = t0 + 1.2;
      S.notes.forEach((N) => { const t = Math.max(prev + (times.length ? MV + .1 : .6), when(ctx, N.n, prev + 2)); times.push(t); prev = t; });
      const firstMove = times.length ? times[0] - .7 : Infinity, entry = Math.min(2.2, firstMove - (t0 - .2));
      if (entry >= .3) tl.fromTo(S.cam, camAt(.5, .5, z0 * 1.08), { ...camAt(.5, .5, z0), duration: entry, ease: "power2.out" }, t0 - .2);
      else tl.set(S.cam, camAt(.5, .5, z0), t0 - .2);
      tl.fromTo(S.img, { opacity: 0, filter: "brightness(.6)" }, { opacity: 1, filter: "brightness(1)", duration: 1.2 }, t0 - .2);
      tl.fromTo(S.plate, { opacity: 0, y: 20 }, { opacity: 1, y: 0, duration: .6 }, t0 + .6);
      S.notes.forEach((N, j) => {
        const n = N.n, t = times[j], z = n.z || 1.7;
        tl.to(S.cam, { ...camAt(n.x, n.y, z), duration: MV, ease: "power3.inOut" }, t - .7);
        tl.to(S.vig, { opacity: 1, duration: .6 }, t - .5);
        if (j) tl.to(S.notes[j - 1].g, { opacity: 0, duration: .3 }, t - .7);
        tl.fromTo(N.g.querySelector(".dot"), { scale: 0 }, { scale: 1, duration: .3, ease: "expo.out" }, t + .35);
        tl.fromTo(N.g.querySelector(".ring"), { scale: .3, opacity: .9 }, { scale: 2.6, opacity: 0, duration: 1.1, ease: "power2.out", repeat: 1 }, t + .4);
        tl.fromTo(N.g.querySelector(".lead"), { scaleX: 0 }, { scaleX: 1, duration: .4, ease: "power2.out" }, t + .5);
        tl.fromTo(N.g.querySelector(".lab"), { opacity: 0, x: N.g.classList.contains("left") ? 30 : -30 }, { opacity: 1, x: 0, duration: .45, ease: "power3.out" }, t + .75);
        tl.set(N.g, { opacity: 1 }, t + .3);
        prev = t;
      });
      // về toàn cảnh trước khi rời cảnh (khép vòng, người xem thấy lại cả hiện vật)
      const out = ctx.until - 1.6;
      if (S.notes.length && out > prev + 1.5) {
        tl.to(S.notes[S.notes.length - 1].g, { opacity: 0, duration: .3 }, out - .2);
        tl.to(S.vig, { opacity: 0, duration: .8 }, out);
        tl.to(S.cam, { ...camAt(.5, .5, z0), duration: 1.4, ease: "power2.inOut" }, out);
      }
    },
  };

  // ---- Nạp âm từng năm sinh: ảnh minh hoạ ĐÚNG nghĩa mệnh (đất trên vách, cây dâu, sấm sét...) + thẻ ----
  visuals.napam = {
    build(inner, ln) {
      const v = ln.visual, st = el("div", "lf-stage lf-np"); inner.appendChild(st);
      const vw = v.w || 1920, vh = v.h || 1080;
      const k = Math.max(1920 / vw, 1080 / vh), w = Math.round(vw * k), h = Math.round(vh * k);
      const img = el("div", "np-img"); Object.assign(img.style, { width: w + "px", height: h + "px", left: Math.round((1920 - w) / 2) + "px", top: Math.round((1080 - h) / 2) + "px", backgroundImage: `url(${v.src})` });
      st.appendChild(img); st.appendChild(el("div", "np-shade"));
      const card = el("div", "np-card"); st.appendChild(card);
      const yr = el("div", "np-yr", esc(v.yr || "")), cc = el("div", "np-cc", esc(v.cc || ""));
      const na = el("div", "np-na", esc(v.na || "")), ng = el("div", "np-ng", esc(v.nghia || ""));
      const pill = el("div", "np-pill"); pill.style.setProperty("--el", ELEM_COLOR[v.el] || css("--accent"));
      pill.innerHTML = `<i></i>${esc(v.pill || "")}`;
      [yr, cc, na, ng, pill].forEach((x) => card.appendChild(x));
      inner._np = { img, yr, cc, na, ng, pill };
    },
    enter(tl, inner, ln, ctx) {
      const S = inner._np, v = ln.visual, t0 = ln.start, span = Math.max(3, ctx.until - t0);
      tl.fromTo(S.img, { scale: 1.08, x: 20 }, { scale: 1.0, x: -20, duration: span + .6, ease: "none" }, t0 - .3);
      tl.fromTo(S.yr, { opacity: 0, y: 40 }, { opacity: 1, y: 0, duration: .55, ease: "power3.out" }, t0 + .1);
      tl.fromTo(S.cc, { opacity: 0, x: -20 }, { opacity: 1, x: 0, duration: .45 }, t0 + .35);
      tl.fromTo(S.na, { opacity: 0, clipPath: "inset(0% 100% 0% 0%)" }, { opacity: 1, clipPath: "inset(0% 0% 0% 0%)", duration: .7, ease: "power2.inOut" }, when(ctx, { at: ln.sentence_id, word: (v.na || "").split(" ")[0] }, t0 + .9));
      tl.fromTo(S.ng, { opacity: 0 }, { opacity: 1, duration: .5 }, when(ctx, { at: ln.sentence_id, word: "tức" }, t0 + 1.6));
      tl.fromTo(S.pill, { opacity: 0, scale: .7 }, { opacity: 1, scale: 1, duration: .4, ease: "expo.out" }, when(ctx, v.pill_at || {}, t0 + 2.6));
    },
  };

  // ---- Cửu Diệu: 9 thiên thể theo nhóm cát / hung / trung, sáng lên đúng lúc được nhắc ----
  const CD = [["Thái Dương", "MẶT TRỜI", "cát"], ["Thái Âm", "MẶT TRĂNG", "cát"], ["Mộc Đức", "SAO MỘC", "cát"],
              ["Thủy Diệu", "SAO THỦY", "trung"], ["Vân Hớn", "SAO HỎA", "trung"], ["Thổ Tú", "SAO THỔ", "trung"],
              ["Thái Bạch", "SAO KIM", "hung"], ["La Hầu", "ĐIỂM GIAO BẮC", "hung"], ["Kế Đô", "ĐIỂM GIAO NAM", "hung"]];
  const CD_COLOR = { "cát": "#e6b84a", "trung": "#6fa8e6", "hung": "#e0533d" };
  visuals.cuudieu = {
    build(inner, ln) {
      const v = ln.visual, st = el("div", "lf-stage lf-cd"); inner.appendChild(st);
      const svg = sv("svg", { viewBox: "-960 -540 1920 1080", class: "cd-svg" }, st);
      const orbit = sv("g", {}, svg);
      sv("circle", { cx: -180, cy: -40, r: 330, class: "cd-orbit" }, orbit);
      sv("circle", { cx: -180, cy: -40, r: 26, class: "cd-earth" }, orbit);
      const nodes = {};
      CD.forEach(([name, body, grp], k) => {
        const A = -Math.PI / 2 + k * (2 * Math.PI / 9), x = -180 + Math.cos(A) * 330, y = -40 + Math.sin(A) * 330;
        const g = sv("g", { transform: `translate(${x},${y})` }, orbit), inG = sv("g", {}, g);
        const halo = sv("circle", { r: 58, fill: CD_COLOR[grp], opacity: 0 }, inG);
        const dot = sv("circle", { r: name === "La Hầu" || name === "Kế Đô" ? 30 : 34, class: "cd-dot " + (name === "La Hầu" || name === "Kế Đô" ? "node" : ""), style: `--c:${CD_COLOR[grp]}` }, inG);
        const lab = sv("text", { x: 0, y: Math.sin(A) > .3 ? 76 : -52, class: "cd-lab" }, inG); lab.textContent = name;
        nodes[name] = { inG, halo, dot, lab, x, y, grp, body };
      });
      const chip = el("div", "cd-chip"); st.appendChild(chip);
      const legend = el("div", "cd-legend");
      legend.innerHTML = Object.entries(CD_COLOR).map(([g, c]) => `<span><i style="background:${c}"></i>${g === "cát" ? "CÁT TINH" : g === "hung" ? "HUNG TINH" : "TRUNG TÍNH"}</span>`).join("");
      st.appendChild(legend);
      inner._cd = { orbit, nodes, chip, legend, title: title(st, v.title, 150, 124) };
    },
    enter(tl, inner, ln, ctx) {
      const S = inner._cd, v = ln.visual, t0 = ln.start, span = Math.max(3, ctx.until - t0);
      if (S.title) tl.fromTo(S.title, { opacity: 0 }, { opacity: 1, duration: .5 }, t0 + .1);
      tl.fromTo(S.orbit, { rotation: -25, svgOrigin: "-180 -40", opacity: 0 }, { rotation: 0, svgOrigin: "-180 -40", opacity: 1, duration: 1.6, ease: "power3.out" }, t0);
      Object.values(S.nodes).forEach((N, k) => tl.fromTo(N.inG, { scale: 0, svgOrigin: "0 0" }, { scale: 1, svgOrigin: "0 0", duration: .45, ease: "expo.out" }, t0 + .3 + k * .09));
      tl.fromTo(S.legend, { opacity: 0 }, { opacity: 1, duration: .5 }, t0 + 1.2);
      let lit = [];
      (v.steps || []).forEach((st, k) => {
        const t = when(ctx, st, t0 + 1.5 + k * 1.2);
        const names = st.group ? CD.filter((c) => c[2] === st.group).map((c) => c[0]) : [st.star];
        lit.forEach((N) => tl.to([N.halo], { opacity: 0, duration: .3 }, t - .1));
        lit = names.map((n) => S.nodes[n]).filter(Boolean);
        lit.forEach((N) => { tl.to(N.halo, { opacity: .35, duration: .35 }, t); tl.fromTo(N.inG, { scale: 1 }, { scale: 1.25, svgOrigin: "0 0", duration: .35, yoyo: true, repeat: 1 }, t); });
        const N0 = lit[0];
        if (N0) {
          const txt = st.group ? `<b>${st.group === "cát" ? "3 CÁT TINH" : st.group === "hung" ? "3 HUNG TINH" : "3 SAO TRUNG TÍNH"}</b><span>${esc(st.label || "")}</span>`
            : `<b>${esc(st.star)}</b><span>${esc(st.label || N0.body)}</span>`;
          tl.set(S.chip, { innerHTML: txt, borderColor: CD_COLOR[N0.grp] }, t);
          tl.fromTo(S.chip, { opacity: 0, x: 40 }, { opacity: 1, x: 0, duration: .4, ease: "power3.out" }, t);
        }
      });
      tl.to(S.orbit, { rotation: 8, svgOrigin: "-180 -40", duration: span, ease: "none" }, t0 + 1.6);
    },
  };

  // ---- Nhật thực: Mặt Trăng trượt qua che Mặt Trời (La Hầu / Kế Đô "nuốt" Mặt Trời, Mặt Trăng) ----
  visuals.eclipse = {
    build(inner, ln) {
      const v = ln.visual, st = el("div", "lf-stage lf-ecl"); inner.appendChild(st);
      const svg = sv("svg", { viewBox: "-960 -540 1920 1080", class: "ecl-svg" }, st);
      const defs = sv("defs", {}, svg);
      const gr = sv("radialGradient", { id: "cor" + ln.sentence_id }, defs);
      [["0%", "#fff6d8", 1], ["55%", "#ffd27a", .55], ["100%", "#ff9a3c", 0]].forEach(([o, c, a]) => sv("stop", { offset: o, "stop-color": c, "stop-opacity": a }, gr));
      const corona = sv("circle", { cx: 0, cy: -60, r: 330, fill: `url(#cor${ln.sentence_id})`, opacity: 0 }, svg);
      const sun = sv("circle", { cx: 0, cy: -60, r: 170, class: "ecl-sun" }, svg);
      const moon = sv("circle", { cx: -760, cy: -60, r: 176, class: "ecl-moon" }, svg);
      const cap = el("div", "ecl-cap", esc(v.label || "")); st.appendChild(cap);
      inner._ecl = { corona, sun, moon, cap };
    },
    enter(tl, inner, ln, ctx) {
      const S = inner._ecl, v = ln.visual, t0 = ln.start, span = Math.max(3, ctx.until - t0);
      const full = when(ctx, (v.steps || [])[0], t0 + span * .55);
      tl.fromTo(S.sun, { opacity: 0, scale: .8, svgOrigin: "0 -60" }, { opacity: 1, scale: 1, svgOrigin: "0 -60", duration: .9 }, t0);
      tl.fromTo(S.moon, { attr: { cx: -760 } }, { attr: { cx: 0 }, duration: Math.max(1.2, full - t0 - .2), ease: "power1.inOut" }, t0 + .2);
      tl.to(S.sun, { opacity: .15, duration: .5 }, full - .3);
      tl.fromTo(S.corona, { opacity: 0, scale: .6, svgOrigin: "0 -60" }, { opacity: 1, scale: 1.1, svgOrigin: "0 -60", duration: 1.2, ease: "power2.out" }, full - .2);
      tl.fromTo(S.cap, { opacity: 0, y: 20 }, { opacity: 1, y: 0, duration: .6 }, full + .2);
      tl.to(S.moon, { attr: { cx: 120 }, duration: Math.max(1, t0 + span - full - .5), ease: "none" }, full + .8);
    },
  };

  // ---- Mở chương đặc trưng: mực loang (nền giấy · Phật giáo) / la bàn 3D (nền đêm · Phong Thuỷ) ----
  const TRIGRAM = [[1, 1, 1], [0, 1, 1], [1, 0, 1], [0, 0, 1], [1, 1, 0], [0, 1, 0], [1, 0, 0], [0, 0, 0]];
  let signatureChapter = {
    build(inner, ln) {
      const t = clean((ln.key_parts || []).map((p) => p.t).join(" ")).replace(/[.:;,]$/, "");
      const no = String(ln.chapter_no).padStart(2, "0");
      const st = el("div", "lf-stage sig " + (NIGHT() ? "sig-luopan" : "sig-ink")); inner.appendChild(st);
      const svg = sv("svg", { class: "sig-svg", viewBox: "-960 -540 1920 1080" }, st);
      const S = { st, svg };
      if (NIGHT()) {
        const g = sv("g", { class: "lp" }, svg); S.lp = g;
        S.rings = [0, 1, 2].map((k) => sv("g", {}, g));
        sv("circle", { r: 430, class: "lp-ring" }, S.rings[0]);
        for (let a = 0; a < 72; a++) { const r1 = 430, r2 = a % 3 ? 416 : 400, A = a * Math.PI / 36;
          sv("line", { x1: Math.cos(A) * r1, y1: Math.sin(A) * r1, x2: Math.cos(A) * r2, y2: Math.sin(A) * r2, class: "lp-tick" }, S.rings[0]); }
        TRIGRAM.forEach((tg, k) => { const A = k * Math.PI / 4 - Math.PI / 2, cx = Math.cos(A) * 350, cy = Math.sin(A) * 350;
          const gg = sv("g", { transform: `translate(${cx},${cy}) rotate(${k * 45})` }, S.rings[0]);
          tg.forEach((yang, j) => { const y = (j - 1) * 16;
            if (yang) sv("rect", { x: -26, y: y - 4, width: 52, height: 8, class: "lp-bar" }, gg);
            else { sv("rect", { x: -26, y: y - 4, width: 22, height: 8, class: "lp-bar" }, gg); sv("rect", { x: 4, y: y - 4, width: 22, height: 8, class: "lp-bar" }, gg); } }); });
        sv("circle", { r: 300, class: "lp-ring" }, S.rings[1]);
        CHI.forEach((c, k) => { const A = k * Math.PI / 6 - Math.PI / 2;
          const tx = sv("text", { x: Math.cos(A) * 255, y: Math.sin(A) * 255 + 10, class: "lp-chi" }, S.rings[1]); tx.textContent = c; });
        sv("circle", { r: 205, class: "lp-ring thin" }, S.rings[2]);
        for (let k = 0; k < 8; k++) { const A = k * Math.PI / 4; sv("line", { x1: Math.cos(A) * 120, y1: Math.sin(A) * 120, x2: Math.cos(A) * 205, y2: Math.sin(A) * 205, class: "lp-tick" }, S.rings[2]); }
        S.needle = sv("path", { d: "M0,-150 L12,0 L0,150 L-12,0 Z", class: "lp-needle" }, g);
      } else {
        const defs = sv("defs", {}, svg);
        const f = sv("filter", { id: "ink" + ln.sentence_id, x: "-30%", y: "-30%", width: "160%", height: "160%" }, defs);
        sv("feTurbulence", { type: "fractalNoise", baseFrequency: ".012", numOctaves: 3, seed: ln.sentence_id % 97, result: "n" }, f);
        sv("feDisplacementMap", { in: "SourceGraphic", in2: "n", scale: 140 }, f);
        S.blot = sv("circle", { r: 520, class: "ink-blot", filter: `url(#ink${ln.sentence_id})` }, svg);
        S.ripples = [1, 2, 3].map(() => sv("circle", { r: 120, class: "ink-ripple" }, svg));
      }
      const cap = el("div", "sig-cap"); cap.appendChild(el("div", "sig-no", "PHẦN " + no)); cap.appendChild(el("div", "sig-title" + (t.length > 30 ? " long" : ""), esc(t)));
      st.appendChild(cap); S.cap = cap;
      inner._sig = S;
    },
    enter(tl, inner, ln) {
      const S = inner._sig, t0 = ln.start, span = Math.max(1.8, ln.end - t0);
      if (S.lp) {
        tl.fromTo(S.lp, { rotationX: 62, scale: .7, opacity: 0, transformPerspective: 1600, transformOrigin: "50% 50%" },
          { rotationX: 0, scale: 1, opacity: 1, duration: 1.6, ease: "power3.out" }, t0 - .3);
        S.rings.forEach((r, k) => tl.fromTo(r, { rotation: (k % 2 ? -1 : 1) * (150 + k * 40), svgOrigin: "0 0" },
          { rotation: 0, svgOrigin: "0 0", duration: 1.9, ease: "expo.out" }, t0 - .3));
        tl.fromTo(S.needle, { rotation: -200, svgOrigin: "0 0" }, { rotation: (ln.chapter_no * 30) % 360, svgOrigin: "0 0", duration: 2.2, ease: "elastic.out(1,.45)" }, t0);
        tl.to(S.lp, { opacity: .32, duration: .6 }, t0 + 1.5);
      } else {
        tl.fromTo(S.blot, { scale: .02, svgOrigin: "0 0", opacity: .95 }, { scale: 1, svgOrigin: "0 0", opacity: .92, duration: 1.4, ease: "power3.out" }, t0 - .25);
        S.ripples.forEach((r, k) => tl.fromTo(r, { scale: .3, opacity: .7, svgOrigin: "0 0" }, { scale: 6 + k, opacity: 0, svgOrigin: "0 0", duration: 2.2, ease: "power2.out" }, t0 + k * .25));
        tl.to(S.blot, { scale: 1.06, duration: span, ease: "none" }, t0 + 1.2);
      }
      tl.fromTo(S.cap.querySelector(".sig-no"), { opacity: 0, letterSpacing: "0.8em" }, { opacity: 1, letterSpacing: "0.32em", duration: .9, ease: "power3.out" }, t0 + .4);
      tl.fromTo(S.cap.querySelector(".sig-title"), { opacity: 0, y: 26, filter: "blur(10px)" }, { opacity: 1, y: 0, filter: "blur(0px)", duration: 1.0, ease: "expo.out" }, t0 + .6);
    },
  };

  // ---- Dấu chân dọc tuyến bản đồ (hành hương): hiện dần theo nét tuyến ----
  const mapBase = visuals.map;
  visuals.map = {
    build(inner, ln, i, ctx) {
      mapBase.build(inner, ln, i, ctx);
      const S = inner._lf;
      S.steps = [];
      if (!ln.visual.footsteps) return;
      S.routes.forEach((p, k) => {
        if (!p) return;
        const len = p.getTotalLength(), n = Math.max(4, Math.floor(len / 30)), out = [];
        for (let j = 1; j < n; j++) {
          const a = p.getPointAtLength((j / n) * len), b = p.getPointAtLength(Math.min(len, (j / n) * len + 2));
          const ang = Math.atan2(b.y - a.y, b.x - a.x), side = j % 2 ? 1 : -1;
          const x = a.x + Math.cos(ang + Math.PI / 2) * 7 * side, y = a.y + Math.sin(ang + Math.PI / 2) * 7 * side;
          out.push(sv("ellipse", { cx: x, cy: y, rx: 5.5, ry: 3.2, class: "foot", transform: `rotate(${(ang * 180) / Math.PI} ${x} ${y})` }, p.parentNode));
        }
        p.classList.add("faint");
        S.steps[k] = out;
      });
    },
    enter(tl, inner, ln, ctx) {
      mapBase.enter(tl, inner, ln, ctx);
      const S = inner._lf;
      S.pins.forEach((P, k) => {
        const fs = S.steps[k];
        if (!fs) return;
        const t = when(ctx, P.p, ln.start + 1.6 + k * 1.2);
        tl.fromTo(fs, { opacity: 0 }, { opacity: 1, duration: .08, stagger: Math.min(.06, 1.2 / fs.length) }, t - 1.3);
      });
    },
  };


  /* ================= G: v3 (02/10/2026) -- nâng cấp cho F3/B3 =================
     Xu hướng motion 2026 cho kênh tài liệu: chất thủ công (nét vẽ tay "on twos", giấy,
     bút dạ Vox), hiện vật 2.5D (nét phác -> ảnh thật, hai lớp trôi lệch, vệt sáng xiên),
     bảng tra có "tìm năm sinh của bạn" (bảng lật số + vòng bút khoanh), thẻ giữ chân giữa video.
     Không đo toạ độ chữ lúc dựng (font nạp sau) -- nét đánh dấu là phần tử con của chữ. */
  const HAND = "'Patrick Hand', 'Be Vietnam Pro', cursive";
  const lerp = (a, b, t) => a + (b - a) * t;

  // ---- Bảng tra: bảng lật số tìm đúng năm sinh, vòng bút khoanh dòng, thẻ "dừng video" ----
  visuals.lookup = {
    build(inner, ln) {
      const v = ln.visual, st = el("div", "lf-stage lf-lk"); inner.appendChild(st);
      const box = el("div", "lk-tab"); st.appendChild(box);
      const cols = v.cols || [], W = v.widths || cols.map(() => 1), grid = W.map((w) => w + "fr").join(" ");
      const rows = v.rows || [];
      const rh = Math.min(74, Math.floor(600 / Math.max(1, rows.length + 1)));
      box.style.setProperty("--rh", rh + "px");
      const head = el("div", "lk-row head"); head.style.gridTemplateColumns = grid;
      cols.forEach((c) => head.appendChild(el("div", "c", esc(c)))); box.appendChild(head);
      const R = rows.map((r) => {
        const e = el("div", "lk-row"); e.style.gridTemplateColumns = grid;
        (r.cells || []).forEach((c, k) => {
          const cell = el("div", "c" + (k ? "" : " k"));
          const s = String(c);
          cell.appendChild(el("span", (/^(Không|—|-)$/i.test(s) ? "ok" : (r.bad || []).includes(k) ? "bad" : (r.good || []).includes(k) ? "good" : ""), esc(s)));
          e.appendChild(cell);
        });
        box.appendChild(e); return e;
      });
      // bảng lật số (split-flap): mỗi ô một trống số 0..9 cuộn tới chữ số đích.
      // Chỉ dựng khi có `find`: không có thì trống số đứng yên ở 1 2 3 4 vô nghĩa (FS 2027, 12/11),
      // nên bỏ hẳn và cho bảng giãn hết bề ngang (bảng 7 cột không còn tràn).
      let drums = [], sub = null, note = null;
      if ((v.find || []).length) {
        const flap = el("div", "lk-flap"); st.appendChild(flap);
        flap.appendChild(el("div", "lk-flap-k", esc(v.flap_label || "NĂM SINH")));
        const digits = el("div", "lk-digits"); flap.appendChild(digits);
        const ND = Math.max(1, ...rows.map((r) => String((r.cells || [])[0] || "").replace(/\D/g, "").length));
        drums = Array.from({ length: Math.min(4, ND) }, () => {
          const cell = el("div", "lk-d"), drum = el("div", "lk-drum");
          for (let n = 0; n < 20; n++) drum.appendChild(el("div", "n", String(n % 10)));
          cell.appendChild(drum); cell.appendChild(el("div", "lk-hinge")); digits.appendChild(cell); return drum;
        });
        sub = el("div", "lk-sub"); flap.appendChild(sub);
        note = el("div", "lk-note"); note.style.fontFamily = HAND; flap.appendChild(note);
      } else {
        st.classList.add("lk-nofl");
      }
      let chip = null;
      if (v.pause) {
        const [l1, l2] = String(v.pause.text || "DỪNG VIDEO · TÌM NĂM SINH CỦA BẠN").split(" · ");
        chip = el("div", "lk-chip"); chip.innerHTML = `<i class="pz"></i><b>${esc(l1)}<small>${esc(l2 || "")}</small></b><em>3</em>`;
        st.appendChild(chip);
      }
      // vòng bút khoanh: phần tử con của từng dòng (không đo toạ độ)
      const loops = (v.find || []).map((f, j) => sketchOn(R[f.row], "loop lk-loop", sketchLoop(50, 50, 49, 46, (ln.sentence_id || 1) * 7 + j)));
      const lkTitle = title(v.camera ? inner : st, v.title, 160, 110);
      if (v.camera && lkTitle) lkTitle.style.zIndex = "12";
      inner._lk = { st, box, head, R, drums, sub, note, chip, loops, title: lkTitle };
    },
    enter(tl, inner, ln, ctx) {
      const S = inner._lk, v = ln.visual, t0 = ln.start, rows = v.rows || [];
      if (S.title) tl.fromTo(S.title, { opacity: 0, y: 14 }, { opacity: 1, y: 0, duration: .5 }, t0 + .1);
      // Vào nhanh: bảng cũ mất 0,45 s mới hiện dòng đầu -> 0,4–0,5 s nền trống, cổng O9 chặn (FS 2027, 12/11).
      tl.fromTo(S.box, { opacity: .4, y: 18, rotationX: 10, transformPerspective: 1400 }, { opacity: 1, y: 0, rotationX: 0, duration: .45, ease: "power3.out" }, t0);
      tl.fromTo(S.head, { opacity: 0 }, { opacity: 1, duration: .25 }, t0 + .05);
      const rstep = Math.min(.18, 1.2 / Math.max(1, S.R.length));
      S.R.forEach((r, k) => tl.fromTo(r, { opacity: 0, x: -36 }, { opacity: 1, x: 0, duration: .3, ease: "power3.out" }, when(ctx, rows[k], t0 + .08 + k * rstep)));
      const flapEl = S.st.querySelector(".lk-flap");
      if (flapEl) tl.fromTo(flapEl, { opacity: 0, x: 60 }, { opacity: 1, x: 0, duration: .7, ease: "power3.out" }, t0 + .5);
      // trống số quay chầm chậm khi chưa tìm (đợi người xem)
      S.drums.forEach((d, k) => tl.fromTo(d, { yPercent: 0 }, { yPercent: -5 * (k + 1), duration: 1.2, ease: "power2.inOut" }, t0 + .7));
      let prev = null;
      (v.find || []).forEach((f, j) => {
        const t = when(ctx, f, t0 + 2 + j * 4), row = S.R[f.row], cells = (rows[f.row] || {}).cells || [];
        const yr = String(cells[0] || "").replace(/\D/g, "").padStart(S.drums.length, "0").slice(-S.drums.length);
        S.drums.forEach((d, k) => {
          const target = 10 + Number(yr[k]);   // lần cuộn thứ hai của dải 0..9 -> luôn cuộn xuôi
          // Không quay trước khi vòng chờ (t0+.7, dài 1,2 s) xong: find ở câu đầu bảng từng bị vòng chờ đè -> "1234" (FS Vận thế 12/11).
          tl.to(d, { yPercent: -(target / 20) * 100, duration: .9 + k * .18, ease: `steps(${8 + k * 3})` }, Math.max(t - .4, t0 + 1.95));
        });
        tl.set(S.sub, { textContent: [cells[1], cells[2]].filter(Boolean).join(" · ") }, t + .4);
        tl.fromTo(S.sub, { opacity: 0, y: 8 }, { opacity: 1, y: 0, duration: .35 }, t + .45);
        if (f.note) {
          tl.set(S.note, { textContent: "→ " + f.note }, t + .9);
          tl.fromTo(S.note, { opacity: 0, clipPath: "inset(0% 100% 0% 0%)" }, { opacity: 1, clipPath: "inset(0% 0% 0% 0%)", duration: .7, ease: twos(.7) }, t + .95);
        }
        if (prev) { tl.to(prev.r, { scale: 1, boxShadow: "0 0 0 rgba(0,0,0,0)", duration: .3 }, t - .3); tl.to(prev.l.ownerSVGElement, { opacity: 0, duration: .25 }, t - .3); }
        tl.to(S.R.filter((r) => r !== row), { opacity: .38, duration: .35 }, t - .2);
        tl.to(row, { opacity: 1, scale: 1.045, boxShadow: "0 18px 40px rgba(0,0,0,.28)", zIndex: 3, duration: .4, ease: "power3.out" }, t - .2);
        tl.set(S.loops[j].ownerSVGElement, { opacity: 1 }, t);
        drawSketch(tl, S.loops[j], t + .1, .75);
        prev = { r: row, l: S.loops[j] };
      });
      if (S.chip) {
        const tp = when(ctx, v.pause, ctx.until - 4);
        tl.fromTo(S.chip, { opacity: 0, y: -20, scale: .9 }, { opacity: 1, y: 0, scale: 1, duration: .45, ease: "power3.out" }, tp);
        if (prev) tl.to(S.R, { opacity: 1, duration: .4 }, tp);
        const em = S.chip.querySelector("em");
        [3, 2, 1].forEach((n, k) => { tl.set(em, { textContent: String(n) }, tp + .2 + k); tl.fromTo(em, { scale: 1.5, opacity: .3 }, { scale: 1, opacity: 1, duration: .35 }, tp + .2 + k); });
        tl.fromTo(S.chip.querySelector(".pz"), { opacity: 1 }, { opacity: .35, duration: .5, yoyo: true, repeat: 5 }, tp + .2);
      }
    },
  };

  // ---- Trang kinh kiểu Vox: bút dạ quét sau chữ, vòng bút, gạch chân, ghi chú viết tay ----
  visuals.annot = {
    build(inner, ln) {
      const v = ln.visual, st = el("div", "lf-stage lf-an"); inner.appendChild(st);
      const desk = el("div", "an-desk"); st.appendChild(desk);
      const page = el("div", "an-page"); desk.appendChild(page);
      page.appendChild(el("div", "an-grain"));
      if (v.title) page.appendChild(el("div", "an-src", esc(v.title)));
      const lines = v.lines || [], marks = v.marks || [];
      const M = [];
      const LH = 74, top0 = 120;
      lines.forEach((text, li) => {
        const row = el("div", "an-line"); row.style.top = (top0 + li * LH) + "px"; page.appendChild(row);
        let rest = String(text);
        const mine = marks.map((m, j) => ({ m, j })).filter((x) => (x.m.line || 0) === li && rest.includes(x.m.phrase));
        mine.sort((a, b) => rest.indexOf(a.m.phrase) - rest.indexOf(b.m.phrase));
        mine.forEach(({ m, j }) => {
          const i0 = rest.indexOf(m.phrase);
          if (i0 > 0) row.appendChild(document.createTextNode(rest.slice(0, i0)));
          const span = el("span", "an-mk", esc(m.phrase)); row.appendChild(span);
          let ink = null;
          if ((m.kind || "hl") === "hl") ink = marker(span);
          else if (m.kind === "loop") ink = sketchOn(span, "loop", sketchLoop(50, 50, 48, 44, li * 13 + j));
          else ink = sketchOn(span, "under", sketchUnder(0, 100, 50, li * 17 + j));
          let note = null;
          if (m.note) {
            note = el("div", "an-note"); note.style.fontFamily = HAND;
            const ar = sv("svg", { class: "an-arrow", viewBox: "0 0 100 100", preserveAspectRatio: "none" }, note);
            sv("path", { d: "M96,30 C70,10 40,70 6,52 M6,52 L22,38 M6,52 L24,66", class: "lf-ink" }, ar);
            note.appendChild(el("span", "", esc(m.note)));
            span.appendChild(note);
          }
          M[j] = { span, ink, note, kind: m.kind || "hl", line: li };
          rest = rest.slice(i0 + m.phrase.length);
        });
        if (rest) row.appendChild(document.createTextNode(rest));
      });
      page.style.height = (top0 + lines.length * LH + 90) + "px";
      inner._an = { st, desk, page, M, LH, top0, n: lines.length };
    },
    enter(tl, inner, ln, ctx) {
      const S = inner._an, v = ln.visual, t0 = ln.start, marks = v.marks || [];
      tl.fromTo(S.page, { opacity: 0, y: 80, rotation: -4 }, { opacity: 1, y: 0, rotation: -1.2, duration: 1.0, ease: "power3.out" }, t0 - .2);
      tl.fromTo(S.page.querySelectorAll(".an-line"), { opacity: 0 }, { opacity: 1, duration: .3, stagger: .12 }, t0 + .3);
      tl.fromTo(S.desk, { scale: 1 }, { scale: 1.04, duration: Math.max(2, ctx.until - t0), ease: "none" }, t0);
      const pageH = S.top0 + S.n * S.LH + 90;
      marks.forEach((m, j) => {
        const M = S.M[j]; if (!M) return;
        const t = when(ctx, m, t0 + 1.2 + j * 1.6);
        // máy quay nghiêng về dòng đang đánh dấu (toạ độ dòng biết trước: top0 + li*LH)
        const yLine = S.top0 + M.line * S.LH + 30, dy = (pageH / 2 - yLine) * .35;
        tl.to(S.page, { y: dy, scale: 1.08, duration: .9, ease: "power2.inOut" }, t - .6);
        if (M.kind === "hl") sweep(tl, M.ink, t, .55);
        else { tl.set(M.ink.ownerSVGElement, { opacity: 1 }, t); drawSketch(tl, M.ink, t, .6); }
        tl.to(M.span, { color: "var(--an-hot)", duration: .3 }, t + .1);
        if (M.note) {
          tl.fromTo(M.note.querySelector(".an-arrow"), { clipPath: "inset(0% 0% 0% 100%)" }, { clipPath: "inset(0% 0% 0% 0%)", duration: .45, ease: twos(.45) }, t + .5);
          tl.fromTo(M.note.querySelector("span"), { opacity: 0, clipPath: "inset(0% 100% 0% 0%)" }, { opacity: 1, clipPath: "inset(0% 0% 0% 0%)", duration: .7, ease: twos(.7) }, t + .8);
        }
      });
      tl.to(S.page, { y: 0, scale: 1, duration: 1.2, ease: "power2.inOut" }, Math.max(t0 + 2, ctx.until - 1.6));
    },
  };

  // ---- Hiện vật 2.5D: nét viền tự vẽ -> nét phác -> ảnh thật; hai lớp trôi lệch; vệt sáng xiên ----
  visuals.relic = {
    build(inner, ln) {
      const v = ln.visual, st = el("div", "lf-stage lf-rl"); inner.appendChild(st);
      const k = Math.min(1920 / v.w, 960 / v.h) * .9, w = v.w * k, h = v.h * k;
      const cam = el("div", "rl-cam"); st.appendChild(cam);
      const box = el("div", "rl-box"); Object.assign(box.style, { width: w + "px", height: h + "px", left: (1920 - w) / 2 + "px", top: (1000 - h) / 2 - 10 + "px" });
      cam.appendChild(box);
      const bg = el("div", "rl-bg"); bg.style.backgroundImage = `url(${v.bg})`; box.appendChild(bg);
      const sk = el("div", "rl-sk"); const ink = el("div", "rl-ink");
      ink.style.webkitMaskImage = ink.style.maskImage = `url(${v.sketch})`; sk.appendChild(ink); box.appendChild(sk);
      const svg = sv("svg", { class: "rl-line", viewBox: `0 0 ${w} ${h}` }, box);
      const paths = (v.outline || []).map((poly) => sv("path", {
        d: "M" + poly.map(([x, y]) => `${(x * w).toFixed(1)},${(y * h).toFixed(1)}`).join(" L") + " Z", class: "rl-path" }, svg));
      const fg = el("div", "rl-fg"); fg.style.backgroundImage = `url(${v.fg})`; box.appendChild(fg);
      const lightWrap = el("div", "rl-lightwrap"); lightWrap.style.webkitMaskImage = lightWrap.style.maskImage = `url(${v.fg})`;
      const light = el("div", "rl-light"); lightWrap.appendChild(light); box.appendChild(lightWrap);
      st.appendChild(el("div", "rl-veil"));
      const layer = el("div", "rl-notes"); box.appendChild(layer);
      const notes = (v.notes || []).map((n, j) => {
        const g = el("div", "mus-note rl-note " + (n.side || (j % 2 ? "left" : "right")));
        Object.assign(g.style, { left: n.x * w + "px", top: n.y * h + "px" });
        g.appendChild(el("div", "dot")); g.appendChild(el("div", "ring")); g.appendChild(el("div", "lead"));
        const lab = el("div", "lab"); lab.appendChild(el("b", "", esc(n.label || ""))); if (n.sub) lab.appendChild(el("span", "", esc(n.sub)));
        g.appendChild(lab); layer.appendChild(g); return { g, n };
      });
      const plate = el("div", "mus-plate rl-plate"); plate.innerHTML = `<b>${esc(v.title || "")}</b><span>${esc(v.tag || "")}</span>`; st.appendChild(plate);
      inner._rl = { st, cam, box, bg, sk, ink, paths, fg, light, notes, plate, w, h, bx: (1920 - w) / 2, by: (1000 - h) / 2 - 10 };
    },
    enter(tl, inner, ln, ctx) {
      const S = inner._rl, t0 = ln.start, until = ctx.until, span = Math.max(4, until - t0);
      // 1) nét viền tự vẽ (nhảy nấc như tay vẽ)
      S.paths.forEach((p, k) => {
        const len = p.getTotalLength ? p.getTotalLength() : 4000;
        tl.set(p, { strokeDasharray: len, strokeDashoffset: len }, 0);
        tl.to(p, { strokeDashoffset: 0, duration: 1.5, ease: twos(1.5) }, t0 - .1 + k * .25);
      });
      // 2) nét phác lộ dần từ trên xuống (bút đi theo)
      tl.fromTo(S.sk, { clipPath: "inset(0% 0% 100% 0%)" }, { clipPath: "inset(0% 0% 0% 0%)", duration: 1.5, ease: twos(1.5) }, t0 + .5);
      // 3) ảnh thật hiện lên: nền trước, hiện vật sau; nét phác và viền lui xuống
      const tr = t0 + 2.1;
      tl.fromTo(S.bg, { opacity: 0 }, { opacity: 1, duration: 1.0 }, tr);
      tl.fromTo(S.fg, { opacity: 0, filter: "brightness(1.6) saturate(.2)" }, { opacity: 1, filter: "brightness(1) saturate(1)", duration: 1.2, ease: "power2.out" }, tr + .25);
      tl.to(S.sk, { opacity: 0, duration: .9 }, tr + .6);
      tl.to(S.paths, { opacity: 0, duration: 1.0 }, tr + .9);
      tl.fromTo(S.plate, { opacity: 0, y: 20 }, { opacity: 1, y: 0, duration: .6 }, tr + .8);
      // 4) chiều sâu: nền trôi chậm/ngược, hiện vật trôi nhanh hơn + đổ bóng
      tl.fromTo(S.bg, { x: 0, scale: 1.04 }, { x: -26, scale: 1.1, duration: span - 1.5, ease: "none" }, tr);
      tl.fromTo(S.fg, { x: 0, scale: 1 }, { x: 22, scale: 1.05, duration: span - 1.5, ease: "none" }, tr);
      // 5) vệt sáng xiên lướt qua bề mặt (chỉ trên hiện vật -- mặt nạ hình hiện vật)
      tl.fromTo(S.light, { xPercent: -140 }, { xPercent: 240, duration: 2.4, ease: "power1.inOut" }, tr + 1.2);
      // 6) chỉ dẫn: máy quay tiến vào từng điểm
      let prev = tr + 1.4;
      S.notes.forEach((N, j) => {
        const n = N.n, t = Math.max(prev + .8, when(ctx, n, prev + 2)), z = n.z || 1.6;
        const px = S.bx + n.x * S.w, py = S.by + n.y * S.h;
        tl.to(S.cam, { x: 960 - px * z, y: 500 - py * z, scale: z, transformOrigin: "0 0", duration: 1.1, ease: "power3.inOut" }, t - .7);
        if (j) tl.to(S.notes[j - 1].g, { opacity: 0, duration: .3 }, t - .7);
        tl.set(N.g, { opacity: 1 }, t + .3);
        tl.fromTo(N.g.querySelector(".dot"), { scale: 0 }, { scale: 1, duration: .3, ease: "expo.out" }, t + .35);
        tl.fromTo(N.g.querySelector(".ring"), { scale: .3, opacity: .9 }, { scale: 2.6, opacity: 0, duration: 1.1, repeat: 1 }, t + .4);
        tl.fromTo(N.g.querySelector(".lead"), { scaleX: 0 }, { scaleX: 1, duration: .4 }, t + .5);
        tl.fromTo(N.g.querySelector(".lab"), { opacity: 0, x: N.g.classList.contains("left") ? 30 : -30 }, { opacity: 1, x: 0, duration: .45, ease: "power3.out" }, t + .75);
        prev = t;
      });
      if (S.notes.length && until - 1.6 > prev + 1.5) {
        tl.to(S.notes[S.notes.length - 1].g, { opacity: 0, duration: .3 }, until - 1.8);
        tl.to(S.cam, { x: 0, y: 0, scale: 1, duration: 1.3, ease: "power2.inOut" }, until - 1.6);
      }
    },
  };

  // ---- Vòng 12 chi: tam hợp vẽ dần, nhóm cần nói sáng lên, cung Tam Tai ba năm ----
  const CHI_ELEM = { "Thân": "Thủy", "Tý": "Thủy", "Thìn": "Thủy", "Tỵ": "Kim", "Dậu": "Kim", "Sửu": "Kim",
                     "Dần": "Hỏa", "Ngọ": "Hỏa", "Tuất": "Hỏa", "Hợi": "Mộc", "Mão": "Mộc", "Mùi": "Mộc" };
  visuals.chiwheel = {
    build(inner, ln) {
      const v = ln.visual, st = el("div", "lf-stage lf-cw"); inner.appendChild(st);
      const svg = sv("svg", { class: "cw-svg", viewBox: "0 0 1920 1080" }, st);
      const C = { x: 700, y: 492, r: 270 };
      const pos = (c, r) => { const k = CHI.indexOf(c), A = k * Math.PI / 6 - Math.PI / 2; return [C.x + Math.cos(A) * (r || C.r), C.y + Math.sin(A) * (r || C.r)]; };
      const ring = sv("circle", { cx: C.x, cy: C.y, r: C.r, class: "cw-ring" }, svg);
      const ring2 = sv("circle", { cx: C.x, cy: C.y, r: C.r + 62, class: "cw-ring thin" }, svg);
      const tris = (v.groups || []).map((g) => {
        const col = ELEM_COLOR[CHI_ELEM[g[0]]] || css("--accent");
        return sv("path", { d: "M" + g.map((c) => pos(c).map((n) => n.toFixed(1)).join(",")).join(" L") + " Z", class: "cw-tri", stroke: col, fill: col }, svg);
      });
      const arcG = sv("g", { class: "cw-arc" }, svg);
      let arcPath = null, arcLabs = [];
      if (v.arc) {
        const a = v.arc, k0 = CHI.indexOf(a.from), n = a.n || 3, R = C.r + 62;
        const A0 = (k0 - .45) * Math.PI / 6 - Math.PI / 2, A1 = (k0 + n - 1 + .45) * Math.PI / 6 - Math.PI / 2;
        arcPath = sv("path", { d: `M${C.x + Math.cos(A0) * R},${C.y + Math.sin(A0) * R} A${R},${R} 0 0 1 ${C.x + Math.cos(A1) * R},${C.y + Math.sin(A1) * R}`, class: "cw-arcpath" }, arcG);
        arcLabs = (a.labels || []).map((t, j) => {
          const [x, y] = pos(CHI[(k0 + j) % 12], R + 46);
          const tx = sv("text", { x, y: y + 10, class: "cw-yr" + (j === n - 1 ? " last" : "") }, arcG); tx.textContent = t; return tx;
        });
      }
      const nodes = CHI.map((c) => {
        const [x, y] = pos(c), g = sv("g", { class: "cw-node" }, svg);
        sv("circle", { cx: x, cy: y, r: 42, class: "cw-dot" }, g);
        const tx = sv("text", { x, y: y + 13, class: "cw-chi" }, g); tx.textContent = c;
        return { c, g };
      });
      const legend = el("div", "cw-legend"); st.appendChild(legend);
      const items = (v.groups || []).map((g, j) => {
        const it = el("div", "cw-it"); it.style.setProperty("--el", ELEM_COLOR[CHI_ELEM[g[0]]] || css("--accent"));
        it.innerHTML = `<i></i><b>${esc(g.join(" · "))}</b><span>${esc((v.group_labels || [])[j] || "")}</span>`;
        legend.appendChild(it); return it;
      });
      const cap = v.arc && v.arc.label ? el("div", "cw-cap", esc(v.arc.label)) : null; if (cap) st.appendChild(cap);
      inner._cw = { svg, ring, ring2, tris, nodes, items, arcPath, arcLabs, cap, title: title(st, v.title, 150, 124) };
    },
    enter(tl, inner, ln, ctx) {
      const S = inner._cw, v = ln.visual, t0 = ln.start, steps = v.steps || [];
      if (S.title) tl.fromTo(S.title, { opacity: 0 }, { opacity: 1, duration: .5 }, t0 + .1);
      tl.fromTo([S.ring, S.ring2], { opacity: 0, scale: .85, svgOrigin: "700 492" }, { opacity: 1, scale: 1, svgOrigin: "700 492", duration: 1, ease: "power3.out" }, t0);
      tl.fromTo(S.nodes.map((n) => n.g), { opacity: 0, scale: .4, transformOrigin: "50% 50%" }, { opacity: 1, scale: 1, duration: .35, stagger: .05, ease: "power3.out" }, t0 + .3);
      const gstep = (j) => steps.find((s) => s.group === j);
      S.tris.forEach((p, j) => {
        const t = when(ctx, gstep(j), t0 + 1.4 + j * .9);
        const len = p.getTotalLength ? p.getTotalLength() : 2000;
        tl.set(p, { strokeDasharray: len, strokeDashoffset: len, fillOpacity: 0 }, 0);
        tl.to(p, { strokeDashoffset: 0, duration: .8, ease: twos(.8) }, t);
        tl.to(p, { fillOpacity: .12, duration: .5 }, t + .7);
        tl.fromTo(S.items[j], { opacity: 0, x: 40 }, { opacity: 1, x: 0, duration: .45, ease: "power3.out" }, t + .2);
      });
      const fs = steps.find((s) => s.focus);
      if (fs && v.focus) {
        const t = when(ctx, fs, t0 + 5);
        const fi = (v.groups || []).findIndex((g) => g.join() === v.focus.join());
        S.tris.forEach((p, j) => tl.to(p, j === fi ? { fillOpacity: .32, strokeWidth: 9, duration: .5 } : { opacity: .18, duration: .5 }, t));
        S.items.forEach((it, j) => tl.to(it, j === fi ? { scale: 1.06, duration: .4 } : { opacity: .3, duration: .4 }, t));
        S.nodes.forEach((n) => tl.to(n.g, v.focus.includes(n.c) ? { scale: 1.18, duration: .4, ease: "power3.out" } : { opacity: .35, duration: .4 }, t));
      }
      const as = steps.find((s) => s.arc);
      if (as && S.arcPath) {
        const t = when(ctx, as, t0 + 7);
        const len = S.arcPath.getTotalLength ? S.arcPath.getTotalLength() : 1200;
        tl.set(S.arcPath, { strokeDasharray: len, strokeDashoffset: len }, 0);
        tl.to(S.arcPath, { strokeDashoffset: 0, duration: 1.0, ease: twos(1) }, t);
        S.arcLabs.forEach((tx, j) => tl.fromTo(tx, { opacity: 0, scale: .6, transformOrigin: "50% 50%" }, { opacity: 1, scale: 1, duration: .35, ease: "expo.out" }, t + .3 + j * .35));
        if (S.arcLabs.length) tl.to(S.arcLabs[S.arcLabs.length - 1], { scale: 1.1, duration: .5, yoyo: true, repeat: 1, ease: "power2.inOut", transformOrigin: "50% 50%" }, t + 1.6);
        if (S.cap) tl.fromTo(S.cap, { opacity: 0, y: 14 }, { opacity: 1, y: 0, duration: .5 }, t + .8);
      }
    },
  };

  // ---- Biểu đồ tròn nét cọ (chia phần): từng múi vẽ ra đúng lúc được nhắc ----
  visuals.pie = {
    build(inner, ln) {
      const v = ln.visual, st = el("div", "lf-stage lf-pie"); inner.appendChild(st);
      const svg = sv("svg", { class: "pie-svg", viewBox: "0 0 1920 1080" }, st);
      const defs = sv("defs", {}, svg);
      const f = sv("filter", { id: "brush" + ln.sentence_id, x: "-10%", y: "-10%", width: "120%", height: "120%" }, defs);
      sv("feTurbulence", { type: "fractalNoise", baseFrequency: ".035", numOctaves: 2, seed: ln.sentence_id % 53, result: "n" }, f);
      sv("feDisplacementMap", { in: "SourceGraphic", in2: "n", scale: 16 }, f);
      const C = { x: 640, y: 530, r: 250 }, parts = v.parts || [], tot = parts.reduce((s, p) => s + (p.value || 0), 0) || 1;
      sv("circle", { cx: C.x, cy: C.y, r: C.r, class: "pie-track" }, svg);
      let acc = 0;
      const pal = NIGHT() ? ["#e6b84a", "#6fa8e6", "#e0533d", "#5fae5a"] : ["#8c2f22", "#3f5d4a", "#b07a2a", "#4a4238"];
      const segs = parts.map((p, k) => {
        const a0 = acc / tot, a1 = (acc + p.value) / tot; acc += p.value;
        const A0 = a0 * Math.PI * 2 - Math.PI / 2 + .02, A1 = a1 * Math.PI * 2 - Math.PI / 2 - .02, big = (a1 - a0) > .5 ? 1 : 0;
        const d = `M${C.x + Math.cos(A0) * C.r},${C.y + Math.sin(A0) * C.r} A${C.r},${C.r} 0 ${big} 1 ${C.x + Math.cos(A1) * C.r},${C.y + Math.sin(A1) * C.r}`;
        const col = p.color || pal[k % pal.length];
        const path = sv("path", { d, class: "pie-seg", stroke: col, filter: `url(#brush${ln.sentence_id})` }, svg);
        const Am = (A0 + A1) / 2, lx = C.x + Math.cos(Am) * (C.r + 120), ly = C.y + Math.sin(Am) * (C.r + 120);
        const pct = sv("text", { x: C.x + Math.cos(Am) * C.r, y: C.y + Math.sin(Am) * C.r + 14, class: "pie-pct" }, svg); pct.textContent = Math.round(p.value / tot * 100) + "%";
        return { path, col, pct, lx, ly };
      });
      const center = el("div", "pie-center"); center.innerHTML = `<b>${esc((v.center || {}).t || "")}</b><span>${esc((v.center || {}).sub || "")}</span>`; st.appendChild(center);
      const legend = el("div", "pie-legend"); st.appendChild(legend);
      const items = parts.map((p, k) => {
        const it = el("div", "pie-it"); it.style.setProperty("--c", segs[k].col);
        it.innerHTML = `<em>${Math.round(p.value / tot * 4 * 10) / 10 === Math.round(p.value / tot * 4) ? Math.round(p.value / tot * 4) + "/4" : Math.round(p.value / tot * 100) + "%"}</em><b>${esc(p.label)}</b><span>${esc(p.sub || "")}</span>`;
        legend.appendChild(it); return it;
      });
      inner._pie = { segs, items, center, title: title(st, v.title, 150, 124) };
    },
    enter(tl, inner, ln, ctx) {
      const S = inner._pie, v = ln.visual, t0 = ln.start, parts = v.parts || [];
      if (S.title) tl.fromTo(S.title, { opacity: 0 }, { opacity: 1, duration: .5 }, t0 + .1);
      tl.fromTo(S.center, { opacity: 0, scale: .8 }, { opacity: 1, scale: 1, duration: .6, ease: "power3.out" }, t0 + .3);
      S.segs.forEach((s, k) => {
        const t = when(ctx, parts[k], t0 + .8 + k * 1.2);
        const len = s.path.getTotalLength ? s.path.getTotalLength() : 800;
        tl.set(s.path, { strokeDasharray: len, strokeDashoffset: len }, 0);
        tl.to(s.path, { strokeDashoffset: 0, duration: .9, ease: twos(.9) }, t);
        tl.fromTo(s.pct, { opacity: 0, scale: .5, transformOrigin: "50% 50%" }, { opacity: 1, scale: 1, duration: .35, ease: "expo.out" }, t + .7);
        tl.fromTo(S.items[k], { opacity: 0, x: 50 }, { opacity: 1, x: 0, duration: .45, ease: "power3.out" }, t + .2);
      });
    },
  };

  // ---- Sáu phương (giả 3D): mặt đất elip bốn phương + trục trên/dưới ----
  const DIR_POS = { east: [1500, 540, 1], west: [420, 540, 1], north: [960, 396, .78], south: [960, 690, 1.1], up: [960, 178, .95], down: [960, 806, .9] };
  visuals.compass = {
    build(inner, ln) {
      const v = ln.visual, st = el("div", "lf-stage lf-cp"); inner.appendChild(st);
      const svg = sv("svg", { class: "cp-svg", viewBox: "0 0 1920 1080" }, st);
      const g0 = sv("g", { class: "cp-world" }, svg);
      const ground = sv("ellipse", { cx: 960, cy: 540, rx: 560, ry: 160, class: "cp-ground" }, g0);
      const ticks = [];
      for (let a = 0; a < 48; a++) { const A = a * Math.PI / 24, x1 = 960 + Math.cos(A) * 560, y1 = 540 + Math.sin(A) * 160, x2 = 960 + Math.cos(A) * (a % 4 ? 540 : 520), y2 = 540 + Math.sin(A) * (a % 4 ? 154 : 148);
        ticks.push(sv("line", { x1, y1, x2, y2, class: "cp-tick" }, g0)); }
      const axis = sv("line", { x1: 960, y1: 218, x2: 960, y2: 770, class: "cp-axis" }, g0);
      const center = sv("g", { class: "cp-center" }, g0);
      sv("circle", { cx: 960, cy: 540, r: 58, class: "cp-cdot" }, center);
      const ct = sv("text", { x: 960, y: 554, class: "cp-ctext" }, center); ct.textContent = v.center || "BẠN";
      const nodes = (v.dirs || []).map((d) => {
        const [x, y, s] = DIR_POS[d.dir] || [960, 600, 1];
        const spoke = sv("line", { x1: 960, y1: 540, x2: x, y2: y, class: "cp-spoke" }, g0);
        const g = sv("g", { class: "cp-node", transform: `translate(${x},${y}) scale(${s})` }, g0), inG = sv("g", {}, g);
        sv("circle", { r: 40, class: "cp-ndot" }, inG);
        const rip = sv("circle", { r: 40, class: "cp-rip" }, inG);
        const below = d.dir === "down" || d.dir === "south", side = d.dir === "east" ? 1 : d.dir === "west" ? -1 : 0;
        const lx = side ? side * 66 : 0, ly = side ? 12 : below ? 12 : -64, anchor = side > 0 ? "start" : side < 0 ? "end" : "middle";
        const t1 = sv("text", { x: below ? 66 : lx, y: below ? 2 : ly, class: "cp-lab", "text-anchor": below ? "start" : anchor }, inG); t1.textContent = d.label;
        const t2 = sv("text", { x: below ? 66 : lx, y: (below ? 2 : ly) + 40, class: "cp-sub", "text-anchor": below ? "start" : anchor }, inG); t2.textContent = d.sub || "";
        return { d, spoke, g: inG, rip };
      });
      inner._cp = { g0, ground, ticks, axis, center, nodes, title: title(st, v.title, 150, 124) };
    },
    enter(tl, inner, ln, ctx) {
      const S = inner._cp, v = ln.visual, t0 = ln.start, span = Math.max(3, ctx.until - t0);
      if (S.title) tl.fromTo(S.title, { opacity: 0 }, { opacity: 1, duration: .5 }, t0 + .1);
      const len = 2 * Math.PI * Math.sqrt((560 * 560 + 160 * 160) / 2);
      tl.set(S.ground, { strokeDasharray: len, strokeDashoffset: len }, 0);
      tl.to(S.ground, { strokeDashoffset: 0, duration: 1.2, ease: twos(1.2) }, t0);
      tl.fromTo(S.ticks, { opacity: 0 }, { opacity: 1, duration: .05, stagger: .015 }, t0 + .4);
      tl.fromTo(S.axis, { opacity: 0, scaleY: 0, svgOrigin: "960 540" }, { opacity: 1, scaleY: 1, svgOrigin: "960 540", duration: .8, ease: "power3.out" }, t0 + .6);
      tl.fromTo(S.center, { opacity: 0, scale: .4, svgOrigin: "960 540" }, { opacity: 1, scale: 1, svgOrigin: "960 540", duration: .5, ease: "expo.out" }, t0 + .8);
      tl.fromTo(S.g0, { scale: 1, svgOrigin: "960 560" }, { scale: 1.04, svgOrigin: "960 560", duration: span, ease: "none" }, t0);
      const avail = Math.max(0.6, span - 1.8);
      const step = Math.min(0.8, avail / Math.max(1, S.nodes.length - 1));
      S.nodes.forEach((N, k) => {
        const t = when(ctx, N.d, t0 + 1.1 + k * step);
        tl.fromTo(N.spoke, { opacity: 0 }, { opacity: 1, duration: .4 }, t - .1);
        tl.fromTo(N.g, { opacity: 0, scale: .3, transformOrigin: "50% 50%" }, { opacity: 1, scale: 1, duration: .45, ease: "expo.out" }, t);
        tl.fromTo(N.rip, { scale: 1, opacity: .8, transformOrigin: "50% 50%" }, { scale: 2.6, opacity: 0, duration: 1.0, ease: "power2.out" }, t + .1);
      });
    },
  };

  // ---- Thẻ giữ chân giữa video: "phần tiếp theo" + câu hỏi treo + xương sống chương ----
  visuals.teaser = {
    build(inner, ln) {
      const v = ln.visual, st = el("div", "lf-stage lf-tz"); inner.appendChild(st);
      st.appendChild(el("div", "tz-k", esc(v.kicker || "PHẦN TIẾP THEO")));
      const nx = el("div", "tz-next"); st.appendChild(nx);
      const words = String(v.next || "").split(/\s+/).map((w) => { const s = el("span", "tz-w", esc(w)); nx.appendChild(s); nx.appendChild(document.createTextNode(" ")); return s; });
      const q = el("div", "tz-q", esc(v.q || "")); st.appendChild(q);
      const sp = el("div", "tz-spine"); st.appendChild(sp);
      const line = el("div", "tz-line"); sp.appendChild(line);
      const N = Math.max(2, v.total || 10), cur = Math.min(N, v.chap || 1);
      const dots = [];
      for (let k = 1; k <= N; k++) {
        const d = el("div", "tz-dot" + (k < cur ? " past" : k === cur ? " cur" : k === cur + 1 ? " next" : ""));
        d.style.left = ((k - 1) / (N - 1) * 100) + "%"; sp.appendChild(d); dots.push(d);
      }
      const lab = el("div", "tz-lab", `ĐANG Ở PHẦN ${cur}/${N}`); lab.style.left = ((cur - 1) / (N - 1) * 100) + "%"; sp.appendChild(lab);
      inner._tz = { st, words, q, line, dots, lab, cur };
    },
    enter(tl, inner, ln, ctx) {
      const S = inner._tz, t0 = ln.start;
      tl.fromTo(S.st.querySelector(".tz-k"), { opacity: 0, letterSpacing: "0.9em" }, { opacity: 1, letterSpacing: "0.34em", duration: .8, ease: "power3.out" }, t0);
      tl.fromTo(S.words, { opacity: 0, y: 50, rotationX: -70, transformPerspective: 900 }, { opacity: 1, y: 0, rotationX: 0, duration: .55, stagger: .08, ease: "power3.out" }, t0 + .25);
      tl.fromTo(S.line, { scaleX: 0, transformOrigin: "0% 50%" }, { scaleX: 1, duration: .9, ease: "power2.inOut" }, t0 + .4);
      tl.fromTo(S.dots, { scale: 0 }, { scale: 1, duration: .25, stagger: .05, ease: "power3.out" }, t0 + .5);
      tl.fromTo(S.lab, { opacity: 0, y: 10 }, { opacity: 1, y: 0, duration: .4 }, t0 + 1.1);
      const nxt = S.dots[S.cur];
      if (nxt) tl.fromTo(nxt, { boxShadow: "0 0 0 0 var(--accent)" }, { boxShadow: "0 0 0 18px rgba(0,0,0,0)", duration: .9, repeat: 3, ease: "power2.out" }, t0 + 1.2);
      tl.fromTo(S.q, { opacity: 0, y: 16, filter: "blur(8px)" }, { opacity: 1, y: 0, filter: "blur(0px)", duration: .8, ease: "expo.out" }, when(ctx, ln.visual.q_at || {}, t0 + 1.4));
    },
  };


  /* ================= H: v4 (02/10/2026) -- kể chuyện đa dạng, không liệt kê 1-2-3 =================
     Phản hồi người dùng: v3 hay nhưng motif lặp (liệt kê, nền xanh). Bộ cảnh này đi cùng các
     cách kể mới: GIẢI MÃ (bảng ghim manh mối), ĐÚNG/SAI (dấu mộc), HÀNH TRÌNH (đối thoại, gió),
     cùng hai skin mới (sơn mài, trăng thiền) chọn qua biến CSS --lf-skin. */
  const skin = () => (css("--lf-skin") || "").replace(/["'\s]/g, "");

  // ---- Bảng ghim manh mối (GIẢI MÃ): thẻ ghim lên bảng, dây đỏ nối dần, lời giải bật ra ở giữa ----
  const CLUE_SLOTS = [[340, 310], [900, 260], [1480, 320], [470, 660], [1350, 670], [1700, 500]];
  visuals.clues = {
    build(inner, ln) {
      const v = ln.visual, st = el("div", "lf-stage lf-cl"); inner.appendChild(st);
      st.appendChild(el("div", "cl-board"));
      const svg = sv("svg", { class: "cl-strings", viewBox: "0 0 1920 1080" }, st);
      const j = jitter((ln.sentence_id || 1) * 31);
      const cards = (v.cards || []).slice(0, 6).map((c, k) => {
        const [x, y] = CLUE_SLOTS[k];
        const card = el("div", "cl-card" + (c.img ? " photo" : ""));
        Object.assign(card.style, { left: x - 200 + "px", top: y - 105 + "px" });
        card.style.setProperty("--rot", (j() * 9).toFixed(1) + "deg");
        if (c.img) { const ph = el("div", "cl-ph"); ph.style.backgroundImage = `url(${c.img})`; card.appendChild(ph); }
        const tx = el("div", "cl-tx", esc(c.text)); tx.style.fontFamily = HAND; card.appendChild(tx);
        if (c.sub) card.appendChild(el("div", "cl-sub", esc(c.sub)));
        card.appendChild(el("div", "cl-pin"));
        st.appendChild(card);
        return { card, x, y };
      });
      const lines = (v.links || []).map((L) => {
        const A = cards[L.a], B = cards[L.b]; if (!A || !B) return null;
        const mx = (A.x + B.x) / 2, my = (A.y + B.y) / 2 + 40;
        return sv("path", { d: `M${A.x},${A.y - 80} Q${mx},${my} ${B.x},${B.y - 80}`, class: "cl-str" }, svg);
      });
      let ans = null;
      if (v.answer) {
        ans = el("div", "cl-ans"); ans.innerHTML = `<b>${esc(v.answer.text)}</b><span>${esc(v.answer.sub || "")}</span>`; st.appendChild(ans);
        (v.answer.from || []).forEach((k) => { const A = cards[k]; if (A) lines.push(sv("path", { d: `M${A.x},${A.y - 80} L960,470`, class: "cl-str ans" }, svg)); });
      }
      inner._cl = { cards, lines, ans, title: title(st, v.title, 150, 124) };
    },
    enter(tl, inner, ln, ctx) {
      const S = inner._cl, v = ln.visual, t0 = ln.start;
      if (S.title) tl.fromTo(S.title, { opacity: 0 }, { opacity: 1, duration: .5 }, t0 + .1);
      S.cards.forEach((C, k) => {
        const t = when(ctx, (v.cards || [])[k], t0 + .4 + k * 1.2);
        tl.fromTo(C.card, { opacity: 0, y: -60, rotation: "+=14", scale: 1.15 }, { opacity: 1, y: 0, rotation: "-=14", scale: 1, duration: .45, ease: "power3.out" }, t);
        tl.fromTo(C.card.querySelector(".cl-pin"), { scale: 0 }, { scale: 1, duration: .25, ease: "expo.out" }, t + .35);
      });
      S.lines.forEach((p, k) => {
        if (!p) return;
        const L = (v.links || [])[k];
        const len = p.getTotalLength ? p.getTotalLength() : 600;
        tl.set(p, { strokeDasharray: len, strokeDashoffset: len }, 0);
        const t = L ? when(ctx, L, t0 + 2 + k) : when(ctx, v.answer, ctx.until - 2.5) - .4;
        tl.to(p, { strokeDashoffset: 0, duration: .7, ease: twos(.7) }, t);
      });
      if (S.ans) {
        const t = when(ctx, v.answer, ctx.until - 2.5);
        tl.to(S.cards.map((c) => c.card), { opacity: .55, duration: .4 }, t);
        tl.fromTo(S.ans, { opacity: 0, scale: .4, rotation: -8 }, { opacity: 1, scale: 1, rotation: -2, duration: .55, ease: "power3.out" }, t + .2);
      }
    },
  };

  // ---- Dấu mộc ĐÚNG / SAI / CÒN TÙY: niềm tin phổ biến bị "đóng dấu", lý do hiện sau ----
  const STAMP = { dung: ["ĐÚNG", "ok"], sai: ["SAI", "no"], tuy: ["CÒN TÙY", "mid"] };
  visuals.stamp = {
    build(inner, ln) {
      const v = ln.visual, st = el("div", "lf-stage lf-sp"); inner.appendChild(st);
      const card = el("div", "sp-card"); st.appendChild(card);
      card.appendChild(el("div", "sp-k", esc(v.kicker || "NIỀM TIN PHỔ BIẾN")));
      card.appendChild(el("div", "sp-claim", "“" + esc(v.claim || "") + "”"));
      const [txt0, cls] = STAMP[v.verdict] || STAMP.tuy;
      const stamp = el("div", "sp-stamp " + cls, esc(v.label || txt0)); st.appendChild(stamp);   // label: "ĐÁNG SỬA", "LỜI ĐỒN"...
      const note = el("div", "sp-note"); note.innerHTML = esc(v.note || ""); st.appendChild(note);
      inner._sp = { card, stamp, note };
    },
    enter(tl, inner, ln, ctx) {
      const S = inner._sp, v = ln.visual, t0 = ln.start;
      tl.fromTo(S.card, { opacity: 0, y: 40, rotation: -2 }, { opacity: 1, y: 0, rotation: -1, duration: .7, ease: "power3.out" }, t0);
      tl.fromTo(S.card.querySelector(".sp-claim"), { clipPath: "inset(0% 100% 0% 0%)" }, { clipPath: "inset(0% 0% 0% 0%)", duration: 1.2, ease: "power1.inOut" }, t0 + .3);
      const t = when(ctx, v, t0 + 2.2);
      tl.fromTo(S.stamp, { opacity: 0, scale: 2.6, rotation: -24 }, { opacity: 1, scale: 1, rotation: -12, duration: .22, ease: "power4.in" }, t);
      tl.fromTo(S.note, { opacity: 0, y: 20 }, { opacity: 1, y: 0, duration: .6, ease: "power3.out" }, when(ctx, v.note_at || {}, t + .9));
    },
  };

  // ---- Cuộn thư pháp: cuộn mở từ giữa ra, chữ hiện từng dòng, ấn son cuối ----
  visuals.scroll = {
    build(inner, ln) {
      const v = ln.visual, st = el("div", "lf-stage lf-sc"); inner.appendChild(st);
      const roll = el("div", "sc-roll"); st.appendChild(roll);
      // chiều cao cuộn theo số dòng (2 dòng không để trống cả cuộn), canh giữa vùng trên phụ đề
      const H = Math.min(820, 300 + (v.lines || []).length * 70 + (v.source ? 50 : 0));
      Object.assign(roll.style, { height: H + "px", top: Math.max(60, 470 - H / 2) + "px" });
      const paper = el("div", "sc-paper"); roll.appendChild(paper);
      const rodT = el("div", "sc-rod top"), rodB = el("div", "sc-rod bot"); roll.appendChild(rodT); roll.appendChild(rodB);
      const L = (v.lines || []).map((t) => { const d = el("div", "sc-line", esc(t)); paper.appendChild(d); return d; });
      if (v.source) paper.appendChild(el("div", "sc-src", esc(v.source)));
      const seal = el("div", "sc-chop", esc(v.seal || "法")); paper.appendChild(seal);
      inner._sc = { roll, paper, rodT, rodB, L, seal, H };
    },
    enter(tl, inner, ln, ctx) {
      const S = inner._sc, v = ln.visual, t0 = ln.start, span = Math.max(3, ctx.until - t0);
      tl.fromTo(S.paper, { clipPath: "inset(50% 0% 50% 0%)" }, { clipPath: "inset(0% 0% 0% 0%)", duration: 1.3, ease: "power2.inOut" }, t0 - .1);
      tl.fromTo(S.rodT, { y: S.H / 2 - 20 }, { y: 0, duration: 1.3, ease: "power2.inOut" }, t0 - .1);
      tl.fromTo(S.rodB, { y: -(S.H / 2 - 20) }, { y: 0, duration: 1.3, ease: "power2.inOut" }, t0 - .1);
      const each = Math.max(.6, Math.min(2.2, (span - 2.5) / Math.max(1, S.L.length)));
      S.L.forEach((d, k) => tl.fromTo(d, { opacity: 0, y: 14, filter: "blur(6px)" }, { opacity: 1, y: 0, filter: "blur(0px)", duration: .7 },
        when(ctx, (v.steps || [])[k], t0 + 1.2 + k * each)));
      tl.fromTo(S.seal, { opacity: 0, scale: 1.8, rotation: 8 }, { opacity: .95, scale: 1, rotation: 0, duration: .25, ease: "power4.in" }, ctx.until - 1.4);
      tl.fromTo(S.roll, { scale: 1 }, { scale: 1.03, duration: span, ease: "none" }, t0);
    },
  };

  // ---- Đối thoại hai nhân vật (câu chuyện minh hoạ): bong bóng hiện dần, ba chấm "đang nói" trước ----
  function avatar(parent, side, name, sub) {
    const a = el("div", "dl-av " + side);
    const s = sv("svg", { viewBox: "0 0 120 120", class: "dl-face" }, a);
    sv("circle", { cx: 60, cy: 44, r: 24, class: "dl-head" }, s);
    sv("path", { d: "M18,118 C22,84 98,84 102,118 Z", class: "dl-body" }, s);
    a.appendChild(el("b", "", esc(name || ""))); if (sub) a.appendChild(el("span", "", esc(sub)));
    parent.appendChild(a); return a;
  }
  visuals.dialog = {
    build(inner, ln) {
      const v = ln.visual, st = el("div", "lf-stage lf-dl"); inner.appendChild(st);
      const L = avatar(st, "left", (v.left || {}).name, (v.left || {}).sub), R = avatar(st, "right", (v.right || {}).name, (v.right || {}).sub);
      const col = el("div", "dl-col"); st.appendChild(col);
      const bubbles = (v.turns || []).map((t) => {
        const b = el("div", "dl-b " + (t.who === "right" ? "right" : "left"));
        const dots = el("div", "dl-dots"); dots.innerHTML = "<i></i><i></i><i></i>"; b.appendChild(dots);   // el() gán textContent -> hiện nguyên thẻ
        b.appendChild(el("div", "dl-tx", esc(t.text)));
        col.appendChild(b); return b;
      });
      if (v.note) st.appendChild(el("div", "dl-note", esc(v.note)));
      inner._dl = { L, R, bubbles, title: title(st, v.title, 150, 124) };
    },
    enter(tl, inner, ln, ctx) {
      const S = inner._dl, v = ln.visual, t0 = ln.start, turns = v.turns || [];
      if (S.title) tl.fromTo(S.title, { opacity: 0 }, { opacity: 1, duration: .5 }, t0 + .1);
      tl.fromTo([S.L, S.R], { opacity: 0, y: 40 }, { opacity: 1, y: 0, duration: .6, stagger: .15, ease: "power3.out" }, t0);
      const ROW = 150;
      S.bubbles.forEach((b, k) => {
        const t = when(ctx, turns[k], t0 + .8 + k * 2.5);
        const av = turns[k].who === "right" ? S.R : S.L;
        tl.set(b, { y: k * ROW }, 0);
        tl.fromTo(b, { opacity: 0, scale: .6 }, { opacity: 1, scale: 1, duration: .3, ease: "power3.out" }, t - .5);
        tl.fromTo(b.querySelector(".dl-dots"), { opacity: 1 }, { opacity: 0, duration: .15 }, t - .05);
        tl.fromTo(b.querySelector(".dl-tx"), { opacity: 0 }, { opacity: 1, duration: .3 }, t);
        tl.fromTo(av, { scale: 1 }, { scale: 1.08, duration: .25, yoyo: true, repeat: 1, ease: "sine.inOut" }, t);
        if (k >= 3) {   // giữ tối đa 3 bong bóng: cả cột trượt lên
          tl.to(S.bubbles.slice(0, k + 1), { y: `-=${ROW}`, duration: .45, ease: "power2.inOut" }, t - .55);
          tl.to(S.bubbles[k - 3], { opacity: 0, duration: .3 }, t - .55);
        }
      });
    },
  };

  // ---- Tám ngọn gió: lá bay theo từng cơn gió, cặp chữ đối nhau sáng lên quanh ngọn đèn đứng yên ----
  visuals.wind = {
    build(inner, ln) {
      const v = ln.visual, st = el("div", "lf-stage lf-wd"); inner.appendChild(st);
      const svg = sv("svg", { class: "wd-svg", viewBox: "0 0 1920 1080" }, st);
      const r = HF.rng(HF.hashSeed("wind|" + ln.sentence_id));
      const leaves = [];
      for (let k = 0; k < 46; k++) {
        const g = sv("g", { transform: `translate(${(r() * 2200 - 140).toFixed(0)},${(120 + r() * 760).toFixed(0)})` }, svg), inG = sv("g", {}, g);
        sv("path", { d: "M0,-14 C10,-6 10,6 0,14 C-10,6 -10,-6 0,-14 Z", class: "wd-leaf", transform: `rotate(${(r() * 360).toFixed(0)}) scale(${(.6 + r() * .9).toFixed(2)})` }, inG);
        leaves.push({ g: inG, k });
      }
      const C = { x: 960, y: 500 }, R = 290, pairs = v.pairs || [];
      const ringC = sv("circle", { cx: C.x, cy: C.y, r: R, class: "wd-ring" }, svg);
      const lamp = sv("g", { class: "wd-lamp", transform: `translate(${C.x},${C.y}) scale(1.7) translate(${-C.x},${-C.y})` }, svg);
      sv("path", { d: `M${C.x - 46},${C.y + 40} Q${C.x},${C.y + 74} ${C.x + 46},${C.y + 40} Z`, class: "wd-bowl" }, lamp);
      const flame = sv("path", { d: `M${C.x},${C.y - 40} C${C.x + 18},${C.y - 6} ${C.x + 14},${C.y + 30} ${C.x},${C.y + 34} C${C.x - 14},${C.y + 30} ${C.x - 18},${C.y - 6} ${C.x},${C.y - 40} Z`, class: "wd-flame" }, lamp);
      const halo = sv("circle", { cx: C.x, cy: C.y, r: 90, class: "wd-halo" }, svg);
      const words = [];
      pairs.forEach((p, k) => {
        [0, 1].forEach((s) => {
          const A = (k / pairs.length) * Math.PI + s * Math.PI - Math.PI / 2 + (pairs.length > 2 ? 0 : 0);
          const x = C.x + Math.cos(A) * (R + 170), y = C.y + Math.sin(A) * (R + 10) + 14;   // elip dẹt: chữ không chạm mép trên/phụ đề
          const t = sv("text", { x, y, class: "wd-w" + (s ? " neg" : "") }, svg); t.textContent = p[s]; words.push({ t, k });
        });
      });
      inner._wd = { leaves, ringC, flame, halo, words, title: title(st, v.title, 150, 124) };
    },
    enter(tl, inner, ln, ctx) {
      const S = inner._wd, v = ln.visual, t0 = ln.start, span = Math.max(3, ctx.until - t0);
      if (S.title) tl.fromTo(S.title, { opacity: 0 }, { opacity: 1, duration: .5 }, t0 + .1);
      tl.fromTo(S.ringC, { opacity: 0, scale: .8, svgOrigin: "960 500" }, { opacity: 1, scale: 1, svgOrigin: "960 500", duration: 1, ease: "power3.out" }, t0);
      tl.fromTo(S.halo, { opacity: .15, scale: .9, svgOrigin: "960 500" }, { opacity: .35, scale: 1.08, svgOrigin: "960 500", duration: 2.2, yoyo: true, repeat: Math.floor(span / 2.2), ease: "sine.inOut" }, t0);
      // lá trôi nhẹ suốt cảnh
      S.leaves.forEach((L, i) => tl.fromTo(L.g, { x: 0, y: 0, rotation: 0 }, { x: 160 + (i % 7) * 40, y: (i % 2 ? -1 : 1) * (30 + (i % 5) * 12), rotation: 90 + (i % 5) * 40,
        svgOrigin: "0 0", duration: span, ease: "none" }, t0));
      (v.steps || []).forEach((stp, j) => {
        const t = when(ctx, stp, t0 + 1.4 + j * 2.4);
        // cơn gió: lá vụt qua, ngọn lửa nghiêng rồi đứng lại
        S.leaves.forEach((L, i) => { if (i % 3 === j % 3) tl.to(L.g, { x: "+=520", y: "-=60", rotation: "+=220", svgOrigin: "0 0", duration: 1.1, ease: "power2.out" }, t - .3 + (i % 5) * .04); });
        tl.to(S.flame, { skewX: -14, svgOrigin: "960 534", duration: .35, yoyo: true, repeat: 1, ease: "sine.inOut" }, t - .2);
        S.words.filter((w) => w.k === stp.pair).forEach((w, s) => {
          tl.fromTo(w.t, { opacity: 0, x: -120, filter: "blur(8px)" }, { opacity: 1, x: 0, filter: "blur(0px)", duration: .6, ease: "power3.out" }, t + s * .45);
        });
      });
    },
  };

  // ---- La bàn bát trạch: 8 hướng + quái, tô nhóm Đông tứ / Tây tứ, đánh dấu cung phi ----
  const BAGUA = [["Bắc", "Khảm", "dong"], ["Đông Bắc", "Cấn", "tay"], ["Đông", "Chấn", "dong"], ["Đông Nam", "Tốn", "dong"],
                 ["Nam", "Ly", "dong"], ["Tây Nam", "Khôn", "tay"], ["Tây", "Đoài", "tay"], ["Tây Bắc", "Càn", "tay"]];
  const STAR_GOOD = new Set(["Sinh Khí", "Thiên Y", "Diên Niên", "Phục Vị"]);
  visuals.bagua = {
    build(inner, ln) {
      const v = ln.visual, st = el("div", "lf-stage lf-bg8"); inner.appendChild(st);
      const svg = sv("svg", { class: "bg8-svg", viewBox: "0 0 1920 1080" }, st);
      const C = { x: 700, y: 490 }, R1 = 150, R2 = 360;
      const secs = BAGUA.map(([dir, gua, grp], k) => {
        const a0 = (k - .5) * Math.PI / 4 - Math.PI / 2, a1 = (k + .5) * Math.PI / 4 - Math.PI / 2;
        const p = (r, a) => `${(C.x + Math.cos(a) * r).toFixed(1)},${(C.y + Math.sin(a) * r).toFixed(1)}`;
        const path = sv("path", { d: `M${p(R1, a0)} L${p(R2, a0)} L${p(R2, a1)} L${p(R1, a1)} Z`, class: "bg8-sec " + grp }, svg);
        const am = k * Math.PI / 4 - Math.PI / 2;
        const g1 = sv("text", { x: C.x + Math.cos(am) * 255, y: C.y + Math.sin(am) * 255 + 4, class: "bg8-gua" }, svg); g1.textContent = gua;
        const d1 = sv("text", { x: C.x + Math.cos(am) * 412, y: C.y + Math.sin(am) * 412 + 10, class: "bg8-dir" }, svg); d1.textContent = dir;
        // sao du niên của hướng này (theo cung người xem): tên + tốt/xấu, hiện ở bước "stars"
        let star = null;
        const sname = (v.stars || {})[dir];
        if (sname) { star = sv("text", { x: C.x + Math.cos(am) * 255, y: C.y + Math.sin(am) * 255 + 38, class: "bg8-star " + (STAR_GOOD.has(sname) ? "good" : "bad") }, svg); star.textContent = sname; }
        return { path, grp, gua, am, dir, star };
      });
      sv("circle", { cx: C.x, cy: C.y, r: R1, class: "bg8-core" }, svg);
      const ctext = sv("text", { x: C.x, y: C.y + 12, class: "bg8-ct" }, svg); ctext.textContent = v.center || "NHÀ";
      const legend = el("div", "bg8-leg"); st.appendChild(legend);
      const items = ["dong", "tay"].map((g) => {
        const it = el("div", "bg8-it " + g); const names = BAGUA.filter((b) => b[2] === g);
        it.innerHTML = `<b>${g === "dong" ? "ĐÔNG TỨ TRẠCH" : "TÂY TỨ TRẠCH"}</b><span>${names.map((b) => b[0]).join(" · ")}</span><em>${names.map((b) => b[1]).join(" · ")}</em>`;
        legend.appendChild(it); return it;
      });
      let marker = null;
      if (v.marker) {
        const s = secs.find((x) => x.gua === v.marker.cung);
        if (s) { marker = sv("g", { class: "bg8-mk" }, svg);
          const mx = C.x + Math.cos(s.am) * 255, my = C.y + Math.sin(s.am) * 255;
          sv("circle", { cx: mx, cy: my, r: 58, class: "bg8-mkc" }, marker);
          const lbl = el("div", "bg8-mkl"); lbl.innerHTML = `<b>${esc(v.marker.label || "")}</b><span>CUNG ${esc(v.marker.cung.toUpperCase())}</span>`; st.appendChild(lbl);
          marker._lbl = lbl; }
      }
      inner._bg = { secs, items, marker, svg, title: title(st, v.title, 150, 124) };
    },
    enter(tl, inner, ln, ctx) {
      const S = inner._bg, v = ln.visual, t0 = ln.start;
      if (S.title) tl.fromTo(S.title, { opacity: 0 }, { opacity: 1, duration: .5 }, t0 + .1);
      tl.fromTo(S.svg, { rotation: -60, opacity: 0, transformOrigin: "36.5% 45.4%" }, { rotation: 0, opacity: 1, duration: 1.4, ease: "expo.out" }, t0 - .2);
      (v.steps || []).forEach((stp, j) => {
        const t = when(ctx, stp, t0 + 1.5 + j * 2);
        if (stp.show === "dong" || stp.show === "tay") {
          tl.to(S.secs.filter((s) => s.grp === stp.show).map((s) => s.path), { fillOpacity: .55, duration: .5, stagger: .12 }, t);
          tl.to(S.secs.filter((s) => s.grp !== stp.show).map((s) => s.path), { fillOpacity: .06, duration: .4 }, t);
          tl.fromTo(S.items[stp.show === "dong" ? 0 : 1], { opacity: 0, x: 40 }, { opacity: 1, x: 0, duration: .5 }, t + .2);
        } else if (stp.show === "stars" || stp.show === "good" || stp.show === "bad") {
          const want = (sec) => sec.star && (stp.show === "stars" || (stp.show === "good") === STAR_GOOD.has(sec.star.textContent));
          const on = S.secs.filter(want);
          tl.to(S.secs.map((x) => x.path), { fillOpacity: .08, duration: .3 }, t);
          on.forEach((x, i) => {
            tl.set(x.path, { fill: STAR_GOOD.has(x.star.textContent) ? css("--bg8-dong") : "#c0392b" }, t + i * .18);
            tl.to(x.path, { fillOpacity: .55, duration: .4 }, t + i * .18);
            tl.fromTo(x.star, { opacity: 0, y: 10 }, { opacity: 1, y: 0, duration: .35 }, t + i * .18);
          });
        } else if (stp.show === "marker" && S.marker) {
          tl.fromTo(S.marker, { opacity: 0, scale: .3, transformOrigin: "50% 50%" }, { opacity: 1, scale: 1, duration: .45, ease: "expo.out" }, t);
          tl.fromTo(S.marker._lbl, { opacity: 0, y: 20 }, { opacity: 1, y: 0, duration: .5 }, t + .3);
        }
      });
    },
  };

  // ---- Mở chương theo skin: cửa sơn mài mở ra (lacquer) / trăng lên qua sương (moon) ----
  const sigBase = signatureChapter;
  signatureChapter = {
    build(inner, ln, i, ctx) {
      const sk = skin();
      if (!["lacquer", "moon", "dongho", "ember"].includes(sk)) return sigBase.build(inner, ln, i, ctx);
      const t = clean((ln.key_parts || []).map((p) => p.t).join(" ") || "");
      const st = el("div", "lf-stage sig sig-" + sk); inner.appendChild(st);
      const S = { st, sk };
      if (sk === "lacquer") {
        S.inside = el("div", "sl-inside"); st.appendChild(S.inside);
        S.L = el("div", "sl-door left"); S.R = el("div", "sl-door right"); st.appendChild(S.L); st.appendChild(S.R);
        [S.L, S.R].forEach((d) => { for (let k = 0; k < 3; k++) d.appendChild(el("div", "sl-stud")); d.appendChild(el("div", "sl-ring")); });
      } else if (sk === "dongho") {
        // bản khắc gỗ ép xuống tờ giấy điệp rồi nhấc lên: tên chương còn lại như vừa in
        S.block = el("div", "sd-block"); st.appendChild(S.block);
        S.flowers = [0, 1, 2, 3].map((k) => { const f = el("div", "sd-flower f" + k); st.appendChild(f); return f; });
      } else if (sk === "ember") {
        // hòn than đỏ rực nguội dần thành ánh trắng; tàn lửa bắn lên
        S.coal = el("div", "se-coal"); st.appendChild(S.coal);
        S.sp = [0, 1, 2, 3, 4, 5, 6, 7].map((k) => { const d = el("div", "se-sp"); d.style.left = (956 + (k - 3.5) * 34) + "px"; st.appendChild(d); return d; });
      } else {
        S.moon = el("div", "sm-moon"); st.appendChild(S.moon);
        S.mist = [0, 1, 2].map((k) => { const m = el("div", "sm-mist m" + k); st.appendChild(m); return m; });
      }
      const cap = el("div", "sig-cap"); cap.appendChild(el("div", "sig-no", "PHẦN " + String(ln.chapter_no).padStart(2, "0"))); cap.appendChild(el("div", "sig-title" + (t.length > 30 ? " long" : ""), esc(t)));
      st.appendChild(cap); S.cap = cap;
      inner._sig2 = S;
    },
    enter(tl, inner, ln, ctx) {
      const S = inner._sig2;
      if (!S) return sigBase.enter(tl, inner, ln, ctx);
      const t0 = ln.start, span = Math.max(1.8, ln.end - t0);
      if (S.sk === "lacquer") {
        tl.fromTo(S.L, { rotationY: 0, transformPerspective: 1800, transformOrigin: "0% 50%" }, { rotationY: -96, duration: 1.6, ease: "power3.inOut" }, t0 + .2);
        tl.fromTo(S.R, { rotationY: 0, transformPerspective: 1800, transformOrigin: "100% 50%" }, { rotationY: 96, duration: 1.6, ease: "power3.inOut" }, t0 + .2);
        tl.fromTo(S.inside, { opacity: .4, scale: 1.1 }, { opacity: 1, scale: 1, duration: 2, ease: "power2.out" }, t0 + .3);
      } else if (S.sk === "dongho") {
        tl.fromTo(S.block, { y: -1100 }, { y: 0, duration: .55, ease: "power3.in" }, t0);
        tl.to(S.block, { y: -1100, duration: .8, ease: "power2.inOut" }, t0 + .75);
        S.flowers.forEach((f, k) => tl.fromTo(f, { scale: 0, rotation: -45 }, { scale: 1, rotation: 0, duration: .5, ease: "power3.out" }, t0 + .9 + k * .1));
      } else if (S.sk === "ember") {
        tl.fromTo(S.coal, { scale: .4, opacity: 0, background: "radial-gradient(circle at 45% 40%, #fff1c9 0%, #ff8a3d 45%, #8a1e0c 100%)" },
          { scale: 1, opacity: 1, duration: .9, ease: "power2.out" }, t0 - .1);
        tl.to(S.coal, { background: "radial-gradient(circle at 45% 40%, #ffffff 0%, #f6e7d6 45%, #8a6a58 100%)", opacity: .5, duration: Math.min(3, span), ease: "sine.inOut" }, t0 + .9);
        S.sp.forEach((d, k) => tl.fromTo(d, { y: 0, x: 0, opacity: .95 }, { y: -320 - (k % 3) * 90, x: (k - 3.5) * 22, opacity: 0, duration: 1.6, ease: "power2.out" }, t0 + .2 + k * .06));
      } else {
        tl.fromTo(S.moon, { y: 260, opacity: 0 }, { y: 0, opacity: 1, duration: 2.2, ease: "power2.out" }, t0 - .2);
        // trăng nền của skin tạm lặn khi trăng mở chương mọc (không để hai mặt trăng cùng lúc)
        if (document.getElementById("moon")) { tl.to("#moon", { opacity: 0, duration: .4 }, t0 - .3); tl.to("#moon", { opacity: .55, duration: 1.2 }, ln.end + 1.6); }
        S.mist.forEach((m, k) => tl.fromTo(m, { x: k % 2 ? 200 : -200, opacity: 0 }, { x: k % 2 ? -160 : 160, opacity: .8, duration: span + 1.5, ease: "none" }, t0 - .3));
      }
      tl.fromTo(S.cap.querySelector(".sig-no"), { opacity: 0, letterSpacing: "0.8em" }, { opacity: 1, letterSpacing: "0.32em", duration: .9, ease: "power3.out" }, t0 + .7);
      tl.fromTo(S.cap.querySelector(".sig-title"), { opacity: 0, y: 26, filter: "blur(10px)" }, { opacity: 1, y: 0, filter: "blur(0px)", duration: 1.0, ease: "expo.out" }, t0 + .9);
    },
  };

  /* ---------- studio: thiết bị Shorts Studio (hyperframes_short/studio/devices) trong video dài (15/10/2026) ----------
     Cần skin nạp core.js + devices (studio_long). Spec = {type:"studio", device, ...trường của thiết bị}.
     Mốc: {"at": số câu, "word": "từ", "offset": giây} (bridge đổi số câu sang trong chương như mọi sơ đồ)
     hoặc {..., "at": số câu} ngay trong mục (số nguyên trần = số câu như list/years; Short đọc số trần là giây, không qua đây),
     hoặc chuỗi "@từ" = lúc giọng đọc tới từ đó trong CHÍNH câu gắn thiết bị. Thiết bị vẽ ở khổ ngang (cssW). */
  function hfsResolve(node, ctx, ln) {
    if (Array.isArray(node)) return node.map((x) => hfsResolve(x, ctx, ln));
    if (typeof node === "string" && node.length > 1 && node[0] === "@") {
      const key = node.slice(1).toLowerCase(), w = (ln.words || []).find((x) => clean(x.w).toLowerCase().includes(key));
      return w ? w.t : ln.start + .3; }
    if (node && typeof node === "object") {
      const ks = Object.keys(node);
      if (typeof node.at === "number" && ks.every((k) => k === "at" || k === "word" || k === "offset")) return when(ctx, node, ln.start + .3);
      const o = {}; ks.forEach((k) => { o[k] = hfsResolve(node[k], ctx, ln); });
      if (Number.isInteger(node.at)) o.at = when(ctx, { at: node.at, word: node.word, offset: node.offset }, ln.start + .3);
      return o;
    }
    return node;
  }
  visuals.studio = {
    build(inner, ln, i, ctx) {
      const H = window.HFS;
      if (!H) { console.error("HFS: skin chưa nạp studio core (dùng style studio_long)"); return; }
      const TH = window.HFS_THEME || {};
      const C = H.long({ motion: TH.motion, lines: ctx.LINES, engine: "long" });
      const spec = hfsResolve(ln.visual, ctx, ln), def = H.DEV[spec.device];
      // Trích dẫn không ghi text -> chính câu đang đọc, từng chữ sáng đúng lúc giọng đọc tới (karaoke theo mốc TTS thật).
      if (spec.device === "quote" && !spec.text && (ln.words || []).length) {
        spec.text = ln.words.map((w) => clean(w.w)).join(" ");
        spec.wordTimes = ln.words.map((w) => w.t);
      }
      if (!def) { console.error("HFS: thiết bị lạ", spec.device); return; }
      const st = el("div", "hfs-stage"); st.dataset.device = spec.device; inner.appendChild(st);
      inner._hfs = { C, def, spec, h: def.build(C, spec, st, i) || {} };
    },
    enter(tl, inner, ln, ctx) {
      const X = inner._hfs; if (!X) return;
      X.C.tl = tl; X.C.dur = ctx.until || ln.end;     // hiệu ứng chạy dài (mưa trong chữ) dừng ở cuối khoảng của sơ đồ
      if (X.def.enter) X.def.enter(X.C, X.h, ln.start, X.spec);
    },
  };

  /* ================= MOTION PRESET (ticket #52) =================
     Ảnh tĩnh: plan ghi media.preset hoặc media.shots[{at, preset, focus?}].
     Không có các khoá này thì motion() của bố cục trả false / gọi motion cũ
     (Ken Burns của engine hoặc parallax của layouts.depth) — video cũ không đổi.
     Biên độ: |xPercent| và |yPercent| <= (scale-1)*50, scale trong [1, 1.22].
     Hai đầu an toàn thì đoạn nối cũng an toàn (tập lồi). Không Math.random, không Date.
     Thời lượng: tween dài min(shot, max_s) rồi giữ; shot ngắn hơn min_s thì giảm biên độ. */
  /* MOTION_PURE_START */
  function motionClamp(v, a, b) { return Math.max(a, Math.min(b, v)); }
  function motionBudget(scale) { return Math.max(0, (scale - 1) * 50); }
  function targetPose(s0, s1, pan, focus, k) {
    k = k == null ? 1 : k;
    const scale = motionClamp(s0 + (s1 - s0) * k, 1, 1.22);
    const budget = motionBudget(scale);
    const p = motionClamp(pan || 0, 0, 1) * k;
    let xp = 0, yp = 0;
    if (focus && focus.length === 4) {
      const cx = focus[0] + focus[2] / 2, cy = focus[1] + focus[3] / 2;
      xp = motionClamp(-(cx - 0.5) * 2 * budget * p, -budget, budget);
      yp = motionClamp(-(cy - 0.5) * 2 * budget * p, -budget, budget);
    }
    return { scale: scale, xPercent: xp, yPercent: yp };
  }
  function objectPositionFor(iw, ih, cw, ch, fx, fy) {
    if (!(iw > 0 && ih > 0 && cw > 0 && ch > 0)) return null;
    const ia = iw / ih, ca = cw / ch;
    let px = 50, py = 50;
    if (ia > ca + 1e-4) {
      const visW = ca / ia;
      const visX = motionClamp(fx - visW / 2, 0, 1 - visW);
      px = (visX / (1 - visW)) * 100;
    } else if (ca > ia + 1e-4) {
      const visH = ia / ca;
      const visY = motionClamp(fy - visH / 2, 0, 1 - visH);
      py = (visY / (1 - visH)) * 100;
    }
    return px.toFixed(2) + "% " + py.toFixed(2) + "%";
  }
  function focusPointInClip(iw, ih, cw, ch, fx, fy) {
    const ia = iw / ih, ca = cw / ch;
    let x = fx, y = fy;
    if (ia > ca + 1e-4) {
      const visW = ca / ia;
      const visX = motionClamp(fx - visW / 2, 0, 1 - visW);
      x = (fx - visX) / visW;
    } else if (ca > ia + 1e-4) {
      const visH = ia / ca;
      const visY = motionClamp(fy - visH / 2, 0, 1 - visH);
      y = (fy - visY) / visH;
    }
    return { x: motionClamp(x, 0.08, 0.92), y: motionClamp(y, 0.08, 0.92) };
  }
  /* MOTION_PURE_END */
  const MOTION = {
    slow_zoom:   { min: 4,   max: 18, s0: 1.00, s1: 1.08, pan: 0.35 },
    pan_focus:   { min: 3.5, max: 16, s0: 1.04, s1: 1.12, pan: 1 },
    push_detail: { min: 3,   max: 12, s0: 1.04, s1: 1.18, pan: 1 },
    highlight:   { min: 3,   max: 14, s0: 1.04, s1: 1.06, pan: 0.7 },
    reveal:      { min: 2.8, max: 12, s0: 1.16, s1: 1.06, pan: 0.15 },
    parallax:    { min: 4,   max: 18, s0: 1.06, s1: 1.11, pan: 0.4 },
  };
  function motionNum(v, d) { const n = Number(v); return Number.isFinite(n) ? n : d; }
  function motionFocus(f) {
    if (!f || f.length !== 4) return null;
    const n = f.map(Number);
    if (n.some((v) => !Number.isFinite(v))) return null;
    if (n[0] < 0 || n[1] < 0 || n[2] <= 0 || n[3] <= 0) return null;
    if (n[0] > 1 || n[1] > 1 || n[0] + n[2] > 1.02 || n[1] + n[3] > 1.02) return null;
    return n;
  }
  function motionSpec(sh) {
    const b = MOTION[sh.preset] || MOTION.slow_zoom;
    return {
      min: motionNum(sh.min_s, b.min), max: motionNum(sh.max_s, b.max),
      s0: motionClamp(motionNum(sh.scale_from, b.s0), 1, 1.22),
      s1: motionClamp(motionNum(sh.scale_to, b.s1), 1, 1.22),
      pan: motionClamp(motionNum(sh.pan, b.pan), 0, 1),
    };
  }
  function lineStart(at, fallback) {
    const L = LINES_REF[at - 1];
    return L && typeof L.start === "number" ? L.start : fallback;
  }
  function resolveShots(ln, mEnd) {
    const m = ln.media || {};
    const raw = Array.isArray(m.shots) && m.shots.length
      ? m.shots
      : (m.preset ? [{ at: ln.sentence_id, preset: m.preset, focus: m.focus }] : []);
    const shots = [];
    raw.forEach((s) => {
      if (!s || !MOTION[s.preset]) return;
      let t = lineStart(Number(s.at) || ln.sentence_id, ln.start);
      t = Math.max(ln.start, Math.min(mEnd - 0.3, t));
      shots.push({
        t: t, preset: s.preset,
        focus: motionFocus(s.focus) || motionFocus(m.focus),
        scale_from: s.scale_from, scale_to: s.scale_to, pan: s.pan, min_s: s.min_s, max_s: s.max_s,
      });
    });
    shots.sort((a, b) => a.t - b.t);
    const out = [];
    shots.forEach((s) => { if (!out.length || s.t - out[out.length - 1].t >= 0.35) out.push(s); });
    if (out.length) out[0].t = ln.start;
    return out;
  }
  function presetNames(ln) {
    const m = ln.media || {};
    if (Array.isArray(m.shots) && m.shots.length) return m.shots.map((s) => s && s.preset).filter(Boolean);
    return m.preset ? [m.preset] : [];
  }
  function usePreset(ln, layoutName) {
    const names = presetNames(ln);
    if (!names.length) return false;
    if (names.length === 1 && names[0] === "parallax" && layoutName === "depth") return false;
    return true;
  }
  function clipBox(clip) {
    const cs = getComputedStyle(clip);
    const w = parseFloat(cs.width) || 1920, h = parseFloat(cs.height) || 1080;
    const left = cs.left === "auto" ? 0 : (parseFloat(cs.left) || 0);
    const top = cs.top === "auto" ? 0 : (parseFloat(cs.top) || 0);
    return { w: w, h: h, left: left, top: top };
  }
  function placeOver(clip, className) {
    const box = clipBox(clip);
    const wrap = el("div", className);
    Object.assign(wrap.style, {
      left: box.left + "px", top: box.top + "px", width: box.w + "px", height: box.h + "px", opacity: "0",
    });
    clip.parentNode.insertBefore(wrap, clip.nextSibling);
    return { wrap: wrap, box: box };
  }
  function highlightShot(tl, clip, ln, sh, t0, t1) {
    const focus = sh.focus;
    if (!focus) return;
    const placed = placeOver(clip, "lf-motion-dim");
    const ring = el("div", "lf-motion-ring");
    const iw = ln.media && ln.media.w, ih = ln.media && ln.media.h;
    const pt = (iw && ih) ? focusPointInClip(iw, ih, placed.box.w, placed.box.h, focus[0] + focus[2] / 2, focus[1] + focus[3] / 2)
      : { x: motionClamp(focus[0] + focus[2] / 2, 0.08, 0.92), y: motionClamp(focus[1] + focus[3] / 2, 0.08, 0.92) };
    const d = Math.max(focus[2] * placed.box.w, focus[3] * placed.box.h, Math.min(placed.box.w, placed.box.h) * 0.22);
    Object.assign(ring.style, {
      left: (pt.x * placed.box.w - d / 2) + "px", top: (pt.y * placed.box.h - d / 2) + "px",
      width: d + "px", height: d + "px",
    });
    placed.wrap.appendChild(ring);
    const fade = Math.min(0.45, Math.max(0.2, (t1 - t0) * 0.28));
    tl.set(placed.wrap, { opacity: 0 }, 0);
    tl.to(placed.wrap, { opacity: 1, duration: fade, ease: "sine.out" }, t0);
    tl.to(placed.wrap, { opacity: 0, duration: fade, ease: "sine.in" }, Math.max(t0 + fade, t1 - fade));
  }
  function revealVignette(tl, clip, t0, move) {
    const placed = placeOver(clip, "lf-motion-vig");
    tl.set(placed.wrap, { opacity: 0 }, 0);
    tl.fromTo(placed.wrap, { opacity: 0.78 }, { opacity: 0, duration: move, ease: "sine.inOut", immediateRender: false }, t0);
  }
  function parallaxSegment(tl, clip, t0, t1, dir, first) {
    const d = Math.max(0.35, t1 - t0);
    const drift = motionClamp(-1.7 * dir, -motionBudget(1.11), motionBudget(1.11));
    const pose = { scale: 1.11, xPercent: drift, yPercent: 0, duration: d, ease: first ? "none" : "sine.inOut" };
    if (first) tl.fromTo(clip, { scale: 1.06, xPercent: 0, yPercent: 0 }, pose, t0);
    else tl.to(clip, pose, t0);
    const fg = clip.dataset.fg ? document.getElementById(clip.dataset.fg) : null;
    if (!fg) return;
    gsap.set(fg, { transformOrigin: "50% 50%" });
    const d1 = d * 0.72, d2 = d * 0.28;
    const fgTo = { scale: 1.16, xPercent: motionClamp(drift * 2.4, -motionBudget(1.16), motionBudget(1.16)), yPercent: -0.7, duration: d1, ease: "none" };
    if (first) tl.fromTo(fg, { scale: 1.07, xPercent: 0, yPercent: 0 }, fgTo, t0);
    else tl.to(fg, fgTo, t0);
    tl.to(fg, { scale: 1, xPercent: 0, yPercent: 0, duration: d2, ease: "sine.inOut" }, t0 + d1);
  }
  function runPreset(tl, clip, ln, mEnd) {
    const shots = resolveShots(ln, mEnd);
    if (!shots.length) return false;
    if (shots.length === 1 && shots[0].preset === "parallax" && layouts.depth._parallax) {
      return layouts.depth._parallax(tl, clip, ln, mEnd) !== false;
    }
    gsap.set(clip, { transformOrigin: "50% 50%" });
    const m = ln.media || {};
    const anchor = shots.find((s) => s.focus);
    if (anchor && m.w && m.h) {
      const box = clipBox(clip);
      const pos = objectPositionFor(m.w, m.h, box.w, box.h, anchor.focus[0] + anchor.focus[2] / 2, anchor.focus[1] + anchor.focus[3] / 2);
      if (pos) clip.style.objectPosition = pos;
    }
    const dir = ln.sentence_id % 2 ? 1 : -1;
    shots.forEach((sh, i) => {
      const t1 = shots[i + 1] ? shots[i + 1].t : mEnd;
      const dur = Math.max(ln.word_cut ? .001 : .35, t1 - sh.t);
      if (sh.preset === "parallax") {
        parallaxSegment(tl, clip, sh.t, sh.t + Math.min(dur, 18), dir, i === 0);
        return;
      }
      const spec = motionSpec(sh);
      const move = Math.min(dur, spec.max);
      const k = dur < spec.min ? dur / spec.min : 1;
      const end = targetPose(spec.s0, spec.s1, spec.pan, sh.focus, k);
      const fg = clip.dataset.fg ? document.getElementById(clip.dataset.fg) : null;
      if (fg) gsap.set(fg, { transformOrigin: "50% 50%" });
      // Lớp chủ thể đi cùng máy quay khi preset không phải parallax, kẻo hai lớp tách.
      if (i === 0) {
        const start = targetPose(spec.s0, spec.s0, spec.pan, sh.focus, 1);
        tl.fromTo(clip, start, { ...end, duration: move, ease: "sine.inOut" }, sh.t);
        if (fg) tl.fromTo(fg, start, { ...end, duration: move, ease: "sine.inOut" }, sh.t);
      } else {
        tl.to(clip, { ...end, duration: move, ease: "sine.inOut" }, sh.t);
        if (fg) tl.to(fg, { ...end, duration: move, ease: "sine.inOut" }, sh.t);
      }
      if (sh.preset === "reveal" && i === 0) revealVignette(tl, clip, sh.t, move);
      if (sh.preset === "highlight") highlightShot(tl, clip, ln, sh, sh.t, t1);
    });
    return true;
  }
  /* ===== 024: Ảnh điện ảnh (cine still + 2.5D depth + FX + grade + transition_in) ===== */
  function gradeFilterOf(grade, eff) {
    if (grade === "warm") {
      return `sepia(${(0.18 * eff).toFixed(2)}) saturate(${(1 + 0.18 * eff).toFixed(2)}) contrast(${(1 + 0.05 * eff).toFixed(2)})`;
    }
    if (grade === "cold") {
      return `saturate(${(1 - 0.14 * eff).toFixed(2)}) contrast(${(1 + 0.07 * eff).toFixed(2)}) hue-rotate(${Math.round(-8 * eff)}deg)`;
    }
    if (grade === "night") {
      return `brightness(${(1 - 0.18 * eff).toFixed(2)}) contrast(${(1 + 0.12 * eff).toFixed(2)}) saturate(${(1 - 0.20 * eff).toFixed(2)})`;
    }
    if (grade === "dawn") {
      return `saturate(${(1 + 0.14 * eff).toFixed(2)}) contrast(${(1 + 0.06 * eff).toFixed(2)}) brightness(${(1 + 0.03 * eff).toFixed(2)})`;
    }
    return "";
  }

  function buildCineFx(tl, fxName, t0, dur, eff, seedStr, box, midWrap, cineWrap) {
    const r = HF.rng(HF.hashSeed("cinefx|" + fxName + "|" + seedStr));
    const hostMid = midWrap || cineWrap;
    if (fxName === "fog") {
      const mLayer = el("div", "lf-cine-fx lf-cine-fx-fog");
      const fLayer = el("div", "lf-cine-fx lf-cine-fx-fog");
      hostMid.appendChild(mLayer);
      cineWrap.appendChild(fLayer);
      for (let k = 0; k < 4; k++) {
        const b = el("div", "fog-bank");
        const h = 300 + r() * 180, top = (34 + k * 14 + r() * 6).toFixed(1) + "%";
        const op = (0.38 + (k % 2) * 0.16) * eff;
        Object.assign(b.style, { top: top, height: h.toFixed(0) + "px", opacity: op.toFixed(3) });
        (k < 2 ? mLayer : fLayer).appendChild(b);
        const dir = k % 2 ? 1 : -1, spanX = 9 + r() * 8;
        tl.fromTo(b, { xPercent: -spanX * dir, scaleY: 0.94 },
          { xPercent: spanX * dir, scaleY: 1.08, duration: dur, ease: "sine.inOut" }, t0);
      }
      return;
    }
    if (fxName === "mist_drift") {
      const mLayer = el("div", "lf-cine-fx lf-cine-fx-mist_drift");
      const fLayer = el("div", "lf-cine-fx lf-cine-fx-mist_drift");
      hostMid.appendChild(mLayer);
      cineWrap.appendChild(fLayer);
      for (let k = 0; k < 4; k++) {
        const rb = el("div", "mist-ribbon");
        const h = 150 + r() * 120, top = (18 + k * 18 + r() * 7).toFixed(1) + "%";
        const op = (0.34 + (k % 2) * 0.18) * eff;
        Object.assign(rb.style, { top: top, height: h.toFixed(0) + "px", opacity: op.toFixed(3) });
        (k < 2 ? mLayer : fLayer).appendChild(rb);
        const dir = k % 2 ? -1 : 1, drift = 12 + r() * 10;
        tl.fromTo(rb, { xPercent: -drift * dir },
          { xPercent: drift * dir, duration: dur, ease: "none" }, t0);
      }
      return;
    }
    if (fxName === "god_rays") {
      const mLayer = el("div", "lf-cine-fx lf-cine-fx-god_rays");
      const fLayer = el("div", "lf-cine-fx lf-cine-fx-god_rays");
      hostMid.appendChild(mLayer);
      cineWrap.appendChild(fLayer);
      for (let k = 0; k < 5; k++) {
        const beam = el("div", "ray-beam");
        const left = (12 + k * 16 + r() * 6).toFixed(1) + "%";
        const w = 180 + r() * 140;
        const ang0 = -24 + k * 2.5 + r() * 2;
        const op0 = (0.28 + (k % 2) * 0.16) * eff;
        Object.assign(beam.style, { left: left, width: w.toFixed(0) + "px", opacity: op0.toFixed(3) });
        (k < 2 ? mLayer : fLayer).appendChild(beam);
        tl.fromTo(beam, { rotation: ang0, opacity: op0 * 0.72, scaleX: 0.92 },
          { rotation: ang0 + 4.5, opacity: Math.min(0.95, op0 * 1.18), scaleX: 1.08, duration: dur, ease: "sine.inOut" }, t0);
      }
      return;
    }
    if (fxName === "dust") {
      const layer = el("div", "lf-cine-fx lf-cine-fx-dust");
      cineWrap.appendChild(layer);
      const parts = [];
      for (let k = 0; k < 28; k++) {
        const p = el("i", "dust-mote");
        const sz = 4 + r() * 9;
        p.style.width = p.style.height = sz.toFixed(1) + "px";
        layer.appendChild(p);
        parts.push({
          p: p, x0: r() * box.w, y0: r() * box.h,
          rise: 55 + r() * 95, sway: 18 + r() * 34,
          period: Math.max(2.2, dur * (0.65 + r() * 0.55)),
          phase: r(), peak: (0.42 + r() * 0.48) * eff,
        });
      }
      const clock = { t: 0 };
      const place = () => parts.forEach((q) => {
        const f = ((clock.t / q.period) + q.phase) % 1;
        const x = q.x0 + Math.sin(f * Math.PI * 2) * q.sway;
        const y = (q.y0 - f * q.rise + box.h) % box.h;
        q.p.style.transform = `translate(${x.toFixed(1)}px, ${y.toFixed(1)}px)`;
        q.p.style.opacity = (q.peak * (0.38 + 0.62 * Math.sin(f * Math.PI))).toFixed(3);
      });
      place();
      tl.to(clock, { t: dur, duration: dur, ease: "none", onUpdate: place }, t0);
      return;
    }
    if (fxName === "embers") {
      const layer = el("div", "lf-cine-fx lf-cine-fx-embers");
      cineWrap.appendChild(layer);
      const glow = el("div", "ember-glow");
      layer.appendChild(glow);
      tl.fromTo(glow, { opacity: 0.42 * eff }, { opacity: 0.78 * eff, duration: Math.min(1.6, dur * 0.5), yoyo: true, repeat: 1, ease: "sine.inOut" }, t0);
      const parts = [];
      for (let k = 0; k < 24; k++) {
        const p = el("i", "ember-mote");
        const sz = 4 + r() * 7;
        p.style.width = p.style.height = sz.toFixed(1) + "px";
        layer.appendChild(p);
        parts.push({
          p: p, x0: r() * box.w,
          sway: 24 + r() * 48, period: 2.6 + r() * 2.4,
          phase: r(), peak: (0.55 + r() * 0.42) * eff,
        });
      }
      const clock = { t: 0 };
      const place = () => parts.forEach((q) => {
        const f = ((clock.t / q.period) + q.phase) % 1;
        const x = q.x0 + Math.sin(f * Math.PI * 3) * q.sway;
        const y = box.h + 16 - f * (box.h * 0.88);
        q.p.style.transform = `translate(${x.toFixed(1)}px, ${y.toFixed(1)}px) scale(${(1.1 - f * 0.5).toFixed(2)})`;
        q.p.style.opacity = (q.peak * Math.sin(f * Math.PI)).toFixed(3);
      });
      place();
      tl.to(clock, { t: dur, duration: dur, ease: "none", onUpdate: place }, t0);
      return;
    }
    if (fxName === "rain") {
      const layer = el("div", "lf-cine-fx lf-cine-fx-rain");
      cineWrap.appendChild(layer);
      const drops = [];
      for (let k = 0; k < 34; k++) {
        const d = el("i", "rain-drop");
        const len = 68 + r() * 76;
        d.style.height = len.toFixed(0) + "px";
        layer.appendChild(d);
        drops.push({
          d: d, x0: r() * (box.w + 220) - 60,
          period: 0.42 + r() * 0.28, phase: r(),
          peak: (0.36 + r() * 0.44) * eff,
        });
      }
      const clock = { t: 0 };
      const place = () => drops.forEach((q) => {
        const f = ((clock.t / q.period) + q.phase) % 1;
        const x = q.x0 - f * 180;
        const y = -120 + f * (box.h + 240);
        q.d.style.transform = `translate(${x.toFixed(1)}px, ${y.toFixed(1)}px) rotate(14deg)`;
        q.d.style.opacity = q.peak.toFixed(3);
      });
      place();
      tl.to(clock, { t: dur, duration: dur, ease: "none", onUpdate: place }, t0);
      return;
    }
    if (fxName === "candle_flicker") {
      const layer = el("div", "lf-cine-fx lf-cine-fx-candle_flicker");
      cineWrap.appendChild(layer);
      const glow = el("div", "candle-glow");
      layer.appendChild(glow);
      const clock = { t: 0 };
      const update = () => {
        const wave = 0.58 + 0.22 * Math.sin(clock.t * 7.1) + 0.14 * Math.sin(clock.t * 13.7 + 1.1) + 0.08 * Math.cos(clock.t * 19.3);
        glow.style.opacity = Math.max(0.15, Math.min(0.95, wave * eff)).toFixed(3);
        const s = 1 + 0.024 * Math.sin(clock.t * 5.3);
        glow.style.transform = `scale(${s.toFixed(3)})`;
      };
      update();
      tl.to(clock, { t: dur, duration: dur, ease: "none", onUpdate: update }, t0);
      return;
    }
    if (fxName === "lightning") {
      const layer = el("div", "lf-cine-fx lf-cine-fx-lightning");
      cineWrap.appendChild(layer);
      const flash = el("div", "bolt-flash");
      layer.appendChild(flash);
      const hits = [t0 + dur * 0.22, t0 + dur * 0.66];
      hits.forEach((th) => {
        if (th + 0.35 > t0 + dur) return;
        tl.fromTo(flash, { opacity: 0 }, { opacity: 0.85 * eff, duration: 0.05, ease: "power2.out", immediateRender: false }, th);
        tl.to(flash, { opacity: 0.12 * eff, duration: 0.06, ease: "power1.in" }, th + 0.05);
        tl.to(flash, { opacity: 0.94 * eff, duration: 0.05, ease: "power2.out" }, th + 0.11);
        tl.to(flash, { opacity: 0, duration: 0.24, ease: "power2.out" }, th + 0.16);
      });
      return;
    }
    if (fxName === "petals") {
      const layer = el("div", "lf-cine-fx lf-cine-fx-petals");
      cineWrap.appendChild(layer);
      const parts = [];
      for (let k = 0; k < 18; k++) {
        const p = el("i", "petal-bit");
        const sz = 12 + r() * 11;
        p.style.width = sz.toFixed(1) + "px";
        p.style.height = (sz * 0.64).toFixed(1) + "px";
        layer.appendChild(p);
        parts.push({
          p: p, x0: r() * box.w,
          driftX: 90 + r() * 140, sway: 28 + r() * 44,
          spin: 160 + r() * 220, period: 3.6 + r() * 2.8,
          phase: r(), peak: (0.52 + r() * 0.38) * eff,
        });
      }
      const clock = { t: 0 };
      const place = () => parts.forEach((q) => {
        const f = ((clock.t / q.period) + q.phase) % 1;
        const x = (q.x0 + f * q.driftX + Math.sin(f * Math.PI * 3) * q.sway) % box.w;
        const y = -30 + f * (box.h + 60);
        q.p.style.transform = `translate(${x.toFixed(1)}px, ${y.toFixed(1)}px) rotate(${(f * q.spin).toFixed(0)}deg)`;
        q.p.style.opacity = (q.peak * Math.sin(f * Math.PI)).toFixed(3);
      });
      place();
      tl.to(clock, { t: dur, duration: dur, ease: "none", onUpdate: place }, t0);
      return;
    }
    if (fxName === "snow_ash") {
      const layer = el("div", "lf-cine-fx lf-cine-fx-snow_ash");
      cineWrap.appendChild(layer);
      const parts = [];
      for (let k = 0; k < 28; k++) {
        const p = el("i", "ash-flake");
        const sz = 4 + r() * 8;
        p.style.width = p.style.height = sz.toFixed(1) + "px";
        layer.appendChild(p);
        parts.push({
          p: p, x0: r() * box.w,
          sway: 22 + r() * 38, period: 3.2 + r() * 2.6,
          phase: r(), peak: (0.45 + r() * 0.45) * eff,
        });
      }
      const clock = { t: 0 };
      const place = () => parts.forEach((q) => {
        const f = ((clock.t / q.period) + q.phase) % 1;
        const x = (q.x0 + Math.sin(f * Math.PI * 2.5) * q.sway + box.w) % box.w;
        const y = -20 + f * (box.h + 40);
        q.p.style.transform = `translate(${x.toFixed(1)}px, ${y.toFixed(1)}px)`;
        q.p.style.opacity = (q.peak * (0.35 + 0.65 * Math.sin(f * Math.PI))).toFixed(3);
      });
      place();
      tl.to(clock, { t: dur, duration: dur, ease: "none", onUpdate: place }, t0);
    }
  }

  function nextLineAfterHold(ln) {
    const sid = ln.sentence_id;
    let idx = LINES_REF.findIndex ? LINES_REF.findIndex((l) => l.sentence_id === sid) : -1;
    let lastIdx = idx >= 0 ? idx : sid - 1;
    while (lastIdx + 1 < LINES_REF.length && LINES_REF[lastIdx + 1] && LINES_REF[lastIdx + 1].media_cont === sid) {
      lastIdx++;
    }
    return LINES_REF[lastIdx + 1] || null;
  }

  function runCine(tl, clip, ln, mEnd) {
    const c = (ln.media && ln.media.cine) || null;
    if (!c) return false;
    const fg = clip.dataset.fg ? document.getElementById(clip.dataset.fg) : null;
    const t0 = ln.start, t1 = t0 + cameraSpan(ln, mEnd || ln.end, .8), dur = t1 - t0;
    const kInt = motionClamp(c.intensity != null ? Number(c.intensity) : 0.75, 0, 1);
    const eff = 0.35 + 0.65 * kInt;
    const dir = ln.sentence_id % 2 ? 1 : -1;
    const box = clipBox(clip);

    let midWrap = null;
    if (fg && fg.parentNode) {
      midWrap = el("div", "lf-cine-mid");
      Object.assign(midWrap.style, {
        left: box.left + "px", top: box.top + "px", width: box.w + "px", height: box.h + "px", opacity: "0",
      });
      fg.parentNode.insertBefore(midWrap, fg);
    }
    const anchorEl = fg || clip;
    const cineWrap = el("div", "lf-cine-wrap");
    Object.assign(cineWrap.style, {
      left: box.left + "px", top: box.top + "px", width: box.w + "px", height: box.h + "px", opacity: "0",
    });
    if (anchorEl.parentNode) anchorEl.parentNode.insertBefore(cineWrap, anchorEl.nextSibling);

    const gFilter = gradeFilterOf(c.grade, eff);
    const baseFilter = (clip.style.filter || "").trim();
    const combinedFilter = [baseFilter, gFilter].filter(Boolean).join(" ");
    if (combinedFilter && c.cam !== "rack_focus") {
      clip.style.filter = combinedFilter;
      if (fg) fg.style.filter = combinedFilter;
    }

    if (c.grade) {
      const gEl = el("div", "lf-cine-grade lf-cine-grade-" + c.grade);
      gEl.style.opacity = (0.55 + 0.45 * kInt).toFixed(2);
      cineWrap.appendChild(gEl);
    }
    const vig = el("div", "lf-cine-vig");
    vig.style.opacity = (0.45 + 0.35 * kInt).toFixed(2);
    cineWrap.appendChild(vig);

    const fxList = Array.isArray(c.fx) ? c.fx.slice(0, 3) : [];
    fxList.forEach((fxName, idx) => {
      buildCineFx(tl, fxName, t0, dur, eff, ln.sentence_id + "|" + idx, box, midWrap, cineWrap);
    });

    gsap.set(clip, { transformOrigin: "50% 50%" });
    if (fg) gsap.set(fg, { transformOrigin: "50% 50%" });
    const cam = c.cam || "push_in";
    if (cam === "push_in") {
      tl.fromTo(clip, { scale: 1.02, xPercent: 0, yPercent: 0 },
        { scale: 1.02 + 0.10 * eff, xPercent: 0.4 * dir * eff, yPercent: -0.8 * eff, duration: dur, ease: "sine.inOut" }, t0);
      if (fg) {
        tl.fromTo(fg, { scale: 1.04, xPercent: 0, yPercent: 0 },
          { scale: 1.04 + 0.145 * eff, xPercent: 1.2 * dir * eff, yPercent: -1.6 * eff, duration: dur, ease: "sine.inOut" }, t0);
      }
    } else if (cam === "pull_out") {
      tl.fromTo(clip, { scale: 1.02 + 0.10 * eff, xPercent: 0.4 * dir * eff, yPercent: -0.8 * eff },
        { scale: 1.02, xPercent: 0, yPercent: 0, duration: dur, ease: "sine.inOut" }, t0);
      if (fg) {
        tl.fromTo(fg, { scale: 1.04 + 0.145 * eff, xPercent: 1.2 * dir * eff, yPercent: -1.6 * eff },
          { scale: 1.04, xPercent: 0, yPercent: 0, duration: dur, ease: "sine.inOut" }, t0);
      }
    } else if (cam === "pan_left" || cam === "pan_right") {
      const sgn = cam === "pan_left" ? 1 : -1;
      tl.fromTo(clip, { scale: 1.09, xPercent: 2.2 * sgn * eff, yPercent: 0 },
        { scale: 1.09, xPercent: -2.2 * sgn * eff, yPercent: 0, duration: dur, ease: "sine.inOut" }, t0);
      if (fg) {
        tl.fromTo(fg, { scale: 1.125, xPercent: 3.3 * sgn * eff, yPercent: -0.4 * eff },
          { scale: 1.125, xPercent: -3.3 * sgn * eff, yPercent: -0.4 * eff, duration: dur, ease: "sine.inOut" }, t0);
      }
    } else if (cam === "tilt_up") {
      tl.fromTo(clip, { scale: 1.10, xPercent: 0, yPercent: 2.6 * eff },
        { scale: 1.10, xPercent: 0.4 * dir * eff, yPercent: -2.4 * eff, duration: dur, ease: "sine.inOut" }, t0);
      if (fg) {
        tl.fromTo(fg, { scale: 1.135, xPercent: 0, yPercent: 3.6 * eff },
          { scale: 1.135, xPercent: 1.0 * dir * eff, yPercent: -3.4 * eff, duration: dur, ease: "sine.inOut" }, t0);
      }
    } else if (cam === "rack_focus") {
      const dPull = Math.min(dur, 2.4, Math.max(0.9, dur * 0.45));
      const fExtra = combinedFilter ? " " + combinedFilter : "";
      tl.fromTo(clip, { scale: 1.04, xPercent: 0, yPercent: 0 },
        { scale: 1.09, xPercent: 0.4 * dir * eff, yPercent: -0.5 * eff, duration: dur, ease: "sine.inOut" }, t0);
      if (fg) {
        tl.fromTo(fg, { scale: 1.06, xPercent: 0, yPercent: 0 },
          { scale: 1.13, xPercent: 1.0 * dir * eff, yPercent: -1.1 * eff, duration: dur, ease: "sine.inOut" }, t0);
        tl.fromTo(clip, { filter: `blur(0.6px)${fExtra}` },
          { filter: `blur(${(5.2 * eff).toFixed(1)}px)${fExtra}`, duration: dPull, ease: "power2.inOut" }, t0);
        tl.fromTo(fg, { filter: `blur(${(4.8 * eff).toFixed(1)}px)${fExtra}` },
          { filter: `blur(0px)${fExtra}`, duration: dPull, ease: "power2.inOut" }, t0);
      } else {
        tl.fromTo(clip, { filter: `blur(${(5.0 * eff).toFixed(1)}px)${fExtra}` },
          { filter: `blur(0px)${fExtra}`, duration: dPull, ease: "power2.inOut" }, t0);
      }
    } else if (cam === "dolly_parallax") {
      tl.fromTo(clip, { scale: 1.06, xPercent: -1.4 * dir * eff, yPercent: 0.4 * eff },
        { scale: 1.11, xPercent: 1.4 * dir * eff, yPercent: -0.6 * eff, duration: dur, ease: "none" }, t0);
      if (fg) {
        tl.fromTo(fg, { scale: 1.085, xPercent: -2.6 * dir * eff, yPercent: 0.8 * eff },
          { scale: 1.155, xPercent: 2.6 * dir * eff, yPercent: -1.4 * eff, duration: dur, ease: "none" }, t0);
      }
    }

    const layers = [clip, midWrap, fg, cineWrap].filter(Boolean);
    const inTr = c.transition_in || "cut";
    const nextLn = nextLineAfterHold(ln);
    const nextCine = nextLn && nextLn.media && nextLn.media.cine;
    const outTr = nextCine ? (nextCine.transition_in || "cut") : "fade";

    if (t0 === 0) {
      tl.set(layers, { opacity: 1 }, 0);
    } else {
      tl.set(layers, { opacity: 0 }, 0);
      if (inTr === "cut") {
        tl.set(layers, { opacity: 1 }, t0);
      } else if (inTr === "flash_white") {
        tl.set(layers, { opacity: 1 }, t0);
        const fl = placeOver(cineWrap, "lf-cine-trans-flash").wrap;
        const tFl = Math.max(0, t0 - 0.14);
        tl.set(fl, { opacity: 0 }, 0);
        tl.fromTo(fl, { opacity: 0 }, { opacity: 0.92, duration: Math.max(0.06, t0 - tFl), ease: "power2.in", immediateRender: false }, tFl);
        tl.to(fl, { opacity: 0, duration: 0.42, ease: "power2.out" }, t0);
      } else if (inTr === "dip_black") {
        tl.fromTo(layers, { opacity: 0 }, { opacity: 1, duration: 0.20, ease: "sine.out", immediateRender: false }, t0);
        const bk = placeOver(cineWrap, "lf-cine-trans-black").wrap;
        const tBk = Math.max(0, t0 - 0.16);
        tl.set(bk, { opacity: 0 }, 0);
        tl.fromTo(bk, { opacity: 0 }, { opacity: 1, duration: Math.max(0.06, t0 - tBk), ease: "sine.in", immediateRender: false }, tBk);
        tl.to(bk, { opacity: 0, duration: 0.20, ease: "sine.out" }, t0);
      } else if (inTr === "whip") {
        tl.set(layers, { opacity: 1 }, t0);
        const wh = placeOver(cineWrap, "lf-cine-trans-whip").wrap;
        const tWh = Math.max(0, t0 - 0.16);
        tl.set(wh, { opacity: 0, xPercent: 0 }, 0);
        tl.fromTo(wh, { opacity: 0, xPercent: 32 }, { opacity: 0.88, xPercent: 0, duration: Math.max(0.06, t0 - tWh), ease: "power2.in", immediateRender: false }, tWh);
        tl.to(wh, { opacity: 0, xPercent: -32, duration: 0.28, ease: "expo.out" }, t0);
        tl.fromTo(cineWrap, { xPercent: 14 }, { xPercent: 0, duration: 0.28, ease: "expo.out", immediateRender: false }, t0);
      } else if (inTr === "light_leak") {   // motion v2: năm đổi -> dải sáng cam quét ngang 0,75 s, đỉnh sáng rơi đúng điểm cắt
        tl.set(layers, { opacity: 1 }, t0);
        const lk = placeOver(cineWrap, "lf-cine-trans-leak").wrap, band = el("i", "");
        lk.appendChild(band);
        const tLk = Math.max(0, t0 - 0.3);
        tl.set(lk, { opacity: 0 }, 0);
        tl.set(band, { xPercent: -115 }, 0);
        tl.fromTo(band, { xPercent: -115 }, { xPercent: 115, duration: 0.75, ease: "sine.inOut", immediateRender: false }, tLk);
        tl.fromTo(lk, { opacity: 0 }, { opacity: 0.9, duration: 0.25, ease: "power1.out", immediateRender: false }, tLk);
        tl.fromTo(lk, { opacity: 0.9 }, { opacity: 0, duration: 0.45, ease: "power1.in", immediateRender: false }, tLk + 0.3);
      } else if (inTr === "match_dissolve") {
        const dIn = Math.min(0.75, dur * 0.35);
        tl.fromTo(layers, { opacity: 0 }, { opacity: 1, duration: dIn, ease: "sine.inOut", immediateRender: false }, t0);
      } else {
        tl.set(layers, { opacity: 1 }, t0);
      }
    }

    if (outTr === "cut" || outTr === "flash_white" || outTr === "whip" || outTr === "light_leak") {
      tl.set(layers, { opacity: 0 }, t1);
    } else if (outTr === "dip_black") {
      tl.to(layers, { opacity: 0, duration: 0.20, ease: "sine.in" }, Math.max(t0 + 0.4, t1 - 0.20));
    } else if (outTr === "match_dissolve") {
      tl.to(layers, { opacity: 0, duration: 0.55, ease: "sine.inOut" }, Math.max(t0 + 0.4, t1 - 0.05));
    } else {
      tl.to(layers, { opacity: 0, duration: 0.45, ease: "sine.in" }, Math.max(t0 + 0.6, t1));
    }
    return true;
  }

  /* ===== 028: Toàn cảnh quét ngang (panorama pan) ===== */
  function easeOfPan(easeStr) {
    if (easeStr === "linear") return "none";
    if (easeStr === "in" || easeStr === "sine.in") return "sine.in";
    if (easeStr === "out" || easeStr === "sine.out") return "sine.out";
    if (easeStr === "power1.inOut") return "power1.inOut";
    if (easeStr === "power2.inOut") return "power2.inOut";
    return "sine.inOut";
  }

  function runPan(tl, clip, ln, mEnd) {
    const p = (ln.media && ln.media.pan) || null;
    if (!p) return false;
    const fg = clip.dataset.fg ? document.getElementById(clip.dataset.fg) : null;
    const t0 = ln.start, t1 = t0 + cameraSpan(ln, mEnd || ln.end, .8), dur = t1 - t0;
    const kInt = motionClamp(p.intensity != null ? Number(p.intensity) : 0.75, 0, 1);
    const eff = 0.35 + 0.65 * kInt;

    // Trục chuyển động (h=ngang, v=dọc)
    const axis = p.axis === "v" ? "v" : "h";
    const iw = (ln.media && ln.media.w) || clip.naturalWidth || (axis === "v" ? 1080 : 3840);
    const ih = (ln.media && ln.media.h) || clip.naturalHeight || (axis === "v" ? 3240 : 1080);

    let maxScrollX = 0, maxScrollY = 0;
    let imgW = 1920, imgH = 1080;
    if (axis === "v") {
      const imgAspect = iw > 0 ? (ih / iw) : (3240 / 1080);
      imgH = Math.max(1080, Math.round(1920 * imgAspect));
      imgW = 1920;
      maxScrollY = Math.max(0, imgH - 1080);
      clip.style.width = "1920px";
      clip.style.height = imgH + "px";
      clip.style.objectFit = "cover";
      if (fg) {
        fg.style.width = "1920px";
        fg.style.height = imgH + "px";
        fg.style.objectFit = "cover";
      }
    } else {
      const imgAspect = ih > 0 ? (iw / ih) : (3840 / 1080);
      imgW = Math.max(1920, Math.round(1080 * imgAspect));
      imgH = 1080;
      maxScrollX = Math.max(0, imgW - 1920);
    }

    let midWrap = null;
    if (fg && fg.parentNode) {
      midWrap = el("div", "lf-cine-mid");
      Object.assign(midWrap.style, {
        left: "0px", top: "0px", width: "1920px", height: "1080px", opacity: "0",
      });
      fg.parentNode.insertBefore(midWrap, fg);
    }
    const anchorEl = fg || clip;

    // ===== 028c: Máy bám nhân vật (layers: PNG alpha + track + follow) =====
    const layersList = (p && p.layers) || (ln.media && ln.media.layers) || [];
    let layersWrap = null;
    if (layersList.length > 0 && anchorEl.parentNode) {
      layersWrap = el("div", "lf-layers-wrap");
      const stageW = axis === "v" ? 1920 : Math.max(1920, imgW);
      const stageH = axis === "v" ? Math.max(1080, imgH) : 1080;
      Object.assign(layersWrap.style, {
        left: "0px", top: "0px", width: stageW + "px", height: stageH + "px",
      });
      if (anchorEl.nextSibling) {
        anchorEl.parentNode.insertBefore(layersWrap, anchorEl.nextSibling);
      } else {
        anchorEl.parentNode.appendChild(layersWrap);
      }

      layersList.forEach((lyr) => {
        const itemWrap = el("div", "lf-layer-item");
        const baseActorW = 480;
        itemWrap.style.width = baseActorW + "px";
        itemWrap.style.transformOrigin = "50% 100%";
        if (lyr.z_index) itemWrap.style.zIndex = lyr.z_index;
        if (lyr.opacity != null) itemWrap.style.opacity = lyr.opacity;

        const actorSrc = lyr.path || (lyr.path_frames && lyr.path_frames[0]) || "";
        const actorImg = el("img", "lf-layer-actor");
        actorImg.src = actorSrc;

        // Bóng đổ (shadow)
        if (lyr.shadow && !lyr.water) {
          const shEl = el("div", "lf-layer-shadow");
          const shLight = (typeof lyr.shadow === "object" && lyr.shadow.light) || lyr.light || "top";
          const shOp = (typeof lyr.shadow === "object" && lyr.shadow.opacity != null) ? lyr.shadow.opacity : 0.45;
          shEl.style.opacity = shOp;
          if (shLight === "left") {
            shEl.style.transform = "skewX(-20deg) translateX(14px)";
          } else if (shLight === "right") {
            shEl.style.transform = "skewX(20deg) translateX(-14px)";
          }
          itemWrap.appendChild(shEl);
        }

        // Mặt nước (water: true) -> gợn nước + phản chiếu
        if (lyr.water) {
          const ripple = el("div", "lf-layer-water-ripple");
          itemWrap.appendChild(ripple);
          tl.to(ripple, { scaleX: 1.15, scaleY: 1.25, opacity: 0.2, duration: 1.8, repeat: Math.ceil(dur / 1.8), yoyo: true, ease: "sine.inOut" }, t0);

          const refl = el("img", "lf-layer-reflection");
          refl.src = actorSrc;
          itemWrap.appendChild(refl);
          tl.to(refl, { xPercent: 3, duration: 2.2, repeat: Math.ceil(dur / 2.2), yoyo: true, ease: "sine.inOut" }, t0);
        }

        itemWrap.appendChild(actorImg);
        layersWrap.appendChild(itemWrap);

        // Bob nhún dọc
        if (lyr.bob && lyr.bob.px) {
          const bPx = Number(lyr.bob.px) || 3;
          const bHz = Number(lyr.bob.hz) || 1.6;
          const bDur = 1.0 / (2.0 * bHz);
          tl.to(actorImg, { y: -bPx, duration: bDur, repeat: Math.ceil(dur * bHz * 2), yoyo: true, ease: "sine.inOut" }, t0);
        }

        // Sway lắc nghiêng
        if (lyr.sway && lyr.sway.deg) {
          const sDeg = Number(lyr.sway.deg) || 1.5;
          const sHz = Number(lyr.sway.hz) || 0.8;
          const sDur = 1.0 / (2.0 * sHz);
          tl.to(actorImg, { rotation: sDeg, transformOrigin: "50% 90%", duration: sDur, repeat: Math.ceil(dur * sHz * 2), yoyo: true, ease: "sine.inOut" }, t0);
        }

        // Animated frames (posture walk cycle)
        if (Array.isArray(lyr.path_frames) && lyr.path_frames.length > 1) {
          const fFps = Number(lyr.fps) || 4;
          const fStepDur = 1.0 / fFps;
          const totalSteps = Math.ceil(dur / fStepDur);
          for (let stp = 0; stp < totalSteps; stp++) {
            const fIdx = stp % lyr.path_frames.length;
            const stepT = t0 + stp * fStepDur;
            tl.set(actorImg, { attr: { src: lyr.path_frames[fIdx] } }, stepT);
          }
        }

        // Toạ độ chuyển động của nhân vật trên nền (track stops)
        const trStops = Array.isArray(lyr.track) ? lyr.track : [];
        const trPts = [];
        trStops.forEach((ts) => {
          const targetLn = (LINES_REF && LINES_REF.find((l) => l.sentence_id === ts.line)) ||
                           (ts.line >= 1 && LINES_REF && LINES_REF[ts.line - 1]) || null;
          const ptTime = targetLn ? (ts.at === "end" ? targetLn.end : targetLn.start) : t0;
          const xVal = ts.x != null ? Number(ts.x) : 0.5;
          const yVal = ts.y != null ? Number(ts.y) : 0.5;
          const scVal = ts.scale != null ? Number(ts.scale) : 1.0;
          trPts.push({ t: ptTime, x: xVal, y: yVal, scale: scVal });
        });
        if (trPts.length > 0 && trPts[trPts.length - 1].t < t1) {
          trPts.push({ t: t1, x: trPts[trPts.length - 1].x, y: trPts[trPts.length - 1].y, scale: trPts[trPts.length - 1].scale });
        }
        if (trPts.length === 0) {
          trPts.push({ t: t0, x: 0.5, y: 0.5, scale: 1.0 });
          trPts.push({ t: t1, x: 0.5, y: 0.5, scale: 1.0 });
        }
        trPts.sort((a, b) => a.t - b.t);

        const initTrX = trPts[0].x * stageW - (baseActorW * trPts[0].scale) / 2;
        const initTrY = trPts[0].y * stageH - (baseActorW * trPts[0].scale);
        tl.set(itemWrap, { x: initTrX, y: initTrY, scale: trPts[0].scale }, t0);

        for (let tk = 1; tk < trPts.length; tk++) {
          const trSegT0 = trPts[tk - 1].t;
          const trSegT1 = trPts[tk].t;
          const trSegDur = Math.max(0.02, trSegT1 - trSegT0);
          const tgtTrX = trPts[tk].x * stageW - (baseActorW * trPts[tk].scale) / 2;
          const tgtTrY = trPts[tk].y * stageH - (baseActorW * trPts[tk].scale);
          tl.to(itemWrap, { x: tgtTrX, y: tgtTrY, scale: trPts[tk].scale, duration: trSegDur, ease: "sine.inOut" }, trSegT0);
        }
      });
    }

    const topOfStack = layersWrap || anchorEl;
    const cineWrap = el("div", "lf-cine-wrap");
    Object.assign(cineWrap.style, {
      left: "0px", top: "0px", width: "1920px", height: "1080px", opacity: "0",
    });
    if (topOfStack.parentNode) {
      if (topOfStack.nextSibling) {
        topOfStack.parentNode.insertBefore(cineWrap, topOfStack.nextSibling);
      } else {
        topOfStack.parentNode.appendChild(cineWrap);
      }
    }

    const gFilter = gradeFilterOf(p.grade, eff);
    const baseFilter = (clip.style.filter || "").trim();
    const combinedFilter = [baseFilter, gFilter].filter(Boolean).join(" ");
    if (combinedFilter) {
      clip.style.filter = combinedFilter;
      if (fg) fg.style.filter = combinedFilter;
    }

    if (p.grade) {
      const gEl = el("div", "lf-cine-grade lf-cine-grade-" + p.grade);
      gEl.style.opacity = (0.55 + 0.45 * kInt).toFixed(2);
      cineWrap.appendChild(gEl);
    }
    const vig = el("div", "lf-cine-vig");
    vig.style.opacity = (0.40 + 0.30 * kInt).toFixed(2);
    cineWrap.appendChild(vig);

    const fxList = Array.isArray(p.fx) ? p.fx.slice(0, 3) : [];
    fxList.forEach((fxName, idx) => {
      buildCineFx(tl, fxName, t0, dur, eff, ln.sentence_id + "|pan|" + idx, { left: 0, top: 0, w: 1920, h: 1080 }, midWrap, cineWrap);
    });

    // Giải mã các điểm dừng theo timeline (hỗ trợ x, y, zoom)
    const stops = Array.isArray(p.stops) ? p.stops : [];
    const pts = [];
    stops.forEach((s) => {
      const targetLn = (LINES_REF && LINES_REF.find((l) => l.sentence_id === s.line)) ||
                       (s.line >= 1 && LINES_REF && LINES_REF[s.line - 1]) || null;
      if (targetLn) {
        const ptTime = s.at === "end" ? targetLn.end : targetLn.start;
        const xVal = s.x != null ? Number(s.x) : (s.y != null && axis !== "v" ? Number(s.y) : 0);
        const yVal = s.y != null ? Number(s.y) : (s.x != null && axis === "v" ? Number(s.x) : 0);
        const zVal = s.zoom != null ? Math.max(1.0, Math.min(2.5, Number(s.zoom))) : 1.0;
        pts.push({ t: ptTime, x: xVal, y: yVal, zoom: zVal, focus: s.focus });
      }
    });

    // Bổ sung điểm kết nếu chưa bao trùm tới t1
    if (pts.length > 0 && pts[pts.length - 1].t < t1) {
      let endX = p.end_x != null ? Number(p.end_x) : null;
      if (endX == null) {
        endX = p.dir === "rtl" ? (pts[pts.length - 1].x > 0 ? 0.0 : pts[pts.length - 1].x)
                               : (pts[pts.length - 1].x < 1 ? 1.0 : pts[pts.length - 1].x);
      }
      let endY = p.end_y != null ? Number(p.end_y) : null;
      if (endY == null) {
        endY = p.dir === "btt" ? (pts[pts.length - 1].y > 0 ? 0.0 : pts[pts.length - 1].y)
                               : (pts[pts.length - 1].y < 1 ? 1.0 : pts[pts.length - 1].y);
      }
      let endZ = p.end_zoom != null ? Number(p.end_zoom) : pts[pts.length - 1].zoom;
      pts.push({ t: t1, x: endX, y: endY, zoom: endZ });
    }

    // Nếu không có stop nào hợp lệ, fallback mặc định
    if (pts.length === 0) {
      if (axis === "v") {
        pts.push({ t: t0, x: 0, y: p.dir === "btt" ? 1.0 : 0.0, zoom: 1.0 });
        pts.push({ t: t1, x: 0, y: p.dir === "btt" ? 0.0 : 1.0, zoom: 1.0 });
      } else {
        pts.push({ t: t0, x: p.dir === "rtl" ? 1.0 : 0.0, y: 0, zoom: 1.0 });
        pts.push({ t: t1, x: p.dir === "rtl" ? 0.0 : 1.0, y: 0, zoom: 1.0 });
      }
    }

    pts.sort((a, b) => a.t - b.t);

    const gsapEase = easeOfPan(p.ease || "inOut");

    // Đặt vị trí ban đầu tại t0
    const initX = -pts[0].x * maxScrollX;
    const initY = -pts[0].y * maxScrollY;
    const initZ = pts[0].zoom;
    tl.set(clip, { x: initX, y: initY, scale: initZ, transformOrigin: "50% 50%" }, t0);
    if (layersWrap) {
      tl.set(layersWrap, { x: initX, y: initY, scale: initZ, transformOrigin: "50% 50%" }, t0);
    }
    if (fg) {
      tl.set(fg, { x: initX * 1.15, y: initY * 1.15, scale: initZ * 1.08, transformOrigin: "50% 50%" }, t0);
    }

    // Nội suy qua các đoạn
    for (let k = 1; k < pts.length; k++) {
      const segT0 = pts[k - 1].t;
      const segT1 = pts[k].t;
      const segDur = Math.max(0.02, segT1 - segT0);
      const targetX = -pts[k].x * maxScrollX;
      const targetY = -pts[k].y * maxScrollY;
      const targetZ = pts[k].zoom;

      tl.to(clip, { x: targetX, y: targetY, scale: targetZ, duration: segDur, ease: gsapEase }, segT0);
      if (layersWrap) {
        tl.to(layersWrap, { x: targetX, y: targetY, scale: targetZ, duration: segDur, ease: gsapEase }, segT0);
      }
      if (fg) {
        tl.to(fg, { x: targetX * 1.15, y: targetY * 1.15, scale: targetZ * 1.08, duration: segDur, ease: gsapEase }, segT0);
      }
    }

    // Đổi tiêu điểm (focus pull: làm mờ lớp còn lại 0->6px, lớp được chọn giữ nét)
    if (p.focus_pull) {
      const fpList = Array.isArray(p.focus_pull) ? p.focus_pull : [p.focus_pull];
      fpList.forEach((fp) => {
        const fpLn = (LINES_REF && LINES_REF.find((l) => l.sentence_id === fp.line)) ||
                     (fp.line >= 1 && LINES_REF && LINES_REF[fp.line - 1]) || null;
        const tPull = fpLn ? fpLn.start : t0;
        const durPull = fp.dur != null ? Number(fp.dur) : 1.0;
        const bPrefix = combinedFilter ? combinedFilter + " " : "";
        if (fp.to === "fg" && fg) {
          // Lớp fg được chọn nét: giữ blur(0px), opacity 1. Lớp đối ứng (clip) làm mờ 0->6px.
          tl.to(clip, { filter: bPrefix + "blur(6px)", duration: durPull, ease: "power2.inOut" }, tPull);
          tl.to(fg, { filter: bPrefix + "blur(0px)", opacity: 1, duration: durPull, ease: "power2.inOut" }, tPull);
        } else if (fp.to === "bg" && fg) {
          // Lớp bg (clip) được chọn nét: giữ blur(0px). Lớp đối ứng (fg) làm mờ 0->6px.
          tl.to(fg, { filter: bPrefix + "blur(6px)", duration: durPull, ease: "power2.inOut" }, tPull);
          tl.to(clip, { filter: bPrefix + "blur(0px)", duration: durPull, ease: "power2.inOut" }, tPull);
        }
      });
    }

    const layers = [clip, layersWrap, midWrap, fg, cineWrap].filter(Boolean);
    const inTr = p.transition_in || "cut";
    const nextLn = nextLineAfterHold(ln);
    const nextCine = nextLn && nextLn.media && (nextLn.media.cine || nextLn.media.pan);
    const outTr = p.transition_out || (nextCine ? ((nextLn.media.cine && nextLn.media.cine.transition_in) || (nextLn.media.pan && nextLn.media.pan.transition_in) || "cut") : "fade");

    // Hiệu ứng vào (transition_in)
    if (t0 === 0) {
      tl.set(layers, { opacity: 1 }, 0);
    } else {
      tl.set(layers, { opacity: 0 }, 0);
      if (inTr === "whip") {
        const whipDurIn = 0.32;
        const bPrefix = combinedFilter ? combinedFilter + " " : "";
        const xDir = axis === "v" ? 0 : 16;
        const yDir = axis === "v" ? 16 : 0;
        tl.fromTo(layers,
          { filter: bPrefix + "blur(14px)", xPercent: xDir, yPercent: yDir, opacity: 1 },
          { filter: combinedFilter || "none", xPercent: 0, yPercent: 0, opacity: 1, duration: whipDurIn, ease: "power3.out" }, t0);
      } else if (inTr === "cut") {
        tl.set(layers, { opacity: 1 }, t0);
      } else {
        tl.fromTo(layers, { opacity: 0 }, { opacity: 1, duration: 0.42, ease: "sine.out", immediateRender: false }, t0);
      }
    }

    // Hiệu ứng ra (transition_out)
    const isLastMedia = !nextLn || !nextLn.media;
    if (isLastMedia) {
      // Cảnh media cuối cùng của video: KHÔNG giảm độ mờ, không lộ nền theme.
      // Giữ nguyên hiển thị sắc nét tới hết timeline.
    } else {
      if (outTr === "whip") {
        const whipDurOut = 0.30;
        const tWhip = Math.max(t0 + 0.1, t1 - whipDurOut);
        const bPrefix = combinedFilter ? combinedFilter + " " : "";
        const xDir = axis === "v" ? 0 : -16;
        const yDir = axis === "v" ? -16 : 0;
        tl.to(layers, { xPercent: xDir, yPercent: yDir, filter: bPrefix + "blur(14px)", duration: whipDurOut, ease: "power3.in" }, tWhip);
        tl.set(layers, { opacity: 0 }, t1);
      } else if (outTr === "cut") {
        tl.set(layers, { opacity: 0 }, t1);
      } else {
        tl.to(layers, { opacity: 0, duration: 0.45, ease: "sine.in" }, Math.max(t0 + 0.6, t1 - 0.45));
      }
    }

    return true;
  }

  /* ---------------- Camera dùng chung cho Visuals (PO 08/11) ---------------- */
  function runVisualCamera(tl, inner, ln, ctx, cam) {
    if (!cam) return;
    const st = inner.querySelector(".lf-stage") || inner;
    const t0 = ln.start, t1 = Math.max(t0 + 0.8, ctx.until || ln.end);
    const canvasW = (cam.canvas && cam.canvas.w) || 1920;
    const canvasH = (cam.canvas && cam.canvas.h) || 1080;
    const maxScrollX = Math.max(0, canvasW - 1920);
    const maxScrollY = Math.max(0, canvasH - 1080);
    const gsapEase = easeOfPan(cam.ease || "inOut");

    const stops = Array.isArray(cam.stops) ? cam.stops : [];
    const pts = [];
    stops.forEach((s) => {
      const targetLn = (LINES_REF && LINES_REF.find((l) => l.sentence_id === s.line)) ||
                       (s.line >= 1 && LINES_REF && LINES_REF[s.line - 1]) || null;
      const ptTime = targetLn ? (s.at === "end" ? targetLn.end : targetLn.start) : t0;
      pts.push({
        t: ptTime,
        x: s.x != null ? Number(s.x) : 0,
        y: s.y != null ? Number(s.y) : 0,
        zoom: s.zoom != null ? Math.max(1.0, Math.min(2.5, Number(s.zoom))) : 1.0,
        focus: s.focus != null ? String(s.focus) : null,
      });
    });

    if (pts.length > 0 && pts[pts.length - 1].t < t1) {
      const last = pts[pts.length - 1];
      pts.push({
        t: t1,
        x: cam.end_x != null ? Number(cam.end_x) : last.x,
        y: cam.end_y != null ? Number(cam.end_y) : last.y,
        zoom: cam.end_zoom != null ? Number(cam.end_zoom) : last.zoom,
      });
    }
    if (pts.length === 0) {
      pts.push({ t: t0, x: 0, y: 0, zoom: 1.0 });
      pts.push({ t: t1, x: 0, y: 0, zoom: 1.0 });
    }
    pts.sort((a, b) => a.t - b.t);

    const isMap = !!(inner._lf && inner._lf.pins && inner._lf.pins.length);
    if (isMap) {
      pts.forEach((pt) => {
        if (pt.focus) {
          const match = inner._lf.pins.find((pObj) =>
            pObj.p && (pObj.p.name === pt.focus || pObj.p.name.includes(pt.focus) || pt.focus.includes(pObj.p.name))
          );
          if (match && match.p) {
            const z = pt.zoom || 1.0;
            let tx = 960 - match.p.x * z;
            let ty = 540 - match.p.y * z;
            if (z > 1.0) {
              tx = Math.max(1920 * (1 - z), Math.min(0, tx));
              ty = Math.max(1080 * (1 - z), Math.min(0, ty));
            } else {
              tx = 0;
              ty = 0;
            }
            pt.calcX = tx;
            pt.calcY = ty;
          }
        }
      });
    }

    const getTargetPos = (pt) => {
      if (pt.calcX != null && pt.calcY != null) {
        return { x: pt.calcX, y: pt.calcY };
      }
      if (isMap) {
        const z = pt.zoom || 1.0;
        const scrollRangeX = 1920 * (z - 1);
        const scrollRangeY = 1080 * (z - 1);
        return { x: -pt.x * scrollRangeX, y: -pt.y * scrollRangeY };
      }
      return { x: -pt.x * maxScrollX, y: -pt.y * maxScrollY };
    };

    // Vị trí camera ban đầu
    const initPos = getTargetPos(pts[0]);
    const initX = initPos.x;
    const initY = initPos.y;
    const initZ = pts[0].zoom;
    tl.set(st, { x: initX, y: initY, scale: initZ, transformOrigin: "0% 0%" }, t0);

    // Chuyển động qua các stops
    for (let k = 1; k < pts.length; k++) {
      const segT0 = pts[k - 1].t;
      const segT1 = pts[k].t;
      const segDur = Math.max(0.02, segT1 - segT0);
      const targetPos = getTargetPos(pts[k]);
      const targetX = targetPos.x;
      const targetY = targetPos.y;
      const targetZ = pts[k].zoom;
      tl.to(st, { x: targetX, y: targetY, scale: targetZ, duration: segDur, ease: gsapEase }, segT0);
    }

    // Focus pull theo hàng (cho bảng lookup/list) hoặc phần tử
    pts.forEach((pt) => {
      if (pt.focus) {
        if (inner._lk && inner._lk.R) {
          inner._lk.R.forEach((rowEl, rIdx) => {
            const rowText = rowEl.textContent || "";
            const isMatch = (String(rIdx) === pt.focus || rowText.includes(pt.focus));
            tl.to(rowEl, {
              opacity: isMatch ? 1.0 : 0.35,
              filter: isMatch ? "none" : "blur(2.5px)",
              duration: 0.45,
              ease: "power2.out",
            }, pt.t);
          });
        }
      }
    });

    // Orbit cho đồ hoạ 3D (wheel, compass, chiwheel)
    if (cam.orbit) {
      const degs = cam.orbit.deg || [0, 90];
      const orbLines = cam.orbit.line || [ln.sentence_id, ln.sentence_id];
      const ln0 = (LINES_REF && LINES_REF.find((l) => l.sentence_id === orbLines[0])) || ln;
      const ln1 = (LINES_REF && LINES_REF.find((l) => l.sentence_id === orbLines[1])) || ln;
      const tOrb0 = ln0.start;
      const tOrb1 = Math.max(tOrb0 + 0.5, ln1.end);
      const target3D = (inner._lf && inner._lf.wrap) || (inner._cp && inner._cp.g0) || (inner._cw && inner._cw.st) || st;
      tl.fromTo(target3D, { rotationY: degs[0], transformPerspective: 1600 },
        { rotationY: degs[1], duration: tOrb1 - tOrb0, ease: "power1.inOut" }, tOrb0);
    }

    // Whip transition out
    if (cam.transition_out === "whip") {
      const whipDur = 0.30;
      const tWhip = Math.max(t0 + 0.1, t1 - whipDur);
      tl.to(st, { xPercent: -14, filter: "blur(14px)", duration: whipDur, ease: "power3.in" }, tWhip);
    }
  }

  function withCamera(visDef) {
    const origBuild = visDef.build;
    const origEnter = visDef.enter;
    return {
      ...visDef,
      build(inner, ln, idx, ctx) {
        if (origBuild) origBuild.call(this, inner, ln, idx, ctx);
        const cam = ln.visual && ln.visual.camera;
        if (cam && cam.canvas && !(ln.visual && ln.visual.type === "map")) {
          const st = inner.querySelector(".lf-stage");
          if (st) {
            if (cam.canvas.w) st.style.width = cam.canvas.w + "px";
            if (cam.canvas.h) st.style.height = cam.canvas.h + "px";
          }
        }
      },
      enter(tl, inner, ln, ctx) {
        if (origEnter) origEnter.call(this, tl, inner, ln, ctx);
        const cam = ln.visual && ln.visual.camera;
        if (cam) runVisualCamera(tl, inner, ln, ctx, cam);
      },
    };
  }

  Object.keys(visuals).forEach((k) => {
    visuals[k] = withCamera(visuals[k]);
  });

  // Look (thiết kế 04/12, PO): media đã thống nhất tông mang data-look-vig (bridge, chỉ layout full/depth) -> một lớp
  // vignette CSS TĨNH trong cảnh của câu (không nướng vào ảnh: reuse cắt khung / pano lia không lệch tâm; không timeline).
  // Media không có data-look-vig: không thêm gì, cảnh dựng y như cũ.
  // Lớp chèn ĐẦU `inner` (dưới chữ, nhãn, phụ đề của cảnh; trên media vì cảnh nằm trên media).
  function addLookVignette(inner, ln, getClip, mk) {
    const gid = ln.media_cont || (ln.media && ln.sentence_id);
    const clip = gid ? getClip("mediaclip" + gid) : null;
    const vig = clip && clip.dataset ? clip.dataset.lookVig : "";
    if (!vig) return null;
    const d = mk("div", "lf-look-vig");
    d.style.setProperty("--vig", vig);
    inner.insertBefore(d, inner.firstChild);
    return d;
  }
  ["full", "depth"].forEach((name) => {
    const layout = layouts[name];
    if (!layout) return;
    const baseBuild = layout.build;
    layout.build = function (inner, ln, i, ctx) {
      if (baseBuild) baseBuild.call(this, inner, ln, i, ctx);
      if (typeof document !== "undefined") addLookVignette(inner, ln, (id) => document.getElementById(id), el);
    };
  });

  ["full", "split", "split_r", "polaroid", "card3d", "pinned", "depth"].forEach((name) => {
    const layout = layouts[name];
    if (!layout) return;
    const base = layout.motion;
    if (name === "depth" && base) layouts.depth._parallax = base;
    layout.motion = function (tl, clip, ln, mEnd) {
      if (ln.media && ln.media.pan) return runPan(tl, clip, ln, mEnd);
      if (ln.media && ln.media.cine) return runCine(tl, clip, ln, mEnd);
      if (usePreset(ln, name)) return runPreset(tl, clip, ln, mEnd);
      return base ? base.call(this, tl, clip, ln, mEnd) : false;
    };
  });

  /* ===== motion v2 (plan "motion_policy": "v2"; port #680 P8 từ creator_v2 cine_v3.js) =====
     Chỉ engine.js gọi, và chỉ khi biến mp = "v2" (bridge không ghi biến này cho plan cũ -> không đổi một byte).
     Chỉ THÊM tween vào timeline đã dựng; tất định, tua được (mọi tween fromTo đủ hai đầu, immediateRender false).
       HUD (#kicker-row + #badge): ẩn sau 4,5 s mỗi chương, hiện lại ở thẻ chương (chân trang miễn trừ giữ nguyên).
       Letterbox 2.39:1 (thanh 138 px) cho chuỗi cảnh media.lb (PHỎNG DỰNG): dùng chung thanh cho các cảnh liền nhau,
       nhãn nằm DƯỚI thanh trên, phụ đề nhích lên TRÊN thanh dưới. */
  const HUD_HOLD = 4.5, LB_BAR = 138;
  function motion2(tl, DUR, ctx) {
    const LINES = ctx.LINES || [], root = ctx.root, V = ctx.V || {};
    const hud = ["#kicker-row", "#badge"].filter((q) => document.querySelector(q));
    if (hud.length && LINES.length) {
      // Mốc chương: câu đầu là tiêu đề chương (render theo chương ch01+, start ~0,2–0,4 s) thì đó là mốc DUY NHẤT ở đầu,
      // không thêm mốc 0 riêng. Chương sau (seg_off > 0) nối từ chương trước đã ẩn HUD -> bắt đầu ẩn, hiện ở thẻ chương.
      const first = LINES[0], starts = [];
      if (!first.chapter_no) starts.push(0);
      LINES.forEach((ln) => { if (ln.chapter_no) starts.push(Math.max(0, Number(ln.start) || 0)); });
      let hidden = !!(first.chapter_no && starts[0] > .05 && Number(V.seg_off) > 0);
      tl.set(hud, { filter: hidden ? "opacity(0)" : "opacity(1)" }, 0);
      starts.forEach((t, k) => {
        if (hidden) { tl.fromTo(hud, { filter: "opacity(0)" }, { filter: "opacity(1)", duration: .4, ease: "power1.out", immediateRender: false }, t); hidden = false; }
        const nxt = starts[k + 1] ?? DUR;
        if (t + HUD_HOLD < Math.min(nxt, DUR) - .7) {
          tl.fromTo(hud, { filter: "opacity(1)" }, { filter: "opacity(0)", duration: .6, ease: "power1.inOut", immediateRender: false }, t + HUD_HOLD);
          hidden = true;
        }
      });
    }
    // chuỗi cảnh letterbox: dòng có ảnh mang lb, hoặc dòng giữ tiếp (media_cont) ảnh đó
    const byId = {}; LINES.forEach((ln) => { byId[ln.sentence_id] = ln; });
    const owner = (ln) => (ln.media ? ln : (ln.media_cont ? byId[ln.media_cont] : null));
    const lineRuns = [];
    LINES.forEach((ln, i) => {
      const o = owner(ln), on = !!(o && o.media && o.media.lb);
      if (!on) return;
      const last = lineRuns[lineRuns.length - 1];
      if (last && last.to === i - 1) last.to = i; else lineRuns.push({ from: i, to: i, label: "" });
      const r = lineRuns[lineRuns.length - 1]; if (!r.label && o.media.lb_label) r.label = o.media.lb_label;
    });
    if (!lineRuns.length) return;
    // theo giờ; hai chuỗi cách nhau < 0,8 s gộp làm một (thanh không đóng rồi mở lại, tween không chồng nhau)
    const runs = [];
    lineRuns.forEach((r) => {
      const nx = LINES[r.to + 1], t0 = Number(LINES[r.from].start) || 0, t1 = nx ? Number(nx.start) : DUR;
      const last = runs[runs.length - 1];
      if (last && t0 - last.t1 < .8) { last.t1 = t1; if (!last.label) last.label = r.label; }
      else runs.push({ t0, t1, label: r.label });
    });
    const box = el("div", "lf-lbx");
    const bars = [el("i", "t"), el("i", "b")]; bars.forEach((b) => box.appendChild(b));
    root.insertBefore(box, document.getElementById("capzone"));
    const cz = document.getElementById("capzone");
    const czBottom = cz ? parseFloat(getComputedStyle(cz).bottom) || 0 : 0;
    const lift = Math.max(0, LB_BAR + 16 - czBottom);   // đáy phụ đề nằm trên thanh dưới 16 px
    const czOn = !!(cz && lift);
    // một trạng thái duy nhất ở t=0 (hai tl.set trái ngược cùng mốc 0 không seek-safe)
    const startsOpen = runs.length > 0 && runs[0].t0 <= .05;
    if (!startsOpen) { tl.set(bars, { scaleY: 0 }, 0); if (czOn) tl.set(cz, { y: 0 }, 0); }
    let prevEnd = 0;   // hết tween đóng của chuỗi trước: tween mở chuỗi sau không bắt đầu sớm hơn
    runs.forEach((r) => {
      const open = r.t0 <= .05, closes = r.t1 < DUR - .05;
      const tin = open ? 0 : Math.max(prevEnd, r.t0 - .2), span = Math.max(.2, r.t1 - tin);
      const inDur = open ? 0 : Math.min(.7, span * .4), inEnd = tin + inDur;
      const tout = Math.max(inEnd, r.t1 - .3), outDur = Math.min(.7, span * .4);
      const lab = r.label ? el("div", "lf-lbx-lab", r.label) : null;
      if (lab) { lab.style.top = (LB_BAR + 14) + "px"; box.appendChild(lab); if (!open) tl.set(lab, { opacity: 0 }, 0); }
      if (open) { tl.set(bars, { scaleY: 1 }, 0); if (czOn) tl.set(cz, { y: -lift }, 0); }
      else {
        tl.fromTo(bars, { scaleY: 0 }, { scaleY: 1, duration: inDur, ease: "power2.inOut", immediateRender: false }, tin);
        if (czOn) tl.fromTo(cz, { y: 0 }, { y: -lift, duration: inDur, ease: "power2.inOut", immediateRender: false }, tin);
      }
      if (lab) {   // nhãn hiện trong [tin, tout], không chồng tween ẩn
        const labIn = open ? 0 : tin + Math.min(.4, inDur * .6);
        const labDur = Math.min(.4, Math.max(0, (closes ? tout : DUR) - labIn));
        if (open || labDur < .05) tl.set(lab, { opacity: 1 }, labIn);
        else tl.fromTo(lab, { opacity: 0 }, { opacity: 1, duration: labDur, ease: "power1.out", immediateRender: false }, labIn);
      }
      if (closes) {
        tl.fromTo(bars, { scaleY: 1 }, { scaleY: 0, duration: outDur, ease: "power2.inOut", immediateRender: false }, tout);
        if (czOn) tl.fromTo(cz, { y: -lift }, { y: 0, duration: outDur, ease: "power2.inOut", immediateRender: false }, tout);
        if (lab) tl.fromTo(lab, { opacity: 1 }, { opacity: 0, duration: Math.min(.25, outDur), ease: "power1.in", immediateRender: false }, tout);
        prevEnd = tout + outDur;
      }
    });
  }

  window.HF_LONG = PORTRAIT
    ? { layouts: {}, visuals, chapter, begin, pick, tally, transition: null, ambient: null, holdCameraMove, camera: runVisualCamera }
    : { layouts, visuals, chapter, begin, pick, tally, transition, ambient, keycard, signatureChapter, holdCameraMove, cine: runCine, pan: runPan, camera: runVisualCamera, motion2 };
})();
