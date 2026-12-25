"""Every public function and method on its own, mistune against mistune_blood.

usage: functions.py SEED SECONDS
"""
from compare import *
import inspect
seed=int(sys.argv[1]); secs=float(sys.argv[2]); R=random.Random(seed)
def s(): return "".join(R.choice(A) for _ in range(R.choice([0,1,2,4,8,16])))
def tr(f,*a,**k):
    try: return f(*a,**k)
    except RecursionError: return "REC"
    except Exception as e: return type(e).__name__,str(e)
F=[]
def add(p,name,gen): F.append((name,getattr(O(p),name),getattr(B(p),name),gen))
one=lambda:((s(),),{})
for n in "escape_url safe_entity unikey unescape striptags strip_end".split(): add(".util",n,one)
add(".util","escape",lambda:((s(),R.random()<.5),{})); add(".util","expand_tab",lambda:((s(),R.choice(["    ","","x\\1"][:2])),{})); add(".util","expand_leading_tab",lambda:((s(),R.randrange(0,9)),{}))
add(".helpers","unescape_char",one)
def pos(k=0):
    def g():
        t=s(); return ((t,R.randrange(len(t)+2)),{"max_nested_level":R.randrange(1,5)} if k and R.random()<.5 else {})
    return g
for n in ("parse_link_text","parse_link_label"): add(".helpers",n,pos())
for n in ("parse_link","parse_link_with_end"): add(".helpers",n,pos(1))
def hr():
    a,k=pos(1)(); return (*a,R.random()<.5),k
add(".helpers","parse_link_href",hr)
def ti():
    a,_=pos()(); return (*a,R.randrange(len(a[0])+1)),{}
add(".helpers","parse_link_title",ti)
add(".toc","render_toc_ul",lambda:(([(R.randrange(1,7),s(),s()) for _ in range(R.randrange(9))],),{}))
rs={}
for esc in (0,1):
    for ah in (None,True,["javascript:"],"d",("",)):
        a,b=O().HTMLRenderer(bool(esc),ah),B().HTMLRenderer(bool(esc),ah)
        for n in "escape_raw escape_attribute sanitize_url safe_url text codespan inline_html block_html block_error block_text paragraph".split(): F.append((n,getattr(a,n),getattr(b,n),one))
        F.append(("link",a.link,b.link,lambda:((s(),s(),R.choice([None,s()])),{}))); F.append(("image",a.image,b.image,lambda:((s(),s(),R.choice([None,s()])),{})))
        F.append(("bc",a.block_code,b.block_code,lambda:((s(),R.choice([None,s()])),{}))); F.append(("hd",a.heading,b.heading,lambda:((s(),R.randrange(7)),R.choice([{},{"id":s()}]))))
        F.append(("attrs",a.render_attrs,b.render_attrs,lambda:(({R.choice(["a","b c","x-y","é","_"]):R.choice([None,True,False,s(),3])},),{})))
        F.append(("list",a.list,b.list,lambda:((s(),R.random()<.5),{"start":R.choice([None,2]),"depth":1})))
def scan(ns):
    c=ns("._inline.delimiters").DelimiterScanner
    def f(t,ops):
        d=c(t); return [d.code_end(m,p) if k==0 else d.find(m,p,formatting=k==2) for k,m,p in ops]
    return f
F.append(("scan",scan(O),scan(B),lambda:((s(),[(0,"`"*R.randrange(1,4),R.randrange(20)) if R.random()<.4 else (R.choice([1,2]),R.choice(["~~","==","^^","!<"]),R.randrange(20)) for _ in range(5)]),{})))
import copy
def inl(ns):
    i=ns().InlineParser(max_nested_level=6); st=ns().InlineState
    def f(k,t,toks,dep):
        toks=copy.deepcopy(toks)
        if k==0: return i(t,{"ref_links":{"A":{"url":"u"}}})
        if k==1: return i.finalize_tokens(toks,dep)
        z=st({}); z.src=t; z.depth=dep; z.tokens=toks
        m=i.compile_sc().search(t)
        if not m: return
        e=(i.parse_method(m,z) if k==2 else i.precedence_scan(m,z,len(t)))
        return e,z.tokens,z.in_link,[(b.start,b.token_index,b.image,b.active,b.nested,b.child_depth) for b in z.brackets]
    return f
def toks(): return [R.choice([{"type":"text","raw":s()},{"type":"text","raw":R.choice("*_")*R.randrange(1,4)},{"type":"text","raw":"*","_emphasis":False},{"type":"linebreak"},{"type":"link","children":[{"type":"text","raw":"x"}],"attrs":{"url":"u"}},{"type":"codespan","raw":"q"}]) for _ in range(R.randrange(7))]
F.append(("inl",inl(O),inl(B),lambda:((R.randrange(4),s(),toks(),R.randrange(8)),{})))
def blk(ns):
    m=ns(); md=m.create_markdown(plugins=allp); b=md.block
    def f(t,k):
        st=b.state_cls(); st.process(t); q=b.compile_sc().search(t)
        if k: st.tokens=[{"type":"paragraph","text":"p\n"}]
        # Called by hand without a paragraph before it, parse_indent_code() may end elsewhere; see README.md.
        if not q or (q.lastgroup=="indent_code" and not k): return
        st.cursor=q.start()
        if q.lastgroup=="block_quote" and k: return b.extract_block_quote(q,st),st.cursor,st.tokens
        e=b.parse_method(q,st); return e and min(e,len(t)),min(st.cursor,len(t)),st.tokens,clean(st.env)
    return f
F.append(("blk",blk(O),blk(B),lambda:((s().replace("\r","\n")+"\n",R.random()<.5),{})))
t0=time.time(); n=bad=0
W=[1]*len(F)
W[-1]=W[-2]=W[-3]=8
from collections import Counter
C_=Counter()
while time.time()-t0<secs and bad<12:
    name,f,g,gen_=R.choices(F,W)[0]; a,k=gen_(); n+=1; C_[name]+=1
    w,h=tr(f,*a,**k),tr(g,*a,**k)
    if w!=h: bad+=1; print(name,ascii(a)[:300],k,"\n W",ascii(w)[:400],"\n H",ascii(h)[:400])
print("leaf cases",n,"bad",bad)
