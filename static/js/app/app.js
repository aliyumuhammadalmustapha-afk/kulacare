/**
 * KulaCare Field App Controller (Alpine.js)
 * Manages all offline field screens: Home, Patients, Register, Detail/History,
 * 4-Step Sick-Child Wizard, Triage Result + Override + Referral, Sync Queue, Settings.
 */
function kulaApp() {
  return {
    // Core app state
    ready: false,
    locale: "en",
    i18nDict: {},
    view: "home", // home | patients | register | patient_detail | wizard | result | history | visit_detail | sync | settings
    online: navigator.onLine,
    session: null,
    ruleSet: null,
    ruleWarning: "",
    storagePersisted: false,
    langModalOpen: false,

    // Sync state
    syncState: "idle", // idle | syncing | error | auth_expired | partial
    syncMessage: "",
    clockSkewWarning: false,
    pendingCount: 0,
    outboxItems: [],

    // Data lists (loaded from IndexedDB)
    patients: [],
    visits: [],
    referrals: [],
    drafts: [],
    searchQuery: "",

    // Register form + fuzzy duplicate modal
    regForm: {
      full_name: "",
      age_value: "",
      age_unit: "years", // years | months
      age_months_at_reg: "",
      date_of_birth: "",
      sex: "M",
      village_id: "",
      caregiver_name: "",
      phone: "",
      consent_given: true,
    },
    regError: "",
    registerReturnView: "patients",
    duplicateMatches: [],
    showDuplicateModal: false,

    // Selected patient & history
    activePatient: null,
    activePatientVisits: [],
    activePatientReferrals: [],

    // CHW Triage History & Past Visit Detail
    historyQuery: "",
    historyLevelFilter: "ALL", // ALL | RED | YELLOW | GREEN
    selectedVisit: null,
    selectedVisitPatient: null,
    selectedVisitReferral: null,
    visitDetailReturnView: "history",

    // 4-step Sick-Child Assessment Wizard
    wizardStep: 1,
    wizardForm: {},

    // Triage Result + Override + Referral
    activeVisit: null,
    activeReferral: null,
    overrideOpen: false,
    overrideLevel: "RED",
    overrideReason: "",
    referralOpen: false,
    referralForm: {
      destination_facility: "General Hospital Katsina",
      urgency: "URGENT",
      summary_note: "",
    },
    savedMessage: "",

    // Helper: i18n lookup (reads reactive this.i18nDict so Alpine updates all labels once en.json loads)
    t(key, fallback) {
      if (this.i18nDict && this.i18nDict[key]) {
        return this.i18nDict[key];
      }
      return window.KulaI18n ? window.KulaI18n.t(key, fallback) : fallback || key;
    },

    get languages() {
      return window.KulaI18n ? window.KulaI18n.state.languages : [];
    },

    async switchLanguage(code) {
      if (!window.KulaI18n) return;
      const dict = await window.KulaI18n.setLocale(code);
      this.i18nDict = { ...dict };
      this.locale = window.KulaI18n.state.locale;
      this.langModalOpen = false;
    },

    initials(name) {
      const parts = (name || "P").trim().split(/\s+/).filter(Boolean);
      if (parts.length >= 2) return (parts[0][0] + parts[1][0]).toUpperCase();
      return (parts[0] || "P").slice(0, 2).toUpperCase();
    },

    async init() {
      // 1. Register Service Worker for 100% offline shell
      if ("serviceWorker" in navigator) {
        navigator.serviceWorker.register("/sw.js").catch((e) => console.warn("SW register failed:", e));
      }

      // 2. Load saved i18n dictionary (en / ha / pcm) into reactive state
      const savedLocale = window.KulaI18n.getSavedLocale ? window.KulaI18n.getSavedLocale() : "en";
      this.i18nDict = { ...((await window.KulaI18n.init(savedLocale)) || {}) };
      this.locale = window.KulaI18n.state.locale || "en";

      // 3. Check local offline session — redirect to /app/login/ if not signed in
      this.session = await window.KulaDB.getSession();
      if (!this.session || !this.session.token) {
        window.location.href = "/app/login/";
        return;
      }

      // 4. Request persistent storage & load clinical JSON rules (with fallback)
      this.storagePersisted = await window.KulaDB.requestPersistentStorage();
      try {
        const ruleUrl = (this.session.rule_set && this.session.rule_set.url) || "/static/rules/rules_v1.json";
        const loaded = await window.KulaTriage.loadRuleSet(ruleUrl);
        this.ruleSet = loaded.ruleSet;
        this.ruleWarning = loaded.fallbackWarning;
      } catch (err) {
        this.ruleWarning = "Warning: Clinical rules could not be loaded.";
      }

      // 5. Load local IndexedDB records
      await this.refreshLocalData();

      // Default village on registration form
      if (this.session.villages && this.session.villages.length > 0) {
        this.regForm.village_id = String(this.session.villages[0].id);
      }

      // 6. Listen for online/offline events & auto-sync on reconnect
      window.addEventListener("online", () => {
        this.online = true;
        this.triggerSync();
      });
      window.addEventListener("offline", () => {
        this.online = false;
      });

      this.ready = true;
      if (this.online && this.pendingCount > 0) {
        this.triggerSync();
      }
    },

    async refreshLocalData() {
      this.patients = await window.KulaDB.db.patients.reverse().toArray();
      this.visits = await window.KulaDB.db.visits.reverse().toArray();
      this.referrals = await window.KulaDB.db.referrals.reverse().toArray();
      this.drafts = await window.KulaDB.db.drafts.toArray();
      this.outboxItems = await window.KulaDB.db.outbox.reverse().limit(50).toArray();
      this.pendingCount = await window.KulaSync.getPendingCount();
    },

    villageName(villageId) {
      const list = (this.session && this.session.villages) || [];
      const found = list.find((v) => Number(v.id) === Number(villageId));
      return found ? found.name : "—";
    },

    formatAge(months) {
      if (months === null || months === undefined || months === "") return "—";
      const m = Number(months);
      if (Number.isNaN(m)) return "—";
      if (m < 24) return `${m} ${m === 1 ? "month" : "months"}`;
      if (m < 60) {
        const yrs = Math.floor(m / 12);
        const rem = m % 12;
        return rem ? `${yrs} yrs ${rem} mos` : `${yrs} years`;
      }
      return `${Math.floor(m / 12)} years`;
    },

    getProtocol(ageMonths, sex, isPregnant = false) {
      const hasAge = ageMonths !== null && ageMonths !== undefined && ageMonths !== "";
      const m = hasAge ? Number(ageMonths) : 0;
      const isUnder5 = m < 60;
      const isAdolescentOrAdult = m >= 60;
      const isReproductiveFemale = sex === "F" && m >= 144;
      const isAdolescentOrAdultMale = sex === "M" && m >= 144;

      if (isUnder5) {
        return {
          code: "SICK_CHILD_U5",
          label: "Child Under 5 (WHO IMCI)",
          shortLabel: "Child <5y",
          isUnder5,
          isAdolescentOrAdult,
          isReproductiveFemale: false,
          isAdolescentOrAdultMale: false,
        };
      }
      if (isReproductiveFemale && isPregnant) {
        return {
          code: "MATERNAL",
          label: "Maternal / Pregnancy Triage",
          shortLabel: "Maternal",
          isUnder5,
          isAdolescentOrAdult,
          isReproductiveFemale,
          isAdolescentOrAdultMale,
        };
      }
      if (m < 216) {
        return {
          code: "CHILD_ADOLESCENT",
          label: sex === "F" ? "Older Child / Adolescent Female (5–17 yrs)" : "Older Child / Adolescent Male (5–17 yrs)",
          shortLabel: "5–17 yrs",
          isUnder5,
          isAdolescentOrAdult,
          isReproductiveFemale,
          isAdolescentOrAdultMale,
        };
      }
      if (sex === "F") {
        return {
          code: "ADULT_FEMALE",
          label: "Adult Female (18+ yrs)",
          shortLabel: "Adult Female",
          isUnder5,
          isAdolescentOrAdult,
          isReproductiveFemale,
          isAdolescentOrAdultMale,
        };
      }
      return {
        code: "ADULT_MALE",
        label: "Adult Male (18+ yrs)",
        shortLabel: "Adult Male",
        isUnder5,
        isAdolescentOrAdult,
        isReproductiveFemale,
        isAdolescentOrAdultMale,
      };
    },

    checkupTypeLabel(code) {
      const map = {
        SICK_CHILD_U5: "Child Under 5 (IMCI)",
        CHILD_ADOLESCENT: "Child / Adolescent (5–17 yrs)",
        ADULT_MALE: "Adult Male (18+)",
        ADULT_FEMALE: "Adult Female (18+)",
        MATERNAL: "Maternal / Pregnancy",
      };
      return map[code] || code || "General Triage";
    },

    get chiefComplaintOptions() {
      const proto = this.activeProtocol;
      const opts = [
        { id: "fever", label: this.t("complaint.fever", "Fever / Hot Body") },
        { id: "cough", label: this.t("complaint.cough", "Cough / Breathing Problem") },
        { id: "diarrhoea", label: this.t("complaint.diarrhoea", "Diarrhoea / Vomiting") },
        { id: "weakness", label: this.t("complaint.weakness", "Weakness / Fainting / Convulsions") },
      ];
      if (proto.isAdolescentOrAdult) {
        opts.push(
          { id: "abdominal_pain", label: this.t("complaint.abdominal_pain", "Stomach / Abdominal Pain") },
          { id: "chest_pain", label: this.t("complaint.chest_pain", "Chest Pain / Pressure") },
          { id: "bleeding_injury", label: this.t("complaint.bleeding_injury", "Bleeding / Wound / Injury") },
          { id: "urinary", label: this.t("complaint.urinary", "Painful / Difficult Urination") }
        );
      }
      if (proto.isReproductiveFemale) {
        opts.push(
          { id: "pregnancy", label: this.t("complaint.pregnancy", "Pregnancy / Maternity Concern") },
          { id: "vaginal_bleeding", label: this.t("complaint.vaginal_bleeding", "Vaginal Bleeding / Pelvic Pain") }
        );
      }
      if (proto.isAdolescentOrAdultMale) {
        opts.push({ id: "scrotal_groin", label: this.t("complaint.scrotal_groin", "Groin / Scrotal Pain or Swelling") });
      }
      opts.push({ id: "other", label: this.t("complaint.other", "Routine Checkup / Other") });
      return opts;
    },

    chiefComplaintLabels(ids) {
      if (!Array.isArray(ids) || !ids.length) return "—";
      return ids.map((id) => this.t(`complaint.${id}`, id)).join(", ");
    },

    hasChiefComplaint(id) {
      return Array.isArray(this.wizardForm?.symptoms?.chief_complaints) &&
        this.wizardForm.symptoms.chief_complaints.includes(id);
    },

    toggleChiefComplaint(id) {
      if (!this.wizardForm.symptoms) return;
      if (!Array.isArray(this.wizardForm.symptoms.chief_complaints)) {
        this.wizardForm.symptoms.chief_complaints = [];
      }
      const list = this.wizardForm.symptoms.chief_complaints;
      const idx = list.indexOf(id);
      const selected = idx === -1;
      if (selected) {
        list.push(id);
      } else {
        list.splice(idx, 1);
      }

      // Guide & pre-open matching triage symptom sections from the first clue
      if (id === "fever") this.wizardForm.symptoms.has_fever = selected;
      if (id === "cough") this.wizardForm.symptoms.has_cough = selected;
      if (id === "diarrhoea") this.wizardForm.symptoms.has_diarrhoea = selected;
      if (id === "urinary") this.wizardForm.symptoms.urinary_symptoms = selected;
      if (id === "pregnancy") this.wizardForm.symptoms.is_pregnant = selected;

      this.autosaveDraft();
    },

    get activeProtocol() {
      return this.getProtocol(
        this.wizardForm?.age_months,
        this.activePatient?.sex || this.wizardForm?.sex,
        Boolean(this.wizardForm?.symptoms?.is_pregnant)
      );
    },

    get dangerSignQuestions() {
      return this.dangerSignQuestionsForAge(this.wizardForm?.age_months);
    },

    dangerSignQuestionsForAge(ageMonths) {
      const isUnder5 = ageMonths === null || ageMonths === undefined || ageMonths === "" || Number(ageMonths) < 60;
      if (isUnder5) {
        return [
          { k: "unable_to_drink", label: this.t("ds.unable_to_drink", "Not able to drink or breastfeed?") },
          { k: "vomits_everything", label: this.t("ds.vomits_everything", "Vomits everything?") },
          { k: "convulsions_history", label: this.t("ds.convulsions_history", "Has had convulsions during this illness?") },
          { k: "lethargic_unconscious", label: this.t("ds.lethargic_unconscious", "Lethargic or unconscious?") },
          { k: "convulsing_now", label: this.t("ds.convulsing_now", "Convulsing right now?") },
        ];
      }
      return [
        { k: "chest_pain", label: this.t("ds.chest_pain", "Severe chest pain or pressure?") },
        { k: "severe_breathing", label: this.t("ds.severe_breathing", "Severe difficulty breathing / unable to speak full sentences?") },
        { k: "lethargic_unconscious", label: this.t("ds.confused_unconscious", "Confused, drowsy, or unconscious?") },
        { k: "convulsing_now", label: this.t("ds.seizures_now", "Convulsing / having seizures?") },
        { k: "severe_bleeding", label: this.t("ds.severe_bleeding", "Severe bleeding or major injury/trauma?") },
        { k: "vomits_everything", label: this.t("ds.persistent_vomiting", "Persistent vomiting / unable to keep fluids down?") },
      ];
    },

    symptomSummaryForVisit(visit) {
      if (!visit) return [];
      const s = visit.symptoms || {};
      const rows = [];
      const add = (section, label, value) => rows.push({ section, label, value });

      if (Array.isArray(s.chief_complaints) && s.chief_complaints.length > 0) {
        add("Chief Complaint", "What brought the patient in", this.chiefComplaintLabels(s.chief_complaints));
      }
      if (s.chief_complaint_note && s.chief_complaint_note.trim()) {
        add("Chief Complaint", "Patient / caregiver words", s.chief_complaint_note.trim());
      }

      if (s.bp_systolic || s.bp_diastolic) {
        add("Vitals", "Blood Pressure", `${s.bp_systolic || "—"}/${s.bp_diastolic || "—"} mmHg`);
      }

      if (s.has_cough) {
        add("Cough / Breathing", "Cough or difficult breathing", `Yes (${s.cough_days || 0} days)`);
        if (s.chest_indrawing !== undefined && (visit.age_months === null || Number(visit.age_months) < 60)) {
          add("Cough / Breathing", "Lower chest indrawing", s.chest_indrawing ? "Yes" : "No");
        }
        if (s.stridor !== undefined && (visit.age_months === null || Number(visit.age_months) < 60)) {
          add("Cough / Breathing", "Stridor in a calm child", s.stridor ? "Yes" : "No");
        }
      } else {
        add("Cough / Breathing", "Cough or difficult breathing", "No");
      }

      if (s.has_diarrhoea) {
        add("Diarrhoea", "Diarrhoea", `Yes (${s.diarrhoea_days || 0} days)`);
        add("Diarrhoea", "Blood in stool", s.blood_in_stool ? "Yes" : "No");
        const signs = [];
        if (s.sunken_eyes) signs.push("Sunken eyes");
        if (s.drinking_poorly) signs.push("Drinking poorly");
        if (s.drinks_eagerly) signs.push("Drinks eagerly");
        if (s.restless_irritable) signs.push("Restless / irritable");
        if (signs.length) add("Diarrhoea", "Dehydration signs", signs.join(", "));
        if (s.skin_pinch) add("Diarrhoea", "Skin pinch", s.skin_pinch.replace("_", " "));
      } else {
        add("Diarrhoea", "Diarrhoea", "No");
      }

      const hasFever = s.has_fever || (visit.temp_c !== null && Number(visit.temp_c) >= 37.5);
      if (hasFever) {
        add("Fever", "Fever / Feels hot", `Yes (${s.fever_days || 0} days)`);
        add("Fever", "Stiff neck", s.stiff_neck ? "Yes" : "No");
        add("Fever", "Malaria RDT", (s.malaria_rdt || "not_done").replace("_", " "));
      } else {
        add("Fever", "Fever / Feels hot", "No");
      }

      if (visit.age_months !== null && Number(visit.age_months) >= 60) {
        add("General Symptoms", "Severe abdominal pain", s.severe_abdominal_pain ? "Yes" : "No");
        add("General Symptoms", "Painful / difficult urination", s.urinary_symptoms ? "Yes" : "No");
        add("General Symptoms", "Infected wound / injury", s.wound_infection ? "Yes" : "No");
      }

      if (s.is_pregnant !== undefined && visit.age_months !== null && Number(visit.age_months) >= 144) {
        const patient = this.patients.find((p) => p.id === visit.patient_id);
        const sex = patient ? patient.sex : null;
        if (sex === "F" || visit.checkup_type === "MATERNAL" || visit.checkup_type === "ADULT_FEMALE") {
          add("Women's / Maternal Health", "Currently pregnant", s.is_pregnant ? "Yes" : "No");
          add("Women's / Maternal Health", "Vaginal bleeding", s.vaginal_bleeding ? "Yes" : "No");
          if (s.is_pregnant) {
            add("Women's / Maternal Health", "Severe headache / blurred vision / swelling", s.preeclampsia_signs ? "Yes" : "No");
            add("Women's / Maternal Health", "Reduced / absent fetal movement", s.reduced_fetal_movement ? "Yes" : "No");
          }
        } else if (sex === "M" || visit.checkup_type === "ADULT_MALE") {
          add("Men's Health", "Acute scrotal / groin pain or swelling", s.scrotal_pain_swelling ? "Yes" : "No");
        }
      }

      return rows;
    },

    get filteredHistoryVisits() {
      const q = (this.historyQuery || "").toLowerCase().trim();
      const lvl = this.historyLevelFilter;
      return this.visits.filter((v) => {
        if (lvl !== "ALL" && v.final_triage_level !== lvl) return false;
        if (!q) return true;
        const p = this.patients.find((pt) => pt.id === v.patient_id);
        const hay = `${p?.full_name || ""} ${p?.patient_number || ""} ${this.villageName(v.village_id)} ${v.final_triage_level} ${this.checkupTypeLabel(v.checkup_type)}`.toLowerCase();
        return hay.includes(q);
      });
    },

    openVisitDetail(visit, returnView = "history") {
      if (!visit) return;
      this.selectedVisit = visit;
      this.selectedVisitPatient = this.patients.find((p) => p.id === visit.patient_id) || null;
      this.selectedVisitReferral = this.referrals.find((r) => r.visit_id === visit.id) || null;
      this.visitDetailReturnView = returnView;
      this.navigate("visit_detail");
    },

    get regAgeIsMinor() {
      if (this.regForm.age_value !== "" && this.regForm.age_value !== null) {
        const months =
          this.regForm.age_unit === "years"
            ? Number(this.regForm.age_value) * 12
            : Number(this.regForm.age_value);
        return months < 216;
      }
      if (this.regForm.date_of_birth) {
        const dob = new Date(this.regForm.date_of_birth);
        const months = Math.max(0, Math.floor((Date.now() - dob.getTime()) / (1000 * 60 * 60 * 24 * 30.44)));
        return months < 216;
      }
      return false;
    },

    get todayVisitCount() {
      const today = new Date().toISOString().slice(0, 10);
      return this.visits.filter((v) => (v.recorded_at_device || "").startsWith(today)).length;
    },

    get filteredPatients() {
      const q = (this.searchQuery || "").toLowerCase().trim();
      if (!q) return this.patients;
      return this.patients.filter((p) => {
        const vName = this.villageName(p.village_id).toLowerCase();
        const hay = `${p.patient_number} ${p.full_name} ${p.caregiver_name || ""} ${vName}`.toLowerCase();
        if (hay.includes(q)) return true;
        // Simple fuzzy fallback on patient full name
        return q.length >= 4 && window.KulaDB.editDistance(p.full_name, q) <= 2;
      });
    },

    navigate(target) {
      this.savedMessage = "";
      this.view = target;
      window.scrollTo(0, 0);
    },

    // --- Patient Registration (UC1) ---
    openRegister() {
      this.registerReturnView = this.view === "home" ? "home" : "patients";
      this.regError = "";
      this.duplicateMatches = [];
      this.showDuplicateModal = false;
      this.regForm = {
        full_name: "",
        age_value: "",
        age_unit: "years",
        age_months_at_reg: "",
        date_of_birth: "",
        sex: "M",
        village_id: this.session.villages.length ? String(this.session.villages[0].id) : "",
        caregiver_name: "",
        phone: "",
        consent_given: true,
      };
      this.navigate("register");
    },

    async submitPatient(bypassDuplicate = false) {
      this.regError = "";
      if (!this.regForm.full_name.trim()) {
        this.regError = "Patient full name is required.";
        return;
      }
      if (this.regForm.age_value === "" && !this.regForm.date_of_birth) {
        this.regError = "Enter age (in years or months) or date of birth.";
        return;
      }
      if (!this.regForm.village_id) {
        this.regError = "Please select a village.";
        return;
      }

      // Compute age in months from age_value + age_unit, or from DOB
      let computedMonths = null;
      if (this.regForm.age_value !== "" && this.regForm.age_value !== null) {
        const num = Number(this.regForm.age_value);
        if (Number.isNaN(num) || num < 0) {
          this.regError = "Please enter a valid age.";
          return;
        }
        computedMonths = this.regForm.age_unit === "years" ? Math.round(num * 12) : Math.round(num);
      } else if (this.regForm.date_of_birth) {
        const dob = new Date(this.regForm.date_of_birth);
        computedMonths = Math.max(0, Math.floor((Date.now() - dob.getTime()) / (1000 * 60 * 60 * 24 * 30.44)));
      }
      if (computedMonths > 1200) {
        this.regError = "Age cannot exceed 100 years (1200 months).";
        return;
      }
      this.regForm.age_months_at_reg = computedMonths;

      if (computedMonths !== null && computedMonths < 216 && !this.regForm.caregiver_name.trim()) {
        this.regError = "Caregiver name is required for patients under 18 years.";
        return;
      }
      if (!this.regForm.consent_given) {
        this.regError = "Please confirm verbal consent before registering.";
        return;
      }

      if (!bypassDuplicate) {
        const matches = await window.KulaDB.findPotentialDuplicates(this.regForm.full_name, this.regForm.village_id);
        if (matches.length > 0) {
          this.duplicateMatches = matches;
          this.showDuplicateModal = true;
          return;
        }
      }

      this.showDuplicateModal = false;
      const created = await window.KulaDB.createPatientOffline(this.regForm);
      await this.refreshLocalData();
      await this.openPatientDetail(created.id);
      if (this.online) this.triggerSync();
    },

    // --- Patient Detail & History (UC1b / UC5) ---
    async openPatientDetail(patientId) {
      const p = await window.KulaDB.db.patients.get(patientId);
      if (!p) return;
      this.activePatient = p;
      this.activePatientVisits = await window.KulaDB.db.visits
        .where("patient_id")
        .equals(patientId)
        .reverse()
        .toArray();
      this.activePatientReferrals = await window.KulaDB.db.referrals
        .where("patient_id")
        .equals(patientId)
        .reverse()
        .toArray();
      this.navigate("patient_detail");
    },

    // --- 4-Step Dynamic Age & Gender Assessment Wizard (UC3) ---
    defaultWizardForm(patient) {
      const ageMonths = patient.age_months_at_reg !== null && patient.age_months_at_reg !== undefined ? Number(patient.age_months_at_reg) : 12;
      const useMonths = ageMonths < 60;
      return {
        patient_id: patient.id,
        village_id: patient.village_id,
        sex: patient.sex || "M",
        age_months: ageMonths,
        age_input_unit: useMonths ? "months" : "years",
        age_input_value: useMonths ? ageMonths : Math.floor(ageMonths / 12),
        weight_kg: "",
        temp_c: "",
        resp_rate: "",
        danger_signs: {
          // Under-5 IMCI
          unable_to_drink: false,
          vomits_everything: false,
          convulsions_history: false,
          lethargic_unconscious: false,
          convulsing_now: false,
          // 5+ / Adult emergency signs
          chest_pain: false,
          severe_breathing: false,
          severe_bleeding: false,
        },
        symptoms: {
          // Chief complaint (Step 1 first clue)
          chief_complaints: [],
          chief_complaint_note: "",
          // Core symptoms (all ages)
          has_cough: false,
          cough_days: 0,
          chest_indrawing: false,
          stridor: false,
          has_diarrhoea: false,
          diarrhoea_days: 0,
          blood_in_stool: false,
          sunken_eyes: false,
          drinking_poorly: false,
          drinks_eagerly: false,
          restless_irritable: false,
          skin_pinch: "normal", // normal | slow | very_slow
          has_fever: false,
          fever_days: 0,
          stiff_neck: false,
          malaria_rdt: "not_done", // positive | negative | not_done
          // 5+ / Adult vitals & symptoms
          bp_systolic: "",
          bp_diastolic: "",
          severe_abdominal_pain: false,
          urinary_symptoms: false,
          wound_infection: false,
          // Female (12+ yrs) / Maternal
          is_pregnant: false,
          vaginal_bleeding: false,
          preeclampsia_signs: false,
          reduced_fetal_movement: false,
          // Male (12+ yrs)
          scrotal_pain_swelling: false,
        },
      };
    },

    syncWizardAge() {
      if (this.wizardForm.age_input_value === "" || this.wizardForm.age_input_value === null) {
        this.wizardForm.age_months = "";
      } else {
        const val = Number(this.wizardForm.age_input_value);
        this.wizardForm.age_months =
          this.wizardForm.age_input_unit === "years" ? Math.round(val * 12) : Math.round(val);
      }
      this.autosaveDraft();
    },

    async startAssessment(patient) {
      this.activePatient = patient;
      const defaults = this.defaultWizardForm(patient);
      const existingDraft = await window.KulaDB.db.drafts.get(patient.id);
      if (existingDraft && existingDraft.form_data) {
        this.wizardForm = {
          ...defaults,
          ...existingDraft.form_data,
          sex: patient.sex || defaults.sex,
          danger_signs: { ...defaults.danger_signs, ...(existingDraft.form_data.danger_signs || {}) },
          symptoms: { ...defaults.symptoms, ...(existingDraft.form_data.symptoms || {}) },
        };
        this.wizardStep = existingDraft.step || 1;
      } else {
        this.wizardForm = defaults;
        this.wizardStep = 1;
      }
      await this.autosaveDraft();
      this.navigate("wizard");
    },

    async resumeFirstDraft() {
      if (!this.drafts.length) return;
      const draft = this.drafts[0];
      const p = await window.KulaDB.db.patients.get(draft.patient_id);
      if (p) await this.startAssessment(p);
    },

    async discardDraft(patientId, fromWizard = false) {
      if (!patientId) return;
      const ok = confirm("Cancel and discard this unfinished assessment?");
      if (!ok) return;
      await window.KulaDB.db.drafts.delete(patientId);
      this.drafts = await window.KulaDB.db.drafts.toArray();
      if (fromWizard || (this.activePatient && this.activePatient.id === patientId && ["wizard", "result"].includes(this.view))) {
        this.wizardStep = 1;
        this.triageResult = null;
        this.navigate("home");
      }
      this.showToast("Assessment cancelled.");
    },

    async cancelAssessment() {
      if (!this.activePatient) {
        this.navigate("home");
        return;
      }
      await this.discardDraft(this.activePatient.id, true);
    },

    async autosaveDraft() {
      if (!this.activePatient) return;
      await window.KulaDB.db.drafts.put({
        patient_id: this.activePatient.id,
        patient_name: this.activePatient.full_name,
        patient_number: this.activePatient.patient_number,
        step: this.wizardStep,
        form_data: JSON.parse(JSON.stringify(this.wizardForm)),
        updated_at: new Date().toISOString(),
      });
      this.drafts = await window.KulaDB.db.drafts.toArray();
    },

    async nextStep() {
      if (this.wizardStep < 5) {
        this.wizardStep++;
        await this.autosaveDraft();
        window.scrollTo(0, 0);
      }
    },

    async prevStep() {
      if (this.wizardStep > 1) {
        this.wizardStep--;
        await this.autosaveDraft();
        window.scrollTo(0, 0);
      }
    },

    // --- On-Device Triage Evaluation (UC4) ---
    async runTriage() {
      const priorVisits = await window.KulaDB.db.visits
        .where("patient_id")
        .equals(this.activePatient.id)
        .toArray();
      const priorReferrals = await window.KulaDB.db.referrals
        .where("patient_id")
        .equals(this.activePatient.id)
        .toArray();

      const evalInput = {
        ...this.wizardForm,
        sex: this.activePatient.sex || this.wizardForm.sex || "M",
      };
      const evalResult = window.KulaTriage.evaluate(evalInput, this.ruleSet, priorVisits, priorReferrals);
      const protocol = this.getProtocol(
        this.wizardForm.age_months,
        this.activePatient.sex,
        Boolean(this.wizardForm.symptoms?.is_pregnant)
      );

      this.activeVisit = {
        id: window.KulaDB.generateUUID(),
        patient_id: this.activePatient.id,
        village_id: this.activePatient.village_id,
        checkup_type: protocol.code,
        rule_set_version: evalResult.rule_set_version,
        age_months: this.wizardForm.age_months !== "" ? Number(this.wizardForm.age_months) : null,
        weight_kg: this.wizardForm.weight_kg !== "" ? Number(this.wizardForm.weight_kg) : null,
        temp_c: this.wizardForm.temp_c !== "" ? Number(this.wizardForm.temp_c) : null,
        resp_rate: this.wizardForm.resp_rate !== "" ? Number(this.wizardForm.resp_rate) : null,
        danger_signs: JSON.parse(JSON.stringify(this.wizardForm.danger_signs)),
        symptoms: JSON.parse(JSON.stringify(this.wizardForm.symptoms)),
        system_triage_level: evalResult.system_triage_level,
        final_triage_level: evalResult.system_triage_level,
        is_overridden: false,
        override_reason: "",
        fired_rules: evalResult.fired_rules,
        history_alerts: evalResult.history_alerts,
        recorded_at_device: new Date().toISOString(),
        _persisted: false,
      };

      // Prefill referral note summary from fired rules & chief complaint
      const reasons = evalResult.fired_rules.map((r) => r.label).join("; ") || "Clinical review requested";
      const ccList = this.wizardForm.symptoms?.chief_complaints || [];
      const ccText = ccList.length ? ` Complaint: ${this.chiefComplaintLabels(ccList)}.` : "";
      const bpText =
        this.wizardForm.symptoms?.bp_systolic || this.wizardForm.symptoms?.bp_diastolic
          ? `, BP: ${this.wizardForm.symptoms.bp_systolic || "—"}/${this.wizardForm.symptoms.bp_diastolic || "—"}`
          : "";
      this.referralForm = {
        destination_facility: "General Hospital " + ((this.session.facility && this.session.facility.lga) || ""),
        urgency: evalResult.system_triage_level === "RED" ? "URGENT" : "ROUTINE",
        summary_note: `Patient ${this.activePatient.patient_number} (${this.formatAge(this.activeVisit.age_months)}, ${this.activePatient.sex === "F" ? "Female" : "Male"} — ${protocol.shortLabel}):${ccText} ${reasons}. Temp: ${this.activeVisit.temp_c || "—"}°C, RR: ${this.activeVisit.resp_rate || "—"}/min, Wt: ${this.activeVisit.weight_kg || "—"} kg${bpText}.`,
      };
      this.overrideOpen = false;
      this.overrideReason = "";
      this.referralOpen = evalResult.system_triage_level === "RED";
      this.activeReferral = null;

      this.navigate("result");
    },

    applyOverride() {
      if (!this.overrideReason.trim()) {
        alert("A reason is required to override the triage level.");
        return;
      }
      this.activeVisit.final_triage_level = this.overrideLevel;
      this.activeVisit.is_overridden = this.overrideLevel !== this.activeVisit.system_triage_level;
      this.activeVisit.override_reason = this.overrideReason.trim();
      this.overrideOpen = false;
    },

    async saveVisitAndFinish(includeReferral = false) {
      if (!this.activeVisit) return;
      if (this.activeVisit._persisted) {
        this.navigate("home");
        return;
      }

      if (includeReferral && !(this.referralForm.destination_facility || "").trim()) {
        alert("Please enter a Destination Hospital / Facility for the referral note.");
        return;
      }

      // Deep-clone to strip Alpine.js reactive Proxy wrappers before writing to IndexedDB
      const visitPayload = JSON.parse(JSON.stringify(this.activeVisit));
      delete visitPayload._persisted;

      const refPayload = includeReferral
        ? JSON.parse(JSON.stringify(this.referralForm))
        : null;

      try {
        const saved = await window.KulaDB.saveVisitAndReferralOffline(visitPayload, refPayload);
        this.activeVisit._persisted = true;
        this.activeReferral = saved.referral;
        await this.refreshLocalData();

        if (this.online) {
          this.triggerSync();
        }
        this.navigate("home");
        this.savedMessage = refPayload
          ? "Visit and Referral Note saved offline & queued for sync."
          : "Visit saved offline & queued for sync.";
      } catch (err) {
        console.error("Failed to save visit/referral:", err);
        alert("Could not save visit: " + (err && err.message ? err.message : "storage error"));
      }
    },

    // --- Sync (UC6) ---
    async triggerSync() {
      await window.KulaSync.syncNow(async (status) => {
        this.syncState = status.state;
        this.pendingCount = status.pending;
        this.syncMessage = status.message || "";
        if (status.clockSkewWarning) this.clockSkewWarning = true;
        if (status.lastSyncedAt && this.session) {
          this.session.last_synced_at = status.lastSyncedAt;
          await window.KulaDB.saveSession(this.session);
        }
        await this.refreshLocalData();
      });
    },

    // --- Logout ---
    async logout() {
      if (this.pendingCount > 0) {
        const ok = confirm(
          `You have ${this.pendingCount} unsynced record(s). Signing out will keep them on this device, but you must sign in again to sync them. Continue?`
        );
        if (!ok) return;
      }
      if (this.online && this.session && this.session.token) {
        fetch("/api/v1/auth/logout/", {
          method: "POST",
          headers: { Authorization: `Token ${this.session.token}` },
        }).catch(() => {});
      }
      await window.KulaDB.clearSession();
      window.location.href = "/app/login/";
    },
  };
}
