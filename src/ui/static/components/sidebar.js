function groupSessionsByDate(sessions) {
  const now = new Date();
  const todayStr = now.toDateString();
  const yest = new Date(now);
  yest.setDate(now.getDate() - 1);
  const yestStr = yest.toDateString();

  const groups = { Today: [], Yesterday: [], Earlier: [] };
  for (const s of sessions) {
    const d = new Date(s.updated_at).toDateString();
    if (d === todayStr) groups.Today.push(s);
    else if (d === yestStr) groups.Yesterday.push(s);
    else groups.Earlier.push(s);
  }
  return groups;
}

export function renderSessions(container, sessions, activeId, handlers) {
  container.innerHTML = '';
  if (!sessions.length) {
    container.innerHTML = `<div style="padding:8px;font-size:12.5px;color:var(--text-muted)">No conversations yet.</div>`;
    return;
  }

  const groups = groupSessionsByDate(sessions);
  for (const [label, items] of Object.entries(groups)) {
    if (!items.length) continue;
    const grpEl = document.createElement('div');
    grpEl.className = 'session-group-label';
    grpEl.textContent = label;
    container.appendChild(grpEl);

    for (const s of items) {
      const row = document.createElement('div');
      row.className = `session-item${s.id === activeId ? ' active' : ''}`;
      row.tabIndex = 0;

      const titleSpan = document.createElement('span');
      titleSpan.className = 'session-title-text';
      titleSpan.textContent = s.title;

      const actions = document.createElement('div');
      actions.className = 'item-actions';

      const renameBtn = document.createElement('button');
      renameBtn.className = 'icon-btn';
      renameBtn.textContent = '✎';
      renameBtn.title = 'Rename';
      renameBtn.onclick = (e) => {
        e.stopPropagation();
        const next = prompt('Rename conversation:', s.title);
        if (next && next.trim()) handlers.onRename(s.id, next.trim());
      };

      const delBtn = document.createElement('button');
      delBtn.className = 'icon-btn';
      delBtn.textContent = '🗑';
      delBtn.title = 'Delete';
      delBtn.onclick = (e) => {
        e.stopPropagation();
        handlers.onDelete(s.id);
      };

      actions.append(renameBtn, delBtn);
      row.append(titleSpan, actions);
      row.onclick = () => handlers.onSelect(s.id);
      container.appendChild(row);
    }
  }
}

export function renderDocuments(container, documents, onDeleteDoc) {
  container.innerHTML = '';
  if (!documents.length) {
    container.innerHTML = `<div style="padding:8px;font-size:12.5px;color:var(--text-muted)">Drop a PDF to add clinical documents.</div>`;
    return;
  }

  for (const doc of documents) {
    const row = document.createElement('div');
    row.className = 'doc-item';

    const name = document.createElement('span');
    name.className = 'doc-name-text';
    name.title = `${doc.filename} (${doc.chunk_count} chunks)`;
    name.textContent = `📄 ${doc.filename}`;

    const del = document.createElement('button');
    del.className = 'icon-btn';
    del.textContent = '✕';
    del.title = 'Remove document';
    del.onclick = () => onDeleteDoc(doc.id);

    row.append(name, del);
    container.appendChild(row);
  }
}
