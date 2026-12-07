# 04 — Non-Functional Requirements

> **Disclaimer:** Academic prototype — not for real patient care, not clinically validated.

## 1. Measurable Quality Targets

| ID | Category | Target | Verification Method |
|---|---|---|---|
| **NFR-001** | **Offline Availability** | **100%** of field-app routes (`/app/`, patients, assessment wizard, triage result, sync queue, settings) load and function with zero network after first login. | Chrome DevTools → Network: Offline + hard reload test. |
| **NFR-002** | **App Shell Size** | Total precached field-app shell (HTML + vendored JS/CSS + `en.json` + `rules_v1.json`) **≤ 500 KB** gzipped (ideal for 2G/3G first load). | DevTools Network transfer size on first visit. |
| **NFR-003** | **Field App Load Time** | Cached offline shell interactive in **≤ 1.5 s**; on-device triage rule evaluation completes in **≤ 100 ms** on a low-end Android profile (4x CPU throttle). | Lighthouse / DevTools Performance (4x CPU throttle). |
| **NFR-004** | **Sync Reliability & Idempotency** | **0 duplicate** records when the same sync payload is submitted twice; partial batch failures return per-record status so succeeded items aren't lost and failed items retry. | Automated DRF API idempotency & partial-failure tests. |
| **NFR-005** | **Sync Payload Efficiency** | JSON sync batch size capped at **≤ 50 records / request** (typically `< 50 KB`) with **30 s** client timeout to tolerate 2G latency and Render Free Tier cold starts. | Sync client unit test & throttled Slow 3G test. |
| **NFR-006** | **Accessibility & Field Usability** | Body font **≥ 16 px** (Inter / system sans fallback); touch targets **≥ 48×48 px**; primary CTA buttons **≥ 56 px** height; WCAG AA contrast (`≥ 4.5:1`); triage colors **always paired with icon + text label** (colorblind-safe & sunlight-readable). | Responsive viewport (`360×800`) + contrast check. |
| **NFR-007** | **Responsiveness** | Field app renders without horizontal scroll from **360 px** (low-end Android) up to **1440 px** (laptop demo); Supervisor Dashboard usable at **≥ 1024 px** (and gracefully scrollable on tablet). | Viewport testing at 360px, 768px, 1280px. |
| **NFR-008** | **Security & Transport** | **HTTPS** enforced in production (`SECURE_SSL_REDIRECT`, `HSTS`, `Secure` cookies); passwords hashed with Django PBKDF2/Argon2; API sync endpoints require valid DRF Token + role check; rate-limiting applied on login & sync endpoints. | Django `check --deploy` + API auth/permission tests. |
| **NFR-009** | **Privacy & Data Minimization (NDPA 2023 alignment)** | Dashboard charts and worker detail lists show **anonymised Patient Numbers** (no patient names on aggregate views); audit log records logins, triage overrides, and admin changes; NDPA data-residency limitation of Render US/EU hosting explicitly disclosed. | Code & template review; security doc (`11-security-design.md`). |
| **NFR-010** | **Data Integrity & Crash Recovery** | Every patient/visit/referral has a client UUIDv4; wizard drafts autosave on every step; IndexedDB requests `navigator.storage.persist()` where supported to reduce browser eviction risk. | Mid-wizard tab-close + reopen test. |
| **NFR-011** | **Clinical Rule Maintainability** | Triage rules live solely in versioned JSON (`rules_v1.json`) decoupled from JS code; adding/updating a rule requires **0 changes** to evaluation engine code; every visit stores `rule_set_version`. | Rule engine unit test with mock `rules_v2.json`. |
| **NFR-012** | **i18n Maintainability** | **0 hardcoded** user-facing strings in field-app JS logic; adding a new language (e.g., `ha.json`) requires adding a JSON file and registering it in the language list—no UI rewrite. | Static grep check on field-app JS/templates. |
| **NFR-013** | **Code Simplicity (Solo Dev)** | Zero Node/Webpack build step; field JS split into small, clearly commented modules (`db.js`, `i18n.js`, `triage-engine.js`, `sync.js`, `app.js`). | Repo structure & code review. |

## 2. Browser & Environment Support

| Target | Minimum Supported |
|---|---|
| **Mobile Field Browser** | Chrome for Android 90+ (IndexedDB, Service Worker, Cache API, `crypto.randomUUID` with fallback) |
| **Demo / Supervisor Browser** | Chrome / Edge / Firefox (latest 2 versions) |
| **Server Runtime** | Python 3.10+, Django 4.2+ / 5.x, Django REST Framework, PostgreSQL 14+ (SQLite allowed for local unit tests only; PostgreSQL on Render) |

## 3. Assumptions
- Render Free Tier cold-start latency (30–60 s after 15 min idle) is outside application control; `NFR-005` handles it via retry/backoff and pre-warming before live demos.
- On-device browser storage (IndexedDB) cannot provide hardware-backed encryption against a rooted/unlocked phone; practical mitigations (device OS lock, short session expiry, logout-wipe) are detailed in `11-security-design.md`.

## 4. Open Questions
- None blocking. Ready for review before creating `05-use-cases-and-flows.md` and `06-ui-ux-design.md`.
