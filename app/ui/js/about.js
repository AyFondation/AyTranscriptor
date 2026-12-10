// version: 3
// path: app/ui/js/about.js
// project: AyFondation/AyTranscriptor
// requirements: TR-FUN-950, TR-TEC-800, TR-FUN-960, TR-FUN-190
// Description: the «À propos» screen — the application with its version and licence, then
//   the models, the libraries, the technical components and the voices of the example with
//   version and licence, a
//   search field, and the CycloneDX list to download. Meant for adults: reached from
//   «Réglages». Texts in the language of the interface.

import {getAbout, getSbom} from './api.js';
import {$, input} from './dom.js';
import {t} from './i18n.js';

/** @typedef {import('./contracts.js').Component} Component */

/** Groups of the list, in display order. */
const GROUPS = /** @type {const} */ ([
  ['model', 'about.models'],
  ['library', 'about.libraries'],
  ['system', 'about.system'],
  ['example', 'about.example'],
]);

/**
 * @param {string} licence
 * @returns {string}
 */
function licenceText(licence) {
  return licence === 'unknown' ? t('about.undeclared') : licence;
}

/**
 * Fills the «À propos» screen from the server.
 * @requirements TR-FUN-950, TR-TEC-800, TR-FUN-960
 * @returns {Promise<void>}
 */
export async function loadAbout() {
  $('#aerr').hidden = true;
  /** @type {HTMLAnchorElement} */ ($('#sbom')).href = getSbom();
  try {
    const about = await getAbout();
    const app = about.application;
    $('#appinfo').textContent =
      t('about.app', {name: app.name, version: app.version, licence: licenceText(app.licence)});
    render(about.components);
    filterAbout();
  } catch {
    const e = $('#aerr');
    e.textContent = t('about.failed');
    e.hidden = false;
  }
}

/** @param {Component[]} components */
function render(components) {
  const sections = GROUPS.map(([kind, key]) => {
    const rows = components.filter(c => c.kind === kind);
    const section = document.createElement('section');
    const h = document.createElement('h2');
    h.textContent = `${t(key)} (${rows.length})`;
    const table = document.createElement('table');
    table.className = 'inv';
    const head = table.createTHead().insertRow();
    for (const label of /** @type {const} */ (['about.name', kind === 'model' ? 'about.revision' : 'about.version', 'about.licence'])) {
      const th = document.createElement('th');
      th.textContent = t(label);
      head.append(th);
    }
    const body = table.createTBody();
    for (const c of rows) {
      const tr = body.insertRow();
      tr.dataset.search = `${c.name} ${c.licence}`.toLowerCase();
      tr.insertCell().textContent = c.name;
      const version = document.createElement('code');
      version.textContent = c.version === 'unknown' ? t('about.unknown') : c.version;
      tr.insertCell().append(version);
      tr.insertCell().textContent = licenceText(c.licence);
    }
    section.append(h, table);
    return section;
  });
  $('#alist').replaceChildren(...sections);
}

/**
 * Shows only the rows whose name or licence holds the searched text; hides empty groups.
 * @requirements TR-FUN-950
 * @returns {void}
 */
export function filterAbout() {
  const query = input('#asearch').value.trim().toLowerCase();
  let shown = 0;
  for (const section of $('#alist').querySelectorAll('section')) {
    let inGroup = 0;
    for (const tr of section.querySelectorAll('tbody tr')) {
      const row = /** @type {HTMLTableRowElement} */ (tr);
      row.hidden = !(row.dataset.search ?? '').includes(query);
      if (!row.hidden) inGroup++;
    }
    /** @type {HTMLElement} */ (section).hidden = inGroup === 0;
    shown += inGroup;
  }
  $('#anone').hidden = shown > 0 || $('#alist').childElementCount === 0;
}
