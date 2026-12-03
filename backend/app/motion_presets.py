"""Motion library for Studio (R132 screen 23): 220 ready movements in 20 groups, put on a person's own photo or video by studio_fx.py (op=preset).
features.motionLibrary is OFF. A preset is data: one or more parts "how much~when". The same formula moves the video and the small preview in the
app (frames()), so they can't differ. Filters used: scale, overlay, rotate, hue, gblur, vignette.
  parts:  z zoom in · s smaller · x y move (1 = the full width/height) · r turn (degrees) · h v fold (flip) · b blur · f dark · w white · g grey · c colour turn · k shake · d dark corners
  when:   in (start) · out (end) · both · drop (bounces at the start) · slow (builds up over it all) · back (the other way round) · wave · beat · cut (short hits)
Text, logos and particles of the prototype are not here: these presets move a picture, not a layer on top."""
import math, re

WHEN = {"in": "pow(max(0,1-t/0.8),3)", "out": "pow(max(0,1-(D-t)/0.8),3)", "both": "max(pow(max(0,1-t/0.6),3),pow(max(0,1-(D-t)/0.6),3))",
        "drop": "exp(-4*t)*cos(11*t)", "slow": "min(1,t/D)", "back": "1-min(1,t/D)", "wave": "sin(1.6*t)", "beat": "pow(abs(sin(2.6*t)),8)", "cut": "gt(mod(t+0.2,1.5),1.3)"}
