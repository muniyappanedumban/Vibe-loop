"""The football match of a competition, played by the server. The two phones send only the stick and the buttons (game_play.tick); where everybody
is, who wins the ball and what is a goal is worked out here, so a changed app can't move faster, skip a tackle or claim a goal. The rules and numbers
are those of the app's games16/footballMatch.ts. What it can't tell is whether a person or a script holds the stick: never for a prize of value.
Seat 0 plays players 0-4 and attacks y = 0; seat 1 plays 5-9 and attacks y = L. Players 0 and 5 are the goalkeepers.
The match moves on whenever a phone speaks, by the time that has passed. Nobody there: it waits. One phone gone: the match goes on without its stick."""
import json
import random
from math import exp, hypot
from . import Illegal

RNG = random.SystemRandom()
L, GOAL, HALF, EXTRA, LAST, TOUCH, SAVE = 1.5, (0.37, 0.63), 90.0, 45.0, 120.0, 0.036, 0.05
RUN, DRIBBLE, KEEPER, PASS, SHOT, BOX, REACT, SAFE = 0.3, 0.25, 0.42, 0.95, 1.25, 0.3, 0.18, 0.5
FORMS = {"1-2-1": ((.5, .26), (.2, .5), (.8, .5), (.5, .74)), "2-2": ((.3, .28), (.7, .28), (.3, .68), (.7, .68)),
         "3-1": ((.18, .32), (.5, .25), (.82, .32), (.5, .7)), "1-1-2": ((.5, .24), (.5, .48), (.25, .74), (.75, .74))}
FORM, PLAN = tuple(FORMS), (0.0, 0.1, -0.12)                    # the order the app sends them in; balanced, press high, stay back
DT, GAP, HERE, SAVE_MS = 1 / 30, 1500, 10_000, 5000                            # seconds in a step; the most a silence moves the match on, ms; "both are here", ms


def clamp(v, a, b): return a if v < a else b if v > b else v
def far(a, b): return hypot(a[0] - b[0], a[1] - b[1])
def team(i): return i // 5
def outs(t): return range(t * 5 + 1, t * 5 + 5)


