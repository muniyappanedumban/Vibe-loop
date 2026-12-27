"""Reads from the code which switches a door asks (vibeloop3, 27 Dec), for test_switch_needs.py: the switches that must all be on before a route
answers. It follows the helpers a route calls, with the switch name they are given. What it can't follow it leaves out, so it never blames wrongly
for that; a door it can't read is simply not checked."""
import ast
import functools
import importlib
import inspect
import textwrap

from fastapi.routing import APIRoute

from app import feature_center as FC, feature_registry as FR, flags_enforce as FE, main, realtime as RT, rji_ai as RA, shop_admin as SA
from app.config_resolver import BASE

F = BASE["features"]


@functools.lru_cache(None)
def tree(f):
    try: return ast.parse(textwrap.dedent(inspect.getsource(f))).body[0]
    except Exception: return None
def ev(e,g,b):
    try: return eval(compile(ast.Expression(e),'','eval'),g,b)
    except Exception: return None
def res(c,g,b):
    f=ev(c.func,g,b); return inspect.unwrap(f) if inspect.isfunction(f) else None
def bind(f,c,g,b):
    out={}
    try: ps=list(inspect.signature(f).parameters.values())
    except Exception: return out
    for p in ps:
        if isinstance(p.default,(str,bool)): out[p.name]=p.default
    for p,a in zip(ps,c.args):
        v=ev(a,g,b); out.pop(p.name,None)
        if isinstance(v,(str,bool)): out[p.name]=v
    for k in c.keywords:
        v=ev(k.value,g,b) if k.arg else None; out.pop(k.arg,None)
        if isinstance(v,(str,bool)): out[k.arg]=v
    return out
def pos(e,g,b,d):
    """switches that must be on for e to be true"""
    if d>6: return set()
    if isinstance(e,ast.BoolOp):
        s=[pos(x,g,b,d) for x in e.values]
        return set().union(*s) if isinstance(e.op,ast.And) else set.intersection(*s)
    if isinstance(e,ast.UnaryOp) and isinstance(e.op,ast.Not): return neg(e.operand,g,b,d)
    if isinstance(e,ast.Compare) and len(e.ops)==1 and isinstance(e.comparators[0],ast.Constant):
        t=e.comparators[0].value
        if isinstance(e.ops[0],(ast.Is,ast.Eq)): return pos(e.left,g,b,d) if t is True else neg(e.left,g,b,d) if t is False else set()
        if isinstance(e.ops[0],(ast.IsNot,ast.NotEq)): return neg(e.left,g,b,d) if t is True else pos(e.left,g,b,d) if t is False else set()
        return set()
    if isinstance(e,ast.Call):
        n=getattr(e.func,'id',getattr(e.func,'attr',''))
        if n=='bool' and e.args: return pos(e.args[0],g,b,d)
        if n=='all' and e.args and isinstance(e.args[0],ast.GeneratorExp):
            ge=e.args[0]; it=ev(ge.generators[0].iter,g,b); out=set()
            if isinstance(it,(tuple,list,set)) and isinstance(ge.generators[0].target,ast.Name):
                for x in it: out|=pos(ge.elt,g,{**b,ge.generators[0].target.id:x},d)
            return out
        if n=='get' and e.args and 'features' in ast.unparse(e.func):
            k=ev(e.args[0],g,b); return {k} if k in F else set()
        f=res(e,g,b)
        if f is None:
            if n=='feature' and len(e.args)>2: k=ev(e.args[2],g,b); return {k} if k in F else set()
            return set()
        a=bind(f,e,g,b)
        if f is RT.feature: k=a.get('flag'); return {k} if k in F else set()
        if f is FR.asked or f is FC.may: k=a.get('key'); return {k} if k in F else set()
        if f is SA.on: return {'shop',a.get('part','shop')}&set(F)
        t=tree(f)
        if t is None or not hasattr(t,'body'): return set()
        rs=[x for x in ast.walk(t) if isinstance(x,ast.Return)]
        if not rs: return set()
        gg,ab=f.__globals__,loc(t,f.__globals__,a)
        out=None
        for r in rs:
            if isinstance(r.value,ast.Constant) and not r.value.value: continue
            s=pos(r.value,gg,ab,d+1) if r.value else set(); out=s if out is None else out&s
        return (out or set())|must(f,a,d+1)
    return set()
