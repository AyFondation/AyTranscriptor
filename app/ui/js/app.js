// version: 11
// path: app/ui/js/app.js
// project: AyFondation/AyTranscriptor
// requirements: TR-FUN-100, TR-FUN-110, TR-FUN-120, TR-FUN-130, TR-FUN-140, TR-FUN-160,
//   TR-FUN-200, TR-FUN-210, TR-FUN-300, TR-FUN-310, TR-FUN-330, TR-FUN-340, TR-FUN-350,
//   TR-FUN-360, TR-FUN-400, TR-FUN-410, TR-FUN-420, TR-FUN-430, TR-FUN-440, TR-FUN-450,
//   TR-FUN-460, TR-FUN-470, TR-FUN-480, TR-FUN-490, TR-FUN-500, TR-FUN-510, TR-FUN-520,
//   TR-FUN-530, TR-FUN-540, TR-FUN-600, TR-FUN-610, TR-FUN-620, TR-FUN-630, TR-FUN-640,
//   TR-FUN-650, TR-FUN-660, TR-FUN-700, TR-FUN-710, TR-FUN-720, TR-FUN-930, TR-FUN-940, TR-FUN-270, TR-FUN-950,
//   TR-FUN-150, TR-FUN-170, TR-FUN-220, TR-FUN-230, TR-FUN-240, TR-FUN-250, TR-FUN-260, TR-FUN-550,
//   TR-FUN-800, TR-FUN-810, TR-FUN-830, TR-FUN-840, TR-FUN-180, TR-FUN-280, TR-FUN-960,
//   TR-FUN-980, TR-FUN-990, TR-FUN-670, TR-FUN-920, TR-FUN-560, TR-FUN-190
// Description: the screens of the UI (import, settings, about, progress, editor) and their events — entry
//   module of the page. A recording is uploaded, followed live and opened in the editor with its
//   sound; every change is saved on the server. The example (TR-FUN-160) stays in the browser:
//   simulated processing, no request until its bundled sound is played. Every text comes from the tables of
//   the interface language (`i18n.js`); a change of language redraws the screen shown, the work
//   in progress untouched. Each screen has its own address after `#` (TR-FUN-990): `#/`,
//   `#/settings`, `#/about`, `#/example`, `#/recording/<id>`; moving is changing the address.

import * as L from './logic.js';
import {$, ICONS, applyTexts, closeModal, input, modal, modalOpen, target, toast, wave} from './dom.js';
import {STEP_COUNT, STEP_MS, buildExample, exampleFile, exampleNote, exampleSound, steps} from './demo.js';
import {language, onLanguage, plural, setLanguage, t} from './i18n.js';
import {loadSettings, onLanguageClick, onModelClick} from './settings.js';
import {filterAbout, loadAbout} from './about.js';
import * as api from './api.js';

/** @typedef {import('./logic.js').Transcript} Transcript */
/** @typedef {import('./logic.js').Block} Block */

const PENDING_KEY = 'transcriptor-pending-';
const TIP_KEY = 'transcripteur-tip';
const CHAIN_KEY = 'transcripteur-chain';
const SPEEDS = [1, 1.25, 1.5, 0.75];
const REDUCED_MOTION = matchMedia('(prefers-reduced-motion: reduce)').matches;

/** @type {Transcript|null} */
let S = null;
let history = new L.History();
/** @type {File|null} the recording chosen on the import screen */
let picked = null;
/** @type {string|null} the job open in the editor or followed; null for the example */
let jobId = null;
/** @type {EventSource|null} */
let events = null;
/** @type {HTMLAudioElement|null} the recording played (the example's sound for the example) */
let audio = null;
let maxUpload = Infinity;
let saveTimer = 0, saving = false, dirty = false, conflict = false;
let simTimer = 0, nextId = 0;
let cur = 0, playing = false, speed = 0, last = 0, userScroll = 0;
/** @type {number|null} */
let stopAt = null;
/** @type {string|null} */
let listening = null;
/** @type {{s: number, e: number}|null} the passage started from a bubble, a zone or a word */
let passage = null;
/** a passage goes on with the next ones (TR-FUN-670.3), kept in the browser */
let chain = false;
/** @type {Element|null} the bubble or zone being played, marked with ⏸ */
let marked = null;
/** @type {Set<number>} */
let highlighted = new Set();
/** @type {{ids: number[]}|null} */
let pick = null;
/** What the progress screen shows, kept to redraw it in another language. */
const work = {file: '', step: 0, percent: 0, device: '', error: /** @type {string|null|undefined} */ (null), failedStep: /** @type {number|null|undefined} */ (null)};
/** @type {'saved'|'pending'|'failed'|'conflict'} */
let savedState = 'saved';
/** @type {(() => string)|null} the message of the import screen, made again in another language */
let dropError = null;
/** @type {'drop'|'settings'|'about'|'work'|'edit'} the screen shown */
let screen = 'drop';
/** the address whose screen is shown (part after `#`); '' before the first one */
let shown = '';
/** changes when the progress screen is left: an upload still running then only lands in the list */
let uploads = 0;
/** @type {Record<string, string>} the title of each screen, which gets the focus (TR-FUN-990.7) */
const TITLES = {drop: '#drop-title', settings: '#settings-title', about: '#about-title', work: '#wtitle', edit: '#place'};

/** @returns {Transcript} the open transcript (editor screen only) */
function open() {
  if (!S) throw new Error('no transcript open');
  return S;
}

/**
 * @param {string} k
 * @param {string|undefined} v
 */
function store(k, v) {
  try { if (v === undefined) localStorage.removeItem(k); else localStorage.setItem(k, v); } catch { /* storage unavailable */ }
}

/** @param {string} k */
function load(k) {
  try { return localStorage.getItem(k); } catch { return null; }
}

/* ---------- screens ---------- */

/** @param {'drop'|'settings'|'about'|'work'|'edit'} id */
function show(id) {
  const moved = id !== screen;
  screen = id;
  for (const s of ['drop', 'settings', 'about', 'work', 'edit']) $('#s-' + s).hidden = s !== id;
  $('#close').hidden = id === 'drop';
  if (id === 'settings') $('#settings').setAttribute('aria-current', 'page');
  else $('#settings').removeAttribute('aria-current');
  $('#player').hidden = id !== 'edit';
  $('#tools').hidden = id !== 'edit';
  markPlace();
  if (id !== 'edit') { pause(); closePick(); }
  if (id === 'drop') void refreshResume();
  scrollTo(0, 0);
  if (moved) arrive();
}

/** The name of the place shown at the top: nothing on the import screen (TR-FUN-990.1). */
function placeName() {
  if (screen === 'settings') return t('settings.title');
  if (screen === 'about') return t('about.title');
  if (screen === 'work') return t('work.title', {file: work.file});
  if (screen === 'edit' && S) return S.file;
  return '';
}

