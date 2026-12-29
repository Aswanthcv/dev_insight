/* Citation rendering: turns inline markers into numbered chips and builds
   a citation map. Every citation resolves to a real Explorer deep link. */
(function () {
  'use strict';

  function parseCitations(raw) {
    if (!raw) return [];
    try {
      var value = JSON.parse(raw);
      return Array.isArray(value) ? value : [];
    } catch (e) {
      return [];
    }
  }

  function explorerUrl(projectId, item) {
    if (item.memory_entry_id) {
      return '/projects/' + projectId + '/memory/' + item.memory_entry_id + '/';
    }
    var path = item.file_path || item.file || '';
    if (!path) return null;
    var url = '/projects/' + projectId + '/explorer/?file=' + encodeURIComponent(path);
    if (item.start_line) url += '&line=' + encodeURIComponent(item.start_line);
    return url;
  }

  function labelFor(item, index) {
    var path = item.file_path || item.file || (item.memory_entry_id ? 'memory' : 'source');
    var line = item.start_line ? ':' + item.start_line : '';
    if (item.symbol) return item.symbol + ' · ' + path + line;
    return path + line;
  }

  window.DICitations = {
    parse: parseCitations,
    url: explorerUrl,
    label: labelFor
  };

  function currentProject() {
    var host = document.getElementById('citation-map');
    if (host && host.dataset.project) return host.dataset.project;
    var match = window.location.pathname.match(/\/projects\/([0-9a-f-]{36})\//);
    return match ? match[1] : '';
  }

  /* ---- inline markers inside a rendered markdown container ---- */
  function decorate(container, citations, projectId) {
    if (!container) return;
    var index = {};
    citations.forEach(function (item, i) {
      var key = item.chunk_id || (item.file_path + ':' + item.start_line + ':' + item.end_line);
      index[key] = i + 1;
    });

    var pattern = /\[(chunk|ref|cite):([^\]]+)\]/g;
    var walker = document.createTreeWalker(container, NodeFilter.SHOW_TEXT, null);
    var nodes = [];
    while (walker.nextNode()) nodes.push(walker.currentNode);

    nodes.forEach(function (node) {
      pattern.lastIndex = 0;
      if (!pattern.test(node.nodeValue)) return;
      pattern.lastIndex = 0;
      var frag = document.createDocumentFragment();
      var last = 0;
      var match;
      while ((match = pattern.exec(node.nodeValue)) !== null) {
        if (match.index > last) {
          frag.appendChild(document.createTextNode(node.nodeValue.slice(last, match.index)));
        }
        var id = match[2];
        var chip = document.createElement('a');
        var n = index[id];
        chip.className = 'citation' + (n ? '' : ' is-invalid');
        chip.textContent = n ? String(n) : '?';
        chip.title = n
          ? labelFor(citations[n - 1], n)
          : 'Citation could not be validated against this snapshot';
        if (n) {
          var project = projectId || currentProject();
          var href = explorerUrl(project, citations[n - 1]);
          if (href) { chip.setAttribute('href', href); chip.setAttribute('target', '_blank'); }
        } else {
          chip.setAttribute('role', 'img');
        }
        frag.appendChild(chip);
        last = match.index + match[0].length;
      }
      if (last < node.nodeValue.length) {
        frag.appendChild(document.createTextNode(node.nodeValue.slice(last)));
      }
      if (node.parentNode) node.parentNode.replaceChild(frag, node);
    });
  }

  /* ---- citation map list ---- */
  function renderMap(host, citations, projectId) {
    if (!host) return;
    host.innerHTML = '';
    if (!citations.length) {
      var empty = document.createElement('p');
      empty.className = 'small muted';
      empty.textContent = 'This document carries no citations.';
      host.appendChild(empty);
      return;
    }
    var project = projectId || currentProject();
    citations.forEach(function (item, i) {
      var row = document.createElement('div');
      row.className = 'citation-map__row';

      var idx = document.createElement('span');
      idx.className = 'citation-map__idx';
      idx.textContent = String(i + 1);

      var body = document.createElement('div');
      body.className = 'grow';

      var href = explorerUrl(project, item);
      var link = document.createElement(href ? 'a' : 'span');
      link.className = 'mono small';
      link.textContent = labelFor(item, i);
      if (href) { link.href = href; link.target = '_blank'; }
      body.appendChild(link);

      if (item.symbol) {
        var sym = document.createElement('div');
        sym.className = 'citation-map__path';
        sym.textContent = item.symbol;
        body.appendChild(sym);
      } else if (item.chunk_id) {
        var cid = document.createElement('div');
        cid.className = 'citation-map__path';
        cid.textContent = 'chunk ' + String(item.chunk_id).slice(0, 8);
        body.appendChild(cid);
      }

      row.appendChild(idx);
      row.appendChild(body);
      host.appendChild(row);
    });
  }

  document.addEventListener('DOMContentLoaded', function () {
    var docBodies = document.querySelectorAll('[data-doc-body]');
    if (docBodies.length) {
      Array.prototype.forEach.call(docBodies, function (body) {
        var citations = parseCitations(body.getAttribute('data-citations'));
        decorate(body, citations, body.getAttribute('data-project'));
      });
      var maps = document.querySelectorAll('[data-citation-map]');
      Array.prototype.forEach.call(maps, function (map) {
        var panel = map.closest ? map.closest('[data-doc-panel]') : null;
        var body = panel ? panel.querySelector('[data-doc-body]') : null;
        var citations = parseCitations(body ? body.getAttribute('data-citations') : null);
        renderMap(map, citations, map.getAttribute('data-project'));
      });
      return;
    }

    var legacyBody = document.getElementById('doc-body');
    var legacyMap = document.getElementById('citation-map');
    var legacyCitations = parseCitations(
      legacyBody ? legacyBody.getAttribute('data-citations') : null
    );
    decorate(legacyBody, legacyCitations);
    renderMap(legacyMap, legacyCitations);
  });
})();
