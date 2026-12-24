#!/usr/bin/env python3
"""
Static site generator for Old Halifax Kitchen (https://oldhalifaxkitchen.com).

Reads `recipes.json` (plus any preserved photo blocks and inline source links
from the legacy root `*.html` files) and generates a complete, crawlable,
zero-JS-required static publish directory at `dist/`.

Usage:
    python3 build_site.py
"""

from __future__ import annotations

import datetime as _dt
import html
import json
import pathlib
import re
import shutil
import unicodedata
import urllib.parse

SITE_URL = "https://oldhalifaxkitchen.com"
SITE_NAME = "Old Halifax Kitchen"
SITE_TAGLINE = (
    "A treasured collection of cherished family favorites, handwritten recipes, "
    "and timeless homemade classics."
)
MARIKO_URL = "https://kneadtoknowrecipes.com/"

ROOT = pathlib.Path(__file__).resolve().parent
DIST = ROOT / "dist"
RECIPES_JSON = ROOT / "recipes.json"
LEGACY_IMAGES_DIR = ROOT / "images"
STYLE_CSS = ROOT / "style.css"


def slugify(text: str) -> str:
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    text = text.lower()
    text = re.sub(r"['\u2019]", "", text)
    text = re.sub(r"[^a-z0-9]+", "-", text).strip("-")
    return text


def real_ingredients(ingredients: list[str]) -> list[str]:
    return [
        i.strip()
        for i in ingredients
        if not re.match(r"^-{2,3}.+-{2,3}$", i.strip())
    ]


def make_snippet(r: dict) -> str:
    if r.get("snippet"):
        return r["snippet"]
    items = real_ingredients(r.get("ingredients") or [])
    if len(items) <= 4:
        return ", ".join(items)
    rem = len(items) - 4
    noun = "ingredient" if rem == 1 else "ingredients"
    return ", ".join(items[:4]) + f", and {rem} more {noun}..."


def extract_legacy_extras(filename: str) -> tuple[str, list[str], str | None]:
    """Return (media_html, image_filenames, instructions_html_if_has_link)."""
    legacy_path = ROOT / filename
    if not legacy_path.exists():
        return "", [], None

    txt = legacy_path.read_text(encoding="utf-8")
    media_parts: list[str] = []
    image_files: list[str] = []

    for m in re.finditer(r'<figure class="recipe-photo">.*?</figure>', txt, re.S):
        block = m.group(0)
        for img_m in re.finditer(r'src="images/([^"]+)"', block):
            image_files.append(img_m.group(1))
        block = re.sub(r'src="images/([^"]+)"', r'src="/images/recipes/\1"', block)
        media_parts.append(block)

    for m in re.finditer(r'<div class="recipe-photo-grid">.*?</div>', txt, re.S):
        block = m.group(0)
        for img_m in re.finditer(r'src="images/([^"]+)"', block):
            image_files.append(img_m.group(1))
        block = re.sub(r'src="images/([^"]+)"', r'src="/images/recipes/\1"', block)
        media_parts.append(block)

    inst_html: str | None = None
    inst_m = re.search(r'<div class="instructions">(.*?)</div>', txt, re.S)
    if inst_m and "<a " in inst_m.group(1):
        inst_html = inst_m.group(1)

    return "\n\n    ".join(media_parts), image_files, inst_html


def render_top_nav(active: str = "") -> str:
    items = [
        ("home", "/", "Home"),
        ("recipes", "/recipes/", "All Recipes"),
        ("about", "/about/", "About"),
        ("contact", "/contact/", "Contact"),
    ]
    links = []
    for key, href, label in items:
        cls = ' class="is-active"' if key == active else ""
        links.append(f'<a href="{href}"{cls}>{html.escape(label)}</a>')
    return (
        '<header class="ohk-topnav" role="banner">\n'
        '  <div class="ohk-topnav-inner">\n'
        f'    <a href="/" class="ohk-brand">{SITE_NAME}</a>\n'
        '    <nav class="ohk-navlinks" aria-label="Primary navigation">\n'
        f'      {" ".join(links)}\n'
        '    </nav>\n'
        '  </div>\n'
        '</header>'
    )


def render_footer() -> str:
    year = _dt.date.today().year
    return (
        '<footer class="site-footer">\n'
        '  <nav class="ohk-footer-nav" aria-label="Footer navigation">\n'
        '    <a href="/">Home</a>\n'
        '    <a href="/recipes/">All Recipes</a>\n'
        '    <a href="/about/">About</a>\n'
        '    <a href="/contact/">Contact</a>\n'
        '    <a href="/privacy-policy/">Privacy Policy</a>\n'
        f'    <a href="{MARIKO_URL}" target="_blank" rel="noopener noreferrer">Mariko\'s Family Recipes</a>\n'
        '  </nav>\n'
        f'  <p>&copy; {year} {SITE_NAME} &bull; Heirloom Family Recipe Collection</p>\n'
        '</footer>'
    )


