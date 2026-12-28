"""Makes backend/app/data/design_templates.json: our own templates for the Design maker (owner 14 Dec). Run: python3 scripts/make_design_templates.py
Every template is an arrangement (where the words and the picture go) with one of our own drawings. Inside a category no arrangement and no drawing is used twice.
To add more: add an arrangement, a drawing or a category here, or append finished rows to the JSON by hand; no app or server code changes.
Draw steps, in the category's own page units. Colours are names the app fills in from the colour the person picks (bg ink soft accent onAccent):
 ["r",x,y,w,h,colour,radius,opacity]  ["c",x,y,r,colour,opacity]  ["p",path,fill|"",stroke|"",width,opacity]  ["f",x,y,w,h] photo
 ["t",field,x,y,w,h,size,colour,weight,align,valign] words kept inside the box  ["l",field,x,y,w,h,size,colour] one item on each line"""
import json, math, pathlib, re

SETS = {
 "invite": dict(name="Invitation", w=400, h=500, mm=[148, 185], need="title", body=["names", "when", "where", "from"], fields=[
    ("title", "What is it", 50, "Wedding, birthday, opening"), ("names", "Names", 60, ""), ("when", "Date and time", 60, ""), ("where", "Place", 90, ""), ("from", "From", 50, "")]),
 "visiting": dict(name="Visiting card", w=420, h=240, mm=[89, 51], need="title", body=["role", "phone", "email", "address"], fields=[
    ("title", "Your name or shop", 36, ""), ("role", "What you do", 44, ""), ("phone", "Phone", 20, ""), ("email", "Email", 50, ""), ("address", "Address", 70, "")]),
 "photo": dict(name="Photo card", w=400, h=400, mm=[127, 127], need="title", photo=True, body=["line", "from"], fields=[
    ("title", "Big line", 40, ""), ("line", "Small line", 80, ""), ("from", "From", 40, "")]),
 "festival": dict(name="Festival greeting", w=400, h=400, mm=[127, 127], need="title", body=["line", "from"], fields=[
    ("title", "Greeting", 40, "Happy Diwali"), ("line", "Your wish", 100, ""), ("from", "From", 40, "")]),
 "offer": dict(name="Shop offer", w=400, h=560, mm=[148, 207], need="title", body=["price", "line", "when", "where"], fields=[
    ("title", "The offer", 44, "20% off sarees"), ("price", "Price", 30, ""), ("line", "More about it", 90, ""), ("when", "Until when", 50, ""), ("where", "Shop and phone", 90, "")]),
 "certificate": dict(name="Certificate", w=560, h=400, mm=[297, 212], need="title", body=["line", "by", "when"], fields=[
    ("title", "Name of the person", 44, ""), ("line", "What it is for", 110, "For winning the school quiz"), ("by", "Given by", 50, ""), ("when", "Date", 30, "")]),
 "menu": dict(name="Menu and price list", w=400, h=560, mm=[148, 207], need="title", body=["items*", "where"], fields=[
    ("title", "Shop name", 36, ""), ("items", "Items", 600, "One on each line: Tea - 15"), ("where", "Place and phone", 80, "")]),
 "quote": dict(name="Quote", w=400, h=400, mm=[127, 127], need="title", body=["from"], fields=[
    ("title", "The words", 140, ""), ("from", "Who said it", 40, "")]),
 "status": dict(name="Status picture", w=360, h=640, mm=[100, 178], need="title", body=["line", "from"], fields=[
    ("title", "Big line", 50, ""), ("line", "Small line", 110, ""), ("from", "Your name", 40, "")]),
 "resume": dict(name="Resume", w=400, h=566, mm=[210, 297], need="title", body=["role", "contact", "about", "work*", "study*", "skills"], fields=[
    ("title", "Your name", 40, ""), ("role", "Job you want", 50, ""), ("contact", "Phone and email", 80, ""), ("about", "About you", 200, ""),
    ("work", "Work done", 600, "One on each line: 2022-24 Shop manager"), ("study", "Studies", 400, "One on each line: 2021 B.Com"), ("skills", "Skills", 120, "")]),
 "poster": dict(name="Poster", w=400, h=560, mm=[210, 294], need="title", body=["line", "when", "where", "from"], fields=[
    ("title", "What is happening", 50, "Music night"), ("line", "About it", 120, ""), ("when", "Date and time", 60, ""), ("where", "Place", 90, ""), ("from", "Contact", 60, "")]),
 "letter": dict(name="Letter", w=400, h=566, mm=[210, 297], need="title", body=["line", "from"], fields=[
    ("title", "Dear", 40, "Dear Amma"), ("line", "Your letter", 600, ""), ("from", "From", 60, "")]),
 "thanks": dict(name="Thank you and wishes", w=500, h=360, mm=[178, 128], need="title", body=["to", "line", "from"], fields=[
    ("title", "Big line", 40, "Thank you"), ("to", "To", 40, ""), ("line", "Your words", 120, ""), ("from", "From", 40, "")]),
}
n1 = lambda v: round(v, 1) if abs(v - round(v)) > .05 else int(round(v))

# ---------------------------------------------------------------- drawings, each on a 100 x 100 sheet. m = main colour, s = second, b = what lies behind
class Pen:
    def __init__(self, m, s, b): self.m, self.s, self.b, self.ops = m, s, b, []
    def c(self, x, y, r, col=None, o=1): self.ops.append(["c", x, y, r, col or self.m, o])
    def r(self, x, y, w, h, col=None, rad=0, o=1): self.ops.append(["r", x, y, w, h, col or self.m, rad, o])
    def p(self, d, fill=None, stroke="", sw=0, o=1): self.ops.append(["p", d, (self.m if fill is None else fill), stroke, sw, o])
    def ln(self, d, sw=2, col=None, o=1): self.p(d, "", col or self.m, sw, o)
def petal(cx, cy, r0, r1, a, wide):
    ca, sa = math.cos(a), math.sin(a); f = lambda r, t: f"{cx + r * ca - t * sa:.1f} {cy + r * sa + t * ca:.1f}"; mid = (r0 + r1) / 2
    return f"M{f(r0, 0)} Q{f(mid, wide)} {f(r1, 0)} Q{f(mid, -wide)} {f(r0, 0)} Z"
def ring(k, n, off=0): return [(2 * math.pi * i / n + off) for i in range(n)]
def star(cx, cy, r, n=5, inner=.45):
    pts = [(cx + (r if i % 2 == 0 else r * inner) * math.sin(math.pi * i / n), cy - (r if i % 2 == 0 else r * inner) * math.cos(math.pi * i / n)) for i in range(2 * n)]
    return "M" + " L".join(f"{x:.1f} {y:.1f}" for x, y in pts) + " Z"
def arc(cx, cy, r, a0, a1, steps=14): return "M" + " L".join(f"{cx + r * math.cos(a0 + (a1 - a0) * i / steps):.1f} {cy + r * math.sin(a0 + (a1 - a0) * i / steps):.1f}" for i in range(steps + 1))

def diya(k):
    for a in (-.5, 0, .5): k.p(petal(50, 58, 12, 34, -math.pi / 2 + a * .9, 4), k.s, o=.35)
    k.p("M50 14 C64 34 62 48 50 54 C38 48 36 34 50 14 Z"); k.c(50, 43, 6, k.b, .8); k.p("M12 58 L88 58 C84 82 66 90 50 90 C34 90 16 82 12 58 Z"); k.r(20, 66, 60, 3, k.b, 1.5, .6)
def lotus(k):
    for a, o in ((-1.15, .35), (1.15, .35), (-.75, .55), (.75, .55), (-.36, .8), (.36, .8), (0, 1)): k.p(petal(50, 80, 0, 62, -math.pi / 2 + a, 17), o=o)
    k.ln("M14 86 Q50 96 86 86", 3)
def rangoli(k):
    for a in ring(k, 12): k.p(petal(50, 50, 22, 48, a, 9), o=.45)
    for a in ring(k, 12, math.pi / 12): k.p(petal(50, 50, 12, 34, a, 7), k.s, o=.7)
    for a in ring(k, 12): k.c(50 + 26 * math.cos(a), 50 + 26 * math.sin(a), 2, k.b)
    k.c(50, 50, 10); k.c(50, 50, 5, k.b)
def kolam(k):
    for i in range(5):
        for j in range(5):
            if abs(i - 2) + abs(j - 2) <= 2: k.c(18 + 16 * i, 18 + 16 * j, 2.4)
    for i, j in ((2, 1), (1, 2), (3, 2), (2, 3), (2, 2)): k.p(f"M{18+16*i} {18+16*j-14} L{18+16*i+14} {18+16*j} L{18+16*i} {18+16*j+14} L{18+16*i-14} {18+16*j} Z", "", k.s, 1.8)
    k.ln("M50 4 L96 50 L50 96 L4 50 Z", 2.4)
