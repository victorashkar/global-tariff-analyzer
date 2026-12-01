"use strict";
(function () {
  const RAMP = ["#dbe9f6", "#b3d0ec", "#83b0dc", "#5490c8", "#2a6fbb", "#134a86"];
  const canvas = document.getElementById("map"), ctx = canvas.getContext("2d");
  const tip = document.getElementById("tip"), legend = document.getElementById("legend");
  const panel = document.getElementById("panel"), metricBox = document.getElementById("metric");
  const picker = document.getElementById("pick");
  const state = { globe: false, data: null, chosen: null, zoom: 1, rotate: [-10, -20], shift: [0, 0], cuts: [] };
  let features = [], tiny = [], projection, path, hatch, width = 0, height = 0, queued = false;

  function el(tag, text, attrs) {
    const node = document.createElement(tag);
    if (text !== undefined && text !== null) node.textContent = text;
    for (const key in attrs || {}) node.setAttribute(key, attrs[key]);
    return node;
  }

  function makeHatch() {
    const tile = document.createElement("canvas");
    tile.width = tile.height = 6;
    const c = tile.getContext("2d");
    c.fillStyle = "#e9ecf0"; c.fillRect(0, 0, 6, 6);
    c.strokeStyle = "#c2c9d1"; c.beginPath(); c.moveTo(0, 6); c.lineTo(6, 0); c.stroke();
    return ctx.createPattern(tile, "repeat");
  }

  function resize() {
    const box = canvas.getBoundingClientRect(), ratio = window.devicePixelRatio || 1;
    width = box.width; height = box.height;
    canvas.width = width * ratio; canvas.height = height * ratio;
    ctx.setTransform(ratio, 0, 0, ratio, 0, 0);
    hatch = makeHatch();
    draw();
  }

  function setProjection() {
    if (state.globe) {
      projection = d3.geoOrthographic().clipAngle(90).rotate(state.rotate)
        .scale(Math.min(width, height) / 2.1 * state.zoom).translate([width / 2, height / 2]);
    } else {
      projection = d3.geoNaturalEarth1().fitExtent([[8, 8], [width - 8, height - 8]], { type: "Sphere" });
      projection.scale(projection.scale() * state.zoom)
        .translate([width / 2 + state.shift[0], height / 2 + state.shift[1]]);
    }
    path = d3.geoPath(projection, ctx);
  }

  function record(feature) { return state.data && state.data.countries[feature.id]; }

  function colour(feature) {
    const r = record(feature);
    if (!r || r.value === null) return hatch;
    return RAMP[d3.bisectRight(state.cuts, r.value)];
  }

  function queueDraw() {
    if (queued) return;
    queued = true;
    requestAnimationFrame(function () { queued = false; draw(); });
  }

  function draw() {
    if (!features.length || !width) return;
    setProjection();
    ctx.clearRect(0, 0, width, height);
    ctx.beginPath(); path({ type: "Sphere" });
    if (state.globe) {
      const r = projection.scale(), g = ctx.createRadialGradient(width / 2 - r / 3, height / 2 - r / 3, r / 8, width / 2, height / 2, r);
      g.addColorStop(0, "#fafdff"); g.addColorStop(1, "#c4d6e6");
      ctx.fillStyle = g;
    } else { ctx.fillStyle = "#eef4fa"; }
    ctx.fill();
    ctx.beginPath(); path(d3.geoGraticule10()); ctx.strokeStyle = "rgba(90,110,130,.15)"; ctx.lineWidth = 0.5; ctx.stroke();
    for (const f of features) {
      ctx.beginPath(); path(f); ctx.fillStyle = colour(f); ctx.fill();
      ctx.strokeStyle = "#fff"; ctx.lineWidth = 0.6; ctx.stroke();
    }
    for (const t of tiny) {                        // countries too small to click get a dot
      if (!visible(t.centre)) continue;
      const p = projection(t.centre);
      ctx.beginPath(); ctx.arc(p[0], p[1], 3, 0, 7); ctx.fillStyle = colour(t.feature); ctx.fill();
      ctx.strokeStyle = "#8795a3"; ctx.lineWidth = 0.7; ctx.stroke();
    }
    const chosen = features.find(function (f) { const r = record(f); return r && r.iso3 === state.chosen; });
    if (chosen) { ctx.beginPath(); path(chosen); ctx.strokeStyle = "#c2571a"; ctx.lineWidth = 2.5; ctx.stroke(); }
  }

  function visible(point) {
    return !state.globe || d3.geoDistance(point, [-state.rotate[0], -state.rotate[1]]) < Math.PI / 2;
  }

  function featureAt(x, y) {
    const near = tiny.find(function (t) {
      const p = visible(t.centre) && projection(t.centre);
      return p && Math.hypot(p[0] - x, p[1] - y) < 5;
    });
    if (near) return near.feature;
    const point = projection.invert([x, y]);
    if (!point || isNaN(point[0])) return null;
    if (state.globe && Math.hypot(x - width / 2, y - height / 2) > projection.scale()) return null;
    return features.find(function (f) { return d3.geoContains(f, point); }) || null;
  }

  function showLegend() {
    legend.replaceChildren();
    const unit = state.data.unit, edges = [0].concat(state.cuts);
    legend.append(el("strong", state.data.label));
    edges.forEach(function (low, i) {
      const item = el("span"), swatch = el("i");
      swatch.style.background = RAMP[i];
      const text = i < state.cuts.length ? low.toFixed(1) + " to " + state.cuts[i].toFixed(1) : low.toFixed(1);
      item.append(swatch, text + unit + (i === state.cuts.length ? " and above" : ""));
      legend.append(item);
    });
    const none = el("span"); none.append(el("i", null, { class: "none" }), "no figure"); legend.append(none);
  }

  function describe(r) {
    if (r.value === null) return "No figure: " + r.why;
    return r.value.toFixed(2) + state.data.unit + (r.period ? " (" + r.period + ")" : "") + (r.note ? ", " + r.note : "");
  }

  async function getJSON(url) {
    const response = await fetch(url);
    if (!response.ok) throw new Error("HTTP " + response.status);
    return response.json();
  }

  async function loadMetric() {
    const metric = metricBox.value;
    document.getElementById("export-map").href = "/export/map.csv?metric=" + metric;
    try {
      state.data = await getJSON("/api/map?metric=" + metric);
    } catch (error) {
      legend.replaceChildren(el("span", "The map figures could not be loaded (" + error.message + ").", { class: "error" }));
      return;
    }
    const values = Object.values(state.data.countries).map(function (c) { return c.value; })
      .filter(function (v) { return v !== null; }).sort(d3.ascending);
    const raw = [1, 2, 3, 4, 5].map(function (i) { return d3.quantileSorted(values, i / 6); });
    state.cuts = raw.filter(function (v, i) { return v > 0 && raw.indexOf(v) === i; });
    showLegend(); draw();
  }

  function rate(total, field) {
    return total && total[field] !== null ? total[field].toFixed(2) + "%" : "no data";
  }

  async function choose(iso3) {
    state.chosen = iso3; picker.value = iso3;
    const f = features.find(function (x) { const r = record(x); return r && r.iso3 === iso3; });
    if (f) {                                       // turn the globe only when the country is on the far side
      const c = d3.geoCentroid(f), facing = [-state.rotate[0], -state.rotate[1]];
      if (state.globe && d3.geoDistance(c, facing) > 0.8) state.rotate = [-c[0], -c[1]];
    }
    draw();
    panel.replaceChildren(el("p", "Loading..."));
    let c;
    try { c = await getJSON("/api/country/" + iso3); } catch (error) {
      panel.replaceChildren(el("p", "This country could not be loaded (" + error.message + ").", { class: "error" }));
      return;
    }
    if (state.chosen !== iso3) return;             // a later click won
    panel.replaceChildren(el("h2", c.name));
    c.notes.forEach(function (n) { panel.append(el("p", n, { class: "small" })); });
    const list = el("dl");
    if (c.iso3 !== "USA") {
      list.append(el("dt", "US country-wide extra duty (HTS chapter 99)"));
      if (!c.country_wide.length) list.append(el("dd", "No live country-wide heading names it."));
      c.country_wide.forEach(function (h) {
        const dd = el("dd", (h.kind === "total" ? h.points + "% in total" : h.points + " points on top") + ", ");
        dd.append(el("a", h.htsno, { href: h.citation.url }), ", " + h.program + ". " + h.citation.period + ", retrieved " + h.citation.retrieved + ".");
        list.append(dd);
      });
    }
    ["charges", "on_us", "us_on"].forEach(function (key) {
      const t = c.tables[key];
      if (!t) return;
      list.append(el("dt", t.title));
      if (t.gap) { list.append(el("dd", "No figure: " + t.gap + ".")); return; }
      const dd = el("dd", "Applied " + rate(t.total, "ahs_weighted") + ", MFN " + rate(t.total, "mfn_weighted") + ". ");
      dd.append(el("a", "WITS " + t.citation.period, { href: t.citation.url }), ", retrieved " + t.citation.retrieved + ".");
      list.append(dd);
    });
    panel.append(list);
    const link = el("p"); link.append(el("a", "Product groups, headings, analysis and export", { href: "/country/" + c.iso3 }));
    panel.append(link);
  }

  function position(event) {
    const box = canvas.getBoundingClientRect();
    return [event.clientX - box.left, event.clientY - box.top];
  }

  let drag = null;
  canvas.addEventListener("pointerdown", function (e) {
    drag = { at: position(e), moved: false }; canvas.setPointerCapture(e.pointerId);
  });
  canvas.addEventListener("pointermove", function (e) {
    const p = position(e);
    if (drag) {
      const dx = p[0] - drag.at[0], dy = p[1] - drag.at[1];
      if (!drag.moved && Math.hypot(dx, dy) < 4) return;
      drag.moved = true; drag.at = p; tip.hidden = true;
      if (state.globe) {
        const k = 75 / projection.scale();
        state.rotate = [state.rotate[0] + dx * k, Math.max(-90, Math.min(90, state.rotate[1] - dy * k))];
      } else { state.shift = [state.shift[0] + dx, state.shift[1] + dy]; }
      queueDraw();
      return;
    }
    if (!state.data) return;
    const f = featureAt(p[0], p[1]), r = f && record(f);
    if (!f) { tip.hidden = true; return; }
    tip.replaceChildren(el("strong", r ? r.name : f.properties.name), el("br"), r ? describe(r) : "No figure: no ISO code");
    tip.style.left = Math.min(p[0] + 12, width - 200) + "px"; tip.style.top = p[1] + 12 + "px"; tip.hidden = false;
  });
  canvas.addEventListener("pointerup", function (e) {
    const was = drag; drag = null;
    if (!was || was.moved || !state.data) return;
    const p = position(e), f = featureAt(p[0], p[1]), r = f && record(f);
    if (r) choose(r.iso3);
  });
  canvas.addEventListener("pointercancel", function () { drag = null; });
  canvas.addEventListener("pointerleave", function () { tip.hidden = true; });
  canvas.addEventListener("wheel", function (e) {
    e.preventDefault();
    zoomTo(state.zoom * Math.exp(-e.deltaY / 500));
  }, { passive: false });

  function zoomTo(level) {
    state.zoom = Math.max(1, Math.min(8, level));
    if (state.zoom === 1) state.shift = [0, 0];
    queueDraw();
  }

  const STEP = 40;                                 // pixels moved, or a fixed turn, per key press
  const MOVES = { ArrowLeft: [1, 0], ArrowRight: [-1, 0], ArrowUp: [0, 1], ArrowDown: [0, -1] };
  canvas.addEventListener("keydown", function (e) {
    const move = MOVES[e.key];
    if (move && state.globe) {
      state.rotate = [state.rotate[0] + move[0] * 10, Math.max(-90, Math.min(90, state.rotate[1] - move[1] * 10))];
      queueDraw();
    } else if (move) {
      state.shift = [state.shift[0] + move[0] * STEP, state.shift[1] + move[1] * STEP];
      queueDraw();
    } else if (e.key === "+" || e.key === "=") { zoomTo(state.zoom * 1.3);
    } else if (e.key === "-") { zoomTo(state.zoom / 1.3);
    } else if (e.key === "0") { zoomTo(1);
    } else { return; }
    e.preventDefault();
  });

  function setView(globe) {
    state.globe = globe; state.zoom = 1; state.shift = [0, 0];
    document.getElementById("flat").setAttribute("aria-pressed", String(!globe));
    document.getElementById("globe").setAttribute("aria-pressed", String(globe));
    draw();
  }
  document.getElementById("flat").addEventListener("click", function () { setView(false); });
  document.getElementById("globe").addEventListener("click", function () { setView(true); });
  metricBox.addEventListener("change", loadMetric);
  picker.addEventListener("change", function () {
    if (!picker.value) return;
    choose(picker.value);
  });
  window.addEventListener("resize", resize);

  getJSON("/static/vendor/countries-50m.json").then(function (world) {
    features = topojson.feature(world, world.objects.countries).features;
    tiny = features.filter(function (f) { return f.id && d3.geoArea(f) < 0.00009; })
      .map(function (f) { return { feature: f, centre: d3.geoCentroid(f) }; });
    resize();
    return loadMetric();
  }).then(function () {
    const wanted = new URLSearchParams(location.search);
    if (wanted.get("view") === "globe") setView(true);
    if (wanted.get("country")) choose(wanted.get("country").toUpperCase());
  }).catch(function (error) {
    legend.replaceChildren(el("span", "The map could not be loaded (" + error.message + "). Use the country list.", { class: "error" }));
  });
})();