/** The top bar and the tab say where the user is; the bin of the editor names the file. */
function markPlace() {
  const name = placeName();
  $('#place').textContent = name;
  document.title = name ? t('top.pageTitle', {place: name}) : t('top.app');
  const language = screen === 'edit' && S ? L.languageLabel(S.meta) : '';
  $('#flang').textContent = language;
  $('#flang').hidden = !language;
  const del = $('#del');
  del.hidden = !(screen === 'edit' && S && !S.demo && jobId);
  const label = S ? t('jobs.deleteLabel', {file: S.file}) : '';
  del.setAttribute('aria-label', label);
  del.title = label;
}

/** A new screen: the focus goes to its title and its name is announced (TR-FUN-990.7). */
function arrive() {
  $(TITLES[screen]).focus({preventScroll: true});
  $('#announce').textContent = placeName() || t('drop.title');
}

/* ---------- navigation (TR-FUN-990) ---------- */

/** The address after `#`, `/` when there is none. */
function address() {
  return location.hash.slice(1) || '/';
}

/** @param {string} path the address to go to; the screen follows (`route`) */
function go(path) {
  if (address() === path) return;
  location.hash = path;
  void route();  // at once; the `hashchange` that follows finds the screen already shown
}

/** «×», the home link and Escape: back to the import screen, the work kept (TR-FUN-990.2). */
function closeScreen() {
  if (address() !== '/') go('/');
  else if (screen !== 'drop') home();
}

/**
 * The import screen, the address replaced (nothing to come back to), with a message or none.
 * @param {(() => string)|null} [message]
 */
function home(message = null) {
  shown = '/';
  if (address() !== '/') location.replace('#/');
  leave();
  show('drop');
  showDropError(message);
}

/** Leaving the screen shown: nothing is lost and a running job goes on (TR-FUN-990.4). */
function leave() {
  clearTimeout(simTimer);
  uploads++;
  if (events) { stopFollowing(); jobId = null; }
  if (screen === 'edit' || screen === 'work') resetImport();
  if (screen === 'edit') release();
}

/** The editor left: its last edits are sent, then the recording is let go (TR-FUN-840.1). */
function release() {
  const tr = S;
  void flushSave().finally(() => {
    if (S === tr && screen !== 'edit') { S = null; if (!events) jobId = null; setAudio(null); }
    if (screen === 'drop') void refreshResume();
  });
}

/** The screen of the address: on a change of address, at start and after a reload (TR-FUN-990.5). */
async function route() {
  const path = address();
  if (path === shown) return;
  shown = path;
  leave();
  const m = /^\/recording\/([\w-]+)$/.exec(path);
  if (path === '/settings') { show('settings'); void loadSettings(); }
  else if (path === '/about') { show('about'); void loadAbout(); }
  else if (path === '/example') startExample();
  else if (m) await openRecording(m[1]);
  else home();
}

/**
 * A recording named by the address: its editor, its progress, or the import screen when it no
 * longer exists.
 * @param {string} id
 */
async function openRecording(id) {
  /** @type {import('./contracts.js').Job[]} */
  let jobs;
  try { jobs = await api.listJobs(); } catch { home(); toast(t('jobs.openFailed')); return; }
  if (shown !== '/recording/' + id) return;
  const j = jobs.find(x => x.id === id);
  if (!j || j.status === 'cancelled') home(j ? null : () => t('nav.gone'));
  else if (j.status === 'done') await openJob(id);
  else { showWork(j.file); follow(id); }
}

/** @param {import('./contracts.js').Job} j */
function openable(j) {
  return j.status === 'done' || j.status === 'running' || j.status === 'queued';
}

/** «Reprendre» and the list of recordings, from the server (TR-FUN-810). */
async function refreshResume() {
  /** @type {import('./contracts.js').Job[]} */
  let jobs = [];
  try { jobs = await api.listJobs(); } catch { /* server unreachable: nothing to offer */ }
  const b = $('#resume'), latest = jobs[0];
  b.hidden = !latest || !openable(latest);
  if (latest && !b.hidden) {
    b.textContent = t('drop.resume', {file: latest.file});
    b.onclick = () => openListed(latest);
  }
  $('#jobs').hidden = !jobs.length;
  $('#jlist').innerHTML = jobs.map(j => `<li class="job${openable(j) ? '' : ' off'}">
    <button class="jopen" data-id="${L.esc(j.id)}"${openable(j) ? '' : ' disabled'}><b>${L.esc(j.file)}</b><small>${L.esc(L.dateLabel(j.created))} · ${L.statusLabel(j.status)}</small></button>
    <button class="ic bin jdel" data-id="${L.esc(j.id)}" aria-label="${L.esc(t('jobs.deleteLabel', {file: j.file}))}" title="${L.esc(t('jobs.delete'))}">${ICONS.bin}</button></li>`).join('');
  listed = new Map(jobs.map(j => [j.id, j]));
}

/** @type {Map<string, import('./contracts.js').Job>} */
let listed = new Map();

/** @param {import('./contracts.js').Job} j */
function openListed(j) {
  if (openable(j)) go('/recording/' + j.id);
}

/**
 * Delete a recording after a confirmation (TR-FUN-830, TR-FUN-920); from the editor, the import screen
 * follows (TR-FUN-840.2).
 * @param {string} id
 * @param {string} file
 * @param {boolean} open the recording is the one open in the editor
 */
function confirmDelete(id, file, open) {
  modal(L.esc(t('jobs.deleteTitle', {file})),
    `<p>${L.esc(t('jobs.deleteBody'))}</p>`,
    [{label: L.esc(t('jobs.keep'))},
     {label: L.esc(t('jobs.delete')), primary: true, run: () => {
       api.deleteJob(id).then(() => {
         toast(t('jobs.deleted'));
         store(PENDING_KEY + id, undefined);
         if (open && jobId === id) { clearTimeout(saveTimer); dirty = false; S = null; jobId = null; setAudio(null); home(); }
         else void refreshResume();
       }).catch(() => toast(t('jobs.deleteFailed')));
     }}]);
}

/**
 * Shows a message on the import screen, or hides it (null); kept to be written again in
 * another language.
 * @param {(() => string)|null} message
 */
function showDropError(message) {
  dropError = message;
  $('#err').textContent = message ? message() : '';
  $('#err').hidden = !message;
}

/** @param {File|undefined|null} f */
function pickFile(f) {
  showDropError(null);
  if (!f) return;
  if (!L.isRecording(f.name, f.type)) {
    showDropError(() => t('drop.notRecording', {file: f.name}));
    return;
  }
  if (L.tooLarge(f.name, f.size, maxUpload)) {
    showDropError(() => L.tooLarge(f.name, f.size, maxUpload) || '');
    return;
  }
  picked = f;
  $('#pname').textContent = L.fileLabel(f.name, f.size);
  $('#picked').hidden = false;
  const go = /** @type {HTMLButtonElement} */ ($('#go'));
  go.disabled = false;
  go.focus();
}

/**
 * @param {number} current index of the current step (STEP_COUNT when all are done)
 * @param {number} percent
 */
