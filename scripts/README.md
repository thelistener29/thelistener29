# Profile card generator

One script renders every visual block in the profile README as a self-contained,
animated SVG. GitHub strips `<script>` from README HTML, but an SVG shown through
`<img>` keeps its own `<style>` block, so all the motion lives inside each card.

## Files

| Path | Purpose |
| --- | --- |
| `render_readme_cards.py` | Renders `cards/hero.svg`, `heatmap.svg`, `activity.svg`, `reverse.svg`, `secure.svg`, `research.svg`, `repo.svg` |
| `fetch_contributions.py` | Refreshes `data/contributions.json` from the public contributions API (falls back to GitHub GraphQL with `GH_TOKEN`) |
| `fonts/jetbrains-mono-latin.woff2` | ASCII subset of JetBrains Mono (variable weight, ~9 KB), embedded as a base64 data URI |
| `data/contributions.json` | Daily contribution calendar consumed by the renderer |

## Local use

```bash
python3 scripts/fetch_contributions.py          # optional: pull fresh data
python3 scripts/render_readme_cards.py          # animated cards
STATIC=1 python3 scripts/render_readme_cards.py # final frame, for screenshots
```

Open any generated file directly in a browser to preview it. With `STATIC=1`,
the `card static` root class disables every animation and shows the numbers at
their final values, which makes headless screenshots deterministic.

## Customising

- **Theme colours** — the constants at the top of `render_readme_cards.py`
  (`CRIMSON`, `RED`, `AMBER`, `CYAN`, `HEAT`, etc.).
- **Copy, links, tile stats** — the `BADGE`, `TILES` and card functions in the
  same file.
- **Font** — replace `fonts/jetbrains-mono-latin.woff2`. To regenerate a subset:

  ```bash
  pyftsubset JetBrainsMono.woff2 \
    --output-file=scripts/fonts/jetbrains-mono-latin.woff2 \
    --flavor=woff2 \
    --unicodes="U+0020-007E,U+00B7,U+2013-2014,U+2022,U+2190-2193,U+2588,U+2591,U+2593,U+25A0,U+25CF" \
    --layout-features='' --no-hinting --notdef-glyph --notdef-outline
  ```

## Motion

Every entrance uses a CSS keyframe with `animation-fill-mode: both`, so the
default (un-animated) state is always the finished frame. A
`@media (prefers-reduced-motion: reduce)` block turns all animation off and
swaps the CSS count-up frames for the final number. The one SMIL gradient sweep
is hidden in the same cases, since CSS cannot disable SMIL directly.
