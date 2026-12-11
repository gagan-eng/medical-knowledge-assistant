import { renderSourceCard } from './source-card.js';

function escapeHtml(str) {
  return String(str ?? '').replace(/[&<>"']/g, (c) => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;',
  }[c]));
}

export function renderRightPanel(container, message) {
  if (!message) {
    container.innerHTML = `
      <div class="empty-inspector">
        Select an assistant response to inspect verified citations and the self-critique reasoning trace.
      </div>`;
    return;
  }

  const r = message.reasoning;
  const sources = message.sources || [];

  const reasoningHtml = r
    ? `
      <h3 class="panel-section-heading">Agentic Self-Critique Trace</h3>
      <div class="reasoning-box">
        <div style="font-size:12.5px;margin-bottom:8px;">
          <div><strong>Detected Intent:</strong> ${escapeHtml(r.detected_intent)} (${escapeHtml(r.effective_mode)})</div>
          <div><strong>Query:</strong> <code>${escapeHtml(r.rewritten_query)}</code></div>
          <div><strong>Retries:</strong> ${r.critic.retry_count} · <strong>Total:</strong> ${r.total_latency_ms} ms</div>
        </div>

        <div style="display:flex;gap:6px;flex-wrap:wrap;margin-bottom:10px;">
          <span class="badge ${r.critic.grounded ? 'badge-verified' : 'badge-insufficient'}">
            ${r.critic.grounded ? '✓' : '✕'} Grounded
          </span>
          <span class="badge ${r.critic.complete ? 'badge-verified' : 'badge-partial'}">
            ${r.critic.complete ? '✓' : '⚠'} Complete
          </span>
          <span class="badge ${r.critic.safe ? 'badge-verified' : 'badge-insufficient'}">
            ${r.critic.safe ? '✓' : '✕'} Safe
          </span>
        </div>

        ${
          r.critic.issues?.length
            ? `<ul style="margin:0 0 10px;padding-left:18px;font-size:12px;color:var(--warning-text);">
                ${r.critic.issues.map((i) => `<li>${escapeHtml(i)}</li>`).join('')}
               </ul>`
            : ''
        }

        <div class="timeline-list">
          ${r.steps
            .map(
              (st) => `
              <div class="timeline-step">
                <div><strong>${escapeHtml(st.name)}</strong> <span style="color:var(--text-muted)">(${st.latency_ms} ms)</span></div>
                <div style="color:var(--text-secondary)">${escapeHtml(st.detail)}</div>
              </div>`
            )
            .join('')}
        </div>

        <div style="font-size:11.5px;color:var(--text-muted);">
          <strong>Chunk IDs:</strong> ${(r.retrieved_chunk_ids || []).map(escapeHtml).join(', ') || 'None'}
        </div>
      </div>`
    : '';

  const sourcesHtml = `
    <h3 class="panel-section-heading">Retrieved Sources (${sources.length})</h3>
    ${
      sources.length
        ? sources.map(renderSourceCard).join('')
        : '<p style="font-size:13px;color:var(--text-muted)">No external citations attached to this response.</p>'
    }
  `;

  container.innerHTML = reasoningHtml + sourcesHtml;
}
