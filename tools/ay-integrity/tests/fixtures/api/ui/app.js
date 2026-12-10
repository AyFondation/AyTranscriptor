/*
 * version: 2
 * path: tools/ay-integrity/tests/fixtures/api/ui/app.js
 * project: AyFondation/ay-integrity
 * requirements: XX-FUN-100
 * Description: fixture UI entry — event handlers calling the client and the view across
 *              modules (named, aliased and namespace imports).
 */
import {createItem, list_items_api_items_get as listItems} from "./api.js";
import * as view from "./view.js";

async function refresh() {
  view.render(await listItems());
}

/** @requirements XX-FUN-110 */
export function start() {
  document.getElementById("add")?.addEventListener("click", async () => {
    await createItem({name: "pen"});
    await refresh();
  });
  window.onload = refresh;
}