function renderSteps(current, percent) {
  work.step = current;
  work.percent = percent;
  $('#steps').innerHTML = steps().map((label, j) => `<li class="${j < current ? 'done' : j === current ? 'cur' : ''}"><span class="dot">${j < current ? '✓' : ''}</span>${L.esc(label)}</li>`).join('');
  $('#bar').style.width = percent + '%';
}

/** The title of the progress screen, with the file name in `#wname`. */
function workTitle() {
  $('#wtitle').innerHTML = t('work.title', {file: `<span id="wname">${L.esc(work.file)}</span>`});
}

/** @param {string} device */
function showDevice(device) {
  work.device = device;
  $('#dev').textContent = L.deviceMessage(device);
}

/** @param {string} file */
function showWork(file) {
  work.file = file;
  work.error = null;
  workTitle();
  $('#werr').hidden = true;
  $('#cancel').hidden = false;
  $('#up').hidden = true;
  $('#again').hidden = true;
  showDevice('');
  renderSteps(0, 0);
  show('work');
}

/** The bundled example: simulated processing, no request (TR-FUN-160.3). */
function startExample() {
  stopFollowing();
  jobId = null;
  const file = exampleFile();
  showWork(file);
  showDevice('cpu');
  const total = STEP_MS.reduce((a, b) => a + b);
  let i = 0, done = 0;
  const step = () => {
    renderSteps(i, done / total * 100);
    if (i >= STEP_COUNT) {
      simTimer = setTimeout(() => { S = buildExample(file); setAudio(exampleSound(S.lang), 'none'); history = new L.History(); nextId = S.words.length; openEditor(); }, 450);
      return;
    }
    simTimer = setTimeout(() => { done += STEP_MS[i]; i++; step(); }, STEP_MS[i]);
  };
  step();
}

/** «C'est parti»: upload the chosen file, then follow its job (TR-FUN-150). */
async function upload() {
  const f = picked;
  if (!f) return;
  const chosen = document.querySelector('.opt[aria-pressed="true"]');
  const n = chosen instanceof HTMLElement ? chosen.dataset.n || '?' : '?';
  showWork(f.name);
  const ticket = ++uploads;
  $('#up').hidden = false;
  $('#cancel').hidden = true;
  try {
    const job = await api.createJob(f, n, language());
    if (ticket !== uploads) { void refreshResume(); return; }  // screen left: the job is in the list
    $('#cancel').hidden = false;
    shown = '/recording/' + job.id;
    location.hash = shown;
    follow(job.id);
  } catch (e) {
    if (ticket !== uploads) return;
    show('drop');
    const status = e instanceof api.ApiError ? e.status : 0;
    showDropError(() => L.uploadMessage(status, f.name, f.size, maxUpload));
  }
}

function stopFollowing() {
  events?.close();
  events = null;
}

/**
 * Live progress of a job; the editor opens by itself when it is done (TR-FUN-220).
 * @param {string} id
 */
function follow(id) {
  stopFollowing();
  jobId = id;
  $('#up').hidden = true;
  let top = 0;
  const source = api.jobEvents(id);
  events = source;
  source.onmessage = m => {
    /** @type {{status: string, step: number, percent: number, device: string, error?: string|null, failed_step?: number|null, restarted?: boolean}} */
    const e = JSON.parse(m.data);
    // started again after a stop of the application (TR-FUN-280.2)
    $('#again').hidden = !e.restarted || (e.status !== 'queued' && e.status !== 'running');
    top = Math.max(top, e.percent);
    renderSteps(e.status === 'done' ? STEP_COUNT : Math.max(0, e.step - 1), top);
    showDevice(e.device);
    if (e.status === 'done') { stopFollowing(); void openJob(id); }
    else if (e.status === 'failed') {
      stopFollowing();
      work.error = e.error;
      work.failedStep = e.failed_step;
      $('#wmsg').textContent = L.failureMessage(steps(), e.error, e.failed_step);
      $('#werr').hidden = false;
      $('#cancel').hidden = true;
    } else if (e.status === 'cancelled') { stopFollowing(); jobId = null; home(); }
  };
}

/** «Arrêter»: stop the job on the server, back to an empty import screen (TR-FUN-240). */
function cancel() {
  clearTimeout(simTimer);
  stopFollowing();
  if (jobId) {
    const id = jobId;
    api.cancelJob(id).catch(() => { /* already finished: nothing to stop */ })
      .finally(() => { void untilStopped(id); });
  }
  jobId = null;
  home();
}

/**
 * Refresh the list once a stopped job has left the running state (within 5 s, TR-TEC-180).
 * @param {string} id
 */
async function untilStopped(id) {
  for (let i = 0; i < 30; i++) {
    await refreshResume();
    const j = listed.get(id);
    if (!j || !openable(j)) return;
    await new Promise(r => setTimeout(r, 250));
  }
}

/** Import screen with no file chosen (TR-FUN-840.1). */
function resetImport() {
  picked = null;
  $('#picked').hidden = true;
  showDropError(null);
  /** @type {HTMLButtonElement} */ ($('#go')).disabled = true;
  input('#file').value = '';
}

/**
 * Open a finished job in the editor, with the edits not yet saved if any (TR-FUN-550.3).
 * @param {string} id
 */
async function openJob(id) {
  try {
    const saved = /** @type {Transcript} */ (await api.getTranscript(id));
    if (shown !== '/recording/' + id) return;  // another screen asked for meanwhile
    /** @type {Transcript|null} */
    let pending = null;
    try { pending = JSON.parse(load(PENDING_KEY + id) || 'null'); } catch { /* unreadable: ignored */ }
    const usePending = !!pending && pending.revision === saved.revision;
    S = usePending && pending ? pending : saved;
    jobId = id;
    conflict = false;
    history = new L.History();
    nextId = L.nextWordId(S);
    setAudio(api.getAudio(id));
    openEditor();
    if (usePending) scheduleSave();
    else markSaved('saved');
  } catch {
    home();
    toast(t('jobs.openFailed'));
  }
}

/* ---------- automatic save (TR-FUN-550) ---------- */

/** @param {'saved'|'pending'|'failed'|'conflict'} state */
function markSaved(state) {
  savedState = state;
  const el = $('#saved');
  el.textContent = t(`saved.${state}`);
  el.classList.toggle('warn', state === 'failed' || state === 'conflict');
}

function scheduleSave() {
  if (!jobId || !S || conflict) return;
  dirty = true;
  store(PENDING_KEY + jobId, JSON.stringify(S));
  markSaved('pending');
  clearTimeout(saveTimer);
  saveTimer = setTimeout(() => { void saveNow(); }, 500);
}

/** Send the open transcript; retried while the server does not answer. */
async function saveNow() {
  if (!S || !jobId || saving || !dirty || conflict) return;
  saving = true;
  dirty = false;
  const tr = S, id = jobId;
  let retry = 0;
  try {
    const {revision} = await api.saveTranscript(id, /** @type {import('./contracts.js').Transcript} */ (tr));
    tr.revision = revision;
    if (!dirty) { store(PENDING_KEY + id, undefined); markSaved('saved'); }
  } catch (e) {
    dirty = true;
    const status = e instanceof api.ApiError ? e.status : 0;
    if (status === 409) { conflict = true; markSaved('conflict'); }
    else { markSaved('failed'); if (status === 0 || status >= 500) retry = 3000; }
  } finally {
    saving = false;
  }
  if (S === tr && dirty && !conflict) {
    if (!retry) store(PENDING_KEY + id, JSON.stringify(tr));
    clearTimeout(saveTimer);
    saveTimer = setTimeout(() => { void saveNow(); }, retry || 500);
  }
}

