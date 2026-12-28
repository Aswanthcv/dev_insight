/* Ingestion job progress polling. Reads #job-bar[data-status-url]. */
(function () {
  'use strict';

  var bar = document.getElementById('job-bar');
  if (!bar) return;

  var url = bar.getAttribute('data-status-url');
  var initial = bar.getAttribute('data-job-status');
  if (!url) return;

  var label = document.getElementById('job-label');
  var message = document.getElementById('job-message');
  var pct = document.getElementById('job-pct');
  var track = document.getElementById('job-progress');
  var fill = document.getElementById('job-progress-bar');
  var dot = document.getElementById('job-dot');
  var errorBox = document.getElementById('job-error');
  var errorText = document.getElementById('job-error-text');

  var stageOrder = Array.prototype.map.call(
    document.querySelectorAll('#job-steps .job-step'),
    function (el) { return el.getAttribute('data-stage'); }
  );

  function paint(data) {
    if (label) label.textContent = data.stage_label || data.stage;
    if (message) message.textContent = data.message || '';
    if (pct) pct.textContent = (data.progress || 0) + '%';
    if (fill) fill.style.width = (data.progress || 0) + '%';
    if (track) track.setAttribute('aria-valuenow', String(data.progress || 0));

    var idx = stageOrder.indexOf(data.stage);
    Array.prototype.forEach.call(document.querySelectorAll('#job-steps .job-step'), function (el, i) {
      el.classList.remove('is-active', 'is-done', 'is-failed');
      if (data.status === 'failed' && i === idx) el.classList.add('is-failed');
      else if (data.status === 'succeeded') el.classList.add('is-done');
      else if (i === idx) el.classList.add('is-active');
      else if (idx > -1 && i < idx) el.classList.add('is-done');
    });

    if (dot) {
      dot.className = 'dot dot--pulse ' + (
        data.status === 'failed' ? 'dot--danger' :
        data.status === 'succeeded' ? 'dot--ok' : 'dot--info'
      );
    }

    if (data.status === 'failed') {
      if (errorBox) errorBox.hidden = false;
      if (errorText && data.error_summary) errorText.textContent = data.error_summary;
      if (dot) dot.classList.remove('dot--pulse');
    }
  }

  function finish(data) {
    paint(data);
    if (data.snapshot_ready || data.status === 'succeeded') {
      if (dot) dot.className = 'dot dot--ok';
      if (message) message.textContent = 'Snapshot ready. Refreshing…';
      setTimeout(function () { window.location.reload(); }, 900);
      return;
    }
    if (data.status === 'failed') return; // stay put so retry is available
  }

  if (initial === 'succeeded' || initial === 'failed') {
    // Terminal state rendered server-side; only refresh once if it just finished.
    if (initial === 'succeeded' && bar.dataset.refresh === '1') {
      setTimeout(function () { window.location.reload(); }, 400);
    }
    return;
  }

  DI.poll(url, { interval: 1200, onUpdate: paint, onComplete: finish });
})();