def neg(e,g,b,d):
    if isinstance(e,ast.BoolOp):
        s=[neg(x,g,b,d) for x in e.values]; return set().union(*s) if isinstance(e.op,ast.Or) else set.intersection(*s)
    if isinstance(e,ast.UnaryOp) and isinstance(e.op,ast.Not): return pos(e.operand,g,b,d)
    if isinstance(e,ast.Compare) and len(e.ops)==1 and isinstance(e.comparators[0],ast.Constant):
        t=e.comparators[0].value
        if isinstance(e.ops[0],(ast.IsNot,ast.NotEq)) and t is True: return pos(e.left,g,b,d)
        if isinstance(e.ops[0],(ast.Is,ast.Eq)) and t is False: return pos(e.left,g,b,d)
    return set()
def loc(t,g,b):
    b=dict(b)
    for x in ast.walk(t):
        if isinstance(x,ast.ImportFrom):
            try: m=importlib.import_module('.'*x.level+(x.module or ''),g.get('__package__')) if x.level else importlib.import_module(x.module)
            except Exception: continue
            for a in x.names:
                v=getattr(m,a.name,None)
                if v is None:
                    try: v=importlib.import_module(m.__name__+'.'+a.name)
                    except Exception: pass
                if v is not None: b[a.asname or a.name]=v
    return b
busy=set()
def must(f,b,d=0):
    if d>6 or f in busy: return set()
    t=tree(f)
    if t is None or not isinstance(t,(ast.FunctionDef,ast.AsyncFunctionDef)): return set()
    if not (f.__module__ or '').startswith('app'): return set()
    busy.add(f)
    try:
        g=f.__globals__; b=loc(t,g,b); out=set()
        def calls(n):
            if isinstance(n,(ast.Lambda,ast.IfExp,ast.BoolOp,ast.ListComp,ast.GeneratorExp,ast.DictComp,ast.SetComp,ast.FunctionDef,ast.Try)): return
            if isinstance(n,ast.Call): yield n
            for c in ast.iter_child_nodes(n): yield from calls(c)
        def body(st):
            out=set()
            for s in st:
                if isinstance(s,ast.If):
                    if s.body and isinstance(s.body[-1],ast.Raise) : out|=neg(s.test,g,b,d)
                    for c in calls(s.test): out|=one(c)
                    if any(isinstance(x,ast.Return) for x in s.body): return out,True
                    continue
                if isinstance(s,ast.With): o,q=body(s.body); out|=o; continue
                if isinstance(s,(ast.For,ast.While,ast.FunctionDef,ast.Try)): continue
                for c in calls(s): out|=one(c)
                if isinstance(s,ast.Return): return out,True
            return out,False
        def one(c):
            h=res(c,g,b)
            if h is None: return set()
            if h is RA.gate:
                a=bind(h,c,g,b); x=RA.CATALOGUE.get(a.get('fid')); return {'rji'}|({x[1]} if x else set())
            if h is SA.need: return {'shop',bind(h,c,g,b).get('part','shop')}&set(F)
            if h in (RT.feature,FC.may,FR.asked,SA.on): return set()
            return must(h,bind(h,c,g,b),d+1)
        for p in inspect.signature(f).parameters.values():
            dep=getattr(p.default,'dependency',None)
            if inspect.isfunction(dep): out|=must(inspect.unwrap(dep),{},d+1)|clos(dep,d)
        return out|body(t.body)[0]
    finally: busy.discard(f)
def clos(dep,d):
    if not dep.__closure__: return set()
    b={n:c.cell_contents for n,c in zip(dep.__code__.co_freevars,dep.__closure__) if isinstance(c.cell_contents,(str,bool))}
    return must(dep,b,d+1) if b else set()
def walk(rs):
    for r in rs:
        if isinstance(r,APIRoute): yield r,[]
        elif (i:=getattr(r,'original_router',None)) is not None: yield from walk(i.routes)
        elif hasattr(r,'routes'): yield from walk(r.routes)
def doors():
    """(method, path, the switches it asks)"""
    for r, _ in walk(main.app.routes):
        got = set(must(inspect.unwrap(r.endpoint), {}))
        for dp in r.dependencies or []:
            x = getattr(dp, "dependency", None)
            if inspect.isfunction(x): got |= must(x, {}) | clos(x, 0)
        for m in sorted(r.methods - {"HEAD", "OPTIONS"}):
            yield m, r.path, {FR.ALIASES.get(k, k) for k in got | {k for k in FE.flags_for(m, r.path.replace("{", "").replace("}", "")) if k in F}}
