/* Documentation Centre: scope switching + guarded generation. */
(function () {
  'use strict';

  var form = document.getElementById('doc-generate-form');
  if (!form) return;

  var radios = form.querySelectorAll('input[name="scope"]');
  var panels = form.querySelectorAll('[data-scope-target]');
  var selects = {
    file: document.getElementById('id_file_target'),
    symbol: document.getElementById('id_symbol_target')
  };

  function sync() {
    var scope = 'project';
    radios.forEach(function (r) { if (r.checked) scope = r.value; });
    panels.forEach(function (p) {
      var match = p.getAttribute('data-scope-target') === scope;
      p.hidden = !match;
      var sel = selects[p.getAttribute('data-scope-target')];
      if (sel) sel.disabled = !match;
    });
  }

  radios.forEach(function (r) { r.addEventListener('change', sync); });
  sync();

  function guard(btnLabel) {
    return function (e) {
      var scope = 'project';
      radios.forEach(function (r) { if (r.checked) scope = r.value; });
      if (scope !== 'project') {
        var sel = selects[scope];
        if (!sel || !sel.value) {
          e.preventDefault();
          DI.toast('Choose a ' + scope + ' first.', 'error');
          return;
        }
      }
      if (!window.confirm(btnLabel)) e.preventDefault();
    };
  }

  form.addEventListener('submit', guard('Run the documentation agent now? This may take a moment.'));

  var regen = document.getElementById('doc-regenerate-form');
  if (regen) regen.addEventListener('submit', guard('Regenerate this document? The current version is replaced.'));
})();
