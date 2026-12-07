/**
 * KulaCare On-Device Triage Engine
 * Evaluates versioned WHO IMCI 2014 JSON rules + local patient history rules 100% offline.
 * Academic prototype — student-adapted, not clinically validated.
 */
(function (window) {
  "use strict";

  const SEVERITY_RANK = { GREEN: 1, YELLOW: 2, RED: 3 };

  /** Safely read a nested field path like "danger_signs.convulsions_history". */
  function getField(obj, path) {
    return path.split(".").reduce((acc, part) => (acc && acc[part] !== undefined ? acc[part] : undefined), obj);
  }

  /** Evaluate a single atomic condition. */
  function evalCondition(cond, data, firedIds) {
    if (cond.op === "count_gte") {
      let matches = 0;
      for (const check of cond.checks || []) {
        if (evalCondition(check, data, firedIds)) matches++;
      }
      return matches >= cond.threshold;
    }
    if (cond.op === "any_fired") {
      return (cond.rule_ids || []).some((id) => firedIds.has(id));
    }
    if (cond.op === "none_fired") {
      return (cond.rule_ids || []).every((id) => !firedIds.has(id));
    }

    const val = getField(data, cond.field);
    if (val === undefined || val === null || val === "") return false;

    switch (cond.op) {
      case "eq":
        return val === cond.value;
      case "neq":
        return val !== cond.value;
      case "gt":
        return Number(val) > Number(cond.value);
      case "gte":
        return Number(val) >= Number(cond.value);
      case "lt":
        return Number(val) < Number(cond.value);
      case "lte":
        return Number(val) <= Number(cond.value);
      case "in":
        return Array.isArray(cond.value) && cond.value.includes(val);
      default:
        return false;
    }
  }

  /** Validate rule set JSON structure (Fallback F-05 protection). */
  function isValidRuleSet(rs) {
    return Boolean(rs && typeof rs.version === "string" && Array.isArray(rs.rules) && rs.rules.length > 0);
  }

  /**
   * Load active rule set with fallback chain:
   * 1. IndexedDB active rule set -> 2. Fetch /static/rules/rules_v1.json (SW cached) -> 3. Last known good in IndexedDB
   */
  async function loadRuleSet(url = "/static/rules/rules_v1.json") {
    let fallbackWarning = "";
    try {
      const res = await fetch(url);
      if (res.ok) {
        const parsed = await res.json();
        if (isValidRuleSet(parsed)) {
          await window.KulaDB.db.rules.put(parsed);
          await window.KulaDB.db.meta.put({ key: "last_good_rule_version", value: parsed.version });
          return { ruleSet: parsed, fallbackWarning };
        }
      }
      throw new Error("Rule file invalid or unreachable");
    } catch (err) {
      const meta = await window.KulaDB.db.meta.get("last_good_rule_version");
      if (meta && meta.value) {
        const cached = await window.KulaDB.db.rules.get(meta.value);
        if (isValidRuleSet(cached)) {
          fallbackWarning = `Using last verified rule set (${cached.version}).`;
          return { ruleSet: cached, fallbackWarning };
        }
      }
      throw new Error("No valid clinical rule set available.");
    }
  }

  /**
   * Evaluate today's assessment against the JSON rule set + optional local patient history.
   * Safety floor: history rules may only RAISE severity or add alerts, never lower a Red.
   */
  function evaluate(assessment, ruleSet, priorVisits = [], priorReferrals = []) {
    const t = window.KulaI18n ? window.KulaI18n.t : (k) => k;

    // Derived helper: fever is present if reported OR measured temp >= 37.5 C (WHO IMCI)
    const tempNum = assessment.temp_c !== "" && assessment.temp_c !== null ? Number(assessment.temp_c) : null;
    const bpSys =
      assessment.symptoms && assessment.symptoms.bp_systolic !== "" && assessment.symptoms.bp_systolic !== null && assessment.symptoms.bp_systolic !== undefined
        ? Number(assessment.symptoms.bp_systolic)
        : null;
    const bpDia =
      assessment.symptoms && assessment.symptoms.bp_diastolic !== "" && assessment.symptoms.bp_diastolic !== null && assessment.symptoms.bp_diastolic !== undefined
        ? Number(assessment.symptoms.bp_diastolic)
        : null;

    const enriched = {
      ...assessment,
      sex: assessment.sex || null,
      age_months: assessment.age_months !== "" && assessment.age_months !== null ? Number(assessment.age_months) : null,
      resp_rate: assessment.resp_rate !== "" && assessment.resp_rate !== null ? Number(assessment.resp_rate) : null,
      weight_kg: assessment.weight_kg !== "" && assessment.weight_kg !== null ? Number(assessment.weight_kg) : null,
      temp_c: tempNum,
      bp_systolic: bpSys,
      bp_diastolic: bpDia,
      has_fever_effective: Boolean((assessment.symptoms && assessment.symptoms.has_fever) || (tempNum !== null && tempNum >= 37.5)),
    };

    const firedRules = [];
    const firedIds = new Set();
    let level = "GREEN";

    for (const rule of ruleSet.rules) {
      const matched = (rule.all || []).every((cond) => evalCondition(cond, enriched, firedIds));
      if (matched) {
        firedIds.add(rule.id);
        firedRules.push({
          rule_id: rule.id,
          category: rule.category,
          level: rule.level,
          label: t(rule.label_key, rule.id),
          suggestion: t(rule.suggestion_key, ""),
          citation: rule.citation,
          status: rule.status || "student-adapted, not clinically validated",
        });
        if (SEVERITY_RANK[rule.level] > SEVERITY_RANK[level]) {
          level = rule.level;
        }
      }
    }

    // History-aware rules (SHOULD — evaluated offline against prior local visits)
    const historyAlerts = [];
    const nowMs = Date.now();
    const DAY_MS = 24 * 60 * 60 * 1000;

    // HIS-001: Repeat fever >= 3 visits in 14 days (including today)
    const recentFeverVisits = priorVisits.filter((v) => {
      const ageDays = (nowMs - new Date(v.recorded_at_device).getTime()) / DAY_MS;
      const hadFever = Boolean((v.symptoms && v.symptoms.has_fever) || (v.temp_c !== null && Number(v.temp_c) >= 37.5));
      return ageDays >= 0 && ageDays <= 14 && hadFever;
    });
    if (enriched.has_fever_effective && recentFeverVisits.length + 1 >= 3) {
      historyAlerts.push({
        rule_id: "HIS-001",
        title: "Repeat Fever Pattern",
        message: `Fever recorded on ${recentFeverVisits.length + 1} visits within 14 days — consider deeper evaluation or referral.`,
      });
      if (SEVERITY_RANK.YELLOW > SEVERITY_RANK[level]) level = "YELLOW";
    }

    // HIS-002: Falling weight >= 5% within 30 days
    if (enriched.weight_kg !== null) {
      const recentWeights = priorVisits
        .filter((v) => {
          const ageDays = (nowMs - new Date(v.recorded_at_device).getTime()) / DAY_MS;
          return ageDays >= 0 && ageDays <= 30 && v.weight_kg !== null && Number(v.weight_kg) > 0;
        })
        .sort((a, b) => new Date(b.recorded_at_device) - new Date(a.recorded_at_device));
      if (recentWeights.length > 0) {
        const prevWeight = Number(recentWeights[0].weight_kg);
        const dropPct = ((prevWeight - enriched.weight_kg) / prevWeight) * 100;
        if (dropPct >= 5) {
          historyAlerts.push({
            rule_id: "HIS-002",
            title: "Falling Weight Detected",
            message: `Weight dropped ${dropPct.toFixed(1)}% (from ${prevWeight} kg to ${enriched.weight_kg} kg) within 30 days — assess nutrition & underlying illness.`,
          });
          if (SEVERITY_RANK.YELLOW > SEVERITY_RANK[level]) level = "YELLOW";
        }
      }
    }

    // HIS-003: Unfinished earlier Red referral within 14 days
    const openRedReferrals = priorReferrals.filter((r) => {
      const ageDays = (nowMs - new Date(r.created_at_device).getTime()) / DAY_MS;
      return ageDays >= 0 && ageDays <= 14 && r.status === "SENT";
    });
    if (openRedReferrals.length > 0) {
      historyAlerts.push({
        rule_id: "HIS-003",
        title: "Unresolved Prior Referral",
        message: `Earlier referral to ${openRedReferrals[0].destination_facility} (${openRedReferrals[0].created_at_device.slice(0, 10)}) is still marked SENT — confirm whether hospital care was received.`,
      });
    }

    return {
      rule_set_version: ruleSet.version,
      system_triage_level: level,
      fired_rules: firedRules,
      history_alerts: historyAlerts,
    };
  }

  window.KulaTriage = { loadRuleSet, evaluate };
})(window);
