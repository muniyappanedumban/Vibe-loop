"""Every call in backend/app to one of our own functions is bound to that function's signature: an unknown, missing, repeated or extra argument
fails here instead of as a TypeError in front of a user. Parsing only; nothing is imported or run.

    python3 scripts/check_calls.py            the files in this working tree
    python3 scripts/check_calls.py SHA ...    those commits (git archive)

NOT seen: methods; calls through variables, dicts or decorators; the positional part of a call with *args; names that a local variable shadows.
A planted control runs first every time, and too few calls bound is a failure, so the check can't go blind unnoticed."""
import ast, io, pathlib, subprocess, sys, tarfile

MIN_CALLS = 5000   # dcc845b0 has about 10,100
ROOT = pathlib.Path(__file__).resolve().parent.parent

def name_of(path):
  return path.removeprefix('backend/')[:-3].replace('/','.').removesuffix('.__init__'), path.endswith('__init__.py')
def tree_files():
  return {p.relative_to(ROOT).as_posix(): p.read_text() for p in sorted((ROOT/'backend/app').rglob('*.py'))}
def git_files(sha):
  t=tarfile.open(fileobj=io.BytesIO(subprocess.run(['git','archive',sha,'backend/app'],cwd=ROOT,capture_output=True,check=True).stdout))
  return {m.name: t.extractfile(m).read().decode() for m in t if m.name.endswith('.py')}

class Scope:
  def __init__(s,parent=None): s.n={};s.p=parent
  def get(s,k):
    while s:
      if k in s.n: return s.n[k]
      s=s.p
def run(files):
  src={}
  for path,code in files.items():
    m,pk=name_of(path); src[m]=(ast.parse(code),pk)
  defs={m:{n.name:n for n in t.body if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef))} for m,(t,_) in src.items()}
  bad,n,seen=[],0,set()
  def imp(node,mod,pk,sc):
    if isinstance(node,ast.Import):
      for a in node.names:
        if a.asname: sc.n[a.asname]=('mod',a.name)
      return
    base=node.module or ''
    if node.level:
      parts=mod.split('.') if pk else mod.split('.')[:-1]
      parts=parts[:len(parts)-(node.level-1)]; base='.'.join(parts+([node.module] if node.module else []))
    for a in node.names:
      if base+'.'+a.name in src: sc.n[a.asname or a.name]=('mod',base+'.'+a.name)
      elif a.name in defs.get(base,{}): sc.n[a.asname or a.name]=('fn',base,a.name)
      else: sc.n[a.asname or a.name]=None
  def bind(call,fn,where):
    nonlocal n
    if any(isinstance(a,ast.Starred) for a in call.args): return
    star=any(k.arg is None for k in call.keywords); A=fn.args; pos=[a.arg for a in A.posonlyargs+A.args]; n+=1; seen.add(fn.name)
    given=set(pos[:len(call.args)]); err=[]
    if len(call.args)>len(pos) and not A.vararg: err.append('too many positional')
    for k in call.keywords:
      if k.arg is None: continue
      if k.arg in given: err.append('twice '+k.arg)
      elif k.arg not in pos and k.arg not in [a.arg for a in A.kwonlyargs] and not A.kwarg: err.append('unknown '+k.arg)
      given.add(k.arg)
    if not star:
      miss=[p for p in pos[:len(pos)-len(A.defaults)] if p not in given]+[a.arg for a,d in zip(A.kwonlyargs,A.kw_defaults) if d is None and a.arg not in given]
      if miss: err.append('missing '+','.join(miss))
    if err: bad.append(f"{where}:{call.lineno} {fn.name}: {'; '.join(err)}")
  def stores(fn):
    s={a.arg for a in fn.args.posonlyargs+fn.args.args+fn.args.kwonlyargs}|{a.arg for a in (fn.args.vararg,fn.args.kwarg) if a}
    body=fn.body if isinstance(fn.body,list) else [fn.body]
    for b in body:
      for x in ast.walk(b):
        if isinstance(x,ast.Name) and isinstance(x.ctx,ast.Store): s.add(x.id)
        elif isinstance(x,(ast.FunctionDef,ast.AsyncFunctionDef)): s.add(x.name)
    return s
  def walk(node,mod,pk,sc):
    if isinstance(node,(ast.FunctionDef,ast.AsyncFunctionDef,ast.Lambda)):
      for d in getattr(node,'decorator_list',[])+node.args.defaults+[x for x in node.args.kw_defaults if x]: walk(d,mod,pk,sc)
      s=Scope(sc)
      for k in stores(node): s.n[k]=None
      body=node.body if isinstance(node.body,list) else [node.body]
      for b in body:
        for x in ast.walk(b):
          if isinstance(x,(ast.Import,ast.ImportFrom)): imp(x,mod,pk,s)
          elif isinstance(x,(ast.FunctionDef,ast.AsyncFunctionDef)) and x in body: s.n[x.name]=('local',x)
      for b in body: walk(b,mod,pk,s)
      return
    if isinstance(node,ast.ClassDef):
      for x in node.body: walk(x,mod,pk,Scope(sc))
      return
    if isinstance(node,ast.Call):
      f,t=node.func,None
      if isinstance(f,ast.Name): t=sc.get(f.id)
      elif isinstance(f,ast.Attribute) and isinstance(f.value,ast.Name):
        m=sc.get(f.value.id)
        if m and m[0]=='mod' and f.attr in defs.get(m[1],{}): t=('fn',m[1],f.attr)
      if t and t[0]=='fn':
        d=defs[t[1]][t[2]]; bind(node,d,mod)
      elif t and t[0]=='local': bind(node,t[1],mod)
    for c in ast.iter_child_nodes(node): walk(c,mod,pk,sc)
  for m,(t,pk) in src.items():
    sc=Scope()
    for k in defs[m]: sc.n[k]=('fn',m,k)
    for x in ast.walk(t):
      if isinstance(x,(ast.Import,ast.ImportFrom)) and x in t.body or isinstance(x,(ast.If,ast.Try)) and x in t.body: 
        for y in ast.walk(x):
          if isinstance(y,(ast.Import,ast.ImportFrom)): imp(y,m,pk,sc)
    for b in t.body: walk(b,m,pk,sc)
  return n,bad

