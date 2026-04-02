// ── BACKGROUND SYNC ──────────────────────────────────────────────
// Сохраняет POST запросы офлайн и отправляет при появлении сети

async function flushPendingQueue() {
  let pending = [];
  try { pending = await SWineDB.dbGetAll('pending'); } catch(e) { return; }
  if (!pending.length) return;

  console.log(`[Sync] Flushing ${pending.length} queued requests...`);
  let synced = 0;

  for (const item of pending) {
    try {
      const r = await fetch(item.endpoint, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(item.payload),
      });
      if (r.ok) {
        await SWineDB.dbDelete('pending', item.id);
        synced++;
      }
    } catch(err) {
      console.warn(`[Sync] still offline, stopping`);
      break;
    }
  }

  if (synced > 0) {
    showToast(`✅ Synced ${synced} record(s) to server`);
    // Обновить страницу если открыта
    setTimeout(() => window.location.reload(), 1500);
  }
}

// При появлении интернета — синхронизируем
window.addEventListener('online', () => {
  console.log('[Sync] Back online!');
  showToast('🌐 Back online — syncing...');
  setTimeout(flushPendingQueue, 1000);
});

// При загрузке страницы — проверяем очередь
window.addEventListener('load', () => {
  if (navigator.onLine) flushPendingQueue();
});

// Показываем статус сети в шапке если есть элемент
window.addEventListener('online',  () => updateNetworkBadge(true));
window.addEventListener('offline', () => updateNetworkBadge(false));

function updateNetworkBadge(online) {
  const badge = document.getElementById('networkBadge');
  if (!badge) return;
  badge.textContent = online ? '🌐 Online' : '📡 Offline';
  badge.style.color = online ? 'var(--green)' : 'var(--orange)';
}

window.flushPendingQueue = flushPendingQueue;
