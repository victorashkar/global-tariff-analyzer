"use strict";
// The scenario page. Without this script the panel is a plain form (rows in the address, Add a row and Remove
// links) and the guide a list of three steps. With it: rows are added and removed in place, the dashboard is
// redrawn from /api/scenario as rows change (the server computes every figure and writes every amount; the script
// only places them), the address follows the rows, the table sorts by a click on its heading, and the guide walks
// through its three steps on a first visit and stays closed once closed (localStorage), with a button to reopen it.
// Bars grow and shrink by the stylesheet's transitions, which are 0s under prefers-reduced-motion.
(function () {
  const form = document.getElementById("scenario-form");
  if (!form) return;
  const rowsBox = document.getElementById("scenario-rows");
  const template = document.getElementById("row-template");
  const GUIDE_KEY = "scenario-guide";
  let pending = null, asked = 0;

  // -- rows -------------------------------------------------------------------------------------------------------
  function renumber() {
    rowsBox.querySelectorAll("[data-row]").forEach(function (row, i) {
      row.querySelector("[data-number]").textContent = String(i + 1);
      const remove = row.querySelector("[data-remove]");
      remove.textContent = "Remove row " + (i + 1);
    });
  }

  function asButton(link) {
    // A Remove link of the page without the script becomes a button that removes its row in place.
    if (link.tagName !== "A") return link;
    const button = document.createElement("button");
    button.type = "button";
    button.className = link.className;
    button.dataset.remove = "";
    link.replaceWith(button);
    return button;
  }

  function prepare(row) {
    asButton(row.querySelector("[data-remove]")).hidden = false;
    livePlaceholder(row);
  }

  function livePlaceholder(row) {
    const option = row.querySelector('[data-field="country"]').selectedOptions[0];
    const duty = row.querySelector('[data-field="duty"]');
    if (!option || !option.value) { duty.placeholder = "blank: the live duty"; return; }
    duty.placeholder = "live: " + option.dataset.live + (option.dataset.kind === "total" ? "% in all" : " points");
  }

  function addRow() {
    const row = template.content.firstElementChild.cloneNode(true);
    rowsBox.appendChild(row);
    prepare(row);
    row.classList.add("is-new");
    renumber();
    row.querySelector('[data-field="country"]').focus();
    return row;
  }

  function removeRow(row) {
    const next = row.nextElementSibling || row.previousElementSibling;
    row.remove();
    if (!rowsBox.querySelector("[data-row]")) addRow();
    renumber();
    const focusTo = (next && next.isConnected ? next : rowsBox.querySelector("[data-row]"));
    focusTo.querySelector('[data-field="country"]').focus();
    refresh();
  }

  // -- the address and the dashboard -----------------------------------------------------------------------------
  function query() {
    const params = new URLSearchParams();
    rowsBox.querySelectorAll("[data-row]").forEach(function (row) {
      const value = function (name) { return row.querySelector('[data-field="' + name + '"]').value.trim(); };
      if (!value("country") && !value("duty")) return;
      ["country", "group", "mode", "duty"].forEach(function (name) { params.append(name, value(name)); });
    });
    return params.toString();
  }

  function text(tag, content, className) {
    const node = document.createElement(tag);
    node.textContent = content;
    if (className) node.className = className;
    return node;
  }

  function showErrors(errors) {
    const box = document.getElementById("scenario-errors");
    box.replaceChildren();
    if (!errors.length) return;
    const alert = document.createElement("div");
    alert.className = "error";
    alert.setAttribute("role", "alert");
    alert.appendChild(text("p", "The scenario was not run:"));
    const list = document.createElement("ul");
    errors.forEach(function (e) { list.appendChild(text("li", e)); });
    alert.appendChild(list);
    box.appendChild(alert);
  }

  function drawBars(origins) {
    const list = document.getElementById("origin-bars");
    const old = {};
    list.querySelectorAll(".bar-row").forEach(function (li) { old[li.dataset.name || li.querySelector(".bar-label").textContent] = li; });
    const rows = origins.map(function (o) {
      let li = old[o.name];
      if (!li) {
        li = document.createElement("li");
        li.className = "bar-row";
        li.append(text("span", o.name, "bar-label"));
        const track = text("span", "", "bar-track");
        const bar = text("span", "", "bar");
        bar.style.width = "0%";
        track.appendChild(bar);
        li.append(track, text("span", "", "bar-value"));
      }
      li.dataset.name = o.name;
      li.title = o.name + ": " + o.text;
      const bar = li.querySelector(".bar");
      bar.classList.toggle("loss", o.change < 0);
      bar.classList.toggle("gain", o.change >= 0);
      li.querySelector(".bar-value").textContent = o.text;
      return [li, bar, o.size];
    });
    list.replaceChildren.apply(list, rows.map(function (r) { return r[0]; }));
    // One frame later, so a new bar grows from nothing by the stylesheet's transition.
    window.requestAnimationFrame(function () {
      rows.forEach(function (r) { r[1].style.width = r[2] + "%"; });
    });
  }

  const COLUMNS = ["group", "origin", "imports", "rate", "extra", "change", "percent", "duty"];

  function drawTable(cells) {
    const body = document.querySelector("#impact-table tbody");
    body.replaceChildren.apply(body, cells.map(function (c) {
      const tr = document.createElement("tr");
      tr.dataset.group = c.group;
      tr.dataset.origin = c.origin;
      tr.dataset.imports = c.imports;
      tr.dataset.rate = c.old_rate;
      tr.dataset.extra = c.extra;
      tr.dataset.change = c.change;
      tr.dataset.percent = c.percent;
      tr.dataset.duty = c.duty;
      tr.append(text("td", c.group), text("td", c.origin));
      ["imports", "rate", "extra", "change", "percent", "duty"].forEach(function (k) {
        tr.appendChild(text("td", c.text[k], "num"));
      });
      return tr;
    }));
    const current = document.querySelector("#impact-table th[aria-sort]");
    if (current) sortBy(current.dataset.sort, current.getAttribute("aria-sort") === "ascending");
  }

  function drawList(id, items) {
    const list = document.getElementById(id);
    list.replaceChildren.apply(list, items);
  }

  function draw(data) {
    showErrors(data.errors || []);
    const result = document.getElementById("scenario-result");
    const empty = document.getElementById("scenario-empty");
    if (!data.ok || data.empty) {
      result.hidden = true;
      empty.hidden = !data.ok;
      return;
    }
    empty.hidden = true;
    result.hidden = false;
    ["duty", "lost", "diverted", "before"].forEach(function (k) {
      document.getElementById("tile-" + k).textContent = data.tiles[k].text;
    });
    drawBars(data.origins);
    drawTable(data.cells);
    drawList("scenario-skipped", data.skipped.map(function (s) {
      return text("li", "Row " + s.row + ", " + s.name + ", " + s.group + ": not modelled (" + s.reason + ").");
    }));
    drawList("scenario-sources", data.sources.map(function (c) {
      const li = text("li", c.what + ": ");
      const cite = text("span", "Source: ", "cite");
      const link = text("a", c.source);
      link.href = c.url;
      link.rel = "noopener";
      cite.append(link, ", " + c.period + "; retrieved " + c.retrieved + ".");
      li.appendChild(cite);
      return li;
    }));
    document.getElementById("scenario-export").setAttribute("href", "/export/scenario.xlsx?" + data.query);
    document.getElementById("scenario-json").setAttribute("href", "/api/scenario?" + data.query);
  }

  function refresh() {
    window.clearTimeout(pending);
    pending = window.setTimeout(async function () {
      const q = query(), mine = ++asked;
      const url = new URL(window.location.href);
      url.search = q;
      window.history.replaceState(null, "", url);
      const dashboard = document.getElementById("dashboard");
      dashboard.setAttribute("aria-busy", "true");
      try {
        const response = await fetch("/api/scenario?" + q, {headers: {"Accept": "application/json"}});
        const data = await response.json();
        if (mine === asked) draw(data);
      } catch (error) {
        if (mine === asked) showErrors(["The figures could not be fetched; press Update the impact to try again."]);
      } finally {
        if (mine === asked) dashboard.setAttribute("aria-busy", "false");
      }
    }, 250);
  }

  // -- sorting ----------------------------------------------------------------------------------------------------
  function sortBy(key, ascending) {
    const body = document.querySelector("#impact-table tbody");
    const numeric = !["group", "origin"].includes(key);
    const rows = Array.from(body.rows);
    rows.sort(function (a, b) {
      const x = numeric ? +a.dataset[key] : a.dataset[key], y = numeric ? +b.dataset[key] : b.dataset[key];
      const order = numeric ? x - y : x.localeCompare(y);
      return ascending ? order : -order;
    });
    body.append.apply(body, rows);
    document.querySelectorAll("#impact-table th[data-sort]").forEach(function (th) {
      if (th.dataset.sort === key) th.setAttribute("aria-sort", ascending ? "ascending" : "descending");
      else th.removeAttribute("aria-sort");
    });
  }

  document.querySelectorAll("#impact-table th[data-sort] a").forEach(function (link) {
    link.addEventListener("click", function (event) {
      event.preventDefault();
      const th = link.parentElement;
      sortBy(th.dataset.sort, th.getAttribute("aria-sort") !== "ascending");
    });
  });

  // -- the guide --------------------------------------------------------------------------------------------------
  const guide = document.getElementById("guide");
  const reopen = document.getElementById("guide-open");
  const TARGETS = {1: '[data-field="country"]', 2: '[data-field="duty"]', 3: ".tiles"};

  function stored() {
    try { return window.localStorage.getItem(GUIDE_KEY); } catch (error) { return null; }
  }

  function store(value) {
    try { window.localStorage.setItem(GUIDE_KEY, value); } catch (error) { /* private mode: the guide comes back */ }
  }

  function step(n) {
    guide.dataset.step = String(n);
    guide.querySelectorAll("[data-guide-step]").forEach(function (li) {
      const current = +li.dataset.guideStep === n;
      li.classList.toggle("is-current", current);
      if (current) li.setAttribute("aria-current", "step"); else li.removeAttribute("aria-current");
    });
    document.querySelectorAll(".is-guided").forEach(function (el) { el.classList.remove("is-guided"); });
    const target = n === 3 ? document.getElementById("dashboard") : rowsBox.querySelector(TARGETS[n]);
    if (target) target.classList.add("is-guided");
    guide.querySelector('[data-guide="back"]').hidden = n === 1;
    guide.querySelector('[data-guide="next"]').hidden = n === 3;
  }

  function openGuide() {
    guide.hidden = false;
    guide.classList.add("is-open");
    reopen.hidden = true;
    step(1);
    guide.querySelector('[data-guide="close"]').hidden = false;
  }

  function closeGuide() {
    guide.hidden = true;
    reopen.hidden = false;
    document.querySelectorAll(".is-guided").forEach(function (el) { el.classList.remove("is-guided"); });
    store("dismissed");
    reopen.focus();
  }

  guide.querySelector('[data-guide="next"]').addEventListener("click", function () { step(+guide.dataset.step + 1); });
  guide.querySelector('[data-guide="back"]').addEventListener("click", function () { step(+guide.dataset.step - 1); });
  guide.querySelector('[data-guide="close"]').addEventListener("click", closeGuide);
  reopen.addEventListener("click", function () { openGuide(); guide.querySelector('[data-guide="next"]').focus(); });
  if (stored() === "dismissed") {
    guide.hidden = true;
    reopen.hidden = false;
  } else {
    openGuide();
  }

  // -- wiring -----------------------------------------------------------------------------------------------------
  rowsBox.querySelectorAll("[data-row]").forEach(prepare);
  renumber();
  document.getElementById("add-row").addEventListener("click", function (event) {
    event.preventDefault();
    addRow();
  });
  rowsBox.addEventListener("click", function (event) {
    const remove = event.target.closest("[data-remove]");
    if (!remove) return;
    event.preventDefault();
    removeRow(remove.closest("[data-row]"));
  });
  rowsBox.addEventListener("change", function (event) {
    const row = event.target.closest("[data-row]");
    if (event.target.dataset.field === "country") livePlaceholder(row);
    refresh();
  });
  rowsBox.addEventListener("input", function (event) {
    if (event.target.dataset.field === "duty") refresh();
  });
  form.addEventListener("submit", function (event) {
    event.preventDefault();
    refresh();
  });
})();
