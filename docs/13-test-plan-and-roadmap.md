# 13 — Test Plan & 7-Day Build Roadmap (with Cut Line)

> **Disclaimer:** Academic prototype — not for real patient care, not clinically validated.

## 1. Test Plan

### A. Automated Tests (Must Pass Before Demo)
| Area | Test Cases | Tool |
|---|---|---|
| **Triage Rule Engine** | 1. `< 2 months` → `RED` (`AGE-001`) · 2. Any General Danger Sign → `RED` (`GDS-001..005`) · 3. Cough + stridor → `RED` (`RSP-001`) · 4. Cough + fast breathing (`2–11m ≥50`, `12–59m ≥40`) → `YELLOW` (`RSP-003`) · 5. Diarrhoea `≥2` severe signs → `RED` (`DIA-001`) · 6. Fever + stiff neck → `RED` (`FEV-001`) · 7. No danger signs/mild cough → `GREEN` (`DEF-001`) · 8. Corrupted JSON fallback works | Simple Node/browser test harness (or Django test verifying JSON schema + JS runner) |
| **Auth & RBAC API** | Email+password login returns token + `device_code` + villages; invalid creds → `401`; deactivated user → `401/403`; Health Worker blocked from `/dashboard/` (`403`) | Django `APITestCase` |
| **Sync Idempotency** | Batch upload (`patient → visit → referral`) creates 1 of each; replaying identical batch returns `already_synced` and creates **0 duplicates**; worker cannot spoof another facility/worker | Django `APITestCase` |
| **Dashboard & Worker Detail** | `/dashboard/` renders counts accurately; `/dashboard/workers/<id>/` lists worker's clinic, villages, counts by triage level & village, and anonymised Patient Numbers | Django `TestCase` |

### B. Manual Demo Rehearsal Checklist (Offline → Online)
1. **Fresh install:** Open `/app/login/` on Chrome (DevTools mobile `390×844`), sign in with seeded Health Worker email + password, verify Service Worker active & `All synced`.
2. **Go Offline:** Toggle DevTools Network → **Offline**. Reload `/app/` — confirm instant load with **Offline** pill.
3. **Register Patient:** Create child (e.g., 14 months), confirm `KAT-D1-00001` generated, top bar shows `1 waiting`.
4. **Run Assessment & Red Triage:** Complete 4-step wizard with a danger sign (e.g., convulsions + fever 38.9°C), confirm **RED** banner (color + icon + word), **"Why?"** fired rules, `imci-child-2014-v1.0` badge, and create a **Referral Note**. Confirm `3 waiting` (patient + visit + referral).
5. **Go Online & Sync:** Toggle Network → **Online**. Watch automatic sync (or tap **Sync Now**) transition to **`All synced`**.
6. **Verify Dashboard:** Open `/dashboard/` and `/dashboard/workers/<id>/` in a second tab as Supervisor/Admin → confirm the new Red visit and referral appear immediately under that worker with counts updated.

---

## 2. 7-Day Build Roadmap (Solo Django Developer)

| Day | Focus | Concrete Deliverables | Exit Gate (Done = ...) |
|---|---|---|---|
| **Day 1** | **Docs & Django Foundation** | Finish & approve `/docs` (`00`–`13`); initialize Django project (`config`, `accounts`, `core`, `clinical`, `sync_api`, `field_app`, `dashboard`); custom Email User model; run initial migrations + seed command (1 clinic, 3 villages, 2 workers, 1 supervisor) | `python manage.py runserver` works; `/admin/` manages Facilities, Villages, and Health Workers |
| **Day 2** | **Backend Sync API & Tests** | Build `/api/v1/auth/login/`, `/api/v1/auth/logout/`, `/api/v1/bootstrap/`, `/api/v1/sync/` (idempotent UUID push), `/api/v1/health/`; audit logging on login & overrides; write & pass DRF API tests | All API + idempotency automated tests green |
| **Day 3** | **PWA Shell, IndexedDB & i18n** | Vendor `alpine.min.js`, `dexie.min.js`, `chart.umd.min.js`; build `kulacare.css` (Section 4 tokens, mobile-first), `manifest.json`, `sw.js`, `en.json`, `db.js`, `i18n.js`; build Login (`S-01`), Home (`S-02`), Patients (`S-03`), Register (`S-04`), Settings (`S-09`) | Login online → go Offline → reload → register patient offline → persists in IndexedDB |
| **Day 4** | **Assessment Wizard, Rule Engine & Referral** | Author `static/rules/rules_v1.json` (WHO IMCI 2014 table from Doc 10) + `triage-engine.js` (with fallback); build 4-step Wizard (`S-06`) with draft autosave & `<2m` guard; build Triage Result + "Why?" + Override + Referral Note (`S-07`) | Offline assessment produces accurate Green/Yellow/Red + fired rules + referral note |
| **Day 5** | **Offline Sync Queue & Supervisor Dashboard** | Build `sync.js` (batch upload, backoff, top-bar badge) + Sync Queue screen (`S-08`); build Supervisor Dashboard (`D-01` with Chart.js) + **Health Worker Detail page (`D-02`)** | **Full MUST demo sequence works end-to-end locally!** |
| **Day 6** | **SHOULD Polish & Hardening** | *(Only after Day 5 exit gate passes)* Add in priority order: (1) Fuzzy patient search + duplicate warning, (2) Patient History timeline + 3 History Rules, (3) Referral status updates (`D-03`), (4) CSV export, (5) Printable QR patient card | All built SHOULD items tested without breaking MUST |
| **Day 7** | **Render Deployment, Testing & Demo Prep** | Deploy to Render (Web Service + PostgreSQL + WhiteNoise static files); run `check --deploy`; pre-seed demo data; run full Offline→Online rehearsal on live HTTPS URL; finalize report diagrams | Live Render URL passes full 6-step demo rehearsal |

---

## 3. Cut Line (If You Fall Behind Schedule)

**Rule:** Never compromise the **MUST demo slice** or **Render deployment**. Drop in this exact order if time gets tight:

1. **Drop first (Cut 1):** All STRETCH items (ML model, outbreak alerts, LLM summaries, QR scanner, adult/maternal checkups).
2. **Drop second (Cut 2):** Printable QR patient card & CSV export (`SHOULD`).
3. **Drop third (Cut 3):** Referral status management page `D-03` (use Django Admin inline status dropdown instead).
4. **Drop fourth (Cut 4):** History-aware triage rules & fuzzy duplicate warning (keep basic search + patient detail).
5. **NEVER CUT (Hard Floor):** Email login → Offline PWA reload → Patient Registration (`KAT-D1-00001`) → Sick-Child Wizard → On-Device WHO IMCI Triage (`Red` + "Why?") → Referral Note → Idempotent Sync → Supervisor Dashboard + Health Worker Detail Page → Deployed on Render.

## 4. Assumptions
- WhiteNoise will serve static files on Render cleanly without needing S3/external object storage.
- Local development uses SQLite or local PostgreSQL; production on Render uses Render Managed PostgreSQL via `dj-database-url`.

## 5. Open Questions
- Once you approve these final three documents (`11`, `12`, `13`), **all planning docs are complete** and we are ready to start **Day 1 implementation** (scaffolding the Django project in `C:\Users\Khalifa Aliyu\desktop\kulacare`).
