export async function fetchHealth() {
  const res = await fetch('/api/health');
  if (!res.ok) throw new Error('Health endpoint unreachable');
  return res.json();
}

export async function fetchModels() {
  const res = await fetch('/api/models');
  if (!res.ok) throw new Error('Failed to load Ollama models');
  return res.json();
}

export async function selectModel(model) {
  const res = await fetch('/api/models/select', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ model }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: 'Failed to switch model' }));
    throw new Error(err.detail || 'Failed to switch model');
  }
  return res.json();
}

export async function listSessions() {
  const res = await fetch('/api/sessions');
  return res.json();
}

export async function getSession(sessionId) {
  const res = await fetch(`/api/sessions/${encodeURIComponent(sessionId)}`);
  if (!res.ok) throw new Error('Failed to load session');
  return res.json();
}

export async function renameSession(sessionId, title) {
  await fetch(`/api/sessions/${encodeURIComponent(sessionId)}`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ title }),
  });
}

export async function deleteSession(sessionId) {
  await fetch(`/api/sessions/${encodeURIComponent(sessionId)}`, { method: 'DELETE' });
}

export async function listDocuments() {
  const res = await fetch('/api/documents');
  return res.json();
}

export async function uploadDocument(file) {
  const form = new FormData();
  form.append('file', file);
  const res = await fetch('/api/upload', { method: 'POST', body: form });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: 'Upload failed' }));
    throw new Error(err.detail || 'Upload failed');
  }
  return res.json();
}

export async function deleteDocument(docId) {
  await fetch(`/api/documents/${encodeURIComponent(docId)}`, { method: 'DELETE' });
}

export async function submitFeedback(payload) {
  await fetch('/api/feedback', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
}

export async function streamChat({ sessionId, message, mode, signal, onEvent }) {
  const res = await fetch('/api/chat/stream', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ session_id: sessionId, message, mode }),
    signal,
  });

  if (!res.ok || !res.body) {
    throw new Error(`Server error (${res.status}). Start Ollama with: ollama serve`);
  }

  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = '';

  while (true) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });

    const blocks = buffer.split('\n\n');
    buffer = blocks.pop() || '';

    for (const block of blocks) {
      let eventName = 'message';
      let dataRaw = '';
      for (const line of block.split('\n')) {
        if (line.startsWith('event: ')) eventName = line.slice(7).trim();
        else if (line.startsWith('data: ')) dataRaw += line.slice(6);
      }
      if (dataRaw) {
        onEvent(eventName, JSON.parse(dataRaw));
      }
    }
  }
}
