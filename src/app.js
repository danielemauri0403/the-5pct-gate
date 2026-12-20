(function(){
"use strict";
var D = window.PC;
var S = D.site, F = D.funds, E = D.events, C = D.computed;
var NS = "http://www.w3.org/2000/svg";
var $ = function(id){ return document.getElementById(id); };

/* ---------- helpers ---------- */
function h(tag, attrs, parent, text){
  var n = document.createElement(tag);
  if (attrs) for (var k in attrs){ if (k === "html") n.innerHTML = attrs[k]; else n.setAttribute(k, attrs[k]); }
  if (text != null) n.textContent = text;
  if (parent) parent.appendChild(n);
  return n;
}
function s(tag, attrs, parent, text){
  var n = document.createElementNS(NS, tag);
  if (attrs) for (var k in attrs) n.setAttribute(k, attrs[k]);
  if (text != null) n.textContent = text;
  if (parent) parent.appendChild(n);
  return n;
}
function esc(t){ return String(t).replace(/[&<>"]/g, function(c){ return {"&":"&amp;","<":"&lt;",">":"&gt;","\"":"&quot;"}[c]; }); }
var MONTHS = ["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"];
function fmtDate(d, prec){
  var p = d.split("-"); var m = MONTHS[+p[1]-1];
  return prec === "month" ? m + " " + p[0] : (+p[2]) + " " + m + " " + p[0];
}
function toT(d){ var p = d.split("-"); return Date.UTC(+p[0], +p[1]-1, +p[2]); }
function addDays(d, n){ return new Date(toT(d) + n * 864e5).toISOString().slice(0, 10); }
function fix(v, n){ return (Math.round(v*Math.pow(10,n))/Math.pow(10,n)).toFixed(n); }
function band(v){ var b = S.index.bands; for (var i=0;i<b.length;i++) if (v <= b[i].to) return b[i].label; return b[b.length-1].label; }
function width(el){ return Math.max(280, Math.floor(el.clientWidth)); }
function svgRoot(el, w, hgt, label){
  el.innerHTML = "";
  var r = s("svg", {width: w, height: hgt, viewBox: "0 0 "+w+" "+hgt, role: "img"}, el);
  if (label) s("title", null, r, label);
  return r;
}
var SERIES = ["var(--s1)","var(--s2)","var(--s3)","var(--s4)"];

/* ---------- tooltip ---------- */
var tip = $("tip");
function showTip(html, ev){
  tip.innerHTML = html; tip.classList.add("on");
  var x = (ev.touches ? ev.touches[0].clientX : ev.clientX), y = (ev.touches ? ev.touches[0].clientY : ev.clientY);
  var tw = tip.offsetWidth, th = tip.offsetHeight;
  var nx = x + 14, ny = y - th - 12;
  if (nx + tw > window.innerWidth - 8) nx = x - tw - 14;
  if (nx < 8) nx = 8;
  if (ny < 8) ny = y + 16;
  tip.style.left = nx + "px"; tip.style.top = ny + "px";
}
function hideTip(){ tip.classList.remove("on"); }
function bindTip(node, html){
  node.style.cursor = "default";
  node.addEventListener("mousemove", function(e){ showTip(html, e); });
  node.addEventListener("mouseleave", hideTip);
  node.addEventListener("touchstart", function(e){ showTip(html, e); }, {passive:true});
}
document.addEventListener("scroll", hideTip, {passive:true});

/* ---------- header / meta ---------- */
var MKT = S.meta.market_as_of && S.meta.market_as_of > S.meta.as_of ? S.meta.market_as_of : null;
$("asof").textContent = MKT ? "Analysis to " + fmtDate(S.meta.as_of) + " · markets to " + fmtDate(MKT) + " · v" + S.meta.version : "Data to " + S.meta.as_of_label + " · v" + S.meta.version;
$("hero-kicker").textContent = S.headline.kicker;
$("hero-req").textContent = S.headline.requested + "%";
$("hero-line").textContent = S.headline.line;
$("foot-ver").textContent = "· version " + S.meta.version + " · analysis to " + S.meta.as_of_label + (MKT ? " · market data to " + fmtDate(MKT) : "");
(function(){ function kv(lbl){ var k = S.kpis.filter(function(x){ return x.label === lbl; })[0]; return k ? k.value + " (" + (k.date ? fmtDate(k.date).replace(/ \d{4}$/, "") : "") + ")" : null; }
  var a = kv("10-year Treasury"), b = kv("US high-yield spread"); if (a && $("cmp-ust")) $("cmp-ust").textContent = a.replace(" ()", ""); if (b && $("cmp-hy")) $("cmp-hy").textContent = b.replace(" ()", "");
  var lu = S.series.ust10.points[S.series.ust10.points.length - 1]; if ($("rates-to")) $("rates-to").textContent = "%, 2022 to " + fmtDate(lu[0]); })();
$("foot-note").textContent = S.meta.author_note + " Not investment advice.";
$("about").textContent = S.meta.author_note;
$("llfi-v").textContent = S.index.llfi.value;
$("sens").textContent = C.sensitivity[0] + " and +" + C.sensitivity[1];

/* ---------- KPIs ---------- */
S.kpis.forEach(function(k){
  var a = h("a", {class: "kpi", href: k.src, "data-tone": k.tone}, $("kpis"));
  if (/^http/.test(k.src)) { a.target = "_blank"; a.rel = "noopener"; }
  h("span", {class: "kpi-l"}, a, k.label);
  h("span", {class: "kpi-v"}, a, k.value);
  h("span", {class: "kpi-s"}, a, k.sub);
});

/* ---------- events ---------- */
var CATS = E.categories;
var EV = E.events.slice().sort(function(a,b){ return a.date < b.date ? 1 : a.date > b.date ? -1 : 0; });
function srcLinks(list, parent){
  var wrap = h("div", {class: "item-s"}, parent);
  list.forEach(function(x){ var a = h("a", {href: x.url, target: "_blank", rel: "noopener"}, wrap, x.name + " ↗"); });
  return wrap;
}
EV.slice(0, 6).forEach(function(e){
  var it = h("article", {class: "item"}, $("latest"));
  var d = h("div", {class: "item-d"}, it);
  h("span", null, d, fmtDate(e.date, e.precision));
  h("span", {class: "chip" + (e.weight === 3 ? " tp" : "")}, d, CATS[e.cat]);
  h("div", {class: "item-t"}, it, e.title);
  h("p", {class: "item-b"}, it, e.body);
  srcLinks(e.src, it);
});

/* ---------- hero bars ---------- */
function heroBars(){
  var el = $("c-hero"); var W = width(el);
  var rows = F.funds.filter(function(f){ return f.q["Q3 2026"] && f.q["Q3 2026"].req != null; })
    .map(function(f){ return {f: f, v: f.q["Q3 2026"]}; })
    .sort(function(a,b){ return b.v.req - a.v.req; });
  var lab = W < 440 ? 64 : 172, rh = 30, top = 22, bot = 22;
  var H = top + rows.length * rh + bot;
  var svg = svgRoot(el, W, H, "Q3 2026 requests versus the 5% cap");
  var defs = s("defs", null, svg);
  var pat = s("pattern", {id: "hatch", width: 5, height: 5, patternUnits: "userSpaceOnUse", patternTransform: "rotate(45)"}, defs);
  s("rect", {width: 5, height: 5, style: "fill:var(--tint)"}, pat);
  s("line", {x1: 0, y1: 0, x2: 0, y2: 5, style: "stroke:var(--hatch);stroke-width:2.4"}, pat);
  var max = Math.max(20, Math.ceil(rows[0].v.req / 10) * 10), x0 = lab, x1 = W - 44;
  var X = function(v){ return x0 + (x1 - x0) * v / max; };
  (max > 20 ? [0,5,10,20,30,40].filter(function(t){ return t <= max; }) : [0,5,10,15,20]).forEach(function(t){
    s("line", {x1: X(t), x2: X(t), y1: top - 4, y2: H - bot, class: "grid-l"}, svg);
    s("text", {x: X(t), y: H - 6, "text-anchor": "middle"}, svg, t + "%");
  });
  rows.forEach(function(r, i){
    var y = top + i * rh + 5, bh = rh - 12, cap = 5;
    var g = s("g", null, svg);
    s("text", {x: 0, y: y + bh/2 + 4, class: "lbl-strong"}, g, W < 440 ? r.f.id : r.f.id + " · " + r.f.manager);
    var paid = Math.min(r.v.req, cap);
    s("rect", {x: X(0), y: y, width: Math.max(0, X(paid) - X(0) - (r.v.req > cap ? 1 : 0)), height: bh, rx: 3, style: "fill:var(--accent)"}, g);
    if (X(r.v.req) - X(cap) > 2) s("rect", {x: X(cap) + 1, y: y, width: X(r.v.req) - X(cap) - 1, height: bh, rx: 3, style: "fill:url(#hatch);stroke:var(--hatch);stroke-width:1"}, g);
    s("text", {x: Math.max(X(r.v.req), X(cap) + 2) + 6, y: y + bh/2 + 4, class: "lbl-strong"}, g, fix(r.v.req, 1) + "%");
    var hit = s("rect", {x: 0, y: y - 4, width: W, height: rh, fill: "transparent"}, g);
    var fill = r.v.req > cap ? Math.round(cap / r.v.req * 100) + "% of each request paid" : "All requests paid";
    bindTip(hit, "<b>" + esc(r.f.name) + "</b>" + fix(r.v.req,1) + "% requested · " + fill + "<br>" + esc(r.v.note));
  });
  s("line", {x1: X(5), x2: X(5), y1: top - 10, y2: H - bot + 2, style: "stroke:var(--bad);stroke-width:2"}, svg);
  s("text", {x: X(5) + 5, y: top - 10, style: "fill:var(--bad);font-weight:500"}, svg, "5% cap");
}

/* ---------- dial ---------- */
function dial(){
  var el = $("c-dial"); var W = Math.min(width(el), 420), H = Math.round(W * 0.58);
  var svg = svgRoot(el, W, H, "Stress index gauge"); svg.setAttribute("class", "dial-svg");
  var cx = W/2, cy = H - 18, R = Math.min(W/2 - 14, H - 30), sw = Math.max(12, R*0.13);
  var cols = ["#3d9a6a","#c9a227","#e0662b","#d4453a"];
  var ang = function(v){ return Math.PI * (1 - v/100); };
  var pt = function(v, r){ var a = ang(v); return [cx + r*Math.cos(a), cy - r*Math.sin(a)]; };
  var lo = 0;
  S.index.bands.forEach(function(b, i){
    var a = pt(lo + 0.6, R), z = pt(b.to - 0.6, R);
    s("path", {d: "M"+a[0]+" "+a[1]+" A"+R+" "+R+" 0 0 1 "+z[0]+" "+z[1], fill: "none", stroke: cols[i], "stroke-width": sw, "stroke-linecap": "butt", opacity: b.label === band(C.latest.total) ? 1 : 0.35}, svg);
    var m = pt((lo + b.to)/2, R + sw/2 + 10);
    lo = b.to;
  });
  [0,25,50,75,100].forEach(function(t){ var p = pt(t, R - sw/2 - 10); s("text", {x: p[0], y: p[1] + 4, "text-anchor": "middle", style: "fill:currentColor;opacity:.55;font-size:10px"}, svg, t); });
  var v = C.latest.total;
  var pIn = pt(v, R - sw/2 - 16), pOut = pt(v, R + sw/2 + 4), a = ang(v), nx = Math.cos(a), ny = Math.sin(a), w2 = 5;
  s("path", {d: "M"+(pIn[0] - ny*w2)+" "+(pIn[1] - nx*w2)+" L"+pOut[0]+" "+pOut[1]+" L"+(pIn[0] + ny*w2)+" "+(pIn[1] + nx*w2)+" Z", style: "fill:currentColor"}, svg);
  s("text", {x: cx, y: cy - R*0.2, "text-anchor": "middle", style: "fill:currentColor;font-family:var(--f-display);font-weight:800;font-size:" + Math.round(R*0.42) + "px"}, svg, fix(v, 0));
  s("text", {x: cx, y: cy - R*0.2 + 20, "text-anchor": "middle", style: "fill:currentColor;opacity:.8;font-size:12px;letter-spacing:.08em"}, svg, band(v).toUpperCase());
  $("dial-q").textContent = C.latest.q + (C.latest.provisional ? " (provisional)" : "");
  var cb = $("dial-comps"); cb.innerHTML = "";
  S.index.components.forEach(function(c, j){
    var row = h("div", {class: "dc-row"}, cb);
    h("span", {class: "dc-n"}, row, c.name);
    var bar = h("span", {class: "dc-bar"}, row); h("span", {style: "width:" + C.latest.score[c.key] + "%;background:" + SERIES[j]}, bar);
    h("span", {class: "dc-v"}, row, fix(C.latest.score[c.key],0));
  });
  var prev = C.history[C.history.length - 2];
  (function(){
    var lt = C.latest, ch = S.index.components.map(function(c){ return {c: c, d: lt.contrib[c.key] - prev.contrib[c.key]}; })
      .sort(function(a, b){ return Math.abs(b.d) - Math.abs(a.d); })[0];
    var carried = Object.keys(lt.flags || {}).some(function(k){ return /carried/.test(lt.flags[k]); });
    $("dial-text").textContent = (lt.total >= prev.total ? "Up" : "Down") + " from " + fix(prev.total,1) + " in " + prev.q + ". The biggest move is " + ch.c.name.toLowerCase() + " (" + (ch.d >= 0 ? "+" : "") + fix(ch.d,1) + " points)." + (carried ? " Redemption inputs are carried from " + prev.q + " until this quarter's tenders report." : "");
  })();
}

/* ---------- queue table ---------- */
var panelOnly = false;
function queueTable(){
  var t = $("queue-tbl"); t.innerHTML = "";
  var th = h("thead", null, t), tr = h("tr", null, th);
  h("th", null, tr, "Fund");
  F.quarters.forEach(function(q){ h("th", null, tr, q); });
  var tb = h("tbody", null, t);
  F.funds.forEach(function(f){
    if (panelOnly && !f.panel) return;
    var r = h("tr", null, tb);
    var td = h("td", null, r);
    var nm = h("div", {class: "q-fund"}, td, f.name);
    h("small", null, nm, f.manager + " · " + f.size + (f.panel ? " · panel" : ""));
    var sl = h("div", {class: "item-s", style: "margin-top:6px"}, td);
    f.src.forEach(function(x){ h("a", {href: x.url, target: "_blank", rel: "noopener"}, sl, x.name + " ↗"); });
    F.quarters.forEach(function(q){
      var c = h("td", null, r); var v = f.q[q];
      if (!v){ var pend = q === F.quarters[F.quarters.length-1] && f.q[F.quarters[F.quarters.length-2]] && f.q[F.quarters[F.quarters.length-2]].status !== "halted"; h("div", {class: "q-empty"}, c, pend ? "pending" : "·"); return; }
      var pct = v.req == null ? 0 : Math.min(55, v.req * 2.4);
      var cell = h("div", {class: "q-cell", style: "background:color-mix(in srgb,var(--s1) " + pct + "%,var(--surface))", tabindex: "0"}, c);
      h("span", {class: "num"}, cell, v.req == null ? "n/a" : fix(v.req,1) + "%");
      var lab = {capped: "Capped at 5%", paid: "Paid in full", raised: "Cap raised, paid", halted: "Tenders ended"}[v.status];
      h("span", {class: "st st-" + v.status}, cell, lab);
      bindTip(cell, "<b>" + esc(f.id + " · " + q) + "</b>" + esc(v.note));
    });
  });
}
$("t-panel").addEventListener("click", function(){ panelOnly = !panelOnly; this.setAttribute("aria-pressed", panelOnly); queueTable(); });

/* ---------- generic line chart ---------- */
function legend(id, items){
  var l = $(id); l.innerHTML = "";
  items.forEach(function(it){ var sp = h("span", null, l); h("i", {style: "background:" + it.c}, sp); sp.appendChild(document.createTextNode(it.n)); });
}

function avgChart(){
  var el = $("c-avg"); var W = width(el), H = 250, L = 34, R = 70, T = 14, B = 26;
  var svg = svgRoot(el, W, H, "Average requests per quarter");
  var qs = ["Q3 2025","Q4 2025","Q1 2026","Q2 2026","Q3 2026"];
  var X = function(i){ return L + (W - L - R) * i / (qs.length - 1); };
  var Y = function(v){ return T + (H - T - B) * (1 - v / 20); };
  [0,5,10,15,20].forEach(function(t){ s("line", {x1: L, x2: W - R, y1: Y(t), y2: Y(t), class: "grid-l"}, svg); s("text", {x: L - 6, y: Y(t) + 4, "text-anchor": "end"}, svg, t + "%"); });
  qs.forEach(function(q, i){ s("text", {x: X(i), y: H - 6, "text-anchor": "middle"}, svg, W < 460 ? q.replace(" 20", " '") : q); });
  s("line", {x1: L, x2: W - R, y1: Y(5), y2: Y(5), style: "stroke:var(--bad);stroke-width:1.5"}, svg);
  s("text", {x: W - R + 6, y: Y(5) + 4, style: "fill:var(--bad)"}, svg, "5% cap");
  var sector = F.sector.map(function(x){ return [qs.indexOf(x.q), x.avg, x.label]; });
  var panel = C.panel.map(function(x){ return [qs.indexOf(x.q), x.avg, x.n + " of 7 panel funds reported"]; });
  [[sector, "var(--s2)", "Sector average"], [panel, "var(--s1)", "Flagship panel"]].forEach(function(ser){
    var pts = ser[0];
    s("path", {d: pts.map(function(p, i){ return (i ? "L" : "M") + X(p[0]) + " " + Y(p[1]); }).join(" "), fill: "none", style: "stroke:" + ser[1] + ";stroke-width:2;stroke-linejoin:round"}, svg);
    pts.forEach(function(p){
      var c = s("circle", {cx: X(p[0]), cy: Y(p[1]), r: 4.5, style: "fill:" + ser[1] + ";stroke:var(--surface);stroke-width:2"}, svg);
      var hit = s("circle", {cx: X(p[0]), cy: Y(p[1]), r: 14, fill: "transparent"}, svg);
      bindTip(hit, "<b>" + ser[2] + " · " + qs[p[0]] + "</b>" + fix(p[1],1) + "% of NAV requested<br>" + esc(p[2]));
    });
    var last = pts[pts.length - 1];
    s("text", {x: X(last[0]) + 8, y: Y(last[1]) + (ser[2] === "Sector average" ? 12 : -4), class: "lbl"}, svg, fix(last[1],1) + "%");
  });
  legend("lg-avg", [{n: "Flagship panel", c: "var(--s1)"}, {n: "Sector average", c: "var(--s2)"}]);
}

/* ---------- index stacked columns ---------- */
function idxChart(){
  var el = $("c-idx"); var W = width(el), H = 280, L = 30, R = 10, T = 22, B = 26;
  var svg = svgRoot(el, W, H, "Stress index by quarter");
  var n = C.history.length, slot = (W - L - R) / n, bw = Math.min(56, slot * 0.56);
  var Y = function(v){ return T + (H - T - B) * (1 - v / 100); };
  [0,25,50,75,100].forEach(function(t){ s("line", {x1: L, x2: W - R, y1: Y(t), y2: Y(t), class: "grid-l"}, svg); s("text", {x: L - 6, y: Y(t) + 4, "text-anchor": "end"}, svg, t); });
  var comps = S.index.components;
  C.history.forEach(function(q, i){
    var cx = L + slot * (i + 0.5), acc = 0;
    comps.forEach(function(c, j){
      var v = q.contrib[c.key]; if (v <= 0) return;
      var y1 = Y(acc + v), y0 = Y(acc);
      var r = s("rect", {x: cx - bw/2, y: y1 + 1, width: bw, height: Math.max(0, y0 - y1 - 2), rx: 2, style: "fill:" + SERIES[j]}, svg);
      bindTip(r, "<b>" + q.q + " · " + c.name + "</b>Input " + q.raw[c.key] + " → score " + fix(q.score[c.key],0) + "<br>× weight " + c.weight + " = " + fix(v,1) + " points");
      acc += v;
    });
    s("text", {x: cx, y: Y(q.total) - 7, "text-anchor": "middle", class: "lbl-strong"}, svg, fix(q.total,0) + (q.provisional ? "*" : ""));
    s("text", {x: cx, y: H - 6, "text-anchor": "middle"}, svg, W < 460 ? q.q.replace(" 20", " '") : q.q);
    if (q.q === S.index.llfi.q){
      var ly = Y(S.index.llfi.value);
      s("line", {x1: cx - bw/2 - 4, x2: cx + bw/2 + 4, y1: ly, y2: ly, style: "stroke:var(--ink);stroke-width:2"}, svg);
      s("text", {x: cx - bw/2 - 8, y: ly + 4, "text-anchor": "end", class: "lbl-strong"}, svg, W > 420 ? "LLFI v1 " + S.index.llfi.value : S.index.llfi.value);
      var hitL = s("rect", {x: cx - bw/2 - 70, y: ly - 8, width: bw + 76, height: 16, fill: "transparent"}, svg);
      bindTip(hitL, "<b>LLFI v1 · " + q.q + ": " + S.index.llfi.value + "</b>" + esc(S.index.llfi.note));
    }
  });
  legend("lg-idx", comps.map(function(c, j){ return {n: c.name + " (" + Math.round(c.weight*100) + "%)", c: SERIES[j]}; }));
}
function compTable(){
  var t = $("comp-tbl"); t.innerHTML = "";
  var tr = h("tr", null, h("thead", null, t));
  ["Component", "Input", "Low / high anchor", "Weight"].forEach(function(x){ h("th", null, tr, x); });
  C.history.forEach(function(q){ h("th", null, tr, q.q.replace(" 20", " '")); });
  var tb = h("tbody", null, t);
  S.index.components.forEach(function(c, j){
    var r = h("tr", null, tb);
    var td = h("td", null, r); var sw = h("span", {class: "sw", style: "background:" + SERIES[j]}, td); td.appendChild(document.createTextNode(c.name));
    h("td", {style: "font-size:13px;color:var(--ink-2)"}, r, c.unit);
    h("td", {class: "num"}, r, c.lo + " / " + c.hi);
    h("td", {class: "num"}, r, Math.round(c.weight * 100) + "%");
    C.history.forEach(function(q){
      var cell = h("td", {class: "num", style: "white-space:nowrap"}, r);
      cell.textContent = q.raw[c.key] + " → " + fix(q.score[c.key],0);
      var fl = q.flags && q.flags[c.key]; if (fl) cell.title = fl;
    });
  });
  var r = h("tr", null, tb);
  h("td", {style: "font-family:var(--f-display);font-weight:800"}, r, "Index");
  h("td", null, r, ""); h("td", null, r, ""); h("td", null, r, "");
  C.history.forEach(function(q){ h("td", {class: "num", style: "font-weight:600"}, r, fix(q.total,1) + (q.provisional ? "*" : "")); });
  var lt = C.latest, prev = C.history[C.history.length-2];
  var top = S.index.components.slice().sort(function(a,b){ return lt.contrib[b.key] - lt.contrib[a.key]; })[0];
  $("idx-read").textContent = lt.q + " reads " + fix(lt.total,1) + " (" + band(lt.total).toLowerCase() + ")" + (lt.provisional ? ", provisionally" : "") + ", against " + fix(prev.total,1) + " in " + prev.q + ". The largest contributor is " + top.name.toLowerCase() + " at " + fix(lt.contrib[top.key],1) + " points. Hover a column segment to see the raw input and its score.";
  $("cmp-idx-a").textContent = fix(C.history[1].total,0) + " (Q4 '25)";
  $("cmp-idx-b").textContent = fix(lt.total,0) + (lt.provisional ? "*" : "") + " (" + lt.q.replace(" 20", " '") + ")";
  var f = "PCSI = " + S.index.components.map(function(c){ return Math.round(c.weight*100) + "% × " + c.key; }).join(" + ") + "\n\n" +
    S.index.components.map(function(c){ return c.key + " = 100 × clamp((" + c.name.toLowerCase() + " − " + c.lo + ") / (" + c.hi + " − " + c.lo + "), 0, 1)"; }).join("\n");
  $("formula").textContent = f;
}

/* ---------- size bars ---------- */
function sizeChart(){
  var el = $("c-size"); var W = width(el);
  var rows = S.size, lab = W < 460 ? 0 : 190, rh = W < 460 ? 52 : 40, T = 6, B = 20;
  var H = T + rows.length * rh + B;
  var svg = svgRoot(el, W, H, "Market size estimates");
  var X = function(v){ return lab + (W - lab - 44) * v / 4; };
  [0,1,2,3,4].forEach(function(t){ s("line", {x1: X(t), x2: X(t), y1: T, y2: H - B, class: "grid-l"}, svg); s("text", {x: X(t), y: H - 4, "text-anchor": "middle"}, svg, "$" + t + "tn"); });
  rows.forEach(function(r, i){
    var y = T + i * rh + (W < 460 ? 20 : 8), bh = 16;
    if (W < 460) s("text", {x: 0, y: y - 6, class: "lbl-strong"}, svg, r.label);
    else s("text", {x: 0, y: y + 12, class: "lbl-strong"}, svg, r.label);
    var b = s("rect", {x: X(0), y: y, width: X(r.value) - X(0), height: bh, rx: 3, style: "fill:var(--s1)"}, svg);
    if (r.range){ s("line", {x1: X(r.range[0]), x2: X(r.range[1]), y1: y + bh/2, y2: y + bh/2, style: "stroke:var(--ink);stroke-width:1.5"}, svg); [0,1].forEach(function(k){ s("line", {x1: X(r.range[k]), x2: X(r.range[k]), y1: y + 3, y2: y + bh - 3, style: "stroke:var(--ink);stroke-width:1.5"}, svg); }); }
    s("text", {x: X(r.range ? r.range[1] : r.value) + 6, y: y + 12, class: "lbl"}, svg, "$" + (r.range ? r.range[0] + "-" + r.range[1] : r.value) + "tn");
    var hit = s("rect", {x: 0, y: y - 18, width: W, height: rh, fill: "transparent"}, svg);
    bindTip(hit, "<b>" + esc(r.label) + "</b>" + esc(r.note) + "<br>Source: " + esc(r.src.name));
  });
}

/* ---------- time-axis line chart ---------- */
function timeChart(elId, opt){
  var el = $(elId); var W = width(el), H = opt.h || 280, L = 34, R = opt.r || 64, T = 16, B = 26;
  var svg = svgRoot(el, W, H, opt.title);
  var t0 = toT(opt.from), t1 = toT(opt.to);
  var X = function(d){ return L + (W - L - R) * (toT(d) - t0) / (t1 - t0); };
  var Y = function(v){ return T + (H - T - B) * (1 - (v - opt.ymin) / (opt.ymax - opt.ymin)); };
  opt.yticks.forEach(function(t){ s("line", {x1: L, x2: W - R, y1: Y(t), y2: Y(t), class: "grid-l"}, svg); s("text", {x: L - 6, y: Y(t) + 4, "text-anchor": "end"}, svg, t + "%"); });
  opt.xticks.forEach(function(d){ if (toT(d) > t1 || toT(d) < t0) return; if (W < 460 && opt.xticksSmall && opt.xticksSmall.indexOf(d) < 0) return; s("line", {x1: X(d), x2: X(d), y1: H - B, y2: H - B + 4, class: "axis-l"}, svg); s("text", {x: X(d), y: H - 6, "text-anchor": "middle"}, svg, opt.xfmt(d)); });
  s("line", {x1: L, x2: W - R, y1: H - B, y2: H - B, class: "axis-l"}, svg);
  (opt.annot || []).forEach(function(a){
    var x = X(a.d); s("line", {x1: x, x2: x, y1: T, y2: H - B, style: "stroke:var(--rule-2);stroke-width:1"}, svg);
    if (W > 420 || a.small) s("text", {x: x + (a.left ? -4 : 4), y: T + 10 + (a.dy || 0), "text-anchor": a.left ? "end" : "start", class: "lbl"}, svg, a.t);
  });
  opt.series.forEach(function(ser, si){
    var d = "";
    if (ser.step){
      ser.pts.forEach(function(p, i){ d += (i ? "H" + X(p[0]) + "V" + Y(p[1]) : "M" + X(p[0]) + " " + Y(p[1])); });
    } else d = ser.pts.map(function(p, i){ return (i ? "L" : "M") + X(p[0]) + " " + Y(p[1]); }).join(" ");
    s("path", {d: d, fill: "none", style: "stroke:" + ser.c + ";stroke-width:2;stroke-linejoin:round"}, svg);
    if (ser.dots) ser.pts.forEach(function(p){ s("circle", {cx: X(p[0]), cy: Y(p[1]), r: 3.5, style: "fill:" + ser.c + ";stroke:var(--surface);stroke-width:1.5"}, svg); });
    var last = ser.pts[ser.pts.length - 1];
    s("text", {x: X(last[0]) + 7, y: Y(last[1]) + 4 + (ser.ldy || 0), class: "lbl-strong"}, svg, fix(last[1], ser.dp == null ? 2 : ser.dp) + "%");
  });
  // crosshair
  var cross = s("line", {y1: T, y2: H - B, style: "stroke:var(--ink-2);stroke-width:1;opacity:0"}, svg);
  var ov = s("rect", {x: L, y: T, width: W - L - R, height: H - T - B, fill: "transparent"}, svg);
  function move(ev){
    var rect = svg.getBoundingClientRect(); var cx = (ev.touches ? ev.touches[0].clientX : ev.clientX) - rect.left;
    var t = t0 + (t1 - t0) * (cx - L) / (W - L - R);
    var html = "", best = null;
    opt.series.forEach(function(ser){
      var v = null, dd = null;
      if (ser.step){ ser.pts.forEach(function(p){ if (toT(p[0]) <= t){ v = p[1]; dd = p[0]; } }); if (v != null) html += "<span style='color:inherit'>" + ser.n + ": " + fix(v,2) + "%</span><br>"; }
      else { var bi = -1, bd = Infinity; ser.pts.forEach(function(p, i){ var k = Math.abs(toT(p[0]) - t); if (k < bd){ bd = k; bi = i; } }); var p = ser.pts[bi]; html += ser.n + ": " + fix(p[1], ser.dp == null ? 2 : ser.dp) + "% <span style='opacity:.7'>(" + fmtDate(p[0]) + ")</span><br>"; }
    });
    var dt = new Date(t); cross.setAttribute("x1", cx); cross.setAttribute("x2", cx); cross.style.opacity = 0.5;
    showTip("<b>" + MONTHS[dt.getUTCMonth()] + " " + dt.getUTCFullYear() + "</b>" + html, ev);
  }
  ov.addEventListener("mousemove", move); ov.addEventListener("touchmove", move, {passive:true}); ov.addEventListener("touchstart", move, {passive:true});
  ov.addEventListener("mouseleave", function(){ cross.style.opacity = 0; hideTip(); });
}
function ratesChart(){
  timeChart("c-rates", {title: "Fed funds and 10-year yield", from: "2022-01-01", to: addDays(S.series.ust10.points[S.series.ust10.points.length - 1][0], 45), ymin: 0, ymax: 6, yticks: [0,1,2,3,4,5,6],
    xticks: ["2022-01-01","2023-01-01","2024-01-01","2025-01-01","2026-01-01","2027-01-01","2028-01-01"], xticksSmall: ["2022-01-01","2024-01-01","2026-01-01","2028-01-01"], xfmt: function(d){ return d.slice(0,4); },
    annot: [{d: "2023-07-26", t: "Peak 5.50%"}, {d: "2026-02-28", t: "Iran war", left: true}, {d: "2026-09-16", t: "Hike", left: true, dy: 16}],
    series: [
      {n: "Fed funds (upper)", c: "var(--s1)", step: true, pts: S.series.fed.steps, ldy: 12},
      {n: "10-year Treasury", c: "var(--s2)", dots: true, pts: S.series.ust10.points, ldy: -4}
    ]});
  legend("lg-rates", [{n: "Fed funds, upper bound", c: "var(--s1)"}, {n: "10-year Treasury yield", c: "var(--s2)"}]);
}
function defChart(){
  timeChart("c-def", {title: "Fitch vs Proskauer default rates", from: "2025-06-01", to: addDays(S.series.fitch.points[S.series.fitch.points.length - 1][0], 30), ymin: 0, ymax: 7, yticks: [0,1,2,3,4,5,6,7],
    xticks: ["2025-07-01","2025-10-01","2026-01-01","2026-04-01","2026-07-01","2026-10-01","2027-01-01","2027-04-01","2027-07-01","2027-10-01"], xticksSmall: ["2025-07-01","2026-01-01","2026-07-01"],
    xfmt: function(d){ var p = d.split("-"); return MONTHS[+p[1]-1] + " '" + p[0].slice(2); },
    series: [
      {n: "Fitch PCDR", c: "var(--s2)", dots: true, pts: S.series.fitch.points, dp: 1},
      {n: "Proskauer", c: "var(--s1)", dots: true, pts: S.series.proskauer.points}
    ]});
  legend("lg-def", [{n: "Fitch private credit default rate (TTM)", c: "var(--s2)"}, {n: "Proskauer default index", c: "var(--s1)"}]);
}

/* ---------- calculator ---------- */
var R = {sofr: $("r-sofr"), spread: $("r-spread"), lev: $("r-lev"), shock: $("r-shock")};
function calc(){
  var sofr = +R.sofr.value, sp = +R.spread.value, lev = +R.lev.value, sh = +R.shock.value / 100;
  $("o-sofr").textContent = fix(sofr,2) + "%"; $("o-spread").textContent = fix(sp,2) + "%"; $("o-lev").textContent = fix(lev,2) + "x"; $("o-shock").textContent = (sh > 0 ? "+" : "") + Math.round(sh*100) + "%";
  var cpn = (sofr + sp) / 100, eb = 1 + sh, int = lev * cpn, icr = eb / int;
  var icr25 = eb / (lev * (cpn + 0.0025));
  $("icr-v").innerHTML = fix(icr,2) + "<small>x</small>";
  var st = icr >= 2 ? ["ok","Comfortable"] : icr >= 1.5 ? ["warn","Thin"] : icr >= 1 ? ["bad","Stressed"] : ["bad","Cannot pay cash interest: PIK or default"];
  $("icr-pill").innerHTML = "<span class='pill " + st[0] + "'>" + st[1] + "</span>";
  $("icr-coupon").textContent = fix(cpn*100,2) + "%";
  $("icr-share").textContent = Math.round(int / eb * 100) + "%";
  $("icr-25").textContent = fix(icr25,2) + "x";
  var head = 1 - int; $("icr-head").textContent = head > 0 ? "-" + Math.round((1 - int/eb) * 100) + "% from here" : "already below 1.0x";
}
Object.keys(R).forEach(function(k){ R[k].addEventListener("input", calc); });
var SOFR_NOW = (S.market && S.market.sofr) || 3.9;
var PRE = {"2021": [0.75,5.5,5.5,0], "2023": [5.3,5.5,5.5,0], "now": [SOFR_NOW,5.5,5.5,0], "stress": [SOFR_NOW + 0.75,5.75,6,-15]};
R.sofr.value = SOFR_NOW;
document.querySelectorAll("[data-preset]").forEach(function(b){ b.addEventListener("click", function(){ var p = PRE[b.getAttribute("data-preset")]; R.sofr.value = p[0]; R.spread.value = p[1]; R.lev.value = p[2]; R.shock.value = p[3]; calc(); }); });
calc();

/* ---------- watchlist ---------- */
(function(){
  var t = $("watch-tbl"); var tr = h("tr", null, h("thead", null, t));
  ["Signal", "Latest reading", "Trigger", "Status", "Why it matters"].forEach(function(x){ h("th", null, tr, x); });
  var tb = h("tbody", null, t);
  var order = {alert: 0, watch: 1, ok: 2};
  S.watchlist.slice().sort(function(a,b){ return order[a.status] - order[b.status]; }).forEach(function(w){
    var r = h("tr", null, tb);
    h("td", null, r, w.signal); h("td", {class: "lr"}, r, w.latest); h("td", null, r, w.trigger);
    var st = h("td", null, r); h("span", {class: "pill " + w.status}, st, {alert: "Alert", watch: "Watch", ok: "Calm"}[w.status]);
    h("td", {class: "why"}, r, w.why);
  });
})();

/* ---------- scenarios ---------- */
S.scenarios.forEach(function(sc){
  var c = h("article", {class: "sc"}, $("scen"));
  var top = h("div", {class: "sc-top"}, c); h("h3", null, top, sc.name);
  var p = h("div", {class: "p"}, top, sc.prob); h("small", null, p, "%");
  var b = h("div", {class: "sc-bar", role: "img", "aria-label": sc.prob + "% probability"}, c);
  h("span", {style: "width:" + sc.prob + "%;background:var(--" + (sc.tone === "ok" ? "ok" : sc.tone === "warn" ? "warn" : "bad") + ")"}, b);
  h("p", {class: "sum"}, c, sc.summary);
  var ul = h("ul", null, c); sc.detail.forEach(function(d){ h("li", null, ul, d); });
});

/* ---------- timeline ---------- */
var activeCat = "all";
(function(){
  var box = $("tl-cats");
  var all = h("button", {class: "tog", type: "button", "aria-pressed": "true", "data-c": "all"}, box, "All");
  Object.keys(CATS).forEach(function(k){ h("button", {class: "tog", type: "button", "aria-pressed": "false", "data-c": k}, box, CATS[k]); });
  box.addEventListener("click", function(e){
    var b = e.target.closest("button"); if (!b) return; activeCat = b.getAttribute("data-c");
    box.querySelectorAll("button").forEach(function(x){ x.setAttribute("aria-pressed", x === b); });
    timeline();
  });
  $("tl-q").addEventListener("input", timeline);
})();
function timeline(){
  var q = $("tl-q").value.trim().toLowerCase(), wrap = $("tl"); wrap.innerHTML = "";
  var list = EV.filter(function(e){ return (activeCat === "all" || e.cat === activeCat) && (!q || (e.title + " " + e.body).toLowerCase().indexOf(q) >= 0); });
  $("tl-count").textContent = list.length + " of " + EV.length + " entries";
  var year = null, grid = null;
  list.forEach(function(e){
    var y = e.date.slice(0,4);
    if (y !== year){ year = y; h("div", {class: "tl-year"}, wrap, y); grid = h("div", {class: "tl"}, wrap); }
    var row = h("div", {class: "tl-row" + (e.weight === 3 ? " tp" : "")}, grid);
    h("div", {class: "tl-date"}, row, fmtDate(e.date, e.precision));
    var m = h("div", {class: "tl-main"}, row);
    var d = h("div", {class: "item-d"}, m); h("span", {class: "chip" + (e.weight === 3 ? " tp" : "")}, d, CATS[e.cat]); if (e.weight === 3) h("span", null, d, "turning point");
    h("div", {class: "item-t"}, m, e.title);
    h("p", {class: "item-b"}, m, e.body);
    srcLinks(e.src, m);
  });
  if (!list.length) h("p", {class: "note"}, wrap, "No entries match. Clear the search or choose All.");
}
timeline();

/* ---------- updates + sources ---------- */
S.updates.forEach(function(u){ var li = h("li", null, $("upd")); h("b", {class: "mono", style: "font-size:13px"}, li, fmtDate(u.date) + " "); li.appendChild(document.createTextNode("· " + u.text)); });
(function(){
  var seen = {}, list = [];
  function add(name, url){ if (!url || !/^http/.test(url) || seen[url]) return; seen[url] = 1; list.push({n: name, u: url}); }
  EV.forEach(function(e){ e.src.forEach(function(x){ add(x.name, x.url); }); });
  F.funds.forEach(function(f){ f.src.forEach(function(x){ add(x.name, x.url); }); });
  F.sector.forEach(function(x){ add(x.src.name, x.src.url); });
  ["fitch","proskauer","fed","ust10"].forEach(function(k){ S.series[k].src.forEach(function(x){ add(x.name, x.url); }); });
  S.size.forEach(function(x){ add(x.src.name, x.src.url); });
  document.querySelectorAll("main a[href^='http']").forEach(function(a){ var host = a.hostname.replace(/^www\./, ""); add(host, a.href); });
  S.kpis.forEach(function(k){ add(k.label, k.src); });
  if (D.loantape) D.loantape.filings.forEach(function(f){ add("SEC EDGAR 10-Q · " + f.name, f.url); });
  list.sort(function(a,b){ return a.n.toLowerCase() < b.n.toLowerCase() ? -1 : 1; });
  list.forEach(function(x){ var li = h("li", null, $("sources")); h("span", null, li, x.n + " · "); h("a", {href: x.u, target: "_blank", rel: "noopener"}, li, x.u.replace(/^https?:\/\/(www\.)?/, "").slice(0, 90)); });
})();

/* ---------- external links open in new tab ---------- */
document.querySelectorAll("main a[href^='http']").forEach(function(a){ a.target = "_blank"; a.rel = "noopener"; });

/* ---------- nav highlight ---------- */
(function(){
  var links = {}; document.querySelectorAll(".nav a").forEach(function(a){ links[a.getAttribute("href").slice(1)] = a; });
  if (!("IntersectionObserver" in window)) return;
  var io = new IntersectionObserver(function(ents){
    ents.forEach(function(en){ if (en.isIntersecting){ Object.keys(links).forEach(function(k){ links[k].classList.toggle("on", k === en.target.id); }); var a = links[en.target.id]; if (a && a.scrollIntoView && a.parentNode.scrollWidth > a.parentNode.clientWidth){ a.parentNode.scrollTo({left: a.offsetLeft - a.parentNode.offsetLeft - 40, behavior: "smooth"}); } } });
  }, {rootMargin: "-45% 0px -50% 0px"});
  document.querySelectorAll("section.sec").forEach(function(sec){ io.observe(sec); });
})();


/* ---------- loan tape ---------- */
var LT = D.loantape;
function pctf(x, d){ return x == null ? "n/a" : fix(x, d == null ? 1 : d) + "%"; }
function holdChips(list, parent){
  var w = h("div", {class: "hold"}, parent);
  list.forEach(function(x){ h("span", {class: "hc" + (x.na ? " na" : "") + (x.m < 80 ? " lo" : "")}, w, x.f + " " + fix(x.m,1) + (x.na ? " NA" : "") + (x.d ? "" : " †") + " · $" + Math.round(x.p) + "m"); });
}
function ltText(){
  if (!LT) return;
  var s = LT.summary;
  var nt = LT.funds.filter(function(f){ return f.type !== "listed"; }).length;
  document.querySelectorAll(".lt-nf").forEach(function(e){ e.textContent = s.funds; });
  if ($("lt-mix")) $("lt-mix").textContent = (s.funds - nt) + " listed and " + nt + " non-traded BDCs";
  if ($("lt-period")) $("lt-period").textContent = fmtDate(s.period);
  $("lt-lede").textContent = "We downloaded the full schedule of investments of " + s.funds + " BDCs for " + fmtDate(s.period) + " from SEC EDGAR: " + s.rows.toLocaleString() + " investment lines, " + s.positions.toLocaleString() + " loans usable for marks, $" + s.debt_par_bn + "bn of debt principal and " + s.borrowers.toLocaleString() + " distinct borrowers. Then we matched borrowers across funds.";
  var k = [
    ["Borrowers held by 2+ managers", s.shared.toLocaleString(), "Out of " + s.borrowers.toLocaleString() + " senior-debt borrowers", "ok"],
    ["Median gap between managers", fix(s.median_gap,1) + " pts", "On the same borrower's senior debt", "ok"],
    ["Gap when a lender marks below 90", fix(s.gap_med_distressed,1) + " pts", "Median, " + s.n_distressed_shared + " stressed shared borrowers", "warn"],
    ["Principal paying some interest in kind", pctf(s.pik_share), pctf(s.pik_at_par_share) + " is PIK and marked 97 or higher", "warn"],
    ["Principal marked below 80", pctf(s.below80_share), pctf(s.below90_share) + " below 90", "bad"],
    ["Stressed borrowers", s.stressed, "$" + s.stressed_par_bn + "bn senior principal across the funds", "bad"]
  ];
  k.forEach(function(x){ var a = h("div", {class: "kpi", "data-tone": x[3]}, $("lt-kpis")); h("span", {class: "kpi-l"}, a, x[0]); h("span", {class: "kpi-v"}, a, x[1]); h("span", {class: "kpi-s"}, a, x[2]); });
  $("lt-f1").textContent = "Of " + s.shared + " borrowers whose senior debt is held by at least two different managers, the median gap between the highest and lowest manager mark is " + fix(s.median_gap,1) + " points. Only " + s.gap5 + " differ by 5 points or more, " + s.gap10 + " by 10 or more and " + s.gap20 + " by 20 or more. Splits like the Medallia example in our April report (91, 82 and 77 cents) exist, but they are the exception.";
  $("lt-f2").textContent = "When every manager marks a shared borrower at 90 or above, the median gap is " + fix(s.gap_med_healthy,1) + " points (" + s.n_healthy_shared + " borrowers). When at least one marks it below 90, the median gap rises to " + fix(s.gap_med_distressed,1) + " points (" + s.n_distressed_shared + " borrowers). Valuation judgement shows up exactly on the loans that are going wrong, which is where marks drive NAV.";
  $("lt-f3").textContent = "On " + s.h2h_n + " borrowers held by both a listed BDC and a non-traded fund, the median difference in marks is " + fix(s.h2h_median,2) + " points. Non-traded funds mark higher by 2 points or more in " + s.h2h_nt_higher2 + " cases and lower in " + s.h2h_nt_lower2 + ". Listed and non-traded funds, including funds run by the same manager, value the same loans the same way. Portfolio averages do differ (see the fund table): non-traded funds show higher average marks because they hold younger loans and fewer troubled names, not because they value identical loans more generously.";
  $("lt-f4").textContent = pctf(s.pik_share) + " of debt principal carries some payment-in-kind interest, and " + pctf(s.pik_at_par_share) + " is both PIK and marked at 97 or above. Not every PIK loan is in trouble: some were structured that way from the start. But PIK added after a loan was made is the main channel through which stress stays out of default statistics, and at quarter-end these loans are carried close to full value.";
  $("lt-f5").textContent = "For " + s.na_disagree + " borrowers, one manager has stopped recognising interest (non-accrual) while another manager holding the same senior debt still books it as income. Some of these reflect different tranches; each is a case where two lenders read the same borrower differently.";
  // tables
  var t = $("lt-disp"), tr = h("tr", null, h("thead", null, t));
  ["Borrower", "Gap", "Managers", "Principal held", "Marks by fund"].forEach(function(x){ h("th", null, tr, x); });
  var tb = h("tbody", null, t);
  LT.dispersion.slice(0, 20).forEach(function(d){
    var r = h("tr", null, tb);
    h("td", {class: "q-fund"}, r, d.issuer);
    var g = h("td", {class: "num", style: "white-space:nowrap"}, r, fix(d.gap,1)); h("span", {class: "gapbar", style: "width:" + Math.min(80, d.gap) + "px"}, g);
    h("td", {class: "num"}, r, d.n);
    h("td", {class: "num"}, r, "$" + Math.round(d.par) + "m");
    holdChips(d.h, h("td", null, r));
  });
  t = $("lt-stress"); tr = h("tr", null, h("thead", null, t));
  ["Borrower", "Principal held", "Funds", "Mark range", "Non-accrual", "Holders"].forEach(function(x){ h("th", null, tr, x); });
  tb = h("tbody", null, t);
  LT.stressed.slice(0, 15).forEach(function(d){
    var r = h("tr", null, tb);
    h("td", {class: "q-fund"}, r, d.issuer);
    h("td", {class: "num"}, r, "$" + Math.round(d.par).toLocaleString() + "m");
    h("td", {class: "num"}, r, d.nf);
    h("td", {class: "num", style: "white-space:nowrap"}, r, fix(d.lo,1) + (d.hi - d.lo >= 0.5 ? "–" + fix(d.hi,1) : ""));
    h("td", null, r, d.na ? "Yes" : "");
    holdChips(d.h, h("td", null, r));
  });
  t = $("lt-val"); tr = h("tr", null, h("thead", null, t));
  ["Fund", "Measure", "Published", "Ours"].forEach(function(x){ h("th", null, tr, x); });
  tb = h("tbody", null, t);
  if (!LT.validation.length){ var r0 = h("tr", null, tb); h("td", {colspan: 4, class: "note"}, r0, "Published figures for this quarter not entered yet."); }
  LT.validation.forEach(function(v){ var r = h("tr", null, tb); h("td", null, r, v[0]); h("td", null, r, v[1]); h("td", {class: "num"}, r, v[2]); h("td", {class: "num"}, r, fix(v[3],2) + "%"); });
  fundTable("wavg_mark", false);
}
var FT_COLS = [["id","Fund"],["type","Type"],["debt_fv_bn","Debt FV $bn"],["wavg_mark","Avg mark"],["below80","% < 80"],["pik","% PIK"],["pik_at_par","% PIK ≥ 97"],["na_cost","Non-accrual"],["stressed_pct","% in stressed names"],["vs_peers","vs other managers"]];
function fundTable(key, asc){
  var t = $("lt-funds"); t.innerHTML = "";
  var tr = h("tr", null, h("thead", null, t));
  FT_COLS.forEach(function(c){
    var th = h("th", {class: "sortable", tabindex: "0", scope: "col"}, tr, c[1]);
    if (c[0] === key) th.setAttribute("aria-sort", asc ? "ascending" : "descending");
    var go = function(){ fundTable(c[0], c[0] === key ? !asc : (c[0] === "id" || c[0] === "type")); };
    th.addEventListener("click", go); th.addEventListener("keydown", function(e){ if (e.key === "Enter") go(); });
  });
  var rows = LT.funds.slice().sort(function(a, b){ var x = a[key], y = b[key]; if (x == null) return 1; if (y == null) return -1; return (x < y ? -1 : x > y ? 1 : 0) * (asc ? 1 : -1); });
  var tb = h("tbody", null, t);
  rows.forEach(function(f){
    var r = h("tr", null, tb);
    var td = h("td", null, r); var a = h("a", {href: f.url, target: "_blank", rel: "noopener", class: "q-fund"}, td, f.id); h("small", {style: "display:block;font-family:var(--f-data);font-size:11px;color:var(--muted)"}, td, f.name);
    h("td", null, r, f.type);
    h("td", {class: "num"}, r, fix(f.debt_fv_bn,1));
    h("td", {class: "num"}, r, fix(f.wavg_mark,1));
    h("td", {class: "num"}, r, pctf(f.below80));
    h("td", {class: "num"}, r, pctf(f.pik));
    h("td", {class: "num"}, r, pctf(f.pik_at_par));
    h("td", {class: "num"}, r, pctf(f.na_cost, 2));
    h("td", {class: "num"}, r, pctf(f.stressed_pct));
    h("td", {class: "num"}, r, f.vs_peers == null ? "n/a" : (f.vs_peers > 0 ? "+" : "") + fix(f.vs_peers,2) + (f.lien_disclosed ? "" : " †"));
  });
}
function histChart(){
  if (!LT) return;
  var el = $("c-hist"); var W = width(el), H = 230, L = 34, R = 8, T = 18, B = 26;
  var svg = svgRoot(el, W, H, "Distribution of marks");
  var hs = LT.summary.hist, n = hs.length, slot = (W - L - R) / n, bw = Math.min(46, slot * 0.7);
  var mx = 70;
  var Y = function(v){ return T + (H - T - B) * (1 - v / mx); };
  [0, 20, 40, 60].forEach(function(t){ s("line", {x1: L, x2: W - R, y1: Y(t), y2: Y(t), class: "grid-l"}, svg); s("text", {x: L - 6, y: Y(t) + 4, "text-anchor": "end"}, svg, t + "%"); });
  hs.forEach(function(b, i){
    var cx = L + slot * (i + 0.5), stressed = i < 3;
    var r = s("rect", {x: cx - bw/2, y: Y(b.pct), width: bw, height: Math.max(1, Y(0) - Y(b.pct)), rx: 3, style: "fill:" + (stressed ? "var(--bad)" : "var(--s1)")}, svg);
    s("text", {x: cx, y: Y(b.pct) - 5, "text-anchor": "middle", class: "lbl-strong"}, svg, b.pct < 1 ? fix(b.pct,1) : fix(b.pct,0));
    s("text", {x: cx, y: H - 6, "text-anchor": "middle"}, svg, b.bin);
    bindTip(r, "<b>Marks " + b.bin + "</b>" + fix(b.pct,2) + "% of debt principal");
  });
}
function peersChart(){
  if (!LT) return;
  var el = $("c-peers"); var W = width(el);
  var rows = LT.funds.filter(function(f){ return f.vs_peers != null && f.shared_n >= 10; }).sort(function(a, b){ return b.vs_peers - a.vs_peers; });
  var rh = 20, T = 8, B = 22, lab = 52, H = T + rows.length * rh + B;
  var svg = svgRoot(el, W, H, "Mark versus other managers");
  var defs = s("defs", null, svg), pat = s("pattern", {id: "hatch2", width: 4, height: 4, patternUnits: "userSpaceOnUse", patternTransform: "rotate(45)"}, defs);
  s("rect", {width: 4, height: 4, style: "fill:var(--tint)"}, pat); s("line", {x1: 0, y1: 0, x2: 0, y2: 4, style: "stroke:var(--s1);stroke-width:2"}, pat);
  var mn = -3, mxv = 1.5, X = function(v){ return lab + (W - lab - 36) * (v - mn) / (mxv - mn); };
  [-3, -2, -1, 0, 1].forEach(function(t){ s("line", {x1: X(t), x2: X(t), y1: T, y2: H - B, class: t === 0 ? "axis-l" : "grid-l"}, svg); s("text", {x: X(t), y: H - 6, "text-anchor": "middle"}, svg, (t > 0 ? "+" : "") + t); });
  rows.forEach(function(f, i){
    var y = T + i * rh + 3, v = Math.max(mn, f.vs_peers), x0 = X(0), x1 = X(v);
    s("text", {x: 0, y: y + 11, class: "lbl-strong"}, svg, f.id);
    var r = s("rect", {x: Math.min(x0, x1), y: y, width: Math.max(1.5, Math.abs(x1 - x0)), height: rh - 7, rx: 2, style: f.type === "listed" ? "fill:var(--s1)" : "fill:url(#hatch2);stroke:var(--s1);stroke-width:1"}, svg);
    s("text", {x: (v >= 0 ? x1 + 4 : x1 - 4), y: y + 11, "text-anchor": v >= 0 ? "start" : "end", class: "lbl"}, svg, (f.vs_peers > 0 ? "+" : "") + fix(f.vs_peers, 2));
    var hit = s("rect", {x: 0, y: y - 2, width: W, height: rh, fill: "transparent"}, svg);
    bindTip(hit, "<b>" + esc(f.name) + "</b>" + (f.vs_peers > 0 ? "+" : "") + fix(f.vs_peers,2) + " pts vs other managers on " + f.shared_n + " shared borrowers (" + f.type + ")" + (f.lien_disclosed ? "" : "<br>Lien not disclosed in filing"));
  });
}
ltText();
/* ---------- render + resize ---------- */
function renderCharts(){ heroBars(); dial(); avgChart(); idxChart(); sizeChart(); ratesChart(); defChart(); histChart(); peersChart(); }
queueTable(); compTable(); renderCharts();
var lastW = window.innerWidth, rt;
window.addEventListener("resize", function(){ if (Math.abs(window.innerWidth - lastW) < 8) return; lastW = window.innerWidth; clearTimeout(rt); rt = setTimeout(renderCharts, 150); });
})();
