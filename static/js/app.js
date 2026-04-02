// ── GLOBAL HELPERS ────────────────────────────────────────────────

function getCurrentUser() {
  return JSON.parse(localStorage.getItem('current_user') || 'null');
}

function requireAuth() {
  const user = getCurrentUser();
  if (!user) { window.location.href = '/'; return null; }
  return user;
}

function showToast(msg, duration = 2800) {
  const existing = document.querySelector('.toast');
  if (existing) existing.remove();
  const t = document.createElement('div');
  t.className = 'toast';
  t.textContent = msg;
  document.body.appendChild(t);
  setTimeout(() => t.remove(), duration);
}

// ── SMART FETCH ───────────────────────────────────────────────────
// GET  — пробует сеть, при офлайне возвращает локальный кэш
// POST — пробует сеть, при офлайне сохраняет в очередь

async function apiFetch(path, opts = {}) {
  const method = (opts.method || 'GET').toUpperCase();

  if (method === 'GET' || method === 'PATCH' || method === 'DELETE' || method === 'PUT') {
    try {
      const r = await fetch(path, opts);
      if (!r.ok) throw new Error('HTTP ' + r.status);
      const data = await r.json();
      // Кэшируем GET ответы локально
      if (method === 'GET') {
        localStorage.setItem('cache_' + path, JSON.stringify({ data, ts: Date.now() }));
      }
      return data;
    } catch(err) {
      // При офлайне — возвращаем кэш для GET
      if (method === 'GET') {
        const cached = localStorage.getItem('cache_' + path);
        if (cached) {
          const { data } = JSON.parse(cached);
          return data;
        }
      }
      throw err;
    }
  }

  // POST — пробуем онлайн, при офлайне ставим в очередь
  if (method === 'POST') {
    try {
      const r = await fetch(path, opts);
      if (!r.ok) throw new Error('HTTP ' + r.status);
      return await r.json();
    } catch(err) {
      if (!navigator.onLine) {
        const payload = JSON.parse(opts.body || '{}');
        await SWineDB.queueRequest(path, payload);
        showToast('📡 Saved offline — will sync when connected');
        return { ok: true, offline: true };
      }
      throw err;
    }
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
  return d.toLocaleDateString('en-GB', { day:'2-digit', month:'2-digit', year:'numeric' });
}

// Показываем индикатор сети
document.addEventListener('DOMContentLoaded', () => {
  const badge = document.getElementById('networkBadge');
  if (badge) {
    badge.textContent = navigator.onLine ? '🌐 Online' : '📡 Offline';
    badge.style.color = navigator.onLine ? 'var(--green)' : 'var(--orange)';
  }
});

window.getCurrentUser = getCurrentUser;
window.requireAuth    = requireAuth;
window.showToast      = showToast;
window.apiFetch       = apiFetch;
window.getMedicines   = getMedicines;
window.formatDate     = formatDate;
