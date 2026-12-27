import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync, statSync } from 'node:fs';
import { join, relative } from 'node:path';
import ts from 'typescript';

// A list that could not be read is not an empty list (vibeloop7, 26 Dec). Two faults came from mixing them up:
// 1. words like "You have answered everyone" or "No views yet" after an error or before the answer;
// 2. forms that send the whole list on Save (trusted contacts, share groups, colours, chapters, a private note, a cart): after an error they stood empty, and one tap saved over the real one.
const root = join(import.meta.dirname, '..');
const files = (d: string): string[] => readdirSync(d).flatMap(n => { const p = join(d, n); return statSync(p).isDirectory() ? files(p) : p.endsWith('.tsx') ? [p] : []; });
const src = (f: string) => readFileSync(join(root, 'src', f), 'utf8');

/** `.catch(() => setX([]))`, and further down in the same component words shown because X is empty. */
function falseEmpty(s: string): string[] {
  const out: string[] = [];
  for (const m of s.matchAll(/\.catch\(\s*\(?\w*(?:: any)?\)?\s*=>\s*(?:\{\s*)?(set\w+)\((\[\]|\{ ?\w+: ?\[\][^)]*\})\)/g)) {
    if (/message/.test(m[2])) continue;                                                     // the reason is kept with it and shown
    const x = s.match(new RegExp(`\\[(\\w+), ${m[1]}\\]`))?.[1]; if (!x) continue;
    const rest = s.slice(m.index).split(/\n(?:export )?(?:default )?function /)[0];
    if (new RegExp(`(?:!${x}\\??(?:\\.\\w+)?\\??\\.length|\\b${x}\\??(?:\\.\\w+)?\\??\\.length === 0)(?: && [^?]{1,40})? \\? <(?:Text|Empty|EmptyNote|LoadState|CNotReady)\\b`).test(rest)) out.push(`${s.slice(0, m.index).split('\n').length} ${x}`);
  }
  return out;
}

/** The same fault written in other ways: a read whose failure is dropped without a word (`.catch(() => {})`, `null`, `setX([])`), and the same component then says something because X is empty or missing. */
const SAYS = '<(?:Text|Empty|EmptyNote|LoadState|CNotReady|Nothing|Note)\\b';
function silentFalse(s: string): string[] {
  const out: string[] = [], at = [...s.matchAll(/^(?:export )?(?:default )?(?:function \w+|const \w+ = (?:memo\()?\()/gm)].map(m => m.index); at.push(s.length);
  for (let i = 0; i + 1 < at.length; i++) {
    const c = s.slice(at[i], at[i + 1]);
    for (const [, x, set, first] of c.matchAll(/\[(\w+), (set\w+)\] = useState(?:<[^=;]*?>)?\((\[\]|null)\)/g)) {
      const step = '(?:(?!\\.then\\()(?:[^\\n]|\\n\\s*(?=\\.)))';                                 // one chain: a new line only goes on with .catch or .finally
      for (const m of c.matchAll(new RegExp(`\\.then\\(${step}{0,400}?\\b${set}\\b${step}{0,300}?\\.catch\\(\\s*\\(?\\w*(?:: any)?\\)?\\s*=>\\s*(\\{\\s*\\}|null|undefined|${set}\\((?:\\[\\]|null)\\))\\s*\\)`, 'g'))) {
        const list = m[1].includes('[]') || (!m[1].includes('(') && first === '[]');
        const bad = list ? [`(?:!${x}\\??\\.length|\\b${x}\\??\\.length === 0)(?: && [^?]{1,60})? (?:\\?|&&) \\(?${SAYS}`, `\\b${x}\\??\\.length \\? (?:[^\\n]|\\n(?=\\s*:)){0,900}? : ${SAYS}`, `items=\\{[^}]*\\b${x}\\b[^}]*\\}[^>]{0,80} empty=`]
          : [`!${x}(?: && [^?]{1,40})? \\? ${SAYS}(?! loading)`, `!${x}\\?\\.length(?: && [^?]{1,60})? \\? ${SAYS}`];
        if (bad.some(b => new RegExp(b).test(c))) out.push(`${s.slice(0, at[i] + m.index).split('\n').length} ${x}`);
      }
    }
  }
  return out;
}

/** Friends, chats, Moods and local groups come together with the chat store: a page sees an empty list, not why it is empty. Words for "nothing" about them stand in <PartEnd part=... none=...>, which knows "being read" and "could not be read". */
function chatEmpty(s: string): string[] {
  const out: string[] = []; const parts = ['friends', 'convs', 'statuses', 'towns'].filter(p => new RegExp(`useChat\\(s => s\\.${p}\\)|useChatParts\\([^)]*'${p}'`).test(s)); if (!parts.length) return out;
  const from = `(?:st\\.)?(?:${parts.join('|')})`, names = [from, ...[...s.matchAll(new RegExp(`\\b(\\w+) = (?:\\[\\.\\.\\.)?${from}\\b\\]?[^;\\n]{0,20}\\.(?:filter|slice)\\(`, 'g'))].map(m => `\\b${m[1]}`)];
  const words = '<(?:Text|CCard|CEmpty|LoadState empty|Empty|EmptyNote|CNotReady)\\b';
  for (const n of names) for (const m of s.matchAll(new RegExp(`(?:!${n}\\.length(?: && [^?\\n]{1,80})? \\? \\(?${words}|${n}\\.length \\? (?:[^\\n]|\\n(?=\\s*:)){0,900}? : ${words})`, 'g')))
    if (!/\.error\b|\bgot\b|<PartEnd|setQ|q\.trim|no_match/.test(s.slice(m.index, m.index + m[0].length + 60))) out.push(`${s.slice(0, m.index).split('\n').length} ${m[0].slice(0, 40)}`);
  return out;
}
/** `{err ? <LoadError … /> : d ? … : null}` with d null at first: nothing at all stands there while the page is being read. */
function blankWait(file: string, s: string): string[] {
  if (!/\? \(?<(?:LoadError|LoadState|LoadFail|Wait)\b[^\n]*?\/> : \(?!?\w+[^?\n]{0,60}\?/.test(s)) return [];
  const out: string[] = [], sf = ts.createSourceFile(file, s, ts.ScriptTarget.Latest, true, ts.ScriptKind.TSX), un = (n: ts.Expression): ts.Expression => (ts.isParenthesizedExpression(n) ? un(n.expression) : n);
  const late = new Set([...s.matchAll(/\[(\w+), [^\]]*\] = useState(?:<[^=;]*?>)?\(null\)/g)].map(m => m[1]));
  const visit = (n: ts.Node): void => {
    if (ts.isConditionalExpression(n)) {
      let x = un(n.whenFalse);
      if (/^<(?:LoadError|LoadState|LoadFail|Wait)\b/.test(un(n.whenTrue).getText(sf)) && ts.isConditionalExpression(x) && late.has(un(x.condition).getText(sf).replace(/^!/, '').split(/[.?&| ]/)[0])) {
        while (ts.isConditionalExpression(x)) x = un(x.whenFalse);
        if (x.kind === ts.SyntaxKind.NullKeyword && !/loading|<Wait|<LoadState|ActivityIndicator|Skeleton/i.test(n.getText(sf))) out.push(`${sf.getLineAndCharacterOfPosition(n.getStart(sf)).line + 1} ${un(n.condition).getText(sf)}`);
      }
    }
    ts.forEachChild(n, visit); };
  visit(sf); return out;
}

test('no page says "nothing here" about a list it could not read', () => {
  const bad = files(join(root, 'src')).flatMap(f => { const s = readFileSync(f, 'utf8'); return [...falseEmpty(s), ...silentFalse(s)].map(x => `${relative(root, f)}:${x}`); });
  assert.deepEqual(bad, [], 'keep the list null, keep the error, and show LoadState with onRetry');
});
test('no page is white while it waits: its name, a way back and the turning sign stand there at once', () => {
  const bad = files(join(root, 'src')).flatMap(f => [...readFileSync(f, 'utf8').matchAll(/(?:=== null|=== undefined|![\w.]+)\) return <(C?Screen)[^>]*>(?:\{null\})?<\/\1>;/g)].map(m => `${relative(root, f)} ${m[0].slice(0, 60)}`));
  assert.deepEqual(bad, [], 'show <Header> and <LoadState loading />');
});
test('the check sees the fault, and lets a hidden section and a kept reason pass', () => {
  const page = (c: string, v: string) => `export function A() {\n const [rows, setRows] = useState<any[] | null>(null);\n call('GET', '/x').then(setRows).catch(${c});\n return <View>${v}</View>;\n}`;
  assert.equal(falseEmpty(page('() => setRows([])', '{rows && !rows.length ? <Text>None yet.</Text> : null}')).length, 1);
  assert.equal(falseEmpty(page('() => setRows([])', '{rows?.length ? <Section title="X" /> : null}')).length, 0);
  assert.equal(falseEmpty(page('(e: any) => setRows({ items: [], why: e.message })', '{rows && !rows.items.length ? <Text>None</Text> : null}')).length, 0);
});
test('the wider check sees the fault in each way of writing it, and lets a kept error and a second read pass', () => {
  const page = (first: string, c: string, v: string) => `export function A() {\n  const [rows, setRows] = useState<any[] | null>(${first}); const [no, setNo] = useState('');\n  useEffect(() => { call('GET', '/x').then(r => { setRows(r.items); })\n    .catch(${c}); }, []);\n  return <View>${v}</View>;\n}`;
  assert.equal(silentFalse(page('[]', '() => {}', '{!rows.length ? <Text>None yet.</Text> : null}')).length, 1);
  assert.equal(silentFalse(page('null', '() => setRows([])', '<Drops items={rows} empty="Nothing here yet." />')).length, 1);
  assert.equal(silentFalse(page('[]', '() => null', '{rows.length ? rows.map(r => <Row key={r.id} title={r.name} />) : <Text>None yet.</Text>}')).length, 1);
  assert.equal(silentFalse(page('null', '() => setRows(null)', '{!rows ? <Text>Not open here.</Text> : null}')).length, 1);
  assert.equal(silentFalse(page('null', 'e => setNo(e.message)', '{no ? <LoadError msg={no} /> : rows && !rows.length ? <Text>None yet.</Text> : null}')).length, 0);
  assert.equal(silentFalse(page('null', '() => {}', '{!rows ? <LoadState loading /> : null}')).length, 0);
});
test('the parts of the chat store: nothing is called empty before it was read, or when it could not be read', () => {
  const all = files(join(root, 'src')).map(f => [relative(join(root, 'src'), f), readFileSync(f, 'utf8')] as const);
  assert.deepEqual(all.flatMap(([f, s]) => chatEmpty(s).map(x => `${f}:${x}`)), [], 'put the words in <PartEnd part="friends" none={…} />');
  const one = (v: string) => `function A() { const friends = useChat(s => s.friends); const list = friends.filter(f => f.close); return <>${v}</>; }`;
  assert.equal(chatEmpty(one('{!friends.length ? <Text>No friends yet.</Text> : null}')).length, 1); assert.equal(chatEmpty(one('{list.length ? list.map(row)\n  : <Text>None.</Text>}')).length, 1);
  assert.equal(chatEmpty(one('{!list.length ? <PartEnd part="friends" none={<Text>None.</Text>} /> : null}')).length, 0);
  const store = src('chat/useChat.ts'), end = src('chat/PartEnd.tsx');
  assert.match(store, /parts: \{ friends: part\(0\), convs: part\(1\), statuses: part\(2\), towns: part\(3\), profile: part\(4\) \}/); assert.match(end, /wait \|\| no \? <LoadState loading=\{wait\} err=\{no\} onRetry=\{again\} \/>/);
});
test('nothing of the person is overwritten by a form that opened without their profile; a backup needs the whole list', () => {
  const me = src('chat/screens/Me.tsx'), set = src('chat/screens/HushSettings.tsx');
  assert.equal(me.split('{!p ? <PartEnd part="profile" /> : <CCard>').length - 1, 3, 'bios, privacy and focus');
  assert.match(set, /if \(!p\) return <CScreen>.*<PartEnd part="profile" own=\{loadProfile\} \/><\/CScreen>;/);
  for (const f of ['chat/screens/ChatBackup.tsx', 'chat/screens/MoveChats.tsx']) { assert.match(src(f), /usePart\('convs'\), ready = read\.got/, f); assert.doesNotMatch(src(f), /useChat\(s => s\.ready\)/, f); }
});
test('a page that is being read says so', () => {
  assert.deepEqual(files(join(root, 'src')).flatMap(f => blankWait(f, readFileSync(f, 'utf8')).map(x => `${relative(root, f)}:${x}`)), [], 'end it with : <LoadState loading />');
  const page = (end: string) => `function A() { const [d, setD] = useState<any>(null); const [err, setErr] = useState(''); return <>{err ? <LoadError msg={err} /> : d ? <Text>{d.name}</Text> : ${end}}</>; }`;
  assert.equal(blankWait('a.tsx', page('null')).length, 1); assert.equal(blankWait('a.tsx', page('<LoadState loading />')).length, 0);
});
test('"nothing of yours yet" is said only after an answer: 404 means none, anything else could not be read', () => {
  // both forms stood ready to be saved over the real business (its legal name, address and GSTIN) after one failed read
  const setup = src('screens/BusinessSetup.tsx'), org = src('screens/pro/Pro.tsx');
  assert.match(setup, /e\?\.status === 404\) setHas\(false\); else setNo\(/); assert.match(setup, /if \(has === null\) return <Screen>.*<LoadState loading=\{!no\} err=\{no\} onRetry=/);
  assert.match(org, /e\?\.status === 404\) setStep\(0\); else setNo\(/); assert.match(org, /if \(step === null\) return <Screen>.*<LoadState loading=\{!no\} err=\{no\} onRetry=\{read\}/);
});
test('what many pages ask has one reader, and it keeps the reason', () => {
  const all = files(join(root, 'src')).map(f => [relative(join(root, 'src'), f), readFileSync(f, 'utf8')] as const);
  const makers = all.filter(([, s]) => /\buseMaker\(\)/.test(s)).map(([f]) => f).sort(); assert.deepEqual(makers, ['screens/DesignMaker.tsx', 'screens/MakerLink.tsx', 'screens/StoryMaker.tsx']);
  for (const f of makers) assert.match(src(f), /noSt\) return <Screen>.*<LoadState loading=\{!noSt\} err=\{noSt\} onRetry=\{readSt\}/, f);
  assert.deepEqual(all.filter(([f, s]) => /'GET', '\/maker'/.test(s) && f !== 'screens/AdPictures.tsx').map(([f]) => f), [], 'lib/useMaker reads it (AdPictures keeps its own error)');
  assert.deepEqual(all.filter(([, s]) => /\buseTravelOn\(/.test(s) && /^ {2}if \(!(?:on|open)\) return <Screen>/m.test(s)).map(([f]) => f), [], 'a closed travel page is drawn by components/TravelOff, which also knows "being read" and "could not be read"');
  for (const [f, part] of [['screens/Loops.tsx', '!loops.length'], ['screens/System.tsx', 'st.notices.length'], ['screens/Payouts.tsx', 'if (!l) return']]) { assert.ok(src(f).includes('<SyncEmpty '), f); assert.ok(src(f).includes(part), `${f}: ${part}`); }
});
test('every read of the pages with one shared loader keeps its error, except parts that only add something', () => {
  // [x, , again] or [x] drops the error: the page then waits for ever, or hides the part without a word
  const EXTRA = ['src/screens/Personal.tsx: w', 'src/screens/extras/B2.tsx: r', 'src/screens/extras/B3.tsx: areas', 'src/screens/extras/B8.tsx: convs'];
  const found = files(join(root, 'src')).flatMap(f => [...readFileSync(f, 'utf8').matchAll(/const \[(\w+)(?:, , \w+)?\] = useLoad\b/g)].map(m => `${relative(root, f)}: ${m[1]}`));
  assert.deepEqual(found.sort(), EXTRA.sort());
});
test('a form that saves a whole list opens only when the list was read', () => {
  const [trusted, groups, colours, chapters, note, points, cart] = ['screens/TrustedContacts.tsx', 'components/ChosenPicker.tsx', 'components/HubParts.tsx', 'components/PostChapters.tsx', 'screens/GlowCreator.tsx', 'chat/NextParts.tsx', 'chat/screens/BizChatTools.tsx'].map(src);
  assert.match(trusted, /\[mine, setMine\] = useState<string\[\] \| null>\(null\)/); assert.match(trusted, /\{mine && friends && \[\.\.\.friends, \.\.\.was\.filter\([^\n]*\]\.map\(/);
  assert.match(groups, /\[groups, setGroups\] = useState<Group\[\] \| null>\(null\)/); assert.match(groups, /\{groupsOn && groups && value\.people\.length \?/);
  assert.match(colours, /if \(on && !vs && bad\) return <LoadState/); assert.match(colours, /if \(!on \|\| !vs \|\| /);
  assert.match(chapters, /mine && !xs && bad\) return <LoadState/); assert.doesNotMatch(chapters, /setXs\(\[\]\)/);
  assert.match(note, /\{!on \? <Off \/> : !d \? <LoadState/);
  assert.match(points, /: caller && pts /);
  assert.match(cart, /const have = cart \?\? await call<Cart>\('GET', `\$\{base\}\/cart`\)/);
});
test("a colour keeps its own price, stock and file when another colour is added", () => {
  const save = src('components/HubParts.tsx').match(/const save = \(next[^\n]+/)![0];
  for (const k of ['price', 'stock', 'fileUrl', 'previewUrl']) assert.match(save, new RegExp(`${k}: v\\.${k} \\?\\? null`));
});