/** Everything sent before an export or leaving the editor. */
async function flushSave() {
  clearTimeout(saveTimer);
  for (let i = 0; saving && i < 100; i++) await new Promise(r => setTimeout(r, 50));
  if (dirty) await saveNow();
}

function openEditor() {
  show('edit');
  $('#tip').hidden = load(TIP_KEY) === '1';
  $('#demonote').hidden = !open().demo;
  $('#demonote').textContent = open().demo ? exampleNote(open()) : '';
  cur = 0;
  render(false);
}

/* ---------- render ---------- */

/** @param {boolean} [changed] false when the transcript is only shown, not changed */
function render(changed = true) {
  const tr = open();
  const bl = L.blocks(tr.words);
  renderPeople(tr, bl);
  renderText(tr, bl);
  marked = null;
  renderTimeline(tr, bl);
  /** @type {HTMLButtonElement} */ ($('#undo')).disabled = !history.steps.length;
  highlighted = new Set();
  updateHead();
  if (jobId && changed) scheduleSave();
}

/**
 * @param {Transcript} tr
 * @param {Block[]} bl
 */
function renderPeople(tr, bl) {
  const c = L.passages(bl);
  $('#people').innerHTML = tr.speakers.map((s, i) => {
    const n = c[s.id] || 0, todo = L.toName(s.name);
    return `<div class="chip${todo ? ' todo' : ''}${n ? '' : ' empty'}${listening === s.id ? ' on' : ''}" style="--c:${s.color}" data-spk="${s.id}">
      <span class="av">${L.esc(L.initial(s.name))}</span>
      <span class="nm"><input data-spk="${s.id}" value="${L.esc(s.name)}" size="${Math.max(6, s.name.length + 1)}" aria-label="${L.esc(t('speaker.nameLabel', {n: i + 1}))}" title="${L.esc(t('speaker.nameTitle'))}" spellcheck="false" autocomplete="off"><small>${todo ? `<b>${L.esc(t('speaker.toName'))}</b> · ` : ''}${L.esc(L.passageLabel(n))}</small></span>
      ${n ? `<button class="ic listen" data-spk="${s.id}" aria-label="${L.esc(t('speaker.listen', {name: s.name}))}" title="${L.esc(t('speaker.listenTitle'))}">${listening === s.id ? ICONS.pause : ICONS.play}</button>`
          : `<button class="ic rm" data-spk="${s.id}" aria-label="${L.esc(t('speaker.remove', {name: s.name}))}" title="${L.esc(t('speaker.removeTitle'))}">×</button>`}
    </div>`;
  }).join('') + `<button class="addp" id="addp">${L.esc(t('speaker.add'))}</button>`;
}

/**
 * @param {Transcript} tr
 * @param {string} spk
 * @param {import('./logic.js').Word[]} ws
 * @param {number} s
 */
function bubble(tr, spk, ws, s) {
  const p = L.speaker(tr, spk);
  return `<article class="b" style="--c:${p.color}"><div class="bh">
    <button class="who" data-ids="${ws.map(w => w.id).join(',')}" aria-label="${L.esc(t('bubble.who', {name: p.name}))}"><span class="av">${L.esc(L.initial(p.name))}</span>${L.esc(p.name)}<span class="caret">▾</span></button>
    <time>${L.clock(s)}</time><button class="from" data-at="${s}" data-end="${ws[ws.length - 1].e}" aria-label="${L.esc(t('bubble.from'))}" title="${L.esc(t('bubble.from'))}">${ICONS.play}</button></div>
    <p>${ws.map(w => `<span class="w${w.fx ? ' fx' : L.uncertain(w) ? ' low' : ''}" data-id="${w.id}"${w.fx ? ` title="${L.esc(t('bubble.corrected'))}"` : L.uncertain(w) ? ` title="${L.esc(t('bubble.unsure'))}"` : ''}>${L.esc(w.w)}</span>`).join(' ')}</p></article>`;
}

/**
 * @param {Transcript} tr
 * @param {Block[]} bl
 */
function renderText(tr, bl) {
  $('#tx').innerHTML = bl.map(b => b.kind === 'one' ? bubble(tr, b.spk, b.words, b.s)
    : `<section class="duo"><div class="duoh">${ICONS.warn}<span>${L.esc(t('overlap.note'))}</span><button class="from" data-at="${b.s}" data-end="${b.e}" aria-label="${L.esc(t('overlap.again'))}" title="${L.esc(t('overlap.again'))}">${ICONS.play}</button></div>
       <div class="duor">${b.groups.map(g => bubble(tr, g.spk, g.words, g.words[0].s)).join('')}</div></section>`).join('');
}

/**
 * @param {Transcript} tr
 * @param {Block[]} bl
 */
function renderTimeline(tr, bl) {
  const d = tr.duration;
  /**
   * @param {number} s
   * @param {number} e
   * @param {string} c
   * @param {string} [cls]
   */
  const seg = (s, e, c, cls) => `<span class="${cls || ''}" style="left:${s / d * 100}%;width:${Math.max(.4, (e - s) / d * 100)}%;--c:${c}"></span>`;
  $('#tlsegs').innerHTML = bl.map(b => b.kind === 'one' ? seg(b.s, b.e, L.speaker(tr, b.spk).color)
    : b.groups.map((g, i) => seg(g.words[0].s, g.words[g.words.length - 1].e, L.speaker(tr, g.spk).color, i ? 'lo' : 'hi')).join('')).join('');
  $('#tl').setAttribute('aria-valuemax', String(Math.round(d)));
}

/* ---------- player (the recording, or the sound of the example) ---------- */

/**
 * The sound of the open transcript; the example's is loaded only when played (TR-FUN-160.3).
 * @param {string|null} url
 * @param {'auto'|'none'} preload
 */
function setAudio(url, preload = 'auto') {
  if (audio) { audio.pause(); audio.removeAttribute('src'); audio.load(); }
  audio = url ? new Audio() : null;
  if (audio && url) {
    audio.preload = preload;
    audio.src = url;
    audio.playbackRate = SPEEDS[speed];
    audio.onended = () => { if (S) cur = S.duration; pause(); updateHead(); };
  }
  $('#plabel').textContent = audio ? '' : t('player.simulated');
}

/** @param {number} ts */
function tick(ts) {
  if (!playing || !S) return;
  if (audio) cur = audio.currentTime;
  else cur += (ts - last) / 1000 * SPEEDS[speed];
  last = ts;
  if (stopAt != null && cur >= stopAt) { cur = stopAt; pause(); }
  else if (cur >= S.duration) { cur = S.duration; pause(); }
  updateHead();
  if (playing) requestAnimationFrame(tick);
}

