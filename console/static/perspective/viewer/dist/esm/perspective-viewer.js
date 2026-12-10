var it = Object.defineProperty;
var k = (e, t) => {
  for (var n in t)
    it(e, n, { get: t[n], enumerable: !0 });
};

// ../../node_modules/.pnpm/regular-layout@0.8.1/node_modules/regular-layout/dist/chunk-WTA3DQJQ.js
var J = { type: "split-layout", orientation: "horizontal", sizes: [], children: [] }, M = Object.freeze({ CUSTOM_EVENT_NAME_PREFIX: "regular-layout", CHILD_ATTRIBUTE_NAME: "name", MIN_DRAG_DISTANCE: 10, SHOULD_ROUND: !1, OVERLAY_CLASSNAME: "overlay", MINIMUM_REDISTRIBUTION_SIZE_THRESHOLD: 0.15, SPLIT_EDGE_TOLERANCE: 0.33, SPLIT_ROOT_EDGE_TOLERANCE: 0.03, GRID_TRACK_COLLAPSE_TOLERANCE: 1e-3, OVERLAY_DEFAULT: "absolute", GRID_DIVIDER_SIZE: 6, GRID_DIVIDER_CHECK_TARGET: !0, GRID_DIVIDER_TOUCH_RESIZE: !0 });
function ot(e, t, n) {
  return (t.length === 0 || Math.abs(n - t[t.length - 1]) > e.GRID_TRACK_COLLAPSE_TOLERANCE) && t.push(n), t;
}
function st(e, t) {
  return t.sort((n, r) => n - r).reduce(ot.bind(void 0, e), []);
}
function B(e, t, n, r, _) {
  if (e.type === "tab-layout") return [n, r];
  let i = [n, r];
  if (e.orientation === t) {
    let o = n, s = r - n;
    for (let a = 0; a < e.children.length; a++) {
      let u = e.sizes[a], d = o + u * s;
      i.push(...B(e.children[a], t, o, d, _)), o = d;
    }
  } else for (let o of e.children) i.push(...B(o, t, n, r, _));
  return st(_, i);
}
function O(e, t, n) {
  let r = t.findIndex((_) => Math.abs(_ - n) < e.GRID_TRACK_COLLAPSE_TOLERANCE);
  return r === -1 ? 0 : r;
}
function Q(e, t, n, r, _, i, o, s) {
  if (e.type === "tab-layout") {
    let b = e.selected ?? 0, p = O(s, t, r), I = O(s, t, _), S = O(s, n, i), X = O(s, n, o);
    return e.tabs.map((D, _t) => ({ child: D, colStart: p, colEnd: I, rowStart: S, rowEnd: X, zIndex: e.tabs.length > 1 && _t === b ? 1 : void 0 }));
  }
  let { children: a, sizes: u, orientation: d } = e, c = d === "horizontal", l = c ? r : i, g = c ? _ - r : o - i, f = [];
  for (let b = 0; b < a.length; b++) {
    let p = l + u[b] * g;
    c ? f.push(...Q(a[b], t, n, l, p, i, o, s)) : f.push(...Q(a[b], t, n, r, _, l, p, s)), l = p;
  }
  return f;
}
var ee = (e, t) => `:host ::slotted(*){display:none}:host{display:grid;grid-template-rows:${e};grid-template-columns:${t}}`, z = (e, t, n, r, _) => `:host ::slotted([${e.CHILD_ATTRIBUTE_NAME}="${t}"]){display:flex;grid-column:${r};grid-row:${n}${_ === void 0 ? "" : `;z-index:${_}`}}`;
function R(e, t, n = M) {
  if (e.type === "tab-layout") {
    let c = e.selected ?? 0, l = e.tabs.length > 1;
    return [ee("100%", "100%"), ...e.tabs.map((g, f) => z(n, g, "1", "1", l && f === c ? 1 : void 0))].join(`
`);
  }
  let r = (c) => c.slice(0, -1).map((l, g) => c[g + 1] - l).map((l) => `${n.SHOULD_ROUND ? Math.round(l * 100) : l * 100}fr`).join(" "), _ = B(e, "horizontal", 0, 1, n), i = r(_), o = B(e, "vertical", 0, 1, n), s = r(o), a = (c, l) => l - c === 1 ? `${c + 1}` : `${c + 1} / ${l + 1}`, u = Q(e, _, o, 0, 1, 0, 1, n), d = [ee(s, i)];
  for (let c of u) {
    let l = a(c.colStart, c.colEnd), g = a(c.rowStart, c.rowEnd);
    d.push(z(n, c.child, g, l, c.zIndex)), c.child === t?.[1] && (d.push(z(n, t[0], g, l)), d.push(`:host ::slotted([${n.CHILD_ATTRIBUTE_NAME}=${t[0]}]){z-index:2}`));
  }
  return d.join(`
`);
}
function at(e, t = M) {
  return [ee("100%", "100%"), z(t, e, "1", "1")].join(`
`);
}
var ct = { row_start: 0, row_end: 1, col_start: 0, col_end: 1 };
function T(e, t, n, r = null) {
  return Ce(e, t, n, r);
}
function Ce(e, t, n, r, _ = null, i = structuredClone(ct), o = []) {
  if (e < 0 || t < 0 || e > 1 || t > 1) return null;
  if (n.type === "tab-layout") {
    let f = n.selected ?? 0, b = i.col_end - i.col_start, p = i.row_end - i.row_start;
    return { type: "layout-path", layout: n, slot: n.tabs[f], path: o, view_window: i, is_edge: !1, column: e, row: t, column_offset: (e - i.col_start) / b, row_offset: (t - i.row_start) / p, orientation: _ || "horizontal" };
  }
  let s = n.orientation === "vertical", a = s ? t : e, u = s ? "row_start" : "col_start", d = s ? "row_end" : "col_end", c = s ? r?.rect?.height : r?.rect?.width, l = i[u], g = i[d] - i[u];
  for (let f = 0; f < n.children.length; f++) {
    let b = l + g * n.sizes[f];
    if (r && c) {
      let p = r.size / c;
      if (Math.abs(a - b) < p) return { path: [...o, f], type: n.orientation, view_window: { ...i, [u]: l, [d]: b } };
    }
    if (a >= l && (a < b || f === n.children.length - 1)) return Ce(e, t, n.children[f], r, n.orientation, { ...i, [u]: l, [d]: b }, [...o, f]);
    l = b;
  }
  return null;
}
function U(e, t) {
  if (e.type === "tab-layout") {
    if (e.tabs.includes(t)) {
      let o = e.tabs.filter((s) => s !== t);
      return o.length === 0 ? structuredClone(J) : { type: "tab-layout", tabs: o };
    }
    return structuredClone(e);
  }
  let n = structuredClone(e), r = n.children.findIndex((o) => o.type === "tab-layout" ? o.tabs.includes(t) : !1);
  if (r !== -1) {
    let o = n.children[r];
    if (o.tabs.length === 1) {
      let s = n.children.filter((u, d) => d !== r), a = lt(n.sizes, r);
      if (s.length === 1) return s[0];
      n.children = s, n.sizes = a;
    } else o.tabs.splice(o.tabs.indexOf(t), 1), o.selected && o.selected >= o.tabs.length && o.selected--;
    return n;
  }
  let _ = !1, i = n.children.map((o) => {
    if (o.type === "split-layout") {
      let s = U(o, t);
      return s !== o && (_ = !0), s;
    }
    return o;
  });
  return _ && (n.children = i), n;
}
function lt(e, t) {
  let n = [], r = e[t], _ = 0;
  for (let i = 0; i < e.length; i++) i !== t && (_ += e[i]);
  for (let i = 0; i < e.length; i++) if (i !== t) {
    let o = e[i] / _;
    n.push(e[i] + r * o);
  }
  return n;
}
function A(e, t, n, r) {
  let _ = (c) => ({ type: "tab-layout", tabs: [c] });
  if (n.length === 0) {
    if (e.type === "tab-layout") return { type: "tab-layout", tabs: [t, ...e.tabs] };
    if (r) return { type: "split-layout", orientation: r, children: [_(t), e], sizes: [0.5, 0.5] };
    {
      let c = [...e.children, _(t)], l = [...e.sizes, Z(c.length)];
      return { ...e, children: c, sizes: N(l) };
    }
  }
  let [i, ...o] = n;
  if (r && o.length === 0) {
    if (e.type === "split-layout" && e.orientation === r) {
      let l = [...e.children];
      l.splice(i, 0, _(t));
      let g = [...e.sizes];
      return g.splice(i, 0, Z(l.length)), { ...e, children: l, sizes: N(g) };
    }
    let c = i === 0 ? [_(t), e] : [e, _(t)];
    return { type: "split-layout", orientation: r, children: c, sizes: [0.5, 0.5] };
  }
  if (e.type === "tab-layout") {
    if (o.length === 0 && r === void 0 && i >= 0 && i <= e.tabs.length) {
      let c = [...e.tabs];
      return c.splice(i, 0, t), { ...e, tabs: c };
    }
    return A({ type: "split-layout", orientation: r || "horizontal", children: [e], sizes: [1] }, t, n, r);
  }
  if (o.length === 0 || i === e.children.length) {
    if (r && e.children[i]) {
      let g = { type: "split-layout", orientation: r, children: [_(t), e.children[i]], sizes: [0.5, 0.5] }, f = [...e.children];
      return f[i] = g, { ...e, children: f, sizes: N(e.sizes) };
    }
    let c = [...e.children];
    c.splice(i, 0, _(t));
    let l = [...e.sizes];
    return l.splice(i, 0, Z(c.length)), { ...e, children: c, sizes: N(l) };
  }
  let s = e.children[i], a = s.type === "tab-layout" && o.length > 0 && r !== void 0 ? e.orientation === "horizontal" ? "vertical" : "horizontal" : r, u = A(s, t, o, a), d = [...e.children];
  return d[i] = u, { ...e, children: d };
}
function Z(e) {
  return 1 / Math.max(1, e - 1);
}
function N(e) {
  let t = e.reduce((n, r) => n + r, 0);
  return !Number.isFinite(t) || t <= 0 ? e.map(() => 1 / e.length) : e.map((n) => n / t);
}
function Y(e, t, n, r = M) {
  let _ = structuredClone(e), i = _, o = { horizontal: n || 0, vertical: n || 0 };
  for (let s = 0; s < t.length - 1; s++) i.type === "split-layout" && (o[i.orientation] /= i.sizes[t[s]], i = i.children[t[s]]);
  if (i.type === "split-layout") if (n === void 0) i.sizes = i.sizes.map((s) => 1 / i.sizes.length);
  else {
    let s = o[i.orientation], a = t[t.length - 1];
    a < i.sizes.length - 1 && (i.sizes = ut(r, i.sizes, a, s));
  }
  return _;
}
function ut(e, t, n, r) {
  let _ = [...t], i = 0;
  for (let s = 0; s <= n; s++) i += t[s];
  let o = 0;
  for (let s = n + 1; s < t.length; s++) o += t[s];
  r = Math.sign(r) * Math.min(Math.abs(r), (1 - e.MINIMUM_REDISTRIBUTION_SIZE_THRESHOLD) * (r > 0 ? i : o));
  for (let s = 0; s <= n; s++) {
    let a = t[s] / i;
    _[s] = t[s] - r * a;
  }
  for (let s = n + 1; s < t.length; s++) {
    let a = t[s] / o;
    _[s] = t[s] + r * a;
  }
  return _;
}
function Ie(e, t, n, r) {
  let _ = parseFloat(n.paddingLeft), i = parseFloat(n.paddingTop), o = t.width - _ - parseFloat(n.paddingRight), s = t.height - i - parseFloat(n.paddingBottom), a = _ + e.col_start * o, u = i + e.row_start * s, d = (e.col_end - e.col_start) * o, c = (e.row_end - e.row_start) * s;
  if (r) {
    let l = parseFloat(r.marginTop), g = parseFloat(r.marginRight), f = parseFloat(r.marginBottom), b = parseFloat(r.marginLeft);
    d -= b + g, c -= l + f;
  }
  return { x: a, y: u, width: d, height: c };
}
function dt(e, t, n, r, _ = M, i) {
  if (!r) return `:host ::slotted([${_.CHILD_ATTRIBUTE_NAME}="${e}"]){display:none;}`;
  let o = Ie(r.view_window, t, n, i), s = `display:flex;position:absolute!important;z-index:2;top:${o.y}px;left:${o.x}px;height:${o.height}px;width:${o.width}px;`;
  return `::slotted([${_.CHILD_ATTRIBUTE_NAME}="${e}"]){${s}}`;
}
function te(e) {
  if (e.type === "tab-layout") return e.selected = e.selected || 0, e;
  let t = [], n = [];
  for (let r = 0; r < e.children.length; r++) {
    let _ = e.children[r], i = e.sizes[r], o = te(_);
    if (o.type === "split-layout" && o.orientation === e.orientation) for (let s = 0; s < o.children.length; s++) t.push(o.children[s]), n.push(o.sizes[s] * i);
    else t.push(o), n.push(i);
  }
  return t.length === 1 ? t[0] : { type: "split-layout", orientation: e.orientation, children: t, sizes: n };
}
function gt(e, t) {
  return Se(e, t, []);
}
function Se(e, t, n) {
  if (t.type === "tab-layout") return t.tabs.includes(e) ? n : null;
  for (let r = 0; r < t.children.length; r++) {
    let _ = Se(e, t.children[r], [...n, r]);
    if (_) return _;
  }
  return null;
}
function ft(e) {
  let t = {};
  return Ee(e, t, [], null, { row_start: 0, row_end: 1, col_start: 0, col_end: 1 }), t;
}
function Ee(e, t, n, r, _) {
  if (e.type === "tab-layout") {
    let d = e.selected ?? 0, c = e.tabs[d], l = (_.col_start + _.col_end) / 2, g = (_.row_start + _.row_end) / 2;
    t[c] = { type: "layout-path", layout: e, slot: c, path: n, view_window: _, is_edge: !1, column: l, row: g, column_offset: 0.5, row_offset: 0.5, orientation: r || "horizontal" };
    return;
  }
  let i = e.orientation === "vertical", o = i ? "row_start" : "col_start", s = i ? "row_end" : "col_end", a = _[o], u = _[s] - _[o];
  for (let d = 0; d < e.children.length; d++) {
    let c = a + u * e.sizes[d], l = { ..._, [o]: a, [s]: c };
    Ee(e.children[d], t, [...n, d], e.orientation, l), a = c;
  }
}
var bt = class {
  constructor(e, t, n) {
    this.S = e, this.P = t, this.g = n;
  }
  #n = !1;
  #e = [];
  #t = null;
  #r = 0;
  run(e, t, n) {
    return new Promise((r, _) => {
      this.#e.push({ layout: e, fn: t, overlay: n, resolve: r, reject: _ }), this.#n || this.#_();
    });
  }
  resume() {
    if (this.#t) {
      let e = this.#t;
      this.#t = null, e();
    }
  }
  cancelPending() {
    this.#r++;
    let e = this.#e;
    this.#e = [];
    for (let t of e) t.resolve();
  }
  async #_() {
    this.#n = !0;
    try {
      for (; this.#e.length > 0; ) {
        let e = this.#e;
        this.#e = [];
        let t = this.#r, n = e[e.length - 1];
        this.#i(n.layout, n.overlay) || await new Promise((_) => {
          this.#t = _;
        });
        let r = t !== this.#r;
        for (let _ of e) try {
          r || _.fn(), _.resolve();
        } catch (i) {
          _.reject(i);
        }
      }
    } finally {
      this.#n = !1;
    }
  }
  #i(e, t) {
    this.g?.();
    let n = { calculatePresizePaths: () => ft(e), overlay: t }, r = new CustomEvent(this.P, { cancelable: !0, detail: n });
    return this.S.dispatchEvent(r);
  }
};
function xe(e, t, n, r, _, i, o = M) {
  if (e < o.SPLIT_ROOT_EDGE_TOLERANCE) return F(n, r, _, [0], !0, "horizontal");
  if (e > 1 - o.SPLIT_ROOT_EDGE_TOLERANCE) return F(n, r, _, _.path.length > 0 ? _.path : [1], !1, "horizontal");
  if (t < o.SPLIT_ROOT_EDGE_TOLERANCE) return F(n, r, _, [0], !0, "vertical");
  if (t > 1 - o.SPLIT_ROOT_EDGE_TOLERANCE) return F(n, r, _, _.path.length > 0 ? _.path : [1], !1, "vertical");
  let s = _.column_offset < o.SPLIT_EDGE_TOLERANCE || _.column_offset > 1 - o.SPLIT_EDGE_TOLERANCE, a = _.row_offset < o.SPLIT_EDGE_TOLERANCE || _.row_offset > 1 - o.SPLIT_EDGE_TOLERANCE;
  if (s && a) {
    let u = Math.abs(_.column_offset - 0.5), d = Math.abs(_.row_offset - 0.5), c = (i?.width || 1) * (_.view_window.col_end - _.view_window.col_start), l = (i?.height || 1) * (_.view_window.row_end - _.view_window.row_start), g = c / 2 - u * c < l / 2 - d * l;
    return G(n, r, _, g ? _.column_offset < o.SPLIT_EDGE_TOLERANCE : _.row_offset < o.SPLIT_EDGE_TOLERANCE, g ? "horizontal" : "vertical");
  }
  return s ? G(n, r, _, _.column_offset < o.SPLIT_EDGE_TOLERANCE, "horizontal") : a ? G(n, r, _, _.row_offset < o.SPLIT_EDGE_TOLERANCE, "vertical") : { ..._, path: [..._.path, 0] };
}
function F(e, t, n, r, _, i) {
  return G(e, t, { ...n, path: r, orientation: i }, _, i);
}
function G(e, t, n, r, _) {
  let i;
  if (n.orientation === _) if (n.path.length === 0) i = [r ? 0 : 1];
  else {
    let a = n.path[n.path.length - 1];
    i = [...n.path.slice(0, -1), r ? a : a + 1];
  }
  else i = [...n.path, r ? 0 : 1];
  let o = A(e, t, i, _), s = pt(o, i);
  return { ...n, path: i, slot: n.slot, is_edge: !0, orientation: _, view_window: s };
}
function pt(e, t) {
  let n = { row_start: 0, row_end: 1, col_start: 0, col_end: 1 }, r = e;
  for (let _ of t) {
    if (r.type === "tab-layout") break;
    let i = Math.min(_, r.children.length - 1), o = r.orientation === "vertical", s = o ? "row_start" : "col_start", a = o ? "row_end" : "col_end", u = n[a] - n[s], d = r.sizes.slice(0, i).reduce((c, l) => c + l * u, n[s]);
    n = { ...n, [s]: d, [a]: d + u * r.sizes[i] }, r = r.children[i];
  }
  return n;
}
var wt = class {
  constructor(e) {
    this.p = e;
  }
  async set(e, { slot: t }, n = this.p.physics.OVERLAY_CLASSNAME, r = this.p.physics.OVERLAY_DEFAULT) {
    let _ = this.p, i = U(_.panel, t), o = `:scope > [${_.physics.CHILD_ATTRIBUTE_NAME}="${t}"]`, s = _.querySelector(o);
    s && s.classList.add(n);
    let [a, u, d, c] = _.relativeCoordinates(e, !0), l = T(a, u, i);
    l && (l = xe(a, u, i, t, l, d, _.physics));
    let g = l ? { slot: t, path: l } : null;
    await _.presizeQueue.run(i, () => {
      if (r === "grid" && l) {
        let p = [t, l?.slot], I = R(i, p, _.physics);
        _.stylesheet.replaceSync(I);
      } else if (r === "absolute") {
        let p = R(i, void 0, _.physics);
        for (; s?.tagName === "SLOT" && s; ) s = s.assignedElements()[0];
        let I = s ? getComputedStyle(s) : void 0, S = dt(t, d, c, l, _.physics, I);
        _.stylesheet.replaceSync([p, S].join(`
`));
      }
    }, g);
    let f = `${_.physics.CUSTOM_EVENT_NAME_PREFIX}-before-update`, b = new CustomEvent(f, { detail: i });
    _.dispatchEvent(b);
  }
  async clear(e, { slot: t }, n = this.p.physics.OVERLAY_CLASSNAME) {
    let r = this.p, _ = `:scope > [${r.physics.CHILD_ATTRIBUTE_NAME}="${t}"]`, i = r.querySelector(_), o = r.panel;
    if (e !== null) {
      let s = U(r.panel, t), [a, u, d] = r.relativeCoordinates(e, !1), c = T(a, u, s);
      if (c) {
        let l = xe(a, u, s, t, c, d, r.physics), g = l.is_edge ? l.orientation : void 0;
        o = A(s, t, l.path, g);
      }
    }
    await r.restore(o), i?.classList.remove(n);
  }
}, ke = class extends HTMLElement {
  s;
  n;
  i;
  a;
  d;
  u;
  h;
  o;
  t;
  l;
  E;
  f;
  L;
  constructor() {
    super(), this.t = M, this.n = structuredClone(J), this.i = this.n, this.s = this.attachShadow({ mode: "open" }), this.s.innerHTML = "<slot></slot>", this.a = new CSSStyleSheet(), this.d = new CSSStyleSheet(), this.h = !1;
    let e = `${this.t.CUSTOM_EVENT_NAME_PREFIX}-before-resize`;
    this.l = new bt(this, e, () => {
      this.o = void 0;
    }), this.E = new wt(this.create_overlay_host()), this.s.adoptedStyleSheets = [this.a, this.d];
  }
  connectedCallback() {
    this.L ??= new ResizeObserver(() => {
      this.o = void 0;
    }), this.L.observe(this), this.addEventListener("dblclick", this.onDblClick), this.addEventListener("pointerdown", this.onPointerDown), this.addEventListener("pointerup", this.onPointerUp), this.addEventListener("pointermove", this.onPointerMove), this.addEventListener("pointercancel", this.onPointerCancel), this.addEventListener("lostpointercapture", this.onPointerCancel), this.update_touch_listener();
  }
  disconnectedCallback() {
    this.L?.disconnect(), this.removeEventListener("dblclick", this.onDblClick), this.removeEventListener("pointerdown", this.onPointerDown), this.removeEventListener("pointerup", this.onPointerUp), this.removeEventListener("pointermove", this.onPointerMove), this.removeEventListener("pointercancel", this.onPointerCancel), this.removeEventListener("lostpointercapture", this.onPointerCancel), this.update_touch_listener();
  }
  calculateIntersect = (e) => {
    let [t, n, r] = this.relativeCoordinates(e, !1);
    return T(t, n, this.n);
  };
  calculatePath = (e) => gt(e, this.n);
  setOverlayState = async (e, t, n, r) => {
    await this.E.set(e, t, n, r);
  };
  clearOverlayState = async (e, t, n) => {
    await this.E.clear(e, t, n);
  };
  insertPanel = async (e, t = [], n) => {
    let r;
    typeof n == "boolean" && n ? r = "horizontal" : typeof n == "string" && (r = n), await this.restore(A(this.i, e, t, r));
  };
  removePanel = async (e) => {
    await this.restore(U(this.i, e));
  };
  select = async (e) => {
    let t = structuredClone(this.i), n = this.getPanel(e, t);
    if (!n) return;
    let r = n.tabs.indexOf(e);
    r !== -1 && n.selected !== r && (n.selected = r, await this.restore(t));
    let _ = `${this.t.CUSTOM_EVENT_NAME_PREFIX}-select`;
    this.dispatchEvent(new CustomEvent(_, { detail: { name: e } }));
  };
  getPanel = (e, t = this.n) => {
    if (t.type === "tab-layout") return t.tabs.includes(e) ? t : null;
    for (let n of t.children) {
      let r = this.getPanel(e, n);
      if (r) return r;
    }
    return null;
  };
  clear = async () => {
    await this.restore(J);
  };
  maximize = async (e) => {
    if (!this.getPanel(e, this.i)) return;
    let t = { type: "tab-layout", tabs: [e], selected: 0 };
    await this.l.run(t, () => {
      this.f = e, this.a.replaceSync(at(e, this.t));
    });
  };
  minimize = async () => {
    this.f !== void 0 && await this.l.run(this.i, () => {
      this.f = void 0, this.a.replaceSync(R(this.n, void 0, this.t));
    });
  };
  restoreSync = (e, t = !1) => {
    this.l.cancelPending(), this.o = void 0, this.f = void 0, this.n = t ? e : te(e), this.i = this.n;
    let n = R(this.n, void 0, this.t);
    this.a.replaceSync(n);
    let r = `${this.t.CUSTOM_EVENT_NAME_PREFIX}-update`, _ = new CustomEvent(r, { detail: this.n });
    this.dispatchEvent(_);
  };
  restore = async (e, t = !1) => {
    let n = t ? e : te(e);
    this.i = n, await this.l.run(n, () => {
      this.f = void 0, this.n = n;
      let r = R(this.n, void 0, this.t);
      this.a.replaceSync(r);
      let _ = `${this.t.CUSTOM_EVENT_NAME_PREFIX}-update`, i = new CustomEvent(_, { detail: this.n });
      this.dispatchEvent(i);
    });
  };
  resumeResize = () => {
    this.l.resume();
  };
  save = () => structuredClone(this.n);
  restorePhysics(e) {
    this.t = Object.freeze({ ...this.t, ...e }), this.update_touch_listener();
  }
  savePhysics() {
    return this.t;
  }
  relativeCoordinates = (e, t = !0) => {
    (t || !this.o) && (this.o = { box: this.getBoundingClientRect(), style: getComputedStyle(this) });
    let n = this.o.box, r = this.o.style, _ = parseFloat(r.paddingLeft), i = parseFloat(r.paddingTop), o = n.width - _ - parseFloat(r.paddingRight), s = n.height - i - parseFloat(r.paddingBottom), a = e.clientX - n.left - _, u = e.clientY - n.top - i, d = Math.max(0, Math.min(1, a / o)), c = Math.max(0, Math.min(1, u / s));
    return [d, c, n, r];
  };
  realCoordinates = (e, t) => {
    this.o || (this.o = { box: this.getBoundingClientRect(), style: getComputedStyle(this) });
    let n = this.o.box, r = this.o.style, _;
    t && (_ = getComputedStyle(t));
    let i = Ie(e, n, r, _);
    return new DOMRect(n.left + i.x, n.top + i.y, i.width, i.height);
  };
  diffCoordinates = (e, t) => {
    let [n, r, _] = this.relativeCoordinates(e, !1), i = (n - t.column) * _.width, o = (r - t.row) * _.height;
    return Math.sqrt(i ** 2 + o ** 2);
  };
  create_overlay_host() {
    let e = this;
    return { get panel() {
      return e.i;
    }, get physics() {
      return e.t;
    }, get stylesheet() {
      return e.a;
    }, get presizeQueue() {
      return e.l;
    }, relativeCoordinates: (t, n) => e.relativeCoordinates(t, n), restore: (t, n) => e.restore(t, n), querySelector: (t) => e.querySelector(t), dispatchEvent: (t) => e.dispatchEvent(t) };
  }
  onDblClick = async (e) => {
    let [t, n, r] = this.relativeCoordinates(e, !1), _ = T(t, n, this.n, { rect: r, size: this.t.GRID_DIVIDER_SIZE });
    if (_?.type === "horizontal" || _?.type === "vertical") {
      let i = Y(this.i, _.path, void 0);
      await this.restore(i, !0);
    }
  };
  hit_divider(e, t) {
    if (this.t.GRID_DIVIDER_CHECK_TARGET && t !== this) return null;
    let [n, r, _] = this.relativeCoordinates(e), i = this.t.GRID_DIVIDER_SIZE, o = T(n, r, this.n, { rect: _, size: i });
    return o && o.type !== "layout-path" ? [o, n, r] : null;
  }
  update_touch_listener() {
    this.isConnected && this.t.GRID_DIVIDER_TOUCH_RESIZE ? this.addEventListener("touchstart", this.onTouchStart, { passive: !1 }) : this.removeEventListener("touchstart", this.onTouchStart);
  }
  onTouchStart = (e) => {
    let t = e.changedTouches[0];
    e.cancelable && t && this.hit_divider(t, e.target) && e.preventDefault();
  };
  onPointerDown = (e) => {
    if (e.button !== 0) return;
    let t = this.hit_divider(e, e.target);
    t && (this.u = [...t, e.pointerId], this.setPointerCapture(e.pointerId), e.preventDefault());
  };
  onPointerCancel = async (e) => {
    this.u?.[3] === e.pointerId && (this.u = void 0, await this.restore(this.i, !0));
  };
  onPointerMove = async (e) => {
    if (this.u) {
      let [i, o] = this.relativeCoordinates(e, !1), [{ path: s, type: a }, u, d] = this.u, c = a === "horizontal" ? u - i : d - o, l = Y(this.n, s, c);
      await this.l.run(l, () => {
        this.a.replaceSync(R(l, void 0, this.t));
      });
    }
    if (this.t.GRID_DIVIDER_CHECK_TARGET && e.target !== this) {
      this.h && (this.h = !1, this.d.replaceSync(""));
      return;
    }
    let [t, n, r] = this.relativeCoordinates(e, !1), _ = T(t, n, this.n, { rect: r, size: this.t.GRID_DIVIDER_SIZE });
    _?.type === "vertical" ? (this.d.replaceSync(":host{cursor:row-resize"), this.h = !0) : _?.type === "horizontal" ? (this.d.replaceSync(":host{cursor:col-resize"), this.h = !0) : this.h && (this.h = !1, this.d.replaceSync(""));
  };
  onPointerUp = async (e) => {
    let t = this.u;
    if (t) {
      this.u = void 0, this.releasePointerCapture(e.pointerId);
      let [n, r] = this.relativeCoordinates(e, !1), [{ path: _, type: i }, o, s] = t, a = i === "horizontal" ? o - n : s - r, u = Y(this.i, _, a);
      await this.restore(u, !0);
    }
  };
}, mt = `
:host{box-sizing:border-box;flex-direction:column;pointer-events:none}
[part~="titlebar"]{height:24px;flex-shrink:0;user-select:none;overflow:hidden;touch-action:none}
[part~="container"]{flex:1 1 auto;min-height:0;pointer-events:auto}
[part~="title"]{flex:1 1 auto;pointer-events:none}
[part~="close"]{align-self:stretch}
:host([inactive]) [part~="container"]{display:none}
.tabs{display:grid;width:100%;height:100%}
.tabs slot[name="tab"]{display:grid;grid-row:1;pointer-events:auto}
.tabs regular-layout-tab{display:flex;overflow:hidden}
`, ht = `
	<div part="titlebar"><div class="tabs" part="titlebar-track"><slot name="tab"><regular-layout-tab></regular-layout-tab></slot></div></div>
	<div part="container"><slot></slot></div>
`, yt = (e) => `"${e.replace(/[\\"\n]/g, (t) => t === `
` ? "\\A " : `\\${t}`)}"`, vt = (e) => `--regular-layout-${globalThis.CSS.escape(e)}--title`, Re = class extends HTMLElement {
  s;
  v;
  b;
  e;
  _;
  T;
  r = null;
  connectedCallback() {
    this.v ??= new CSSStyleSheet(), this.v.replaceSync(mt), this.b ??= new CSSStyleSheet(), this.s ??= this.attachShadow({ mode: "open" }), this.s.adoptedStyleSheets = [this.v, this.b], this.s.innerHTML = ht, this.e = this.parentElement, this._ = this.s.children[0], this.T = this._.querySelector("regular-layout-tab"), this._.addEventListener("pointerdown", this.onPointerDown), this.addEventListener("pointermove", this.onPointerMove), this.addEventListener("pointerup", this.onPointerUp), this.addEventListener("pointercancel", this.onPointerCancel), this.addEventListener("lostpointercapture", this.onPointerCancel), this.e.addEventListener("regular-layout-update", this.drawTabs), this.e.addEventListener("regular-layout-before-update", this.drawTabs);
  }
  disconnectedCallback() {
    this._.removeEventListener("pointerdown", this.onPointerDown), this.removeEventListener("pointermove", this.onPointerMove), this.removeEventListener("pointerup", this.onPointerUp), this.removeEventListener("pointercancel", this.onPointerCancel), this.removeEventListener("lostpointercapture", this.onPointerCancel), this.e.removeEventListener("regular-layout-update", this.drawTabs), this.e.removeEventListener("regular-layout-before-update", this.drawTabs);
  }
  onPointerDown = (e) => {
    if (e.button === 0 && e.target.part.contains("tab")) {
      let t = this.getAttribute(this.e.savePhysics().CHILD_ATTRIBUTE_NAME), n = this.e.calculateIntersect(e);
      n && t ? (this.r = { path: { ...n, slot: t } }, this.setPointerCapture(e.pointerId), e.preventDefault()) : this.r = null;
    }
  };
  onPointerMove = (e) => {
    if (this.r) {
      let t = this.e.savePhysics();
      if (!this.r.moved && this.e.diffCoordinates(e, this.r.path) <= t.MIN_DRAG_DISTANCE) return;
      this.r.moved = !0, this.e.setOverlayState(e, this.r.path);
    }
  };
  onPointerUp = (e) => {
    let t = this.r;
    this.r = null, t?.moved && this.e.clearOverlayState(e, t.path);
  };
  onPointerCancel = (e) => {
    let t = this.r;
    this.r = null, t?.moved && this.e.clearOverlayState(null, t.path);
  };
  drawTabs = (e) => {
    let t = this.e.savePhysics().CHILD_ATTRIBUTE_NAME, n = this.getAttribute(t);
    if (!n) return;
    let r = this.e.getPanel(n, e.detail);
    r || (r = { type: "tab-layout", tabs: [n], selected: 0 });
    let _ = r.tabs.indexOf(n), i = (r.selected ?? 0) === _;
    this.toggleAttribute("inactive", !i), this.T.populate(this.e, r, _), this.drawTab(n, _, r.tabs.length);
  };
  drawTab = (e, t, n) => {
    this.b.replaceSync([`.tabs{grid-template-columns:repeat(${n},var(--rl-tab-width,1fr))}`, `.tabs slot[name="tab"]{grid-column:${t + 1}}`, `[part~="title"]::before{content:var(${vt(e)}, ${yt(e)})}`].join(`
`));
  };
}, Te = class extends HTMLElement {
  e;
  c;
  m;
  populate = (e, t, n) => {
    if (this.setAttribute(e.savePhysics().CHILD_ATTRIBUTE_NAME, t.tabs[n]), this.c) (n === t.selected != (n === this.c?.selected) || this.c?.tabs[n] !== t.tabs[n]) && (t.selected === n ? (this.children[1].part.add("active-close"), this.part.add("active-tab")) : (this.children[1].part.remove("active-close"), this.part.remove("active-tab")));
    else {
      let r = t.selected === n, _ = r ? "active-close close" : "close";
      this.innerHTML = `<div part="title"></div><button part="${_}"></button>`, r ? this.part.add("tab", "active-tab") : this.part.add("tab"), this.addEventListener("pointerdown", this.onTabClick), this.children[1].addEventListener("pointerdown", this.onTabClose);
    }
    this.c = t, this.e = e, this.m = n;
  };
  onTabClose = (e) => {
    e instanceof PointerEvent && e?.button !== 0 || this.c !== void 0 && this.m !== void 0 && this.e?.removePanel(this.c.tabs[this.m]);
  };
  onTabClick = (e) => {
    e.button === 0 && this.c !== void 0 && this.m !== void 0 && this.e?.select(this.c.tabs[this.m]);
  };
}, xt = [["regular-layout", ke], ["regular-layout-frame", Re], ["regular-layout-tab", Te]];
function Me(e = customElements) {
  for (let [t, n] of xt) e.get(t) || e.define(t, n);
}

