/* Source-type panel switching for the project creation form. */
(function () {
  'use strict';
  var form = document.getElementById('project-create-form');
  if (!form) return;

  var radios = form.querySelectorAll('input[name="source_type"]');
  var panels = form.querySelectorAll('.source-panel');

  function sync() {
    var value = '';
    radios.forEach(function (r) { if (r.checked) value = r.value; });
    panels.forEach(function (p) {
      p.hidden = p.getAttribute('data-source') !== value;
    });
  }

  radios.forEach(function (r) { r.addEventListener('change', sync); });
  sync();
})();
