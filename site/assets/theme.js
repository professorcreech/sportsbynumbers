/* Light by default; a header button switches to dark and remembers the choice on this device. */
(function () {
  var KEY = "sbn-theme", root = document.documentElement, t = "light";
  try { t = localStorage.getItem(KEY) || "light"; } catch (e) {}
  root.setAttribute("data-theme", t);
  document.addEventListener("DOMContentLoaded", function () {
    var b = document.createElement("button");
    b.type = "button"; b.className = "themebtn";
    function paint() { var d = root.getAttribute("data-theme") === "dark"; b.textContent = d ? "☀" : "☾"; b.setAttribute("aria-label", d ? "Switch to light mode" : "Switch to dark mode"); b.title = b.getAttribute("aria-label"); }
    b.addEventListener("click", function () {
      var n = root.getAttribute("data-theme") === "dark" ? "light" : "dark";
      root.setAttribute("data-theme", n); try { localStorage.setItem(KEY, n); } catch (e) {} paint();
    });
    paint();
    var sh = document.createElement("button");
    sh.type = "button"; sh.className = "themebtn"; sh.textContent = "⤴"; sh.setAttribute("aria-label", "Share this page"); sh.title = "Share this page";
    sh.addEventListener("click", function () {
      var u = location.href, t = document.title;
      if (navigator.share) { navigator.share({ title: t, url: u }).catch(function () {}); return; }
      var done = function (m) { sh.textContent = m; setTimeout(function () { sh.textContent = "⤴"; }, 1600); };
      if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(u).then(function () { done("✓"); }, function () { done("!"); });
      else done("!");
    });
    var n = document.querySelector(".sportnav");
    if (n && n.parentNode) { n.parentNode.insertBefore(b, n.nextSibling); n.parentNode.insertBefore(sh, b.nextSibling); } else document.body.insertBefore(b, document.body.firstChild);
  });
})();
