/**
 * KulaCare Local Database (Dexie.js / IndexedDB)
 * Stores patients, visits, referrals, drafts, rules, and the offline sync outbox on the phone.
 */
(function (window) {
  "use strict";

  const db = new Dexie("kulacare_db");

  db.version(1).stores({
    session: "key",
    meta: "key",
    rules: "version",
    patients: "id, patient_number, full_name, village_id, sync_status",
    drafts: "patient_id",
    visits: "id, patient_id, recorded_at_device, final_triage_level, sync_status",
    referrals: "id, visit_id, patient_id, status, sync_status",
    outbox: "++seq, entity_type, entity_id, status, retry_count",
  });

  /** Generate a client-side UUIDv4 (uses crypto.randomUUID with safe fallback). */
  function generateUUID() {
    if (window.crypto && typeof window.crypto.randomUUID === "function") {
      return window.crypto.randomUUID();
    }
    return "xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx".replace(/[xy]/g, function (c) {
      const r = (Math.random() * 16) | 0;
      const v = c === "x" ? r : (r & 0x3) | 0x8;
      return v.toString(16);
    });
  }

  /** Request persistent browser storage so the OS is less likely to evict offline records. */
  async function requestPersistentStorage() {
    if (navigator.storage && navigator.storage.persist) {
      try {
        return await navigator.storage.persist();
      } catch (e) {
        return false;
      }
    }
    return false;
  }

  /** Strip Alpine.js reactive Proxy wrappers so IndexedDB structured cloning never throws DataCloneError. */
  function toPlain(value) {
    return value === undefined || value === null ? value : JSON.parse(JSON.stringify(value));
  }

  /** Read the saved login session (token, user, facility, villages). */
  async function getSession() {
    const row = await db.session.get("auth");
    return row ? row.value : null;
  }

  /** Save login session returned by /api/v1/auth/login/. */
  async function saveSession(sessionData) {
    await db.session.put({ key: "auth", value: toPlain(sessionData) });
  }

  /** Clear auth session on explicit logout (keeps unsynced clinical data safe unless wiped). */
  async function clearSession() {
    await db.session.delete("auth");
  }

  /**
   * Atomically create a Patient with a collision-free Patient Number:
   * FACILITY-DEVICE-COUNTER (e.g., KAT-D1-00001) and queue it in the outbox.
   */
  async function createPatientOffline(patientInput) {
    const session = await getSession();
    if (!session || !session.facility) {
      throw new Error("No active session. Please sign in first.");
    }

    const facilityCode = session.facility.code;
    const deviceCode = session.user.device_code || "D0";

    return await db.transaction("rw", db.meta, db.patients, db.outbox, async () => {
      const counterRow = await db.meta.get("patient_counter");
      const nextCounter = (counterRow ? counterRow.value : 0) + 1;
      await db.meta.put({ key: "patient_counter", value: nextCounter });

      const patientNumber = `${facilityCode}-${deviceCode}-${String(nextCounter).padStart(5, "0")}`;
      const patient = {
        id: generateUUID(),
        patient_number: patientNumber,
        village_id: Number(patientInput.village_id),
        full_name: patientInput.full_name.trim(),
        sex: patientInput.sex,
        date_of_birth: patientInput.date_of_birth || null,
        age_months_at_reg:
          patientInput.age_months_at_reg !== "" && patientInput.age_months_at_reg !== null
            ? Number(patientInput.age_months_at_reg)
            : null,
        caregiver_name: (patientInput.caregiver_name || "").trim(),
        phone: (patientInput.phone || "").trim(),
        consent_given: Boolean(patientInput.consent_given),
        created_at_device: new Date().toISOString(),
        sync_status: "pending",
      };

      await db.patients.add(patient);
      await db.outbox.add({
        entity_type: "patient",
        entity_id: patient.id,
        status: "pending",
        retry_count: 0,
        last_error: "",
        created_at: new Date().toISOString(),
      });

      return patient;
    });
  }

  /** Save a completed Visit (and optional Referral) locally and queue in outbox. */
  async function saveVisitAndReferralOffline(visitInput, referralInput) {
    const plainVisit = toPlain(visitInput);
    const plainReferral = referralInput ? toPlain(referralInput) : null;

    return await db.transaction("rw", db.visits, db.referrals, db.outbox, db.drafts, async () => {
      const visit = {
        ...plainVisit,
        id: plainVisit.id || generateUUID(),
        recorded_at_device: plainVisit.recorded_at_device || new Date().toISOString(),
        sync_status: "pending",
      };
      await db.visits.put(visit);
      await db.outbox.add({
        entity_type: "visit",
        entity_id: visit.id,
        status: "pending",
        retry_count: 0,
        last_error: "",
        created_at: new Date().toISOString(),
      });

      let referral = null;
      if (plainReferral) {
        referral = {
          id: generateUUID(),
          visit_id: visit.id,
          patient_id: visit.patient_id,
          destination_facility: (plainReferral.destination_facility || "").trim(),
          urgency: plainReferral.urgency || "URGENT",
          summary_note: (plainReferral.summary_note || "").trim(),
          status: "SENT",
          created_at_device: new Date().toISOString(),
          sync_status: "pending",
        };
        await db.referrals.put(referral);
        await db.outbox.add({
          entity_type: "referral",
          entity_id: referral.id,
          status: "pending",
          retry_count: 0,
          last_error: "",
          created_at: new Date().toISOString(),
        });
      }

      // Clear autosaved wizard draft once completed
      await db.drafts.delete(visit.patient_id);
      return { visit, referral };
    });
  }

  /** Simple Levenshtein edit distance for offline fuzzy patient matching (Abdulahi vs Abdullahi). */
  function editDistance(a, b) {
    a = (a || "").toLowerCase().trim();
    b = (b || "").toLowerCase().trim();
    if (!a.length) return b.length;
    if (!b.length) return a.length;
    const matrix = Array.from({ length: b.length + 1 }, (_, i) => [i]);
    for (let j = 0; j <= a.length; j++) matrix[0][j] = j;
    for (let i = 1; i <= b.length; i++) {
      for (let j = 1; j <= a.length; j++) {
        matrix[i][j] =
          b[i - 1] === a[j - 1]
            ? matrix[i - 1][j - 1]
            : Math.min(matrix[i - 1][j - 1] + 1, matrix[i][j - 1] + 1, matrix[i - 1][j] + 1);
      }
    }
    return matrix[b.length][a.length];
  }

  /** Find likely duplicate patients on the same device before saving. */
  async function findPotentialDuplicates(fullName, villageId) {
    const clean = (fullName || "").toLowerCase().trim();
    if (clean.length < 3) return [];
    const all = await db.patients.toArray();
    return all.filter((p) => {
      const pName = (p.full_name || "").toLowerCase().trim();
      const sameVillage = !villageId || Number(p.village_id) === Number(villageId);
      if (!sameVillage) return false;
      if (pName === clean || pName.includes(clean) || clean.includes(pName)) return true;
      return editDistance(pName, clean) <= 2;
    });
  }

  window.KulaDB = {
    db,
    generateUUID,
    requestPersistentStorage,
    getSession,
    saveSession,
    clearSession,
    createPatientOffline,
    saveVisitAndReferralOffline,
    editDistance,
    findPotentialDuplicates,
  };
})(window);
