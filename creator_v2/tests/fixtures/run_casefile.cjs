// Run casefile.js scene builders in an isolated VM with a stub DOM and a recording gsap (no browser).
// argv: <engine dir> <CASE json>. Prints what each scene node shows and which tweens touch it.
const fs = require("fs");
const path = require("path");
const vm = require("vm");
const [dir, caseJson] = process.argv.slice(2);

class Node {
  constructor(tag) { this.tag = tag; this.className = ""; this.children = []; this.parent = null; this.gsap = {};
    this.style = {setProperty() {}}; this.classList = {add: (c) => { this.className += " " + c; }, remove() {}}; this._text = ""; }
  set innerHTML(v) { this._text = String(v); this.children = []; }
  get innerHTML() { return this._text; }
  set textContent(v) { this._text = String(v); this.children = []; }
  get textContent() { return this._text; }
  appendChild(c) { c.parent = this; this.children.push(c); return c; }
  removeChild(c) { this.children = this.children.filter((x) => x !== c); }
  setAttribute() {}
  querySelector() { return new Node("stub"); }
  querySelectorAll() { return []; }
  getTotalLength() { return 100; }
  getBoundingClientRect() { return {width: 100, height: 100, top: 0, left: 0}; }
}
const byId = {};
const get = (k) => (byId[k] ||= new Node(k));
const root = new Node("html");
const document = {documentElement: root, head: new Node("head"), createElement: (t) => new Node(t),
  createElementNS: (_, t) => new Node(t), querySelector: get, getElementById: get};
const calls = [];
const timeline = () => {
  const t = {};
  for (const m of ["set", "to", "fromTo"]) t[m] = (target, a, b, c) => {
    const vars = m === "fromTo" ? b : a, at = m === "fromTo" ? c : b;
    for (const x of Array.isArray(target) ? target : [target]) calls.push({target: x, vars, at, m});
    return t;
  };
  return t;
};
const gsap = {timeline, set: (target, vars) => { for (const x of [].concat(target)) if (x && x.gsap) Object.assign(x.gsap, vars); }};
const window = {CASE: JSON.parse(caseJson)};
const context = vm.createContext({window, document, gsap, console,
  getComputedStyle: () => ({color: "rgb(0,0,0)", getPropertyValue: () => "#e2402d"}),
  makeBeat: () => ({SLAM: {}, beat: () => {}})});
vm.runInContext(fs.readFileSync(path.join(dir, "casefile.js"), "utf8"), context, {timeout: 5000});

const all = [];
const walk = (n, scene) => { all.push([n, scene]); n.children.forEach((c) => walk(c, scene)); };
get("#stage").children.forEach((d, i) => walk(d, i));
const ids = new Map(all.map(([n], i) => [n, i]));
const nodes = all.map(([n, scene], id) => ({id, scene, parent: ids.has(n.parent) ? ids.get(n.parent) : null,
  cls: n.className, text: n.textContent, opacity: n.style.opacity ?? null, y: n.gsap.y ?? null}));
const tweens = calls.filter((c) => ids.has(c.target)).map((c) => ({id: ids.get(c.target), m: c.m, at: c.at ?? null,
  opacity: c.vars.opacity ?? null, y: c.vars.y ?? null}));
// Play every onUpdate tween at a few points and read the text it writes.
const running = [];
for (const c of calls.filter((c) => c.vars && c.vars.onUpdate)) {
  const keys = Object.keys(c.target).filter((k) => typeof c.vars[k] === "number"), from = {...c.target};
  for (const p of [0, 0.3, 0.7, 1]) {
    keys.forEach((k) => { c.target[k] = from[k] + (c.vars[k] - from[k]) * p; });
    const before = all.map(([n]) => n.textContent);
    c.vars.onUpdate();
    all.forEach(([n, scene], i) => { if (n.textContent !== before[i] || /(^| )count( |$)/.test(n.className)) running.push({scene, p, text: n.textContent}); });
  }
}
process.stdout.write(JSON.stringify({nodes, tweens, running}));
