# 06 — UI/UX Design Document

> **Disclaimer:** Academic prototype — not for real patient care, not clinically validated.  
> **Design Posture:** Calm, trustworthy, sunlight-readable, minimal typing, mobile-first (`360px`+) and responsive for laptop demo.

## 1. Visual Design Tokens (Aligned with Section 4 Specs)

| Token | Value | Usage |
|---|---|---|
| `--color-primary` | `#0F766E` (Deep Teal) | Primary actions, active nav, top bar accent |
| `--color-primary-hover` | `#115E59` | Button hover/pressed states |
| `--color-bg` | `#F8FAF9` (Soft Off-White) | Page background (reduces glare in bright sunlight) |
| `--color-surface` | `#FFFFFF` | Cards, form panels, modals |
| `--color-text` | `#0F172A` (Slate 900) | Primary text (high contrast `> 12:1`) |
| `--color-text-muted` | `#475569` (Slate 600) | Secondary labels, timestamps (`> 6:1`) |
| `--triage-green` | `#16A34A` (bg `#DCFCE7`, text `#14532D`) | **Green — Home Care** (paired with ✓ check icon) |
| `--triage-yellow` | `#CA8A04` (bg `#FEF9C3`, text `#713F12`) | **Yellow — Clinic Treatment** (paired with ⚠ triangle icon) |
| `--triage-red` | `#DC2626` (bg `#FEE2E2`, text `#7F1D1D`) | **Red — Urgent Referral** (paired with ⛔ / ✚ alert icon) |

## 2. Typography, Spacing & Accessibility Rules

- **Font family:** `Inter`, falling back to `system-ui, -apple-system, sans-serif` (no blocking external font requests offline; optional local subset or system sans fallback).
- **Minimum body text:** `16px` (`1rem`), line-height `1.5`.
- **Touch targets:** All interactive controls (chips, toggles, nav tabs, inputs) **≥ `48px` height/width**.
- **Primary buttons:** **≥ `56px` height**, full-width on mobile, clear high-contrast label.
- **Colorblind & sunlight rule:** Triage results **never** rely on color alone — always display **Color + SVG Icon + Bold Word** (`RED • URGENT REFERRAL`, `YELLOW • TREAT AT CLINIC`, `GREEN • HOME CARE`).
- **Prototype notice:** Subtle persistent footer/banner inside Settings & Triage Result: *"Academic prototype — not clinically validated."*

## 3. Field App Chrome & Navigation

- **Persistent Top Bar (`56px`):**
  - Left: KulaCare wordmark / Back arrow on sub-screens
  - Right: `[🌐 EN]` language button · `[● Online / ○ Offline]` pill · `[↻ N waiting]` sync status badge (tappable → opens Sync Queue)
- **Persistent Bottom Nav (`64px`, 4 tabs):**
  1. **Home** (`S-02`)
  2. **Patients** (`S-03`)
  3. **Sync** (`S-08`)
  4. **Settings** (`S-09`)
- **Responsive wrapper on laptop:** Field app centers cleanly in a max-width `480px` mobile frame on desktop (or fills `100%` on mobile), so it looks crisp during a laptop demo and feels native on Android.

## 4. Minimal-Typing Input Components

| Data Type | UI Control | Example |
|---|---|---|
| Yes / No danger signs | Large 2-button toggle (`Yes` / `No`, `48px+` tall, clear active border) | Convulsions, Unable to drink/breastfeed |
| Symptom selection | Multi-select tappable **Chips** (`48px` min height) | Cough, Fast breathing, Diarrhoea, Fever |
| Numeric vitals | `inputmode="decimal"` / `inputmode="numeric"` + `−` / `+` steppers | Weight (`kg`), Temp (`°C`), Resp. rate (`/min`) |
| Duration (days) | Quick-pick chips (`1–2d`, `3–6d`, `7–13d`, `14d+`) + stepper | Cough duration, Diarrhoea duration, Fever duration |
| Village / Destination | Dropdown or large tappable radio cards (pre-loaded from facility) | Village selection |

## 5. Screen Inventory

### A. Field App Screens (Offline PWA — Static Shells + Alpine.js)

