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

  /* ---- inline markers inside a rendered markdown container ---- */
  function decorate(container, citations) {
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
      if (!pattern.test(node.nodeValue)) { pattern.lastIndex = 0; return; }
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
          var href = explorerUrl(currentProject(), citations[n - 1]);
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

  function currentProject() {
    var host = document.getElementById('citation-map');
    if (host && host.dataset.project) return host.dataset.project;
    var match = window.location.pathname.match(/\/projects\/([0-9a-f-]{36})\//);
    return match ? match[1] : '';
  }

  /* ---- citation map list ---- */
  function renderMap(host, citations) {
    if (!host) return;
    host.innerHTML = '';
    if (!citations.length) {
      var empty = document.createElement('p');
      empty.className = 'small muted';
      empty.textContent = 'This document carries no citations.';
      host.appendChild(empty);
      return;
    }
    citations.forEach(function (item, i) {
      var row = document.createElement('div');
      row.className = 'citation-map__row';

      var idx = document.createElement('span');
      idx.className = 'citation-map__idx';
      idx.textContent = String(i + 1);

      var body = document.createElement('div');
      body.className = 'grow';

      var href = explorerUrl(currentProject(), item);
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
    var body = document.getElementById('doc-body');
    var map = document.getElementById('citation-map');
    var citations = parseCitations(body ? body.getAttribute('data-citations') : null);
    decorate(body, citations);
    renderMap(map, citations);
  });
})();
