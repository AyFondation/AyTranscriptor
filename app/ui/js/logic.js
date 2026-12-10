// version: 6
// path: app/ui/js/logic.js
// project: AyFondation/AyTranscriptor
// requirements: TR-FUN-120, TR-FUN-130, TR-FUN-310, TR-FUN-320, TR-FUN-330, TR-FUN-340,
//   TR-FUN-410, TR-FUN-420, TR-FUN-430, TR-FUN-440, TR-FUN-450, TR-FUN-460, TR-FUN-480,
//   TR-FUN-520, TR-FUN-530, TR-FUN-540, TR-FUN-720, TR-FUN-730, TR-FUN-740, TR-FUN-750,
//   TR-FUN-770, TR-FUN-170, TR-FUN-230, TR-FUN-250, TR-FUN-810, TR-FUN-180, TR-FUN-960
// Description: pure logic of the editor, without DOM access (unit-tested in the browser):
//   transcript types, bubbles, passages, speaker operations, corrections, undo history,
//   export contents, file checks and labels, in the language of the interface (`i18n.js`).
//   Split from the validated prototype.

import {decimal, defaultNumber, language, locale, plural, t} from './i18n.js';

/**
 * @typedef {object} Word
 * @property {number} id unique, never reused
 * @property {string} w text
 * @property {number} s start (seconds)
 * @property {number} e end (seconds)
 * @property {number} p confidence, 0–1
 * @property {string} spk speaker id
 * @property {number|null} ov overlap zone id, or null
 * @property {number} [fx] 1 when corrected by the user
 *
 * @typedef {object} Speaker
 * @property {string} id
 * @property {string} name
 * @property {string} color
 *
 * @typedef {object} Transcript
 * @property {string} file
 * @property {boolean} [demo]
 * @property {string} [lang] language the example was made in (`fr` | `en`)
 * @property {number} duration
 * @property {number} [revision] saved revision on the server (`TR-FUN-550.4`)
 * @property {string} [device]
 * @property {object} [meta] how the transcript was made, kept as received
 * @property {Speaker[]} speakers
 * @property {Word[]} words
 *
 * @typedef {object} Group
 * @property {string} spk
 * @property {Word[]} words
 *
 * @typedef {{kind: 'one', spk: string, s: number, e: number, words: Word[]}} Bubble
 * @typedef {{kind: 'ov', s: number, e: number, groups: Group[]}} Zone
 * @typedef {Bubble|Zone} Block
 */

/** Speaker colours, in the order they are given (TR-FUN-320). */
export const PALETTE = ['#2563eb', '#e8590c', '#16a34a', '#c026d3', '#0d9488', '#b45309', '#dc2626', '#4f46e5'];
/** Default confidence under which a word is uncertain (TR-FUN-340); the server's wins (340.3). */
export const LOW_CONFIDENCE = 0.6;
let lowConfidence = LOW_CONFIDENCE;
/** A pause at least this long starts a new bubble (seconds). */
export const BUBBLE_GAP = 2.5;
/** Undo steps kept. */
export const HISTORY_LIMIT = 200;

const RECORDING = /\.(mp3|wav|m4a|ogg|oga|opus|flac|aac|wma|mp4|mov|webm|mkv)$/i;

/**
 * Position as `m:ss`.
 * @requirements TR-FUN-310, TR-FUN-610, TR-FUN-740
 * @param {number} t seconds
 * @returns {string}
 */
export function clock(t) {
  t = Math.max(0, t);
  return Math.floor(t / 60) + ':' + String(Math.floor(t % 60)).padStart(2, '0');
}

/**
 * SRT time `HH:MM:SS,mmm`, in whole milliseconds.
 * @requirements TR-FUN-750
 * @param {number} t seconds
 * @returns {string}
 */
export function srtTime(t) {
  const ms = Math.round(t * 1000);
  const parts = [Math.floor(ms / 3600000), Math.floor(ms % 3600000 / 60000), Math.floor(ms % 60000 / 1000)];
  return parts.map(x => String(x).padStart(2, '0')).join(':') + ',' + String(ms % 1000).padStart(3, '0');
}

/**
 * The speaker of an id, or a placeholder.
 * @requirements TR-FUN-310
 * @param {Transcript} t
 * @param {string} id
 * @returns {Speaker}
 */
export function speaker(t, id) {
  return t.speakers.find(x => x.id === id) || {id, name: '?', color: '#888'};
}

