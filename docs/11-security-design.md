# 11 — Security Design & Threat Model

> **Disclaimer:** Academic prototype — not for real patient care, not clinically validated.  
> **Scope tags:** **W1** = Implemented in the 7-day build · **DESIGN** = Documented architecture for production/future phase.

## 1. NDPA 2023 (Nigeria Data Protection Act) Alignment

| Principle | KulaCare Approach | Status |
|---|---|---|
| **Lawful Basis & Consent** | Registration form includes a visible verbal-consent confirmation checkbox/notice explaining that visit data is recorded for care & clinic reporting. | W1 |
| **Data Minimization** | Only structured fields required for under-5 triage are collected; optional phone number; Supervisor Dashboard & Worker Detail display **anonymised Patient Numbers** (`KAT-D1-00001`) rather than patient names on summary/analytics views. | W1 |
| **Data Residency (Honest Disclosure)** | Prototype is hosted on **Render (US/EU regions)**, which does **not** meet Nigerian in-country data residency for real health data. Production deployment must migrate PostgreSQL + Django to a Nigeria-resident or NDPA-compliant sovereign cloud host. | DESIGN (Disclosed) |
| **LLM De-identification** | If optional server-side LLM summaries are added later, all direct identifiers (name, phone, caregiver name) are stripped before any external API call; LLM is never used for triage. | DESIGN |

## 2. Roles & Least Privilege (RBAC)

| Role | Access Scope | Auth Mechanism | Status |
|---|---|---|---|
| **Health Worker** | Field PWA (`/app/`) + `/api/v1/sync/` & `/api/v1/bootstrap/` scoped strictly to their own `facility` and `villages`. Cannot access `/dashboard/` or `/admin/`. | Email + Password → DRF Token | W1 |
| **Supervisor** | Read-only `/dashboard/` & `/dashboard/workers/<id>/` scoped to their assigned Facility/LGA + referral status updates (`SHOULD`). | Email + Password → Django Session | W1 |
| **Admin** | Full Django Admin (`/admin/`) + Supervisor Dashboard + Audit Log review. | Email + Password → Django Session (`is_staff`) | W1 |

## 3. Authentication, Sessions & Device Security

- **Login (`DEC-005`):** Email + password hashed via Django's default **PBKDF2-SHA256** (or Argon2). No plaintext passwords stored anywhere.
- **Token handling on phone (W1):** On first online login, Django issues a DRF Token stored in IndexedDB (`session` store) so offline-queued syncs succeed without CSRF cookie expiry.
- **Lockout & Rate Limiting (W1):** DRF throttling limits `/api/v1/auth/login/` to **10 requests/min per IP** and `/api/v1/sync/` to **30 requests/min per user**. *(DESIGN: account-level 5-attempt lockout with 15-min cooldown via `django-axes`.)*
- **Auto-lock (DESIGN / SHOULD):** Configurable inactivity timer (e.g., 15 min) prompting re-entry of password offline (verified against a salted Web Crypto hash) without clearing unsynced outbox data.
- **Remote deactivation for lost phones (W1 server / DESIGN push):** Admin sets `user.is_active = False` and deletes their DRF Token in Django Admin. The next time the lost device connects online, `/api/v1/sync/` returns `401 Unauthorized` and the PWA wipes its local token/session. *(Honest limit: an offline device cannot be remotely wiped until it reconnects.)*

## 4. Transport & Browser Storage Security

- **Transport (W1):** HTTPS enforced in production on Render (`SECURE_SSL_REDIRECT = True`, `SESSION_COOKIE_SECURE = True`, `CSRF_COOKIE_SECURE = True`, `SECURE_HSTS_SECONDS`).
- **On-device storage — Honest Limit:** Browser IndexedDB cannot provide hardware-backed encryption against an attacker with physical access to an unlocked phone (any JS key stored in the browser can be extracted from DevTools). **Practical mitigations:** (1) require Android OS screen lock (PIN/biometric), (2) sync frequently so sensitive data does not linger unsynced, (3) explicit **Log Out** wipes local session/token, (4) never store passwords in IndexedDB.
- **API & Web Hardening (W1):**
  - CSRF protection enabled on all Django session views (`/admin/`, `/dashboard/`).
  - `/api/v1/` uses Token Auth (stateless, exempt from CSRF cookie attacks); strict DRF serializers validate every field, UUID, and facility ownership.
  - Same-origin hosting on Render avoids overly permissive CORS (`CORS_ALLOW_ALL_ORIGINS` is **never** enabled).

## 5. Audit Logging (W1)

`core_auditlog` records append-only events (`actor`, `action`, `target_type`, `target_id`, `metadata`, `created_at`) for:
- User logins & logouts
- Triage overrides (`system_triage_level` vs `final_triage_level` + `override_reason`)
- Referral status updates
- Admin edits to Facilities, Villages, and Health Worker accounts/deactivations

## 6. Short Threat Model

| Threat | Impact | Mitigation | Status |
|---|---|---|---|
| **Lost / stolen phone** | Local patient records exposed; unauthorized sync | OS screen lock; Admin revokes token + deactivates user (blocks sync & wipes session on reconnect); frequent sync | W1 (server revocation) + DESIGN (auto-lock) |
| **Shared email/password** | Loss of accountability on triage & overrides | Unique account + unique `device_code` per worker; Worker Detail audit view surfaces anomalous volume | W1 |
| **Malicious insider (worker)** | Falsifying visits or downgrading Red triages | Append-only visits; both `system_triage_level` and `final_triage_level` stored; overrides require reason and appear in Audit Log + Worker Detail | W1 |
| **Tampered local data / replay** | Spoofed worker ID, fake triage, duplicate rows | Server derives `health_worker` & `facility` from token (never trusts client ID); strict serializer validation; UUID idempotency + `sync_batchlog` | W1 |
| **Stolen API token** | Unauthorized API sync calls | HTTPS-only transport; token scoped to single Health Worker role (no admin/dashboard access); instant server-side revocation | W1 |

## 7. Assumptions
- Prototype demo uses synthetic/fictional patient records only — **no real patient PII** will be entered during development or university grading.

## 8. Open Questions
- None blocking. Ready for review alongside `12-fallbacks-and-resilience.md` and `13-test-plan-and-roadmap.md`.
