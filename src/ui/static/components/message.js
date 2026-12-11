import { marked } from '/static/vendor/marked.esm.js';
import DOMPurify from '/static/vendor/purify.es.mjs';

const VERIFICATION_MAP = {
  verified: { cls: 'badge-verified', label: '✓ Verified against sources' },
  partial: { cls: 'badge-partial', label: '⚠ Partially supported' },
  insufficient: { cls: 'badge-insufficient', label: '✕ Insufficient information' },
};

function renderMarkdownSafe(mdText) {
  const rawHtml = marked.parse(mdText || '', { breaks: true, gfm: true });
  const cleanHtml = DOMPurify.sanitize(rawHtml);
  return cleanHtml.replace(
    /\[(\d+)\]/g,
    '<button type="button" class="cite-chip" data-cite-idx="$1" aria-label="Citation $1">[$1]</button>'
  );
}

export function createMessageElement(msg, { isSelected, streamingStep, isStreaming }) {
  const row = document.createElement('div');
  row.className = `msg-row ${msg.role}`;
  row.dataset.messageId = msg.id;

  if (msg.role === 'user') {
    const bubble = document.createElement('div');
    bubble.className = 'msg-bubble-user';
    bubble.textContent = msg.content;
    row.appendChild(bubble);
    return row;
  }

  const avatar = document.createElement('div');
  avatar.className = 'assistant-avatar';
  avatar.setAttribute('aria-hidden', 'true');
  avatar.textContent = '✚';

  const card = document.createElement('div');
  card.className = `assistant-card${isSelected ? ' selected' : ''}`;

  if (msg.is_emergency) {
    card.innerHTML = `
      <div class="emergency-alert" role="alert">
        ${DOMPurify.sanitize(marked.parse(msg.content))}
      </div>
    `;
    row.append(avatar, card);
    return row;
  }

  const verInfo = VERIFICATION_MAP[msg.verification];
  const badgesHtml = `
    <div class="msg-badges">
      ${msg.mode ? `<span class="badge badge-mode">${msg.mode}</span>` : ''}
      ${verInfo ? `<span class="badge ${verInfo.cls}">${verInfo.label}</span>` : ''}
    </div>
  `;

  const stepperHtml = streamingStep
    ? `<div class="pipeline-stepper" role="status"><span class="pulse-dot"></span><span>${streamingStep}</span></div>`
    : '';

  const bodyHtml = `<div class="msg-body ${isStreaming ? 'streaming-cursor' : ''}">${renderMarkdownSafe(msg.content)}</div>`;

  const actionsHtml = !isStreaming
    ? `
      <div class="msg-actions">
        <button type="button" class="action-btn" data-action="copy">Copy</button>
        <button type="button" class="action-btn" data-action="regenerate">Regenerate</button>
        <button type="button" class="action-btn ${msg.feedback === 'up' ? 'active' : ''}" data-action="up" aria-label="Helpful">👍</button>
        <button type="button" class="action-btn ${msg.feedback === 'down' ? 'active' : ''}" data-action="down" aria-label="Not helpful">👎</button>
      </div>`
    : '';

  card.innerHTML = badgesHtml + stepperHtml + bodyHtml + actionsHtml;
  row.append(avatar, card);
  return row;
}