/**
 * Avatar letter: the number of a `Voix n` / `Voice n` speaker, otherwise the first letter,
 * upper-case.
 * @requirements TR-FUN-310, TR-FUN-960
 * @param {string} name
 * @returns {string}
 */
export function initial(name) {
  return defaultNumber(name) ?? (name.trim()[0] || '?').toUpperCase();
}

/**
 * True for a default name still to be replaced, in either language.
 * @requirements TR-FUN-410, TR-FUN-960
 * @param {string} name
 * @returns {boolean}
 */
export function toName(name) {
  return defaultNumber(name) !== null;
}

/**
 * Words joined by spaces.
 * @requirements TR-FUN-740
 * @param {Word[]} words
 * @returns {string}
 */
export function text(words) {
  return words.map(w => w.w).join(' ');
}

/**
 * True for a word to check: uncertain and not corrected.
 * @requirements TR-FUN-340
 * @param {Word} w
 * @returns {boolean}
 */
export function uncertain(w) {
  return w.p < lowConfidence && !w.fx;
}

/**
 * Use the server's threshold of uncertain words.
 * @requirements TR-FUN-340
 * @param {number} value
 */
export function setLowConfidence(value) {
  lowConfidence = value;
}

/**
 * Bubbles and overlap zones, in order: runs of the same speaker without a long pause, or
 * the words of one overlap zone grouped by speaker in order of first appearance.
 * @requirements TR-FUN-310, TR-FUN-330
 * @param {Word[]} words
 * @returns {Block[]}
 */
export function blocks(words) {
  /** @type {Block[]} */
  const out = [];
  let i = 0;
  while (i < words.length) {
    const w = words[i];
    if (w.ov) {
      const ws = [];
      while (i < words.length && words[i].ov === w.ov) ws.push(words[i++]);
      /** @type {Group[]} */
      const groups = [];
      for (const x of ws) {
        let g = groups.find(g => g.spk === x.spk);
        if (!g) groups.push(g = {spk: x.spk, words: []});
        g.words.push(x);
      }
      out.push({kind: 'ov', s: Math.min(...ws.map(x => x.s)), e: Math.max(...ws.map(x => x.e)), groups});
    } else {
      const ws = [w];
      i++;
      while (i < words.length && !words[i].ov && words[i].spk === w.spk && words[i].s - words[i - 1].e < BUBBLE_GAP) ws.push(words[i++]);
      out.push({kind: 'one', spk: w.spk, s: ws[0].s, e: ws[ws.length - 1].e, words: ws});
    }
  }
  return out;
}

/**
 * The bubbles of a block: itself, or the groups of an overlap zone.
 * @requirements TR-FUN-330
 * @param {Block} b
 * @returns {Group[]}
 */
export function bubblesOf(b) {
  return b.kind === 'one' ? [b] : b.groups;
}

/**
 * Number of passages (bubbles, overlap zones included) per speaker id.
 * @requirements TR-FUN-410
 * @param {Block[]} bl
 * @returns {Record<string, number>}
 */
export function passages(bl) {
  /** @type {Record<string, number>} */
  const c = {};
  for (const b of bl) for (const g of bubblesOf(b)) c[g.spk] = (c[g.spk] || 0) + 1;
  return c;
}

/**
 * «1 passage», «n passages».
 * @requirements TR-FUN-410, TR-FUN-960
 * @param {number} n
 * @returns {string}
 */
export function passageLabel(n) {
  return plural('passages', n);
}

/**
 * Longest passage of a speaker (start, end), or null when it has none.
 * @requirements TR-FUN-440
 * @param {Block[]} bl
 * @param {string} spk
 * @returns {{s: number, e: number}|null}
 */
export function longestPassage(bl, spk) {
  /** @type {{s: number, e: number}|null} */
  let best = null;
  for (const b of bl) for (const g of bubblesOf(b)) {
    if (g.spk !== spk) continue;
    const s = g.words[0].s, e = g.words[g.words.length - 1].e;
    if (!best || e - s > best.e - best.s) best = {s, e};
  }
  return best;
}

/**
 * Adds a person `Voix n` / `Voice n` in the language of the interface (smallest free n) with
 * a palette colour not used yet, if any.
 * @requirements TR-FUN-450, TR-FUN-320, TR-FUN-960
 * @param {Transcript} tr
 * @param {string} id
 * @returns {string} the new speaker's id
 */
