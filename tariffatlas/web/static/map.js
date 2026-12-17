"use strict";
(function () {
  const canvas = document.getElementById("map"), ctx = canvas.getContext("2d");
  const tip = document.getElementById("tip"), legend = document.getElementById("legend");
  const panel = document.getElementById("panel"), metricBox = document.getElementById("metric");
  const picker = document.getElementById("pick"), flowButton = document.getElementById("flows");
  const flowYear = document.getElementById("flow-year"), flowBase = document.getElementById("flow-base");
  const US_POINT = [-98.58, 39.83];               // the geographic centre of the 48 contiguous states
  const state = { globe: false, data: null, chosen: null, zoom: 1, rotate: [-10, -20], shift: [0, 0], cuts: [],
                  flows: false, flowData: null };
  let features = [], tiny = [], anchors = {}, lines = [], projection, path, hatch, width = 0, height = 0;
  let queued = false;

  // Every colour comes from the stylesheet's tokens (--ramp-1 to --ramp-6, --flow-1 to --flow-5, --map-*), so the
  // map follows the theme. A hidden probe resolves a token to rgb(): the token is light-dark(light, dark) and only
  // a computed colour says which half the page is using.
  const probe = document.createElement("span");
  probe.hidden = true; canvas.after(probe);
  function token(name) { probe.style.color = "var(" + name + ")"; return getComputedStyle(probe).color; }
  let palette = null;
  function readPalette() {
    palette = { ramp: [1, 2, 3, 4, 5, 6].map(function (i) { return token("--ramp-" + i); }),
                flows: [1, 2, 3, 4, 5].map(function (i) { return token("--flow-" + i); }), flowNone: token("--flow-none") };
    ["sea", "sea-glow", "graticule", "border", "land", "dot-edge", "chosen", "us", "hatch-bg", "hatch-line"]
      .forEach(function (key) { palette[key] = token("--map-" + key); });
    canvas.dataset.theme = document.documentElement.dataset.theme ||
      (window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light");
  }
  readPalette();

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
    c.fillStyle = palette["hatch-bg"]; c.fillRect(0, 0, 6, 6);
    c.strokeStyle = palette["hatch-line"]; c.beginPath(); c.moveTo(0, 6); c.lineTo(6, 0); c.stroke();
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
  function flowRecord(feature) { return state.flowData && state.flowData.countries[feature.id]; }

  function colour(feature) {
    if (state.flows) {
      const f = flowRecord(feature);
      return f && f.imports !== null ? palette.land : hatch;
    }
    const r = record(feature);
    if (!r || r.value === null) return hatch;
    return palette.ramp[d3.bisectRight(state.cuts, r.value)];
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
      g.addColorStop(0, palette["sea-glow"]); g.addColorStop(1, palette.sea);
      ctx.fillStyle = g;
    } else { ctx.fillStyle = palette.sea; }
    ctx.fill();
    ctx.beginPath(); path(d3.geoGraticule10()); ctx.strokeStyle = palette.graticule; ctx.lineWidth = 0.5; ctx.stroke();
    for (const f of features) {
      ctx.beginPath(); path(f); ctx.fillStyle = colour(f); ctx.fill();
      ctx.strokeStyle = palette.border; ctx.lineWidth = 0.6; ctx.stroke();
    }
    for (const t of tiny) {                        // countries too small to click get a dot
      if (!visible(t.centre)) continue;
      const p = projection(t.centre);
      ctx.beginPath(); ctx.arc(p[0], p[1], 3, 0, 7); ctx.fillStyle = colour(t.feature); ctx.fill();
      ctx.strokeStyle = palette["dot-edge"]; ctx.lineWidth = 0.7; ctx.stroke();
    }
    const chosen = features.find(function (f) { const r = record(f); return r && r.iso3 === state.chosen; });
    if (chosen) { ctx.beginPath(); path(chosen); ctx.strokeStyle = palette.chosen; ctx.lineWidth = 2.5; ctx.stroke(); }
    drawFlows();
    canvas.dataset.zoom = state.zoom.toFixed(3);
    canvas.dataset.view = state.globe ? "globe" : "flat";
    canvas.dataset.flows = state.flows ? "on" : "off";
    canvas.dataset.measure = metricBox.value;
  }

  // The point a partner's line starts from: the centroid of its largest piece of land, so that France's line starts
  // in France and not between it and French Guiana.
  function anchor(feature) {
    const g = feature.geometry;
    if (!g) return null;
    if (g.type !== "MultiPolygon") return d3.geoCentroid(feature);
    let best = null, area = -1;
    for (const rings of g.coordinates) {
      const piece = { type: "Polygon", coordinates: rings }, a = d3.geoArea(piece);
      if (a > area) { area = a; best = piece; }
    }
    return d3.geoCentroid(best);
  }

  // The API names each class's colour for the light theme (CSV exports and other readers); the map draws the
  // class's token instead, in the same order: fell most, fell, about the same, rose, rose most.
  function flowColour(f) {
    return f.change_class === null ? palette.flowNone : palette.flows[f.change_class];
  }

  // Widest first, so that a thin line over a wide one stays visible; each is a great circle to the US.
  function drawFlows() {
    lines = [];
    if (!state.flows || !state.flowData) return;
    const svgPath = d3.geoPath(projection);
    const shown = features.map(function (f) { return { feature: f, flow: flowRecord(f) }; })
      .filter(function (x) { return x.flow && x.flow.imports !== null && anchors[x.feature.id]; })
      .sort(function (a, b) { return b.flow.width - a.flow.width; });
    ctx.save(); ctx.lineCap = "round"; ctx.globalAlpha = 0.85;
    for (const x of shown) {
      const d = svgPath({ type: "LineString", coordinates: [anchors[x.feature.id], US_POINT] });
      if (!d) continue;                            // the whole line is on the far side of the globe
      const line = new Path2D(d);
      ctx.strokeStyle = flowColour(x.flow); ctx.lineWidth = Math.max(x.flow.width, 0.4); ctx.stroke(line);
      lines.push({ path: line, feature: x.feature, flow: x.flow });
    }
    ctx.restore();
    if (visible(US_POINT)) {
      const p = projection(US_POINT);
      ctx.beginPath(); ctx.arc(p[0], p[1], 4, 0, 7); ctx.fillStyle = palette.us; ctx.fill();
    }
  }

  // The line under a point, the thinnest first since it is drawn on top, 2 pixels either side of it counting. Over
  // land only lines of 2 pixels or more count, so that the many thin lines crossing a country do not hide it (its
  // own tip names its line anyway); over the sea every line counts.
  function lineAt(x, y, overLand) {
    const ratio = window.devicePixelRatio || 1;
    ctx.save();
    try {
      for (let i = lines.length - 1; i >= 0; i--) {
        if (overLand && lines[i].flow.width < 2) continue;
        ctx.lineWidth = lines[i].flow.width + 4;
        if (ctx.isPointInStroke(lines[i].path, x * ratio, y * ratio)) return lines[i];
      }
    } finally { ctx.restore(); }
    return null;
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

  function money(v) {
    return v >= 1e9 ? "$" + (v / 1e9).toFixed(1) + " billion" : "$" + (v / 1e6).toFixed(1) + " million";
  }

  function describeFlow(f) {
    const d = state.flowData;
    if (f.imports === null) return "No line: " + f.why + ".";
    let text = "US imports from it, " + d.year + ": " + money(f.imports) + " (" + d.source + ", retrieved " +
      d.retrieved + "). ";
    if (f.change_pct === null) text += "No figure for " + d.base + ".";
    else text += d.base + ": " + money(f.before) + ", " + (f.change_pct >= 0 ? "+" : "") + f.change_pct.toFixed(1) +
      "% (" + d.classes[f.change_class].label + ").";
    return text + (f.width >= 0.01 ? " Line " + f.width.toFixed(2) + " px wide." :
      " Line thinner than 0.01 px, drawn at 0.4 px.");
  }

  function showFlowLegend() {
    const d = state.flowData;
    legend.replaceChildren(el("strong", "US imports by partner, " + d.year + ", and change since " + d.base));
    [1, 0.5, 0.1].forEach(function (share) {
      const item = el("span"), swatch = el("i", null, { class: "line" });
      swatch.style.height = Math.max(d.max_width * share, 1) + "px";
      item.append(swatch, money(d.largest.imports * share)); legend.append(item);
    });
    d.classes.forEach(function (c, i) {
      const item = el("span"), swatch = el("i"); swatch.style.background = palette.flows[i];
      item.append(swatch, c.label); legend.append(item);
    });
    const none = el("span"); none.append(el("i", null, { class: "none" }), "no IMF figure, no line"); legend.append(none);
    legend.append(el("span", "Widest: " + d.largest.name + ", " + money(d.largest.imports) + " in " + d.year + ".",
                     { id: "flow-largest" }));
  }

  function showLegend() {
    if (state.flows && state.flowData) { showFlowLegend(); return; }
    legend.replaceChildren();
    const unit = state.data.unit, edges = [0].concat(state.cuts);
    legend.append(el("strong", state.data.label));
    edges.forEach(function (low, i) {
      const item = el("span"), swatch = el("i");
      swatch.style.background = palette.ramp[i];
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

  // The map fades while a new measure loads and comes back when it is drawn (no fade under reduced motion: the
  // stylesheet sets every transition to 0s there).
  async function loadMetric() {
    const metric = metricBox.value;
    if (state.data) canvas.classList.add("is-switching");
    document.getElementById("export-map").href = "/export/map.csv?metric=" + metric;
    try {
      state.data = await getJSON("/api/map?metric=" + metric);
    } catch (error) {
      legend.replaceChildren(el("span", "The map figures could not be loaded (" + error.message + ").", { class: "error" }));
      canvas.classList.remove("is-switching");
      return;
    }
    const values = Object.values(state.data.countries).map(function (c) { return c.value; })
      .filter(function (v) { return v !== null; }).sort(d3.ascending);
    const raw = [1, 2, 3, 4, 5].map(function (i) { return d3.quantileSorted(values, i / 6); });
    state.cuts = raw.filter(function (v, i) { return v > 0 && raw.indexOf(v) === i; });
    showLegend(); draw();
    requestAnimationFrame(function () { canvas.classList.remove("is-switching"); });
  }

  async function loadFlows() {
    try {
      state.flowData = await getJSON("/api/flows?year=" + flowYear.value + "&base=" + flowBase.value);
    } catch (error) {
      state.flowData = null;
      legend.replaceChildren(el("span", "The trade flows could not be loaded (" + error.message + "). Choose an " +
                                "earlier year to compare with.", { class: "error" }));
      draw();
      return;
    }
    showLegend(); draw();
  }

  async function setFlows(on) {
    state.flows = on; flowButton.setAttribute("aria-pressed", String(on));
    if (on && !state.flowData) await loadFlows();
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
    if (c.notified) {
      // The extra duty the partner's WTO notices list against US goods, with their status in the notices' words.
      const n = c.notified;
      list.append(el("dt", "Extra duty notified to the WTO against US goods"));
      if (n.points === null) {
        list.append(el("dd", "Nothing added: " + n.reason + "."));
      } else {
        const statuses = Array.from(new Set(n.notices.filter(function (m) { return n.symbols.indexOf(m.symbol) >= 0; })
          .map(function (m) { return m.status; })));
        const dd = el("dd", n.points.toFixed(2) + " points over all US goods if applied (" + statuses.join(" and ") + "): ");
        n.notices.filter(function (m) { return n.symbols.indexOf(m.symbol) >= 0; }).forEach(function (m, i) {
          if (i) dd.append(", ");
          dd.append(el("a", m.symbol, { href: m.url }));
        });
        dd.append(".");
        list.append(dd);
      }
    }
    if (state.flows && state.flowData) {
      const fl = Object.values(state.flowData.countries).find(function (x) { return x.iso3 === c.iso3; });
      if (fl) { list.append(el("dt", "Trade flow to the US")); list.append(el("dd", describeFlow(fl))); }
    }
    panel.append(list);
    const link = el("p"); link.append(el("a", "Product groups, headings, analysis and export", { href: "/country/" + c.iso3 }));
    panel.append(link);
  }

  function position(event) {
    const box = canvas.getBoundingClientRect();
    return [event.clientX - box.left, event.clientY - box.top];
  }

  // Two fingers on a touch screen: the change in their distance zooms, the move of their midpoint pans (or turns the
  // globe). On the flat map the point between the fingers stays under them while zooming.
  let drag = null, pinch = null;
  const touches = new Map();

  function pinchFrame() {
    const [a, b] = Array.from(touches.values());
    return { dist: Math.max(Math.hypot(a[0] - b[0], a[1] - b[1]), 1), mid: [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2] };
  }

  function startPinch() {
    const frame = pinchFrame();
    pinch = { dist: frame.dist, mid: frame.mid, zoom: state.zoom, shift: state.shift.slice(),
              rotate: state.rotate.slice() };
    drag = null; tip.hidden = true;
  }

  function movePinch() {
    const frame = pinchFrame(), zoom = Math.max(1, Math.min(8, pinch.zoom * frame.dist / pinch.dist));
    const dx = frame.mid[0] - pinch.mid[0], dy = frame.mid[1] - pinch.mid[1];
    state.zoom = zoom;
    if (state.globe) {
      const k = 75 / (Math.min(width, height) / 2.1 * zoom);
      state.rotate = [pinch.rotate[0] + dx * k, Math.max(-90, Math.min(90, pinch.rotate[1] - dy * k))];
    } else if (zoom === 1) {
      state.shift = [0, 0];
    } else {
      const c = [width / 2, height / 2], k = zoom / pinch.zoom;
      state.shift = [0, 1].map(function (i) {
        return frame.mid[i] - c[i] - (pinch.mid[i] - c[i] - pinch.shift[i]) * k;
      });
    }
    queueDraw();
  }

  canvas.addEventListener("pointerdown", function (e) {
    canvas.setPointerCapture(e.pointerId);
    if (e.pointerType === "touch") {
      touches.set(e.pointerId, position(e));
      if (touches.size === 2) { startPinch(); return; }
      if (touches.size > 2) return;
    }
    drag = { at: position(e), moved: false };
  });
  canvas.addEventListener("pointermove", function (e) {
    const p = position(e);
    if (touches.has(e.pointerId)) {
      touches.set(e.pointerId, p);
      if (pinch && touches.size === 2) { movePinch(); return; }
    }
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
    const land = featureAt(p[0], p[1]), line = state.flows && state.flowData && lineAt(p[0], p[1], !!land);
    const f = line ? line.feature : land, r = f && record(f);
    if (!f) { tip.hidden = true; return; }
    let text = r ? describe(r) : "No figure: no ISO code";
    if (state.flows && state.flowData) {
      const fl = flowRecord(f);
      text = fl ? describeFlow(fl) : "No line: no ISO code.";
    }
    tip.replaceChildren(el("strong", r ? r.name : f.properties.name), el("br"), text);
    tip.style.left = Math.min(p[0] + 12, width - 200) + "px"; tip.style.top = p[1] + 12 + "px"; tip.hidden = false;
  });
  function endTouch(e) {
    if (!touches.delete(e.pointerId)) return false;
    if (!pinch) return false;
    if (touches.size < 2) pinch = null;
    // The finger left on the screen moves the map from where it is, and lifting it is not a click.
    if (touches.size === 1) drag = { at: Array.from(touches.values())[0], moved: true };
    return true;
  }
  canvas.addEventListener("pointerup", function (e) {
    if (endTouch(e)) return;
    const was = drag; drag = null;
    if (!was || was.moved || !state.data) return;
    const p = position(e), f = featureAt(p[0], p[1]), r = f && record(f);
    if (r) choose(r.iso3);
  });
  canvas.addEventListener("pointercancel", function (e) { endTouch(e); drag = null; });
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
    } else if (e.key === "m" || e.key === "M") {
      metricBox.selectedIndex = (metricBox.selectedIndex + 1) % metricBox.options.length;
      if (state.flows) setFlows(false);
      loadMetric();
    } else if (e.key === "g" || e.key === "G") { setView(!state.globe);
    } else if (e.key === "f" || e.key === "F") { setFlows(!state.flows);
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
  metricBox.addEventListener("change", function () { if (state.flows) setFlows(false); loadMetric(); });
  flowButton.addEventListener("click", function () { setFlows(!state.flows); });
  [flowYear, flowBase].forEach(function (box) {
    box.addEventListener("change", function () { state.flowData = null; if (state.flows) loadFlows(); });
  });
  picker.addEventListener("change", function () {
    if (!picker.value) return;
    choose(picker.value);
  });
  window.addEventListener("resize", resize);
  // A new theme, chosen with the header button or by the system (theme.js sends themechange for both): read the tokens again and redraw.
  function retheme() {
    readPalette(); hatch = makeHatch();
    if (state.data) showLegend();
    draw();
  }
  window.addEventListener("themechange", retheme);

  // Where a country's line starts and where its middle is, in pixels from the canvas's top left (null when hidden).
  // The browser tests point the mouse with these; nothing on the page depends on them.
  function screenPoint(lonlat) { return lonlat && visible(lonlat) ? projection(lonlat) : null; }
  function featureOf(iso3) {
    return features.find(function (f) { const r = record(f); return r && r.iso3 === iso3; });
  }
  window.tariffMap = {
    anchor: function (iso3) { const f = featureOf(iso3); return f ? screenPoint(anchors[f.id]) : null; },
    lineMiddle: function (iso3) {
      const f = featureOf(iso3);
      return f && anchors[f.id] ? screenPoint(d3.geoInterpolate(anchors[f.id], US_POINT)(0.5)) : null;
    },
  };

  getJSON("/static/vendor/countries-50m.json").then(function (world) {
    features = topojson.feature(world, world.objects.countries).features;
    tiny = features.filter(function (f) { return f.id && d3.geoArea(f) < 0.00009; })
      .map(function (f) { return { feature: f, centre: d3.geoCentroid(f) }; });
    features.forEach(function (f) { if (f.id) anchors[f.id] = anchor(f); });
    resize();
    return loadMetric();
  }).then(function () {
    const wanted = new URLSearchParams(location.search);
    if (wanted.get("view") === "globe") setView(true);
    if (wanted.get("flows") === "on") setFlows(true);
    if (wanted.get("country")) choose(wanted.get("country").toUpperCase());
  }).catch(function (error) {
    legend.replaceChildren(el("span", "The map could not be loaded (" + error.message + "). Use the country list.", { class: "error" }));
  });
})();
