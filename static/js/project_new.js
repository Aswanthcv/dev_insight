/* Source-type panel switching and folder-upload path capture. */
(function () {
  'use strict';

  var form = document.getElementById('project-create-form');
  if (!form) return;

  var radios = form.querySelectorAll('input[name="source_type"]');
  var panels = form.querySelectorAll('.source-panel');
  var directoryInput = document.getElementById('id_directory_files');
  var directoryPaths = document.getElementById('id_directory_paths');

  function sync() {
    var value = '';
    radios.forEach(function (r) { if (r.checked) value = r.value; });
    panels.forEach(function (p) {
      p.hidden = p.getAttribute('data-source') !== value;
    });
  }

  radios.forEach(function (r) { r.addEventListener('change', sync); });
  sync();

  /* Django strips uploaded filenames to their basename, so mirror the
     browser's folder structure into a hidden JSON list in file order. The
     first segment is the selected folder itself and becomes the project root. */
  function syncDirectoryPaths() {
    if (!directoryPaths) return;
    var paths = [];
    if (directoryInput && directoryInput.files) {
      Array.prototype.forEach.call(directoryInput.files, function (file) {
        var rel = file.webkitRelativePath || file.name || '';
        var parts = rel.split(/[\\/]+/).filter(Boolean);
        if (parts.length > 1) parts = parts.slice(1);
        paths.push(parts.join('/'));
      });
    }
    directoryPaths.value = JSON.stringify(paths);
  }

  if (directoryInput) {
    directoryInput.addEventListener('change', syncDirectoryPaths);
    syncDirectoryPaths();
  }
  form.addEventListener('submit', syncDirectoryPaths);
})();