export function addSpeaker(tr, id) {
  const used = new Set(tr.speakers.map(s => s.color));
  let n = 1;
  while (tr.speakers.some(s => s.name === t('speaker.default', {n}))) n++;
  const color = PALETTE.find(c => !used.has(c)) || PALETTE[tr.speakers.length % PALETTE.length];
  tr.speakers.push({id, name: t('speaker.default', {n}), color});
  return id;
}

/**
 * Removes a speaker that has no word.
 * @requirements TR-FUN-460
 * @param {Transcript} t
 * @param {string} id
 * @returns {boolean} false when words still reference it
 */
export function removeSpeaker(t, id) {
  if (t.words.some(w => w.spk === id)) return false;
  t.speakers = t.speakers.filter(s => s.id !== id);
  return true;
}

/**
 * Gives the words of `ids` to a speaker.
 * @requirements TR-FUN-470, TR-FUN-480
 * @param {Transcript} t
 * @param {number[]} ids
 * @param {string} spk
 * @returns {void}
 */
export function assign(t, ids, spk) {
  const set = new Set(ids);
  t.words.forEach(w => { if (set.has(w.id)) w.spk = spk; });
}

/**
 * A typed name tidied: outer spaces removed, inner spaces collapsed.
 * @requirements TR-FUN-420
 * @param {string} value
 * @returns {string}
 */
export function tidyName(value) {
  return value.trim().replace(/\s+/g, ' ');
}

/**
 * Another speaker already bearing this name (case ignored), if any.
 * @requirements TR-FUN-430
 * @param {Transcript} t
 * @param {string} id
 * @param {string} name
 * @returns {Speaker|undefined}
 */
export function namesake(t, id, name) {
  return t.speakers.find(x => x.id !== id && x.name.toLowerCase() === name.toLowerCase());
}

/**
 * Merges a speaker into another: all its words move, it disappears.
 * @requirements TR-FUN-430
 * @param {Transcript} t
 * @param {string} from
 * @param {string} into
 * @returns {void}
 */
export function merge(t, from, into) {
  t.words.forEach(w => { if (w.spk === from) w.spk = into; });
  t.speakers = t.speakers.filter(x => x.id !== from);
}

/**
 * Indexes of the words of `ids` in the transcript, sorted; null when they are not one
 * contiguous passage.
 * @requirements TR-FUN-520
 * @param {Transcript} t
 * @param {number[]} ids
 * @returns {number[]|null}
 */
export function passageIndexes(t, ids) {
  const idx = ids.map(id => t.words.findIndex(w => w.id === id)).filter(i => i >= 0).sort((a, b) => a - b);
  if (!idx.length || idx[idx.length - 1] - idx[0] + 1 !== idx.length) return null;
  return idx;
}

/**
 * Replaces a passage by the typed text: new words split its time span evenly, sure and
 * corrected, with the speaker and overlap zone of its first word; empty text deletes it.
 * @requirements TR-FUN-530
 * @param {Transcript} t
 * @param {number[]} idx contiguous word indexes (`passageIndexes`)
 * @param {string} typed
 * @param {number} nextId first free word id
 * @returns {{result: 'unchanged'|'corrected'|'deleted', nextId: number}}
 */
export function correct(t, idx, typed, nextId) {
  const a = t.words[idx[0]], z = t.words[idx[idx.length - 1]];
  const value = typed.trim();
  if (value === text(idx.map(i => t.words[i]))) return {result: 'unchanged', nextId};
  const tokens = value ? value.split(/\s+/) : [];
  const step = (z.e - a.s) / Math.max(1, tokens.length);
  const words = tokens.map((w, k) => ({
    id: nextId++, w, s: +(a.s + k * step).toFixed(2), e: +(a.s + (k + 1) * step - .02).toFixed(2),
    p: 1, fx: 1, spk: a.spk, ov: a.ov,
  }));
  t.words.splice(idx[0], idx.length, ...words);
  return {result: value ? 'corrected' : 'deleted', nextId};
}

/**
 * First free word id.
 * @requirements TR-FUN-530
 * @param {Transcript} t
 * @returns {number}
 */
export function nextWordId(t) {
  return Math.max(-1, ...t.words.map(w => w.id)) + 1;
}

/**
 * Undo history of speakers and words, at most `HISTORY_LIMIT` steps.
 * @requirements TR-FUN-540
 */
export class History {
  /** @type {string[]} */
  steps = [];

  /**
   * Records the state before an edit.
   * @param {Transcript} t
   * @returns {void}
   */
  save(t) {
    this.steps.push(JSON.stringify({speakers: t.speakers, words: t.words}));
    if (this.steps.length > HISTORY_LIMIT) this.steps.shift();
  }

