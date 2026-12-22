/* Sports by Numbers — football views (college and NFL share this script). Reads the JSON the daily job writes. */
(function () {
  "use strict";
  const $ = (s, el) => (el || document).querySelector(s);
  const esc = (s) => String(s == null ? "" : s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const poss = (name) => (/s$/.test(name) ? name + "\u2019" : name + "\u2019s");  // Giants' / Duke's
  const f1 = (x) => (x == null ? "–" : Number(x).toFixed(1));
  const f2 = (x) => (x == null ? "–" : Number(x).toFixed(2));
  const sgn = (x, d = 1) => (x == null ? "–" : (x > 0 ? "+" : x < 0 ? "−" : "") + Math.abs(x).toFixed(d));
  const cls = (x) => (x > 0.05 ? "pos" : x < -0.05 ? "neg" : "");
  const pct = (p) => (p >= 0.995 ? ">99%" : p <= 0.005 ? "<1%" : Math.round(p * 100) + "%");
  const VIEWS = ["home", "rankings", "games", "matchup", "playoff", "players", "record", "spending", "value", "method"];
  let D = {};
  let LG = { nfl: false, level: "Division I", short: "D-I" };  // replaced by meta.league on load
  const teamById = {};

  function store(k, v) { try { localStorage.setItem(k, v); } catch (e) { /* storage unavailable */ } }
  function recall(k) { try { return localStorage.getItem(k); } catch (e) { return null; } }

  async function load() {
    const names = ["meta", "teams", "games"];
    const res = await Promise.all(names.map((n) => fetch("data/" + n + ".json").then((r) => { if (!r.ok) throw new Error(n); return r.json(); })));
    names.forEach((n, i) => (D[n] = res[i]));
    D.playoff = await fetch("data/playoff.json").then((r) => (r.ok ? r.json() : null)).catch(() => null);
    D.bracket = await fetch("data/bracket.json").then((r) => (r.ok ? r.json() : null)).catch(() => null);
    D.picture = await fetch("data/picture.json").then((r) => (r.ok ? r.json() : null)).catch(() => null);
    D.value = await fetch("data/value.json").then((r) => (r.ok ? r.json() : null)).catch(() => null);
    D.players = await fetch("data/players.json").then((r) => (r.ok ? r.json() : null)).catch(() => null);
    D.teams.forEach((t) => (teamById[t.id] = t));
    if (D.meta.league) LG = D.meta.league;
    $("#stamp").textContent = D.meta.season + " season · updated " + new Date(D.meta.updated).toLocaleDateString(undefined, { month: "short", day: "numeric" });
    window.addEventListener("hashchange", route);
    document.addEventListener("click", (e) => {
      const card = e.target.closest(".card.game");
      if (card && !e.target.closest("a")) location.hash = card.dataset.href;
    });
    route();
  }

  function teamLink(id, withConf) {
    const t = teamById[id];
    if (!t) return esc(id);
    return '<a href="#team-' + esc(id) + '" style="color:inherit;text-decoration:none"><span class="dot" style="background:#' + esc(t.color) + '"></span>' + esc(t.short || t.name) + "</a>" +
      (withConf ? '<span class="sub">' + esc([t.conf, LG.nfl ? "" : t.div].filter(Boolean).join(" · ")) + "</span>" : "");
  }
  function netBar(x, max) {
    const w = Math.min(Math.abs(x) / max, 1) * 50;
    const style = x >= 0 ? "left:50%;width:" + w + "%;background:var(--pos)" : "right:50%;width:" + w + "%;background:var(--neg)";
    return '<span class="bar"><span class="' + cls(x) + '">' + sgn(x) + '</span><i><b style="' + style + '"></b></i></span>';
  }

  // Fade on the right edge of a table that scrolls sideways, until the reader reaches the end.
  function edgeHint(box) {
    if (!box) return;
    const wrap = box.parentElement;
    const upd = () => wrap.classList.toggle("scroll-r", box.scrollWidth - box.clientWidth - box.scrollLeft > 4);
    wrap.classList.add("hintwrap");
    box.addEventListener("scroll", upd, { passive: true }); upd();
  }

  function table(el, cols, rows, sortKey) {
    let key = sortKey, asc = !!(cols.find((c) => c.key === sortKey) || {}).asc, shown = 150;
    function draw() {
      const col = cols.find((c) => c.key === key), v = col.val || ((r) => r[key]);
      const sorted = rows.slice().sort((a, b) => {
        const x = v(a), y = v(b);
        if (x == null) return 1; if (y == null) return -1;
        return (x < y ? -1 : x > y ? 1 : 0) * (asc ? 1 : -1);
      });
      el.innerHTML = '<div class="table-box"><table><thead><tr>' +
        cols.map((c) => '<th scope="col" data-k="' + c.key + '" class="' + (c.left ? "l " : "") + (c.key === key ? "sorted" + (asc ? " asc" : "") : "") + '">' + c.label + "</th>").join("") +
        "</tr></thead><tbody>" +
        (sorted.slice(0, shown).map((r) => "<tr>" + cols.map((c) => '<td class="' + (c.left ? "l " : "") + (c.cls || "") + '">' + (c.html ? c.html(r) : esc(r[c.key])) + "</td>").join("") + "</tr>").join("") ||
          '<tr><td class="l" colspan="' + cols.length + '">Nothing matches these filters.</td></tr>') +
        "</tbody></table></div>" +
        (sorted.length > shown ? '<div class="more"><button type="button" data-more>Show ' + Math.min(150, sorted.length - shown) + " more of " + sorted.length + "</button></div>" : "");
      el.querySelectorAll("th").forEach((th) => th.addEventListener("click", () => {
        const c = cols.find((x) => x.key === th.dataset.k);
        if (key === c.key) asc = !asc; else { key = c.key; asc = !!c.asc; }
        draw();
      }));
      const more = el.querySelector("[data-more]");
      if (more) more.addEventListener("click", () => { shown += 150; draw(); });
      edgeHint(el.querySelector(".table-box"));
    }
    draw();
  }

  function options(list, sel, blank) {
    return (blank ? '<option value="">' + blank + "</option>" : "") + list.map((x) => "<option" + (x === sel ? " selected" : "") + ">" + esc(x) + "</option>").join("");
  }
  function teamOptions(sel) {
    return D.teams.slice().sort((a, b) => (a.short || a.name).localeCompare(b.short || b.name))
      .map((t) => '<option value="' + t.id + '"' + (t.id === sel ? " selected" : "") + ">" + esc(t.short || t.name) + "</option>").join("");
  }

  function home(main) {
    const now = Date.now();
    const up = D.games.filter((g) => teamById[g.home] && teamById[g.away]).slice().sort((a, b) => new Date(a.start) - new Date(b.start));
    const next = up.filter((g) => !g.start || new Date(g.start) >= now - 4 * 3600e3).slice(0, 6);
    const top = D.teams.slice().sort((a, b) => a.rank - b.rank).slice(0, 10);
    const pic = D.picture || D.bracket || D.playoff;
    main.innerHTML = '<div><h1>' + esc(LG.short) + ' at a glance</h1><p class="lede">Team ratings, projected scores and win chances for the ' + esc(D.meta.season) + ' season, refit every morning from play-by-play. Ratings are expected margin in points against an average ' + esc(LG.level) + ' team.</p></div>' +
      '<h2>Next games</h2>' + (next.length ? '<div class="grid">' + next.map(gameCard).join("") + "</div>" : '<p class="lede">No games on the schedule right now.</p>') +
      '<p><a class="more-link" href="#games">All upcoming games →</a></p>' +
      '<div class="cols2"><div><h2>Top 10 teams</h2><div class="table-box"><table><tbody>' +
      top.map((t) => '<tr><td>' + t.rank + '</td><td class="l name">' + teamLink(t.id, true) + '</td><td>' + t.w + "-" + t.l + '</td><td class="' + cls(t.net) + '">' + sgn(t.net) + "</td></tr>").join("") +
      '</tbody></table></div><p><a class="more-link" href="#rankings">Full ratings →</a></p></div>' +
      '<div id="hm-side"><h2>Playoffs</h2><p class="lede">' + (pic ? "See who is in, who is on the bubble, and each team’s chance to advance." : "The playoff picture appears once the field is set.") + ' <a class="more-link" href="#playoff">Playoff picture →</a></p>' +
      '<h2>Track record</h2><div id="hm-rec"><p class="lede">Loading…</p></div></div></div><div id="hm-mv"></div>';
    loadTrend().then((T) => { const el = $("#hm-mv"); const h = window.SBN_movers(T, teamById, (id) => teamLink(id, true), 2); if (el && h) el.innerHTML = "<h2>Biggest rating changes, last two weeks</h2>" + h; });
    fetch("data/record.json").then((r) => (r.ok ? r.json() : null)).then((R) => {
      const el = $("#hm-rec"); if (!el) return;
      const S = R && R.season && R.season.n > R.n ? R.season : R;
      el.innerHTML = R && R.n ? '<p class="lede">Over ' + S.n + " games this season, the model picked the winner " + S.hit + " times (" + Math.round((100 * S.hit) / S.n) + '%). <a class="more-link" href="#record">How it has done →</a></p>' : '<p class="lede">Graded predictions appear after the first saved games are played.</p>';
    }).catch(() => { const el = $("#hm-rec"); if (el) el.innerHTML = ""; });
  }

  function rankings(main) {
    const confs = [...new Set(D.teams.map((t) => t.conf).filter(Boolean))].sort();
    main.innerHTML = '<div><h1>Team Ratings</h1><p class="lede">Expected margin, in points, against an average ' + LG.level + ' team on a neutral field. Offense is points scored and defense points allowed against average opposition.</p></div>' +
      '<div class="controls"><div class="field"><label for="r-q">Search</label><input type="search" id="r-q" placeholder="Team name"></div>' +
      (LG.nfl ? "" : '<div class="field"><label for="r-v">Division</label><select id="r-v">' + options(["FBS", "FCS"], recall("sbnf-div") || "FBS", "All Division I") + "</select></div>") +
      '<div class="field"><label for="r-c">Conference</label><select id="r-c">' + options(confs, "", "All conferences") + "</select></div>" +
      '<div class="field"><label>Columns</label><div class="seg" id="r-lvl"><button type="button" data-v="basic">Basic</button><button type="button" data-v="adv">Advanced</button></div></div></div><div id="r-t"></div>';
    let lvl = recall("sbn-lvl") || (window.innerWidth < 640 ? "basic" : "adv");
    const max = Math.max(...D.teams.map((t) => Math.abs(t.net)), 1);
    const cols = [
      { key: "rank", label: "Rk", asc: true },
      { key: "name", label: "Team", left: true, cls: "name", html: (t) => teamLink(t.id, true), val: (t) => t.short, asc: true },
      { key: "rec", label: "W-L", html: (t) => t.w + "-" + t.l, val: (t) => t.w - t.l },
      { key: "net", label: "Net", html: (t) => netBar(t.net, max) },
      { key: "net_se", label: "±", adv: true, asc: true, html: (t) => f1(t.net_se) },
      { key: "o", label: "Off", html: (t) => f1(t.o) + '<span class="rk">' + t.o_rank + "</span>" },
      { key: "d", label: "Def", asc: true, html: (t) => f1(t.d) + '<span class="rk">' + t.d_rank + "</span>" },
      { key: "ppd_o", label: "Pts/drive", adv: true, html: (t) => f2(t.ppd_o) },
      { key: "ppd_d", label: "Allowed", adv: true, asc: true, html: (t) => f2(t.ppd_d) },
      { key: "pre", label: "Pre", adv: true, html: (t) => (t.pre == null ? "–" : '<span class="' + cls(t.pre) + '">' + sgn(t.pre) + "</span>") },
    ];
    const draw = () => {
      const q = $("#r-q").value.trim().toLowerCase(), v = $("#r-v") ? $("#r-v").value : "", c = $("#r-c").value;
      if ($("#r-v")) store("sbnf-div", v);
      store("sbn-lvl", lvl);
      document.querySelectorAll("#r-lvl button").forEach((b) => b.classList.toggle("on", b.dataset.v === lvl));
      table($("#r-t"), cols.filter((c) => lvl === "adv" || !c.adv), D.teams.filter((t) => (!v || t.div === v) && (!c || t.conf === c) && (!q || (t.name + " " + t.abbr).toLowerCase().includes(q))), "net");
    };
    ["#r-q", "#r-v", "#r-c"].forEach((s) => $(s) && $(s).addEventListener("input", draw));
    document.querySelectorAll("#r-lvl button").forEach((b) => b.addEventListener("click", () => { lvl = b.dataset.v; draw(); }));
    draw();
  }

  function gameCard(g) {
    const when = g.start ? new Date(g.start) : null;
    const whenTxt = when && !isNaN(when) ? when.toLocaleString(undefined, { weekday: "short", month: "short", day: "numeric", hour: "numeric", minute: "2-digit" }) : "";
    const spread = g.home_score - g.away_score;
    const fav = spread >= 0 ? g.home : g.away;
    return '<article class="card game" data-href="' + gameHref(g) + '"><div class="when">' + esc(whenTxt) + (g.neutral ? " · neutral site" : "") + (g.note ? " · " + esc(g.note) : "") + "</div>" +
      '<div class="row"><span class="t">' + teamLink(g.away) + '</span><span class="s">' + f1(g.away_score) + "</span></div>" +
      '<div class="row"><span class="t">' + (g.neutral ? "" : "@ ") + teamLink(g.home) + '</span><span class="s">' + f1(g.home_score) + "</span></div>" +
      '<div class="prob" role="img" aria-label="Home win probability ' + pct(g.home_win) + '"><span class="a" style="width:' + (100 - g.home_win * 100) + '%"></span><span class="h" style="width:' + g.home_win * 100 + '%"></span></div>' +
      '<div class="probtxt"><span>' + pct(1 - g.home_win) + "</span><span>" + esc((teamById[fav] || {}).abbr || "") + " by " + Math.abs(spread).toFixed(1) + "</span><span>" + pct(g.home_win) + "</span></div>" +
      (g.avail ? '<p class="note" style="margin:6px 0 0">' + ["a", "h"].filter((k) => g.avail[k]).map((k) => esc((teamById[k === "h" ? g.home : g.away] || {}).short || "") + " missing " +
        g.avail[k].who.map((w) => esc(w.name) + " (" + w.ypg + " yds/game" + (w.why === "missed last game" ? ", missed last game" : ", " + esc(w.why)) + ")").join(", ") + ": " + sgn(g.avail[k].shift, 1) + " pts").join("; ") + "</p>" : "") +
      '<a class="more-link" href="' + gameHref(g) + '">Matchup details →</a></article>';
  }

  function games(main) {
    const known = D.games.filter((g) => teamById[g.home] || teamById[g.away]);
    main.innerHTML = '<div><h1>Upcoming Games</h1><p class="lede">Projected scores, spreads and win chances for the next week.</p></div>' +
      '<div class="controls"><div class="field"><label for="g-q">Team</label><input type="search" id="g-q" placeholder="Filter by team"></div></div><div id="g-l"></div>';
    const draw = () => {
      const q = $("#g-q").value.trim().toLowerCase();
      const rows = known.filter((g) => !q || ((g.home_name || "") + " " + (g.away_name || "")).toLowerCase().includes(q));
      $("#g-l").innerHTML = rows.length ? '<div class="grid">' + rows.map(gameCard).join("") + "</div>" : '<p class="lede">No ' + LG.level + ' games in the next week match.</p>';
    };
    $("#g-q").addEventListener("input", draw);
    draw();
  }

  function normCdf(z) {
    const t = 1 / (1 + 0.2316419 * Math.abs(z)), d = 0.3989423 * Math.exp(-z * z / 2);
    const p = d * t * (0.3193815 + t * (-0.3565638 + t * (1.781478 + t * (-1.821256 + t * 1.330274))));
    return z > 0 ? 1 - p : p;
  }
  function predict(h, a, neutral) {
    const m = D.meta.model, idx = {};
    m.ids.forEach((id, i) => (idx[id] = i));
    const hi = idx[h], ai = idx[a];
    if (hi == null || ai == null) return null;
    const hf = neutral ? 0 : 1, mu = D.meta.mu, H = D.meta.hfa;
    const hs = mu + m.O[hi] + m.D[ai] + hf * H / 2, as = mu + m.O[ai] + m.D[hi] - hf * H / 2;
    return { home_score: hs, away_score: as, home_win: normCdf((hs - as) / D.meta.sd) };
  }

  function matchup(main) {
    const a0 = recall("sbnf-away") || D.teams[1].id, h0 = recall("sbnf-home") || D.teams[0].id;
    main.innerHTML = '<div><h1>Matchup</h1><p class="lede">Pick any two ' + LG.level + ' teams to project a score, spread and win chance.</p></div>' +
      '<div class="controls"><div class="field"><label for="m-a">Away</label><select id="m-a">' + teamOptions(a0) + "</select></div>" +
      '<div class="field"><label for="m-h">Home</label><select id="m-h">' + teamOptions(h0) + "</select></div>" +
      '<div class="field"><label for="m-v">Site</label><select id="m-v"><option value="0">Home field</option><option value="1">Neutral</option></select></div></div><div id="m-out"></div>';
    const draw = () => {
      const a = $("#m-a").value, h = $("#m-h").value, n = $("#m-v").value === "1";
      store("sbnf-away", a); store("sbnf-home", h);
      if (a === h) { $("#m-out").innerHTML = '<p class="lede">Choose two different teams.</p>'; return; }
      const p = predict(h, a, n);
      $("#m-out").innerHTML = p ? '<div class="grid">' + gameCard(Object.assign({ home: h, away: a, neutral: n }, p)) + "</div>" +
        '<p class="lede">Typical miss: about ' + Math.round(D.meta.sd) + ' points either way. <a href="' + gameHref({ away: a, home: h, neutral: n }) + '">Full matchup report →</a></p>' : "";
    };
    ["#m-a", "#m-h", "#m-v"].forEach((s) => $(s).addEventListener("change", draw));
    draw();
  }

  function playoff(main) {
    if (LG.nfl) return nflPicture(main);
    const P = D.playoff, B = D.bracket;
    if (!P) { main.innerHTML = '<div><h1>Playoff Odds</h1><p class="lede">Playoff odds will appear after the next daily update.</p></div>'; return; }
    const poll = P.polls || {};
    const set = !!(B && B.announced);
    let view = !B || recall("sbn-fview") === "table" ? "table" : "bracket";   // bracket unless the visitor last chose the table
    main.innerHTML = '<div><h1>' + (set ? "Playoff Bracket" : "Playoff Odds") + '</h1><p class="lede">' + (set
        ? "The committee has set the 12-team field. Each game shows the ratings’ win chance (first round at the higher seed, later rounds at neutral sites), and the winner of every game is projected forward. The table has each team’s chance of reaching each round, from " + (B.sims || 20000).toLocaleString() + " simulations that carry the rating uncertainty and lock in real results as they happen."
        : "Chances of making the 12-team College Football Playoff and advancing, from " + P.sims.toLocaleString() +
      " simulations of the rest of the season. Each one plays out the remaining schedule and conference title games, ranks teams by strength of record (how surprising their record would be for a top-25-caliber team against the same schedule) with a small credit for rating, then builds the field by the 2026 rules and plays the bracket out.") + "</p>" +
      (B ? '<div class="seg" id="f-v"><button type="button" data-v="bracket">Bracket</button><button type="button" data-v="table">' + (set ? "Odds table" : "Odds table") + "</button></div>" : "") +
      '<div id="po-t"></div>' +
      '<p class="note">' + (set ? "" : "An approximation of the committee, not a copy of it. ") + (!set && poll.name ? "The " + esc(poll.name) + " rank is shown for comparison." : "") +
      (set ? "" : " Automatic bids go to the ACC, Big Ten, Big 12 and SEC champions, the highest-ranked team from the American, Conference USA, MAC, Mountain West, Pac-12 and Sun Belt, and Notre Dame if it ranks in the top 12; the top four get byes.") + "</p></div>";
    const p100 = (v) => (v >= 0.995 ? "✓" : v < 0.001 ? "–" : (v * 100).toFixed(v < 0.1 ? 1 : 0));
    const cols = [
      { key: "poll", label: poll.name && /playoff|cfp/i.test(poll.name) ? "CFP" : "AP", asc: true, val: (t) => (poll.ranks || {})[t.id] || null, html: (t) => (poll.ranks || {})[t.id] || "–" },
      { key: "team", label: "Team", left: true, cls: "name", html: (t) => teamLink(t.id, true), val: (t) => (teamById[t.id] || {}).short, asc: true },
      { key: "rec", label: "Avg. final record", html: (t) => t.wins.toFixed(1) + "–" + t.losses.toFixed(1), val: (t) => t.wins - t.losses },
      { key: "conf_champ", label: "Win conf.", html: (t) => p100(t.conf_champ) },
      { key: "playoff", label: "Make CFP", html: (t) => "<b>" + p100(t.playoff) + "</b>" },
      { key: "bye", label: "Bye", html: (t) => p100(t.bye) },
      { key: "semi", label: "Semis", html: (t) => p100(t.semi) },
      { key: "final", label: "Title game", html: (t) => p100(t.final) },
      { key: "title", label: "Champion", html: (t) => p100(t.title) },
    ];
    const oddsCols = [
      { key: "seed", label: "Seed", asc: true, html: (t) => t.seed },
      { key: "team", label: "Team", left: true, cls: "name", html: (t) => teamLink(t.id), val: (t) => (teamById[t.id] || {}).short, asc: true },
      { key: "qf", label: "To QF", html: (t) => p100(t.qf) },
      { key: "sf", label: "To SF", html: (t) => p100(t.sf) },
      { key: "final", label: "To final", html: (t) => p100(t.final) },
      { key: "title", label: "Champ", html: (t) => "<b>" + p100(t.title) + "</b>" },
    ];
    const draw = () => {
      store("sbn-fview", view);
      document.querySelectorAll("#f-v button").forEach((b) => b.classList.toggle("on", b.dataset.v === view));
      if (view === "bracket" && B) { bracketView($("#po-t"), B, oddsCols); return; }
      if (set) table($("#po-t"), oddsCols, B.seeds.map((id) => Object.assign({ id }, B.odds[id])), "title");
      else table($("#po-t"), cols, P.teams, "playoff");
    };
    document.querySelectorAll("#f-v button").forEach((b) => b.addEventListener("click", () => { view = b.dataset.v; draw(); }));
    draw();
  }

  // NFL: the seeds if the playoffs started today, odds for the rest of the season, and the bracket
  function nflPicture(main) {
    const PIC = D.picture;
    if (!PIC) { main.innerHTML = '<div><h1>Playoff Picture</h1><p class="lede">The playoff picture will appear after the next daily update.</p></div>'; return; }
    const teamsById = PIC.teams, official = PIC.official;
    const p100 = (v) => (v >= 0.995 ? "✓" : v < 0.001 ? "–" : (v * 100).toFixed(v < 0.1 ? 1 : 0));
    let view = "bracket";   // always open on the bracket; the table is one tap away
    main.innerHTML = "<div><h1>" + (official ? "Playoff Bracket" : "Playoff Picture") + '</h1><p class="lede">' + (official
        ? "The regular season is over and the seeds are set. Each game shows the ratings’ win chance, higher seeds host, and the favorite is advanced through the bracket; real results lock in as they are played."
        : "The seeds if the playoffs started today (" + PIC.left + " regular-season games still to play), the bracket they would produce, and the chance each team ends up there, from " + PIC.sims.toLocaleString() + " simulations of the rest of the season.") + "</p>" +
      '<div class="seg" id="p-v"><button type="button" data-v="bracket">' + (official ? "Bracket" : "If it started today") + '</button><button type="button" data-v="table">Odds table</button></div><div id="pp"></div>' +
      '<p class="note">Seeds 1–4 are the division winners by record; 5–7 are the three best other records. Ties are broken by head-to-head, division record (for division ties), conference record, strength of victory, strength of schedule, then point differential; the simulations use a lighter version of the same order, so a rare multi-team tie can differ from the official result. <b>x</b> = playoffs clinched in every simulation, <b>e</b> = out in every simulation.</p></div>';
    const odd = [];
    const rowFor = (id, seed) => Object.assign({ id, seed }, teamsById[id]);
    const cols = [
      { key: "seed", label: "Team", left: true, cls: "name", asc: true, val: (t) => t.seed || 99,
        html: (t) => '<span class="sd">' + (t.seed || "") + "</span>" + teamLink(t.id) + '<span class="sub" style="display:block">' + t.w + "-" + t.l + (t.t ? "-" + t.t : "") + " · " + esc(t.div) + " · proj. " + t.proj_w.toFixed(1) + "</span>" },
      { key: "playoff", label: "Make", html: (t) => (t.playoff >= 0.9995 ? "<b>x</b> " : t.playoff <= 0.0005 ? "<b>e</b> " : "<b>") + (t.playoff >= 0.9995 || t.playoff <= 0.0005 ? "" : p100(t.playoff) + "</b>") },
      { key: "div_win", label: "Div.", html: (t) => p100(t.div_win) },
      { key: "bye", label: "Bye", html: (t) => p100(t.bye) },
      { key: "title", label: "Title", html: (t) => "<b>" + p100(t.title) + "</b>" },
    ];
    const draw = () => {
      document.querySelectorAll("#p-v button").forEach((b) => b.classList.toggle("on", b.dataset.v === view));
      const el = $("#pp");
      if (view === "bracket") { nflBracket(el, PIC); return; }
      el.innerHTML = ["AFC", "NFC"].map((c) => "<h2>" + c + '</h2><div id="pt-' + c + '"></div>').join("");
      ["AFC", "NFC"].forEach((c) => {
        const order = PIC.conf[c].order;
        table($("#pt-" + c), cols, order.map((id, i) => rowFor(id, i < 7 ? i + 1 : 0)), "seed");
      });
    };
    document.querySelectorAll("#p-v button").forEach((b) => b.addEventListener("click", () => { view = b.dataset.v; draw(); }));
    draw();
  }

  function nflBracket(el, PIC) {
    const known = {};
    (PIC.results || []).forEach((r) => (known[[r.a, r.b].sort().join("|")] = r.w));
    const nm = (id) => (teamById[id] ? teamById[id].short : id);
    const conf = {};
    ["AFC", "NFC"].forEach((c) => { conf[c] = PIC.conf[c].order.slice(0, 7); });
    const seedOf = {};
    ["AFC", "NFC"].forEach((c) => conf[c].forEach((id, i) => (seedOf[id] = i + 1)));
    const game = (a, b, neutral) => {                    // a is the higher seed and hosts unless neutral
      if (seedOf[a] > seedOf[b] && !neutral) { const t = a; a = b; b = t; }
      const w = known[[a, b].sort().join("|")];
      const pr = predict(a, b, !!neutral);
      let p = pr ? pr.home_win : 0.5;
      if (w) p = w === a ? 1 : 0;
      return { a, b, p, w: w || (p >= 0.5 ? a : b), done: !!w, home: !neutral };
    };
    const card = (g) => {
      const row = (id, p) => '<div class="' + (g.w === id ? "w" : "l") + '"><span><span class="sd">' + (seedOf[id] || "") + "</span>" + esc(nm(id)) + '</span><span class="p">' + (g.done ? (g.w === id ? "W" : "") : Math.round(p * 100) + "%") + "</span></div>";
      return '<a class="bgame" href="' + gameHref({ away: g.b, home: g.a, neutral: !g.home }) + '">' + row(g.a, g.p) + row(g.b, 1 - g.p) + "</a>";
    };
    const col = (title, games, extra) => '<div class="rd"><h3>' + title + '</h3><div class="col">' + (extra || "") + games.map(card).join("") + "</div></div>";
    const run = (c) => {
      const S = conf[c];
      const wc = [[1, 6], [2, 5], [3, 4]].map(([h, l]) => game(S[h], S[l], false));
      const surv = wc.map((g) => g.w).concat([S[0]]).sort((x, y) => seedOf[x] - seedOf[y]);   // four teams left, best seed first
      const d = [game(surv[0], surv[3], false), game(surv[1], surv[2], false)];
      const f = game(d[0].w, d[1].w, false);
      return { wc, d, f, S };
    };
    const A = run("AFC"), N = run("NFC");
    const sb = game(A.f.w, N.f.w, true);
    const half = (name, X) => '<h2>' + name + '</h2><div class="bracket stack">' +
      col("Wild card", X.wc, '<div class="bgame bye"><div class="w"><span><span class="sd">1</span>' + esc(nm(X.S[0])) + '</span><span class="p">bye</span></div></div>') +
      col("Divisional", X.d) + col("Conference final", [X.f]) + "</div>";
    el.innerHTML = half("AFC", A) + half("NFC", N) +
      '<h2>Super Bowl</h2><div class="bracket stack">' + col("Neutral site", [sb]) +
      '<div class="rd"><h3>Champion</h3><div class="col"><div class="bgame"><div class="w"><span><span class="sd">' + (seedOf[sb.w] || "") + "</span>" + esc(nm(sb.w)) + "</span></div></div></div></div></div>" +
      '<p class="note">' + (PIC.official ? "" : "If the playoffs started today. ") + "The win chance is a single-game number, with the favorite advanced in every game; the odds table has each team’s chance of reaching each round across all the ways the rest of the season can go.</p>";
  }

  // Bracket picture: each game goes to the team the ratings favor; the number beside each team is its win chance in that game.
  function bracketView(el, B, oddsCols) {
    const seedOf = Object.fromEntries(B.seeds.map((id, i) => [id, i + 1]));
    const known = {};
    (B.results || []).forEach((r) => (known[[r.a, r.b].sort().join("|")] = r.w));
    const nm = (id) => (teamById[id] ? teamById[id].short : id);
    const game = (a, b, home) => {                       // a is the higher seed; home = first round at its stadium
      const w = known[[a, b].sort().join("|")];
      let p = 0.5;
      const pr = predict(a, b, !home);
      if (pr) p = pr.home_win;
      if (w) { p = w === a ? 1 : 0; }
      return { a, b, p, w: w || (p >= 0.5 ? a : b), done: !!w };
    };
    const card = (g) => {
      const row = (id, p) => '<div class="' + (g.w === id ? "w" : "l") + '"><span><span class="sd">' + seedOf[id] + "</span>" + esc(nm(id)) + '</span><span class="p">' + (g.done ? (g.w === id ? "W" : "") : Math.round(p * 100) + "%") + "</span></div>";
      return '<a class="bgame" href="' + gameHref({ away: g.b, home: g.a, neutral: !g.home }) + '">' + row(g.a, g.p) + row(g.b, 1 - g.p) + "</a>";
    };
    const S = B.seeds;
    const r1 = [[4, 11], [5, 10], [6, 9], [7, 8]].map(([h, l]) => Object.assign(game(S[h], S[l], true), { home: true }));
    const qf = [0, 1, 2, 3].map((k) => game(S[k], r1[3 - k].w, false));
    const sf = [game(qf[0].w, qf[3].w, false), game(qf[1].w, qf[2].w, false)];
    const fin = game(sf[0].w, sf[1].w, false);
    const hi = (x, y) => (seedOf[x] < seedOf[y] ? [x, y] : [y, x]);
    // keep the higher seed on top in later rounds
    [qf, sf, [fin]].flat().forEach((g) => { const [x, y] = hi(g.a, g.b); if (x !== g.a) { Object.assign(g, game(x, y, false)); } });
    const col = (title, games) => '<div class="rd"><h3>' + title + '</h3><div class="col">' + games.map(card).join("") + "</div></div>";
    el.innerHTML = '<div class="bracket stack">' + col("First round", r1) + col("Quarterfinals", qf) + col("Semifinals", sf) + col("Championship", [fin]) +
      '<div class="rd"><h3>Champion</h3><div class="col"><div class="bgame"><div class="w"><span><span class="sd">' + seedOf[fin.w] + "</span>" + esc(nm(fin.w)) + "</span></div></div></div></div></div>" +
      '<p class="note">Seeds 1–4 have a bye. ' + (B.announced ? "Official committee field." : "Projected field: the committee hasn’t announced it yet.") + " Quarterfinal, semifinal and title-game opponents are projected: the favorite is advanced in every earlier game. The win chance is a single-game number; the odds table below also accounts for who might meet whom, and for the ratings’ own uncertainty.</p>" +
      '<h2 style="margin-top:18px">Odds of reaching each round</h2><div id="po-o"></div>';
    table($("#po-o"), oddsCols, B.seeds.map((id) => Object.assign({ id }, B.odds[id])), "title");
  }

  function method(main) {
    const m = D.meta;
    if (LG.nfl) {
      main.innerHTML = '<div class="prose"><h1>How It Works</h1>' +
        "<p>Ratings come from one regression over every NFL game this season, refit each morning. The current fit uses " + m.games.toLocaleString() + " games.</p>" +
        "<h2>Team ratings</h2><p>Each game gives two observations, one per offense:</p>" +
        '<span class="eq">points scored = μ + O[offense] + D[defense] + h·H/2 + ε</span>' +
        "<p>μ is the average score (" + m.mu + " this season). h is +1 for the home offense, −1 for the road offense and 0 at a neutral site (London, Mexico City and other international games), so H is the full home-field edge, currently " + m.hfa + " points. Net = O − D is the expected margin against an average NFL team on a neutral field.</p>" +
        "<p>The fit is Bayesian ridge regression. Each team starts from last season's final rating, with " + Math.round(m.prior_keep * 100) + "% carried over and worth about " + m.prior_games + " games of evidence. NFL rosters turn over more than college programs' reputations suggest, so less of last season carries forward than in college football.</p>" +
        "<h2>Predictions</h2><p>Each side's projected points are μ plus its offense, the opponent's defense and its share of home field. The win chance treats the actual margin as normal around the projected spread with a standard deviation of " + m.sd + " points.</p>" +
        "<h2>Situations and strategy</h2><p>Every play is sorted by down and distance, field position and score. For each situation (1st down, 2nd and 3rd down by distance, red zone, goal to go, and trailing or leading by 9 or more in the second half) the page measures how often a team passes, how often plays succeed (half the yards to go on 1st down, 70% on 2nd, all of them on 3rd or 4th), how often they are explosive (runs of 12+ yards, passes of 16+) and, on 3rd down, how often the team converts. The same is measured for what each defense allows. A team has only a few dozen plays in most situations, so each rate is pulled toward the league rate (worth " + 30 + " plays) and last season’s plays count at " + (LG.nfl ? "a quarter" : "half") + " weight. The matchup page adds a team’s success rate to the opposing defense’s success rate allowed, relative to the league, to find the best and worst spots to attack. Fourth-down aggressiveness is the share of 4th-and-short and 4th-and-medium plays near scoring range where the team went for it.</p>" +
        "<p>What the data can’t show: ESPN’s play-by-play has no formations, personnel, play-action, blitzes or coverages, so zone versus man and pressure packages are not claimed. Sacks are the only pressure signal. The play clock is stale within a drive, so tempo is not measured. Weather and officiating crews are being recorded for each game and will be tested for predictive value before they are used.</p>" +
        "<h2>Player availability</h2><p>What matters is how much a missing player produces, not whether he is called the starter. Across 2025 and 2026, a team\u2019s result ran below its prediction by about 0.6 points per 100 yards of passing, rushing and receiving the missing players usually produce, and once that is counted a flat \u201cstarting quarterback out\u201d flag adds nothing. So when the injury report lists a player as Out, Doubtful or on Injured Reserve, the team\u2019s margin drops 0.6 points per 100 of his usual yards per game (players with at least three games and 40 yards a game; capped at 6 points per team), and the game card says who and how much. Questionable players are left alone. Defensive box-score production showed no effect, so defenders are not adjusted.</p>" +
        "<h2>Unit balance</h2><p>A team page compares each unit with the team\u2019s conference (AFC or NFC, 16 teams). It uses season averages from play-by-play and is not adjusted for opponents.</p>" +
        window.SBN_recordMethod() +
        "<h2>Coming next</h2><p>Player value and salary-cap efficiency: which teams get the most performance per cap dollar.</p></div>";
      return;
    }
    main.innerHTML = '<div class="prose"><h1>How It Works</h1>' +
      "<p>Ratings come from one regression over every Division I game this season (FBS and FCS on one scale, since they play each other), refit each morning. The current fit uses " + m.games.toLocaleString() + " games.</p>" +
      "<h2>Team ratings</h2><p>Each game gives two observations, one per offense:</p>" +
      '<span class="eq">points scored = μ + O[offense] + D[defense] + h·H/2 + ε</span>' +
      "<p>μ is the average score (" + m.mu + " this season). h is +1 for the home offense, −1 for the road offense and 0 at a neutral site, so H is the full home-field edge, currently " + m.hfa + " points. Net = O − D is the expected margin against an average Division I team on a neutral field. Teams from outside Division I are pooled into one opponent so wins over them count for what they are.</p>" +
      "<p>The fit is Bayesian ridge regression. Each team starts from last season's final rating, with " + Math.round(m.prior_keep * 100) + "% carried over and worth about " + m.prior_games + " games of evidence, so September ratings are sensible and this season's results take over within a few weeks. Both settings were chosen by replaying the 2025 season week by week. Damping lopsided scores (counting a 63-0 win as something less) made those replayed predictions worse, so every score counts as played. Non-conference games are the only ones linking conferences, so they set how the conferences compare. Delen, Cogdell and Kasap (2012) found non-conference results and average margin were the two strongest predictors of bowl outcomes.</p>" +
      "<h2>Predictions</h2><p>Each side's projected points are μ plus its offense, the opponent's defense and its share of home field. The win chance treats the actual margin as normal around the projected spread with a standard deviation of " + m.sd + " points, measured from how far this season's games landed from their fitted margins.</p>" +
      "<h2>Points per drive</h2><p>The Teams table also shows raw points per drive for and against, from ESPN's drive charts. They aren't adjusted for opponents; they show how efficiently each side of the ball turns possessions into points.</p>" +
      "<h2>Playoff odds</h2><p>The Playoff tab simulates the rest of the season 10,000 times with these ratings, ranks teams by strength of record with a small credit for rating, builds the 12-team field by the 2026 rules (Power 4 champions, the top Group of Six team, Notre Dame if it ranks in the top 12, the rest at-large; byes for the top four) and plays the bracket. The committee is people, not a formula, so treat the selection step as an informed approximation.</p>" +
      "<h2>Situations and strategy</h2><p>Every play is sorted by down and distance, field position and score. For each situation (1st down, 2nd and 3rd down by distance, red zone, goal to go, and trailing or leading by 9 or more in the second half) the page measures how often a team passes, how often plays succeed (half the yards to go on 1st down, 70% on 2nd, all of them on 3rd or 4th), how often they are explosive (runs of 12+ yards, passes of 16+) and, on 3rd down, how often the team converts. The same is measured for what each defense allows. A team has only a few dozen plays in most situations, so each rate is pulled toward the league rate (worth " + 30 + " plays) and last season’s plays count at " + (LG.nfl ? "a quarter" : "half") + " weight. The matchup page adds a team’s success rate to the opposing defense’s success rate allowed, relative to the league, to find the best and worst spots to attack. Fourth-down aggressiveness is the share of 4th-and-short and 4th-and-medium plays near scoring range where the team went for it.</p>" +
        "<p>What the data can’t show: ESPN’s play-by-play has no formations, personnel, play-action, blitzes or coverages, so zone versus man and pressure packages are not claimed. Sacks are the only pressure signal. The play clock is stale within a drive, so tempo is not measured. Weather and officiating crews are being recorded for each game and will be tested for predictive value before they are used.</p>" +
        "<h2>Player availability</h2><p>What matters is how much a missing player produces, not whether he is called the starter. Across 2025 and 2026, a team\u2019s result ran below its prediction by about 0.8 points per 100 yards of passing, rushing and receiving that the missing players usually produce, and once that is counted a flat \u201cstarting quarterback out\u201d flag adds nothing. ESPN publishes no college injury report, so the one signal known before kickoff is players who missed the team\u2019s previous game; counting those with at least three games and 40 yards a game, the effect was 0.7 points per 100 yards (\u00b10.3) in both seasons, and the site applies 0.5 (capped at 4 points per team). The game card says who is missing. Defensive box-score production showed no effect, so defenders are not adjusted.</p>" +
      "<h2>Unit balance</h2><p>A team page compares each unit with the team's conference: run game, pass game, pass protection, big plays, third down, red zone and ball security on offense, and the matching defensive measures. Each is a season average from play-by-play (a rush or pass is a success if it gains half the yards to go on 1st down, 70% on 2nd, all of them on 3rd or 4th). Gaps are in standard deviations of the national spread. These are <i>not</i> adjusted for the strength of opponents, so a team that has played a soft schedule will look better than it is; the ratings above are the opponent-adjusted view.</p>" +
      "<h2>Position groups</h2><p>Rosters (position, class, weight) and each player's box-score line come from ESPN. A group's production measure is: quarterbacks, adjusted yards per attempt (yards + 20 per TD − 45 per interception, divided by attempts); running backs, yards per carry; receivers (tight ends included), receiving yards per game; defensive line, 3 × sacks + 1.5 × tackles for loss + 0.5 × hurries per game; linebackers, tackles + 2 × tackles for loss + 2 × sacks per game; defensive backs, 3 × (pass breakups + 2 × interceptions) per game. The defensive weights are judgment calls, not fitted to outcomes, and none of these are adjusted for opponents. The feed has no snap counts, so a group's number reflects its best players' output, not depth; offensive linemen have no counting stats, so only size and experience are shown. Seniors (including graduate students) are counted as likely to leave, which ignores eligibility extensions and the transfer portal.</p>" +
      window.SBN_recordMethod() +
      "<h2>Do quarterbacks rise in big games?</h2><p>We tested whether a quarterback who throws better against top-15% opponents than against others (adjusted yards per attempt) does so again the next season. Across 45 college quarterbacks with enough attempts in both years the correlation was −0.25, so there is no sign of a lasting big-game trait and the site does not rate players on it.</p>" +
      "<h2>Bowl games: a study</h2><p>Following Delen, Cogdell and Kasap (2012, <i>International Journal of Forecasting</i> 28(2), 543–552), we compared ways of predicting bowl winners on every FBS postseason game from 2018 to 2025 (319 games), training each season's model only on earlier seasons. Features were measured at the end of the regular season: these ratings, win percentage, non-conference and conference records, average margin, points for and against, schedule strength, last-three-games form, conference strength, games played and days off.</p>" +
      '<div class="table-box"><table><thead><tr><th class="l">Method</th><th>Correct</th><th>Log loss</th><th>Brier</th></tr></thead><tbody>' +
      "<tr><td class='l'>Random forest, all features</td><td>61.4%</td><td>0.658</td><td>0.233</td></tr>" +
      "<tr><td class='l'>Logistic regression, rating gap only</td><td>60.2%</td><td>0.664</td><td>0.236</td></tr>" +
      "<tr><td class='l'>This site's rating model</td><td>59.6%</td><td>0.666</td><td>0.237</td></tr>" +
      "<tr><td class='l'>Gradient boosting, all features</td><td>61.1%</td><td>0.674</td><td>0.240</td></tr>" +
      "<tr><td class='l'>Logistic regression, all features</td><td>59.2%</td><td>0.687</td><td>0.245</td></tr>" +
      "<tr><td class='l'>Decision tree (as in the paper)</td><td>56.7%</td><td>0.739</td><td>0.258</td></tr></tbody></table></div>" +
      "<p>Bowls are hard: every method lands near 60%, and the differences among the top four are within the noise of 319 games. The decision tree that led the paper's cross-validated results did worst when predicting future seasons, a reminder that cross-validation which mixes seasons can flatter a flexible model. On their own, the paper's two most important variables picked the winner 54% (non-conference record) and 57% (average margin) of the time, against 59% for the rating gap. Bowl predictions here use the rating model; the gain from the forest isn't large enough yet to trust.</p>" +
      "<h2>Coming next</h2><p>Efficiency ratings built on expected points per play.</p></div>";
  }

  /* ===================== Matchup page ===================== */
  let STATS = null;
  const loadStats = () => (STATS = STATS || fetch("data/teamstats.json").then((r) => (r.ok ? r.json() : null)).catch(() => null));
  const ordinal = (n) => (n ? n + (n % 100 >= 11 && n % 100 <= 13 ? "th" : ["th", "st", "nd", "rd"][n % 10] || "th") : "");
  const pc = (x, d = 0) => (x == null ? "–" : (x * 100).toFixed(d) + "%");
  const n1 = (x) => (x == null ? "–" : Number(x).toFixed(1));
  const n2 = (x) => (x == null ? "–" : Number(x).toFixed(2));
  const gameHref = (g) => (g.id ? "#game-" + g.id : "#vs-" + g.away + "-" + g.home + (g.neutral ? "-n" : ""));

  function marginChart(spread, sd, homeName, awayName) {
    const W = 640, H = 170, padB = 30, top = 14, padX = 12;
    const lo = Math.min(spread - 3 * sd, -7), hi = Math.max(spread + 3 * sd, 7);
    const x = (v) => padX + (v - lo) / (hi - lo) * (W - 2 * padX);
    const dens = (v) => Math.exp(-0.5 * ((v - spread) / sd) ** 2);
    const y = (d) => H - padB - d * (H - padB - top);
    const area = (a, b) => {
      let p = "M" + x(a).toFixed(1) + " " + y(0);
      for (let i = 0; i <= 80; i++) { const v = a + (b - a) * i / 80; p += " L" + x(v).toFixed(1) + " " + y(dens(v)).toFixed(1); }
      return p + " L" + x(b).toFixed(1) + " " + y(0) + " Z";
    };
    const step = hi - lo > 70 ? 14 : 7, ticks = [];
    for (let v = Math.ceil(lo / step) * step; v <= hi; v += step) ticks.push(v);
    return '<div class="chart-box"><svg viewBox="0 0 ' + W + " " + H + '" role="img" aria-label="Range of likely final margins">' +
      ticks.map((v) => '<line class="grid" x1="' + x(v) + '" x2="' + x(v) + '" y1="' + top + '" y2="' + (H - padB) + '"/><text class="tick" x="' + x(v) + '" y="' + (H - padB + 16) + '">' +
        (v === 0 ? "0" : (v > 0 ? esc(homeName) + " +" + v : esc(awayName) + " +" + -v)) + "</text>").join("") +
      (lo < 0 ? '<path class="prior" d="' + area(lo, Math.min(0, hi)) + '"/>' : "") + (hi > 0 ? '<path class="post" d="' + area(Math.max(0, lo), hi) + '"/>' : "") +
      '<line class="axis" x1="' + padX + '" x2="' + (W - padX) + '" y1="' + (H - padB) + '" y2="' + (H - padB) + '"/>' +
      '<line class="mark-post" x1="' + x(spread) + '" x2="' + x(spread) + '" y1="' + top + '" y2="' + (H - padB) + '"/>' +
      '<line class="mark-prior" x1="' + x(0) + '" x2="' + x(0) + '" y1="' + top + '" y2="' + (H - padB) + '"/></svg></div>';
  }

  const UNIT_ROWS = [["ypp", "d_ypp", "Yards per play", n2], ["success", "d_success", "Success rate", pc], ["explosive", "d_explosive", "Explosive play rate", pc],
    ["rush_ypc", "d_rush_ypc", "Yards per rush", n2], ["rush_success", "d_rush_success", "Rush success rate", pc],
    ["pass_ypa", "d_pass_ypa", "Yards per dropback", n2], ["pass_success", "d_pass_success", "Pass success rate", pc],
    ["third_conv", "d_third_conv", "3rd-down conversion", pc], ["sack_rate", "d_sack_rate", "Sack rate", (x) => pc(x, 1)],
    ["rz_td", "d_rz_td", "Red-zone TD rate", pc], ["ppd", "d_ppd", "Points per drive", n2], ["to_drive", "d_to_drive", "Turnovers per drive", (x) => pc(x, 1)]];

  function unitTable(offT, defT, so, sd, L) {
    const tag = (rk) => (rk ? '<span class="rk">' + ordinal(rk) + "</span>" : "");
    return '<div class="table-box"><table><thead><tr><th class="l">' + esc(offT.short) + " with the ball</th><th>" + esc(offT.short) + " offense</th><th>" +
      esc(defT.short) + " defense allows</th><th>" + LG.short + " average</th></tr></thead><tbody>" +
      UNIT_ROWS.map(([o, d, label, f]) => "<tr><td class='l'>" + label + "</td><td>" + f(so[o]) + tag(so[o + "_rk"]) + "</td><td>" + f(sd[d]) + tag(sd[d + "_rk"]) +
        "</td><td>" + f((L[o] || {}).mean) + "</td></tr>").join("") + "</tbody></table></div>";
  }

  /* Plain-language edges for one side of the ball. o = how good the offense is at something,
     d = how much the defense gives it up (both z-scores vs. the league, oriented so positive
     helps the offense). The sentence names whichever side actually drives the edge. */
  function edges(offT, defT, so, sd, L) {
    const z = (k, v) => (v == null || !L[k] || !L[k].sd ? 0 : (v - L[k].mean) / L[k].sd);
    const O = esc(offT.short), Df = esc(defT.short);
    const V = (one, many) => (LG.nfl ? many : one);
    const items = [
      { o: z("rush_success", so.rush_success), d: z("d_rush_success", sd.d_rush_success),
        good: () => "Run game: " + O + " " + V("stays", "stay") + " on schedule on " + pc(so.rush_success) + " of runs (" + ordinal(so.rush_success_rk) + ", " + n1(so.rush_ypc) + " a carry) and " + Df + " " + V("allows", "allow") + " " + pc(sd.d_rush_success) + " (" + ordinal(sd.d_rush_success_rk) + ").",
        defStrong: () => Df + " " + V("stuffs", "stuff") + " the run: opponents succeed on " + pc(sd.d_rush_success) + " of runs (" + ordinal(sd.d_rush_success_rk) + "), " + n1(sd.d_rush_ypc) + " a carry.",
        offWeak: () => poss(O) + " run game has struggled: " + pc(so.rush_success) + " success (" + ordinal(so.rush_success_rk) + "), " + n1(so.rush_ypc) + " a carry." },
      { o: z("pass_ypa", so.pass_ypa), d: z("d_pass_ypa", sd.d_pass_ypa),
        good: () => "Passing game: " + O + " " + V("averages", "average") + " " + n1(so.pass_ypa) + " yards per dropback (" + ordinal(so.pass_ypa_rk) + ") and " + Df + " " + V("allows", "allow") + " " + n1(sd.d_pass_ypa) + " (" + ordinal(sd.d_pass_ypa_rk) + ").",
        defStrong: () => poss(Df) + " pass defense allows just " + n1(sd.d_pass_ypa) + " yards per dropback (" + ordinal(sd.d_pass_ypa_rk) + ").",
        offWeak: () => poss(O) + " passing game has sputtered: " + n1(so.pass_ypa) + " yards per dropback (" + ordinal(so.pass_ypa_rk) + ")." },
      { o: z("explosive", so.explosive), d: z("d_explosive", sd.d_explosive),
        good: () => "Big plays: " + pc(so.explosive) + " of " + poss(O) + " snaps go for 12+ on the ground or 16+ through the air (" + ordinal(so.explosive_rk) + "); " + Df + " " + V("allows", "allow") + " " + pc(sd.d_explosive) + ".",
        defStrong: () => Df + " " + V("rarely gives up", "rarely give up") + " big plays (" + pc(sd.d_explosive) + " of snaps, " + ordinal(sd.d_explosive_rk) + ").",
        offWeak: () => O + " " + V("doesn't", "don't") + " generate many big plays (" + pc(so.explosive) + " of snaps, " + ordinal(so.explosive_rk) + ")." },
      { o: z("third_conv", so.third_conv), d: z("d_third_conv", sd.d_third_conv),
        good: () => "Third downs: " + O + " " + V("converts", "convert") + " " + pc(so.third_conv) + " (" + ordinal(so.third_conv_rk) + ") and " + Df + " " + V("allows", "allow") + " " + pc(sd.d_third_conv) + " (" + ordinal(sd.d_third_conv_rk) + ").",
        defStrong: () => Df + " " + V("gets", "get") + " off the field on third down: opponents convert " + pc(sd.d_third_conv) + " (" + ordinal(sd.d_third_conv_rk) + ").",
        offWeak: () => O + " " + V("has struggled", "have struggled") + " on third down: " + pc(so.third_conv) + " conversions (" + ordinal(so.third_conv_rk) + ")." },
      { o: -z("sack_rate", so.sack_rate), d: -z("d_sack_rate", sd.d_sack_rate),
        good: () => "Protection: " + O + " " + V("gives up", "give up") + " a sack on just " + pc(so.sack_rate, 1) + " of dropbacks (" + ordinal(so.sack_rate_rk) + ") and " + poss(Df) + " pass rush is quiet (" + pc(sd.d_sack_rate, 1) + ", " + ordinal(sd.d_sack_rate_rk) + ").",
        defStrong: () => "Pass rush: " + Df + " " + V("sacks", "sack") + " the quarterback on " + pc(sd.d_sack_rate, 1) + " of dropbacks (" + ordinal(sd.d_sack_rate_rk) + ").",
        offWeak: () => poss(O) + " line has leaked sacks: " + pc(so.sack_rate, 1) + " of dropbacks (" + ordinal(so.sack_rate_rk) + ")." },
      { o: -z("to_drive", so.to_drive), d: -z("d_to_drive", sd.d_to_drive),
        good: () => "Ball security: " + O + " " + V("turns", "turn") + " it over on " + pc(so.to_drive, 1) + " of drives (" + ordinal(so.to_drive_rk) + ") and " + Df + " " + V("forces", "force") + " few (" + pc(sd.d_to_drive, 1) + ", " + ordinal(sd.d_to_drive_rk) + ").",
        defStrong: () => "Takeaways: " + Df + " " + V("forces", "force") + " a turnover on " + pc(sd.d_to_drive, 1) + " of drives (" + ordinal(sd.d_to_drive_rk) + ").",
        offWeak: () => O + " " + V("has been", "have been") + " loose with the ball: a turnover on " + pc(so.to_drive, 1) + " of drives (" + ordinal(so.to_drive_rk) + ")." },
      { o: z("rz_td", so.rz_td), d: z("d_rz_td", sd.d_rz_td),
        good: () => "Red zone: " + O + " " + V("scores", "score") + " touchdowns on " + pc(so.rz_td) + " of trips inside the 20 (" + ordinal(so.rz_td_rk) + ") and " + Df + " " + V("allows", "allow") + " " + pc(sd.d_rz_td) + " (" + ordinal(sd.d_rz_td_rk) + ").",
        defStrong: () => Df + " " + V("stiffens", "stiffen") + " in the red zone: touchdowns on " + pc(sd.d_rz_td) + " of opponents' trips (" + ordinal(sd.d_rz_td_rk) + ").",
        offWeak: () => O + " " + V("settles", "settle") + " for field goals: touchdowns on " + pc(so.rz_td) + " of red-zone trips (" + ordinal(so.rz_td_rk) + ")." },
    ];
    return rankEdges(items);
  }

  function rankEdges(items) {
    items.forEach((i) => (i.s = (i.o + i.d) / 2));
    const ok = items.filter((i) => isFinite(i.s)).sort((a, b) => b.s - a.s);
    return {
      pros: ok.filter((i) => i.s > 0.35 && i.o > 0 && i.d > -0.3).slice(0, 2).map((i) => i.good()),
      cons: ok.slice().reverse().filter((i) => i.s < -0.35).slice(0, 2).map((i) => (i.d <= i.o ? i.defStrong() : i.offWeak())),
    };
  }

  function tendencies(s, L) {
    const z = (k) => (s[k] == null || !L[k] ? 0 : (s[k] - L[k].mean) / L[k].sd);
    const out = [];
    if (z("pass_rate") > 1) out.push("Pass-first: throws on " + pc(s.pass_rate) + " of plays (" + pc(s.early_pass_rate) + " on early downs).");
    if (z("pass_rate") < -1) out.push("Run-first: runs on " + pc(1 - s.pass_rate) + " of plays.");
    if (z("plays_pg") > 1) out.push("Up-tempo: " + n1(s.plays_pg) + " offensive plays per game.");
    if (z("plays_pg") < -1) out.push("Slows the game down: " + n1(s.plays_pg) + " offensive plays per game.");
    if (z("fourth_go") > 1) out.push("Aggressive on fourth down: goes for it on " + pc(s.fourth_go) + " of 4th downs.");
    if (z("d_sack_rate") > 1) out.push("Gets after the quarterback: sacks on " + pc(s.d_sack_rate, 1) + " of opponents' dropbacks, consistent with frequent pressure or blitzing.");
    if (z("d_explosive") < -1) out.push("Keeps everything in front: allows few explosive plays (" + pc(s.d_explosive) + ").");
    if (z("d_to_drive") > 1) out.push("Opportunistic defense: a takeaway on " + pc(s.d_to_drive, 1) + " of drives.");
    return out;
  }

  /* ===================== Team page: unit balance against the conference ===================== */
  const UNITS = [
    ["off", "Run game", "rush_success", true, "Rush success rate"], ["off", "Pass game", "pass_success", true, "Pass success rate"],
    ["off", "Pass protection", "sack_rate", false, "Sacks taken per dropback"], ["off", "Big plays", "explosive", true, "Explosive play rate"],
    ["off", "Third down", "third_conv", true, "3rd-down conversion"], ["off", "Red zone", "rz_td", true, "Red-zone TD rate"], ["off", "Ball security", "to_drive", false, "Turnovers per drive"],
    ["def", "Run defense", "d_rush_success", false, "Rush success allowed"], ["def", "Pass defense", "d_pass_success", false, "Pass success allowed"],
    ["def", "Pass rush", "d_sack_rate", true, "Sack rate"], ["def", "Big-play prevention", "d_explosive", false, "Explosive plays allowed"],
    ["def", "Third-down defense", "d_third_conv", false, "3rd-down conversion allowed"], ["def", "Red-zone defense", "d_rz_td", false, "Red-zone TD rate allowed"], ["def", "Takeaways", "d_to_drive", true, "Takeaways per drive"],
  ];


  function teamPlayers(box, t) {
    const P = D.players; if (!P) return;
    const parts = ORDER.filter((k) => P.groups[k]).map((k) => [k, P.groups[k].filter((p) => p.team === t.abbr)]).filter(([, l]) => l.length);
    if (!parts.length) return;
    box.insertAdjacentHTML("beforeend", "<h2>Players</h2><p class='lede'>Individual ratings for " + esc(t.short) + " players on the current roster, by position group. Each group’s evidence label is on the <a href='#players'>Players</a> page.</p>" +
      parts.map(([k]) => "<h3>" + esc(metaOf(k).label) + ' <span class="note" style="font-weight:400">' + esc(metaOf(k).tier || "") + '</span></h3><div id="tp-' + k + '"></div>').join(""));
    parts.forEach(([k, l]) => table($("#tp-" + k), playerCols(k, false), l, "rank"));
  }

  let TREND;
  function loadTrend() { return TREND || (TREND = fetch("data/trend.json").then((r) => (r.ok ? r.json() : null)).catch(() => null)); }

  async function teamPage(main, id) {
    const t = teamById[id];
    if (!t) { main.innerHTML = '<p class="lede">That team isn’t in the current ratings. <a href="#rankings">Back to rankings</a></p>'; return; }
    const up = D.games.filter((g) => g.home === id || g.away === id);
    main.innerHTML = '<div><p class="note" style="margin:0"><a href="#rankings">← Teams</a></p><h1><span class="dot" style="background:#' + esc(t.color) + ';width:16px;height:16px"></span>' + esc(t.name) + '</h1><p class="lede">' +
      esc([t.conf, LG.nfl ? "" : t.div].filter(Boolean).join(" · ")) + " · " + t.w + "-" + t.l + "</p></div>" +
      '<dl class="kv"><div><dt>Rank</dt><dd>' + t.rank + "</dd></div><div><dt>Net</dt><dd class='" + cls(t.net) + "'>" + sgn(t.net) + "</dd></div><div><dt>Offense</dt><dd>" + f1(t.o) + '<span class="rk">' + t.o_rank +
      "</span></dd></div><div><dt>Defense</dt><dd>" + f1(t.d) + '<span class="rk">' + t.d_rank + "</span></dd></div></dl>" +
      '<div id="t-trend"></div>' +
      (up.length ? "<h2>Next up</h2><div class='grid'>" + up.map(gameCard).join("") + "</div>" : "") + '<div id="t-bal"><p class="lede">Loading unit profile…</p></div>';
    loadTrend().then((T) => { const el = $("#t-trend"); if (el && T && T.t[id]) el.innerHTML = "<h2>Rating by week</h2><p class='pbnote'>Net rating after each week of games (points per game against an average team, refit with only the games played by then).</p>" + window.SBN_trend(T, id, "points"); });
    const S = await loadStats();
    const box = $("#t-bal");
    if (!box) return;
    if (!S || !S.teams[id]) { box.innerHTML = ""; return; }
    const peers = D.teams.filter((x) => x.conf === t.conf && S.teams[x.id] && (S.teams[x.id].games || 0) > 0);
    if (peers.length < 3) { box.innerHTML = ""; return; }
    const rows = UNITS.map(([side, name, key, hi, label]) => {
      const sd = (S.league[key] || {}).sd, v = S.teams[id][key];
      if (!sd || v == null) return null;
      const vals = peers.map((x) => S.teams[x.id][key]).filter((x) => x != null);
      const avg = vals.reduce((a, b) => a + b, 0) / vals.length;
      const z = ((v - avg) / sd) * (hi ? 1 : -1);               // positive = better than the conference
      const rank = vals.filter((x) => (hi ? x > v : x < v)).length + 1;
      return { side, name, key, label, v, avg, z, rank, n: vals.length, nat: S.teams[id][key + "_rk"], pctVal: !["to_drive", "d_to_drive"].includes(key) };
    }).filter(Boolean);
    const fmt = (r, x) => (r.key.endsWith("to_drive") ? x.toFixed(2) : (x * 100).toFixed(1) + "%");
    const part = (side) => rows.filter((r) => r.side === side).sort((a, b) => a.z - b.z);
    const sentence = (side, word) => {
      const rs = part(side), w = rs.filter((r) => r.z <= -0.4).slice(0, 2), b = rs.slice().reverse().filter((r) => r.z >= 0.4).slice(0, 2);
      if (!w.length && !b.length) return "";
      return "<li><b>" + word + ":</b> " + (w.length ? "weakest " + w.map((r) => r.name.toLowerCase() + " (" + ordinal(r.rank) + " of " + r.n + " in the " + esc(t.conf) + ")").join(" and ") : "no clear weakness") +
        (b.length ? "; strongest " + b.map((r) => r.name.toLowerCase() + " (" + ordinal(r.rank) + ")").join(" and ") : "") + ".</li>";
    };
    const tbl = (side) => '<div class="table-box"><table class="findings"><thead><tr><th class="l">Unit</th><th class="l">Measure</th><th>' + esc(t.short) + "</th><th>" + esc(t.conf) + " avg</th><th>Conf. rank</th><th>National</th><th>vs. conf.</th></tr></thead><tbody>" +
      rows.filter((r) => r.side === side).map((r) => "<tr><td class='l'>" + esc(r.name) + "</td><td class='l'>" + esc(r.label) + "</td><td>" + fmt(r, r.v) + "</td><td>" + fmt(r, r.avg) + "</td><td>" + r.rank + " of " + r.n +
        "</td><td>" + (r.nat ? ordinal(r.nat) : "–") + "</td><td class='" + cls(r.z) + "'>" + sgn(r.z, 1) + " sd</td></tr>").join("") + "</tbody></table></div>";
    box.innerHTML = "<h2>Unit balance</h2><p class='lede'>Where " + esc(t.short) + " stands against " + esc(t.conf) + " competition, unit by unit. Gaps are in standard deviations of the national spread, so a unit " +
      "well below the conference is where development, scheme or recruiting pays off most.</p><ul>" + sentence("off", "Offense") + sentence("def", "Defense") + "</ul>" +
      "<h3>Offense</h3>" + tbl("off") + "<h3>Defense</h3>" + tbl("def") +
      "<p class='note'>Season averages from " + S.teams[id].games + " games, not adjusted for opponents. These are play-by-play unit results, not player ratings.</p>";
    teamPlayers(box, t);
    const R = await (fetch("data/roster.json").then((r) => (r.ok ? r.json() : null)).catch(() => null));
    const T = R && R.teams[id];
    if (!T) return;
    const gs = Object.keys(R.groups).filter((g) => T[g]);
    const meas = gs.filter((g) => T[g].z != null).sort((a, b) => T[a].z - T[b].z);
    const weak = meas.filter((g) => T[g].z <= -0.4).slice(0, 2), strong = meas.slice().reverse().filter((g) => T[g].z >= 0.4).slice(0, 2);
    const nm = (g) => R.groups[g].toLowerCase() + " (" + ordinal(T[g].conf_rank) + " of " + T[g].conf_n + " in the " + esc(t.conf) + ")";
    const leaving = LG.nfl ? [] : gs.filter((g) => T[g].n >= 3 && T[g].seniors / T[g].n >= 0.3).sort((a, b) => T[b].seniors / T[b].n - T[a].seniors / T[a].n).slice(0, 2);
    const rrows = gs.map((g) => { const x = T[g]; return "<tr><td class='l'>" + esc(R.groups[g]) + "</td><td>" + x.n + "</td>" + (LG.nfl ? "" : "<td>" + x.seniors + "</td>") + "<td>" + (x.wt || "–") + "</td><td class='l'>" +
      (x.metric != null ? esc(R.labels[g]) + ": <b>" + x.metric.toFixed(1) + "</b>" : "<span class='note'>no counting stats</span>") + "</td><td>" + (x.conf_rank ? x.conf_rank + " of " + x.conf_n : "–") + "</td><td class='" + cls(x.z) + "'>" + (x.z != null ? sgn(x.z, 1) + " sd" : "–") +
      "</td><td class='l'>" + (x.top || []).map((p) => esc(p.name) + " <span class='note'>" + esc(p.line) + "</span>").join("<br>") + "</td></tr>"; }).join("");
    box.insertAdjacentHTML("beforeend", "<h2>Position groups</h2><p class='lede'>" + (meas.length ? "Production by group against " + esc(t.conf) + " teams. " +
      (weak.length ? "Weakest: " + weak.map(nm).join(" and ") + ". " : "No clearly weak group. ") + (strong.length ? "Strongest: " + strong.map(nm).join(" and ") + ". " : "") : "") +
      (leaving.length ? "Most seniors (likely gone next year): " + leaving.map((g) => R.groups[g].toLowerCase() + " (" + T[g].seniors + " of " + T[g].n + ")").join(" and ") + "." : "") + "</p>" +
      '<div class="table-box"><table class="findings"><thead><tr><th class="l">Group</th><th>Players</th>' + (LG.nfl ? '' : '<th>Seniors</th>') + '<th>Avg lbs</th><th class="l">Production measure</th><th>Conf. rank</th><th>vs. conf.</th><th class="l">Top producers</th></tr></thead><tbody>' + rrows + "</tbody></table></div>" +
      "<p class='note'>Built from box scores, which count what players did but not how many snaps they played, so a group’s number reflects its best players’ output, not depth. Offensive linemen have no counting stats; their row shows size and experience only. The measures are not adjusted for opponents, and the defensive weightings (such as 3 for a sack) are judgment calls, not fitted to results, so treat the group ranks as a starting point for film study." + (LG.nfl ? "" : " Seniors include graduate students and ignore the transfer portal.") + "</p>");
  }


  /* ===================== Players (players/qb_build.py; NFL quarterbacks first) ===================== */
  const ORDER = ["QB", "RB", "WR", "TE", "OT", "IOL", "DL", "EDGE", "DT", "LB", "CB", "S", "DB", "K", "P"];
  const CLS = { FR: "Freshman", SO: "Sophomore", JR: "Junior", SR: "Senior", GR: "Graduate" };
  const TBL = { QB: "epa_db", WR: "epa_tgt", TE: "epa_tgt", RB: "epa_touch", K: "pts_oe", P: "epa_punt" };
  const teamByAbbr = (ab) => D.teams.find((t) => t.abbr === ab);
  const pTeam = (ab) => { const t = teamByAbbr(ab); return t ? teamLink(t.id) : esc(ab); };
  const r1 = (x) => (x == null ? "–" : (x > 0 ? "+" : x < 0 ? "−" : "") + Math.abs(x).toFixed(1));
  const dec = (v, d) => (v == null ? "–" : d === 3 ? (v > 0 ? "+" : v < 0 ? "−" : "") + Math.abs(v).toFixed(3) : d === 2 && false ? v : Number(v).toFixed(d));
  const metaOf = (pos) => D.players.meta[pos] || { label: pos, vol: "plays", cols: [] };
  const tblCol = (pos) => { const m = metaOf(pos); return m.cols.find((c) => c[0] === (TBL[pos] || "epa_play")) || m.cols[m.cols.length - 1]; };
  const gpLine = (p) => { const s = p.seasons[p.seasons.length - 1] || {}; return p.pos === "QB" && s.tg ? (s.gp || 0) + "/" + s.tg + " games" : Number(p.n).toLocaleString() + " " + metaOf(p.pos).vol; };
  function playerCols(pos, withTeam) {
    const tc = tblCol(pos);
    const cols = [
      { key: "rank", label: "Rk", asc: true },
      { key: "name", label: "Player", left: true, cls: "name", asc: true, val: (p) => p.name,
        html: (p) => '<a href="#player-' + esc(p.id) + '" style="color:inherit;text-decoration:none"><b>' + esc(p.name) + '</b></a><span class="sub" style="display:block">' + (p.cls ? "<b>" + esc(p.cls) + "</b> · " : "") + (withTeam ? pTeam(p.team) + " · " : "") + gpLine(p) + "</span>" },
      { key: "rating", label: "Rating", html: (p) => '<span class="' + cls(p.rating) + '"><b>' + r1(p.rating) + '</b></span><span class="rk" style="display:block;margin:0">±' + ((p.hi - p.lo) / 2).toFixed(1) + "</span>" },
      { key: "pct", label: "Pctl" },
    ];
    cols.push({ key: "pts", label: "Pts", html: (p) => '<span class="' + cls(p.pts) + '">' + r1(p.pts) + "</span>" });
    return cols;
  }
  const playerNote = (pos) => { const m = metaOf(pos); return "<p class='note'><b>" + esc(m.tier || "") + ".</b> " + esc(m.note || "") + "</p>" +
    "<p class='note'><b>Rating</b> (modeled): overall impact, the combined rushing, passing and receiving (or on-field) components, in expected points added per 100 plays above an average player at the position, adjusted for opponents and context, with older seasons counting for less (half-life 1.5 seasons) and then pulled toward average in proportion to how little evidence there is. The ± is the half-width of an approximate 80% range; for linemen and defenders it is rough and probably too narrow. <b>Pts</b> is the total expected points added so far this season (last season of data for linemen and defenders) above a position-average player, so volume counts there, while the rating is a rate. Blocking by backs, tight ends and receivers is not measured because the data does not say who blocked whom. The small figure under each name is observed. " + (LG.nfl ? "Line and defense ratings use who was on the field and run through " + (D.players.through_participation || "last") + " season data. " : "Class (FR, SO, JR, SR) comes from the current roster. ") + "The ratings are not used in the game predictions. Data: " + (LG.nfl ? "nflverse." : "ESPN play-by-play (sportsdataverse).") + "</p>"; };

  function players(main) {
    const P = D.players;
    if (!P) { main.innerHTML = '<div><h1>Players</h1><p class="lede">Player ratings will appear after the next daily update.</p></div>'; return; }
    const poss = ORDER.filter((k) => P.groups[k] && P.groups[k].length);
    let pos = poss.includes(recall("sbn-ppos")) ? recall("sbn-ppos") : "QB";
    main.innerHTML = '<div><h1>Players</h1><p class="lede">Position-by-position ratings with their uncertainty, for players on current rosters. Each position carries a label for how well its rating held up when tested on later seasons.</p></div>' +
      '<div class="field posel"><label for="pl-ps">Position</label><select id="pl-ps">' + poss.map((k) => '<option value="' + k + '">' + esc(metaOf(k).label) + "</option>").join("") + "</select></div>" +
      '<div class="seg" id="pl-pos">' + poss.map((k) => '<button type="button" data-v="' + k + '">' + esc(metaOf(k).label) + "</button>").join("") + "</div>" +
      '<div class="controls"><div class="field"><label for="pl-q">Search</label><input type="search" id="pl-q" placeholder="Player name"></div>' +
      '<div class="field"><label for="pl-t">Team</label><select id="pl-t"><option value="">All teams</option>' + teamOptions("") + "</select></div>" +
      "</div><div id='pl-tb'></div><div id='pl-nt'></div>";
    const draw = () => {
      store("sbn-ppos", pos); $("#pl-ps").value = pos;
      document.querySelectorAll("#pl-pos button").forEach((b) => b.classList.toggle("on", b.dataset.v === pos));
      const q = $("#pl-q").value.trim().toLowerCase(), t = $("#pl-t").value, tm = t && teamById[t];
      const rows = P.groups[pos].filter((p) => (!q || p.name.toLowerCase().includes(q)) && (!tm || p.team === tm.abbr));
      table($("#pl-tb"), playerCols(pos, true), rows, "rank");
      $("#pl-nt").innerHTML = playerNote(pos);
    };
    $("#pl-q").addEventListener("input", draw); $("#pl-t").addEventListener("change", draw);
    document.querySelectorAll("#pl-pos button").forEach((b) => b.addEventListener("click", () => { pos = b.dataset.v; draw(); }));
    $("#pl-ps").addEventListener("change", () => { pos = $("#pl-ps").value; draw(); });
    draw();
  }

  function playerPage(main, id) {
    const P = D.players, p = P && Object.values(P.groups).flat().find((x) => x.id === id);
    if (!p) { main.innerHTML = '<p class="lede">That player isn’t in the current ratings. <a href="#players">Back to players</a></p>'; return; }
    const t = teamByAbbr(p.team), m = metaOf(p.pos), n = P.groups[p.pos].length, qb = p.pos === "QB";
    const kv = (a, b) => "<div><dt>" + a + "</dt><dd style='font-size:1.05rem'>" + b + "</dd></div>";
    main.innerHTML = '<div><p class="note" style="margin:0"><a href="#players">← Players</a></p><h1>' + (((D.teams.find((x) => x.abbr === p.team) || {}).color) ? '<span class="dot" style="background:#' + D.teams.find((x) => x.abbr === p.team).color + ';width:16px;height:16px"></span>' : '') + esc(p.name) + '</h1><p class="lede">' + esc(m.label.replace(/s$/, "")) + (p.cls ? " · " + esc(CLS[p.cls] || p.cls) + " (" + esc(p.cls) + ")" : "") + (p.ht ? " · " + Math.floor(p.ht / 12) + "-" + Math.round(p.ht % 12) + ", " + Math.round(p.wt) + " lb" : "") + " · " + (t ? '<a href="#team-' + esc(t.id) + '">' + esc(t.name) + "</a>" : esc(p.team)) + "</p></div>" +
      '<dl class="kv"><div><dt>Rating</dt><dd class="' + cls(p.rating) + '">' + r1(p.rating) + '</dd></div><div><dt>Rank</dt><dd>' + p.rank + '<span class="rk">of ' + n + "</span></dd></div><div><dt>Percentile</dt><dd>" + p.pct + "</dd></div>" + kv("80% range", r1(p.lo) + " to " + r1(p.hi)) + "</dl>" +
      "<p class='lede'>Overall rating in expected points added per 100 plays above an average " + esc(m.label.toLowerCase().replace(/s$/, "")) + " (" + esc(m.tier || "") + "). " + (p.eff_n < 400 ? "The sample is limited, so the range is wide." : "") + "</p>" +
      "<h2>Rating profile</h2><p class='pbnote'>Percentile among current " + esc(m.label.toLowerCase()) + ". 50 is average. Components with little evidence are pulled toward 50.</p><div class='controls'><div class='field'><label for='pf-cmp'>Compare with</label><select id='pf-cmp'><option value=''>No one</option>" +
        P.groups[p.pos].filter((x) => x.id !== p.id).slice(0, 120).map((x) => "<option value='" + esc(x.id) + "'>" + esc(x.name) + " (" + esc(x.team || "") + ")</option>").join("") + "</select></div></div><div id='pf-bars'></div><p class='lede' id='pf-sum'></p>" +
      "<h2>What makes up the rating</h2><div class='table-box'><table class='cmpct'><thead><tr><th class='l'>Component</th><th>Rate</th><th>Plays</th><th>Pts</th></tr></thead><tbody>" +
      p.comps.map((c) => "<tr><td class='l'>" + esc(c.label) + "<span class='sub' style='display:block'>" + esc(c.tier || "") + "</span></td><td class='" + cls(c.rating) + "'><b>" + r1(c.rating) + "</b><span class='rk' style='display:block;margin:0'>" + r1(c.lo) + " to " + r1(c.hi) + "</span></td><td>" + Number(c.n).toLocaleString() + "<span class='rk' style='display:block;margin:0'>" + c.n_now + " this yr</span></td><td class='" + cls(c.pts) + "'>" + r1(c.pts) + "</td></tr>").join("") + "</tbody></table></div>" +
      "<p class='note'>Each component is rated per 100 plays of that kind against an average player at the position, shrunk toward average when the evidence is thin; the overall rating weights them by how often the player does each. A component with a ‘no persistent signal’ label stays near zero on purpose.</p>" +
      "<h2>Observed</h2><div class='table-box'><table class='cmpct'><thead><tr>" + m.cols.map((c) => "<th>" + esc(c[1]) + "</th>").join("") + "</tr></thead><tbody><tr>" + m.cols.map((c) => "<td>" + dec((p.obs || {})[c[0]], c[2]) + "</td>").join("") + "</tr></tbody></table></div>" +
      "<h2>Season by season (observed)</h2>" + window.SBN_seasonbars(p.seasons.map((x) => ({ label: String(x.s), v: x.epa, n: x.n }))) +
      '<div class="table-box"><table><thead><tr><th class="l">Season</th><th class="l">Team</th><th>' + (qb ? "Games" : esc(m.vol)) + "</th>" + (qb ? "<th>Dropbacks</th>" : "") + "<th>EPA/play</th></tr></thead><tbody>" +
      p.seasons.slice().reverse().map((s) => "<tr><td class='l'>" + s.s + "</td><td class='l'>" + pTeam(s.team) + "</td><td>" + (qb ? s.gp + "/" + s.tg : s.n) + "</td>" + (qb ? "<td>" + s.n + "</td>" : "") + "<td>" + dec(s.epa, 3) + "</td></tr>").join("") + "</tbody></table></div>" +
      "<p class='note'>" + (qb ? "Games counts games with at least 5 dropbacks out of the team’s games, regular season only; it includes benchings as well as injuries, and past games missed did not predict future games missed in our tests. " : "EPA/play is the raw result of plays involving this player" + (["OT", "IOL", "EDGE", "DT", "LB", "CB", "S"].includes(p.pos) ? " while he was on the field, so it includes his teammates’ and the opponent’s effects" : "") + ". ") + "</p>" + playerNote(p.pos);
    const grp = P.groups[p.pos];
    const prow = (q) => {
      const rows = [{ label: "Overall", note: "composite rating", a: p.pct, b: q ? q.pct : null }];
      p.comps.forEach((c) => {
        const pool = grp.map((x) => (x.comps.find((y) => y.label === c.label) || {}).rating);
        const qc = q && q.comps.find((y) => y.label === c.label);
        rows.push({ label: c.label, note: c.tier || "", a: window.SBN_pctile(pool, c.rating), b: qc ? window.SBN_pctile(pool, qc.rating) : null });
      });
      return rows;
    };
    const drawBars = () => {
      const q = $("#pf-cmp").value ? grp.find((x) => x.id === $("#pf-cmp").value) : null;
      $("#pf-bars").innerHTML = window.SBN_bars(prow(q), q ? [p.name, q.name] : null);
      $("#pf-sum").textContent = p.comps.length > 1 ? window.SBN_strengths(prow(null).slice(1)) : "";
    };
    $("#pf-cmp").addEventListener("change", drawBars); drawBars();
  }


  /* ===================== Situations and strategy (football/situations.py) ===================== */
  let SIT = null;
  const loadSit = () => (SIT = SIT || fetch("data/situations.json").then((r) => (r.ok ? r.json() : null)).catch(() => null));

  function situationSection(A, H, away, home, S, spread, sd, game) {
    if (!S || !S.teams[away] || !S.teams[home]) return "";
    const ta = S.teams[away], th = S.teams[home], L = S.league, lab = Object.fromEntries(S.situations);
    const keys = S.situations.map((x) => x[0]);
    const li = (x) => "<li>" + x + "</li>";
    // Where does each side's offense have the edge? Own success plus what the other defense allows, against the league
    const edgeRows = (O, o, D, d) => keys.filter((k) => !["chase", "protect"].includes(k) && o[k] && d[k] && L[k]).map((k) => {
      const lg = L[k].succ, own = o[k].succ, allow = d[k].d_succ;
      return { k, n: o[k].n, pass: o[k].pass, own, allow, lg, edge: ((own - lg) + (allow - lg)) * 100 };
    });
    const read = (O, o, D, d) => {
      const rows = edgeRows(O, o, D, d).filter((r) => r.n >= 12);
      const best = rows.slice().sort((a, b) => b.edge - a.edge).filter((r) => r.edge >= 3).slice(0, 3);
      const worst = rows.slice().sort((a, b) => a.edge - b.edge).filter((r) => r.edge <= -3).slice(0, 2);
      const line = (r) => "<b>" + esc(lab[r.k]) + "</b>: " + esc(O.short) + " succeeds on " + pc(r.own) + " of plays (league " + pc(r.lg) + "), and " + esc(D.short) + " allows " + pc(r.allow) + "; passes " + pc(r.pass) + " of the time.";
      const out = { best: best.map(line), worst: worst.map(line), extra: [] };
      // Habits when the game script changes
      const lc = L.chase.pass, lp = L.protect.pass;
      if (o.chase && o.chase.n >= 20 && Math.abs(o.chase.pass - lc) >= 0.05) out.extra.push("Trailing by 9+ in the second half, " + esc(O.short) + " passes " + pc(o.chase.pass) + " of the time (league " + pc(lc) + ").");
      if (o.protect && o.protect.n >= 20 && Math.abs(o.protect.pass - lp) >= 0.05) out.extra.push("Leading by 9+ in the second half, it passes " + pc(o.protect.pass) + " (league " + pc(lp) + "), " + (o.protect.pass > lp ? "so the clock is less of a priority than usual." : "so it leans on the run to burn clock."));
      const rz = o.rz, gl = o.gl;
      if (rz && rz.n >= 20 && Math.abs(rz.pass - L.rz.pass) >= 0.06) out.extra.push("In the red zone it " + (rz.pass > L.rz.pass ? "throws more" : "runs more") + " than most: " + pc(rz.pass) + " passes (league " + pc(L.rz.pass) + ").");
      if (gl && gl.n >= 12 && Math.abs(gl.pass - L.gl.pass) >= 0.08) out.extra.push("Inside the 5 it passes " + pc(gl.pass) + " of the time (league " + pc(L.gl.pass) + ").");
      const ex = (k) => (o[k] && d[k] ? (o[k].expl + d[k].d_expl) / 2 : null);
      const e1 = ex("d1");
      if (e1 != null && e1 - L.d1.expl >= 0.02) out.extra.push("Explosive plays are likely on 1st down: " + esc(O.short) + " hits them on " + pc(o.d1.expl) + " and " + esc(D.short) + " allows " + pc(d.d1.d_expl) + " (league " + pc(L.d1.expl) + ").");
      return out;
    };
    const rA = read(A, ta, H, th), rH = read(H, th, A, ta);
    const card = (T, r) => '<div class="card"><h3>' + esc(T.short) + " on offense</h3>" +
      (r.best.length ? "<p><b>Best spots to attack</b></p><ul>" + r.best.map(li).join("") + "</ul>" : "<p>No situation clearly favors it yet.</p>") +
      (r.worst.length ? "<p><b>Spots to avoid or scheme around</b></p><ul>" + r.worst.map(li).join("") + "</ul>" : "") +
      (r.extra.length ? "<p><b>Habits</b></p><ul>" + r.extra.map(li).join("") + "</ul>" : "") + "</div>";
    // Full table for one offense against the other defense
    const tbl = (O, o, D, d) => '<div class="table-box"><table><thead><tr><th class="l">Situation</th><th>Plays</th><th>Pass</th><th>Success</th><th>' + esc(D.short) + " allows</th><th>Edge</th></tr></thead><tbody>" +
      edgeRows(O, o, D, d).map((r) => "<tr><td class='l'>" + esc(lab[r.k]) + "</td><td>" + Math.round(r.n) + "</td><td>" + pc(r.pass) + "</td><td>" + pc(r.own) + '<span class="rk">' + sgn((r.own - r.lg) * 100, 0) + "</span></td><td>" +
        pc(r.allow) + '<span class="rk">' + sgn((r.allow - r.lg) * 100, 0) + "</span></td><td class='" + cls(r.edge) + "'>" + sgn(r.edge, 0) + "</td></tr>").join("") + "</tbody></table></div>";
    // Game script: who is likely to be chasing at the start of the 4th quarter
    const frac = 0.75, mean = spread * frac, sdt = sd * Math.sqrt(frac);
    const script = (side) => { const m = side * mean; return [normCdf((-8.5 - m) / sdt), normCdf((8.5 - m) / sdt) - normCdf((-8.5 - m) / sdt), 1 - normCdf((8.5 - m) / sdt)]; };
    const sa = script(-1), sh = script(1);
    const scriptTbl = '<div class="table-box"><table><thead><tr><th class="l">At the start of the 4th quarter…</th><th>' + esc(A.short) + "</th><th>" + esc(H.short) + "</th></tr></thead><tbody>" +
      ["Trailing by 9+", "Within one score (8 or less)", "Leading by 9+"].map((t, i) => "<tr><td class='l'>" + t + "</td><td>" + pct(sa[i]) + "</td><td>" + pct(sh[i]) + "</td></tr>").join("") + "</tbody></table></div>";
    // Fourth down
    const f4 = (T, t) => S.fourth.map(([k]) => { const v = t.fourth && t.fourth[k]; return v ? pc(v.go) + '<span class="rk">' + sgn((v.go - S.league_fourth[k].go) * 100, 0) + "</span>" : "–"; });
    const fa = f4(A, ta), fh = f4(H, th);
    const f4tbl = '<div class="table-box"><table><thead><tr><th class="l">Go-for-it rate on 4th down</th><th>' + esc(A.short) + "</th><th>" + esc(H.short) + "</th><th>League</th></tr></thead><tbody>" +
      S.fourth.map(([k, name], i) => "<tr><td class='l'>" + esc(name) + "</td><td>" + fa[i] + "</td><td>" + fh[i] + "</td><td>" + pc(S.league_fourth[k].go) + "</td></tr>").join("") + "</tbody></table></div>";
    const aggressive = [[A, ta], [H, th]].map(([T, t]) => { const v = t.fourth && t.fourth.short; const lgv = S.league_fourth.short.go;
      return v && v.n >= 6 && Math.abs(v.go - lgv) >= 0.08 ? esc(T.short) + (v.go > lgv ? " is aggressive" : " is conservative") + " on 4th & short: it goes for it " + pc(v.go) + " of the time (league " + pc(lgv) + ")." : null; }).filter(Boolean);
    // Play-call tendencies by down: one comparison table for both teams (run/pass by field position and yards to go)
    const tendBlock = () => {
      if (!S.tend || !ta.tend || !th.tend) return "";
      const LT = S.league_tend;
      const chip = (v, l) => { const d = (v.pass - l.pass) * 100; return v.n >= 15 && Math.abs(d) >= 5 ? ' <span class="' + (d > 0 ? "up" : "dn") + '">' + sgn(d, 0) + "</span>" : ""; };
      const cell = (v, l) => v ? "<b>" + pc(v.pass) + "</b>" + chip(v, l) + "<small>n=" + v.n + "</small>" : "–";
      const succ = (v) => v ? pc(v.succ) : "–";
      const short = (n) => n.replace(/^1st down, /, "").replace(/^2nd & /, "").replace(/^3rd & /, "");
      const rows = (title, keys, pre) => '<tr class="grp"><td colspan="6">' + title + "</td></tr>" + keys.map((k) => { const nm = Object.fromEntries(S.tend)[k]; const a = ta.tend[k], h = th.tend[k], l = LT[k]; if (!l || !a || !h) return "";
        return "<tr><td class='l'>" + esc(pre + short(nm)) + "</td><td class='sep'>" + cell(a, l) + "</td><td>" + cell(h, l) + "</td><td class='sep'>" + pc(l.pass) + "</td><td class='sep'>" + succ(a) + "</td><td>" + succ(h) + "</td></tr>"; }).join("");
      const head = '<thead><tr><th class="l" rowspan="2">Situation</th><th colspan="2" class="sep">Pass rate</th><th class="sep" rowspan="2">League</th><th colspan="2" class="sep">Success</th></tr><tr><th class="sep">' + esc(A.short) + "</th><th>" + esc(H.short) + '</th><th class="sep">' + esc(A.short) + "</th><th>" + esc(H.short) + "</th></tr></thead>";
      const tendTbl = '<div class="table-box"><table class="cmp">' + head + "<tbody>" +
        rows("1st down, by field position", ["t1a", "t1b", "t1c", "t1d", "t1e"], "") + rows("2nd down, by yards to go", ["t2s", "t2m", "t2l"], "") + rows("3rd down, by yards to go", ["t3a", "t3b", "t3c", "t3d", "t3e"], "") + "</tbody></table></div>";
      const notes = [[A, ta], [H, th]].map(([T, t]) => {
        const out = [], x = t.tend;
        const chk = (k, txt) => { const v = x[k]; if (v && LT[k] && v.n >= 15 && Math.abs(v.pass - LT[k].pass) >= 0.08) out.push(txt(v, LT[k])); };
        chk("t1a", (v, l) => "Backed up inside its own 10 on 1st down it " + (v.pass > l.pass ? "throws more" : "runs more") + " than most: " + pc(v.pass) + " passes (league " + pc(l.pass) + ").");
        chk("t1c", (v, l) => "On 1st down near midfield it passes " + pc(v.pass) + " (league " + pc(l.pass) + ").");
        chk("t3a", (v, l) => "On 3rd & 1 it passes " + pc(v.pass) + " of the time (league " + pc(l.pass) + ").");
        chk("t3b", (v, l) => "On 3rd & 2–3 it passes " + pc(v.pass) + " (league " + pc(l.pass) + ").");
        chk("t3d", (v, l) => "On 3rd & 7–10 it passes " + pc(v.pass) + " (league " + pc(l.pass) + ").");
        return out.length ? '<div class="card"><h3>' + esc(T.short) + "</h3><ul>" + out.map(li).join("") + "</ul></div>" : "";
      }).join("");
      // 4th down: what each team does, by distance and zone, as a go / punt / kick bar
      const zn = { own: "Own side of midfield", mid: "Midfield to opp. 36", fg: "Opp. 35 or closer" };
      const bar = (v) => v ? '<div class="split" title="Go ' + pc(v.go) + " · Punt " + pc(v.punt) + " · Kick " + pc(v.fg) + '"><i class="go" style="width:' + v.go * 100 + '%"></i><i class="pu" style="width:' + v.punt * 100 + '%"></i><i class="fg" style="width:' + v.fg * 100 + '%"></i></div><small>go ' + pc(v.go) + " · punt " + pc(v.punt) + " · kick " + pc(v.fg) + " · " + Math.round(v.n) + "</small>" : "–";
      const f4rows = S.fourth_t.map(([b, bn]) => '<tr class="grp"><td colspan="4">' + esc(bn) + "</td></tr>" + S.zones.map(([z]) => { const a = ta.tend.fourth[b + z], h = th.tend.fourth[b + z], l = S.league_f4[b + z];
        return (a && a.n >= 3) || (h && h.n >= 3) ? "<tr><td class='l'>" + zn[z] + "</td><td class='sep'>" + bar(a && a.n >= 3 ? a : null) + "</td><td>" + bar(h && h.n >= 3 ? h : null) + "</td><td class='sep'>" + (l ? pc(l.go) : "–") + "</td></tr>" : ""; }).join("")).join("");
      const f4tbl2 = '<div class="table-box"><table class="cmp"><thead><tr><th class="l">Situation</th><th class="sep">' + esc(A.short) + "</th><th>" + esc(H.short) + '</th><th class="sep">League<br>go rate</th></tr></thead><tbody>' + f4rows + "</tbody></table></div>" +
        '<p class="split-key"><span><i style="background:var(--accent)"></i>Go for it</span><span><i style="background:var(--muted);opacity:.55"></i>Punt</span><span><i style="background:var(--fg);opacity:.35"></i>Field goal</span><span>Last number = tries (weighted)</span></p>';
      // Direction (only where ESPN's play text has it; nearly all NFL, few college plays)
      const pick = (b, names) => names.map(([k, nm]) => nm + " <b>" + pc(b[k]) + "</b>").join(" · ");
      const dirCard = (T, t) => { const a = t.tend.dir && t.tend.dir.all, sh = t.tend.dir && t.tend.dir.short; if (!a) return ""; const ps = [];
        if (a.run_n >= 25) ps.push("<li><b>Runs</b> (" + a.run_n + " labelled): " + pick(a, [["r_left", "left"], ["r_middle", "middle"], ["r_right", "right"]]) + "<br><span class='note'>By gap: " + pick(a, [["g_end", "outside"], ["g_tackle", "tackle"], ["g_guard", "guard"], ["g_middle", "middle"]]) + "</span></li>");
        if (sh && sh.run_n >= 15) ps.push("<li><b>Short-yardage runs</b> (3 or fewer to go, " + sh.run_n + "): " + pick(sh, [["r_left", "left"], ["r_middle", "middle"], ["r_right", "right"]]) + "</li>");
        if (a.pass_n >= 25) ps.push("<li><b>Passes</b> (" + a.pass_n + " labelled): " + pick(a, [["p_left", "left"], ["p_middle", "middle"], ["p_right", "right"]]) + (a.d_short != null ? "<br><span class='note'>Depth: short " + pc(a.d_short) + ", deep " + pc(a.d_deep) + "</span>" : "") + "</li>");
        return ps.length ? '<div class="card"><h3>' + esc(T.short) + "</h3><ul>" + ps.join("") + "</ul></div>" : ""; };
      const dirs = dirCard(A, ta) + dirCard(H, th);
      return "<h3>Play-call tendencies by down</h3><p class='note'>Pass rate = share of run and pass plays that were passes (sacks count as passes). Success = gaining 50% of the yards to go on 1st down, 70% on 2nd, all of it on 3rd. Rates are pulled toward the league average when a team has few plays in a spot; the green/orange chip shows the gap to the league (points) once there are 15+ plays.</p>" +
        (notes ? '<div class="grid">' + notes + "</div>" : "") + tendTbl +
        "<h3>Fourth-down choices</h3>" + f4tbl2 +
        (dirs ? "<h3>Direction and depth</h3><div class='grid'>" + dirs + "</div><p class='note'>ESPN labels run direction and pass side/depth in its play text mostly for NFL games; most college plays carry none, so these are shares of the plays that were labelled. Formations, personnel, play-action and coverage are not available.</p>" :
          "<p class='note'>Run direction and pass depth are not shown: ESPN’s play text doesn’t include them for enough of this league’s plays. Formations and personnel aren’t available either.</p>");
    };
    const wx = game && (game.indoor != null || game.temp != null) ? '<p class="note">' + (game.indoor ? "Indoor game. " : "") + (game.temp != null ? "Forecast: " + Math.round(game.temp) + "°F" + (game.sky ? ", " + esc(String(game.sky).toLowerCase()) : "") + (game.gust ? ", gusts to " + Math.round(game.gust) + " mph" : "") + ". " : "") +
      (!game.indoor && game.gust >= 20 ? "<b>Wind watch:</b> in past games, gusts like this have trimmed scoring by about " + (game.gust >= 30 ? "2 to 3" : "1 to 2") + " total points. " : "") +
      "Weather is not in the prediction: tested on past games, temperature and rain add nothing, and wind is real but worth only 1 to 2 points against a total that misses by 14 or more. The ratings already account for who wins in the cold.</p>" : "";
    return '<section class="prose" style="max-width:none"><h2>Situations and strategy</h2>' +
      "<p class='note'>How each team plays by down and distance and by score, from play-by-play. Small samples are pulled toward the league average (and last season counts at partial weight), so a gap only shows when the evidence is real. ESPN’s play-by-play doesn’t record formations, play-action, blitzes or coverage, so none of those are claimed here; sacks are the only pressure signal.</p>" + wx +
      "<h3>Likely game script</h3>" + scriptTbl +
      "<h3>Where each offense can attack</h3><p class='note'>Edge = how far the team’s own success rate and the opposing defense’s success rate allowed sit above the league in that situation, added together (percentage points).</p>" +
      '<div class="grid">' + card(A, rA) + card(H, rH) + "</div>" +
      tendBlock() + "<h3>Fourth-down aggressiveness</h3>" + f4tbl + (aggressive.length ? "<ul>" + aggressive.map(li).join("") + "</ul>" : "") +
      '<details class="more"><summary>Full situation tables: ' + esc(A.short) + " offense vs. " + esc(H.short) + ' defense</summary><div class="inner">' + tbl(A, ta, H, th) + "</div></details>" +
      '<details class="more"><summary>Full situation tables: ' + esc(H.short) + " offense vs. " + esc(A.short) + ' defense</summary><div class="inner">' + tbl(H, th, A, ta) + "</div></details></section>";
  }

  async function matchupPage(main, away, home, neutral, game) {
    const A = teamById[away], H = teamById[home];
    if (!A || !H) { main.innerHTML = '<p class="lede">That matchup isn’t available. <a href="#games">Back to games</a></p>'; return; }
    const p = predict(home, away, neutral);
    const m = D.meta.model, idx = {};
    m.ids.forEach((id, i) => (idx[id] = i));
    const hi = idx[home], ai = idx[away], hf = neutral ? 0 : 1, sd = D.meta.sd;
    const spread = p.home_score - p.away_score, fav = spread >= 0 ? H : A, favWin = spread >= 0 ? p.home_win : 1 - p.home_win;
    const when = game && game.start ? new Date(game.start) : null;
    const whenTxt = when && !isNaN(when) ? when.toLocaleString(undefined, { weekday: "long", month: "long", day: "numeric", hour: "numeric", minute: "2-digit" }) : "";
    const lo80 = spread - 1.2816 * sd, hi80 = spread + 1.2816 * sd;
    const rng = (v) => (v >= 0 ? esc(H.short) + " by " + Math.abs(v).toFixed(0) : esc(A.short) + " by " + Math.abs(v).toFixed(0));
    const row = (label, a, b, f, ra, rb) => { const tag = (r) => (r ? '<span class="rk">' + ordinal(r) + "</span>" : ""); const w = ra && rb ? (ra < rb ? 0 : rb < ra ? 1 : -1) : -1;
      return "<tr><td class='l'>" + label + "</td><td" + (w === 0 ? " class='lead'" : "") + ">" + f(a) + tag(ra) + "</td><td" + (w === 1 ? " class='lead'" : "") + ">" + f(b) + tag(rb) + "</td></tr>"; };
    main.innerHTML = '<div><p class="note" style="margin:0"><a href="#games">← Games</a></p><h1>' + esc(A.short) + (neutral ? " vs. " : " at ") + esc(H.short) + "</h1>" +
      '<p class="lede">' + esc(whenTxt) + (neutral ? " · neutral site" : "") + (game && game.note ? " · " + esc(game.note) : "") + "</p></div>" +
      '<section class="belief"><h2>Prediction</h2><dl class="kv"><div><dt>' + esc(A.short) + "</dt><dd>" + f1(p.away_score) + "</dd></div><div><dt>" + esc(H.short) + "</dt><dd>" + f1(p.home_score) +
      "</dd></div><div><dt>Spread</dt><dd>" + esc(fav.abbr || fav.short) + " −" + Math.abs(spread).toFixed(1) + "</dd></div><div><dt>Win chance</dt><dd>" + esc(fav.abbr || fav.short) + " " + pct(favWin) + "</dd></div></dl>" +
      '<p class="lede">The model expects ' + esc(fav.short) + " to win by about " + Math.abs(spread).toFixed(1) + ". Football margins are noisy: games miss the projection by about " + Math.round(sd) +
      " points on average, so eight times out of ten the final margin should land between " + rng(lo80) + " and " + rng(hi80) + ". The shaded areas are each team's win chance.</p>" +
      marginChart(spread, sd, H.short, A.short) +
      '<p class="legend"><span class="key prior"></span>' + esc(A.short) + " wins " + pct(1 - p.home_win) + ' <span class="key post"></span>' + esc(H.short) + " wins " + pct(p.home_win) + "</p>" +
      '<details class="how"><summary>How the prediction is built</summary><div class="table-box"><table><tbody>' +
      "<tr><td class='l'>" + esc(H.short) + ": average score " + D.meta.mu + " + its offense " + sgn(m.O[hi]) + " + " + esc(A.short) + "’s defense " + sgn(m.D[ai]) + (hf ? " + half of home field " + sgn(D.meta.hfa / 2) : "") + "</td><td>" + p.home_score.toFixed(1) + "</td></tr>" +
      "<tr><td class='l'>" + esc(A.short) + ": average score " + D.meta.mu + " + its offense " + sgn(m.O[ai]) + " + " + esc(H.short) + "’s defense " + sgn(m.D[hi]) + (hf ? " − half of home field " + sgn(D.meta.hfa / 2) : "") + "</td><td>" + p.away_score.toFixed(1) + "</td></tr>" +
      "</tbody></table></div></details></section>" +
      "<h2>Team comparison</h2><div class='table-box'><table><thead><tr><th class='l'></th><th>" + esc(A.short) + "</th><th>" + esc(H.short) + "</th></tr></thead><tbody>" +
      row("Record", A.w + "-" + A.l, H.w + "-" + H.l, (x) => x) + row("Net rating (rank)", A.net, H.net, (x) => sgn(x), A.rank, H.rank) +
      row("Offense, points vs. average defense", A.o, H.o, f1, A.o_rank, H.o_rank) + row("Defense, points allowed vs. average offense", A.d, H.d, f1, A.d_rank, H.d_rank) +
      row("Preseason rating", A.pre, H.pre, (x) => (x == null ? "–" : sgn(x))) + "</tbody></table></div><div id='m-stats'><p class='lede'>Loading season stats…</p></div>";

    const S = await loadStats();
    const box = $("#m-stats");
    if (!box) return;
    if (!S || !S.teams[away] || !S.teams[home]) { box.innerHTML = '<p class="lede">Season stat profiles aren’t available for this matchup yet.</p>'; return; }
    const L = S.league, sa = S.teams[away], sh = S.teams[home];
    const eA = edges(A, H, sa, sh, L), eH = edges(H, A, sh, sa, L), tA = tendencies(sa, L), tH = tendencies(sh, L);
    const sideCard = (T, e) => '<div class="card"><h3>' + esc(T.short) + " on offense</h3>" +
      (e.pros.length ? "<p><b>Where it can attack</b></p><ul>" + e.pros.map((x) => "<li>" + x + "</li>").join("") + "</ul>" : "") +
      (e.cons.length ? "<p><b>What could slow it down</b></p><ul>" + e.cons.map((x) => "<li>" + x + "</li>").join("") + "</ul>" : "") +
      (e.pros.length + e.cons.length ? "" : "<p>No clear edges either way.</p>") + "</div>";
    const tendCard = (T, t) => '<div class="card"><h3>' + esc(T.short) + "</h3>" + (t.length ? "<ul>" + t.map((x) => "<li>" + x + "</li>").join("") + "</ul>" : "<p>No strong tendencies stand out.</p>") + "</div>";
    box.innerHTML = "<h2>When " + esc(A.short) + (LG.nfl ? " have" : " has") + " the ball</h2>" + unitTable(A, H, sa, sh, L) +
      "<h2>When " + esc(H.short) + (LG.nfl ? " have" : " has") + " the ball</h2>" + unitTable(H, A, sh, sa, L) +
      "<h2>Scouting report</h2><p class='note'>Season averages from " + sa.games + " and " + sh.games + " games, not adjusted for opponents. A play is a success if it gains half the needed yards on 1st down, 70% on 2nd, or all of them on 3rd or 4th.</p>" +
      '<div class="grid">' + sideCard(A, eA) + sideCard(H, eH) + "</div>" +
      "<h3>Likely tendencies</h3><p class='note'>Inferred from the stats, not observed.</p><div class='grid'>" + tendCard(A, tA) + tendCard(H, tH) + "</div>" +
      '<div id="m-sit"></div>';
    loadSit().then((SS) => { const el = $("#m-sit"); if (el && SS) { try { el.innerHTML = situationSection(A, H, away, home, SS, spread, sd, game); } catch (e) { console.error(e); } } });
  }

  async function gamePage(main, id) {
    const g = D.games.find((x) => x.id === id);
    if (!g) { main.innerHTML = '<p class="lede">That game isn’t on the schedule anymore. It may have been played already. <a href="#games">Back to games</a></p>'; return; }
    return matchupPage(main, g.away, g.home, !!g.neutral, g);
  }

  const cap$ = (x) => (x == null ? "–" : (x < 0 ? "−$" : "$") + Math.abs(x).toFixed(1) + "M");
  function value(main) {
    const V = D.value;
    if (!V) { main.innerHTML = '<h1>Contract value</h1><p class="lede">Contract data will appear after the next daily update.</p>'; return; }
    const POSL = V.labels, strong = (r) => /Strongest|Good/.test(r.tier);
    const all = V.players.slice();
    const st = { view: recall("sbn-nvview") || "league", team: "", pos: "QB", ev: "all" };
    main.innerHTML = "<h1>Contract value</h1><p class='lede'>What each player adds this season, and what he costs against the salary cap. <b>Production</b> is our shrunk player rating times his snaps so far, in points of expected points added (EPA) above a replacement-level player at his position, put on a 17-game pace. " +
      "Replacement level is what players paid near the league minimum have actually produced at that position. A point of EPA costs about <b>" + cap$(V.per_pt) + "</b> on today’s market: teams’ cap spending above the minimum on rated players divided by the points above replacement it buys. " +
      "<b>Surplus</b> is production at that price minus his cap number above the minimum. Positive means the team gets more than it pays for; a player below replacement level counts as zero.</p>" +
      '<div class="seg" id="n-seg">' + [["league", "Full league"], ["team", "By team"], ["pos", "By position"], ["best", "Best & worst values"]].map(([k, l]) => '<button type="button" data-v="' + k + '">' + l + "</button>").join("") + "</div>" +
      '<p class="note"><b>Read with care.</b> Evidence for individual ratings varies a lot by position: quarterbacks, receivers, running backs and tight ends have good evidence; offensive line, defense and special teams are weak or noisy, so their values move a lot and deserve skepticism. Each row carries its position’s evidence level. The price per point is our own estimate, not a market rate, so read surplus as a ranking more than a price tag. Only players we rate and have a contract for are included (' + all.length + "), so team payrolls here are the cap numbers of those players, not the whole team. Cap numbers include prorated bonuses and are for " + V.season + ". Rookie-scale deals are cheap by design and rank high. Contract data: " + esc(V.source) + ".</p>" +
      '<div class="controls"><label>Evidence <select id="n-ev"><option value="all">All positions</option><option value="strong">Strong or good evidence only</option></select></label></div><div id="n-body"></div>';
    const pool = () => all.filter((r) => st.ev === "all" || strong(r));
    const tierTag = (r) => '<span class="note">' + esc((r.tier || "").replace(" evidence", "")) + "</span>";
    const cols = (hide) => [
      { key: "name", label: "Player", left: true, cls: "name", html: (r) => (r.pos === "K" || r.pos === "P" ? esc(r.name) : '<a href="#player-' + esc(r.id) + '" style="color:inherit">' + esc(r.name) + "</a>"), asc: true },
      { key: "team", label: "Team", left: true, cls: "name", html: (r) => teamLink(r.team), val: (r) => (teamById[r.team] || {}).short, asc: true },
      { key: "pos", label: "Pos", left: true, asc: true, html: (r) => esc(r.pos) },
      { key: "cap", label: "Cap number", html: (r) => cap$(r.cap) },
      { key: "thru", label: "Contract thru", html: (r) => r.thru },
      { key: "pace", label: "Points added (17-game pace)", html: (r) => '<span class="' + cls(r.pace) + '">' + sgn(r.pace) + "</span>" },
      { key: "surplus", label: "Surplus value", html: (r) => '<b class="' + cls(r.surplus) + '">' + sgn(r.surplus) + "M</b>" },
      { key: "tier", label: "Evidence", left: true, asc: true, html: tierTag },
    ].filter((c) => !hide || !hide.includes(c.key));
    const agg = (list) => {
      const pay = list.reduce((a, r) => a + r.cap, 0), pace = list.reduce((a, r) => a + r.pace, 0), sur = list.reduce((a, r) => a + r.surplus, 0), pp = list.reduce((a, r) => a + Math.max(r.pace, 0), 0);
      return { n: list.length, pay, pace, sur, per: pp > 0 ? list.reduce((a, r) => a + Math.max(r.cap - V.min_cap, 0), 0) / pp : null };
    };
    const kv = (a) => '<dl class="kv"><div><dt>Cap numbers</dt><dd>' + cap$(a.pay) + "</dd></div><div><dt>Points added (pace)</dt><dd>" + f1(a.pace) + '</dd></div><div><dt>Cost per point</dt><dd>' + cap$(a.per) + '</dd></div><div><dt>Net surplus</dt><dd class="' + cls(a.sur) + '">' + sgn(a.sur) + "M</dd></div></dl>";
    function draw() {
      const body = $("#n-body"), P = pool();
      document.querySelectorAll("#n-seg button").forEach((b) => b.classList.toggle("on", b.dataset.v === st.view));
      if (st.view === "league") {
        body.innerHTML = '<p><input id="n-q" type="search" placeholder="Player or team" aria-label="Search players"></p>' + kv(agg(P)) + '<div id="n-t"></div>';
        const dp = () => { const q = $("#n-q").value.trim().toLowerCase(); table($("#n-t"), cols(), P.filter((r) => !q || (r.name + " " + ((teamById[r.team] || {}).name || "")).toLowerCase().includes(q)), "surplus"); };
        $("#n-q").addEventListener("input", dp); dp();
      } else if (st.view === "team") {
        const ts = D.teams.slice().sort((a, b) => (a.short || a.name).localeCompare(b.short || b.name)); if (!st.team) st.team = ts[0].id;
        body.innerHTML = '<div class="controls"><label>Team <select id="n-tm">' + teamOptions(st.team) + '</select></label></div><div id="n-ts"></div><div id="n-t"></div><h2>All teams</h2><p class="note">Cap numbers of the rated players against the points they add.</p><div id="n-all"></div>';
        const dt = () => { const list = P.filter((r) => r.team === st.team); $("#n-ts").innerHTML = kv(agg(list)); table($("#n-t"), cols(["team"]), list, "pace"); };
        $("#n-tm").addEventListener("change", (e) => { st.team = e.target.value; dt(); }); dt();
        const tv = V.teams.map((t) => { const a = agg(P.filter((r) => r.team === t.id)); return { id: t.id, ...a }; });
        table($("#n-all"), [
          { key: "team", label: "Team", left: true, cls: "name", html: (r) => teamLink(r.id), val: (r) => (teamById[r.id] || {}).short, asc: true },
          { key: "n", label: "Players", html: (r) => r.n },
          { key: "pay", label: "Cap numbers", html: (r) => cap$(r.pay) },
          { key: "pace", label: "Points added (pace)", html: (r) => f1(r.pace) },
          { key: "per", label: "Cost per point", asc: true, html: (r) => cap$(r.per) },
          { key: "sur", label: "Net surplus", html: (r) => '<span class="' + cls(r.sur) + '">' + sgn(r.sur) + "M</span>" },
        ], tv, "sur");
      } else if (st.view === "pos") {
        const keys = Object.keys(POSL).filter((k) => P.some((r) => r.pos === k));
        if (!keys.includes(st.pos)) st.pos = keys[0];
        const groups = keys.map((k) => ({ k, tier: V.tiers[k], ...agg(P.filter((r) => r.pos === k)) }));
        body.innerHTML = '<p class="note">“Cost per point” inside a position shows how pricey that position is: a quarterback point and a guard point are not priced alike in the real market, which is why quarterbacks show large surpluses when they are good and paid below their production.</p><div id="n-pg"></div><div class="controls"><label>Position <select id="n-pp">' + keys.map((k) => '<option value="' + k + '"' + (k === st.pos ? " selected" : "") + ">" + esc(POSL[k]) + "</option>").join("") + '</select></label></div><div id="n-t"></div>';
        table($("#n-pg"), [
          { key: "k", label: "Position", left: true, cls: "name", html: (r) => esc(POSL[r.k]), asc: true },
          { key: "n", label: "Players", html: (r) => r.n },
          { key: "pay", label: "Cap numbers", html: (r) => cap$(r.pay) },
          { key: "pace", label: "Points added (pace)", html: (r) => f1(r.pace) },
          { key: "per", label: "Cost per point", asc: true, html: (r) => cap$(r.per) },
          { key: "sur", label: "Net surplus", html: (r) => '<span class="' + cls(r.sur) + '">' + sgn(r.sur) + "M</span>" },
          { key: "tier", label: "Evidence", left: true, asc: true, html: (r) => '<span class="note">' + esc((r.tier || "").replace(" evidence", "")) + "</span>" },
        ], groups, "pay");
        const dp = () => { st.pos = $("#n-pp").value; table($("#n-t"), cols(["pos"]), P.filter((r) => r.pos === st.pos), "surplus"); };
        $("#n-pp").addEventListener("change", dp); dp();
      } else {
        body.innerHTML = '<div class="controls"><label>Cap number at least <select id="n-ms"><option value="0">Any</option><option value="5">$5M</option><option value="15">$15M</option><option value="30">$30M</option></select></label></div><h2>Best values</h2><p class="note">The 15 players giving their teams the most beyond their pay.</p><div id="n-b"></div><h2>Most overpaid</h2><p class="note">The 15 whose cap number most exceeds what they add. Players who have missed time can appear here.</p><div id="n-w"></div>';
        const dbw = () => {
          const lim = +$("#n-ms").value, pl = P.filter((r) => r.cap >= lim);
          table($("#n-b"), cols(), pl.slice().sort((a, b) => b.surplus - a.surplus).slice(0, 15), "surplus");
          table($("#n-w"), cols().map((c) => (c.key === "surplus" ? { ...c, asc: true } : c)), pl.slice().sort((a, b) => a.surplus - b.surplus).slice(0, 15), "surplus");
        };
        $("#n-ms").addEventListener("change", dbw); dbw();
      }
    }
    $("#n-ev").addEventListener("change", (e) => { st.ev = e.target.value; draw(); });
    document.querySelectorAll("#n-seg button").forEach((b) => b.addEventListener("click", () => { st.view = b.dataset.v; store("sbn-nvview", st.view); draw(); }));
    draw();
  }

  function record(main) { return window.SBN_record(main, teamById); }
  function spending(main) { return window.SBN_spending(main, teamById, { divisions: true }); }

  function route() {
    let h = location.hash.slice(1) || "home";
    if (h === "draft" || (h === "value" && !LG.nfl) || (!LG.nfl && (h === "players" || h.startsWith("player-")))) h = "home";
    const view = h.startsWith("team-") ? "rankings" : h.startsWith("player-") ? "players" : (h.startsWith("game-") || h.startsWith("vs-")) ? "games" : VIEWS.includes(h) ? h : "home";
    document.querySelectorAll(".tabs a").forEach((a) => {
      if (a.getAttribute("href") === "#" + view) a.setAttribute("aria-current", "page");
      else a.removeAttribute("aria-current");
    });
    const act = document.querySelector('.tabs a[aria-current="page"]');
    if (act && act.scrollIntoView) act.scrollIntoView({ inline: "center", block: "nearest" });
    if (h.startsWith("team-")) teamPage($("#main"), h.slice(5));
    else if (h.startsWith("player-")) playerPage($("#main"), h.slice(7));
    else if (h.startsWith("game-")) gamePage($("#main"), h.slice(5));
    else if (h.startsWith("vs-")) { const [a, b, n] = h.slice(3).split("-"); matchupPage($("#main"), a, b, n === "n", null); }
    else ({ home, rankings, games, matchup, playoff, players, record, spending, value, method })[view]($("#main"));
    window.scrollTo(0, 0);
  }

  load().catch((e) => {
    $("#main").innerHTML = '<p class="lede">The ratings files didn’t load (' + esc(e.message) + "). The first football update may not have run yet.</p>";
  });
})();
