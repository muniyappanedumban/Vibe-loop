// Football and Cricket on two phones: the server's rules give exactly what the app shows, for every kick and every ball.
import { test } from 'node:test'; import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process'; import { fileURLToPath } from 'node:url';
import { kick } from '../src/lib/games16/football'; import { delivery, play } from '../src/lib/games16/cricket';
const py = (code: string) => JSON.parse(execFileSync('python3', ['-c', `import json\nfrom app.game_rules import football, cricket\n${code}`], { cwd: fileURLToPath(new URL('../../backend', import.meta.url)), encoding: 'utf8', maxBuffer: 1 << 26, env: { ...process.env, PYTHONDONTWRITEBYTECODE: '1' } }));
test('football: every zone and power', () => {
  const server = py('print(json.dumps([football.kick(c, r, p / 100) for c in range(3) for r in range(3) for p in range(101)]))'); let i = 0;
  for (const col of [0, 1, 2] as const) for (const row of [0, 1, 2] as const) for (let p = 0; p <= 100; p++) assert.deepEqual(server[i++], kick({ col, row }, p / 100));
});
test('cricket: every ball and timing', () => {
  const server = py('print(json.dumps([cricket.play(n, t) for n in range(24) for t in [None, *range(0, 1000, 3)]]))'); let i = 0;
  for (let n = 0; n < 24; n++) for (const t of [null, ...Array.from({ length: 334 }, (_, k) => k * 3)]) assert.deepEqual(server[i++], play(delivery(n), t), `ball ${n}, tap ${t}`);
});
