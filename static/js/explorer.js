/* Explorer: lazy file tree, filter across folders, source interactions and
   responsive panes. Progressive enhancement keeps URLs and explain working. */
(function () {
  'use strict';

  var treeEl = document.getElementById('file-tree');
  if (!treeEl) return;

  var treeUrl = treeEl.getAttribute('data-tree-url');
  var snapshot = treeEl.getAttribute('data-snapshot');
  var iconSprite = treeEl.getAttribute('data-icon-sprite') || '';
  var filterInput = document.getElementById('tree-filter');
  var countEl = document.getElementById('tree-count');
  var selectedPath = new URLSearchParams(window.location.search).get('file') || '';
  var fileTotal = parseInt(countEl && countEl.getAttribute('data-file-total'), 10);
  if (isNaN(fileTotal)) fileTotal = 0;

  var FILTER_LOAD_BUDGET = 48;
  var filterLoadsUsed = 0;
  var filterQueueBusy = false;
  var treeId = 0;

  /* ---------- localStorage persistence (safe in private mode) ---------- */

  var storeProject = DI.projectId() || 'default';
  var treeStoreKey = 'di-explorer-expanded:' + storeProject + ':' + (snapshot || 'current');
  var detailCollapsedKey = 'di-explorer-detail-collapsed';
  var MAX_SAVED_DIRS = 100;
  var expandedDirs = {};

  try {
    var rawExpanded = window.localStorage.getItem(treeStoreKey);
    if (rawExpanded) {
      var parsedExpanded = JSON.parse(rawExpanded);
      if (parsedExpanded && typeof parsedExpanded === 'object' && !Array.isArray(parsedExpanded)) {
        Object.keys(parsedExpanded).forEach(function (path) {
          if (parsedExpanded[path] === true) expandedDirs[path] = true;
        });
      }
    }
  } catch (err) {
    expandedDirs = {};
  }

  function readStore(key) {
    try {
      return window.localStorage.getItem(key);
    } catch (err) {
      return null;
    }
  }

  function writeStore(key, value) {
    try {
      window.localStorage.setItem(key, value);
    } catch (err) {
      /* storage unavailable (private mode/quota): preference applies per view */
    }
  }

  function saveExpandedDirs() {
    var paths = Object.keys(expandedDirs);
    if (paths.length > MAX_SAVED_DIRS) {
      var trimmed = {};
      paths.slice(paths.length - MAX_SAVED_DIRS).forEach(function (path) {
        trimmed[path] = true;
      });
      expandedDirs = trimmed;
    }
    writeStore(treeStoreKey, JSON.stringify(expandedDirs));
  }

  function recordDirState(path, open) {
    if (!path) return;
    if (open) {
      expandedDirs[path] = true;
    } else {
      delete expandedDirs[path];
      var prefix = path + '/';
      Object.keys(expandedDirs).forEach(function (key) {
        if (key.indexOf(prefix) === 0) delete expandedDirs[key];
      });
    }
    saveExpandedDirs();
  }

  function api(path) {
    var url = treeUrl + '?path=' + encodeURIComponent(path || '');
    if (snapshot) url += '&snapshot=' + encodeURIComponent(snapshot);
    return DI.api(url);
  }

  function makeIcon(name, className) {
    var ns = 'http://www.w3.org/2000/svg';
    var svg = document.createElementNS(ns, 'svg');
    svg.setAttribute('class', 'ds-icon' + (className ? ' ' + className : ''));
    svg.setAttribute('aria-hidden', 'true');
    svg.setAttribute('focusable', 'false');
    var use = document.createElementNS(ns, 'use');
    if (iconSprite) use.setAttribute('href', iconSprite + '#i-' + name);
    svg.appendChild(use);
    return svg;
  }

  function setNodeIcon(btn, name) {
    var use = btn.querySelector('.tree__icon use');
    if (use && iconSprite) use.setAttribute('href', iconSprite + '#i-' + name);
  }

  function fileIconName(kind) {
    if (kind === 'source') return 'file-code';
    if (kind === 'config') return 'sliders';
    if (kind === 'manifest') return 'file-text';
    return 'file-text';
  }

  function makeTreeState(message, options) {
    options = options || {};
    var li = document.createElement('li');
    li.className = 'pv-tree-state' + (options.tone ? ' pv-tree-state--' + options.tone : '');
    if (options.role) li.setAttribute('role', options.role);
    else if (options.status) li.setAttribute('role', 'status');
    if (options.loading) {
      var spinner = document.createElement('span');
      spinner.className = 'ds-spinner ds-spinner--sm ds-spinner--brand';
      spinner.setAttribute('aria-hidden', 'true');
      li.appendChild(spinner);
    }
    var text = document.createElement('span');
    text.className = 'pv-tree-state__text';
    text.textContent = message;
    li.appendChild(text);
    if (options.retry) {
      var retry = document.createElement('button');
      retry.type = 'button';
      retry.className = 'ds-btn ds-btn--secondary ds-btn--sm pv-tree-retry';
      retry.textContent = 'Retry';
      retry.addEventListener('click', options.retry);
      li.appendChild(retry);
    }
    return li;
  }

  function cssEscape(value) {
    return String(value).split('\\').join('\\\\').split('"').join('\\"');
  }

  function findByPath(path) {
    return treeEl.querySelector('.tree__item[data-path="' + cssEscape(path) + '"]');
  }

  function setDirOpen(btn, sub, open) {
    sub.hidden = !open;
    btn.setAttribute('aria-expanded', open ? 'true' : 'false');
    setNodeIcon(btn, open ? 'folder-open' : 'folder');
  }

  function loadDir(btn, sub) {
    if (sub.dataset.loaded === '1') return Promise.resolve(true);
    if (sub._loadPromise) return sub._loadPromise;
    sub.dataset.loading = '1';
    sub.innerHTML = '';
    sub.appendChild(makeTreeState('Loading…', { loading: true, status: true }));

    sub._loadPromise = api(btn.getAttribute('data-path')).then(function (data) {
      sub.innerHTML = '';
      (data.children || []).forEach(function (child) {
        renderNode(child, sub);
      });
      sub.dataset.loaded = '1';
      delete sub.dataset.loading;
      delete sub.dataset.error;
      delete sub._loadPromise;
      return true;
    }).catch(function (err) {
      delete sub.dataset.loading;
      delete sub._loadPromise;
      sub.dataset.error = '1';
      sub.innerHTML = '';
      sub.appendChild(makeTreeState(err && err.message ? err.message : 'Failed to load folder.', {
        tone: 'error',
        role: 'alert',
        retry: function () {
          delete sub.dataset.error;
          sub.appendChild(makeTreeState('Retrying…', { loading: true, status: true }));
          loadDir(btn, sub).then(function () { afterTreeChange(); });
        }
      }));
      return false;
    });
    return sub._loadPromise;
  }

  function toggleDir(btn, sub) {
    var opening = sub.hidden;
    setDirOpen(btn, sub, opening);
    recordDirState(btn.getAttribute('data-path'), opening);
    if (opening) {
      loadDir(btn, sub).then(function () { afterTreeChange(); });
    } else {
      applyFilter();
      updateCount();
    }
  }

  function renderNode(child, ul) {
    var li = document.createElement('li');
    var btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'tree__item ' + (child.type === 'dir' ? 'is-dir' : 'is-file');
    btn.setAttribute('data-path', child.path);
    btn.setAttribute('data-name', (child.name || '').toLowerCase());
    btn.title = child.path;

    var twisty = document.createElement('span');
    twisty.className = 'tree__twisty';
    twisty.setAttribute('aria-hidden', 'true');
    twisty.textContent = child.type === 'dir' ? '▸' : '';
    btn.appendChild(twisty);

    btn.appendChild(makeIcon(
      child.type === 'dir' ? 'folder' : fileIconName(child.kind),
      'tree__icon'
    ));

    var name = document.createElement('span');
    name.className = 'tree__name';
    name.textContent = child.name;
    btn.appendChild(name);

    var meta = document.createElement('span');
    meta.className = 'tree__meta';
    meta.textContent = child.type === 'dir'
      ? String(child.child_count || 0)
      : String(child.line_count || '');
    btn.appendChild(meta);

    if (child.type === 'dir') {
      btn.setAttribute('aria-expanded', 'false');
      var sub = document.createElement('ul');
      sub.hidden = true;
      btn.addEventListener('click', function () { toggleDir(btn, sub); });
      li.appendChild(btn);
      li.appendChild(sub);
      li.setAttribute('data-node-type', 'dir');
    } else {
      btn.classList.toggle('is-selected', child.path === selectedPath);
      if (child.path === selectedPath) btn.setAttribute('aria-current', 'true');
      btn.addEventListener('click', function () {
        var params = new URLSearchParams(window.location.search);
        params.set('file', child.path);
        params.delete('line');
        window.location.search = params.toString();
      });
      li.appendChild(btn);
      li.setAttribute('data-node-type', 'file');
    }

    ul.appendChild(li);
    return li;
  }

  function isVisibleNode(li) {
    var node = li;
    while (node && node !== treeEl) {
      if (node.style.display === 'none') return false;
      node = node.parentElement;
    }
    return true;
  }

  function applyFilter() {
    var term = (filterInput && filterInput.value || '').trim().toLowerCase();
    var items = Array.prototype.slice.call(treeEl.querySelectorAll('li'));
    var ownMatch = {};
    if (!term) {
      items.forEach(function (li) { li.style.display = ''; });
      updateCount();
      return;
    }
    items.forEach(function (li) {
      if (!li._treeId) {
        treeId += 1;
        li._treeId = String(treeId);
      }
      var btn = li.querySelector(':scope > .tree__item');
      if (!btn) return;
      var name = btn.getAttribute('data-name') || '';
      var path = (btn.getAttribute('data-path') || '').toLowerCase();
      ownMatch[li._treeId] = name.indexOf(term) !== -1 || path.indexOf(term) !== -1;
    });
    items.forEach(function (li) {
      var btn = li.querySelector(':scope > .tree__item');
      if (!btn) return;
      var match = !!ownMatch[li._treeId];
      var descendantMatch = false;
      if (!match) {
        descendantMatch = Array.prototype.some.call(
          li.querySelectorAll('ul .tree__item'),
          function (node) {
            return (node.getAttribute('data-name') || '').indexOf(term) !== -1 ||
              (node.getAttribute('data-path') || '').toLowerCase().indexOf(term) !== -1;
          }
        );
      }
      var ancestorMatch = false;
      var parentLi = li.parentElement ? li.parentElement.closest('li') : null;
      while (parentLi) {
        if (parentLi._treeId && ownMatch[parentLi._treeId]) {
          ancestorMatch = true;
          break;
        }
        parentLi = parentLi.parentElement ? parentLi.parentElement.closest('li') : null;
      }
      li.style.display = (match || descendantMatch || ancestorMatch) ? '' : 'none';
      if (btn.classList.contains('is-dir') && (match || descendantMatch)) {
        var sub = li.querySelector(':scope > ul');
        if (sub && sub.dataset.loaded === '1') setDirOpen(btn, sub, true);
      }
    });
    updateCount();
  }

  function updateCount() {
    if (!countEl) return;
    var term = (filterInput && filterInput.value || '').trim();
    var totalLabel = fileTotal + ' file' + (fileTotal === 1 ? '' : 's');
    if (!term) {
      countEl.textContent = totalLabel;
      return;
    }
    var shown = 0;
    treeEl.querySelectorAll('li > .tree__item.is-file').forEach(function (btn) {
      if (isVisibleNode(btn.parentElement)) shown += 1;
    });
    countEl.textContent = shown + ' of ' + totalLabel;
  }

  function loadAllForFilter() {
    if (filterQueueBusy) return;
    var term = (filterInput && filterInput.value || '').trim();
    if (!term) return;
    var pending = [];
    var dirs = treeEl.querySelectorAll('ul > li > .tree__item.is-dir');
    Array.prototype.some.call(dirs, function (btn) {
      var li = btn.parentElement;
      var sub = li ? li.querySelector(':scope > ul') : null;
      if (!sub) return false;
      if (sub.dataset.loaded === '1' || sub._loadPromise || sub.dataset.error === '1') return false;
      pending.push({ btn: btn, sub: sub });
      return pending.length >= 1;
    });
    if (!pending.length || filterLoadsUsed >= FILTER_LOAD_BUDGET) return;
    filterLoadsUsed += 1;
    filterQueueBusy = true;
    var next = pending[0];
    setDirOpen(next.btn, next.sub, true);
    loadDir(next.btn, next.sub).then(function () {
      filterQueueBusy = false;
      applyFilter();
      updateCount();
      if ((filterInput && filterInput.value || '').trim()) loadAllForFilter();
    });
  }

  function afterTreeChange() {
    applyFilter();
    if (filterInput && filterInput.value.trim()) loadAllForFilter();
    updateCount();
  }

  function openDirChain(dirPath) {
    var parts = String(dirPath || '').split('/').filter(function (part) { return !!part; });
    var acc = '';
    var seq = Promise.resolve();
    parts.forEach(function (part) {
      acc = acc ? acc + '/' + part : part;
      var target = acc;
      seq = seq.then(function () {
        var btn = findByPath(target);
        if (!btn || !btn.classList.contains('is-dir')) return false;
        var li = btn.parentElement;
        var sub = li ? li.querySelector(':scope > ul') : null;
        if (!sub) return false;
        if (!sub.hidden && sub.dataset.loaded === '1') return true;
        setDirOpen(btn, sub, true);
        return loadDir(btn, sub);
      });
    });
    return seq;
  }

  function restoreExpandedDirs() {
    var paths = Object.keys(expandedDirs).filter(function (path) {
      return typeof path === 'string' && path.charAt(0) !== '/';
    });
    if (!paths.length) return Promise.resolve();
    paths.sort(function (a, b) {
      var depth = a.split('/').length - b.split('/').length;
      return depth !== 0 ? depth : a.localeCompare(b);
    });
    var seq = Promise.resolve();
    paths.slice(0, MAX_SAVED_DIRS).forEach(function (path) {
      seq = seq.then(function () { return openDirChain(path); });
    });
    return seq;
  }

  function scrollTreeItemIntoView(target) {
    if (!target) return;
    var bodyEl = treeEl.closest('.pv-tree-body') || treeEl.parentElement;
    if (!bodyEl) return;
    var boxRect = bodyEl.getBoundingClientRect();
    var itemRect = target.getBoundingClientRect();
    if (!itemRect.height && !itemRect.width) return;
    var top = bodyEl.scrollTop + (itemRect.top - boxRect.top) -
      (bodyEl.clientHeight / 2) + (itemRect.height / 2);
    bodyEl.scrollTop = top < 0 ? 0 : top;
  }

  function expandTo(path) {
    var parts = path.split('/');
    parts.pop();
    var acc = '';
    var seq = Promise.resolve();
    parts.forEach(function (part) {
      acc = acc ? acc + '/' + part : part;
      var dirPath = acc;
      seq = seq.then(function () {
        var btn = findByPath(dirPath);
        if (!btn || !btn.classList.contains('is-dir')) return false;
        var li = btn.parentElement;
        var sub = li ? li.querySelector(':scope > ul') : null;
        if (!sub) return false;
        setDirOpen(btn, sub, true);
        return loadDir(btn, sub);
      });
    });
    return seq.then(function () {
      var target = findByPath(path);
      if (target) {
        target.classList.add('is-selected');
        target.setAttribute('aria-current', 'true');
        scrollTreeItemIntoView(target);
      }
      afterTreeChange();
    });
  }

  function loadRoot() {
    treeEl.innerHTML = '';
    treeEl.appendChild(makeTreeState('Loading tree…', { loading: true, status: true }));
    api('').then(function (data) {
      treeEl.innerHTML = '';
      (data.children || []).forEach(function (child) {
        renderNode(child, treeEl);
      });
      updateCount();
      var ready = restoreExpandedDirs();
      if (selectedPath) {
        ready = ready.then(function () { return expandTo(selectedPath); });
      }
      ready.then(function () {
        if (filterInput && filterInput.value.trim()) afterTreeChange();
        else {
          applyFilter();
          updateCount();
        }
      });
    }).catch(function (err) {
      treeEl.innerHTML = '';
      treeEl.appendChild(makeTreeState(
        (err && err.message) || 'Failed to load the file tree.',
        { tone: 'error', role: 'alert', retry: loadRoot }
      ));
    });
  }

  if (filterInput) {
    filterInput.addEventListener('input', function () {
      filterLoadsUsed = 0;
      applyFilter();
      loadAllForFilter();
    });
  }

  loadRoot();

  /* ---- workbench roots + shared explanation panel ---- */
  var explorerRoot = document.querySelector('[data-live-explorer]');
  var mainScroll = explorerRoot ? DI.qs('.pv-explorer-main', explorerRoot) : null;
  var explainBtn = document.getElementById('explain-btn');
  var explainBox = document.getElementById('explain-result');

  function reduceMotion() {
    return !!(
      window.matchMedia &&
      window.matchMedia('(prefers-reduced-motion: reduce)').matches
    );
  }

  function handleExplainCitation(citation, event) {
    if (!codeView) return false;
    var path = citation.file_path || citation.file || '';
    var current = codeView.getAttribute('data-file-path') || '';
    if (!path || path !== current) return false;
    var start = parseInt(citation.start_line, 10);
    if (isNaN(start) || start < 1) return false;
    var end = parseInt(citation.end_line, 10) || start;
    if (end < start) end = start;
    jumpToRange(start, end, null);
    if (window.history && history.replaceState) {
      try {
        var params = new URLSearchParams(window.location.search);
        params.set('file', current);
        params.set('line', String(start));
        history.replaceState(
          null, '', window.location.pathname + '?' + params.toString() + '#L' + start
        );
      } catch (err) {
        /* history can be unavailable in embedded views */
      }
    }
    return true;
  }

  function explainOptions() {
    return {
      eyebrow: 'Code understanding',
      title: 'File explanation',
      projectId: DI.projectId(),
      onCitationClick: handleExplainCitation,
      onClose: function () {
        if (explainBtn) explainBtn.focus();
      }
    };
  }

  function revealExplain() {
    if (!explainBox) return;
    explainBox.hidden = false;
    if (explainBox.scrollIntoView) {
      explainBox.scrollIntoView({
        behavior: reduceMotion() ? 'auto' : 'smooth',
        block: 'nearest'
      });
    }
  }

  if (explainBtn && explainBox) {
    explainBtn.addEventListener('click', function () {
      if (explainBtn.disabled) return;
      explainBtn.disabled = true;
      var options = explainOptions();
      revealExplain();
      DI.explain.loading(
        explainBox,
        'Retrieving evidence and composing an explanation…',
        options
      );

      DI.api(explainBtn.getAttribute('data-url'), {
        method: 'POST',
        json: true,
        body: {
          kind: explainBtn.getAttribute('data-kind'),
          target: explainBtn.getAttribute('data-target')
        }
      }).then(function (data) {
        DI.explain.render(explainBox, data, options);
        revealExplain();
      }).catch(function (err) {
        DI.explain.error(
          explainBox,
          (err && err.message) || 'Explanation failed.',
          options
        );
        revealExplain();
      }).then(function () {
        explainBtn.disabled = false;
      });
    });
  }

  /* ---- shared workbench drawer, inline details, copy path, line jumps ---- */
  var detailToggles = Array.prototype.slice.call(
    document.querySelectorAll('[data-detail-toggle]')
  );
  var detailButtons = detailToggles.filter(function (btn) {
    return !btn.hasAttribute('data-detail-close');
  });
  var detailPanel = explorerRoot ? DI.qs('[data-detail-panel]', explorerRoot) : null;
  var hasFileDetail = !!(detailPanel && DI.qs('.pv-detail-meta', detailPanel));

  function detailIsCollapsed() {
    return !!(explorerRoot && explorerRoot.classList.contains('is-detail-collapsed'));
  }

  function syncDetailUI() {
    if (!explorerRoot) return;
    var collapsed = detailIsCollapsed();
    if (detailPanel) detailPanel.hidden = collapsed;
    detailToggles.forEach(function (btn) {
      btn.setAttribute('aria-expanded', collapsed ? 'false' : 'true');
      if (!btn.hasAttribute('data-detail-close')) {
        btn.classList.toggle('is-active', !collapsed);
      }
    });
  }

  function setDetailCollapsed(collapsed, persist) {
    if (!explorerRoot) return;
    explorerRoot.classList.toggle('is-detail-collapsed', collapsed);
    if (persist) writeStore(detailCollapsedKey, collapsed ? '1' : '0');
    syncDetailUI();
  }

  if (explorerRoot) {
    var storedDetail = readStore(detailCollapsedKey);
    var startCollapsed = !hasFileDetail || storedDetail === '1';
    explorerRoot.classList.toggle('is-detail-collapsed', startCollapsed);
  }

  function toggleDetail() {
    if (!explorerRoot || !hasFileDetail) return;
    setDetailCollapsed(!detailIsCollapsed(), true);
  }

  detailToggles.forEach(function (btn) {
    btn.addEventListener('click', toggleDetail);
  });

  /* ---- narrow workbench drawer (Files rail) ---- */
  var navOpen = false;
  var navOpenBtn = explorerRoot ? DI.qs('[data-workbench-open]', explorerRoot) : null;
  var navCloseBtns = explorerRoot ? DI.qsa('[data-workbench-close]', explorerRoot) : [];
  var navBackdrop = explorerRoot ? DI.qs('[data-workbench-backdrop]', explorerRoot) : null;

  function isNarrowWorkbench() {
    return !!(window.matchMedia && window.matchMedia('(max-width: 980px)').matches);
  }

  function setNavOpen(open, restoreFocus) {
    if (!explorerRoot) return;
    navOpen = !!open && isNarrowWorkbench();
    explorerRoot.classList.toggle('is-nav-open', navOpen);
    document.body.classList.toggle('pv-workbench-nav-open', navOpen);
    if (navBackdrop) navBackdrop.hidden = !navOpen;
    if (navOpenBtn) navOpenBtn.setAttribute('aria-expanded', navOpen ? 'true' : 'false');
    if (navOpen) {
      var closeBtn = navCloseBtns[0];
      if (closeBtn) closeBtn.focus();
    } else if (restoreFocus && navOpenBtn) {
      navOpenBtn.focus();
    }
  }

  if (navOpenBtn) {
    navOpenBtn.addEventListener('click', function () {
      setNavOpen(true, false);
    });
  }
  navCloseBtns.forEach(function (button) {
    button.addEventListener('click', function () {
      setNavOpen(false, true);
    });
  });
  if (navBackdrop) {
    navBackdrop.addEventListener('click', function () {
      setNavOpen(false, true);
    });
  }

  if (window.addEventListener) {
    window.addEventListener('resize', function () {
      if (navOpen && !isNarrowWorkbench()) setNavOpen(false, false);
      updateCodeTop();
    });
    window.addEventListener('keydown', function (event) {
      if (event.key === 'Escape' && navOpen) setNavOpen(false, true);
    });
  }

  syncDetailUI();

  var copyBtn = document.getElementById('copy-path-btn');
  if (copyBtn) {
    copyBtn.addEventListener('click', function () {
      var text = copyBtn.getAttribute('data-copy-path') || '';
      if (!text) return;
      function copied() {
        DI.toast('File path copied to clipboard.', 'ok');
      }
      function failed() {
        DI.toast('Could not copy automatically. Select the path and copy it manually.', 'danger');
      }
      function legacyCopy() {
        var area = document.createElement('textarea');
        area.value = text;
        area.setAttribute('readonly', '');
        area.style.position = 'fixed';
        area.style.top = '-1000px';
        area.style.opacity = '0';
        document.body.appendChild(area);
        area.select();
        var ok = false;
        try {
          ok = document.execCommand('copy');
        } catch (err) {
          ok = false;
        }
        document.body.removeChild(area);
        if (ok) copied();
        else failed();
      }
      if (navigator.clipboard && navigator.clipboard.writeText && window.isSecureContext) {
        navigator.clipboard.writeText(text).then(copied, legacyCopy);
      } else {
        legacyCopy();
      }
    });
  }

  var codeView = document.getElementById('code-view');
  var positionEl = document.getElementById('code-position');
  var codeTopBtn = document.querySelector('[data-code-top]');
  var symbolLinks = Array.prototype.slice.call(
    document.querySelectorAll('[data-symbol-link]')
  );

  function activeScroller() {
    if (mainScroll && mainScroll.scrollHeight > mainScroll.clientHeight + 4) {
      return mainScroll;
    }
    return null;
  }

  function scrollLineIntoView(target) {
    if (!codeView || !target) return;
    var scroller = activeScroller();
    if (!scroller) {
      if (target.scrollIntoView) {
        target.scrollIntoView({ block: 'center', inline: 'nearest' });
      }
      return;
    }
    var boxRect = scroller.getBoundingClientRect();
    var lineRect = target.getBoundingClientRect();
    var top = scroller.scrollTop + (lineRect.top - boxRect.top) -
      (scroller.clientHeight / 2) + (lineRect.height / 2);
    scroller.scrollTop = top < 0 ? 0 : top;
  }

  function updateCodeTop() {
    if (!codeTopBtn || !codeView) return;
    var scroller = activeScroller();
    var top = scroller
      ? scroller.scrollTop
      : (window.pageYOffset || document.documentElement.scrollTop || 0);
    codeTopBtn.hidden = top < 120;
  }

  function jumpToRange(start, end, sourceLink) {
    if (!codeView) return;
    var lines = Array.prototype.slice.call(
      codeView.querySelectorAll('.pv-code-line')
    );
    var target = null;
    lines.forEach(function (lineEl) {
      var number = parseInt(lineEl.getAttribute('data-line'), 10);
      var inRange = number >= start && number <= end;
      lineEl.classList.remove('is-flash');
      lineEl.classList.toggle('is-target', inRange);
      if (inRange && number === start) target = lineEl;
      if (!target && inRange) target = lineEl;
    });
    if (target) {
      void codeView.offsetWidth;
      lines.forEach(function (lineEl) {
        if (lineEl.classList.contains('is-target')) lineEl.classList.add('is-flash');
      });
      scrollLineIntoView(target);
    }
    if (positionEl) {
      positionEl.textContent = start === end
        ? 'line ' + start
        : 'lines ' + start + '–' + end;
    }
    symbolLinks.forEach(function (link) {
      var active = link === sourceLink;
      link.classList.toggle('is-active', active);
      if (active) link.setAttribute('aria-current', 'true');
      else link.removeAttribute('aria-current');
    });
    updateCodeTop();
  }

  symbolLinks.forEach(function (link) {
    link.addEventListener('click', function (event) {
      if (!codeView) return;
      var start = parseInt(link.getAttribute('data-start'), 10);
      var end = parseInt(link.getAttribute('data-end'), 10) || start;
      if (isNaN(start)) return;
      event.preventDefault();
      jumpToRange(start, end, link);
      var path = codeView.getAttribute('data-file-path');
      if (path && window.history && history.replaceState) {
        try {
          var params = new URLSearchParams(window.location.search);
          params.set('file', path);
          params.set('line', String(start));
          history.replaceState(
            null, '', window.location.pathname + '?' + params.toString() + '#L' + start
          );
        } catch (err) {
          /* history can be unavailable in embedded views */
        }
      }
    });
  });

  if (codeTopBtn && codeView) {
    codeTopBtn.addEventListener('click', function () {
      codeView.scrollIntoView({
        behavior: reduceMotion() ? 'auto' : 'smooth',
        block: 'start'
      });
      updateCodeTop();
    });
  }

  if (codeView) {
    var initialTarget = codeView.querySelector('.pv-code-line.is-target');
    if (initialTarget) scrollLineIntoView(initialTarget);
    updateCodeTop();
  }
  if (mainScroll) {
    mainScroll.addEventListener('scroll', updateCodeTop, { passive: true });
  }
  if (window.addEventListener) {
    window.addEventListener('scroll', updateCodeTop, { passive: true });
  }
})();