  /**
   * Restores the state before the last edit.
   * @param {Transcript} t
   * @returns {boolean} false when there is nothing to undo
   */
  undo(t) {
    const last = this.steps.pop();
    if (last === undefined) return false;
    const o = JSON.parse(last);
    t.speakers = o.speakers;
    t.words = o.words;
    return true;
  }
}

/**
 * «Name : text» with the fixed words of the language of the interface.
 * @param {Transcript} tr
 * @param {Group} g
 * @returns {string}
 */
function says(tr, g) {
  return t('file.says', {name: speaker(tr, g.spk).name, text: text(g.words)});
}

/**
 * Plain text export: one line per bubble, overlap zones with indented lines.
 * @requirements TR-FUN-740, TR-FUN-960
 * @param {Transcript} tr
 * @returns {string}
 */
export function exportText(tr) {
  return blocks(tr.words).map(b => b.kind === 'one' ? `[${clock(b.s)}] ${says(tr, b)}`
    : `[${clock(b.s)}] ${t('file.overlap')}\n` + b.groups.map(g => `    ${says(tr, g)}`).join('\n')).join('\n\n') + '\n';
}

/**
 * SRT subtitles: one numbered cue per block, one line per speaker.
 * @requirements TR-FUN-750, TR-FUN-960
 * @param {Transcript} tr
 * @returns {string}
 */
export function exportSrt(tr) {
  return blocks(tr.words).map((b, i) => `${i + 1}\n${srtTime(b.s)} --> ${srtTime(b.e)}\n` +
    bubblesOf(b).map(g => says(tr, g)).join('\n')).join('\n\n') + '\n';
}

/**
 * HTML escaping.
 * @requirements TR-FUN-730
 * @param {unknown} s
 * @returns {string}
 */
