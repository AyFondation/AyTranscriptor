/*
 * version: 2
 * path: tools/ay-integrity/tests/fixtures/api/ui/view.js
 * project: AyFondation/ay-integrity
 * requirements: XX-FUN-100
 * Description: fixture view — renders the item list.
 */

/**
 * @requirements XX-FUN-100
 * @param {import("./contracts.js").ItemList} list
 */
export function render(list) {
  const total = document.getElementById("total");
  if (total) total.textContent = String(list.total);
}