def render_page_shell(
    *,
    title: str,
    description: str,
    canonical_path: str,
    body_html: str,
    og_type: str = "website",
    og_image: str | None = None,
    json_ld: dict | None = None,
    extra_scripts: str = "",
) -> str:
    canonical = f"{SITE_URL}{canonical_path}"
    desc_esc = html.escape(description, quote=True)
    title_esc = html.escape(title, quote=True)
    og_img_tag = (
        f'\n  <meta property="og:image" content="{html.escape(og_image, quote=True)}">'
        if og_image
        else ""
    )
    ld_tag = ""
    if json_ld is not None:
        ld_json = json.dumps(json_ld, ensure_ascii=False, indent=2).replace("</", "<\\/")
        ld_tag = f'\n  <script type="application/ld+json">\n{ld_json}\n  </script>'

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{title_esc}</title>
  <meta name="description" content="{desc_esc}">
  <link rel="canonical" href="{html.escape(canonical, quote=True)}">
  <meta property="og:type" content="{og_type}">
  <meta property="og:site_name" content="{SITE_NAME}">
  <meta property="og:title" content="{title_esc}">
  <meta property="og:description" content="{desc_esc}">
  <meta property="og:url" content="{html.escape(canonical, quote=True)}">{og_img_tag}
  <link rel="stylesheet" href="/assets/css/styles.css">{ld_tag}
</head>
<body>
{body_html}{extra_scripts}
</body>
</html>
"""


def build_recipe_card(r: dict) -> str:
    title = r["title"]
    cat = r["category"]
    cat_slug = r["_cat_slug"]
    slug = r["_slug"]
    ing_list = real_ingredients(r.get("ingredients") or [])
    count = len(ing_list)
    count_label = "1 ingredient" if count == 1 else f"{count} ingredients"
    snippet = make_snippet(r)
    source = r.get("source") or ""
    search_blob = " ".join(
        [
            title,
            cat,
            source,
            " ".join(ing_list),
            r.get("instructions") or "",
        ]
    ).lower()

    return (
        f'<a href="/recipes/{slug}/" class="recipe-card-item"'
        f' data-title="{html.escape(title.lower(), quote=True)}"'
        f' data-category="{html.escape(cat, quote=True)}"'
        f' data-category-slug="{html.escape(cat_slug, quote=True)}"'
        f' data-source="{html.escape(source.lower(), quote=True)}"'
        f' data-ingredients="{count}"'
        f' data-search="{html.escape(search_blob, quote=True)}">\n'
        '  <div class="card-top">\n'
        '    <div class="card-badges">\n'
        f'      <span class="card-category">{html.escape(cat)}</span>\n'
        '    </div>\n'
        f'    <h2 class="card-title">{html.escape(title)}</h2>\n'
        f'    <div class="card-snippet">{html.escape(snippet)}</div>\n'
        '  </div>\n'
        '  <div class="card-bottom">\n'
        f'    <span class="card-ingredients-count">{count_label}</span>\n'
        '    <span class="card-cta">View Recipe &rarr;</span>\n'
        '  </div>\n'
        '</a>'
    )


def build_css() -> str:
    base = STYLE_CSS.read_text(encoding="utf-8") if STYLE_CSS.exists() else ""
    extra = """

/* ==========================================================================
   Old Halifax Kitchen — Multi-Page Navigation, Trust Pages & Directory
   ========================================================================== */

.ohk-topnav {
  max-width: 1040px;
  margin: 0 auto 20px;
  padding: 10px 4px;
  border-bottom: 1px solid var(--border-light);
}

.ohk-topnav-inner {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 16px;
  flex-wrap: wrap;
}

.ohk-brand {
  font-family: var(--font-serif);
  font-size: 1.25rem;
  font-weight: 700;
  color: var(--text-main);
  text-decoration: none;
  letter-spacing: -0.2px;
}

.ohk-brand:hover {
  color: var(--accent);
}

.ohk-navlinks {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
  align-items: center;
}

.ohk-navlinks a {
  color: var(--text-muted);
  text-decoration: none;
  font-size: 0.92rem;
  font-weight: 600;
  padding: 6px 12px;
  border-radius: var(--radius-full);
  transition: var(--transition);
}

.ohk-navlinks a:hover,
.ohk-navlinks a.is-active {
  color: var(--accent);
  background: var(--bg-badge);
}

.breadcrumbs {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px;
  font-size: 0.88rem;
  color: var(--text-muted);
}