CONTROL = {
 'backend/app/__init__.py': '',
 'backend/app/m.py': 'def f(a, b, c=1, *, d=2): pass\ndef need(*, k): pass\nasync def go(x): pass\ndef any_(*a, **k): pass\n',
 'backend/app/sub/__init__.py': 'from ..m import f as up\nup(1)\n',
 'backend/app/sub/deep.py': 'from .. import m\nfrom ..m import f\ndef q():\n    m.f(1)\n    f(1, 2)\n',
 'backend/app/z.py': """from . import m as M
from .m import f, f as g, any_
import app.m as full
M.f(1, 2, nope=3)
f(1)
g(1, 2, 3, 4)
f(1, 2, a=1)
M.need()
full.go()
def own(a): pass
own()
def inside(db):
    from .m import need as n
    n(z=1)
    def local(a): pass
    local()
    (lambda: f())()
async def waits(): await M.go(1, 2)
try:
    from .m import go as late
except ImportError: late = None
late()
f(1, 2); f(1, b=2, d=3); g(*[1, 2]); f(1, **{'b': 2}); M.need(k=1); any_(1, 2, z=3); own(a=1)
def shadow(f): f()
async def inside2():
    from .m import need as w
    w(z=1)
""",
}
EXPECTED = ['app.sub.deep:4 f: missing b', 'app.sub:2 f: missing b', 'app.z:11 own: missing a', 'app.z:14 need: unknown z; missing k', 'app.z:16 local: missing a', 'app.z:17 f: missing a,b',
            'app.z:18 go: too many positional', 'app.z:22 go: missing x', 'app.z:27 need: unknown z; missing k', 'app.z:4 f: unknown nope', 'app.z:5 f: missing b', 'app.z:6 f: too many positional', 'app.z:7 f: twice a', 'app.z:8 need: missing k', 'app.z:9 go: missing x']

def control():
  """Exactly the planted faults, nothing else. Returns what differs."""
  want=sorted(EXPECTED); got=sorted(run(CONTROL)[1])
  return [f'not found: {x}' for x in want if x not in got]+[f'wrongly found: {x}' for x in got if x not in want]

def main(args):
  if (d:=control()): print('CONTROL FAILED: this check is blind or wrong'); print(*('  '+x for x in d),sep='\n'); return 2
  bad=0
  for what in args or ['working tree']:
    n,b=run(git_files(what) if args else tree_files())
    if n<MIN_CALLS: print(f'{what}: only {n} calls bound, at least {MIN_CALLS} expected: this check is blind'); bad+=1
    print(f'{what}: {n} calls bound, {len(b)} wrong'); print(*('  '+x for x in b),sep='\n',end='\n' if b else ''); bad+=len(b)
  return 1 if bad else 0

if __name__=='__main__': sys.exit(main(sys.argv[1:]))
