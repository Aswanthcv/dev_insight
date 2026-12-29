/* Digital Twin table row inspector (vanilla JS, no build step). */
(function () {
  'use strict';

  var root = document.querySelector('[data-twin]');
  var dataEl = document.getElementById('twin-data');
  if (!root || !dataEl) return;

  var payload = {};
  try {
    payload = JSON.parse(dataEl.textContent || '{}') || {};
  } catch (err) {
    payload = {};
  }
  var items = payload.items || [];
  var dialog = document.getElementById('twin-inspector');
  var eyebrowEl = dialog ? dialog.querySelector('[data-inspector-eyebrow]') : null;
  var titleEl = dialog ? dialog.querySelector('[data-inspector-title]') : null;
  var subEl = dialog ? dialog.querySelector('[data-inspector-sub]') : null;
  var bodyEl = dialog ? dialog.querySelector('[data-inspector-body]') : null;
  var linkEl = dialog ? dialog.querySelector('[data-inspector-link]') : null;
  var linkTextEl = dialog ? dialog.querySelector('[data-inspector-link-text]') : null;

  function el(tag, className, text) {
    var node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined && text !== null) node.textContent = String(text);
    return node;
  }

  function clearNode(node) {
    while (node.firstChild) node.removeChild(node.firstChild);
  }

  function badge(text, tone) {
    return el('span', 'ds-badge ds-badge--' + (tone || 'neutral'), text);
  }

  function appendFact(list, fact) {
    var row = el('div', 'pv-drawer-fact');
    row.appendChild(el('dt', '', fact.label));
    row.appendChild(el('dd', fact.mono ? 'pv-mono' : '', fact.value));
    list.appendChild(row);
  }

  function appendSection(stack, section) {
    var wrap = el('div', 'pv-drawer-section');
    wrap.appendChild(el('h3', 'pv-drawer-section__title', section.title));
    wrap.appendChild(
      el(section.code ? 'pre' : 'p', section.code ? 'pv-drawer-code' : 'pv-drawer-note', section.body)
    );
    stack.appendChild(wrap);
  }

  function resetLink() {
    if (!linkEl) return;
    linkEl.hidden = true;
    linkEl.setAttribute('href', '#');
  }

  function openDialog() {
    if (!dialog) return;
    if (dialog.open) return;
    if (typeof dialog.showModal === 'function') dialog.showModal();
    else dialog.setAttribute('open', 'open');
  }

  function openInspector(ref) {
    if (!dialog || !bodyEl) return;
    var index = parseInt(ref, 10);
    if (isNaN(index) || !items[index]) return;
    var item = items[index];

    if (eyebrowEl) eyebrowEl.textContent = item.eyebrow || 'Details';
    if (titleEl) titleEl.textContent = item.title || 'Row details';
    if (subEl) subEl.textContent = item.subtitle || '';

    clearNode(bodyEl);
    resetLink();

    var stack = el('div', 'pv-drawer-stack');
    if (item.badges && item.badges.length) {
      var badges = el('div', 'pv-drawer-badges');
      item.badges.forEach(function (entry) {
        badges.appendChild(badge(entry.text, entry.tone));
      });
      stack.appendChild(badges);
    }

    if (item.facts && item.facts.length) {
      var facts = el('dl', 'pv-drawer-facts');
      item.facts.forEach(function (fact) { appendFact(facts, fact); });
      stack.appendChild(facts);
    }

    (item.sections || []).forEach(function (section) {
      appendSection(stack, section);
    });

    if (item.link && linkEl) {
      linkEl.setAttribute('href', item.link.href);
      linkEl.hidden = false;
      if (linkTextEl) linkTextEl.textContent = item.link.label || 'Open in Explorer';
    }

    bodyEl.appendChild(stack);
    openDialog();
  }

  root.addEventListener('click', function (event) {
    var target = event.target;
    if (!target || !target.closest) return;
    var button = target.closest('[data-twin-inspect]');
    if (button) {
      openInspector(button.getAttribute('data-twin-inspect'));
      return;
    }
    if (target.closest('a[href], input, select, textarea')) return;
    var row = target.closest('tr[data-twin-row]');
    if (row) openInspector(row.getAttribute('data-twin-row'));
  });
})();
