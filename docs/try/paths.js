// Choke points and what-if for the hosted example. Mirrors choke_points() and apply_fixes() in app/paths.py.
(function (root) {
  "use strict";
  function pathFixes(paths, edges) {
    var fx = {};
    edges.forEach(function (e) { fx[e.edge_id] = e.fix_ids; });
    return paths.map(function (p) {
      var s = new Set();
      p.edges.forEach(function (eid) { fx[eid].forEach(function (f) { s.add(f); }); });
      return s;
    });
  }
  function chokePoints(paths, edges) {
    var pf = pathFixes(paths, edges), total = {}, all = new Set();
    paths.forEach(function (p) { total[p.jewel] = (total[p.jewel] || 0) + 1; });
    pf.forEach(function (s) { s.forEach(function (f) { all.add(f); }); });
    var rows = Array.from(all).sort().map(function (fid) {
      var cut = 0, per = {};
      paths.forEach(function (p, i) { if (pf[i].has(fid)) { cut++; per[p.jewel] = (per[p.jewel] || 0) + 1; } });
      var list = Object.keys(per).filter(function (j) { return per[j] === total[j]; }).sort();
      return { fix_id: fid, paths_cut: cut, jewels_cut: list.length, jewels_cut_list: list };
    });
    rows.sort(function (a, b) {
      return (b.paths_cut - a.paths_cut) || (b.jewels_cut - a.jewels_cut) || (a.fix_id < b.fix_id ? -1 : a.fix_id > b.fix_id ? 1 : 0);
    });
    return rows;
  }
  function applyFixes(paths, edges, chosen) {
    var pf = pathFixes(paths, edges);
    return paths.filter(function (p, i) {
      for (var f of chosen) { if (pf[i].has(f)) return false; }
      return true;
    });
  }
  var api = { pathFixes: pathFixes, chokePoints: chokePoints, applyFixes: applyFixes };
  if (typeof module !== "undefined" && module.exports) module.exports = api; else root.ApPaths = api;
})(this);