export function esc(s) {
  /** @type {Record<string, string>} */
  const map = {'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'};
  return String(s).replace(/[&<>"']/g, c => map[c]);
}

/**
 * Word-processor document (HTML read by Word): title, one paragraph per bubble with the
 * name in its colour, the time, overlap marks and uncertain words highlighted.
 * @requirements TR-FUN-730, TR-FUN-960
 * @param {Transcript} tr
 * @returns {string}
 */
export function exportDoc(tr) {
  return `<html><head><meta charset="utf-8"><title>${esc(tr.file)}</title></head><body style="font-family:Calibri,Arial,sans-serif"><h1>${t('file.heading', {file: esc(tr.file)})}</h1>` +
    blocks(tr.words).map(b => bubblesOf(b).map(g => {
      const p = speaker(tr, g.spk);
      return `<p><b style="color:${p.color}">${esc(p.name)}</b> <span style="color:#888">[${clock(g.words[0].s)}]${b.kind === 'ov' ? ' ' + t('file.overlap') : ''}</span><br>${g.words.map(w => uncertain(w) ? `<span style="background:#ffe8a3">${esc(w.w)}</span>` : esc(w.w)).join(' ')}</p>`;
    }).join('')).join('') + '</body></html>';
}

/**
 * What to check before exporting: unnamed speakers that have passages, uncertain words.
 * @requirements TR-FUN-720
 * @param {Transcript} t
 * @returns {{unnamed: string[], uncertain: number}}
 */
export function exportWarnings(t) {
  const c = passages(blocks(t.words));
  return {
    unnamed: t.speakers.filter(s => toName(s.name) && c[s.id]).map(s => s.name),
    uncertain: t.words.filter(uncertain).length,
  };
}

/**
 * Download name: `reunion.m4a` → `reunion-transcription.txt`.
 * @requirements TR-FUN-770
 * @param {string} file
 * @param {string} extension with its dot
 * @returns {string}
 */
export function exportName(file, extension) {
  return file.replace(/\.[^.]+$/, '') + '-transcription' + extension;
}

/**
 * True for a recording: audio or video type, or a known extension.
 * @requirements TR-FUN-120
 * @param {string} name
 * @param {string} type MIME type, may be empty
 * @returns {boolean}
 */
export function isRecording(name, type) {
  return /^(audio|video)\//.test(type) || RECORDING.test(name);
}

/**
 * «reunion.m4a (12,4 Mo)», "reunion.m4a (12.4 MB)".
 * @requirements TR-FUN-130, TR-FUN-960
 * @param {string} name
 * @param {number} size bytes
 * @returns {string}
 */
export function fileLabel(name, size) {
  return `${name} (${t('size.mega', {n: decimal(size / 1048576, 1)})})`;
}

/**
 * A size in the units a child reads: «12,4 Mo», «2 Go» ("12.4 MB", "2 GB").
 * @requirements TR-FUN-170, TR-FUN-960
 * @param {number} bytes
 * @returns {string}
 */
export function sizeLabel(bytes) {
  const giga = bytes / 1024 ** 3;
  if (giga >= 1) {
    const n = String(Number(giga.toFixed(1)));
    return t('size.giga', {n: language() === 'fr' ? n.replace('.', ',') : n});
  }
  return t('size.mega', {n: decimal(bytes / 1048576, 1)});
}

/**
 * Message for a file above the upload limit, null when it fits.
 * @requirements TR-FUN-170, TR-FUN-960
 * @param {string} name
 * @param {number} size bytes
 * @param {number} max bytes
 * @returns {string|null}
 */
export function tooLarge(name, size, max) {
  if (size <= max) return null;
  return t('drop.tooLarge', {file: name, size: sizeLabel(size), max: sizeLabel(max)});
}

/**
 * What the progress screen says of the hardware chosen by the server.
 * @requirements TR-FUN-230, TR-FUN-960
 * @param {string} device `cuda`, `cpu` or empty while not known yet
 * @returns {string}
 */
export function deviceMessage(device) {
  if (device === 'cuda') return t('device.cuda');
  if (device === 'cpu') return t('device.cpu');
  return '';
}

/** Error codes of a failed job with a plain-language cause (TR-FUN-250.3). */
const CAUSES = ['model_unavailable', 'out_of_memory', 'undecodable', 'interrupted', 'internal'];

/**
 * Message of a failed job: the step that failed, then the cause.
 * @requirements TR-FUN-250, TR-FUN-960
 * @param {string[]} steps labels of the steps, in order
 * @param {string|null|undefined} error machine-readable code
 * @param {number|null|undefined} failedStep 1–5
 * @returns {string}
 */
export function failureMessage(steps, error, failedStep) {
  const step = failedStep && steps[failedStep - 1];
  const where = step ? t('failure.at', {step}) : t('failure.plain');
  const cause = CAUSES.includes(error || '') ? error : 'internal';
  return where + t(/** @type {import('./i18n.js').TextKey} */ (`cause.${cause}`));
}

/** Job statuses shown in the list of recordings (TR-FUN-810.2). */
const STATUS = ['queued', 'running', 'done', 'failed', 'cancelled'];

/**
 * Label of a job status.
 * @requirements TR-FUN-810, TR-FUN-960
 * @param {string|undefined} status
 * @returns {string}
 */
export function statusLabel(status) {
  return status && STATUS.includes(status) ? t(/** @type {import('./i18n.js').TextKey} */ (`status.${status}`)) : '';
}

/**
 * Date and time of a job, as «9 déc. 2026 à 14:05».
 * @requirements TR-FUN-810, TR-FUN-960
 * @param {string} iso
 * @returns {string}
 */
export function dateLabel(iso) {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return '';
  return t('date.at', {
    date: d.toLocaleDateString(locale(), {day: 'numeric', month: 'short', year: 'numeric'}),
    time: d.toLocaleTimeString(locale(), {hour: '2-digit', minute: '2-digit'}),
  });
}

/**
 * Message of a failed upload: too large, not a recording, server not reachable, other.
 * @requirements TR-FUN-150, TR-FUN-170, TR-FUN-120, TR-FUN-960
 * @param {number} status HTTP status, 0 when the server did not answer
 * @param {string} name
 * @param {number} size bytes
 * @param {number} max bytes
 * @returns {string}
 */
export function uploadMessage(status, name, size, max) {
  if (status === 413) return tooLarge(name, size, Math.min(size - 1, max)) || '';
  if (status === 415) return t('drop.notRecording', {file: name});
  if (status === 0) return t('upload.unreachable');
  return t('upload.failed');
}

/**
 * The language of a transcript as the editor header shows it, empty when unknown.
 * @requirements TR-FUN-180, TR-FUN-960
 * @param {object|undefined} meta
 * @returns {string}
 */
export function languageLabel(meta) {
  const spoken = meta && 'language' in meta ? meta.language : '';
  return spoken === 'fr' ? t('language.fr') : spoken === 'en' ? t('language.en') : '';
}

