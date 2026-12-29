/* Repository chat: real persisted conversations, AJAX questions against the
   repository_qa agent, inline citations and a snapshot source drawer. */
(function () {
  'use strict';

  function all(selector, root) {
    return DI.qsa(selector, root);
  }

  function one(selector, root) {
    return DI.qs(selector, root);
  }

  function el(tag, className, text) {
    var node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined && text !== null) node.textContent = String(text);
    return node;
  }

  function clearNode(node) {
    if (!node) return;
    while (node.firstChild) node.removeChild(node.firstChild);
  }

  function makeBadge(text, tone) {
    return el('span', 'ds-badge ds-badge--' + (tone || 'neutral'), text);
  }

  function makeIcon(name) {
    var ns = 'http://www.w3.org/2000/svg';
    var svg = document.createElementNS(ns, 'svg');
    svg.setAttribute('class', 'ds-icon');
    svg.setAttribute('aria-hidden', 'true');
    svg.setAttribute('focusable', 'false');
    var use = document.createElementNS(ns, 'use');
    use.setAttribute('href', '/static/icons/sprite.svg#i-' + name);
    svg.appendChild(use);
    return svg;
  }

  function appendFact(list, label, value, mono) {
    var row = el('div');
    row.appendChild(el('dt', '', label));
    row.appendChild(el('dd', mono ? 'pv-drawer-mono' : '', value));
    list.appendChild(row);
  }

  function appendBadges(parent, items) {
    var wrap = el('div', 'pv-drawer-badges');
    items.forEach(function (item) {
      wrap.appendChild(makeBadge(item.text, item.tone));
    });
    parent.appendChild(wrap);
    return wrap;
  }

  function appendDrawerSection(stack, title) {
    var section = el('section', 'pv-drawer-section');
    if (title) section.appendChild(el('h3', 'pv-drawer-section__title', title));
    stack.appendChild(section);
    return section;
  }

  function openModal(dialog) {
    if (!dialog) return;
    if (typeof dialog.showModal === 'function') {
      if (!dialog.open) dialog.showModal();
    } else {
      dialog.setAttribute('open', 'open');
    }
  }

  function readJson(id) {
    var node = document.getElementById(id);
    if (!node) return null;
    try {
      return JSON.parse(node.textContent);
    } catch (err) {
      return null;
    }
  }

  function shortQuestion(text, limit) {
    var source = String(text || '');
    var clean = '';
    for (var i = 0; i < source.length; i += 1) {
      var ch = source.charAt(i);
      clean += (ch === '\n' || ch === '\r' || ch === '\t') ? ' ' : ch;
    }
    clean = clean.trim();
    if (clean.length <= limit) return clean;
    return clean.slice(0, limit - 1).trim() + '\u2026';
  }

  function initChat() {
    var data = readJson('chat-data');
    var root = one('[data-chat]');
    if (!data || !root) return;

    var scroll = one('[data-chat-scroll]', root);
    var emptyState = one('[data-chat-empty]', root);
    var titleEl = one('[data-chat-current-title]', root);
    var metaEl = one('[data-chat-current-meta]', root);
    var form = one('[data-chat-form]', root);
    var input = one('[data-chat-input]', root);
    var sendBtn = one('[data-chat-send]', root);
    var sendLabel = one('[data-chat-send-label]', root);
    var newButtons = all('[data-chat-new]', root);
    var historyList = one('[data-chat-history-list]', root);
    var historyPanel = one('[data-chat-history-panel]', root);
    var historyToggle = one('[data-chat-history-toggle]', root);
    var historyLabel = one('[data-chat-history-toggle-label]', root);
    var sources = data.sources || {};
    var snapshotLabel = data.snapshotLabel || 'this snapshot';
    var formUrl = form ? (form.getAttribute('data-url') || '') : '';

    var currentSessionId = data.defaultSessionId || 'new';
    var newTranscript = null;
    var pending = false;
    var sessionCount = data.sessions ? data.sessions.length : 0;

    /* ---------- source drawer ---------- */

    function openSourceDrawer(sourceId, claim) {
      var dialog = document.getElementById('source-drawer');
      if (!dialog) {
        DI.toast('The source is not available on this page.', 'warn');
        return;
      }
      var source = sources ? sources[sourceId] : null;
      if (!source) {
        DI.toast('No source excerpt matches this citation.', 'warn');
        return;
      }
      var title = one('[data-source-title]', dialog);
      if (title) title.textContent = source.label;
      var sub = one('[data-source-sub]', dialog);
      if (sub) sub.textContent = claim ? 'Cited for: ' + claim : 'Excerpt from this snapshot';

      var body = one('[data-source-body]', dialog);
      if (body) {
        clearNode(body);
        var stack = el('div', 'pv-drawer-stack');
        var badges = [
          { text: source.kind === 'memory' ? 'Memory' : 'Excerpt', tone: 'outline' }
        ];
        if (source.lines) badges.push({ text: 'Lines ' + source.lines, tone: 'neutral' });
        appendBadges(stack, badges);

        var facts = el('dl', 'pv-drawer-facts');
        appendFact(facts, source.kind === 'memory' ? 'Decision' : 'File', source.file, true);
        if (source.lines) appendFact(facts, 'Lines', source.lines, false);
        appendFact(facts, 'Label', source.label, true);
        stack.appendChild(facts);

        if (claim) {
          var why = appendDrawerSection(stack, 'Why it is cited');
          why.appendChild(el('p', 'pv-drawer-lede', claim));
        }

        var excerptSection = appendDrawerSection(
          stack,
          source.kind === 'memory' ? 'Recorded decision' : 'Excerpt from the snapshot'
        );
        if (source.excerpt && source.excerpt.length) {
          var pre = el('pre', 'pv-source-code');
          pre.setAttribute('tabindex', '0');
          pre.setAttribute('aria-label', 'Source excerpt from ' + source.label);
          source.excerpt.forEach(function (line) {
            var row = el('span', 'pv-source-line');
            row.appendChild(el('span', 'pv-source-line__num', String(line.num)));
            row.appendChild(el('span', 'pv-source-line__text', line.text || ' '));
            pre.appendChild(row);
          });
          excerptSection.appendChild(pre);
        } else {
          excerptSection.appendChild(
            el('p', 'pv-drawer-note', 'No excerpt is available for this source in the snapshot.')
          );
        }

        var note = appendDrawerSection(stack, 'About this excerpt');
        note.appendChild(el(
          'p',
          'pv-drawer-note',
          source.kind === 'memory'
            ? 'Read from this project’s organisational memory. It records a decision; verify it against the current code.'
            : 'Read directly from the snapshot. Nothing was fetched or executed.'
        ));
        body.appendChild(stack);
      }

      var explorer = one('[data-source-explorer]', dialog);
      var explorerLabel = one('[data-source-explorer-label]', dialog);
      if (explorer) {
        var href = source.explorerHref || source.detailHref || '';
        explorer.setAttribute('href', href || '#');
        explorer.hidden = !href;
        if (explorerLabel) {
          explorerLabel.textContent = source.explorerHref ? 'Open in Explorer' : 'Open memory entry';
        }
      }
      openModal(dialog);
    }

    function bindCitationPreviews(container) {
      if (!container) return;
      container.addEventListener('click', function (event) {
        var target = event.target;
        var trigger = target && target.closest ? target.closest('[data-cite-source]') : null;
        if (!trigger || !container.contains(trigger)) return;
        event.preventDefault();
        openSourceDrawer(
          trigger.getAttribute('data-cite-source'),
          trigger.getAttribute('data-cite-claim') || ''
        );
      });
    }

    function mergeSources(incoming) {
      if (!incoming || typeof incoming !== 'object') return;
      Object.keys(incoming).forEach(function (key) {
        sources[key] = incoming[key];
      });
    }

    /* ---------- message builders ---------- */

    function buildUserMessage(text) {
      var wrap = el('div', 'pv-msg pv-msg--user');
      var avatar = el('span', 'pv-msg__avatar pv-msg__avatar--user', 'You');
      avatar.setAttribute('aria-hidden', 'true');
      wrap.appendChild(avatar);
      var body = el('div', 'pv-msg__body');
      body.appendChild(el('p', 'pv-msg__who', 'You'));
      body.appendChild(el('p', 'pv-msg__text', text));
      wrap.appendChild(body);
      return wrap;
    }

    function buildAssistantMessage(message) {
      message = message || {};
      var wrap = el('div', 'pv-msg pv-msg--assistant');
      wrap.setAttribute('data-msg-status', message.status || 'ok');
      var avatar = el('span', 'pv-msg__avatar', 'DI');
      avatar.setAttribute('aria-hidden', 'true');
      wrap.appendChild(avatar);
      var body = el('div', 'pv-msg__body');
      body.appendChild(el('p', 'pv-msg__who', 'DevInsight'));

      var textEl = el('div', 'pv-msg__text markdown pv-chat-markdown');
      if (message.html) {
        textEl.innerHTML = message.html;
      } else if (message.segments && message.segments.length) {
        message.segments.forEach(function (seg) {
          if (seg.type === 'text') {
            textEl.appendChild(document.createTextNode(seg.text || ''));
          } else {
            var citeBtn = el('button', 'pv-cite', String(seg.n));
            citeBtn.type = 'button';
            citeBtn.setAttribute('data-cite-source', seg.sourceId || '');
            citeBtn.setAttribute('data-cite-claim', seg.claim || '');
            citeBtn.setAttribute('aria-label', 'View source ' + seg.n + ': ' + (seg.label || ''));
            textEl.appendChild(citeBtn);
          }
        });
      } else {
        textEl.textContent = message.content || message.text || 'No answer produced.';
      }
      body.appendChild(textEl);

      if (message.statusNote) {
        var tone = message.status === 'error' ? 'danger' : 'warn';
        var callout = el('div', 'ds-callout ds-callout--' + tone + ' pv-msg__status');
        callout.setAttribute('role', message.status === 'error' ? 'alert' : 'note');
        callout.appendChild(makeIcon('alert-triangle'));
        var calloutBody = el('div');
        calloutBody.appendChild(el('p', 'ds-callout__title', message.statusLabel || ''));
        calloutBody.appendChild(el('p', '', message.statusNote));
        callout.appendChild(calloutBody);
        body.appendChild(callout);
      }

      if (message.citations && message.citations.length) {
        var sourcesWrap = el('div', 'pv-msg__sources');
        sourcesWrap.setAttribute('aria-label', 'Sources for this answer');
        sourcesWrap.appendChild(el('span', 'pv-msg__sources-label', 'Sources'));
        message.citations.forEach(function (citation) {
          var chip = el('button', 'pv-source-chip');
          chip.type = 'button';
          chip.setAttribute('data-cite-source', citation.sourceId || '');
          chip.setAttribute('data-cite-claim', citation.claim || '');
          chip.setAttribute('title', citation.label || '');
          chip.appendChild(el('span', 'pv-source-chip__n', String(citation.n || '')));
          var label = citation.file || citation.label || 'source';
          if (citation.lines) label += ':' + citation.lines;
          chip.appendChild(el('span', 'pv-source-chip__label', label));
          sourcesWrap.appendChild(chip);
        });
        body.appendChild(sourcesWrap);
      }

      if (message.metaLabel) body.appendChild(el('p', 'pv-msg__meta', message.metaLabel));
      wrap.appendChild(body);
      return wrap;
    }

    function buildTypingMessage() {
      var wrap = el('div', 'pv-msg pv-msg--assistant pv-msg--typing');
      wrap.setAttribute('data-msg-typing', 'true');
      var avatar = el('span', 'pv-msg__avatar', 'DI');
      avatar.setAttribute('aria-hidden', 'true');
      wrap.appendChild(avatar);
      var body = el('div', 'pv-msg__body');
      body.appendChild(el('p', 'pv-msg__who', 'DevInsight'));
      var bubble = el('div', 'pv-typing');
      bubble.setAttribute('role', 'status');
      bubble.appendChild(el('span', 'pv-typing__dot'));
      bubble.appendChild(el('span', 'pv-typing__dot'));
      bubble.appendChild(el('span', 'pv-typing__dot'));
      bubble.appendChild(el('span', 'ds-visually-hidden', 'Searching this snapshot for an answer…'));
      body.appendChild(bubble);
      wrap.appendChild(body);
      return wrap;
    }

    /* ---------- sessions & transcripts ---------- */

    function transcriptFor(id) {
      var found = null;
      all('[data-chat-transcript]', scroll).forEach(function (item) {
        if (item.getAttribute('data-chat-transcript') === id) found = item;
      });
      return found;
    }

    function findSessionButton(id) {
      var found = null;
      all('[data-chat-session]', root).forEach(function (button) {
        if (button.getAttribute('data-chat-session') === id) found = button;
      });
      return found;
    }

    function setActiveSessionButton(id) {
      all('[data-chat-session]', root).forEach(function (button) {
        var active = !!id && button.getAttribute('data-chat-session') === id;
        button.classList.toggle('is-active', active);
        if (active) button.setAttribute('aria-current', 'true');
        else button.removeAttribute('aria-current');
      });
    }

    function buildSessionButton(summary) {
      var link = el('a', 'pv-chat-session');
      var title = summary.title || 'Untitled conversation';
      var meta = summary.meta || '';
      link.setAttribute('href', '?session=' + encodeURIComponent(summary.id));
      link.setAttribute('data-chat-session', summary.id);
      link.setAttribute('data-chat-title', title);
      link.setAttribute('data-chat-meta', meta);
      link.appendChild(el('span', 'pv-chat-session__title', title));
      link.appendChild(el('span', 'pv-chat-session__meta', meta));
      return link;
    }

    function updateSessionCountUI() {
      var label = sessionCount === 1 ? 'conversation' : 'conversations';
      all('[data-chat-session-total]', root.parentNode || document).forEach(function (node) {
        node.textContent = String(sessionCount);
      });
      all('[data-chat-session-total-label]', root.parentNode || document).forEach(function (node) {
        node.textContent = label;
      });
      all('[data-chat-history-count]', root).forEach(function (node) {
        node.textContent = sessionCount + ' ' + label;
      });
    }

    function updateUrl(id) {
      if (!window.history || !window.history.replaceState) return;
      var path = window.location.pathname;
      var next = id ? path + '?session=' + encodeURIComponent(id) : path;
      window.history.replaceState(null, '', next);
    }

    function updateSessionMeta(summary) {
      if (!summary) return;
      var id = summary.id || currentSessionId;
      var title = summary.title || '';
      var meta = summary.meta || '';
      var button = findSessionButton(id);
      if (button) {
        if (title) {
          button.setAttribute('data-chat-title', title);
          var titleNode = one('.pv-chat-session__title', button);
          if (titleNode) titleNode.textContent = title;
        }
        if (meta) {
          button.setAttribute('data-chat-meta', meta);
          var metaNode = one('.pv-chat-session__meta', button);
          if (metaNode) metaNode.textContent = meta;
        }
      }
      if (title && titleEl) titleEl.textContent = title;
      if (meta && metaEl) metaEl.textContent = meta + ' · ' + snapshotLabel;
    }

    function scrollToBottom() {
      if (!scroll) return;
      scroll.scrollTop = scroll.scrollHeight;
    }

    function scrollToTop() {
      if (!scroll) return;
      scroll.scrollTop = 0;
    }

    function setHistoryOpen(open) {
      if (!historyPanel || !historyToggle) return;
      historyPanel.hidden = !open;
      historyToggle.setAttribute('aria-expanded', open ? 'true' : 'false');
      if (historyLabel) historyLabel.textContent = open ? 'Hide' : 'Show';
    }

    function resizeComposer() {
      if (!input) return;
      input.style.height = 'auto';
      var next = input.scrollHeight;
      if (next > 0) input.style.height = Math.min(168, Math.max(52, next)) + 'px';
    }

    function setPending(active) {
      pending = active;
      if (scroll) scroll.setAttribute('aria-busy', active ? 'true' : 'false');
      if (sendBtn) sendBtn.disabled = active;
      if (sendLabel) sendLabel.textContent = active ? 'Thinking…' : 'Send';
    }

    function hideTranscripts() {
      all('[data-chat-transcript]', scroll).forEach(function (item) {
        item.hidden = true;
      });
      if (newTranscript) newTranscript.hidden = true;
    }

    function openSession(id) {
      if (!id) return;
      var transcript = transcriptFor(id);
      if (!transcript) return;
      currentSessionId = id;
      hideTranscripts();
      transcript.hidden = false;
      if (emptyState) emptyState.hidden = true;
      setActiveSessionButton(id);
      var button = findSessionButton(id);
      var activeTitle = button ? (button.getAttribute('data-chat-title') || '') : '';
      var activeMeta = button ? (button.getAttribute('data-chat-meta') || '') : '';
      if (titleEl) titleEl.textContent = activeTitle || 'Conversation';
      if (metaEl) {
        metaEl.textContent = activeMeta
          ? activeMeta + ' · ' + snapshotLabel
          : snapshotLabel;
      }
      if (form) form.setAttribute('data-session', id);
      updateUrl(id);
      if (window.matchMedia && window.matchMedia('(max-width: 720px)').matches) {
        setHistoryOpen(false);
      }
      scrollToTop();
    }

    function startNewConversation() {
      currentSessionId = 'new';
      if (newTranscript && newTranscript.parentNode) {
        newTranscript.parentNode.removeChild(newTranscript);
      }
      newTranscript = null;
      hideTranscripts();
      if (emptyState) emptyState.hidden = false;
      setActiveSessionButton('');
      if (titleEl) titleEl.textContent = 'New conversation';
      if (metaEl) metaEl.textContent = 'No messages yet · ' + snapshotLabel;
      if (form) form.removeAttribute('data-session');
      updateUrl('');
      if (window.matchMedia && window.matchMedia('(max-width: 720px)').matches) {
        setHistoryOpen(false);
      }
      scrollToBottom();
      if (input) input.focus();
    }

    function activeTranscript() {
      if (currentSessionId === 'new') {
        if (!newTranscript || !newTranscript.parentNode) {
          newTranscript = el('div', 'pv-chat-transcript');
          newTranscript.setAttribute('data-chat-new-transcript', 'true');
          scroll.appendChild(newTranscript);
        }
        return newTranscript;
      }
      return transcriptFor(currentSessionId);
    }

    function sendQuestion(rawText) {
      var text = String(rawText || '').trim();
      if (!text) {
        DI.toast('Type a question first.', 'warn');
        if (input) input.focus();
        return;
      }
      if (text.length < 3) {
        DI.toast('Ask a question about the repository (3+ characters).', 'warn');
        if (input) input.focus();
        return;
      }
      if (pending) return;
      var isNew = currentSessionId === 'new';
      var transcript = activeTranscript();
      if (!transcript) return;
      hideTranscripts();
      transcript.hidden = false;
      if (emptyState) emptyState.hidden = true;

      var userNode = buildUserMessage(text);
      transcript.appendChild(userNode);
      if (input) {
        input.value = '';
        resizeComposer();
      }
      var typing = buildTypingMessage();
      transcript.appendChild(typing);
      setPending(true);
      scrollToBottom();

      var requestSession = isNew ? '' : currentSessionId;
      var body = new FormData();
      body.append('question', text);
      if (requestSession) body.append('session', requestSession);

      fetch(formUrl, {
        method: 'POST',
        body: body,
        credentials: 'same-origin',
        headers: {
          'X-Requested-With': 'XMLHttpRequest',
          'X-CSRFToken': DI.csrfToken()
        }
      }).then(function (res) {
        return res.json().catch(function () { return {}; }).then(function (payload) {
          if (!res.ok) {
            throw new Error(payload.error || 'Request failed (' + res.status + ')');
          }
          return payload;
        });
      }).then(function (payload) {
        if (typing.parentNode) typing.parentNode.removeChild(typing);
        if (payload.user_message && userNode) {
          var userText = one('.pv-msg__text', userNode);
          if (userText) {
            userText.textContent = payload.user_message.text || payload.user_message.content || text;
          }
        }
        mergeSources(payload.sources);
        transcript.appendChild(buildAssistantMessage(payload.message || {}));

        var returnedId = payload.session_id || requestSession;
        if (payload.session_id && isNew) {
          if (newTranscript) {
            newTranscript.removeAttribute('data-chat-new-transcript');
            newTranscript.setAttribute('data-chat-transcript', payload.session_id);
            newTranscript = null;
          }
          var summary = payload.session || {
            id: payload.session_id,
            title: shortQuestion(text, 48),
            meta: ''
          };
          var button = buildSessionButton(summary);
          if (historyList && !findSessionButton(summary.id)) {
            historyList.insertBefore(button, historyList.firstChild);
          }
          sessionCount += 1;
          updateSessionCountUI();
          currentSessionId = payload.session_id;
          updateSessionMeta(summary);
        } else if (payload.session_id) {
          currentSessionId = payload.session_id;
          updateSessionMeta(payload.session || {
            id: currentSessionId,
            title: titleEl ? titleEl.textContent : '',
            meta: ''
          });
        }
        if (returnedId) {
          currentSessionId = returnedId;
          if (form) form.setAttribute('data-session', returnedId);
          updateUrl(returnedId);
          setActiveSessionButton(returnedId);
        }
        setPending(false);
        if (scroll && !transcript.hidden) scrollToBottom();
        if (input) input.focus();
      }).catch(function (err) {
        if (typing.parentNode) typing.parentNode.removeChild(typing);
        transcript.appendChild(buildAssistantMessage({
          role: 'assistant',
          content: err.message,
          status: 'error',
          statusLabel: 'Error',
          statusNote: err.message || 'The request could not be completed.',
          citations: [],
          meta: ''
        }));
        setPending(false);
        if (scroll && !transcript.hidden) scrollToBottom();
        if (input) input.focus();
      });
    }

    /* ---------- events ---------- */

    bindCitationPreviews(root);

    root.addEventListener('click', function (event) {
      var target = event.target;
      var example = target && target.closest ? target.closest('[data-chat-example]') : null;
      if (example && root.contains(example)) {
        var question = example.getAttribute('data-chat-example') || '';
        if (input) {
          input.value = question;
          resizeComposer();
          input.focus();
        }
      }
    });

    if (historyList) {
      historyList.addEventListener('click', function (event) {
        var target = event.target;
        var button = target && target.closest ? target.closest('[data-chat-session]') : null;
        if (!button || !historyList.contains(button)) return;
        event.preventDefault();
        openSession(button.getAttribute('data-chat-session'));
      });
    }

    newButtons.forEach(function (button) {
      button.addEventListener('click', function (event) {
        event.preventDefault();
        startNewConversation();
      });
    });

    if (historyToggle && historyPanel) {
      historyToggle.addEventListener('click', function () {
        setHistoryOpen(historyPanel.hidden);
      });
    }

    if (input) {
      input.addEventListener('input', resizeComposer);
      input.addEventListener('keydown', function (event) {
        if (event.key !== 'Enter' || event.shiftKey || event.ctrlKey || event.metaKey || event.altKey) return;
        if (event.isComposing) return;
        event.preventDefault();
        sendQuestion(input.value);
      });
    }

    if (form) {
      form.addEventListener('submit', function (event) {
        event.preventDefault();
        if (input) sendQuestion(input.value);
      });
    }

    if (window.matchMedia && window.matchMedia('(max-width: 980px)').matches) {
      setHistoryOpen(false);
    }
    resizeComposer();
    scrollToTop();
  }

  initChat();
})();