GROUPS: dict[str, tuple[str, str]] = {
    "intro": ("Intro", "Fade f10~in;Flash w10~in;Zoom down z0.8~in;Pop up s0.9~in;Rise y1~in;Fall in y-1~in;From left x-1~in;From right x1~in;Focus b24~in;Colour in g1~in;Grand start s0.6~in f10~in"),
    "outro": ("Outro", "Fade out f10~out;Flash out w10~out;Zoom away z0.8~out;Shrink s0.95~out;Sink y1~out;Lift off y-1~out;To left x-1~out;To right x1~out;Lose focus b24~out;Colour out g1~out;Grand end s0.6~out f10~out"),
    "transition": ("Transition", "Dip to dark f10~both;Dip to white w10~both;Zoom through z1.5~both;Whip left x-1~both b12~both;Whip right x1~both b12~both;Roll up y-1~both;Roll down y1~both;Spin through r180~both s0.5~both;Fold h1~both;Blur through b30~both;Grey through g1~both f5~both"),
    "slide": ("Slide", "Soft left x-0.4~in f10~in;Soft right x0.4~in f10~in;Soft up y0.4~in f10~in;Soft down y-0.4~in f10~in;Corner up x1~in y1~in;Corner down x-1~in y-1~in;Slide and turn x1~in r20~in;Slide and grow x-1~in s0.5~in;Pass by x-1~in x1~out;Lift y1~in y-1~out;Swing by x1~in x-1~out r10~both"),
    "spin": ("Spin", "Half turn r180~in;Full turn r360~in;Turn back r-180~in;Spin and pop r360~in s0.9~in;Spin away r360~out s0.9~out;Tilt in r25~in z0.5~in;Tilt out r-25~out z0.5~out;Slow turn r8~slow z0.25~slow;Slow turn back r-8~slow z0.25~slow;Rock r5~wave Z1.2;Spin both ends r180~both s0.8~both"),
    "flip": ("3D fold", "Fold open h1~in;Fold down v1~in;Fold closed h1~out;Fold up v1~out;Card h1~in s0.3~in;Board v1~in s0.3~in;Book both h1~both f4~both;Door x-0.5~in h1~in;Lid y-0.5~in v1~in;Corner fold h1~in v1~in;Page away x1~out h1~out"),
    "bounce": ("Bounce", "Bounce y-0.25~drop Z1.25;Jelly s0.2~drop;Drop in y-0.6~in y-0.1~drop;Ball y0.2~drop s0.1~drop;Side bounce x0.2~drop Z1.2;Swing r12~drop Z1.3;Spring z0.4~drop Z1.4;Rubber h0.6~drop;Squash v0.6~drop;Hop y-0.06~beat Z1.15;Wobble r4~drop x0.08~drop Z1.2"),
    "zoom": ("Zoom", "Slow in z0.3~slow;Slow out z0.3~back;Deep in z0.8~slow;Deep out z0.8~back;Breathe z0.06~wave Z1.1;Punch z0.25~cut;Punch and grey z0.25~cut g1~cut;Snap z1~in b10~in;Snap away z1~out b10~out;Heartbeat z0.12~beat;Tunnel z2~in r20~in"),
    "camera": ("Camera", "Pan left x-0.12~slow Z1.25;Pan right x0.12~slow Z1.25;Look up y0.12~slow Z1.25;Look down y-0.12~slow Z1.25;Push in z0.2~slow d0.6~slow;Pull back z0.4~back;Handheld x0.012~wave k0.004~beat Z1.06;Orbit x0.06~wave r3~wave Z1.2;Crane y-0.12~slow z0.2~slow Z1.2;Dolly x0.1~slow z0.3~slow Z1.2;Rack focus b18~in z0.1~slow"),
    "drift": ("Drift", "Float y0.02~wave Z1.05;Sway x0.03~wave Z1.07;Boat r2~wave y0.02~wave Z1.12;Cloud x0.05~slow Z1.12;Leaf x0.04~wave r3~wave Z1.18;Balloon y-0.08~slow Z1.18;Tide y0.04~wave Z1.1;Dream z0.1~slow b3~both;Feather y0.08~slow r2~wave Z1.22;Lazy x-0.05~slow r-1~wave Z1.16;Cradle r4~wave Z1.15"),
    "shake": ("Shake", "Small shake k0.01~beat Z1.03;Big shake k0.04~beat Z1.1;Start shake k0.05~in Z1.12;End shake k0.05~out Z1.12;Hits k0.03~cut Z1.08;Quake k0.015~slow Z1.05;Camera hit k0.03~cut w2~cut Z1.08;Nervous k0.006~both Z1.02;Rumble k0.02~back Z1.06;Shake and zoom k0.02~beat z0.15~beat Z1.06;Alarm k0.02~beat c40~beat Z1.06"),
    "blur": ("Blur", "Soft start b12~in;Soft end b12~out;Soft both b16~both;Dream pulse b6~beat;Out of focus b30~in z0.2~in;Speed left x-0.5~in b20~in;Speed right x0.5~in b20~in;Memory b5~both g0.6~slow;Wake up b20~in f8~in;Fall asleep b20~out f8~out;Blink b14~cut f6~cut"),
    "light": ("Light", "Flash hits w5~cut;Beat light w1.5~beat;Sunrise f7~back;Sunset f6~slow;Flicker f3~cut;Lamp f2~beat;White start w8~in z0.3~in;White end w8~out z0.3~out;Spotlight d1.1~slow;Curtain d1.3~back;Lightning w8~cut k0.01~cut Z1.03"),
    "colour": ("Colour", "Grey to colour g1~back;Colour to grey g1~slow;Rainbow c360~slow;Colour beat c60~beat;Warm wave c-20~wave;Cool wave c25~wave g0.2~slow;Colour hits c120~cut;Faded g0.6~both;Half grey g0.5~slow d0.5~slow;Colour spin c180~in r90~in s0.4~in;Grey flash g1~cut w2~cut"),
    "gaming": ("Gaming", "Level up z0.5~drop w4~in Z1.5;Critical hit z0.3~cut c90~cut;Boss k0.03~beat d0.9~slow Z1.08;Power up w6~in s0.8~in;Glitch x0.03~cut c150~cut Z1.08;Knock out r-20~out y1~out;Respawn f10~in h1~in;Combo z0.18~beat k0.01~beat Z1.04;Speed run x-1~in b16~in z0.2~slow;Low health d1~beat g0.5~slow;Victory z0.2~slow w5~both"),
    "business": ("Business", "Clean in x-0.15~in f10~in;Clean up y0.15~in f10~in;Steady z0.08~slow;Focus point z0.15~slow d0.4~slow;Simple fade f6~both;Step in s0.15~in f10~in;Step out s0.15~out f10~out;Present y0.1~in f10~both;Report x0.02~slow Z1.06;Calm close f10~out z0.05~slow;Product z0.12~back"),
    "cinematic": ("Cinematic", "Opening f10~in z0.2~slow;Last scene f10~out z0.2~back;Slow reveal f10~in d1~back;Dark push z0.25~slow d0.8~slow;Old memory g0.8~slow b4~both;Epic z0.35~back f8~in;Suspense z0.12~slow f3~slow;Night f2~both d0.9~slow;Wide to close z0.6~slow f10~both;Dutch tilt r6~slow z0.3~slow;Storm k0.01~beat f2~beat Z1.04"),
    "retro": ("Retro", "Old film g1~both k0.003~beat Z1.01;Silent g1~slow f3~cut;Tape x0.015~cut g0.3~slow Z1.04;Projector w1~beat g0.5~both;Faded photo g0.5~slow w1~both;Disco c360~slow z0.08~beat;Arcade c60~cut z0.15~cut;Slide show x1~in x-1~out f5~both;Jump cut z0.12~cut x0.02~cut Z1.04;Old TV v1~in w6~in;TV off v1~out w6~out"),
    "party": ("Party", "Dance r4~beat z0.1~beat Z1.1;Jump y-0.08~beat Z1.18;Lights c90~beat w1~beat;Bass z0.2~beat;Bass and shake z0.15~beat k0.015~beat Z1.05;Spin party r360~in c180~in s0.5~in;Confetti start w7~in s0.6~in;Groove x0.04~wave r3~beat Z1.18;Drop the beat z0.4~cut k0.02~cut Z1.06;Wave y0.03~wave c30~wave Z1.08;Final jump y-1~out r20~out"),
    "story": ("Story", "Once upon f10~in b10~in;The end f10~out b10~out;Turn the page h1~both x0.3~both;Memory lane g0.7~both b4~both;Surprise s0.9~in w5~in;Secret d1.2~back b6~in;Journey x0.1~slow Z1.22 f6~both;Hello s0.5~in r-10~in;Goodbye s0.5~out r10~out;Sweet dreams b8~out f9~out z0.1~slow;New day f8~in c-15~back"),
}
PART = re.compile(r"^([zsxyrhvbfwgckdZ])(-?\d+(?:\.\d+)?)(?:~(\w+))?$")


