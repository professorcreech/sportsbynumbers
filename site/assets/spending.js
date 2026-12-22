/* Spending tab (college football and men's basketball): what each school reports spending on the program (EADA, U.S. Dept. of Education)
   against how the team has done. This is the athletics BUDGET, not athlete pay. */
(function () {
  const esc = (s) => String(s == null ? "" : s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
  const M = (v) => (v == null ? "–" : "$" + (v / 1e6).toFixed(1) + "M");
  const sgn = (x, d = 1) => (x == null ? "–" : (x > 0 ? "+" : x < 0 ? "−" : "") + Math.abs(x).toFixed(d));
  const median = (a) => { const s = a.slice().sort((x, y) => x - y), n = s.length; return n ? (n % 2 ? s[(n - 1) / 2] : (s[n / 2 - 1] + s[n / 2]) / 2) : 0; };
  const METRICS = {
    net: { label: "Model rating", f: (t) => t.net, fmt: (v) => sgn(v), axis: "Model rating (points vs. an average team)" },
    wp: { label: "Win %", f: (t) => (t.w + t.l ? 100 * t.w / (t.w + t.l) : null), fmt: (v) => v.toFixed(0) + "%", axis: "Win %" },
    w: { label: "Wins", f: (t) => t.w, fmt: (v) => String(v), axis: "Wins" },
  };

  window.SBN_spending = async function (main, teamById, cfg) {
    main.innerHTML = '<p class="lede">Loading budgets…</p>';
    const S = await fetch("data/spending.json").then((r) => (r.ok ? r.json() : null)).catch(() => null);
    if (!S) { main.innerHTML = "<h1>Athletics budgets</h1><p class='lede'>The budget file isn’t available yet.</p>"; return; }
    const prog = S.program, progL = prog.toLowerCase();
    const all = Object.entries(S.teams).filter(([id]) => teamById[id]).map(([id, v]) => ({ id, ...v, t: teamById[id] }));
    const st = { metric: "net", conf: "", div: cfg.divisions ? "FBS" : "", q: "", sort: "exp", dir: -1 };
    const confs = [...new Set(all.map((r) => r.t.conf).filter(Boolean))].sort();

    main.innerHTML =
      "<h1>" + esc(prog) + " spending vs. results</h1>" +
      '<div class="spend-note"><b>This is the athletics budget, not athlete pay.</b> It is what each school reports spending on its ' + esc(progL) + " program (scholarships, coaches, travel, recruiting, game costs and similar) to the U.S. Department of Education for " + esc(S.year) + ". " +
      "<b>What schools pay athletes (revenue sharing and NIL) isn’t shown yet</b>, because schools don’t publicly report it school by school. Those figures were never released in a form we can verify, and we won’t show estimates for real schools. " +
      "Revenue sharing began in July 2025, after this reporting year. We plan to add it, with a total and a split, when trustworthy data exists.</div>" +
      '<div class="chips" role="group" aria-label="Budget measure"><button class="chip on" type="button" aria-pressed="true">Athletics budget</button>' +
      '<button class="chip off" type="button" disabled title="Not yet available: schools do not publicly report athlete compensation school by school.">Roster budget (athlete pay) · not yet available</button>' +
      '<button class="chip off" type="button" disabled title="Not yet available until roster budgets are.">Total · not yet available</button></div>' +
      '<div class="spend-ctl"><label>Results measure <select id="sp-m">' + Object.entries(METRICS).map(([k, v]) => '<option value="' + k + '">' + v.label + "</option>").join("") + "</select></label>" +
      '<label>Conference <select id="sp-c"><option value="">All</option>' + confs.map((c) => "<option>" + esc(c) + "</option>").join("") + "</select></label>" +
      (cfg.divisions ? '<label>Level <select id="sp-d"><option value="FBS">FBS</option><option value="FCS">FCS</option><option value="">All</option></select></label>' : "") +
      "</div><div id=\"sp-sum\" class=\"lede\"></div><div style=\"position:relative\" id=\"sp-wrap\"><div id=\"sp-chart\" class=\"spend-chart\"></div><div id=\"sp-tip\" class=\"spend-tip\" hidden></div></div>" +
      '<h2>All schools</h2><p><input id="sp-q" type="search" placeholder="Search schools" aria-label="Search schools"></p><div id="sp-tbl"></div>' +
      "<h2>How to read this</h2><p>Each dot is a school. Left to right is how much it reports spending on " + esc(progL) + "; bottom to top is how the team has done this season. The dashed lines are the medians of the schools shown. " +
      "Dots in the upper left have more results than money. Dots in the lower right have fewer results than their budget would suggest. “Vs. budget” in the table is how far a team is above (+) or below (−) the typical result for a school spending that much (a straight-line fit on the log of spending).</p>" +
      "<h2>About the numbers</h2><p class='note'>Source: " + esc(S.source) + ", " + esc(S.year) + " survey year; Division I schools only. Spending is the total expenses each school attributes to the team, and revenue is what it attributes to the team; schools allocate shared costs differently, and public schools often report revenue equal to spending because the department covers any gap, so team revenue is not profit and comparisons between schools are approximate. " +
      "Budgets are from " + esc(S.year) + ", while the results are from the current season. A big budget does not buy a rating by itself: the relationship is real but loose, and the chart is a way to see who is out of line, not proof of why. Schools that do not file (such as the service academies) are not shown.</p>";

    const $ = (s) => main.querySelector(s);
    const rowsNow = () => all.filter((r) => (!st.conf || r.t.conf === st.conf) && (!st.div || r.t.div === st.div) && METRICS[st.metric].f(r.t) != null && r.exp > 0 && (r.t.w + r.t.l) > 0);

    function fit(rows, key) {          // y = a + b ln(spend)
      const n = rows.length; if (n < 8) return null;
      const x = rows.map((r) => Math.log(r.exp)), y = rows.map((r) => key(r.t));
      const mx = x.reduce((a, b) => a + b, 0) / n, my = y.reduce((a, b) => a + b, 0) / n;
      let sxx = 0, sxy = 0, syy = 0;
      for (let i = 0; i < n; i++) { sxx += (x[i] - mx) ** 2; sxy += (x[i] - mx) * (y[i] - my); syy += (y[i] - my) ** 2; }
      const b = sxy / sxx, a = my - b * mx;
      return { a, b, r2: syy ? (sxy * sxy) / (sxx * syy) : 0, at: (e) => a + b * Math.log(e) };
    }

    function draw() {
      const m = METRICS[st.metric], rows = rowsNow();
      const f = fit(rows, m.f);
      rows.forEach((r) => (r.res = f ? m.f(r.t) - f.at(r.exp) : null));
      const sorted = rows.filter((r) => r.res != null).map((r) => r.res).sort((a, b) => a - b);
      const hi = sorted[Math.floor(sorted.length * 0.9)], lo = sorted[Math.floor(sorted.length * 0.1)];
      rows.forEach((r) => (r.badge = r.res == null ? "" : r.res >= hi ? "Beating its budget" : r.res <= lo ? "Below its budget" : ""));
      $("#sp-sum").innerHTML = rows.length < 8 ? "Too few schools in this selection to chart." :
        rows.length + " schools. Spending explains about " + Math.round(100 * f.r2) + "% of the differences in " + m.label.toLowerCase() + ": a bigger budget goes with better results, but loosely.";
      // chart
      const W = 760, H = 440, L = 54, R = 16, T = 16, B = 46;
      if (rows.length < 3) { $("#sp-chart").innerHTML = ""; table(rows); return; }
      const xs = rows.map((r) => r.exp / 1e6), ys = rows.map((r) => m.f(r.t));
      const x0 = 0, x1 = Math.max(...xs) * 1.05, y0 = Math.min(...ys), y1 = Math.max(...ys), pad = (y1 - y0) * 0.06 || 1;
      const sx = (v) => L + (v - x0) / (x1 - x0) * (W - L - R), sy = (v) => H - B - (v - (y0 - pad)) / (y1 - y0 + 2 * pad) * (H - T - B);
      const mxv = median(xs), myv = median(ys);
      const ticks = (a, b, n) => { const step = Math.pow(10, Math.floor(Math.log10((b - a) / n))); const k = [1, 2, 2.5, 5, 10].find((q) => (b - a) / (q * step) <= n) * step; const o = []; for (let v = Math.ceil(a / k) * k; v <= b; v += k) o.push(v); return o; };
      let g = "";
      ticks(x0, x1, 6).forEach((v) => (g += '<line x1="' + sx(v) + '" x2="' + sx(v) + '" y1="' + T + '" y2="' + (H - B) + '" class="gl"/><text x="' + sx(v) + '" y="' + (H - B + 16) + '" text-anchor="middle" class="ax">$' + v + "M</text>"));
      ticks(y0 - pad, y1 + pad, 6).forEach((v) => (g += '<line x1="' + L + '" x2="' + (W - R) + '" y1="' + sy(v) + '" y2="' + sy(v) + '" class="gl"/><text x="' + (L - 6) + '" y="' + (sy(v) + 4) + '" text-anchor="end" class="ax">' + (st.metric === "wp" ? v.toFixed(0) + "%" : v) + "</text>"));
      g += '<line x1="' + sx(mxv) + '" x2="' + sx(mxv) + '" y1="' + T + '" y2="' + (H - B) + '" class="med"/><line x1="' + L + '" x2="' + (W - R) + '" y1="' + sy(myv) + '" y2="' + sy(myv) + '" class="med"/>';
      g += '<text x="' + (L + 6) + '" y="' + (T + 14) + '" class="q">More results than money</text><text x="' + (W - R - 6) + '" y="' + (T + 14) + '" text-anchor="end" class="q">Big budget, big results</text>' +
        '<text x="' + (L + 6) + '" y="' + (H - B - 8) + '" class="q">Small budget, small results</text><text x="' + (W - R - 6) + '" y="' + (H - B - 8) + '" text-anchor="end" class="q">Fewer results than money</text>';
      if (f) { const xa = Math.max(x0, Math.min(...xs)), xb = x1 / 1.05; g += '<polyline class="trend" points="' + [xa, xb].map((v) => sx(v) + "," + sy(f.at(v * 1e6))).join(" ") + '"/>'; }
      rows.forEach((r) => (g += '<circle class="pt" data-id="' + esc(r.id) + '" cx="' + sx(r.exp / 1e6).toFixed(1) + '" cy="' + sy(m.f(r.t)).toFixed(1) + '" r="5.5" fill="#' + esc(r.t.color || "888888") + '"/>'));
      g += '<text x="' + ((L + W - R) / 2) + '" y="' + (H - 6) + '" text-anchor="middle" class="axt">' + esc(prog) + " program spending, " + esc(S.year) + '</text><text transform="rotate(-90)" x="' + (-(T + H - B) / 2) + '" y="14" text-anchor="middle" class="axt">' + esc(m.axis) + "</text>";
      $("#sp-chart").innerHTML = '<svg viewBox="0 0 ' + W + " " + H + '" role="img" aria-label="' + esc(prog) + ' spending against ' + esc(m.label.toLowerCase()) + '">' + g + "</svg>";
      const tip = $("#sp-tip"), byId = Object.fromEntries(rows.map((r) => [r.id, r]));
      const show = (el, pin) => {
        const r = byId[el.dataset.id]; if (!r) return;
        tip.innerHTML = "<b>" + esc(r.t.short || r.t.name) + "</b> <span class='note'>" + esc(r.t.conf || "") + "</span><br>" + esc(prog) + " spending " + M(r.exp) + "<br>" + m.label + " " + m.fmt(m.f(r.t)) + " · " + r.t.w + "-" + r.t.l +
          (r.res != null ? "<br>Vs. budget " + sgn(r.res) + (r.badge ? " · <b>" + r.badge + "</b>" : "") : "") + '<br><a href="#team-' + esc(r.id) + '">Team page →</a>';
        tip.hidden = false;
        const box = $("#sp-wrap").getBoundingClientRect(), pb = el.getBoundingClientRect();
        let left = pb.left - box.left + 12, top = pb.top - box.top + 12;
        tip.style.left = Math.min(left, box.width - 190) + "px"; tip.style.top = top + "px";
      };
      const wrap = $("#sp-chart");
      wrap.querySelectorAll(".pt").forEach((c) => { c.addEventListener("mouseenter", () => show(c)); c.addEventListener("click", (e) => { e.stopPropagation(); show(c); }); });
      wrap.addEventListener("mouseleave", () => (tip.hidden = true));
      document.addEventListener("click", (e) => { if (!e.target.closest(".spend-tip, .pt")) tip.hidden = true; }, { once: true });
      table(rows);
    }

    function table(rows) {
      const m = METRICS[st.metric], q = st.q.trim().toLowerCase();
      const cols = [["short", "School", true, (r) => (r.t.short || r.t.name).toLowerCase()], ["conf", "Conf.", true, (r) => r.t.conf || ""],
        ["exp", prog + " spending", false, (r) => r.exp], ["rev", "Reported revenue", false, (r) => r.rev == null ? -1 : r.rev], ["dept", "Whole department", false, (r) => r.dept_exp == null ? -1 : r.dept_exp],
        ["val", m.label, false, (r) => m.f(r.t)], ["rec", "Record", false, (r) => r.t.w - r.t.l], ["res", "Vs. budget", false, (r) => (r.res == null ? -99 : r.res)]];
      const key = cols.find((c) => c[0] === st.sort) || cols[2];
      const out = rows.filter((r) => !q || (r.t.short + " " + r.t.name + " " + (r.t.conf || "")).toLowerCase().includes(q)).sort((a, b) => (key[3](a) > key[3](b) ? 1 : -1) * st.dir);
      $("#sp-tbl").innerHTML = '<div class="table-box"><table class="findings"><thead><tr>' + cols.map((c) => '<th class="' + (c[2] ? "l " : "") + 'sortable" data-k="' + c[0] + '">' + esc(c[1]) + (st.sort === c[0] ? (st.dir > 0 ? " ▲" : " ▼") : "") + "</th>").join("") + "</tr></thead><tbody>" +
        out.map((r) => "<tr><td class='l'><a href='#team-" + esc(r.id) + "'><span class='dot' style='background:#" + esc(r.t.color || "888") + "'></span>" + esc(r.t.short || r.t.name) + "</a></td><td class='l'>" + esc(r.t.conf || "") + "</td><td>" + M(r.exp) + "</td><td>" + M(r.rev) + "</td><td>" + M(r.dept_exp) + "</td><td>" + m.fmt(m.f(r.t)) + "</td><td>" + r.t.w + "-" + r.t.l +
          "</td><td class='" + (r.res > 0.05 ? "pos" : r.res < -0.05 ? "neg" : "") + "'>" + sgn(r.res) + (r.badge ? " <span class='note'>" + r.badge + "</span>" : "") + "</td></tr>").join("") + "</tbody></table></div>" +
        (out.length ? "" : "<p class='note'>No schools match.</p>");
      $("#sp-tbl").querySelectorAll("th.sortable").forEach((th) => th.addEventListener("click", () => { const k = th.dataset.k; if (st.sort === k) st.dir = -st.dir; else { st.sort = k; st.dir = k === "short" || k === "conf" ? 1 : -1; } table(rows); }));
    }

    $("#sp-m").addEventListener("change", (e) => { st.metric = e.target.value; draw(); });
    $("#sp-c").addEventListener("change", (e) => { st.conf = e.target.value; draw(); });
    if (cfg.divisions) $("#sp-d").addEventListener("change", (e) => { st.div = e.target.value; draw(); });
    $("#sp-q").addEventListener("input", (e) => { st.q = e.target.value; table(rowsNow().map((r) => r)); });
    draw();
  };
})();
