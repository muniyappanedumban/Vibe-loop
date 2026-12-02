// Tests that read screen source (regex checks) see the English text, whether or not scripts/extract-strings.mjs has moved it into
// $t(key, "English") calls for translation. Turns {$t("k", "X")} back into "X" (props) / X (JSX text) and drops the $t import.
export function untr(src: string): string {
  return src
    .replace(/^import \{ t as \$t \} from '[^']+';\n/m, '')
    .replace(/=\{\$t\("[^"]*", ("(?:[^"\\]|\\.)*")\)\}/g, '=$1')
    .replace(/\{\$t\("[^"]*", ("(?:[^"\\]|\\.)*")\)\}/g, (_m, s) => JSON.parse(s));
}
