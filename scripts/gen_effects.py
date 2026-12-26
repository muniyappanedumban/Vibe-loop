"""Effects engine (owner yes 26 Dec): makes the copies of backend/app/data/effects.json that the clients use, and the one web stylesheet.
  mobile/src/lib/effects/index.json  presets, groups, sides, the 42 named effects, the ad lists (small; read only when an effect plays)
  mobile/src/lib/effects/<group>.json one file per group of families: the phone loads a group the first time one of its effects plays
  web/src/effects.css + admin/src/effects.css (the same file): the owner's keyframes, one in-app keyframe per family, overlays
Run: python3 scripts/gen_effects.py   (tests compare the copies with the catalogue, so a hand edit of a copy fails)."""
import json, pathlib, sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
CAT = json.loads((ROOT / "backend/app/data/effects.json").read_text())
OWNER = """@keyframes k_float{0%,100%{transform:translateY(calc(var(--m) * -1))}50%{transform:translateY(var(--m))}}
@keyframes k_floatx{0%,100%{transform:translateX(calc(var(--m) * -1))}50%{transform:translateX(var(--m))}}
@keyframes k_breathe{0%,100%{transform:scale(1);box-shadow:0 0 0 0 color-mix(in srgb,var(--c) 45%,transparent)}50%{transform:scale(calc(1 + var(--mn) / 70));box-shadow:0 0 0 calc(var(--m) * 1.6) transparent}}
@keyframes k_spin{to{transform:rotate(360deg)}}
@keyframes k_spinr{to{transform:rotate(-360deg)}}
@keyframes k_wobble{0%,100%{transform:rotate(calc(var(--mn) * -.8deg))}50%{transform:rotate(calc(var(--mn) * .8deg))}}
@keyframes k_bounce{0%,100%{transform:translateY(0) scaleY(1)}42%{transform:translateY(calc(var(--m) * -2.4)) scaleY(1.05)}58%{transform:translateY(0) scaleY(.84)}74%{transform:translateY(calc(var(--m) * -.7)) scaleY(1)}}
@keyframes k_flip{0%,42%{transform:rotateY(0)}58%,100%{transform:rotateY(180deg)}}
@keyframes k_flipx{0%,42%{transform:rotateX(0)}58%,100%{transform:rotateX(180deg)}}
@keyframes k_swing{0%,100%{transform:rotate(0)}25%{transform:rotate(calc(var(--mn) * 1.1deg))}75%{transform:rotate(calc(var(--mn) * -1.1deg))}}
@keyframes k_jelly{0%,100%{transform:scale(1,1)}30%{transform:scale(calc(1 + var(--mn)/40),calc(1 - var(--mn)/50))}60%{transform:scale(calc(1 - var(--mn)/60),calc(1 + var(--mn)/40))}}
@keyframes k_pendulum{0%,100%{transform:rotate(calc(var(--mn) * -1.6deg))}50%{transform:rotate(calc(var(--mn) * 1.6deg))}}
@keyframes k_zigzag{0%,100%{transform:translate(calc(var(--m) * -1),0)}25%{transform:translate(0,calc(var(--m) * -1))}50%{transform:translate(var(--m),0)}75%{transform:translate(0,var(--m))}}
@keyframes k_rise{0%{opacity:0;transform:translateY(calc(var(--m) * 2.4))}26%,76%{opacity:1;transform:none}100%{opacity:0;transform:translateY(calc(var(--m) * -1.2))}}
@keyframes k_drop{0%{opacity:0;transform:translateY(calc(var(--m) * -2.4))}26%,76%{opacity:1;transform:none}100%{opacity:0;transform:translateY(calc(var(--m) * 1.2))}}
@keyframes k_slidein{0%{opacity:0;transform:translateX(calc(var(--m) * -3))}26%,76%{opacity:1;transform:none}100%{opacity:0;transform:translateX(calc(var(--m) * 3))}}
@keyframes k_wipe{0%{clip-path:inset(0 100% 0 0)}30%,72%{clip-path:inset(0)}100%{clip-path:inset(0 0 0 100%)}}
@keyframes k_wipev{0%{clip-path:inset(100% 0 0 0)}30%,72%{clip-path:inset(0)}100%{clip-path:inset(0 0 100% 0)}}
@keyframes k_blurin{0%{opacity:0;filter:blur(calc(var(--m) * 1.4))}30%,74%{opacity:1;filter:blur(0)}100%{opacity:0;filter:blur(calc(var(--m) * 1.4))}}
@keyframes k_scalein{0%{opacity:0;transform:scale(calc(1 - var(--mn)/16))}30%,74%{opacity:1;transform:scale(1)}100%{opacity:0;transform:scale(calc(1 + var(--mn)/16))}}
@keyframes k_unfold{0%{transform:scaleY(.05);opacity:0}28%,76%{transform:scaleY(1);opacity:1}100%{transform:scaleY(.05);opacity:0}}
@keyframes k_rollin{0%{opacity:0;transform:translateX(calc(var(--m) * -3)) rotate(-180deg)}30%,74%{opacity:1;transform:none}100%{opacity:0;transform:translateX(calc(var(--m) * 3)) rotate(180deg)}}
@keyframes k_zoomblur{0%{opacity:0;transform:scale(1.6);filter:blur(10px)}32%,72%{opacity:1;transform:scale(1);filter:blur(0)}100%{opacity:0;transform:scale(.8);filter:blur(8px)}}
@keyframes k_eq{0%,100%{height:calc(var(--m) * 1.2)}50%{height:calc(var(--m) * 5)}}
@keyframes k_wave{0%,100%{transform:scaleY(.25)}50%{transform:scaleY(1)}}
@keyframes k_beat{0%,100%{transform:scale(1)}12%{transform:scale(calc(1 + var(--mn)/26))}26%{transform:scale(1)}40%{transform:scale(calc(1 + var(--mn)/46))}}
@keyframes k_ring{0%{transform:scale(.55);opacity:.85}100%{transform:scale(2.2);opacity:0}}
@keyframes k_scrub{0%{width:4%}100%{width:100%}}
@keyframes k_sweepbar{0%{transform:translateX(-110%)}100%{transform:translateX(300%)}}
@keyframes k_vu{0%,100%{transform:scaleY(.4) translateY(0)}50%{transform:scaleY(1.15) translateY(0)}}
@keyframes k_shimmer{0%{background-position:calc(var(--m) * -14) 0}100%{background-position:calc(var(--m) * 14) 0}}
@keyframes k_dotjump{0%,66%,100%{transform:translateY(0);opacity:.38}33%{transform:translateY(calc(var(--m) * -1.6));opacity:1}}
@keyframes k_blink{0%,100%{opacity:.2}50%{opacity:1}}
@keyframes k_morph{0%,100%{border-radius:11px;transform:rotate(0)}50%{border-radius:50%;transform:rotate(180deg)}}
@keyframes k_dash{to{stroke-dashoffset:-200}}
@keyframes k_typewr{0%{width:0}60%,100%{width:100%}}
@keyframes k_glowpulse{0%,100%{box-shadow:0 0 0 0 transparent;filter:brightness(1)}50%{box-shadow:0 0 calc(var(--m) * 4) calc(var(--m) * .6) color-mix(in srgb,var(--c) 50%,transparent);filter:brightness(1.25)}}
@keyframes k_hueshift{0%,100%{filter:hue-rotate(0)}50%{filter:hue-rotate(calc(var(--mn) * 14deg))}}
@keyframes k_aurora{0%,100%{transform:translate(-18%,-10%) scale(1)}50%{transform:translate(18%,12%) scale(1.3)}}
@keyframes k_scanline{0%{transform:translateY(-120%)}100%{transform:translateY(900%)}}
@keyframes k_drift{0%{transform:translateY(70px);opacity:0}16%{opacity:.9}100%{transform:translateY(-80px);opacity:0}}
@keyframes k_gridpan{to{background-position:24px 24px}}
@keyframes k_grain{0%,100%{opacity:.06}50%{opacity:.16}}
@keyframes k_flicker{0%,100%{opacity:1}4%{opacity:.4}8%{opacity:1}42%{opacity:.75}46%{opacity:1}}
@keyframes k_glitch{0%,100%{transform:translate(0);clip-path:inset(0)}20%{transform:translate(calc(var(--m) * -.6),0);clip-path:inset(18% 0 52% 0)}40%{transform:translate(var(--m),0);clip-path:inset(62% 0 14% 0)}60%{transform:translate(calc(var(--m) * -.4),0);clip-path:inset(32% 0 38% 0)}80%{transform:translate(0);clip-path:inset(0)}}
@keyframes k_shake{0%,100%{transform:translateX(0)}20%{transform:translateX(calc(var(--m) * -1.4))}40%{transform:translateX(calc(var(--m) * 1.4))}60%{transform:translateX(calc(var(--m) * -.9))}80%{transform:translateX(calc(var(--m) * .9))}}
@keyframes k_pop{0%,100%{transform:scale(0);opacity:0}24%,78%{transform:scale(1);opacity:1}}
@keyframes k_toast{0%{transform:translateY(calc(var(--m) * 3));opacity:0}18%,76%{transform:none;opacity:1}100%{transform:translateY(calc(var(--m) * -1.2));opacity:0}}
@keyframes k_badge{0%,100%{transform:scale(1)}14%{transform:scale(calc(1 + var(--mn)/14))}30%{transform:scale(1)}}
@keyframes k_fall{0%{transform:translateY(0) rotate(0);opacity:1}100%{transform:translateY(80px) rotate(420deg);opacity:0}}
@keyframes k_tada{0%,100%{transform:scale(1) rotate(0)}10%{transform:scale(.92) rotate(-3deg)}30%{transform:scale(calc(1 + var(--mn)/20)) rotate(3deg)}50%{transform:scale(calc(1 + var(--mn)/20)) rotate(-3deg)}70%{transform:scale(calc(1 + var(--mn)/20)) rotate(3deg)}}
@keyframes k_rubber{0%,100%{transform:scale(1,1)}30%{transform:scale(calc(1 + var(--mn)/18),calc(1 - var(--mn)/24))}50%{transform:scale(calc(1 - var(--mn)/28),calc(1 + var(--mn)/20))}70%{transform:scale(calc(1 + var(--mn)/40),1)}}
.lvfx-hv.h_lift:hover,.lvfx-hv.h_lift.lvfx-hv-on{transform:translateY(calc(var(--m) * -1.6)) scale(calc(1 + var(--mn)/40))}
.lvfx-hv.h_tilt:hover,.lvfx-hv.h_tilt.lvfx-hv-on{transform:perspective(600px) rotateX(calc(var(--mn) * 1.4deg)) rotateY(calc(var(--mn) * -1.6deg))}
.lvfx-hv.h_glow:hover,.lvfx-hv.h_glow.lvfx-hv-on{box-shadow:0 0 calc(var(--m) * 4) calc(var(--m) * .5) color-mix(in srgb,var(--c) 55%,transparent)}
.lvfx-hv.h_flip:hover,.lvfx-hv.h_flip.lvfx-hv-on{transform:rotateY(180deg)}
.lvfx-hv.h_spread:hover,.lvfx-hv.h_spread.lvfx-hv-on{letter-spacing:calc(var(--m) * .5)}
.lvfx-hv.h_shrink:hover,.lvfx-hv.h_shrink.lvfx-hv-on{transform:scale(calc(1 - var(--mn)/26))}
.lvfx-hv.h_bright:hover,.lvfx-hv.h_bright.lvfx-hv-on{filter:brightness(1.5) saturate(1.4)}
.lvfx-hv.h_rot:hover,.lvfx-hv.h_rot.lvfx-hv-on{transform:rotate(calc(var(--mn) * 6deg)) scale(1.06)}
"""

