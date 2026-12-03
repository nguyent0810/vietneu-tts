const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");

const source = fs.readFileSync("hyperframes_short/compositions/longform.js", "utf8");
const start = source.indexOf("  function addLookVignette(");
const end = source.indexOf('\n  ["full", "depth"].forEach', start);
assert(start >= 0 && end > start, "addLookVignette must exist before the layout wrapper");
const sandbox = {};
vm.runInNewContext(source.slice(start, end), sandbox);
const add = sandbox.addLookVignette;

function node(tag, cls) {
  return { tag, className: cls, children: [], dataset: {}, style: { props: {}, setProperty(k, v) { this.props[k] = v; } },
    get firstChild() { return this.children[0] || null; },
    insertBefore(child, ref) { const k = ref ? this.children.indexOf(ref) : this.children.length; this.children.splice(k, 0, child); return child; },
    appendChild(child) { this.children.push(child); return child; } };
}
const mk = (tag, cls) => node(tag, cls);
const clips = { mediaclip3: node("img"), mediaclip4: node("img") };
clips.mediaclip3.dataset.lookVig = "0.22";

const inner = node("div");
inner.appendChild(node("div", "lf-full-shade"));
inner.appendChild(node("div", "caption"));
const d = add(inner, { sentence_id: 3, media: {} }, (id) => clips[id] || null, mk);
assert.equal(inner.children[0], d, "vignette goes first (below text/labels)");
assert.equal(d.style.props["--vig"], "0.22");
const cont = node("div");
assert(add(cont, { sentence_id: 5, media_cont: 3 }, (id) => clips[id] || null, mk), "held lines keep the vignette");
const plain = node("div");
plain.appendChild(node("div", "caption"));
assert.equal(add(plain, { sentence_id: 4, media: {} }, (id) => clips[id] || null, mk), null);
assert.equal(plain.children.length, 1, "media without data-look-vig gets no vignette element");
console.log("look vignette DOM regression passed");