def garland(k):
    for row, (y, d, r) in enumerate(((8, 30, 6), (4, 12, 4.5))):
        for i in range(17): t = i / 16; k.c(4 + 92 * t, y + d * 4 * t * (1 - t) * (1 if row == 0 else 1.6), r, k.m if i % 2 else k.s, 1 if i % 2 else .75)
    for x in (20, 50, 80):
        for j in range(5): k.c(x, 46 + j * 9, 4.6 - j * .4, k.m if j % 2 else k.s, .95)
        k.p(petal(x, 88, 0, 11, math.pi / 2, 4))
def kites(k):
    for x, y, q, o in ((34, 30, 22, 1), (72, 48, 15, .7), (28, 74, 11, .5)):
        k.p(f"M{x} {y-q} L{x+q*.8} {y} L{x} {y+q} L{x-q*.8} {y} Z", o=o); k.ln(f"M{x} {y-q} L{x} {y+q} M{x-q*.8} {y} L{x+q*.8} {y}", 1.2, k.b); k.ln(f"M{x} {y+q} Q{x+8} {y+q+6} {x+2} {y+q+12}", 1.4, k.s)
def fireworks(k):
    for x, y, r, n, o in ((36, 36, 28, 14, 1), (74, 60, 20, 12, .7), (28, 78, 14, 10, .5)):
        for a in ring(k, n): k.ln(f"M{x+r*.35*math.cos(a):.1f} {y+r*.35*math.sin(a):.1f} L{x+r*.8*math.cos(a):.1f} {y+r*.8*math.sin(a):.1f}", 1.8, o=o); k.c(x + r * math.cos(a), y + r * math.sin(a), 1.7, k.s, o)
def gopuram(k):
    for i in range(6): k.r(16 + i * 6, 80 - i * 12, 68 - i * 12, 10, o=1 if i % 2 == 0 else .6, rad=1)
    k.r(8, 90, 84, 6); k.r(44, 70, 12, 20, k.b, 6); k.c(50, 12, 4); k.ln("M50 8 L50 2", 2)
    for i in range(5): k.c(28 + i * 11, 85, 1.6, k.b)
def jharokha(k):
    k.p("M14 96 L14 44 C14 34 26 34 28 26 C32 12 44 12 50 4 C56 12 68 12 72 26 C74 34 86 34 86 44 L86 96 Z"); k.p("M26 96 L26 50 C26 42 34 42 36 35 C39 25 46 24 50 18 C54 24 61 25 64 35 C66 42 74 42 74 50 L74 96 Z", k.b)
    k.c(50, 60, 10, k.s, .6); k.r(26, 80, 48, 3, k.s); [k.r(30 + i * 9, 83, 2.4, 13, k.s) for i in range(5)]
def peacock(k):
    for r, o in ((44, .25), (34, .5), (24, 1)): k.p(f"M50 {50-r} C{50+r} {50-r} {50+r*.8} {50+r*.7} 50 {50+r} C{50-r*.8} {50+r*.7} {50-r} {50-r} 50 {50-r} Z", o=o)
    k.c(50, 46, 10, k.b); k.c(50, 46, 5, k.s)
    for i in range(9): a = math.pi * (.1 + .1 * i); k.ln(f"M{50+46*math.cos(a+math.pi):.1f} {50+46*math.sin(a+math.pi):.1f} L{50+50*math.cos(a+math.pi):.1f} {50+50*math.sin(a+math.pi):.1f}", 1.5)
def paisley(k):
    for dx, dy, f, o in ((0, 0, 1, 1), (46, 44, .62, .6)):
        q = lambda x, y: f"{dx + x * f:.1f} {dy + y * f:.1f}"
        k.p(f"M{q(30, 8)} C{q(58, 2)} {q(78, 34)} {q(64, 62)} C{q(52, 86)} {q(16, 84)} {q(12, 56)} C{q(10, 36)} {q(30, 28)} {q(42, 38)} C{q(44, 24)} {q(40, 14)} {q(30, 8)} Z", o=o)
        k.c(dx + 38 * f, dy + 58 * f, 11 * f, k.b); k.c(dx + 38 * f, dy + 58 * f, 5 * f, k.s)
def moon(k):
    k.p("M62 10 C34 10 18 30 18 52 C18 76 38 92 60 90 C44 82 36 68 36 50 C36 32 46 18 62 10 Z")
    for x, y, r in ((70, 36, 9), (84, 60, 5), (60, 62, 5), (80, 18, 4)): k.p(star(x, y, r), k.s)
def lantern(k):
    for x, y, f in ((30, 12, 1), (72, 26, .75)):
        k.ln(f"M{x} 0 L{x} {y}", 1.6); k.r(x - 8 * f, y, 16 * f, 5 * f, rad=1); k.p(f"M{x-16*f} {y+16*f} L{x-8*f} {y+5*f} L{x+8*f} {y+5*f} L{x+16*f} {y+16*f} L{x+12*f} {y+50*f} L{x-12*f} {y+50*f} Z", o=.75)
        k.p(f"M{x} {y+18*f} C{x+8*f} {y+30*f} {x+6*f} {y+38*f} {x} {y+42*f} C{x-6*f} {y+38*f} {x-8*f} {y+30*f} {x} {y+18*f} Z", k.b); k.r(x - 9 * f, y + 50 * f, 18 * f, 5 * f, rad=1)
def tree(k):
    k.p("M46 96 L48 58 L52 58 L54 96 Z", k.s)
    for x, y, r, o in ((50, 34, 24, 1), (28, 46, 16, .7), (72, 46, 16, .7), (38, 20, 13, .55), (63, 18, 13, .55)): k.c(x, y, r, o=o)
    for x, y in ((42, 30), (58, 40), (50, 18), (30, 48), (70, 44)): k.c(x, y, 2.6, k.b)
    k.r(18, 95, 64, 3, rad=1.5)
def hills(k):
    k.c(72, 26, 13, k.s, .8); k.p("M0 70 L24 36 L44 62 L64 30 L100 74 L100 100 L0 100 Z", o=.4); k.p("M0 82 Q26 58 52 78 T100 76 L100 100 L0 100 Z", o=.7); k.p("M0 94 Q34 78 66 90 T100 90 L100 100 L0 100 Z")
def waves(k):
    for i in range(5): y = 24 + i * 16; k.p(f"M0 {y} Q12.5 {y-12} 25 {y} T50 {y} T75 {y} T100 {y} L100 100 L0 100 Z", o=.22 + i * .05)
    k.c(26, 14, 9, k.s)
def sunrise(k):
    for i in range(13): a = math.pi + math.pi * i / 12; k.p(petal(50, 74, 34, 66, a, 2.6), o=.6 if i % 2 else 1)
    k.p(arc(50, 74, 27, math.pi, 2 * math.pi) + " Z"); k.r(4, 78, 92, 3); k.r(18, 85, 64, 3, o=.6); k.r(34, 92, 32, 3, o=.35)
