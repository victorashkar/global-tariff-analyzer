"use strict";
// The theme and the menu button. Loaded in <head> without defer, before the stylesheet, so a stored choice is on
// <html> before the first paint and the page never flashes the other theme.
//
// With nothing stored the stylesheet's color-scheme "light dark" follows the system setting. A click on the header
// button stores "light" or "dark" in localStorage under "theme" and sets data-theme on <html>, which wins over the
// system setting on every later page until the browser's site data are cleared.
(function () {
  const KEY = "theme", root = document.documentElement, system = window.matchMedia("(prefers-color-scheme: dark)");

  function stored() {
    try {
      const value = localStorage.getItem(KEY);
      return value === "light" || value === "dark" ? value : null;
    } catch (error) { return null; }                // storage blocked: follow the system
  }

  function current() { return stored() || (system.matches ? "dark" : "light"); }

  function apply(theme) {
    if (theme) root.dataset.theme = theme; else delete root.dataset.theme;
  }

  apply(stored());
  root.classList.add("js");

  function label(button) {
    const next = current() === "dark" ? "light" : "dark";
    button.textContent = next === "dark" ? "Dark theme" : "Light theme";
    button.setAttribute("aria-label", "Switch to the " + next + " theme");
    button.dataset.current = current();
  }

  function announce() { window.dispatchEvent(new CustomEvent("themechange", { detail: { theme: current() } })); }

  document.addEventListener("DOMContentLoaded", function () {
    const button = document.getElementById("theme-toggle");
    if (button) {
      button.hidden = false;
      label(button);
      button.addEventListener("click", function () {
        const next = current() === "dark" ? "light" : "dark";
        try { localStorage.setItem(KEY, next); } catch (error) { /* kept for this page only */ }
        apply(next); label(button); announce();
      });
      system.addEventListener("change", function () { if (!stored()) { label(button); announce(); } });
    }

    const menu = document.getElementById("menu-button"), header = menu && menu.closest("header");
    if (menu && header) {
      menu.addEventListener("click", function () {
        const open = !header.classList.contains("menu-open");
        header.classList.toggle("menu-open", open);
        menu.setAttribute("aria-expanded", String(open));
      });
      document.addEventListener("keydown", function (e) {
        if (e.key === "Escape" && header.classList.contains("menu-open")) {
          header.classList.remove("menu-open"); menu.setAttribute("aria-expanded", "false"); menu.focus();
        }
      });
    }
  });
})();
