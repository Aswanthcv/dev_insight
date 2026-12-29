/* Explorer: lazy file tree with client-side filtering. */
(function () {
  'use strict';

  var treeEl = document.getElementById('file-tree');
  if (!treeEl) return;

  var treeUrl = treeEl.getAttribute('data-tree-url');
  var snapshot = treeEl.getAttribute('data-snapshot');
  var filterInput = document.getElementById('tree-filter');
  var countEl = document.getElementById('tree-count');
  var selectedPath = new URLSearchParams(window.location.search).get('file') || '';
  var fileCount = 0;

  function api(path) {
    var url = treeUrl + '?path=' + encodeURIComponent(path || '');
    if (snapshot) url += '&snapshot=' + encodeURIComponent(snapshot);
    return DI.api(url);
  }

  function fileIcon(kind) {
    if (kind === 'source') return 'S';
    if (kind === 'document') return 'D';
    if (kind === 'config') return 'C';
    return '·';
  }

  function renderNode(child, ul) {
    var li = document.createElement('li');
    var btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'tree__item ' + (child.type === 'dir' ? 'is-dir' : 'is-file');
    btn.setAttribute('data-path', child.path);
    btn.setAttribute('data-name', child.name.toLowerCase());

    if (child.type === 'dir') {
      btn.innerHTML = '<span class="tree__twisty">▸</span>' +
        '<span class="tree__icon">▸</span>' +
        '<span class="tree__name"></span>' +
        '<span class="tree__meta">' + (child.child_count || 0) + '</span>';
    } else {
      btn.innerHTML = '<span class="tree__twisty"></span>' +
        '<span class="tree__icon">' + fileIcon(child.kind) + '</span>' +
        '<span class="tree__name"></span>' +
        '<span class="tree__meta">' + (child.line_count || '') + '</span>';
      fileCount += 1;
    }
    btn.querySelector('.tree__name').textContent = child.name;
    btn.title = child.path;
    if (child.type === 'file') updateCount();

    if (child.type === 'file') {
      btn.classList.toggle('is-selected', child.path === selectedPath);
      btn.addEventListener('click', function () {
        var params = new URLSearchParams(window.location.search);
        params.set('file', child.path);
        params.delete('line');
        window.location.search = params.toString();
      });
    } else {
      var sub = document.createElement('ul');
      sub.hidden = true;
      li.appendChild(btn);
      li.appendChild(sub);

      btn.addEventListener('click', function () {
        var open = !sub.hidden;
        if (open) {
          sub.hidden = true;
          btn.querySelector('.tree__twisty').textContent = '▸';
          return;
        }
        sub.hidden = false;
        btn.querySelector('.tree__twisty').textContent = '▾';
        if (!sub.dataset.loaded) {
          sub.dataset.loaded = '1';
          sub.innerHTML = '<li class="small muted" style="padding:2px 6px">Loading…</li>';
          api(child.path).then(function (data) {
            sub.innerHTML = '';
            (data.children || []).forEach(function (c) { renderNode(c, sub); });
            applyFilter();
          }).catch(function () {
            sub.innerHTML = '<li class="small muted" style="padding:2px 6px">Failed to load.</li>';
          });
        }
      });
    }

    li.appendChild(btn);
    if (child.type === 'dir') li.appendChild(sub);
    ul.appendChild(li);
    return li;
  }

  function build(children, ul) {
    ul.innerHTML = '';
    children.forEach(function (c) { renderNode(c, ul); });
    updateCount();
  }

  function updateCount() {
    if (countEl) countEl.textContent = fileCount + ' files';
  }

  function applyFilter() {
    var term = (filterInput && filterInput.value || '').trim().toLowerCase();
    var items = treeEl.querySelectorAll('li');
    items.forEach(function (li) {
      var btn = li.querySelector(':scope > .tree__item');
      if (!btn) return;
      var name = btn.getAttribute('data-name') || '';
      var match = !term || name.indexOf(term) !== -1 || (btn.title || '').toLowerCase().indexOf(term) !== -1;
      // Show the node itself when it matches, or when a descendant matches.
      var descendantMatch = false;
      if (term && !match) {
        descendantMatch = Array.prototype.some.call(
          li.querySelectorAll('.tree__item'),
          function (d) { return (d.getAttribute('data-name') || '').indexOf(term) !== -1; }
        );
      }
      var visible = match || descendantMatch || !term;
      li.style.display = visible ? '' : 'none';
      if (term && (match || descendantMatch) && li.querySelector('ul')) {
        var sub = li.querySelector(':scope > ul');
        if (sub) {
          sub.hidden = false;
          var twisty = btn.querySelector('.tree__twisty');
          if (twisty) twisty.textContent = '▾';
        }
      }
    });
  }

  if (filterInput) filterInput.addEventListener('input', applyFilter);

  treeEl.innerHTML = '<li class="small muted" style="padding:2px 6px">Loading…</li>';
  api('').then(function (data) {
    build(data.children || [], treeEl);
    // Expand the folder containing the selected file.
    if (selectedPath) expandTo(selectedPath);
  }).catch(function (err) {
    treeEl.innerHTML = '';
    var li = document.createElement('li');
    li.className = 'small muted';
    li.textContent = err.message || 'Failed to load the file tree.';
    treeEl.appendChild(li);
  });

  function expandTo(path) {
    var parts = path.split('/');
    parts.pop();
    var acc = '';
    var li = null;
    for (var i = 0; i < parts.length; i++) {
      acc = acc ? acc + '/' + parts[i] : parts[i];
      li = treeEl.querySelector('.tree__item[data-path="' + cssEscape(acc) + '"]');
      if (!li) break;
      var ul = li.parentNode.querySelector(':scope > ul');
      if (ul && ul.hidden) li.click();
    }
    var target = treeEl.querySelector('.tree__item[data-path="' + cssEscape(path) + '"]');
    if (target) target.scrollIntoView({ block: 'center' });
  }

  function cssEscape(value) {
    return String(value).split('\\').join('\\\\').split('"').join('\\"');
  }

  /* ---- explain this file (POST to the code-understanding agent) ---- */
  var explainBtn = document.getElementById('explain-btn');
  var explainBox = document.getElementById('explain-result');
  if (explainBtn && explainBox) {
    explainBtn.addEventListener('click', function () {
      if (explainBtn.disabled) return;
      explainBtn.disabled = true;
      explainBox.hidden = false;
      explainBox.innerHTML = '<div class="callout callout--info small">' +
        '<span class="spinner"></span> Retrieving evidence and composing an explanation…</div>';

      DI.api(explainBtn.getAttribute('data-url'), {
        method: 'POST',
        json: true,
        body: {
          kind: explainBtn.getAttribute('data-kind'),
          target: explainBtn.getAttribute('data-target')
        }
      }).then(function (data) {
        var html = '<div class="callout ' +
          (data.status === 'ok' ? 'callout--ok' : 'callout--warn') + ' small">' +
          '<div class="callout__title">' + escapeHtml(data.summary || 'Explanation ready') + '</div>' +
          (data.deterministic ? '<div class="small muted">Produced by deterministic analysis — no LLM involved.</div>' : '') +
          '</div>';
        html += '<div class="markdown small" style="margin-top:8px">' +
          (data.explanation_html || escapeHtml(data.explanation || '')) + '</div>';
        if (data.citations && data.citations.length) {
          html += '<div class="panel-title" style="margin-top:12px">Citations</div><div class="source-list">';
          data.citations.forEach(function (c, i) {
            var path = c.file_path || c.file || '';
            var href = '/projects/' + encodeURIComponent(DI.projectId()) +
              '/explorer/?file=' + encodeURIComponent(path) +
              '&line=' + encodeURIComponent(c.start_line || 1);
            html += '<a class="source-item" style="text-decoration:none;color:inherit" href="' +
              href + '">[' + (i + 1) + '] ' + escapeHtml(path) + ':' +
              escapeHtml(String(c.start_line || '')) +
              (c.end_line && c.end_line !== c.start_line ? '–' + escapeHtml(String(c.end_line)) : '') + '</a>';
          });
          html += '</div>';
        }
        if (data.limitations && data.limitations.length) {
          html += '<div class="callout callout--warn small" style="margin-top:8px">' +
            data.limitations.map(escapeHtml).join('<br>') + '</div>';
        }
        explainBox.innerHTML = html;
      }).catch(function (err) {
        explainBox.innerHTML = '<div class="callout callout--danger small">' +
          escapeHtml(err.message || 'Explanation failed.') + '</div>';
      }).then(function () {
        explainBtn.disabled = false;
      });
    });
  }

  function escapeHtml(text) {
    var d = document.createElement('div');
    d.textContent = text == null ? '' : String(text);
    return d.innerHTML;
  }

  /* ---- mobile pane switcher, copy path, symbol line jump ---- */
  var explorerRoot = document.querySelector('[data-live-explorer]');
  var paneButtons = Array.prototype.slice.call(
    document.querySelectorAll('[data-explorer-pane]')
  );

  function setPane(pane) {
    if (!explorerRoot) return;
    explorerRoot.setAttribute('data-mobile-pane', pane);
    paneButtons.forEach(function (btn) {
      btn.setAttribute(
        'aria-pressed',
        btn.getAttribute('data-explorer-pane') === pane ? 'true' : 'false'
      );
    });
  }

  paneButtons.forEach(function (btn) {
    btn.addEventListener('click', function () {
      setPane(btn.getAttribute('data-explorer-pane'));
    });
  });

  var copyBtn = document.getElementById('copy-path-btn');
  if (copyBtn) {
    copyBtn.addEventListener('click', function () {
      var text = copyBtn.getAttribute('data-copy-path') || '';
      if (!text) return;
      function copied() {
        DI.toast('File path copied to clipboard.', 'ok');
      }
      function failed() {
        DI.toast('Could not copy automatically. Select the path and copy it manually.', 'danger');
      }
      function legacyCopy() {
        var area = document.createElement('textarea');
        area.value = text;
        area.setAttribute('readonly', '');
        area.style.position = 'fixed';
        area.style.top = '-1000px';
        area.style.opacity = '0';
        document.body.appendChild(area);
        area.select();
        var ok = false;
        try {
          ok = document.execCommand('copy');
        } catch (err) {
          ok = false;
        }
        document.body.removeChild(area);
        if (ok) copied();
        else failed();
      }
      if (navigator.clipboard && navigator.clipboard.writeText && window.isSecureContext) {
        navigator.clipboard.writeText(text).then(copied, legacyCopy);
      } else {
        legacyCopy();
      }
    });
  }

  var codeView = document.getElementById('code-view');
  var positionEl = document.getElementById('code-position');
  var symbolLinks = Array.prototype.slice.call(
    document.querySelectorAll('[data-symbol-link]')
  );

  function scrollLineIntoView(target) {
    if (!codeView || !target) return;
    var boxRect = codeView.getBoundingClientRect();
    var lineRect = target.getBoundingClientRect();
    var top = codeView.scrollTop + (lineRect.top - boxRect.top) -
      (codeView.clientHeight / 2) + (lineRect.height / 2);
    codeView.scrollTop = top < 0 ? 0 : top;
  }

  function jumpToRange(start, end, sourceLink) {
    if (!codeView) return;
    var lines = Array.prototype.slice.call(
      codeView.querySelectorAll('.pv-code-line')
    );
    var target = null;
    lines.forEach(function (lineEl) {
      var number = parseInt(lineEl.getAttribute('data-line'), 10);
      var inRange = number >= start && number <= end;
      lineEl.classList.remove('is-flash');
      lineEl.classList.toggle('is-target', inRange);
      if (inRange && number === start) target = lineEl;
      if (!target && inRange) target = lineEl;
    });
    if (target) {
      // Restart the highlight animation for the new range.
      void codeView.offsetWidth;
      lines.forEach(function (lineEl) {
        if (lineEl.classList.contains('is-target')) lineEl.classList.add('is-flash');
      });
      scrollLineIntoView(target);
    }
    if (positionEl) {
      positionEl.textContent = start === end
        ? 'line ' + start
        : 'lines ' + start + '–' + end;
    }
    symbolLinks.forEach(function (link) {
      var active = link === sourceLink;
      link.classList.toggle('is-active', active);
      if (active) link.setAttribute('aria-current', 'true');
      else link.removeAttribute('aria-current');
    });
  }

  symbolLinks.forEach(function (link) {
    link.addEventListener('click', function (event) {
      if (!codeView) return;
      var start = parseInt(link.getAttribute('data-start'), 10);
      var end = parseInt(link.getAttribute('data-end'), 10) || start;
      if (isNaN(start)) return;
      event.preventDefault();
      jumpToRange(start, end, link);
      if (window.matchMedia && window.matchMedia('(max-width: 760px)').matches) {
        setPane('code');
        var pane = codeView.closest('.pv-live-pane');
        if (pane && pane.scrollIntoView) pane.scrollIntoView({ block: 'start' });
      }
      var path = codeView.getAttribute('data-file-path');
      if (path && window.history && history.replaceState) {
        try {
          var params = new URLSearchParams(window.location.search);
          params.set('file', path);
          params.set('line', String(start));
          history.replaceState(
            null, '', window.location.pathname + '?' + params.toString() + '#L' + start
          );
        } catch (err) {
          /* history can be unavailable in embedded views */
        }
      }
    });
  });

  if (codeView) {
    var initialTarget = codeView.querySelector('.pv-code-line.is-target');
    if (initialTarget) scrollLineIntoView(initialTarget);
  }
})();