def city(k):
    for x, w, h, o in ((4, 14, 44, .5), (20, 12, 66, 1), (34, 16, 36, .6), (52, 10, 78, 1), (64, 16, 52, .5), (82, 14, 62, .8)):
        k.r(x, 96 - h, w, h, rad=1, o=o); [k.r(x + 3, 96 - h + 5 + j * 9, w - 6, 3, k.b, 1, .7) for j in range(int(h // 9) - 1)]
    k.r(0, 95, 100, 3)
def balloons(k):
    for x, y, r, o in ((32, 28, 18, 1), (64, 22, 15, .6), (52, 48, 16, .8)): k.c(x, y, r, o=o); k.c(x - r * .35, y - r * .35, r * .2, k.b, .7); k.ln(f"M{x} {y+r} Q{x+6} {y+r+16} 50 96", 1.2, k.s)
def cake(k):
    k.r(14, 62, 72, 28, rad=4); k.r(26, 38, 48, 26, rad=4, o=.7); k.p("M14 68 Q20 78 26 68 T38 68 T50 68 T62 68 T74 68 T86 68 L86 64 L14 64 Z", k.b, o=.8)
    for x in (36, 50, 64): k.r(x - 1.5, 24, 3, 14, k.s); k.p(petal(x, 24, 0, 11, -math.pi / 2, 4))
    k.r(6, 90, 88, 4, rad=2)
def gift(k):
    k.r(16, 44, 68, 48, rad=3); k.r(10, 32, 80, 14, rad=3, o=.75); k.r(44, 32, 12, 60, k.b, o=.85); k.p("M50 32 C30 32 22 10 36 10 C46 10 50 24 50 32 C50 24 54 10 64 10 C78 10 70 32 50 32 Z", "", k.m, 4)
def bunting(k):
    for y0, o in ((8, 1), (44, .6)):
        k.ln(f"M0 {y0} Q50 {y0+22} 100 {y0}", 1.6, k.s)
        for i in range(8): t = (i + .5) / 8; x = 100 * t; y = y0 + 44 * t * (1 - t); k.p(f"M{x-5:.1f} {y:.1f} L{x+5:.1f} {y:.1f} L{x:.1f} {y+15:.1f} Z", o=o if i % 2 else o * .6)
def confetti(k):
    # circles, sticks, small squares and triangles
    for i in range(54):
        x, y = 4 + (i * 57 % 92), 4 + (i * i * 7 + i * 31) % 92; col = k.m if i % 3 else k.s
        if i % 4 == 0: k.c(x, y, 2.2, col)
        elif i % 4 == 1: k.ln(f"M{x-3} {y-2} L{x+3} {y+2}", 2, col)
        elif i % 4 == 2: k.r(x - 2, y - 2, 4, 4, col, .6)
        else: k.p(f"M{x} {y-3} L{x+3} {y+2} L{x-3} {y+2} Z", col)
def tiles(k):
    for i in range(4):
        for j in range(4):
            x, y = i * 25, j * 25; q = (i * 3 + j * 5) % 4
            k.r(x, y, 25, 25, o=.12 if (i + j) % 2 else .28)
            if q == 0: k.p(f"M{x} {y} Q{x+25} {y} {x+25} {y+25} L{x} {y+25} Z", o=.8)
            elif q == 1: k.c(x + 12.5, y + 12.5, 8, k.s)
            elif q == 2: k.p(f"M{x} {y+25} L{x+12.5} {y} L{x+25} {y+25} Z", o=.55)
            else: k.p(f"M{x+25} {y} Q{x} {y} {x} {y+25} L{x+25} {y+25} Z", k.s, o=.6)
def arcs(k):
    for i in range(5): k.p(arc(0, 100, 92 - i * 18, -math.pi / 2, 0), "", k.m if i % 2 == 0 else k.s, 8, .9 - i * .1)
    k.c(76, 22, 10, k.s)
def bubbles(k):
    for x, y, r, o in ((30, 36, 28, .35), (62, 56, 32, .3), (72, 22, 16, .7), (24, 78, 14, .8), (48, 14, 7, 1)): k.c(x, y, r, o=o)
    k.p(arc(62, 56, 32, 0, 2 * math.pi, 30) + " Z", "", k.s, 1.6)
def mosaic(k):
    for i in range(5):
        for j in range(5): x, y = i * 20, j * 20; k.p(f"M{x} {y} L{x+20} {y} L{x} {y+20} Z", o=.2 + ((i * 2 + j) % 5) * .16); k.p(f"M{x+20} {y} L{x+20} {y+20} L{x} {y+20} Z", k.s, o=.12 + ((i + j * 3) % 4) * .15)
def halftone(k):
    for i in range(10):
        for j in range(10): k.c(5 + i * 10, 5 + j * 10, .8 + 4 * ((i + (9 - j)) / 18), o=.9)
def chevrons(k):
    for i in range(6): y = 8 + i * 16; k.ln(f"M2 {y+10} L26 {y} L50 {y+10} L74 {y} L98 {y+10}", 5, k.m if i % 2 == 0 else k.s, 1 - i * .1)
def branch(k):
    k.ln("M50 98 C46 70 54 44 50 6", 2.4)
    for i in range(7): y = 86 - i * 12; k.p(petal(50, y, 2, 34 - i * 2, -.5, 7), o=.9 if i % 2 else .55); k.p(petal(50, y - 5, 2, 34 - i * 2, math.pi + .5, 7), o=.55 if i % 2 else .9)
def flowers(k):
    for x, y, r, n, o in ((34, 32, 24, 8, .85), (72, 56, 18, 6, .6), (30, 78, 14, 7, 1)):
        for a in ring(k, n): k.p(petal(x, y, r * .2, r, a, r * .34), o=o)
        k.c(x, y, r * .26, k.s)
def teacup(k):
    k.p("M16 44 L72 44 C72 72 62 84 44 84 C26 84 16 72 16 44 Z"); k.ln("M72 50 C90 48 88 70 68 70", 5); k.r(8, 88, 74, 4, rad=2, o=.7); k.r(24, 54, 5, 16, k.b, 2.5, .7)
    for x in (32, 44, 56): k.ln(f"M{x} 38 C{x-7} 30 {x+7} 22 {x} 12", 2.4, k.s)
def thali(k):
    k.c(50, 50, 46); k.c(50, 50, 40, k.b); k.c(50, 50, 38, o=.16)
    for i, a in enumerate(ring(k, 6)): k.c(50 + 25 * math.cos(a), 50 + 25 * math.sin(a), 10, k.m if i % 2 else k.s, .9); k.c(50 + 25 * math.cos(a), 50 + 25 * math.sin(a), 6.5, k.b, .55)
    k.p("M38 54 Q50 34 62 54 Z"); k.r(36, 54, 28, 3, rad=1.5)
def books(k):
    for i, (x, w, o) in enumerate(((14, 70, 1), (20, 66, .6), (10, 72, .8), (22, 56, .5))): y = 78 - i * 15; k.r(x, y, w, 13, rad=2, o=o); k.r(x + 6, y + 4, w - 22, 2, k.b, 1, .8); k.r(x + w - 10, y, 4, 13, k.b, 0, .6)
    k.p("M34 30 C42 22 50 26 52 30 C54 26 62 22 70 30 L70 12 C62 4 54 8 52 12 C50 8 42 4 34 12 Z", k.s); k.r(6, 92, 88, 3, rad=1.5)
def trophy(k):
    k.p("M28 10 L72 10 C72 40 64 54 50 56 C36 54 28 40 28 10 Z"); k.ln("M28 18 C10 16 12 40 33 42 M72 18 C90 16 88 40 67 42", 4.5); k.r(46, 56, 8, 18); k.r(32, 74, 36, 8, rad=2); k.r(26, 84, 48, 8, rad=2, o=.7); k.p(star(50, 29, 11), k.b)
def seal(k):
    k.p("M32 58 L22 98 L38 88 L46 98 L50 66 Z", o=.6); k.p("M68 58 L78 98 L62 88 L54 98 L50 66 Z", o=.6); k.p(star(50, 40, 38, 18, .86)); k.c(50, 40, 26, k.b); k.c(50, 40, 22, k.s, .35); k.p(star(50, 40, 15))
def laurel(k):
    for side in (-1, 1):
        for i in range(8): a = math.pi / 2 + side * (.35 + i * .3); x, y = 50 + 38 * math.cos(a), 50 + 38 * math.sin(a); k.p(petal(x, y, 0, 18, a - side * .9 + math.pi * 0 + side * math.pi / 2, 5), o=.95 - i * .06)
    k.p(star(50, 50, 16), k.s); k.r(42, 90, 16, 3, rad=1.5)
def bulb(k):
    k.c(50, 40, 26); k.p("M38 60 L62 60 L60 74 L40 74 Z"); k.r(40, 77, 20, 4, rad=2, o=.8); k.r(43, 83, 14, 4, rad=2, o=.6); k.ln("M42 42 L47 50 L53 40 L58 48", 2.6, k.b)
    for a in (-math.pi / 2, -math.pi / 2 - .7, -math.pi / 2 + .7, math.pi, 0): k.ln(f"M{50+32*math.cos(a):.1f} {40+32*math.sin(a):.1f} L{50+39*math.cos(a):.1f} {40+39*math.sin(a):.1f}", 3, k.s)
def music(k):
    for i in range(5): k.ln(f"M2 {30+i*9} C30 {20+i*9} 60 {44+i*9} 98 {28+i*9}", 1.2, k.s, .8)
    for x, y, o in ((24, 62, 1), (54, 70, .7), (80, 56, 1)): k.c(x, y, 7, o=o); k.r(x + 4.6, y - 34, 2.6, 34, o=o)
    k.p("M28.6 28 L43 34 L43 42 L28.6 36 Z"); k.p("M84.6 22 L98 28 L98 36 L84.6 30 Z")
def mic(k):
    k.r(36, 8, 28, 48, rad=14); [k.r(40, 18 + i * 8, 20, 2.4, k.b, 1.2, .7) for i in range(4)]; k.ln("M26 40 C26 76 74 76 74 40", 4.5); k.r(47.6, 66, 4.8, 18); k.r(32, 84, 36, 6, rad=3)
    for r in (36, 44): k.ln(arc(50, 34, r, -.45, .45), 2.6, k.s); k.ln(arc(50, 34, r, math.pi - .45, math.pi + .45), 2.6, k.s)
def cricket(k):
    k.p("M60 4 L68 10 L58 26 L50 20 Z", k.s); k.p("M50 20 L62 28 L34 80 C28 88 14 80 20 70 Z"); k.ln("M46 34 L30 66", 1.6, k.b); k.c(74, 70, 13, o=.8); k.ln("M66 62 Q76 70 70 82", 1.8, k.b); [k.r(84 + i * 5, 22, 2.6, 36, k.s, 1) for i in range(3)]; k.r(83, 19, 15, 3, k.s, 1)
def rickshaw(k):
    k.p("M14 30 Q16 18 30 18 L68 18 Q80 20 82 44 L90 52 L90 74 L10 74 L10 44 Z"); k.p("M22 44 L24 28 L44 28 L44 44 Z", k.b); k.p("M50 28 L66 28 Q73 30 74 44 L50 44 Z", k.b); k.r(10, 52, 80, 5, k.s, 0, .8)
    for x in (26, 74): k.c(x, 76, 11, k.b); k.c(x, 76, 9); k.c(x, 76, 3.6, k.b)
    k.c(87, 60, 3, k.b)
def train(k):
    k.r(10, 26, 80, 44, rad=10); k.r(18, 36, 14, 14, k.b, 3); k.r(37, 36, 14, 14, k.b, 3); k.r(56, 36, 24, 14, k.b, 3); k.r(10, 56, 80, 4, k.s); [k.c(x, 74, 6) for x in (24, 42, 60, 78)]; k.r(0, 82, 100, 3); [k.r(4 + i * 12, 86, 6, 4, k.s, 1) for i in range(8)]; k.ln("M30 26 L40 12 L60 12 L70 26", 2, k.s)
def boat(k):
    k.p("M8 64 L92 64 C86 82 74 86 50 86 C26 86 14 82 8 64 Z"); k.r(48, 10, 3, 54); k.p("M54 12 C82 24 84 44 80 58 L54 58 Z", o=.8); k.p("M45 18 C30 30 24 46 22 58 L45 58 Z", k.s, o=.7); k.ln("M0 92 Q12 86 25 92 T50 92 T75 92 T100 92", 2.6, k.s)
def umbrella(k):
    k.p("M8 50 C10 22 30 8 50 8 C70 8 90 22 92 50 Q85 42 78 50 Q71 42 64 50 Q57 42 50 50 Q43 42 36 50 Q29 42 22 50 Q15 42 8 50 Z"); k.ln("M50 48 L50 84 C50 94 36 94 36 84", 3.6); [k.p(petal(x, y, 0, 9, math.pi / 2, 3), k.s) for x, y in ((16, 62), (30, 72), (66, 64), (78, 76), (88, 60))]
def bag(k):
    k.p("M18 34 L82 34 L88 92 L12 92 Z"); k.ln("M34 44 L34 26 C34 8 66 8 66 26 L66 44", 4, k.s); k.p(star(50, 64, 15), k.b); 
def tag(k):
    k.p("M10 16 L54 10 L92 50 L54 92 L12 54 Z"); k.c(28, 30, 6.5, k.b); k.ln("M28 30 C16 8 4 10 2 2", 2.4, k.s); k.c(46, 46, 5.5, k.b); k.c(62, 62, 5.5, k.b); k.ln("M64 42 L44 66", 4.4, k.b)
def tailor(k):
    k.c(26, 76, 12, "", 0); k.p(arc(26, 76, 12, 0, 6.29, 24) + " Z", "", k.m, 5); k.p(arc(58, 80, 12, 0, 6.29, 24) + " Z", "", k.m, 5); k.p("M32 66 L70 8 L74 14 L42 70 Z"); k.p("M52 70 L22 12 L28 8 L62 68 Z", o=.7); k.ln("M72 34 C96 34 70 56 92 60 C100 66 84 76 90 92", 2, k.s)
def palette(k):
    k.p("M50 12 C80 12 96 34 92 54 C88 70 70 60 64 70 C60 80 68 90 48 90 C22 90 8 70 8 50 C8 28 26 12 50 12 Z"); [k.c(x, y, r, k.b, .9) for x, y, r in ((30, 36, 7), (52, 28, 6), (72, 38, 6), (24, 58, 6), (38, 74, 5))]
def camera(k):
    k.r(8, 28, 84, 56, rad=8); k.p("M34 28 L40 16 L60 16 L66 28 Z"); k.c(50, 56, 20, k.b); k.c(50, 56, 15); k.c(50, 56, 7, k.b, .8); k.r(74, 36, 10, 6, k.b, 2)
def pot(k):      # the Pongal pot, boiling over
    k.p("M26 34 L74 34 L70 42 C90 54 86 88 50 92 C14 88 10 54 30 42 Z"); k.r(22, 28, 56, 8, rad=4, o=.75); k.p("M28 28 Q32 14 40 22 Q46 8 54 20 Q64 10 72 28 Z", k.s, o=.8); k.ln("M18 62 Q34 70 50 62 T82 62", 2.4, k.b); [k.c(x, 74, 2.4, k.b) for x in (34, 50, 66)]
def drum(k):
    k.p("M20 28 L80 28 C92 44 92 56 80 72 L20 72 C8 56 8 44 20 28 Z"); k.r(16, 24, 7, 52, k.s, 3); k.r(77, 24, 7, 52, k.s, 3); k.ln("M24 30 L38 70 L50 30 L62 70 L76 30", 2, k.b); k.ln("M30 4 L46 20 M72 4 L58 20", 3.4)
def heart(k):
    k.p("M50 88 C10 58 6 34 20 22 C32 12 46 18 50 32 C54 18 68 12 80 22 C94 34 90 58 50 88 Z"); k.ln("M24 40 C24 32 30 28 36 29", 3.4, k.b, .8); k.p("M84 92 C74 84 73 78 77 75 C80 73 83 75 84 78 C85 75 88 73 91 75 C95 78 94 84 84 92 Z", k.s)
def marks(k):
    for x in (8, 54): k.p(f"M{x} 62 C{x} 34 {x+12} 20 {x+34} 14 L{x+36} 24 C{x+24} 28 {x+18} 36 {x+18} 44 L{x+36} 44 L{x+36} 80 L{x} 80 Z", o=1 if x == 8 else .65)
def birds(k):
    k.c(70, 28, 15, k.s, .7)
    for x, y, f in ((14, 46, 1), (46, 30, .7), (42, 66, .85), (76, 56, .6), (18, 80, .5)): k.ln(f"M{x-12*f} {y-6*f} Q{x-4*f} {y-10*f} {x} {y} Q{x+4*f} {y-10*f} {x+12*f} {y-6*f}", 3 * f + .8)
def envelope(k):
    k.r(8, 26, 84, 58, rad=5); k.ln("M10 30 L50 62 L90 30", 3.4, k.b); k.p("M50 56 C40 48 38 42 43 38 C47 36 50 39 50 43 C50 39 53 36 57 38 C62 42 60 48 50 56 Z", k.s); k.ln("M26 14 L40 14 M54 14 L80 14", 3, k.s)
def hands(k):      # two palms together, drawn plainly: fingers, thumbs, sleeves
    k.p("M49 10 C43 14 37 34 35 52 C33 62 28 70 24 78 L40 88 C45 80 49 72 49 62 Z"); k.p("M51 10 C57 14 63 34 65 52 C67 62 72 70 76 78 L60 88 C55 80 51 72 51 62 Z", o=.75)
    k.ln("M44 30 L43 52 M56 30 L57 52", 1.4, k.b, .7); k.p("M22 76 L42 88 L36 98 L14 86 Z", k.s); k.p("M78 76 L58 88 L64 98 L86 86 Z", k.s)
    for a in (-2.7, -2.2, -.95, -.45): k.ln(f"M{50+26*math.cos(a):.1f} {34+26*math.sin(a):.1f} L{50+36*math.cos(a):.1f} {34+34*math.sin(a):.1f}", 2.4, k.s)
def ladder(k):
    for i in range(6): k.r(8 + i * 14, 84 - i * 14, 14, 10 + i * 14, o=.35 + i * .13)
    k.ln("M10 70 L78 6", 3, k.s); k.p("M84 0 L80 14 L70 4 Z", k.s)
ART = {f.__name__: f for f in (diya, lotus, rangoli, kolam, garland, kites, fireworks, gopuram, jharokha, peacock, paisley, moon, lantern, tree, hills, waves, sunrise, city, balloons, cake, gift, bunting, confetti, tiles, arcs, bubbles, mosaic, halftone, chevrons, branch, flowers, teacup, thali, books, trophy, seal, laurel, bulb, music, mic, cricket, rickshaw, train, boat, umbrella, bag, tag, tailor, palette, camera, pot, drum, heart, marks, birds, envelope, hands, ladder)}
WORDS = dict(diya="lamp Diwali Deepavali Karthigai Deepam", lotus="lotus flower", rangoli="rangoli Diwali Onam", kolam="kolam Pongal Thai Puthandu Tamil New Year", garland="marigold wedding Vinayagar Chathurthi Aadi Perukku", kites="kite Sankranti", fireworks="fireworks Diwali Deepavali new year", gopuram="temple Chithirai Navaratri Golu Thiruvizha", jharokha="palace window", peacock="peacock feather", paisley="mango saree", moon="moon Eid Ramzan Bakrid", lantern="lantern Christmas Eid Ramzan", tree="tree nature", hills="hills travel", waves="sea", sunrise="sunrise morning", city="city buildings", balloons="balloons birthday", cake="cake birthday", gift="gift", bunting="flags party", confetti="party", tiles="tiles", arcs="curves", bubbles="circles", mosaic="triangles", halftone="dots", chevrons="lines", branch="leaves", flowers="flowers", teacup="tea coffee", thali="food meals", books="books school", trophy="winner sport", seal="award", laurel="award honour", bulb="idea", music="music song", mic="singing stage", cricket="cricket sport", rickshaw="auto travel", train="train travel", boat="boat Onam", umbrella="rain", bag="shopping", tag="sale", tailor="tailor clothes", palette="art", camera="photo studio", pot="Pongal pot", drum="drum temple festival", heart="love", marks="words", birds="birds sky", envelope="letter", hands="vanakkam namaste", ladder="growth business")

PICK = {      # 21 drawings for each category, chosen for it, in the order of the arrangements
 "invite": "garland lotus gopuram paisley rangoli flowers balloons peacock kolam jharokha branch cake lantern hands heart confetti bunting diya drum moon envelope",
 "visiting": "city tailor camera teacup ladder mosaic rickshaw waves thali bag palette books arcs tiles train bulb mic halftone chevrons tree bubbles",
 "photo": None,
 "festival": "diya kolam pot rangoli moon fireworks lantern kites boat drum lotus garland flowers sunrise gopuram hands birds peacock paisley bunting tree",
 "offer": "tag bag teacup thali gift tailor umbrella confetti camera rickshaw books chevrons pot halftone cricket tiles mic fireworks mosaic flowers palette",
 "certificate": "seal laurel trophy books bulb ladder cricket music palette lotus arcs mosaic chevrons mic branch sunrise tiles rangoli halftone bubbles train",
 "menu": "teacup thali pot flowers umbrella branch lantern bag sunrise boat tree waves paisley hills lotus tiles arcs garland bubbles kolam city",
 "quote": "marks birds hills sunrise branch boat moon tree bulb waves lotus ladder bubbles arcs heart mosaic halftone chevrons umbrella hands train",
 "status": "sunrise balloons moon hills music heart birds boat diya waves city kites flowers fireworks tree camera rickshaw rangoli confetti branch peacock",
 "resume": "books bulb ladder palette camera mic tailor city tiles arcs mosaic halftone chevrons bubbles waves hills branch tree train envelope marks",
 "poster": "fireworks music mic drum balloons confetti cricket camera sunrise city kites bunting lantern rickshaw boat umbrella trophy halftone chevrons mosaic peacock",
 "letter": "envelope marks birds branch flowers heart lotus hands tree hills moon sunrise waves arcs bubbles paisley teacup books tiles bulb lantern",
 "thanks": "heart flowers hands gift balloons lotus envelope birds branch confetti cake garland sunrise bunting diya teacup paisley arcs tree lantern peacock",
}

# ---------------------------------------------------------------- arrangements: parts of the page from 0 to 1. Each: name, panels, pictures [(box, behind, strength)], title box, body box, align
A, B = "accent", "bg"
def R(x, y, w, h, c=A, r=0, o=1): return ("r", x, y, w, h, c, r, o)
TALL = [
 ("Picture on top", [], [((.18, .05, .64, .42), B, 1)], (.08, .5, .84, .18, B), (.1, .7, .8, .25, B), "m"),
 ("Words first", [], [((.36, .5, .6, .46), B, 1)], (.08, .07, .84, .2, B), (.08, .29, .56, .24, B), "s"),
 ("Left pillar", [R(0, 0, .36, 1)], [((.04, .3, .28, .4), A, 1)], (.42, .1, .52, .34, B), (.42, .48, .52, .42, B), "s"),
 ("Right pillar", [R(.66, 0, .34, 1), R(.06, .06, .54, .012)], [((.69, .05, .28, .3), A, 1), ((.69, .64, .28, .3), A, .6)], (.06, .1, .55, .36, B), (.06, .52, .55, .4, B), "s"),
 ("Double frame", [R(.03, .025, .94, .95, A, 16), R(.045, .037, .91, .926, B, 12), R(.065, .053, .87, .894, A, 9, .12)], [((.36, .08, .28, .22), B, 1)], (.12, .33, .76, .22, B), (.14, .59, .72, .31, B), "m"),
 ("Soft background", [R(.12, .2, .76, .6, B, 14), R(.12, .2, .76, .012, A, 0), R(.12, .788, .76, .012, A, 0)], [((0, .0, 1, .19), B, .9), ((0, .81, 1, .19), B, .9)], (.17, .25, .66, .22, B), (.17, .5, .66, .26, B), "m"),
 ("Night poster", [R(0, 0, 1, 1)], [((.5, .03, .47, .4), A, 1)], (.07, .42, .86, .24, A), (.07, .69, .8, .25, A), "s"),
 ("Slant", [("p", [(0, 0), (1, 0), (1, .34), (0, .56)], A, 1)], [((.08, .05, .42, .36), A, 1)], (.3, .57, .64, .17, B), (.3, .76, .64, .2, B), "e"),
 ("Middle band", [R(0, .36, 1, .24)], [((.3, .04, .4, .29), B, 1)], (.06, .38, .88, .2, A), (.08, .66, .84, .28, B), "m"),
 ("Ground floor", [R(0, .68, 1, .32)], [((.24, .26, .52, .38), B, 1)], (.06, .06, .88, .18, B), (.08, .72, .84, .24, A), "m"),
 ("Two corners", [], [((.02, .02, .36, .27), B, 1), ((.62, .71, .36, .27), B, 1)], (.12, .31, .76, .18, B), (.12, .51, .5, .42, B), "s"),
 ("Big circle", [("c", .5, .36, .43, A, 1)], [((.38, .05, .24, .16), A, 1)], (.2, .23, .6, .28, A), (.1, .73, .8, .22, B), "m"),
 ("Ticket", [R(.06, .04, .88, .92, A, 18, .14), ("c", .06, .4, .05, B, 1), ("c", .94, .4, .05, B, 1), ("d", .14, .4, .86, .4)], [((.3, .08, .4, .28), B, 1)], (.13, .44, .74, .18, B), (.13, .64, .74, .28, B), "m"),
 ("Three tiles", [R(.06, .05, .28, .21, A, 10), R(.36, .05, .28, .21, A, 10, .16), R(.66, .05, .28, .21, A, 10)], [((.1, .07, .2, .17), A, 1), ((.4, .07, .2, .17), B, 1), ((.7, .07, .2, .17), A, 1)], (.06, .31, .88, .22, B), (.06, .56, .88, .38, B), "s"),
 ("Side ribbon", [R(.05, 0, .17, 1, A, 0, .14)], [((.065, .04, .14, .15), B, 1), ((.065, .3, .14, .15), B, .7), ((.065, .55, .14, .15), B, 1), ((.065, .81, .14, .15), B, .7)], (.29, .08, .65, .3, B), (.29, .42, .65, .5, B), "s"),
 ("Arch", [("a", .16, .33, .68, .67, A, 1)], [((.3, .4, .4, .24), A, 1)], (.06, .06, .88, .22, B), (.23, .68, .54, .28, A), "m"),
 ("Magazine", [R(.06, .31, .88, .006), R(.06, .95, .88, .006)], [((.46, .36, .5, .54), B, 1)], (.06, .04, .88, .25, B), (.06, .36, .36, .54, B), "s"),
 ("Framed print", [R(0, 0, 1, 1, A, 0, .16), R(.14, .06, .72, .64, B, 4), R(.19, .1, .62, .38, A, 2)], [((.28, .13, .44, .32), A, 1)], (.18, .51, .64, .16, B), (.1, .74, .8, .22, B), "m"),
 ("Four squares", [R(0, 0, .5, .5), R(.5, .5, .5, .5, A, 0, .14)], [((.56, .06, .38, .38), B, 1), ((.06, .56, .38, .38), B, .6)], (.04, .05, .42, .4, A), (.54, .55, .42, .4, B), "s"),
 ("Raised sheet", [R(0, 0, 1, .56), R(0, .46, 1, .2, B, 26), R(0, .56, 1, .44, B), R(.44, .49, .12, .009, A, 2, .5)], [((.22, .04, .56, .39), A, 1)], (.07, .52, .86, .18, B), (.07, .72, .86, .23, B), "s"),
 ("Badge and title", [("c", .17, .13, .12, A, 1), R(.06, .25, .88, .005, A, 0, .5), R(.06, .28, .88, .52, A, 12, .1)], [((.1, .075, .14, .11), A, 1), ((.38, .82, .24, .16), B, .8)], (.33, .05, .61, .17, B), (.1, .31, .8, .46, B), "s"),
]
WIDE = [
 ("Picture left", [], [((.04, .1, .38, .8), B, 1)], (.46, .1, .5, .34, B), (.46, .48, .5, .42, B), "s"),
 ("Picture right", [], [((.6, .08, .37, .84), B, 1)], (.05, .12, .52, .32, B), (.05, .48, .52, .42, B), "s"),
 ("Left pillar", [R(0, 0, .32, 1)], [((.04, .2, .24, .6), A, 1)], (.37, .1, .58, .34, B), (.37, .49, .58, .42, B), "s"),
 ("Right pillar", [R(.7, 0, .3, 1), R(.05, .86, .58, .02)], [((.73, .18, .24, .64), A, 1)], (.05, .1, .6, .32, B), (.05, .45, .6, .37, B), "e"),
 ("Double frame", [R(.02, .035, .96, .93, A, 14), R(.032, .055, .936, .89, B, 11), R(.045, .078, .91, .844, A, 8, .1)], [((.41, .1, .18, .27), B, 1)], (.12, .38, .76, .2, B), (.16, .6, .68, .29, B), "m"),
 ("Curtains", [R(.2, .1, .6, .8, B, 10), R(.2, .1, .6, .015), R(.2, .885, .6, .015)], [((0, .1, .19, .8), B, .9), ((.81, .1, .19, .8), B, .9)], (.23, .16, .54, .3, B), (.23, .49, .54, .36, B), "m"),
 ("Night poster", [R(0, 0, 1, 1)], [((.62, .06, .35, .6), A, 1)], (.05, .12, .55, .36, A), (.05, .53, .55, .39, A), "s"),
 ("Slant", [("p", [(.56, 0), (1, 0), (1, 1), (.38, 1)], A, 1)], [((.66, .18, .3, .64), A, 1)], (.04, .1, .48, .36, B), (.04, .5, .37, .42, B), "s"),
 ("Middle band", [R(0, .34, 1, .28)], [((.41, .04, .18, .27), B, 1)], (.05, .36, .9, .24, A), (.1, .66, .8, .29, B), "m"),
 ("Ground floor", [R(0, .62, 1, .38)], [((.06, .08, .28, .48), B, 1)], (.38, .1, .57, .44, B), (.06, .66, .88, .3, A), "s"),
 ("Two corners", [], [((.02, .03, .2, .4), B, 1), ((.78, .57, .2, .4), B, 1)], (.24, .1, .7, .33, B), (.06, .5, .68, .42, B), "s"),
 ("Big circle", [("c", .25, .5, .23, A, 1), ("k", .25, .5, .245, A)], [((.15, .25, .2, .5), A, 1)], (.53, .12, .43, .34, B), (.53, .5, .43, .4, B), "s"),
 ("Ticket", [R(.02, .05, .96, .9, A, 14, .13), ("c", .7, .05, .035, B, 1), ("c", .7, .95, .035, B, 1), ("v", .7, .14, .86)], [((.74, .2, .2, .6), B, 1)], (.06, .13, .6, .32, B), (.06, .48, .6, .4, B), "s"),
 ("Three tiles", [R(.78, .05, .18, .28, A, 8), R(.78, .36, .18, .28, A, 8, .16), R(.78, .67, .18, .28, A, 8)], [((.8, .08, .14, .22), A, 1), ((.8, .39, .14, .22), B, 1), ((.8, .7, .14, .22), A, 1)], (.05, .08, .68, .36, B), (.05, .48, .68, .44, B), "s"),
 ("Top ribbon", [R(0, .04, 1, .22, A, 0, .14)], [((.04, .06, .12, .18), B, 1), ((.24, .06, .12, .18), B, .7), ((.44, .06, .12, .18), B, 1), ((.64, .06, .12, .18), B, .7), ((.84, .06, .12, .18), B, 1)], (.06, .31, .88, .27, B), (.06, .61, .88, .33, B), "m"),
 ("Arch", [("a", .06, .1, .3, .9, A, 1)], [((.11, .32, .2, .5), A, 1)], (.42, .08, .54, .38, B), (.42, .5, .54, .42, B), "m"),
 ("Magazine", [R(.04, .39, .92, .01), R(.04, .94, .92, .01)], [((.04, .44, .34, .46), B, 1)], (.04, .05, .92, .31, B), (.43, .44, .53, .46, B), "s"),
 ("Framed print", [R(0, 0, 1, 1, A, 0, .16), R(.05, .09, .36, .82, B, 4), R(.07, .13, .32, .74, A, 2)], [((.1, .2, .26, .6), A, 1)], (.46, .12, .5, .33, B), (.46, .49, .5, .41, B), "s"),
 ("Four squares", [R(0, 0, .5, .5), R(.5, .5, .5, .5, A, 0, .14)], [((.62, .05, .26, .4), B, 1), ((.12, .55, .26, .4), B, .6)], (.03, .06, .44, .38, A), (.53, .53, .44, .44, B), "s"),
 ("Raised sheet", [R(0, 0, .5, 1), R(.4, 0, .2, 1, B, 22), R(.5, 0, .5, 1, B)], [((.06, .14, .28, .72), A, 1)], (.45, .1, .51, .36, B), (.45, .5, .51, .41, B), "e"),
 ("Badge and title", [("c", .12, .24, .085, A, 1), R(.04, .46, .92, .008, A, 0, .5), R(.04, .5, .64, .44, A, 10, .1)], [((.075, .14, .09, .2), A, 1), ((.74, .52, .2, .4), B, .8)], (.24, .07, .72, .34, B), (.07, .53, .58, .38, B), "s"),
]

def move(d, fx, fy, f):
    out, i = [], 0
    for tok in re.findall(r"[A-Za-z]|-?\d+(?:\.\d+)?", d):
        if tok.isalpha(): out.append(tok)
        else: out.append(str(n1((fx if i % 2 == 0 else fy) + float(tok) * f))); i += 1
    return " ".join(out)
def draw(art, box, behind, strength):
    x, y, w, h = box; f = min(w, h) / 100; ox, oy = x + (w - 100 * f) / 2, y + (h - 100 * f) / 2
    k = Pen("onAccent", "onAccent", "accent") if behind == A else Pen("accent", "ink", "bg"); ART[art](k); out = []
    for o in k.ops:
        if o[0] == "c":
            if o[4]: out.append(["c", n1(ox + o[1] * f), n1(oy + o[2] * f), n1(o[3] * f), o[4], round(o[5] * strength, 2)]) if o[5] else None
        elif o[0] == "r": out.append(["r", n1(ox + o[1] * f), n1(oy + o[2] * f), n1(o[3] * f), n1(o[4] * f), o[5], n1(o[6] * f), round(o[7] * strength, 2)])
        else: out.append(["p", move(o[1], ox, oy, f), o[2], o[3], round(o[4] * f, 2), round(o[5] * strength, 2)])
    return out
def panels(ps, w, h):
    out = []; q = min(w, h)
    for p in ps:
        if p[0] == "r": out.append(["r", n1(p[1] * w), n1(p[2] * h), n1(p[3] * w), n1(max(p[4] * h, 1.2)), p[5], p[6], p[7]])
        elif p[0] == "c": out.append(["c", n1(p[1] * w), n1(p[2] * h), n1(min(p[3] * w, p[2] * h - 4) if p[3] > .4 else p[3] * w), p[4], p[5]])
        elif p[0] == "k": out.append(["p", move(arc(p[1] * w, p[2] * h, p[3] * w, 0, 2 * math.pi, 40) + " Z", 0, 0, 1), "", p[4], 2, 1])
        elif p[0] == "p": out.append(["p", "M " + " L ".join(f"{n1(a * w)} {n1(b * h)}" for a, b in p[1]) + " Z", p[2], "", 0, p[3]])
        elif p[0] == "a": x, y, pw, ph = p[1] * w, p[2] * h, p[3] * w, p[4] * h; r = min(pw / 2, ph * .4); out.append(["p", move(f"M{x:.1f} {y+ph:.1f} L{x:.1f} {y+r:.1f} C{x:.1f} {y+r*.4:.1f} {x+pw*.22:.1f} {y:.1f} {x+pw/2:.1f} {y:.1f} C{x+pw*.78:.1f} {y:.1f} {x+pw:.1f} {y+r*.4:.1f} {x+pw:.1f} {y+r:.1f} L{x+pw:.1f} {y+ph:.1f} Z", 0, 0, 1), p[5], "", 0, p[6]])
        elif p[0] == "d": [out.append(["c", n1((p[1] + (p[3] - p[1]) * i / 24) * w), n1(p[2] * h), 1.5, "accent", .6]) for i in range(25)]
        elif p[0] == "v": [out.append(["c", n1(p[1] * w), n1((p[2] + (p[3] - p[2]) * i / 20) * h), 1.5, "accent", .6]) for i in range(21)]
    return out
def words(st, t, b, al, w, h):
    if st["key"] == "quote" and t[2] * t[3] < .125 and b[2] * b[3] > t[2] * t[3]: t, b = b, t      # the bigger place is for the quote
    if st["key"] == "quote" and t[4] == b[4] and abs(t[0] - b[0]) < .06 and b[1] >= t[1] and b[2] > t[2] * .8:      # a quote is long: its words take most of the room under them too
        end = b[1] + b[3]; cut = end - max(.1, b[3] * .3); t = (t[0], t[1], t[2], cut - .03 - t[1], t[4]); b = (b[0], cut, b[2], end - cut, b[4])
    q = min(w, h); ink = lambda on, first: "onAccent" if on == A else "ink" if first else "soft"; pad = .0
    tx, ty, tw, th, ton = t; out = [["t", "title", n1(tx * w), n1(ty * h), n1(tw * w), n1(th * h), n1(min(q * (.085 if st["key"] == "quote" else .115), th * h * .62)), "onAccent" if ton == A else "ink", 800, al, "b" if b[1] >= ty + th - .01 and st["key"] != "quote" else "m"]]
    bx, by, bw, bh, bon = b; fs = st["body"]; share = [(9 if len(fs) < 3 else 3) if f.endswith("*") else 6 if (st["key"], f) == ("letter", "line") else 2 if f in ("line", "where", "address") else 1.3 for f in fs]; gap = .035 * bh; free = bh - gap * (len(fs) - 1); y = by
    for i, (f, n) in enumerate(zip(fs, share)):
        fh = free * n / sum(share)
        if len(fs) == 1: fh = min(fh, .14)
        box = [n1(bx * w), n1(y * h), n1(bw * w), n1(fh * h)]
        if f.endswith("*"): out.append(["l", f[:-1], *box, n1(q * .04), ink(bon, True)])
        else: out.append(["t", f, *box, n1(min(q * (.05 if i == 0 else .04), fh * h * .62)), ink(bon, i == 0), 700 if i == 0 else 400, al, "t"])
        y += fh + gap
    return out

# Each round puts every drawing with a different arrangement (turned on by 5), with another colour and the sample words in one language.
ROUNDS = ("en", "hi", "ta", "en")
# Creative Studio (owner 19 Dec): the first round keeps its colours; the later rounds spread over all twelve looks of mobile/src/lib/designKinds.ts
LOOKS12 = ("sky", "indigo", "rose", "saffron", "night", "marigold", "temple", "royal", "coral", "ocean", "gold", "plum")
SAY = {"invite": ("शुभ विवाह", "திருமண அழைப்பிதழ்"), "visiting": ("शर्मा टेलर्स", "முருகன் டெய்லர்ஸ்"), "photo": ("यादें", "நினைவுகள்"),
 "festival": ("दीपावली की शुभकामनाएँ", "இனிய பொங்கல் நல்வாழ்த்துகள்"), "offer": ("20% छूट", "20% தள்ளுபடி"), "certificate": ("प्रशस्ति पत्र", "பாராட்டுச் சான்றிதழ்"),
 "menu": ("चाय की दुकान", "தேநீர் கடை"), "quote": ("मेहनत ही सफलता की कुंजी है", "முயற்சி திருவினையாக்கும்"), "status": ("आज का दिन", "இன்றைய நாள்"),
 "thanks": ("धन्यवाद", "நன்றி"), "resume": ("रिज़्यूमे", "சுயவிவரம்"), "poster": ("संगीत संध्या", "இசை நிகழ்ச்சி"), "letter": ("प्रिय माँ", "அன்புள்ள அம்மா")}
LANG = {"en": "english", "hi": "hindi हिन्दी", "ta": "tamil தமிழ்"}
def build_all():
    out = build(0)
    for r in range(1, len(ROUNDS)): out["templates"] += build(r)["templates"]
    hero = build_hero(); out["sets"].update(hero["sets"]); out["templates"] += hero["templates"]
    return out
def build(rnd=0):
    sets, rows = {}, []; lang = ROUNDS[rnd]
    for key, st in SETS.items():
        if rnd and st.get("photo"): continue      # a photo card has no drawing: another round would only be another colour, which is not a new design
        st["key"] = key; w, h = st["w"], st["h"]; plan = WIDE if w / h > 1.2 else TALL
        sets[key] = {"name": st["name"], "w": w, "h": h, "mm": st["mm"], "need": st["need"], "photo": bool(st.get("photo")), "fields": [dict(key=k, label=l, max=m, **({"hint": x} if x else {}), **({"lines": 8} if k in ("items", "work", "study") or (key, k) == ("letter", "line") else {"lines": 3} if m > 100 else {})) for k, l, m, x in st["fields"]]}
        arts = (PICK[key] or "").split(); arts = arts[5 * rnd:] + arts[:5 * rnd]
        assert st.get("photo") or (len(arts) == len(set(arts)) == len(plan)), (key, len(arts), [a for a in arts if arts.count(a) > 1])
        for i, (nm, ps, pics, t, b, al) in enumerate(plan):
            if nm == "Big circle" and plan is TALL: pics = [((.38, .36 - min(.43 * w, .36 * h - 4) / h * .84, .24, .16), A, 1)]      # inside the circle's top on any page
            ops = [["r", 0, 0, w, h, "bg", 0, 1]]; pos = panels(ps, w, h); photo = st.get("photo")
            if photo and nm == "Soft background": ops.append(["f", 0, 0, w, h]); ops += pos
            else:
                ops += pos
                for j, (box, behind, s) in enumerate(pics):
                    px = (box[0] * w, box[1] * h, box[2] * w, box[3] * h)
                    ops += [["f", *map(n1, px)]] if photo else draw(arts[i], px, behind, s)
            ops += words(st, t, b, al, w, h)
            rows.append({"id": f"{key}-{i + 1:02d}" if rnd == 0 else f"{key}-{rnd}{i + 1:02d}", "set": key, "name": f"{nm}" if photo else f"{arts[i].capitalize()}, {nm.lower()}", "tags": f"{st['name']} {nm} {'photo' if photo else WORDS[arts[i]]}".lower(), "look": ["sky", "rose", "indigo", "saffron", "night"][(i + len(key) + rnd * 2) % 5] if rnd == 0 else LOOKS12[(i * 5 + len(key) + rnd * 3) % 12], "ops": ops})
            if rnd: rows[-1]["tags"] += f" {LANG[lang]}"
            if lang != "en": rows[-1].update(lang=lang, say={"title": SAY[key][lang == "ta"]})
    return {"v": 1, "sets": sets, "templates": rows}
# ---- Hero posters (owner 27 Dec 2026, vibeloop2; features.heroPosters, OFF): the person's own photo in a film-poster scene: a sky in bands, a glowing
# horizon, a dark ground, a drawn crew of silhouettes at the sides (our own figures, nobody real) and big rough letters with a shadow. Ten kinds of
# person, each with its own colours and prop, as a poster (4:5) and as a story (9:16). Colours here are fixed hex values: the scene, not the palette.
HERO_SETS = {
 "hero": dict(name="Hero poster", w=400, h=500, mm=[148, 185]),
 "herostory": dict(name="Hero story", w=360, h=640, mm=[108, 192]),
}
HERO_FIELDS = [dict(key="title", label="Name", max=24, hint="Hari"), dict(key="top", label="Occasion", max=30, hint="Happy Birthday"),
               dict(key="line", label="One line about them", max=60, lines=2, hint="Master of mass action"), dict(key="from", label="From", max=40, hint="From all of us")]
# key, name, tags, sky top, sky middle, horizon glow, ground, title fill, title shadow, prop
HERO_KINDS = [
 ("director", "Director", "film director cinema clapboard mass birthday", "#2A1A3A", "#C2471F", "#F7A33B", "#6B2E12", "#FFD27A", "#3A1606", "clap"),
 ("police", "Police officer", "police officer uniform cap duty birthday", "#0F1F3D", "#1F4F8A", "#8FC1F0", "#1B2A3D", "#F2F5FA", "#0A1426", "cap"),
 ("doctor", "Doctor", "doctor hospital stethoscope birthday thanks", "#0D2B2B", "#1A8A8A", "#BFF0EA", "#123A3A", "#FFFFFF", "#062222", "steth"),
 ("teacher", "Teacher", "teacher school book guru birthday farewell", "#2B1B0E", "#A6522B", "#F5C98A", "#4A2A14", "#FFF1C9", "#2B1206", "book"),
 ("farmer", "Farmer", "farmer field harvest sickle pongal birthday", "#14301B", "#5F8F2B", "#F3D36B", "#3B2A12", "#FFF4B0", "#1C2A0C", "sickle"),
 ("chef", "Chef", "chef cook kitchen hotel birthday opening", "#2C0F12", "#B22A2E", "#FFC27A", "#3C1A12", "#FFF3E0", "#2A0A08", "hat"),
 ("builder", "Builder", "builder engineer helmet site opening birthday", "#1C1F2A", "#6E7891", "#F3B13C", "#2E2A24", "#FFC94A", "#1A160C", "helmet"),
 ("player", "Player", "cricket player sports bat match win birthday", "#0E2A3F", "#1F7FBF", "#F6E27A", "#2F6A2E", "#FFFFFF", "#0A1E2E", "bat"),
 ("singer", "Singer", "singer music mic concert stage birthday", "#1A0B2E", "#6D2FA6", "#F68BB5", "#2A1230", "#FFE6F2", "#200A2E", "mic"),
 ("business", "Business owner", "business owner shop company launch success birthday", "#101418", "#3A4756", "#E9C46A", "#1E2328", "#F4D27A", "#0C0E10", "case"),
]
def hex_mix(a, b, t):
    """The colour t of the way from a to b."""
    A = [int(a[i:i + 2], 16) for i in (1, 3, 5)]; B = [int(b[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(x + (y - x) * t):02x}" for x, y in zip(A, B))
def figure(x, base, s, prop, ink):
    """One silhouette standing at x (its middle), feet on base, s = its height. Head, body, legs and the kind's prop: a dozen numbers, nothing real."""
    hd = s * .11; out = [["c", n1(x), n1(base - s + hd), n1(hd), ink, .92]]
    body = f"M{n1(x - s * .17)} {n1(base - s * .74)} Q{n1(x)} {n1(base - s * .82)} {n1(x + s * .17)} {n1(base - s * .74)} L{n1(x + s * .2)} {n1(base - s * .36)} L{n1(x + s * .12)} {n1(base - s * .36)} L{n1(x + s * .1)} {n1(base)} L{n1(x + s * .03)} {n1(base)} L{n1(x)} {n1(base - s * .3)} L{n1(x - s * .03)} {n1(base)} L{n1(x - s * .1)} {n1(base)} L{n1(x - s * .12)} {n1(base - s * .36)} L{n1(x - s * .2)} {n1(base - s * .36)} Z"
    out.append(["p", body, ink, "", 0, .92])
    y = base - s * .55      # where a hand holds its prop
    if prop == "clap": out.append(["r", n1(x + s * .18), n1(y - s * .08), n1(s * .16), n1(s * .12), ink, 1, .92])
    elif prop == "cap": out.append(["r", n1(x - hd * 1.1), n1(base - s - hd * .15), n1(hd * 2.2), n1(hd * .5), ink, 1, .92])
    elif prop == "steth": out.append(["p", f"M{n1(x - s * .08)} {n1(base - s * .7)} Q{n1(x)} {n1(base - s * .5)} {n1(x + s * .08)} {n1(base - s * .7)}", "", "#DDEFEF", n1(max(1, s * .02)), .9])
    elif prop == "book": out.append(["r", n1(x + s * .14), n1(y - s * .04), n1(s * .14), n1(s * .1), "#F5E6C8", 0, .9])
    elif prop == "sickle": out.append(["p", f"M{n1(x + s * .2)} {n1(y)} Q{n1(x + s * .36)} {n1(y - s * .12)} {n1(x + s * .24)} {n1(y - s * .22)}", "", "#D9D9D9", n1(max(1, s * .02)), .9])
    elif prop == "hat": out.append(["r", n1(x - hd * .9), n1(base - s - hd * 1.1), n1(hd * 1.8), n1(hd * 1.1), "#F4F1EA", 2, .92])
    elif prop == "helmet": out.append(["p", f"M{n1(x - hd * 1.05)} {n1(base - s + hd * .1)} Q{n1(x)} {n1(base - s - hd * 1.1)} {n1(x + hd * 1.05)} {n1(base - s + hd * .1)} Z", "#F3B13C", "", 0, .95])
    elif prop == "bat": out.append(["p", f"M{n1(x + s * .2)} {n1(y - s * .02)} L{n1(x + s * .26)} {n1(y + s * .34)} L{n1(x + s * .2)} {n1(y + s * .35)} L{n1(x + s * .15)} {n1(y)} Z", "#E8D7B0", "", 0, .95])
    elif prop == "mic": out += [["p", f"M{n1(x + s * .18)} {n1(y)} L{n1(x + s * .24)} {n1(y - s * .16)}", "", ink, n1(max(1, s * .025)), .92], ["c", n1(x + s * .25), n1(y - s * .18), n1(s * .035), "#C9C9C9", .95]]
    elif prop == "case": out.append(["r", n1(x + s * .16), n1(y + s * .02), n1(s * .16), n1(s * .12), ink, 1, .92])
    return out
def real_light(w, h, top, glow, ground):
    """Owner 29 Dec, "photorealistic, cinematic, not cartoons": what a drawn page can do of it with flat shapes. A teal-and-amber grade, a bloom of
    stacked glows at the horizon, haze above the ground, three light rays from the top corner, a vignette in bands and two soft shadow pools on the
    ground where the drawn crew stood. No figures: the person's own photo is the only person on the page."""
    ops = [["r", 0, 0, w, n1(h * .5), "#0E4A5A", 0, .10], ["r", 0, n1(h * .5), w, n1(h * .5), "#C77A2A", 0, .10]]      # the grade: cool above, warm below
    hz = h * .6 * .82
    for j, (hh, a) in enumerate(((.06, .14), (.12, .09), (.2, .06), (.3, .035))): ops.append(["r", 0, n1(hz - h * hh / 2), w, n1(h * hh), glow, 0, a])      # the bloom
    for j in range(3): ops.append(["r", 0, n1(h * (.62 + j * .04)), w, n1(h * .05), hex_mix(glow, "#FFFFFF", .5), 0, round(.08 - j * .02, 2)])      # haze above the ground
    for j, (x2, a) in enumerate(((.55, .07), (.75, .05), (.95, .035))): ops.append(["p", f"M0 0 L{n1(w * .12 * (j + 1))} 0 L{n1(w * x2)} {n1(h * .62)} L{n1(w * (x2 - .18))} {n1(h * .62)} Z", "#FFF4D6", "", 0, a])      # light rays
    for j in range(5):      # the vignette: five bands at each edge, darker outward
        a = round(.05 + j * .04, 2); d = n1(min(w, h) * .03 * (5 - j))
        ops += [["r", 0, 0, w, d, "#000000", 0, a], ["r", 0, n1(h - d), w, d, "#000000", 0, a], ["r", 0, 0, d, h, "#000000", 0, a], ["r", n1(w - d), 0, d, h, "#000000", 0, a]]
    for x in (.18, .82): ops += [["r", n1(w * x - w * .16), n1(h * .9), n1(w * .32), n1(h * .05), hex_mix(ground, "#000000", .6), n1(h * .025), .32], ["r", n1(w * x - w * .1), n1(h * .912), n1(w * .2), n1(h * .028), "#000000", n1(h * .014), .28]]      # shadow pools
    return ops

def hero_ops(i, kind, w, h, real=False):
    key, nm, tags, top, mid, glow, ground, fill, shadow, prop = kind; ops = [["f", 0, 0, w, h]]      # the person's photo fills the page
    sky = h * .6
    for j in range(8):      # the sky in bands over the photo: strongest at the top, gone by the middle
        t = j / 7; ops.append(["r", 0, n1(sky * t), w, n1(sky / 7 + 1), hex_mix(top, mid, t), 0, n1(.62 - .5 * t)])
    ops.append(["r", 0, n1(sky * .82), w, n1(h * .2), glow, 0, .22])      # the horizon glow
    for j in range(5):      # the ground: dark warm bands rising from the bottom
        t = j / 4; ops.append(["r", 0, n1(h - h * .28 * (1 - t)), w, n1(h * .07 + 1), ground, 0, n1(.3 + .14 * j)])
    base = h * .93; ink = hex_mix(ground, "#000000", .55)
    if real: ops += real_light(w, h, top, glow, ground)
    else:
        for x, s in ((w * .11, h * .22), (w * .26, h * .19), (w * .74, h * .19), (w * .89, h * .22)): ops += figure(x, base - (h * .22 - s) * .35, s, prop, ink)
    tx = n1(w * .05 + (i % 3) * 4); tw = n1(w * .9 - (i % 3) * 8); ty = n1(h * .14 + (i % 5) * 2); th = n1(h * .17)
    ops += [["t", "top", n1(w * .1), n1(h * .07), n1(w * .8), n1(h * .05), n1(w * .045), "#FFF4D6", 700, "m", "m"],
            *([["t", "title", n1(tx + 6), n1(ty + 9), tw, th, n1(w * .19), hex_mix(shadow, "#000000", .5), 800, "m", "m"], ["t", "title", n1(tx + 4), n1(ty + 6), tw, th, n1(w * .19), hex_mix(shadow, "#000000", .25), 800, "m", "m"]] if real else []),      # a soft shadow: three steps, darker further away
            ["t", "title", n1(tx + 2), n1(ty + 3), tw, th, n1(w * .19), shadow, 800, "m", "m"], ["t", "title", tx, ty, tw, th, n1(w * .19), fill, 800, "m", "m"],
            ["t", "line", n1(w * .08), n1(h * .9), n1(w * .84), n1(h * .055), n1(w * .04), "#FFF4D6", 700, "m", "m"],
            ["t", "from", n1(w * .08), n1(h * .958), n1(w * .84), n1(h * .032), n1(w * .028), "#F2E6CF", 400, "m", "m"]]
    return ops
def build_hero():
    sets = {k: {"name": st["name"], "w": st["w"], "h": st["h"], "mm": st["mm"], "need": "title", "photo": True, "fields": [dict(f) for f in HERO_FIELDS]} for k, st in HERO_SETS.items()}
    rows = []
    for sk, st in HERO_SETS.items():
        for i, kind in enumerate(HERO_KINDS):
            rows.append({"id": f"{sk}-{i + 1:02d}", "set": sk, "name": f"{kind[1]}, {st['name'].lower()}", "tags": f"{st['name']} hero poster mass film {kind[2]}".lower(), "look": "saffron", "ops": hero_ops(i, kind, st["w"], st["h"]), "real": hero_ops(i, kind, st["w"], st["h"], real=True)})      # real: the page under the photoreal style switch
    return {"sets": sets, "templates": rows}

if __name__ == "__main__":
    d = build_all(); p = pathlib.Path(__file__).parents[1] / "app" / "data" / "design_templates.json"
    p.write_text('{"v":1,"sets":' + json.dumps(d["sets"], ensure_ascii=False) + ',"templates":[\n' + ",\n".join(json.dumps(r, ensure_ascii=False, separators=(",", ":")) for r in d["templates"]) + "\n]}\n")
    print(len(d["templates"]), "templates,", len({r["name"].split(",")[0] for r in d["templates"]}), "drawings/names,", p.stat().st_size // 1024, "KB")