def at(pts, t):
    """The value of one channel at time t (straight lines between its keys)."""
    for (t0, v0), (t1, v1) in zip(pts, pts[1:]):
        if t0 <= t <= t1: return v0 if t1 == t0 else v0 + (v1 - v0) * (t - t0) / (t1 - t0)
    return pts[-1][1] if t > pts[-1][0] else pts[0][1]

def num(x): return f"{round(x, 4):g}"

def css_at(n: dict, t: float, d3: bool) -> str:
    v = {c: at(p, t) for c, p in n.items()}
    tr = ["perspective(800px)"] if d3 else []
    for c, fn in (("tx", "translateX"), ("ty", "translateY")):
        if c in v: tr.append(f"{fn}(calc(var(--m,9px) * {num(v[c])}))")
    for c, fn in (("r", "rotate"), ("rx", "rotateX"), ("ry", "rotateY")):
        if c + "!" in v: tr.append(f"{fn}({num(v[c + '!'])}deg)")
        elif c in v: tr.append(f"{fn}(calc(var(--k,1) * {num(v[c])}deg))")
    for c, fn in (("s", "scale"), ("sx", "scaleX"), ("sy", "scaleY")):
        if c + "!" in v: tr.append(f"{fn}({num(v[c + '!'])})")
        elif c in v: tr.append(f"{fn}(calc(1 + var(--k,1) * {num(v[c])}))")
    out = [f"transform:{' '.join(tr)}"] if tr else []
    if "o" in v: out.append(f"opacity:{num(v['o'])}")
    return ";".join(out)

