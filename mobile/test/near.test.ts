import test from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { Circle, pack, PART, plain, read, unpack } from '../src/engines/nearRules.ts';
const FP = Array.from({ length: 32 }, (_, i) => (i + 160).toString(16).toUpperCase()).join(':');
const sdp = (more: string[]) => ['v=0', 'm=application 9 UDP/DTLS/SCTP webrtc-datachannel', ...more, 'a=ice-ufrag:ab+/', 'a=ice-pwd:abcdefghijklmnopqrstuv12', `a=fingerprint:sha-256 ${FP}`, 'a=mid:0'].join('\r\n');
const c = (h: string, p = 5000, typ = 'host', tr = 'udp') => `a=candidate:1 1 ${tr} 2122260223 ${h} ${p} typ ${typ}`;
test('the code holds only addresses of a Wi-Fi or hotspot, and is short enough for a QR code', () => {
  const k = pack('o', sdp([c('192.168.43.7'), c('49.205.1.2'), c('10.0.0.4', 9, 'host', 'tcp'), c('172.20.10.2', 6000), c('172.40.1.1'), c('192.168.43.7', 7, 'srflx')]))!; assert.match(k, /_192\.168\.43\.7:5000,172\.20\.10\.2:6000$/); assert.ok(k.length < 260);
  assert.equal(pack('o', sdp([c('49.205.1.2')])), null); assert.equal(pack('o', sdp([])), null); const r = unpack(k)!; assert.equal(r.way, 'o'); assert.match(r.sdp, /a=setup:actpass/); assert.ok(r.sdp.includes(FP)); assert.equal(pack('o', r.sdp), k); assert.match(unpack(k.replace('_o_', '_a_'))!.sdp, /a=setup:active/);
});
test('a changed or foreign code is refused', () => {
  const k = pack('o', sdp([c('192.168.1.7')]))!; for (const bad of ['', 'https://loopvib.com/qr/abc', k.replace('192.168.1.7', '8.8.8.8'), k.replace('192.168.1.7', '192.168.1.777'), k.replace('192.168.1.7', '192.168.1.7.5'), k.replace(':5000', ':99999'), k.replace('ab+/', 'ab\r\na=x'), k.replace('_o_', '_x_'), k + '_z', k.replace('LVN1', 'LVN2'), k + ',192.168.1.1:1'.repeat(5)]) assert.equal(unpack(bad), null, bad);
});
/** n phones in a row, each joined with the next one only. */
function row(n: number, hops = 3, kb = 300) { const all = Array.from({ length: n }, (_, i) => new Circle(`P${i}`, () => ({ hops, kb }), () => {}, () => 1000)); const tie = (a: number, b: number) => { all[a]!.join(`${b}`, r => all[b]!.hear(`${a}`, r)); all[b]!.join(`${a}`, r => all[a]!.hear(`${b}`, r)); all[a]!.links.get(`${b}`)!.send(JSON.stringify({ t: 'n', n: `P${a}` })); }; for (let i = 0; i + 1 < n; i++) tie(i, i + 1); return { all, tie }; }
test('a message hops on as often as allowed and comes once, also in a ring', () => {
  const { all, tie } = row(6); all[0]!.write('hello'); assert.deepEqual(all.map(p => p.said.length), [1, 1, 1, 1, 0, 0]); assert.deepEqual(all.slice(1, 4).map(p => p.said[0]!.hops), [0, 1, 2]); assert.equal(all[3]!.said[0]!.name, 'P0');
  tie(0, 3); all[1]!.write('ring'); assert.deepEqual(all.slice(0, 4).map(p => p.said.filter(s => s.text === 'ring').length), [1, 1, 1, 1]); assert.equal(all[1]!.links.get('0')!.name, 'P0'); all[0]!.leave('1'); assert.equal(all[0]!.links.size, 1); assert.equal(row(1).all[0]!.write('nobody'), false);
  const one = row(3, 1).all; one[0]!.write('x'); assert.equal(one[2]!.said.length, 0);
});
test('a picture comes in parts and whole; one that is too big goes nowhere', () => {
  const { all } = row(3), pic = '/9j/' + 'A'.repeat(PART * 3); assert.equal(all[0]!.show(pic), true); assert.equal(all[2]!.said[0]!.pic, pic); const s = row(2, 3, 10).all; assert.equal(s[0]!.show(pic), false);
  const big = row(2, 3, 10).all; for (let k = 0; k < 4; k++) big[1]!.hear('0', JSON.stringify({ t: 'p', i: 'abcdefgh', h: 0, s: 0, n: 'x', k, of: 4, d: 'AAAA' })); assert.equal(big[1]!.said.length, 0);
});
test('what another phone sends is never trusted', () => {
  for (const bad of [null, 5, '{', '[]', '{"t":"m"}', JSON.stringify({ t: 'm', i: 'abcdefgh', h: 99, s: 0, n: 'a', x: 'b' }), JSON.stringify({ t: 'm', i: '<b>', h: 1, s: 0, n: 'a', x: 'b' }), JSON.stringify({ t: 'p', i: 'abcdefgh', h: 1, s: 0, n: 'a', k: 5, of: 5, d: 'A' }), JSON.stringify({ t: 'p', i: 'abcdefgh', h: 1, s: 0, n: 'a', k: 0, of: 1, d: '"><script>' }), 'x'.repeat(50_000)]) assert.equal(read(bad), null);
  assert.equal(plain('Pri\u202eya\u0000', 40), 'Priya'); const { all } = row(3); for (let i = 0; i < 900; i++) all[1]!.hear('0', JSON.stringify({ t: 'm', i: `flood${String(i).padStart(4, '0')}`, h: 2, s: 0, n: 'x', x: 'y' })); assert.ok(all[2]!.said.length <= 300); all[1]!.hear('9', JSON.stringify({ t: 'm', i: 'strangers', h: 2, s: 0, n: 'x', x: 'who' })); assert.ok(!all[1]!.said.some(s => s.text === 'who'));
});
test('the page: named in every place, and no server has a part in it', () => {
  const file = (f: string) => readFileSync(new URL(`../${f}`, import.meta.url), 'utf8'), all = ['src/engines/Near.tsx', 'src/engines/nearLink.ts', 'src/engines/nearRules.ts'].map(file);
  for (const s of all) assert.doesNotMatch(s, /fetch\(|call\(|stun:|turn:|WebSocket/); assert.match(all[1]!, /iceServers: \[\]/); assert.match(all[0]!, /useState\(s\.mine\)/);      // a picture of another phone waits for a tap
  assert.match(file('App.tsx'), /NearChat: needs\('nearbyMesh', NearChat\)/); assert.match(file('src/lib/meGate.ts'), /\['NearChat', 'nearbyMesh'\]/); assert.match(file('src/screens/MeSections.tsx'), /route: 'NearChat'[^\n]*needs: 'nearbyMesh'/); assert.match(file('app.json'), /NSLocalNetworkUsageDescription/);
});
