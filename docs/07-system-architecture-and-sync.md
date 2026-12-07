# 07 — System Architecture & Offline/Sync Design

> **Disclaimer:** Academic prototype — not for real patient care, not clinically validated.

## 1. High-Level Architecture

Django acts as the **delivery truck and central system of record**; the browser on the phone runs the entire field application locally using **Alpine.js + Dexie.js (IndexedDB) + Service Worker**.

```mermaid
flowchart LR
    subgraph Phone["Field Device (100% Offline PWA)"]
        UI["Static Shell + Alpine.js\n(/app/ + Hash Views)"]
        SW["Service Worker\n(Precached Shell, JS, CSS, JSON)"]
        RE["On-Device Triage Engine\n(rules_v1.json)"]
        IDB["IndexedDB via Dexie.js\n(patients, visits, referrals, outbox)"]
        SYNC["Sync Manager\n(Batch Upload + Backoff)"]
        UI --> RE
        UI --> IDB
        SW --> UI
        IDB --> SYNC
    end

    subgraph Server["Render Web Service (Django + DRF)"]
        API["REST API (/api/v1/)\nToken Auth + Idempotent Sync"]
        DASH["Supervisor Dashboard (/dashboard/)\nDjango Templates + Chart.js"]
        ADM["Django Admin (/admin/)\nClinics, Workers, Audit"]
        PG["PostgreSQL\n(System of Record)"]
        API --> PG
        DASH --> PG
        ADM --> PG
    end

    SYNC -- "HTTPS JSON + DRF Token\n(When Online)" --> API
    SUP["Supervisor / Admin\n(Desktop Browser)"] -- "HTTPS Session Auth" --> DASH
    SUP -- "HTTPS Session Auth" --> ADM
```

## 2. Django Project Structure (Lean for 1-Week Solo Dev)

```text
kulacare/
├── config/                 # settings.py, urls.py, wsgi.py
├── accounts/               # Custom User (email login, role, facility, device_code)
├── core/                   # Facility, Village, AuditLog, Django Admin customizations
├── clinical/               # Patient, Visit, Referral, RuleSetVersion
├── sync_api/               # DRF serializers & views (/api/v1/auth, /api/v1/sync, /api/v1/rules)
├── field_app/              # Serves static PWA shells (/app/, /app/login/, /sw.js, /manifest.json)
├── dashboard/              # Supervisor views (/dashboard/, /dashboard/workers/<id>/, /dashboard/referrals/)
├── static/
│   ├── css/kulacare.css    # Self-hosted mobile-first CSS (no build step)
│   ├── js/vendor/          # alpine.min.js, dexie.min.js, chart.umd.min.js
│   ├── js/app/             # db.js, i18n.js, triage-engine.js, sync.js, app.js
│   ├── i18n/en.json        # English UI dictionary
│   └── rules/rules_v1.json # WHO IMCI 2014 adapted rule set
└── docs/                   # Project documentation (00–13)
```

## 3. Service Worker Caching & Update Strategy

- **Scope:** Served from `/sw.js` with `Service-Worker-Allowed: /` (or root URL route) so it controls `/app/` and `/static/`.
- **Install (Precache):** On install, precaches a versioned cache `kulacare-shell-v1` containing:
  - `/app/`, `/app/login/`, `/manifest.json`
  - `/static/css/kulacare.css`
  - `/static/js/vendor/alpine.min.js`, `/static/js/vendor/dexie.min.js`
  - `/static/js/app/db.js`, `i18n.js`, `triage-engine.js`, `sync.js`, `app.js`
  - `/static/i18n/en.json`, `/static/rules/rules_v1.json`
- **Fetch Strategy:**
  - **Static shell & assets (`/app/`, `/static/`):** *Cache-First, fallback to Network* (instant offline startup).
  - **API calls (`/api/v1/`):** *Network-Only* (never cached by SW; offline persistence is handled explicitly in IndexedDB).
  - **Supervisor & Admin (`/dashboard/`, `/admin/`):** *Network-Only* (online-only portals).
- **Safe Update Strategy:**
  - Bump `CACHE_NAME` (`kulacare-shell-v2`) when deploying changes.
  - New SW installs in the background, waits (or prompts user *"Update ready — reload?"* when not mid-wizard), then deletes old caches on `activate`.
  - **Fallback:** If a new SW fails to install, the browser automatically retains the previous working SW and cache.

## 4. Offline-First Sync Protocol (Idempotent Push)

```mermaid
sequenceDiagram
    participant HW as Health Worker (PWA)
    participant IDB as IndexedDB (Dexie)
    participant API as Django DRF (/api/v1/sync/)
    participant PG as PostgreSQL

    HW->>IDB: Save Patient / Visit / Referral (UUIDv4)
    IDB->>IDB: Add entry to outbox (status = pending)
    Note over HW,API: Network reconnects or user taps "Sync Now"
    HW->>IDB: Read up to 50 pending outbox items
    HW->>API: POST /api/v1/sync/ (Token + batch_id + records[])
    API->>PG: Upsert/Insert idempotently by client UUID
    PG-->>API: Per-UUID result (created / already_synced / error)
    API-->>HW: 200 OK { results: [{uuid, status}], server_time }
    HW->>IDB: Mark confirmed UUIDs as synced; keep failed as pending
```

### Sync Ordering & Guarantees
1. **Dependency order in every batch:** `patients` → `visits` → `referrals` so foreign-key UUIDs always exist on the server before child records are inserted.
2. **Idempotency:** Every record is keyed by its phone-generated `UUIDv4`. If a batch is replayed after a dropped response, the server checks `UUID` existence, skips re-insertion, and returns `already_synced`.
3. **Never mark synced early:** Client updates `outbox.status = 'synced'` **only** after receiving explicit per-UUID confirmation from the server.
4. **Backoff & timeouts:** 30-second fetch timeout (tolerates 2G + Render cold start); exponential backoff on retry (`5s → 15s → 45s → 120s`, capped at 5 min) plus manual **"Sync Now"** button.
5. **Clock-skew awareness:** Every synced visit records both `recorded_at_device` (phone clock) and `synced_at_server` (trusted server clock) so grossly wrong phone clocks are visible to supervisors.

## 5. Assumptions
- Week-1 sync is **one-way push** (phone → server) for clinical records, plus **login/bootstrap pull** (server → phone) for facility, villages, device code, and active `rules_v1.json`.
- `django-cors-headers` is not needed if the PWA and API share the same Render origin, but will be configured cleanly for local dev safety.

## 6. Open Questions
- None blocking. Ready for review alongside `08-database-design.md`.