def _parse(line: str) -> tuple[str, list[tuple[str, float, str]]]:
    words = line.split(" "); n = next(i for i, w in enumerate(words) if PART.match(w))
    out = []
    for w in words[n:]:
        m = PART.match(w); assert m and (m[1] == "Z" or m[3] in WHEN), line
        out.append((m[1], float(m[2]), m[3] or ""))
    return " ".join(words[:n]), out


PRESETS = {f"{g}-{i}": (g, *_parse(x)) for g, (_, lines) in GROUPS.items() for i, x in enumerate(lines.split(";"), 1)}


def _formulas(parts) -> dict[str, str]:
    """Where the picture is at each moment, as formulas of t (seconds) and D (length)."""
    of = lambda k: [(a, f"({WHEN[w]})") for p, a, w in parts if p == k]      # noqa: E731
    add = lambda k: "".join(f"+{a}*{r}" for a, r in of(k))                   # noqa: E731
    size = "*".join([str(next((a for p, a, _ in parts if p == "Z"), 1.0)), f"(1{add('z')})", *[f"(1-{a}*{r})" for a, r in of("s")]])
    shake = "".join(f"+{a}*{r}*sin(43*t)" for a, r in of("k")), "".join(f"+{a}*{r}*cos(37*t)" for a, r in of("k"))
    fold = lambda k: "".join(f"*cos(1.5708*{a}*{r})" for a, r in of(k))      # noqa: E731
    return {"w": size + fold("h"), "h": size + fold("v"), "x": "0" + add("x") + shake[0], "y": "0" + add("y") + shake[1], "r": "0" + add("r"),
            "light": "0" + add("w") + "".join(f"-{a}*{r}" for a, r in of("f")), "grey": "0" + add("g"), "turn": "0" + add("c"), "dark": "0" + add("d"), "blur": "0" + add("b")}


