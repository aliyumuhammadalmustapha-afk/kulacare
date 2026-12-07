/**
 * KulaCare Offline Sync Manager
 * Pushes pending patients -> visits -> referrals in batches (max 50) to /api/v1/sync/.
 * Never marks records synced until server confirms each UUID. Retries with backoff.
 */
(function (window) {
  "use strict";

  let syncing = false;
  let backoffMs = 5000;
  let retryTimer = null;

  async function getPendingCount() {
    return await window.KulaDB.db.outbox.where("status").anyOf(["pending", "error"]).count();
  }

  async function syncNow(onStatusChange) {
    if (syncing || !navigator.onLine) return { skipped: true };

    const session = await window.KulaDB.getSession();
    if (!session || !session.token) return { skipped: true };

    const pendingItems = await window.KulaDB.db.outbox
      .where("status")
      .anyOf(["pending", "error"])
      .limit(50)
      .toArray();

    if (pendingItems.length === 0) {
      if (onStatusChange) onStatusChange({ state: "idle", pending: 0 });
      return { synced: 0 };
    }

    syncing = true;
    if (onStatusChange) onStatusChange({ state: "syncing", pending: pendingItems.length });

    try {
      const patients = [];
      const visits = [];
      const referrals = [];

      for (const item of pendingItems) {
        if (item.entity_type === "patient") {
          const rec = await window.KulaDB.db.patients.get(item.entity_id);
          if (rec) patients.push(rec);
        } else if (item.entity_type === "visit") {
          const rec = await window.KulaDB.db.visits.get(item.entity_id);
          if (rec) visits.push(rec);
        } else if (item.entity_type === "referral") {
          const rec = await window.KulaDB.db.referrals.get(item.entity_id);
          if (rec) referrals.push(rec);
        }
      }

      const controller = new AbortController();
      const timeoutId = setTimeout(() => controller.abort(), 30000); // 30s for 2G / Render cold start

      const res = await fetch("/api/v1/sync/", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Token ${session.token}`,
        },
        body: JSON.stringify({
          batch_id: window.KulaDB.generateUUID(),
          device_time: new Date().toISOString(),
          patients,
          visits,
          referrals,
        }),
        signal: controller.signal,
      });
      clearTimeout(timeoutId);

      if (res.status === 401 || res.status === 403) {
        // Fallback F-10: pause sync without deleting outbox records
        if (onStatusChange) {
          onStatusChange({
            state: "auth_expired",
            pending: pendingItems.length,
            message: "Session expired — please sign in again to sync pending records.",
          });
        }
        return { authExpired: true };
      }

      if (!res.ok) {
        throw new Error(`Server returned HTTP ${res.status}`);
      }

      const data = await res.json();
      const confirmedIds = new Set();
      const errorMap = {};

      for (const group of ["patients", "visits", "referrals"]) {
        for (const r of (data.results && data.results[group]) || []) {
          if (r.status === "created" || r.status === "already_synced") {
            confirmedIds.add(r.id);
          } else {
            errorMap[r.id] = typeof r.detail === "string" ? r.detail : JSON.stringify(r.detail);
          }
        }
      }

      // Update IndexedDB only for server-confirmed UUIDs
      await window.KulaDB.db.transaction(
        "rw",
        window.KulaDB.db.outbox,
        window.KulaDB.db.patients,
        window.KulaDB.db.visits,
        window.KulaDB.db.referrals,
        async () => {
          for (const item of pendingItems) {
            if (confirmedIds.has(item.entity_id)) {
              await window.KulaDB.db.outbox.update(item.seq, { status: "synced", last_error: "" });
              const table =
                item.entity_type === "patient"
                  ? window.KulaDB.db.patients
                  : item.entity_type === "visit"
                  ? window.KulaDB.db.visits
                  : window.KulaDB.db.referrals;
              await table.update(item.entity_id, { sync_status: "synced" });
            } else if (errorMap[item.entity_id]) {
              await window.KulaDB.db.outbox.update(item.seq, {
                status: "error",
                retry_count: (item.retry_count || 0) + 1,
                last_error: errorMap[item.entity_id],
              });
            }
          }
        }
      );

      backoffMs = 5000; // reset backoff on success
      const remaining = await getPendingCount();
      if (onStatusChange) {
        onStatusChange({
          state: remaining > 0 ? "partial" : "idle",
          pending: remaining,
          clockSkewWarning: Boolean(data.clock_skew_warning),
          lastSyncedAt: data.server_time,
        });
      }
      return { synced: confirmedIds.size, remaining };
    } catch (err) {
      // Exponential backoff (5s -> 15s -> 45s -> 120s -> cap 300s)
      const remaining = await getPendingCount();
      if (onStatusChange) {
        onStatusChange({
          state: "error",
          pending: remaining,
          message: `Sync paused (${err.message || "network error"}) — will retry automatically.`,
        });
      }
      clearTimeout(retryTimer);
      retryTimer = setTimeout(() => syncNow(onStatusChange), backoffMs);
      backoffMs = Math.min(backoffMs * 3, 300000);
      return { error: err.message };
    } finally {
      syncing = false;
    }
  }

  window.KulaSync = { syncNow, getPendingCount };
})(window);