def keyframes(f: dict) -> str:
    n = f["n"]; times = sorted({p[0] for pts in n.values() for p in pts})
    steps = "".join(f"{num(t * 100)}%{{{css_at(n, t, bool(f.get('d3')))}}}" for t in times)
    return f"@keyframes {f['web']}{{{steps}}}"

BASE = """/* GENERATED by scripts/gen_effects.py from backend/app/data/effects.json. Do not edit by hand: change the catalogue and run the script. */
/* An element plays one effect: class lvfx, animation-name its keyframe, --d time, --e feel, --n how many times, --m size (9px x strength), --k strength. */
.lvfx{--c:#6b4eff;animation-duration:var(--d,1.6s);animation-timing-function:var(--e,cubic-bezier(.4,0,.2,1));animation-iteration-count:var(--n,1);animation-fill-mode:both;animation-delay:var(--dl,0s)}
.lvfx-3d{transform-style:preserve-3d;backface-visibility:visible}
.lvfx-hv{transition:transform var(--d,.3s) var(--e,ease),box-shadow var(--d,.3s) var(--e,ease),letter-spacing var(--d,.3s) var(--e,ease),filter var(--d,.3s) var(--e,ease)}
.lvfx-wrap{position:relative}
.lvfx-ov{position:absolute;inset:0;pointer-events:none;overflow:hidden;border-radius:inherit}
.lvfx-ov>i{position:absolute;display:block;pointer-events:none}
.lvfx-sweep>i{top:0;bottom:0;left:0;width:40%;background:linear-gradient(90deg,transparent,rgba(255,255,255,.45),transparent);animation:kn_sweep var(--d,3s) var(--e,ease) var(--n,3) both}
.lvfx-blob>i{width:60%;height:120%;left:10%;top:-20%;border-radius:50%;background:var(--c);opacity:.35;filter:blur(28px);animation:k_aurora var(--d,6s) ease-in-out var(--n,3) both}
.lvfx-dots>i{bottom:0;width:5px;height:5px;border-radius:50%;background:var(--c);animation:k_drift var(--d,2.4s) ease-out var(--n,3) both}
.lvfx-confetti>i{top:0;width:6px;height:10px;border-radius:2px;background:var(--c);animation:k_fall var(--d,1.6s) ease-in var(--n,1) both}
.lvfx-scan>i{left:0;right:0;height:12px;background:linear-gradient(transparent,color-mix(in srgb,var(--c) 40%,transparent),transparent);animation:k_scanline var(--d,2.4s) linear var(--n,3) both}
.lvfx-grain>i{inset:0;background-image:radial-gradient(var(--c) 1px,transparent 1px);background-size:4px 4px;animation:k_grain var(--d,1.2s) linear var(--n,3) both}
.lvfx-grid>i{inset:-24px;background-image:linear-gradient(color-mix(in srgb,var(--c) 25%,transparent) 1px,transparent 1px),linear-gradient(90deg,color-mix(in srgb,var(--c) 25%,transparent) 1px,transparent 1px);background-size:24px 24px;opacity:.5;animation:k_gridpan var(--d,2.4s) linear var(--n,3) both}
.lvfx-ring>i{inset:0;border-radius:inherit;border:2px solid var(--c);animation:k_ring var(--d,1.8s) ease-out var(--n,3) both}
.lvfx-bar>i{left:0;bottom:0;height:3px;width:35%;background:var(--c);animation:k_sweepbar var(--d,1.6s) ease-in-out var(--n,3) both}
.lvfx-scrub>i{left:0;bottom:0;height:3px;background:var(--c);animation:k_scrub var(--d,2.4s) ease-out var(--n,1) both}
.lvfx-halo>i{inset:0;border-radius:inherit;animation:k_glowpulse var(--d,2.4s) ease-in-out var(--n,3) both}
.lvfx-tint>i{inset:0;background:var(--c);opacity:0;animation:kn_tint var(--d,2.4s) ease-in-out var(--n,3) both}
@keyframes kn_sweep{0%,30%{transform:translateX(-140%) skewX(-20deg)}100%{transform:translateX(300%) skewX(-20deg)}}
@keyframes kn_tint{0%,100%{opacity:0}50%{opacity:.16}}
/* overlay effects on an element that is itself the bar, ring or badge (web places, no extra markup) */
@keyframes kn_ov_ring{0%{box-shadow:0 0 0 0 color-mix(in srgb,var(--c) 55%,transparent)}100%{box-shadow:0 0 0 calc(var(--m,9px) * 1.4) transparent}}
@keyframes kn_ov_fill{from{transform:scaleX(.04);transform-origin:left}to{transform:scaleX(1);transform-origin:left}}
@keyframes kn_ov_slide{from{transform:translateX(-100%)}to{transform:translateX(100%)}}
@keyframes kn_ov_halo{0%,100%{box-shadow:0 0 0 0 transparent}50%{box-shadow:0 0 calc(var(--m,9px) * 3) calc(var(--m,9px) * .5) color-mix(in srgb,var(--c) 45%,transparent)}}
@keyframes kn_ov_tint{0%,100%{filter:none}50%{filter:brightness(1.18) saturate(1.2)}}
/* the person's device asks for less motion: nothing here moves */
@media (prefers-reduced-motion:reduce){.lvfx,.lvfx *,.lvfx-ov,.lvfx-ov *,.lvfx-hv{animation:none!important;transition:none!important}}
"""

