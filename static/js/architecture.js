/* Architecture diagram: layered SVG layout with pan/zoom, fit, search,
   mobile node cards, edge filtering and an inline node inspector. */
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
  var zoomInBtn = document.getElementById('arch-zoom-in');
  var zoomOutBtn = document.getElementById('arch-zoom-out');
  var fitBtn = document.getElementById('arch-fit');
  var filterForm = document.getElementById('arch-filter');
  var cardsEl = document.getElementById('arch-cards');
  var cardsEmpty = document.getElementById('arch-cards-empty');
  var svgTitle = document.getElementById('arch-svg-title');
  var svgDesc = document.getElementById('arch-svg-desc');

  var NS = 'http://www.w3.org/2000/svg';
  var COL_W = 158;
  var ROW_H = 24;
  var NODE_W = 138;
  var NODE_H = 20;
  var PAD = 28;
  var ROWS_PER_COL = 12;

  var KIND_ORDER = ['package', 'external', 'route', 'file', 'symbol', 'unresolved'];
  var KIND_LABEL = {
    file: 'File',
    symbol: 'Symbol',
    package: 'Package',
    external: 'External package',
    route: 'Route',
    unresolved: 'Unresolved reference'
  };
  var EDGE_LABEL = {
    CONTAINS: 'Contains',
    IMPORTS: 'Imports',
    CALLS: 'Calls',
    INHERITS: 'Inherits',
    DEPENDS_ON: 'Depends on',
    DEFINES_ROUTE: 'Defines route',
    REFERENCES: 'References'
  };
  var VERIFICATION_COLOR = {
    verified: '#8a94a6',
    inferred: '#b57a1d',
    unresolved: '#b3261e'
  };

  var state = {
    k: 1,
    nodes: [],
    edges: [],
    byId: {},
    selected: null,
    term: '',
    truncated: false,
    width: 0,
    height: 0,
    userZoomed: false
  };

  function el(name, attrs) {
    var node = document.createElementNS(NS, name);
    for (var key in attrs) node.setAttribute(key, attrs[key]);
    return node;
  }

  function htmlEl(tag, className, text) {
    var node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined && text !== null) node.textContent = String(text);
    return node;
  }

  function clearNode(node) {
    while (node.firstChild) node.removeChild(node.firstChild);
  }

  function selectedTypes() {
    var hidden = document.getElementById('id_types');
    return hidden ? hidden.value : '';
  }

  function load() {
    var qs = '?limit=300';
    var types = selectedTypes();
    if (types) qs += '&types=' + encodeURIComponent(types);
    if (statusEl) statusEl.textContent = 'Loading graph…';

    DI.api(graphUrl + qs).then(function (data) {
      render(data);
      buildModuleList(data.nodes || []);
    }).catch(function (err) {
      if (statusEl) statusEl.textContent = err.message || 'Failed to load graph.';
    });
  }

  function truncate(text, n) {
    text = text || '';
    return text.length > n ? text.slice(0, n - 1) + '…' : text;
  }

  function kindLabel(kind) {
    return KIND_LABEL[kind] || kind || 'Node';
  }

  function edgeTypeLabel(type) {
    return EDGE_LABEL[type] || type || '';
  }

  function verificationTone(verification) {
    if (verification === 'verified') return 'ok';
    if (verification === 'inferred') return 'warn';
    return 'danger';
  }

  function render(data) {
    var nodes = data.nodes || [];
    var edges = data.edges || [];
    state.nodes = nodes;
    state.edges = edges;
    state.truncated = !!data.truncated;
    state.byId = {};
    state.selected = null;
    nodes.forEach(function (n) { state.byId[n.id] = n; });

    svg.innerHTML = '';
    // Keep the accessible <title>/<desc> in sync with each render.
    svgTitle = el('title', { id: 'arch-svg-title' });
    svgDesc = el('desc', { id: 'arch-svg-desc' });
    svg.appendChild(svgTitle);
    svg.appendChild(svgDesc);

    var defs = el('defs');
    ['verified', 'inferred', 'unresolved'].forEach(function (verification) {
      var marker = el('marker', {
        id: 'arch-arrow-' + verification, viewBox: '0 0 10 10', refX: '9', refY: '5',
        markerWidth: '5', markerHeight: '5', orient: 'auto-start-reverse'
      });
      marker.appendChild(el('path', { d: 'M 0 0 L 10 5 L 0 10 z', fill: VERIFICATION_COLOR[verification] }));
      defs.appendChild(marker);
    });
    var activeMarker = el('marker', {
      id: 'arch-arrow-active', viewBox: '0 0 10 10', refX: '9', refY: '5',
      markerWidth: '5', markerHeight: '5', orient: 'auto-start-reverse'
    });
    activeMarker.appendChild(el('path', { d: 'M 0 0 L 10 5 L 0 10 z', fill: '#2f5bd0' }));
    defs.appendChild(activeMarker);
    svg.appendChild(defs);

    if (!nodes.length) {
      if (statusEl) statusEl.textContent = 'No relationships for the selected filters.';
      if (moduleList) moduleList.innerHTML = '<p class="pv-muted pv-small">No modules to show.</p>';
      if (cardsEl) clearNode(cardsEl);
      if (cardsEmpty) cardsEmpty.hidden = false;
      setSvgText('Architecture map', 'No graph data for the selected edge types.');
      var empty = el('text', { x: 24, y: 32, fill: '#8b929b' });
      empty.textContent = 'No graph data for these edge types.';
      svg.appendChild(empty);
      svg.setAttribute('viewBox', '0 0 600 140');
      svg.style.width = '100%';
      svg.style.height = '140px';
      state.width = 0;
      state.height = 0;
      state.userZoomed = false;
      return;
    }

    // --- layered layout -------------------------------------------------
    // Group nodes by kind and split large groups into even sub-columns so
    // the initial fit stays readable instead of one very tall column.
    var order = KIND_ORDER.slice();
    nodes.forEach(function (n) {
      if (order.indexOf(n.kind) === -1) order.push(n.kind);
    });
    var groups = {};
    order.forEach(function (k) { groups[k] = []; });
    nodes.forEach(function (n) { (groups[n.kind] || (groups[n.kind] = [])).push(n); });

    function byLabel(a, b) { return (a.label || '').localeCompare(b.label || ''); }
    var gridCols = [];
    var minor = [];
    var majorKinds = ['file', 'symbol'];
    var minorKinds = ['package', 'external', 'route', 'unresolved'];

    function addMajor(kind) {
      var list = (groups[kind] || []).slice().sort(byLabel);
      if (!list.length) return;
      var parts = Math.ceil(list.length / ROWS_PER_COL);
      var perCol = Math.ceil(list.length / parts);
      for (var i = 0; i < list.length; i += perCol) {
        gridCols.push({ kind: kind, nodes: list.slice(i, i + perCol) });
      }
    }
    majorKinds.forEach(addMajor);
    order.forEach(function (kind) {
      if (majorKinds.indexOf(kind) !== -1) return;
      var list = (groups[kind] || []).slice().sort(byLabel);
      list.forEach(function (n) { minor.push(n); });
    });
    minor.sort(function (a, b) {
      var ka = minorKinds.indexOf(a.kind);
      var kb = minorKinds.indexOf(b.kind);
      if (ka !== kb) return ka - kb;
      return byLabel(a, b);
    });
    if (minor.length) {
      var minorParts = Math.ceil(minor.length / ROWS_PER_COL);
      var minorPerCol = Math.ceil(minor.length / minorParts);
      for (var m = 0; m < minor.length; m += minorPerCol) {
        gridCols.push({ kind: 'minor', nodes: minor.slice(m, m + minorPerCol) });
      }
    }
    if (!gridCols.length) gridCols.push({ kind: 'node', nodes: nodes.slice() });

    var maxRows = 0;
    gridCols.forEach(function (col) {
      maxRows = Math.max(maxRows, col.nodes.length);
    });

    var width = PAD * 2 + gridCols.length * COL_W;
    var height = Math.max(260, PAD * 2 + maxRows * ROW_H);
    state.width = width;
    state.height = height;
    svg.setAttribute('viewBox', '0 0 ' + width + ' ' + height);

    var pos = {};
    gridCols.forEach(function (col, ci) {
      var x = PAD + ci * COL_W + COL_W / 2;
      col.nodes.forEach(function (n, i) {
        pos[n.id] = { x: x, y: PAD + i * ROW_H + ROW_H / 2, kind: n.kind };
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
      var dx = Math.max(36, Math.abs(x2 - x1) / 2);
      var d;
      if (Math.abs(a.x - b.x) < 1) {
        // Same-column links arc through the gutter on the right.
        var gutter = Math.max(10, Math.min(18, (COL_W - NODE_W) / 2));
        var ex = a.x + NODE_W / 2;
        var tx = b.x + NODE_W / 2 + 2;
        d = 'M ' + ex + ' ' + y1 +
            ' C ' + (ex + gutter) + ' ' + (y1 + (y2 - y1) * 0.2) + ', ' +
            (tx + gutter) + ' ' + (y2 - (y2 - y1) * 0.2) + ', ' +
            tx + ' ' + y2;
      } else if (x2 >= x1) {
        d = 'M ' + x1 + ' ' + y1 + ' C ' + (x1 + dx) + ' ' + y1 + ', ' +
            (x2 - dx) + ' ' + y2 + ', ' + x2 + ' ' + y2;
      } else {
        var lift = 26;
        d = 'M ' + x1 + ' ' + y1 +
            ' C ' + (x1 + 48) + ' ' + (y1 + lift) + ', ' +
            (x2 - 48) + ' ' + (y2 + lift) + ', ' + x2 + ' ' + y2;
      }
      var marker = 'url(#arch-arrow-' + (e.verification || 'verified') + ')';
      var path = el('path', {
        d: d,
        class: 'arch-edge arch-edge--' + (e.verification || 'verified') +
          (e.verification !== 'verified' ? ' is-dashed' : ''),
        'stroke-width': e.type === 'CALLS' || e.type === 'INHERITS' ? 1.8 : 1.2,
        'marker-end': marker
      });
      path.dataset.source = e.source;
      path.dataset.target = e.target;
      path.dataset.type = e.type;
      path.dataset.marker = marker;
      edgeLayer.appendChild(path);
    });

    nodes.forEach(function (n) {
      var p = pos[n.id];
      if (!p) return;
      var g = el('g', {
        class: 'arch-node arch-node--' + n.kind,
        tabindex: '0',
        role: 'button',
        'aria-label': kindLabel(n.kind) + ': ' + n.label
      });
      g.dataset.id = n.id;
      g.appendChild(el('rect', {
        x: p.x - NODE_W / 2, y: p.y - NODE_H / 2,
        width: NODE_W, height: NODE_H, rx: 4,
        stroke: COLOR_FOR_KIND(n.kind)
      }));
      var label = el('text', { x: p.x - NODE_W / 2 + 7, y: p.y + 3.5 });
      label.textContent = truncate(n.label, 19);
      g.appendChild(label);
      var title = el('title');
      title.textContent = kindLabel(n.kind) + ': ' + n.label +
        (n.path && n.path !== n.label ? ' · ' + n.path : '');
      g.appendChild(title);
      g.addEventListener('click', function () { select(n.id); });
      g.addEventListener('keydown', function (ev) {
        if (ev.key === 'Enter' || ev.key === ' ') {
          ev.preventDefault();
          select(n.id);
        }
      });
      nodeLayer.appendChild(g);
    });

    buildCards(nodes, edges, width, height);
    state.term = '';
    fitView();
    updateStatusAndCards();
  }

  function COLOR_FOR_KIND(kind) {
    var colors = {
      file: '#6b7280',
      symbol: '#7c3aed',
      package: '#2f5bd0',
      external: '#0e7490',
      route: '#0e7490',
      unresolved: '#b3261e'
    };
    return colors[kind] || '#cbd0d6';
  }

  function setSvgText(title, desc) {
    if (svgTitle && title) svgTitle.textContent = title;
    if (svgDesc && desc) svgDesc.textContent = desc;
  }

  // --- pan / zoom -------------------------------------------------------
  // The SVG is sized to graph units × zoom inside a scrollable frame, so
  // zooming keeps native scrolling and crisp, unscaled strokes/text.
  function applyTransform() {
    if (!state.width || !state.height) return;
    svg.style.width = Math.round(state.width * state.k) + 'px';
    svg.style.height = Math.round(state.height * state.k) + 'px';
  }

  function fitView() {
    state.userZoomed = false;
    if (!state.width || !state.height) {
      state.k = 1;
      return;
    }
    var availW = Math.max(120, frame.clientWidth - 16);
    var availH = Math.max(120, frame.clientHeight - 16);
    var scale = Math.min(1, availW / state.width, availH / state.height);
    if (!isFinite(scale) || scale <= 0) scale = 1;
    state.k = Math.max(0.25, scale);
    applyTransform();
    frame.scrollLeft = 0;
    frame.scrollTop = 0;
  }

  function zoomBy(factor) {
    if (!state.width || !state.height || !frame.clientWidth) return;
    var next = Math.min(3.5, Math.max(0.25, state.k * factor));
    if (Math.abs(next - state.k) < 0.001) return;
    var ratio = next / state.k;
    var centerX = frame.scrollLeft + frame.clientWidth / 2;
    var centerY = frame.scrollTop + frame.clientHeight / 2;
    state.k = next;
    state.userZoomed = true;
    applyTransform();
    frame.scrollLeft = Math.max(0, centerX * ratio - frame.clientWidth / 2);
    frame.scrollTop = Math.max(0, centerY * ratio - frame.clientHeight / 2);
  }

  var dragging = false;
  var dragStartX = 0;
  var dragStartY = 0;
  var dragScrollLeft = 0;
  var dragScrollTop = 0;
  svg.addEventListener('mousedown', function (e) {
    if (e.button !== 0) return;
    if (e.target.closest && e.target.closest('.arch-node')) return;
    dragging = true;
    dragStartX = e.clientX;
    dragStartY = e.clientY;
    dragScrollLeft = frame.scrollLeft;
    dragScrollTop = frame.scrollTop;
    svg.classList.add('is-panning');
    e.preventDefault();
  });
  window.addEventListener('mousemove', function (e) {
    if (!dragging) return;
    frame.scrollLeft = dragScrollLeft - (e.clientX - dragStartX);
    frame.scrollTop = dragScrollTop - (e.clientY - dragStartY);
  });
  window.addEventListener('mouseup', function () {
    if (!dragging) return;
    dragging = false;
    svg.classList.remove('is-panning');
  });
  svg.addEventListener('wheel', function (e) {
    if (!(e.ctrlKey || e.metaKey)) return;
    e.preventDefault();
    zoomBy(e.deltaY < 0 ? 1.12 : 0.89);
  }, { passive: false });
  svg.addEventListener('dragstart', function (e) { e.preventDefault(); });

  window.addEventListener('resize', function () {
    if (!state.width || !state.height || state.userZoomed) return;
    fitView();
  });

  if (zoomInBtn) zoomInBtn.addEventListener('click', function () { zoomBy(1.2); });
  if (zoomOutBtn) zoomOutBtn.addEventListener('click', function () { zoomBy(1 / 1.2); });
  if (fitBtn) fitBtn.addEventListener('click', fitView);

  if (resetBtn) {
    resetBtn.addEventListener('click', function () {
      if (searchEl) searchEl.value = '';
      state.term = '';
      state.selected = null;
      setSelectedStyles(null);
      applySearch('');
      fitView();
      updateStatusAndCards();
      if (detailEl) {
        clearNode(detailEl);
        detailEl.appendChild(htmlEl('p', 'pv-muted pv-small',
          'Select a node in the diagram to inspect its incoming and outgoing relationships with evidence.'));
      }
    });
  }

  // --- search + status --------------------------------------------------
  function nodeMatches(node, term) {
    if (!term) return true;
    return (node.label || '').toLowerCase().indexOf(term) !== -1 ||
      (node.path || '').toLowerCase().indexOf(term) !== -1 ||
      kindLabel(node.kind).toLowerCase().indexOf(term) !== -1;
  }

  function applySearch(term) {
    state.term = (term || '').trim().toLowerCase();
    var query = state.term;
    var matches = {};
    state.nodes.forEach(function (n) { matches[n.id] = nodeMatches(n, query); });

    Array.prototype.forEach.call(svg.querySelectorAll('.arch-node'), function (g) {
      var match = !!matches[g.dataset.id];
      g.classList.toggle('is-match', !!query && match);
      g.classList.toggle('is-dimmed', !!query && !match);
      g.classList.toggle('is-selected', g.dataset.id === state.selected);
    });

    Array.prototype.forEach.call(svg.querySelectorAll('.arch-edge'), function (p) {
      var endpointsMatch = !query || !!matches[p.dataset.source] || !!matches[p.dataset.target];
      var incident = !!state.selected &&
        (p.dataset.source === state.selected || p.dataset.target === state.selected);
      p.classList.toggle('is-highlight', incident && endpointsMatch);
      p.classList.toggle('is-dimmed', (!!query && !endpointsMatch) || (!!state.selected && !incident));
      p.setAttribute('marker-end',
        (incident && endpointsMatch) ? 'url(#arch-arrow-active)' : p.dataset.marker);
    });

    if (cardsEl) {
      Array.prototype.forEach.call(cardsEl.querySelectorAll('.pv-arch-card'), function (card) {
        var id = card.getAttribute('data-node-id');
        var match = !!matches[id];
        card.hidden = !!query && !match;
        card.classList.toggle('is-match', !!query && match);
        card.classList.toggle('is-selected', id === state.selected);
      });
    }
    updateStatusAndCards();
  }

  function updateStatusAndCards() {
    var query = state.term;
    var matchedNodes = 0;
    var matches = {};
    state.nodes.forEach(function (n) {
      var hit = nodeMatches(n, query);
      matches[n.id] = hit;
      if (hit) matchedNodes += 1;
    });
    var shownEdges = 0;
    state.edges.forEach(function (e) {
      if (!query || matches[e.source] || matches[e.target]) shownEdges += 1;
    });
    if (statusEl) {
      var nodePart = query
        ? matchedNodes + ' of ' + state.nodes.length + ' nodes'
        : state.nodes.length + (state.nodes.length === 1 ? ' node' : ' nodes');
      statusEl.textContent = nodePart + ' · ' + shownEdges +
        (shownEdges === 1 ? ' edge' : ' edges') + (state.truncated ? ' (capped)' : '');
    }
    if (cardsEmpty) {
      var visibleCards = 0;
      if (cardsEl) {
        Array.prototype.forEach.call(cardsEl.querySelectorAll('.pv-arch-card'), function (card) {
          if (!card.hidden) visibleCards += 1;
        });
      }
      cardsEmpty.hidden = visibleCards !== 0 || !state.nodes.length;
    }
    setSvgText(
      'Architecture map',
      (query ? matchedNodes + ' of ' : '') + state.nodes.length + ' nodes and ' +
        shownEdges + ' relationships' +
        (state.truncated ? ' (capped)' : '') +
        '. Use the node list and relationship table for an accessible text view.'
    );
  }

  if (searchEl) {
    searchEl.addEventListener('input', function () { applySearch(searchEl.value); });
  }

  // --- mobile node cards ------------------------------------------------
  function buildCards(nodes, edges, width, height) {
    if (!cardsEl) return;
    clearNode(cardsEl);
    var degree = {};
    edges.forEach(function (e) {
      degree[e.source] = (degree[e.source] || 0) + 1;
      degree[e.target] = (degree[e.target] || 0) + 1;
    });
    nodes.slice().sort(function (a, b) {
      return (a.label || '').localeCompare(b.label || '');
    }).forEach(function (n) {
      var card = document.createElement('button');
      card.type = 'button';
      card.className = 'pv-arch-card';
      card.setAttribute('data-node-id', n.id);

      var top = htmlEl('span', 'pv-arch-card__top');
      top.appendChild(htmlEl('span', 'pv-legend-dot pv-legend-dot--' + n.kind, ''));
      top.appendChild(htmlEl('span', 'pv-arch-card__kind', kindLabel(n.kind)));
      var count = degree[n.id] || 0;
      top.appendChild(htmlEl('span', 'pv-arch-card__degree',
        count + (count === 1 ? ' connection' : ' connections')));
      card.appendChild(top);
      card.appendChild(htmlEl('span', 'pv-arch-card__label', n.label));
      if (n.path && n.path !== n.label) {
        card.appendChild(htmlEl('span', 'pv-arch-card__sub', n.path));
      }
      var summary = truncate(n.path && n.path !== n.label ? n.path : '', 120);
      if (summary) card.appendChild(htmlEl('span', 'pv-arch-card__summary', summary));

      card.addEventListener('click', function () { select(n.id); });
      cardsEl.appendChild(card);
    });
    if (cardsEmpty) cardsEmpty.hidden = true;
  }

  // --- node detail ------------------------------------------------------
  function setSelectedStyles(id) {
    Array.prototype.forEach.call(svg.querySelectorAll('.arch-node'), function (g) {
      g.classList.toggle('is-selected', g.dataset.id === id);
    });
  }

  function select(id) {
    if (!state.byId[id]) return;
    state.selected = id;
    setSelectedStyles(id);
    applySearch(state.term);

    if (!detailEl) return;
    clearNode(detailEl);
    var loading = htmlEl('p', 'pv-muted pv-small');
    loading.appendChild(htmlEl('span', 'spinner'));
    loading.appendChild(document.createTextNode(' Loading…'));
    detailEl.appendChild(loading);

    DI.api(nodeUrl + '?key=' + encodeURIComponent(id)).then(showDetail).catch(function (err) {
      clearNode(detailEl);
      detailEl.appendChild(htmlEl('p', 'pv-muted pv-small', err.message || 'Node not found.'));
    });
  }

  function appendBadge(parent, text, tone) {
    parent.appendChild(htmlEl('span', 'ds-badge ds-badge--' + (tone || 'outline'), text));
  }

  function factRow(list, label, value, mono) {
    var row = document.createElement('div');
    row.appendChild(htmlEl('div', 'detail-item__k', label));
    row.appendChild(htmlEl('div', 'detail-item__v' + (mono ? ' pv-mono pv-small' : ''), value));
    list.appendChild(row);
  }

  function relationBlock(title, rows) {
    var block = document.createElement('div');
    block.appendChild(htmlEl('div', 'detail-item__k',
      title + (rows.length ? ' (' + rows.length + ')' : '')));
    if (!rows.length) {
      block.appendChild(htmlEl('div', 'detail-item__v pv-small pv-muted', 'none recorded'));
      return block;
    }
    var list = htmlEl('div', 'pv-ref-list');
    rows.slice(0, 12).forEach(function (r) {
      var label = r.target || r.source || '';
      var key = r.target_key || r.source_key || '';
      var btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'ref-row pv-node-relation';
      btn.setAttribute('data-key', key);
      var badges = htmlEl('div', 'row');
      badges.style.cssText = 'display:flex;flex-wrap:wrap;gap:5px;align-items:center';
      appendBadge(badges, edgeTypeLabel(r.type), 'outline');
      appendBadge(badges, r.verification || 'verified', verificationTone(r.verification));
      btn.appendChild(badges);
      btn.appendChild(htmlEl('div', 'pv-mono pv-small', label));
      if (r.evidence && r.evidence.length) {
        btn.appendChild(htmlEl('div', 'ref-row__path',
          r.evidence.slice(0, 2).map(function (ev) {
            return (ev.file || '') + ':' + (ev.line || '');
          }).join(' · ')));
      }
      list.appendChild(btn);
    });
    block.appendChild(list);
    if (rows.length > 12) {
      block.appendChild(htmlEl('div', 'pv-muted pv-small', 'and ' + (rows.length - 12) + ' more…'));
    }
    return block;
  }

  function showDetail(d) {
    if (!detailEl) return;
    clearNode(detailEl);
    var list = htmlEl('div', 'detail-list');

    factRow(list, 'Label', d.label, false);
    var kindRow = document.createElement('div');
    kindRow.appendChild(htmlEl('div', 'detail-item__k', 'Kind'));
    var kindVal = htmlEl('div', 'detail-item__v');
    appendBadge(kindVal, kindLabel(d.kind), d.kind === 'unresolved' ? 'danger' : 'outline');
    kindRow.appendChild(kindVal);
    list.appendChild(kindRow);

    if (d.symbol) {
      factRow(list, 'Qualified name', d.symbol.qualified_name, true);
      factRow(list, 'Lines', 'L' + d.symbol.start_line + '–' + d.symbol.end_line +
        ' · ' + d.symbol.file, true);
      if (d.symbol.signature) factRow(list, 'Signature', d.symbol.signature, true);
      if (d.symbol.docstring) factRow(list, 'Docstring', d.symbol.docstring, false);
    } else if (d.path) {
      factRow(list, 'Path', d.path, true);
    }
    if (d.file) {
      factRow(list, 'File', d.file.path + ' · ' + d.file.line_count + ' lines' +
        (d.file.language ? ' · ' + d.file.language : ''), true);
    }

    list.appendChild(relationBlock('Depends on', d.outgoing || []));
    list.appendChild(relationBlock('Depended on by', d.incoming || []));

    var filePath = d.file ? d.file.path : (d.symbol ? d.symbol.file : '');
    if (filePath) {
      var link = document.createElement('a');
      link.className = 'ds-btn ds-btn--secondary ds-btn--sm';
      var href = '/projects/' + encodeURIComponent(DI.projectId()) +
        '/explorer/?file=' + encodeURIComponent(filePath);
      var line = d.symbol ? d.symbol.start_line : 0;
      if (line) href += '&line=' + encodeURIComponent(line);
      link.setAttribute('href', href);
      link.textContent = 'Open in Explorer';
      list.appendChild(link);
    }

    detailEl.appendChild(list);
  }

  if (detailEl) {
    detailEl.addEventListener('click', function (e) {
      var row = e.target.closest ? e.target.closest('.pv-node-relation[data-key]') : null;
      if (row) select(row.getAttribute('data-key'));
    });
  }

  // --- module list ------------------------------------------------------
  function buildModuleList(nodes) {
    if (!moduleList) return;
    var groups = {};
    nodes.forEach(function (n) {
      if (n.kind !== 'file' && n.kind !== 'package') return;
      var path = n.path || n.label;
      var top = path.split('/')[0] || path;
      groups[top] = (groups[top] || 0) + 1;
    });
    var keys = Object.keys(groups).sort(function (a, b) { return groups[b] - groups[a]; });
    if (!keys.length) {
      moduleList.innerHTML = '<p class="pv-muted pv-small">No top-level modules in this graph subset.</p>';
      return;
    }
    clearNode(moduleList);
    keys.slice(0, 30).forEach(function (key) {
      var btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'module-item';
      var name = htmlEl('span', 'truncate', key);
      var count = htmlEl('span', 'module-item__count', groups[key]);
      btn.appendChild(name);
      btn.appendChild(count);
      btn.addEventListener('click', function () {
        if (searchEl) {
          searchEl.value = key;
          searchEl.focus();
        }
        applySearch(key);
      });
      moduleList.appendChild(btn);
    });
  }

  // --- edge type filter -------------------------------------------------
  if (filterForm) {
    filterForm.addEventListener('submit', function (event) {
      var checked = Array.prototype.map.call(
        filterForm.querySelectorAll('.edge-type:checked'),
        function (c) { return c.value; }
      );
      if (!checked.length) {
        event.preventDefault();
        DI.toast('Select at least one edge type to show.', 'warn');
        return;
      }
      document.getElementById('id_types').value = checked.join(',');
    });
  }

  load();
})();
