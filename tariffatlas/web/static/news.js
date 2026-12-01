"use strict";
(function () {
  const box = document.getElementById("news"), status = document.getElementById("news-state");
  function el(tag, text, attrs) {
    const node = document.createElement(tag);
    if (text) node.textContent = text;
    for (const key in attrs || {}) node.setAttribute(key, attrs[key]);
    return node;
  }
  const LABEL = {
    live: function () { return "Live, just fetched."; },
    cached: function (f) { return "Fetched " + f.age_minutes + " minutes ago."; },
    stale: function (f) { return f.error + " Showing headlines from " + f.age_minutes + " minutes ago."; },
    error: function (f) { return f.error + " Nothing to show for this source."; }
  };
  const OVERALL = {
    ok: "All feeds answered.", partial: "Some feeds could not be read; see below.",
    offline: "No feed could be read. Check the connection; the rest of the app works offline."
  };
  fetch("/api/news").then(function (r) {
    if (!r.ok) throw new Error("HTTP " + r.status);
    return r.json();
  }).then(function (data) {
    status.textContent = OVERALL[data.overall];
    status.className = data.overall === "ok" ? "" : "error";
    data.feeds.forEach(function (f) {
      const section = el("section"), head = el("h2");
      head.append(el("a", f.name, { href: f.site }));
      section.append(head, el("p", LABEL[f.state](f), { class: f.state === "error" || f.state === "stale" ? "missing" : "small" }));
      const list = el("ul");
      f.items.forEach(function (item) {
        const li = el("li");
        li.append(item.link ? el("a", item.title, { href: item.link, rel: "noopener" }) : el("span", item.title));
        li.append(el("span", " " + (item.date || "no date"), { class: "small" }));
        if (item.summary) li.append(el("div", item.summary, { class: "small" }));
        list.append(li);
      });
      section.append(list);
      box.append(section);
    });
    const stubs = el("section");
    stubs.append(el("h2", "Not connected (stubs)"));
    const list = el("ul");
    data.stubs.forEach(function (s) { list.append(el("li", "Stub: " + s.name + ". " + s.why)); });
    stubs.append(list); box.append(stubs);
  }).catch(function (error) {
    status.textContent = "The news could not be loaded (" + error.message + ").";
    status.className = "error";
  });
})();