def css() -> str:
    fam = "\n".join(keyframes(f) for f in CAT["families"] if f["n"] and f["web"] == "kn_" + f["key"].replace(".", "_"))
    kfs = sorted({f["kf"] for f in CAT["families"] if f.get("kf") and f["kf"].startswith("k_")})
    owner_cls = "\n".join(f".lv-{k}{{animation-name:{k}}}" for k in kfs)
    return BASE + "/* ---- the owner's engine (61 families): keyframes as written; class lv-<keyframe> uses one ---- */\n" + OWNER + owner_cls + "\n/* ---- in-app: one keyframe per family, ending at rest, made from the phone's movement ---- */\n" + fam + "\n"

def write(path: pathlib.Path, text: str, check: bool) -> bool:
    if check: return path.exists() and path.read_text() == text
    path.parent.mkdir(parents=True, exist_ok=True); path.write_text(text); return True

def outputs() -> dict:
    idx = {k: CAT[k] for k in ("presets", "groups", "sides", "named", "ads")}
    out = {ROOT / "mobile/src/lib/effects/index.json": json.dumps(idx, separators=(",", ":")) + "\n"}
    for g, _ in CAT["groups"]:
        out[ROOT / f"mobile/src/lib/effects/{g}.json"] = json.dumps([f for f in CAT["families"] if f["group"] == g], separators=(",", ":")) + "\n"
    c = css(); out[ROOT / "web/src/effects.css"] = c; out[ROOT / "admin/src/effects.css"] = c
    return out

if __name__ == "__main__":
    check = "--check" in sys.argv
    stale = [str(p.relative_to(ROOT)) for p, t in outputs().items() if not write(p, t, check)]
    if stale: sys.exit("out of date: " + ", ".join(stale) + " (run python3 scripts/gen_effects.py)")
