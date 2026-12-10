/*
 * version: 2
 * path: tools/ay-integrity/tests/fixtures/api/ui/api.js
 * project: AyFondation/ay-integrity
 * requirements: XX-FUN-100
 * Description: fixture API client — one exported function per operationId; the route form
 *              (`call(ROUTES.<id>, {path, query, body})`) and a literal `fetch` URL.
 */
import {ROUTES} from "./contracts.js";

/**
 * @param {{method: string, path: string}} route
 * @param {{path?: Object<string, string>, query?: Object<string, string>, body?: unknown}} [options]
 */
async function call(route, {path = {}, query = {}, body} = {}) {
  const url = route.path.replace(/\{(\w+)\}/g, (_match, name) => encodeURIComponent(path[name]));
  const search = new URLSearchParams(query).toString();
  const response = await fetch(search ? `${url}?${search}` : url, {
    method: route.method,
    headers: body === undefined ? {} : {"Content-Type": "application/json"},
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  return response.json();
}

/** @requirements XX-FUN-100 */
export function list_items_api_items_get() {
  return call(ROUTES.list_items_api_items_get);
}

/**
 * @requirements XX-FUN-110
 * @param {import("./contracts.js").Item} item
 */
export function createItem(item) {
  return call(ROUTES.createItem, {body: item});
}

/**
 * @requirements XX-FUN-100
 * @param {string} itemId
 * @param {boolean} [verbose]
 */
export async function get_item_api_items__item_id__get(itemId, verbose = false) {
  const response = await fetch(`/api/items/${encodeURIComponent(itemId)}?verbose=${verbose}`);
  return response.json();
}
