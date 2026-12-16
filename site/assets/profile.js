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

  // weekly rating line for one team. T = {dates:[...], t:{id:[...]}}; unit = "points" label
  window.SBN_trend = function (T, id, unit) {
    const v = T && T.t && T.t[id];
    if (!v || v.length < 3) return "";
    const W = 600, H = 170, L = 38, R = 14, Tp = 14, B = 26;
    let lo = Math.min.apply(null, v.concat([0])), hi = Math.max.apply(null, v.concat([0]));
    const pad = (hi - lo) * 0.12 || 1; lo -= pad; hi += pad;
    const x = (i) => L + (i * (W - L - R)) / (v.length - 1), y = (a) => Tp + ((hi - a) * (H - Tp - B)) / (hi - lo);
    const pts = v.map((a, i) => x(i).toFixed(1) + "," + y(a).toFixed(1)).join(" ");
    const fmtd = (d) => { const q = new Date(d + "T12:00:00"); return q.toLocaleDateString(undefined, { month: "short", day: "numeric" }); };
    const dots = v.map((a, i) => '<circle cx="' + x(i).toFixed(1) + '" cy="' + y(a).toFixed(1) + '" r="' + (i === v.length - 1 ? 4 : 2.5) + '" fill="var(--accent)"><title>' + fmtd(T.dates[i]) + ": " + (a > 0 ? "+" : "") + a + "</title></circle>").join("");
    const tick = (a) => '<text x="' + (L - 6) + '" y="' + (y(a) + 4).toFixed(1) + '" text-anchor="end" font-size="11" fill="var(--muted)">' + Math.round(a) + "</text>";
    return '<svg class="trend" viewBox="0 0 ' + W + " " + H + '" role="img" aria-label="Rating by week, from ' + v[0] + " to " + v[v.length - 1] + " " + (unit || "points") + '">' +
      '<line x1="' + L + '" x2="' + (W - R) + '" y1="' + y(0).toFixed(1) + '" y2="' + y(0).toFixed(1) + '" stroke="var(--line)" stroke-dasharray="4 4"/>' +
      tick(0) + tick(Math.max.apply(null, v)) + (Math.min.apply(null, v) < -1 ? tick(Math.min.apply(null, v)) : "") +
      '<polyline points="' + pts + '" fill="none" stroke="var(--accent)" stroke-width="2.2" stroke-linejoin="round"/>' + dots +
      '<text x="' + L + '" y="' + (H - 6) + '" font-size="11" fill="var(--muted)">' + fmtd(T.dates[0]) + '</text><text x="' + (W - R) + '" y="' + (H - 6) + '" text-anchor="end" font-size="11" fill="var(--muted)">' + fmtd(T.dates[T.dates.length - 1]) + "</text></svg>";
  };
  // biggest rating changes over the last `weeks` weekly points
  window.SBN_movers = function (T, teamById, link, weeks) {
    if (!T || !T.t) return "";
    weeks = weeks || 2;
    const rows = Object.keys(T.t).map((id) => { const v = T.t[id]; return v.length > weeks && teamById[id] ? { id: id, d: v[v.length - 1] - v[v.length - 1 - weeks] } : null; }).filter(Boolean).sort((a, b) => b.d - a.d);
    if (rows.length < 8) return "";
    const row = (r) => "<tr><td class='l name'>" + link(r.id) + "</td><td class='" + (r.d > 0 ? "pos" : "neg") + "'>" + (r.d > 0 ? "+" : "") + r.d.toFixed(1) + "</td></tr>";
    return "<div class='cols2'><div><h3>Rising</h3><div class='table-box'><table><tbody>" + rows.slice(0, 5).map(row).join("") + "</tbody></table></div></div>" +
      "<div><h3>Falling</h3><div class='table-box'><table><tbody>" + rows.slice(-5).reverse().map(row).join("") + "</tbody></table></div></div></div>";
  };

  // bars of a per-season rate; rows: [{label, v, n}]. Raw, unshrunk numbers, so thin seasons are drawn lighter.
  window.SBN_seasonbars = function (rows) {
    rows = rows.filter((r) => r.v != null && !isNaN(r.v));
    if (rows.length < 2) return "";
    const W = 600, H = 150, L = 40, B = 26, Tp = 14, bw = Math.min(54, (W - L - 10) / rows.length - 10);
    const m = Math.max.apply(null, rows.map((r) => Math.abs(r.v)).concat([0.05])) * 1.15, mid = Tp + (H - Tp - B) / 2, k = (H - Tp - B) / 2 / m;
    const maxn = Math.max.apply(null, rows.map((r) => r.n || 0).concat([1]));
    const bars = rows.map((r, i) => {
      const x = L + 10 + i * ((W - L - 10) / rows.length), h = Math.abs(r.v) * k, y = r.v >= 0 ? mid - h : mid;
      const thin = (r.n || 0) < 0.4 * maxn;
      return '<rect x="' + x.toFixed(1) + '" y="' + y.toFixed(1) + '" width="' + bw + '" height="' + Math.max(h, 1).toFixed(1) + '" rx="3" fill="' + (r.v >= 0 ? "var(--pos)" : "var(--neg)") + '" opacity="' + (thin ? 0.45 : 1) + '"><title>' + r.label + ": " + (r.v > 0 ? "+" : "") + r.v.toFixed(2) + (r.n ? " (" + r.n + " plays)" : "") + "</title></rect>" +
        '<text x="' + (x + bw / 2).toFixed(1) + '" y="' + (H - 8) + '" text-anchor="middle" font-size="11" fill="var(--muted)">' + r.label + "</text>" +
        '<text x="' + (x + bw / 2).toFixed(1) + '" y="' + (r.v >= 0 ? y - 4 : y + h + 12).toFixed(1) + '" text-anchor="middle" font-size="11" fill="var(--fg)">' + (r.v > 0 ? "+" : "") + r.v.toFixed(2) + "</text>";
    }).join("");
    return '<svg class="trend" viewBox="0 0 ' + W + " " + H + '" role="img" aria-label="EPA per play by season"><line x1="' + L + '" x2="' + (W - 6) + '" y1="' + mid + '" y2="' + mid + '" stroke="var(--line)"/>' + bars + '</svg><p class="pbnote">Expected points added per play, by season, before any shrinkage toward average. Lighter bars are seasons with few plays.</p>';
  };
})();
