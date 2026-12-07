# 09 — API Specification

> **Disclaimer:** Academic prototype — not for real patient care, not clinically validated.  
> **Base URL:** `/api/v1/` · **Format:** JSON (`application/json`) · **Auth:** DRF Token (`Authorization: Token <key>`) for PWA endpoints; Django Session Auth for `/dashboard/` HTML views.

## 1. Endpoint Summary

| Method | Path | Auth | Role | Purpose | Priority |
|---|---|---|---|---|---|
| `POST` | `/api/v1/auth/login/` | Public (rate-limited) | Any active | Email + password login; returns token, user profile, facility, villages, `device_code`, active `rules` | MUST |
| `POST` | `/api/v1/auth/logout/` | Token | Any | Revokes current DRF token server-side & writes audit log | MUST |
| `GET` | `/api/v1/bootstrap/` | Token | Health Worker | Re-fetches facility villages & latest active rule set version (online refresh) | MUST |
| `POST` | `/api/v1/sync/` | Token | Health Worker | Idempotent batch upload of `patients`, `visits`, `referrals` (max 50 records/request) | MUST |
| `GET` | `/api/v1/health/` | Public | Any | Lightweight healthcheck for Render & connectivity probe | MUST |
| `PATCH` | `/api/v1/referrals/<uuid>/status/` | Session / Token | Supervisor / Admin | Updates referral status (`SENT`, `RECEIVED`, `COMPLETED`, `NOT_ARRIVED`) + audit log | SHOULD |
| `GET` | `/api/v1/dashboard/summary/` | Session | Supervisor / Admin | JSON aggregates for Chart.js dashboard filters (optional; can also be rendered via Django template context) | MUST |

## 2. Key Request & Response Contracts

### A. `POST /api/v1/auth/login/`
**Request:**
```json
{
  "email": "amina.chew@kulacare.ng",
  "password": "********"
}
```
**Response (`200 OK`):**
```json
{
  "token": "9944b09199c62bcf9418ad846dd0e4bbdfc6ee4b",
  "user": {
    "id": 4,
    "email": "amina.chew@kulacare.ng",
    "full_name": "Amina Bello",
    "role": "HEALTH_WORKER",
    "device_code": "D1"
  },
  "facility": {
    "id": 1,
    "code": "KAT",
    "name": "Katsina Central PHC",
    "lga": "Katsina",
    "state": "Katsina"
  },
  "villages": [
    { "id": 10, "name": "Kofar Sauri" },
    { "id": 11, "name": "Shinkafi" }
  ],
  "rule_set": {
    "version": "imci-child-2014-v1.0",
    "checksum": "sha256:...",
    "url": "/static/rules/rules_v1.json"
  },
  "server_time": "2026-11-25T12:00:00Z"
}
```
**Errors:** `400` missing fields · `401` invalid credentials or deactivated account · `429` rate limit exceeded.

---

### B. `POST /api/v1/sync/` (Idempotent Batch Upload)
Records are processed in strict dependency order: **`patients` → `visits` → `referrals`**. Max **50 total records** per batch.

**Request:**
```json
{
  "batch_id": "b1f2c3d4-0000-4000-8000-000000000001",
  "device_time": "2026-11-25T12:05:00Z",
  "patients": [
    {
      "id": "a1b2c3d4-1111-4111-8111-111111111111",
      "patient_number": "KAT-D1-00001",
      "village_id": 10,
      "full_name": "Musa Ibrahim",
      "sex": "M",
      "date_of_birth": "2024-06-15",
      "age_months_at_reg": 17,
      "caregiver_name": "Hauwa Ibrahim",
      "phone": "",
      "created_at_device": "2026-11-25T11:50:00Z"
    }
  ],
  "visits": [
    {
      "id": "e5f6a7b8-2222-4222-8222-222222222222",
      "patient_id": "a1b2c3d4-1111-4111-8111-111111111111",
      "village_id": 10,
      "checkup_type": "SICK_CHILD_U5",
      "rule_set_version": "imci-child-2014-v1.0",
      "weight_kg": 9.2,
      "temp_c": 38.9,
      "resp_rate": 52,
      "danger_signs": {
        "unable_to_drink": false,
        "vomits_everything": false,
        "convulsions_history": true,
        "lethargic_unconscious": false,
        "convulsing_now": false
      },
      "symptoms": {
        "has_cough": true,
        "cough_days": 3,
        "chest_indrawing": false,
        "stridor": false,
        "has_diarrhoea": false,
        "has_fever": true,
        "fever_days": 2,
        "stiff_neck": false,
        "malaria_rdt": "not_done"
      },
      "system_triage_level": "RED",
      "final_triage_level": "RED",
      "is_overridden": false,
      "override_reason": "",
      "fired_rules": [
        { "rule_id": "GDS-003", "level": "RED", "label": "History of convulsions during this illness" }
      ],
      "history_alerts": [],
      "recorded_at_device": "2026-11-25T11:55:00Z"
    }
  ],
  "referrals": [
    {
      "id": "c9d0e1f2-3333-4333-8333-333333333333",
      "visit_id": "e5f6a7b8-2222-4222-8222-222222222222",
      "patient_id": "a1b2c3d4-1111-4111-8111-111111111111",
      "destination_facility": "General Hospital Katsina",
      "urgency": "URGENT",
      "summary_note": "Child 17m with history of convulsions and fever 38.9C. Urgent referral.",
      "created_at_device": "2026-11-25T11:57:00Z"
    }
  ]
}
```

**Response (`200 OK`):**
```json
{
  "batch_id": "b1f2c3d4-0000-4000-8000-000000000001",
  "server_time": "2026-11-25T12:05:03Z",
  "results": {
    "patients": [{ "id": "a1b2c3d4-1111-4111-8111-111111111111", "status": "created" }],
    "visits": [{ "id": "e5f6a7b8-2222-4222-8222-222222222222", "status": "created" }],
    "referrals": [{ "id": "c9d0e1f2-3333-4333-8333-333333333333", "status": "created" }]
  }
}
```
- Possible per-record `status` values: `"created"`, `"already_synced"` (idempotent hit), `"error"` (with `"detail"` message).
- Server automatically sets `health_worker = request.user`, `facility = request.user.facility`, and updates `request.user.last_synced_at = now()` — the client **cannot** spoof another worker's ID or facility.

## 3. Validation, Rate Limiting & Error Conventions

- **Auth errors:** `401 Unauthorized` (triggers client re-login prompt without deleting unsynced outbox data).
- **Permission errors:** `403 Forbidden` (e.g., deactivated worker or wrong role).
- **Rate limits (DRF Throttling):** `login` = `10/min` per IP; `sync` = `30/min` per user.
- **Validation:** Strict DRF serializers enforce valid UUIDs, allowed enum values (`GREEN`/`YELLOW`/`RED`), `village_id` belonging to the worker's facility, and mandatory `override_reason` when `is_overridden=true`.

## 4. Assumptions
- Supervisor Dashboard (`/dashboard/` and `/dashboard/workers/<id>/`) renders server-side Django templates with Chart.js data passed safely via Django's `json_script` filter, keeping frontend code minimal.

## 5. Open Questions
- None blocking. Ready for review alongside `10-triage-rules-and-ml-spec.md`.
