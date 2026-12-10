// version: 4
// path: app/ui/js/dom.js
// project: AyFondation/AyTranscriptor
// requirements: TR-FUN-430, TR-FUN-490, TR-FUN-510, TR-FUN-710, TR-FUN-930, TR-FUN-960
// Description: DOM helpers shared by the screens — element lookup, icons, the decorative
//   waveform, the dialog (Escape or a click outside cancels) and the message strip with its
//   optional «Annuler»; the fixed texts of the page in the language of the interface. Split
//   from the validated prototype.

import {esc, PALETTE} from './logic.js';
import {language, t} from './i18n.js';

/** Inline icons. */
export const ICONS = {
  play: '<svg width="20" height="20" viewBox="0 0 24 24" aria-hidden="true"><path d="M7 4.5v15l13-7.5z" fill="currentColor"/></svg>',
  pause: '<svg width="20" height="20" viewBox="0 0 24 24" aria-hidden="true"><path d="M6 4h4v16H6zM14 4h4v16h-4z" fill="currentColor"/></svg>',
  warn: '<svg width="20" height="20" viewBox="0 0 24 24" aria-hidden="true"><path d="M12 3 2 20h20zM12 10v4m0 3v.5" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/></svg>',
  bin: '<svg width="20" height="20" viewBox="0 0 24 24" aria-hidden="true"><path d="M4 7h16M10 11v6M14 11v6M6 7l1 13h10l1-13M9 7V4h6v3" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/></svg>',
  edit: '<svg width="18" height="18" viewBox="0 0 24 24" aria-hidden="true"><path d="M4 20h4L19 9l-4-4L4 16z" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linejoin="round"/></svg>',
};

/**
 * The element matching a selector, which the page always contains.
 * @requirements TR-FUN-930
 * @param {string} selector
 * @returns {HTMLElement}
 */
export function $(selector) {
  const el = document.querySelector(selector);
  if (!(el instanceof HTMLElement)) throw new Error(`missing element ${selector}`);
  return el;
}

/**
 * The input element matching a selector.
 * @requirements TR-FUN-510, TR-FUN-710
 * @param {string} selector
 * @returns {HTMLInputElement}
 */
export function input(selector) {
  const el = $(selector);
  if (!(el instanceof HTMLInputElement) && !(el instanceof HTMLTextAreaElement)) throw new Error(`not a field: ${selector}`);
  return /** @type {HTMLInputElement} */ (el);
}

/**
 * The element an event happened on.
 * @requirements TR-FUN-930
 * @param {Event} e
 * @returns {HTMLElement}
 */
export function target(e) {
  return /** @type {HTMLElement} */ (e.target);
}

/**
 * Draws a decorative waveform of `n` bars in voice colours.
 * @requirements TR-FUN-110
 * @param {HTMLElement} el
 * @param {number} n
 * @returns {void}
 */
export function wave(el, n) {
  const cols = [PALETTE[0], PALETTE[1], PALETTE[2], PALETTE[4]];
  el.innerHTML = Array.from({length: n}, (_, i) => {
    const h = 16 + Math.abs(Math.sin(i * .55) * Math.cos(i * .21)) * 76;
    return `<i style="height:${h.toFixed(0)}px;--c:${cols[Math.floor(i / (n / 4)) % 4]};animation-delay:${(i % 7) * -.16}s"></i>`;
  }).join('');
}

/**
 * @typedef {object} Action
 * @property {string} label
 * @property {boolean} [primary]
 * @property {() => void} [run]
 */

/** Action run when the open dialog is cancelled (Escape, click outside). */
let onCancel = /** @type {(() => void)|undefined} */ (undefined);

/**
 * Opens the dialog: title (HTML), body (HTML) and buttons; the first action is also the
 * cancel action. `onAct` receives clicks on `[data-act]` elements of the body.
 * @requirements TR-FUN-430, TR-FUN-510, TR-FUN-710
 * @param {string} title
 * @param {string} body
 * @param {Action[]} actions
 * @param {(act: string, el: HTMLElement) => void} [onAct]
 * @returns {void}
 */
export function modal(title, body, actions, onAct) {
  const M = $('#modal');
  M.innerHTML = `<div class="md" role="dialog" aria-modal="true" aria-labelledby="mt"><h2 id="mt">${title}</h2>${body}<div class="acts">${actions.map((a, i) => `<button class="btn${a.primary ? ' pri' : ''}" data-i="${i}">${a.label}</button>`).join('')}</div></div>`;
  M.hidden = false;
  onCancel = actions[0].run;
  M.onclick = e => {
    const el = target(e);
    if (el === M) { closeModal(true); return; }
    const b = el.closest('[data-i]');
    if (b instanceof HTMLElement) {
      const run = actions[Number(b.dataset.i)].run;
      if (run) run();  // before closing: the action may read the dialog's fields
      closeModal();
      return;
    }
    const x = el.closest('[data-act]');
    if (x instanceof HTMLElement && onAct) onAct(x.dataset.act || '', x);
  };
  setTimeout(() => {
    if (M.contains(document.activeElement)) return;
    const first = M.querySelector('.btn.pri') || M.querySelector('button');
    if (first instanceof HTMLElement) first.focus();
  }, 30);
}

/**
 * Closes the dialog; `cancel` runs its cancel action.
 * @requirements TR-FUN-430, TR-FUN-510, TR-FUN-710
 * @param {boolean} [cancel]
 * @returns {void}
 */
export function closeModal(cancel) {
  const M = $('#modal');
  if (M.hidden) return;
  const c = onCancel;
  M.hidden = true;
  M.innerHTML = '';
  if (cancel && c) c();
}

/**
 * True while the dialog is open.
 * @requirements TR-FUN-430, TR-FUN-510, TR-FUN-710
 * @returns {boolean}
 */
export function modalOpen() {
  return !$('#modal').hidden;
}

let toastTimer = 0;

/**
 * Shows a short message, with «Annuler» (5 s) or without (2.5 s).
 * @requirements TR-FUN-490
 * @param {string} message
 * @param {boolean} [canUndo]
 * @returns {void}
 */
export function toast(message, canUndo) {
  const T = $('#toast');
  T.innerHTML = `<span>${esc(message)}</span>${canUndo ? `<button id="tundo">${esc(t('undo.button'))}</button>` : ''}`;
  T.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { T.hidden = true; }, canUndo ? 5000 : 2500);
}

/** Attributes holding a text key, and what each one fills. */
const TEXT_ATTRIBUTES = /** @type {const} */ ([
  ['data-t', 'text'], ['data-t-html', 'html'], ['data-t-label', 'aria-label'],
  ['data-t-title', 'title'], ['data-t-placeholder', 'placeholder'],
]);

/**
 * Fills the fixed texts of the page in the language of the interface: every element with
 * `data-t` (text), `data-t-html` (text with markup, from the tables only), `data-t-label`,
 * `data-t-title` or `data-t-placeholder` (attributes); sets the page's `lang`.
 * @requirements TR-FUN-960
 * @param {ParentNode} [root]
 * @returns {void}
 */
export function applyTexts(root = document) {
  document.documentElement.lang = language();
  for (const [attribute, fill] of TEXT_ATTRIBUTES) {
    for (const el of root.querySelectorAll(`[${attribute}]`)) {
      const value = t(/** @type {import('./i18n.js').TextKey} */ (el.getAttribute(attribute)));
      if (fill === 'text') el.textContent = value;
      else if (fill === 'html') el.innerHTML = value;
      else el.setAttribute(fill, value);
    }
  }
}