class Match:
    """One match in memory. `d` is what is stored: plain numbers and lists."""
    def __init__(self, d): self.__dict__.update(d)
    def dump(self): return json.loads(json.dumps({k: _r(v) for k, v in self.__dict__.items()}))

    # ---- where people belong
    def home(self, i):
        t = team(i); x, d = FORMS[FORM[self.form[t]]][i % 5 - 1]; return [x, L * (1 - d)] if t == 0 else [1 - x, L * d]

    def kickoff(self, t):
        pl = []
        for i in range(10):
            s = team(i)
            if i % 5 == 0: pl.append([0.5, L - 0.05 if s == 0 else 0.05]); continue
            x, y = self.home(i); pl.append([x, max(y, L / 2 + 0.06 + (L - y) * 0.06) if s == 0 else min(y, L / 2 - 0.06 - y * 0.06)])
        k = t * 5 + 4; pl[k] = [0.5, L / 2 + (0.02 if t == 0 else -0.02)]
        self.pl, self.run, self.ball, self.v = pl, [[0, 0] for _ in range(10)], list(pl[k]), [0, 0]
        self.has = self.last = k; self.to = None; self.me = [4, 9]; self.freeze = self.t + 1.2; self.held = self.t; self.press = 0; self.down = [0] * 10; self.air = 0

    def spot(self, i):
        t = team(i); x, y = self.home(i); up = -1 if t == 0 else 1; ours = team(self.last if self.has is None else self.has) == t
        return [clamp(x + (self.ball[0] - 0.5) * (0.12 if ours else 0.4), 0.06, 0.94),
                clamp(y + (self.ball[1] - L / 2) * 0.45 + up * ((0.12 if ours else -0.06) + PLAN[self.plan[t]]), 0.12, L - 0.12)]

    def near(self, ids, p): return min(ids, key=lambda i: far(self.pl[i], p))
    def up(self, i): return self.down[i] <= self.t

    def lane(self, a, b, t):
        """How close the nearest opponent is to the line from a to b."""
        dx, dy = b[0] - a[0], b[1] - a[1]; n = dx * dx + dy * dy or 1e-9; best = 9
        for i in range((1 - t) * 5, (1 - t) * 5 + 5):
            q = clamp(((self.pl[i][0] - a[0]) * dx + (self.pl[i][1] - a[1]) * dy) / n, 0.05, 1); best = min(best, far(self.pl[i], (a[0] + q * dx, a[1] + q * dy)))
        return best

    # ---- moving
    def steer(self, i, dx, dy, v):
        if not self.up(i): self.run[i] = [0, 0]; return
        p = self.pl[i]; self.run[i] = [dx * v, dy * v]; self.pl[i] = [clamp(p[0] + dx * v * DT, 0.02, 0.98), clamp(p[1] + dy * v * DT, 0.03, L - 0.03)]

    def go(self, i, to, v):
        d = far(self.pl[i], to)
        if not self.up(i) or d < 0.006: self.run[i] = [0, 0]; return
        self.steer(i, (to[0] - self.pl[i][0]) / d, (to[1] - self.pl[i][1]) / d, min(v, d / DT))

    def keep(self, i):
        t = team(i); y = self.pl[i][1]; loose = self.has is None; coming = loose and (self.v[1] > 0.3 if t == 0 else self.v[1] < -0.3)
        if loose and not coming and abs(self.ball[1] - y) < BOX * 0.7 and hypot(*self.v) < 0.5: return self.go(i, self.ball, KEEPER)
        if coming:
            if self.t - self.held < REACT: self.run[i] = [0, 0]; return
            q = (y - self.ball[1]) / self.v[1]; return self.go(i, [clamp(self.ball[0] + self.v[0] * q if q > 0 else 0.5, GOAL[0] - 0.02, GOAL[1] + 0.02), y], KEEPER)
        gy = L if t == 0 else 0; d = hypot(self.ball[0] - 0.5, self.ball[1] - gy) or 1; o = clamp(0.16 - d * 0.12, 0.05, 0.12)
        self.go(i, [0.5 + (self.ball[0] - 0.5) / d * o * 1.4, gy + (self.ball[1] - gy) / d * o + (-0.02 if t == 0 else 0.02)], KEEPER)

    def mates(self, t):
        loose = self.has is None; theirs = not loose and team(self.has) != t; ids = [i for i in outs(t) if i != self.has and i != self.me[t]]
        want = [self.ball[0] + self.v[0] * 0.35, self.ball[1] + self.v[1] * 0.35] if loose else self.ball; chase = set()
        if loose and self.to in ids: chase.add(self.to)
        elif loose or theirs:
            free = [i for i in ids if self.up(i)]
            if free: chase.add(self.near(free, want))
        if theirs and self.plan[t] == 1:
            more = [i for i in ids if i not in chase]
            if more: chase.add(self.near(more, want))
        for i in ids: self.go(i, want if i in chase else self.spot(i), RUN if i in chase else RUN * 0.85)

    # ---- the ball
    def take(self, i):
        before = team(self.last); t = team(i); self.has = self.last = i; self.to = None; self.v = [0, 0]; self.held = self.t; self.press = 0; self.ball = list(self.pl[i]); self.me[t] = i
        if before == 1 - t or self.me[1 - t] % 5 == 0: self.me[1 - t] = self.near(outs(1 - t), self.ball)

    def kick(self, p, speed, to):
        d = far(self.ball, p) or 1e-6; by = self.has; self.v = [(p[0] - self.ball[0]) / d * speed, (p[1] - self.ball[1]) / d * speed]
        self.down[by] = max(self.down[by], self.t + 0.3); self.air = self.t + (min(0.7, d / speed * 0.75) if by % 5 == 0 else 0.1); self.has = None; self.to = to; self.press = 0; self.held = self.t

    def miss(self): return RNG.random() - 0.5                              # not stored: nobody can know a shot beforehand

    def shoot(self, i, dx):
        t = team(i); gy = 0 if t == 0 else L; k = self.pl[(1 - t) * 5]; right = dx > 0 if abs(dx) > 0.2 else k[0] < 0.5
        x = (GOAL[1] - 0.035 if right else GOAL[0] + 0.035) + self.miss() * (0.05 + far(self.ball, (0.5, gy)) * 0.2 + min(0.1, self.press * 0.3)); self.kick([x, gy], SHOT, None)

    def pass_(self, i, dx=0.0, dy=0.0):
        t = team(i); up = -1 if t == 0 else 1; best, val = None, -99; a = self.pl[i]
        for j in outs(t):
            b = self.pl[j]; d = far(a, b)
            if j == i or d < 0.08: continue
            w = min(0.14, self.lane(a, b, t)) * 9 + (b[1] - a[1]) * up * 0.9 - abs(d - 0.4) * 0.5 + (((b[0] - a[0]) * dx + (b[1] - a[1]) * dy) / d * 2.4 if dx or dy else 0)
            if w > val: best, val = j, w
        if best is None: return
        d = far(a, self.pl[best]); w = d / PASS; b, r = self.pl[best], self.run[best]
        self.kick([clamp(b[0] + r[0] * w + self.miss() * 0.03, 0.03, 0.97), clamp(b[1] + r[1] * w + self.miss() * 0.03, 0.04, L - 0.04)], PASS * clamp(0.75 + d * 0.5, 0.8, 1.2), best); self.me[t] = best

    def lunge(self, i):
        c = self.has
        if c is not None and team(c) != team(i) and c % 5 and self.t - self.held > SAFE and far(self.pl[i], self.pl[c]) < 0.07: self.down[c] = self.t + 0.7; self.take(i)
        else: self.down[i] = self.t + 0.6

    def act(self, t, a, dx, dy):
        """A button: 1 pass, 2 shoot, 3 tackle, 4 another player. Nothing happens when it isn't possible now."""
        if self.t < self.freeze: return
        i = self.me[t]
        if a in (1, 2):
            if self.has == i: self.pass_(i, dx, dy) if a == 1 else self.shoot(i, dx)
        elif self.has is None or team(self.has) != t:
            if a == 4: self.me[t] = self.near([j for j in outs(t) if j != i], self.ball)
            elif a == 3 and self.up(i): self.lunge(i)

    def roll(self):
        a = self.ball; b = [a[0] + self.v[0] * DT, a[1] + self.v[1] * DT]; f = exp(-0.75 * DT); self.v = [self.v[0] * f, self.v[1] * f]
        dx, dy = b[0] - a[0], b[1] - a[1]; n = dx * dx + dy * dy or 1e-9; who, at = None, 9; alone = self.half == 3 and self.clock > EXTRA
        if self.t >= self.air:
            for i, p in enumerate(self.pl):
                if not self.up(i) or (i % 5 == 0 and alone): continue
                q = clamp(((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / n, 0, 1); d = far(p, (a[0] + q * dx, a[1] + q * dy))
                if d < (TOUCH if i % 5 else SAVE) and q + d < at: who, at = i, q + d
        self.ball = b
        if who is not None: self.take(who); return
        for t, y in ((0, 0.0), (1, L)):
            if (b[1] > 0) if t == 0 else (b[1] < L): continue
            x = a[0] + ((y - a[1]) / dy * dx if dy else 0)
            if GOAL[0] < x < GOAL[1]: return self.goal(t)
            b[1] = 0.004 if t == 0 else L - 0.004; self.v[1] *= -0.55
        if b[0] < 0 or b[0] > 1: b[0] = 0.004 if b[0] < 0 else 0.996; self.v[0] *= -0.6

    def goal(self, t):
        self.score[t] += 1
        if self.half == 3: self.win = t
        else: self.kickoff(1 - t); self.freeze = self.t + 1.6

    def whistle(self):
        if self.half == 1: self.half, self.clock = 2, 0; self.kickoff(1)
        elif self.half == 2 and self.score[0] == self.score[1]: self.half, self.clock = 3, 0; self.kickoff(0)
        elif self.half == 2: self.win = 0 if self.score[0] > self.score[1] else 1
        else: self.win = 0 if self.ours[0] >= self.ours[1] else 1          # still level after extra time: the team that had the ball longer

    def step(self):
        self.t += DT
        if self.t < self.freeze: return
        for t in (0, 1):
            i = self.me[t]; x, y = self.stick[t]
            if i % 5 == 0:
                if self.has == i and self.t - self.held > 3: self.pass_(i)
            elif not x and not y and self.has is None and self.to == i: self.go(i, [self.ball[0] + self.v[0] * 0.3, self.ball[1] + self.v[1] * 0.3], RUN)
            else: self.steer(i, x, y, DRIBBLE if self.has == i else RUN)
        self.mates(0); self.mates(1)
        for k in (0, 5):
            if self.has != k: self.keep(k)
        c = self.has
        if c is None: self.roll()
        else:
            t = team(c); self.ours[t] += DT; k = self.pl[c]
            if c % 5 == 0:                                                  # nobody crowds a goalkeeper who holds the ball
                for i in outs(1 - t):
                    p = self.pl[i]; d = far(p, k) or 1e-6
                    if d < 0.24: self.pl[i] = [clamp(k[0] + (p[0] - k[0]) / d * 0.24, 0.02, 0.98), clamp(k[1] + (p[1] - k[1]) / d * 0.24, 0.03, L - 0.03)]
            self.ball = [clamp(k[0] + self.run[c][0] * 0.06, 0.01, 0.99), clamp(k[1] + self.run[c][1] * 0.06, 0.01, L - 0.01)]
            by = [i for i in outs(1 - t) if self.up(i)]; n = self.near(by, k) if by else None
            if n is not None and c % 5 and self.t - self.held > SAFE and far(self.pl[n], k) < 0.05:
                self.press += DT
                if self.press > 0.45: self.down[c] = self.t + 0.7; self.take(n)
            else: self.press = max(0, self.press - DT * 2)
        if self.win is None and self.t >= self.freeze:
            self.clock += DT
            if self.clock >= (LAST if self.half == 3 else HALF): self.whistle()


def _r(v): return round(v, 5) if isinstance(v, float) else [_r(x) for x in v] if isinstance(v, (list, tuple)) else v


def start(players: list[str], now: int) -> dict:
    m = Match({"t": 0.0, "clock": 0.0, "half": 1, "score": [0, 0], "win": None, "form": [0, 0], "plan": [0, 0], "stick": [[0, 0], [0, 0]], "ours": [0.0, 0.0],
               "seen": [0, 0], "did": [0, 0], "at": 0, "on": False, "n": 0, "save": now})
    m.kickoff(0); return {"log": [], "players": list(players), "ref": m.dump()}


def view(m: Match) -> list[int]:
    """What both phones draw, as seat 0 sees it, in thousandths (read by fmSee in the app)."""
    th = lambda v: round(v * 1000)   # noqa: E731
    return [th(m.t), int(m.on), *m.did, *m.score, m.half, th(m.clock), -1 if m.win is None else m.win, -1 if m.has is None else m.has, m.last, *m.me, th(max(0, m.freeze - m.t)), int(m.t < m.air),
            *(th(q) for p in (m.ball, m.v, *m.pl) for q in p), *(int(d > m.t + 0.31) for d in m.down), *m.form, *m.plan]


def play(state: dict, by: str, v: list, now: int) -> tuple[dict, list[int]]:
    """One message of a phone: [its count, stick x, stick y (-1000..1000), button 0-4, formation, plan]. The state after it and what to draw."""
    if not isinstance(v, list) or len(v) != 6 or not all(isinstance(x, int) and not isinstance(x, bool) for x in v): raise Illegal("Not a football message")
    k, x, y, a, f, p = v
    if k < 0 or not (-1000 <= x <= 1000 and -1000 <= y <= 1000 and 0 <= a <= 4 and 0 <= f < len(FORM) and 0 <= p < len(PLAN)): raise Illegal("Not a football message")
    m = Match(json.loads(json.dumps(state["ref"]))); s = state["players"].index(by); m.seen[s] = now; m.n += 1; had = (m.on, m.half, *m.score, m.win)
    if not m.on:
        m.on = all(now - q < HERE for q in m.seen); m.at = now; m.freeze = m.t + 2
    else:
        if now - m.at > GAP: m.at = now - GAP
        for q in (0, 1):
            if now - m.seen[q] > 3000: m.stick[q] = [0, 0]                 # gone quiet: that player stands still
        while now - m.at >= DT * 1000 and m.win is None: m.at += DT * 1000; m.step()
    if k > m.did[s] and m.win is None:                                     # an older message never steers again
        n = max(1000.0, hypot(x, y)); dx, dy = x / n, y / n
        if s: dx, dy = -dx, -dy                                            # seat 1 sees the pitch from the other end
        m.did[s] = k; m.stick[s] = [dx, dy]; m.form[s], m.plan[s] = f, p
        if a and m.on: m.act(s, a, dx, dy)
    if now - m.save >= SAVE_MS or had != (m.on, m.half, *m.score, m.win): m.save = now              # worth writing to the database
    out = {**state, "ref": m.dump()}
    if m.win is not None: out["result"] = {"winner": state["players"][m.win], "draw": False, "scores": dict(zip(state["players"], m.score))}
    return out, view(m)


def absent(state: dict) -> str | None:
    """A match whose time ran out: the one player who never came, while the other did. Anything else is for staff."""
    m = state["ref"]; gone = [p for p, q in zip(state["players"], m["seen"]) if not q]
    return gone[0] if len(gone) == 1 and not m["on"] else None
