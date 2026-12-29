/* Change Impact: compose form, saved-report tabs and inline report switching.
   Validation runs on the client for quick feedback; the real CSRF POST still
   creates the report through the change_impact agent. */
(function () {
  'use strict';

  function initImpact() {
    var root = DI.qs('[data-impact-root]');
    if (!root) return;

    var form = DI.qs('[data-impact-form]', root);
    if (!form) return;

    var dataEl = document.getElementById('impact-data');
    var data = {
      reports: [],
      samples: [],
      defaultKind: 'file',
      defaultReportId: null
    };
    if (dataEl) {
      try {
        data = JSON.parse(dataEl.textContent || '{}') || data;
      } catch (err) {
        /* keep empty defaults when the payload is malformed */
      }
    }
    if (!data.reports) data.reports = [];
    if (!data.samples) data.samples = [];

    var kindInput = DI.qs('#id_target_kind', form);
    var kindButtons = DI.qsa('[data-impact-kind]', root);
    var targetInput = DI.qs('[data-impact-target]', root);
    var changeInput = DI.qs('[data-impact-change]', root);
    var depthSelect = DI.qs('[data-impact-depth]', root);
    var statusEl = DI.qs('[data-impact-status]', root);
    var tabs = DI.qsa('[data-impact-report-tab]', root);
    var panels = DI.qsa('[data-impact-report-panel]', root);
    var samples = DI.qsa('[data-impact-sample]', root);
    var activeKind = data.defaultKind === 'symbol' ? 'symbol' : 'file';

    function kindCopy(kind) {
      if (kind === 'symbol') {
        return {
          placeholder: 'e.g. billing.tax.apply_tax',
          hint: 'Enter a qualified symbol name, e.g. billing.tax.apply_tax. Choose File above to target a whole file instead.'
        };
      }
      return {
        placeholder: 'e.g. billing/tax.py',
        hint: 'File path, e.g. billing/tax.py. Pick Symbol above to target one function or class.'
      };
    }

    function setImpactStatus(text, tone) {
      if (!statusEl) return;
      statusEl.textContent = text || '';
      statusEl.className = 'pv-impact-status' + (
        text ? ' pv-impact-status--' + (tone || 'info') : ''
      );
    }

    function setKind(kind) {
      activeKind = kind === 'symbol' ? 'symbol' : 'file';
      if (kindInput) kindInput.value = activeKind;
      kindButtons.forEach(function (button) {
        var active = button.getAttribute('data-impact-kind') === activeKind;
        button.classList.toggle('is-active', active);
        button.setAttribute('aria-pressed', active ? 'true' : 'false');
      });
      if (targetInput) {
        var copy = kindCopy(activeKind);
        targetInput.setAttribute(
          'list',
          activeKind === 'symbol' ? 'impact-symbol-options' : 'impact-file-options'
        );
        targetInput.setAttribute('placeholder', copy.placeholder);
      }
      var hint = DI.qs('[data-impact-target-hint]', root);
      if (hint) hint.textContent = kindCopy(activeKind).hint;
    }

    function setDepth(depth) {
      if (!depthSelect || depth === undefined || depth === null || depth === '') return;
      var wanted = String(depth);
      var found = false;
      DI.qsa('option', depthSelect).forEach(function (option) {
        if (option.value === wanted) found = true;
      });
      if (found) depthSelect.value = wanted;
    }

    function fillImpactForm(kind, value, change, depth) {
      setKind(kind);
      if (targetInput) targetInput.value = value || '';
      if (changeInput) changeInput.value = change || '';
      setDepth(depth);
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
      if (window.history && window.history.replaceState) {
        try {
          var params = new URLSearchParams(window.location.search);
          params.set('report', id);
          window.history.replaceState(
            null,
            '',
            window.location.pathname + '?' + params.toString()
          );
        } catch (err) {
          /* history can be unavailable in embedded views */
        }
      }
      if (options.fillForm) {
        fillImpactForm(
          report.target.kind,
          report.target.key,
          report.proposed_change,
          report.depth
        );
      }
      if (options.scroll) {
        var panel = DI.qs('[data-impact-report-panel="' + id + '"]', root);
        if (panel && panel.scrollIntoView) {
          panel.scrollIntoView({ behavior: 'smooth', block: 'start' });
        }
      }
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
        setImpactStatus(
          'Loaded “' + title + '” into the form. Press Check impact to run its analysis.',
          'info'
        );
        if (window.matchMedia && window.matchMedia('(max-width: 980px)').matches) {
          if (form && form.scrollIntoView) {
            form.scrollIntoView({ behavior: 'smooth', block: 'start' });
          }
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

    form.addEventListener('submit', function (event) {
      if (form.getAttribute('data-submitting') === 'true') {
        event.preventDefault();
        return;
      }
      var value = targetInput ? targetInput.value.trim() : '';
      var change = changeInput ? changeInput.value.trim() : '';
      if (!value) {
        event.preventDefault();
        setImpactStatus(
          activeKind === 'symbol'
            ? 'Enter a symbol name such as billing.tax.apply_tax.'
            : 'Enter a file path such as billing/tax.py.',
          'danger'
        );
        if (targetInput) targetInput.focus();
        return;
      }
      if (change.length < 10) {
        event.preventDefault();
        setImpactStatus(
          'Describe the proposed change in at least 10 characters so the report can explain the risk.',
          'danger'
        );
        if (changeInput) changeInput.focus();
        return;
      }
      form.setAttribute('data-submitting', 'true');
      var runButton = DI.qs('[data-impact-run]', form);
      if (runButton) runButton.setAttribute('aria-busy', 'true');
      setImpactStatus('Running impact analysis through the repository graph…', 'info');
    });

    var initialReport = null;
    data.reports.forEach(function (report) {
      if (report.id === data.defaultReportId) initialReport = report;
    });
    if (!initialReport && data.reports.length) initialReport = data.reports[0];
    if (initialReport) {
      fillImpactForm(
        initialReport.target.kind,
        initialReport.target.key,
        initialReport.proposed_change,
        initialReport.depth
      );
    } else {
      setKind(activeKind);
    }
    setImpactStatus('', '');
  }

  initImpact();
})();
