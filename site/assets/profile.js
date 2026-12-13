/* Shared profile helpers: percentile bars for one player, or two side by side. */
(function () {
  const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  // percentile of x within values (ties count half), 0-100
  window.SBN_pctile = function (vals, x) {
    const v = vals.filter((y) => y != null && !isNaN(y));
    if (!v.length || x == null) return null;
    let lo = 0, eq = 0;
    v.forEach((y) => { if (y < x) lo++; else if (y === x) eq++; });
    return Math.round((100 * (lo + eq / 2)) / v.length);
  };
  // rows: [{label, a, b, note}] with a/b percentiles (or null); names: [nameA, nameB?]
  window.SBN_bars = function (rows, names) {
    const two = names && names[1];
    const head = two ? '<div class="pb-key"><span class="ka">' + esc(names[0]) + '</span><span class="kb">' + esc(names[1]) + "</span></div>" : "";
    const bar = (v, c) => (v == null ? '<div class="pb-tr"><i class="na">no data</i></div>' : '<div class="pb-tr" role="img" aria-label="' + v + 'th percentile"><b class="' + c + '" style="width:' + Math.max(v, 2) + '%"></b><em>' + v + "</em></div>");
    return head + '<div class="pbars' + (two ? " two" : "") + '">' + rows.map((r) =>
      '<div class="pb-row"><div class="pb-l">' + esc(r.label) + (r.note ? '<span class="sub">' + esc(r.note) + "</span>" : "") + "</div><div class='pb-c'>" + bar(r.a, "ba") + (two ? bar(r.b, "bb") : "") + "</div></div>").join("") + "</div>";
  };
  // plain-language strengths and weaknesses from percentile rows
  window.SBN_strengths = function (rows, hi, lo) {
    hi = hi || 80; lo = lo || 20;
    const ok = rows.filter((r) => r.a != null).sort((x, y) => y.a - x.a);
    const s = ok.filter((r) => r.a >= hi).slice(0, 3).map((r) => r.label.toLowerCase());
    const w = ok.slice().reverse().filter((r) => r.a <= lo).slice(0, 3).map((r) => r.label.toLowerCase());
    const j = (a) => (a.length > 1 ? a.slice(0, -1).join(", ") + " and " + a[a.length - 1] : a[0]);
    return (s.length ? "Stands out in " + j(s) + ". " : "No category is far above the others. ") + (w.length ? "Weakest in " + j(w) + "." : "");
  };
})();