| ID | Screen | Route / View | Purpose & Key Elements | Priority |
|---|---|---|---|---|
| **S-01** | Login | `/app/login/` | Email + password inputs, "Sign In" (`56px`), offline warning if no cached session, prototype disclaimer | MUST |
| **S-02** | Home | `/app/` | Worker greeting + facility name, big **"New Assessment"** CTA, **"Register Patient"** CTA, today's local visit count, pending sync card, resume-draft banner if a draft exists | MUST |
| **S-03** | Patients List | `/app/#patients` | Search bar (Number / Name / Caregiver / Village), patient cards (Name, Patient Number, Age, Village), FAB / top button for **New Patient** | MUST |
| **S-04** | Register Patient | `/app/#register` | Minimal form (Name, DOB or Age in months, Sex toggle, Village select, Caregiver name, optional phone); *(SHOULD)* duplicate warning modal before save; shows generated `FACILITY-DEVICE-COUNTER` | MUST |
| **S-05** | Patient Detail | `/app/#patient/<uuid>` | Patient summary card (Patient Number, Age, Village, Caregiver), **"Start Sick-Child Assessment"** primary CTA, *(SHOULD)* **History** timeline & printable QR ID card button | MUST (History = SHOULD) |
| **S-06** | Assessment Wizard | `/app/#assess/<uuid>` | 4-step progress bar (`1. Vitals → 2. Danger Signs → 3. Symptoms → 4. Review`), Back/Next (`56px`), autosave indicator, `<2 months` instant Red guard banner | MUST |
| **S-07** | Triage Result & Referral | `/app/#result/<visit_uuid>` | Traffic-light banner (Color+Icon+Word), **"Why?"** expandable/visible card listing fired rules & values, *(SHOULD)* **History Alerts** card, Suggested Next Steps, `rule_set_version` badge, **Override** drawer (mandatory reason), **Create Referral Note** form, **Done / Back Home** | MUST |
| **S-08** | Sync Queue | `/app/#sync` | Summary counts (`Pending`, `Synced`, `Failed`), **"Sync Now"** button (`56px`), list of queued patients/visits/referrals with status pills and last error message if any | MUST |
| **S-09** | Settings | `/app/#settings` | Worker profile (Name, Email, Facility, Device Code), active `rule_set_version`, storage usage & persistence status, **Log Out** (warns if unsynced items exist), prototype disclaimer | MUST |

### B. Supervisor & Admin Screens (Online Django Templates + Chart.js)

| ID | Screen | Route | Purpose & Key Elements | Priority |
|---|---|---|---|---|
| **D-01** | Supervisor Dashboard | `/dashboard/` | Filter bar (Facility, Village, Triage Level, Date range), KPI cards (Total Visits, Red/Yellow/Green counts, Referrals), Chart.js bar/doughnut charts, Workers table (clickable → `D-02`, showing last synced), *(SHOULD)* CSV export button | MUST |
| **D-02** | Health Worker Detail | `/dashboard/workers/<id>/` | Worker name, clinic, assigned villages, KPI counts by triage level & village, full table of every triage visit performed (anonymised Patient Number, date, triage level, override flag, fired rule count, village) | MUST |
| **D-03** | Referrals Monitor | `/dashboard/referrals/` | Table of referrals with status badge (`Sent`, `Received`, `Completed`, `Not arrived`) and inline status update control | SHOULD |
| **D-04** | Django Admin | `/admin/` | Customized admin for Facilities, Villages, Health Workers (with device codes), Visits (read-only audit view), and Audit Logs | MUST |

## 6. Language Handling (i18n Architecture)

- Every field-app string uses a flat dot-key in `/static/i18n/en.json` (e.g., `t('wizard.step2.title')`, `t('triage.red.label')`).
- Alpine.js exposes a global `$store.i18n.t(key)` helper loaded at boot from cached JSON.
- The top-bar language button opens a lightweight modal:
  - `English` — **Active**
  - `Hausa`, `Yoruba`, `Igbo`, `Nigerian Pidgin` — disabled with **"Coming soon"** pill.
- Because the modal only updates `$store.i18n.locale` in memory without reloading the page, future language switching preserves all in-progress form fields automatically (UC2).

## 7. Assumptions
- Icons use lightweight inline SVGs (zero external icon font CDN calls, 100% offline-safe).
- CSS uses a single self-hosted stylesheet (`static/css/kulacare.css`) built with clean CSS custom properties for zero build-step overhead and tiny precache size (`< 25 KB`).

## 8. Open Questions
- None blocking. Ready for review before creating **07 — System Architecture & Offline/Sync Design** and **08 — Database Design (PostgreSQL + IndexedDB)**.
