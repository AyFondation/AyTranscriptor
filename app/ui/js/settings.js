// version: 3
// path: app/ui/js/settings.js
// project: AyFondation/AyTranscriptor
// requirements: TR-FUN-270, TR-FUN-180, TR-FUN-960
// Description: the «Réglages» screen — the speech-recognition models of the catalogue with
//   their French label and description, the current one marked, the absent ones greyed out;
//   a click on an available model makes it the one of the next recordings. The language of
//   the next recordings: found automatically (default), or forced to French or English. Texts in
//   the language of the interface.

import {ApiError, chooseLanguage, chooseModel, getLanguage, listModels} from './api.js';
import {$, target, toast} from './dom.js';
import {language, t} from './i18n.js';

/** @typedef {import('./contracts.js').ModelInfo} ModelInfo */

/**
 * Fills the «Réglages» screen from the server.
 * @requirements TR-FUN-270, TR-FUN-960
 * @returns {Promise<void>}
 */
export async function loadSettings() {
  $('#merr').hidden = true;
  try {
    render((await listModels()).models);
    renderLanguage((await getLanguage()).language);
  } catch {
    fail(t('settings.readFailed'));
  }
}

/** @param {string} message */
function fail(message) {
  const e = $('#merr');
  e.textContent = message;
  e.hidden = false;
}

/** @param {ModelInfo[]} models */
function render(models) {
  $('#models').replaceChildren(...models.filter(m => m.role === 'speech').map(option));
}

/**
 * @param {ModelInfo} m
 * @returns {HTMLButtonElement}
 */
function option(m) {
  const b = document.createElement('button');
  b.className = 'model';
  b.dataset.key = m.key;
  b.setAttribute('aria-pressed', String(m.current));
  b.disabled = !m.available;
  const name = document.createElement('b');
  name.textContent = label(m);
  const about = document.createElement('small');
  about.textContent = language() === 'en' ? m.description_en : m.description;
  b.append(name, about);
  if (m.current) b.append(tag('on', t('settings.chosen')));
  if (!m.available) b.append(tag('off', t('settings.absent')));
  return b;
}

/**
 * The model's name in the language of the interface.
 * @param {ModelInfo} m
 */
function label(m) {
  return language() === 'en' ? m.label_en : m.label;
}

/**
 * @param {string} kind
 * @param {string} text
 */
function tag(kind, text) {
  const s = document.createElement('span');
  s.className = 'tag ' + kind;
  s.textContent = text;
  return s;
}

/**
 * Chooses the clicked model, if it is available and not already the current one.
 * @requirements TR-FUN-270, TR-FUN-960
 * @param {Event} e
 * @returns {Promise<void>}
 */
export async function onModelClick(e) {
  const b = target(e).closest('button.model');
  if (!(b instanceof HTMLButtonElement) || b.disabled || b.getAttribute('aria-pressed') === 'true') return;
  const key = b.dataset.key ?? '';
  $('#merr').hidden = true;
  try {
    const list = await chooseModel(key);
    render(list.models);
    const chosen = list.models.find(m => m.key === key);
    toast(t('settings.modelNoted', {name: chosen ? label(chosen) : key}));
  } catch (error) {
    if (error instanceof ApiError && error.status === 409) {
      await loadSettings();
      fail(t('settings.modelGone'));
    } else {
      fail(t('settings.modelFailed'));
    }
  }
}

/** Choices of the language of the recordings and their text (TR-FUN-180.4). */
const LANGUAGES = /** @type {const} */ ([['auto', 'settings.languageAuto'], ['fr', 'language.fr'], ['en', 'language.en']]);

/** @param {string} current */
function renderLanguage(current) {
  $('#langs').innerHTML = LANGUAGES.map(([value, key]) =>
    `<button class="opt" data-lang="${value}" aria-pressed="${value === current}">${t(key)}</button>`).join('');
}

/**
 * Chooses the clicked language of the recordings.
 * @requirements TR-FUN-180, TR-FUN-960
 * @param {Event} e
 * @returns {Promise<void>}
 */
export async function onLanguageClick(e) {
  const b = target(e).closest('button[data-lang]');
  if (!(b instanceof HTMLButtonElement) || b.getAttribute('aria-pressed') === 'true') return;
  const value = /** @type {'auto'|'fr'|'en'} */ (b.dataset.lang);
  $('#merr').hidden = true;
  try {
    renderLanguage((await chooseLanguage(value)).language);
    toast(t('settings.languageNoted'));
  } catch {
    fail(t('settings.languageFailed'));
  }
}

