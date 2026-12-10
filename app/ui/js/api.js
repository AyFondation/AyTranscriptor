// version: 8
// path: app/ui/js/api.js
// project: AyFondation/AyTranscriptor
// requirements: TR-TEC-750, TR-FUN-270, TR-FUN-950, TR-FUN-150, TR-FUN-170, TR-FUN-220,
//   TR-FUN-240, TR-FUN-550, TR-FUN-610, TR-FUN-710, TR-FUN-810, TR-FUN-830, TR-FUN-180,
//   TR-FUN-960, TR-FUN-560, TR-FUN-190
// Description: the only module of the UI that talks to the server: one function per API
//   operation, named after its operationId, routes and types from the generated contracts.js.

import {ROUTES} from './contracts.js';

/** @typedef {import('./contracts.js').ModelList} ModelList */
/** @typedef {import('./contracts.js').About} About */
/** @typedef {import('./contracts.js').ClientSettings} ClientSettings */
/** @typedef {import('./contracts.js').Job} Job */
/** @typedef {import('./contracts.js').Transcript} Transcript */
/** @typedef {import('./contracts.js').Saved} Saved */
/** @typedef {import('./contracts.js').LanguageSetting} LanguageSetting */

/**
 * The server answered with an error status; `status` tells which (404, 409…), e.g. a model
 * that is no longer present.
 * @requirements TR-TEC-750, TR-FUN-270
 */
export class ApiError extends Error {
  /**
   * @requirements TR-TEC-750, TR-FUN-270
   * @param {number} status
   * @param {string} message
   */
  constructor(status, message) {
    super(message);
    this.status = status;
  }
}

/**
 * The shared helper: every request of the client goes through it.
 * @param {{method: string, path: string}} route
 * A FormData body is sent as is (multipart upload), any other body as JSON.
 * @param {{path?: Record<string, string>, query?: Record<string, string>, body?: unknown, as?: 'json'|'blob'|'none'}} [options]
 * @returns {Promise<unknown>}
 */
async function call(route, {path = {}, query = {}, body, as = 'json'} = {}) {
  const url = route.path.replace(/\{(\w+)\}/g, (_match, name) => encodeURIComponent(path[name] ?? ''));
  const search = new URLSearchParams(query).toString();
  let response;
  try {
    response = await fetch(search ? `${url}?${search}` : url, {
      method: route.method,
      headers: body === undefined || body instanceof FormData ? {} : {'Content-Type': 'application/json'},
      body: body === undefined || body instanceof FormData ? body : JSON.stringify(body),
    });
  } catch {
    throw new ApiError(0, `${route.method} ${url}: no answer`);
  }
  if (!response.ok) throw new ApiError(response.status, `${route.method} ${url}: ${response.status}`);
  if (as === 'blob') return response.blob();
  return as === 'none' ? null : response.json();
}

/**
 * The models of the catalogue, their availability and the current choice of each role.
 * @requirements TR-FUN-270
 * @returns {Promise<ModelList>}
 */
export async function listModels() {
  return /** @type {ModelList} */ (await call(ROUTES.listModels));
}

/**
 * Choose the speech model of the next recordings.
 * @requirements TR-FUN-270
 * @param {string} key
 * @returns {Promise<ModelList>}
 */
export async function chooseModel(key) {
  return /** @type {ModelList} */ (await call(ROUTES.chooseModel, {body: {key}}));
}

/**
 * What the application runs: itself, its libraries, system components and models.
 * @requirements TR-FUN-950
 * @returns {Promise<About>}
 */
export async function getAbout() {
  return /** @type {About} */ (await call(ROUTES.getAbout));
}

/**
 * URL of the CycloneDX file, for the download link.
 * @requirements TR-FUN-950
 * @returns {string}
 */
export function getSbom() {
  return '/api/about/sbom.json';
}

/**
 * What the UI must know of the server's settings: uncertainty threshold, upload limit.
 * @requirements TR-FUN-170
 * @returns {Promise<ClientSettings>}
 */
export async function getSettings() {
  return /** @type {ClientSettings} */ (await call(ROUTES.getSettings));
}

