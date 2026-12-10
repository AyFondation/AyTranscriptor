// version: 1
// path: app/ui/js/i18n.js
// project: AyFondation/AyTranscriptor
// requirements: TR-FUN-960
// Description: the language of the interface — French or English, from the browser's
//   preferred language on first use, then the user's choice kept in the browser — and the
//   texts of that language (`t`). No DOM access: the page applies the texts (`dom.js`) and
//   listens to changes (`onLanguage`).

import {FR} from './texts-fr.js';
import {EN} from './texts-en.js';

/** @typedef {import('./texts-fr.js').TextKey} TextKey */
/** @typedef {'fr'|'en'} UiLanguage */

/** Where the choice is kept in the browser. */
export const LANGUAGE_KEY = 'transcripteur-language';

/** @type {Record<UiLanguage, Record<TextKey, string>>} */
const TABLES = {fr: FR, en: EN};
/** Locale of dates and numbers of each language. */
const LOCALES = {fr: 'fr-FR', en: 'en-GB'};

/** @type {Array<(language: UiLanguage) => void>} */
const listeners = [];
let current = first();

/**
 * The language of the first use: the choice kept in the browser, otherwise English when the
 * browser prefers English, French otherwise (TR-FUN-960.1).
 * @returns {UiLanguage}
 */
function first() {
  let kept = null;
  try { kept = localStorage.getItem(LANGUAGE_KEY); } catch { /* storage unavailable */ }
  if (kept === 'fr' || kept === 'en') return kept;
  const preferred = (navigator.languages && navigator.languages[0]) || navigator.language || '';
  return preferred.toLowerCase().startsWith('en') ? 'en' : 'fr';
}

/**
 * The current language of the interface.
 * @requirements TR-FUN-960
 * @returns {UiLanguage}
 */
export function language() {
  return current;
}

/**
 * Changes the language of the interface, keeps the choice and tells the listeners.
 * @requirements TR-FUN-960
 * @param {UiLanguage} value
 * @returns {void}
 */
export function setLanguage(value) {
  if (value === current) return;
  current = value;
  try { localStorage.setItem(LANGUAGE_KEY, value); } catch { /* storage unavailable */ }
  for (const listener of listeners) listener(value);
}

/**
 * Calls `listener` after every change of language.
 * @requirements TR-FUN-960
 * @param {(language: UiLanguage) => void} listener
 * @returns {void}
 */
export function onLanguage(listener) {
  listeners.push(listener);
}

/**
 * A text of a given language, its `{name}` marks replaced by `values` (inserted as they are:
 * the caller escapes what goes into HTML).
 * @requirements TR-FUN-960
 * @param {UiLanguage} lang
 * @param {TextKey} key
 * @param {Record<string, string|number>} [values]
 * @returns {string}
 */
export function textIn(lang, key, values = {}) {
  const template = TABLES[lang][key] ?? FR[key] ?? key;
  return template.replace(/\{(\w+)\}/g, (mark, name) => name in values ? String(values[name]) : mark);
}

/**
 * A text in the current language.
 * @requirements TR-FUN-960
 * @param {TextKey} key
 * @param {Record<string, string|number>} [values]
 * @returns {string}
 */
export function t(key, values = {}) {
  return textIn(current, key, values);
}

/**
 * The singular (`.one`) or plural (`.other`) form of a text, `{n}` filled with `n`.
 * @requirements TR-FUN-960
 * @param {string} key without its `.one` / `.other` ending
 * @param {number} n
 * @param {Record<string, string|number>} [values]
 * @returns {string}
 */
export function plural(key, n, values = {}) {
  const form = /** @type {TextKey} */ (`${key}.${n > 1 ? 'other' : 'one'}`);
  return t(form, {n, ...values});
}

/**
 * A decimal number written the way of the current language («1,5» / "1.5").
 * @requirements TR-FUN-960
 * @param {number} value
 * @param {number} digits
 * @returns {string}
 */
export function decimal(value, digits) {
  const text = value.toFixed(digits);
  return current === 'fr' ? text.replace('.', ',') : text;
}

/**
 * The locale of dates and times of the current language.
 * @requirements TR-FUN-960
 * @returns {string}
 */
export function locale() {
  return LOCALES[current];
}

/**
 * The number of a default speaker name in either language («Voix 3», "Voice 3"), or null.
 * @requirements TR-FUN-960
 * @param {string} name
 * @returns {string|null}
 */
export function defaultNumber(name) {
  const m = /^(?:Voix|Voice) (\d+)$/.exec(name);
  return m ? m[1] : null;
}
