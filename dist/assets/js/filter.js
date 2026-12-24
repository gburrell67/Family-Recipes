/* Progressive-enhancement filter & sort for Old Halifax Kitchen.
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
