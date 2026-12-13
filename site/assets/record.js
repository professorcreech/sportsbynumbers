/* Record tab, shared by all four sports: how the day-of predictions have done (tools/ledger.py -> data/record.json). */
(function () {
  const esc = (s) => String(s == null ? "" : s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
  const sgn = (x, d = 1) => (x == null ? "–" : (x > 0 ? "+" : x < 0 ? "−" : "") + Math.abs(x).toFixed(d));
  const cls = (x) => (x > 0.05 ? "pos" : x < -0.05 ? "neg" : "");
  const pc = (x, d = 0) => (x == null ? "–" : (x * 100).toFixed(d) + "%");
  const dateStr = (s) => { const d = new Date(s); return isNaN(d) ? "" : d.toLocaleDateString(undefined, { month: "short", day: "numeric" }); };

  /* Method-tab text, shared by every sport. */
  window.SBN_recordMethod = function () {
    return "<h2>Track record</h2><p>Every morning the update saves the prediction for each game starting in the next 36 hours and refreshes it until the game starts, so the number kept is the last one made before the game, with injuries and rest applied. When the final score arrives the game is graded. “Picks right” counts the side given more than 50%. The Brier score is the average of (stated chance − what happened)², where what happened is 1 for a home win and 0 for a loss; 0 is perfect and 0.25 is what always saying 50% earns. The calibration table groups games by the model’s confidence and checks whether that share of them came true. Days before the ledger existed were rebuilt from the site’s published history, using only what was published before each game.</p>" +
      "<p><b>Team gaps.</b> A team’s average result minus its prediction is pulled toward zero by an amount set by how much real team-to-team spread the data show beyond luck (empirical Bayes). Where none shows, the page says so rather than ranking noise. In past seasons’ replays (each day refit on only the games before it) a team’s gap persisted within a season but not from one season to the next, so it is read as a team improving or declining during the year or luck, not a lasting knack.</p>";
  };

  window.SBN_record = async function (main, teamById) {
    main.innerHTML = '<p class="lede">Loading the track record…</p>';
    const R = await fetch("data/record.json").then((r) => (r.ok ? r.json() : null)).catch(() => null);
    if (!R) { main.innerHTML = "<h1>Track record</h1><p class='lede'>No graded predictions yet. They appear after the first saved games are played.</p>"; return; }
    const name = (id) => (teamById[id] ? teamById[id].short || teamById[id].name : id);
    const tms = Object.entries(R.teams).map(([id, t]) => ({ id, ...t })).filter((t) => teamById[t.id]);
    const min = R.n >= 400 ? 5 : 3;
    const tbl = (rows) => '<div class="table-box"><table class="findings"><thead><tr><th class="l">Team</th><th>Games</th><th>Picks right</th><th>Avg. result vs. prediction</th><th>Swing</th><th>vs. top-' + R.big_top + " teams</th></tr></thead><tbody>" +
      rows.map((t) => "<tr><td class='l'><a href='#team-" + esc(t.id) + "'>" + esc(name(t.id)) + "</a></td><td>" + t.n + "</td><td>" + t.hit + "/" + t.n + "</td><td class='" + cls(t.res) + "'>" + sgn(t.res) +
        (t.se != null ? " <span class='note'>±" + t.se.toFixed(1) + "</span>" : "") + "</td><td>" + (t.sd != null ? t.sd.toFixed(1) : "–") + "</td><td>" + (t.big_n ? sgn(t.big_res) + " <span class='note'>(" + t.big_n + ")</span>" : "–") + "</td></tr>").join("") + "</tbody></table></div>";
    const SORTS = {
      beat: ["Beat the prediction most", (a, b) => b.res - a.res, () => true],
      short: ["Fell short of the prediction most", (a, b) => a.res - b.res, () => true],
      swing: ["Most inconsistent (biggest swings)", (a, b) => (b.sd || 0) - (a.sd || 0), (t) => t.sd != null],
      steady: ["Most consistent", (a, b) => (a.sd || 99) - (b.sd || 99), (t) => t.sd != null],
      big: ["Best against top teams", (a, b) => (b.big_res ?? -99) - (a.big_res ?? -99), (t) => t.big_n >= 2],
      bigw: ["Worst against top teams", (a, b) => (a.big_res ?? 99) - (b.big_res ?? 99), (t) => t.big_n >= 2],
    };

    const pr = R.persist;
    const persistTxt = pr ? " In last season’s and this season’s full replays, a team’s gap versus prediction in one half of a season correlated " + pr.within.toFixed(2) + " with the other half, but only " + sgn(pr.across, 2).replace("+", "") +
      " from one season to the next (" + pr.teams + " teams). So a gap is mostly a team improving or declining during the year, or luck, not a lasting knack for beating predictions." : "";
    const real = R.team_tau > 0;
    const teamsHtml = "<h2>Teams: do some beat their predictions?</h2><p class='lede'>" + (real ?
      "“Avg. result vs. prediction” is how many points better (+) or worse (−) a team has finished than the model expected, pulled toward zero in proportion to how little of it can be told apart from luck (the real spread between teams is about " + R.team_tau.toFixed(1) + " points; a single team’s average is uncertain by far more with this few games)." :
      "So far no team’s gap versus its prediction can be told apart from luck: with this few games per team, the differences between teams are what chance alone would produce. Rankings of ‘over-’ and ‘under-performers’ would only list noise, so none are shown.") + persistTxt + "</p>" +
      (real ? '<p><label>Show: <select id="rec-sort">' + Object.entries(SORTS).map(([k, v]) => '<option value="' + k + '">' + v[0] + "</option>").join("") + '</select></label></p><div id="rec-teams"></div>' : "");
    const pickRate = R.hit / R.n, S = R.season;
    const seasonHtml = S && S.replay_n > 0 ? "<h2>Whole season so far</h2><dl class='kv'><div><dt>Picks right</dt><dd>" + S.hit + "/" + S.n + '<span class="rk">' + pc(S.hit / S.n, 1) + "</span></dd></div>" +
      "<div><dt>Avg. miss</dt><dd>" + S.mae.toFixed(1) + '<span class="rk">points</span></dd></div><div><dt>Brier score</dt><dd>' + S.brier.toFixed(3) + '<span class="rk">coin flip ' + R.brier_coin.toFixed(2) + "</span></dd></div></dl>" +
      "<p class='note'>All " + S.n + " games since " + dateStr(S.first) + ". " + S.live_n + " were saved before the game started (the record below). The other " + S.replay_n + " were played before the daily saving began; for those, the model was refit using only the games played before each one, so none saw its own result, but injuries and rest are not reflected because they were not saved for past days.</p>" : "";
    main.innerHTML = "<h1>Track record</h1><p class='lede'>Every prediction below is saved before the game starts and graded once the final score is in, so this is the model’s real record, not a re-fit after the fact. " +
      esc(R.name) + " since " + dateStr(R.first) + ": " + R.n + " games graded so far.</p>" + seasonHtml + (seasonHtml ? "<h2>Saved before kickoff</h2>" : "") +
      '<dl class="kv"><div><dt>Picks right</dt><dd>' + R.hit + "/" + R.n + '<span class="rk">' + pc(pickRate, 1) + "</span></dd></div>" +
      "<div><dt>Favorites ≥70%</dt><dd>" + R.fav_hit + "/" + R.fav_n + '<span class="rk">' + (R.fav_n ? pc(R.fav_hit / R.fav_n, 0) : "–") + "</span></dd></div>" +
      "<div><dt>Avg. miss</dt><dd>" + R.mae.toFixed(1) + '<span class="rk">points</span></dd></div>' +
      "<div><dt>Brier score</dt><dd>" + R.brier.toFixed(3) + '<span class="rk">coin flip ' + R.brier_coin.toFixed(2) + "</span></dd></div></dl>" +
      "<p class='note'>A tie counts as a miss, since the pick did not win. Brier score is the average squared gap between the stated chance and what happened (0 is perfect, 0.25 is always saying 50%). The home team won " + pc(R.home_rate) + " of these games, so that is what blind “pick the home team” would score.</p>" +
      "<h2>Do the percentages mean what they say?</h2><div class='table-box'><table class='findings'><thead><tr><th class='l'>Model’s confidence in its pick</th><th>Games</th><th>Said</th><th>Happened</th></tr></thead><tbody>" +
      R.bins.map((b) => "<tr><td class='l'>" + Math.round(b.lo * 100) + "–" + (b.hi >= 1 ? "100" : Math.round(b.hi * 100)) + "%</td><td>" + b.n + "</td><td>" + pc(b.pred) + "</td><td>" + pc(b.hit) + "</td></tr>").join("") + "</tbody></table></div>" +
      "<p class='note'>If the model is honest, the last two columns match. Small groups wander: with 30 games, 10 points either way is ordinary luck.</p>" +
      "<h2>By week</h2><div class='table-box'><table class='findings'><thead><tr><th class='l'>Week of</th><th>Games</th><th>Right</th><th>%</th></tr></thead><tbody>" +
      R.weekly.slice().reverse().map((w) => "<tr><td class='l'>" + dateStr(w.week + "T12:00") + "</td><td>" + w.n + "</td><td>" + w.hit + "</td><td>" + pc(w.hit / w.n) + "</td></tr>").join("") + "</tbody></table></div>" +
      teamsHtml +
      "<h2>Latest results</h2><div class='table-box'><table class='findings'><thead><tr><th class='l'>Game</th><th>Chance (home)</th><th>Predicted margin</th><th>Actual</th><th></th></tr></thead><tbody>" +
      R.recent.map((g) => "<tr><td class='l'>" + dateStr(g.start) + " · " + esc(g.away) + (g.neutral ? " vs " : " @ ") + esc(g.home) + "</td><td>" + pc(g.p) + "</td><td>" + sgn(g.pred) + "</td><td>" + sgn(g.actual, 0) + "</td><td class='" + (g.hit ? "pos" : "neg") + "'>" + (g.hit ? "✓" : "✗") + "</td></tr>").join("") + "</tbody></table></div>" +
      "<p class='note'>Margins are home team minus visitor. Predictions before " + dateStr(R.first) + " were not saved.</p>";
    const show = () => {
      const [, cmp, ok] = SORTS[$("#rec-sort").value];
      const rows = tms.filter((t) => t.n >= min && ok(t)).sort(cmp).slice(0, 25);
      $("#rec-teams").innerHTML = rows.length ? tbl(rows) : "<p class='note'>Not enough games yet for this view.</p>";
    };
    const $ = (s) => main.querySelector(s);
    if (real) { $("#rec-sort").addEventListener("change", show); show(); }
  };
})();
