# 05 — Use Case Specifications & User Flows

> **Disclaimer:** Academic prototype — not for real patient care, not clinically validated.

## 1. Core Demo Flow (End-to-End)

```mermaid
flowchart LR
    A["UC0: Online Login\n(Email + Password)"] --> B["Cache App Shell,\nRules & Profile"]
    B --> C["Go Offline"]
    C --> D["UC1: Register Patient\n(UUID + KAT-D1-00001)"]
    D --> E["UC3: 4-Step Child\nAssessment Wizard"]
    E --> F["UC4: On-Device Triage\n(Red + Why? + Referral)"]
    F --> G["Save to IndexedDB\n& Outbox (Pending)"]
    G --> H["Go Online -> UC6\nIdempotent Sync"]
    H --> I["UC7/UC10: Supervisor Dashboard\n& Worker Detail Page"]
```

## 2. Field App Use Cases (Health Worker — Mobile PWA)

| UC | Name | Scope | Precondition | Primary Flow | Key Offline / Exception Paths |
|---|---|---|---|---|---|
| **UC0** | First-Time Setup & Login | MUST | Internet available once; account provisioned in Django Admin | 1. Open `/app/login`. 2. Enter **email + password**. 3. Server validates and returns API token, facility, villages, device code (`D1`), and `rules_v1.json`. 4. App stores bundle in IndexedDB + Service Worker caches shell. 5. Redirects to Home. | Invalid credentials → inline error. Network down on first login → "Internet required for first-time setup." |
| **UC1** | Register Patient | MUST | Logged in (offline OK) | 1. Tap **New Patient**. 2. Enter name, DOB or age (months), sex, village, caregiver name, optional phone. 3. *(SHOULD)* Duplicate check runs against local IndexedDB. 4. Tap **Save** → generates `UUIDv4` + `FACILITY-DEVICE-COUNTER`, saves locally, queues in outbox. | Duplicate match found *(SHOULD)* → warn with matching patient card ("Use existing" or "Create anyway"). Missing required field → inline validation. |
| **UC1b** | Find Patient | MUST (basic) / SHOULD (fuzzy) | Logged in (offline OK) | 1. Open **Patients** tab. 2. Type Patient Number, name, caregiver, or village. 3. Local IndexedDB filters results instantly. 4. Tap patient → Patient Detail (start assessment or view history). | No match → prompt "Register new patient" with search text prefilled. |
| **UC2** | Switch Language | MUST (i18n shell) | Any field screen | 1. Tap language button (`EN`) in persistent top bar. 2. Modal shows **English (Active)** and Hausa, Yoruba, Igbo, Pidgin marked **"Coming soon"**. 3. Closing modal preserves 100% of current form state. | Future languages swap `i18n` dictionary in memory without page reload. |
| **UC3** | Guided Sick-Child Assessment | MUST | Patient selected (offline OK) | 1. Check age: if `< 2 months`, trigger immediate **Red** young-infant guard. 2. **Step 1:** Vitals (weight kg, temp °C, resp. rate /min). 3. **Step 2:** General Danger Signs (4 binary toggles). 4. **Step 3:** Symptoms (Cough/Breathing, Diarrhoea, Fever — structured chips/toggles). 5. **Step 4:** Review summary → tap **Run Triage**. | App closes mid-wizard → autosaved draft in IndexedDB prompts "Resume assessment?" on reopen. |
| **UC4** | Triage Result, Override & Referral | MUST | Wizard submitted (offline OK) | 1. On-device rule engine evaluates `rules_v1.json`. 2. Displays **Green / Yellow / Red** banner (color + icon + word), **"Why?"** (fired rules & values), suggested next steps, and `rule_set_version`. 3. Optional **Override** (requires reason). 4. For Red (or any visit), tap **Create Referral Note** → pick destination & notes. 5. Save visit (+ referral) to IndexedDB & outbox. | Rule JSON corrupted → fall back to last known good cached rule set and show warning banner. |
| **UC5** | Review Patient History | SHOULD | Patient has ≥1 local visit | 1. Open Patient Detail → **History** tab. 2. View chronological visits (level badge, date, temp, weight), open referrals, and any **History Alerts** (repeat fever, falling weight, unfinished Red referral). | No prior visits → "First visit on this device." |
| **UC6** | Automatic & Manual Sync | MUST | Pending items in outbox | 1. Top bar badge shows `N waiting`. 2. On reconnect (or tap **Sync Now**), app sends pending patients, visits, and referrals in batches to `/api/v1/sync/`. 3. Server confirms per UUID; client marks confirmed items `synced` and updates badge to `All synced`. | Server down / Render cold start → timeout & retry with exponential backoff; items remain `pending`. Duplicate send → server returns `already_synced`, no duplicates. |

