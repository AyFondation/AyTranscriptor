// version: 1
// path: tools/ay-integrity/tests/fixtures/basic/src/ui/app.js
// project: AyFondation/ay-integrity
// requirements: XX-FUN-110

/**
 * Answer the user.
 * @requirements XX-FUN-110
 */
export function answer() {
  return helper("a/b");
}

function helper(text) {
  return text.length;
}
