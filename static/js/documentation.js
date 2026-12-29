/* Documentation Centre: searchable library, document switching and the
   real generate/regenerate dialog. All writes are native CSRF POSTs. */
(function () {
  'use strict';

  function initLibrary() {
    var root = DI.qs('[data-doc-root]');
    if (!root) return;

    var searchInput = DI.qs('[data-doc-search]', root);
    var countEl = DI.qs('[data-doc-count]', root);
    var emptyEl = DI.qs('[data-doc-empty]', root);
    var groups = DI.qsa('[data-doc-group]', root);
    var docLinks = DI.qsa('[data-doc-select]', root);
    var docPanels = DI.qsa('[data-doc-panel]', root);

    function updateDocFilter() {
      var query = searchInput ? searchInput.value.trim().toLowerCase() : '';
      var visible = 0;
      docLinks.forEach(function (link) {
        var haystack = link.getAttribute('data-doc-search') || '';
        var matches = !query || haystack.indexOf(query) !== -1;
        link.hidden = !matches;
        if (matches) visible += 1;
      });
      groups.forEach(function (group) {
        var total = DI.qsa('[data-doc-select]', group).length;
        var shown = DI.qsa('[data-doc-select]', group).filter(function (link) {
          return !link.hidden;
        }).length;
        group.hidden = shown === 0;
        var label = DI.qs('.pv-doc-group__title span', group);
        if (label) label.textContent = String(query ? shown : total);
      });
      if (countEl) {
        countEl.textContent = query
          ? visible + ' of ' + docLinks.length + ' documents match'
          : 'Showing ' + docLinks.length + ' of ' + docLinks.length + ' documents';
      }
      if (emptyEl) emptyEl.hidden = visible !== 0;
    }

    function selectDocument(id, shouldScroll) {
      var found = false;
      docLinks.forEach(function (link) {
        var active = link.getAttribute('data-doc-select') === id;
        link.classList.toggle('is-active', active);
        if (active) {
          link.setAttribute('aria-current', 'true');
          found = true;
        } else {
          link.removeAttribute('aria-current');
        }
      });
      if (!found) return;
      docPanels.forEach(function (panel) {
        panel.hidden = panel.getAttribute('data-doc-panel') !== id;
      });
      if (window.history && window.history.replaceState) {
        var params = new URLSearchParams(window.location.search);
        params.set('doc', id);
        window.history.replaceState(
          null,
          '',
          window.location.pathname + '?' + params.toString()
        );
      }
      if (shouldScroll) {
        var panel = DI.qs('[data-doc-panel="' + id + '"]', root);
        if (panel && panel.scrollIntoView) {
          var reduce = !!(
            window.matchMedia &&
            window.matchMedia('(prefers-reduced-motion: reduce)').matches
          );
          panel.scrollIntoView({
            behavior: reduce ? 'auto' : 'smooth',
            block: 'start'
          });
        }
      }
    }

    docLinks.forEach(function (link) {
      link.addEventListener('click', function (event) {
        if (
          event.metaKey ||
          event.ctrlKey ||
          event.shiftKey ||
          event.altKey ||
          event.button !== 0
        ) {
          return;
        }
        event.preventDefault();
        var narrow = !!(
          window.matchMedia &&
          window.matchMedia('(max-width: 980px)').matches
        );
        selectDocument(link.getAttribute('data-doc-select'), narrow);
      });
    });

    if (searchInput) {
      searchInput.addEventListener('input', updateDocFilter);
    }

    DI.qsa('[data-doc-search-clear]', root).forEach(function (button) {
      button.addEventListener('click', function () {
        if (searchInput) {
          searchInput.value = '';
          searchInput.focus();
        }
        updateDocFilter();
      });
    });

    updateDocFilter();
  }

  function initGenerator() {
    var form = document.getElementById('doc-generate-form');
    if (!form) return;
    var dialog = document.getElementById('doc-generate-dialog');
    var actionInput = DI.qs('[data-doc-action]', form);
    var submitInput = DI.qs('[data-doc-generate-submit]', form);
    var titleEl = dialog ? DI.qs('[data-doc-dialog-title]', dialog) : null;
    var subEl = dialog ? DI.qs('[data-doc-dialog-sub]', dialog) : null;

    function scopeInputs() {
      return DI.qsa('[data-doc-scope-input]', form);
    }

    function currentScope() {
      var scope = 'project';
      scopeInputs().forEach(function (input) {
        if (input.checked) scope = input.value;
      });
      return scope;
    }

    function targetField(scope) {
      return DI.qs('[data-doc-target-field="' + scope + '"]', form);
    }

    function syncScope() {
      var scope = currentScope();
      DI.qsa('[data-doc-target-field]', form).forEach(function (field) {
        var active = field.getAttribute('data-doc-target-field') === scope;
        field.hidden = !active;
        var select = DI.qs('[data-doc-target]', field);
        if (select) select.disabled = !active;
      });
    }

    function setSelectValue(select, target) {
      if (!select) return;
      var found = false;
      for (var i = 0; i < select.options.length; i += 1) {
        if (select.options[i].value === target) {
          select.selectedIndex = i;
          found = true;
          break;
        }
      }
      if (!found) {
        select.selectedIndex = select.options.length ? 0 : -1;
      }
    }

    function setScope(scope, target) {
      var matched = false;
      scopeInputs().forEach(function (input) {
        input.checked = input.value === scope;
        if (input.checked) matched = true;
      });
      if (!matched) {
        scopeInputs().forEach(function (input) {
          if (input.value === 'project') input.checked = true;
        });
      }
      var select = DI.qs('[data-doc-target="' + scope + '"]', form);
      if (select) setSelectValue(select, target);
      syncScope();
    }

    function setMode(regenerate, trigger) {
      var docTitle = trigger ? trigger.getAttribute('data-doc-title') || '' : '';
      var scope = trigger
        ? trigger.getAttribute('data-doc-scope') || 'project'
        : 'project';
      var target = trigger ? trigger.getAttribute('data-doc-target') || '' : '';
      if (actionInput) actionInput.value = regenerate ? 'regenerate' : 'generate';
      if (titleEl) {
        titleEl.textContent = regenerate
          ? 'Regenerate document'
          : 'Generate documentation';
      }
      if (subEl) {
        subEl.textContent = regenerate
          ? 'Regenerate “' + docTitle + '” from this snapshot. Every claim will cite its source.'
          : 'Choose what to document. Generation reads only this snapshot and every claim cites its source.';
      }
      if (submitInput) {
        submitInput.textContent = regenerate
          ? 'Regenerate document'
          : 'Generate document';
      }
      setScope(regenerate ? scope : 'project', regenerate ? target : '');
    }

    DI.qsa('[data-dialog-open="doc-generate-dialog"]').forEach(function (trigger) {
      trigger.addEventListener('click', function () {
        var docId = trigger.getAttribute('data-doc-regenerate');
        setMode(!!docId, trigger);
      });
    });

    scopeInputs().forEach(function (input) {
      input.addEventListener('change', syncScope);
    });

    form.addEventListener('submit', function (event) {
      var scope = currentScope();
      if (scope === 'file' || scope === 'symbol') {
        var field = targetField(scope);
        var select = field ? DI.qs('[data-doc-target]', field) : null;
        if (!select || !select.value) {
          event.preventDefault();
          DI.toast('Choose a ' + scope + ' first.', 'error');
          if (select) select.focus();
        }
      }
    });

    syncScope();
  }

  function renderExplanation(box, data) {
    box.textContent = '';
    var callout = document.createElement('div');
    callout.className = 'callout ' +
      (data.status === 'ok' ? 'callout--ok' : 'callout--warn') + ' small';
    var title = document.createElement('div');
    title.className = 'callout__title';
    title.textContent = data.summary || 'Explanation ready';
    callout.appendChild(title);
    if (data.deterministic) {
      var note = document.createElement('div');
      note.className = 'small muted';
      note.textContent = 'Produced by deterministic analysis — no LLM involved.';
      callout.appendChild(note);
    }
    box.appendChild(callout);

    var body = document.createElement('div');
    body.className = 'markdown small';
    body.style.marginTop = '8px';
    if (data.explanation_html) {
      body.innerHTML = data.explanation_html;
    } else {
      body.textContent = data.explanation || '';
    }
    box.appendChild(body);

    if (data.citations && data.citations.length) {
      var heading = document.createElement('div');
      heading.className = 'panel-title';
      heading.style.marginTop = '12px';
      heading.textContent = 'Citations';
      box.appendChild(heading);
      var list = document.createElement('div');
      list.className = 'source-list';
      data.citations.forEach(function (citation, index) {
        var href = DICitations.url(DI.projectId(), citation);
        var link = document.createElement(href ? 'a' : 'span');
        link.className = 'source-item';
        link.style.textDecoration = 'none';
        link.style.color = 'inherit';
        link.textContent = '[' + (index + 1) + '] ' +
          DICitations.label(citation, index);
        if (href) link.setAttribute('href', href);
        list.appendChild(link);
      });
      box.appendChild(list);
    }

    if (data.limitations && data.limitations.length) {
      var limits = document.createElement('div');
      limits.className = 'callout callout--warn small';
      limits.style.marginTop = '8px';
      data.limitations.forEach(function (item) {
        var line = document.createElement('div');
        line.textContent = item;
        limits.appendChild(line);
      });
      box.appendChild(limits);
    }
  }

  function initExplain() {
    DI.qsa('[data-doc-explain]').forEach(function (button) {
      button.addEventListener('click', function () {
        if (button.disabled) return;
        var panel = button.closest('[data-doc-panel]');
        var result = panel ? DI.qs('[data-doc-explain-result]', panel) : null;
        if (!result) return;
        button.disabled = true;
        result.hidden = false;
        result.textContent = '';
        var loading = document.createElement('div');
        loading.className = 'callout callout--info small';
        loading.textContent = 'Retrieving evidence and composing an explanation…';
        result.appendChild(loading);

        DI.api(button.getAttribute('data-url'), {
          method: 'POST',
          json: true,
          body: {
            kind: button.getAttribute('data-kind'),
            target: button.getAttribute('data-target')
          }
        }).then(function (data) {
          renderExplanation(result, data);
        }).catch(function (err) {
          result.textContent = '';
          var failed = document.createElement('div');
          failed.className = 'callout callout--danger small';
          failed.textContent = err.message || 'Explanation failed.';
          result.appendChild(failed);
        }).then(function () {
          button.disabled = false;
        });
      });
    });
  }

  initLibrary();
  initGenerator();
  initExplain();
})();
