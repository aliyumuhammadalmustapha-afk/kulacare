# 02 — Product Requirements Document (PRD)

> **Disclaimer:** Academic prototype — not for real patient care, not clinically validated.

## 1. Product Goal & Problem Statement

Rural Nigerian primary health posts often lack doctors, reliable mobile networks, and consistent electricity. Frontline health workers (CHWs/CHEWs/JCHEWs) rely on dense English paper manuals and registers, creating delays in spotting danger signs and losing visibility at the LGA/State level.

**KulaCare** replaces paper triage registers with a **100% offline-capable mobile web app (PWA)** that guides a health worker through a structured sick-child assessment, produces an instant explainable **Green / Yellow / Red** triage result with referral notes, and automatically syncs records to an **online Django supervisor dashboard** when connectivity returns.

## 2. Target Users

| User Group | Role in System | Primary Device & Connectivity |
|---|---|---|
| **Health Worker** (CHW / CHEW / JCHEW) | Registers patients, conducts guided triage, creates referrals, reviews local history, syncs records | Low-end Android smartphone (or responsive laptop view for demo); **offline-first** |
| **Supervisor** (LGA / State officer) | Monitors clinic activity, triage counts, village breakdowns, referrals, worker activity | Desktop/laptop browser; **online-only** |
| **Admin** | Manages clinics, villages, health worker accounts, device codes, and audits | Desktop/laptop browser (Django Admin); **online-only** |
| **Patients & Caregivers** | Indirect beneficiaries (never operate the app) | N/A |

## 3. Scope Split (7-Day Build Realistic Plan)

### MUST — Core Demo Slice (Ship-blocker)
Must work end-to-end for the live demo: *go offline → register patient → run sick-child assessment → get Red result with "Why?" → create referral note → go online → verify record on Supervisor Dashboard and Health Worker Detail page.*

- **Auth & Setup (UC0):** Online email + password login, server assigns facility + device code + API token, caches app shell and rules for offline use.
- **Installable Offline PWA:** Web manifest + Service Worker caching all static shells, vendored JS/CSS, `en.json`, and `rules_v1.json`.
- **Patient Registration & Lookup (UC1 / UC1b basic):** Register patient (name, DOB/age, sex, village, caregiver name, optional phone), auto-generate `FACILITY-DEVICE-COUNTER` Patient Number + UUID, save to IndexedDB, basic local search by number/name/village.
- **i18n Foundation (UC2 partial):** All UI text loaded from `en.json`; persistent top-bar language button showing English active + Hausa/Yoruba/Igbo/Pidgin as *"Coming soon"*.
- **Guided Sick-Child Assessment (UC3):** 4-step wizard for **children aged 2–59 months** (Vitals & Measurements → General Danger Signs → Symptoms: Cough/Breathing, Diarrhoea, Fever → Review), with `<2 months` auto-Red guard. Minimal typing (chips, toggles, steppers, number inputs) + draft autosave.
- **Offline Rule-Based Triage & Referral (UC4):** On-device JSON rule engine (WHO IMCI 2014 adapted), Green/Yellow/Red result screen with **"Why?"** (fired rules + thresholds), optional health-worker **override with mandatory reason**, and **referral note** creation.
- **Offline Outbox & Idempotent Sync (UC6):** Persistent Online/Offline pill + sync status badge (`N waiting` / `Syncing` / `All synced`), manual & automatic sync on reconnect, UUID-based idempotent Django REST sync endpoint.
- **Django Admin & Supervisor Dashboard (UC7, UC10):** Customized Django Admin for clinics, villages, and health workers; Supervisor Dashboard with total visits, triage-level breakdown (Chart.js), last-synced timestamps, and a **Health Worker Detail page** (clinic, villages, every triage performed, counts by triage level and village).

### SHOULD — High-Value Additions (Build if Days 5–6 stay on track)
- **Fuzzy Patient Search & Duplicate Warning (UC1/UC1b):** Spelling-tolerant matching (e.g., *Abdulahi / Abdullahi*) before saving a new patient.
- **Patient History Timeline (UC5):** View past visits, vitals trend, and open referrals on the phone.
- **History-Aware Triage Rules (2–3 rules):** Repeat fever (3+ visits in 14 days), falling weight, and unresolved prior Red referral — displayed in a **"History Alerts"** panel.
- **Referral Status Tracking (UC9):** Supervisor/Admin updates referral status (`Sent → Received / Completed / Not arrived`) in Dashboard/Admin.
- **CSV Export (UC7):** Export filtered visit records from the Supervisor Dashboard.
- **Printable Patient ID Card with QR Code:** Generate on-screen/printable card with Patient Number + QR code.

### STRETCH — Only if All MUST + SHOULD Are Verified
- Offline explainable ML risk score (scikit-learn exported to JSON; safety-floor rule enforced).
- Server-side outbreak anomaly detection alerts (UC8).
- De-identified LLM visit summary (server-side, never used for triage).
- Camera QR code scanning for patient lookup.
- Additional checkup types (pregnant woman, adult).

### OUT OF SCOPE (Documented as Future Work Only)
- Hausa, Yoruba, Igbo, and Pidgin clinical translations.
- Voice input / speech-to-text.
- DHIS2 / national HMIS integration.
- Cross-clinic real-time patient lookup across devices.
- Young infant (`0–2 months`) full IMCI clinical protocol.
- Native Android/iOS app store distribution.

## 4. Success Metrics (Prototype & Demo)

| Metric | Target | How Verified |
|---|---|---|
| **Offline completeness** | 100% of field screens load & complete a full visit with network disabled | Chrome DevTools Offline mode + reload test |
| **Triage determinism & safety** | 100% of test cases match WHO IMCI 2014 JSON rules; every result shows fired rules | Automated JS/Python unit tests on rule engine |
| **Sync idempotency** | Re-sending the same sync batch 2x creates **0 duplicate** patients, visits, or referrals | Django API automated test |
| **End-to-end demo latency** | Offline visit → online sync → visible on Dashboard & Worker Detail in `< 5s` (warm server) | Live demo rehearsal |
| **Responsiveness** | Usable at `360px` mobile width with `>= 48px` touch targets and `>= 16px` body text | Mobile viewport audit |

## 5. Assumptions
- Supervisor Dashboard uses anonymised Patient Numbers (no full patient names on summary charts) to align with data minimization.
- All MUST features are built and verified before starting any SHOULD item.

## 6. Open Questions
- None blocking for moving to `03-functional-requirements.md` and `04-non-functional-requirements.md`.
