/* Shared explanation panel renderer for Documentation and Explorer.
   Builds the same full-width structure from the code-understanding API payload
   so both pages keep summary, readable explanation, sources and limitations
   consistent. No build step; uses DI.projectId() for Explorer deep links. */
(function () {
  'use strict';

  function node(tag, className, text) {
    var el = document.createElement(tag);
    if (className) el.className = className;
    if (text != null) el.textContent = text;
    return el;
  }

  function citationPath(citation) {
    return citation.file_path || citation.file || '';
  }

  function citationLabel(citation, index) {
    if (window.DICitations && window.DICitations.label) {
      return window.DICitations.label(citation, index);
    }
    var path = citationPath(citation) || (citation.memory_entry_id ? 'memory' : 'source');
    var line = citation.start_line ? ':' + citation.start_line : '';
    if (citation.symbol) return citation.symbol + ' · ' + path + line;
    return path + line;
  }

  function citationHref(citation, projectId) {
    var href = '';
    if (window.DICitations && window.DICitations.url) {
      href = window.DICitations.url(projectId, citation) || '';
    } else if (citation.memory_entry_id) {
      href = '/projects/' + projectId + '/memory/' + citation.memory_entry_id + '/';
    } else {
      var path = citationPath(citation);
      if (path) {
        href = '/projects/' + projectId + '/explorer/?file=' + encodeURIComponent(path);
        if (citation.start_line) {
          href += '&line=' + encodeURIComponent(citation.start_line);
        }
      }
    }
    if (href && citation.start_line && !citation.memory_entry_id && href.indexOf('#') === -1) {
      href += '#L' + encodeURIComponent(citation.start_line);
    }
    return href;
  }

  function sourceMeta(citation) {
    var path = citationPath(citation);
    var start = citation.start_line ? String(citation.start_line) : '';
    var end = citation.end_line && citation.end_line !== citation.start_line
      ? String(citation.end_line)
      : '';
    if (path && start) return path + ':' + start + (end ? '–' + end : '');
    if (path) return path;
    if (citation.symbol) return citation.symbol;
    if (citation.chunk_id) return 'chunk ' + String(citation.chunk_id).slice(0, 8);
    return 'Source reference';
  }

  function panelHead(box, data, options) {
    box.textContent = '';
    box.hidden = false;

    var head = node('div', 'pv-explain-panel__head');
    var heading = node('div', 'pv-explain-panel__heading');
    heading.appendChild(node('span', 'pv-explain-panel__eyebrow', options.eyebrow || 'Code understanding'));
    heading.appendChild(node('h3', 'pv-explain-panel__title', options.title || 'Explanation'));
    head.appendChild(heading);

    var actions = node('div', 'pv-explain-panel__actions');
    if (data) {
      var ok = data.status === 'ok';
      actions.appendChild(node(
        'span',
        'ds-badge ' + (ok ? 'ds-badge--ok' : 'ds-badge--neutral'),
        ok ? 'Grounded' : 'Limited evidence'
      ));
    }
    var close = node('button', 'ds-btn ds-btn--ghost ds-btn--icon ds-btn--sm pv-explain-panel__close');
    close.type = 'button';
    close.setAttribute('aria-label', 'Close explanation');
    close.setAttribute('title', 'Close explanation');
    close.innerHTML = '<svg class="ds-icon" aria-hidden="true" focusable="false" viewBox="0 0 24 24"><path d="M6 6l12 12M18 6L6 18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg>';
    close.addEventListener('click', function () {
      box.hidden = true;
      if (options.onClose) options.onClose();
    });
    actions.appendChild(close);
    head.appendChild(actions);
    box.appendChild(head);
  }

  function renderLoading(box, message, options) {
    if (!box) return;
    options = options || {};
    panelHead(box, null, options);
    var body = node('div', 'pv-explain-panel__body');
    var callout = node('div', 'ds-callout ds-callout--info pv-explain-loading');
    callout.setAttribute('role', 'status');
    var spinner = node('span', 'ds-spinner ds-spinner--sm ds-spinner--brand');
    spinner.setAttribute('aria-hidden', 'true');
    callout.appendChild(spinner);
    callout.appendChild(node('p', '', message || 'Retrieving evidence and composing an explanation…'));
    body.appendChild(callout);
    box.appendChild(body);
  }

  function renderError(box, message, options) {
    if (!box) return;
    options = options || {};
    panelHead(box, null, options);
    var body = node('div', 'pv-explain-panel__body');
    var callout = node('div', 'ds-callout ds-callout--danger pv-explain-error');
    callout.setAttribute('role', 'alert');
    callout.appendChild(node('p', '', message || 'Explanation failed.'));
    body.appendChild(callout);
    box.appendChild(body);
  }

  function render(box, data, options) {
    if (!box) return;
    data = data || {};
    options = options || {};
    var projectId = options.projectId || DI.projectId();
    panelHead(box, data, options);

    var body = node('div', 'pv-explain-panel__body');
    var summary = node(
      'div',
      'pv-explain-summary ' + (data.status === 'ok' ? 'is-ok' : 'is-warn')
    );
    summary.appendChild(node(
      'span',
      'pv-explain-summary__label',
      data.status === 'ok' ? 'Summary' : 'Limited evidence'
    ));
    summary.appendChild(node('p', 'pv-explain-summary__text', data.summary || 'Explanation ready'));
    if (data.deterministic) {
      summary.appendChild(node(
        'p',
        'pv-explain-summary__note',
        'Produced by deterministic analysis — no LLM involved.'
      ));
    }
    body.appendChild(summary);

    var markdown = node('div', 'markdown pv-explain-markdown');
    if (data.explanation_html) {
      markdown.innerHTML = data.explanation_html;
    } else {
      markdown.textContent = data.explanation || '';
    }
    if (markdown.childNodes.length || markdown.textContent) body.appendChild(markdown);

    if (data.citations && data.citations.length) {
      var sources = node('section', 'pv-explain-sources');
      sources.setAttribute('aria-label', 'Explanation sources');
      var sourceHead = node('div', 'pv-explain-sources__head');
      sourceHead.appendChild(node('h4', 'pv-explain-sources__title', 'Sources'));
      sourceHead.appendChild(node(
        'span',
        'ds-badge ds-badge--outline',
        String(data.citations.length)
      ));
      sources.appendChild(sourceHead);

      var list = node('ol', 'pv-explain-sources__list');
      data.citations.forEach(function (citation, index) {
        var item = node('li', 'pv-explain-sources__item');
        var href = citationHref(citation, projectId);
        var link = node(href ? 'a' : 'span', 'pv-explain-source');
        if (href) {
          link.href = href;
          link.addEventListener('click', function (event) {
            if (options.onCitationClick && options.onCitationClick(citation, event)) {
              event.preventDefault();
            }
          });
        }
        var number = node('span', 'pv-explain-source__index', String(index + 1));
        number.setAttribute('aria-hidden', 'true');
        link.appendChild(number);
        var text = node('span', 'pv-explain-source__text');
        text.appendChild(node('span', 'pv-explain-source__path mono', sourceMeta(citation)));
        if (citation.symbol) {
          text.appendChild(node('span', 'pv-explain-source__symbol', citation.symbol));
        }
        link.appendChild(text);
        item.appendChild(link);
        list.appendChild(item);
      });
      sources.appendChild(list);
      body.appendChild(sources);
    }

    if (data.limitations && data.limitations.length) {
      var limits = node('div', 'ds-callout ds-callout--warn pv-explain-limits');
      limits.setAttribute('role', 'note');
      var limitTitle = node('div', 'ds-callout__title', 'Limitations');
      limits.appendChild(limitTitle);
      var limitBody = node('div', 'pv-explain-limits__list');
      data.limitations.forEach(function (item) {
        limitBody.appendChild(node('p', '', item));
      });
      limits.appendChild(limitBody);
      body.appendChild(limits);
    }

    box.appendChild(body);
  }

  DI.explain = {
    loading: renderLoading,
    error: renderError,
    render: render
  };
})();