// ../../node_modules/.pnpm/regular-layout@0.8.1/node_modules/regular-layout/dist/index.js
Me();

// src/ts/plugin.ts
var ne = class extends HTMLElement {
  constructor() {
    super();
  }
  get_static_config() {
    return {
      name: "Debug",
      select_mode: "select",
      config_column_names: []
    };
  }
  column_style_config() {
    return {};
  }
  async update(t) {
    return this.draw(t);
  }
  async draw(t) {
    this.style.backgroundColor = "#fff";
    let n = await t.to_csv(), r = "margin:0;overflow:scroll;position:absolute;width:100%;height:100%";
    this.innerHTML = `<pre style='${r}'>${n}</pre>`;
  }
  async clear() {
    this.innerHTML = "";
  }
  async resize(t) {
  }
  restyle() {
  }
  restore() {
  }
  async delete() {
  }
  get supports_streaming() {
    return !1;
  }
};

// src/ts/providers.ts
var Ct = {
  /**
   * Anthropic's OpenAI-compatibility endpoint. `apiKey` required.
   */
  anthropic: {
    name: "anthropic",
    url: "https://api.anthropic.com/v1/chat/completions",
    headers: { "anthropic-dangerous-direct-browser-access": "true" },
    model: "claude-opus-5"
  },
  /**
   * Google Gemini's OpenAI-compatibility endpoint. `apiKey` required.
   */
  gemini: {
    name: "gemini",
    url: "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions",
    model: "gemini-2.5-flash"
  },
  /**
   * LM Studio's local developer server (enable CORS in its settings).
   */
  lmstudio: {
    name: "lmstudio",
    url: "http://localhost:1234/v1/chat/completions"
  },
  /**
   *  Local Ollama (set `OLLAMA_ORIGINS` for CORS).
   */
  ollama: {
    name: "ollama",
    url: "http://localhost:11434/v1/chat/completions"
  },
  /**
   * OpenRouter. `apiKey` required.
   */
  openrouter: {
    name: "openrouter",
    url: "https://openrouter.ai/api/v1/chat/completions"
  },
  /**
   * OpenAI. `apiKey` required.
   */
  openai: {
    name: "openai",
    url: "https://api.openai.com/v1/chat/completions",
    model: "gpt-5.2"
  }
};

// src/ts/select-detail.ts
var re = class {
  selected;
  row;
  column_names;
  removeConfigs;
  insertConfigs;
  panel;
  constructor(t, n, r, _, i, o) {
    this.selected = t, this.row = n, this.column_names = r, this.removeConfigs = _, this.insertConfigs = i, this.panel = o;
  }
  get removeFilters() {
    return this.removeConfigs.flatMap((t) => t.filter ?? []);
  }
  get insertFilters() {
    return this.insertConfigs.flatMap((t) => t.filter ?? []);
  }
};

// src/ts/bootstrap.ts
import {
  init as qt,
  provide_viewer_runtime as Kt,
  shared_validator as we
} from "@perspective-dev/client/registry";

