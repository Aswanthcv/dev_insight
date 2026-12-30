/* DevInsight playful shell interactions (vanilla JS, shared by live + preview).
   Collapsible nav groups and pinned projects.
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

  initNavGroups();
  initPins();
})();
