# 00 — Decision Log (Running)

> **Project:** KulaCare (Offline-First Rural Primary Care Decision Support PWA)  
> **Status:** Active — updated whenever an architectural, clinical, scope, or security decision is made.

| ID | Date | Decision | Reasoning | Options Rejected |
|---|---|---|---|---|
| DEC-001 | 2026-11-24 | **Project path:** `C:\Users\Khalifa Aliyu\desktop\kulacare` with docs in `/docs` | Clean standalone project directory on Desktop as requested. | Placing files directly on Desktop root. |
| DEC-002 | 2026-11-24 | **Stack:** Django + DRF + PostgreSQL + Django Admin + Chart.js; Field PWA in Django-served static shells + Vanilla JS + Alpine.js + Dexie.js (IndexedDB) + Service Worker | Fits solo Django developer, zero Node build step, 100% offline capable in a browser. | Templates-only field app (breaks offline); React/Next.js (extra build complexity for 1 week); React Native/Flutter (requires app store). |
| DEC-003 | 2026-11-24 | **Clinical source:** WHO IMCI Chart Booklet (2014, ISBN `978-92-4-150682-3`), **Sick Child 2–59 months**, High Malaria Risk branch; infants `<2 months` auto-flagged **Red** (urgent referral, young infant protocol out of v1 scope) | Publicly verifiable, citable WHO standard embedded in Nigeria's NPHCDA/CHPRBN National Standing Orders (2024). Keeps week-1 scope safe and narrow. | Inventing rules from memory (prohibited); including both 0–2m and 2–59m protocols in week 1 (doubles rule/UI complexity). |
| DEC-004 | 2026-11-24 | **Patient Number format:** `FACILITY-DEVICE-COUNTER` (e.g., `KAT-D2-00017`), no trailing check character | Matches user example, simpler for a 1-week build while still preventing offline collisions via server-issued device codes. | Trailing check character (`KAT-D2-00017-X`). |
| DEC-005 | 2026-11-24 | **Auth method:** **Email + Password** (not username + PIN) | Simpler, aligns natively with Django auth, reduces custom PIN-lock UI work in week 1. *Trade-off noted:* slightly slower to re-type on mobile than a 4-digit PIN; mitigated by keeping an offline session active until explicit logout or expiry. | Username + 4/6-digit PIN. |
| DEC-006 | 2026-11-24 | **API vs. Dashboard Auth split:** Token auth (DRF Token) for `/api/v1/` PWA sync; Django session auth (CSRF) for `/admin/` and `/dashboard/` | Offline-queued PWA sync requests would fail on expired CSRF cookies; token auth avoids this cleanly. | Session cookies for PWA sync API. |
| DEC-007 | 2026-11-24 | **Languages (v1):** English (`en.json`) active; Hausa, Yoruba, Igbo, Pidgin listed in the language switcher as **"Coming soon"** | Proves i18n key-file architecture from day 1 without spending week-1 time on clinical translations. | Shipping unverified translations in week 1; hardcoding English strings in HTML/JS. |
| DEC-008 | 2026-11-24 | **Referral status updates:** Supervisor/Admin updates referral status (`Sent → Received / Completed / Not arrived`) in Dashboard/Django Admin (SHOULD) | No receiving-hospital user role exists in v1. | Adding a 4th hospital-side user role in week 1. |
| DEC-009 | 2026-11-24 | **Printable QR patient card:** Deferred to SHOULD/STRETCH | On-screen Patient ID summary card satisfies MUST demo; QR generation/scanning can be layered on later. | Making QR printing/scanning a MUST blocker. |
| DEC-010 | 2026-11-24 | **Demo target:** Laptop browser (responsive mobile view + Offline mode + Dashboard tab), designed mobile-first so it works cleanly on real Android phones | Matches current demo setup while honoring low-end Android usability constraints. | Desktop-only field UI. |
| DEC-011 | 2026-11-24 | **Hosting:** Render (web service + managed PostgreSQL), Free Tier assumed for prototype | Zero cost, fast Django deployment. *Known limits:* 15-min cold start, 30-day free DB expiry, US/EU servers (NDPA 2023 data residency caveat documented honestly). | Self-hosted VPS in Nigeria (cost/setup overhead for 1 week). |

## Assumptions
- All decisions above remain in effect unless explicitly superseded by a newer `DEC-xxx` entry.

## Open Questions
- None currently blocking.
