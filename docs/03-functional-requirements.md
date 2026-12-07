# 03 — Functional Requirements

> **Disclaimer:** Academic prototype — not for real patient care, not clinically validated.  
> **Priorities:** **M** = MUST (Week-1 demo), **S** = SHOULD, **T** = STRETCH.

## 1. Authentication, Setup & Offline Shell

| ID | UC | Priority | Requirement |
|---|---|---|---|
| **FR-001** | UC0 | M | The system shall authenticate Health Workers, Supervisors, and Admins via **email and password** over HTTPS. |
| **FR-002** | UC0 | M | On first online login to the field app, the server shall return an API auth token, the worker's assigned facility, village list, a unique **device code** (e.g., `D1`), and the active versioned triage rule set JSON. |
| **FR-003** | UC0 | M | The field app shall persist the authenticated session, user profile, rule set, and language file (`en.json`) locally in IndexedDB/Cache Storage so subsequent launches work **100% offline**. |
| **FR-004** | UC0 | M | The field app shall be installable as a **PWA** (Web App Manifest + Service Worker) and render all field screens from cached static shells without network access. |
| **FR-005** | UC0 | M | The field app shall allow the Health Worker to log out explicitly, clearing the local auth token while warning if unsynced records remain in the outbox. |

## 2. Patient Registration & Lookup