def graph(pid: str, w: int, h: int, dur: float) -> str:
    """The FFmpeg graph from [0:v] (already w × h) to [v]."""
    f = {k: v.replace("D", f"{dur:.3f}") for k, v in _formulas(PRESETS[pid][2]).items()}; chain = []
    if f["grey"] != "0" or f["turn"] != "0" or f["light"] != "0": chain.append(f"hue=s='max(0,1-({f['grey']}))':h='{f['turn']}':b='max(-10,min(10,{f['light']}))'")
    if f["blur"] != "0":      # this filter takes no formula: four strengths, each while it is needed
        top = max(sum(a for p, a, _ in PRESETS[pid][2] if p == "b"), 1); s = h / 1280
        chain += [f"gblur=sigma={top * k * s:.2f}:enable='between(abs({f['blur']})/{top},{a},{b})'" for k, a, b in ((0.12, 0.03, 0.2), (0.35, 0.2001, 0.5), (0.65, 0.5001, 0.8), (1, 0.8001, 9))]
    if f["dark"] != "0": chain.append(f"vignette=a='max(0,min(1.5,{f['dark']}))':eval=frame")
    if f["r"] != "0": chain.append(f"rotate=a='({f['r']})*PI/180':c=black")
    chain.append(f"scale=w='2*max(1,trunc({w}*abs({f['w']})/2))':h='2*max(1,trunc({h}*abs({f['h']})/2))':eval=frame")
    return f"{','.join(chain)}[m];color=c=black:s={w}x{h}:r=30:d={dur:.3f}[bg];[bg][m]overlay=x='(W-w)/2+W*({f['x']})':y='(H-h)/2+H*({f['y']})':eval=frame:eof_action=repeat,format=yuv420p[v]"


_MATH = {"pow": math.pow, "max": max, "min": min, "abs": abs, "sin": math.sin, "cos": math.cos, "exp": math.exp, "gt": lambda a, b: float(a > b), "mod": math.fmod, "__builtins__": {}}


def frames(pid: str, n: int = 24, dur: float = 3.0) -> list[list[float]]:
    """The preview: n moments of [width, height, x, y, turn, how visible]. The formulas are this file's own, never a person's."""
    f = {k: compile(v, pid, "eval") for k, v in _formulas(PRESETS[pid][2]).items()}; out = []
    for i in range(n):
        v = {k: eval(c, _MATH, {"t": i * dur / (n - 1), "D": dur}) for k, c in f.items()}      # noqa: S307
        out.append([round(x, 3) for x in (abs(v["w"]), abs(v["h"]), v["x"], v["y"], v["r"], max(0.0, min(1.0, 1 - abs(v["light"]) / 10 - abs(v["blur"]) / 60 - abs(v["dark"]) / 6 - abs(v["grey"]) / 4 - abs(math.sin(math.radians(v["turn"]) / 2)) / 2)))])
    return out


def library() -> list[dict]:
    return [{"id": g, "name": name, "items": [{"id": k, "name": v[1], "frames": frames(k)} for k, v in PRESETS.items() if v[0] == g]} for g, (name, _) in GROUPS.items()]
