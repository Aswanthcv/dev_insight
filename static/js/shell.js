/* DevInsight playful shell interactions (vanilla JS, shared by live + preview).
   Collapsible nav groups, pinned projects and the Ctrl/Cmd+K command palette.
   No build step; everything is progressive enhancement over real links. */
(function () {
  'use strict';

  var body = document.body;
  if (!body || !body.classList.contains('pv-body')) return;

  function all(selector, root) {
    return Array.prototype.slice.call((root || document).querySelectorAll(selector));
  }

  function one(selector, root) {
    return (root || document).querySelector(selector);
  }

  /* ---------- localStorage helpers (safe in private mode) ---------- */

  function readList(key) {
    try {
      var raw = localStorage.getItem(key);
      if (!raw) return [];
      var value = JSON.parse(raw);
      if (Array.isArray(value)) return value;
      return [];
    } catch (err) {
      return [];
    }
  }

  function writeList(key, list) {
    try {
      localStorage.setItem(key, JSON.stringify(list));
    } catch (err) {
      /* storage unavailable: pin only works for this page view */
    }
  }

  function readMap(key) {
    try {
      var raw = localStorage.getItem(key);
      if (!raw) return {};
      var value = JSON.parse(raw);
      if (value && typeof value === 'object' && !Array.isArray(value)) return value;
      return {};
    } catch (err) {
      return {};
    }
  }

  function writeMap(key, value) {
    try {
      localStorage.setItem(key, JSON.stringify(value));
    } catch (err) {
      /* storage unavailable: groups still collapse natively */
    }
  }

  /* ---------- collapsible nav groups ---------- */

  function initNavGroups() {
    var groups = all('details[data-nav-group]');
    if (!groups.length) return;
    var saved = readMap('di-nav-groups');
    groups.forEach(function (group) {
      var key = group.getAttribute('data-nav-group');
      var hasCurrent = !!one('[aria-current="page"]', group);
      if (hasCurrent) {
        group.open = true;
      } else if (Object.prototype.hasOwnProperty.call(saved, key)) {
        group.open = saved[key] !== false;
      }
      group.addEventListener('toggle', function () {
        var next = readMap('di-nav-groups');
        next[key] = group.open;
        writeMap('di-nav-groups', next);
      });
    });
  }

  /* ---------- pinned projects in the switcher ---------- */

  function initPins() {
    var buttons = all('[data-pin-project]');
    if (!buttons.length) return;
    var pinned = readList('di-pinned-projects');

    function isPinned(id) {
      return pinned.indexOf(id) !== -1;
    }

    function syncButton(button) {
      var id = button.getAttribute('data-pin-project');
      var on = isPinned(id);
      button.setAttribute('aria-pressed', on ? 'true' : 'false');
      button.setAttribute('title', on ? 'Unpin project' : 'Pin project');
      var row = button.closest('.pv-switcher__row');
      if (row) row.classList.toggle('is-pinned', on);
    }

    function reorder() {
      all('.pv-switcher__rows').forEach(function (container) {
        var rows = all('.pv-switcher__row', container);
        rows.sort(function (a, b) {
          var aButton = one('[data-pin-project]', a);
          var bButton = one('[data-pin-project]', b);
          var aOn = aButton && isPinned(aButton.getAttribute('data-pin-project'));
          var bOn = bButton && isPinned(bButton.getAttribute('data-pin-project'));
          if (aOn === bOn) return 0;
          return aOn ? -1 : 1;
        });
        rows.forEach(function (row) { container.appendChild(row); });
      });
    }

    buttons.forEach(function (button) {
      syncButton(button);
      button.addEventListener('click', function (event) {
        event.stopPropagation();
        var id = button.getAttribute('data-pin-project');
        var index = pinned.indexOf(id);
        if (index === -1) pinned.push(id);
        else pinned.splice(index, 1);
        writeList('di-pinned-projects', pinned);
        buttons.forEach(function (item) { syncButton(item); });
        reorder();
      });
    });

    reorder();
  }

  /* ---------- command palette (Ctrl/Cmd+K) ---------- */

  function cleanText(value) {
    if (!value) return '';
    return value.split('\n').join(' ').split('\t').join(' ').split('  ').join(' ').trim();
  }

  function extractIcon(link) {
    var use = one('use', link);
    if (!use) return 'compass';
    var href = use.getAttribute('href') || use.getAttribute('xlink:href') || '';
    var hash = href.lastIndexOf('#');
    if (hash === -1) return 'compass';
    var id = href.slice(hash + 1);
    if (id.indexOf('i-') === 0) return id.slice(2);
    return id || 'compass';
  }

  function itemTitle(link) {
    var explicit = link.getAttribute('data-palette-title');
    if (explicit) return explicit;
    var label = one('.pv-nav__text, .pv-switcher__option-name', link);
    if (label) return cleanText(label.textContent);
    var brand = one('.pv-brand__title', link);
    if (brand) return cleanText(brand.textContent) + ' home';
    return cleanText(link.textContent);
  }

  function itemSub(link) {
    var explicit = link.getAttribute('data-palette-sub');
    if (explicit) return explicit;
    var sub = one('.pv-switcher__option-sub', link);
    return sub ? cleanText(sub.textContent) : '';
  }

  function itemGroup(link) {
    var explicit = link.getAttribute('data-palette-group');
    if (explicit) return explicit;
    if (link.closest('.pv-switcher__menu')) return 'Projects';
    if (link.closest('.pv-brand')) return 'Home';
    var group = link.closest('.pv-nav__group');
    if (group) {
      var label = one('.pv-nav__label', group);
      if (label) return cleanText(label.textContent);
    }
    return 'Navigation';
  }

  function readRecent() {
    return readList('di-recent-pages').filter(function (entry) {
      return entry && typeof entry.href === 'string' && typeof entry.title === 'string';
    });
  }

  function recordRecent() {
    var path = window.location.pathname + window.location.search;
    var rawTitle = document.title || '';
    var title = cleanText(rawTitle.split('·')[0]);
    if (!path || !title) return;
    var current = one('.pv-nav__item[aria-current="page"]');
    var source = current ? itemGroup(current) : 'Page';
    var icon = current ? extractIcon(current) : 'compass';
    var next = [{ title: title, href: path, source: source, icon: icon }];
    readRecent().forEach(function (entry) {
      if (entry.href !== path) next.push(entry);
    });
    writeList('di-recent-pages', next.slice(0, 4));
  }

  function collectItems() {
    var links = all('.pv-nav__item, .pv-switcher__option, .pv-brand__link');
    var byHref = {};
    var ordered = [];
    links.forEach(function (link) {
      var href = link.getAttribute('href');
      if (!href || href === '#' || href.indexOf('javascript:') === 0) return;
      if (byHref[href]) return;
      var title = itemTitle(link);
      if (!title) return;
      var item = {
        title: title,
        sub: itemSub(link),
        group: itemGroup(link),
        icon: extractIcon(link),
        href: href
      };
      byHref[href] = item;
      ordered.push(item);
    });
    var items = [];
    var used = {};
    readRecent().forEach(function (entry) {
      if (!entry || !entry.href || used[entry.href]) return;
      used[entry.href] = true;
      var known = byHref[entry.href];
      items.push({
        title: known ? known.title : entry.title,
        sub: known ? known.group : (entry.source || ''),
        group: 'Recent',
        icon: known ? known.icon : (entry.icon || 'clock'),
        href: entry.href
      });
    });
    ordered.forEach(function (item) {
      if (used[item.href]) return;
      items.push(item);
    });
    return items;
  }

  function queryTokens(query) {
    var cleaned = (query || '').toLowerCase().trim();
    if (!cleaned) return [];
    return cleaned.split(' ').filter(function (part) { return part.length > 0; });
  }

  function scoreItem(item, tokens) {
    var title = item.title.toLowerCase();
    var haystack = title + ' ' + item.group.toLowerCase() + ' ' + item.sub.toLowerCase();
    var score = 0;
    for (var i = 0; i < tokens.length; i += 1) {
      var token = tokens[i];
      if (haystack.indexOf(token) === -1) return 0;
      if (title === token) score += 24;
      else if (title.indexOf(token) === 0) score += 14;
      else if (title.indexOf(token) !== -1) score += 8;
      else score += 2;
    }
    return tokens.length ? score : 1;
  }

  function initPalette() {
    var dialog = document.getElementById('command-palette');
    if (!dialog) return;
    var input = document.getElementById('command-palette-input');
    var list = document.getElementById('command-palette-results');
    var empty = document.getElementById('command-palette-empty');
    if (!input || !list) return;

    var items = collectItems();
    var results = [];
    var active = 0;
    var spriteBase = '';
    var anyUse = one('.pv-sidebar use') || one('use');
    if (anyUse) {
      var useHref = anyUse.getAttribute('href') || '';
      var hash = useHref.lastIndexOf('#');
      if (hash !== -1) spriteBase = useHref.slice(0, hash + 1);
    }

    function iconNode(name) {
      var ns = 'http://www.w3.org/2000/svg';
      var svg = document.createElementNS(ns, 'svg');
      svg.setAttribute('class', 'ds-icon');
      svg.setAttribute('aria-hidden', 'true');
      var use = document.createElementNS(ns, 'use');
      use.setAttribute('href', spriteBase ? spriteBase + 'i-' + name : '#i-' + name);
      svg.appendChild(use);
      return svg;
    }

    function setActive(next) {
      if (!results.length) {
        active = 0;
        input.removeAttribute('aria-activedescendant');
        return;
      }
      active = (next + results.length) % results.length;
      var rows = all('.pw-palette__row', list);
      rows.forEach(function (row, index) {
        var link = one('.pw-palette__item', row);
        if (!link) return;
        var selected = index === active;
        row.classList.toggle('is-active', selected);
        link.setAttribute('aria-selected', selected ? 'true' : 'false');
        if (selected) {
          input.setAttribute('aria-activedescendant', link.id);
          if (link.scrollIntoView) link.scrollIntoView({ block: 'nearest' });
        }
      });
    }

    function render() {
      while (list.firstChild) list.removeChild(list.firstChild);
      var tokens = queryTokens(input.value);
      var scored = [];
      items.forEach(function (item, index) {
        var score = scoreItem(item, tokens);
        if (score > 0) scored.push({ item: item, score: score, order: index });
      });
      scored.sort(function (a, b) {
        if (b.score !== a.score) return b.score - a.score;
        return a.order - b.order;
      });
      results = scored.map(function (entry) { return entry.item; });
      active = 0;
      if (!results.length) {
        empty.hidden = false;
        input.removeAttribute('aria-activedescendant');
        return;
      }
      empty.hidden = true;
      results.forEach(function (item, index) {
        var row = document.createElement('li');
        row.className = 'pw-palette__row';
        row.setAttribute('role', 'presentation');

        var link = document.createElement('a');
        link.className = 'pw-palette__item';
        link.href = item.href;
        link.id = 'palette-option-' + index;
        link.setAttribute('role', 'option');
        link.setAttribute('aria-selected', index === 0 ? 'true' : 'false');
        link.appendChild(iconNode(item.icon));

        var text = document.createElement('span');
        text.className = 'pw-palette__text';
        var title = document.createElement('span');
        title.className = 'pw-palette__item-title';
        title.textContent = item.title;
        var sub = document.createElement('span');
        sub.className = 'pw-palette__item-sub';
        sub.textContent = item.group + (item.sub ? ' · ' + item.sub : '');
        text.appendChild(title);
        text.appendChild(sub);
        link.appendChild(text);

        var badge = document.createElement('span');
        badge.className = 'pw-palette__group';
        badge.textContent = item.group;
        link.appendChild(badge);

        link.addEventListener('mouseenter', function () { setActive(index); });
        row.appendChild(link);
        list.appendChild(row);
      });
      setActive(0);
    }

    function openPalette() {
      if (!dialog.open) {
        if (typeof dialog.showModal === 'function') dialog.showModal();
        else dialog.setAttribute('open', 'open');
      }
      input.value = '';
      render();
      input.focus();
    }

    function closePalette() {
      if (typeof dialog.close === 'function') {
        if (dialog.open) dialog.close();
      } else {
        dialog.removeAttribute('open');
      }
    }

    all('[data-palette-open]').forEach(function (button) {
      button.addEventListener('click', function () { openPalette(); });
    });

    document.addEventListener('keydown', function (event) {
      if ((event.ctrlKey || event.metaKey) && (event.key === 'k' || event.key === 'K')) {
        event.preventDefault();
        openPalette();
      }
    });

    dialog.addEventListener('click', function (event) {
      if (event.target === dialog) closePalette();
    });

    input.addEventListener('input', function () { render(); });

    input.addEventListener('keydown', function (event) {
      if (event.key === 'ArrowDown') {
        event.preventDefault();
        setActive(active + 1);
      } else if (event.key === 'ArrowUp') {
        event.preventDefault();
        setActive(active - 1);
      } else if (event.key === 'Enter') {
        event.preventDefault();
        if (results[active]) {
          var href = results[active].href;
          closePalette();
          window.location.href = href;
        }
      } else if (event.key === 'Escape') {
        event.preventDefault();
        closePalette();
      }
    });
  }

  recordRecent();
  initNavGroups();
  initPins();
  initPalette();
})();
