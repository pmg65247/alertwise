(function () {
  'use strict';

  var boot = window.__BOOT__ || { meta: {}, demos: [], alerts: [] };
  var alertsById = {};
  (boot.alerts || []).forEach(function (a) { alertsById[a.id] = a; });

  var SET_SLUG = { PAINS: 'pains', Brenk: 'brenk', NIH: 'nih' };
  var CAT_SLUG = {
    'Assay interference': 'assay',
    'Reactivity': 'reactivity',
    'Metabolic liability': 'metabolic',
    'Toxicity risk': 'toxicity'
  };
  var DEFAULT_VERDICT = 'Alerts are reasons to look closer, not proof that a compound is toxic or unsafe.';
  var ZERO_VERDICT = 'No alerts in this set is not a clean bill of health. It means these ' + (boot.meta.alert_total || 23) + ' patterns were not found.';

  var state = { requestId: 0, current: null, activeFilter: 'all', loading: false };
  var reduceMotion = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  function $(id) { return document.getElementById(id); }
  function norm(s) { return String(s || '').trim().toLowerCase().replace(/\s+/g, ' '); }
  function esc(value) {
    return String(value === null || value === undefined ? '' : value)
      .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;').replace(/'/g, '&#39;');
  }
  function fmt(n) { return Number(n || 0).toLocaleString('en-US'); }
  function pctText(p) {
    var value = Number(p || 0);
    return (value > 0 && value < 0.1 ? '<0.1' : value.toFixed(1)) + '%';
  }
  function sourceLinks(a) {
    if (a.set_url2) {
      var parts = String(a.set_source).split(';').map(function (s) { return s.trim(); }).filter(Boolean);
      var first = parts[0] || a.set_source;
      var second = parts.slice(1).join('; ') || 'second paper';
      return 'Sources: <a href="' + esc(a.set_url) + '" target="_blank" rel="noopener">' + esc(first) + ' &#8599;</a> and <a href="' + esc(a.set_url2) + '" target="_blank" rel="noopener">' + esc(second) + ' &#8599;</a>.';
    }
    return 'Pattern from <a href="' + esc(a.set_url) + '" target="_blank" rel="noopener">' + esc(a.set_source) + ' &#8599;</a>.';
  }
  function tagsMarkup(a, extra) {
    return '<span class="tag tag-set tag-' + SET_SLUG[a.set] + '">' + esc(a.set) + '</span>' +
      '<span class="tag tag-cat cat-' + (CAT_SLUG[a.category] || 'assay') + '">' + esc(a.category) + '</span>' +
      (extra || '');
  }
  function teachMarkup(a) {
    return '<div class="teach">' +
      '<div class="teach-row"><h4>What it is</h4><p>' + esc(a.what) + '</p></div>' +
      '<div class="teach-row"><h4>Why it can cause trouble</h4><p>' + esc(a.why) + '</p></div>' +
      '<div class="teach-row"><h4>What chemists usually change</h4><p>' + esc(a.change) + '</p></div>' +
      '</div>';
  }
  function examplesMarkup(a) {
    var chips = (a.examples || []).map(function (ex) {
      return '<button type="button" class="example-chip" data-example-query="' + esc(ex.query) + '" title="Scan ' + esc(ex.name) + '">' + esc(ex.name) + '</button>';
    }).join('');
    return '<div class="examples">' +
      '<span class="examples-label">Also found in</span>' +
      '<div class="example-chips">' + chips + '</div>' +
      '</div>' +
      '<p class="micro">Click a name to scan it. These examples are not endorsements.</p>';
  }
  function realityMarkup(a) {
    var width = Math.max(Number(a.drug_percent || 0), 0.4);
    return '<div class="reality">' +
      '<div class="reality-head">' +
        '<span class="reality-kicker">Reality check</span>' +
        '<span class="reality-count"><strong>' + fmt(a.drug_count) + '</strong> of ' + fmt(a.drug_total) + ' <span>approved records</span></span>' +
      '</div>' +
      '<div class="meter" role="img" aria-label="' + esc(a.drug_count + ' of ' + a.drug_total + ' approved records carry this alert') + '"><span style="width:' + width.toFixed(2) + '%;background:' + esc(a.color || '#E4572E') + '"></span></div>' +
      '<p class="reality-text">' + fmt(a.drug_count) + ' of the ' + fmt(a.drug_total) + ' FDA-approved ingredient records in our DrugCentral snapshot contain this alert (' + pctText(a.drug_percent) + ').</p>' +
      examplesMarkup(a) +
      '</div>';
  }
  function cardMarkup(a, index) {
    var siteTag = a.match_count > 1 ? '<span class="tag tag-sites">' + esc(a.match_label) + ' sites</span>' : '';
    return '<article class="alert-card" id="alert-card-' + esc(a.id) + '" style="--alert-color:' + esc(a.color) + '">' +
      '<div class="card-rail" aria-hidden="true"></div>' +
      '<div class="card-head">' +
        '<div class="card-tags">' + tagsMarkup(a, siteTag) + '</div>' +
        '<span class="card-index" aria-hidden="true">' + String(index + 1).padStart(2, '0') + '</span>' +
      '</div>' +
      '<h3 class="card-title">' + esc(a.title) + '</h3>' +
      teachMarkup(a) +
      realityMarkup(a) +
      '<div class="card-source">' +
        '<span>' + sourceLinks(a) + '</span>' +
        '<button type="button" class="link-btn" data-open-library="' + esc(a.id) + '">Card details</button>' +
      '</div>' +
      '</article>';
  }
  function emptyMarkup() {
    return '<div class="empty-card">' +
      '<div class="empty-badge" aria-hidden="true">0</div>' +
      '<h3>No alerts in this ' + (boot.meta.alert_total || 23) + '-pattern teaching set.</h3>' +
      '<p>None of the selected PAINS, Brenk or NIH patterns matched. That is useful, but it is not a clean bill of health: other alerts, metabolites, dose and exposure still matter.</p>' +
      '<div class="empty-actions">' +
        '<button type="button" class="btn btn-outline btn-small" data-example-query="doxorubicin">Scan a flagged drug</button>' +
        '<button type="button" class="btn btn-outline btn-small" data-example-query="nitrofurantoin">Scan nitrofurantoin</button>' +
      '</div>' +
      '</div>';
  }

  function renderDemoChips() {
    var wrap = $('demo-chips');
    wrap.innerHTML = (boot.demos || []).map(function (d) {
      return '<button type="button" class="demo-chip" data-demo-query="' + esc(d.query) + '" title="' + esc(d.blurb) + '">' +
        '<span class="demo-chip-eyebrow">' + esc(d.eyebrow) + '</span>' +
        '<span class="demo-chip-name">' + esc(d.display_name) + '</span>' +
        '</button>';
    }).join('');
  }

  function updateActiveDemo(query) {
    var q = norm(query);
    var chips = document.querySelectorAll('.demo-chip');
    chips.forEach(function (chip) {
      chip.classList.toggle('is-active', norm(chip.getAttribute('data-demo-query')) === q);
    });
  }

  function renderLibrary(filter) {
    var grid = $('library-grid');
    var items = (boot.alerts || []).filter(function (a) { return filter === 'all' || a.set === filter; });
    grid.innerHTML = items.map(function (a) {
      var catClass = CAT_SLUG[a.category] || 'assay';
      return '<button type="button" class="library-card set-' + SET_SLUG[a.set] + '" data-library-id="' + esc(a.id) + '" aria-label="Open alert card: ' + esc(a.title) + '">' +
        '<span class="library-top">' +
          '<span class="card-tags"><span class="tag tag-set tag-' + SET_SLUG[a.set] + '">' + esc(a.set) + '</span><span class="tag tag-cat cat-' + catClass + '">' + esc(a.category) + '</span></span>' +
          '<span class="library-arrow" aria-hidden="true">&#8599;</span>' +
        '</span>' +
        '<span class="library-title">' + esc(a.title) + '</span>' +
        '<span class="library-what">' + esc(a.what) + '</span>' +
        '<span class="library-foot"><span><strong>' + fmt(a.drug_count) + '</strong> of ' + fmt(a.drug_total) + ' records</span><span class="library-open">Open card</span></span>' +
        '</button>';
    }).join('');
  }

  function setupFilters() {
    var buttons = document.querySelectorAll('.filter-btn');
    buttons.forEach(function (btn) {
      var filter = btn.getAttribute('data-filter');
      var label = btn.textContent.trim();
      var count = filter === 'all' ? boot.alerts.length : boot.alerts.filter(function (a) { return a.set === filter; }).length;
      btn.innerHTML = esc(label) + ' <span class="filter-count">' + count + '</span>';
      btn.addEventListener('click', function () {
        state.activeFilter = filter;
        buttons.forEach(function (other) {
          var active = other === btn;
          other.classList.toggle('is-active', active);
          other.setAttribute('aria-pressed', active ? 'true' : 'false');
        });
        renderLibrary(filter);
      });
    });
  }

  function clearError() {
    var err = $('scan-error');
    err.textContent = '';
    err.hidden = true;
    $('scan-form').classList.remove('has-error');
    $('scan-input').removeAttribute('aria-invalid');
  }

  function showError(message) {
    var err = $('scan-error');
    err.textContent = message;
    err.hidden = false;
    $('scan-form').classList.add('has-error');
    $('scan-input').setAttribute('aria-invalid', 'true');
    $('live-region').textContent = message;
  }

  function setLoading(loading) {
    state.loading = loading;
    var button = $('scan-button');
    button.classList.toggle('is-loading', loading);
    button.setAttribute('aria-busy', loading ? 'true' : 'false');
    button.querySelector('.btn-label').textContent = loading ? 'Scanning' : 'Scan';
    $('result-section').classList.toggle('is-busy', loading);
  }

  function updateUrl(query) {
    try {
      var url = new URL(window.location.href);
      url.searchParams.set('q', query);
      url.hash = '';
      window.history.replaceState(null, '', url.toString());
    } catch (e) { /* URL updates are optional */ }
  }

  function scrollToResult() {
    var section = $('result-section');
    if (section.hidden) { return; }
    section.scrollIntoView({ behavior: reduceMotion ? 'auto' : 'smooth', block: 'start' });
  }

  function renderResult(data) {
    var q = data.query;
    var alerts = data.alerts || [];
    var section = $('result-section');

    $('result-eyebrow').textContent = q.eyebrow || (q.query_type === 'smiles' ? 'From SMILES' : 'Name match');
    $('result-name').textContent = q.resolved_name;

    var sourceLink = $('result-source-link');
    sourceLink.textContent = q.source_label || '';
    if (q.source_url) {
      sourceLink.href = q.source_url;
      sourceLink.target = '_blank';
      sourceLink.rel = 'noopener';
    } else {
      sourceLink.removeAttribute('href');
      sourceLink.removeAttribute('target');
      sourceLink.removeAttribute('rel');
    }

    var blurb = $('result-blurb');
    if (q.blurb) {
      blurb.textContent = q.blurb;
      blurb.hidden = false;
    } else {
      blurb.textContent = '';
      blurb.hidden = true;
    }

    $('summary-number').textContent = String(alerts.length);
    $('summary-label').textContent = alerts.length === 1 ? 'alert to examine' : (alerts.length === 0 ? 'alerts in this set' : 'alerts to examine');
    $('summary-dots').innerHTML = alerts.map(function (a) {
      return '<span class="summary-dot" style="background:' + esc(a.color) + '"></span>';
    }).join('');

    var viewer = $('viewer');
    viewer.innerHTML = data.svg;
    viewer.classList.remove('is-zoomed');
    viewer.scrollLeft = 0;
    $('zoom-viewer').setAttribute('aria-pressed', 'false');
    $('zoom-viewer').textContent = 'Zoom';
    viewer.setAttribute('aria-label', '2D structure of ' + (q.resolved_name || 'the compound') + ' with ' + alerts.length + ' highlighted alert group' + (alerts.length === 1 ? '' : 's'));
    $('highlight-count').textContent = alerts.length === 0 ? 'No matched groups' : (alerts.length + ' alert' + (alerts.length === 1 ? '' : 's') + ' highlighted');

    $('legend').innerHTML = alerts.length
      ? alerts.map(function (a) {
          return '<button type="button" class="legend-item" data-scroll-card="' + esc(a.id) + '" title="Jump to the card for ' + esc(a.title) + '">' +
            '<span class="legend-dot" style="background:' + esc(a.color) + '"></span>' +
            '<span class="legend-name">' + esc(a.title) + '</span>' +
            '<span class="legend-count">' + esc(a.match_label) + (a.match_count === 1 ? ' site' : ' sites') + '</span>' +
            '</button>';
        }).join('')
      : '<span class="legend-empty">No matched pieces to color.</span>';

    $('id-formula').textContent = data.formula || 'n/a';
    $('id-mw').textContent = data.molecular_weight === null || data.molecular_weight === undefined
      ? 'n/a'
      : Number(data.molecular_weight).toLocaleString('en-US', { minimumFractionDigits: 1, maximumFractionDigits: 2 }) + ' g/mol';
    $('id-heavy').textContent = String(data.heavy_atoms);
    $('result-smiles').textContent = data.smiles;

    $('verdict-text').textContent = alerts.length === 0 ? ZERO_VERDICT : DEFAULT_VERDICT;
    $('cards').innerHTML = alerts.length ? alerts.map(cardMarkup).join('') : emptyMarkup();

    section.hidden = false;
    section.classList.remove('is-fresh');
    void section.offsetWidth;
    section.classList.add('is-fresh');

    $('live-region').textContent = q.resolved_name + ': ' + alerts.length + ' alert' + (alerts.length === 1 ? '' : 's') + ' found.';
  }

  function runScan(query, options) {
    options = options || {};
    var text = String(query || '').trim();
    if (!text) {
      showError('Enter a compound name or paste a SMILES string.');
      $('scan-input').focus();
      return;
    }
    clearError();
    var requestId = ++state.requestId;
    var syncInput = options.syncInput !== false;
    var update = options.updateUrl !== false;
    if (syncInput) { $('scan-input').value = text; }
    setLoading(true);

    fetch('/api/analyze', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ input: text })
    }).then(function (response) {
      return response.json().catch(function () { return {}; }).then(function (body) {
        return { ok: response.ok, status: response.status, body: body };
      });
    }).then(function (result) {
      if (requestId !== state.requestId) { return; }
      if (!result.ok) {
        showError((result.body && result.body.error) || 'The scan did not work. Check the input and try again.');
        return;
      }
      state.current = result.body;
      renderResult(result.body);
      updateActiveDemo(text);
      if (update) { updateUrl(text); }
      if (options.scroll) { scrollToResult(); }
    }).catch(function () {
      if (requestId !== state.requestId) { return; }
      showError('The scan could not reach the server. Check your connection and try again.');
    }).finally(function () {
      if (requestId === state.requestId) { setLoading(false); }
    });
  }

  function openAlertDialog(id) {
    var a = alertsById[id];
    if (!a) { return; }
    var dialog = $('alert-dialog');
    $('dialog-content').innerHTML =
      '<div class="dialog-head">' +
        '<div class="card-tags">' + tagsMarkup(a) + '</div>' +
        '<h2 id="dialog-title">' + esc(a.title) + '</h2>' +
        '<p class="dialog-pattern-id">RDKit entry <code>' + esc(a.rdkit_name) + '</code> in catalog <code>' + esc(a.rdkit_set) + '</code></p>' +
      '</div>' +
      teachMarkup(a) +
      realityMarkup(a) +
      '<details class="pattern-details">' +
        '<summary>Pattern and source details</summary>' +
        '<dl class="pattern-dl">' +
          '<div><dt>Set</dt><dd>' + esc(a.set) + ': ' + esc(a.set_full_name) + '</dd></div>' +
          '<div><dt>RDKit catalog and entry</dt><dd><code>' + esc(a.rdkit_set) + '</code> / <code>' + esc(a.rdkit_name) + '</code></dd></div>' +
          '<div><dt>SMARTS (copied from RDKit)</dt><dd><pre><code>' + esc(a.smarts) + '</code></pre></dd></div>' +
          '<div><dt>Source</dt><dd>' + sourceLinks(a) + '</dd></div>' +
        '</dl>' +
      '</details>' +
      '<p class="dialog-foot">This card describes a pattern, not a safety verdict for any one compound. Counts come from the DrugCentral snapshot dated ' + esc(boot.meta.snapshot_date || '') + '.</p>';

    if (typeof dialog.showModal === 'function') {
      dialog.showModal();
    } else {
      dialog.setAttribute('open', 'open');
    }
    $('dialog-close').focus();
  }

  function scrollToCard(id) {
    var card = $('alert-card-' + id);
    if (!card) { return; }
    card.scrollIntoView({ behavior: reduceMotion ? 'auto' : 'smooth', block: 'start' });
    card.classList.remove('is-target');
    void card.offsetWidth;
    card.classList.add('is-target');
    window.setTimeout(function () { card.classList.remove('is-target'); }, 1800);
  }

  function copySmiles() {
    var text = state.current && state.current.smiles;
    if (!text) { return; }
    var button = $('copy-smiles');
    function done(ok) {
      button.textContent = ok ? 'Copied' : 'Select and copy';
      window.setTimeout(function () { button.textContent = 'Copy'; }, 1700);
    }
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(function () { done(true); }, function () { fallbackCopy(text, done); });
    } else {
      fallbackCopy(text, done);
    }
  }

  function fallbackCopy(text, done) {
    var area = document.createElement('textarea');
    area.value = text;
    area.setAttribute('readonly', '');
    area.style.position = 'fixed';
    area.style.left = '-9999px';
    document.body.appendChild(area);
    area.select();
    var ok = false;
    try { ok = document.execCommand('copy'); } catch (e) { ok = false; }
    area.remove();
    done(ok);
  }

  function bindEvents() {
    $('scan-form').addEventListener('submit', function (event) {
      event.preventDefault();
      runScan($('scan-input').value, { syncInput: true, updateUrl: true, scroll: true });
    });

    $('scan-input').addEventListener('input', function () {
      if (!$('scan-error').hidden) { clearError(); }
    });

    $('demo-chips').addEventListener('click', function (event) {
      var chip = event.target.closest('[data-demo-query]');
      if (!chip) { return; }
      var query = chip.getAttribute('data-demo-query');
      $('scan-input').value = query;
      runScan(query, { syncInput: false, updateUrl: true, scroll: true });
    });

    $('legend').addEventListener('click', function (event) {
      var item = event.target.closest('[data-scroll-card]');
      if (item) { scrollToCard(item.getAttribute('data-scroll-card')); }
    });

    $('cards').addEventListener('click', function (event) {
      var example = event.target.closest('[data-example-query]');
      if (example) {
        var query = example.getAttribute('data-example-query');
        $('scan-input').value = query;
        runScan(query, { syncInput: false, updateUrl: true, scroll: true });
        return;
      }
      var open = event.target.closest('[data-open-library]');
      if (open) { openAlertDialog(open.getAttribute('data-open-library')); }
    });

    $('library-grid').addEventListener('click', function (event) {
      var card = event.target.closest('[data-library-id]');
      if (card) { openAlertDialog(card.getAttribute('data-library-id')); }
    });

    $('dialog-content').addEventListener('click', function (event) {
      var example = event.target.closest('[data-example-query]');
      if (!example) { return; }
      var query = example.getAttribute('data-example-query');
      $('alert-dialog').close();
      $('scan-input').value = query;
      runScan(query, { syncInput: false, updateUrl: true, scroll: true });
    });

    $('dialog-close').addEventListener('click', function () { $('alert-dialog').close(); });
    $('alert-dialog').addEventListener('click', function (event) {
      if (event.target === $('alert-dialog')) { $('alert-dialog').close(); }
    });

    $('copy-smiles').addEventListener('click', copySmiles);

    $('zoom-viewer').addEventListener('click', function () {
      var viewer = $('viewer');
      var zoomed = !viewer.classList.contains('is-zoomed');
      viewer.classList.toggle('is-zoomed', zoomed);
      viewer.scrollLeft = 0;
      this.setAttribute('aria-pressed', zoomed ? 'true' : 'false');
      this.textContent = zoomed ? 'Fit' : 'Zoom';
    });
  }

  function init() {
    if (!boot.meta || !boot.alerts) {
      showError('The page could not load its data. Refresh the page and try again.');
      return;
    }
    $('stat-alerts').textContent = String(boot.meta.alert_total);
    $('stat-drugs').textContent = fmt(boot.meta.drug_total);
    renderDemoChips();
    renderLibrary('all');
    setupFilters();
    bindEvents();

    var params = new URLSearchParams(window.location.search);
    var initial = params.get('q');
    if (initial) {
      $('scan-input').value = initial;
      runScan(initial, { syncInput: false, updateUrl: false, scroll: false });
    } else {
      runScan(boot.meta.default_demo, { syncInput: false, updateUrl: false, scroll: false });
    }
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
})();
