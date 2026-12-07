# 10 — Triage Rule & ML Specification

> **IMPORTANT DISCLAIMER:** **Academic prototype — not for real patient care, not clinically validated.**  
> Every clinical rule below is **student-adapted, not clinically validated**, derived strictly from the publicly available **WHO *Integrated Management of Childhood Illness (IMCI) Chart Booklet* (2014)**, ISBN `978-92-4-150682-3` (*"Assess and Classify the Sick Child Aged 2 Months up to 5 Years"*), aligned with the **Nigeria National Standing Orders for CHOs/CHEWs/JCHEWs** (NPHCDA/CHPRBN, 2024) operational workflow. Drug dosages are intentionally omitted; guidance is limited to high-level triage levels and next-step prompts.

## 1. Evaluation Model & Safety Floor

1. **Pure on-device JSON rules:** `triage-engine.js` loads `rules_v1.json` from IndexedDB (fallback: precached static file) and evaluates all rules in memory (`< 100 ms`).
2. **Highest-severity-wins aggregation:** `RED > YELLOW > GREEN`. If **any** `RED` rule fires, the overall triage level is `RED`. Otherwise if any `YELLOW` rule fires, `YELLOW`. Otherwise `GREEN`.
3. **Explainability:** Every fired rule appends `{ rule_id, level, category, label, triggered_by, suggestion }` to `fired_rules[]`, rendered in the **"Why?"** panel.
4. **Safety floor (for future ML/history layers):** History rules or an optional offline ML risk model may **only raise** a level (`GREEN → YELLOW` or `YELLOW → RED`) or add advisory alerts. They can **never** lower a rule-based `RED`.
5. **Versioning:** Every saved visit records `rule_set_version` (e.g., `"imci-child-2014-v1.0"`).

## 2. Sick Child Under-5 Rule Table (`imci-child-2014-v1.0`)

*All rules below are marked: **Student-adapted, not clinically validated.***

| Rule ID | Category | Condition (Structured Input) | Level | Possible Condition / Next Step Prompt | Source Citation (WHO IMCI Chart Booklet, 2014) |
|---|---|---|---|---|---|
| **AGE-001** | Age Guard | `age_months < 2` | **RED** | Young infant (`< 2 months`) protocol not in v1 prototype; urgent clinical/hospital assessment required. | Section *"Sick Young Infant Aged Up to 2 Months"* (separate protocol scope guard) |
| **GDS-001** | General Danger Sign | `unable_to_drink == true` | **RED** | Very Severe Disease — urgent hospital referral required. | *Check for General Danger Signs* (2m–5y) |
| **GDS-002** | General Danger Sign | `vomits_everything == true` | **RED** | Very Severe Disease — urgent hospital referral required. | *Check for General Danger Signs* (2m–5y) |
| **GDS-003** | General Danger Sign | `convulsions_history == true` | **RED** | Very Severe Disease — urgent hospital referral required. | *Check for General Danger Signs* (2m–5y) |
| **GDS-004** | General Danger Sign | `lethargic_unconscious == true` | **RED** | Very Severe Disease — urgent hospital referral required. | *Check for General Danger Signs* (2m–5y) |
| **GDS-005** | General Danger Sign | `convulsing_now == true` | **RED** | Very Severe Disease — urgent hospital referral required. | *Check for General Danger Signs* (2m–5y) |
| **RSP-001** | Cough / Breathing | `has_cough == true` AND `stridor == true` (calm child) | **RED** | Possible Severe Pneumonia / Very Severe Disease — urgent hospital referral. | *Assess & Classify: Cough or Difficult Breathing* (Pink row) |
| **RSP-002** | Cough / Breathing | `has_cough == true` AND `chest_indrawing == true` | **YELLOW** | Possible Pneumonia — clinic assessment & IMCI treatment protocol; advise danger signs for immediate return. | *Assess & Classify: Cough or Difficult Breathing* (Yellow row, 2014 revision) |
| **RSP-003** | Cough / Breathing | `has_cough == true` AND (`age_months` 2–11 AND `resp_rate >= 50`) OR (`age_months` 12–59 AND `resp_rate >= 40`) | **YELLOW** | Fast breathing (Possible Pneumonia) — clinic assessment & IMCI treatment protocol. | *Assess & Classify: Cough or Difficult Breathing* (Fast breathing cutoffs, Yellow row) |
| **RSP-004** | Cough / Breathing | `has_cough == true` AND `cough_days >= 14` | **YELLOW** | Chronic cough (`>= 14 days`) — assess further / refer for TB or asthma evaluation per IMCI. | *Assess & Classify: Cough or Difficult Breathing* (Green/follow-up note: cough >14 days) |
| **DIA-001** | Diarrhoea | `has_diarrhoea == true` AND `>= 2` of `{lethargic_unconscious, sunken_eyes, unable_to_drink_or_poorly, skin_pinch == 'very_slow'}` | **RED** | Possible Severe Dehydration — urgent fluid management (IMCI Plan C) & hospital referral. | *Assess & Classify: Diarrhoea — Dehydration* (Pink row) |
| **DIA-002** | Diarrhoea | `has_diarrhoea == true` AND `diarrhoea_days >= 14` AND (`DIA-001` OR `DIA-003` fired) | **RED** | Possible Severe Persistent Diarrhoea — manage dehydration & refer to hospital. | *Assess & Classify: Diarrhoea — Persistent* (Pink row) |
| **DIA-003** | Diarrhoea | `has_diarrhoea == true` AND `>= 2` of `{restless_irritable, sunken_eyes, drinks_eagerly, skin_pinch == 'slow'}` | **YELLOW** | Possible Some Dehydration — clinic oral rehydration & zinc (IMCI Plan B). | *Assess & Classify: Diarrhoea — Dehydration* (Yellow row) |
| **DIA-004** | Diarrhoea | `has_diarrhoea == true` AND `diarrhoea_days >= 14` AND no dehydration | **YELLOW** | Possible Persistent Diarrhoea — clinic feeding advice, zinc/micronutrients & 5-day follow-up. | *Assess & Classify: Diarrhoea — Persistent* (Yellow row) |
| **DIA-005** | Diarrhoea | `has_diarrhoea == true` AND `blood_in_stool == true` | **YELLOW** | Possible Dysentery — clinic assessment & IMCI dysentery protocol; follow up in 2 days. | *Assess & Classify: Diarrhoea — Dysentery* (Yellow row) |
| **FEV-001** | Fever (High Malaria Risk) | (`has_fever == true` OR `temp_c >= 37.5`) AND `stiff_neck == true` | **RED** | Possible Very Severe Febrile Disease — urgent pre-referral care & hospital referral. | *Assess & Classify: Fever — High Malaria Risk* (Pink row) |
| **FEV-002** | Fever (High Malaria Risk) | (`has_fever == true` OR `temp_c >= 37.5`) AND `malaria_rdt in ['positive', 'not_done']` | **YELLOW** | Possible Malaria (High Malaria Risk setting) — clinic assessment & national malaria protocol; follow up in 2 days if fever persists. | *Assess & Classify: Fever — High Malaria Risk* (Yellow row; `not_done` conservatively treated as clinic-level review when RDT unavailable) |
| **FEV-003** | Fever (High Malaria Risk) | (`has_fever == true` OR `temp_c >= 37.5`) AND `fever_days >= 7` | **YELLOW** | Prolonged fever (`>= 7 days`) — refer for further clinical assessment. | *Assess & Classify: Fever* (Fever every day for >7 days guidance) |
| **DEF-001** | Default | No `RED` or `YELLOW` rules fired | **GREEN** | No danger signs or severe classifications detected — home care advice, fluid/feeding guidance, and clear instructions on when to return immediately. | *IMCI Green Row (Home Care)* |