// worker:./perspective-viewer.ts
var Pe = 'var Rt=Object.defineProperty;var Et=(c,t)=>{for(var e in t)Rt(c,e,{get:t[e],enumerable:!0})};var $={};Et($,{Client:()=>C,Formatter:()=>E,GenericSQLVirtualServerModel:()=>U,PerspectiveDebugPluginElement:()=>B,PerspectiveViewerElement:()=>H,ProxySession:()=>P,Table:()=>z,View:()=>x,VirtualDataSlice:()=>O,VirtualServer:()=>V,css_gradient:()=>Pt,css_palette:()=>zt,date_format_modifiers:()=>Ot,default:()=>At,formatter:()=>jt,getColumnConfigDefaults:()=>Mt,getPluginConfigDefaults:()=>qt,get_wasm_module:()=>Dt,get_worker_url:()=>Lt,has_date_format_shape:()=>Nt,init:()=>Wt,initSync:()=>le,parse_css_color:()=>Ut,parse_css_gradient:()=>Bt,parse_css_palette:()=>Ht,plugin_utils:()=>Vt,registerPlugin:()=>$t,setColumnConfigDefaults:()=>Gt,setPluginConfigDefaults:()=>Jt,source_column:()=>Xt});function rt(c,t){let e=new Array(t.length),n=0;for(let _=0;_<t.length;_++)e[_]=c.substring(n,t[_]),n=t[_];return e}function _t(c,t){let e=new Array(t.length),n=0;for(let _=0;_<t.length;_++)e[_]=c.substring(n,t[_]),n=t[_];return e}function ot(c,t){try{for(let e of c.formatToParts(t))if(e.type==="timeZoneName")return e.value}catch{return}}function it(c,t,e){try{let n=Temporal.Instant.fromEpochMilliseconds(t).toZonedDateTimeISO(c),_=n.add({nanoseconds:1}).getTimeZoneTransition("previous"),o=n.getTimeZoneTransition("next");return e[0]=n.offsetNanoseconds/1e9,e[1]=_===null?-1/0:_.epochMilliseconds,e[2]=o===null?1/0:o.epochMilliseconds,!0}catch{return!1}}var ct=window.ResizeObserver;var st=window.IntersectionObserver;function at(c,t){if(!globalThis.ClipboardItem||!globalThis.navigator?.clipboard?.write)throw new Error("Clipboard API unavailable");return navigator.clipboard.write([new ClipboardItem({[c]:t})])}function ut(c,t,e,n,_){if(customElements.get(t)){console.warn(`Custom element "${t}" is already registered; skipping duplicate registration (Perspective was loaded more than once on this page).`);return}let o=c[e],s=o.prototype;class a extends HTMLElement{constructor(){super(),this._instance=new o(this)}}let f=Object.getOwnPropertyNames(s);for(let l of f)"get"in Object.getOwnPropertyDescriptor(s,l)?Object.defineProperty(a.prototype,l,{get:function(){return this._instance[l]}}):Object.defineProperty(a.prototype,l,{value:function(...m){return this._instance[l].call(this._instance,...m)}});for(let l of n)Object.defineProperty(a,l,{value:function(...m){return c[l].call(c,...m)}});for(let l of _)Object.defineProperty(a,l,{get:function(){return c[l].call(c)}});customElements.define(t,a)}function gt(c){customElements.get(c)||customElements.define(c,class extends HTMLElement{})}var C=class c{static __wrap(t){t=t>>>0;let e=Object.create(c.prototype);return e.__wbg_ptr=t,X.register(e,e.__wbg_ptr,e),e}__destroy_into_raw(){let t=this.__wbg_ptr;return this.__wbg_ptr=0,X.unregister(this),t}free(){let t=this.__destroy_into_raw();r.__wbg_client_free(t,0)}__getClassname(){try{let _=r.__wbindgen_add_to_stack_pointer(-16);r.client___getClassname(_,this.__wbg_ptr);var t=i().getInt32(_+0,!0),e=i().getInt32(_+4,!0),n=g(t,e);return t!==0&&r.__wbindgen_export6(t,e,1),n}finally{r.__wbindgen_add_to_stack_pointer(16)}}__unsafe_open_view(t){let e=v(t,r.__wbindgen_export,r.__wbindgen_export2),n=w,_=r.client___unsafe_open_view(this.__wbg_ptr,e,n);return x.__wrap(_)}get_hosted_table_metadata(){return r.client_get_hosted_table_metadata(this.__wbg_ptr)}get_hosted_table_names(){return r.client_get_hosted_table_names(this.__wbg_ptr)}get_metadata(){try{let _=r.__wbindgen_add_to_stack_pointer(-16);r.client_get_metadata(_,this.__wbg_ptr);var t=i().getInt32(_+0,!0),e=i().getInt32(_+4,!0),n=i().getInt32(_+8,!0);if(n)throw p(e);return p(t)}finally{r.__wbindgen_add_to_stack_pointer(16)}}get_name(){try{let _=r.__wbindgen_add_to_stack_pointer(-16);r.client_get_name(_,this.__wbg_ptr);var t=i().getInt32(_+0,!0),e=i().getInt32(_+4,!0),n=g(t,e);return t!==0&&r.__wbindgen_export6(t,e,1),n}finally{r.__wbindgen_add_to_stack_pointer(16)}}get_server_metadata(){return r.client_get_server_metadata(this.__wbg_ptr)}get_server_name(){return r.client_get_server_name(this.__wbg_ptr)}handle_error(t,e){let n=v(t,r.__wbindgen_export,r.__wbindgen_export2),_=w;return r.client_handle_error(this.__wbg_ptr,n,_,u(e)?0:d(e))}handle_response(t){return r.client_handle_response(this.__wbg_ptr,t)}join(t,e,n,_){let o=v(n,r.__wbindgen_export,r.__wbindgen_export2),s=w;return r.client_join(this.__wbg_ptr,t,e,o,s,u(_)?0:d(_))}constructor(t,e,n){try{let a=r.__wbindgen_add_to_stack_pointer(-16);r.client_new(a,t,u(e)?0:d(e),u(n)?0:d(n));var _=i().getInt32(a+0,!0),o=i().getInt32(a+4,!0),s=i().getInt32(a+8,!0);if(s)throw p(o);return this.__wbg_ptr=_>>>0,X.register(this,this.__wbg_ptr,this),this}finally{r.__wbindgen_add_to_stack_pointer(16)}}new_proxy_session(t){let e=r.client_new_proxy_session(this.__wbg_ptr,t);return P.__wrap(e)}on_error(t){return r.client_on_error(this.__wbg_ptr,t)}on_hosted_tables_update(t,e){return r.client_on_hosted_tables_update(this.__wbg_ptr,t,u(e)?0:d(e))}open_table(t){let e=v(t,r.__wbindgen_export,r.__wbindgen_export2),n=w;return r.client_open_table(this.__wbg_ptr,e,n)}remove_hosted_tables_update(t){return r.client_remove_hosted_tables_update(this.__wbg_ptr,t)}system_info(){return r.client_system_info(this.__wbg_ptr)}table(t,e){return r.client_table(this.__wbg_ptr,t,u(e)?0:d(e))}terminate(){try{let _=r.__wbindgen_add_to_stack_pointer(-16);r.client_terminate(_,this.__wbg_ptr);var t=i().getInt32(_+0,!0),e=i().getInt32(_+4,!0),n=i().getInt32(_+8,!0);if(n)throw p(e);return p(t)}finally{r.__wbindgen_add_to_stack_pointer(16)}}};Symbol.dispose&&(C.prototype[Symbol.dispose]=C.prototype.free);var E=class c{static __wrap(t){t=t>>>0;let e=Object.create(c.prototype);return e.__wbg_ptr=t,dt.register(e,e.__wbg_ptr,e),e}__destroy_into_raw(){let t=this.__wbg_ptr;return this.__wbg_ptr=0,dt.unregister(this),t}free(){let t=this.__destroy_into_raw();r.__wbg_formatter_free(t,0)}format(t){try{let o=r.__wbindgen_add_to_stack_pointer(-16);r.formatter_format(o,this.__wbg_ptr,t);var e=i().getInt32(o+0,!0),n=i().getInt32(o+4,!0),_=g(e,n);return e!==0&&r.__wbindgen_export6(e,n,1),_}finally{r.__wbindgen_add_to_stack_pointer(16)}}format_column(t){let e=It(t,r.__wbindgen_export),n=w;return r.formatter_format_column(this.__wbg_ptr,e,n)}format_strings(t){let e=It(t,r.__wbindgen_export),n=w;return r.formatter_format_strings(this.__wbg_ptr,e,n)}};Symbol.dispose&&(E.prototype[Symbol.dispose]=E.prototype.free);var U=class{__destroy_into_raw(){let t=this.__wbg_ptr;return this.__wbg_ptr=0,wt.unregister(this),t}free(){let t=this.__destroy_into_raw();r.__wbg_genericsqlvirtualservermodel_free(t,0)}expressionDescribe(t,e){try{let f=r.__wbindgen_add_to_stack_pointer(-16),l=v(t,r.__wbindgen_export,r.__wbindgen_export2),m=w,h=v(e,r.__wbindgen_export,r.__wbindgen_export2),y=w;r.genericsqlvirtualservermodel_expressionDescribe(f,this.__wbg_ptr,l,m,h,y);var n=i().getInt32(f+0,!0),_=i().getInt32(f+4,!0),o=i().getInt32(f+8,!0),s=i().getInt32(f+12,!0);if(s)throw p(o);var a=g(n,_);return n!==0&&r.__wbindgen_export6(n,_,1),a}finally{r.__wbindgen_add_to_stack_pointer(16)}}expressionsDescribe(t,e){try{let f=r.__wbindgen_add_to_stack_pointer(-16),l=v(t,r.__wbindgen_export,r.__wbindgen_export2),m=w;r.genericsqlvirtualservermodel_expressionsDescribe(f,this.__wbg_ptr,l,m,e);var n=i().getInt32(f+0,!0),_=i().getInt32(f+4,!0),o=i().getInt32(f+8,!0),s=i().getInt32(f+12,!0);if(s)throw p(o);var a=g(n,_);return n!==0&&r.__wbindgen_export6(n,_,1),a}finally{r.__wbindgen_add_to_stack_pointer(16)}}getHostedTables(){try{let s=r.__wbindgen_add_to_stack_pointer(-16);r.genericsqlvirtualservermodel_getHostedTables(s,this.__wbg_ptr);var t=i().getInt32(s+0,!0),e=i().getInt32(s+4,!0),n=i().getInt32(s+8,!0),_=i().getInt32(s+12,!0);if(_)throw p(n);var o=g(t,e);return t!==0&&r.__wbindgen_export6(t,e,1),o}finally{r.__wbindgen_add_to_stack_pointer(16)}}constructor(t){try{let o=r.__wbindgen_add_to_stack_pointer(-16);r.genericsqlvirtualservermodel_new(o,u(t)?0:d(t));var e=i().getInt32(o+0,!0),n=i().getInt32(o+4,!0),_=i().getInt32(o+8,!0);if(_)throw p(n);return this.__wbg_ptr=e>>>0,wt.register(this,this.__wbg_ptr,this),this}finally{r.__wbindgen_add_to_stack_pointer(16)}}quoteEntity(t){try{let a=r.__wbindgen_add_to_stack_pointer(-16),f=v(t,r.__wbindgen_export,r.__wbindgen_export2),l=w;r.genericsqlvirtualservermodel_quoteEntity(a,this.__wbg_ptr,f,l);var e=i().getInt32(a+0,!0),n=i().getInt32(a+4,!0),_=i().getInt32(a+8,!0),o=i().getInt32(a+12,!0);if(o)throw p(_);var s=g(e,n);return e!==0&&r.__wbindgen_export6(e,n,1),s}finally{r.__wbindgen_add_to_stack_pointer(16)}}tableDescribe(t,e,n,_){try{let m=r.__wbindgen_add_to_stack_pointer(-16),h=v(t,r.__wbindgen_export,r.__wbindgen_export2),y=w;r.genericsqlvirtualservermodel_tableDescribe(m,this.__wbg_ptr,h,y,e,n,u(_)?16777215:_?1:0);var o=i().getInt32(m+0,!0),s=i().getInt32(m+4,!0),a=i().getInt32(m+8,!0),f=i().getInt32(m+12,!0);if(f)throw p(a);var l=g(o,s);return o!==0&&r.__wbindgen_export6(o,s,1),l}finally{r.__wbindgen_add_to_stack_pointer(16)}}tableMakeView(t,e,n,_,o){try{let h=r.__wbindgen_add_to_stack_pointer(-16),y=v(t,r.__wbindgen_export,r.__wbindgen_export2),k=w,j=v(e,r.__wbindgen_export,r.__wbindgen_export2),M=w;r.genericsqlvirtualservermodel_tableMakeView(h,this.__wbg_ptr,y,k,j,M,n,_,u(o)?16777215:o?1:0);var s=i().getInt32(h+0,!0),a=i().getInt32(h+4,!0),f=i().getInt32(h+8,!0),l=i().getInt32(h+12,!0);if(l)throw p(f);var m=g(s,a);return s!==0&&r.__wbindgen_export6(s,a,1),m}finally{r.__wbindgen_add_to_stack_pointer(16)}}tablePath(t){try{let a=r.__wbindgen_add_to_stack_pointer(-16),f=nt(t,r.__wbindgen_export),l=w;r.genericsqlvirtualservermodel_tablePath(a,this.__wbg_ptr,f,l);var e=i().getInt32(a+0,!0),n=i().getInt32(a+4,!0),_=i().getInt32(a+8,!0),o=i().getInt32(a+12,!0);if(o)throw p(_);var s=g(e,n);return e!==0&&r.__wbindgen_export6(e,n,1),s}finally{r.__wbindgen_add_to_stack_pointer(16)}}tableSchema(t){try{let a=r.__wbindgen_add_to_stack_pointer(-16),f=v(t,r.__wbindgen_export,r.__wbindgen_export2),l=w;r.genericsqlvirtualservermodel_tableSchema(a,this.__wbg_ptr,f,l);var e=i().getInt32(a+0,!0),n=i().getInt32(a+4,!0),_=i().getInt32(a+8,!0),o=i().getInt32(a+12,!0);if(o)throw p(_);var s=g(e,n);return e!==0&&r.__wbindgen_export6(e,n,1),s}finally{r.__wbindgen_add_to_stack_pointer(16)}}tableSize(t){try{let a=r.__wbindgen_add_to_stack_pointer(-16),f=v(t,r.__wbindgen_export,r.__wbindgen_export2),l=w;r.genericsqlvirtualservermodel_tableSize(a,this.__wbg_ptr,f,l);var e=i().getInt32(a+0,!0),n=i().getInt32(a+4,!0),_=i().getInt32(a+8,!0),o=i().getInt32(a+12,!0);if(o)throw p(_);var s=g(e,n);return e!==0&&r.__wbindgen_export6(e,n,1),s}finally{r.__wbindgen_add_to_stack_pointer(16)}}viewCollapse(t,e,n){try{let l=r.__wbindgen_add_to_stack_pointer(-16),m=v(t,r.__wbindgen_export,r.__wbindgen_export2),h=w;r.genericsqlvirtualservermodel_viewCollapse(l,this.__wbg_ptr,m,h,e,n);var _=i().getInt32(l+0,!0),o=i().getInt32(l+4,!0),s=i().getInt32(l+8,!0),a=i().getInt32(l+12,!0);if(a)throw p(s);var f=g(_,o);return _!==0&&r.__wbindgen_export6(_,o,1),f}finally{r.__wbindgen_add_to_stack_pointer(16)}}viewColumnSize(t){try{let a=r.__wbindgen_add_to_stack_pointer(-16),f=v(t,r.__wbindgen_export,r.__wbindgen_export2),l=w;r.genericsqlvirtualservermodel_viewColumnSize(a,this.__wbg_ptr,f,l);var e=i().getInt32(a+0,!0),n=i().getInt32(a+4,!0),_=i().getInt32(a+8,!0),o=i().getInt32(a+12,!0);if(o)throw p(_);var s=g(e,n);return e!==0&&r.__wbindgen_export6(e,n,1),s}finally{r.__wbindgen_add_to_stack_pointer(16)}}viewDelete(t){try{let a=r.__wbindgen_add_to_stack_pointer(-16),f=v(t,r.__wbindgen_export,r.__wbindgen_export2),l=w;r.genericsqlvirtualservermodel_viewDelete(a,this.__wbg_ptr,f,l);var e=i().getInt32(a+0,!0),n=i().getInt32(a+4,!0),_=i().getInt32(a+8,!0),o=i().getInt32(a+12,!0);if(o)throw p(_);var s=g(e,n);return e!==0&&r.__wbindgen_export6(e,n,1),s}finally{r.__wbindgen_add_to_stack_pointer(16)}}viewExpand(t,e,n){try{let l=r.__wbindgen_add_to_stack_pointer(-16),m=v(t,r.__wbindgen_export,r.__wbindgen_export2),h=w;r.genericsqlvirtualservermodel_viewExpand(l,this.__wbg_ptr,m,h,e,n);var _=i().getInt32(l+0,!0),o=i().getInt32(l+4,!0),s=i().getInt32(l+8,!0),a=i().getInt32(l+12,!0);if(a)throw p(s);var f=g(_,o);return _!==0&&r.__wbindgen_export6(_,o,1),f}finally{r.__wbindgen_add_to_stack_pointer(16)}}viewGetData(t,e,n,_){try{let m=r.__wbindgen_add_to_stack_pointer(-16),h=v(t,r.__wbindgen_export,r.__wbindgen_export2),y=w;r.genericsqlvirtualservermodel_viewGetData(m,this.__wbg_ptr,h,y,e,n,_);var o=i().getInt32(m+0,!0),s=i().getInt32(m+4,!0),a=i().getInt32(m+8,!0),f=i().getInt32(m+12,!0);if(f)throw p(a);var l=g(o,s);return o!==0&&r.__wbindgen_export6(o,s,1),l}finally{r.__wbindgen_add_to_stack_pointer(16)}}viewGetMinMax(t,e,n){try{let l=r.__wbindgen_add_to_stack_pointer(-16),m=v(t,r.__wbindgen_export,r.__wbindgen_export2),h=w,y=v(e,r.__wbindgen_export,r.__wbindgen_export2),k=w;r.genericsqlvirtualservermodel_viewGetMinMax(l,this.__wbg_ptr,m,h,y,k,n);var _=i().getInt32(l+0,!0),o=i().getInt32(l+4,!0),s=i().getInt32(l+8,!0),a=i().getInt32(l+12,!0);if(a)throw p(s);var f=g(_,o);return _!==0&&r.__wbindgen_export6(_,o,1),f}finally{r.__wbindgen_add_to_stack_pointer(16)}}viewMakeTable(t,e,n,_,o){try{let h=r.__wbindgen_add_to_stack_pointer(-16),y=v(t,r.__wbindgen_export,r.__wbindgen_export2),k=w,j=v(e,r.__wbindgen_export,r.__wbindgen_export2),M=w;r.genericsqlvirtualservermodel_viewMakeTable(h,this.__wbg_ptr,y,k,j,M,n,_,o);var s=i().getInt32(h+0,!0),a=i().getInt32(h+4,!0),f=i().getInt32(h+8,!0),l=i().getInt32(h+12,!0);if(l)throw p(f);var m=g(s,a);return s!==0&&r.__wbindgen_export6(s,a,1),m}finally{r.__wbindgen_add_to_stack_pointer(16)}}viewSchema(t){try{let a=r.__wbindgen_add_to_stack_pointer(-16),f=v(t,r.__wbindgen_export,r.__wbindgen_export2),l=w;r.genericsqlvirtualservermodel_viewSchema(a,this.__wbg_ptr,f,l);var e=i().getInt32(a+0,!0),n=i().getInt32(a+4,!0),_=i().getInt32(a+8,!0),o=i().getInt32(a+12,!0);if(o)throw p(_);var s=g(e,n);return e!==0&&r.__wbindgen_export6(e,n,1),s}finally{r.__wbindgen_add_to_stack_pointer(16)}}viewSetDepth(t,e,n){try{let l=r.__wbindgen_add_to_stack_pointer(-16),m=v(t,r.__wbindgen_export,r.__wbindgen_export2),h=w;r.genericsqlvirtualservermodel_viewSetDepth(l,this.__wbg_ptr,m,h,e,n);var _=i().getInt32(l+0,!0),o=i().getInt32(l+4,!0),s=i().getInt32(l+8,!0),a=i().getInt32(l+12,!0);if(a)throw p(s);var f=g(_,o);return _!==0&&r.__wbindgen_export6(_,o,1),f}finally{r.__wbindgen_add_to_stack_pointer(16)}}viewSize(t){try{let a=r.__wbindgen_add_to_stack_pointer(-16),f=v(t,r.__wbindgen_export,r.__wbindgen_export2),l=w;r.genericsqlvirtualservermodel_viewSize(a,this.__wbg_ptr,f,l);var e=i().getInt32(a+0,!0),n=i().getInt32(a+4,!0),_=i().getInt32(a+8,!0),o=i().getInt32(a+12,!0);if(o)throw p(_);var s=g(e,n);return e!==0&&r.__wbindgen_export6(e,n,1),s}finally{r.__wbindgen_add_to_stack_pointer(16)}}};Symbol.dispose&&(U.prototype[Symbol.dispose]=U.prototype.free);var B=class{__destroy_into_raw(){let t=this.__wbg_ptr;return this.__wbg_ptr=0,lt.unregister(this),t}free(){let t=this.__destroy_into_raw();r.__wbg_perspectivedebugpluginelement_free(t,0)}clear(){return r.perspectivedebugpluginelement_clear(this.__wbg_ptr)}get config_column_names(){return r.perspectivedebugpluginelement_config_column_names(this.__wbg_ptr)}connectedCallback(){r.perspectivedebugpluginelement_connectedCallback(this.__wbg_ptr)}delete(){return r.perspectivedebugpluginelement_delete(this.__wbg_ptr)}draw(t){return tt(t,x),r.perspectivedebugpluginelement_draw(this.__wbg_ptr,t.__wbg_ptr)}get min_config_columns(){return r.perspectivedebugpluginelement_min_config_columns(this.__wbg_ptr)}get name(){try{let _=r.__wbindgen_add_to_stack_pointer(-16);r.perspectivedebugpluginelement_name(_,this.__wbg_ptr);var t=i().getInt32(_+0,!0),e=i().getInt32(_+4,!0),n=g(t,e);return t!==0&&r.__wbindgen_export6(t,e,1),n}finally{r.__wbindgen_add_to_stack_pointer(16)}}constructor(t){let e=r.perspectivedebugpluginelement_new(t);return this.__wbg_ptr=e>>>0,lt.register(this,this.__wbg_ptr,this),this}resize(){return r.perspectivedebugpluginelement_resize(this.__wbg_ptr)}restore(t){try{let _=r.__wbindgen_add_to_stack_pointer(-16);r.perspectivedebugpluginelement_restore(_,this.__wbg_ptr,u(t)?0:d(t));var e=i().getInt32(_+0,!0),n=i().getInt32(_+4,!0);if(n)throw p(e)}finally{r.__wbindgen_add_to_stack_pointer(16)}}restyle(){r.perspectivedebugpluginelement_connectedCallback(this.__wbg_ptr)}save(){try{let _=r.__wbindgen_add_to_stack_pointer(-16);r.perspectivedebugpluginelement_save(_,this.__wbg_ptr);var t=i().getInt32(_+0,!0),e=i().getInt32(_+4,!0),n=i().getInt32(_+8,!0);if(n)throw p(e);return p(t)}finally{r.__wbindgen_add_to_stack_pointer(16)}}get select_mode(){try{let _=r.__wbindgen_add_to_stack_pointer(-16);r.perspectivedebugpluginelement_select_mode(_,this.__wbg_ptr);var t=i().getInt32(_+0,!0),e=i().getInt32(_+4,!0),n=g(t,e);return t!==0&&r.__wbindgen_export6(t,e,1),n}finally{r.__wbindgen_add_to_stack_pointer(16)}}update(t){return tt(t,x),r.perspectivedebugpluginelement_update(this.__wbg_ptr,t.__wbg_ptr)}};Symbol.dispose&&(B.prototype[Symbol.dispose]=B.prototype.free);var H=class c{static __wrap(t){t=t>>>0;let e=Object.create(c.prototype);return e.__wbg_ptr=t,Y.register(e,e.__wbg_ptr,e),e}__destroy_into_raw(){let t=this.__wbg_ptr;return this.__wbg_ptr=0,Y.unregister(this),t}free(){let t=this.__destroy_into_raw();r.__wbg_perspectiveviewerelement_free(t,0)}__get_model(){let t=r.perspectiveviewerelement___get_model(this.__wbg_ptr);return c.__wrap(t)}addPanel(t,e){return r.perspectiveviewerelement_addPanel(this.__wbg_ptr,t,u(e)?0:d(e))}agentConfig(t){try{let o=r.__wbindgen_add_to_stack_pointer(-16);r.perspectiveviewerelement_agentConfig(o,this.__wbg_ptr,t);var e=i().getInt32(o+0,!0),n=i().getInt32(o+4,!0),_=i().getInt32(o+8,!0);if(_)throw p(n);return p(e)}finally{r.__wbindgen_add_to_stack_pointer(16)}}agentPrompt(t){let e=v(t,r.__wbindgen_export,r.__wbindgen_export2),n=w;return r.perspectiveviewerelement_agentPrompt(this.__wbg_ptr,e,n)}agentReset(){return r.perspectiveviewerelement_agentReset(this.__wbg_ptr)}connectedCallback(){try{let n=r.__wbindgen_add_to_stack_pointer(-16);r.perspectiveviewerelement_connectedCallback(n,this.__wbg_ptr);var t=i().getInt32(n+0,!0),e=i().getInt32(n+4,!0);if(e)throw p(t)}finally{r.__wbindgen_add_to_stack_pointer(16)}}copy(t){return r.perspectiveviewerelement_copy(this.__wbg_ptr,u(t)?0:d(t))}delete(){let t=this.__destroy_into_raw();return r.perspectiveviewerelement_delete(t)}download(t){return r.perspectiveviewerelement_download(this.__wbg_ptr,u(t)?0:d(t))}eject(t){return r.perspectiveviewerelement_eject(this.__wbg_ptr,u(t)?0:d(t))}export(t){return r.perspectiveviewerelement_export(this.__wbg_ptr,u(t)?0:d(t))}flush(){return r.perspectiveviewerelement_flush(this.__wbg_ptr)}getActivePanel(){return r.perspectiveviewerelement_getActivePanel(this.__wbg_ptr)}getAllPlugins(){return r.perspectiveviewerelement_getAllPlugins(this.__wbg_ptr)}getClient(t){return r.perspectiveviewerelement_getClient(this.__wbg_ptr,u(t)?0:d(t))}getEditPort(t){try{let o=r.__wbindgen_add_to_stack_pointer(-16);r.perspectiveviewerelement_getEditPort(o,this.__wbg_ptr,u(t)?0:d(t));var e=i().getFloat64(o+0,!0),n=i().getInt32(o+8,!0),_=i().getInt32(o+12,!0);if(_)throw p(n);return e}finally{r.__wbindgen_add_to_stack_pointer(16)}}getPanelNames(){return r.perspectiveviewerelement_getPanelNames(this.__wbg_ptr)}getPlugin(t){try{let a=r.__wbindgen_add_to_stack_pointer(-16);var e=u(t)?0:v(t,r.__wbindgen_export,r.__wbindgen_export2),n=w;r.perspectiveviewerelement_getPlugin(a,this.__wbg_ptr,e,n);var _=i().getInt32(a+0,!0),o=i().getInt32(a+4,!0),s=i().getInt32(a+8,!0);if(s)throw p(o);return p(_)}finally{r.__wbindgen_add_to_stack_pointer(16)}}getRenderStats(t){try{let o=r.__wbindgen_add_to_stack_pointer(-16);r.perspectiveviewerelement_getRenderStats(o,this.__wbg_ptr,u(t)?0:d(t));var e=i().getInt32(o+0,!0),n=i().getInt32(o+4,!0),_=i().getInt32(o+8,!0);if(_)throw p(n);return p(e)}finally{r.__wbindgen_add_to_stack_pointer(16)}}getSelection(t){try{let o=r.__wbindgen_add_to_stack_pointer(-16);r.perspectiveviewerelement_getSelection(o,this.__wbg_ptr,u(t)?0:d(t));var e=i().getInt32(o+0,!0),n=i().getInt32(o+4,!0),_=i().getInt32(o+8,!0);if(_)throw p(n);return p(e)}finally{r.__wbindgen_add_to_stack_pointer(16)}}getTable(t){return r.perspectiveviewerelement_getTable(this.__wbg_ptr,u(t)?0:d(t))}getThemes(){return r.perspectiveviewerelement_getThemes(this.__wbg_ptr)}getView(t){return r.perspectiveviewerelement_getView(this.__wbg_ptr,u(t)?0:d(t))}getViewConfig(t){return r.perspectiveviewerelement_getViewConfig(this.__wbg_ptr,u(t)?0:d(t))}invalidate(t){try{let o=r.__wbindgen_add_to_stack_pointer(-16);r.perspectiveviewerelement_invalidate(o,this.__wbg_ptr,u(t)?0:d(t));var e=i().getInt32(o+0,!0),n=i().getInt32(o+4,!0),_=i().getInt32(o+8,!0);if(_)throw p(n);return p(e)}finally{r.__wbindgen_add_to_stack_pointer(16)}}invokeCommand(t,e){try{let o=r.__wbindgen_add_to_stack_pointer(-16),s=v(t,r.__wbindgen_export,r.__wbindgen_export2),a=w;r.perspectiveviewerelement_invokeCommand(o,this.__wbg_ptr,s,a,e);var n=i().getInt32(o+0,!0),_=i().getInt32(o+4,!0);if(_)throw p(n)}finally{r.__wbindgen_add_to_stack_pointer(16)}}load(t){try{let o=r.__wbindgen_add_to_stack_pointer(-16);r.perspectiveviewerelement_load(o,this.__wbg_ptr,t);var e=i().getInt32(o+0,!0),n=i().getInt32(o+4,!0),_=i().getInt32(o+8,!0);if(_)throw p(n);return p(e)}finally{r.__wbindgen_add_to_stack_pointer(16)}}constructor(t){let e=r.perspectiveviewerelement_new(t);return this.__wbg_ptr=e>>>0,Y.register(this,this.__wbg_ptr,this),this}queryCommands(t,e,n,_){try{let f=r.__wbindgen_add_to_stack_pointer(-16);r.perspectiveviewerelement_queryCommands(f,this.__wbg_ptr,t,e,n,_);var o=i().getInt32(f+0,!0),s=i().getInt32(f+4,!0),a=i().getInt32(f+8,!0);if(a)throw p(s);return p(o)}finally{r.__wbindgen_add_to_stack_pointer(16)}}removePanel(t){let e=v(t,r.__wbindgen_export,r.__wbindgen_export2),n=w;return r.perspectiveviewerelement_removePanel(this.__wbg_ptr,e,n)}reset(t,e){return r.perspectiveviewerelement_reset(this.__wbg_ptr,u(t)?16777215:t?1:0,u(e)?0:d(e))}resetError(){return r.perspectiveviewerelement_resetError(this.__wbg_ptr)}resetThemes(t){var e=u(t)?0:nt(t,r.__wbindgen_export),n=w;return r.perspectiveviewerelement_resetThemes(this.__wbg_ptr,e,n)}resize(t){return r.perspectiveviewerelement_resize(this.__wbg_ptr,u(t)?0:d(t))}restore(t,e){return r.perspectiveviewerelement_restore(this.__wbg_ptr,t,u(e)?0:d(e))}restoreWorkspace(t,e){return r.perspectiveviewerelement_restoreWorkspace(this.__wbg_ptr,t,u(e)?0:d(e))}restyleElement(){return r.perspectiveviewerelement_restyleElement(this.__wbg_ptr)}save(t){return r.perspectiveviewerelement_save(this.__wbg_ptr,u(t)?0:d(t))}saveWorkspace(t){return r.perspectiveviewerelement_saveWorkspace(this.__wbg_ptr,u(t)?0:d(t))}setActivePanel(t){let e=v(t,r.__wbindgen_export,r.__wbindgen_export2),n=w;return r.perspectiveviewerelement_setActivePanel(this.__wbg_ptr,e,n)}setAutoPause(t){return r.perspectiveviewerelement_setAutoPause(this.__wbg_ptr,t)}setAutoSize(t){r.perspectiveviewerelement_setAutoSize(this.__wbg_ptr,t)}setCommandSchema(t,e){try{let s=r.__wbindgen_add_to_stack_pointer(-16);r.perspectiveviewerelement_setCommandSchema(s,this.__wbg_ptr,u(t)?0:d(t),u(e)?0:d(e));var n=i().getInt32(s+0,!0),_=i().getInt32(s+4,!0),o=i().getInt32(s+8,!0);if(o)throw p(_);return p(n)}finally{r.__wbindgen_add_to_stack_pointer(16)}}setSelection(t,e){try{let o=r.__wbindgen_add_to_stack_pointer(-16);r.perspectiveviewerelement_setSelection(o,this.__wbg_ptr,u(t)?0:d(t),u(e)?0:d(e));var n=i().getInt32(o+0,!0),_=i().getInt32(o+4,!0);if(_)throw p(n)}finally{r.__wbindgen_add_to_stack_pointer(16)}}setThrottle(t){r.perspectiveviewerelement_setThrottle(this.__wbg_ptr,!u(t),u(t)?0:t)}showCommandMenu(t,e,n){return r.perspectiveviewerelement_showCommandMenu(this.__wbg_ptr,t,e,n)}toggleColumnSettings(t,e){let n=v(t,r.__wbindgen_export,r.__wbindgen_export2),_=w;return r.perspectiveviewerelement_toggleColumnSettings(this.__wbg_ptr,n,_,u(e)?0:d(e))}toggleConfig(t){return r.perspectiveviewerelement_toggleConfig(this.__wbg_ptr,u(t)?16777215:t?1:0)}toggleWorkspaceConfig(t){return r.perspectiveviewerelement_toggleWorkspaceConfig(this.__wbg_ptr,u(t)?16777215:t?1:0)}};Symbol.dispose&&(H.prototype[Symbol.dispose]=H.prototype.free);var P=class c{static __wrap(t){t=t>>>0;let e=Object.create(c.prototype);return e.__wbg_ptr=t,K.register(e,e.__wbg_ptr,e),e}__destroy_into_raw(){let t=this.__wbg_ptr;return this.__wbg_ptr=0,K.unregister(this),t}free(){let t=this.__destroy_into_raw();r.__wbg_proxysession_free(t,0)}close(){let t=this.__destroy_into_raw();return r.proxysession_close(t)}handle_request(t){return r.proxysession_handle_request(this.__wbg_ptr,t)}constructor(t,e){tt(t,C);let n=r.proxysession_new(t.__wbg_ptr,e);return this.__wbg_ptr=n>>>0,K.register(this,this.__wbg_ptr,this),this}};Symbol.dispose&&(P.prototype[Symbol.dispose]=P.prototype.free);var z=class c{static __wrap(t){t=t>>>0;let e=Object.create(c.prototype);return e.__wbg_ptr=t,pt.register(e,e.__wbg_ptr,e),e}__destroy_into_raw(){let t=this.__wbg_ptr;return this.__wbg_ptr=0,pt.unregister(this),t}free(){let t=this.__destroy_into_raw();r.__wbg_table_free(t,0)}__getClassname(){try{let _=r.__wbindgen_add_to_stack_pointer(-16);r.table___getClassname(_,this.__wbg_ptr);var t=i().getInt32(_+0,!0),e=i().getInt32(_+4,!0),n=g(t,e);return t!==0&&r.__wbindgen_export6(t,e,1),n}finally{r.__wbindgen_add_to_stack_pointer(16)}}clear(){return r.table_clear(this.__wbg_ptr)}columns(){return r.table_columns(this.__wbg_ptr)}delete(t){let e=this.__destroy_into_raw();return r.table_delete(e,u(t)?0:d(t))}describe(t){return r.table_describe(this.__wbg_ptr,u(t)?0:d(t))}get_client(){return r.table_get_client(this.__wbg_ptr)}get_features(){return r.table_get_features(this.__wbg_ptr)}get_index(){return r.table_get_index(this.__wbg_ptr)}get_limit(){return r.table_get_limit(this.__wbg_ptr)}get_name(){return r.table_get_name(this.__wbg_ptr)}make_port(){return r.table_make_port(this.__wbg_ptr)}metadata(){return r.table_metadata(this.__wbg_ptr)}on_delete(t){return r.table_on_delete(this.__wbg_ptr,t)}remove(t,e){return r.table_remove(this.__wbg_ptr,t,u(e)?0:d(e))}remove_delete(t){return r.table_remove_delete(this.__wbg_ptr,t)}replace(t,e){return r.table_replace(this.__wbg_ptr,t,u(e)?0:d(e))}schema(){return r.table_schema(this.__wbg_ptr)}size(){return r.table_size(this.__wbg_ptr)}update(t,e){return r.table_update(this.__wbg_ptr,t,u(e)?0:d(e))}validate_expressions(t){return r.table_validate_expressions(this.__wbg_ptr,t)}view(t){return r.table_view(this.__wbg_ptr,u(t)?0:d(t))}};Symbol.dispose&&(z.prototype[Symbol.dispose]=z.prototype.free);var x=class c{static __wrap(t){t=t>>>0;let e=Object.create(c.prototype);return e.__wbg_ptr=t,vt.register(e,e.__wbg_ptr,e),e}static __unwrap(t){return t instanceof c?t.__destroy_into_raw():0}__destroy_into_raw(){let t=this.__wbg_ptr;return this.__wbg_ptr=0,vt.unregister(this),t}free(){let t=this.__destroy_into_raw();r.__wbg_view_free(t,0)}__get_model(){let t=r.view___get_model(this.__wbg_ptr);return c.__wrap(t)}__unsafe_get_name(){try{let _=r.__wbindgen_add_to_stack_pointer(-16);r.view___unsafe_get_name(_,this.__wbg_ptr);var t=i().getInt32(_+0,!0),e=i().getInt32(_+4,!0),n=g(t,e);return t!==0&&r.__wbindgen_export6(t,e,1),n}finally{r.__wbindgen_add_to_stack_pointer(16)}}collapse(t){return r.view_collapse(this.__wbg_ptr,t)}column_paths(t){return r.view_column_paths(this.__wbg_ptr,u(t)?0:d(t))}delete(){let t=this.__destroy_into_raw();return r.view_delete(t)}dimensions(){return r.view_dimensions(this.__wbg_ptr)}expand(t){return r.view_expand(this.__wbg_ptr,t)}expression_schema(){return r.view_expression_schema(this.__wbg_ptr)}get_config(){return r.view_get_config(this.__wbg_ptr)}get_min_max(t){let e=v(t,r.__wbindgen_export,r.__wbindgen_export2),n=w;return r.view_get_min_max(this.__wbg_ptr,e,n)}num_columns(){return r.view_num_columns(this.__wbg_ptr)}num_rows(){return r.view_num_rows(this.__wbg_ptr)}on_delete(t){return r.view_on_delete(this.__wbg_ptr,t)}on_remove(t){return r.view_on_remove(this.__wbg_ptr,t)}on_update(t,e){return r.view_on_update(this.__wbg_ptr,t,u(e)?0:d(e))}remove_delete(t){return r.view_remove_delete(this.__wbg_ptr,t)}remove_remove(t){return r.view_remove_remove(this.__wbg_ptr,t)}remove_update(t){return r.view_remove_update(this.__wbg_ptr,t)}schema(){return r.view_schema(this.__wbg_ptr)}set_depth(t){return r.view_set_depth(this.__wbg_ptr,t)}to_arrow(t){return r.view_to_arrow(this.__wbg_ptr,u(t)?0:d(t))}to_columns(t){return r.view_to_columns(this.__wbg_ptr,u(t)?0:d(t))}to_columns_string(t){return r.view_to_columns_string(this.__wbg_ptr,u(t)?0:d(t))}to_csv(t){return r.view_to_csv(this.__wbg_ptr,u(t)?0:d(t))}to_json(t){return r.view_to_json(this.__wbg_ptr,u(t)?0:d(t))}to_json_string(t){return r.view_to_json_string(this.__wbg_ptr,u(t)?0:d(t))}to_ndjson(t){return r.view_to_ndjson(this.__wbg_ptr,u(t)?0:d(t))}with_typed_arrays(t,e){return r.view_with_typed_arrays(this.__wbg_ptr,u(t)?0:d(t),e)}};Symbol.dispose&&(x.prototype[Symbol.dispose]=x.prototype.free);var O=class c{static __wrap(t){t=t>>>0;let e=Object.create(c.prototype);return e.__wbg_ptr=t,Z.register(e,e.__wbg_ptr,e),e}__destroy_into_raw(){let t=this.__wbg_ptr;return this.__wbg_ptr=0,Z.unregister(this),t}free(){let t=this.__destroy_into_raw();r.__wbg_virtualdataslice_free(t,0)}fromArrowIpc(t){try{let _=r.__wbindgen_add_to_stack_pointer(-16);r.virtualdataslice_fromArrowIpc(_,this.__wbg_ptr,t);var e=i().getInt32(_+0,!0),n=i().getInt32(_+4,!0);if(n)throw p(e)}finally{r.__wbindgen_add_to_stack_pointer(16)}}constructor(t){let e=r.virtualdataslice_new(t);return this.__wbg_ptr=e>>>0,Z.register(this,this.__wbg_ptr,this),this}setBooleanCol(t,e,n,_){try{let a=r.__wbindgen_add_to_stack_pointer(-16),f=v(t,r.__wbindgen_export,r.__wbindgen_export2),l=w;r.virtualdataslice_setBooleanCol(a,this.__wbg_ptr,f,l,e,n,u(_)?4294967297:_>>>0);var o=i().getInt32(a+0,!0),s=i().getInt32(a+4,!0);if(s)throw p(o)}finally{r.__wbindgen_add_to_stack_pointer(16)}}setCol(t,e,n,_,o){try{let f=r.__wbindgen_add_to_stack_pointer(-16),l=v(t,r.__wbindgen_export,r.__wbindgen_export2),m=w,h=v(e,r.__wbindgen_export,r.__wbindgen_export2),y=w;r.virtualdataslice_setCol(f,this.__wbg_ptr,l,m,h,y,n,_,u(o)?4294967297:o>>>0);var s=i().getInt32(f+0,!0),a=i().getInt32(f+4,!0);if(a)throw p(s)}finally{r.__wbindgen_add_to_stack_pointer(16)}}setDatetimeCol(t,e,n,_){try{let a=r.__wbindgen_add_to_stack_pointer(-16),f=v(t,r.__wbindgen_export,r.__wbindgen_export2),l=w;r.virtualdataslice_setDatetimeCol(a,this.__wbg_ptr,f,l,e,n,u(_)?4294967297:_>>>0);var o=i().getInt32(a+0,!0),s=i().getInt32(a+4,!0);if(s)throw p(o)}finally{r.__wbindgen_add_to_stack_pointer(16)}}setFloatCol(t,e,n,_){try{let a=r.__wbindgen_add_to_stack_pointer(-16),f=v(t,r.__wbindgen_export,r.__wbindgen_export2),l=w;r.virtualdataslice_setFloatCol(a,this.__wbg_ptr,f,l,e,n,u(_)?4294967297:_>>>0);var o=i().getInt32(a+0,!0),s=i().getInt32(a+4,!0);if(s)throw p(o)}finally{r.__wbindgen_add_to_stack_pointer(16)}}setIntegerCol(t,e,n,_){try{let a=r.__wbindgen_add_to_stack_pointer(-16),f=v(t,r.__wbindgen_export,r.__wbindgen_export2),l=w;r.virtualdataslice_setIntegerCol(a,this.__wbg_ptr,f,l,e,n,u(_)?4294967297:_>>>0);var o=i().getInt32(a+0,!0),s=i().getInt32(a+4,!0);if(s)throw p(o)}finally{r.__wbindgen_add_to_stack_pointer(16)}}setStringCol(t,e,n,_){try{let a=r.__wbindgen_add_to_stack_pointer(-16),f=v(t,r.__wbindgen_export,r.__wbindgen_export2),l=w;r.virtualdataslice_setStringCol(a,this.__wbg_ptr,f,l,e,n,u(_)?4294967297:_>>>0);var o=i().getInt32(a+0,!0),s=i().getInt32(a+4,!0);if(s)throw p(o)}finally{r.__wbindgen_add_to_stack_pointer(16)}}};Symbol.dispose&&(O.prototype[Symbol.dispose]=O.prototype.free);var V=class{__destroy_into_raw(){let t=this.__wbg_ptr;return this.__wbg_ptr=0,mt.unregister(this),t}free(){let t=this.__destroy_into_raw();r.__wbg_virtualserver_free(t,0)}handleRequest(t){let e=ge(t,r.__wbindgen_export),n=w;return r.virtualserver_handleRequest(this.__wbg_ptr,e,n)}constructor(t,e){try{let s=r.__wbindgen_add_to_stack_pointer(-16);r.virtualserver_new(s,t,u(e)?0:d(e));var n=i().getInt32(s+0,!0),_=i().getInt32(s+4,!0),o=i().getInt32(s+8,!0);if(o)throw p(_);return this.__wbg_ptr=n>>>0,mt.register(this,this.__wbg_ptr,this),this}finally{r.__wbindgen_add_to_stack_pointer(16)}}};Symbol.dispose&&(V.prototype[Symbol.dispose]=V.prototype.free);function Pt(c){try{let s=r.__wbindgen_add_to_stack_pointer(-16);r.css_gradient(s,c);var t=i().getInt32(s+0,!0),e=i().getInt32(s+4,!0),n=i().getInt32(s+8,!0),_=i().getInt32(s+12,!0);if(_)throw p(n);var o=g(t,e);return t!==0&&r.__wbindgen_export6(t,e,1),o}finally{r.__wbindgen_add_to_stack_pointer(16)}}function zt(c){try{let _=r.__wbindgen_add_to_stack_pointer(-16),o=nt(c,r.__wbindgen_export),s=w;r.css_palette(_,o,s);var t=i().getInt32(_+0,!0),e=i().getInt32(_+4,!0),n=g(t,e);return t!==0&&r.__wbindgen_export6(t,e,1),n}finally{r.__wbindgen_add_to_stack_pointer(16)}}function Ot(c){try{let _=r.__wbindgen_add_to_stack_pointer(-16);r.date_format_modifiers(_,u(c)?0:d(c));var t=i().getInt32(_+0,!0),e=i().getInt32(_+4,!0),n=i().getInt32(_+8,!0);if(n)throw p(e);return p(t)}finally{r.__wbindgen_add_to_stack_pointer(16)}}function jt(c,t,e){try{let s=r.__wbindgen_add_to_stack_pointer(-16),a=v(c,r.__wbindgen_export,r.__wbindgen_export2),f=w;r.formatter(s,a,f,u(t)?0:d(t),u(e)?0:d(e));var n=i().getInt32(s+0,!0),_=i().getInt32(s+4,!0),o=i().getInt32(s+8,!0);if(o)throw p(_);return p(n)}finally{r.__wbindgen_add_to_stack_pointer(16)}}function Mt(){try{let n=r.__wbindgen_add_to_stack_pointer(-16);r.getColumnConfigDefaults(n);var c=i().getInt32(n+0,!0),t=i().getInt32(n+4,!0),e=i().getInt32(n+8,!0);if(e)throw p(t);return p(c)}finally{r.__wbindgen_add_to_stack_pointer(16)}}function qt(){try{let n=r.__wbindgen_add_to_stack_pointer(-16);r.getPluginConfigDefaults(n);var c=i().getInt32(n+0,!0),t=i().getInt32(n+4,!0),e=i().getInt32(n+8,!0);if(e)throw p(t);return p(c)}finally{r.__wbindgen_add_to_stack_pointer(16)}}function Dt(){try{let n=r.__wbindgen_add_to_stack_pointer(-16);r.get_wasm_module(n);var c=i().getInt32(n+0,!0),t=i().getInt32(n+4,!0),e=i().getInt32(n+8,!0);if(e)throw p(t);return p(c)}finally{r.__wbindgen_add_to_stack_pointer(16)}}function Lt(){try{let n=r.__wbindgen_add_to_stack_pointer(-16);r.get_worker_url(n);var c=i().getInt32(n+0,!0),t=i().getInt32(n+4,!0),e=i().getInt32(n+8,!0);if(e)throw p(t);return p(c)}finally{r.__wbindgen_add_to_stack_pointer(16)}}function Nt(c){try{let _=r.__wbindgen_add_to_stack_pointer(-16);r.has_date_format_shape(_,u(c)?0:d(c));var t=i().getInt32(_+0,!0),e=i().getInt32(_+4,!0),n=i().getInt32(_+8,!0);if(n)throw p(e);return t!==0}finally{r.__wbindgen_add_to_stack_pointer(16)}}function Wt(c,t,e){r.init(c,t,e)}function Ut(c){let t=v(c,r.__wbindgen_export,r.__wbindgen_export2),e=w;return r.parse_css_color(t,e)}function Bt(c){let t=v(c,r.__wbindgen_export,r.__wbindgen_export2),e=w;return r.parse_css_gradient(t,e)}function Ht(c){let t=v(c,r.__wbindgen_export,r.__wbindgen_export2),e=w;return r.parse_css_palette(t,e)}function Vt(){return r.plugin_utils()}function $t(c){let t=v(c,r.__wbindgen_export,r.__wbindgen_export2),e=w;r.registerPlugin(t,e)}function Gt(c,t){try{let _=r.__wbindgen_add_to_stack_pointer(-16);r.setColumnConfigDefaults(_,c,u(t)?0:d(t));var e=i().getInt32(_+0,!0),n=i().getInt32(_+4,!0);if(n)throw p(e)}finally{r.__wbindgen_add_to_stack_pointer(16)}}function Jt(c,t){try{let _=r.__wbindgen_add_to_stack_pointer(-16);r.setPluginConfigDefaults(_,c,u(t)?0:d(t));var e=i().getInt32(_+0,!0),n=i().getInt32(_+4,!0);if(n)throw p(e)}finally{r.__wbindgen_add_to_stack_pointer(16)}}function Xt(c){try{let _=r.__wbindgen_add_to_stack_pointer(-16),o=v(c,r.__wbindgen_export,r.__wbindgen_export2),s=w;r.source_column(_,o,s);var t=i().getInt32(_+0,!0),e=i().getInt32(_+4,!0),n=g(t,e);return t!==0&&r.__wbindgen_export6(t,e,1),n}finally{r.__wbindgen_add_to_stack_pointer(16)}}function St(){return{__proto__:null,"./perspective-viewer.wasm_bg.js":{__proto__:null,__wbg_Error_8c4e43fe74559d73:function(t,e){var n=g(t,e);return Error(n)},__wbg_Number_04624de7d0e8332d:function(t){return Number(t)},__wbg_String_8f0eb39a4a4c2f66:function(t,e){let n=String(e),_=v(n,r.__wbindgen_export,r.__wbindgen_export2),o=w;i().setInt32(t+4,o,!0),i().setInt32(t+0,_,!0)},__wbg___wbindgen_bigint_get_as_i64_8fcf4ce7f1ca72a2:function(t,e){let n=e,_=typeof n=="bigint"?n:void 0;i().setBigInt64(t+8,u(_)?BigInt(0):_,!0),i().setInt32(t+0,!u(_),!0)},__wbg___wbindgen_boolean_get_bbbb1c18aa2f5e25:function(t){let e=t,n=typeof e=="boolean"?e:void 0;return u(n)?16777215:n?1:0},__wbg___wbindgen_debug_string_0bc8482c6e3508ae:function(t,e){let n=et(e),_=v(n,r.__wbindgen_export,r.__wbindgen_export2),o=w;i().setInt32(t+4,o,!0),i().setInt32(t+0,_,!0)},__wbg___wbindgen_in_47fa6863be6f2f25:function(t,e){return t in e},__wbg___wbindgen_is_bigint_31b12575b56f32fc:function(t){return typeof t=="bigint"},__wbg___wbindgen_is_function_0095a73b8b156f76:function(t){return typeof t=="function"},__wbg___wbindgen_is_null_ac34f5003991759a:function(t){return t===null},__wbg___wbindgen_is_object_5ae8e5880f2c1fbd:function(t){let e=t;return typeof e=="object"&&e!==null},__wbg___wbindgen_is_string_cd444516edc5b180:function(t){return typeof t=="string"},__wbg___wbindgen_is_undefined_9e4d92534c42d778:function(t){return t===void 0},__wbg___wbindgen_jsval_eq_11888390b0186270:function(t,e){return t===e},__wbg___wbindgen_jsval_loose_eq_9dd77d8cd6671811:function(t,e){return t==e},__wbg___wbindgen_number_get_8ff4255516ccad3e:function(t,e){let n=e,_=typeof n=="number"?n:void 0;i().setFloat64(t+8,u(_)?0:_,!0),i().setInt32(t+0,!u(_),!0)},__wbg___wbindgen_string_get_72fb696202c56729:function(t,e){let n=e,_=typeof n=="string"?n:void 0;var o=u(_)?0:v(_,r.__wbindgen_export,r.__wbindgen_export2),s=w;i().setInt32(t+4,s,!0),i().setInt32(t+0,o,!0)},__wbg___wbindgen_throw_be289d5034ed271b:function(t,e){var n=g(t,e);throw new Error(n)},__wbg__wbg_cb_unref_d9b87ff7982e3b21:function(t){t._wbg_cb_unref()},__wbg_abort_2f0584e03e8e3950:function(t){t.abort()},__wbg_addEventListener_3acb0aad4483804c:function(){return b(function(t,e,n,_){var o=g(e,n);t.addEventListener(o,_)},arguments)},__wbg_addEventListener_5ef04ffb1d3af066:function(){return b(function(t,e,n,_,o){var s=g(e,n);t.addEventListener(s,_,o!==0)},arguments)},__wbg_addEventListener_c917b5aafbcf493f:function(){return b(function(t,e,n,_,o){var s=g(e,n);t.addEventListener(s,_,o)},arguments)},__wbg_add_2b0552fe2d2151c8:function(t,e){return t.add(e)},__wbg_add_5be83378df680c25:function(){return b(function(t,e,n){var _=g(e,n);t.add(_)},arguments)},__wbg_adoptedStyleSheets_542d651fbb47685f:function(t){return t.adoptedStyleSheets},__wbg_adoptedStyleSheets_d149afb005470855:function(t){return t.adoptedStyleSheets},__wbg_appendChild_dea38765a26d346d:function(){return b(function(t,e){return t.appendChild(e)},arguments)},__wbg_append_a992ccc37aa62dc4:function(){return b(function(t,e,n,_,o){var s=g(e,n),a=g(_,o);t.append(s,a)},arguments)},__wbg_apply_2e22c45cb4f12415:function(){return b(function(t,e,n){return Reflect.apply(t,e,n)},arguments)},__wbg_apply_ada2ee1a60ac7b3c:function(){return b(function(t,e,n){return t.apply(e,n)},arguments)},__wbg_assign_6170c0d04d5c26f4:function(t,e){return Object.assign(t,e)},__wbg_asyncIterator_58dd45e58aa3721e:function(){return Symbol.asyncIterator},__wbg_at_dfc235641cc0e40c:function(t,e){return t.at(e)},__wbg_attachShadow_d31cd520620b24d6:function(){return b(function(t,e){return t.attachShadow(e)},arguments)},__wbg_blur_07f34335e06e5234:function(){return b(function(t){t.blur()},arguments)},__wbg_body_3a0b4437dadea6bf:function(t){let e=t.body;return u(e)?0:d(e)},__wbg_body_f67922363a220026:function(t){let e=t.body;return u(e)?0:d(e)},__wbg_bootstrap_c27c331e44072876:function(t,e,n,_,o,s,a){var f=g(e,n),l=g(_,o);return ut(t,f,l,s,a)},__wbg_bottom_c7ec510a18034add:function(t){return t.bottom},__wbg_bubbles_ad88192d3c29e6f9:function(t){return t.bubbles},__wbg_buffer_26d0910f3a5bc899:function(t){return t.buffer},__wbg_button_d86841d0a03adc44:function(t){return t.button},__wbg_cache_key_b02185c5bc89ef2a:function(t){let e=t.__yew_subtree_cache_key;return u(e)?4294967297:e>>>0},__wbg_calculatePath_2fc90e43aaca1a23:function(t,e,n){var _=g(e,n);return t.calculatePath(_)},__wbg_calculatePresizePaths_7c992fef4dd2bc94:function(t){return t.calculatePresizePaths()},__wbg_call_389efe28435a9388:function(){return b(function(t,e){return t.call(e)},arguments)},__wbg_call_41bedb84c3e5c0c9:function(){return b(function(t,e,n,_,o,s){return t.call(e,n,_,o,s)},arguments)},__wbg_call_4708e0c13bdc8e95:function(){return b(function(t,e,n){return t.call(e,n)},arguments)},__wbg_call_812d25f1510c13c8:function(){return b(function(t,e,n,_){return t.call(e,n,_)},arguments)},__wbg_cancelBubble_d93ec09e9c46cd6f:function(t){return t.cancelBubble},__wbg_checked_04db83ac6810bc82:function(t){return t.checked},__wbg_childNodes_75d35de33c9f6fbb:function(t){return t.childNodes},__wbg_children_54099e7692eefa29:function(t){return t.children},__wbg_classList_1a87c34c6d81421e:function(t){return t.classList},__wbg_className_2a1be685f5d518d5:function(t,e){let n=e.className,_=v(n,r.__wbindgen_export,r.__wbindgen_export2),o=w;i().setInt32(t+4,o,!0),i().setInt32(t+0,_,!0)},__wbg_clear_c54bfed3543e695a:function(){return b(function(t){return t.clear()},arguments)},__wbg_click_0e9c20848b655ed3:function(t){t.click()},__wbg_clientHeight_6432ff0d61ccfe7d:function(t){return t.clientHeight},__wbg_clientWidth_dcf89c40d88df4a3:function(t){return t.clientWidth},__wbg_clientX_a3c5f4ff30e91264:function(t){return t.clientX},__wbg_clientY_e28509acb9b4a42a:function(t){return t.clientY},__wbg_client_new:function(t){return C.__wrap(t)},__wbg_clipboard_98c5a32249fa8416:function(t){return t.clipboard},__wbg_clipboard_write_f46af341eab42a52:function(){return b(function(t,e,n){var _=g(t,e);return at(_,n)},arguments)},__wbg_cloneNode_b85e9102a9a31b29:function(){return b(function(t,e){return t.cloneNode(e!==0)},arguments)},__wbg_cloneNode_eaf4ea08ebf633a5:function(){return b(function(t){return t.cloneNode()},arguments)},__wbg_close_fad2f0ee451926ed:function(t){t.close()},__wbg_closest_11206fe6e0fb4e4e:function(){return b(function(t,e,n){var _=g(e,n);let o=t.closest(_);return u(o)?0:d(o)},arguments)},__wbg_code_dee0dae4730408e1:function(t,e){let n=e.code,_=v(n,r.__wbindgen_export,r.__wbindgen_export2),o=w;i().setInt32(t+4,o,!0),i().setInt32(t+0,_,!0)},__wbg_column_config_schema_1ff253655756a26c:function(){return b(function(t,e,n,_,o,s,a,f,l,m,h,y){var k=g(e,n),j=g(_,o),M=g(s,a),Tt=g(h,y);return t.column_config_schema(k,j,M,f,l,m,Tt)},arguments)},__wbg_composedPath_9154ab2547c668d5:function(t){return t.composedPath()},__wbg_construct_86626e847de3b629:function(){return b(function(t,e){return Reflect.construct(t,e)},arguments)},__wbg_contains_1056459c33f961e8:function(t,e){return t.contains(e)},__wbg_contains_6f4d5df35ef8a13a:function(t,e,n){var _=g(e,n);return t.contains(_)},__wbg_contentRect_4724bf0a49ca2651:function(t){return t.contentRect},__wbg_contentWindow_9efd0073ff9fa45b:function(t){let e=t.contentWindow;return u(e)?0:d(e)},__wbg_createElementNS_ee00621496b30ec2:function(){return b(function(t,e,n,_,o){var s=g(e,n),a=g(_,o);return t.createElementNS(s,a)},arguments)},__wbg_createElement_49f60fdcaae809c8:function(){return b(function(t,e,n){var _=g(e,n);return t.createElement(_)},arguments)},__wbg_createObjectURL_918185db6a10a0c8:function(){return b(function(t,e){let n=URL.createObjectURL(e),_=v(n,r.__wbindgen_export,r.__wbindgen_export2),o=w;i().setInt32(t+4,o,!0),i().setInt32(t+0,_,!0)},arguments)},__wbg_createTextNode_55029686c9591bf3:function(t,e,n){var _=g(e,n);return t.createTextNode(_)},__wbg_cssRules_554f47f3049cf066:function(){return b(function(t){return t.cssRules},arguments)},__wbg_cssRules_85954e7c284ec53b:function(t){return t.cssRules},__wbg_cssText_8f3f27e60c824421:function(t,e){let n=e.cssText,_=v(n,r.__wbindgen_export,r.__wbindgen_export2),o=w;i().setInt32(t+4,o,!0),i().setInt32(t+0,_,!0)},__wbg_dataTransfer_d924a622fbe51b06:function(t){let e=t.dataTransfer;return u(e)?0:d(e)},__wbg_data_5330da50312d0bc1:function(t){return t.data},__wbg_dataset_20cb5c72458ae3fc:function(t){return t.dataset},__wbg_debug_46a93995fc6f8820:function(t,e,n,_){console.debug(t,e,n,_)},__wbg_debug_a4099fa12db6cd61:function(t){console.debug(t)},__wbg_decode_a28a47c6d83f2594:function(){return b(function(t,e,n,_,o){let s=e.decode(A(n,_),o),a=v(s,r.__wbindgen_export,r.__wbindgen_export2),f=w;i().setInt32(t+4,f,!0),i().setInt32(t+0,a,!0)},arguments)},__wbg_define_panel_tab_7c24b9ddd1a692b0:function(t,e){var n=g(t,e);gt(n)},__wbg_delete_094d2f860d58bc4d:function(t){t.delete()},__wbg_delete_8318b529ff42aa20:function(t,e,n){var _=g(e,n);delete t[_]},__wbg_deselect_3fb2aa05435328cf:function(){return b(function(t){return t.deselect()},arguments)},__wbg_detail_934cf9545e3214d3:function(t){return t.detail},__wbg_dispatchEvent_dc8dcc7ddca11378:function(){return b(function(t,e){return t.dispatchEvent(e)},arguments)},__wbg_documentElement_723733f86794182a:function(t){let e=t.documentElement;return u(e)?0:d(e)},__wbg_document_ee35a3d3ae34ef6c:function(t){let e=t.document;return u(e)?0:d(e)},__wbg_done_57b39ecd9addfe81:function(t){return t.done},__wbg_draw_036e03f88e0147fe:function(){return b(function(t,e,n,_,o){return t.draw(x.__wrap(e),n===4294967297?void 0:n,_===4294967297?void 0:_,o!==0)},arguments)},__wbg_entries_58c7934c745daac7:function(t){return Object.entries(t)},__wbg_error_3c7d958458bf649b:function(t,e){var n=yt(t,e).slice();r.__wbindgen_export6(t,e*4,4),console.error(...n)},__wbg_error_7534b8e9a36f1ab4:function(t,e){var n=g(t,e);t!==0&&r.__wbindgen_export6(t,e,1),console.error(n)},__wbg_error_794d0ffc9d00d5c3:function(t,e,n,_){console.error(t,e,n,_)},__wbg_error_9a7fe3f932034cde:function(t){console.error(t)},__wbg_error_f852e41c69b0bd84:function(t,e){console.error(t,e)},__wbg_fetch_e6e8e0a221783759:function(t,e){return t.fetch(e)},__wbg_focus_128ff465f65677cc:function(){return b(function(t){t.focus()},arguments)},__wbg_fonts_ba4bc521c555025e:function(t){return t.fonts},__wbg_formatter_new:function(t){return E.__wrap(t)},__wbg_from_bddd64e7d5ff6941:function(t){return Array.from(t)},__wbg_getAttribute_b9f6fc4b689c71b0:function(t,e,n,_){var o=g(n,_);let s=e.getAttribute(o);var a=u(s)?0:v(s,r.__wbindgen_export,r.__wbindgen_export2),f=w;i().setInt32(t+4,f,!0),i().setInt32(t+0,a,!0)},__wbg_getBoundingClientRect_b5c8c34d07878818:function(t){return t.getBoundingClientRect()},__wbg_getComputedStyle_2d1f9dfe4ee7e0b9:function(){return b(function(t,e){let n=t.getComputedStyle(e);return u(n)?0:d(n)},arguments)},__wbg_getContext_2a5764d48600bc43:function(){return b(function(t,e,n){var _=g(e,n);let o=t.getContext(_);return u(o)?0:d(o)},arguments)},__wbg_getEntriesByName_02488cff0bc7581c:function(t,e,n,_,o){var s=g(e,n),a=g(_,o);return t.getEntriesByName(s,a)},__wbg_getPropertyValue_d6911b2a1f9acba9:function(){return b(function(t,e,n,_){var o=g(n,_);let s=e.getPropertyValue(o),a=v(s,r.__wbindgen_export,r.__wbindgen_export2),f=w;i().setInt32(t+4,f,!0),i().setInt32(t+0,a,!0)},arguments)},__wbg_getRandomValues_1c61fac11405ffdc:function(){return b(function(t,e){globalThis.crypto.getRandomValues(A(t,e))},arguments)},__wbg_getReader_804829cfb24eb4dd:function(t){return t.getReader()},__wbg_getRootNode_193e544ed534e810:function(t){return t.getRootNode()},__wbg_getSelection_d345357cda220f17:function(){return b(function(t){let e=t.getSelection();return u(e)?0:d(e)},arguments)},__wbg_getTime_1e3cd1391c5c3995:function(t){return t.getTime()},__wbg_getTimezoneOffset_81776d10a4ec18a8:function(t){return t.getTimezoneOffset()},__wbg_get_0bdeda968867e10e:function(){return b(function(t,e){return Reflect.get(t,e>>>0)},arguments)},__wbg_get_5dd1ee4c9f462865:function(t,e,n,_){var o=g(n,_);let s=e[o];var a=u(s)?0:v(s,r.__wbindgen_export,r.__wbindgen_export2),f=w;i().setInt32(t+4,f,!0),i().setInt32(t+0,a,!0)},__wbg_get_76e04509d1922a04:function(t,e,n){var _=g(e,n);let o=t[_];return u(o)?0:d(o)},__wbg_get_941633a1d2f510cb:function(){return b(function(t,e,n,_){var o=g(n,_);let s=e.get(o);var a=u(s)?0:v(s,r.__wbindgen_export,r.__wbindgen_export2),f=w;i().setInt32(t+4,f,!0),i().setInt32(t+0,a,!0)},arguments)},__wbg_get_9b94d73e6221f75c:function(t,e){return t[e>>>0]},__wbg_get_b3ed3ad4be2bc8ac:function(){return b(function(t,e){return Reflect.get(t,e)},arguments)},__wbg_get_d8db2ad31d529ff8:function(t,e){let n=t[e>>>0];return u(n)?0:d(n)},__wbg_get_static_config_cd1bd90eb42249cd:function(t){return t.get_static_config()},__wbg_get_with_index_d26da38d2c038e1a:function(t,e){let n=t[e>>>0];return u(n)?0:d(n)},__wbg_get_with_ref_key_1dc361bd10053bfe:function(t,e){return t[e]},__wbg_hasAttribute_5d8f52cb4c739280:function(t,e,n){var _=g(e,n);return t.hasAttribute(_)},__wbg_has_991efccb5a701a27:function(t,e){return t.has(e)},__wbg_has_d4e53238966c12b6:function(){return b(function(t,e){return Reflect.has(t,e)},arguments)},__wbg_headers_59a2938db9f80985:function(t){return t.headers},__wbg_height_45209601b4c4ede6:function(t){return t.height},__wbg_height_c2027cf67d1c9b11:function(t){return t.height},__wbg_hidden_8ce6a98b8c12451c:function(t){return t.hidden},__wbg_hidePopover_f52b72171825485d:function(){return b(function(t){t.hidePopover()},arguments)},__wbg_hit_test_55ca46b5d02284c4:function(){return b(function(t,e,n){return t.hit_test(e,n)},arguments)},__wbg_host_fb29f8be35c2517d:function(t){return t.host},__wbg_id_ff64a5892a30d4e9:function(t,e){let n=e.id,_=v(n,r.__wbindgen_export,r.__wbindgen_export2),o=w;i().setInt32(t+4,o,!0),i().setInt32(t+0,_,!0)},__wbg_includes_32215c836f1cd3fb:function(t,e,n){return t.includes(e,n)},__wbg_indexOf_e5f91887d9e5023e:function(t,e,n){return t.indexOf(e,n)},__wbg_info_148d043840582012:function(t){console.info(t)},__wbg_info_9e602cf10c5c690b:function(t,e,n,_){console.info(t,e,n,_)},__wbg_insertBefore_1468142836e61a51:function(){return b(function(t,e,n){return t.insertBefore(e,n)},arguments)},__wbg_insertPanel_cf68957f58280d24:function(t,e,n,_,o){var s=g(e,n);return t.insertPanel(s,_,o)},__wbg_instanceof_ArrayBuffer_c367199e2fa2aa04:function(t){let e;try{e=t instanceof ArrayBuffer}catch{e=!1}return e},__wbg_instanceof_Array_d9eac779cd191cbc:function(t){let e;try{e=t instanceof Array}catch{e=!1}return e},__wbg_instanceof_CanvasRenderingContext2d_4bb052fd1c3d134d:function(t){let e;try{e=t instanceof CanvasRenderingContext2D}catch{e=!1}return e},__wbg_instanceof_CssGroupingRule_875241920a85dfd7:function(t){let e;try{e=t instanceof CSSGroupingRule}catch{e=!1}return e},__wbg_instanceof_CssImportRule_21bd264cef048043:function(t){let e;try{e=t instanceof CSSImportRule}catch{e=!1}return e},__wbg_instanceof_CssStyleRule_23e59108346af0df:function(t){let e;try{e=t instanceof CSSStyleRule}catch{e=!1}return e},__wbg_instanceof_CssStyleSheet_622aeba16e7e2d66:function(t){let e;try{e=t instanceof CSSStyleSheet}catch{e=!1}return e},__wbg_instanceof_CustomEvent_7dc010f377596c94:function(t){let e;try{e=t instanceof CustomEvent}catch{e=!1}return e},__wbg_instanceof_Date_1b9f15b87f10aa4c:function(t){let e;try{e=t instanceof Date}catch{e=!1}return e},__wbg_instanceof_Element_9e662f49ab6c6beb:function(t){let e;try{e=t instanceof Element}catch{e=!1}return e},__wbg_instanceof_Error_8573fe0b0b480f46:function(t){let e;try{e=t instanceof Error}catch{e=!1}return e},__wbg_instanceof_HtmlCanvasElement_3f2f6e1edb1c9792:function(t){let e;try{e=t instanceof HTMLCanvasElement}catch{e=!1}return e},__wbg_instanceof_HtmlElement_5abfac207260fd6f:function(t){let e;try{e=t instanceof HTMLElement}catch{e=!1}return e},__wbg_instanceof_HtmlInputElement_c10b7260b4e0710a:function(t){let e;try{e=t instanceof HTMLInputElement}catch{e=!1}return e},__wbg_instanceof_HtmlLinkElement_5eb5b0855a17d0fc:function(t){let e;try{e=t instanceof HTMLLinkElement}catch{e=!1}return e},__wbg_instanceof_HtmlSelectElement_a1820832b22b0d1e:function(t){let e;try{e=t instanceof HTMLSelectElement}catch{e=!1}return e},__wbg_instanceof_Map_53af74335dec57f4:function(t){let e;try{e=t instanceof Map}catch{e=!1}return e},__wbg_instanceof_Node_da04bd8df43deba3:function(t){let e;try{e=t instanceof Node}catch{e=!1}return e},__wbg_instanceof_Object_1c6af87502b733ed:function(t){let e;try{e=t instanceof Object}catch{e=!1}return e},__wbg_instanceof_Promise_0094681e3519d6ec:function(t){let e;try{e=t instanceof Promise}catch{e=!1}return e},__wbg_instanceof_Response_ee1d54d79ae41977:function(t){let e;try{e=t instanceof Response}catch{e=!1}return e},__wbg_instanceof_ShadowRoot_5285adde3587c73e:function(t){let e;try{e=t instanceof ShadowRoot}catch{e=!1}return e},__wbg_instanceof_Uint8Array_9b9075935c74707c:function(t){let e;try{e=t instanceof Uint8Array}catch{e=!1}return e},__wbg_instanceof_Window_ed49b2db8df90359:function(t){let e;try{e=t instanceof Window}catch{e=!1}return e},__wbg_isArray_d314bb98fcf08331:function(t){return Array.isArray(t)},__wbg_isCollapsed_617e9be3f62f5a25:function(t){return t.isCollapsed},__wbg_isConnected_6110bc2c5462f90e:function(t){return t.isConnected},__wbg_isContentEditable_f5b0ce009dbd035b:function(t){return t.isContentEditable},__wbg_isIntersecting_282800dd7692d7b9:function(t){return t.isIntersecting},__wbg_isSafeInteger_bfbc7332a9768d2a:function(t){return Number.isSafeInteger(t)},__wbg_isSameNode_3caa48d6eb3c880e:function(t,e){return t.isSameNode(e)},__wbg_is_f29129f676e5410c:function(t,e){return Object.is(t,e)},__wbg_item_48715d3212ed96cb:function(t,e){let n=t.item(e>>>0);return u(n)?0:d(n)},__wbg_item_5c82f52b014b3056:function(t,e){let n=t.item(e>>>0);return u(n)?0:d(n)},__wbg_item_64b77e6a26f7de76:function(t,e){let n=t.item(e>>>0);return u(n)?0:d(n)},__wbg_item_ca823df8214b9e2b:function(t,e){let n=t.item(e>>>0);return u(n)?0:d(n)},__wbg_iterator_6ff6560ca1568e55:function(){return Symbol.iterator},__wbg_keyCode_155291a11654466e:function(t){return t.keyCode},__wbg_key_d41e8e825e6bb0e9:function(t,e){let n=e.key,_=v(n,r.__wbindgen_export,r.__wbindgen_export2),o=w;i().setInt32(t+4,o,!0),i().setInt32(t+0,_,!0)},__wbg_keys_b50a709a76add04e:function(t){return Object.keys(t)},__wbg_lastChild_132d67597d5e4aef:function(t){let e=t.lastChild;return u(e)?0:d(e)},__wbg_left_3b7c3c1030d5ca7a:function(t){return t.left},__wbg_length_25851a48867b2afc:function(t){return t.length},__wbg_length_32ed9a279acd054c:function(t){return t.length},__wbg_length_35a7bace40f36eac:function(t){return t.length},__wbg_length_3f12bc1cab862cc3:function(t){return t.length},__wbg_length_e455564ce5cbf46e:function(t){return t.length},__wbg_length_edae0cd13a8d3b71:function(t){return t.length},__wbg_listener_id_3f13203bf7de1e4d:function(t){let e=t.__yew_listener_id;return u(e)?4294967297:e>>>0},__wbg_load_f8d29f3c1bda8dd1:function(t,e,n,_,o){var s=g(e,n),a=g(_,o);return t.load(s,a)},__wbg_long_offset_111986dcfa82355b:function(t,e,n){let _=ot(e,n);var o=u(_)?0:v(_,r.__wbindgen_export,r.__wbindgen_export2),s=w;i().setInt32(t+4,s,!0),i().setInt32(t+0,o,!0)},__wbg_mark_3b530a64b09ba08a:function(){return b(function(t,e,n){var _=g(e,n);t.mark(_)},arguments)},__wbg_maximize_768a2a76a4b36c65:function(t,e,n){var _=g(e,n);t.maximize(_)},__wbg_measureText_9d64a92333bd05ee:function(){return b(function(t,e,n){var _=g(e,n);return t.measureText(_)},arguments)},__wbg_measure_288b48c082eae0fe:function(){return b(function(t,e,n,_,o){var s=g(e,n),a=g(_,o);t.measure(s,a)},arguments)},__wbg_message_9ddc4b9a62a7c379:function(t){return t.message},__wbg_minimize_dbd0f937f6dee24c:function(t){t.minimize()},__wbg_namespaceURI_86e2062c65f0f341:function(t,e){let n=e.namespaceURI;var _=u(n)?0:v(n,r.__wbindgen_export,r.__wbindgen_export2),o=w;i().setInt32(t+4,o,!0),i().setInt32(t+0,_,!0)},__wbg_navigator_43be698ba96fc088:function(t){return t.navigator},__wbg_new_16c83877745f8d12:function(){return b(function(t,e){var n=g(t,e);return new InputEvent(n)},arguments)},__wbg_new_1d5bd472c706b768:function(){return b(function(){return new CSSStyleSheet},arguments)},__wbg_new_245cd5c49157e602:function(t){return new Date(t)},__wbg_new_2ec3ec8c398b20d2:function(){return b(function(){return new TextDecoder},arguments)},__wbg_new_361308b2356cecd0:function(){return new Object},__wbg_new_384a230f8673183c:function(){return b(function(t,e){var n=g(t,e);return new CustomEvent(n)},arguments)},__wbg_new_3eb36ae241fe6f44:function(){return new Array},__wbg_new_406106b44b3d11fa:function(t){return new Set(t)},__wbg_new_421b6e62763e2e1a:function(t){return new st(t)},__wbg_new_4eb33ce33c0ca8fa:function(t){return new ct(t)},__wbg_new_64284bd487f9d239:function(){return b(function(){return new Headers},arguments)},__wbg_new_6f0524fbfa300c47:function(){return b(function(){return new MessageChannel},arguments)},__wbg_new_72b49615380db768:function(t,e){var n=g(t,e);return new Error(n)},__wbg_new_8a6f238a6ece86ea:function(){return new Error},__wbg_new_b5d9e2fb389fef91:function(t,e){try{var n={a:t,b:e},_=(s,a)=>{let f=n.a;n.a=0;try{return ee(f,n.b,s,a)}finally{n.a=f}};return new Promise(_)}finally{n.a=n.b=0}},__wbg_new_b949e7f56150a5d1:function(){return b(function(){return new AbortController},arguments)},__wbg_new_c155239f1b113b68:function(t,e){return new Intl.DateTimeFormat(t,e)},__wbg_new_dca287b076112a51:function(){return new Map},__wbg_new_dd2b680c8bf6ae29:function(t){return new Uint8Array(t)},__wbg_new_from_slice_19d21922ff3c0ae6:function(t,e){return new Uint32Array(xt(t,e))},__wbg_new_from_slice_a3d2629dc1826784:function(t,e){return new Uint8Array(A(t,e))},__wbg_new_no_args_1c7c842f08d00ebb:function(t,e){var n=g(t,e);return new Function(n)},__wbg_new_with_event_init_dict_48877e7ca125f3c1:function(){return b(function(t,e,n){var _=g(t,e);return new CustomEvent(_,n)},arguments)},__wbg_new_with_str_and_init_a61cbc6bdef21614:function(){return b(function(t,e,n){var _=g(t,e);return new Request(_,n)},arguments)},__wbg_new_with_str_sequence_and_options_9b8b0bee99ec6b0f:function(){return b(function(t,e){return new Blob(t,e)},arguments)},__wbg_new_with_u8_array_sequence_08b2096a9f3117c0:function(){return b(function(t){return new Blob(t)},arguments)},__wbg_nextSibling_2e988d9bbe3e06f0:function(t){let e=t.nextSibling;return u(e)?0:d(e)},__wbg_next_3482f54c49e8af19:function(){return b(function(t){return t.next()},arguments)},__wbg_next_418f80d8f5303233:function(t){return t.next},__wbg_now_a3af9a2f4bbaa4d1:function(){return Date.now()},__wbg_now_ebffdf7e580f210d:function(t){return t.now()},__wbg_observe_5e6708451b919d5f:function(t,e){t.observe(e)},__wbg_observe_af2793cae4fa12a3:function(t,e){t.observe(e)},__wbg_of_9ab14f9d4bfb5040:function(t,e){return Array.of(t,e)},__wbg_of_f915f7cd925b21a5:function(t){return Array.of(t)},__wbg_offsetHeight_34f7abc1686733cc:function(t){return t.offsetHeight},__wbg_offsetParent_9627ebca6b03e8b2:function(t){let e=t.offsetParent;return u(e)?0:d(e)},__wbg_offsetWidth_f37b33a53e513101:function(t){return t.offsetWidth},__wbg_offsetX_b76b9bb1f9235de9:function(t){return t.offsetX},__wbg_offsetY_db5c1ddb866e1b82:function(t){return t.offsetY},__wbg_ok_87f537440a0acf85:function(t){return t.ok},__wbg_overlay_9a54db9fc35b9059:function(t){return t.overlay},__wbg_parentElement_75863410a8617953:function(t){let e=t.parentElement;return u(e)?0:d(e)},__wbg_parentNode_d44bd5ec58601e45:function(t){let e=t.parentNode;return u(e)?0:d(e)},__wbg_parse_708461a1feddfb38:function(){return b(function(t,e){var n=g(t,e);return JSON.parse(n)},arguments)},__wbg_performance_06f12ba62483475d:function(t){let e=t.performance;return u(e)?0:d(e)},__wbg_plugin_config_schema_b743680c6a453da9:function(){return b(function(t,e,n){return t.plugin_config_schema(e,n)},arguments)},__wbg_pointerId_466b1bdcaf2fe835:function(t){return t.pointerId},__wbg_pop_80fa29128215a463:function(t){return t.pop()},__wbg_port1_6251ddc5cf5c9287:function(t){return t.port1},__wbg_port2_b2a294b0ede1e13c:function(t){return t.port2},__wbg_postMessage_99dab4742cd26c46:function(){return b(function(t,e,n,_,o){var s=g(n,_);t.postMessage(e,s,o)},arguments)},__wbg_prepend_12ed960547d9dfe1:function(){return b(function(t,e){t.prepend(e)},arguments)},__wbg_presize_dfa10f3c649e13eb:function(){return b(function(t,e,n){return t.presize(e,n)},arguments)},__wbg_preventDefault_cdcfcd7e301b9702:function(t){t.preventDefault()},__wbg_prototypesetcall_bdcdcc5842e4d77d:function(t,e,n){Uint8Array.prototype.set.call(A(t,e),n)},__wbg_push_8ffdcb2063340ba5:function(t,e){return t.push(e)},__wbg_querySelectorAll_1283aae52043a951:function(){return b(function(t,e,n){var _=g(e,n);return t.querySelectorAll(_)},arguments)},__wbg_querySelectorAll_5875742f4e11f759:function(){return b(function(t,e,n){var _=g(e,n);return t.querySelectorAll(_)},arguments)},__wbg_querySelector_1be4292f202b1597:function(){return b(function(t,e,n){var _=g(e,n);let o=t.querySelector(_);return u(o)?0:d(o)},arguments)},__wbg_querySelector_4dc619d02f6cb079:function(){return b(function(t,e,n){var _=g(e,n);let o=t.querySelector(_);return u(o)?0:d(o)},arguments)},__wbg_queueMicrotask_0aa0a927f78f5d98:function(t){return t.queueMicrotask},__wbg_queueMicrotask_5bb536982f78a56f:function(t){queueMicrotask(t)},__wbg_readText_b9ac81623f153a62:function(t){return t.readText()},__wbg_read_68fd377df67e19b0:function(t){return t.read()},__wbg_readyState_cf11f0728fc7b46c:function(t,e){let n=e.readyState,_=v(n,r.__wbindgen_export,r.__wbindgen_export2),o=w;i().setInt32(t+4,o,!0),i().setInt32(t+0,_,!0)},__wbg_realCoordinates_584af19ad1f5c11b:function(t,e){return t.realCoordinates(e)},__wbg_reject_a2176de7f1212be5:function(t){return Promise.reject(t)},__wbg_relatedTarget_1557cded94b97af2:function(t){let e=t.relatedTarget;return u(e)?0:d(e)},__wbg_releasePointerCapture_420ef33c7c5fb6f4:function(){return b(function(t,e){t.releasePointerCapture(e)},arguments)},__wbg_removeAllRanges_39254b77dc6257ab:function(){return b(function(t){t.removeAllRanges()},arguments)},__wbg_removeAttribute_87259aab06d9f286:function(){return b(function(t,e,n){var _=g(e,n);t.removeAttribute(_)},arguments)},__wbg_removeChild_2f0b06213dbc49ca:function(){return b(function(t,e){return t.removeChild(e)},arguments)},__wbg_removeEventListener_0c0902ed5009dd9f:function(){return b(function(t,e,n,_,o){var s=g(e,n);t.removeEventListener(s,_,o!==0)},arguments)},__wbg_removeEventListener_e63328781a5b9af9:function(){return b(function(t,e,n,_){var o=g(e,n);t.removeEventListener(o,_)},arguments)},__wbg_removePanel_29ba55f2424ffcdd:function(t,e,n){var _=g(e,n);return t.removePanel(_)},__wbg_removeProperty_a0d2ff8a76ffd2b1:function(){return b(function(t,e,n,_){var o=g(n,_);let s=e.removeProperty(o),a=v(s,r.__wbindgen_export,r.__wbindgen_export2),f=w;i().setInt32(t+4,f,!0),i().setInt32(t+0,a,!0)},arguments)},__wbg_remove_31c39325eee968fc:function(t){t.remove()},__wbg_remove_f9451697e0bc6ca0:function(){return b(function(t,e,n){var _=g(e,n);t.remove(_)},arguments)},__wbg_render_4455d989731a9fdc:function(){return b(function(t,e,n){return t.render(x.__wrap(e),n)},arguments)},__wbg_replaceSync_54e9ce897fe6ab6a:function(){return b(function(t,e,n){var _=g(e,n);t.replaceSync(_)},arguments)},__wbg_requestAnimationFrame_43682f8e1c5e5348:function(){return b(function(t,e){return t.requestAnimationFrame(e)},arguments)},__wbg_resize_da0bab089a1f215c:function(){return b(function(t){return t.resize()},arguments)},__wbg_resolve_002c4b7d9d8f6b64:function(t){return Promise.resolve(t)},__wbg_resolvedOptions_4c36dbfa1c4ba2bf:function(t){return t.resolvedOptions()},__wbg_restorePhysics_9acd6da9bd58c7e3:function(t,e){t.restorePhysics(e)},__wbg_restoreSync_d0ac45ca9e91ce23:function(t,e){t.restoreSync(e)},__wbg_restore_da296447bbff5915:function(){return b(function(t,e,n){t.restore(e,n)},arguments)},__wbg_restyle_afc3b9cc9ac204f2:function(t){t.restyle()},__wbg_resumeResize_8f9c657a35e561f3:function(t){t.resumeResize()},__wbg_right_154af6c2b1bf0c89:function(t){return t.right},__wbg_run_8bb94fb2fc004bc1:function(){return b(function(t,e){return t.run(e)},arguments)},__wbg_save_a5d23b3c6bfafce5:function(t){return t.save()},__wbg_scrollHeight_25e40881bfad55b6:function(t){return t.scrollHeight},__wbg_scrollLeft_2b817c7719d17438:function(t){return t.scrollLeft},__wbg_scrollTop_0a3a77f9fcbe038e:function(t){return t.scrollTop},__wbg_scrollTop_4161d2a08060cb06:function(t){return t.scrollTop},__wbg_select_16b97b4fe4923ccd:function(t,e,n){var _=g(e,n);return t.select(_)},__wbg_select_f96715f412d93f23:function(t){t.select()},__wbg_selectedIndex_b1465d243fcb7142:function(t){return t.selectedIndex},__wbg_selectionEnd_f3cba543517b4aa8:function(){return b(function(t){let e=t.selectionEnd;return u(e)?4294967297:e>>>0},arguments)},__wbg_selectionStart_9cd0aeff14a21252:function(){return b(function(t){let e=t.selectionStart;return u(e)?4294967297:e>>>0},arguments)},__wbg_selectorText_4ebdf4f8074dafea:function(t,e){let n=e.selectorText,_=v(n,r.__wbindgen_export,r.__wbindgen_export2),o=w;i().setInt32(t+4,o,!0),i().setInt32(t+0,_,!0)},__wbg_setAttribute_cc8e4c8a2a008508:function(){return b(function(t,e,n,_,o){var s=g(e,n),a=g(_,o);t.setAttribute(s,a)},arguments)},__wbg_setDragImage_76defbcc7ff30178:function(t,e,n,_){t.setDragImage(e,n,_)},__wbg_setPointerCapture_420db6f6826eb74b:function(){return b(function(t,e){t.setPointerCapture(e)},arguments)},__wbg_setProperty_cbb25c4e74285b39:function(){return b(function(t,e,n,_,o){var s=g(e,n),a=g(_,o);t.setProperty(s,a)},arguments)},__wbg_setSelectionRange_301eef1c51e01d2a:function(){return b(function(t,e,n){t.setSelectionRange(e>>>0,n>>>0)},arguments)},__wbg_setTimeout_21d8cc2869b34c58:function(t,e){return setTimeout(t,e)},__wbg_setTimeout_eff32631ea138533:function(){return b(function(t,e,n){return t.setTimeout(e,n)},arguments)},__wbg_set_1eb0999cf5d27fc8:function(t,e,n){return t.set(e,n)},__wbg_set_3f1d0b984ed272ed:function(t,e,n){t[e]=n},__wbg_set_6cb8631f80447a67:function(){return b(function(t,e,n){return Reflect.set(t,e,n)},arguments)},__wbg_set_body_9a7e00afe3cfe244:function(t,e){t.body=e},__wbg_set_bubbles_739f291693b2bbec:function(t,e){t.bubbles=e!==0},__wbg_set_cache_key_ace1fa875f02b7cd:function(t,e){t.__yew_subtree_cache_key=e>>>0},__wbg_set_capture_d52e7a585f2933c8:function(t,e){t.capture=e!==0},__wbg_set_checked_4b2468680005fbf7:function(t,e){t.checked=e!==0},__wbg_set_className_c1d9e7362164af61:function(t,e,n){var _=g(e,n);t.className=_},__wbg_set_composed_e4a9826a628ca7f8:function(t,e){t.composed=e!==0},__wbg_set_cssText_18380c97092caefa:function(t,e,n){var _=g(e,n);t.cssText=_},__wbg_set_defaultValue_ad528b0a65ceef4a:function(){return b(function(t,e,n){var _=g(e,n);t.defaultValue=_},arguments)},__wbg_set_detail_fa3b358526be3a85:function(t,e){t.detail=e},__wbg_set_dropEffect_042402609f0b7c6b:function(t,e,n){var _=g(e,n);t.dropEffect=_},__wbg_set_f43e577aea94465b:function(t,e,n){t[e>>>0]=n},__wbg_set_fb27b296001e2de9:function(){return b(function(t,e,n,_,o){var s=g(e,n),a=g(_,o);t[s]=a},arguments)},__wbg_set_font_575685c8f7e56957:function(t,e,n){var _=g(e,n);t.font=_},__wbg_set_headers_cfc5f4b2c1f20549:function(t,e){t.headers=e},__wbg_set_innerHTML_edd39677e3460291:function(t,e,n){var _=g(e,n);t.innerHTML=_},__wbg_set_innerText_2f1502f2d0780499:function(t,e,n){var _=g(e,n);t.innerText=_},__wbg_set_listener_id_8b77f7eb9adb712b:function(t,e){t.__yew_listener_id=e>>>0},__wbg_set_method_c3e20375f5ae7fac:function(t,e,n){var _=g(e,n);t.method=_},__wbg_set_mode_6a55f972d62a3c88:function(t,e){t.mode=re[e]},__wbg_set_nodeValue_d947eb0a476b80d7:function(t,e,n){var _=g(e,n);t.nodeValue=_},__wbg_set_onload_7f48f88f0514211d:function(t,e){t.onload=e},__wbg_set_onmessage_0e1ffb1c0d91d2ad:function(t,e){t.onmessage=e},__wbg_set_passive_f411e67e6f28687b:function(t,e){t.passive=e!==0},__wbg_set_scrollLeft_8de8fc187e3a6808:function(t,e){t.scrollLeft=e},__wbg_set_scrollTop_bebe746cd217a3d1:function(t,e){t.scrollTop=e},__wbg_set_scrollTop_fb454582dda63417:function(t,e){t.scrollTop=e},__wbg_set_selectionEnd_01e3269db03d5d2e:function(){return b(function(t,e){t.selectionEnd=e===4294967297?void 0:e},arguments)},__wbg_set_selectionStart_d68d6955c07c2be1:function(){return b(function(t,e){t.selectionStart=e===4294967297?void 0:e},arguments)},__wbg_set_signal_f2d3f8599248896d:function(t,e){t.signal=e},__wbg_set_stream_8a7c5f563fa185b4:function(t,e){t.stream=e!==0},__wbg_set_subtree_id_8be88ea477740786:function(t,e){t.__yew_subtree_id=e>>>0},__wbg_set_type_148de20768639245:function(t,e,n){var _=g(e,n);t.type=_},__wbg_set_value_62a965e38b22b38c:function(t,e,n){var _=g(e,n);t.value=_},__wbg_set_value_c3556fce049236f0:function(t,e,n){var _=g(e,n);t.value=_},__wbg_set_value_ddc3bd01a8467bf1:function(t,e,n){var _=g(e,n);t.value=_},__wbg_shadowRoot_14828067c5922da7:function(t){let e=t.shadowRoot;return u(e)?0:d(e)},__wbg_sheet_38c9043b5f37d85d:function(t){let e=t.sheet;return u(e)?0:d(e)},__wbg_shiftKey_5558a3288542c985:function(t){return t.shiftKey},__wbg_shiftKey_564be91ec842bcc4:function(t){return t.shiftKey},__wbg_showPicker_ba1d36381dae3011:function(){return b(function(t){t.showPicker()},arguments)},__wbg_showPopover_7166cd0808998024:function(){return b(function(t){t.showPopover()},arguments)},__wbg_signal_d1285ecab4ebc5ad:function(t){return t.signal},__wbg_slot_7d421d6c9d6c8352:function(t,e){let n=e.slot,_=v(n,r.__wbindgen_export,r.__wbindgen_export2),o=w;i().setInt32(t+4,o,!0),i().setInt32(t+0,_,!0)},__wbg_split_column_845940d8014186b3:function(t,e,n){var _=g(t,e);return _t(_,n)},__wbg_split_strings_609a320b9dbdefd1:function(t,e,n){var _=g(t,e);return rt(_,n)},__wbg_stack_0ed75d68575b0f3c:function(t,e){let n=e.stack,_=v(n,r.__wbindgen_export,r.__wbindgen_export2),o=w;i().setInt32(t+4,o,!0),i().setInt32(t+0,_,!0)},__wbg_startTime_248495bfbcb427d3:function(t){return t.startTime},__wbg_static_accessor_GLOBAL_12837167ad935116:function(){let t=typeof self>"u"?null:self;return u(t)?0:d(t)},__wbg_static_accessor_GLOBAL_THIS_e628e89ab3b1c95f:function(){let t=typeof globalThis>"u"?null:globalThis;return u(t)?0:d(t)},__wbg_static_accessor_PSP_ea482a8067440c87:function(){return $},__wbg_static_accessor_SELF_a621d3dfbb60d0ce:function(){let t=typeof self>"u"?null:self;return u(t)?0:d(t)},__wbg_static_accessor_WINDOW_f8727f0cf888e0bd:function(){let t=typeof window>"u"?null:window;return u(t)?0:d(t)},__wbg_statusText_556131a02d60f5cd:function(t,e){let n=e.statusText,_=v(n,r.__wbindgen_export,r.__wbindgen_export2),o=w;i().setInt32(t+4,o,!0),i().setInt32(t+0,_,!0)},__wbg_status_89d7e803db911ee7:function(t){return t.status},__wbg_stopPropagation_6e5e2a085214ac63:function(t){t.stopPropagation()},__wbg_stringify_2fdc12d5545a89d9:function(){return b(function(t,e,n){return JSON.stringify(t,e,n)},arguments)},__wbg_stringify_8d1cc6ff383e8bae:function(){return b(function(t){return JSON.stringify(t)},arguments)},__wbg_styleSheet_66d04471448b344e:function(t){let e=t.styleSheet;return u(e)?0:d(e)},__wbg_styleSheets_54de627270238f6f:function(t){return t.styleSheets},__wbg_styleSheets_f6881090d63936f3:function(t){return t.styleSheets},__wbg_style_0b7c9bd318f8b807:function(t){return t.style},__wbg_style_fa56cf251a93275a:function(t){return t.style},__wbg_subtree_id_1739fcadc43deeca:function(t){let e=t.__yew_subtree_id;return u(e)?4294967297:e>>>0},__wbg_table_new:function(t){return z.__wrap(t)},__wbg_tagName_0cf6d7b647352f04:function(t,e){let n=e.tagName,_=v(n,r.__wbindgen_export,r.__wbindgen_export2),o=w;i().setInt32(t+4,o,!0),i().setInt32(t+0,_,!0)},__wbg_target_521be630ab05b11e:function(t){let e=t.target;return u(e)?0:d(e)},__wbg_temporal_offset_275a8140a7c16e3b:function(t,e,n,_,o){var s=g(t,e);return it(s,n,ht(_,o))},__wbg_text_083b8727c990c8c0:function(){return b(function(t){return t.text()},arguments)},__wbg_then_0d9fe2c7b1857d32:function(t,e,n){return t.then(e,n)},__wbg_then_b9e7b3b5f1a9e1b5:function(t,e){return t.then(e)},__wbg_timeStamp_ddfe1bf5c2346d68:function(t){return t.timeStamp},__wbg_toString_964ff7fe6eca8362:function(t){return t.toString()},__wbg_toggleAttribute_d89e5c9e9053c9c4:function(){return b(function(t,e,n,_){var o=g(e,n);return t.toggleAttribute(o,_!==0)},arguments)},__wbg_toggle_52417ca95b874e83:function(){return b(function(t,e,n){var _=g(e,n);return t.toggle(_)},arguments)},__wbg_toggle_b8e3ebf1a7aaeb11:function(){return b(function(t,e,n,_){var o=g(e,n);return t.toggle(o,_!==0)},arguments)},__wbg_top_3d27ff6f468cf3fc:function(t){return t.top},__wbg_trace_9007714a6fbee374:function(t){console.trace(t)},__wbg_trace_bd16b570941b54fb:function(t,e,n,_){console.trace(t,e,n,_)},__wbg_type_4edffca24c42b74d:function(t,e){let n=e.type,_=v(n,r.__wbindgen_export,r.__wbindgen_export2),o=w;i().setInt32(t+4,o,!0),i().setInt32(t+0,_,!0)},__wbg_unobserve_8b10f946f2f57b7e:function(t,e){t.unobserve(e)},__wbg_unobserve_fdcd84530fa25ce6:function(t,e){t.unobserve(e)},__wbg_update_4362e3fed0cf1cc6:function(){return b(function(t,e,n,_,o){return t.update(x.__wrap(e),n===4294967297?void 0:n,_===4294967297?void 0:_,o!==0)},arguments)},__wbg_valueAsNumber_5292e7ed56db5658:function(t){return t.valueAsNumber},__wbg_value_0546255b415e96c1:function(t){return t.value},__wbg_value_15684899da869c95:function(t,e){let n=e.value,_=v(n,r.__wbindgen_export,r.__wbindgen_export2),o=w;i().setInt32(t+4,o,!0),i().setInt32(t+0,_,!0)},__wbg_value_d402dce7dcb16251:function(t,e){let n=e.value,_=v(n,r.__wbindgen_export,r.__wbindgen_export2),o=w;i().setInt32(t+4,o,!0),i().setInt32(t+0,_,!0)},__wbg_value_e506a07878790ca0:function(t,e){let n=e.value,_=v(n,r.__wbindgen_export,r.__wbindgen_export2),o=w;i().setInt32(t+4,o,!0),i().setInt32(t+0,_,!0)},__wbg_values_5da93bc719d272cf:function(t){return Object.values(t)},__wbg_view_new:function(t){return x.__wrap(t)},__wbg_view_unwrap:function(t){return x.__unwrap(t)},__wbg_virtualdataslice_new:function(t){return O.__wrap(t)},__wbg_warn_a40b971467b219c7:function(t,e,n,_){console.warn(t,e,n,_)},__wbg_warn_f7ae1b2e66ccb930:function(t){console.warn(t)},__wbg_which_78ecd90ab7c6bdd6:function(t){return t.which},__wbg_width_7444cca5dfea0645:function(t){return t.width},__wbg_width_9bbf873307a2ac4e:function(t){return t.width},__wbg_width_ae46cb8e98ee102f:function(t){return t.width},__wbindgen_cast_0000000000000001:function(t,e){return T(t,e,r.__wasm_bindgen_func_elem_22667,Qt)},__wbindgen_cast_0000000000000002:function(t,e){return T(t,e,r.__wasm_bindgen_func_elem_5739,bt)},__wbindgen_cast_0000000000000003:function(t,e){return I(t,e,r.__wasm_bindgen_func_elem_5739,F)},__wbindgen_cast_0000000000000004:function(t,e){return I(t,e,r.__wasm_bindgen_func_elem_5739,F)},__wbindgen_cast_0000000000000005:function(t,e){return I(t,e,r.__wasm_bindgen_func_elem_5739,F)},__wbindgen_cast_0000000000000006:function(t,e){return I(t,e,r.__wasm_bindgen_func_elem_5739,F)},__wbindgen_cast_0000000000000007:function(t,e){return T(t,e,r.__wasm_bindgen_func_elem_5739,bt)},__wbindgen_cast_0000000000000008:function(t,e){return I(t,e,r.__wasm_bindgen_func_elem_5739,F)},__wbindgen_cast_0000000000000009:function(t,e){return I(t,e,r.__wasm_bindgen_func_elem_5739,F)},__wbindgen_cast_000000000000000a:function(t,e){return T(t,e,r.__wasm_bindgen_func_elem_5739,ne)},__wbindgen_cast_000000000000000b:function(t,e){return I(t,e,r.__wasm_bindgen_func_elem_23371,ft)},__wbindgen_cast_000000000000000c:function(t,e){return I(t,e,r.__wasm_bindgen_func_elem_23371,ft)},__wbindgen_cast_000000000000000d:function(t,e){return I(t,e,r.__wasm_bindgen_func_elem_23371,Yt)},__wbindgen_cast_000000000000000e:function(t,e){return T(t,e,r.__wasm_bindgen_func_elem_24685,Zt)},__wbindgen_cast_000000000000000f:function(t,e){return T(t,e,r.__wasm_bindgen_func_elem_24685,Kt)},__wbindgen_cast_0000000000000010:function(t,e){return I(t,e,r.__wasm_bindgen_func_elem_29724,te)},__wbindgen_cast_0000000000000011:function(t){return t},__wbindgen_cast_0000000000000012:function(t){return t},__wbindgen_cast_0000000000000013:function(t,e){var n=g(t,e);return n},__wbindgen_cast_0000000000000014:function(t,e){return _e(t,e)},__wbindgen_cast_0000000000000015:function(t,e){return ht(t,e)},__wbindgen_cast_0000000000000016:function(t,e){return oe(t,e)},__wbindgen_cast_0000000000000017:function(t,e){return xt(t,e)},__wbindgen_cast_0000000000000018:function(t,e){return A(t,e)},__wbindgen_cast_0000000000000019:function(t){return BigInt.asUintN(64,t)},__wbindgen_cast_000000000000001a:function(t,e){var n=yt(t,e).slice();return r.__wbindgen_export6(t,e*4,4),n},__wbindgen_cast_000000000000001b:function(t,e){var n=A(t,e).slice();return r.__wbindgen_export6(t,e*1,1),n},__wbindgen_init_externref_table:function(){let t=r.__wbindgen_externrefs,e=t.grow(4);t.set(0,void 0),t.set(e+0,void 0),t.set(e+1,null),t.set(e+2,!0),t.set(e+3,!1)},__wbindgen_object_is_undefined:function(t){return t===void 0}}}}function Yt(c,t){r.__wasm_bindgen_func_elem_23376(c,t)}function Kt(c,t){r.__wasm_bindgen_func_elem_25551(c,t)}function Zt(c,t){return r.__wasm_bindgen_func_elem_25550(c,t)}function Qt(c,t,e){r.__wasm_bindgen_func_elem_22784(c,t,e)}function bt(c,t,e){r.__wasm_bindgen_func_elem_9792(c,t,e)}function F(c,t,e){r.__wasm_bindgen_func_elem_9793(c,t,e)}function ft(c,t,e){r.__wasm_bindgen_func_elem_23377(c,t,e)}function te(c,t,e){r.__wasm_bindgen_func_elem_29741(c,t,e)}function ee(c,t,e,n){r.__wasm_bindgen_func_elem_38582(c,t,e,n)}function ne(c,t){try{let o=r.__wbindgen_add_to_stack_pointer(-16);r.__wasm_bindgen_func_elem_9794(o,c,t);var e=i().getInt32(o+0,!0),n=i().getInt32(o+4,!0),_=i().getInt32(o+8,!0);if(_)throw p(n);return p(e)}finally{r.__wbindgen_add_to_stack_pointer(16)}}var re=["open","closed"],X=typeof FinalizationRegistry>"u"?{register:()=>{},unregister:()=>{}}:new FinalizationRegistry(c=>r.__wbg_client_free(c>>>0,1)),dt=typeof FinalizationRegistry>"u"?{register:()=>{},unregister:()=>{}}:new FinalizationRegistry(c=>r.__wbg_formatter_free(c>>>0,1)),wt=typeof FinalizationRegistry>"u"?{register:()=>{},unregister:()=>{}}:new FinalizationRegistry(c=>r.__wbg_genericsqlvirtualservermodel_free(c>>>0,1)),lt=typeof FinalizationRegistry>"u"?{register:()=>{},unregister:()=>{}}:new FinalizationRegistry(c=>r.__wbg_perspectivedebugpluginelement_free(c>>>0,1)),Y=typeof FinalizationRegistry>"u"?{register:()=>{},unregister:()=>{}}:new FinalizationRegistry(c=>r.__wbg_perspectiveviewerelement_free(c>>>0,1)),K=typeof FinalizationRegistry>"u"?{register:()=>{},unregister:()=>{}}:new FinalizationRegistry(c=>r.__wbg_proxysession_free(c>>>0,1)),pt=typeof FinalizationRegistry>"u"?{register:()=>{},unregister:()=>{}}:new FinalizationRegistry(c=>r.__wbg_table_free(c>>>0,1)),vt=typeof FinalizationRegistry>"u"?{register:()=>{},unregister:()=>{}}:new FinalizationRegistry(c=>r.__wbg_view_free(c>>>0,1)),Z=typeof FinalizationRegistry>"u"?{register:()=>{},unregister:()=>{}}:new FinalizationRegistry(c=>r.__wbg_virtualdataslice_free(c>>>0,1)),mt=typeof FinalizationRegistry>"u"?{register:()=>{},unregister:()=>{}}:new FinalizationRegistry(c=>r.__wbg_virtualserver_free(c>>>0,1));function d(c){let t=r.__wbindgen_export4();return r.__wbindgen_externrefs.set(t,c),t}function tt(c,t){if(!(c instanceof t))throw new Error(`expected instance of ${t.name}`)}var J=typeof FinalizationRegistry>"u"?{register:()=>{},unregister:()=>{}}:new FinalizationRegistry(c=>c.dtor(c.a,c.b));function et(c){let t=typeof c;if(t=="number"||t=="boolean"||c==null)return`${c}`;if(t=="string")return`"${c}"`;if(t=="symbol"){let _=c.description;return _==null?"Symbol":`Symbol(${_})`}if(t=="function"){let _=c.name;return typeof _=="string"&&_.length>0?`Function(${_})`:"Function"}if(Array.isArray(c)){let _=c.length,o="[";_>0&&(o+=et(c[0]));for(let s=1;s<_;s++)o+=", "+et(c[s]);return o+="]",o}let e=/\\[object ([^\\]]+)\\]/.exec(toString.call(c)),n;if(e&&e.length>1)n=e[1];else return toString.call(c);if(n=="Object")try{return"Object("+JSON.stringify(c)+")"}catch{return"Object"}return c instanceof Error?`${c.name}: ${c.message}\n${c.stack}`:n}function _e(c,t){return c=c>>>0,ie().subarray(c/4,c/4+t)}function ht(c,t){return c=c>>>0,Ct().subarray(c/8,c/8+t)}function oe(c,t){return c=c>>>0,se().subarray(c/4,c/4+t)}function yt(c,t){c=c>>>0;let e=i(),n=[];for(let _=c;_<c+4*t;_+=4)n.push(r.__wbindgen_externrefs.get(e.getUint32(_,!0)));return r.__wbindgen_export5(c,t),n}function xt(c,t){return c=c>>>0,ue().subarray(c/4,c/4+t)}function A(c,t){return c=c>>>0,R().subarray(c/1,c/1+t)}function g(c,t){return c===0?ce(t):ae(c,t)}var S=null;function i(){return(S===null||S.buffer.detached===!0||S.buffer.detached===void 0&&S.buffer!==r.memory.buffer)&&(S=new DataView(r.memory.buffer)),S}var q=null;function ie(){return(q===null||q.byteLength===0)&&(q=new Float32Array(r.memory.buffer)),q}var D=null;function Ct(){return(D===null||D.byteLength===0)&&(D=new Float64Array(r.memory.buffer)),D}function ce(c){return r.__wbindgen_externrefs.get(c)}var L=null;function se(){return(L===null||L.byteLength===0)&&(L=new Int32Array(r.memory.buffer)),L}function ae(c,t){return c=c>>>0,fe(c,t)}var N=null;function ue(){return(N===null||N.byteLength===0)&&(N=new Uint32Array(r.memory.buffer)),N}var W=null;function R(){return(W===null||W.byteLength===0)&&(W=new Uint8Array(r.memory.buffer)),W}function b(c,t){try{return c.apply(this,t)}catch(e){let n=d(e);r.__wbindgen_export3(n)}}function u(c){return c==null}function T(c,t,e,n){let _={a:c,b:t,cnt:1,dtor:e},o=(...s)=>{_.cnt++;try{return n(_.a,_.b,...s)}finally{o._wbg_cb_unref()}};return o._wbg_cb_unref=()=>{--_.cnt===0&&(_.dtor(_.a,_.b),_.a=0,J.unregister(_))},J.register(o,_,_),o}function I(c,t,e,n){let _={a:c,b:t,cnt:1,dtor:e},o=(...s)=>{_.cnt++;let a=_.a;_.a=0;try{return n(a,_.b,...s)}finally{_.a=a,o._wbg_cb_unref()}};return o._wbg_cb_unref=()=>{--_.cnt===0&&(_.dtor(_.a,_.b),_.a=0,J.unregister(_))},J.register(o,_,_),o}function ge(c,t){let e=t(c.length*1,1)>>>0;return R().set(c,e/1),w=c.length,e}function It(c,t){let e=t(c.length*8,8)>>>0;return Ct().set(c,e/8),w=c.length,e}function nt(c,t){let e=t(c.length*4,4)>>>0;for(let n=0;n<c.length;n++){let _=d(c[n]);i().setUint32(e+4*n,_,!0)}return w=c.length,e}function v(c,t,e){if(e===void 0){let a=kt.encode(c),f=t(a.length,1)>>>0;return R().subarray(f,f+a.length).set(a),w=a.length,f}let n=c.length,_=t(n,1)>>>0,o=R(),s=0;for(;s<n;s++){let a=c.charCodeAt(s);if(a>127)break;o[_+s]=a}if(s!==n){s!==0&&(c=c.slice(s)),_=e(_,n,n=s+c.length*3,1)>>>0;let a=R().subarray(_+s,_+n),f=kt.encodeInto(c,a);s+=f.written,_=e(_,n,s,1)>>>0}return w=s,_}function p(c){let t=r.__wbindgen_externrefs.get(c);return r.__wbindgen_export7(c),t}var G=new TextDecoder("utf-8",{ignoreBOM:!0,fatal:!0});G.decode();var be=2146435072,Q=0;function fe(c,t){return Q+=t,Q>=be&&(G=new TextDecoder("utf-8",{ignoreBOM:!0,fatal:!0}),G.decode(),Q=t),G.decode(R().subarray(c,c+t))}var kt=new TextEncoder,w=0,de,r;function Ft(c,t){return r=c.exports,de=t,S=null,q=null,D=null,L=null,N=null,W=null,r.__wbindgen_start(),r}async function we(c,t){if(typeof Response=="function"&&c instanceof Response){if(typeof WebAssembly.instantiateStreaming=="function")try{return await WebAssembly.instantiateStreaming(c,t)}catch(_){if(c.ok&&e(c.type)&&c.headers.get("Content-Type")!=="application/wasm")console.warn("`WebAssembly.instantiateStreaming` failed because your server does not serve Wasm with `application/wasm` MIME type. Falling back to `WebAssembly.instantiate` which is slower. Original error:\\n",_);else throw _}let n=await c.arrayBuffer();return await WebAssembly.instantiate(n,t)}else{let n=await WebAssembly.instantiate(c,t);return n instanceof WebAssembly.Instance?{instance:n,module:c}:n}function e(n){switch(n){case"basic":case"cors":case"default":return!0}return!1}}function le(c){if(r!==void 0)return r;c!==void 0&&(Object.getPrototypeOf(c)===Object.prototype?{module:c}=c:console.warn("using deprecated parameters for `initSync()`; pass a single object instead"));let t=St();c instanceof WebAssembly.Module||(c=new WebAssembly.Module(c));let e=new WebAssembly.Instance(c,t);return Ft(e,c)}async function At(c){if(r!==void 0)return r;c!==void 0&&(Object.getPrototypeOf(c)===Object.prototype?{module_or_path:c}=c:console.warn("using deprecated parameters for the initialization function; pass a single object instead"));let t=St();(typeof c=="string"||typeof Request=="function"&&c instanceof Request||typeof URL=="function"&&c instanceof URL)&&(c=fetch(c));let{instance:e,module:n}=await we(await c,t);return Ft(e,n)}export{C as Client,E as Formatter,U as GenericSQLVirtualServerModel,B as PerspectiveDebugPluginElement,H as PerspectiveViewerElement,P as ProxySession,z as Table,x as View,O as VirtualDataSlice,V as VirtualServer,Pt as css_gradient,zt as css_palette,Ot as date_format_modifiers,At as default,jt as formatter,Mt as getColumnConfigDefaults,qt as getPluginConfigDefaults,Dt as get_wasm_module,Lt as get_worker_url,Nt as has_date_format_shape,Wt as init,le as initSync,Ut as parse_css_color,Bt as parse_css_gradient,Ht as parse_css_palette,Vt as plugin_utils,$t as registerPlugin,Gt as setColumnConfigDefaults,Jt as setPluginConfigDefaults,Xt as source_column};\n';

