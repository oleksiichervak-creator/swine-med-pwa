// ── GLOBAL HELPERS ────────────────────────────────────────────────────────────

function getCurrentUser() {
  return JSON.parse(localStorage.getItem('current_user') || 'null');
}

function requireAuth() {
  const user = getCurrentUser();
  if (!user) { window.location.href = '/'; return null; }
  return user;
}

function showToast(msg, duration = 2500) {
  const existing = document.querySelector('.toast');
  if (existing) existing.remove();
  const t = document.createElement('div');
  t.className = 'toast';
  t.textContent = msg;
  document.body.appendChild(t);
  setTimeout(() => t.remove(), duration);
}

// Smart fetch: tries online first, falls back to queue + local cache
async function apiFetch(path, opts = {}) {
  try {
    const r = await fetch(path, opts);
    if (!r.ok) throw new Error('HTTP ' + r.status);
    return await r.json();
  } catch (err) {
    if (!navigator.onLine && opts.method === 'POST') {
      // queue for later sync
      await SWineDB.queueRequest(path, JSON.parse(opts.body || '{}'));
      showToast('📡 Сохранено офлайн, синхронизируется позже');
      return { ok: true, offline: true };
    }
    throw err;
  }
}

async function getMedicines() {
  try {
    const data = await apiFetch('/api/medicines');
    localStorage.setItem('medicines_cache', JSON.stringify(data));
    return data;
  } catch {
    return JSON.parse(localStorage.getItem('medicines_cache') || '[]');
  }
}

function formatDate(dateStr) {
  if (!dateStr) return '';
  const d = new Date(dateStr);
  return d.toLocaleDateString('ru-RU', { day: '2-digit', month: '2-digit', year: 'numeric' });
}

window.getCurrentUser = getCurrentUser;
window.requireAuth    = requireAuth;
window.showToast      = showToast;
window.apiFetch       = apiFetch;
window.getMedicines   = getMedicines;
window.formatDate     = formatDate;
