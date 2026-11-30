// Interface language. Keys are the English text itself, so templates stay readable and anything not yet
// translated falls back to English:   t("No numbers yet")   t("Expires in {n} days", { n })
// Plurals: tn(n, "{n} people") looks up {one, few, many, other} forms (English ones live in locales/en.js).
// A param can itself be a message: { reason: { key: "Customer asked for a person", params: {} } }.
// `python3 frontend/scripts/i18n_check.py` lists phrases a language is missing.
import { reactive } from "vue";
import en from "./locales/en.js";
import fr from "./locales/fr.js";
import ro from "./locales/ro.js";
import ru from "./locales/ru.js";
import zh from "./locales/zh.js";

export const LANGUAGES = [
  { code: "en", name: "English" },
  { code: "fr", name: "Français" },
  { code: "zh", name: "简体中文" },
  { code: "ru", name: "Русский" },
  { code: "ro", name: "Română" },
];
const CATALOGS = { en, fr, zh, ru, ro };
const TAGS = { en: "en", fr: "fr", zh: "zh-CN", ru: "ru", ro: "ro" };
const STORE = "agentry-lang";

function detect() {
  try {
    const saved = localStorage.getItem(STORE);
    if (saved && CATALOGS[saved]) return saved;
  } catch { /* storage can be unavailable */ }
  for (const l of navigator.languages || [navigator.language || "en"]) {
    const code = String(l).toLowerCase().split("-")[0];
    if (CATALOGS[code]) return code;
  }
  return "en";
}

export const i18n = reactive({ locale: "en" });

export function setLocale(code) {
  const next = CATALOGS[code] ? code : "en";
  i18n.locale = next;
  try { localStorage.setItem(STORE, next); } catch { /* ignore */ }
  document.documentElement.lang = TAGS[next];
}
setLocale(detect());

export const localeTag = () => TAGS[i18n.locale] || "en";

function fill(text, params) {
  if (!params) return text;
  return text.replace(/\{(\w+)\}/g, (m, name) => {
    const v = params[name];
    if (v === undefined || v === null) return m;
    if (typeof v === "object" && v.key) return t(v.key, v.params);   // nested message
    return String(v);
  });
}

/** Translate `key` (the English text) and fill in {placeholders}. */
export function t(key, params) {
  if (key === undefined || key === null) return "";
  const entry = CATALOGS[i18n.locale]?.[key] ?? en[key];
  const text = typeof entry === "string" ? entry : typeof entry === "object" && entry ? entry.other ?? key : key;
  return fill(text, params);
}

/** A team role ("owner", "agent"…) by name. Separate keys, because "Agent" the role is a person,
 *  while "Agent" elsewhere means an AI agent, and some languages use different words. */
export function roleName(role) {
  return role ? t(`role:${role}`) : "";
}

/** Plural: `key` is the English plural ("{n} people"); each language gives {one, few, many, other}. */
export function tn(n, key, params) {
  const entry = CATALOGS[i18n.locale]?.[key] ?? en[key];
  let text = key;
  if (typeof entry === "object" && entry) {
    const form = new Intl.PluralRules(localeTag()).select(n);
    text = entry[form] ?? entry.other ?? key;
  } else if (typeof entry === "string") text = entry;
  return fill(text, { n, ...params });
}

/** A message stored as {key, params} (inbox notes, handoff reasons) or a plain string. */
export function tm(msg, fallback = "") {
  if (!msg) return fallback;
  if (typeof msg === "string") return t(msg);
  return t(msg.key, msg.params);
}
