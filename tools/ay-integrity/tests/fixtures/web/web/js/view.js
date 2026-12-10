/*
 * version: 1
 * path: tools/ay-integrity/tests/fixtures/web/web/js/view.js
 * project: AyFondation/ay-integrity
 * requirements: XX-FUN-100
 * Description: fixture view — a branch never taken by the tests.
 */
export function label(data) {
  if (data.total > 100) {
    return "many";
  }
  return `${data.total} items`;
}