function play() {
  if (playing) return;
  if (cur >= open().duration - .05) cur = 0;
  playing = true;
  last = performance.now();
  if (audio) {
    audio.currentTime = cur;
    audio.play().catch(() => { if (playing) pause(); });
  }
  requestAnimationFrame(tick);
  playButton();
}

function pause() {
  playing = false;
  audio?.pause();
  stopAt = null;
  passage = null;
  if (listening) { listening = null; markChips(); }
  playButton();
}

function toggle() { if (playing) pause(); else play(); }

/**
 * @param {number} at
 * @param {boolean} [go]
 */
function seek(at, go) {
  cur = Math.min(Math.max(0, at), open().duration);
  if (audio) audio.currentTime = cur;
  updateHead();
  if (go) play();
}

/** The play button of the player: an icon and a visible word (TR-FUN-670.2). */
function playButton() {
  const b = $('#pbtn'), word = t(playing ? 'player.pause' : 'player.play');
  b.innerHTML = `${playing ? ICONS.pause : ICONS.play}<span>${L.esc(word)}</span>`;
  b.setAttribute('aria-label', word);
  markPlaying();
}

/**
 * Plays on to the end: the player's own ▶ and the timeline (TR-FUN-670.3).
 * @param {number} at
 */
function playFrom(at) { listening = null; stopAt = null; passage = null; markChips(); seek(at, true); }

/**
 * Plays a passage (a bubble, a zone, the bubble of a word): it stops at its end unless the
 * passages are chained (TR-FUN-670.3).
 * @param {number} at where to start
 * @param {number} end the end of the passage
 */
function playPassage(at, end) {
  listening = null;
  markChips();
  playing = false;
  passage = {s: at, e: end};
  stopAt = chain ? null : end + .05;
  seek(at, true);
}

/**
 * The block (bubble or overlap zone) holding a time, as an element of the transcript.
 * @param {number} at
 * @returns {{el: Element, s: number, e: number}|null}
 */
function blockAt(at) {
  const bl = L.blocks(open().words);
  const i = bl.findIndex(b => b.s <= at && at < b.e + .05);
  const el = i < 0 ? null : $('#tx').children[i];
  return el ? {el, s: bl[i].s, e: bl[i].e} : null;
}

/**
 * The button of the bubble or zone played shows ⏸ «Arrêter la lecture» and the bubble is
 * highlighted (TR-FUN-670.1).
 */
function markPlaying() {
  const now = playing && S && !$('#s-edit').hidden ? blockAt(cur)?.el || null : null;
  if (now === marked) return;
  for (const el of [marked, now]) {
    if (!el) continue;
    const on = el === now;
    el.classList.toggle('playing', on);
    const b = el.querySelector(':scope > .bh .from, :scope > .duoh .from');
    if (!b) continue;
    const label = on ? t('player.stopPassage') : t(el.classList.contains('duo') ? 'overlap.again' : 'bubble.from');
    b.innerHTML = on ? ICONS.pause : ICONS.play;
    b.setAttribute('aria-label', label);
    b.setAttribute('title', label);
  }
  marked = now;
}

/** The switch «Enchaîner les passages» shows its state (TR-FUN-670.3). */
function chainSwitch() {
  $('#chain').setAttribute('aria-checked', String(chain));
}

function stopListening() {
  if (listening) { listening = null; stopAt = null; markChips(); }
}

function markChips() {
  document.querySelectorAll('.chip').forEach(c => {
    if (!(c instanceof HTMLElement)) return;
    const on = c.dataset.spk === listening;
    c.classList.toggle('on', on);
    const b = c.querySelector('.listen');
    if (b) b.innerHTML = on ? ICONS.pause : ICONS.play;
  });
}

/** @param {string} spk */
function listenTo(spk) {
  const best = L.longestPassage(L.blocks(open().words), spk);
  if (!best) return;
  playing = false;
  listening = spk;
  markChips();
  cur = best.s;
  stopAt = best.e + .1;
  play();
}

/** @param {number} id */
function wordEl(id) {
  return document.querySelector(`.w[data-id="${id}"]`);
}

function updateHead() {
  if (!S) return;
  $('#clock').textContent = L.clock(cur) + ' / ' + L.clock(S.duration);
  $('#ph').style.left = (cur / S.duration * 100) + '%';
  $('#tl').setAttribute('aria-valuenow', String(Math.round(cur)));
  const now = new Set(S.words.filter(w => w.s <= cur && cur < w.e + .05).map(w => w.id));
  for (const id of highlighted) if (!now.has(id)) wordEl(id)?.classList.remove('now');
  for (const id of now) if (!highlighted.has(id)) {
    const el = wordEl(id);
    if (!el) continue;
    el.classList.add('now');
    if (playing && Date.now() - userScroll > 2500) {
      const r = el.getBoundingClientRect();
      if (r.top < 150 || r.bottom > innerHeight - 110) el.scrollIntoView({block: 'center', behavior: REDUCED_MOTION ? 'auto' : 'smooth'});
    }
  }
  highlighted = now;
  markPlaying();
}

/* ---------- editing ---------- */

function undo() {
  if (!S || !history.undo(S)) return;
  closePick();
  render();
  toast(t('undo.done'));
}

/** @returns {string} id of the new person */
function addSpeaker() {
  return L.addSpeaker(open(), 'S' + Date.now().toString(36));
}

/** @param {string} id */
function focusName(id) {
  const field = document.querySelector(`.nm input[data-spk="${id}"]`);
  if (field instanceof HTMLInputElement) { field.focus(); field.select(); }
}

/**
 * @param {number[]} ids
 * @param {string} spk
 * @param {boolean} [saved] the undo step is already recorded
 */
function assign(ids, spk, saved) {
  const tr = open();
  if (!saved) history.save(tr);
  L.assign(tr, ids, spk);
  closePick();
  getSelection()?.removeAllRanges();
  render();
  toast(plural('assign.done', ids.length, {name: L.speaker(tr, spk).name}), true);
}

/**
 * @param {string} id
 * @param {string} value
 * @param {HTMLInputElement} field
 */
function commitRename(id, value, field) {
  const tr = open();
  const s = L.speaker(tr, id), v = L.tidyName(value);
  if (!v || v === s.name) { field.value = s.name; return; }
  const other = L.namesake(tr, id, v);
  if (!other) { history.save(tr); s.name = v; render(); return; }
  // two people joined into one: asked first (TR-FUN-920)
  modal(L.esc(t('rename.exists', {name: other.name})),
    `<p>${L.esc(t('rename.same')).replace('{a}', `<b style="color:${s.color}">${L.esc(s.name)}</b>`).replace('{b}', `<b style="color:${other.color}">${L.esc(other.name)}</b>`)}</p><p class="mut">${L.esc(t('rename.joined', {name: other.name}))}</p>`,
    [{label: L.esc(t('rename.no')), run: () => render()},
     {label: L.esc(t('rename.yes')), primary: true, run: () => {
       history.save(tr);
       L.merge(tr, id, other.id);
       render();
       toast(t('rename.done', {name: other.name}), true);
     }}]);
}

