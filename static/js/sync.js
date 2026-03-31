// ── BACKGROUND SYNC ──────────────────────────────────────────────────────────
// Replays queued offline POST requests when connection is restored.

async function flushPendingQueue() {
  const pending = await SWineDB.dbGetAll('pending');
  if (!pending.length) return;

  console.log(`[Sync] Flushing ${pending.length} queued requests...`);
  for (const item of pending) {
    try {
      const r = await fetch(item.endpoint, {
        method:  'POST',
        headers: { 'Content-Type': 'application/json' },
        body:    JSON.stringify(item.payload),
      });
      if (r.ok) {
        await SWineDB.dbDelete('pending', item.id);
        console.log(`[Sync] ✓ synced id=${item.id}`);
      }
    } catch (err) {
      console.warn(`[Sync] ✗ failed id=${item.id}:`, err);
      break; // stop if still offline
    }
  }
}

// Run on every reconnect
window.addEventListener('online', () => {
  console.log('[Sync] Back online – syncing…');
  flushPendingQueue().then(() => showToast('✅ Данные синхронизированы'));
});

// Also try on load (might already be online after brief outage)
window.addEventListener('load', () => {
  if (navigator.onLine) flushPendingQueue();
});

window.flushPendingQueue = flushPendingQueue;
