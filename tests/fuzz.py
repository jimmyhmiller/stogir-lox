# fuzz.py CLOX FROM TO: random Lox programs, build/lox in several modes against CLOX (the C one): output,
# errors, stack traces and exit codes. Those that differ stay in build/fuzz.
import random,subprocess,sys,os,concurrent.futures as cf
R=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))+'/'; CLOX=sys.argv[1]
class G:
    def __init__(s,seed): s.r=random.Random(seed); s.n=0; s.out=[]; s.fuel=0
    def name(s,p='v'): s.n+=1; return f'{p}{s.n}'
    def atom(s,sc):
        r=s.r; k=r.random()
        if k<.55 and sc: return r.choice(sc)
        if k<.8: return str(r.choice([0,1,2,3,0.5,7,10,-1,100]))
        return r.choice(['nil','true','false','"a"','"bc"','o1','o2','o3','g1','g2','(0/0)'])
    def num(s,d,sc): # mostly numbers
        r=s.r
        if d<=0 or r.random()<.25: return s.atom(sc) if r.random()<.25 else (r.choice(s.nums) if s.nums and r.random()<.7 else str(r.randint(0,9)))
        k=r.random()
        if k<.6: return f'({s.num(d-1,sc)} {r.choice("+-*/+-")} {s.num(d-1,sc)})'
        if k<.65: return f'(-{s.num(d-1,sc)})'
        return s.expr(d-1,sc)
    def expr(s,d,sc):
        r=s.r; k=r.random()
        if d<=0: return s.atom(sc)
        if k<.25: return s.num(d,sc)
        if k<.4: return f'({s.num(d-1,sc)} {r.choice(["<",">","<=",">=","==","!="])} {s.num(d-1,sc)})'
        if k<.47: return f'({s.expr(d-1,sc)} {r.choice(["==","!="])} {s.expr(d-1,sc)})'
        if k<.55: return f'({s.expr(d-1,sc)} {r.choice(["and","or"])} {s.expr(d-1,sc)})'
        if k<.6: return f'!{s.expr(d-1,sc)}'
        if k<.72 and s.funs:
            f,a=r.choice(s.funs); return f'{f}({", ".join(s.num(d-1,sc) for _ in range(a))})'
        o=r.choice(['o1','o2','o3','o1','o2']+(['this'] if s.meth else []))
        if k<.85: return f'{o}.{r.choice(["x","y","z","x"])}'
        if k<.97: return f'{o}.{r.choice(["m","k","m"])}({s.num(d-1,sc)})'
        return f'K{r.randint(1,3)}({s.num(d-1,sc)}).x'
    def cond(s,sc): return s.expr(2,sc)
    def stmts(s,n,d,sc,infun,ind='  '):
        sc=list(sc); keep=list(s.nums)
        for _ in range(n): s.stmt(d,sc,infun,ind)
        s.nums=keep
    def stmt(s,d,sc,infun,ind):
        r=s.r; k=r.random(); o=s.out
        if k<.22:
            v=s.name(); isn=r.random()<.6; o.append(f'{ind}var {v} = {r.randint(0,9) if isn else s.expr(2,sc)};'); sc.append(v)
            if isn: s.nums.append(v)
        elif k<.42 and (s.nums or sc):
            v=r.choice(s.nums) if s.nums and r.random()<.7 else r.choice(sc) if sc else 'g1'
            if v not in s.loops: o.append(f'{ind}{v} = {s.num(2,sc) if r.random()<.9 else s.expr(2,sc)};')
        elif k<.5: o.append(f'{ind}{r.choice(["g1","g2"])} = {s.num(2,sc)};')
        elif k<.6: o.append(f'{ind}{r.choice(["o1","o2","o3"]+(["this"] if s.meth else []))}.{r.choice("xyzw")} = {s.expr(2,sc)};')
        elif k<.7 and d>0:
            o.append(f'{ind}if ({s.cond(sc)}) {{'); s.stmts(r.randint(1,3),d-1,sc,infun,ind+'  ')
            if r.random()<.5: o.append(f'{ind}}} else {{'); s.stmts(r.randint(1,3),d-1,sc,infun,ind+'  ')
            o.append(ind+'}')
        elif k<.8 and d>0 and s.depth<2:
            v=s.name('i'); s.depth+=1; s.loops.add(v)
            o.append(f'{ind}for (var {v} = 0; {v} < {r.choice([3,7,20,40])}; {v} = {v} + 1) {{'); s.nums.append(v)
            s.stmts(r.randint(1,4),d-1,sc+[v],infun,ind+'  '); s.nums.remove(v); o.append(ind+'}'); s.depth-=1
        elif k<.85: o.append(f'{ind}print {s.expr(2,sc)};')
        elif k<.9 and infun: o.append(f'{ind}if ({s.cond(sc)}) return{"" if s.init else " "+s.num(2,sc)};')
        elif k<.95 and d>0 and sc:
            f=s.name('c'); v=r.choice(sc); 
            o.append(f'{ind}fun {f}(q) {{ {"" if v in s.loops else f"{v} = {v} + q; " if r.random()<.6 else ""}return {v}; }}'); s.nums.append(v)
            o.append(f'{ind}{r.choice(["g1 = ","print ",""])}{f}({s.num(1,sc)});'); 
            if r.random()<.3: o.append(f'{ind}h1 = {f};')
        else: o.append(f'{ind}{s.expr(3,sc)};')
    def program(s):
        r=s.r; o=s.out; s.nums=[]; s.funs=[]; s.meth=False; s.init=False; s.loops=set(); s.depth=0
        o.append('var g1 = 1; var g2 = 2; var o1; var o2; var o3; fun h1(q) { return q; }')
        for c in range(1,4):
            o.append(f'class K{c}{f" < K{c-1}" if c>1 and r.random()<.6 else ""} {{')
            o.append('  init(a) { this.x = a; '+('this.y = 1; this.z = 2;' if r.random()<.6 else 'this.z = a; this.y = 3;')+' }')
            for m in 'mk':
                o.append(f'  {m}(a) {{ var n = 1;'); s.meth=True; s.nums=['a','n']; s.depth=1
                f=s.funs; s.funs=[]; s.noinv=True; s.stmts(r.randint(1,3),1,['a','n'],True,'    '); o.append(f'    return {s.simple()};\n  }}'); s.funs=f; s.meth=False; s.depth=0
            o.append('}')
        o.append('o1 = K1(1); o2 = K2(2); o3 = K3(3);')
        for i in range(r.randint(1,4)):
            f=s.name('f'); a=r.randint(0,3); ps=[f'p{j}' for j in range(a)]
            o.append(f'fun {f}({", ".join(ps)}) {{'); s.nums=list(ps); s.depth=1; s.stmts(r.randint(2,6),2,ps,True); o.append(f'  return {s.simple()};\n}}'); s.depth=0; s.nums=[]
            s.funs.append((f,a))
        o.append('for (var t = 0; t < 30; t = t + 1) {')
        s.nums=['t']; s.loops.add('t'); s.depth=1; s.stmts(r.randint(3,7),2,['t'],False)
        o.append('  g1 = h1(1); if (g1 == nil) g1 = 1; }'); o.append('print g1; print g2; print o1.x; print o2.y; print o3.z;')
        return '\n'.join(o)
    def simple(s): return s.r.choice(['g1','g2','1','nil','o1.x','o2.y']+s.nums)