.breadcrumbs a {
  color: var(--accent);
  text-decoration: none;
  font-weight: 600;
}

.breadcrumbs a:hover {
  text-decoration: underline;
}

.ohk-footer-nav {
  display: flex;
  justify-content: center;
  flex-wrap: wrap;
  gap: 14px;
  margin-bottom: 10px;
}

.ohk-footer-nav a {
  color: var(--text-muted);
  text-decoration: none;
  font-size: 0.9rem;
  font-weight: 500;
}

.ohk-footer-nav a:hover {
  color: var(--accent);
  text-decoration: underline;
}

.directory-section {
  background: var(--bg-card);
  border: 1px solid var(--border-light);
  border-radius: var(--radius-md);
  padding: 24px 28px;
  margin-bottom: 22px;
  box-shadow: var(--shadow-sm);
}

.directory-section h2 {
  margin-top: 0;
  justify-content: space-between;
  align-items: baseline;
}

.directory-section h2 a {
  color: var(--text-main);
  text-decoration: none;
}

.directory-section h2 a:hover {
  color: var(--accent);
}

.directory-count {
  font-family: var(--font-sans);
  font-size: 0.85rem;
  font-weight: 500;
  color: var(--text-muted);
}

.directory-list {
  list-style: none;
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(230px, 1fr));
  gap: 8px 18px;
  margin-top: 12px;
}

.directory-list a {
  color: var(--accent);
  text-decoration: none;
  font-weight: 500;
}

.directory-list a:hover {
  text-decoration: underline;
  color: var(--accent-hover);
}

.prose-card {
  max-width: 720px;
  margin: 0 auto;
  background: var(--bg-card);
  border: 1px solid var(--border-light);
  border-radius: var(--radius-md);
  box-shadow: var(--shadow-md);
  padding: 40px;
}

.prose-card h1 {
  text-transform: none;
  margin-bottom: 16px;
}

.prose-card p {
  margin-bottom: 16px;
  color: #382c23;
}

.prose-card ul {
  margin: 0 0 18px 22px;
  color: #382c23;
}

.prose-card li {
  margin-bottom: 8px;
}

.ohk-form {
  display: flex;
  flex-direction: column;
  gap: 16px;
  margin-top: 20px;
}

.ohk-form label {
  display: flex;
  flex-direction: column;
  gap: 6px;
  font-weight: 600;
  font-size: 0.92rem;
  color: var(--text-main);
}

.ohk-form input,
.ohk-form textarea {
  font-family: var(--font-sans);
  font-size: 1rem;
  padding: 10px 14px;
  border: 1px solid var(--border-light);
  border-radius: var(--radius-sm);
  background: var(--bg-page);
  color: var(--text-main);
}

.ohk-form input:focus,
.ohk-form textarea:focus {
  outline: none;
  border-color: var(--accent);
  box-shadow: 0 0 0 3px rgba(156, 82, 43, 0.12);
}

.ohk-form button[type="submit"] {
  align-self: flex-start;
  background: var(--accent);
  color: #fff;
  border: none;
  border-radius: var(--radius-full);
  padding: 10px 24px;
  font-size: 0.95rem;
  font-weight: 600;
  cursor: pointer;
  transition: var(--transition);
}

.ohk-form button[type="submit"]:hover {
  background: var(--accent-hover);
  transform: translateY(-1px);
}

.hidden-field {
  display: none !important;
}

@media print {
  .ohk-topnav,
  .ohk-footer-nav {
    display: none !important;
  }
}
"""
    return base + extra


def build_filter_js() -> str:
    return """/* Progressive-enhancement filter & sort for Old Halifax Kitchen.
 * Operates directly on pre-rendered static DOM cards inside #recipe-grid,
 * so every recipe link works even when JavaScript is disabled.
 */
