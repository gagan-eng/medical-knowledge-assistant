import * as api from './api.js';
import { createMessageElement } from './components/message.js';
import { renderRightPanel } from './components/reasoning-panel.js';
import { renderDocuments, renderSessions } from './components/sidebar.js';

const state = {
  sessionId: null,
  sessions: [],
  documents: [],
  messages: [],
  selectedMessageId: null,
  mode: 'auto',
  abortController: null,
};

const els = {
  appShell: document.getElementById('appShell'),
  sidebar: document.getElementById('sidebar'),
  rightPanel: document.getElementById('rightPanel'),
  scrim: document.getElementById('scrim'),
  sessionList: document.getElementById('sessionList'),
  documentList: document.getElementById('documentList'),
  welcomeScreen: document.getElementById('welcomeScreen'),
  messageThread: document.getElementById('messageThread'),
  chatScroll: document.getElementById('chatScroll'),
  promptInput: document.getElementById('promptInput'),
  composerForm: document.getElementById('composerForm'),
  sendBtn: document.getElementById('sendBtn'),
  stopBtn: document.getElementById('stopBtn'),
  rightPanelBody: document.getElementById('rightPanelBody'),
  citationTooltip: document.getElementById('citationTooltip'),
  toastContainer: document.getElementById('toastContainer'),
  activeChatTitle: document.getElementById('activeChatTitle'),
  settingsPopover: document.getElementById('settingsPopover'),
  modelSelect: document.getElementById('modelSelect'),
  noModelSetupCard: document.getElementById('noModelSetupCard'),
  welcomeNoModelCard: document.getElementById('welcomeNoModelCard'),
  fallbackBanner: document.getElementById('fallbackBanner'),
  fallbackBannerText: document.getElementById('fallbackBannerText'),
};

function showToast(msg) {
  const el = document.createElement('div');
  el.className = 'toast';
  el.textContent = msg;
  els.toastContainer.appendChild(el);
  setTimeout(() => el.remove(), 4500);
}

function initTheme() {
  const saved = localStorage.getItem('theme');
  const prefersDark = window.matchMedia('(prefers-color-scheme: dark)').matches;
  document.documentElement.dataset.theme = saved || (prefersDark ? 'dark' : 'light');

  document.getElementById('themeToggleBtn').onclick = () => {
    const next = document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark';
    document.documentElement.dataset.theme = next;
    localStorage.setItem('theme', next);
  };
}

async function refreshHealthAndModels() {
  const dot = document.getElementById('healthDot');
  const txt = document.getElementById('healthText');
  try {
    const [h, m] = await Promise.all([api.fetchHealth(), api.fetchModels()]);
    dot.className = `status-dot ${h.status}`;
    txt.textContent = `${h.active_model} · ${h.vector_chunk_count} chunks`;

    // Populate model selector dropdown
    els.modelSelect.innerHTML = '';
    if (m.installed_models && m.installed_models.length > 0) {
      els.noModelSetupCard.hidden = true;
      els.welcomeNoModelCard.hidden = true;
      els.modelSelect.disabled = false;
      for (const name of m.installed_models) {
        const opt = document.createElement('option');
        opt.value = name;
        opt.textContent = name;
        if (name === m.active_model || name.startsWith(`${m.active_model}:`)) {
          opt.selected = true;
        }
        els.modelSelect.appendChild(opt);
      }
    } else {
      els.modelSelect.disabled = true;
      const opt = document.createElement('option');
      opt.textContent = 'No models installed';
      els.modelSelect.appendChild(opt);
      els.noModelSetupCard.hidden = false;
      els.welcomeNoModelCard.hidden = false;
    }

    // Show fallback notice if active
    if (h.fallback_notice) {
      els.fallbackBannerText.textContent = h.fallback_notice;
      els.fallbackBanner.hidden = false;
    } else {
      els.fallbackBanner.hidden = true;
    }
  } catch {
    dot.className = 'status-dot degraded';
    txt.textContent = 'Ollama offline';
  }
}

