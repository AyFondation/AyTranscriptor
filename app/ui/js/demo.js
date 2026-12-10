// version: 5
// path: app/ui/js/demo.js
// project: AyFondation/AyTranscriptor
// requirements: TR-FUN-160, TR-FUN-190, TR-FUN-210, TR-FUN-960
// Description: the example recording (a fictitious meeting with two deliberate mistakes), in
//   the language of the interface, and the processing steps shown while it is prepared. Split
//   from the validated prototype; the simulated durations go away with the real processing
//   (TR-FUN-220). The words and their times come from example-data.js, generated with the
//   sound of the example by `make example-audio` (TR-FUN-190).

import {PALETTE} from './logic.js';
import {language, t, textIn} from './i18n.js';
import {EXAMPLE} from './example-data.js';

/** @typedef {import('./logic.js').Transcript} Transcript */
/** @typedef {import('./logic.js').Word} Word */

/** Number of processing steps (TR-FUN-210.1). */
export const STEP_COUNT = 5;
/** Simulated duration of each step (milliseconds). */
export const STEP_MS = [700, 1800, 1400, 800, 600];

/**
 * Processing steps, in order, in the language of the interface (TR-FUN-210.1).
 * @requirements TR-FUN-210, TR-FUN-960
 * @returns {string[]}
 */
export function steps() {
  return Array.from({length: STEP_COUNT}, (_, i) => t(/** @type {import('./i18n.js').TextKey} */ (`step.${i + 1}`)));
}

/**
 * File name of the example, in the language of the interface.
 * @requirements TR-FUN-160, TR-FUN-960
 * @returns {string}
 */
export function exampleFile() {
  return t('example.file');
}

/**
 * The example's note: who is the same person, which passage is wrong — with the default names
 * of the language the example was made in.
 * @requirements TR-FUN-160, TR-FUN-960
 * @param {Transcript} example
 * @returns {string}
 */
export function exampleNote(example) {
  const lang = example.lang === 'en' ? 'en' : 'fr';
  return t('example.note', {a: textIn(lang, 'speaker.default', {n: 4}), b: textIn(lang, 'speaker.default', {n: 1})});
}

/**
 * URL of the sound of the example in a language: a file of the UI, not an API route.
 * @requirements TR-FUN-190
 * @param {string | undefined} lang
 * @returns {string}
 */
export function exampleSound(lang) {
  return `example/${lang === 'en' ? 'en' : 'fr'}.ogg`;
}

/**
 * The example transcript, in the language of the interface: words timed on the sound of the
 * example, four speakers `Voix 1`–`Voix 4` (`Voice 1`–`Voice 4`).
 * @requirements TR-FUN-160, TR-FUN-190, TR-FUN-960
 * @param {string} file
 * @returns {Transcript}
 */
export function buildExample(file) {
  const lang = language() === 'en' ? 'en' : 'fr';
  const {duration, words} = EXAMPLE[lang];
  const speakers = ['S0', 'S1', 'S2', 'S3'].map((s, i) => ({id: s, name: textIn(lang, 'speaker.default', {n: i + 1}), color: PALETTE[i]}));
  return {file, demo: true, lang, duration, speakers, words: words.map(w => ({...w}))};
}
