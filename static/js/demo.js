/* UI preview interactions (Phase 4).
   Front-end only: navigation, menus, tabs, dialogs, toasts, sample forms, the
   Add project walkthrough, Overview / Project settings actions and the
   Explorer, Digital twin, Architecture, Documentation, Change impact, Ask
   repository and Memory controllers. Everything reads the embedded sample
   payloads; nothing here talks to a backend or changes project data. */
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

  /* ---------- toasts ---------- */

  function showToast(message, kind) {
    var stack = document.getElementById('pv-toast-stack');
    if (!stack) return;
    var toast = document.createElement('div');
    toast.className = 'ds-toast ds-toast--' + (kind || 'info');
    toast.setAttribute('role', 'status');
    var text = document.createElement('span');
    text.className = 'ds-toast__text';
    text.textContent = message;
    var close = document.createElement('button');
    close.type = 'button';
    close.className = 'ds-toast__close';
    close.setAttribute('aria-label', 'Dismiss notification');
    close.textContent = '\u00d7';
    close.addEventListener('click', function () { toast.remove(); });
    toast.appendChild(text);
    toast.appendChild(close);
    stack.appendChild(toast);
    setTimeout(function () {
      if (toast.parentNode) toast.remove();
    }, 4600);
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

  /* ---------- dialogs & drawers ---------- */

  function closeDialog(dialog) {
    if (typeof dialog.close === 'function') dialog.close();
    else dialog.removeAttribute('open');
  }

  function syncConfirm(dialog) {
    all('[data-confirm-input]', dialog).forEach(function (input) {
      var expected = input.getAttribute('data-confirm-value') || '';
      var matches = input.value === expected;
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
      });
    });
  }

  /* ---------- sample forms (always read-only) ---------- */

  function initDemoForms() {
    all('form[data-demo-form]').forEach(function (form) {
      form.addEventListener('submit', function (event) {
        event.preventDefault();
        var message = form.getAttribute('data-demo-message') || 'This form is read-only.';
        showToast(message, form.getAttribute('data-demo-kind') || 'info');
      });
    });
  }

  /* ---------- tabs ---------- */

  function initTabs() {
    all('[data-tabs]').forEach(function (root) {
      var tabs = all('[role="tab"]', root);
      var panels = all('[role="tabpanel"]', root);
      if (!tabs.length) return;

      function activate(tab, moveFocus) {
        tabs.forEach(function (item) {
          var selected = item === tab;
          item.setAttribute('aria-selected', selected ? 'true' : 'false');
          item.setAttribute('tabindex', selected ? '0' : '-1');
        });
        panels.forEach(function (panel) {
          panel.hidden = panel.id !== tab.getAttribute('aria-controls');
        });
        if (moveFocus) tab.focus();
      }

      tabs.forEach(function (tab, index) {
        tab.addEventListener('click', function () { activate(tab, false); });
        tab.addEventListener('keydown', function (event) {
          var next = -1;
          if (event.key === 'ArrowRight') next = (index + 1) % tabs.length;
          else if (event.key === 'ArrowLeft') next = (index - 1 + tabs.length) % tabs.length;
          else if (event.key === 'Home') next = 0;
          else if (event.key === 'End') next = tabs.length - 1;
          if (next < 0) return;
          event.preventDefault();
          activate(tabs[next], true);
        });
      });
    });
  }

  /* ---------- single-select button groups (segmented, filter chips) ---------- */

  function initToggleGroups() {
    all('[data-toggle-group]').forEach(function (group) {
      var buttons = all('button', group);
      buttons.forEach(function (button) {
        button.addEventListener('click', function () {
          buttons.forEach(function (item) {
            item.setAttribute('aria-pressed', item === button ? 'true' : 'false');
          });
          var target = group.getAttribute('data-toggle-target');
          if (target) {
            var output = document.getElementById(target);
            if (output) output.textContent = (button.textContent || '').trim();
          }
        });
      });
    });
  }

  /* ---------- demo actions: toast buttons, copy, dropzone, search shortcut ---------- */

  function initDemoActions() {
    all('[data-toast]').forEach(function (trigger) {
      trigger.addEventListener('click', function () {
        showToast(trigger.getAttribute('data-toast'), trigger.getAttribute('data-toast-kind') || 'info');
        closeMenus(null);
      });
    });

    all('[data-copy]').forEach(function (button) {
      button.addEventListener('click', function () {
        var source = document.getElementById(button.getAttribute('data-copy'));
        var text = source ? (source.textContent || '') : '';
        function copied() {
          showToast('Copied to clipboard.', 'ok');
        }
        function failed() {
          showToast('Could not copy automatically. Select the text instead.', 'danger');
        }
        if (navigator.clipboard && navigator.clipboard.writeText) {
          navigator.clipboard.writeText(text).then(copied, failed);
        } else {
          showToast('Copy is not available in this browser.', 'warn');
        }
      });
    });

    var zone = document.getElementById('sg-dropzone');
    var input = document.getElementById('sg-dropzone-input');
    var output = document.getElementById('sg-dropzone-file');
    if (zone && input) {
      function describe() {
        if (!output) return;
        if (input.files && input.files.length) {
          var file = input.files[0];
          var size = Math.max(1, Math.round(file.size / 1024));
          output.textContent = file.name + ' \u00b7 ' + size + ' KB \u2014 selected';
          zone.classList.add('has-file');
        } else {
          output.textContent = 'No file selected yet.';
          zone.classList.remove('has-file');
        }
      }
      input.addEventListener('change', describe);
      ['dragenter', 'dragover'].forEach(function (name) {
        zone.addEventListener(name, function (event) {
          event.preventDefault();
          zone.classList.add('is-dragover');
        });
      });
      ['dragleave', 'drop'].forEach(function (name) {
        zone.addEventListener(name, function (event) {
          event.preventDefault();
          zone.classList.remove('is-dragover');
        });
      });
      zone.addEventListener('drop', function (event) {
        if (event.dataTransfer && event.dataTransfer.files && event.dataTransfer.files.length) {
          input.files = event.dataTransfer.files;
          describe();
        }
      });
    }

    document.addEventListener('keydown', function (event) {
      if (event.key !== '/' || event.ctrlKey || event.metaKey || event.altKey) return;
      var target = event.target;
      var tag = (target && target.tagName ? target.tagName : '').toLowerCase();
      if (tag === 'input' || tag === 'textarea' || tag === 'select') return;
      if (target && target.isContentEditable) return;
      var search = document.getElementById('sg-search-input');
      if (!search) return;
      event.preventDefault();
      search.focus();
    });
  }

  /* ---------- Add project walkthrough ---------- */

  function initAddProject() {
    var form = one('[data-add-project-form]');
    if (!form) return;

    var result = one('[data-add-result]');
    var nameInput = one('#pv-add-name', form);
    var descInput = one('#pv-add-description', form);
    var radios = all('[data-add-source-radio]', form);
    var options = all('[data-add-source-option]', form);
    var panels = all('[data-add-source-panel]', form);
    var fields = {
      name: nameInput,
      archive: one('#pv-add-archive', form),
      directory: one('#pv-add-directory', form),
      github: one('#pv-add-github', form)
    };
    var sampleFiles = {};
    var activeSource = 'zip';
    var samples = {
      zip: {
        name: 'billing-service',
        description: 'Invoice, tax and reporting modules for the billing service.',
        fileText: 'billing-service.zip · ZIP archive'
      },
      directory: {
        name: 'billing-service',
        description: 'Invoice, tax and reporting modules for the billing service.',
        fileText: 'billing-service/ · folder'
      },
      github: {
        name: 'billing-service',
        description: 'Invoice, tax and reporting modules for the billing service.',
        url: 'https://github.com/acme/billing-service'
      }
    };

    function currentRadio() {
      for (var i = 0; i < radios.length; i += 1) {
        if (radios[i].checked) return radios[i];
      }
      return radios[0];
    }

    function setError(key, message) {
      var error = one('[data-add-error="' + key + '"]', form);
      var field = fields[key];
      if (error) {
        error.textContent = message || '';
        error.hidden = !message;
      }
      if (field) {
        if (message) field.setAttribute('aria-invalid', 'true');
        else field.removeAttribute('aria-invalid');
      }
    }

    function clearErrors() {
      all('[data-add-error]', form).forEach(function (error) {
        error.textContent = '';
        error.hidden = true;
      });
      all('[aria-invalid="true"]', form).forEach(function (field) {
        field.removeAttribute('aria-invalid');
      });
    }

    function showSource(key) {
      activeSource = key;
      options.forEach(function (option) {
        var isActive = option.getAttribute('data-add-source-option') === key;
        option.classList.toggle('is-selected', isActive);
      });
      panels.forEach(function (panel) {
        panel.hidden = panel.getAttribute('data-add-source-panel') !== key;
      });
    }

    function syncSampleMarkers() {
      all('[data-add-sample-file]', form).forEach(function (marker) {
        var key = marker.getAttribute('data-add-sample-file');
        var sample = samples[key];
        var text = one('[data-add-sample-file-text]', marker);
        if (sampleFiles[key] && sample && text) {
          text.textContent = sample.fileText || '';
          marker.hidden = false;
        } else {
          marker.hidden = true;
        }
      });
      updateFileLabels();
    }

    function updateFileLabels() {
      var zipLabel = one('[data-add-file-name="zip"]', form);
      if (zipLabel) {
        if (sampleFiles.zip) {
          zipLabel.textContent = 'billing-service.zip selected';
        } else if (fields.archive && fields.archive.files && fields.archive.files.length) {
          zipLabel.textContent = fields.archive.files[0].name;
        } else {
          zipLabel.textContent = 'Drop a .zip here or browse';
        }
      }
      var folderLabel = one('[data-add-file-name="directory"]', form);
      if (folderLabel) {
        if (sampleFiles.directory) {
          folderLabel.textContent = 'billing-service/ selected';
        } else if (fields.directory && fields.directory.files && fields.directory.files.length) {
          var files = fields.directory.files;
          var first = files[0];
          if (files.length === 1) {
            folderLabel.textContent = first.webkitRelativePath || first.name;
          } else {
            var folderName = first.webkitRelativePath ? first.webkitRelativePath.split('/')[0] : '';
            folderLabel.textContent = folderName ? folderName + ' · ' + files.length + ' files' : files.length + ' files selected';
          }
        } else {
          folderLabel.textContent = 'Choose a folder to analyse';
        }
      }
    }

    function isGithubName(value) {
      if (!value) return false;
      var allowed = 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789._-';
      for (var i = 0; i < value.length; i += 1) {
        if (allowed.indexOf(value.charAt(i)) === -1) return false;
      }
      return true;
    }

    function githubError(raw) {
      var value = String(raw || '').trim();
      if (!value) return 'Enter a public GitHub repository URL.';
      if (value.indexOf('https://') !== 0) return 'Only HTTPS GitHub URLs are accepted.';
      var parsed = document.createElement('a');
      parsed.href = value;
      if (parsed.protocol !== 'https:') return 'Only HTTPS GitHub URLs are accepted.';
      if (parsed.username || parsed.password) return 'Credentials in the URL are not allowed.';
      var host = String(parsed.hostname || '').toLowerCase();
      if (host !== 'github.com' && host !== 'www.github.com') {
        return 'Only repositories on github.com are supported.';
      }
      if (parsed.port) return 'Custom ports are not allowed.';
      if (parsed.search || parsed.hash || value.indexOf('?') !== -1 || value.indexOf('#') !== -1) {
        return 'Query strings and fragments are not allowed.';
      }
      var parts = parsed.pathname.split('/').filter(function (part) {
        return part.length > 0;
      });
      if (parts.length !== 2 || !isGithubName(parts[0]) || !isGithubName(parts[1])) {
        return 'URL must look like https://github.com/owner/repository.';
      }
      return '';
    }

    function showResult() {
      if (!result) return;
      var radio = currentRadio();
      var sourceKey = radio ? radio.value : activeSource;
      var label = radio ? (radio.getAttribute('data-source-label') || radio.value) : sourceKey;
      var name = nameInput ? nameInput.value.trim() : '';
      var detail = '';
      var sample = samples[sourceKey];
      if (sourceKey === 'zip') {
        if (fields.archive && fields.archive.files && fields.archive.files.length) {
          detail = fields.archive.files[0].name;
        } else if (sampleFiles.zip && sample) {
          detail = sample.fileText;
        }
      } else if (sourceKey === 'directory') {
        if (fields.directory && fields.directory.files && fields.directory.files.length) {
          var first = fields.directory.files[0];
          var folder = first.webkitRelativePath ? first.webkitRelativePath.split('/')[0] : fields.directory.files.length + ' files selected';
          detail = folder;
        } else if (sampleFiles.directory && sample) {
          detail = sample.fileText;
        }
      } else if (fields.github) {
        detail = fields.github.value.trim();
      }
      var nameOut = one('[data-result-name]', result);
      var sourceOut = one('[data-result-source]', result);
      var detailOut = one('[data-result-detail]', result);
      if (nameOut) nameOut.textContent = name;
      if (sourceOut) sourceOut.textContent = label;
      if (detailOut) detailOut.textContent = detail;
      result.hidden = false;
      if (result.scrollIntoView) result.scrollIntoView({ block: 'nearest' });
      result.focus();
    }

    function validate() {
      clearErrors();
      var first = null;
      var name = nameInput ? nameInput.value.trim() : '';
      var message = '';
      if (!name) message = 'Enter a project name.';
      else if (name.length < 2) message = 'Project name must be at least 2 characters.';
      if (message) {
        setError('name', message);
        first = nameInput;
      }

      var radio = currentRadio();
      var key = radio ? radio.value : '';
      if (key === 'zip') {
        var zipFile = fields.archive && fields.archive.files && fields.archive.files.length ? fields.archive.files[0] : null;
        if (!zipFile && !sampleFiles.zip) {
          setError('archive', 'Choose a ZIP archive to upload.');
          if (!first) first = fields.archive;
        } else if (zipFile) {
          var fileName = String(zipFile.name || '').toLowerCase();
          if (fileName.slice(-4) !== '.zip') {
            setError('archive', 'Only .zip archives are accepted.');
            if (!first) first = fields.archive;
          }
        }
      } else if (key === 'directory') {
        var hasFolder = fields.directory && fields.directory.files && fields.directory.files.length;
        if (!hasFolder && !sampleFiles.directory) {
          setError('directory', 'Choose a folder containing your project files.');
          if (!first) first = fields.directory;
        }
      } else if (key === 'github') {
        var urlError = githubError(fields.github ? fields.github.value : '');
        if (urlError) {
          setError('github', urlError);
          if (!first) first = fields.github;
        }
      }
      if (first) {
        first.focus();
        return false;
      }
      return true;
    }

    function resetForm(focusName) {
      clearErrors();
      sampleFiles = {};
      if (nameInput) nameInput.value = '';
      if (descInput) descInput.value = '';
      if (fields.archive) fields.archive.value = '';
      if (fields.directory) fields.directory.value = '';
      if (fields.github) fields.github.value = '';
      radios.forEach(function (radio) {
        radio.checked = radio.value === 'zip';
      });
      syncSampleMarkers();
      showSource('zip');
      if (result) result.hidden = true;
      if (focusName && nameInput) nameInput.focus();
    }

    showSource('zip');
    syncSampleMarkers();

    radios.forEach(function (radio) {
      radio.addEventListener('change', function () {
        showSource(radio.value);
        clearErrors();
      });
    });

    if (nameInput) {
      nameInput.addEventListener('input', function () { setError('name', ''); });
    }
    if (fields.github) {
      fields.github.addEventListener('input', function () { setError('github', ''); });
    }
    if (fields.archive) {
      fields.archive.addEventListener('change', function () {
        if (fields.archive.files && fields.archive.files.length) sampleFiles.zip = false;
        syncSampleMarkers();
        setError('archive', '');
      });
    }
    if (fields.directory) {
      fields.directory.addEventListener('change', function () {
        if (fields.directory.files && fields.directory.files.length) sampleFiles.directory = false;
        syncSampleMarkers();
        setError('directory', '');
      });
    }

    all('[data-add-sample]', form).forEach(function (button) {
      button.addEventListener('click', function () {
        var key = button.getAttribute('data-add-sample');
        var sample = samples[key];
        if (!sample) return;
        var radio = one('[data-add-source-radio][value="' + key + '"]', form);
        if (radio) radio.checked = true;
        showSource(key);
        clearErrors();
        if (nameInput) nameInput.value = sample.name;
        if (descInput) descInput.value = sample.description || '';
        if (key === 'github' && fields.github) {
          fields.github.value = sample.url || '';
        } else if (key === 'zip' && fields.archive) {
          sampleFiles.zip = true;
          fields.archive.value = '';
        } else if (key === 'directory' && fields.directory) {
          sampleFiles.directory = true;
          fields.directory.value = '';
        }
        syncSampleMarkers();
        showToast('Example details filled.', 'info');
      });
    });

    form.addEventListener('submit', function (event) {
      event.preventDefault();
      if (validate()) showResult();
    });

    form.addEventListener('reset', function (event) {
      event.preventDefault();
      resetForm(false);
    });

    var again = result ? one('[data-add-project-again]', result) : null;
    if (again) {
      again.addEventListener('click', function () {
        resetForm(true);
      });
    }
  }

  /* ======================================================================
     Phase 3 shared helpers
     ====================================================================== */

  function el(tag, className, text) {
    var node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined && text !== null) node.textContent = String(text);
    return node;
  }

  function clearNode(node) {
    if (!node) return;
    while (node.firstChild) node.removeChild(node.firstChild);
  }

  function makeBadge(text, tone) {
    return el('span', 'ds-badge ds-badge--' + (tone || 'neutral'), text);
  }

  function makeIcon(name) {
    var ns = 'http://www.w3.org/2000/svg';
    var svg = document.createElementNS(ns, 'svg');
    svg.setAttribute('class', 'ds-icon');
    svg.setAttribute('aria-hidden', 'true');
    svg.setAttribute('focusable', 'false');
    var use = document.createElementNS(ns, 'use');
    use.setAttribute('href', '/static/icons/sprite.svg#i-' + name);
    svg.appendChild(use);
    return svg;
  }

  function appendFact(list, label, value, mono) {
    var row = el('div');
    row.appendChild(el('dt', '', label));
    row.appendChild(el('dd', mono ? 'pv-drawer-mono' : '', value));
    list.appendChild(row);
  }

  function appendBadges(parent, items) {
    var wrap = el('div', 'pv-drawer-badges');
    items.forEach(function (item) {
      wrap.appendChild(makeBadge(item.text, item.tone));
    });
    parent.appendChild(wrap);
    return wrap;
  }

  function appendDrawerSection(stack, title) {
    var section = el('section', 'pv-drawer-section');
    if (title) section.appendChild(el('h3', 'pv-drawer-section__title', title));
    stack.appendChild(section);
    return section;
  }

  function appendBulletList(parent, items, className) {
    var list = el('ul', className || 'pv-drawer-list');
    items.forEach(function (item) {
      list.appendChild(el('li', '', item));
    });
    parent.appendChild(list);
    return list;
  }

  function openModal(dialog) {
    if (!dialog) return;
    if (typeof dialog.showModal === 'function') {
      if (!dialog.open) dialog.showModal();
    } else {
      dialog.setAttribute('open', 'open');
    }
  }

  function isNarrowExplorer() {
    return !!(window.matchMedia && window.matchMedia('(max-width: 980px)').matches);
  }

  function readJson(id) {
    var node = document.getElementById(id);
    if (!node) return null;
    try {
      return JSON.parse(node.textContent);
    } catch (err) {
      return null;
    }
  }

  function parseLineRange(value) {
    if (!value) return null;
    var parts = String(value).split('-');
    var start = parseInt(parts[0], 10);
    var end = parts.length > 1 ? parseInt(parts[1], 10) : start;
    if (isNaN(start) || isNaN(end)) return null;
    if (start < 1 || end < start) return null;
    return { start: start, end: end };
  }

  /* ---------- syntax highlighting (safe, text-only tokens) ---------- */

  function makeWordSet(words) {
    var map = {};
    words.split(' ').forEach(function (word) {
      if (word) map[word] = true;
    });
    return map;
  }

  var CODE_KEYWORDS = {
    py: makeWordSet('def class return import from as if elif else for while in not and or is None True False try except finally raise with lambda pass yield break continue global nonlocal assert async await del match case'),
    js: makeWordSet('const let var function return import export from default async await if else for while new class extends this typeof null undefined true false try catch finally throw switch case break continue in of instanceof void delete yield static get set'),
    ts: makeWordSet('const let var function return import export from default async await if else for while new class extends this typeof null undefined true false try catch finally throw switch case break continue in of instanceof void delete yield static get set interface type enum implements public private protected readonly as declare namespace abstract'),
    kt: makeWordSet('package import fun class data enum object interface val var return if else when for while in is as null true false override private public internal suspend companion sealed open abstract constructor init this super try catch finally throw by where out lateinit const'),
    gql: makeWordSet('type query mutation schema enum interface input scalar extend implements on fragment directive true false null subscription')
  };

  function isIdentStart(ch) {
    return (ch >= 'A' && ch <= 'Z') || (ch >= 'a' && ch <= 'z') || ch === '_' || ch === '$';
  }

  function isIdentChar(ch) {
    return isIdentStart(ch) || (ch >= '0' && ch <= '9');
  }

  function isDigitChar(ch) {
    return ch >= '0' && ch <= '9';
  }

  function appendToken(node, className, text) {
    if (!text) return;
    if (!className) {
      node.appendChild(document.createTextNode(text));
      return;
    }
    node.appendChild(el('span', className, text));
  }

  function highlightMarkdown(parent, text) {
    var trimmed = text.trim();
    if (trimmed.charAt(0) === '#') {
      parent.appendChild(el('span', 'tok-head', text));
      return;
    }
    var parts = text.split('`');
    parts.forEach(function (part, index) {
      appendToken(parent, index % 2 === 1 ? 'tok-str' : '', part);
    });
  }

  function highlightLine(parent, text, langClass) {
    var lang = langClass || 'text';
    if (lang === 'md') {
      highlightMarkdown(parent, text);
      return;
    }
    var keywords = CODE_KEYWORDS[lang] || CODE_KEYWORDS.js;
    var commentStart = (lang === 'py' || lang === 'gql') ? '#' : '//';
    var buffer = '';
    var i = 0;
    var length = text.length;

    while (i < length) {
      var ch = text.charAt(i);
      var next = text.charAt(i + 1);

      if (text.substr(i, commentStart.length) === commentStart) {
        appendToken(parent, '', buffer);
        buffer = '';
        appendToken(parent, 'tok-com', text.slice(i));
        return;
      }

      if (ch === '/' && next === '*' && lang !== 'py' && lang !== 'gql') {
        var blockEnd = text.indexOf('*/', i + 2);
        appendToken(parent, '', buffer);
        buffer = '';
        if (blockEnd === -1) {
          appendToken(parent, 'tok-com', text.slice(i));
          return;
        }
        appendToken(parent, 'tok-com', text.slice(i, blockEnd + 2));
        i = blockEnd + 2;
        continue;
      }

      if (lang === 'py') {
        var triple = text.substr(i, 3);
        if (triple === '"""' || triple === "'''") {
          appendToken(parent, '', buffer);
          buffer = '';
          var closeAt = text.indexOf(triple, i + 3);
          if (closeAt === -1) {
            appendToken(parent, 'tok-str', text.slice(i));
            return;
          }
          appendToken(parent, 'tok-str', text.slice(i, closeAt + 3));
          i = closeAt + 3;
          continue;
        }
      }

      if (ch === '"' || ch === "'" || ch === '`') {
        appendToken(parent, '', buffer);
        buffer = '';
        var j = i + 1;
        while (j < length) {
          var c = text.charAt(j);
          if (c === '\\') {
            j += 2;
            continue;
          }
          if (c === ch) {
            j += 1;
            break;
          }
          j += 1;
        }
        appendToken(parent, 'tok-str', text.slice(i, j));
        i = j;
        continue;
      }

      if (ch === '@' && isIdentStart(next)) {
        appendToken(parent, '', buffer);
        buffer = '';
        var d = i + 1;
        while (d < length && (isIdentChar(text.charAt(d)) || text.charAt(d) === '.')) d += 1;
        appendToken(parent, 'tok-dec', text.slice(i, d));
        i = d;
        continue;
      }

      if (isDigitChar(ch) && !isIdentChar(text.charAt(i - 1) || '')) {
        appendToken(parent, '', buffer);
        buffer = '';
        var n = i + 1;
        while (n < length) {
          var nc = text.charAt(n);
          if (isDigitChar(nc) || isIdentChar(nc) || nc === '.' || nc === '_') n += 1;
          else break;
        }
        appendToken(parent, 'tok-num', text.slice(i, n));
        i = n;
        continue;
      }

      if (isIdentStart(ch)) {
        var start = i;
        i += 1;
        while (i < length && isIdentChar(text.charAt(i))) i += 1;
        var word = text.slice(start, i);
        var k = i;
        while (k < length && text.charAt(k) === ' ') k += 1;
        var callFollows = text.charAt(k) === '(';
        var tokenClass = '';
        if (keywords[word]) tokenClass = 'tok-kw';
        else if (callFollows) tokenClass = 'tok-fn';
        else if (word.charAt(0) >= 'A' && word.charAt(0) <= 'Z') tokenClass = 'tok-type';
        if (tokenClass) {
          appendToken(parent, '', buffer);
          buffer = '';
          appendToken(parent, tokenClass, word);
        } else {
          buffer += word;
        }
        continue;
      }

      buffer += ch;
      i += 1;
    }

    appendToken(parent, '', buffer);
  }

  /* ---------- Explorer ---------- */

  function initExplorer() {
    var root = one('[data-explorer]');
    var data = readJson('explorer-data');
    if (!root || !data || !data.files || !data.files.length) return;

    var filesByPath = {};
    data.files.forEach(function (file) { filesByPath[file.path] = file; });
    var current = filesByPath[data.defaultFile] || data.files[0];
    var activeSymbolIndex = -1;

    var fileButtons = all('[data-file-select]', root);
    var searchInput = one('[data-explorer-file-search]', root);
    var clearSearch = one('[data-explorer-file-clear]', root);
    var tree = one('[data-explorer-tree]', root);
    var treeEmpty = one('[data-explorer-tree-empty]', root);
    var pathEl = one('[data-code-path]');
    var langEl = one('[data-code-lang]');
    var kindEl = one('[data-code-kind]');
    var parseEl = one('[data-code-parse]');
    var summaryEl = one('[data-code-summary]');
    var metaEl = one('[data-code-meta]');
    var lineBox = one('[data-code-lines]');
    var symList = one('[data-explorer-symbols]');
    var symCount = one('[data-explorer-symbol-count]');
    var explainDialog = document.getElementById('explain-drawer');
    var explainPath = explainDialog ? one('[data-explain-path]', explainDialog) : null;
    var explainBody = explainDialog ? one('[data-explain-body]', explainDialog) : null;
    var paneButtons = all('[data-explorer-pane]', root);

    function setPane(pane) {
      root.setAttribute('data-mobile-pane', pane);
      paneButtons.forEach(function (btn) {
        btn.setAttribute('aria-pressed', btn.getAttribute('data-explorer-pane') === pane ? 'true' : 'false');
      });
    }

    function setTargetRange(range, scroll) {
      if (!lineBox) return;
      var target = null;
      var lines = all('.pv-code__line', lineBox);
      lines.forEach(function (lineEl) {
        var number = parseInt(lineEl.getAttribute('data-line'), 10);
        var match = !!(range && number >= range.start && number <= range.end);
        lineEl.classList.toggle('is-target', match);
        if (match && !target) target = lineEl;
      });
      if (range && scroll && target) {
        var boxRect = lineBox.getBoundingClientRect();
        var lineRect = target.getBoundingClientRect();
        lineBox.scrollTop += lineRect.top - boxRect.top - (lineBox.clientHeight / 2) + (lineRect.height / 2);
        if (lineBox.scrollTop < 0) lineBox.scrollTop = 0;
      }
    }

    function renderCode(file) {
      if (pathEl) pathEl.textContent = file.path;
      if (langEl) {
        langEl.className = 'pv-filelang pv-filelang--' + (file.langClass || 'text');
        langEl.textContent = file.lang;
      }
      if (kindEl) kindEl.textContent = file.kindLabel;
      if (parseEl) {
        parseEl.className = 'ds-badge ds-badge--' + file.parseClass;
        parseEl.textContent = file.parseLabel;
      }
      if (summaryEl) summaryEl.textContent = file.summary;
      if (metaEl) {
        metaEl.textContent = file.lineCount + ' lines \u00b7 ' + file.size + ' \u00b7 ' + file.symbols.length +
          ' symbol' + (file.symbols.length === 1 ? '' : 's');
      }
      if (!lineBox) return;
      lineBox.setAttribute('aria-label', 'Source code for ' + file.path);
      clearNode(lineBox);
      var fragment = document.createDocumentFragment();
      file.lines.forEach(function (text, index) {
        var number = index + 1;
        var lineEl = el('div', 'pv-code__line');
        lineEl.id = 'L' + number;
        lineEl.setAttribute('data-line', String(number));
        var numEl = el('span', 'pv-code__num', String(number));
        numEl.setAttribute('aria-hidden', 'true');
        var codeEl = el('code', 'pv-code__text');
        highlightLine(codeEl, text, file.langClass);
        lineEl.appendChild(numEl);
        lineEl.appendChild(codeEl);
        fragment.appendChild(lineEl);
      });
      lineBox.appendChild(fragment);
      lineBox.scrollTop = 0;
      lineBox.scrollLeft = 0;
    }

    function markActiveSymbol(index) {
      activeSymbolIndex = index;
      all('[data-symbol-index]', symList).forEach(function (btn) {
        var active = parseInt(btn.getAttribute('data-symbol-index'), 10) === index;
        btn.classList.toggle('is-active', active);
        if (active) btn.setAttribute('aria-pressed', 'true');
        else btn.removeAttribute('aria-pressed');
      });
    }

    function renderSymbols(file) {
      if (!symList) return;
      if (symCount) symCount.textContent = String(file.symbols.length);
      clearNode(symList);
      activeSymbolIndex = -1;
      if (!file.symbols.length) {
        var empty = el('div', 'pv-inline-empty pv-inline-empty--stack');
        empty.appendChild(makeIcon('file-text'));
        var textWrap = el('div');
        textWrap.appendChild(el('strong', '', 'No symbols in this file'));
        textWrap.appendChild(el('span', '', 'Documentation and configuration files are shown without a symbol list.'));
        empty.appendChild(textWrap);
        symList.appendChild(empty);
        return;
      }
      file.symbols.forEach(function (sym, index) {
        var btn = el('button', 'pv-symbol');
        btn.type = 'button';
        btn.setAttribute('data-symbol-index', String(index));
        btn.setAttribute('data-symbol-start', String(sym.start));
        btn.setAttribute('data-symbol-end', String(sym.end));
        btn.appendChild(el('span', 'pv-symbol__kind', sym.kindLabel));
        btn.appendChild(el('span', 'pv-symbol__name', sym.name));
        btn.appendChild(el('span', 'pv-symbol__lines', 'L' + sym.start + '\u2013' + sym.end));
        btn.addEventListener('click', function () {
          selectSymbol(index);
        });
        symList.appendChild(btn);
      });
    }

    function selectSymbol(index) {
      var sym = current.symbols[index];
      if (!sym) return;
      markActiveSymbol(index);
      if (isNarrowExplorer()) setPane('code');
      setTargetRange({ start: sym.start, end: sym.end }, true);
    }

    function selectFile(path, options) {
      var file = filesByPath[path];
      if (!file) return;
      options = options || {};
      current = file;
      fileButtons.forEach(function (btn) {
        var active = btn.getAttribute('data-file-select') === path;
        btn.classList.toggle('is-active', active);
        if (active) btn.setAttribute('aria-current', 'true');
        else btn.removeAttribute('aria-current');
      });
      renderCode(file);
      renderSymbols(file);
      if (options.range) {
        var matchIndex = -1;
        file.symbols.forEach(function (sym, index) {
          if (sym.start === options.range.start && sym.end === options.range.end) matchIndex = index;
        });
        markActiveSymbol(matchIndex);
        if (isNarrowExplorer()) setPane('code');
        setTargetRange(options.range, true);
      }
      if (options.updateUrl) {
        var query = '?file=' + encodeURIComponent(path);
        try {
          history.replaceState(null, '', window.location.pathname + query);
        } catch (err) {
          /* history can be unavailable in embedded previews */
        }
      }
    }

    function filterFiles(rawQuery) {
      var query = (rawQuery || '').trim().toLowerCase();
      var visibleTotal = 0;
      fileButtons.forEach(function (btn) {
        var haystack = btn.getAttribute('data-search') || '';
        var match = !query || haystack.indexOf(query) !== -1;
        var item = btn.parentElement;
        if (item) item.hidden = !match;
        if (match) visibleTotal += 1;
      });
      all('[data-tree-group]', root).forEach(function (group) {
        var visible = all('[data-file-select]', group).filter(function (btn) {
          return btn.parentElement && !btn.parentElement.hidden;
        }).length;
        group.hidden = visible === 0;
        var count = one('.pv-tree__count', group);
        if (count) count.textContent = String(visible);
        if (query && visible > 0) {
          var folder = one('[data-tree-folder]', group);
          var list = one('.pv-tree__list', group);
          if (folder) folder.setAttribute('aria-expanded', 'true');
          if (list) list.hidden = false;
        }
      });
      if (tree) tree.hidden = visibleTotal === 0;
      if (treeEmpty) treeEmpty.hidden = visibleTotal !== 0;
    }

    function openExplain() {
      if (!explainDialog || !explainBody) return;
      if (explainPath) explainPath.textContent = current.path;
      clearNode(explainBody);
      var stack = el('div', 'pv-drawer-stack');
      appendBadges(stack, [
        { text: current.kindLabel, tone: 'outline' },
        { text: current.language, tone: 'neutral' },
        { text: current.parseLabel, tone: current.parseClass }
      ]);
      stack.appendChild(el('p', 'pv-drawer-lede', current.summary));
      var facts = el('dl', 'pv-drawer-facts');
      appendFact(facts, 'Path', current.path, true);
      appendFact(facts, 'Language', current.language, false);
      appendFact(facts, 'Lines', String(current.lineCount), false);
      appendFact(facts, 'Size', current.size, false);
      appendFact(facts, 'Symbols', String(current.symbols.length), false);
      appendFact(facts, 'Parse status', current.parseLabel, false);
      stack.appendChild(facts);
      var what = appendDrawerSection(stack, 'What this file does');
      if (current.explainPoints.length) appendBulletList(what, current.explainPoints);
      else what.appendChild(el('p', 'pv-drawer-note', 'No explanation was generated for this file in this snapshot.'));
      if (current.symbols.length) {
        var keys = appendDrawerSection(stack, 'Key symbols');
        appendBulletList(keys, current.symbols.map(function (sym) {
          return sym.name + ' (' + sym.kindLabel + ', lines ' + sym.start + '\u2013' + sym.end + ')' + (sym.doc ? ' \u2014 ' + sym.doc : '');
        }));
      }
      var note = appendDrawerSection(stack, 'How this explanation is produced');
      note.appendChild(el('p', 'pv-drawer-note', 'Built from static analysis of the snapshot: file metadata, symbols and parsed structure. Nothing was executed and no AI call was made.'));
      explainBody.appendChild(stack);
      openModal(explainDialog);
    }

    fileButtons.forEach(function (btn) {
      btn.addEventListener('click', function () {
        var path = btn.getAttribute('data-file-select');
        if (isNarrowExplorer()) setPane('code');
        selectFile(path, { updateUrl: true });
      });
    });

    all('[data-tree-folder]', root).forEach(function (folder) {
      folder.addEventListener('click', function () {
        var expanded = folder.getAttribute('aria-expanded') === 'true';
        folder.setAttribute('aria-expanded', expanded ? 'false' : 'true');
        var list = folder.parentElement ? one('.pv-tree__list', folder.parentElement) : null;
        if (list) list.hidden = expanded;
      });
    });

    if (searchInput) {
      searchInput.addEventListener('input', function () {
        filterFiles(searchInput.value);
      });
    }

    if (clearSearch) {
      clearSearch.addEventListener('click', function () {
        if (searchInput) {
          searchInput.value = '';
          searchInput.focus();
        }
        filterFiles('');
      });
    }

    paneButtons.forEach(function (btn) {
      btn.addEventListener('click', function () {
        setPane(btn.getAttribute('data-explorer-pane'));
      });
    });

    var explainOpen = one('[data-explain-open]');
    if (explainOpen) explainOpen.addEventListener('click', openExplain);

    var params = null;
    try {
      params = new URLSearchParams(window.location.search);
    } catch (err) {
      params = null;
    }
    var requestedFile = params ? params.get('file') : null;
    var requestedRange = params ? parseLineRange(params.get('lines')) : null;
    if (requestedFile && filesByPath[requestedFile]) {
      selectFile(requestedFile, { range: requestedRange });
    } else {
      selectFile(current.path, { range: requestedRange });
    }
    filterFiles('');
  }

  /* ---------- Digital twin ---------- */

  var VERIFICATION_NOTES = {
    verified: 'A direct reference was found in the parsed source of this snapshot.',
    inferred: 'No direct statement was found; the link is inferred from naming or usage patterns.',
    unresolved: 'A reference exists in the code, but the target could not be resolved inside this snapshot.'
  };

  function initTwin() {
    var root = one('[data-twin]');
    var data = readJson('twin-data');
    if (!root || !data) return;

    var dialog = document.getElementById('twin-inspector');
    var eyebrowEl = dialog ? one('[data-inspector-eyebrow]', dialog) : null;
    var titleEl = dialog ? one('[data-inspector-title]', dialog) : null;
    var subEl = dialog ? one('[data-inspector-sub]', dialog) : null;
    var bodyEl = dialog ? one('[data-inspector-body]', dialog) : null;
    var linkEl = dialog ? one('[data-inspector-link]', dialog) : null;
    var linkTextEl = dialog ? one('[data-inspector-link-text]', dialog) : null;

    function setHeading(eyebrow, title, sub) {
      if (eyebrowEl) eyebrowEl.textContent = eyebrow;
      if (titleEl) titleEl.textContent = title;
      if (subEl) subEl.textContent = sub || '';
    }

    function resetLink() {
      if (!linkEl) return;
      linkEl.hidden = true;
      linkEl.setAttribute('href', '#');
      if (linkTextEl) linkTextEl.textContent = 'Open in Explorer';
    }

    function setLink(url, text) {
      if (!linkEl || !url) return;
      linkEl.hidden = false;
      linkEl.setAttribute('href', url);
      if (linkTextEl) linkTextEl.textContent = text || 'Open in Explorer';
    }

    function openInspector(ref) {
      if (!dialog || !bodyEl) return;
      var parts = String(ref).split(':');
      var key = parts[0];
      var index = parseInt(parts[1], 10);
      var collection = data[key];
      if (!collection || isNaN(index) || !collection[index]) return;
      var item = collection[index];
      clearNode(bodyEl);
      resetLink();
      var stack = el('div', 'pv-drawer-stack');

      if (key === 'files') {
        setHeading('File', item.name, item.path);
        appendBadges(stack, [
          { text: item.language, tone: 'neutral' },
          { text: item.kindLabel, tone: 'outline' },
          { text: item.parseLabel, tone: item.parseClass }
        ]);
        stack.appendChild(el('p', 'pv-drawer-lede', item.summary));
        var fileFacts = el('dl', 'pv-drawer-facts');
        appendFact(fileFacts, 'Path', item.path, true);
        appendFact(fileFacts, 'Lines', String(item.lineCount), false);
        appendFact(fileFacts, 'Size', item.size, false);
        appendFact(fileFacts, 'Symbols', String(item.symbolCount), false);
        appendFact(fileFacts, 'Parse status', item.parseLabel, false);
        stack.appendChild(fileFacts);
        if (item.explainPoints && item.explainPoints.length) {
          var fileWhat = appendDrawerSection(stack, 'What this file does');
          appendBulletList(fileWhat, item.explainPoints);
        }
        setLink(item.explorerHref, 'Open file in Explorer');

      } else if (key === 'symbols') {
        setHeading('Symbol', item.name, item.qualifiedName);
        appendBadges(stack, [
          { text: item.kindLabel, tone: 'outline' },
          { text: 'Lines ' + item.lineRange, tone: 'neutral' }
        ]);
        if (item.doc) stack.appendChild(el('p', 'pv-drawer-lede', item.doc));
        var symFacts = el('dl', 'pv-drawer-facts');
        appendFact(symFacts, 'Symbol', item.name, true);
        appendFact(symFacts, 'Qualified name', item.qualifiedName, true);
        appendFact(symFacts, 'File', item.filePath, true);
        appendFact(symFacts, 'Lines', item.lineRange, false);
        stack.appendChild(symFacts);
        if (item.signature) {
          var sig = appendDrawerSection(stack, 'Signature');
          sig.appendChild(el('code', 'pv-drawer-code', item.signature));
        }
        setLink(item.explorerHref, 'Open lines in Explorer');

      } else if (key === 'edges') {
        setHeading('Relationship', item.sourceLabel + ' ' + item.verb + ' ' + item.targetLabel, item.typeLabel + ' \u00b7 ' + item.verificationLabel);
        appendBadges(stack, [
          { text: item.typeLabel, tone: 'outline' },
          { text: item.verificationLabel, tone: item.verificationClass },
          { text: item.sourceKindLabel, tone: 'neutral' },
          { text: item.targetKindLabel, tone: 'neutral' }
        ]);
        var edgeFacts = el('dl', 'pv-drawer-facts');
        appendFact(edgeFacts, 'Source', item.sourceLabel, false);
        appendFact(edgeFacts, 'Source kind', item.sourceKindLabel, false);
        appendFact(edgeFacts, 'Relationship', item.typeLabel, false);
        appendFact(edgeFacts, 'Target', item.targetLabel, false);
        appendFact(edgeFacts, 'Target kind', item.targetKindLabel, false);
        appendFact(edgeFacts, 'Confidence', item.verificationLabel, false);
        stack.appendChild(edgeFacts);
        var evSection = appendDrawerSection(stack, 'Evidence');
        evSection.appendChild(el('p', 'pv-drawer-note', item.evidence));
        var confidence = appendDrawerSection(stack, 'What the confidence means');
        confidence.appendChild(el('p', 'pv-drawer-note', VERIFICATION_NOTES[item.verification] || ''));
        if (data.architectureUrl) setLink(data.architectureUrl, 'View in Architecture');

      } else if (key === 'dependencies') {
        setHeading('Dependency', item.name, item.version + ' \u00b7 ' + item.ecosystemLabel);
        appendBadges(stack, [
          { text: item.ecosystemLabel, tone: 'neutral' },
          { text: item.kindLabel, tone: 'outline' },
          { text: item.statusLabel, tone: item.statusClass }
        ]);
        stack.appendChild(el('p', 'pv-drawer-lede', item.note));
        var depFacts = el('dl', 'pv-drawer-facts');
        appendFact(depFacts, 'Package', item.name, true);
        appendFact(depFacts, 'Version', item.version, true);
        appendFact(depFacts, 'Ecosystem', item.ecosystemLabel, false);
        appendFact(depFacts, 'Scope', item.kindLabel, false);
        appendFact(depFacts, 'Status', item.statusLabel, false);
        appendFact(depFacts, 'Used by', item.usedBy, true);
        stack.appendChild(depFacts);
        var depEv = appendDrawerSection(stack, 'Evidence');
        depEv.appendChild(el('p', 'pv-drawer-note', item.evidence));

      } else if (key === 'commits') {
        setHeading('Commit', item.subject, item.sha + ' \u00b7 ' + item.author + ' \u00b7 ' + item.when);
        appendBadges(stack, [
          { text: item.sha, tone: 'outline' },
          { text: item.filesChanged + ' file' + (item.filesChanged === 1 ? '' : 's') + ' changed', tone: 'neutral' }
        ]);
        stack.appendChild(el('p', 'pv-drawer-lede', item.message));
        var commitFacts = el('dl', 'pv-drawer-facts');
        appendFact(commitFacts, 'SHA', item.sha, true);
        appendFact(commitFacts, 'Author', item.author, false);
        appendFact(commitFacts, 'When', item.when, false);
        appendFact(commitFacts, 'Files changed', String(item.filesChanged), false);
        appendFact(commitFacts, 'Insertions', '+' + item.insertions, false);
        appendFact(commitFacts, 'Deletions', '\u2212' + item.deletions, false);
        stack.appendChild(commitFacts);
      }

      bodyEl.appendChild(stack);
      openModal(dialog);
    }

    root.addEventListener('click', function (event) {
      var target = event.target;
      if (!target || !target.closest) return;
      var button = target.closest('[data-twin-inspect]');
      var row = target.closest('tr[data-twin-row]');
      var ref = null;
      if (button) ref = button.getAttribute('data-twin-inspect');
      else if (row) ref = row.getAttribute('data-twin-row');
      if (ref) openInspector(ref);
    });

    all('[data-twin-panel]', root).forEach(function (panel) {
      var input = one('[data-twin-search]', panel);
      var select = one('[data-twin-filter]', panel);
      var count = one('[data-twin-count]', panel);
      var tableWrap = one('[data-twin-table-wrap]', panel);
      var empty = one('[data-twin-empty]', panel);
      var rows = all('tr[data-twin-row]', panel);
      var clears = all('[data-twin-clear]', panel);
      if (!rows.length) return;

      function applyFilters() {
        var query = input ? input.value.trim().toLowerCase() : '';
        var filterValue = select ? select.value : 'all';
        var shown = 0;
        rows.forEach(function (row) {
          var haystack = row.getAttribute('data-search') || '';
          var matchQuery = !query || haystack.indexOf(query) !== -1;
          var matchFilter = filterValue === 'all' || row.getAttribute('data-filter') === filterValue;
          var visible = matchQuery && matchFilter;
          row.hidden = !visible;
          if (visible) shown += 1;
        });
        if (count) count.textContent = 'Showing ' + shown + ' of ' + rows.length;
        if (tableWrap) tableWrap.hidden = shown === 0;
        if (empty) empty.hidden = shown !== 0;
        var filtering = !!(query || filterValue !== 'all');
        clears.forEach(function (btn) { btn.hidden = !filtering; });
      }

      if (input) input.addEventListener('input', applyFilters);
      if (select) select.addEventListener('change', applyFilters);
      clears.forEach(function (btn) {
        btn.addEventListener('click', function () {
          if (input) input.value = '';
          if (select) select.value = 'all';
          applyFilters();
          if (input) input.focus();
        });
      });
      applyFilters();
    });
  }

  /* ---------- Architecture ---------- */

  var ARCH_NODE_SIZES = {
    file: { hw: 78, hh: 24 },
    symbol: { hw: 88, hh: 19 },
    route: { hw: 90, hh: 24 },
    package: { hw: 84, hh: 23 },
    external: { hw: 82, hh: 24 },
    unresolved: { hw: 92, hh: 28 }
  };

  function nodeSize(kind) {
    return ARCH_NODE_SIZES[kind] || ARCH_NODE_SIZES.file;
  }

  function nodeDistance(node, ux, uy) {
    var size = nodeSize(node.kind);
    var ax = Math.abs(ux);
    var ay = Math.abs(uy);
    if (node.kind === 'unresolved') {
      var denom = (ax / size.hw) + (ay / size.hh);
      return denom ? 1 / denom : size.hw;
    }
    var tx = ax > 0.0001 ? size.hw / ax : 100000;
    var ty = ay > 0.0001 ? size.hh / ay : 100000;
    return Math.min(tx, ty);
  }

  function initArchitecture() {
    var data = readJson('architecture-data');
    if (!data || !data.nodes || !data.edges) return;
    var svg = one('[data-arch-graph]');
    if (!svg) return;
    var svgNS = 'http://www.w3.org/2000/svg';
    var viewport = one('[data-arch-viewport]', svg);
    var edgeLayer = one('[data-arch-edges]', svg);
    var nodeLayer = one('[data-arch-nodes]', svg);
    var graphEmpty = one('[data-arch-graph-empty]');
    var cardsEmpty = one('[data-arch-cards-empty]');
    var searchInput = one('[data-arch-search]');
    var statusEl = one('[data-arch-status]');
    var details = one('[data-arch-table-details]');
    var tableEmpty = one('[data-arch-table-empty]');
    var tableRows = all('[data-arch-edge-row]');
    var cardEls = all('[data-arch-cards] [data-arch-node]');
    var nodes = data.nodes;
    var edges = data.edges;
    var nodeById = {};
    var nodeEls = {};
    var edgeEls = [];
    var searchText = {};

    nodes.forEach(function (node) {
      nodeById[node.id] = node;
      searchText[node.id] = (node.label + ' ' + node.sublabel + ' ' + node.kindLabel + ' ' + node.summary).toLowerCase();
    });

    var state = {
      selected: null,
      query: '',
      activeTypes: {},
      scale: 1,
      tx: 0,
      ty: 0
    };
    data.edgeTypes.forEach(function (item) { state.activeTypes[item.key] = true; });

    function svgEl(tag, attrs) {
      var node = document.createElementNS(svgNS, tag);
      Object.keys(attrs || {}).forEach(function (name) {
        node.setAttribute(name, attrs[name]);
      });
      return node;
    }

    function buildNode(node) {
      var group = svgEl('g', {
        'class': 'pv-arch-node pv-arch-node--' + node.kind,
        'transform': 'translate(' + node.x + ' ' + node.y + ')',
        'tabindex': '0',
        'role': 'button',
        'data-arch-node': node.id,
        'aria-label': node.kindLabel + ': ' + node.label + '. ' + node.summary
      });
      var size = nodeSize(node.kind);
      var shape;
      if (node.kind === 'route') {
        var cut = 20;
        var routePoints = [
          (-size.hw) + ',0',
          (-size.hw + cut) + ',' + (-size.hh),
          (size.hw - cut) + ',' + (-size.hh),
          size.hw + ',0',
          (size.hw - cut) + ',' + size.hh,
          (-size.hw + cut) + ',' + size.hh
        ].join(' ');
        shape = svgEl('polygon', { 'class': 'pv-arch-node__shape', 'points': routePoints });
      } else if (node.kind === 'external') {
        var skew = 12;
        var externalPoints = [
          (-size.hw + skew) + ',' + (-size.hh),
          (size.hw + skew) + ',' + (-size.hh),
          (size.hw - skew) + ',' + size.hh,
          (-size.hw - skew) + ',' + size.hh
        ].join(' ');
        shape = svgEl('polygon', { 'class': 'pv-arch-node__shape', 'points': externalPoints });
      } else if (node.kind === 'unresolved') {
        var diamondPoints = [
          '0,' + (-size.hh),
          size.hw + ',0',
          '0,' + size.hh,
          (-size.hw) + ',0'
        ].join(' ');
        shape = svgEl('polygon', { 'class': 'pv-arch-node__shape', 'points': diamondPoints });
      } else {
        var rx = 7;
        if (node.kind === 'file') rx = 8;
        else if (node.kind === 'symbol') rx = 19;
        else if (node.kind === 'package') rx = 2;
        shape = svgEl('rect', {
          'class': 'pv-arch-node__shape',
          'x': String(-size.hw),
          'y': String(-size.hh),
          'width': String(size.hw * 2),
          'height': String(size.hh * 2),
          'rx': String(rx),
          'ry': String(rx)
        });
      }
      group.appendChild(shape);
      var label = svgEl('text', { 'class': 'pv-arch-node__label', 'x': '0', 'y': '-2' });
      label.textContent = node.label;
      group.appendChild(label);
      if (node.sublabel) {
        var sub = svgEl('text', { 'class': 'pv-arch-node__sub', 'x': '0', 'y': '11' });
        sub.textContent = node.sublabel;
        group.appendChild(sub);
      }
      group.addEventListener('keydown', function (event) {
        if (event.key === 'Enter' || event.key === ' ') {
          event.preventDefault();
          selectNode(node.id);
        }
      });
      return group;
    }

    function buildEdge(edge) {
      var source = nodeById[edge.source];
      var target = nodeById[edge.target];
      var path = svgEl('path', {
        'class': 'pv-arch-edge pv-arch-edge--' + edge.verification,
        'data-arch-edge': edge.id,
        'data-source': edge.source,
        'data-target': edge.target,
        'data-type': edge.type,
        'data-verification': edge.verification
      });
      if (source && target) {
        var dx = target.x - source.x;
        var dy = target.y - source.y;
        var length = Math.sqrt((dx * dx) + (dy * dy)) || 1;
        var ux = dx / length;
        var uy = dy / length;
        var startGap = nodeDistance(source, ux, uy) + 5;
        var endGap = nodeDistance(target, -ux, -uy) + 8;
        if (startGap + endGap >= length) {
          path.setAttribute('d', 'M ' + source.x + ' ' + source.y + ' L ' + target.x + ' ' + target.y);
        } else {
          var sx = source.x + (ux * startGap);
          var sy = source.y + (uy * startGap);
          var tx = target.x - (ux * endGap);
          var ty = target.y - (uy * endGap);
          path.setAttribute('d', 'M ' + sx + ' ' + sy + ' L ' + tx + ' ' + ty);
        }
        path.setAttribute('marker-end', 'url(#arch-arrow-' + edge.verification + ')');
      }
      return path;
    }

    if (nodeLayer && edgeLayer) {
      nodes.forEach(function (node) {
        var group = buildNode(node);
        nodeEls[node.id] = group;
        nodeLayer.appendChild(group);
      });
      edges.forEach(function (edge) {
        var path = buildEdge(edge);
        edgeEls.push({ edge: edge, path: path });
        edgeLayer.appendChild(path);
      });
    }

    function selectedNeighbors(id) {
      var map = {};
      map[id] = true;
      edges.forEach(function (edge) {
        if (edge.source === id) map[edge.target] = true;
        if (edge.target === id) map[edge.source] = true;
      });
      return map;
    }

    function applyGraphState() {
      var query = state.query;
      var hasQuery = query.length > 0;
      var selected = state.selected;
      var neighbors = selected ? selectedNeighbors(selected) : null;
      var matched = {};
      var matchedCount = 0;
      nodes.forEach(function (node) {
        var match = !hasQuery || searchText[node.id].indexOf(query) !== -1;
        matched[node.id] = match;
        if (match) matchedCount += 1;
      });
      nodes.forEach(function (node) {
        var group = nodeEls[node.id];
        if (!group) return;
        var match = matched[node.id];
        group.classList.toggle('is-match', hasQuery && match);
        group.classList.toggle('is-selected', selected === node.id);
        group.classList.toggle('is-dimmed', (hasQuery && !match) || (!!selected && !neighbors[node.id]));
      });
      var shownEdges = 0;
      edgeEls.forEach(function (pair) {
        var edge = pair.edge;
        var path = pair.path;
        var typeOn = !!state.activeTypes[edge.type];
        var endpointsMatch = !hasQuery || matched[edge.source] || matched[edge.target];
        var counts = typeOn && endpointsMatch;
        if (counts) shownEdges += 1;
        var incident = !!selected && (edge.source === selected || edge.target === selected);
        path.classList.toggle('is-filtered', !counts);
        path.classList.toggle('is-highlight', !!selected && incident && counts);
        path.classList.toggle('is-dimmed', (!!selected && !incident) || (hasQuery && !endpointsMatch));
      });
      cardEls.forEach(function (card) {
        var nodeId = card.getAttribute('data-arch-node');
        var match = !hasQuery || matched[nodeId];
        card.hidden = !match;
        card.classList.toggle('is-match', hasQuery && match);
        card.classList.toggle('is-selected', selected === nodeId);
      });
      var visibleCards = 0;
      cardEls.forEach(function (card) { if (!card.hidden) visibleCards += 1; });
      if (cardsEmpty) cardsEmpty.hidden = visibleCards !== 0;
      if (graphEmpty) graphEmpty.hidden = matchedCount !== 0;
      if (statusEl) {
        var nodeCount = hasQuery ? matchedCount : nodes.length;
        statusEl.textContent = nodeCount + ' node' + (nodeCount === 1 ? '' : 's') + ' \u00b7 ' + shownEdges +
          ' relationship' + (shownEdges === 1 ? '' : 's');
      }
      var visibleRows = 0;
      tableRows.forEach(function (row) {
        var type = row.getAttribute('data-arch-edge-type');
        var sourceId = row.getAttribute('data-arch-source');
        var targetId = row.getAttribute('data-arch-target');
        var endpointsMatch = !hasQuery || matched[sourceId] || matched[targetId];
        var visible = !!state.activeTypes[type] && endpointsMatch;
        row.hidden = !visible;
        if (visible) visibleRows += 1;
      });
      if (tableEmpty) tableEmpty.hidden = visibleRows !== 0;
      if (details) {
        var summary = one('summary', details);
        if (summary) {
          if (visibleRows === tableRows.length) summary.textContent = 'Show all ' + tableRows.length + ' relationships';
          else summary.textContent = 'Show ' + visibleRows + ' of ' + tableRows.length + ' relationships';
        }
      }
    }

    function applyTransform() {
      if (viewport) viewport.setAttribute('transform', 'translate(' + state.tx + ' ' + state.ty + ') scale(' + state.scale + ')');
      svg.classList.toggle('is-zoomed', state.scale > 1.01);
    }

    function zoomBy(factor) {
      var next = state.scale * factor;
      if (next < 0.6) next = 0.6;
      if (next > 2.4) next = 2.4;
      var actual = next / state.scale;
      var box = svg.viewBox && svg.viewBox.baseVal ? svg.viewBox.baseVal : { width: 1160, height: 880 };
      var cx = box.width / 2;
      var cy = box.height / 2;
      state.tx = cx - ((cx - state.tx) * actual);
      state.ty = cy - ((cy - state.ty) * actual);
      state.scale = next;
      applyTransform();
    }

    var dialog = document.getElementById('arch-inspector');
    var ins = {
      eyebrow: dialog ? one('[data-arch-inspector-eyebrow]', dialog) : null,
      title: dialog ? one('[data-arch-inspector-title]', dialog) : null,
      sub: dialog ? one('[data-arch-inspector-sub]', dialog) : null,
      body: dialog ? one('[data-arch-inspector-body]', dialog) : null,
      link: dialog ? one('[data-arch-inspector-link]', dialog) : null
    };

    function buildConnList(list, outgoing) {
      var wrap = el('ul', 'pv-conn-list');
      list.forEach(function (edge) {
        var otherId = outgoing ? edge.target : edge.source;
        var other = nodeById[otherId];
        var item = el('li', 'pv-conn');
        var line = el('div', 'pv-conn__line');
        var jump = el('button', 'pv-table-link', other ? other.label : otherId);
        jump.type = 'button';
        jump.setAttribute('data-arch-jump', otherId);
        if (outgoing) {
          line.appendChild(el('span', 'pv-conn__verb', edge.typeLabel + ' \u2192'));
          line.appendChild(jump);
        } else {
          line.appendChild(jump);
          line.appendChild(el('span', 'pv-conn__verb', '\u2192 ' + edge.typeLabel));
        }
        line.appendChild(makeBadge(edge.verificationLabel, edge.verificationClass));
        item.appendChild(line);
        item.appendChild(el('p', 'pv-conn__evidence', edge.evidence));
        wrap.appendChild(item);
      });
      return wrap;
    }

    function openNodeInspector(id) {
      var node = nodeById[id];
      if (!node || !dialog || !ins.body) return;
      if (ins.eyebrow) ins.eyebrow.textContent = node.kindLabel + ' node';
      if (ins.title) ins.title.textContent = node.label;
      if (ins.sub) ins.sub.textContent = node.sublabel || '';
      clearNode(ins.body);
      var stack = el('div', 'pv-drawer-stack');
      appendBadges(stack, [
        { text: node.kindLabel, tone: node.kind === 'unresolved' ? 'danger' : 'outline' },
        { text: node.degree + ' connection' + (node.degree === 1 ? '' : 's'), tone: 'neutral' }
      ]);
      stack.appendChild(el('p', 'pv-drawer-lede', node.summary));
      var facts = el('dl', 'pv-drawer-facts');
      appendFact(facts, 'Kind', node.kindLabel, false);
      if (node.file) appendFact(facts, 'File', node.file, true);
      if (node.lines) appendFact(facts, 'Lines', node.lines, false);
      appendFact(facts, 'Connections', String(node.degree), false);
      appendFact(facts, 'Snapshot', data.totals.shownNodes + ' of ' + data.totals.nodes + ' nodes shown', false);
      stack.appendChild(facts);
      var why = appendDrawerSection(stack, 'Why it matters');
      why.appendChild(el('p', 'pv-drawer-note', node.why || 'No rationale was recorded for this node.'));

      var outgoing = edges.filter(function (edge) { return edge.source === id; });
      var incoming = edges.filter(function (edge) { return edge.target === id; });
      var outSection = appendDrawerSection(stack, 'Outgoing (' + outgoing.length + ')');
      if (outgoing.length) outSection.appendChild(buildConnList(outgoing, true));
      else outSection.appendChild(el('p', 'pv-drawer-note', 'No outgoing relationships.'));
      var inSection = appendDrawerSection(stack, 'Incoming (' + incoming.length + ')');
      if (incoming.length) inSection.appendChild(buildConnList(incoming, false));
      else inSection.appendChild(el('p', 'pv-drawer-note', 'No incoming relationships.'));

      if (ins.link) {
        if (node.file) {
          var url = data.explorerUrl + '?file=' + encodeURIComponent(node.file);
          if (node.lines) url += '&lines=' + encodeURIComponent(node.lines);
          ins.link.hidden = false;
          ins.link.setAttribute('href', url);
        } else {
          ins.link.hidden = true;
          ins.link.setAttribute('href', data.explorerUrl);
        }
      }
      ins.body.appendChild(stack);
      openModal(dialog);
    }

    function selectNode(id) {
      if (!nodeById[id]) return;
      state.selected = id;
      applyGraphState();
      openNodeInspector(id);
    }

    function clearSelection() {
      if (!state.selected) return;
      state.selected = null;
      applyGraphState();
    }

    if (dialog) {
      dialog.addEventListener('close', function () {
        if (state.selected) {
          state.selected = null;
          applyGraphState();
        }
      });
    }

    document.addEventListener('click', function (event) {
      var target = event.target;
      if (!target || !target.closest) return;
      var jump = target.closest('[data-arch-jump]');
      if (jump) {
        var jumpId = jump.getAttribute('data-arch-jump');
        if (jumpId && nodeById[jumpId]) selectNode(jumpId);
        return;
      }
      var trigger = target.closest('[data-arch-node]');
      if (!trigger) return;
      var nodeId = trigger.getAttribute('data-arch-node');
      if (nodeId && nodeById[nodeId]) selectNode(nodeId);
    });

    var zoomInBtn = one('[data-arch-zoom-in]');
    if (zoomInBtn) zoomInBtn.addEventListener('click', function () { zoomBy(1.2); });
    var zoomOutBtn = one('[data-arch-zoom-out]');
    if (zoomOutBtn) zoomOutBtn.addEventListener('click', function () { zoomBy(1 / 1.2); });
    var fitBtn = one('[data-arch-fit]');
    if (fitBtn) {
      fitBtn.addEventListener('click', function () {
        state.scale = 1;
        state.tx = 0;
        state.ty = 0;
        applyTransform();
      });
    }
    var resetBtn = one('[data-arch-reset]');
    if (resetBtn) {
      resetBtn.addEventListener('click', function () {
        state.scale = 1;
        state.tx = 0;
        state.ty = 0;
        state.selected = null;
        state.query = '';
        if (searchInput) searchInput.value = '';
        data.edgeTypes.forEach(function (item) { state.activeTypes[item.key] = true; });
        all('[data-arch-edge-toggle]').forEach(function (chip) {
          chip.setAttribute('aria-pressed', 'true');
        });
        applyTransform();
        applyGraphState();
      });
    }

    all('[data-arch-edge-toggle]').forEach(function (chip) {
      chip.addEventListener('click', function () {
        var key = chip.getAttribute('data-arch-edge-toggle');
        state.activeTypes[key] = !state.activeTypes[key];
        chip.setAttribute('aria-pressed', state.activeTypes[key] ? 'true' : 'false');
        applyGraphState();
      });
    });

    all('[data-arch-edge-all]').forEach(function (btn) {
      btn.addEventListener('click', function () {
        data.edgeTypes.forEach(function (item) { state.activeTypes[item.key] = true; });
        all('[data-arch-edge-toggle]').forEach(function (chip) {
          chip.setAttribute('aria-pressed', 'true');
        });
        applyGraphState();
      });
    });

    if (searchInput) {
      searchInput.addEventListener('input', function () {
        state.query = searchInput.value.trim().toLowerCase();
        applyGraphState();
      });
    }

    all('[data-arch-search-clear]').forEach(function (btn) {
      btn.addEventListener('click', function () {
        state.query = '';
        if (searchInput) {
          searchInput.value = '';
          searchInput.focus();
        }
        applyGraphState();
      });
    });

    var drag = { active: false, moved: false, startX: 0, startY: 0, tx: 0, ty: 0, svgX: 0, svgY: 0 };

    function clientToSvg(clientX, clientY) {
      var ctm = svg.getScreenCTM ? svg.getScreenCTM() : null;
      if (!ctm) return { x: clientX, y: clientY };
      var point = svg.createSVGPoint();
      point.x = clientX;
      point.y = clientY;
      var mapped = point.matrixTransform(ctm.inverse());
      return { x: mapped.x, y: mapped.y };
    }

    function endDrag(event) {
      if (!drag.active) return;
      drag.active = false;
      svg.classList.remove('is-panning');
      if (svg.releasePointerCapture && event && event.pointerId !== undefined) {
        try {
          svg.releasePointerCapture(event.pointerId);
        } catch (err) {
          /* pointer capture may already be released */
        }
      }
    }

    svg.addEventListener('pointerdown', function (event) {
      if (event.button !== undefined && event.button !== 0) return;
      var target = event.target;
      if (target && target.closest && target.closest('[data-arch-node]')) return;
      drag.active = true;
      drag.moved = false;
      drag.startX = event.clientX;
      drag.startY = event.clientY;
      drag.tx = state.tx;
      drag.ty = state.ty;
      var start = clientToSvg(event.clientX, event.clientY);
      drag.svgX = start.x;
      drag.svgY = start.y;
      if (svg.setPointerCapture && event.pointerId !== undefined) {
        try {
          svg.setPointerCapture(event.pointerId);
        } catch (err) {
          /* pointer capture is an enhancement only */
        }
      }
    });

    svg.addEventListener('pointermove', function (event) {
      if (!drag.active) return;
      var dxPx = event.clientX - drag.startX;
      var dyPx = event.clientY - drag.startY;
      if (!drag.moved && (Math.abs(dxPx) > 3 || Math.abs(dyPx) > 3)) {
        drag.moved = true;
        svg.classList.add('is-panning');
      }
      if (!drag.moved) return;
      var point = clientToSvg(event.clientX, event.clientY);
      state.tx = drag.tx + (point.x - drag.svgX);
      state.ty = drag.ty + (point.y - drag.svgY);
      applyTransform();
    });

    svg.addEventListener('pointerup', endDrag);
    svg.addEventListener('pointercancel', endDrag);

    svg.addEventListener('click', function (event) {
      if (drag.moved) {
        drag.moved = false;
        return;
      }
      var target = event.target;
      if (target && target.closest && target.closest('[data-arch-node]')) return;
      clearSelection();
    });

    applyGraphState();
  }

  /* ======================================================================
     Phase 4: Documentation, Change impact, Ask repository and Memory
     ====================================================================== */

  function openSourceDrawer(sources, sourceId, claim) {
    var dialog = document.getElementById('source-drawer');
    if (!dialog) {
      showToast('The source is not available on this page.', 'warn');
      return;
    }
    var source = sources ? sources[sourceId] : null;
    if (!source) {
      showToast('No source excerpt matches this citation.', 'warn');
      return;
    }
    var title = one('[data-source-title]', dialog);
    if (title) title.textContent = source.label;
    var sub = one('[data-source-sub]', dialog);
    if (sub) sub.textContent = claim ? 'Cited for: ' + claim : 'Excerpt from this snapshot';
    var body = one('[data-source-body]', dialog);
    if (body) {
      clearNode(body);
      var stack = el('div', 'pv-drawer-stack');
      appendBadges(stack, [
        { text: 'Excerpt', tone: 'outline' },
        { text: 'Lines ' + source.lines, tone: 'neutral' }
      ]);
      var facts = el('dl', 'pv-drawer-facts');
      appendFact(facts, 'File', source.file, true);
      appendFact(facts, 'Lines', source.lines, false);
      appendFact(facts, 'Label', source.label, true);
      stack.appendChild(facts);
      if (claim) {
        var why = appendDrawerSection(stack, 'Why it is cited');
        why.appendChild(el('p', 'pv-drawer-lede', claim));
      }
      var excerptSection = appendDrawerSection(stack, 'Excerpt from the snapshot');
      var pre = el('pre', 'pv-source-code');
      pre.setAttribute('tabindex', '0');
      pre.setAttribute('aria-label', 'Source excerpt from ' + source.label);
      (source.excerpt || []).forEach(function (line) {
        var row = el('span', 'pv-source-line');
        row.appendChild(el('span', 'pv-source-line__num', String(line.num)));
        row.appendChild(el('span', 'pv-source-line__text', line.text || ' '));
        pre.appendChild(row);
      });
      excerptSection.appendChild(pre);
      var note = appendDrawerSection(stack, 'About this excerpt');
      note.appendChild(el('p', 'pv-drawer-note', 'Read directly from the snapshot. Nothing was fetched or executed.'));
      body.appendChild(stack);
    }
    var explorer = one('[data-source-explorer]', dialog);
    if (explorer) {
      explorer.setAttribute('href', source.explorerHref || '#');
      explorer.hidden = !source.explorerHref;
    }
    openModal(dialog);
  }

  function bindCitationPreviews(root, sources) {
    if (!root) return;
    root.addEventListener('click', function (event) {
      var target = event.target;
      var trigger = target && target.closest ? target.closest('[data-cite-source]') : null;
      if (!trigger || !root.contains(trigger)) return;
      openSourceDrawer(sources, trigger.getAttribute('data-cite-source'), trigger.getAttribute('data-cite-claim') || '');
    });
  }

  function findDocById(docs, id) {
    var match = null;
    docs.forEach(function (item) {
      if (item.id === id) match = item;
    });
    return match;
  }

  /* ---------- Documentation ---------- */

  function initDocumentation() {
    var data = readJson('documentation-data');
    var root = one('[data-doc-root]');
    if (!data || !root) return;

    var searchInput = one('[data-doc-search]', root);
    var countEl = one('[data-doc-count]', root);
    var emptyEl = one('[data-doc-empty]', root);
    var groups = all('[data-doc-group]', root);
    var docButtons = all('[data-doc-select]', root);
    var docPanels = all('[data-doc-panel]', root);
    var dialog = document.getElementById('doc-generate-dialog');

    bindCitationPreviews(root, data.sources);

    function updateDocFilter() {
      var query = searchInput ? searchInput.value.trim().toLowerCase() : '';
      var visible = 0;
      docButtons.forEach(function (button) {
        var haystack = button.getAttribute('data-doc-search') || '';
        var matches = !query || haystack.indexOf(query) !== -1;
        button.hidden = !matches;
        if (matches) visible += 1;
      });
      groups.forEach(function (group) {
        var total = all('[data-doc-select]', group).length;
        var shown = all('[data-doc-select]', group).filter(function (button) {
          return !button.hidden;
        }).length;
        group.hidden = shown === 0;
        var label = one('.pv-doc-group__title span', group);
        if (label) label.textContent = String(query ? shown : total);
      });
      if (countEl) {
        countEl.textContent = query
          ? visible + ' of ' + docButtons.length + ' documents match'
          : 'Showing ' + docButtons.length + ' of ' + docButtons.length + ' documents';
      }
      if (emptyEl) emptyEl.hidden = visible !== 0;
    }

    function selectDoc(id, scroll) {
      var found = null;
      docButtons.forEach(function (button) {
        var active = button.getAttribute('data-doc-select') === id;
        button.classList.toggle('is-active', active);
        if (active) {
          button.setAttribute('aria-current', 'true');
          found = button;
        } else {
          button.removeAttribute('aria-current');
        }
      });
      if (!found) return;
      docPanels.forEach(function (panel) {
        panel.hidden = panel.getAttribute('data-doc-panel') !== id;
      });
      if (scroll) {
        var panel = one('[data-doc-panel="' + id + '"]', root);
        if (panel && panel.scrollIntoView) panel.scrollIntoView({ behavior: 'smooth', block: 'start' });
      }
    }

    docButtons.forEach(function (button) {
      button.addEventListener('click', function () {
        var narrow = !!(window.matchMedia && window.matchMedia('(max-width: 980px)').matches);
        selectDoc(button.getAttribute('data-doc-select'), narrow);
      });
    });

    if (searchInput) {
      searchInput.addEventListener('input', updateDocFilter);
    }

    all('[data-doc-search-clear]', root).forEach(function (button) {
      button.addEventListener('click', function () {
        if (searchInput) {
          searchInput.value = '';
          searchInput.focus();
        }
        updateDocFilter();
      });
    });

    all('[data-doc-download]', root).forEach(function (button) {
      button.addEventListener('click', function () {
        var title = button.getAttribute('data-doc-download') || 'document';
        showToast('“' + title + '.md” is ready to download. The document is shown in full on this page.', 'info');
      });
    });

    function currentScope() {
      var scope = 'project';
      if (!dialog) return scope;
      all('[data-doc-scope-input]', dialog).forEach(function (input) {
        if (input.checked) scope = input.value;
      });
      return scope;
    }

    function syncDocScope() {
      if (!dialog) return;
      var scope = currentScope();
      all('[data-doc-target-field]', dialog).forEach(function (field) {
        var active = field.getAttribute('data-doc-target-field') === scope;
        field.hidden = !active;
        var select = one('[data-doc-target]', field);
        if (select) select.disabled = !active;
      });
    }

    function setDocScope(scope, targetValue) {
      if (!dialog) return;
      all('[data-doc-scope-input]', dialog).forEach(function (input) {
        input.checked = input.value === scope;
      });
      if (scope === 'file' || scope === 'symbol') {
        var select = one('[data-doc-target="' + scope + '"]', dialog);
        if (select) {
          if (targetValue) {
            var exists = false;
            all('option', select).forEach(function (option) {
              if (option.value === targetValue) exists = true;
            });
            if (exists) select.value = targetValue;
          } else {
            select.selectedIndex = 0;
          }
        }
      }
      syncDocScope();
    }

    function openGenerateDialog(docId) {
      if (!dialog) return;
      var doc = docId ? findDocById(data.docs, docId) : null;
      var titleEl = one('[data-doc-dialog-title]', dialog);
      var subEl = one('[data-doc-dialog-sub]', dialog);
      var submitEl = one('[data-doc-generate-submit]', dialog);
      if (doc) {
        if (titleEl) titleEl.textContent = 'Regenerate document';
        if (subEl) subEl.textContent = 'Regenerate “' + doc.title + '” from ' + data.revisionLabel + '. Every claim will cite its source.';
        if (submitEl) submitEl.textContent = 'Regenerate document';
        setDocScope(doc.scope, doc.target);
      } else {
        if (titleEl) titleEl.textContent = 'Generate documentation';
        if (subEl) subEl.textContent = 'Choose what to document. Generation reads only this snapshot and every claim cites its source.';
        if (submitEl) submitEl.textContent = 'Generate document';
        setDocScope('project', '');
      }
    }

    all('[data-dialog-open="doc-generate-dialog"]').forEach(function (trigger) {
      trigger.addEventListener('click', function () {
        openGenerateDialog(trigger.getAttribute('data-doc-regenerate') || '');
      });
    });

    if (dialog) {
      all('[data-doc-scope-input]', dialog).forEach(function (input) {
        input.addEventListener('change', syncDocScope);
      });
      var submit = one('[data-doc-generate-submit]', dialog);
      if (submit) {
        submit.addEventListener('click', function () {
          var scope = currentScope();
          var message = 'Documentation generation started for the whole project.';
          if (scope === 'file' || scope === 'symbol') {
            var select = one('[data-doc-target="' + scope + '"]', dialog);
            var option = select ? select.options[select.selectedIndex] : null;
            var label = option ? option.textContent : 'The selected target';
            message = '“' + label + '” was queued for documentation.';
          }
          closeDialog(dialog);
          showToast(message, 'info');
        });
      }
      syncDocScope();
    }

    updateDocFilter();
  }

  /* ---------- Change impact ---------- */

  function initImpact() {
    var data = readJson('impact-data');
    var root = one('[data-impact-root]');
    if (!data || !root) return;

    var form = one('[data-impact-form]', root);
    var kindButtons = all('[data-impact-kind]', root);
    var targetInput = one('[data-impact-target]', root);
    var changeInput = one('[data-impact-change]', root);
    var depthSelect = one('[data-impact-depth]', root);
    var statusEl = one('[data-impact-status]', root);
    var tabs = all('[data-impact-report-tab]', root);
    var panels = all('[data-impact-report-panel]', root);
    var samples = all('[data-impact-sample]', root);
    var activeKind = data.defaultKind === 'symbol' ? 'symbol' : 'file';

    function kindCopy(kind) {
      if (kind === 'symbol') {
        return {
          placeholder: 'e.g. calculate_total()',
          hint: 'Enter a function or class name — for example, calculate_total(). Choose File above to target a whole file instead.'
        };
      }
      return {
        placeholder: 'e.g. billing/tax.py',
        hint: 'File path, e.g. billing/tax.py. Pick a symbol instead to target one function or class.'
      };
    }

    function setImpactStatus(text, tone) {
      if (!statusEl) return;
      statusEl.textContent = text || '';
      statusEl.className = 'pv-impact-status' + (text ? ' pv-impact-status--' + (tone || 'info') : '');
    }

    function setKind(kind) {
      activeKind = kind === 'symbol' ? 'symbol' : 'file';
      kindButtons.forEach(function (button) {
        var active = button.getAttribute('data-impact-kind') === activeKind;
        button.setAttribute('aria-pressed', active ? 'true' : 'false');
      });
      if (targetInput) {
        var copy = kindCopy(activeKind);
        targetInput.setAttribute('list', activeKind === 'symbol' ? 'impact-symbol-options' : 'impact-file-options');
        targetInput.setAttribute('placeholder', copy.placeholder);
      }
      var hint = one('[data-impact-target-hint]', root);
      if (hint) hint.textContent = kindCopy(activeKind).hint;
    }

    function fillImpactForm(kind, value, change, depth) {
      setKind(kind);
      if (targetInput) targetInput.value = value || '';
      if (changeInput) changeInput.value = change || '';
      if (depthSelect && depth !== undefined && depth !== null) {
        var wanted = String(depth);
        var found = false;
        all('option', depthSelect).forEach(function (option) {
          if (option.value === wanted) found = true;
        });
        if (found) depthSelect.value = wanted;
      }
    }

    function selectReport(id, options) {
      options = options || {};
      var report = null;
      data.reports.forEach(function (item) {
        if (item.id === id) report = item;
      });
      if (!report) return;
      tabs.forEach(function (tab) {
        var active = tab.getAttribute('data-impact-report-tab') === id;
        tab.classList.toggle('is-active', active);
        tab.setAttribute('aria-pressed', active ? 'true' : 'false');
      });
      panels.forEach(function (panel) {
        panel.hidden = panel.getAttribute('data-impact-report-panel') !== id;
      });
      if (options.fillForm) {
        fillImpactForm(report.target.kind, report.target.key, report.proposed_change, report.depth);
      }
      if (options.scroll) {
        var panel = one('[data-impact-report-panel="' + id + '"]', root);
        if (panel && panel.scrollIntoView) panel.scrollIntoView({ behavior: 'smooth', block: 'start' });
      }
    }

    function findMatchingReport() {
      var value = targetInput ? targetInput.value.trim().toLowerCase() : '';
      var match = null;
      data.reports.forEach(function (report) {
        if (match) return;
        if (report.target.kind !== activeKind) return;
        var key = String(report.target.key || '').toLowerCase();
        var file = String(report.target.file || '').toLowerCase();
        if (value === key || value === file) match = report;
      });
      return match;
    }

    kindButtons.forEach(function (button) {
      button.addEventListener('click', function () {
        var kind = button.getAttribute('data-impact-kind');
        if (kind === activeKind) return;
        setKind(kind);
        setImpactStatus('', '');
        if (targetInput) targetInput.focus();
      });
    });

    samples.forEach(function (button) {
      button.addEventListener('click', function () {
        fillImpactForm(
          button.getAttribute('data-sample-kind'),
          button.getAttribute('data-sample-value'),
          button.getAttribute('data-sample-change'),
          button.getAttribute('data-sample-depth')
        );
        var reportId = button.getAttribute('data-impact-sample');
        var title = button.getAttribute('data-sample-value') || '';
        data.samples.forEach(function (sample) {
          if (sample.reportId === reportId) title = sample.title;
        });
        setImpactStatus('Loaded “' + title + '” into the form. Press Check impact to open its report.', 'info');
        if (window.matchMedia && window.matchMedia('(max-width: 980px)').matches) {
          if (form && form.scrollIntoView) form.scrollIntoView({ behavior: 'smooth', block: 'start' });
        }
      });
    });

    tabs.forEach(function (tab) {
      tab.addEventListener('click', function () {
        var id = tab.getAttribute('data-impact-report-tab');
        selectReport(id, { fillForm: true, scroll: false });
        setImpactStatus('', '');
      });
    });

    if (form) {
      form.addEventListener('submit', function (event) {
        event.preventDefault();
        var value = targetInput ? targetInput.value.trim() : '';
        var change = changeInput ? changeInput.value.trim() : '';
        if (!value) {
          setImpactStatus(activeKind === 'symbol' ? 'Enter a symbol name such as calculate_total().' : 'Enter a file path such as billing/tax.py.', 'danger');
          if (targetInput) targetInput.focus();
          return;
        }
        if (change.length < 10) {
          setImpactStatus('Describe the proposed change in at least 10 characters so the report can explain the risk.', 'danger');
          if (changeInput) changeInput.focus();
          return;
        }
        var report = findMatchingReport();
        if (!report) {
          setImpactStatus('No report matches this ' + activeKind + '. Pick one of the suggested targets above to see a report.', 'warn');
          showToast('Only the reports listed above are available for this snapshot.', 'warn');
          return;
        }
        selectReport(report.id, { fillForm: false, scroll: true });
        var depthNote = '';
        var wantedDepth = depthSelect ? depthSelect.value : '';
        if (wantedDepth && wantedDepth !== String(report.depth)) {
          depthNote = ' The report was generated at depth ' + report.depth + '; depth ' + wantedDepth + ' is not recomputed here.';
        }
        setImpactStatus('Opened “' + report.title + '” (' + report.riskLabel + ').' + depthNote, 'ok');
      });
    }

    var initialReport = null;
    data.reports.forEach(function (report) {
      if (report.id === data.defaultReportId) initialReport = report;
    });
    if (!initialReport && data.reports.length) initialReport = data.reports[0];
    if (initialReport) {
      fillImpactForm(initialReport.target.kind, initialReport.target.key, initialReport.proposed_change, initialReport.depth);
    } else {
      setKind(activeKind);
    }
    setImpactStatus('', '');
  }

  /* ---------- Ask repository ---------- */

  function shortQuestion(text, limit) {
    var source = String(text || '');
    var clean = '';
    for (var i = 0; i < source.length; i += 1) {
      var ch = source.charAt(i);
      clean += (ch === '\n' || ch === '\r' || ch === '\t') ? ' ' : ch;
    }
    clean = clean.trim();
    if (clean.length <= limit) return clean;
    return clean.slice(0, limit - 1).trim() + '\u2026';
  }

  function initChat() {
    var data = readJson('chat-data');
    var root = one('[data-chat]');
    if (!data || !root) return;

    var scroll = one('[data-chat-scroll]', root);
    var emptyState = one('[data-chat-empty]', root);
    var titleEl = one('[data-chat-current-title]', root);
    var metaEl = one('[data-chat-current-meta]', root);
    var form = one('[data-chat-form]', root);
    var input = one('[data-chat-input]', root);
    var sendBtn = one('[data-chat-send]', root);
    var sendLabel = one('[data-chat-send-label]', root);
    var sessionButtons = all('[data-chat-session]', root);
    var exampleButtons = all('[data-chat-example]', root);
    var newButtons = all('[data-chat-new]', root);
    var historyPanel = one('[data-chat-history-panel]', root);
    var historyToggle = one('[data-chat-history-toggle]', root);
    var historyLabel = one('[data-chat-history-toggle-label]', root);

    var currentSessionId = data.defaultSessionId || '';
    var newTranscript = null;
    var newConversationStarted = false;
    var pending = false;

    bindCitationPreviews(root, data.sources);

    function buildUserMessage(text) {
      var wrap = el('div', 'pv-msg pv-msg--user');
      var avatar = el('span', 'pv-msg__avatar pv-msg__avatar--user', 'You');
      avatar.setAttribute('aria-hidden', 'true');
      wrap.appendChild(avatar);
      var body = el('div', 'pv-msg__body');
      body.appendChild(el('p', 'pv-msg__who', 'You'));
      body.appendChild(el('p', 'pv-msg__text', text));
      wrap.appendChild(body);
      return wrap;
    }

    function buildAssistantMessage(message) {
      var wrap = el('div', 'pv-msg pv-msg--assistant');
      wrap.setAttribute('data-msg-status', message.status || 'ok');
      var avatar = el('span', 'pv-msg__avatar', 'DI');
      avatar.setAttribute('aria-hidden', 'true');
      wrap.appendChild(avatar);
      var body = el('div', 'pv-msg__body');
      body.appendChild(el('p', 'pv-msg__who', 'DevInsight'));

      var textEl = el('p', 'pv-msg__text');
      (message.segments || []).forEach(function (seg) {
        if (seg.type === 'text') {
          textEl.appendChild(document.createTextNode(seg.text));
        } else {
          var citeBtn = el('button', 'pv-cite', String(seg.n));
          citeBtn.type = 'button';
          citeBtn.setAttribute('data-cite-source', seg.sourceId);
          citeBtn.setAttribute('data-cite-claim', seg.claim || '');
          citeBtn.setAttribute('aria-label', 'View source ' + seg.n + ': ' + seg.label);
          textEl.appendChild(citeBtn);
        }
      });
      body.appendChild(textEl);

      if (message.statusNote) {
        var callout = el('div', 'ds-callout ds-callout--' + (message.status === 'error' ? 'danger' : 'warn') + ' pv-msg__status');
        callout.setAttribute('role', 'note');
        callout.appendChild(makeIcon('alert-triangle'));
        var calloutBody = el('div');
        calloutBody.appendChild(el('p', 'ds-callout__title', message.statusLabel || ''));
        calloutBody.appendChild(el('p', '', message.statusNote));
        callout.appendChild(calloutBody);
        body.appendChild(callout);
      }

      if (message.citations && message.citations.length) {
        var sources = el('div', 'pv-msg__sources');
        sources.setAttribute('aria-label', 'Sources for this answer');
        sources.appendChild(el('span', 'pv-msg__sources-label', 'Sources'));
        message.citations.forEach(function (citation) {
          var chip = el('button', 'pv-source-chip');
          chip.type = 'button';
          chip.setAttribute('data-cite-source', citation.sourceId);
          chip.setAttribute('data-cite-claim', citation.claim || '');
          chip.setAttribute('title', citation.label);
          chip.appendChild(el('span', 'pv-source-chip__n', String(citation.n)));
          chip.appendChild(el('span', 'pv-source-chip__label', citation.file + ':' + citation.lines));
          sources.appendChild(chip);
        });
        body.appendChild(sources);
      }

      if (message.meta) body.appendChild(el('p', 'pv-msg__meta', message.meta));
      wrap.appendChild(body);
      return wrap;
    }

    function buildTypingMessage() {
      var wrap = el('div', 'pv-msg pv-msg--assistant pv-msg--typing');
      wrap.setAttribute('data-msg-typing', 'true');
      var avatar = el('span', 'pv-msg__avatar', 'DI');
      avatar.setAttribute('aria-hidden', 'true');
      wrap.appendChild(avatar);
      var body = el('div', 'pv-msg__body');
      body.appendChild(el('p', 'pv-msg__who', 'DevInsight'));
      var bubble = el('div', 'pv-typing');
      bubble.setAttribute('role', 'status');
      bubble.appendChild(el('span', 'pv-typing__dot'));
      bubble.appendChild(el('span', 'pv-typing__dot'));
      bubble.appendChild(el('span', 'pv-typing__dot'));
      bubble.appendChild(el('span', 'ds-visually-hidden', 'Searching this snapshot for an answer…'));
      body.appendChild(bubble);
      wrap.appendChild(body);
      return wrap;
    }

    function transcriptFor(id) {
      var found = null;
      all('[data-chat-transcript]', scroll).forEach(function (item) {
        if (item.getAttribute('data-chat-transcript') === id) found = item;
      });
      return found;
    }

    function scrollToBottom() {
      if (!scroll) return;
      scroll.scrollTop = scroll.scrollHeight;
    }

    function setHistoryOpen(open) {
      if (!historyPanel || !historyToggle) return;
      historyPanel.hidden = !open;
      historyToggle.setAttribute('aria-expanded', open ? 'true' : 'false');
      if (historyLabel) historyLabel.textContent = open ? 'Hide' : 'Show';
    }

    function resizeComposer() {
      if (!input) return;
      input.style.height = 'auto';
      var next = input.scrollHeight;
      if (next > 0) input.style.height = Math.min(168, Math.max(52, next)) + 'px';
    }

    function setPending(active) {
      pending = active;
      if (scroll) scroll.setAttribute('aria-busy', active ? 'true' : 'false');
      if (sendBtn) sendBtn.disabled = active;
      if (sendLabel) sendLabel.textContent = active ? 'Thinking…' : 'Send';
    }

    function hideTranscripts() {
      all('[data-chat-transcript]', scroll).forEach(function (item) {
        item.hidden = true;
      });
      if (newTranscript) newTranscript.hidden = true;
    }

    function openSession(id) {
      var transcript = transcriptFor(id);
      if (!transcript) return;
      currentSessionId = id;
      hideTranscripts();
      transcript.hidden = false;
      if (emptyState) emptyState.hidden = true;
      var activeTitle = '';
      var activeMeta = '';
      sessionButtons.forEach(function (button) {
        var active = button.getAttribute('data-chat-session') === id;
        button.classList.toggle('is-active', active);
        if (active) {
          button.setAttribute('aria-current', 'true');
          activeTitle = button.getAttribute('data-chat-title') || '';
          activeMeta = button.getAttribute('data-chat-meta') || '';
        } else {
          button.removeAttribute('aria-current');
        }
      });
      if (titleEl) titleEl.textContent = activeTitle || 'Conversation';
      if (metaEl) metaEl.textContent = activeMeta ? activeMeta + ' · ' + data.snapshotLabel : data.snapshotLabel;
      if (window.matchMedia && window.matchMedia('(max-width: 720px)').matches) setHistoryOpen(false);
      scrollToBottom();
    }

    function startNewConversation() {
      currentSessionId = 'preview-new';
      newConversationStarted = false;
      if (newTranscript && newTranscript.parentNode) newTranscript.parentNode.removeChild(newTranscript);
      newTranscript = null;
      hideTranscripts();
      if (emptyState) emptyState.hidden = false;
      sessionButtons.forEach(function (button) {
        button.classList.remove('is-active');
        button.removeAttribute('aria-current');
      });
      if (titleEl) titleEl.textContent = 'New conversation';
      if (metaEl) metaEl.textContent = 'No messages yet · ' + data.snapshotLabel;
      scrollToBottom();
      if (input) input.focus();
    }

    function activeTranscript() {
      if (currentSessionId === 'preview-new') {
        if (!newTranscript) {
          newTranscript = el('div', 'pv-chat-transcript');
          newTranscript.setAttribute('data-chat-new-transcript', 'true');
          scroll.appendChild(newTranscript);
        }
        return newTranscript;
      }
      return transcriptFor(currentSessionId);
    }

    function findChatReply(text) {
      var lower = String(text || '').toLowerCase();
      var reply = data.insufficient;
      var matched = false;
      (data.scripted || []).forEach(function (rule) {
        if (matched) return;
        var hit = false;
        (rule.keywords || []).forEach(function (keyword) {
          if (!hit && lower.indexOf(String(keyword).toLowerCase()) !== -1) hit = true;
        });
        if (hit) {
          reply = rule.message;
          matched = true;
        }
      });
      return reply;
    }

    function sendQuestion(rawText) {
      var text = String(rawText || '').trim();
      if (!text) {
        showToast('Type a question first.', 'warn');
        if (input) input.focus();
        return;
      }
      if (pending) return;
      var transcript = activeTranscript();
      if (!transcript) return;
      hideTranscripts();
      transcript.hidden = false;
      if (emptyState) emptyState.hidden = true;

      if (currentSessionId === 'preview-new' && !newConversationStarted) {
        newConversationStarted = true;
        if (titleEl) titleEl.textContent = shortQuestion(text, 48);
        if (metaEl) metaEl.textContent = 'Conversation · ' + data.snapshotLabel;
      }

      transcript.appendChild(buildUserMessage(text));
      if (input) {
        input.value = '';
        resizeComposer();
      }
      var typing = buildTypingMessage();
      transcript.appendChild(typing);
      setPending(true);
      scrollToBottom();

      setTimeout(function () {
        if (typing.parentNode) typing.parentNode.removeChild(typing);
        transcript.appendChild(buildAssistantMessage(findChatReply(text)));
        setPending(false);
        if (scroll && !transcript.hidden) scrollToBottom();
      }, 900);
    }

    sessionButtons.forEach(function (button) {
      button.addEventListener('click', function () {
        openSession(button.getAttribute('data-chat-session'));
      });
    });

    newButtons.forEach(function (button) {
      button.addEventListener('click', startNewConversation);
    });

    exampleButtons.forEach(function (button) {
      button.addEventListener('click', function () {
        var question = button.getAttribute('data-chat-example') || '';
        if (input) {
          input.value = question;
          resizeComposer();
          input.focus();
        }
      });
    });

    if (historyToggle && historyPanel) {
      historyToggle.addEventListener('click', function () {
        setHistoryOpen(historyPanel.hidden);
      });
    }

    if (input) {
      input.addEventListener('input', resizeComposer);
      input.addEventListener('keydown', function (event) {
        if (event.key !== 'Enter' || event.shiftKey || event.ctrlKey || event.metaKey || event.altKey) return;
        if (event.isComposing) return;
        event.preventDefault();
        sendQuestion(input.value);
      });
    }

    if (form) {
      form.addEventListener('submit', function (event) {
        event.preventDefault();
        if (input) sendQuestion(input.value);
      });
    }

    if (window.matchMedia && window.matchMedia('(max-width: 980px)').matches) {
      setHistoryOpen(false);
    }
    resizeComposer();
    scrollToBottom();
  }

  /* ---------- Memory ---------- */

  function initMemory() {
    var data = readJson('memory-data');
    var root = one('[data-memory-root]');
    var entries = data && data.entries ? data.entries : [];
    var formDialog = document.getElementById('memory-form-dialog');
    var detailDialog = document.getElementById('memory-detail-drawer');
    var defaultFormSub = '';
    var formMode = 'create';
    var formEntryId = '';
    var detailEntryId = '';

    if (formDialog) {
      var initialSub = one('[data-memory-form-sub]', formDialog);
      defaultFormSub = initialSub ? initialSub.textContent : '';
    }

    function findEntry(id) {
      var match = null;
      entries.forEach(function (entry) {
        if (entry.id === id) match = entry;
      });
      return match;
    }

    function memoryField(name) {
      if (!formDialog) return null;
      return one('[data-memory-field="' + name + '"]', formDialog);
    }

    function setMemoryField(name, value) {
      var field = memoryField(name);
      if (field) field.value = value === undefined || value === null ? '' : String(value);
    }

    function getMemoryField(name) {
      var field = memoryField(name);
      return field ? String(field.value || '') : '';
    }

    function openMemoryForm(mode, id) {
      if (!formDialog) return;
      var entry = mode === 'edit' ? findEntry(id) : null;
      formMode = entry ? 'edit' : 'create';
      formEntryId = entry ? entry.id : '';
      var titleEl = one('[data-memory-form-title]', formDialog);
      var subEl = one('[data-memory-form-sub]', formDialog);
      var submitEl = one('[data-memory-form-submit]', formDialog);
      var idInput = one('[data-memory-form-id]', formDialog);
      if (idInput) idInput.value = formEntryId;
      if (entry) {
        if (titleEl) titleEl.textContent = 'Edit decision';
        if (subEl) subEl.textContent = 'Update the record for “' + entry.title + '”. Keep the decision plain and the rationale specific.';
        if (submitEl) submitEl.textContent = 'Save changes';
        setMemoryField('title', entry.title);
        setMemoryField('decision', entry.decision);
        setMemoryField('rationale', entry.rationale);
        setMemoryField('alternatives', entry.alternatives);
        setMemoryField('tags', entry.tags.join(', '));
      } else {
        if (titleEl) titleEl.textContent = 'Record a decision';
        if (subEl) subEl.textContent = defaultFormSub;
        if (submitEl) submitEl.textContent = 'Save decision';
        setMemoryField('title', '');
        setMemoryField('decision', '');
        setMemoryField('rationale', '');
        setMemoryField('alternatives', '');
        setMemoryField('tags', '');
      }
    }

    all('[data-dialog-open="memory-form-dialog"]').forEach(function (trigger) {
      trigger.addEventListener('click', function () {
        openMemoryForm('create', '');
      });
    });

    var memoryForm = formDialog ? one('[data-memory-form]', formDialog) : null;
    if (memoryForm) {
      memoryForm.addEventListener('submit', function (event) {
        event.preventDefault();
        var title = getMemoryField('title').trim();
        var decision = getMemoryField('decision').trim();
        if (!title) {
          if (memoryField('title')) memoryField('title').focus();
          showToast('Add a short title for the decision.', 'warn');
          return;
        }
        if (!decision) {
          if (memoryField('decision')) memoryField('decision').focus();
          showToast('Describe what was decided before saving.', 'warn');
          return;
        }
        var message = formMode === 'edit'
          ? 'Decision “' + title + '” updated.'
          : 'Decision “' + title + '” saved to project memory.';
        closeDialog(formDialog);
        showToast(message, 'info');
      });
    }

    function openMemoryDetail(id) {
      var entry = findEntry(id);
      if (!entry || !detailDialog) return;
      detailEntryId = id;
      var titleEl = one('[data-memory-detail-title]', detailDialog);
      var subEl = one('[data-memory-detail-sub]', detailDialog);
      var body = one('[data-memory-detail-body]', detailDialog);
      if (titleEl) titleEl.textContent = entry.title;
      if (subEl) subEl.textContent = entry.author + ' · updated ' + entry.updated;
      if (body) {
        clearNode(body);
        var stack = el('div', 'pv-drawer-stack');
        appendBadges(stack, [
          { text: entry.statusLabel, tone: entry.statusClass },
          { text: 'Memory entry', tone: 'outline' }
        ]);
        var tagWrap = el('div', 'pv-drawer-tags');
        entry.tags.forEach(function (tag) {
          tagWrap.appendChild(el('span', 'ds-chip', '#' + tag));
        });
        stack.appendChild(tagWrap);
        var facts = el('dl', 'pv-drawer-facts');
        appendFact(facts, 'Author', entry.author, false);
        appendFact(facts, 'Created', entry.created, false);
        appendFact(facts, 'Updated', entry.updated, false);
        appendFact(facts, 'Status', entry.statusLabel, false);
        stack.appendChild(facts);
        var decision = appendDrawerSection(stack, 'Decision');
        decision.appendChild(el('p', 'pv-drawer-lede', entry.decision));
        var rationale = appendDrawerSection(stack, 'Rationale');
        rationale.appendChild(el('p', 'pv-drawer-lede', entry.rationale));
        var alternatives = appendDrawerSection(stack, 'Alternatives considered');
        alternatives.appendChild(el('p', 'pv-drawer-lede', entry.alternatives || 'No alternatives were recorded.'));
        var retrieval = appendDrawerSection(stack, 'Retrieval');
        retrieval.appendChild(el('p', 'pv-drawer-note', entry.retrievalNote));
        body.appendChild(stack);
      }
      var toggleBtn = one('[data-memory-detail-toggle]', detailDialog);
      if (toggleBtn) toggleBtn.textContent = entry.toggleLabel;
      openModal(detailDialog);
    }

    if (detailDialog) {
      var detailEdit = one('[data-memory-detail-edit]', detailDialog);
      if (detailEdit) {
        detailEdit.addEventListener('click', function () {
          var id = detailEntryId;
          closeDialog(detailDialog);
          if (id && formDialog) {
            openMemoryForm('edit', id);
            openModal(formDialog);
          }
        });
      }
      var detailToggle = one('[data-memory-detail-toggle]', detailDialog);
      if (detailToggle) {
        detailToggle.addEventListener('click', function () {
          var entry = findEntry(detailEntryId);
          if (!entry) return;
          var action = entry.status === 'active' ? 'archived' : 'restored';
          closeDialog(detailDialog);
          showToast('Decision “' + entry.title + '” was ' + action + '.', 'info');
        });
      }
    }

    if (!data || !root) return;

    var searchInput = one('[data-memory-search]', root);
    var statusButtons = all('[data-memory-status]', root);
    var tagButtons = all('[data-memory-tag]', root);
    var clearButtons = all('[data-memory-clear]', root);
    var countEl = one('[data-memory-count]', root);
    var emptyEl = one('[data-memory-empty]', root);
    var cards = all('[data-memory-card]', root);
    var statusFilter = 'active';
    var activeTag = '';
    var query = '';

    function applyMemoryFilters() {
      var visible = 0;
      cards.forEach(function (card) {
        var status = card.getAttribute('data-status') || '';
        var tags = ' ' + (card.getAttribute('data-tags') || '') + ' ';
        var haystack = card.getAttribute('data-search') || '';
        var matchStatus = statusFilter === 'all' || status === statusFilter;
        var matchTag = !activeTag || tags.indexOf(' ' + activeTag + ' ') !== -1;
        var matchQuery = !query || haystack.indexOf(query) !== -1;
        var show = matchStatus && matchTag && matchQuery;
        card.hidden = !show;
        if (show) visible += 1;
      });
      statusButtons.forEach(function (button) {
        var pressed = button.getAttribute('data-memory-status') === statusFilter;
        button.setAttribute('aria-pressed', pressed ? 'true' : 'false');
      });
      tagButtons.forEach(function (button) {
        var pressed = !!activeTag && button.getAttribute('data-memory-tag') === activeTag;
        button.setAttribute('aria-pressed', pressed ? 'true' : 'false');
        button.classList.toggle('is-active', pressed);
      });
      clearButtons.forEach(function (button) {
        button.hidden = !(query || activeTag || statusFilter !== 'active');
      });
      if (countEl) countEl.textContent = 'Showing ' + visible + ' of ' + data.counts.all + ' entries';
      if (emptyEl) emptyEl.hidden = visible !== 0;
    }

    function setMemoryTag(name, fromCard) {
      activeTag = name || '';
      applyMemoryFilters();
      if (fromCard && activeTag && window.matchMedia && window.matchMedia('(max-width: 980px)').matches) {
        if (root.scrollIntoView) root.scrollIntoView({ behavior: 'smooth', block: 'start' });
      }
    }

    if (searchInput) {
      searchInput.addEventListener('input', function () {
        query = searchInput.value.trim().toLowerCase();
        applyMemoryFilters();
      });
    }

    statusButtons.forEach(function (button) {
      button.addEventListener('click', function () {
        statusFilter = button.getAttribute('data-memory-status') || 'all';
        applyMemoryFilters();
      });
    });

    tagButtons.forEach(function (button) {
      button.addEventListener('click', function () {
        var name = button.getAttribute('data-memory-tag') || '';
        setMemoryTag(activeTag === name ? '' : name, false);
      });
    });

    clearButtons.forEach(function (button) {
      button.addEventListener('click', function () {
        query = '';
        activeTag = '';
        statusFilter = 'active';
        if (searchInput) {
          searchInput.value = '';
          searchInput.focus();
        }
        applyMemoryFilters();
      });
    });

    cards.forEach(function (card) {
      var openBtn = one('[data-memory-open]', card);
      if (openBtn) {
        openBtn.addEventListener('click', function () {
          openMemoryDetail(openBtn.getAttribute('data-memory-open'));
        });
      }
      var editBtn = one('[data-memory-edit]', card);
      if (editBtn) {
        editBtn.addEventListener('click', function () {
          if (!formDialog) return;
          openMemoryForm('edit', editBtn.getAttribute('data-memory-edit'));
          openModal(formDialog);
        });
      }
      var toggleBtn = one('[data-memory-toggle]', card);
      if (toggleBtn) {
        toggleBtn.addEventListener('click', function () {
          var entry = findEntry(toggleBtn.getAttribute('data-memory-toggle'));
          if (!entry) return;
          var action = entry.status === 'active' ? 'archived' : 'restored';
          showToast('Decision “' + entry.title + '” was ' + action + '.', 'info');
        });
      }
      all('[data-memory-tag-link]', card).forEach(function (link) {
        link.addEventListener('click', function () {
          setMemoryTag(link.getAttribute('data-memory-tag-link') || '', true);
        });
      });
    });

    applyMemoryFilters();
  }

  initSidebar();
  initMenus();
  initDialogs();
  initDemoForms();
  initAddProject();
  initTabs();
  initToggleGroups();
  initDemoActions();
  initExplorer();
  initTwin();
  initArchitecture();
  initDocumentation();
  initImpact();
  initChat();
  initMemory();
})();
