"use strict";
// The punishment slider of the terms-of-trade page. The server computes every point (the JSON block holds the same
// figures and sentences as the table); this script only shows the one the slider points at: the two rows of
// patience, the sentences, the marker on the chart and the current row of the table, and keeps the choice in the
// address so a reload or the form's Calculate button keeps it.
// The curve-shape switch (constant elasticity or straight lines) asks the server for the page with the other shape
// and swaps in its punishment section: the section fades out and back in (at once under reduced motion). Without
// JavaScript the switch is a plain form with a Redraw button.
(function () {
  const section = document.getElementById("punishment-section");
  if (!section) return;
  const still = window.matchMedia("(prefers-reduced-motion: reduce)");

  function plotOf(svg) { return svg ? svg.dataset.plot.split(" ").map(Number) : null; }  // left right top bottom x0 x1 y0 y1

  function setParam(name, value) {
    const url = new URL(window.location.href);
    url.searchParams.set(name, value);
    window.history.replaceState(null, "", url);
    return url;
  }

  function show(share) {
    const data = document.getElementById("punishment-data");
    if (!data) return;
    const point = JSON.parse(data.textContent).find(function (p) { return p.share === share; });
    if (!point) return;
    const svg = document.querySelector("#punishment-chart svg"), plot = plotOf(svg);
    const px = function (v) { return plot[0] + (v - plot[4]) / (plot[5] - plot[4]) * (plot[1] - plot[0]); };
    const py = function (v) { return plot[3] - (v - plot[6]) / (plot[7] - plot[6]) * (plot[3] - plot[2]); };
    document.getElementById("punishment-value").textContent = point.share + "%";
    document.getElementById("punishment").setAttribute("aria-valuetext", point.label);
    const rows = document.querySelectorAll("#punishment-readout tbody tr");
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
    const kept = document.getElementById("punishment-kept");
    if (kept) kept.value = String(share);
    const url = setParam("punishment", String(share));
    const link = document.getElementById("punishment-export");
    if (link) link.search = url.search;
  }

  // Scrolls the table's own box, never the page, so the current row stays in sight below the sticky header.
  function keepInView() {
    const table = document.getElementById("punishment-table");
    if (!table) return;
    const box = table.parentElement, row = box.querySelector("tr.is-current");
    if (!row) return;
    const head = box.querySelector("thead").offsetHeight;
    if (row.offsetTop - head < box.scrollTop || row.offsetTop + row.offsetHeight > box.scrollTop + box.clientHeight) {
      box.scrollTop = row.offsetTop - head - (box.clientHeight - head - row.offsetHeight) / 2;
    }
  }

  function wait(ms) { return new Promise(function (done) { window.setTimeout(done, ms); }); }

  // The fade's length is the stylesheet's --duration (0s under reduced motion).
  function fadeTime() {
    if (still.matches) return 0;
    const value = getComputedStyle(document.documentElement).getPropertyValue("--duration").trim();
    return value.endsWith("ms") ? parseFloat(value) : parseFloat(value) * 1000 || 0;
  }

  async function switchShape(shape) {
    const url = new URL(window.location.href);
    url.searchParams.set("shape", shape);
    const slider = document.getElementById("punishment");
    const now = Number(slider ? slider.value : url.searchParams.get("punishment") || 100);
    // Straight lines take any punishment (above the prohibitive tariff it changes nothing); constant elasticities
    // stop at 300%.
    url.searchParams.set("punishment", String(shape === "constant" ? Math.min(now, 300) : now));
    section.setAttribute("aria-busy", "true");
    const time = fadeTime();
    section.classList.add("is-swapping");
    const [response] = await Promise.all([fetch(url), wait(time)]);
    const fresh = new DOMParser().parseFromString(await response.text(), "text/html").getElementById("punishment-section");
    if (fresh) {
      section.innerHTML = fresh.innerHTML;
      window.history.replaceState(null, "", url);
      const keptShape = document.getElementById("shape-kept"), kept = document.getElementById("punishment-kept");
      if (keptShape) keptShape.value = shape;
      const slid = document.getElementById("punishment");
      if (kept && slid) kept.value = slid.value;
      section.querySelector('input[name="shape"][value="' + shape + '"]').focus();
      keepInView();
    }
    section.offsetWidth;                                   // the swapped content starts faded, then fades in
    section.classList.remove("is-swapping");
    section.removeAttribute("aria-busy");
  }

  keepInView();
  section.addEventListener("input", function (event) {
    if (event.target.id === "punishment") show(Number(event.target.value));
  });
  section.addEventListener("change", function (event) {
    if (event.target.name === "shape" && event.target.type === "radio") switchShape(event.target.value);
  });
})();
