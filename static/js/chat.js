/* Repository chat: AJAX composer that appends messages from the server. */
(function () {
  'use strict';

  var form = document.getElementById('chat-form');
  if (!form) return;

  var scroll = document.getElementById('chat-scroll');
  var input = document.getElementById('id_question');
  var send = document.getElementById('chat-send');
  var url = form.getAttribute('data-url');
  var sessionId = form.getAttribute('data-session');
  var busy = false;

  function toBottom() {
    if (scroll) scroll.scrollTop = scroll.scrollHeight;
  }
  toBottom();

  function esc(text) {
    var d = document.createElement('div');
    d.textContent = text == null ? '' : String(text);
    return d.innerHTML;
  }

  function node(tag, cls, text) {
    var el = document.createElement(tag);
    if (cls) el.className = cls;
    if (text != null) el.textContent = text;
    return el;
  }

  function renderMessage(payload) {
    var wrap = node('div', 'msg msg--' + payload.role);
    var avatar = node('span', 'msg__avatar');
    avatar.setAttribute('aria-hidden', 'true');
    avatar.textContent = payload.role === 'user' ? 'YOU' : 'AI';
    wrap.appendChild(avatar);

    var body = node('div', 'msg__body');
    body.appendChild(node('div', 'msg__who', payload.role === 'user' ? 'You' : 'DevInsight'));

    if (payload.role === 'user') {
      body.appendChild(node('div', 'msg__content', payload.content));
    } else {
      var content = node('div', 'msg__content markdown');
      content.innerHTML = payload.html || esc(payload.content);
      body.appendChild(content);

      if (payload.citations && payload.citations.length) {
        var sources = node('div', 'msg__sources');
        payload.citations.forEach(function (c, i) {
          var line = node('span', 'msg__source');
          line.appendChild(document.createTextNode('[' + (i + 1) + '] '));
          var label = c.symbol || c.file_path || 'source';
          if (c.start_line) label += ':' + c.start_line;
          if (c.url) {
            var a = node('a', '', label);
            a.href = c.url;
            a.target = '_blank';
            a.rel = 'noopener';
            line.appendChild(a);
          } else {
            line.appendChild(document.createTextNode(label));
          }
          sources.appendChild(line);
        });
        body.appendChild(sources);
      }

      if (payload.status === 'insufficient_evidence') {
        body.appendChild(node('div', 'callout callout--warn small',
          'Insufficient evidence in this snapshot — the answer is deliberately limited.'));
        body.lastChild.style.marginTop = '8px';
      } else if (payload.status === 'error') {
        body.appendChild(node('div', 'callout callout--danger small',
          'The agent could not complete this answer.'));
        body.lastChild.style.marginTop = '8px';
      }

      var meta = node('div', 'msg__meta', payload.created_at || '');
      if (payload.meta && payload.meta.provider) meta.textContent += ' · ' + payload.meta.provider;
      if (payload.meta && payload.meta.run_id) meta.textContent += ' · run ' + String(payload.meta.run_id).slice(0, 8);
      body.appendChild(meta);
    }

    wrap.appendChild(body);
    return wrap;
  }

  function placeholder() {
    var wrap = node('div', 'msg msg--assistant');
    wrap.id = 'chat-pending';
    var avatar = node('span', 'msg__avatar', 'AI');
    avatar.setAttribute('aria-hidden', 'true');
    wrap.appendChild(avatar);
    var body = node('div', 'msg__body');
    body.appendChild(node('div', 'msg__who', 'DevInsight'));
    var content = node('div', 'msg__content');
    var spin = node('span', 'spinner');
    content.appendChild(spin);
    content.appendChild(document.createTextNode(' Retrieving evidence and composing an answer…'));
    body.appendChild(content);
    wrap.appendChild(body);
    return wrap;
  }

  function clearEmptyState() {
    var empty = scroll ? scroll.querySelector('.empty') : null;
    if (empty) empty.remove();
  }

  form.addEventListener('submit', function (e) {
    e.preventDefault();
    if (busy) return;
    var question = (input.value || '').trim();
    if (question.length < 3) {
      DI.toast('Ask a question about the repository (3+ characters).', 'error');
      return;
    }

    busy = true;
    send.disabled = true;
    clearEmptyState();

    var data = new FormData();
    data.append('question', question);
    if (sessionId) data.append('session', sessionId);

    var pending = placeholder();
    scroll.appendChild(pending);
    toBottom();

    fetch(url, {
      method: 'POST',
      body: data,
      credentials: 'same-origin',
      headers: {
        'X-Requested-With': 'XMLHttpRequest',
        'X-CSRFToken': DI.csrfToken()
      }
    }).then(function (res) {
      return res.json().catch(function () { return {}; }).then(function (payload) {
        if (!res.ok) throw new Error(payload.error || 'Request failed (' + res.status + ')');
        return payload;
      });
    }).then(function (payload) {
      if (pending.parentNode) pending.remove();
      if (payload.user_message) {
        var um = payload.user_message;
        var existing = Array.prototype.find.call(
          scroll.querySelectorAll('.msg--user .msg__content'),
          function (el) { return el.textContent === um.content; }
        );
        if (!existing) scroll.appendChild(renderMessage(um));
      }
      if (payload.message) scroll.appendChild(renderMessage(payload.message));
      if (payload.session_id && !sessionId) {
        sessionId = payload.session_id;
        form.setAttribute('data-session', sessionId);
        if (window.history && history.replaceState) {
          history.replaceState(null, '', url + '?session=' + sessionId);
        }
      }
      input.value = '';
      toBottom();
    }).catch(function (err) {
      if (pending.parentNode) pending.remove();
      var fail = renderMessage({
        role: 'assistant',
        content: err.message,
        html: '<p>' + esc(err.message) + '</p>',
        status: 'error',
        citations: [],
        meta: {},
        created_at: ''
      });
      scroll.appendChild(fail);
      toBottom();
    }).then(function () {
      busy = false;
      send.disabled = false;
      input.focus();
    });
  });

  input.addEventListener('keydown', function (e) {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      form.requestSubmit ? form.requestSubmit() : form.dispatchEvent(
        new Event('submit', { cancelable: true })
      );
    }
  });
})();