/**
 * Send a recording and create its job, with the language of the interface (voice names).
 * @requirements TR-FUN-150, TR-FUN-960
 * @param {File} file
 * @param {string} numSpeakers `?`, `2`, `3`, `4` or `5+`
 * @param {'fr'|'en'} uiLanguage
 * @returns {Promise<Job>}
 */
export async function createJob(file, numSpeakers, uiLanguage) {
  const form = new FormData();
  form.append('file', file, file.name);
  form.append('num_speakers', numSpeakers);
  form.append('ui_language', uiLanguage);
  return /** @type {Job} */ (await call(ROUTES.createJob, {body: form}));
}

/**
 * Every job, most recent first.
 * @requirements TR-FUN-810
 * @returns {Promise<Job[]>}
 */
export async function listJobs() {
  return /** @type {Job[]} */ (await call(ROUTES.listJobs));
}

/**
 * Delete a job and all its files (a running job is stopped first).
 * @requirements TR-FUN-830
 * @param {string} jobId
 * @returns {Promise<void>}
 */
export async function deleteJob(jobId) {
  await call(ROUTES.deleteJob, {path: {job_id: jobId}, as: 'none'});
}

/**
 * Stop a job that is waiting or running.
 * @requirements TR-FUN-240
 * @param {string} jobId
 * @returns {Promise<void>}
 */
export async function cancelJob(jobId) {
  await call(ROUTES.cancelJob, {path: {job_id: jobId}, as: 'none'});
}

/**
 * Live progress of a job (Server-Sent Events); the browser reconnects by itself.
 * @requirements TR-FUN-220
 * @param {string} jobId
 * @returns {EventSource}
 */
export function jobEvents(jobId) {
  return new EventSource(`/api/jobs/${encodeURIComponent(jobId)}/events`);
}

/**
 * The transcript as last saved.
 * @requirements TR-FUN-550, TR-FUN-810
 * @param {string} jobId
 * @returns {Promise<Transcript>}
 */
export async function getTranscript(jobId) {
  return /** @type {Transcript} */ (await call(ROUTES.getTranscript, {path: {job_id: jobId}}));
}

/**
 * Save the edited transcript; refused (409) if the server holds a newer revision.
 * @requirements TR-FUN-550
 * @param {string} jobId
 * @param {Transcript} transcript
 * @returns {Promise<Saved>}
 */
export async function saveTranscript(jobId, transcript) {
  return /** @type {Saved} */ (await call(ROUTES.saveTranscript, {path: {job_id: jobId}, body: transcript}));
}

/**
 * URL of the recording, for the player.
 * @requirements TR-FUN-610
 * @param {string} jobId
 * @returns {string}
 */
export function getAudio(jobId) {
  return `/api/jobs/${encodeURIComponent(jobId)}/audio`;
}

/**
 * A file of the transcript made by the server, in one of the export formats, its fixed words
 * in the language of the interface; in JSON, with the original transcript if asked.
 * @requirements TR-FUN-710, TR-FUN-960, TR-FUN-560
 * @param {string} jobId
 * @param {string} fmt `docx`, `txt`, `srt`, `vtt` or `json`
 * @param {'fr'|'en'} lang
 * @param {boolean} [original]
 * @returns {Promise<Blob>}
 */
export async function exportTranscript(jobId, fmt, lang, original = false) {
  return /** @type {Blob} */ (await call(ROUTES.exportTranscript, {path: {job_id: jobId}, query: {fmt, lang, original: String(original)}, as: 'blob'}));
}

/**
 * The language of the next recordings: `auto` (found by the server), `fr` or `en`.
 * @requirements TR-FUN-180
 * @returns {Promise<LanguageSetting>}
 */
export async function getLanguage() {
  return /** @type {LanguageSetting} */ (await call(ROUTES.getLanguage));
}

/**
 * Force the language of the next recordings, or let the server find it.
 * @requirements TR-FUN-180
 * @param {'auto'|'fr'|'en'} language
 * @returns {Promise<LanguageSetting>}
 */
export async function chooseLanguage(language) {
  return /** @type {LanguageSetting} */ (await call(ROUTES.chooseLanguage, {body: {language}}));
}

