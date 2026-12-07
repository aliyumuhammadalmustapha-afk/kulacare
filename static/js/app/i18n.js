/**
 * KulaCare i18n Loader (100% Offline-Capable)
 * Supports live switching between English (en), Hausa (ha), and Nigerian Pidgin (pcm)
 * without losing any in-progress triage consultation data.
 */
(function (window) {
  "use strict";

  const STORAGE_KEY = "kulacare_locale";

  const state = {
    locale: "en",
    dict: {},
    fallbackDict: {},
    loaded: false,
    languages: [
      { code: "en", label: "English", native: "English", available: true },
      { code: "ha", label: "Hausa", native: "Hausa", available: true },
      { code: "pcm", label: "Nigerian Pidgin", native: "Naija Pidgin", available: true },
      { code: "yo", label: "Yoruba", native: "Yorùbá", available: false },
      { code: "ig", label: "Igbo", native: "Asụsụ Igbo", available: false },
    ],
  };

  function getSavedLocale() {
    try {
      const saved = window.localStorage.getItem(STORAGE_KEY);
      if (saved && state.languages.some((l) => l.code === saved && l.available)) {
        return saved;
      }
    } catch (e) {}
    return "en";
  }

  async function loadDict(locale) {
    const res = await fetch(`/static/i18n/${locale}.json`);
    if (!res.ok) throw new Error(`Failed to load /static/i18n/${locale}.json`);
    return await res.json();
  }

  async function init(preferredLocale) {
    const target = preferredLocale || getSavedLocale();
    try {
      // Always keep English loaded as a safe fallback
      if (!Object.keys(state.fallbackDict).length) {
        state.fallbackDict = await loadDict("en");
      }
      if (target === "en") {
        state.dict = state.fallbackDict;
        state.locale = "en";
      } else {
        const loaded = await loadDict(target);
        state.dict = { ...state.fallbackDict, ...loaded };
        state.locale = target;
      }
      state.loaded = true;
      document.documentElement.lang = state.locale;
      try {
        window.localStorage.setItem(STORAGE_KEY, state.locale);
      } catch (e) {}
    } catch (err) {
      console.warn("i18n load fallback:", err);
      if (Object.keys(state.fallbackDict).length) {
        state.dict = state.fallbackDict;
        state.locale = "en";
      }
    }
    return state.dict;
  }

  async function setLocale(locale) {
    const lang = state.languages.find((l) => l.code === locale && l.available);
    if (!lang) return state.dict;
    return await init(locale);
  }

  function t(key, fallback) {
    return state.dict[key] || state.fallbackDict[key] || fallback || key;
  }

  window.KulaI18n = { state, init, setLocale, getSavedLocale, t };
})(window);
