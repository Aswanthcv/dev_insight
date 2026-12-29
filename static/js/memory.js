/* Organisational memory: live search/filter toolbar, persisted cards, detail
   drawer and real CSRF form/archive requests. Progressive enhancement keeps
   every control working as plain links/forms when JS is unavailable. */
(function () {
  'use strict';

  function all(selector, root) {
    return DI.qsa(selector, root);
  }

  function one(selector, root) {
    return DI.qs(selector, root);
  }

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

  function openModal(dialog) {
    if (!dialog) return;
    if (typeof dialog.showModal === 'function') {
      if (!dialog.open) dialog.showModal();
    } else {
      dialog.setAttribute('open', 'open');
    }
  }

  function closeDialog(dialog) {
    if (!dialog) return;
    if (typeof dialog.close === 'function') dialog.close();
    else dialog.removeAttribute('open');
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

  function fetchJson(url, options) {
    return fetch(url, options).then(function (res) {
      return res.json().catch(function () { return {}; }).then(function (payload) {
        if (!res.ok) {
          var message = (payload && payload.error) || ('Request failed (' + res.status + ')');
          var err = new Error(message);
          err.status = res.status;
          err.data = payload || {};
          throw err;
        }
        return payload || {};
      });
    });
  }

  function initMemory() {
    var root = one('[data-memory-root]');
    var data = readJson('memory-data');
    var formDialog = document.getElementById('memory-form-dialog');
    var detailDialog = document.getElementById('memory-detail-drawer');
    var memoryForm = formDialog ? one('[data-memory-form]', formDialog) : null;
    var defaultFormSub = '';
    var formMode = 'create';
    var formEntryId = '';
    var detailEntryId = '';
    var entries = data && data.entries ? data.entries : [];
    var tags = data && data.tags ? data.tags : [];
    var counts = data && data.counts ? data.counts : { active: 0, archived: 0, all: 0 };
    var state = {
      status: (data && data.status) || 'active',
      activeTag: (data && data.activeTag) || '',
      query: (data && data.query) || ''
    };
    var searchTimer = null;
    var requestSeq = 0;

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

    function hideFormError() {
      if (!formDialog) return;
      var box = one('[data-memory-form-error]', formDialog);
      if (box) box.hidden = true;
      var text = one('[data-memory-form-error-text]', formDialog);
      if (text) text.textContent = '';
    }

    function showFormError(message) {
      if (!formDialog) return;
      var box = one('[data-memory-form-error]', formDialog);
      var text = one('[data-memory-form-error-text]', formDialog);
      if (text) text.textContent = message || 'Could not save this decision.';
      if (box) box.hidden = false;
    }

    function setFormBusy(busy) {
      if (!formDialog) return;
      var submitEl = one('[data-memory-form-submit]', formDialog);
      if (!submitEl) return;
      submitEl.disabled = !!busy;
      if (busy) submitEl.textContent = 'Saving…';
      else submitEl.textContent = formMode === 'edit' ? 'Save changes' : 'Save decision';
    }

    function openMemoryForm(mode, id) {
      if (!formDialog || !memoryForm) return;
      var entry = mode === 'edit' ? findEntry(id) : null;
      formMode = entry ? 'edit' : 'create';
      formEntryId = entry ? entry.id : '';
      hideFormError();
      setFormBusy(false);
      var titleEl = one('[data-memory-form-title]', formDialog);
      var subEl = one('[data-memory-form-sub]', formDialog);
      var submitEl = one('[data-memory-form-submit]', formDialog);
      var idInput = one('[data-memory-form-id]', formDialog);
      var createUrl = memoryForm.getAttribute('data-create-url') || memoryForm.getAttribute('action') || '';
      memoryForm.setAttribute('action', entry ? entry.editUrl : createUrl);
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

    /* ---------- detail drawer ---------- */

    function setDetailPageLink(entry) {
      if (!detailDialog) return;
      var link = one('[data-memory-detail-page]', detailDialog);
      if (!link) return;
      var url = entry && entry.detailUrl ? entry.detailUrl : '';
      link.setAttribute('href', url);
      link.hidden = !url;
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
        if (entry.tags && entry.tags.length) {
          var tagWrap = el('div', 'pv-drawer-tags');
          entry.tags.forEach(function (tag) {
            tagWrap.appendChild(el('span', 'ds-chip', '#' + tag));
          });
          stack.appendChild(tagWrap);
        }
        var facts = el('dl', 'pv-drawer-facts');
        appendFact(facts, 'Author', entry.author, false);
        appendFact(facts, 'Created', entry.created, false);
        appendFact(facts, 'Updated', entry.updated, false);
        appendFact(facts, 'Status', entry.statusLabel, false);
        stack.appendChild(facts);
        var decision = appendDrawerSection(stack, 'Decision');
        decision.appendChild(el('p', 'pv-drawer-lede', entry.decision));
        var rationale = appendDrawerSection(stack, 'Rationale');
        rationale.appendChild(el('p', 'pv-drawer-lede', entry.rationale || 'No rationale was recorded.'));
        var alternatives = appendDrawerSection(stack, 'Alternatives considered');
        alternatives.appendChild(el('p', 'pv-drawer-lede', entry.alternatives || 'No alternatives were recorded.'));
        var retrieval = appendDrawerSection(stack, 'Retrieval');
        retrieval.appendChild(el('p', 'pv-drawer-note', entry.retrievalNote));
        body.appendChild(stack);
      }
      var toggleBtn = one('[data-memory-detail-toggle]', detailDialog);
      if (toggleBtn) toggleBtn.textContent = entry.toggleLabel;
      setDetailPageLink(entry);
      openModal(detailDialog);
    }

    /* ---------- filter / list rendering ---------- */

    function buildQuery(params) {
      var parts = [];
      Object.keys(params).forEach(function (key) {
        var value = params[key];
        if (value === undefined || value === null || value === '') return;
        parts.push(encodeURIComponent(key) + '=' + encodeURIComponent(String(value)));
      });
      return parts.length ? '?' + parts.join('&') : '';
    }

    function listUrl() {
      var params = { status: state.status };
      if (state.query) params.q = state.query;
      if (state.activeTag) params.tag = state.activeTag;
      return buildQuery(params);
    }

    function requestUrl() {
      var params = { status: state.status, format: 'json' };
      if (state.query) params.q = state.query;
      if (state.activeTag) params.tag = state.activeTag;
      return (root && root.getAttribute('data-list-url') ? root.getAttribute('data-list-url') : window.location.pathname) + buildQuery(params);
    }

    function updateUrl() {
      if (!window.history || !window.history.replaceState) return;
      var path = window.location.pathname;
      window.history.replaceState(null, '', path + listUrl());
    }

    function tagHref(name) {
      var params = { tag: name, status: state.status };
      if (state.query) params.q = state.query;
      return buildQuery(params);
    }

    function statusHref(status) {
      var params = { status: status };
      if (state.activeTag) params.tag = state.activeTag;
      if (state.query) params.q = state.query;
      return buildQuery(params);
    }

    function renderTags() {
      if (!root) return;
      var container = one('[data-memory-tags]', root);
      if (!container) return;
      clearNode(container);
      if (!tags.length) {
        container.appendChild(el('span', 'pv-muted pv-small', 'No tags yet.'));
        return;
      }
      tags.forEach(function (tag) {
        var active = !!state.activeTag && tag.name.toLowerCase() === state.activeTag.toLowerCase();
        var link = el('a', 'pv-tag-filter' + (active ? ' is-active' : ''));
        link.setAttribute('href', tagHref(tag.name));
        link.setAttribute('data-memory-tag', tag.name);
        link.setAttribute('role', 'button');
        link.setAttribute('aria-pressed', active ? 'true' : 'false');
        link.appendChild(document.createTextNode(tag.name + ' '));
        link.appendChild(el('span', 'pv-tag-filter__count', String(tag.count)));
        container.appendChild(link);
      });
    }

    function buildCard(entry) {
      var archived = entry.status !== 'active';
      var card = el('article', 'ds-card pv-memory-card' + (archived ? ' is-archived' : ''));
      card.setAttribute('data-memory-card', entry.id);
      card.setAttribute('data-status', entry.status);
      card.setAttribute('data-tags', (entry.tags || []).join(' '));
      card.setAttribute('data-search', entry.search || '');

      var head = el('div', 'pv-memory-card__head');
      var title = el('h2', 'pv-memory-card__title');
      var open = el('a', 'pv-memory-card__open', entry.title);
      open.setAttribute('href', entry.detailUrl);
      open.setAttribute('data-memory-open', entry.id);
      title.appendChild(open);
      head.appendChild(title);
      head.appendChild(makeBadge(entry.statusLabel, entry.statusClass));
      card.appendChild(head);

      card.appendChild(el('p', 'pv-memory-card__decision', entry.decisionSummary));
      var tagWrap = el('div', 'pv-memory-card__tags');
      (entry.tags || []).forEach(function (tag) {
        var link = el('a', 'pv-memory-tag', '#' + tag);
        link.setAttribute('href', tagHref(tag));
        link.setAttribute('data-memory-tag-link', tag);
        tagWrap.appendChild(link);
      });
      card.appendChild(tagWrap);

      var foot = el('div', 'pv-memory-card__foot');
      var author = el('span', 'pv-memory-card__author');
      var avatar = el('span', 'ds-avatar ds-avatar--sm pv-memory-card__avatar', entry.author_initials);
      avatar.setAttribute('aria-hidden', 'true');
      author.appendChild(avatar);
      var authorText = el('span');
      authorText.appendChild(el('strong', '', entry.author));
      authorText.appendChild(document.createTextNode(' · updated ' + entry.updated));
      author.appendChild(authorText);
      foot.appendChild(author);

      var actions = el('span', 'pv-memory-card__actions');
      var edit = el('a', 'ds-btn ds-btn--secondary ds-btn--sm', 'Edit');
      edit.setAttribute('href', entry.editUrl);
      edit.setAttribute('data-memory-edit', entry.id);
      actions.appendChild(edit);

      var archiveForm = el('form');
      archiveForm.setAttribute('method', 'post');
      archiveForm.setAttribute('action', entry.archiveUrl);
      archiveForm.setAttribute('data-memory-archive-form', '');
      archiveForm.setAttribute('data-memory-id', entry.id);
      var csrf = el('input');
      csrf.setAttribute('type', 'hidden');
      csrf.setAttribute('name', 'csrfmiddlewaretoken');
      csrf.setAttribute('value', DI.csrfToken());
      archiveForm.appendChild(csrf);
      var toggle = el('button', 'ds-btn ds-btn--secondary ds-btn--sm', entry.toggleLabel);
      toggle.setAttribute('type', 'submit');
      toggle.setAttribute('data-memory-toggle', entry.id);
      toggle.setAttribute('data-memory-action', entry.status === 'active' ? 'archive' : 'restore');
      archiveForm.appendChild(toggle);
      actions.appendChild(archiveForm);
      foot.appendChild(actions);
      card.appendChild(foot);
      return card;
    }

    function renderList() {
      if (!root) return;
      var list = one('[data-memory-list]', root);
      if (!list) return;
      clearNode(list);
      entries.forEach(function (entry) {
        list.appendChild(buildCard(entry));
      });
      var emptyFilter = one('[data-memory-empty-filter]', root);
      if (emptyFilter) emptyFilter.hidden = !(entries.length === 0 && counts.all > 0);
      var emptyTotal = one('[data-memory-empty-total]', root);
      if (emptyTotal) emptyTotal.hidden = counts.all > 0;
    }

    function syncToolbar() {
      if (!root) return;
      var statusButtons = all('[data-memory-status]', root);
      statusButtons.forEach(function (button) {
        var name = button.getAttribute('data-memory-status') || '';
        var pressed = name === state.status;
        button.setAttribute('aria-pressed', pressed ? 'true' : 'false');
        button.classList.toggle('is-active', pressed);
        button.setAttribute('href', statusHref(name));
        var count = one('[data-memory-status-count]', button);
        if (count && counts[name] !== undefined) count.textContent = String(counts[name]);
      });
      var inputs = all('[data-memory-filter-status]', root);
      inputs.forEach(function (input) { input.value = state.status; });
      var tagInputs = all('[data-memory-filter-tag]', root);
      tagInputs.forEach(function (input) { input.value = state.activeTag; });
      var clearButtons = all('[data-memory-clear]', root);
      var clearHidden = !(state.query || state.activeTag || state.status !== 'active');
      clearButtons.forEach(function (button) {
        button.hidden = clearHidden;
        button.setAttribute('href', '?status=active');
      });
      var countEl = one('[data-memory-count]', root);
      if (countEl) countEl.textContent = 'Showing ' + entries.length + ' of ' + counts.all + ' entries';
    }

    function syncAll() {
      renderTags();
      renderList();
      syncToolbar();
    }

    function refreshMemory() {
      if (!root) return Promise.resolve();
      requestSeq += 1;
      var seq = requestSeq;
      root.setAttribute('aria-busy', 'true');
      return fetchJson(requestUrl(), {
        method: 'GET',
        credentials: 'same-origin',
        headers: { 'X-Requested-With': 'XMLHttpRequest' }
      }).then(function (payload) {
        if (seq !== requestSeq) return;
        entries = payload.entries || [];
        tags = payload.tags || [];
        counts = payload.counts || counts;
        root.removeAttribute('aria-busy');
        syncAll();
        updateUrl();
      }).catch(function (err) {
        if (seq !== requestSeq) return;
        root.removeAttribute('aria-busy');
        DI.toast((err && err.message) || 'Could not refresh memory entries.', 'danger');
      });
    }

    function refreshFromState() {
      updateUrl();
      syncToolbar();
      return refreshMemory();
    }

    function archiveEntry(id, url, callback) {
      var done = typeof callback === 'function' ? callback : null;
      var body = new FormData();
      body.append('csrfmiddlewaretoken', DI.csrfToken());
      return fetchJson(url, {
        method: 'POST',
        body: body,
        credentials: 'same-origin',
        headers: {
          'X-Requested-With': 'XMLHttpRequest',
          'X-CSRFToken': DI.csrfToken()
        }
      }).then(function (result) {
        DI.toast(result.message || 'Decision updated.', 'success');
        if (done) done(result);
      }).catch(function (err) {
        DI.toast((err && err.message) || 'Could not update this decision.', 'danger');
      });
    }

    /* ---------- global form triggers ---------- */

    all('[data-dialog-open="memory-form-dialog"]').forEach(function (trigger) {
      trigger.addEventListener('click', function (event) {
        if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
        event.preventDefault();
        openMemoryForm('create', '');
        openModal(formDialog);
      });
    });

    if (memoryForm) {
      memoryForm.addEventListener('submit', function (event) {
        event.preventDefault();
        hideFormError();
        var title = getMemoryField('title').trim();
        var decision = getMemoryField('decision').trim();
        if (title.length < 3) {
          showFormError('Title must be at least 3 characters.');
          var titleField = memoryField('title');
          if (titleField) titleField.focus();
          return;
        }
        if (decision.length < 5) {
          showFormError('Describe the decision in a few words.');
          var decisionField = memoryField('decision');
          if (decisionField) decisionField.focus();
          return;
        }
        setFormBusy(true);
        var action = memoryForm.getAttribute('action') || memoryForm.getAttribute('data-create-url') || '';
        var formData = new FormData(memoryForm);
        fetchJson(action, {
          method: 'POST',
          body: formData,
          credentials: 'same-origin',
          headers: {
            'X-Requested-With': 'XMLHttpRequest',
            'X-CSRFToken': DI.csrfToken()
          }
        }).then(function (result) {
          setFormBusy(false);
          closeDialog(formDialog);
          DI.toast(result.message || 'Decision saved.', 'success');
          if (root && data) return refreshMemory();
          if (result.detail_url) window.location.assign(result.detail_url);
          return null;
        }).catch(function (err) {
          setFormBusy(false);
          showFormError((err && err.message) || 'Could not save this decision.');
        });
      });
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
          closeDialog(detailDialog);
          archiveEntry(entry.id, entry.archiveUrl, function () {
            refreshMemory();
          });
        });
      }
    }

    /* ---------- list interactions ---------- */

    if (root) {
      var searchInput = one('[data-memory-search]', root);
      var filterForm = one('[data-memory-filter-form]', root);

      if (filterForm) {
        filterForm.addEventListener('submit', function (event) {
          event.preventDefault();
          if (searchTimer) clearTimeout(searchTimer);
          state.query = searchInput ? searchInput.value.trim() : '';
          refreshFromState();
        });
      }

      if (searchInput) {
        searchInput.addEventListener('input', function () {
          state.query = searchInput.value.trim();
          if (searchTimer) clearTimeout(searchTimer);
          searchTimer = setTimeout(function () {
            refreshFromState();
          }, 180);
        });
      }

      root.addEventListener('click', function (event) {
        var target = event.target;
        if (!target || !target.closest || !root.contains(target)) return;
        if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;

        var statusButton = target.closest('[data-memory-status]');
        if (statusButton && root.contains(statusButton)) {
          event.preventDefault();
          state.status = statusButton.getAttribute('data-memory-status') || 'all';
          refreshFromState();
          return;
        }

        var tagButton = target.closest('[data-memory-tag]');
        if (tagButton && root.contains(tagButton)) {
          event.preventDefault();
          var toolTag = tagButton.getAttribute('data-memory-tag') || '';
          state.activeTag = state.activeTag.toLowerCase() === toolTag.toLowerCase() ? '' : toolTag;
          refreshFromState();
          return;
        }

        var clearButton = target.closest('[data-memory-clear]');
        if (clearButton && root.contains(clearButton)) {
          event.preventDefault();
          state.query = '';
          state.activeTag = '';
          state.status = 'active';
          if (searchInput) {
            searchInput.value = '';
            searchInput.focus();
          }
          refreshFromState();
          return;
        }

        var openButton = target.closest('[data-memory-open]');
        if (openButton && root.contains(openButton)) {
          var openId = openButton.getAttribute('data-memory-open') || '';
          if (findEntry(openId) && detailDialog) {
            event.preventDefault();
            openMemoryDetail(openId);
          }
          return;
        }

        var editButton = target.closest('[data-memory-edit]');
        if (editButton && root.contains(editButton)) {
          var editId = editButton.getAttribute('data-memory-edit') || '';
          if (findEntry(editId) && formDialog) {
            event.preventDefault();
            openMemoryForm('edit', editId);
            openModal(formDialog);
          }
          return;
        }

        var tagLink = target.closest('[data-memory-tag-link]');
        if (tagLink && root.contains(tagLink)) {
          event.preventDefault();
          state.activeTag = tagLink.getAttribute('data-memory-tag-link') || '';
          refreshFromState();
          if (window.matchMedia && window.matchMedia('(max-width: 980px)').matches) {
            if (root.scrollIntoView) root.scrollIntoView({ behavior: 'smooth', block: 'start' });
          }
        }
      });

      root.addEventListener('submit', function (event) {
        var form = event.target;
        if (!form || !form.closest || !form.closest('[data-memory-archive-form]')) return;
        event.preventDefault();
        var id = form.getAttribute('data-memory-id') || '';
        var entry = findEntry(id);
        var action = form.getAttribute('action') || (entry ? entry.archiveUrl : '');
        if (!action) return;
        archiveEntry(id, action, function () {
          refreshMemory();
        });
      });

      syncAll();
    }
  }

  initMemory();
})();
