"""Writes the still pictures of every festival from the same drawing the live page shows (g_fest.js). Run from the repository's root after a drawing or a colour changed; "small" or "large" makes only that set.
  small  backend/app/assets/live/fest/<id>.webp, 360×640       in the app
  large  backend/app/assets/festback/<id>.webp, 1440×1440 or 1200×1600 (a scene drawn for a phone)    behind a person in a photo (photo_tools.py); not the quiet days. It never goes to a phone by itself
Needs Google Chrome (CHROME=path) and nothing from the network. tests/test_festival_looks.py checks that every festival has its picture."""
import base64, json, os, pathlib, re, subprocess, sys, tempfile
A = pathlib.Path("backend/app/assets/live"); SETS = {"small": (A / "fest", 360, 640, 360, 640, 4 / 3, -60, .62), "large": (A.parent / "festback", 1440, 1440, 1200, 1600, 10 / 3, 0, .7)}; CHROME = os.environ.get("CHROME", "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
ALL = [{k: x[k] for k in ("id", "scene", "art", "pat", "look")} | {"calm": bool(x.get("calm"))} for x in json.loads(pathlib.Path("backend/app/data/festivals.json").read_text("utf-8"))["festivals"] if x["scene"] != "none"]
JS = """(()=>{const[F,PW,PH,SW,SH,k,dx,q]=%s,c=document.createElement('canvas'),x=c.getContext('2d');let o='';
for(const f of F){const pg=f.scene.startsWith('page:'),w=c.width=pg?PW:SW,h=c.height=pg?PH:SH,l=f.look;try{if(pg)FestivalArt.scene(x,{id:f.id,art:f.scene.slice(5),quiet:f.calm,colours:{deep:l[0],mid:l[1],main:l[2],second:l[3],light:l[4]}},w,h,2.2);
else{x.setTransform(k,0,0,k,dx,0);SC[f.scene](x,2.2,1,{a:l[2],b:l[3],c:l[4],art:f.art,pat:f.pat});}o+='\\n#'+f.id+' '+c.toDataURL('image/webp',q).split(',')[1];}catch(e){o+='\\n!'+f.id+' '+e.message;}}
document.body.textContent=o+'\\n#end x';})();"""
def main(which):
    out, *size = SETS[which]; F = [f for f in ALL if which == "small" or not f["calm"]]
    with tempfile.TemporaryDirectory() as d:
        p = pathlib.Path(d) / "p.html"; js = "".join(f"<script>{(A / n).read_text('utf-8')}</script>" for n in ("core.js", "real.js", "g_fest.js"))
        p.write_text(f"<!DOCTYPE html><meta charset=utf-8><body><script>const ABASE='';</script>{js}<script>{JS % json.dumps([F, *size])}</script>", "utf-8")
        t = subprocess.run([CHROME, "--headless=new", f"--user-data-dir={d}/c", "--no-first-run", "--timeout=60000", "--dump-dom", p.as_uri()], capture_output=True, text=True, timeout=170).stdout
    got = dict(re.findall(r"^#([\w-]+) ([\w+/=]+)$", t, re.M)); got.pop("end", None); bad = re.findall(r"^!(.*)$", t, re.M); assert len(got) == len(F) and not bad, (len(got), len(F), bad[:5], t[-300:])
    out.mkdir(exist_ok=True); [q.unlink() for q in out.glob("*.webp") if q.stem not in got]
    for i, b in got.items(): (out / f"{i}.webp").write_bytes(base64.b64decode(b))
    print(which, len(got), "pictures,", sum(q.stat().st_size for q in out.glob("*.webp")) // 1024, "KB")
if __name__ == "__main__": [main(w) for w in sys.argv[1:] or SETS]