| ID | UC | Priority | Requirement |
|---|---|---|---|
| **FR-006** | UC1 | M | The field app shall allow offline registration of a patient with: full name, date of birth or age in months, sex, village (selected from facility's village list), caregiver name (required for children), and optional phone number. |
| **FR-007** | UC1 | M | On registration, the field app shall generate a hidden client-side **UUIDv4** and a human-readable **Patient Number** formatted as `FACILITY-DEVICE-COUNTER` (e.g., `KAT-D2-00017`) using a locally persisted monotonic counter. |
| **FR-008** | UC1b | M | The field app shall allow offline patient search by Patient Number, patient name, caregiver name, or village. |
| **FR-009** | UC1 / UC1b | S | The field app shall perform offline **fuzzy name matching** (handling spelling variants such as *Abdulahi/Abdullahi*) and display a duplicate warning before saving a new patient. |
| **FR-010** | UC1 | S | The field app shall display a printable Patient ID summary card containing the Patient Number and an offline-generated QR code. |

## 3. Internationalization (i18n) & Language Switcher

| ID | UC | Priority | Requirement |
|---|---|---|---|
| **FR-011** | UC2 | M | All field-app UI labels, prompts, and triage explanations shall be loaded via i18n keys from `en.json` (no hardcoded UI strings in application logic). |
| **FR-012** | UC2 | M | A persistent top-bar language selector shall display **English (Active)** and list Hausa, Yoruba, Igbo, and Pidgin as **"Coming soon"** without losing form state when opened. |

## 4. Guided Sick-Child Assessment & On-Device Triage

| ID | UC3 | M | The field app shall provide a 4-step offline assessment wizard for **sick children aged 2–59 months**: (1) Measurements & Vitals (age/weight/temp/respiratory rate), (2) General Danger Signs, (3) Core Symptoms (Cough/Difficult Breathing, Diarrhoea, Fever), and (4) Review. |
|---|---|---|---|
| **FR-013a** | UC3 | M | If the selected patient is **under 2 months old**, the app shall immediately trigger a **Red** safety banner stating that the young-infant protocol is out of prototype scope and urgent clinical referral is required. |
| **FR-014** | UC3 | M | All vitals and symptoms shall be captured as **structured fields/codes** using minimal-typing controls (chips, toggles, steppers, numeric inputs); free text is allowed only for optional notes/override reasons. |
| **FR-015** | UC3 | M | The wizard shall autosave draft answers to IndexedDB after each step so an accidental reload or browser crash resumes without losing data. |
| **FR-016** | UC4 | M | On wizard submission, the field app shall evaluate the local versioned **WHO IMCI 2014 JSON rule set** entirely on the phone and assign a **Green, Yellow, or Red** triage level. |
| **FR-017** | UC4 | M | The triage result screen shall display: (a) color + icon + word banner, (b) **"Why?"** listing every rule that fired and the patient value that triggered it, (c) suggested next steps ("possible conditions to consider"), and (d) the `rule_set_version` used. |
| **FR-018** | UC4 | M | The Health Worker shall be able to **override** the suggested triage level, provided they select or enter a mandatory override reason; both the system level and final overridden level shall be saved. |
| **FR-019** | UC4 | M | For any visit (and prominently for **Red** results), the Health Worker shall be able to generate and save a structured **Referral Note** (destination facility, urgency, summary of fired danger signs/symptoms, pre-referral notes). |
| **FR-020** | UC4 | M | Every saved visit shall include a client-generated UUIDv4, patient UUID, health worker ID, facility ID, village ID, structured measurements/symptoms, `rule_set_version`, triage level, fired rule IDs, override metadata, and device timestamp. |

## 5. Patient History & History-Aware Triage

| ID | UC | Priority | Requirement |
|---|---|---|---|
| **FR-021** | UC5 | S | The field app shall display a patient's local **visit history timeline** showing past triage levels, dates, key vitals (weight/temp), and any open referrals. |
| **FR-022** | UC5 | S | The on-device triage engine shall evaluate **history rules** against the patient's prior local visits (repeat fever ≥3 visits in 14 days, falling weight, unfinished prior Red referral) and display triggered patterns in a **"History Alerts"** panel. |
| **FR-023** | UC4 | T | If an optional offline ML risk model JSON is present, it may only *raise* the triage level or add advisory notes; it shall **never** downgrade a rule-based Red. |

## 6. Offline Outbox & Sync

| ID | UC | Priority | Requirement |
|---|---|---|---|
| **FR-024** | UC6 | M | All newly created patients, visits, and referrals shall be written to IndexedDB and queued in a local **sync outbox** with status `pending`. |
| **FR-025** | UC6 | M | A persistent top bar shall display an **Online / Offline** pill and a sync badge (`N waiting` / `Syncing...` / `All synced` / `Sync error`). |
| **FR-026** | UC6 | M | When connectivity is detected (or when the user taps **Sync Now**), the field app shall upload pending records in batches to the Django REST sync API using token auth. |
| **FR-027** | UC6 | M | The Django sync API shall process records **idempotently by UUID** (re-uploading an existing UUID updates nothing / returns `already_synced` without creating duplicates) and return per-record confirmation before the client marks records `synced`. |
| **FR-028** | UC6 | M | On network failure or server timeout, the client shall keep records in `pending` status and retry with exponential backoff. |

## 7. Supervisor Dashboard & Django Admin (Online)

| ID | UC | Priority | Requirement |
|---|---|---|---|
| **FR-029** | UC10 | M | Customized **Django Admin** shall allow Admins to create and manage Facilities, Villages, Health Worker accounts (with assigned facility/villages and device codes), and view audit logs. |
| **FR-030** | UC7 | M | The **Supervisor Dashboard** shall display KPI cards and Chart.js visualizations: total visits, visits by triage level (Green/Yellow/Red), visits by clinic/village, and each worker's last-synced timestamp. |
| **FR-031** | UC10 | M | Admins/Supervisors shall be able to open a **Health Worker Detail page** showing the worker's clinic, assigned villages, summary counts by triage level and village, and a table of every triage visit they have synced (using anonymised Patient Numbers). |
| **FR-032** | UC9 | S | The Supervisor Dashboard / Admin shall list referrals and allow Supervisors/Admins to update referral status (`Sent`, `Received`, `Completed`, `Not arrived`). |
| **FR-033** | UC7 | S | The Supervisor Dashboard shall provide a **CSV export** of filtered triage visits (anonymised Patient Numbers). |
| **FR-034** | UC8 | T | A scheduled server job shall flag unusual symptom spikes per village as **Outbreak Alerts** on the dashboard. |

## 8. Assumptions
- Each Health Worker is assigned to one primary Facility and one or more Villages within that Facility.
- Health Worker accounts are provisioned by an Admin in Django Admin (no public self-signup).

## 9. Open Questions
- None blocking. Ready for review alongside `04-non-functional-requirements.md`.