/** @param {number[]} ids */
function editWords(ids) {
  const tr = open();
  const idx = L.passageIndexes(tr, ids);
  if (!idx) { if (ids.length) toast(t('correct.onePassage')); return; }
  pause();
  const a = tr.words[idx[0]], z = tr.words[idx[idx.length - 1]];
  const old = L.text(idx.map(i => tr.words[i]));
  const validate = () => {
    const typed = input('#fix').value;
    if (typed.trim() === old) return;  // unchanged: no undo step
    history.save(tr);
    const {result, nextId: n} = L.correct(tr, idx, typed, nextId);
    nextId = n;
    render();
    toast(t(result === 'corrected' ? 'correct.corrected' : 'correct.deleted'), true);
  };
  modal(L.esc(t('correct.title')),
    `<p class="mut">${L.esc(t('correct.hint'))}</p>
     <button class="btn" data-act="listen">${ICONS.play}<span>${L.esc(t('correct.listen'))}</span></button>
     <input class="fix" id="fix" value="${L.esc(old)}" autocomplete="off" spellcheck="true" aria-label="${L.esc(t('correct.field'))}">`,
    [{label: L.esc(t('correct.cancel'))}, {label: L.esc(t('correct.ok')), primary: true, run: validate}],
    act => { if (act === 'listen') { listening = null; cur = Math.max(0, a.s - .3); stopAt = z.e + .3; playing = false; play(); } });
  setTimeout(() => {
    const f = document.querySelector('#fix');
    if (!(f instanceof HTMLInputElement)) return;
    f.focus();
    f.select();
    f.onkeydown = e => { if (e.key === 'Enter') { e.preventDefault(); validate(); closeModal(); } };
  }, 40);
}

/* ---------- picker ---------- */

/** @returns {{ids: number[], rect: DOMRect}|null} the words of the current text selection */
function selectedWords() {
  const sel = getSelection();
  if (!sel || sel.isCollapsed || !sel.rangeCount) return null;
  const r = sel.getRangeAt(0);
  if (!$('#tx').contains(r.commonAncestorContainer)) return null;
  const ids = [...$('#tx').querySelectorAll('.w')].filter(n => {
    const nr = document.createRange();
    nr.selectNodeContents(n);
    // selection start before the word's end, selection end after the word's start
    return r.compareBoundaryPoints(Range.END_TO_START, nr) < 0 && r.compareBoundaryPoints(Range.START_TO_END, nr) > 0;
  }).map(n => Number(/** @type {HTMLElement} */ (n).dataset.id));
  return ids.length ? {ids, rect: r.getBoundingClientRect()} : null;
}

/**
 * @param {DOMRect} rect
 * @param {number[]} ids
 * @param {boolean} isSelection
 */
function openPick(rect, ids, isSelection) {
  const tr = open();
  pick = {ids};
  const set = new Set(ids), current = new Set(tr.words.filter(w => set.has(w.id)).map(w => w.spk));
  const one = current.size === 1 ? [...current][0] : null, n = ids.length;
  document.querySelectorAll('.w.sel').forEach(x => x.classList.remove('sel'));
  if (isSelection) ids.forEach(id => wordEl(id)?.classList.add('sel'));
  const P = $('#pick');
  P.innerHTML = `<h3>${L.esc(isSelection ? plural('pick.word', n) : t('pick.here'))}</h3>
    <div class="pl">${tr.speakers.map((s, i) => `<button class="po${s.id === one ? ' cur' : ''}" data-spk="${s.id}" style="--c:${s.color}"><span class="av">${L.esc(L.initial(s.name))}</span><span>${L.esc(s.name)}${s.id === one ? ` <small>${L.esc(t('pick.now'))}</small>` : ''}</span>${i < 9 ? `<kbd>${i + 1}</kbd>` : ''}</button>`).join('')}
    <button class="po new" data-spk="__new"><span class="av">+</span><span>${L.esc(t('pick.other'))}</span></button></div>
    ${isSelection ? `<button class="btn pedit" data-edit="1">${ICONS.edit}<span>${L.esc(t('pick.correct'))}</span></button>` : ''}`;
  P.hidden = false;
  const w = P.offsetWidth, h = P.offsetHeight;
  const x = Math.min(Math.max(8, rect.left + rect.width / 2 - w / 2), innerWidth - w - 8);
  let y = rect.bottom + 10;
  if (y + h > innerHeight - 96) y = Math.max(8, rect.top - h - 10);
  P.style.left = x + 'px';
  P.style.top = y + 'px';
  if (!isSelection) /** @type {HTMLElement|null} */ (P.querySelector('.po'))?.focus({preventScroll: true});
}

function closePick() {
  $('#pick').hidden = true;
  pick = null;
  document.querySelectorAll('.w.sel').forEach(x => x.classList.remove('sel'));
}

/* ---------- export ---------- */

/** Formats of the example, made in the browser: name of the texts, extension, type, maker. */
/** @type {Record<string, ['docx'|'txt'|'srt', string, string, (tr: Transcript) => string]>} */
const FORMATS = {
  doc: ['docx', '.doc', 'application/msword', L.exportDoc],
  txt: ['txt', '.txt', 'text/plain', L.exportText],
  srt: ['srt', '.srt', 'application/x-subrip', L.exportSrt],
};

/** Formats made by the server (TR-FUN-710.1), each with a text preview or not. */
/** @type {Record<'docx'|'txt'|'srt'|'vtt'|'json', boolean>} */
const SERVER_FORMATS = {docx: false, txt: true, srt: true, vtt: true, json: true};

/**
 * A format button of the export dialog.
 * @param {string} act
 * @param {'docx'|'txt'|'srt'|'vtt'|'json'} name
 */
function formatButton(act, name) {
  return `<button class="fmt" data-act="${act}" aria-pressed="false">${L.esc(t(`format.${name}`))}<small>${L.esc(t(`format.${name}Hint`))}</small></button>`;
}

/**
 * What to check before downloading, if anything (TR-FUN-720).
 * @param {Transcript} tr
 * @returns {string} HTML
 */
function exportWarning(tr) {
  const {unnamed, uncertain: low} = L.exportWarnings(tr);
  if (!unnamed.length && !low) return '';
  const names = unnamed.length ? `<div>${L.esc(plural('export.unnamed', unnamed.length, {names: unnamed.join(', ')}))}</div>` : '';
  const unsure = low ? `<div>${L.esc(plural('export.unsure', low))}</div>` : '';
  return `<div class="warnbox">${names}${unsure}<div>${L.esc(t('export.anyway'))}</div></div>`;
}

/** @param {HTMLTextAreaElement|HTMLInputElement} preview */
function copy(preview) {
  navigator.clipboard.writeText(preview.value).then(() => toast(t('export.copied'))).catch(() => { preview.select(); toast(t('export.selected')); });
}