async function refreshSidebar() {
  const [sessions, docs] = await Promise.all([api.listSessions(), api.listDocuments()]);
  state.sessions = sessions;
  state.documents = docs;

  renderSessions(els.sessionList, sessions, state.sessionId, {
    onSelect: loadSession,
    onRename: async (id, title) => {
      await api.renameSession(id, title);
      await refreshSidebar();
    },
    onDelete: async (id) => {
      await api.deleteSession(id);
      if (state.sessionId === id) resetToWelcome();
      await refreshSidebar();
    },
  });

  renderDocuments(els.documentList, docs, async (docId) => {
    await api.deleteDocument(docId);
    await refreshSidebar();
    await refreshHealthAndModels();
  });
}

function resetToWelcome() {
  state.sessionId = null;
  state.messages = [];
  state.selectedMessageId = null;
  els.activeChatTitle.textContent = 'New Consultation';
  els.welcomeScreen.hidden = false;
  els.messageThread.innerHTML = '';
  renderRightPanel(els.rightPanelBody, null);
}

async function loadSession(sessionId) {
  const detail = await api.getSession(sessionId);
  state.sessionId = detail.id;
  state.messages = detail.messages;
  els.activeChatTitle.textContent = detail.title;
  els.welcomeScreen.hidden = true;

  const lastAssistant = [...detail.messages].reverse().find((m) => m.role === 'assistant');
  state.selectedMessageId = lastAssistant?.id || null;
  renderThread();
  renderRightPanel(els.rightPanelBody, lastAssistant || null);
  await refreshSidebar();
}

function renderThread(streamingState = null) {
  els.messageThread.innerHTML = '';
  for (const msg of state.messages) {
    const isLive = streamingState && msg.id === streamingState.messageId;
    const el = createMessageElement(msg, {
      isSelected: msg.id === state.selectedMessageId,
      streamingStep: isLive ? streamingState.step : null,
      isStreaming: Boolean(isLive),
    });

    if (msg.role === 'assistant') {
      el.querySelector('.assistant-card')?.addEventListener('click', () => {
        state.selectedMessageId = msg.id;
        renderThread(streamingState);
        renderRightPanel(els.rightPanelBody, msg);
      });
    }
    els.messageThread.appendChild(el);
  }
  els.chatScroll.scrollTop = els.chatScroll.scrollHeight;
}

async function handleSend(text) {
  const trimmed = text.trim();
  if (!trimmed || state.abortController) return;

  els.welcomeScreen.hidden = true;
  els.promptInput.value = '';
  els.promptInput.style.height = 'auto';

  const userMsg = { id: crypto.randomUUID(), role: 'user', content: trimmed };
  const tempAssistantId = crypto.randomUUID();
  const assistantMsg = {
    id: tempAssistantId,
    role: 'assistant',
    content: '',
    mode: state.mode === 'auto' ? null : state.mode,
    sources: [],
  };

  state.messages.push(userMsg, assistantMsg);
  state.selectedMessageId = tempAssistantId;

  const streamingState = { messageId: tempAssistantId, step: 'Routing…' };
  renderThread(streamingState);

  const ac = new AbortController();
  state.abortController = ac;
  els.sendBtn.hidden = true;
  els.stopBtn.hidden = false;

  try {
    await api.streamChat({
      sessionId: state.sessionId,
      message: trimmed,
      mode: state.mode,
      signal: ac.signal,
      onEvent: (event, data) => {
        if (event === 'step') {
          if (data.session_id) state.sessionId = data.session_id;
          streamingState.step = data.step;
          renderThread(streamingState);
        } else if (event === 'sources') {
          assistantMsg.sources = data.sources;
          renderRightPanel(els.rightPanelBody, assistantMsg);
        } else if (event === 'token') {
          assistantMsg.content += data.token;
          renderThread(streamingState);
        } else if (event === 'critic') {
          assistantMsg.verification = data.verdict;
        } else if (event === 'done') {
          state.sessionId = data.session_id;
          const idx = state.messages.findIndex((m) => m.id === tempAssistantId);
          if (idx !== -1) state.messages[idx] = data.message;
          state.selectedMessageId = data.message.id;
          renderThread(null);
          renderRightPanel(els.rightPanelBody, data.message);
        } else if (event === 'error') {
          showToast(data.message);
        }
      },
    });
    await refreshSidebar();
    await refreshHealthAndModels();
  } catch (err) {
    if (err.name !== 'AbortError') showToast(err.message);
  } finally {
    state.abortController = null;
    els.sendBtn.hidden = false;
    els.stopBtn.hidden = true;
    renderThread(null);
  }
}

