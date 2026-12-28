/* ==========================================================================
   DevInsight live workspace helpers (vanilla JS, no build step)
   Shared by every page rendered through base_workspace.html:
   CSRF-aware fetch, project id lookup, toasts, polling and small DOM helpers.
   ========================================================================== */
(function () {
  'use strict';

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
    var headers = {};
    for (var key in (options.headers || {})) headers[key] = options.headers[key];
    headers['X-CSRFToken'] = DI.csrfToken();
    if (options.json) headers['Content-Type'] = 'application/json';
    options.headers = headers;
    options.credentials = options.credentials || 'same-origin';
    if (options.json && typeof options.body === 'object') {
      options.body = JSON.stringify(options.body);
    }
    return fetch(url, options).then(function (res) {
      if (!res.ok) {
        return res.json().catch(function () { return {}; }).then(function (data) {
          var err = new Error(
            data.detail || data.error || data.message ||
            ('Request failed (' + res.status + ')')
          );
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
  DI.qsa = function (sel, root) {
    return Array.prototype.slice.call((root || document).querySelectorAll(sel));
  };

  /* ---------- toasts ---------- */

  function toastKind(kind) {
    if (kind === 'error' || kind === 'danger') return 'danger';
    if (kind === 'success' || kind === 'ok') return 'ok';
    if (kind === 'warning' || kind === 'warn') return 'warn';
    return 'info';
  }

  DI.toast = function (text, kind) {
    var stack = document.getElementById('workspace-toast-stack') ||
      document.getElementById('toast-stack');
    if (!stack) {
      stack = document.createElement('div');
      stack.className = 'ds-toast-stack';
      stack.id = 'workspace-toast-stack';
      stack.setAttribute('aria-live', 'polite');
      document.body.appendChild(stack);
    }
    var el = document.createElement('div');
    el.className = 'ds-toast ds-toast--' + toastKind(kind);
    el.setAttribute('role', 'status');
    var span = document.createElement('span');
    span.className = 'ds-toast__text';
    span.textContent = text;
    var close = document.createElement('button');
    close.type = 'button';
    close.className = 'ds-toast__close';
    close.setAttribute('aria-label', 'Dismiss notification');
    close.innerHTML = '&times;';
    close.addEventListener('click', function () { el.remove(); });
    el.appendChild(span);
    el.appendChild(close);
    stack.appendChild(el);
    setTimeout(function () { if (el.parentNode) el.remove(); }, 7000);
  };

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

    function isTerminal(data) {
      if (!data) return false;
      if (data.is_terminal) return true;
      return ['done', 'failed', 'expired', 'succeeded', 'cancelled'].indexOf(data.status) !== -1;
    }

    function step() {
      if (stopped) return;
      DI.api(url)
        .then(function (data) {
          if (stopped) return;
          if (options.onUpdate) options.onUpdate(data);
          if (isTerminal(data)) {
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
})();