## 3. Supervisor & Admin Use Cases (Desktop — Online Only)

| UC | Name | Scope | Precondition | Primary Flow |
|---|---|---|---|---|
| **UC7** | Track Clinic Activity | MUST (CSV = SHOULD) | Logged in as Supervisor/Admin | Open `/dashboard/`. Filter by clinic, village, date range, or triage level. View KPI cards, Chart.js triage & village charts, last-synced timestamps per worker, and *(SHOULD)* export anonymised CSV. |
| **UC8** | Outbreak Alerts | STRETCH | Scheduled job active | Dashboard highlights village + symptom spikes above rolling baseline. |
| **UC9** | Monitor Referrals | SHOULD | Logged in as Supervisor/Admin | Open Referrals list, filter by status, and update status (`Sent → Received / Completed / Not arrived`) with audit trail. |
| **UC10** | Manage Clinics & Health Workers | MUST | Logged in as Admin/Supervisor | Manage Facilities, Villages, and Health Workers in `/admin/`. Click any Health Worker in `/dashboard/workers/<id>/` to see their clinic, villages, counts by triage level & village, and every triage visit they performed. |

## 4. Traceability Matrix (UC → FR → Screen → Data Tables)

| UC | Functional Requirements | Screens (see Doc 06) | IndexedDB Stores (Phone) | PostgreSQL Tables (Server) |
|---|---|---|---|---|
| **UC0** | FR-001 – FR-005 | `S-01` Login, `S-09` Settings | `session`, `meta`, `rules` | `accounts_user`, `core_facility`, `core_village`, `authtoken_token` |
| **UC1 / UC1b** | FR-006 – FR-010 | `S-03` Patients, `S-04` Register Patient, `S-05` Patient Detail | `patients`, `outbox` | `clinical_patient` |
| **UC2** | FR-011 – FR-012 | All Field Screens (Top Bar Modal) | `meta` (`locale`) | N/A (static `en.json`) |
| **UC3** | FR-013 – FR-015 | `S-06` Assessment Wizard (4 steps) | `drafts`, `patients` | N/A (persisted on UC4) |
| **UC4** | FR-016 – FR-020, FR-023 | `S-07` Triage Result & Referral | `visits`, `referrals`, `rules`, `outbox` | `clinical_visit`, `clinical_referral`, `core_auditlog` |
| **UC5** | FR-021 – FR-022 | `S-05` Patient Detail (History tab), `S-07` History Alerts | `visits`, `referrals` | `clinical_visit`, `clinical_referral` |
| **UC6** | FR-024 – FR-028 | `S-08` Sync Queue, Top Bar Badge | `outbox`, `patients`, `visits`, `referrals` | `clinical_patient`, `clinical_visit`, `clinical_referral`, `sync_batchlog` |
| **UC7 / UC8 / UC9** | FR-030, FR-032 – FR-034 | `D-01` Supervisor Dashboard, `D-03` Referrals | N/A | `clinical_visit`, `clinical_referral`, `core_facility`, `core_village` |
| **UC10** | FR-029, FR-031 | `D-02` Health Worker Detail, `D-04` Django Admin | N/A | `accounts_user`, `core_facility`, `core_village`, `clinical_visit`, `core_auditlog` |

## 5. Assumptions
- A Health Worker only views patients registered on their own device in week 1 (cross-device patient pull is out of scope).
- The same email/password user model serves Field Workers, Supervisors, and Admins, gated by `role`.

## 6. Open Questions
- None blocking. Ready for review alongside `06-ui-ux-design.md`.