(function () {
  var grid = document.getElementById('recipe-grid');
  if (!grid) return;

  var cards = Array.prototype.slice.call(grid.querySelectorAll('.recipe-card-item'));
  var searchInput = document.getElementById('search-input');
  var searchClear = document.getElementById('search-clear');
  var filterBar = document.getElementById('category-filters');
  var sortSelect = document.getElementById('sort-select');
  var resultsCount = document.getElementById('results-count');
  var resetBtn = document.getElementById('reset-filters');
  var emptyState = document.getElementById('empty-state');

  var currentCategory = 'ALL';
  var searchQuery = '';
  var total = cards.length;

  function apply() {
    var q = searchQuery.trim().toLowerCase();
    var sortVal = sortSelect ? sortSelect.value : 'alpha-asc';

    var sorted = cards.slice().sort(function (a, b) {
      var ta = a.getAttribute('data-title') || '';
      var tb = b.getAttribute('data-title') || '';
      var ca = a.getAttribute('data-category') || '';
      var cb = b.getAttribute('data-category') || '';
      var ia = parseInt(a.getAttribute('data-ingredients') || '0', 10);
      var ib = parseInt(b.getAttribute('data-ingredients') || '0', 10);

      if (sortVal === 'alpha-asc') return ta.localeCompare(tb);
      if (sortVal === 'alpha-desc') return tb.localeCompare(ta);
      if (sortVal === 'category') return ca.localeCompare(cb) || ta.localeCompare(tb);
      if (sortVal === 'ingredients-asc') return ia - ib || ta.localeCompare(tb);
      if (sortVal === 'ingredients-desc') return ib - ia || ta.localeCompare(tb);
      return 0;
    });

    var visible = 0;
    var frag = document.createDocumentFragment();
    sorted.forEach(function (card) {
      var catSlug = card.getAttribute('data-category-slug') || '';
      var blob = card.getAttribute('data-search') || '';
      var okCat = currentCategory === 'ALL' || catSlug === currentCategory;
      var okSearch = !q || blob.indexOf(q) !== -1;
      if (okCat && okSearch) {
        card.style.display = '';
        visible += 1;
      } else {
        card.style.display = 'none';
      }
      frag.appendChild(card);
    });
    grid.appendChild(frag);

    if (searchClear) searchClear.style.display = searchQuery ? 'block' : 'none';
    if (resetBtn) resetBtn.style.display = (currentCategory !== 'ALL' || q.length > 0) ? 'inline-flex' : 'none';
    if (emptyState) emptyState.style.display = visible === 0 ? 'block' : 'none';

    if (resultsCount) {
      if (visible === total && currentCategory === 'ALL' && !q) {
        resultsCount.textContent = 'Showing all ' + total + ' recipes';
      } else if (visible === 0) {
        resultsCount.textContent = 'No recipes found';
      } else {
        resultsCount.textContent = 'Showing ' + visible + ' of ' + total + ' recipes';
      }
    }
  }

  function resetAll() {
    currentCategory = 'ALL';
    searchQuery = '';
    if (searchInput) searchInput.value = '';
    if (sortSelect) sortSelect.value = 'alpha-asc';
    if (filterBar) {
      filterBar.querySelectorAll('.filter-btn').forEach(function (b) {
        b.classList.toggle('active', b.getAttribute('data-category') === 'ALL');
      });
    }
    apply();
    if (searchInput) searchInput.focus();
  }

  if (filterBar) {
    filterBar.querySelectorAll('.filter-btn').forEach(function (btn) {
      btn.addEventListener('click', function (e) {
        e.preventDefault();
        currentCategory = btn.getAttribute('data-category') || 'ALL';
        filterBar.querySelectorAll('.filter-btn').forEach(function (b) {
          b.classList.remove('active');
        });
        btn.classList.add('active');
        apply();
      });
    });
  }

  var timer;
  if (searchInput) {
    searchInput.addEventListener('input', function (e) {
      clearTimeout(timer);
      timer = setTimeout(function () {
        searchQuery = e.target.value;
        apply();
      }, 100);
    });
  }

  if (searchClear) {
    searchClear.addEventListener('click', function () {
      searchQuery = '';
      if (searchInput) searchInput.value = '';
      apply();
      if (searchInput) searchInput.focus();
    });
  }

  if (sortSelect) sortSelect.addEventListener('change', apply);
  if (resetBtn) resetBtn.addEventListener('click', resetAll);
  var emptyReset = document.getElementById('empty-reset-btn');
  if (emptyReset) emptyReset.addEventListener('click', resetAll);
})();
"""


def main() -> None:
    recipes = json.loads(RECIPES_JSON.read_text(encoding="utf-8"))

    # Assign unique permanent slugs
    seen_slugs: set[str] = set()
    categories: dict[str, list[dict]] = {}
    cat_names: dict[str, str] = {}

    for r in recipes:
        slug = slugify(r["title"])
        assert slug not in seen_slugs, f"Duplicate recipe slug: {slug}"
        seen_slugs.add(slug)
        r["_slug"] = slug

        cat_slug = slugify(r["category"])
        r["_cat_slug"] = cat_slug
        cat_names[cat_slug] = r["category"]
        categories.setdefault(cat_slug, []).append(r)

    recipes.sort(key=lambda r: r["title"].lower())
    for lst in categories.values():
        lst.sort(key=lambda r: r["title"].lower())

    sorted_cat_slugs = sorted(categories.keys(), key=lambda s: cat_names[s].lower())

    # Clean dist/
    if DIST.exists():
        shutil.rmtree(DIST)
    (DIST / "assets" / "css").mkdir(parents=True)
    (DIST / "assets" / "js").mkdir(parents=True)
    (DIST / "images" / "recipes").mkdir(parents=True)

    # Copy CSS, JS, and images
    (DIST / "assets" / "css" / "styles.css").write_text(build_css(), encoding="utf-8")
    (DIST / "assets" / "js" / "filter.js").write_text(build_filter_js(), encoding="utf-8")

    copied_images = 0
    if LEGACY_IMAGES_DIR.exists():
        for img in sorted(LEGACY_IMAGES_DIR.iterdir()):
            if img.is_file() and not img.name.startswith("."):
                shutil.copy2(img, DIST / "images" / "recipes" / img.name)
                copied_images += 1

    # Track all canonical URLs for sitemap.xml and redirects
    sitemap_paths: list[str] = ["/", "/recipes/", "/about/", "/contact/", "/privacy-policy/"]
    redirects: list[str] = []

    # 1. Individual recipe pages: /recipes/<slug>/index.html
    for r in recipes:
        slug = r["_slug"]
        cat = r["category"]
        cat_slug = r["_cat_slug"]
        source = r.get("source") or "Family Recipe"
        source_display = (
            source if source.lower().startswith("from ") else f"From {source}'s Kitchen"
        )
        if source in ("Traditional Recipe", "Barcelona Cooking", "New Orleans School of Cooking"):
            source_display = f"Source: {source}"

        media_html, image_files, inst_override = extract_legacy_extras(r["filename"])
        media_block = f"\n    {media_html}\n" if media_html else ""

        ing_lines = []
        for item in r.get("ingredients") or []:
            if item.startswith("--- ") and item.endswith(" ---"):
                sec = html.escape(item[4:-4], quote=True)
                ing_lines.append(
                    f'        <li class="ingredient-section-header"><strong>{sec}</strong></li>'
                )
            else:
                ing_lines.append(f"        <li>{html.escape(item, quote=True)}</li>")
        ing_html = "\n".join(ing_lines)

        if inst_override is not None:
            inst_html = inst_override
        else:
            inst_html = (
                html.escape(r.get("instructions") or "", quote=True)
                .replace("\n\n", "<br><br>")
                .replace("\n", "<br>")
            )

        canonical_path = f"/recipes/{slug}/"
        sitemap_paths.append(canonical_path)

        # 301 redirect from legacy root *.html URL
        legacy_fname = r["filename"]
        encoded_fname = urllib.parse.quote(legacy_fname)
        if encoded_fname != legacy_fname:
            redirects.append(f"/{encoded_fname} {canonical_path} 301")
        else:
            redirects.append(f"/{legacy_fname} {canonical_path} 301")

        # Schema.org Recipe JSON-LD
        inst_steps = [
            {"@type": "HowToStep", "text": para.strip()}
            for para in re.split(r"\n\s*\n", (r.get("instructions") or "").strip())
            if para.strip() and not para.strip().lower().startswith("source:")
        ]
        ld: dict = {
            "@context": "https://schema.org",
            "@type": "Recipe",
            "name": r["title"],
            "recipeCategory": cat,
            "author": {"@type": "Person", "name": source},
            "recipeIngredient": real_ingredients(r.get("ingredients") or []),
            "url": f"{SITE_URL}{canonical_path}",
        }
        if inst_steps:
            ld["recipeInstructions"] = inst_steps
        og_img = None
        if image_files:
            og_img = f"{SITE_URL}/images/recipes/{image_files[0]}"
            ld["image"] = [f"{SITE_URL}/images/recipes/{f}" for f in image_files]

        body = f"""{render_top_nav("recipes")}

  <nav class="site-nav" aria-label="Breadcrumb">
    <div class="breadcrumbs">
      <a href="/">Home</a> <span aria-hidden="true">/</span>
      <a href="/recipes/">Recipes</a> <span aria-hidden="true">/</span>
      <a href="/categories/{cat_slug}/">{html.escape(cat)}</a>
    </div>
    <div class="nav-actions">
      <button type="button" onclick="window.print()" class="btn-action" title="Print this recipe">🖨️ Print Recipe</button>
    </div>
  </nav>

  <main class="recipe-container">
    <header class="recipe-header">
      <a href="/categories/{cat_slug}/" class="category" style="text-decoration:none;">{html.escape(cat)}</a>
      <h1>{html.escape(r["title"])}</h1>
      <div class="recipe-meta">{html.escape(source_display)}</div>
    </header>
{media_block}
    <section class="recipe-section">
      <h3>Ingredients</h3>
      <ul class="ingredients-list">
{ing_html}
      </ul>
    </section>

    <section class="recipe-section">
      <h3>Instructions &amp; Notes</h3>
      <div class="instructions">{inst_html}</div>
    </section>

    <footer class="recipe-footer">
      <p><a href="/recipes/" style="color:var(--accent);text-decoration:none;">&larr; Browse all recipes</a> &bull; {SITE_NAME}</p>
    </footer>
  </main>

  <div class="index-container" style="margin-top:24px;">
    {render_footer()}
  </div>"""

        out_dir = DIST / "recipes" / slug
        out_dir.mkdir(parents=True)
        (out_dir / "index.html").write_text(
            render_page_shell(
                title=f"{r['title']} — {SITE_NAME}",
                description=make_snippet(r),
                canonical_path=canonical_path,
                body_html=body,
                og_type="article",
                og_image=og_img,
                json_ld=ld,
            ),
            encoding="utf-8",
        )

    # 2. Category pages: /categories/<cat-slug>/index.html
    for cat_slug in sorted_cat_slugs:
        cat_name = cat_names[cat_slug]
        cat_recipes = categories[cat_slug]
        canonical_path = f"/categories/{cat_slug}/"
        sitemap_paths.append(canonical_path)
        cards_html = "\n".join(build_recipe_card(r) for r in cat_recipes)

        body = f"""{render_top_nav("recipes")}
  <div class="index-container">
    <header class="site-hero">
      <span class="brand-pill">Category</span>
      <h1>{html.escape(cat_name)}</h1>
      <p class="tagline">{len(cat_recipes)} {'recipe' if len(cat_recipes) == 1 else 'recipes'} in {html.escape(cat_name)} from {SITE_NAME}.</p>
      <div class="hero-links">
        <a href="/recipes/" class="hero-link-pill">&larr; All Categories</a>
      </div>
    </header>

    <main class="recipe-grid">
      {cards_html}
    </main>

    {render_footer()}
  </div>"""

        out_dir = DIST / "categories" / cat_slug
        out_dir.mkdir(parents=True)
        (out_dir / "index.html").write_text(
            render_page_shell(
                title=f"{cat_name} Recipes — {SITE_NAME}",
                description=f"Browse {len(cat_recipes)} {cat_name} recipes from {SITE_NAME}.",
                canonical_path=canonical_path,
                body_html=body,
            ),
            encoding="utf-8",
        )

    # 3. Full crawlable directory: /recipes/index.html
    jump_links = "\n        ".join(
        f'<a href="/categories/{cs}/" class="filter-btn" style="text-decoration:none;">'
        f"{html.escape(cat_names[cs])} ({len(categories[cs])})</a>"
        for cs in sorted_cat_slugs
    )
    sections_html = []
    for cs in sorted_cat_slugs:
        cn = cat_names[cs]
        lst = categories[cs]
        li_items = "\n        ".join(
            f'<li><a href="/recipes/{r["_slug"]}/">{html.escape(r["title"])}</a></li>'
            for r in lst
        )
        sections_html.append(
            f"""<section class="directory-section" id="{cs}">
      <h2><a href="/categories/{cs}/">{html.escape(cn)}</a> <span class="directory-count">{len(lst)} {'recipe' if len(lst) == 1 else 'recipes'}</span></h2>
      <ul class="directory-list">
        {li_items}
      </ul>
    </section>"""
        )

    dir_body = f"""{render_top_nav("recipes")}
  <div class="index-container">
    <header class="site-hero">
      <span class="brand-pill">Complete Index</span>
      <h1>All Recipes</h1>
      <p class="tagline">Browse all {len(recipes)} family recipes grouped by category.</p>
    </header>

    <section class="controls-panel" aria-label="Browse by category">
      <nav class="category-filter-bar" aria-label="Recipe categories">
        {jump_links}
      </nav>
    </section>

    <main>
      {"".join(sections_html)}
    </main>

    {render_footer()}
  </div>"""

    (DIST / "recipes").mkdir(parents=True, exist_ok=True)
    (DIST / "recipes" / "index.html").write_text(
        render_page_shell(
            title=f"All Recipes — {SITE_NAME}",
            description=f"Complete directory of all {len(recipes)} family recipes at {SITE_NAME}, grouped by category.",
            canonical_path="/recipes/",
            body_html=dir_body,
        ),
        encoding="utf-8",
    )

    # 4. Homepage: /index.html (every recipe pre-rendered in plain HTML)
    filter_buttons = [
        f'<button type="button" class="filter-btn active" data-category="ALL">All ({len(recipes)})</button>'
    ]
    for cs in sorted_cat_slugs:
        filter_buttons.append(
            f'<button type="button" class="filter-btn" data-category="{cs}">'
            f"{html.escape(cat_names[cs])} ({len(categories[cs])})</button>"
        )
    all_cards_html = "\n      ".join(build_recipe_card(r) for r in recipes)

    home_body = f"""{render_top_nav("home")}
  <div class="index-container">
    <header class="site-hero">
      <span class="brand-pill">Heirloom Cookbook</span>
      <h1>{SITE_NAME}</h1>
      <p class="tagline">{html.escape(SITE_TAGLINE)}</p>
      <div class="hero-links">
        <a href="/recipes/" class="hero-link-pill">📚 Browse by Category</a>
        <a href="{MARIKO_URL}" target="_blank" rel="noopener noreferrer" class="hero-link-pill">
          📖 Mariko's Family Recipes (Knead to Know) &rarr;
        </a>
      </div>
    </header>

    <section class="controls-panel" aria-label="Search and filter recipes">
      <div class="search-and-sort-bar">
        <div class="search-box-wrapper">
          <span class="search-icon" aria-hidden="true">🔍</span>
          <input
            type="search"
            id="search-input"
            class="search-input"
            placeholder="Search by recipe name or ingredient (e.g., rhubarb, cinnamon, pecans, chicken, beef)..."
            aria-label="Search recipes"
            autocomplete="off"
          >
          <button type="button" id="search-clear" class="search-clear-btn" aria-label="Clear search" title="Clear search" style="display:none;">✕</button>
        </div>

        <div class="sort-wrapper">
          <label for="sort-select" class="sort-label">Sort by:</label>
          <select id="sort-select" class="sort-select" aria-label="Sort recipes">
            <option value="alpha-asc" selected>Alphabetical (A → Z)</option>
            <option value="alpha-desc">Alphabetical (Z → A)</option>
            <option value="category">Category</option>
            <option value="ingredients-asc">Fewest Ingredients</option>
            <option value="ingredients-desc">Most Ingredients</option>
          </select>
        </div>
      </div>

      <nav class="category-filter-bar" id="category-filters" aria-label="Recipe categories">
        {"".join(filter_buttons)}
      </nav>
    </section>

    <div class="results-meta">
      <div class="results-count" id="results-count">Showing all {len(recipes)} recipes</div>
      <button type="button" id="reset-filters" class="btn-action" style="display:none; padding:4px 12px; font-size:0.8rem;">Reset Filters</button>
    </div>

    <main class="recipe-grid" id="recipe-grid" aria-live="polite">
      {all_cards_html}
    </main>

    <div class="empty-state" id="empty-state" style="display:none; margin-top:20px;">
      <div class="empty-state-icon">🍳</div>
      <h3>No recipes found</h3>
      <p>We couldn't find any recipes matching your current search or category filter.</p>
      <button type="button" class="btn-reset" id="empty-reset-btn">Reset All Filters</button>
    </div>

    {render_footer()}
  </div>"""

    (DIST / "index.html").write_text(
        render_page_shell(
            title=f"{SITE_NAME} — Heirloom Family Recipes",
            description=SITE_TAGLINE,
            canonical_path="/",
            body_html=home_body,
            extra_scripts='\n  <script src="/assets/js/filter.js" defer></script>',
        ),
        encoding="utf-8",
    )

    # 5. Trust pages: About, Contact, Privacy Policy
    about_body = f"""{render_top_nav("about")}
  <main class="prose-card">
    <h1>About {SITE_NAME}</h1>
    <p>{SITE_NAME} is a digital home for the Burrell family cookbook — gathering handwritten recipe cards, spiral-bound clippings, and favorite meals passed down across generations in Nova Scotia and beyond.</p>
    <p>Most recipes come directly from Mum, Nana (Doris Patterson), Dad, siblings, relatives, and close family friends. Where a dish was adapted from a published chef, cooking school, or food blog, we rewrite the instructions in our own words and credit the original creator with a link whenever available.</p>
    <p>You can also visit our sister collection, <a href="{MARIKO_URL}" target="_blank" rel="noopener noreferrer" style="color:var(--accent);font-weight:600;">Mariko's Family Recipes (Knead to Know)</a>.</p>
    <p><a href="/recipes/" style="color:var(--accent);font-weight:600;">&larr; Browse all {len(recipes)} recipes</a></p>
  </main>
  <div class="index-container" style="margin-top:28px;">
    {render_footer()}
  </div>"""
    (DIST / "about").mkdir()
    (DIST / "about" / "index.html").write_text(
        render_page_shell(
            title=f"About — {SITE_NAME}",
            description=f"The story behind {SITE_NAME} and our heirloom family recipe collection.",
            canonical_path="/about/",
            body_html=about_body,
        ),
        encoding="utf-8",
    )

    contact_body = f"""{render_top_nav("contact")}
  <main class="prose-card">
    <h1>Contact</h1>
    <p>Have a question about a recipe, spotted a typo on an old handwritten card, or want to share a family variation? Send us a note using the form below.</p>
    <form name="contact" method="POST" data-netlify="true" netlify-honeypot="bot-field" class="ohk-form">
      <input type="hidden" name="form-name" value="contact">
      <p class="hidden-field">
        <label>Don't fill this out if you're human: <input name="bot-field"></label>
      </p>
      <label>
        Name
        <input type="text" name="name" required autocomplete="name">
      </label>
      <label>
        Email
        <input type="email" name="email" required autocomplete="email">
      </label>
      <label>
        Message
        <textarea name="message" rows="5" required></textarea>
      </label>
      <button type="submit">Send Message</button>
    </form>
  </main>
  <div class="index-container" style="margin-top:28px;">
    {render_footer()}
  </div>"""
    (DIST / "contact").mkdir()
    (DIST / "contact" / "index.html").write_text(
        render_page_shell(
            title=f"Contact — {SITE_NAME}",
            description=f"Get in touch with {SITE_NAME}.",
            canonical_path="/contact/",
            body_html=contact_body,
        ),
        encoding="utf-8",
    )

    today = _dt.date.today().isoformat()
    privacy_body = f"""{render_top_nav("")}
  <main class="prose-card">
    <h1>Privacy Policy</h1>
    <p><em>Last updated: {today}</em></p>
    <p>{SITE_NAME} ({SITE_URL}) respects your privacy. This policy explains what information may be collected when you visit this site.</p>
    <ul>
      <li><strong>Basic Hosting Logs:</strong> Our hosting provider (Netlify) may automatically collect standard technical information such as IP address, browser type, and pages visited to keep the site reliable and secure.</li>
      <li><strong>Contact Form:</strong> If you submit the contact form, we use the name, email, and message you provide solely to respond to your inquiry.</li>
      <li><strong>Cookies &amp; Advertising:</strong> If third-party advertising or analytics services (such as Google AdSense, Journey, Raptive, or affiliate links) are enabled on this site, those partners may use cookies or similar technologies to serve and measure ads. You can manage or disable cookies through your browser settings or the relevant provider's opt-out tools.</li>
      <li><strong>External Links:</strong> Recipe pages occasionally link to external websites for source credit or related collections. We are not responsible for the privacy practices of those external sites.</li>
    </ul>
    <p>If you have any questions about this policy, please reach out via our <a href="/contact/" style="color:var(--accent);font-weight:600;">contact page</a>.</p>
  </main>
  <div class="index-container" style="margin-top:28px;">
    {render_footer()}
  </div>"""
    (DIST / "privacy-policy").mkdir()
    (DIST / "privacy-policy" / "index.html").write_text(
        render_page_shell(
            title=f"Privacy Policy — {SITE_NAME}",
            description=f"Privacy policy for {SITE_NAME}.",
            canonical_path="/privacy-policy/",
            body_html=privacy_body,
        ),
        encoding="utf-8",
    )

    # 6. _headers
    headers_txt = """/images/*
  Cache-Control: public, max-age=31536000, immutable
/assets/*
  Cache-Control: public, max-age=31536000, immutable
/*
  Content-Security-Policy: upgrade-insecure-requests
"""
    (DIST / "_headers").write_text(headers_txt, encoding="utf-8")

    # 7. _redirects (301 from legacy /*.html to /recipes/<slug>/)
    (DIST / "_redirects").write_text("\n".join(redirects) + "\n", encoding="utf-8")

    # 8. robots.txt
    (DIST / "robots.txt").write_text(
        f"User-agent: *\nAllow: /\n\nSitemap: {SITE_URL}/sitemap.xml\n",
        encoding="utf-8",
    )

    # 9. sitemap.xml
    url_entries = "\n".join(
        f"  <url>\n    <loc>{SITE_URL}{path}</loc>\n    <lastmod>{today}</lastmod>\n  </url>"
        for path in sitemap_paths
    )
    sitemap_xml = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        f"{url_entries}\n"
        "</urlset>\n"
    )
    (DIST / "sitemap.xml").write_text(sitemap_xml, encoding="utf-8")

    print(
        f"Built dist/ successfully:\n"
        f"  - Recipes:    {len(recipes)}\n"
        f"  - Categories: {len(sorted_cat_slugs)}\n"
        f"  - Images:     {copied_images}\n"
        f"  - Redirects:  {len(redirects)}\n"
        f"  - Sitemap:    {len(sitemap_paths)} URLs"
    )


if __name__ == "__main__":
    main()
