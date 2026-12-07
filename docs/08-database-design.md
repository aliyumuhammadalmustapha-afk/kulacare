# 08 — Database Design (PostgreSQL & IndexedDB)

> **Disclaimer:** Academic prototype — not for real patient care, not clinically validated.

## 1. Server Entity-Relationship Diagram (PostgreSQL)

```mermaid
erDiagram
    FACILITY ||--o{ VILLAGE : contains
    FACILITY ||--o{ USER : employs
    FACILITY ||--o{ PATIENT : registers
    VILLAGE ||--o{ PATIENT : resides_in
    USER ||--o{ VISIT : conducts
    PATIENT ||--o{ VISIT : has
    VILLAGE ||--o{ VISIT : occurs_in
    VISIT ||--o| REFERRAL : generates
    USER ||--o{ AUDIT_LOG : triggers

    FACILITY {
        int id PK
        string code UK
        string name
        string lga
        string state
    }
    VILLAGE {
        int id PK
        int facility_id FK
        string name
    }
    USER {
        int id PK
        string email UK
        string full_name
        string role
        int facility_id FK
        string device_code UK
        datetime last_synced_at
        bool is_active
    }
    PATIENT {
        uuid id PK
        string patient_number UK
        int facility_id FK
        int village_id FK
        int registered_by_id FK
        string full_name
        string sex
        date date_of_birth
        int age_months_at_reg
        string caregiver_name
        string phone
        datetime created_at_device
        datetime synced_at
    }
    VISIT {
        uuid id PK
        uuid patient_id FK
        int health_worker_id FK
        int facility_id FK
        int village_id FK
        string checkup_type
        string rule_set_version
        decimal weight_kg
        decimal temp_c
        int resp_rate
        jsonb danger_signs
        jsonb symptoms
        string system_triage_level
        string final_triage_level
        bool is_overridden
        string override_reason
        jsonb fired_rules
        jsonb history_alerts
        datetime recorded_at_device
        datetime synced_at
    }
    REFERRAL {
        uuid id PK
        uuid visit_id FK
        uuid patient_id FK
        string destination_facility
        string urgency
        text summary_note
        string status
        int updated_by_id FK
        datetime created_at_device
        datetime updated_at
    }
    AUDIT_LOG {
        int id PK
        int actor_id FK
        string action
        string target_type
        string target_id
        jsonb metadata
        datetime created_at
    }
```

## 2. Server Tables — Key Constraints & Indexes

| Table | Primary Key | Key Unique / Integrity Constraints | Key Indexes |
|---|---|---|---|
| `core_facility` | `BigAutoField` | `code` UNIQUE (e.g., `KAT`, 2–6 uppercase chars) | `code` |
| `core_village` | `BigAutoField` | UNIQUE `(facility_id, name)` | `facility_id` |
| `accounts_user` | `BigAutoField` | `email` UNIQUE (used as `USERNAME_FIELD`); `device_code` UNIQUE per facility (e.g., `D1`, `D2`) | `role`, `facility_id` |
| `clinical_patient` | `UUIDField` (client-generated) | `patient_number` UNIQUE (`KAT-D2-00017`) | `facility_id`, `village_id`, `patient_number` |
| `clinical_visit` | `UUIDField` (client-generated) | `system_triage_level`, `final_triage_level` ∈ `{GREEN, YELLOW, RED}`; `override_reason` required when `is_overridden=True` | `(health_worker_id, recorded_at_device)`, `(facility_id, final_triage_level)`, `(village_id, recorded_at_device)` |
| `clinical_referral` | `UUIDField` (client-generated) | `OneToOneField(Visit)`; `status` ∈ `{SENT, RECEIVED, COMPLETED, NOT_ARRIVED}` (default `SENT`) | `status`, `created_at_device` |
| `sync_batchlog` | `UUIDField` (`batch_id`) | Logs `worker_id`, `record_count`, `created_count`, `duplicate_count`, `received_at` for replay auditing | `(worker_id, received_at)` |
| `core_auditlog` | `BigAutoField` | Append-only log for logins, overrides, referral status updates, and admin edits | `(action, created_at)` |

> **Why `JSONB` for `danger_signs`, `symptoms`, and `fired_rules`?** All keys are strictly validated against our structured schema (e.g., `{"unable_to_drink": true, "cough_days": 4}`) — no free-text symptom blobs — while keeping week-1 migrations simple and supporting future checkup types without altering columns.

## 3. Phone Local Database (IndexedDB via Dexie.js)

Database name: `kulacare_db` (schema version `1`).

| Store | Primary Key & Indexes (Dexie syntax) | Purpose |
|---|---|---|
| `session` | `key` | Stores auth token, worker profile (`id`, `email`, `full_name`, `facility_code`, `device_code`), assigned `villages[]`, `last_synced_at` |
| `meta` | `key` | Stores `patient_counter` (monotonic int), `locale` (`"en"`), `active_rule_version`, `last_good_rules_version` |
| `rules` | `version` | Stores full JSON rule set(s) (keeps current + last known good for fallback) |
| `patients` | `id, patient_number, full_name, village_id, sync_status` | Local patient registry; `id` is client `UUIDv4` |
| `drafts` | `patient_id` | Autosaved in-progress wizard state (`step`, `form_data`, `updated_at`); deleted upon visit completion |
| `visits` | `id, patient_id, recorded_at_device, final_triage_level, sync_status` | Completed visits (indexed by `patient_id` for fast history lookup & history rules) |
| `referrals` | `id, visit_id, patient_id, status, sync_status` | Referral notes generated offline |
| `outbox` | `++seq, entity_type, entity_id, status, retry_count` | Ordered FIFO sync queue (`status`: `pending` / `syncing` / `synced` / `error`) |

## 4. Patient Number & UUID Generation (Offline-Safe)

- **UUIDv4:** `crypto.randomUUID()` with a standard RFC-4122 fallback for older Android WebViews.
- **Patient Number:** `${facility_code}-${device_code}-${String(counter).padStart(5, '0')}` → e.g. `KAT-D2-00017`.
- **Counter safety:** Incremented inside a Dexie `rw` transaction alongside inserting the patient row so two rapid saves can never produce the same number.

## 5. Assumptions
- `accounts_user` uses a custom Django `AbstractBaseUser` + `PermissionsMixin` with `email` as `USERNAME_FIELD` (configured **before** the very first `makemigrations`!).
- `clinical_patient.full_name` is stored on the server for legitimate clinical continuity, but Supervisor Dashboard views display only `patient_number` by default (data minimization).

## 6. Open Questions
- None blocking. Ready for review before creating **09 — API Specification** and **10 — Triage Rule & ML Specification** (with the sourced WHO IMCI 2014 rule table).