/** «Télécharger»: the warnings, the formats, a preview and the file made by the server. */
function openExport() {
  if (!jobId) { openExampleExport(); return; }
  const tr = open(), id = jobId;
  pause();
  closePick();
  /** @type {{fmt: string, blob: Blob}|null} */
  let chosen = null;
  modal(L.esc(t('export.title')), exportWarning(tr) +
    `<div class="fmts">${Object.keys(SERVER_FORMATS).map(k => formatButton(k, /** @type {keyof typeof SERVER_FORMATS} */ (k))).join('')}</div>
     <div id="out" hidden><label class="orig" id="origrow" hidden><input type="checkbox" id="orig"> ${L.esc(t('export.original'))}</label>
     <textarea class="prev" id="prev" readonly aria-label="${L.esc(t('export.preview'))}"></textarea>
     <div class="acts" style="justify-content:flex-start;margin-top:10px"><button class="btn" data-act="copy" id="copy">${L.esc(t('export.copy'))}</button><button class="btn pri" data-act="save">${L.esc(t('export.save'))}</button></div></div>`,
    [{label: L.esc(t('export.close'))}],
    (act, el) => {
      const preview = input('#prev');
      if (act in SERVER_FORMATS) {
        document.querySelectorAll('.fmt').forEach(b => b.setAttribute('aria-pressed', String(b === el)));
        chosen = null;
        $('#origrow').hidden = act !== 'json';  // the machine output next to the edits (TR-FUN-560)
        const original = act === 'json' && input('#orig').checked;
        void flushSave().then(() => api.exportTranscript(id, act, language(), original)).then(async blob => {
          chosen = {fmt: act, blob};
          const text = SERVER_FORMATS[/** @type {keyof typeof SERVER_FORMATS} */ (act)];
          $('#out').hidden = false;
          preview.hidden = !text;
          $('#copy').hidden = !text;
          preview.value = text ? await blob.text() : '';
        }).catch(() => toast(t('export.failed')));
      } else if (act === 'copy') {
        copy(preview);
      } else if (act === 'save' && chosen) {
        const a = document.createElement('a');
        a.href = URL.createObjectURL(chosen.blob);
        a.download = L.exportName(tr.file, '.' + chosen.fmt);
        document.body.appendChild(a);
        a.click();
        a.remove();
        toast(t('export.started'));
      }
    });
  // ticked or not: the data file is made again
  input('#orig').addEventListener('change', () => {
    /** @type {HTMLElement|null} */ (document.querySelector('.fmt[data-act="json"]'))?.click();
  });
}

/** Export of the example, made in the browser (no server job). */
function openExampleExport() {
  const tr = open();
  pause();
  closePick();
  /** @type {string|null} */
  let chosen = null;
  modal(L.esc(t('export.title')), exportWarning(tr) +
    `<div class="fmts">${Object.entries(FORMATS).map(([k, f]) => formatButton(k, f[0])).join('')}</div>
     <div id="out" hidden><textarea class="prev" id="prev" readonly aria-label="${L.esc(t('export.preview'))}"></textarea>
     <div class="acts" style="justify-content:flex-start;margin-top:10px"><button class="btn" data-act="copy">${L.esc(t('export.copy'))}</button><button class="btn pri" data-act="save">${L.esc(t('export.save'))}</button></div>
     <p class="mut small">${L.esc(t('export.exampleNote'))}</p></div>`,
    [{label: L.esc(t('export.close'))}],
    (act, el) => {
      const preview = input('#prev');
      if (FORMATS[act]) {
        chosen = act;
        document.querySelectorAll('.fmt').forEach(b => b.setAttribute('aria-pressed', String(b === el)));
        $('#out').hidden = false;
        preview.value = act === 'doc' ? L.exportText(tr) : FORMATS[act][3](tr);
      } else if (act === 'copy') {
        copy(preview);
      } else if (act === 'save' && chosen) {
        const f = FORMATS[chosen];
        try {
          const a = document.createElement('a');
          a.href = URL.createObjectURL(new Blob([f[3](tr)], {type: f[2] + ';charset=utf-8'}));
          a.download = L.exportName(tr.file, f[1]);
          document.body.appendChild(a);
          a.click();
          a.remove();
          toast(t('export.started'));
        } catch {
          toast(t('export.blocked'));
        }
      }
    });
}

/** The speed button: «1,25×» / "1.25×". */
function speedLabel() {
  const n = String(SPEEDS[speed]);
  $('#spd').textContent = (language() === 'fr' ? n.replace('.', ',') : n) + '×';
}

/* ---------- language of the interface (TR-FUN-960) ---------- */

/** The switch shows the language in use. */
function markLanguage() {
  for (const b of $('#lsw').querySelectorAll('button')) b.setAttribute('aria-pressed', String(b.getAttribute('data-ui') === language()));
}

/** Every text of the screen shown, again in the new language; the work in progress stays. */
function relabel() {
  applyTexts();
  markLanguage();
  closePick();
  $('#toast').hidden = true;
  if (dropError) showDropError(dropError);
  if (!$('#s-drop').hidden) void refreshResume();
  if (!$('#s-settings').hidden) void loadSettings();
  if (!$('#s-about').hidden) void loadAbout();
  workTitle();
  renderSteps(work.step, work.percent);
  showDevice(work.device);
  if (!$('#werr').hidden) $('#wmsg').textContent = L.failureMessage(steps(), work.error, work.failedStep);
  playButton();
  speedLabel();
  markSaved(savedState);
  $('#plabel').textContent = audio ? '' : t('player.simulated');
  if (S) {
    $('#demonote').textContent = S.demo ? exampleNote(S) : '';
    if (!$('#s-edit').hidden) render(false);
  }
  markPlace();
}

/* ---------- events ---------- */

applyTexts();
markLanguage();
markSaved(savedState);
workTitle();
onLanguage(relabel);
$('#lsw').addEventListener('click', e => {
  const b = target(e).closest('button[data-ui]');
  const value = b?.getAttribute('data-ui');
  if (value === 'fr' || value === 'en') setLanguage(value);
});
wave($('#wave1'), 44);
wave($('#wave2'), 30);
chain = load(CHAIN_KEY) === '1';
chainSwitch();
playButton();
api.getSettings().then(c => { L.setLowConfidence(c.low_confidence); maxUpload = c.max_upload_bytes; })
  .catch(() => { /* server unreachable: the defaults stay */ });
addEventListener('hashchange', () => { void route(); });
void route();

