"use strict";
// The punishment slider of the terms-of-trade page. The server computes every point (the JSON block holds the same
// figures and sentences as the table); this script only shows the one the slider points at: the two rows of
// patience, the sentences, the marker on the chart and the current row of the table, and keeps the choice in the
// address so a reload or the form's Calculate button keeps it.
(function () {
  const slider = document.getElementById("punishment"), data = document.getElementById("punishment-data");
  if (!slider || !data) return;
  const points = JSON.parse(data.textContent);
  const svg = document.querySelector("#punishment-chart svg");
  const plot = svg ? svg.dataset.plot.split(" ").map(Number) : null;   // left right top bottom x0 x1 y0 y1
  const output = document.getElementById("punishment-value"), kept = document.getElementById("punishment-kept");
  const rows = document.querySelectorAll("#punishment-readout tbody tr");

  function px(value) { return plot[0] + (value - plot[4]) / (plot[5] - plot[4]) * (plot[1] - plot[0]); }
  function py(value) { return plot[3] - (value - plot[6]) / (plot[7] - plot[6]) * (plot[3] - plot[2]); }

  function show(share) {
    const point = points.find(function (p) { return p.share === share; });
    if (!point) return;
    output.textContent = point.share + "%";
    slider.setAttribute("aria-valuetext", point.label);
    point.rows.forEach(function (cells, i) {
      rows[i].querySelectorAll("[data-cell]").forEach(function (cell) { cell.textContent = cells[+cell.dataset.cell]; });
    });
    document.getElementById("punishment-held").textContent = point.held;
    document.getElementById("punishment-credible").textContent = point.credible;
    document.querySelectorAll("#punishment-table tbody tr").forEach(function (row) {
      row.classList.toggle("is-current", +row.dataset.share === share);
    });
    keepInView();
    if (plot) {
      document.getElementById("chart-marker").style.transform = "translate(" + px(share).toFixed(1) + "px, 0px)";
      point.patience.forEach(function (d, i) {
        const dot = document.getElementById("chart-marker-" + i);
        dot.setAttribute("visibility", d === null ? "hidden" : "visible");
        if (d !== null) dot.style.transform = "translate(0px, " + py(d).toFixed(1) + "px)";
      });
      svg.dataset.punishment = String(share);
    }
    if (kept) kept.value = String(share);
    const url = new URL(window.location.href);
    url.searchParams.set("punishment", String(share));
    window.history.replaceState(null, "", url);
  }

  // Scrolls the table's own box, never the page, so the current row stays in sight below the sticky header.
  function keepInView() {
    const box = document.querySelector("#punishment-table").parentElement;
    const row = box.querySelector("tr.is-current");
    if (!row) return;
    const head = box.querySelector("thead").offsetHeight;
    if (row.offsetTop - head < box.scrollTop || row.offsetTop + row.offsetHeight > box.scrollTop + box.clientHeight) {
      box.scrollTop = row.offsetTop - head - (box.clientHeight - head - row.offsetHeight) / 2;
    }
  }

  keepInView();
  slider.addEventListener("input", function () { show(Number(slider.value)); });
})();
