# 01 — Understanding Summary, Assumptions & Clinical Source Proposal

> **Disclaimer:** KulaCare is an **academic prototype — not for real patient care and not clinically validated**.

## 1. Project Summary

**KulaCare** is an **offline-first Progressive Web App (PWA)** and **online Django supervisor platform** designed for rural primary health care (PHC) posts in Nigeria.

- **Field App (Health Workers — CHW / CHEW / JCHEW):** Runs 100% offline in a mobile browser after first-time online login. Guides the worker through patient registration and a structured sick-child symptom assessment, evaluates **versioned JSON clinical rules directly on the device**, displays an explainable **Green / Yellow / Red** triage result with optional override and referral note, saves records to **IndexedDB (Dexie.js)** with client-generated UUIDs, and syncs idempotently to Django when online.
- **Supervisor Dashboard & Admin (LGA / State — Online):** Django Admin for managing clinics, villages, and health workers, plus a Chart.js dashboard showing clinic activity, triage breakdowns, referral tracking, and a **per-worker detail view** (clinic, villages, every triage performed, counts by level and village).

## 2. Non-Negotiable Architecture Rules

1. **Offline-first:** Every field screen works with zero connectivity.
2. **On-device triage:** Rules run in the browser from versioned JSON; never on the server.
3. **Rules as safety floor:** Future ML/AI may only *raise* severity or add advice, never lower a rule-based Red.
4. **Explainability:** Every triage result lists the exact rules that fired and why.
5. **Client UUIDs & idempotent sync:** Records are append-mostly; duplicate uploads never create duplicate rows.
6. **Structured data only:** Vitals and symptoms are stored as typed fields/codes (enabling history comparison).
7. **Rule-set versioning:** Every visit stores the exact `rule_set_version` that produced its triage.

## 3. Approved Clinical Source (Sick Child Under 5)

| Aspect | Specification |
|---|---|
| **Primary Source** | **WHO *Integrated Management of Childhood Illness (IMCI) Chart Booklet* (2014)**, ISBN `978-92-4-150682-3` |
| **Operational Context** | **Nigeria National Standing Orders for CHOs/CHEWs/JCHEWs** (NPHCDA / CHPRBN, 2024 revision), which embeds IMCI algorithms |
| **V1 Clinical Scope** | **Sick Child aged 2 months to 59 months**: (1) General Danger Signs, (2) Cough or Difficult Breathing, (3) Diarrhoea, (4) Fever *(High Malaria Risk branch)* |
| **Infants `< 2 months`** | Out of v1 rule scope; if age `< 2 months` is entered, the app immediately flags **Red — Urgent Referral Required (Young Infant protocol not included in prototype)** |
| **Validation Status** | Every rule in `docs/10-triage-rules-spec.md` will cite the exact WHO IMCI 2014 section/table and be marked **"student-adapted, not clinically validated."** |

## 4. Confirmed User Decisions (from Step 1 Q&A)

- **Project path:** `C:\Users\Khalifa Aliyu\desktop\kulacare`
- **Auth:** **Email + Password** (replaces PIN; offline session persisted after first online login).
- **Patient Number:** `FACILITY-DEVICE-COUNTER` (e.g., `KAT-D2-00017`, no check character).
- **Language switcher (v1):** English (`en.json`) active; Hausa, Yoruba, Igbo, Pidgin shown as *"Coming soon"*.
- **UI baseline:** Built from Section 4 specs (mobile-first, responsive for both laptop demo and Android phone).
- **Referral updates & QR:** Admin/Supervisor updates referral status manually first; QR patient card deferred to SHOULD/STRETCH.

## 5. Assumptions

1. Local Python and Django environment is already working on the developer's laptop.
2. Hosting uses **Render Free Tier** (web service + managed PostgreSQL); cold starts (30–60s after 15 min idle) and 30-day DB expiry will be accounted for in sync retry logic and demo prep.
3. No Node.js build pipeline will be introduced; CSS (lightweight local CSS / Tailwind prebuilt or custom CSS tokens) and JS (`alpine.min.js`, `dexie.min.js`) will be vendored locally in `static/` so the Service Worker caches 100% of assets offline.
4. For week 1, history rules (SHOULD) evaluate visits stored locally on the same device.

## 6. Open Questions

1. **Django version:** Do you have a preferred Django version already installed (e.g., Django 4.2 LTS or 5.x), or should we check and pin whatever is in your environment when we start building?
2. **Render tier confirmation:** Confirming Render Free Tier is fine for the demo (or let me know if you are using a paid tier).
