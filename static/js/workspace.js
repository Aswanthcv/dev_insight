/* DevInsight live workspace shell and page interactions (vanilla JS).
   Sidebar drawer, project switcher menu, native dialogs, exact-name delete
   gating, server message toasts and ingestion job status polling. */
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

  /* ---------- mobile sidebar drawer ---------- */

  function initSidebar() {
    var toggle = document.getElementById('sidebar-toggle');
    var sidebar = document.getElementById('app-sidebar');
    var scrim = document.getElementById('sidebar-scrim');
    var closeBtn = document.getElementById('sidebar-close');
    if (!toggle || !sidebar) return;

    function isOpen() {
      return sidebar.classList.contains('is-open');
    }

    function setOpen(open, restoreFocus) {
      sidebar.classList.toggle('is-open', open);
      toggle.setAttribute('aria-expanded', open ? 'true' : 'false');
      toggle.setAttribute('aria-label', open ? 'Close navigation' : 'Open navigation');
      body.classList.toggle('pv-nav-open', open);
      if (scrim) scrim.hidden = !open;
      if (open) {
        if (closeBtn) closeBtn.focus();
      } else if (restoreFocus) {
        toggle.focus();
      }
    }

    toggle.addEventListener('click', function () {
      setOpen(!isOpen(), false);
    });

    if (closeBtn) {
      closeBtn.addEventListener('click', function () { setOpen(false, true); });
    }

    if (scrim) {
      scrim.addEventListener('click', function () { setOpen(false, true); });
    }

    all('a', sidebar).forEach(function (link) {
      link.addEventListener('click', function () {
        if (isOpen()) setOpen(false, false);
      });
    });

    document.addEventListener('keydown', function (event) {
      if (!isOpen()) return;
      if (event.key === 'Escape') {
        setOpen(false, true);
        return;
      }
      if (event.key !== 'Tab') return;
      var focusable = all('a[href], button:not([disabled])', sidebar).filter(function (el) {
        return !!(el.offsetWidth || el.offsetHeight || el.getClientRects().length);
      });
      if (!focusable.length) return;
      var first = focusable[0];
      var last = focusable[focusable.length - 1];
      if (event.shiftKey && document.activeElement === first) {
        event.preventDefault();
        last.focus();
      } else if (!event.shiftKey && document.activeElement === last) {
        event.preventDefault();
        first.focus();
      }
    });

    if (window.matchMedia) {
      var desktop = window.matchMedia('(min-width: 1025px)');
      var onChange = function (event) {
        if (event.matches && isOpen()) setOpen(false, false);
      };
      if (desktop.addEventListener) desktop.addEventListener('change', onChange);
    }
  }

  /* ---------- dropdown menus ---------- */

  function closeMenus(except) {
    all('[data-menu-trigger]').forEach(function (trigger) {
      if (trigger === except) return;
      trigger.setAttribute('aria-expanded', 'false');
      var panel = document.getElementById(trigger.getAttribute('aria-controls'));
      if (panel) panel.hidden = true;
    });
  }

  function initMenus() {
    all('[data-menu-trigger]').forEach(function (trigger) {
      var panel = document.getElementById(trigger.getAttribute('aria-controls'));
      if (!panel) return;
      trigger.addEventListener('click', function (event) {
        event.stopPropagation();
        var wasOpen = trigger.getAttribute('aria-expanded') === 'true';
        closeMenus(trigger);
        trigger.setAttribute('aria-expanded', wasOpen ? 'false' : 'true');
        panel.hidden = wasOpen;
        if (!wasOpen) {
          var firstItem = one('a, button', panel);
          if (firstItem) firstItem.focus();
        }
      });
    });

    document.addEventListener('click', function (event) {
      if (event.target && event.target.closest && event.target.closest('.ds-menu-wrap')) return;
      closeMenus(null);
    });

    document.addEventListener('keydown', function (event) {
      if (event.key !== 'Escape') return;
      var openTrigger = one('[data-menu-trigger][aria-expanded="true"]');
      if (!openTrigger) return;
      closeMenus(null);
      openTrigger.focus();
    });
  }

  /* ---------- server message toasts ---------- */

  function initToasts() {
    var stack = document.getElementById('workspace-toast-stack');
    if (!stack) return;
    all('.ds-toast__close', stack).forEach(function (button) {
      button.addEventListener('click', function () {
        var toast = button.closest('.ds-toast');
        if (toast) toast.remove();
      });
    });
    setTimeout(function () {
      all('.ds-toast', stack).forEach(function (toast) { toast.remove(); });
    }, 9000);
  }

  /* ---------- native dialogs, exact-name delete gating ---------- */

  function closeDialog(dialog) {
    if (typeof dialog.close === 'function') dialog.close();
    else dialog.removeAttribute('open');
  }

  function confirmMatches(input) {
    var expected = input.getAttribute('data-confirm-value') || '';
    return input.value === expected;
  }

  function syncConfirm(dialog) {
    all('[data-confirm-input]', dialog).forEach(function (input) {
      var matches = confirmMatches(input);
      all('[data-confirm-action]', dialog).forEach(function (action) {
        action.disabled = !matches;
      });
    });
  }

  function resetDialog(dialog) {
    all('[data-confirm-input]', dialog).forEach(function (input) {
      input.value = '';
    });
    syncConfirm(dialog);
  }

  function initDialogs() {
    all('[data-dialog-open]').forEach(function (trigger) {
      trigger.addEventListener('click', function () {
        var dialog = document.getElementById(trigger.getAttribute('data-dialog-open'));
        if (!dialog) return;
        resetDialog(dialog);
        if (typeof dialog.showModal === 'function') dialog.showModal();
        else dialog.setAttribute('open', 'open');
      });
    });

    all('dialog').forEach(function (dialog) {
      resetDialog(dialog);
      dialog.addEventListener('click', function (event) {
        if (event.target === dialog) closeDialog(dialog);
      });
      dialog.addEventListener('close', function () { resetDialog(dialog); });
      all('[data-dialog-close]', dialog).forEach(function (button) {
        button.addEventListener('click', function () { closeDialog(dialog); });
      });
      all('[data-confirm-input]', dialog).forEach(function (input) {
        input.addEventListener('input', function () { syncConfirm(dialog); });
        var form = input.closest('form');
        if (form) {
          form.addEventListener('submit', function (event) {
            if (!confirmMatches(input)) {
              event.preventDefault();
              input.focus();
            }
          });
        }
      });
    });
  }

  /* ---------- live ingestion job polling ---------- */

  function updateProgress(root, data) {
    var bar = one('[data-job-progress-bar]', root);
    var meter = one('[data-job-progress]', root);
    var pct = one('[data-job-progress-text]', root);
    var stage = one('[data-job-stage-label]', root);
    var message = one('[data-job-message]', root);
    var progress = parseInt(data.progress, 10);
    if (isNaN(progress)) progress = 0;
    if (progress < 0) progress = 0;
    if (progress > 100) progress = 100;
    if (bar) bar.style.width = progress + '%';
    if (meter) meter.setAttribute('aria-valuenow', String(progress));
    if (pct) pct.textContent = progress + '%';
    if (stage && data.stage_label) stage.textContent = data.stage_label;
    if (message && data.message) message.textContent = data.message;
  }

  function initJobPolling() {
    all('[data-job-poll]').forEach(function (root) {
      var url = root.getAttribute('data-job-poll');
      if (!url || typeof fetch !== 'function') return;
      var interval = parseInt(root.getAttribute('data-job-poll-interval') || '2500', 10);
      if (isNaN(interval) || interval < 1000) interval = 2500;
      var done = false;

      function schedule() {
        if (!done) setTimeout(step, interval);
      }

      function step() {
        if (done) return;
        fetch(url, {
          credentials: 'same-origin',
          headers: { 'X-Requested-With': 'XMLHttpRequest' }
        })
          .then(function (response) { return response.ok ? response.json() : null; })
          .then(function (data) {
            if (done) return;
            if (!data) {
              schedule();
              return;
            }
            updateProgress(root, data);
            if (data.is_terminal) {
              done = true;
              window.location.reload();
              return;
            }
            schedule();
          })
          .catch(function () { schedule(); });
      }

      schedule();
    });
  }

  initSidebar();
  initMenus();
  initToasts();
  initDialogs();
  initJobPolling();
})();