## 3. History-Aware Rules (SHOULD — Evaluated Against Local Prior Visits)

| Rule ID | Condition (Local Patient History) | Effect | Alert Message |
|---|---|---|---|
| **HIS-001** | `>= 3` visits with fever (`has_fever` or `temp_c >= 37.5`) within the last **14 days** (including today) | Raise to at least `YELLOW` + History Alert | *"Repeat fever: 3+ fever visits in the past 14 days — consider deeper evaluation/referral."* |
| **HIS-002** | Current `weight_kg` dropped by `>= 5%` compared to most recent prior visit within **30 days** | Raise to at least `YELLOW` + History Alert | *"Falling weight detected since previous visit — assess nutrition and underlying illness."* |
| **HIS-003** | Patient has an earlier `RED` visit with a referral whose local status is still `SENT` (not completed) within **14 days** | Advisory History Alert (highlighted on Result screen) | *"Unresolved earlier Red referral from [date] — confirm whether hospital care was received."* |

## 4. JSON Rule File Format (`static/rules/rules_v1.json`)

```json
{
  "version": "imci-child-2014-v1.0",
  "source": "WHO IMCI Chart Booklet (2014), ISBN 978-92-4-150682-3",
  "disclaimer": "Academic prototype — student-adapted, not clinically validated.",
  "rules": [
    {
      "id": "GDS-003",
      "category": "general_danger_signs",
      "level": "RED",
      "label_key": "rule.gds_003.label",
      "suggestion_key": "rule.gds_003.suggestion",
      "citation": "WHO IMCI 2014: General Danger Signs (2m-5y)",
      "all": [
        { "field": "danger_signs.convulsions_history", "op": "eq", "value": true }
      ]
    }
  ]
}
```
Supported deterministic operators in `triage-engine.js`: `eq`, `neq`, `gte`, `lte`, `gt`, `lt`, `in`, `count_gte` (for dehydration `>= 2` sign checks).

## 5. Optional Offline ML Layer (STRETCH — Design Only for Week 1)

- **Model type:** Interpretable **Logistic Regression** or shallow **Decision Tree** trained in Python (`scikit-learn`) on synthetic/de-identified features and exported as a small JSON coefficient/tree file (`ml_model_v1.json`, `< 20 KB`).
- **Safety invariant:** `final_level = max_severity(rule_level, ml_level)`. If `ml_model_v1.json` fails to load or parse, the app silently falls back to rules-only with zero disruption.

## 6. Assumptions
- Nigeria is treated as a **High Malaria Risk** zone for the IMCI Fever algorithm.
- `chest_indrawing` without danger signs/stridor follows the **2014 WHO IMCI** Yellow (Pneumonia) classification; if a clinic prefers treating chest indrawing as Red, changing its `"level"` in `rules_v1.json` requires zero code changes.

## 7. Open Questions
- None blocking. Ready for review before writing **11 — Security Design & Threat Model**, **12 — Fallback & Failure-Mode Design**, and **13 — Test Plan & 7-Day Build Roadmap**.
