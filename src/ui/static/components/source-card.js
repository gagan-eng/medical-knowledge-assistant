const TYPE_ICONS = {
  FDA: '🏛️ FDA',
  MedlinePlus: '🩺 MedlinePlus',
  PubMed: '🔬 PubMed',
  'Uploaded PDF': '📄 Uploaded PDF',
};

function escapeHtml(str) {
  return String(str).replace(/[&<>"']/g, (c) => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;',
  }[c]));
}

function highlightTerms(snippet, terms = []) {
  let safe = escapeHtml(snippet);
  for (const term of terms) {
    if (!term || term.length < 3) continue;
    const re = new RegExp(`(${term.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')})`, 'gi');
    safe = safe.replace(re, '<mark>$1</mark>');
  }
  return safe;
}

export function renderSourceCard(source) {
  const pct = Math.round((source.score || 0) * 100);
  const badge = TYPE_ICONS[source.source_type] || source.source_type;
  const pageHtml = source.page ? `<span class="badge badge-mode">p. ${source.page}</span>` : '';
  const linkHtml = source.url
    ? `<a href="${escapeHtml(source.url)}" target="_blank" rel="noopener noreferrer">Open original ↗</a>`
    : '';

  return `
    <article class="source-card" data-source-index="${source.index}">
      <div class="source-card-top">
        <span><strong>[${source.index}]</strong> ${badge}</span>
        <div>${pageHtml} <span>${pct}% match</span></div>
      </div>
      <div class="source-title">${escapeHtml(source.title)}</div>
      <div class="score-bar" aria-label="Relevance ${pct}%">
        <div class="score-fill" style="width:${pct}%"></div>
      </div>
      <p class="source-snippet">${highlightTerms(source.snippet, source.matched_terms)}</p>
      <div class="source-card-top">
        <code style="font-size:11px;color:var(--text-muted)">${escapeHtml(source.chunk_id)}</code>
        ${linkHtml}
      </div>
    </article>
  `;
}
