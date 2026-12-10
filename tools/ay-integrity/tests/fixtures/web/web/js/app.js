/*
 * version: 1
 * path: tools/ay-integrity/tests/fixtures/web/web/js/app.js
 * project: AyFondation/ay-integrity
 * requirements: XX-FUN-100
 * Description: fixture page — loads the items (from `?from=<origin>` when given) and shows
 *              their count.
 */
import {label} from "./view.js";

async function load() {
  const from = new URLSearchParams(location.search).get("from") || "";
  const response = await fetch(`${from}/api/items`);
  const data = await response.json();
  document.getElementById("out").textContent = label(data);
}

function never() {
  return "never called";
}

load();