// worker-stub:./perspective-viewer.worker.ts
var V = null;
async function Le() {
  if (V) return V;
  let e = new Blob([Pe], {
    type: "application/javascript"
  });
  return V = URL.createObjectURL(e), V;
}

// src/ts/plugin_utils/cell_style.ts
var ge = {};
k(ge, {
  cell_style_boolean: () => De,
  cell_style_datetime: () => Ke,
  cell_style_numeric: () => Ye,
  cell_style_string: () => Qe,
  css: () => zt,
  style_cell_flash: () => W
});

// src/ts/plugin_utils/cell_style/pulse.css
var Ae = `/* \u250F\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2513
 * \u2503 \u2588\u2588\u2588\u2588\u2588\u2588 \u2588\u2588\u2588\u2588\u2588\u2588 \u2588\u2588\u2588\u2588\u2588\u2588       \u2588      \u2588      \u2588      \u2588      \u2588 \u2588\u2584  \u2580\u2588\u2588\u2588 \u2588       \u2503
 * \u2503 \u2584\u2584\u2584\u2584\u2584\u2588 \u2588\u2584\u2584\u2584\u2584\u2584 \u2584\u2584\u2584\u2584\u2584\u2588  \u2580\u2580\u2580\u2580\u2580\u2588\u2580\u2580\u2580\u2580\u2580 \u2588 \u2580\u2580\u2580\u2580\u2580\u2588 \u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u258C\u2590\u2588\u2588\u2588 \u2588\u2588\u2588\u2584  \u2580\u2588 \u2588 \u2580\u2580\u2580\u2580\u2580 \u2503
 * \u2503 \u2588\u2580\u2580\u2580\u2580\u2580 \u2588\u2580\u2580\u2580\u2580\u2580 \u2588\u2580\u2588\u2588\u2580\u2580 \u2584\u2584\u2584\u2584\u2584 \u2588 \u2584\u2584\u2584\u2584\u2584\u2588 \u2584\u2584\u2584\u2584\u2584\u2588 \u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2588\u258C\u2590\u2588\u2588\u2588 \u2588\u2588\u2588\u2588\u2588\u2584   \u2588 \u2584\u2584\u2584\u2584\u2584 \u2503
 * \u2503 \u2588      \u2588\u2588\u2588\u2588\u2588\u2588 \u2588  \u2580\u2588\u2584       \u2588 \u2588\u2588\u2588\u2588\u2588\u2588      \u2588      \u2588\u2588\u2588\u258C\u2590\u2588\u2588\u2588 \u2588\u2588\u2588\u2588\u2588\u2588\u2588\u2584 \u2588       \u2503
 * \u2523\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u252B
 * \u2503 Copyright (c) 2017, the Perspective Authors.                              \u2503
 * \u2503 \u254C\u254C\u254C\u254C\u254C\u254C\u254C\u254C\u254C\u254C\u254C\u254C\u254C\u254C\u254C\u254C\u254C\u254C\u254C\u254C\u254C\u254C\u254C\u254C\u254C\u254C\u254C\u254C\u254C\u254C\u254C\u254C\u254C\u254C\u254C\u254C\u254C\u254C\u254C\u254C\u254C\u254C\u254C\u254C\u254C\u254C\u254C\u254C\u254C\u254C\u254C\u254C\u254C\u254C\u254C\u254C\u254C\u254C\u254C\u254C\u254C\u254C\u254C\u254C\u254C\u254C\u254C\u254C\u254C\u254C\u254C\u254C\u254C \u2503
 * \u2503 This file is part of the Perspective library, distributed under the terms \u2503
 * \u2503 of the [Apache License 2.0](https://www.apache.org/licenses/LICENSE-2.0). \u2503
 * \u2517\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u251B
 */

@keyframes pulse_pos {
    0% {
        background-color: var(
            --pulse--background-color-start,
            rgba(0, 128, 255, 0.5)
        );
    }

    100% {
        background-color: var(
            --pulse--background-color-end,
            rgba(0, 128, 255, 0)
        );
    }
}

@keyframes pulse_pos2 {
    0% {
        background-color: var(
            --pulse--background-color-start,
            rgba(0, 128, 255, 0.5)
        );
    }

    100% {
        background-color: var(
            --pulse--background-color-end,
            rgba(0, 128, 255, 0)
        );
    }
}

@keyframes pulse_neg {
    0% {
        background-color: var(
            --pulse--background-color-start,
            rgba(255, 25, 0, 0.5)
        );
    }

    100% {
        background-color: var(
            --pulse--background-color-end,
            rgba(255, 25, 0, 0)
        );
    }
}

@keyframes pulse_neg2 {
    0% {
        background-color: var(
            --pulse--background-color-start,
            rgba(255, 25, 0, 0.5)
        );
    }

    100% {
        background-color: var(
            --pulse--background-color-end,
            rgba(255, 25, 0, 0)
        );
    }
}
`;

