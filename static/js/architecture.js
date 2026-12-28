/* Architecture diagram: layered SVG layout with pan/zoom and node inspection. */
(function () {
  'use strict';

  var frame = document.getElementById('arch-frame');
  var svg = document.getElementById('arch-canvas');
  if (!frame || !svg) return;

  var graphUrl = frame.getAttribute('data-graph-url');
  var nodeUrl = frame.getAttribute('data-node-url');
  var statusEl = document.getElementById('arch-status');
  var moduleList = document.getElementById('module-list');
  var detailEl = document.getElementById('node-detail');
  var searchEl = document.getElementById('arch-q');
  var resetBtn = document.getElementById('arch-reset');
  var filterForm = document.getElementById('arch-filter');

  var KIND_ORDER = ['package', 'external', 'route', 'file', 'symbol', 'unresolved'];
  var KIND_COLOR = {
    file: '#6b7280',
    symbol: '#7c3aed',
    package: '#2f5bd0',
    external: '#0e7490',
    route: '#0e7490',
    unresolved: '#b3261e'
  };

  var NS = 'http://www.w3.org/2000/svg';
  var COL_W = 190;
  var ROW_H = 24;
  var NODE_W = 152;
  var NODE_H = 20;
  var PAD = 40;

  var state = { tx: 0, ty: 0, k: 1, nodes: [], byId: {}, selected: null };

  function el(name, attrs) {
    var node = document.createElementNS(NS, name);
    for (var key in attrs) node.setAttribute(key, attrs[key]);
    return node;
  }

  function selectedTypes() {
    var hidden = document.getElementById('id_types');
    return hidden ? hidden.value : '';
  }

  function load() {
    var qs = '?limit=300';
    var types = selectedTypes();
    if (types) qs += '&types=' + encodeURIComponent(types);
    statusEl.textContent = 'Loading graph…';

    DI.api(graphUrl + qs).then(function (data) {
      render(data);
      buildModuleList(data.nodes || []);
    }).catch(function (err) {
      statusEl.textContent = err.message || 'Failed to load graph.';
    });
  }

  function render(data) {
    var nodes = data.nodes || [];
    var edges = data.edges || [];
    state.nodes = nodes;
    state.byId = {};
    nodes.forEach(function (n) { state.byId[n.id] = n; });

    svg.innerHTML = '';

    var defs = el('defs');
    var marker = el('marker', {
      id: 'arch-arrow', viewBox: '0 0 10 10', refX: '9', refY: '5',
      markerWidth: '5', markerHeight: '5', orient: 'auto-start-reverse'
    });
    marker.appendChild(el('path', { d: 'M 0 0 L 10 5 L 0 10 z', fill: '#b6bcc4' }));
    defs.appendChild(marker);
    var markerActive = el('marker', {
      id: 'arch-arrow-active', viewBox: '0 0 10 10', refX: '9', refY: '5',
      markerWidth: '5', markerHeight: '5', orient: 'auto-start-reverse'
    });
    markerActive.appendChild(el('path', { d: 'M 0 0 L 10 5 L 0 10 z', fill: '#2f5bd0' }));
    defs.appendChild(markerActive);
    svg.appendChild(defs);

    if (!nodes.length) {
      statusEl.textContent = 'No relationships for the selected filters.';
      moduleList.innerHTML = '<p class="small muted">No modules to show.</p>';
      var empty = el('text', { x: 24, y: 32, fill: '#8b929b' });
      empty.textContent = 'No graph data for these edge types.';
      svg.appendChild(empty);
      return;
    }

    // --- layered layout -------------------------------------------------
    var order = KIND_ORDER.slice();
    nodes.forEach(function (n) {
      if (order.indexOf(n.kind) === -1) order.push(n.kind);
    });
    var columns = {};
    order.forEach(function (k) { columns[k] = []; });
    nodes.forEach(function (n) { (columns[n.kind] || (columns[n.kind] = [])).push(n); });

    var colIndex = {};
    var maxRows = 0;
    var idx = 0;
    order.forEach(function (kind) {
      var col = columns[kind] || [];
      if (!col.length) return;
      colIndex[kind] = idx++;
      col.sort(function (a, b) { return a.label.localeCompare(b.label); });
      maxRows = Math.max(maxRows, col.length);
    });

    var width = PAD * 2 + idx * COL_W;
    var height = Math.max(420, PAD * 2 + maxRows * ROW_H);
    svg.setAttribute('viewBox', '0 0 ' + width + ' ' + height);
    svg.style.height = Math.min(height, 620) + 'px';

    var pos = {};
    order.forEach(function (kind) {
      var col = columns[kind] || [];
      var ci = colIndex[kind];
      if (ci === undefined) return;
      var x = PAD + ci * COL_W + COL_W / 2;
      col.forEach(function (n, i) {
        pos[n.id] = { x: x, y: PAD + i * ROW_H + ROW_H / 2, kind: kind };
      });
    });

    var root = el('g', { id: 'arch-root' });
    svg.appendChild(root);

    var edgeLayer = el('g', { fill: 'none' });
    root.appendChild(edgeLayer);

    var nodeLayer = el('g');
    root.appendChild(nodeLayer);

    edges.forEach(function (e) {
      var a = pos[e.source], b = pos[e.target];
      if (!a || !b) return;
      var x1 = a.x + NODE_W / 2, y1 = a.y;
      var x2 = b.x - NODE_W / 2, y2 = b.y;
      var dx = Math.max(40, Math.abs(x2 - x1) / 2);
      var d;
      if (x2 >= x1) {
        d = 'M ' + x1 + ' ' + y1 + ' C ' + (x1 + dx) + ' ' + y1 + ', ' +
            (x2 - dx) + ' ' + y2 + ', ' + x2 + ' ' + y2;
      } else {
        // backwards edge: route below the nodes
        var lift = 26;
        d = 'M ' + x1 + ' ' + y1 +
            ' C ' + (x1 + 60) + ' ' + (y1 + lift) + ', ' +
            (x2 - 60) + ' ' + (y2 + lift) + ', ' + x2 + ' ' + y2;
      }
      var path = el('path', {
        d: d,
        class: 'arch-edge' + (e.verification !== 'verified' ? ' is-dashed' : ''),
        'stroke-width': e.type === 'CALLS' || e.type === 'INHERITS' ? 1.8 : 1.2,
        'marker-end': 'url(#arch-arrow)'
      });
      path.dataset.source = e.source;
      path.dataset.target = e.target;
      path.dataset.type = e.type;
      edgeLayer.appendChild(path);
    });

    nodes.forEach(function (n) {
      var p = pos[n.id];
      if (!p) return;
      var g = el('g', { class: 'arch-node', tabindex: '0' });
      g.dataset.id = n.id;
      g.appendChild(el('rect', {
        x: p.x - NODE_W / 2, y: p.y - NODE_H / 2,
        width: NODE_W, height: NODE_H, rx: 4,
        stroke: KIND_COLOR[n.kind] || '#cbd0d6'
      }));
      var label = el('text', { x: p.x - NODE_W / 2 + 7, y: p.y + 3.5 });
      label.textContent = truncate(n.label, 20);
      g.appendChild(label);
      g.addEventListener('click', function () { select(n.id); });
      g.addEventListener('keydown', function (ev) {
        if (ev.key === 'Enter' || ev.key === ' ') { ev.preventDefault(); select(n.id); }
      });
      nodeLayer.appendChild(g);
    });

    statusEl.textContent = nodes.length + ' nodes · ' + edges.length + ' edges' +
      (data.truncated ? ' (capped)' : '');
    applyTransform();
    if (searchEl && searchEl.value) highlight(searchEl.value);
  }

  function truncate(text, n) {
    return text.length > n ? text.slice(0, n - 1) + '…' : text;
  }

  // --- pan / zoom -------------------------------------------------------
  function applyTransform() {
    var root = document.getElementById('arch-root');
    if (root) {
      root.setAttribute('transform',
        'translate(' + state.tx + ',' + state.ty + ') scale(' + state.k + ')');
    }
  }

  function svgPoint(evt) {
    var rect = svg.getBoundingClientRect();
    var vb = svg.viewBox.baseVal;
    var sx = vb.width / rect.width;
    var sy = vb.height / rect.height;
    return { x: (evt.clientX - rect.left) * sx, y: (evt.clientY - rect.top) * sy };
  }

  var dragging = false, last = null;
  svg.addEventListener('mousedown', function (e) {
    if (e.target.closest('.arch-node')) return;
    dragging = true; last = svgPoint(e); svg.classList.add('is-panning');
  });
  window.addEventListener('mousemove', function (e) {
    if (!dragging) return;
    var p = svgPoint(e);
    state.tx += p.x - last.x;
    state.ty += p.y - last.y;
    last = p;
    applyTransform();
  });
  window.addEventListener('mouseup', function () {
    dragging = false; svg.classList.remove('is-panning');
  });
  svg.addEventListener('wheel', function (e) {
    e.preventDefault();
    var p = svgPoint(e);
    var factor = e.deltaY < 0 ? 1.12 : 0.89;
    var next = Math.min(4, Math.max(0.3, state.k * factor));
    var ratio = next / state.k;
    state.tx = p.x - (p.x - state.tx) * ratio;
    state.ty = p.y - (p.y - state.ty) * ratio;
    state.k = next;
    applyTransform();
  }, { passive: false });

  if (resetBtn) {
    resetBtn.addEventListener('click', function () {
      state.tx = 0; state.ty = 0; state.k = 1; applyTransform();
      if (searchEl) { searchEl.value = ''; highlight(''); }
    });
  }

  // --- search highlight -------------------------------------------------
  function highlight(term) {
    term = (term || '').trim().toLowerCase();
    Array.prototype.forEach.call(svg.querySelectorAll('.arch-node'), function (g) {
      var n = state.byId[g.dataset.id];
      var match = !term || (n && (
        n.label.toLowerCase().indexOf(term) !== -1 ||
        (n.path || '').toLowerCase().indexOf(term) !== -1
      ));
      g.style.opacity = match ? '1' : '0.18';
    });
    Array.prototype.forEach.call(svg.querySelectorAll('.arch-edge'), function (p) {
      if (!term) { p.style.opacity = '1'; return; }
      var s = state.byId[p.dataset.source], t = state.byId[p.dataset.target];
      var hit = (s && s.label.toLowerCase().indexOf(term) !== -1) ||
                (t && t.label.toLowerCase().indexOf(term) !== -1);
      p.style.opacity = hit ? '1' : '0.12';
    });
  }
  if (searchEl) searchEl.addEventListener('input', function () { highlight(searchEl.value); });

  // --- node detail ------------------------------------------------------
  function select(id) {
    state.selected = id;
    Array.prototype.forEach.call(svg.querySelectorAll('.arch-node'), function (g) {
      g.classList.toggle('is-selected', g.dataset.id === id);
    });
    Array.prototype.forEach.call(svg.querySelectorAll('.arch-edge'), function (p) {
      var on = p.dataset.source === id || p.dataset.target === id;
      p.setAttribute('stroke', on ? '#2f5bd0' : '#b6bcc4');
      p.setAttribute('marker-end', on ? 'url(#arch-arrow-active)' : 'url(#arch-arrow)');
      p.style.opacity = on ? '1' : '0.35';
    });

    detailEl.innerHTML = '<p class="small muted"><span class="spinner"></span> Loading…</p>';
    DI.api(nodeUrl + '?key=' + encodeURIComponent(id)).then(showDetail).catch(function (err) {
      detailEl.innerHTML = '<p class="small muted"></p>';
      detailEl.firstChild.textContent = err.message || 'Node not found.';
    });
  }

  function esc(text) {
    var d = document.createElement('div');
    d.textContent = text == null ? '' : String(text);
    return d.innerHTML;
  }

  function showDetail(d) {
    var html = '<div class="detail-list">';
    html += '<div><div class="detail-item__k">Label</div>' +
            '<div class="detail-item__v">' + esc(d.label) + '</div></div>';
    html += '<div><div class="detail-item__k">Kind</div>' +
            '<div class="detail-item__v"><span class="badge badge--plain">' + esc(d.kind) + '</span></div></div>';
    if (d.path) {
      html += '<div><div class="detail-item__k">Path</div>' +
              '<div class="detail-item__v mono small">' + esc(d.path) + '</div></div>';
    }
    if (d.symbol) {
      html += '<div><div class="detail-item__k">Symbol</div>' +
              '<div class="detail-item__v mono small">' + esc(d.symbol.qualified_name) +
              '<br><span class="muted">L' + d.symbol.start_line + '–' + d.symbol.end_line +
              ' · ' + esc(d.symbol.file) + '</span></div></div>';
      if (d.symbol.signature) {
        html += '<div><div class="detail-item__k">Signature</div>' +
                '<div class="detail-item__v mono small">' + esc(d.symbol.signature) + '</div></div>';
      }
    }
    if (d.file) {
      html += '<div><div class="detail-item__k">File</div>' +
              '<div class="detail-item__v mono small">' + esc(d.file.path) + ' · ' +
              d.file.line_count + ' lines</div></div>';
    }

    html += relationBlock('Depends on', d.outgoing || []);
    html += relationBlock('Depended on by', d.incoming || []);

    if (d.file) {
      html += '<div class="btn-row"><a class="btn btn--sm" href="/projects/' +
        encodeURIComponent(DI.projectId()) + '/explorer/?file=' +
        encodeURIComponent(d.file.path) + '">Open in Explorer</a></div>';
    }
    html += '</div>';
    detailEl.innerHTML = html;
  }

  function relationBlock(title, rows) {
    if (!rows.length) {
      return '<div><div class="detail-item__k">' + title + '</div>' +
             '<div class="detail-item__v small muted">none recorded</div></div>';
    }
    var html = '<div><div class="detail-item__k">' + title + ' (' + rows.length + ')</div>' +
               '<div class="stack stack--sm" style="margin-top:6px">';
    rows.slice(0, 12).forEach(function (r) {
      var label = r.target || r.source;
      var key = r.target_key || r.source_key;
      var badge = r.verification === 'verified'
        ? '<span class="badge badge--ok">verified</span>'
        : (r.verification === 'inferred'
          ? '<span class="badge badge--warn">inferred</span>'
          : '<span class="badge badge--danger">unresolved</span>');
      html += '<div class="ref-row" data-key="' + esc(key) + '" style="cursor:pointer">' +
        '<div class="row" style="gap:6px"><span class="badge badge--plain">' + esc(r.type) + '</span>' + badge + '</div>' +
        '<div class="mono small" style="margin-top:3px">' + esc(label) + '</div>';
      if (r.evidence && r.evidence.length) {
        html += '<div class="ref-row__path">' +
          r.evidence.slice(0, 2).map(function (ev) {
            return esc(ev.file) + ':' + esc(ev.line);
          }).join(' · ') + '</div>';
      }
      html += '</div>';
    });
    if (rows.length > 12) {
      html += '<div class="small muted">and ' + (rows.length - 12) + ' more…</div>';
    }
    html += '</div></div>';
    return html;
  }

  detailEl.addEventListener('click', function (e) {
    var row = e.target.closest('.ref-row[data-key]');
    if (row) select(row.getAttribute('data-key'));
  });

  // --- module list ------------------------------------------------------
  function buildModuleList(nodes) {
    var groups = {};
    nodes.forEach(function (n) {
      if (n.kind !== 'file' && n.kind !== 'package') return;
      var path = n.path || n.label;
      var top = path.split('/')[0] || path;
      groups[top] = (groups[top] || 0) + 1;
    });
    var keys = Object.keys(groups).sort(function (a, b) { return groups[b] - groups[a]; });
    if (!keys.length) {
      moduleList.innerHTML = '<p class="small muted">No top-level modules in this graph subset.</p>';
      return;
    }
    moduleList.innerHTML = '';
    keys.slice(0, 30).forEach(function (key) {
      var btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'module-item';
      var name = document.createElement('span');
      name.className = 'truncate';
      name.textContent = key;
      var count = document.createElement('span');
      count.className = 'module-item__count';
      count.textContent = groups[key];
      btn.appendChild(name);
      btn.appendChild(count);
      btn.addEventListener('click', function () {
        if (searchEl) { searchEl.value = key; highlight(key); }
      });
      moduleList.appendChild(btn);
    });
  }

  // --- edge type filter -------------------------------------------------
  if (filterForm) {
    filterForm.addEventListener('submit', function () {
      var checked = Array.prototype.map.call(
        filterForm.querySelectorAll('.edge-type:checked'),
        function (c) { return c.value; }
      );
      document.getElementById('id_types').value = checked.join(',');
    });
  }

  load();
})();