async function handlePdfUpload(file) {
  if (!file || !file.name.toLowerCase().endsWith('.pdf')) {
    showToast('Please select a valid PDF file.');
    return;
  }
  const prog = document.getElementById('uploadProgress');
  const progText = document.getElementById('uploadProgressText');
  prog.hidden = false;
  progText.textContent = `Parsing & indexing "${file.name}"…`;
  try {
    const res = await api.uploadDocument(file);
    showToast(`Indexed ${res.document.filename} (${res.document.chunk_count} chunks)`);
    await refreshSidebar();
    await refreshHealthAndModels();
  } catch (err) {
    showToast(err.message);
  } finally {
    prog.hidden = true;
  }
}

function bindEvents() {
  els.composerForm.onsubmit = (e) => {
    e.preventDefault();
    handleSend(els.promptInput.value);
  };

  els.promptInput.addEventListener('keydown', (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSend(els.promptInput.value);
    }
  });

  els.promptInput.addEventListener('input', () => {
    els.promptInput.style.height = 'auto';
    els.promptInput.style.height = `${Math.min(els.promptInput.scrollHeight, 180)}px`;
  });

  els.stopBtn.onclick = () => state.abortController?.abort();

  // Model Settings Popover
  const settingsBtn = document.getElementById('settingsBtn');
  settingsBtn.onclick = async () => {
    const willOpen = els.settingsPopover.hidden;
    els.settingsPopover.hidden = !willOpen;
    settingsBtn.setAttribute('aria-expanded', String(willOpen));
    if (willOpen) await refreshHealthAndModels();
  };
  document.getElementById('closeSettingsBtn').onclick = () => {
    els.settingsPopover.hidden = true;
    settingsBtn.setAttribute('aria-expanded', 'false');
  };
  document.getElementById('refreshModelsBtn').onclick = refreshHealthAndModels;
  els.modelSelect.onchange = async () => {
    try {
      const res = await api.selectModel(els.modelSelect.value);
      showToast(`Switched active model to ${res.active_model}`);
      await refreshHealthAndModels();
    } catch (err) {
      showToast(err.message);
    }
  };
  document.getElementById('dismissFallbackBtn').onclick = () => {
    els.fallbackBanner.hidden = true;
  };

  // Mode pills
  document.querySelectorAll('.pill').forEach((btn) => {
    btn.onclick = () => {
      document.querySelectorAll('.pill').forEach((b) => b.classList.remove('active'));
      btn.classList.add('active');
      state.mode = btn.dataset.mode;
    };
  });

  // Welcome mode cards & example chips
  document.querySelectorAll('[data-prompt]').forEach((el) => {
    el.onclick = () => {
      const targetMode = el.dataset.mode || 'auto';
      state.mode = targetMode;
      document.querySelectorAll('.pill').forEach((b) => {
        b.classList.toggle('active', b.dataset.mode === targetMode);
      });
      els.promptInput.value = el.dataset.prompt;
      els.promptInput.focus();
    };
  });

  // Citation chips & message action bar
  els.messageThread.addEventListener('click', async (e) => {
    const citeBtn = e.target.closest('.cite-chip');
    if (citeBtn) {
      e.stopPropagation();
      const idx = citeBtn.dataset.citeIdx;
      if (window.innerWidth <= 960) {
        els.rightPanel.classList.add('mobile-open');
        els.scrim.hidden = false;
      }
      const card = els.rightPanelBody.querySelector(`[data-source-index="${idx}"]`);
      if (card) {
        els.rightPanelBody.querySelectorAll('.source-card').forEach((c) => c.classList.remove('highlighted'));
        card.classList.add('highlighted');
        card.scrollIntoView({ behavior: 'smooth', block: 'center' });
      }
      return;
    }

    const actionBtn = e.target.closest('[data-action]');
    if (actionBtn) {
      e.stopPropagation();
      const msgEl = actionBtn.closest('[data-message-id]');
      const msg = state.messages.find((m) => m.id === msgEl?.dataset.messageId);
      if (!msg) return;

      const act = actionBtn.dataset.action;
      if (act === 'copy') {
        await navigator.clipboard.writeText(msg.content);
        showToast('Copied answer to clipboard');
      } else if (act === 'regenerate') {
        const idx = state.messages.indexOf(msg);
        const prevUser = state.messages.slice(0, idx).reverse().find((m) => m.role === 'user');
        if (prevUser) handleSend(prevUser.content);
      } else if (act === 'up' || act === 'down') {
        msg.feedback = act;
        await api.submitFeedback({ session_id: state.sessionId, message_id: msg.id, rating: act });
        renderThread();
      }
    }
  });

  els.messageThread.addEventListener('mouseover', (e) => {
    const citeBtn = e.target.closest('.cite-chip');
    if (!citeBtn) return;
    const idx = Number(citeBtn.dataset.citeIdx);
    const activeMsg = state.messages.find((m) => m.id === state.selectedMessageId);
    const src = activeMsg?.sources?.find((s) => s.index === idx);
    if (!src) return;

    const rect = citeBtn.getBoundingClientRect();
    els.citationTooltip.innerHTML = `<strong>[${src.index}] ${src.title}</strong><br/><span>${src.snippet.slice(0, 140)}…</span>`;
    els.citationTooltip.style.left = `${Math.min(rect.left, window.innerWidth - 320)}px`;
    els.citationTooltip.style.top = `${Math.max(12, rect.top - 84)}px`;
    els.citationTooltip.hidden = false;
  });

  els.messageThread.addEventListener('mouseout', (e) => {
    if (e.target.closest('.cite-chip')) els.citationTooltip.hidden = true;
  });

  // PDF inputs & Drag-and-Drop
  document.getElementById('composerPdfInput').onchange = (e) => handlePdfUpload(e.target.files[0]);
  document.getElementById('sidebarPdfInput').onchange = (e) => handlePdfUpload(e.target.files[0]);

  const dropZone = document.getElementById('dropZone');
  dropZone.addEventListener('dragover', (e) => {
    e.preventDefault();
    dropZone.classList.add('drag-over');
  });
  dropZone.addEventListener('dragleave', () => dropZone.classList.remove('drag-over'));
  dropZone.addEventListener('drop', (e) => {
    e.preventDefault();
    dropZone.classList.remove('drag-over');
    if (e.dataTransfer.files[0]) handlePdfUpload(e.dataTransfer.files[0]);
  });

  // Sidebar & Right Panel Toggles
  document.getElementById('newChatBtn').onclick = resetToWelcome;

  document.getElementById('openSidebarBtn').onclick = () => {
    if (window.innerWidth <= 960) {
      els.sidebar.classList.add('mobile-open');
      els.scrim.hidden = false;
    } else {
      els.appShell.classList.toggle('sidebar-collapsed');
    }
  };
  document.getElementById('closeSidebarBtn').onclick = () => {
    els.sidebar.classList.remove('mobile-open');
    els.appShell.classList.add('sidebar-collapsed');
    els.scrim.hidden = true;
  };

  document.getElementById('toggleRightPanelBtn').onclick = () => {
    if (window.innerWidth <= 960) {
      els.rightPanel.classList.add('mobile-open');
      els.scrim.hidden = false;
    } else {
      els.appShell.classList.toggle('right-collapsed');
    }
  };
  document.getElementById('closeRightPanelBtn').onclick = () => {
    els.rightPanel.classList.remove('mobile-open');
    els.appShell.classList.add('right-collapsed');
    els.scrim.hidden = true;
  };

  els.scrim.onclick = () => {
    els.sidebar.classList.remove('mobile-open');
    els.rightPanel.classList.remove('mobile-open');
    els.scrim.hidden = true;
  };
}

initTheme();
bindEvents();
refreshHealthAndModels();
refreshSidebar();
