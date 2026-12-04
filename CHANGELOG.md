# Changelog

## [Unreleased]

- `scripts/screenshots.py` takes the README's screenshots from the running app with headless Chrome; the README
  now also shows the US imports page. The shipment worksheet has an anchor (`#worksheet`).
- `scripts/results.py` prints the README's findings from the stored data, including a check of the every-origin
  model against recorded 2024 to 2025 imports (rank correlation -0.018; 32 of 57 origins in the right direction).
- A "US imports" page shows what the US recorded importing from each partner in two years from 2022 to 2025 (IMF
  trade statistics), with the change and the share of the total, and a CSV export; country pages show the same figures.