// src/ts/plugin_utils/cell_style/boolean.ts
function De(e, t, n, r) {
  if (r._is_hidden_by_aggregate_depth)
    n.style.backgroundColor = "", n.style.color = "";
  else {
    let [_] = r.user === !0 ? e._pos_fg_color : r.user === !1 ? e._neg_fg_color : ["", 0, 0, 0, ""];
    n.style.backgroundColor = "", n.style.color = _;
  }
}

// src/ts/plugin_utils/color.ts
var se = {};
k(se, {
  blend: () => H,
  hslToRgb: () => ie,
  infer_foreground_from_background: () => C,
  make_color_record: () => m,
  mixRgb: () => Ge,
  parseColor: () => h,
  rgbToHex: () => w,
  rgbToHsl: () => ze,
  rgbaToRgb: () => E,
  sampleGradientRgb: () => oe
});
var Oe = /* @__PURE__ */ new Map(), P = null;
function Ne(e) {
  let t = e.startsWith("#") ? e.slice(1) : e;
  if (t.length === 3 || t.length === 4) {
    let n = parseInt(t[0] + t[0], 16), r = parseInt(t[1] + t[1], 16), _ = parseInt(t[2] + t[2], 16);
    if (!isNaN(n) && !isNaN(r) && !isNaN(_))
      return [n, r, _];
  } else if (t.length === 6 || t.length === 8) {
    let n = parseInt(t.slice(0, 2), 16), r = parseInt(t.slice(2, 4), 16), _ = parseInt(t.slice(4, 6), 16);
    if (!isNaN(n) && !isNaN(r) && !isNaN(_))
      return [n, r, _];
  }
  return null;
}
function Fe(e) {
  let t = e.match(
    /^rgba?\(\s*([\d.]+)\s*[, ]\s*([\d.]+)\s*[, ]\s*([\d.]+)/i
  );
  return t ? [
    Math.round(parseFloat(t[1])),
    Math.round(parseFloat(t[2])),
    Math.round(parseFloat(t[3]))
  ] : null;
}
function kt(e) {
  if (!P) {
    let n = document.createElement("canvas");
    n.width = n.height = 1, P = n.getContext("2d");
  }
  if (!P)
    return [0, 0, 0];
  P.fillStyle = "#000", P.fillStyle = e;
  let t = P.fillStyle;
  return Ne(t) ?? Fe(t) ?? [0, 0, 0];
}
function h(e) {
  let t = e.trim(), n = Oe.get(t);
  if (n)
    return n;
  let r = Ne(t) ?? Fe(t) ?? kt(t);
  return Oe.set(t, r), r;
}
function _e(e) {
  return Math.max(0, Math.min(255, Math.round(e))).toString(16).padStart(2, "0");
}
function w([e, t, n]) {
  return `#${_e(e)}${_e(t)}${_e(n)}`;
}
function oe(e, t) {
  if (e.length === 0)
    return [0, 0, 0];
  if (t <= e[0].offset)
    return e[0].rgb;
  let n = e[e.length - 1];
  if (t >= n.offset)
    return n.rgb;
  for (let r = 0; r + 1 < e.length; r++) {
    let _ = e[r], i = e[r + 1];
    if (t > i.offset)
      continue;
    let o = i.offset - _.offset, s = o > 0 ? (t - _.offset) / o : 0;
    return [
      _.rgb[0] + (i.rgb[0] - _.rgb[0]) * s,
      _.rgb[1] + (i.rgb[1] - _.rgb[1]) * s,
      _.rgb[2] + (i.rgb[2] - _.rgb[2]) * s
    ];
  }
  return n.rgb;
}
function ze([e, t, n]) {
  let r = e / 255, _ = t / 255, i = n / 255, o = Math.max(r, _, i), s = Math.min(r, _, i), a = (o + s) / 2, u = o - s, d = 0, c = 0;
  return u !== 0 && (c = a > 0.5 ? u / (2 - o - s) : u / (o + s), o === r ? d = ((_ - i) / u + (_ < i ? 6 : 0)) * 60 : o === _ ? d = ((i - r) / u + 2) * 60 : d = ((r - _) / u + 4) * 60), [d, c, a];
}
function ie([e, t, n]) {
  let r = (e % 360 + 360) % 360 / 360;
  if (t === 0) {
    let s = Math.round(n * 255);
    return [s, s, s];
  }
  let _ = n < 0.5 ? n * (1 + t) : n + t - n * t, i = 2 * n - _, o = (s) => (s < 0 && (s += 1), s > 1 && (s -= 1), s < 1 / 6 ? i + (_ - i) * 6 * s : s < 1 / 2 ? _ : s < 2 / 3 ? i + (_ - i) * (2 / 3 - s) * 6 : i);
  return [
    Math.round(o(r + 1 / 3) * 255),
    Math.round(o(r) * 255),
    Math.round(o(r - 1 / 3) * 255)
  ];
}
function Ge(e, t, n = 0.5) {
  return [
    Math.round(Math.sqrt(e[0] * e[0] * (1 - n) + t[0] * t[0] * n)),
    Math.round(Math.sqrt(e[1] * e[1] * (1 - n) + t[1] * t[1] * n)),
    Math.round(Math.sqrt(e[2] * e[2] * (1 - n) + t[2] * t[2] * n))
  ];
}
function H(e, t) {
  return w(Ge(h(e), [t[0], t[1], t[2]], 0.5));
}
function E([e, t, n, r], _ = [255, 255, 255]) {
  function i(o, s) {
    return ((1 - r) * (_[o] / 255) + r * (s / 255)) * 255;
  }
  return [i(0, e), i(1, t), i(2, n)];
}
function C([e, t, n]) {
  return Math.sqrt(e * e * 0.299 + t * t * 0.587 + n * n * 0.114) > 130 ? "#161616" : "#ffffff";
}
function Rt(e) {
  let [t, n, r] = ze(e), [_, i, o] = e, [s, a, u] = ie([t - 15, n, r]), [d, c, l] = ie([t + 15, n, r]);
  return `linear-gradient(to right top,rgb(${s},${a},${u}),rgb(${_},${i},${o}) 50%,rgb(${d},${c},${l}))`;
}
function m(e) {
  let t = h(e), n = Rt(t);
  return [
    e,
    t[0],
    t[1],
    t[2],
    n,
    `rgba(${t[0]},${t[1]},${t[2]},1)`,
    `rgba(${t[0]},${t[1]},${t[2]},0)`
  ];
}

// src/ts/plugin_utils/column_style.ts
var le = {};
k(le, {
  DATETIME_MODES: () => ce,
  NUMBER_BG_MODES: () => qe,
  NUMBER_FG_MODES: () => We,
  STRING_MODES: () => ae,
  bg_modes_for: () => j,
  fg_modes_for: () => $,
  isMetaColumn: () => He,
  parse_bg_mode: () => x,
  parse_fg_mode: () => v,
  resolve_column_style: () => Lt
});

// src/ts/plugin_utils/native.ts
var Tt = [
  "formatter",
  "source_column",
  "parse_css_color",
  "parse_css_gradient",
  "parse_css_palette",
  "css_gradient",
  "css_palette",
  "has_date_format_shape",
  "date_format_modifiers"
], Be;
function Ue(e) {
  return Object.fromEntries(
    Tt.map((t) => [t, e[t]])
  );
}
function Ve(e) {
  Be = e;
}
function y() {
  return Be;
}

// src/ts/plugin_utils/meta_columns.ts
var Mt = /^__(?:ROW_PATH(?:_\d+)?|ID|GROUPING_ID)__$/;
function He(e) {
  return Mt.test(e);
}

// src/ts/plugin_utils/column_style.ts
var We = [
  "disabled",
  "color",
  "bar",
  "label-bar"
], qe = [
  "disabled",
  "color",
  "gradient",
  "pulse"
], ae = ["disabled", "color", "series"], ce = ["disabled", "color"];
function $(e) {
  switch (e) {
    case "integer":
    case "float":
      return We;
    case "string":
      return ae;
    case "date":
    case "datetime":
      return ce;
    default:
      return [];
  }
}
function j(e) {
  switch (e) {
    case "integer":
    case "float":
      return qe;
    case "string":
      return ae;
    case "date":
    case "datetime":
      return ce;
    default:
      return [];
  }
}
function v(e, t) {
  return $(e).includes(t) ? t : void 0;
}
function x(e, t) {
  return j(e).includes(t) ? t : void 0;
}
function $e(e) {
  if (typeof e != "string")
    return {};
  let t = y().parse_css_gradient(e), n = y().parse_css_palette(e)?.map(w);
  return {
    color: Pt(e) ? m(e) : void 0,
    stops: t,
    palette: n
  };
}
function Pt(e) {
  return !e.trim().toLowerCase().startsWith("linear-gradient(");
}
function je(e) {
  return e ? [
    m(w(e[0].rgb)),
    m(w(e[e.length - 1].rgb))
  ] : [void 0, void 0];
}
function Lt(e) {
  let { fg_color: t, bg_color: n, ...r } = e, _ = $e(t), i = $e(n), [o, s] = je(_.stops), [a, u] = je(i.stops);
  return {
    ...r,
    fg_color: _.color,
    bg_color: i.color,
    fg_stops: _.stops,
    bg_stops: i.stops,
    pos_fg_color: s,
    neg_fg_color: o,
    pos_bg_color: u,
    neg_bg_color: a,
    fg_palette: _.palette,
    bg_palette: i.palette
  };
}

// src/ts/plugin_utils/cell_style/datetime.ts
function Ke(e, t, n, r) {
  let _ = v("datetime", t?.fg_mode) ?? "disabled", i = x("datetime", t?.bg_mode) ?? "disabled", o = "", s = "";
  if (
    // @ts-ignore
    !r._is_hidden_by_aggregate_depth && r.user !== null
  ) {
    if (i === "color") {
      let [a, u, d, c] = t?.bg_color ?? e._color;
      if (s = a, _ !== "color") {
        let l = e._plugin_background;
        o = C(
          E([u, d, c, 1], l)
        );
      }
    }
    _ === "color" && (o = (t?.fg_color ?? e._color)[0]);
  }
  n.style.color = o, n.style.backgroundColor = s;
}

// src/ts/plugin_utils/cell_style/cell_flash.ts
function W(e, t, n, [, , , , , r, _], [, , , , , i, o]) {
  let s = e._ids?.[t.dy ?? 0]?.join("|"), a = e._column_paths[t.x];
  if (e.last_reverse_columns?.has(a) && e.last_reverse_ids?.has(s)) {
    let u = e.last_reverse_ids?.get(s), d = e.last_reverse_columns.get(a);
    e._is_old_viewport ? d !== void 0 && u !== void 0 && e.last_meta?.[d]?.[u] !== void 0 && e.last_meta[d][u] > (t.user ?? 0) ? (n.style.setProperty("--pulse--background-color-start", i), n.style.setProperty("--pulse--background-color-end", o), n.style.animationName === "pulse_neg" ? n.style.animation = "pulse_neg2 0.5s linear" : n.style.animation = "pulse_neg 0.5s linear") : d !== void 0 && u !== void 0 && e.last_meta?.[d]?.[u] !== void 0 && e.last_meta[d][u] < (t.user ?? 0) ? (n.style.setProperty("--pulse--background-color-start", r), n.style.setProperty("--pulse--background-color-end", _), n.style.animationName === "pulse_pos" ? n.style.animation = "pulse_pos2 0.5s linear" : n.style.animation = "pulse_pos 0.5s linear") : u !== t.dy && (n.style.animation = "") : n.style.animation = "";
  } else
    n.style.animation = "";
}

// src/ts/plugin_utils/format.ts
var de = {};
k(de, {
  format_raw: () => ue,
  free_formatters: () => Ot
});
var At = /* @__PURE__ */ new Map(), q = /* @__PURE__ */ new WeakMap();
function Dt(e, t) {
  if (e === "integer" || e === "float")
    return t.number_format;
  if (e === "date" || e === "datetime")
    return t.date_format;
}
function ue(e, t) {
  let n = Dt(e, t), r = At;
  if (n !== void 0) {
    let _ = q.get(t);
    _ === void 0 && (_ = /* @__PURE__ */ new Map(), q.set(t, _)), r = _;
  }
  return r.has(e) || r.set(e, y().formatter(e, n)), r.get(e);
}
function Ot(e) {
  for (let t of Object.values(e)) {
    let n = q.get(t);
    if (n !== void 0) {
      q.delete(t);
      for (let r of n.values())
        r?.free();
    }
  }
}

// src/ts/plugin_utils/cell_style/numeric.ts
var Xe = 1;
function Nt(e, t, n, r, _) {
  if (r == null) {
    e.style.removeProperty("--psp-bar-size"), e.removeAttribute("data-psp-label");
    return;
  }
  let i = Math.max(
    0,
    Math.min(
      Xe,
      Math.abs(r / t.fg_gradient) * Xe
    )
  ), o = Number.isFinite(i) ? (i * 100).toFixed(2) : "100";
  if (e.style.setProperty("--psp-bar-size", `${o}%`), e.style.setProperty("--psp-bar-anchor", r < 0 ? "100%" : "0%"), _) {
    let s = ue(n ?? "float", t);
    e.setAttribute(
      "data-psp-label",
      s ? s.format(r) : String(r)
    );
  } else
    e.removeAttribute("data-psp-label");
}
function Ze(e) {
  return [
    "",
    e._plugin_background[0],
    e._plugin_background[1],
    e._plugin_background[2],
    "",
    "",
    ""
  ];
}
function Ye(e, t, n, r, _, i) {
  let o = v("float", t?.fg_mode) ?? "color", s = x("float", t?.bg_mode) ?? "disabled", a = (_.user ?? 0) > 0, u = (_.user ?? 0) < 0, d = t?.pos_bg_color ?? e._pos_bg_color, c = t?.neg_bg_color ?? e._neg_bg_color, l = a ? d : u ? c : Ze(e);
  if (r.style.position = "", _._is_hidden_by_aggregate_depth)
    r.style.animation = "", r.style.backgroundColor = "";
  else
    switch (s) {
      case "color":
        r.style.animation = "", r.style.backgroundColor = l[0];
        break;
      case "gradient": {
        let S = t?.bg_stops ?? e._default_bg_color_stops, X = 0.5 + 0.5 * Math.max(
          -1,
          Math.min(
            1,
            (_.user ?? 0) / (t?.bg_gradient ?? 1)
          )
        ), D = oe(S, X);
        r.style.animation = "", r.style.color = C(D), r.style.backgroundColor = w(D);
        break;
      }
      case "pulse":
        W(
          e,
          _,
          r,
          d,
          c
        ), r.style.backgroundColor = "";
        break;
      case "disabled":
        r.style.animation = "", r.style.backgroundColor = "";
        break;
    }
  let g = t?.pos_fg_color ?? e._pos_fg_color, f = t?.neg_fg_color ?? e._neg_fg_color, b = a ? g : u ? f : Ze(e), [p, , , , I] = b;
  if (_._is_hidden_by_aggregate_depth) {
    r.style.backgroundColor = "", r.style.color = "", r.style.removeProperty("--psp-bar-size"), r.removeAttribute("data-psp-label");
    return;
  }
  switch (o) {
    case "disabled":
      if (s === "color") {
        let S = e._plugin_background;
        r.style.color = C(
          E(
            [l[1], l[2], l[3], 1],
            S
          )
        );
      } else s !== "gradient" && (r.style.color = "");
      break;
    case "bar":
    case "label-bar":
      r.style.color = "", r.style.setProperty("--psp-label-bar-color", I), r.style.setProperty("--psp-label-bar-bg", p), Nt(
        r,
        t,
        n,
        _.user,
        o === "label-bar"
      );
      break;
    case "color":
      r.style.color = p;
      break;
  }
}

// src/ts/plugin_utils/cell_style/string.ts
function Ft(e, t, n) {
  e._series_color_map.has(t) || (e._series_color_map.set(t, /* @__PURE__ */ new Map()), e._series_color_seed.set(t, 0));
  let r = e._series_color_map.get(t);
  if (!r.has(n)) {
    let _ = e._series_color_seed.get(t) ?? 0;
    r.set(n, _), e._series_color_seed.set(t, _ + 1);
  }
  return r.get(n) ?? 0;
}
function Je(e, t, n) {
  let r = t && t.length > 0 ? t : e._series_palette;
  return r[n % r.length];
}
function Qe(e, t, n, r) {
  let _ = v("string", t?.fg_mode) ?? "disabled", i = x("string", t?.bg_mode) ?? "disabled", o = r.column_header?.[e._config.split_by.length], s = r.user, a = "", u = "";
  if (!r._is_hidden_by_aggregate_depth && s !== null && s !== void 0 && o) {
    let d = _ === "series" || i === "series" ? Ft(e, o, s) : 0, c;
    if (i === "color") {
      let [l, g, f, b] = t?.bg_color ?? e._color;
      u = l, c = [g, f, b];
    } else i === "series" && (u = Je(e, t?.bg_palette, d), c = h(u));
    if (_ === "color")
      a = (t?.fg_color ?? e._color)[0];
    else if (_ === "series")
      a = Je(e, t?.fg_palette, d);
    else if (c !== void 0) {
      let l = e._plugin_background;
      a = C(
        E([...c, 1], l)
      );
    }
  }
  n.style.color = a, n.style.backgroundColor = u, t?.link === !0 && n.children[0] && (n.children[0].style.color = a);
}

// src/ts/plugin_utils/cell_style.ts
var zt = Ae;

// src/ts/plugin_utils/schema.ts
var fe = {};
k(fe, {
  ALIGNS: () => Gt,
  GENERIC_FONT_FAMILIES: () => nt,
  color_group: () => Vt,
  css_font_family: () => Bt,
  format_fields: () => Ut
});
var Gt = [
  "top-left",
  "top",
  "top-right",
  "left",
  "center",
  "right",
  "bottom-left",
  "bottom",
  "bottom-right"
], nt = [
  "inherit",
  "monospace",
  "sans-serif",
  "serif",
  "system-ui"
];
function Bt(e) {
  return nt.includes(e) ? e : `"${e.replace(/["\\]/g, "\\$&")}"`;
}
function Ut(e) {
  return e === "integer" || e === "float" ? [{ kind: "NumberFormat" }] : e === "date" || e === "datetime" ? [{ kind: "DatetimeFormat" }] : [];
}
function Vt(e, t, n) {
  let r = $(e), _ = j(e);
  if (r.length === 0 && _.length === 0)
    return;
  let i = e === "integer" || e === "float" ? "color" : "disabled", o = v(e, t?.fg_mode) ?? i, s = x(e, t?.bg_mode) ?? "disabled";
  return { kind: "Group", key: "color", fields: [
    et("fg_mode", r, i),
    ...tt(e, "fg", o, n),
    et("bg_mode", _, "disabled"),
    ...tt(e, "bg", s, n)
  ] };
}
var Ht = {
  disabled: "Disabled",
  color: "Color",
  bar: "Bar",
  "label-bar": "Gradient",
  gradient: "Gradient",
  pulse: "Pulse",
  series: "Series"
};
function et(e, t, n) {
  return {
    kind: "Enum",
    key: e,
    default: n,
    variants: t.map((r) => ({ value: r, label: Ht[r] }))
  };
}
function tt(e, t, n, r) {
  if (n === "disabled")
    return [];
  let _ = r(), i = `${t}_color`;
  if (e === "integer" || e === "float") {
    let o = _[`_pos_${t}_color`][0], s = _[`_neg_${t}_color`][0], a = n === "gradient" || n === "pulse" ? {
      kind: "GradientStops",
      key: i,
      default: y().css_gradient([
        { color: s, offset: 0 },
        {
          color: w(
            _._plugin_background
          ),
          offset: 0.5
        },
        { color: o, offset: 1 }
      ])
    } : {
      kind: "GradientStops",
      key: i,
      default: y().css_gradient([
        { color: s, offset: 0 },
        { color: o, offset: 1 }
      ]),
      discrete: !0
    };
    return n === "bar" || n === "label-bar" || n === "gradient" ? [
      a,
      {
        kind: "Number",
        key: `${t}_gradient`,
        include: !0,
        default: 0,
        default_stat: "abs_max"
      }
    ] : [a];
  } else return n === "series" ? [
    {
      kind: "Palette",
      key: i,
      default: y().css_palette(_._series_palette)
    }
  ] : [{ kind: "Color", key: i, default: _._color[0] }];
}

// src/ts/plugin_utils/theme_style.ts
var be = {};
k(be, {
  readThemeStyle: () => Wt
});
var $t = "rgba(0, 0, 0, 0)";
function L(e, t, n) {
  let r = window.getComputedStyle(e).getPropertyValue(t).trim();
  return r.length > 0 && r !== $t ? r : n;
}
function jt(e, t) {
  let n = (i) => {
    let o = [];
    for (let s = 1; ; s++) {
      let a = L(e, `${i}${s}--color`, "");
      if (!a)
        break;
      o.push(w(h(a)));
    }
    return o;
  }, r = n("--psp-datagrid--series-");
  if (r.length > 0)
    return r;
  let _ = n("--psp-charts--series-");
  return _.length > 0 ? _ : [w(h(t))];
}
function Wt(e) {
  let t = L(e, "--psp-theme-name", ""), n = h(
    L(e, "--psp--background-color", "#FFFFFF")
  ), r = m(
    L(e, "--psp-datagrid--pos-cell--color", "#338DCD")
  ), _ = m(
    L(e, "--psp-datagrid--neg-cell--color", "#FF5942")
  ), i = m(
    H(r[0], n)
  ), o = m(
    H(_[0], n)
  ), s = m(
    L(e, "--psp-active--color", "#ff0000")
  ), a = jt(e, s[0]), u = [
    {
      rgb: [o[1], o[2], o[3]],
      offset: 0
    },
    { rgb: n, offset: 0.5 },
    {
      rgb: [i[1], i[2], i[3]],
      offset: 1
    }
  ];
  return {
    _theme: t,
    _plugin_background: n,
    _color: s,
    _pos_fg_color: r,
    _neg_fg_color: _,
    _pos_bg_color: i,
    _neg_bg_color: o,
    _default_bg_color_stops: u,
    _series_palette: a
  };
}

// src/ts/plugin_utils/index.ts
function rt(e) {
  let t = Ue(e);
  return Ve(t), Object.freeze({
    ...t,
    format: de,
    cell_style: ge,
    color: se,
    column_style: le,
    schema: fe,
    theme_style: be
  });
}

// src/ts/bootstrap.ts
async function K(e, t) {
  await qt(e, t);
}
var pe;
Kt(async (e) => {
  let t = await Le(), [n, r] = await Promise.all([
    pe === void 0 ? import(
      /* webpackIgnore: true */
      /* @vite-ignore */
      t
    ) : pe,
    e instanceof WebAssembly.Module ? e : WebAssembly.compile(e)
  ]);
  return await n.default({ module_or_path: r }), await n.init(r, t, rt(n)), { glue: n, module: r };
});
function Xt(e) {
  return typeof e == "object" && !(e instanceof Promise) && !(e instanceof Response) && !(e instanceof ArrayBuffer) && !ArrayBuffer.isView(e);
}
async function me(e, t) {
  let n = Xt(e) ? e : { viewer: e }, { viewer: r, migrate: _ } = n;
  if (r === void 0 && _ === void 0)
    throw new Error(
      "init_client requires a wasm source or a {viewer, migrate} registration"
    );
  t !== void 0 && (pe = t), await K({ viewer: r, migrate: _ });
}
async function he() {
  return await we();
}
async function ye(e, t, n) {
  return (await we()).migrate(e, t, n);
}
async function ve(e, t, n) {
  (await we()).validate(e, t, n);
}

// src/ts/perspective-viewer.ts
var Kn = { create_validator: he, init: K, init_client: me, migrate: ye, validate: ve };
export {
  ne as HTMLPerspectiveViewerPluginElement,
  re as PerspectiveSelectDetail,
  he as create_validator,
  Kn as default,
  K as init,
  me as init_client,
  ye as migrate,
  Ct as providers,
  ve as validate
};
//# sourceMappingURL=perspective-viewer.js.map
