// Chia phụ đề Short thành cụm tối đa 2 dòng theo nghĩa (hệ chữ bản 1.1). Dùng trong trình duyệt (window.CHIA) và node.
// CHIA.tao({ghep:[...]}).cum(tu, {so:false}) ; tu = [{w,t,d}] ; trả [{dong:[[từ]]}].
// Từ trả ra CHÍNH LÀ đối tượng đầu vào: đủ từ, đúng thứ tự, không đổi chữ, không đổi mốc. Mốc ẩn/hiện do casefile.js tính.
// Bản nhúng này KHÔNG có phần đổi số đọc thành chữ số (từng ghi sai số tiền); tham số `so` không bật được gì.
(function (R) {
  const boDau = (s) => s.toLowerCase().normalize("NFC").replace(/^[^\p{L}\p{N}]+|[^\p{L}\p{N}%]+$/gu, "");
  // chữ số đọc và đơn vị đi sau số: không cắt giữa chúng
  const SO = new Set("không một mốt hai ba bốn tư năm lăm nhăm sáu bảy bẩy tám chín mười mươi chục trăm nghìn ngàn triệu tỷ tỉ linh lẻ rưỡi phẩy".split(" "));
  const DONVI = new Set("đồng đô phần tuổi năm tháng ngày giờ phút giây người lần mét ki-lô-mét km độ ký cân lượng chỉ héc-ta usd".split(" "));
  const laSo = (w) => SO.has(w) || /\d/.test(w);
  // chữ không nên đứng cuối cụm: phải đi với chữ sau
  const DINH = new Set("và là của ở cho để thì mà nhưng nên vì với từ đến trong trên dưới ra vào một những các mỗi mọi đã đang sẽ không chưa chẳng được bị rất quá như nếu khi về tới bằng hơn cũng còn chỉ hãy đừng hay hoặc sau trước giữa qua ông bà cô anh con cái chiếc cây ngôi tấm bức người vua chúa đức ngày tháng năm mùng tuổi điều số lên xuống nghĩa gọi do tại theo lần khu căn tòa toà vụ trận đoàn đám nhóm vị vài mấy từng".split(" "));
  // chữ không nên đứng đầu cụm: phải đi với chữ trước
  const LUI = new Set("đồng triệu nghìn tỷ trăm phần này kia ấy đó nữa rồi nhé à ư không vậy thôi nhất lắm tuổi người giờ phút giây lần đô la năm tháng ngày hơn".split(" "));
  const HANG = 20, DONG = 2, TOT = 23, TOI = 0.9;   // ký tự mỗi dòng, số dòng, độ dài đẹp của cụm, giây hiện tối thiểu
  const HET = /[.?!…]["”)]*$/, NGAT = /[.,;:?!…—–]["”)]*$/;

  function tao({ ghep = [] } = {}) {
    const G = new Set(ghep);
    const dinh = (a, b, truocA) => {
      if (HET.test(a.w)) return -14;
      if (NGAT.test(a.w)) return -9;
      const x = boDau(a.w.split(" ").pop()), y = boDau(b.w.split(" ")[0]);
      let c = 0;
      if (G.has(x + " " + y)) c += 9;
      if (DINH.has(x)) c += 6;
      if (LUI.has(y)) c += 5;
      if (SO.has(x) && x !== "không" && x !== "năm") c += 9;
      if (["được", "lại", "rưỡi", "nổi", "hết", "xong"].includes(y)) c += 4;
      const sauThang = y === "năm" && truocA && boDau(truocA.w) === "tháng";   // "tháng Một | năm ..." cắt được
      if (laSo(x) && (laSo(y) || DONVI.has(y)) && !sauThang) c += 20;
      if (x === "phần" && y === "trăm") c += 20;
      if (["ngày", "tháng", "năm", "điều", "mùng"].includes(x) && laSo(y)) c += 20;
      if (/^\p{Lu}/u.test(a.w) && /^\p{Lu}/u.test(b.w)) c += 9;
      return c;
    };
    const dai = (ws) => ws.reduce((s, w) => s + w.w.length + 1, -1);
    // xếp một nhóm từ vào tối đa DONG hàng, trả các hàng cân nhất
    const xep = (ws) => {
      if (dai(ws) <= HANG) return { c: 0, d: [ws] };
      let best = null;
      for (let k = 1; k < ws.length && DONG > 1; k++) {
        const a = dai(ws.slice(0, k)), b = dai(ws.slice(k));
        if (a > HANG || b > HANG) continue;
        const c = Math.abs(a - b) * 0.25 + Math.max(0, dinh(ws[k - 1], ws[k], ws[k - 2])) * 0.7 + (Math.min(a, b) < 6 ? 11 : Math.min(a, b) < 9 ? 2 : 0);
        if (!best || c < best.c) best = { c, d: [ws.slice(0, k), ws.slice(k)] };
      }
      return best;
    };
    // token chỉ có dấu ("—") dính vào từ trước (đầu câu: từ sau), không bao giờ đứng riêng một cụm hay đầu dòng
    const khoi = (tu) => {
      const o = [];
      let cho = [];
      for (const x of tu) {
        if (boDau(x.w)) { o.push({ w: [...cho, x].map((v) => v.w).join(" "), t: (cho[0] || x).t, d: x.d, goc: [...cho, x] }); cho = []; }
        else if (o.length) { const p = o[o.length - 1]; p.w += " " + x.w; p.goc.push(x); }
        else cho.push(x);
      }
      if (cho.length) o.push({ w: cho.map((v) => v.w).join(" "), t: cho[0].t, d: cho[0].d, goc: cho });
      return o;
    };
    function cum(tu) {
      const W = khoi(tu), N = W.length, B = Array(N + 1).fill(null);
      B[0] = { c: 0 };
      for (let j = 1; j <= N; j++)
        for (let i = j - 1; i >= 0 && j - i <= 14; i--) {
          const ws = W.slice(i, j);
          let x = xep(ws);
          if (!x) { if (ws.length > 1) break; x = { c: 40, d: [ws] }; }   // một từ dài hơn cả dòng
          const n = dai(ws), giay = (j < N ? W[j].t : W[j - 1].t + W[j - 1].d + 0.35) - W[i].t;
          let c = B[i].c + x.c + 3 + (Math.max(0, TOT - n) ** 2 / TOT) * 0.35 + Math.max(0, TOI - giay) * 14
            + (ws.length === 1 && n < 9 && N > 1 ? 12 : 0) + Math.max(0, n / Math.max(giay, 0.1) - 18) * 0.9;
          if (j < N) { const d = dinh(W[j - 1], W[j], W[j - 2]); c += d >= 20 ? d * 2 : d; }   // cắt số giữa HAI cụm tệ hơn xuống dòng trong một cụm
          for (let k = i; k < j - 1; k++) c += HET.test(W[k].w) ? 7 : /[,;:]$/.test(W[k].w) ? 1.5 : 0;
          if (!B[j] || c < B[j].c) B[j] = { c, i, d: x.d };
        }
      const o = [];
      for (let j = N; j > 0; j = B[j].i) o.unshift({ dong: B[j].d.map((h) => h.flatMap((u) => u.goc)) });
      return o;
    }
    return { cum, dinh };
  }
  R.CHIA = { tao, boDau };
  if (typeof module !== "undefined") module.exports = R.CHIA;
})(typeof window !== "undefined" ? window : globalThis);