document.addEventListener('dragover', e => e.preventDefault());
document.addEventListener('drop', e => { e.preventDefault(); if (!$('#s-drop').hidden) pickFile(e.dataTransfer?.files[0]); });
const D = $('#drop');
D.addEventListener('click', () => $('#file').click());
D.addEventListener('keydown', e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); $('#file').click(); } });
D.addEventListener('dragenter', () => D.classList.add('over'));
D.addEventListener('dragleave', e => { if (!(e.relatedTarget instanceof Node && D.contains(e.relatedTarget))) D.classList.remove('over'); });
D.addEventListener('drop', () => D.classList.remove('over'));
$('#file').addEventListener('change', () => pickFile(input('#file').files?.[0]));
$('#change').addEventListener('click', () => $('#file').click());
$('#opts').addEventListener('click', e => {
  const b = target(e).closest('.opt');
  if (b) document.querySelectorAll('.opt').forEach(o => o.setAttribute('aria-pressed', String(o === b)));
});
$('#go').addEventListener('click', () => { void upload(); });
$('#jlist').addEventListener('click', e => {
  const b = target(e).closest('button');
  const j = b instanceof HTMLElement ? listed.get(b.dataset.id || '') : undefined;
  if (!b || !j) return;
  if (b.classList.contains('jdel')) confirmDelete(j.id, j.file, false);
  else openListed(j);
});
$('#wback').addEventListener('click', closeScreen);
$('#home').addEventListener('click', e => { e.preventDefault(); closeScreen(); });
$('#close').addEventListener('click', closeScreen);
$('#del').addEventListener('click', () => { if (jobId && S) confirmDelete(jobId, S.file, true); });
$('#settings').addEventListener('click', () => go('/settings'));
$('#back').addEventListener('click', () => go('/'));
$('#models').addEventListener('click', e => { void onModelClick(e); });
$('#langs').addEventListener('click', e => { void onLanguageClick(e); });
$('#about').addEventListener('click', () => go('/about'));
$('#aback').addEventListener('click', () => go('/settings'));
$('#asearch').addEventListener('input', filterAbout);
$('#demo').addEventListener('click', () => go('/example'));
$('#cancel').addEventListener('click', cancel);
$('#tipok').addEventListener('click', () => { $('#tip').hidden = true; store(TIP_KEY, '1'); });
$('#undo').addEventListener('click', undo);
$('#export').addEventListener('click', openExport);
$('#toast').addEventListener('click', e => { if (target(e).id === 'tundo') undo(); });
$('#pbtn').addEventListener('click', () => { stopListening(); passage = null; stopAt = null; toggle(); });
$('#chain').addEventListener('click', () => {
  chain = !chain;
  store(CHAIN_KEY, chain ? '1' : undefined);
  chainSwitch();
  if (passage && playing) stopAt = chain ? null : passage.e + .05;
});
$('#spd').addEventListener('click', e => {
  speed = (speed + 1) % SPEEDS.length;
  if (audio) audio.playbackRate = SPEEDS[speed];
  speedLabel();
});
$('#tl').addEventListener('click', e => {
  const r = /** @type {HTMLElement} */ (e.currentTarget).getBoundingClientRect();
  playFrom((e.clientX - r.left) / r.width * open().duration);
});
$('#tl').addEventListener('keydown', e => {
  if (e.key === 'ArrowRight' || e.key === 'ArrowLeft') { e.preventDefault(); seek(cur + (e.key === 'ArrowRight' ? 5 : -5)); }
});

const P = $('#people');
P.addEventListener('click', e => {
  const b = target(e).closest('button');
  if (!b) return;
  const tr = open();
  if (b.id === 'addp') { history.save(tr); const id = addSpeaker(); render(); focusName(id); return; }
  const id = b.dataset.spk || '';
  if (b.classList.contains('listen')) { if (listening === id) pause(); else listenTo(id); }
  else if (b.classList.contains('rm')) { history.save(tr); L.removeSpeaker(tr, id); render(); toast(t('speaker.removed'), true); }
});
P.addEventListener('input', e => {
  const f = target(e);
  if (f instanceof HTMLInputElement) f.size = Math.max(6, f.value.length + 1);
});
P.addEventListener('keydown', e => {
  const f = target(e);
  if (!(f instanceof HTMLInputElement)) return;
  if (e.key === 'Enter') { e.preventDefault(); f.blur(); }
  if (e.key === 'Escape') { f.value = L.speaker(open(), f.dataset.spk || '').name; f.blur(); }
});
P.addEventListener('change', e => {
  const f = target(e);
  if (f instanceof HTMLInputElement) commitRename(f.dataset.spk || '', f.value, f);
});

const T = $('#tx');
T.addEventListener('click', e => {
  const el = target(e);
  const who = el.closest('.who');
  if (who instanceof HTMLElement) { openPick(who.getBoundingClientRect(), (who.dataset.ids || '').split(',').map(Number), false); return; }
  const from = el.closest('.from');
  if (from instanceof HTMLElement) {
    if (playing && marked && from.parentElement?.parentElement === marked) pause();
    else playPassage(Number(from.dataset.at), Number(from.dataset.end));
    return;
  }
  const w = el.closest('.w');
  if (w instanceof HTMLElement && getSelection()?.isCollapsed) {
    const o = open().words.find(x => x.id === Number(w.dataset.id));
    const b = o ? blockAt(o.s) : null;
    if (o) playPassage(o.s, b ? b.e : o.e);
  }
});
T.addEventListener('dblclick', e => {
  const w = target(e).closest('.w');
  if (w instanceof HTMLElement) { getSelection()?.removeAllRanges(); closePick(); editWords([Number(w.dataset.id)]); }
});
const trySelection = () => { const s = selectedWords(); if (s) openPick(s.rect, s.ids, true); };
T.addEventListener('mouseup', () => setTimeout(trySelection, 0));
T.addEventListener('touchend', () => setTimeout(trySelection, 400));
T.addEventListener('keyup', e => { if (e.shiftKey) trySelection(); });

$('#pick').addEventListener('click', e => {
  const b = target(e).closest('button');
  if (!b || !pick) return;
  if (b.dataset.edit) { const ids = pick.ids; closePick(); getSelection()?.removeAllRanges(); editWords(ids); return; }
  let spk = b.dataset.spk || '';
  const isNew = spk === '__new';
  history.save(open());
  if (isNew) spk = addSpeaker();
  assign(pick.ids, spk, true);
  if (isNew) focusName(spk);
});
/** @param {Event} e */
const outside = e => { if (pick && !$('#pick').contains(/** @type {Node} */ (e.target))) closePick(); };
document.addEventListener('mousedown', outside);
document.addEventListener('touchstart', outside, {passive: true});
addEventListener('wheel', () => { userScroll = Date.now(); if (pick) closePick(); }, {passive: true});
addEventListener('touchmove', () => { userScroll = Date.now(); }, {passive: true});

document.addEventListener('keydown', e => {
  const el = target(e);
  const inField = el.matches('input,textarea');
  if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'z' && !inField && !$('#s-edit').hidden) { e.preventDefault(); undo(); return; }
  if (modalOpen()) { if (e.key === 'Escape') closeModal(true); return; }
  if (pick) {
    if (e.key === 'Escape') { closePick(); return; }
    const n = Number(e.key), who = open().speakers[n - 1];
    if (n >= 1 && n <= 9 && who) { e.preventDefault(); assign(pick.ids, who.id); }
    return;
  }
  if (e.key === 'Escape' && !inField && screen !== 'drop') { e.preventDefault(); closeScreen(); return; }
  if (inField || $('#s-edit').hidden) return;
  if (e.key === ' ' && !el.matches('button,[role=slider]')) { e.preventDefault(); stopListening(); toggle(); }
});
