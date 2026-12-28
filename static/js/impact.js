/* Change Impact: target kind toggle, typeahead search and submit guard. */
(function () {
  'use strict';

  var form = document.getElementById('impact-form');
  if (!form) return;

  var kindInput = document.getElementById('id_target_kind');
  var group = document.getElementById('impact-kind-group');
  var target = document.getElementById('id_target_key');
  var hint = document.getElementById('target-hint');
  var box = document.getElementById('target-suggestions');
  var searchUrl = form.getAttribute('data-search-url');
  var kind = 'file';
  var timer = null;
  var current = [];

  if (group) {
    group.addEventListener('click', function (e) {
      var btn = e.target.closest('button[data-kind]');
      if (!btn) return;
      kind = btn.getAttribute('data-kind');
      kindInput.value = kind;
      Array.prototype.forEach.call(group.querySelectorAll('button'), function (b) {
        b.classList.toggle('is-active', b === btn);
      });
      if (hint) {
        hint.textContent = kind === 'file'
          ? 'Start typing a file path.'
          : 'Start typing a qualified symbol name.';
      }
      if (target) target.placeholder = kind === 'file'
        ? 'src/billing/invoice.py'
        : 'billing.invoice.Invoice.total';
      hide();
    });
  }

  function hide() {
    if (box) { box.hidden = true; box.innerHTML = ''; }
    current = [];
  }

  function show(results) {
    if (!box) return;
    box.innerHTML = '';
    if (!results.length) {
      box.hidden = true;
      return;
    }
    results.forEach(function (r) {
      var row = document.createElement('button');
      row.type = 'button';
      row.className = 'module-item';
      row.style.border = '0';
      row.style.borderBottom = '1px solid var(--line-soft)';
      row.style.borderRadius = '0';

      var label = document.createElement('span');
      label.className = 'truncate mono';
      label.style.fontSize = '12px';
      label.textContent = r.label;

      var detail = document.createElement('span');
      detail.className = 'module-item__count';
      detail.textContent = r.kind;

      row.appendChild(label);
      row.appendChild(detail);
      row.title = r.detail || '';
      row.addEventListener('click', function () {
        target.value = r.label;
        hide();
        target.focus();
      });
      box.appendChild(row);
    });
    box.hidden = false;
  }

  if (target && searchUrl) {
    target.addEventListener('input', function () {
      clearTimeout(timer);
      var q = target.value.trim();
      if (q.length < 2) { hide(); return; }
      timer = setTimeout(function () {
        DI.api(searchUrl + '?q=' + encodeURIComponent(q))
          .then(function (data) {
            var results = (data.results || []).filter(function (r) {
              return kind === 'file' ? r.kind === 'file' : r.kind === 'symbol';
            });
            current = results;
            show(results);
          })
          .catch(hide);
      }, 180);
    });
    target.addEventListener('blur', function () { setTimeout(hide, 160); });
    target.addEventListener('keydown', function (e) {
      if (e.key === 'Escape') hide();
    });
  }

  form.addEventListener('submit', function (e) {
    if (!target.value.trim()) {
      e.preventDefault();
      DI.toast('Choose the component you want to change.', 'error');
      target.focus();
      return;
    }
    var change = document.getElementById('id_proposed_change');
    if (!change || change.value.trim().length < 10) {
      e.preventDefault();
      DI.toast('Describe the proposed change (10+ characters).', 'error');
      if (change) change.focus();
      return;
    }
    if (!window.confirm('Run the change impact analysis now?')) e.preventDefault();
  });
})();
