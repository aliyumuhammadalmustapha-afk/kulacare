# 12 — Fallback & Failure-Mode Design

> **Disclaimer:** Academic prototype — not for real patient care, not clinically validated.  
> **Scope tags:** **MUST** = Implemented in Week 1 · **SHOULD** = Implemented if schedule allows · **DESIGN** = Documented for production.

## Failure-Mode Matrix

| # | Failure Mode | Trigger | System Behaviour | What the User Sees | Scope |
|---|---|---|---|---|---|
| **F-01** | **Sync interrupted mid-upload / Server down / Render cold start** | Network drops, HTTP 5xx, or 30 s fetch timeout | Records remain `pending` in `outbox` (never marked `synced` until per-UUID server confirmation). Automatic retry with exponential backoff (`5s → 15s → 45s → 120s`, cap `5m`). | Top bar badge stays **`N waiting`** (or **`Sync paused — retrying`**). Manual **Sync Now** button remains available. Zero data loss. | **MUST** |
| **F-02** | **Duplicate or replayed sync batch** | Client retries after response dropped, or user taps Sync twice | Server checks client `UUIDv4` before insert. Existing UUIDs are skipped and returned as `already_synced`. Client marks them `synced`. | Badge transitions cleanly to **`All synced`**. No error shown; 0 duplicates created. | **MUST** |
| **F-03** | **Browser evicts local storage / Phone cleared or lost** | OS low-storage cleanup or factory reset | App calls `navigator.storage.persist()` on boot to request durable storage; encourages frequent sync when online. Synced data survives in PostgreSQL. | Settings shows storage persistence status + last sync time. Warning banner if `pending > 10` or unsynced `> 24h`. | **MUST** (`persist()` + badge) / **DESIGN** (auto-pull restore) |
| **F-04** | **Service Worker update fails or serves stale app** | Broken deploy or offline mid-update | Browser keeps previous active SW & `kulacare-shell-vN` cache intact. New SW only activates cleanly on reload (never mid-wizard). | App keeps working normally on last good version. When an update is ready, a non-blocking banner offers **"Update ready — Reload"**. | **MUST** (safe SW lifecycle) |
| **F-05** | **Rule file corrupted or missing** | Corrupt JSON parse or failed rule fetch | `triage-engine.js` validates schema (`version` + `rules[]`) before activating. Falls back to `last_good_rules` in IndexedDB, then precached `/static/rules/rules_v1.json`. | Non-blocking warning banner: *"Using last verified rule set (v1.0)."* Triage continues working offline. | **MUST** |
| **F-06** | **Optional ML model fails to load** | Missing/corrupt `ml_model_v1.json` (STRETCH) | Caught in `try/catch`; engine silently skips ML layer and runs deterministic WHO IMCI rules alone. | Normal triage result (no crash, no scary error). | **DESIGN** (STRETCH) |
| **F-07** | **Wrong phone clock** | Phone battery drained / manual clock drift | Client sends `recorded_at_device` + `device_time`; server stores `synced_at` (trusted server UTC). If `|device_time - server_time| > 15 min`, server flags clock skew in response/log. | Settings/Sync banner warns *"Phone date/time looks off — please check device clock."* History rules guard against future dates. | **MUST** (dual timestamps) / **SHOULD** (skew banner) |
| **F-08** | **Edit conflicts & duplicate patients across phones** | Same child registered on two offline phones | Append-only visits (no destructive overwrites) eliminate edit conflicts. Unique `device_code` prevents Patient Number collisions. Local fuzzy match warns on same phone (`SHOULD`); cross-phone dedup handled via admin merge later. | Local duplicate modal *"Possible existing patient found"* (`SHOULD`). | **MUST** (append-only + device code) / **SHOULD** (local fuzzy) / **DESIGN** (cross-phone merge) |
| **F-09** | **Interrupted wizard / Tab crash / Low storage** | Phone dies, accidental back/refresh, or `QuotaExceededError` | Wizard autosaves `drafts` store after every step. On reopen, Home displays **"Resume unfinished assessment"**. `QuotaExceededError` caught cleanly. | Resume card on Home screen; if storage is full, clear message: *"Device storage full — sync synced visits and free space."* | **MUST** (autosave draft) / **SHOULD** (quota warning) |
| **F-10** | **Token revoked / Session expired while offline** | Admin deactivates account; phone later reconnects | `/api/v1/sync/` returns `401`. Sync pauses **without deleting** pending outbox records; user is prompted to re-authenticate. | Banner: *"Session expired — please sign in again to sync pending records."* | **MUST** |

## Assumptions
- `localStorage` is **not** used for clinical data (too small, synchronous, easily cleared); all clinical records live exclusively in IndexedDB via Dexie.js.

## Open Questions
- None blocking. Ready for review alongside `13-test-plan-and-roadmap.md`.
