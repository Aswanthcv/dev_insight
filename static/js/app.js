/* ==========================================================================
   DevInsight core UI script (vanilla JS, no build step)
   ========================================================================== */
(function () {
  'use strict';

  /* ---------- CSRF ---------- */

  function getCookie(name) {
    var match = document.cookie.match(new RegExp('(^|; )' + name + '=([^;]*)'));
    return match ? decodeURIComponent(match[2]) : null;
  }

  window.DI = window.DI || {};

  DI.csrfToken = function () {
    var token = getCookie('csrftoken');
    if (token) return token;
    // Fallback: a rendered form token (used when the cookie is not yet set).
    var field = document.querySelector('[name="csrfmiddlewaretoken"]');
    return field ? field.value : '';
  };

  /* Project id of the current page (/projects/<uuid>/…), or '' outside one. */
  DI.projectId = function () {
    var match = window.location.pathname.match(/\/projects\/([0-9a-f-]{36})\//);
    return match ? match[1] : '';
  };

  DI.api = function (url, options) {
    options = options || {};
    var headers = options.headers || {};
    headers['X-CSRFToken'] = DI.csrfToken();
    if (options.json) headers['Content-Type'] = 'application/json';
    options.headers = headers;
    options.credentials = options.credentials || 'same-origin';
    if (options.json && typeof options.body === 'object') {
      options.body = JSON.stringify(options.body);
    }
    return fetch(url, options).then(function (res) {
      if (res.status === 404 || res.status === 403) {
        return res.json().catch(function () { return {}; }).then(function (data) {
          var err = new Error(data.detail || data.message || ('Request failed (' + res.status + ')'));
          err.status = res.status;
          err.data = data;
          throw err;
        });
      }
      if (!res.ok) {
        return res.json().catch(function () { return {}; }).then(function (data) {
          var err = new Error(data.detail || data.error || ('Request failed (' + res.status + ')'));
          err.status = res.status;
          err.data = data;
          throw err;
        });
      }
      if (res.status === 204) return null;
      return res.json();
    });
  };

  DI.qs = function (sel, root) { return (root || document).querySelector(sel); };
  DI.qsa = function (sel, root) { return Array.prototype.slice.call((root || document).querySelectorAll(sel)); };

  /* ---------- toasts ---------- */

  DI.toast = function (text, kind) {
    var stack = document.getElementById('toast-stack');
    if (!stack) {
      stack = document.createElement('div');
      stack.className = 'toast-stack';
      stack.id = 'toast-stack';
      document.body.appendChild(stack);
    }
    var el = document.createElement('div');
    el.className = 'toast toast--' + (kind || 'info');
    el.setAttribute('role', 'status');
    var span = document.createElement('span');
    span.className = 'toast__text';
    span.textContent = text;
    var close = document.createElement('button');
    close.className = 'toast__close';
    close.setAttribute('aria-label', 'Dismiss');
    close.textContent = '\u00d7';
    close.addEventListener('click', function () { el.remove(); });
    el.appendChild(span);
    el.appendChild(close);
    stack.appendChild(el);
    setTimeout(function () { if (el.parentNode) el.remove(); }, 7000);
  };

  /* ---------- sidebar ---------- */

  function initSidebar() {
    var toggle = document.getElementById('sidebar-toggle');
    var sidebar = document.getElementById('app-sidebar');
    if (!toggle || !sidebar) return;

    var scrim = null;
    function setOpen(open) {
      sidebar.classList.toggle('is-open', open);
      toggle.setAttribute('aria-expanded', open ? 'true' : 'false');
      if (open) {
        if (!scrim) {
          scrim = document.createElement('div');
          scrim.className = 'sidebar-scrim';
          scrim.addEventListener('click', function () { setOpen(false); });
          document.body.appendChild(scrim);
        }
      } else if (scrim) {
        scrim.remove();
        scrim = null;
      }
    }
    toggle.addEventListener('click', function () {
      setOpen(!sidebar.classList.contains('is-open'));
    });
    document.addEventListener('keydown', function (e) {
      if (e.key === 'Escape') setOpen(false);
    });
  }

  /* ---------- project switcher ---------- */

  function initProjectSwitcher() {
    var sel = document.getElementById('project-switcher');
    if (!sel) return;
    sel.addEventListener('change', function () {
      if (sel.value) window.location.href = sel.value;
    });
  }

  /* ---------- toasts from server messages ---------- */

  function initToasts() {
    var stack = document.getElementById('toast-stack');
    if (!stack) return;
    DI.qsa('.toast__close', stack).forEach(function (btn) {
      btn.addEventListener('click', function () { btn.closest('.toast').remove(); });
    });
    setTimeout(function () {
      DI.qsa('.toast', stack).forEach(function (t) { t.remove(); });
    }, 9000);
  }

  /* ---------- confirm dialogs ---------- */

  DI.confirmSubmit = function (form, message) {
    form.addEventListener('submit', function (e) {
      if (!window.confirm(message || 'Are you sure?')) e.preventDefault();
    });
  };

  /* ---------- generic polling helper ---------- */

  DI.poll = function (url, options) {
    options = options || {};
    var interval = options.interval || 1000;
    var stopped = false;
    var timer = null;

    function step() {
      if (stopped) return;
      DI.api(url)
        .then(function (data) {
          if (stopped) return;
          if (options.onUpdate) options.onUpdate(data);
          if (data && data.status && ['done', 'failed', 'expired'].indexOf(data.status) !== -1) {
            if (options.onComplete) options.onComplete(data);
            return;
          }
          timer = setTimeout(step, interval);
        })
        .catch(function (err) {
          if (stopped) return;
          if (options.onError) options.onError(err);
          else timer = setTimeout(step, Math.max(interval, 2500));
        });
    }
    step();
    return { stop: function () { stopped = true; if (timer) clearTimeout(timer); } };
  };

  /* ---------- active nav item ---------- */

  function initActiveNav() {
    var path = window.location.pathname;
    var best = null;
    var bestLen = -1;
    DI.qsa('.sidebar__nav .nav-item').forEach(function (link) {
      var href = link.getAttribute('href') || '';
      if (!href) return;
      var hit = (href === '/') ? (path === '/') : path.indexOf(href) === 0;
      if (hit && href.length > bestLen) { best = link; bestLen = href.length; }
    });
    if (best) best.classList.add('is-active');
  }

  /* ---------- init ---------- */

  document.addEventListener('DOMContentLoaded', function () {
    initSidebar();
    initProjectSwitcher();
    initToasts();
    initActiveNav();
  });
})();