modes=[{},{'LOX_USES':'0','LOX_WAIT':'1'},{'LOX_USES':'4','LOX_WAIT':'1'},{'LOX_USES':'2'},{'LOX_USES':'7','LOX_WAIT':'1','CLOX_GC_STRESS':'1'}]
def run(b,f,e):
    try:
        r=subprocess.run([b,f],capture_output=True,timeout=8,env=dict(os.environ,**e)); return (r.returncode,r.stdout,r.stderr)
    except subprocess.TimeoutExpired: return ('timeout',)
def one(seed):
    f=f'{R}build/fuzz/{seed}.lox'; open(f,'w').write(G(seed).program())
    c=run(CLOX,f,{})
    if c[0]=='timeout' or len(c[1])>2_000_000: os.remove(f); return (seed,'skip',0)
    bad=[i for i,m in enumerate(modes) if run(R+'build/lox',f,m)!=c]
    if not bad: os.remove(f)
    return (seed,bad,c[0])
os.makedirs(R+'build/fuzz',exist_ok=True)
with cf.ThreadPoolExecutor(6) as ex: rs=list(ex.map(one,range(int(sys.argv[2]),int(sys.argv[3]))))
print(len(rs),'programs;',sum(x[1]=='skip' for x in rs),'skipped; ended',{k:sum(x[2]==k for x in rs) for k in (0,65,70)}); wrong=[x for x in rs if x[1] and x[1]!='skip']; print('BAD',wrong[:30]); sys.exit(1 if wrong else 0)
