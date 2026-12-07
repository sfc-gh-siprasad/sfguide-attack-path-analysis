// Hosted no-install example. Data from data.js (synthetic); choke points and what-if from paths.js.
(function () {
  "use strict";
  var D = window.AP_DATA, S = window.ApPaths;
  var SHORT = { EXPOSED: "Exploit", PUBLIC: "Public read", LATERAL: "Network rule", CREDENTIAL: "Credential", ADMIN: "Admin" };
  var EDGE = {}; D.edges.forEach(function (e) { EDGE[e.edge_id] = e; });
  var CHOKE = S.chokePoints(D.paths, D.edges), chosen = new Set(), selJewel = D.paths[0].jewel, selPath = 0;
  var explainRun = 0;  // bumped whenever the path changes, so a late result for an old path is dropped
  var TITLES = { overview: ["Exposure overview", "Routes an attacker could take from the internet to crown-jewel systems"],
                 explorer: ["Path explorer", "Follow any route hop by hop, with the evidence for each move"],
                 planner: ["Fix planner", "Pick the changes that break the most paths for the least effort"] };

  function el(tag, attrs, text) {
    var n = document.createElement(tag);
    Object.keys(attrs || {}).forEach(function (k) { n.setAttribute(k, attrs[k]); });
    if (text !== undefined && text !== null) n.textContent = text;
    return n;
  }
  function svg(tag, attrs) {
    var n = document.createElementNS("http://www.w3.org/2000/svg", tag);
    Object.keys(attrs || {}).forEach(function (k) { n.setAttribute(k, attrs[k]); });
    return n;
  }
  function lab(n) { return D.labels[n] || n; }
  function kpis(target, items) {
    target.textContent = "";
    items.forEach(function (k) {
      var c = el("div", { class: "kpi" }); c.appendChild(el("span", {}, k[0])); c.appendChild(el("strong", {}, k[1]));
      if (k[2]) c.appendChild(el("small", {}, k[2]));
      target.appendChild(c);
    });
  }
  function table(t, cols, rows) {
    t.textContent = "";
    var tr = el("tr");
    cols.forEach(function (c) { tr.appendChild(el("th", c.num ? { class: "num", scope: "col" } : { scope: "col" }, c.label)); });
    var th = el("thead"); th.appendChild(tr); t.appendChild(th);
    var tb = el("tbody");
    rows.forEach(function (r) {
      var row = el("tr");
      cols.forEach(function (c) {
        var td = el("td", c.num ? { class: "num" } : (c.cls ? { class: c.cls } : {}));
        if (c.render) c.render(td, r); else td.textContent = r[c.key] === null || r[c.key] === undefined ? "" : r[c.key];
        row.appendChild(td);
      });
      tb.appendChild(row);
    });
    t.appendChild(tb);
    return tb;
  }
  function md(target, text) {
    var p = el("p");
    text.split(/(\*\*[^*]+\*\*)/).forEach(function (part) {
      if (/^\*\*[^*]+\*\*$/.test(part)) p.appendChild(el("strong", {}, part.slice(2, -2)));
      else p.appendChild(document.createTextNode(part));
    });
    target.appendChild(p);
  }
  function bar(td, v, max) {
    var b = el("span", { class: "bar" }); b.style.width = Math.round(60 * v / Math.max(max, 1)) + "px";
    td.appendChild(b); td.appendChild(document.createTextNode(v));
  }

  // ---------- overview ----------
  function renderOverview() {
    var s = D.summary;
    kpis(document.getElementById("kpis"), [
      ["Crown jewels reachable", s.jewels_reachable + " of " + s.jewels],
      ["Easiest path", s.min_hops + " moves", "difficulty " + s.min_cost],
      ["Paths within 4 moves", String(s.paths_4_hops), "of " + s.paths + " paths"],
      ["Internet-facing hosts with known-exploited flaws", String(s.internet_kev_hosts)]]);
    var rows = D.jewels.map(function (j) {
      var ps = D.paths.filter(function (p) { return p.jewel === j.id; });
      return { name: j.name, service: j.service, paths: ps.length, hops: ps.length ? ps[0].hops : null,
               cost: ps.length ? ps[0].cost : null, status: ps.length ? "Reachable" : "No path found" };
    }).sort(function (a, b) { return (b.paths - a.paths) || ((a.cost || 99) - (b.cost || 99)); });
    var maxP = Math.max.apply(null, rows.map(function (r) { return r.paths; }));
    table(document.getElementById("jewels"), [
      { key: "name", label: "Crown jewel", cls: "mono" }, { key: "service", label: "Service" },
      { key: "paths", label: "Paths", render: function (td, r) { bar(td, r.paths, maxP); } },
      { key: "hops", label: "Easiest (moves)", num: true }, { key: "cost", label: "Difficulty", num: true },
      { key: "status", label: "Status", render: function (td, r) { td.appendChild(el("span", { class: r.paths ? "tag hot" : "tag ok" }, r.status)); } }], rows);
    document.getElementById("cost-note").textContent = "Difficulty adds up each move: known-exploited flaw 1, other exploitable flaw 3, every other move 1. Paths are capped at " + D.maxHops + " moves.";
    var mix = {};
    D.paths.forEach(function (p) { p.edges.forEach(function (eid) { var t = D.typeLabel[EDGE[eid].edge_type]; mix[t] = (mix[t] || 0) + 1; }); });
    var items = Object.keys(mix).map(function (k) { return { label: k, value: mix[k] }; }).sort(function (a, b) { return b.value - a.value; });
    var W = 520, rowH = 30, L = 170, max = items[0].value;
    var s2 = svg("svg", { viewBox: "0 0 " + W + " " + (items.length * rowH + 8), role: "img", "aria-label": "How often each kind of attacker move appears on paths" });
    items.forEach(function (it, i) {
      var y = 4 + i * rowH, w = (W - L - 40) * it.value / max;
      var t = svg("text", { x: L - 8, y: y + 18, "text-anchor": "end" }); t.textContent = it.label; s2.appendChild(t);
      s2.appendChild(svg("rect", { x: L, y: y + 6, width: Math.max(w, 1), height: rowH - 14, fill: "var(--primary)", rx: 1 }));
      var n = svg("text", { x: L + w + 6, y: y + 18 }); n.textContent = it.value; s2.appendChild(n);
    });
    var cm = document.getElementById("chart-mix"); cm.textContent = ""; cm.appendChild(s2);
    var entries = {};
    D.paths.forEach(function (p) { var k = lab(p.nodes[1]); entries[k] = entries[k] || { e: k, n: 0, j: new Set() }; entries[k].n++; entries[k].j.add(p.jewel); });
    table(document.getElementById("entries"), [{ key: "e", label: "Entry point", cls: "mono" }, { key: "n", label: "Paths", num: true }, { key: "j", label: "Crown jewels", num: true }],
      Object.keys(entries).map(function (k) { return { e: k, n: entries[k].n, j: entries[k].j.size }; }).sort(function (a, b) { return b.n - a.n; }));
  }

  // ---------- explorer ----------
  var pj = document.getElementById("pick-jewel"), pp = document.getElementById("pick-path");
  Array.from(new Set(D.paths.map(function (p) { return p.jewel; }))).sort(function (a, b) { return lab(a) < lab(b) ? -1 : 1; })
    .forEach(function (j) { pj.appendChild(el("option", { value: j }, lab(j))); });
  pj.addEventListener("change", function () { selJewel = pj.value; selPath = 0; renderExplorer(); });
  pp.addEventListener("change", function () { selPath = Number(pp.value); renderExplorer(false); });

  function routeSvg(p) {
    var n = p.nodes.length, gap = 196, W = Math.max(640, (n - 1) * gap + 150), H = 140, y = 70;
    var s = svg("svg", { viewBox: "0 0 " + W + " " + H, width: W, height: H, role: "img",
                         "aria-label": "Attack path from the internet to " + lab(p.jewel) + " through " + p.nodes.slice(1, -1).map(lab).join(", ") });
    var defs = svg("defs"), mk = svg("marker", { id: "arrow", viewBox: "0 0 10 10", refX: "9", refY: "5", markerWidth: "7", markerHeight: "7", orient: "auto-start-reverse" });
    mk.appendChild(svg("path", { d: "M0,0 L10,5 L0,10 z", fill: "var(--muted)" })); defs.appendChild(mk); s.appendChild(defs);
    var xs = p.nodes.map(function (_, i) { return 75 + i * gap; });
    p.edges.forEach(function (eid, i) {
      var e = EDGE[eid];
      s.appendChild(svg("line", { x1: xs[i] + (i === 0 ? 36 : 54), y1: y, x2: xs[i + 1] - 56, y2: y, stroke: "var(--muted)", "stroke-width": 1.6, "marker-end": "url(#arrow)" }));
      // Alternate labels above and below the line so neighbouring labels never collide.
      var t = svg("text", { x: (xs[i] + xs[i + 1]) / 2, y: i % 2 ? y + 22 : y - 12, "text-anchor": "middle", class: "edge-label" });
      t.textContent = SHORT[e.edge_type] + " · " + e.cost; s.appendChild(t);
    });
    p.nodes.forEach(function (node, i) {
      var k = D.kinds[node], x = xs[i];
      if (k === "internet") s.appendChild(svg("circle", { cx: x, cy: y, r: 34, class: "node internet" }));
      else if (k === "identity") s.appendChild(svg("rect", { x: x - 52, y: y - 18, width: 104, height: 36, rx: 18, class: "node identity" }));
      else s.appendChild(svg("rect", { x: x - 52, y: y - 18, width: 104, height: 36, rx: 2, class: "node " + (k === "jewel" ? "jewel" : "asset") }));
      var t = svg("text", { x: x, y: y + 4, "text-anchor": "middle", class: "node-label" });
      var name = lab(node); t.textContent = name.length > 17 ? name.slice(0, 16) + "…" : name; s.appendChild(t);
      var tt = svg("title"); tt.textContent = name; t.appendChild(tt);
      if (k === "jewel") { var c = svg("text", { x: x, y: y + 36, "text-anchor": "middle", class: "jewel-tag" }); c.textContent = "CROWN JEWEL"; s.appendChild(c); }
    });
    return s;
  }

  function renderExplorer(rebuild) {
    var jp = D.paths.filter(function (p) { return p.jewel === selJewel; });
    pj.value = selJewel;
    if (rebuild !== false) {
      pp.textContent = "";
      jp.forEach(function (p, i) { pp.appendChild(el("option", { value: String(i) }, "#" + (i + 1) + " · " + p.hops + " moves · difficulty " + p.cost + (i === 0 ? "  (easiest)" : ""))); });
    }
    pp.value = String(selPath);
    var p = jp[selPath];
    kpis(document.getElementById("path-kpis"), [["Paths to this jewel", String(jp.length)], ["Moves", String(p.hops)],
      ["Difficulty", String(p.cost)], ["Entry point", lab(p.nodes[1])]]);
    var r = document.getElementById("route"); r.textContent = ""; r.appendChild(routeSvg(p));
    table(document.getElementById("steps"), [{ key: "i", label: "#", num: true }, { key: "m", label: "Move" },
      { key: "f", label: "From", cls: "mono" }, { key: "t", label: "To", cls: "mono" }, { key: "c", label: "Difficulty", num: true },
      { key: "ev", label: "Evidence" }, { key: "fx", label: "Fixes", cls: "mono" }],
      p.edges.map(function (eid, i) { var e = EDGE[eid]; return { i: i + 1, m: D.typeLabel[e.edge_type], f: lab(e.src), t: lab(e.dst), c: e.cost, ev: e.evidence, fx: e.fix_ids.join(", ") }; }));
    explainRun++;
    var btn = document.getElementById("explain"); btn.removeAttribute("aria-disabled");
    document.getElementById("explanation").textContent = ""; document.getElementById("explain-steps").hidden = true;
    document.getElementById("explain-hint").hidden = false;
  }
  document.getElementById("explain").addEventListener("click", function () {
    var btn = this, p = D.paths.filter(function (x) { return x.jewel === selJewel; })[selPath];
    if (btn.getAttribute("aria-disabled") === "true") return;
    var run = ++explainRun;
    var out = document.getElementById("explanation"), list = document.getElementById("explain-steps");
    // aria-disabled instead of disabled, so keyboard focus stays on the button.
    btn.setAttribute("aria-disabled", "true"); out.textContent = ""; document.getElementById("explain-hint").hidden = true;
    out.appendChild(el("div", { class: "skeleton" })); out.appendChild(el("div", { class: "skeleton" }));
    var steps = ["Collecting the evidence for each move", "Finding the cheapest fix on the path", "Writing the explanation with Cortex AI_COMPLETE"];
    var total = 4000 + Math.random() * 4000, start = Date.now(), i = 0;
    list.textContent = ""; list.hidden = false;
    var items = steps.map(function (s) { var li = el("li", {}, s); list.appendChild(li); return li; });
    (function next() {
      if (run !== explainRun) return;  // the reader moved to another path
      if (i > 0) items[i - 1].className = "done";
      if (i === items.length) {
        out.textContent = "";
        out.appendChild(el("span", { class: "badge warn" }, "Sample AI response · " + ((Date.now() - start) / 1000).toFixed(1) + " s (simulated)"));
        md(out, p.explanation); btn.removeAttribute("aria-disabled"); return;
      }
      items[i].className = "doing"; i += 1; setTimeout(next, total / steps.length);
    })();
  });

  // ---------- planner ----------
  function renderPlanner() {
    var left = S.applyFixes(D.paths, D.edges, chosen), effort = 0;
    chosen.forEach(function (f) { effort += D.fixes[f].effort; });
    var before = new Set(D.paths.map(function (p) { return p.jewel; })).size, after = new Set(left.map(function (p) { return p.jewel; })).size;
    kpis(document.getElementById("plan-kpis"), [
      ["Paths remaining", String(left.length), chosen.size ? (left.length - D.paths.length) + " from " + D.paths.length : ""],
      ["Crown jewels reachable", after + " of " + D.jewels.length, chosen.size ? String(after - before) : ""],
      ["Fixes selected", String(chosen.size)], ["Estimated effort", effort + " h"]]);
    var tb = table(document.getElementById("choke"), [
      { key: "sel", label: "Fix", render: function (td, r) {
          var cb = el("input", { type: "checkbox", "aria-label": "Select fix " + r.fix_id + ": " + r.fix, "data-fix": r.fix_id });
          cb.checked = chosen.has(r.fix_id);
          cb.addEventListener("change", function () {
            if (cb.checked) chosen.add(r.fix_id); else chosen.delete(r.fix_id);
            renderPlanner();
            var again = document.querySelector('#choke input[data-fix="' + r.fix_id + '"]');
            if (again) again.focus();
          });
          td.appendChild(cb); } },
      { key: "type", label: "Type" }, { key: "fix", label: "Change" }, { key: "paths_cut", label: "Paths cut", num: true },
      { key: "share", label: "Share of paths", render: function (td, r) { bar(td, Math.round(100 * r.paths_cut / D.paths.length), 100); td.lastChild.textContent = Math.round(100 * r.paths_cut / D.paths.length) + "%"; } },
      { key: "jc", label: "Jewels cut", cls: "mono" }, { key: "effort", label: "Effort (h)", num: true }],
      CHOKE.slice(0, 15).map(function (c) { var f = D.fixes[c.fix_id]; return { fix_id: c.fix_id, type: f.type, fix: f.fix, paths_cut: c.paths_cut,
        jc: c.jewels_cut_list.map(lab).join(", ") || "None", effort: f.effort }; }));
    var after2 = {}; left.forEach(function (p) { after2[p.jewel] = (after2[p.jewel] || 0) + 1; });
    var bef = {}; D.paths.forEach(function (p) { bef[p.jewel] = (bef[p.jewel] || 0) + 1; });
    table(document.getElementById("after"), [{ key: "n", label: "Crown jewel", cls: "mono" }, { key: "b", label: "Paths before", num: true },
      { key: "a", label: "Paths after", num: true }, { key: "s", label: "Status", render: function (td, r) { td.appendChild(el("span", { class: r.s === "Still reachable" ? "tag hot" : "tag ok" }, r.s)); } }],
      D.jewels.map(function (j) { var b = bef[j.id] || 0, a = after2[j.id] || 0;
        return { n: j.name, b: b, a: a, s: !b ? "No path" : !a ? "Now unreachable" : "Still reachable" }; })
        .sort(function (x, y) { return (y.a - x.a) || (y.b - x.b); }));
    document.getElementById("record").disabled = chosen.size === 0;
    document.getElementById("plan-status").textContent = chosen.size ? left.length + " of " + D.paths.length +
      " paths remain; " + after + " of " + D.jewels.length + " crown jewels reachable." : "";
  }
  document.getElementById("record").addEventListener("click", function () {
    var left = S.applyFixes(D.paths, D.edges, chosen), r = document.getElementById("recorded"); r.textContent = "";
    r.appendChild(el("div", { class: "ok" }, "Recorded " + chosen.size + " fixes in this browser session (" + D.paths.length + " → " + left.length +
      " paths). In Live mode the app writes the plan to REMEDIATION_DECISIONS."));
  });

  // ---------- navigation ----------
  function show(id) {
    document.querySelectorAll(".page").forEach(function (p) { p.hidden = p.id !== id; });
    document.querySelectorAll(".nav").forEach(function (b) {
      var on = b.getAttribute("data-page") === id; b.classList.toggle("active", on);
      if (on) b.setAttribute("aria-current", "page"); else b.removeAttribute("aria-current");
    });
    document.getElementById("title").textContent = TITLES[id][0]; document.getElementById("subtitle").textContent = TITLES[id][1];
    if (id === "overview") renderOverview();
    if (id === "explorer") renderExplorer();
    if (id === "planner") renderPlanner();
    if (location.hash !== "#" + id) history.replaceState(null, "", "#" + id);
    window.scrollTo(0, 0);
  }
  document.querySelectorAll(".nav").forEach(function (b) { b.addEventListener("click", function () { show(b.getAttribute("data-page")); }); });
  var start = location.hash.slice(1);
  show(TITLES[start] ? start : "overview");
})();
