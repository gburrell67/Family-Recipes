# Family Recipes Repository (`gburrell67/Family-Recipes`)

## Netlify Credit Conservation (Required)
- **Batch updates locally:** Do **not** run `git push` after every individual recipe, attribution, or photo change. Stage or leave edits local and push only once when the user explicitly asks to publish/push a batch.
- **Skip unnecessary Netlify builds:** When committing/pushing changes that only touch files not used by the live Netlify site (e.g., `AGENTS.md`, Python helper scripts, backups, notes, or drafts), include `[skip ci]` or `[skip netlify]` in the commit message so Netlify ignores the push.
  - Files used by the live site: `index.html`, `style.css`, `recipes.json`, `recipes-data.js`, individual `*.html` recipe pages, and `images/`.

## Standard Update Workflow
- Keep `recipes.json` and `recipes-data.js` (`window.__RECIPES_FALLBACK__ = ...;`) in sync whenever adding or modifying recipes, titles, categories, sources, or instructions.
- Preserve existing attribution conventions (`From <Name>'s Kitchen`).
