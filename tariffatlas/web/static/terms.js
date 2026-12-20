"use strict";
// The yearly tariff game on the terms-of-trade page. When a punishment slider or a partner's cell changes, the page
// asks /api/terms-of-trade/game for the game with every field of the form as it stands, and writes the answer in:
// the threshold, the table, the verdict and the chart, whose lines move from the old figures to the new ones. All
// figures and words come from the server (terms_pages.py), so the page as first drawn and the page after a change
// are worked out by the same code. Without this script the Calculate button gives the same page.
(function () {
  const game = document.getElementById("game"), form = document.getElementById("terms-form");
  if (!game || !form) return;
  const results = document.getElementById("game-results"), problem = document.getElementById("game-problem");
  const rows = document.getElementById("partner-rows"), add = document.getElementById("add-partner");
  const MAX_ROWS = 8, FOREVER = 11, DURATION = 250;
  const still = window.matchMedia("(prefers-reduced-motion: reduce)");
  let pending = null, asked = 0, frame = 0;

  function parse(points) {
    return points.trim().split(/\s+/).map(function (p) { return p.split(",").map(Number); });
  }

  function text(points) {
    return points.map(function (p) { return p[0].toFixed(1) + "," + p[1].toFixed(1); }).join(" ");
  }

  // Moves a line from the points it shows to the new ones, eased; at once under reduced motion.
  function morph(line, target) {
    const from = parse(line.getAttribute("points")), to = parse(target);
    if (still.matches || from.length !== to.length) { line.setAttribute("points", target); return; }
    const start = performance.now();
    function step(now) {
      const t = Math.min(1, (now - start) / DURATION), e = 1 - Math.pow(1 - t, 3);
      if (t >= 1) { line.setAttribute("points", target); return; }      // ends on the server's own figures
      line.setAttribute("points", text(from.map(function (p, i) {
        return [p[0] + (to[i][0] - p[0]) * e, p[1] + (to[i][1] - p[1]) * e];
      })));
      line.dataset.frame = requestAnimationFrame(step);
    }
    cancelAnimationFrame(Number(line.dataset.frame || 0));
    line.dataset.frame = requestAnimationFrame(step);
  }

  function place(dot, at) {
    dot.setAttribute("cx", at[0]);
    dot.setAttribute("cy", at[1]);
  }

  function fill(view) {
    document.getElementById("game-you").textContent = view.you;
    document.getElementById("game-you-rate").textContent = view.you_rate;
    document.getElementById("game-verdict").textContent = view.verdict;
    document.getElementById("multiple-out").textContent = view.multiple + ": " + view.punishment + " on your goods";
    document.getElementById("years-out").textContent = view.length;
    document.getElementById("game-scaled").textContent =
      view.scaled ? "these do not add up to 100%, so each is scaled by their sum" : "";
    const body = document.getElementById("game-table");
    body.replaceChildren.apply(body, view.table.map(function (cells) {
      const tr = document.createElement("tr");
      cells.forEach(function (value, i) {
        const cell = document.createElement(i ? "td" : "th");
        if (i) cell.className = "num";
        cell.textContent = value;
        tr.append(cell);
      });
      return tr;
    }));
    morph(document.getElementById("line-you"), view.points.you);
    morph(document.getElementById("line-partner"), view.points.partner);
    place(document.getElementById("dot-you"), view.marker.you);
    place(document.getElementById("dot-partner"), view.marker.partner);
  }

  function ask() {
    frame = 0;
    const query = new URLSearchParams(new FormData(form)).toString(), mine = ++asked;
    if (pending) pending.abort();
    pending = new AbortController();
    results.classList.add("is-stale");
    fetch(game.dataset.api + "?" + query, { signal: pending.signal }).then(function (r) {
      return r.json().then(function (body) { return { ok: r.ok, body: body }; });
    }).then(function (answer) {
      if (mine !== asked) return;                        // a later change has asked again
      results.classList.remove("is-stale");
      if (!answer.ok) {
        problem.textContent = answer.body.problem;
        problem.hidden = false;
        return;
      }
      problem.hidden = true;
      fill(answer.body);
      history.replaceState(null, "", location.pathname + "?" + query);
      game.dataset.updates = String(Number(game.dataset.updates || 0) + 1);
    }).catch(function (error) {
      if (error.name !== "AbortError") {
        results.classList.remove("is-stale");
        problem.textContent = "The game could not be worked out again (" + error.message + "). Press Calculate.";
        problem.hidden = false;
      }
    });
  }

  function later() {
    if (!frame) frame = requestAnimationFrame(ask);       // at most one question a frame while a slider moves
  }

  // Shows the slider's value at once, before the answer arrives.
  game.addEventListener("input", function (event) {
    const field = event.target;
    if (field.name === "punish_years") {
      const n = Number(field.value);
      document.getElementById("years-out").textContent = n === FOREVER ? "for ever" : n === 1 ? "1 year" : n + " years";
    }
    later();
  });

  function buttons() {
    const all = rows.querySelectorAll("tr");
    rows.querySelectorAll(".remove-partner").forEach(function (b) { b.hidden = all.length < 2; });
    add.hidden = all.length >= MAX_ROWS;
  }

  rows.addEventListener("click", function (event) {
    if (!event.target.classList.contains("remove-partner")) return;
    event.target.closest("tr").remove();
    buttons();
    later();
  });

  add.addEventListener("click", function () {
    const row = rows.querySelector("tr:last-child").cloneNode(true);
    row.classList.add("blank-row");
    row.querySelectorAll("input").forEach(function (input) { input.value = ""; });
    rows.append(row);
    buttons();
    row.querySelector("input").focus();
  });

  buttons();
})();
