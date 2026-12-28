/* Project settings: guarded destructive confirmations. */
(function () {
  'use strict';

  var del = document.getElementById('delete-project-form');
  if (del) {
    del.addEventListener('submit', function (e) {
      var input = del.querySelector('input[name="confirm"]');
      var expected = (input && input.placeholder) || '';
      if (!input || input.value.trim() !== expected) {
        e.preventDefault();
        DI.toast('Type the project name exactly to confirm deletion.', 'error');
        if (input) input.focus();
      } else if (!window.confirm('Delete "' + expected + '" and every derived record? This cannot be undone.')) {
        e.preventDefault();
      }
    });
  }

  DI.qsa('form[data-confirm]').forEach(function (form) {
    form.addEventListener('submit', function (e) {
      if (!window.confirm(form.getAttribute('data-confirm'))) e.preventDefault();
    });
  });
})();
