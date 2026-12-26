"""Writes the still picture of every festival (backend/app/assets/live/fest/<id>.webp, 360×640) from the same drawing the live page shows (g_fest.js). Run from the repository's root after a drawing or a colour changed.
Needs Google Chrome (CHROME=path) and nothing from the network. tests/test_festival_looks.py checks that every festival has its picture."""
import base64, json, os, pathlib, re, subprocess, tempfile
A = pathlib.Path("backend/app/assets/live"); OUT = A / "fest"; CHROME = os.environ.get("CHROME", "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
F = [{k: x[k] for k in ("id", "scene", "art", "pat", "look")} | {"calm": bool(x.get("calm"))} for x in json.loads(pathlib.Path("backend/app/data/festivals.json").read_text("utf-8"))["festivals"] if x["scene"] != "none"]
JS = """(()=>{const F=%s,c=document.createElement('canvas');c.width=360;c.height=640;const x=c.getContext('2d');let o='';
for(const f of F){x.setTransform(1,0,0,1,0,0);x.globalAlpha=1;x.clearRect(0,0,360,640);const l=f.look;try{if(f.scene.startsWith('page:'))FestivalArt.scene(x,{id:f.id,art:f.scene.slice(5),quiet:f.calm,colours:{deep:l[0],mid:l[1],main:l[2],second:l[3],light:l[4]}},360,640,2.2);
else{x.setTransform(4/3,0,0,4/3,-60,0);SC[f.scene](x,2.2,1,{a:l[2],b:l[3],c:l[4],art:f.art,pat:f.pat});}o+='\\n#'+f.id+' '+c.toDataURL('image/webp',.62).split(',')[1];}catch(e){o+='\\n!'+f.id+' '+e.message;}}
document.body.textContent=o+'\\n#end x';})();"""
def main():
    with tempfile.TemporaryDirectory() as d:
        p = pathlib.Path(d) / "p.html"; js = "".join(f"<script>{(A / n).read_text('utf-8')}</script>" for n in ("core.js", "real.js", "g_fest.js"))
        p.write_text(f"<!DOCTYPE html><meta charset=utf-8><body><script>const ABASE='';</script>{js}<script>{JS % json.dumps(F)}</script>", "utf-8")
        t = subprocess.run([CHROME, "--headless=new", f"--user-data-dir={d}/c", "--no-first-run", "--timeout=60000", "--dump-dom", p.as_uri()], capture_output=True, text=True, timeout=170).stdout
    got = dict(re.findall(r"^#([\w-]+) ([\w+/=]+)$", t, re.M)); got.pop("end", None); bad = re.findall(r"^!(.*)$", t, re.M); assert len(got) == len(F) and not bad, (len(got), len(F), bad[:5], t[-300:])
    OUT.mkdir(exist_ok=True); [q.unlink() for q in OUT.glob("*.webp") if q.stem not in got]
    for i, b in got.items(): (OUT / f"{i}.webp").write_bytes(base64.b64decode(b))
    print(len(got), "pictures,", sum(q.stat().st_size for q in OUT.glob("*.webp")) // 1024, "KB")
if __name__ == "__main__": main()
